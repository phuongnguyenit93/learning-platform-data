# Local Data Stored on Devices

A mobile application might never send a single record to a server and still create privacy risks: the app saves user addresses in SQLite, keeps photo previews in cache, leaves refresh tokens in config files, or includes sensitive data in cloud backups. When a phone is lost, shared, backed up, tampered with, or when the user logs out, those copies may persist longer than the original purpose.

In the **Mobile Applications and Devices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, the topic of **local data stored on devices** requires applying **Privacy by Design** from the moment storage locations are chosen: purpose specification, data minimization, access restriction, transparent notice, backup and sharing management, retention/deletion limits, supporting data subject rights, and conducting privacy impact assessments when needed.

**Guiding question:** "Does this data truly need to reside on the device; if so, how is it protected, backed up, accessed, synced, and deleted?"

## 1. Learning Objectives

After studying this lesson, learners will be able to:

1. Identify places where personal data can exist on Android and iOS: preferences, databases, files, caches, WebView, logs, thumbnails, backups, clipboard, and shared storage.
2. Select storage locations based on sensitivity, offline needs, and required retention; distinguish **app sandbox** from **secure secret storage**.
3. Explain how to use Android Keystore and iOS Keychain, file protection mechanisms, and key management without treating encryption as an absolute guarantee.
4. Design logout, account switching, session revocation, sync, and data deletion—including secondary data in caches and backups.
5. Build checklists and practical tests for local data exposure risks.

## 2. What Is Local Data and Where Does It Usually Reside?

**Locally stored data** is information written to device storage by an app, library, or OS for reuse after the current operation completes. It can be user-entered data, downloaded data, temporary data, or behaviorally inferred information.

| Location | Examples | Privacy Risk |
|---|---|---|
| **Preferences / Settings** | Language, UI theme, onboarding state. | Accidentally storing tokens, emails, health status, or persistent IDs in plaintext. |
| **Local Database** | Room/SQLite, Core Data/SwiftData, drafts, offline lists. | Full records, indexes, WAL/journal files, or stale deleted data lingering. |
| **App-private Files** | Downloaded PDFs, photos, invoices, JSON files. | Plaintext personal contents, unwanted backups, or shared paths. |
| **Cache** | Image thumbnails, API responses, offline maps, temp files. | Forgotten copies not deleted when primary objects expire. |
| **Secure Storage** | Refresh tokens, keys/secrets permitted on device. | Wrong protection class, key lifecycle issues, or exposure while unlocked. |
| **WebView / Browser Storage** | Cookies, localStorage, IndexedDB, Cache Storage. | Tracking IDs, login data, or web copies outside the app's main database. |
| **Logs / Crash Reports** | URLs, exceptions, request bodies, device identifiers. | PII/secrets transmitted to error-tracking systems and external vendors. |
| **Shared / Exported Storage** | Photos saved to gallery, documents exported via Share Sheet, shared files. | Accessible to other apps, cloud copies, or other users. |
| **Backup / Sync** | Device backups, account sync, app groups. | Data persists outside the original device or migrates to another device. |

A file absent from the main documents directory **does not mean the data no longer exists**. Ad SDKs, analytics libraries, WebView storage, and OS snapshot/restore mechanisms can create separate copies.

### 2.1. Personal Data Is More Than Full Names

Direct identifiers like emails, phone numbers, shipping addresses, and user photos are obvious. However, account IDs, activity sequences, device IDs, location histories, filenames, photo metadata, or combinations of timestamps and coordinates can also identify a person when combined with other sources.

**A random ID is not automatically anonymous data.** An ID persisted steadily on a device and synced with an account can still link behavior. Assessments must consider *linkability*, *processing purpose*, and *who has access*.

## 3. Classify Data Before Deciding Where to Store It

The first step is creating a **data field map** by purpose; never choose storage merely because a storage API is convenient.

