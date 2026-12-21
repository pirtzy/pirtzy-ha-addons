# Changelog

## 1.6.9
- Export downloads a file on desktop browsers; share/clipboard on mobile.

## 1.6.8
- Automatic backup to /share/customers-manager/customers.json on every change, accessible via Samba/File editor and included in HA backups of the share folder.

## 1.6.7
- Export works in the Home Assistant mobile app via share sheet or clipboard, since blob downloads are blocked there.

## 1.6.6
- Distance calculation runs in parallel with cached addresses, seconds instead of a minute.

## 1.6.5
- Fallback geocoder and distance estimate when routing service is unreachable.

## 1.6.4
- Cache geocoding and retry distance calculation; keep previous distance on failure.

## 1.6.3
- Contacts show name, phone and email on separate labeled lines.
- Clearer separation between customer cards and contacts.

## 1.6.2
- Customer list refreshes immediately after adding or editing, without manual reload.

## 1.6.1
- Disable page caching so interface updates show immediately.

## 1.6.0
- Import and export customers as JSON.

## 1.5.0
- Edit and delete contacts, add contact in a dialog.
- Edit customer in a dialog.

## 1.4.0
- Customer cards expand and collapse with an arrow.
- New customer opens in a dialog from the Add customer button.

## 1.3.1
- Update mechanism test after moving the repository to SHA-1.

## 1.3.0
- Hebrew/English language selector.
- Theme selector: system, day, night, blue, green, purple.