| Data Category | Examples | Handling Suggestion |
|---|---|---|
| **Public / Low-sensitivity** | Language code `vi`, light/dark mode. | Standard preferences; still enforce retention and sync scope limits. |
| **Ordinary personal data** | Display name, shopping cart, search history. | Store only if needed; app-private storage, reduce granularity, and delete per lifecycle. |
| **Sensitive or high-impact data** | Medical/financial documents, precise location, ID photos, private chats. | Justify offline need; restrict access; consider app-level encryption and platform file protection. |
| **Credentials / Secrets** | Refresh tokens, credentials, keys unlocking data. | Keychain/Keystore and dedicated key management; never in preferences, logs, or clipboard. |
| **Rebuildable data** | Thumbnails, API cache, downloaded product pages. | Cache with TTL and purge capability; avoid default backup if regenerable. |
| **User-generated data** | Unsynced drafts, offline notes. | Design durability, disclose sync/backup behavior, avoid unexpected wipe on logout. |

**Two independent dimensions to evaluate:** *sensitivity* and *impact of data loss*. A low-sensitivity draft may be vital to the user; a sensitive thumbnail may be easy to regenerate. Deletion policies must address both leakage risks and unintended data loss.

### 3.1. Decision Model When Adding a Field

For each field, document at least:

1. **Purpose:** which feature needs this data?
2. **Source:** user-provided, API-returned, or SDK-generated?
3. **Granularity:** can full address be replaced by area code, or precise location by region?
4. **Store locally or recompute:** does it truly need to persist across sessions?
5. **Retention:** until end of request, session, N days, or user deletion?
6. **Accessible parties:** app only, extensions, share sheets, backups, or third-party SDKs?
7. **Deletability:** how to delete from primary storage, caches, indexes, temp files, synced copies, and backups.

If purpose and retention cannot be clearly explained, do not store the field long-term.

## 4. Threat Model for On-Device Storage

**App-private/sandbox storage** isolates apps under normal OS operation. It does not solve every scenario.

| Scenario | What Can Happen | Controls to Consider |
|---|---|---|
| Phone lost while **locked** | Possessor attempts to extract stored data. | Device encryption, screen lock, file/secret protection classes, and session limits. |
| Phone taken while **unlocked** | Possessor can use active UI or sessions. | Re-authenticate sensitive actions, risk-based app lock, remote session revocation when appropriate. |
| Device **rooted/jailbroken** or has privileged malware | Sandbox and protections can be bypassed. | Minimize offline data, short keys/sessions, device risk signals, anomaly monitoring. |
| File **exported to shared area** | Other apps, photo libraries, or cloud sync retain copies. | Intentional export, user warnings, strip metadata; do not assume all copies can be recalled. |
| Device **backup/restore** | Data returns after app deletion or transfers to another device. | Backup rules, non-backed-up exclusions, retention policy, and restore testing. |
| **Account switch** on same phone | Next user sees previous account's data. | Partition caches by account, purge data before opening new account. |
| **SDK or logs** keep copies | Data leaves app boundary. | SDK inventory, telemetry policy, block PII/secret logging, vendor governance. |

No single measure fits every adversary. For instance, encrypting files with keys decrypted while the app runs reduces some locked-device risks, yet cannot fully stop privileged malware or an unlocked user tricked into exporting data.

## 5. Primary Storage Locations on Android and iOS

### 5.1. Android

Common mechanisms:

- **App-specific internal storage:** app-private files inside the sandbox; suitable for access-controlled app data. `MODE_PRIVATE` restricts file access via app APIs, yet **does not apply app-level content encryption**.
- **DataStore / SharedPreferences:** simple config values. DataStore improves async management and safe updates, yet itself **is not a hardware-key-backed secret store**.
- **Room / SQLite:** structured offline data. Consider encryption if sensitivity demands and check auxiliary files, WAL, migrations, and copies.
- **Cache directory:** temp data that the OS may purge, but there is no guarantee caches are cleared at the exact time business rules require.
- **Android Keystore:** manages cryptographic keys, which can be hardware-backed on certain devices/configs. Keys typically encrypt data stored elsewhere; Keystore is not an API for arbitrary database storage.
- **Shared/external storage, MediaStore, content URIs:** convenient when users actively share/export, but alters app scope and manageability of copies.

Modern Android provides system-level encryption, yet apps must still account for exposure while unlocked, through backups, or during in-app processing.

### 5.2. iOS / iPadOS

Common mechanisms:

- **UserDefaults:** small configs; unsuitable for passwords, tokens, and secrets.
- **Application container:** Documents, Library/Application Support, and Library/Caches; choose locations based on durability, regenerability, and backup needs.
- **Core Data / SwiftData / SQLite:** structured offline storage; evaluate database file protection, auxiliary files, and record lifecycles.
- **File Data Protection:** assigns file protection classes controlling access when locked/unlocked; appropriate levels depend on background tasks and UX.
- **Keychain:** stores credentials, secrets, and small high-sensitivity items with proper accessibility policies. Certain protection classes bind to device state and restrict cross-device migration.
- **App Groups, Share Extensions, Files, Photos, and iCloud:** can expand where data appears; control purposes and related permissions.

Never assume Keychain items are automatically deleted on app uninstall, or that Documents data is never backed up. Actual behavior depends on APIs, configuration, OS, and data types; designs must be tested on target versions.

### 5.3. Storage Decision Comparison

| Need | Android | iOS/iPadOS | Remember |
|---|---|---|---|
| Save language/theme | DataStore / preferences. | UserDefaults. | Keep secrets out of config stores. |
| Save refresh token | Token/key protection mechanism based on Android Keystore per sound security design. | Keychain with appropriate accessibility. | Tokens must support server-side revocation. |
| Save sensitive offline records | App-private DB/files, appropriate encryption and key management when needed. | App container + Data Protection; consider app-level encryption when needed. | Check backups, copies, and unlocked-device exposure. |
| Save reloadable cache | Cache directory, TTL, and cleanup. | Library/Caches, TTL, and cleanup. | Do not rely solely on OS to purge on schedule. |
| User actively exports file | Permission-scoped sharing APIs. | Share Sheet / Files on user action. | Post-export, app loses full control over external copies. |

## 6. Encryption and Key Management: Separating "Data" From "Secrets"

**Encryption at rest** protects file/database copies when decryption keys are absent. Sound policy also requires:

1. Selecting what is worth storing; data neither collected nor stored has no copies to leak.
2. Storing keys or secrets via dedicated platform mechanisms; never hardcode keys in the app or store keys alongside ciphertext.
3. Using vetted/platform-appropriate algorithms and libraries; if encrypting content directly, prefer **authenticated encryption** (e.g., AES-GCM) with valid nonces/IVs, never reusing a nonce with the same key.
4. Controlling when decryption occurs and which app components can request it.
5. Accounting for keys that may be lost or non-migratable after backup or reinstall; design recovery per purpose and access limits.
6. Having strategies for key rotation/revocation, logout, migration, and data deletion.

**Distinction:** Android Keystore / iOS Keychain protect keys and secrets, yet **do not automatically encrypt every app file under custom policies**. Encryption also does not replace authentication, authorization, anti-leak logging, or deletion policies.

### 6.1. iOS Example: Storing a Token in Keychain

This Swift sample illustrates saving a mock refresh token in Keychain with accessibility class `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`, emphasizing availability only while unlocked and no cross-device migration. Evaluate background tasks, login policies, and recovery requirements before choosing this class.

```swift
import Foundation
import Security

enum TokenStoreError: Error {
    case invalidEncoding
    case keychainStatus(OSStatus)
}

struct TokenStore {
    static let service = "example.app.authentication"
    static let account = "refresh_token"

    private static var identity: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
    }

    static func save(_ token: String) throws {
        guard let bytes = token.data(using: .utf8) else {
            throw TokenStoreError.invalidEncoding
        }

        var item = identity
        item[kSecValueData as String] = bytes
        item[kSecAttrAccessible as String] =
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        item[kSecAttrSynchronizable as String] = false

        let status = SecItemAdd(item as CFDictionary, nil)
        if status == errSecDuplicateItem {
            let updated = SecItemUpdate(
                identity as CFDictionary,
                [kSecValueData as String: bytes] as CFDictionary
            )
            guard updated == errSecSuccess else {
                throw TokenStoreError.keychainStatus(updated)
            }
        } else if status != errSecSuccess {
            throw TokenStoreError.keychainStatus(status)
        }
    }

    static func delete() throws {
        let status = SecItemDelete(identity as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else {
            throw TokenStoreError.keychainStatus(status)
        }
    }
}
```

**Limitations:** This example demonstrates the Keychain API, not a complete auth solution. When updating tokens, also update Keychain accessibility attributes if policy changes; add read functions, error handling, and device-config tests. Specifically, deleting client tokens **does not replace server-side token revocation/expiration**. Never write token values to logs, crash reports, or analytics.

### 6.2. Android: Layered Key and Ciphertext Management

A typical design flow:

```mermaid
flowchart LR
    A["Data to protect"] --> B["Authenticated encryption with app key"]
    C["Android Keystore: key management"] --> B
    B --> D["Ciphertext + IV/metadata in app-private storage"]
    D --> E["Decrypt via key when authorized"]
    C --> E
```

**Implementation principles:** Use supported Android / Android Keystore cryptographic APIs or vetted libraries. For AES-GCM, generate IVs/nonces securely and never reuse them with the same key; storing IVs beside ciphertext is generally acceptable, but **never store secret keys there**. Test behavior when keys are deleted, device auth changes, app is reinstalled, or ciphertext is restored without its decryption key.

Never roll custom encryption using XOR, Base64, one-way hashes, or "hiding" values in source code. Base64 is merely encoding, offering zero secret protection.

## 7. Backup and Sync Rules Are Part of Local Protection

Backups are the primary pathway causing data thought to be device-only to appear elsewhere.

### 7.1. Android

Review backup configurations per Android version / target SDK, including `android:allowBackup`, `dataExtractionRules` for supported devices, and legacy backup configs when needed. Assess **both cloud backups and direct device-to-device transfers**, as exact behavior depends on OS version and manufacturer.

For example, reloadable caches and ciphertext files undecryptable after device key loss may be **unsuitable for backup**. User-created unsynced data may need a different policy to prevent data loss; do not blindly disable backups if the app promises recovery.

### 7.2. iOS/iPadOS

Choose storage directories and backup exclusion attributes for regenerable data. For documents needing protection, apply appropriate file protection classes; review iCloud or App Groups if features truly need sync/sharing.

Swift example saving a rebuildable offline cache file and requesting backup exclusion:

```swift
import Foundation

func saveRebuildableOfflineCache(_ data: Data, to url: URL) throws {
    // Path url must belong to a location where the app is allowed to write.
    try data.write(
        to: url,
        options: [.atomic, .completeFileProtection]
    )

    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    var fileURL = url
    try fileURL.setResourceValues(values)
}
```

**Caution:** `.completeFileProtection` may render files inaccessible when the device is locked. If the app must process in the background while locked, choose another protection class after risk assessment. Backup exclusion attributes must be applied and verified on proper paths/locations; they do not delete copies already exported outside the app container.

### 7.3. Do Not Equate Backups With Primary Storage

Illustrative lifecycle diagram:

```mermaid
flowchart TD
    A["User creates data"] --> B["App-private DB/files"]
    B --> C["Cache / index / thumbnails"]
    B --> D["Backup or sync if config permits"]
    B --> E["Share / export per user choice"]
    B --> F["Logout / expiry / deletion request"]
    F --> G["Delete primary data and secondary copies within control"]
    D --> H["Retention/deletion workflow on relevant platform"]
    E --> I["Copies outside app scope require clear disclosure"]
    G --> J["Verify no accessible data remains"]
```

Arrows to backup and export do not always fire. What matters is knowing whether they **can** fire under the product's and device's exact configuration.

## 8. Cache, SQLite, WebView, and Easily Overlooked Copies

### 8.1. Databases and Auxiliary Files

SQLite can create `-wal`, `-shm`, or journal files depending on mode. After deleting a row, old contents may persist in storage pages, auxiliary files, or backups for some time. Transactional deletion consistency does not guarantee every physical bit was overwritten.

- Limit input data and record lifetimes.
- When needed, use vetted database encryption solutions with proper key management.
- Design deletion by account and subject rights, handling derived data and auxiliary files.
- Check database maintenance, temp file cleanup, and copy retention.
- Keep personal data out of database names, filenames, or index keys that might leak into logs.

### 8.2. Image and Content Caches

Profile photos, documents, PDF previews, and CDN images may be cached by the app's image library. When a user logs out, images they viewed must not automatically appear for another account on the same phone.

For sensitive content, consider **not caching to disk** if usability permits. If offline caching is required, enforce TTL, size limits, partitioning by user/tenant, backup controls, and cleanup when access is revoked.

### 8.3. WebView

Embedded web screens may use cookies, localStorage, IndexedDB, Service Worker Cache Storage, and other caches. Even if the app clears Room/Core Data, WebView may retain session IDs or downloaded content.

Design a cleanup step covering **WebView stores tied to the account**, accounting for cookie stores, website data stores, caches, and server-side sessions. Wiping all web storage might disrupt other features; scope cleanup by purpose, explain in UX, and test on devices.

### 8.4. Logs, Crash Reports, and Analytics SDKs

These channels are often viewed as "not app storage", yet can retain copies of requests, tokens, URLs, locations, or user content:

- Never log passwords, access/refresh tokens, cookies, OTPs, or full request bodies.
- Use event codes, route templates, and random request IDs instead of real data when sufficient.
- Evaluate automatic SDK collection; govern recipients, purposes, retention, and sensitive-data scrubbing configs.
- Inspect crash/error reports in both debug and production; avoid attaching sensitive screenshots to tickets.

## 9. Clipboard, Screenshots, and Recent Apps Switcher

Not every risk originates from a database.

**Clipboard:** if the app copies account numbers, tokens, or sensitive data to the clipboard, other apps or system services may read it depending on OS and permissions. Copy only upon explicit user request, disclose what is placed on the clipboard, limit persistence, and avoid copying auth secrets.

**App switcher / recent apps:** screen snapshots can display balances, documents, or medical info even after leaving the app. Show a placeholder overlay on sensitive screens when backgrounded, and apply platform screenshot/recording protections per risk level. Do not assume snapshot-hiding blocks external cameras or compromised devices.

**Notifications:** notification content on lock screens or notification history can expose data even when the database is encrypted. Prefer low-sensitivity alerts like "You have a new notification" when appropriate; let users choose visibility levels and respect OS security settings.

**Keyboards / autofill:** typed input may pass through system or third-party components per user settings. Configure password, card number, OTP, and sensitive fields using platform input APIs; never assume custom UI controls the entire data path.

## 10. Logout, Account Switching, and Data Deletion

**Secure logout is a state change on both the server and the device.** Clearing a single token or returning to the login screen is insufficient if databases, images, and WebViews still hold the previous account's data.

### 10.1. Sample Logout Workflow

1. Stop requests/workers that might write more data belonging to the logging-out account.
2. Revoke or invalidate server-side tokens/sessions per app capability; handle offline logout per policy.
3. Delete local credentials, tokens, and secret references using corresponding storage APIs.
4. Delete or isolate databases, files, caches, images, offline queues, WebView storage, and metadata tied to the account within defined scope.
5. Cancel or invalidate background jobs, notifications, shortcuts, and deep links that could display stale data.
6. Clear in-memory state and prevent the prior screen from showing in the app switcher.
7. Verify that logging into Account B cannot access Account A's resources.

**Unsynced data:** If the user holds important drafts stored only locally, UI should warn of logout/deletion consequences or provide safe retention per purpose. Never wipe user-created data without explaining impact when the product promises draft preservation.

### 10.2. Deletion Upon Data Subject Request

When receiving a personal data deletion request, identify data **on the device** and data **synced or backed up**:

| Scope | Questions to Resolve |
|---|---|
| Main app data | Can the exact account/records be targeted without deleting others' data? |
| Caches / images / thumbnails | Do any files or indexes still allow viewing old content? |
| Tokens / Keychain / Keystore | Should references/secrets be deleted or revoked server-side? |
| WebView data | Have old account cookies, storage, and caches been handled? |
| Cloud / backup | Where was data uploaded/backed up and how can it be handled per policy? |
| SDK vendors | Do any recipients retain related data? |
| Retention obligations | Is there a valid basis to keep part of the data for a specific period? |

Critical technical limitation: on **flash storage**, file overwriting does not guarantee physical erasure of all copies due to wear leveling, snapshots, and backups. Designs should prioritize **encryption with key management, retention limits, and key deletion when appropriate** alongside actual store deletions. Honestly explain applicable scope and exceptions; never promise "absolute erasure from every copy" unless verifiable.

### 10.3. Uninstall Does Not Resolve the Full Lifecycle

Uninstalling an app usually deletes much of the app container, yet **backups/cloud sync, exports, server-side data, and certain secret stores behave differently**. Reinstallation may restore data depending on platform and config; test across OS versions, backup settings, and accounts. Never rely on uninstall as the sole deletion strategy.

## 11. Designing for Offline State and Synchronization

To support offline use, apps often must store a subset of data on-device. The minimum scope must be defined by the specific offline feature.

**Example:** A delivery app lets couriers view orders assigned for their shift. Offline needs may include order ID, time window, zone, contact name/point within task scope, and necessary instructions. **Never auto-download** full order histories of all customers, ID document numbers, out-of-shift orders, or data unrelated to the task.

Key decisions:

- Download data strictly scoped to verified **account, role, shift, territory, and permission scope**.
- Decrypt sensitive data only when needed; require re-authentication for high-impact actions if appropriate.
- Sync according to current permissions and enforce revocation upon reconnect; clearly specify behavior when permissions are revoked while offline.
- Set offline availability limits; resolve conflicts when data is modified on both device and server.
- Use offline queues with TTL, avoiding indefinite storage of sensitive payloads; encrypt when needed and purge successfully sent records.
- Inspect error/retry/dead-letter payloads, sync logs, and caches; prevent leaking excess data into telemetry.
- Transparently disclose that certain data is cached on-device for offline use and describe applicable sync/deletion conditions.

### 11.1. Recommended Data Flow

```mermaid
flowchart LR
    A["API: data within authorized scope"] --> B["Client selects fields needed offline"]
    B --> C["App-private store / file protection"]
    C --> D["Display when needed"]
    C --> E["Controlled change sync"]
    E --> A
    F["TTL / expired permission / logout"] --> G["Purge store, cache, queue, secrets"]
    G --> C
```

Here "selects fields" implies **contract design and data control**; ideally the API already returns the minimal payload for the task rather than sending entire profiles to the device for the client to filter out.

## 12. Privacy by Design in the Local Data Lifecycle

| Stage | What to Verify | Evidence to Retain |
|---|---|---|
| **Purpose Specification** | Why must it be stored on-device; can we avoid storing or use coarser data? | Field – purpose – user – retention matrix. |
| **Collection / Download** | Do client/APIs transfer more data than needed? | Contracts, request/response inspections on test devices. |
| **Storage** | Proper store, access rights, and protection class? | Storage diagram, Keychain/Keystore config, file protection. |
| **Usage** | Who can see it when running, locked, or switching accounts? | Lock screen, account switch, and authorization tests. |
| **Sharing / Backup** | Which files are exported, synced, or backed up? Who receives them? | Backup rules, SDK inventory, dataflows, and vendor assessments. |
| **Retention** | Are TTLs, cache/queue/index cleanup, and sensitive data controls in place? | Cleanup jobs, expiry tests, retention records. |
| **Deletion** | Do logout/uninstall/subject rights handle copies within control? | Deletion test scenarios and verification results. |
| **Transparency** | Are users informed about offline data, backups, rights, and choices? | Notice texts, settings screens, support procedures. |

For sensitive data, geolocation, detailed behavior, or large volumes of personal data, conduct deeper risk reviews and execute privacy impact assessments when required by applicable law/policy. Protection levels should match **identifiability, harm severity, and access context**, not just file size.

## 13. Testing Local Data on Real Devices

Never review code alone and conclude "sandboxed means safe". Test actual devices and configurations using **synthetic accounts and test data**.

### 13.1. Test Matrix

| Scenario | Expectation |
|---|---|
| Create sensitive draft then lock device | Data does not leak via snapshots or notifications; file protection class matches locked-access policy. |
| Save token and inspect preferences/database | No plaintext refresh/access tokens in config stores or unprotected DBs. |
| App backgrounded and crashes | Tokens, sensitive contents, or credentials are not written to crash reports/logs. |
| Logout Account A then login Account B | No offline data, images, search history, WebView, or queue from A visible under B. |
| Delete a sensitive record | Data is no longer accessible via UI, DB, cache, thumbnails, search, and controlled sync. |
| Backup/restore on test device | Only permitted data reappears; keys/secrets do not leak or break data without error handling. |
| Connectivity lost during sync | Queue does not retain sensitive payloads indefinitely; retries do not log contents. |
| Share a file | Only selected file is exported; excess personal metadata stripped if possible; external scope clearly disclosed. |
| Uninstall and reinstall app | Handling of tokens, caches, backups, and old data matches design; no unintended session restoration. |
| Account permissions changed while offline | On reconnect, revoked permissions take effect; offline copies can no longer be accessed improperly. |

### 13.2. Empirical Verification Procedure

1. Create test accounts and synthetic datasets containing obvious markers like `SYNTHETIC_SECRET_001`, `.test` emails, sample images, and offline files.
2. Execute full flows: data creation, backgrounding, notifications, account switching, logout, and deletion.
3. Within authorized testing boundaries, inspect app-private data, prefs, databases, files, caches, WebView, logs, and backups; **never extract real user data**.
4. Test restore in an authorized environment and inspect backed-up records/ciphertext, key recovery, and post-reinstall behavior.
5. Capture screenshots with secrets redacted and never attach real sensitive data to bug trackers.
6. Record results by **OS version, device model, lock state, backup config, and app version**; one test run does not prove identical behavior across all devices.

### 13.3. Local Storage Policy Contract Template

This is an example **governance schema**, not a native Android/iOS format:

```yaml
local_storage_policy:
  version: 1
  data_classes:
    language_preference:
      purpose: remember_display_language
      store: ordinary_preferences
      personal_data: false
      backup: allowed_if_disclosed
      delete_on_logout: false
    refresh_token:
      purpose: authenticated_session
      store: platform_secret_storage
      personal_data: true
      backup: disallowed_by_design
      delete_on_logout: true
      server_revocation_required: true
    offline_delivery_assignment:
      purpose: work_offline_during_assigned_shift
      store: protected_private_database
      personal_data: true
      backup: disallowed
      expire_when: assignment_or_shift_ends
      delete_on_logout: true
    profile_thumbnail_cache:
      purpose: display_authorized_profile
      store: protected_private_cache
      personal_data: true
      backup: disallowed
      expire_when: account_scope_or_cache_ttl_ends
      delete_on_logout: true
```

Terms like `disallowed`, `expire_when`, or `server_revocation_required` must be translated into **enforcement mechanisms** and dedicated tests; declaring them in YAML does not protect data by itself.

## 14. Common Design Mistakes

| Hasty Assumption | Why It Is Wrong | Fix |
|---|---|---|
| "Files are in the sandbox so they are safe enough." | Compromised devices, backups, exports, or subsequent accounts still pose risks. | Combine minimization, file/secret policies, backups, authorization, and lifecycles. |
| "Use Base64 to encrypt tokens." | Base64 is trivially reversible and offers no secret protection. | Use Keychain/Keystore and purpose-built cryptographic mechanisms. |
| "Encrypting the DB means no need to delete data." | Data can leak upon decryption, from logs/caches, or via backed-up keys. | Apply TTLs, delete data/keys when appropriate, and control copies. |
| "Deleting a row in SQLite erases old bits." | WAL/journal/backups and flash storage can retain traces. | Manage protection and lifecycle of auxiliary files, backups, and keys. |
| "Logout only needs deleting cookies/tokens." | DBs, images, WebViews, notifications, and queues still hold old content. | Design logout cleanup across every store and per account. |
| "Closing the app makes data vanish." | Caches, preferences, files, and DBs persist across sessions. | Choose short-lived storage or keep in memory only when sufficient. |
| "Uninstalling the app deletes data everywhere." | Backups, exports, servers, and some secret stores have separate lifecycles. | Analyze deletion per system and test restores. |
| "No network means no privacy risk." | Offline data can be viewed, extracted, or copied later. | Assess device loss and unlocked/reassigned device risks. |
| "Back up everything so no data is lost." | Sensitive data may migrate or persist past retention limits. | Classify data, back up only what is necessary and justified. |
| "Only the app can see data inside the app." | Share Sheets, WebViews, SDKs, logs, keyboards, and UI can expand exposure. | Inventory channels and test actual data paths. |

## 15. Real-World Scenarios and Remediation

### Scenario A — Logged Out Yet Customer Data Remains

A sales app uses SQLite to cache buyer info for offline work. Employee A logs out, Employee B logs into the same phone, and sees A's customer list.

**Analysis:** Lack of account-based data isolation and cleanup upon identity switch. If offline data must persist to finish a task, retention must have explicit scope, encryption, permissions, and policy.

**Remediation:** Partition storage by account/tenant or use scoped keys, purging caches and old access before B uses the app. Test images, search, files, sync queues, and WebView. If A has unsent drafts, inform users how they are preserved or handled per policy before deletion.

### Scenario B — Refresh Token in SharedPreferences/UserDefaults

An app places refresh tokens in standard settings because "the storage path is already private".

**Analysis:** Standard config stores are not built for secrets; data can enter backups or be read on compromised devices, and key lifecycles are hard to manage.

**Remediation:** Migrate secrets to Keychain/Keystore-backed designs, restrict access scope, rotate and revoke tokens server-side, block logging, and delete on logout. Plan migration and cleanup of old copies rather than changing storage for new tokens only.

### Scenario C — Health Records Auto-Backed Up

An app lets users save offline health notes. That data folder gets backed up with the app without being documented in privacy disclosures.

**Analysis:** Data migrated off the original device; claims like "stored on-device only" become inaccurate. Not all sensitive data should be auto-backed up, yet blocking all backups could lose critical user notes.

**Remediation:** Assess recovery needs, encryption, rights, and user choice; define backup/sync scope, disclose transparently to data subjects, and test restores. If policies change, handle existing copies within control and applicable requirements.

### Scenario D — ID Document Photo Remains in Thumbnail Cache

A user deleted an ID photo from the main list, yet its thumbnail still renders in the recent screen.

**Analysis:** Deleting primary records did not clean derived copies; exposure can occur in app caches and system previews.

**Remediation:** Maintain a registry of thumbnail locations, protect or avoid caching sensitive items, purge thumbnails/indexes when primary objects become invalid, refresh recent views, and check related logs/crash reports.

## 16. Pre-Release Checklist

- [ ] Every on-device data category has a defined **purpose, owner, sensitivity, and retention limit**.
- [ ] Only fields needed by features are downloaded/stored; prefer coarsened data or safe recomputation when appropriate.
- [ ] Auth secrets are never placed in preferences, unprotected databases, source code, clipboard, or logs.
- [ ] Keychain/Keystore and file protection classes match lock/unlock, background task, and backup scenarios.
- [ ] Auxiliary DB files, caches, thumbnails, WebViews, temp files, crash logs, and SDKs are controlled.
- [ ] Cloud backup/device-transfer rules and restore behavior are documented and tested on target platforms.
- [ ] Sharing/export/extension permissions and external copies are clearly understood by users.
- [ ] Logout and account switch purge/isolate old data so subsequent accounts cannot access it.
- [ ] Server-side tokens expire or revoke even if clients retain stale copies.
- [ ] Offline queues and unsynced data have clear retention/deletion rules without unintended data loss.
- [ ] Deletion accounts for backups, indexes, caches, auxiliary files, and physical limits of flash storage.
- [ ] Workflows exist for data subject rights and transparent notice regarding local storage/sync.
- [ ] Privacy impact assessments are completed when required by law/policy and risk level.
- [ ] Tested on physical devices across locked, offline, restore, logout, and account-switching states.

## 17. Core Takeaways

**Locally stored data is part of the personal data lifecycle.** App sandboxes, device encryption, and secure storage each address only specific risk layers. Effective privacy protection requires combining **minimal collection, appropriate storage selection, key management, recipient restriction, backup policies, retention limits, data deletion, and empirical verification**.

Before adding a field to device storage, ask: **"Can the feature still work without storing this; if it must be stored, until when, who can read it, where are its copies, and how is it deleted?"**

### Reference Resources

- **Android Developers — Data and file storage / Android Keystore / Backup and restore:** selecting storage, protecting keys, and managing backups by device version.
- **Apple Developer Documentation — Keychain Services / Protecting Data Using On-Disk Encryption / File System Programming:** secret management, file protection, and data policies.
- **OWASP MASVS and MASTG (Mobile Application Security Verification Standard / Testing Guide):** requirements and testing guides for mobile data protection, local storage, and information leakage.
- **NIST Privacy Framework:** guidance on managing privacy risks across the data processing lifecycle.

Technical references support design; disclosures, processing bases, retention, sharing, and data subject rights must align with **applicable laws and specific organizational policies**.
