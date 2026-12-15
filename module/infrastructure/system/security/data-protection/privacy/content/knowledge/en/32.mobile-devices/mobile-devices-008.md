# Deleting Data on Logout

> **Chapter:** Mobile Applications and Devices  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification, data minimization, transparent notice, and data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **logout**, **session revocation**, **on-device data deletion**, and **personal data deletion requests across the system**.
2. Inventory account-owned data in a mobile app: tokens, databases, files, caches, images, WebViews, notifications, and SDK-generated data.
3. Design safe logout flows covering **online, offline, multi-account**, and active network requests or background tasks.
4. Execute **account-scoped** data deletion on Android/iOS, reducing post-logout data recovery risks.
5. Address limitations of backups, cloud sync, encryption keys, and data already sent to third parties.
6. Write test criteria proving a previous user's data no longer remains accessible in the app after logout or account switching.

## 2. Understanding What Logout Truly Means

Logout (*sign-out*) is the action of **ending authority to use a session inside an application**. On devices that may be shared, lost, or transferred, logout must also ensure personal data from the prior session **is no longer displayed or accessible through the app**.

Distinguish four operations:

| Operation | Goal | Does It Delete All User Data on the Server? |
|---|---|---|
| **Local logout** | Stop using the account on the device; delete or invalidate session data and local copies | No |
| **Session / token revocation** | Server rejects revoked refresh tokens, session IDs, or credentials per policy | No; primarily changes authentication state |
| **On-device personal data deletion** | Remove caches, databases, files, keys, notifications, and copies tied to the account | Not automatically |
| **Account deletion / exercising erasure rights** | Process data across backends, processors, and copies per legal bases, exceptions, and applicable law | May include deletion, restriction, or justified retention; requires a separate workflow |

**A common design flaw:** merely clearing the UI or navigating back to the login screen and calling it logout. Tokens linger in `Keychain`, `SharedPreferences`, or databases; caches retain transaction lists and sensitive photos; background tasks keep fetching data or displaying pushes.

**Another confusion:** equating "logout" with "account deletion". These are distinct features with different meanings and must be transparently explained in the UI, retention policies, and data subject rights guides.

### 2.1. Real-World Example

User A logs into a banking demo app on a shared tablet. After tapping Logout, the app returns to the login screen. User B reopens the app or a local file viewer and sees A's receipt photos, transaction history, old notifications, or search suggestions.

Although the UI appears signed out, logout data handling is **incomplete**. This lesson requires assessing data across **every storage location and execution path**, not just a single screen's state.

## 3. Threat Model and Protection Scope

Before choosing deletion APIs, define what must be protected:

- **Next user on the same device:** sees none of the previous account's data via UI, caches, screen history, downloaded files, or notifications.
- **App closed or offline during logout:** upon restart, the system never auto-resumes the old session due to unsynced state.
- **Late-arriving network requests:** responses, callbacks, and background tasks from the old session never re-write data after deletion.
- **Lost device or unauthorized holder:** lowers risks of token reuse and reading data stored in app areas.
- **Multi-account apps:** logging out A never exposes A to B, while preserving B's valid data if multi-account is supported.
- **Data already sent to backends and partners:** the app must bound connections and honor user rights via workflows; local deletion does not erase server data.

Security scope also depends on adversary access: ordinary users, OS-privileged actors, rooted/jailbroken devices, backups, or forensic tools. **Never promise absolute physical erasure from every memory chip** without matching mechanisms and proof. The practical goal is **removing data via supported OS APIs, destroying encryption keys when appropriate, revoking access, and controlling copies**.

## 4. Inventorying Account-Owned Data

Data spans many layers; deleting tokens alone is insufficient. The table below identifies storage places and responsibilities.

| Storage / Channel | Data Examples | What to Do on Logout? |
|---|---|---|
| In-memory app state | Profiles, orders, recent searches, form contents | Clear state and references; switch UI to unauthenticated state |
| Credential storage | Access/refresh tokens, session IDs, secret keys, SDK credentials | Revoke server-side when possible; delete exact entries in Android Keystore/Keychain or equivalent |
| Local config | `SharedPreferences`, Jetpack DataStore, `UserDefaults` | Delete account-linked keys; keep non-sensitive global settings if appropriate |
| Databases | Room/SQLite, Core Data, SwiftData, Realm | Delete account rows or per-account DB; handle WAL/shm, copies, and keys |
| App-private files | PDFs, photos, videos, temp files, downloads | Delete by account namespace and check temp/exported files |
| Caches | Images, HTTP cache, thumbnails, offline pages, search cache | Delete account-linked caches; never show A's data to B |
| WebView / embedded browser | Cookies, localStorage, IndexedDB, website data | Clear relevant session and site data in scope; account for SSO and other origins |
| Background work | Uploads/downloads, sync, retry queues, background fetch | Cancel or isolate tasks using old credentials; block post-logout writes |
| Notifications | Push content, local notifications, badges, lock screen | Cancel related notifications, clear stale content, update push mapping on server |
| Third-party services / SDKs | Analytics IDs, crash breadcrumbs, support chat, maps | Call logout/reset if SDK supports it; prevent old IDs attaching to new accounts |
| Storage outside app-private area | Shared files, Downloads, media gallery, share sheets | Determine real control; clean app-created files within permitted scope and explain limits |
| Backup / sync | Cloud backups, OS backups, SDK-created copies | Apply backup exclusions, encryption, and handle restore in logged-out state |

**Important:** there is no universal "wipe all of Account A's data" API across every SDK and OS. Maintain a **data inventory** per platform, app version, and active integration.

### 4.1. Ownership Labels and Deletion Scope

Classify every data group:

- **`account-scoped`:** belongs solely to the current account; delete or block reads after that account logs out.
- **`session-scoped`:** belongs only to one login session, e.g., tokens, ephemeral keys, and form state; destroy when session ends.
- **`device-scoped`:** non-identifying UI settings or device registrations; retain only if they do not expose accounts.
- **`shared-but-sensitive`:** caches or SDKs that may hold multi-account data; purge by account or isolate namespaces upfront.
- **`server-retained`:** data already sent to backends has separate lifecycles and bases; unaffected by a local file deletion call.

A key named `last_opened_profile` might look like a device preference yet actually hold a user ID and name. **Classify by content and linkability**, not key name.

## 5. Core Design Principles for Logout

1. **Block access immediately:** when logout is requested, transition auth state to `logging_out` or `signed_out` so UI renders no more account data.
2. **Cut off new data creation:** cancel or isolate requests, streams, subscriptions, and background tasks from the old session.
3. **Revoke server-side authority:** call session/refresh-token revocation endpoints when connected and supported by design.
4. **Scoped local deletion:** purge tokens, keys, databases, files, caches, WebViews, notifications, and account state.
5. **Prevent accidental resurrection:** late requests must not write data back; app restarts must not auto-restore logged-out accounts.
6. **Handle errors honestly:** if offline prevents server revocation, still lock and wipe local data; report limits accurately instead of claiming global revocation.
7. **Cover alternate paths:** account switching, session expiry, remote logout, account disablement, or permission revocation must trigger equivalent cleanup.

### 5.1. Reference Flow

```mermaid
sequenceDiagram
    actor User as User
    participant UI as App / UI
    participant Session as Session Coordinator
    participant API as Backend Auth
    participant Local as Local Data Stores
    participant BG as Background Workers / SDK
    User->>UI: Taps Logout
    UI->>Session: logout(accountId)
    Session->>Session: Mark old session invalid
    Session->>UI: Clear displayed data, lock private screens
    Session->>BG: Cancel/isolate tasks and subscriptions
    Session->>API: Revoke session/token if online
    alt Server confirms
        API-->>Session: Session invalidated
    else Offline / network error
        API--xSession: Revocation unconfirmed
        Note over Session: Ensure local logout, handle server state separately
    end
    Session->>Local: Delete credentials, related DB/cache/files/WebView
    Session->>BG: Reset SDK identity, notifications, and mappings
    Session->>UI: Unauthenticated state
```

**Execution order may vary in practice.** For instance, a product may need to call revoke while the token still exists, yet network latency must never let the UI keep reading data while waiting. On network failure, complete **local logout** and manage server token risk via supported mechanisms. Never retain credentials indefinitely to "retry later".

### 5.2. Invariants to Guarantee

A strong test invariant set:

- Once logout is accepted, private screens **never display** previous-session data.
- Tasks from an **old session generation/epoch** lose all ability to write into active account storage.
- After cleanup finishes, zero valid account credentials remain in app-managed local stores.
- On relaunch, the app does not auto-authenticate using stale credentials.
- When logging into Account B, A's caches, photos, pushes, and analytics identity never appear in B.
- Server endpoints reject revoked credentials once revocation succeeds.
- Deletion failures are detected and handled safely; the app never silently reports "done" while keeping sensitive data.

## 6. Logout Is More Than Deleting an Access Token

### 6.1. Access Tokens, Refresh Tokens, and Server Sessions

**Access tokens** are typically short-lived and authorize API calls. **Refresh tokens** or sessions mint new access tokens. Deleting only the access token locally while leaving the refresh token intact lets the app silently log back in unintentionally.

Verify:

- Which tokens live in memory and persistent storage.
- Whether tokens are copied in HTTP clients/interceptors, WebViews, notification layers, or SDKs.
- Whether the server offers refresh token/session revocation endpoints; whether issued tokens are rejected immediately or expire naturally.
- Handling **multiple sessions across devices**: logging out this device vs. "log out all devices" are distinct scopes.
- Whether SSO/OIDC federated sessions require an identity provider end-session flow.

Illustrative API example:

```http
POST /v1/sessions/revoke
Authorization: Bearer <session-revocation-credential>
Content-Type: application/json

{
  "sessionId": "session_example_42",
  "reason": "user_logout"
}
```

A success response may simply confirm **the requested session was revoked**. Never log access tokens, refresh tokens, or credentials in app or gateway logs.

**Do not claim "global logout"** if the endpoint revokes only one session. With self-contained bearer access tokens, designs should use short lifetimes, session status checks/introspection where needed, and server token acceptance policies.

### 6.2. Variant: Logout While Offline

Without network connectivity, the app should:

1. Immediately close UI access to account content and halt old-session activity.
2. Stop workers/queues capable of reusing credentials.
3. Delete credentials and local data per security policy.
4. Never display **"session revoked on server"** without confirmation.
5. Rely on short token lifetimes, backend revocation capabilities, and response workflows to bound risks of issued credentials.

If design requires attempting revocation upon reconnect, evaluate **how to retry without retaining a login-capable secret**. A bounded server-supported revocation job using dedicated non-login reference data may work if backend supports it; never keep refresh tokens in a retry queue by default after logout.

## 7. Asynchronous Risk: Data Re-Written After Deletion

This is one of the subtlest bugs:

1. At `t0`, the app starts `GET /me/orders`.
2. At `t1`, the user taps Logout; database and cache are wiped.
3. At `t2`, the stale response arrives.
4. The request callback writes the orders back into the database or UI because it skipped checking the session.

**Result:** deleted data reappears; if User B logs in immediately afterward, B may see A's data.

### 7.1. Solution: Session Generation and Account-Partitioned Stores

Every active session gets a **generation ID** or internal epoch number. Tasks capture this generation; before updating UI or databases, verify it remains the active session.

```text
onLogin(account):
    currentGeneration = newRandomGeneration()
    currentAccount = account

fetchOrders():
    capturedAccount = currentAccount
    capturedGeneration = currentGeneration
    result = await api.fetchOrders(capturedAccount)

    if currentAccount != capturedAccount:
        return  // Account may have switched
    if currentGeneration != capturedGeneration:
        return  // Result belongs to stale session

    accountScopedStore(capturedAccount).save(result)

logout():
    currentGeneration = newRandomGeneration()
    currentAccount = null
    cancelAccountScopedTasks()
    purgePreviousAccountData()
```

This is **conceptual pseudocode**. Real implementations must synchronize session checks and writes safely against races—for example using a serialized session coordinator, transactions, or commit-time guards. Checking once and then awaiting another operation before writing can still race.

**Never rely solely on request cancellation.** Cancellation may arrive after response processing, SDKs have independent callbacks, or workers may be mid-write. Combine cancellation with generation guards and account-partitioned storage.

### 7.2. Background Tasks and Offline Queues

Sources to audit:

- Android WorkManager / Foreground Services, periodic work, download managers, running coroutines.
- iOS BackgroundTasks, background URLSessions, operation queues, lingering Combine/async tasks.
- Push callbacks, sockets, SSE, WebSockets, and database observers.
- Retry queues, photo uploads, sync schedules, cache prefetchers, analytics or crash breadcrumb senders.

On logout, **cancel tasks scoped to that account** and block late callbacks. In multi-account apps, calling `cancelAllWork()` or wiping app-wide caches disrupts other users; prefer **account-scoped job tags and storage namespaces**.

## 8. Android: Storage Locations and Required Cleanup

Android offers diverse storage options. API names below are directional; real designs depend on Android versions, libraries, and app permissions.

### 8.1. Android Handling Table

| Component | Examples | Handling Approach |
|---|---|---|
| In-memory state / ViewModels | Profile info in `StateFlow`, ViewModels, singletons | Set logged-out state, cancel account scope, clear state and references |
| SharedPreferences / DataStore | Last email, session metadata, account settings | Remove account-scoped keys; retain global non-sensitive prefs if suitable |
| Keystore / credential store | Encryption keys, OS-key-protected secrets | Delete exact alias/entry and encrypted material tied to account; do not wipe app-wide keys if other users remain |
| Room / SQLite | Offline records, search history, transactions | Delete account rows or per-account DB; close connections, handle WAL, temp files |
| App-private files / caches | Profile photos, attachments, drafts | Delete files under account namespace, including inventoried temp folders |
| WebView / CookieManager | Web sessions, localStorage in embedded pages | Clear scoped cookies and site storage; note cookies may share across WebViews |
| WorkManager | Background sync, upload retries | Cancel jobs by account tag/unique name; re-check state inside workers |
| NotificationManager | Old notification content on device | Cancel account notifications; use IDs/tags to avoid affecting other accounts |
| External / shared storage | App-exported files in Downloads/media | Clean within granted permissions; never assume authority to delete user-saved/shared files |
| Auto Backup / device transfer | OS-restored app data copies | Exclude sensitive data appropriately; review backup/restore config and login state |

### 8.2. Kotlin Example: Cleaning an Account Storage Scope

This example illustrates a **local cleanup function**. `cancelAccountWork`, `deleteAccountCredentials`, and `closeAndDeleteAccountDatabase` are app-implemented interfaces placed within the product's session architecture.

```kotlin
suspend fun clearAccountData(
    accountId: String,
    work: AccountWorkManager,
    credentials: AccountCredentialStore,
    database: AccountDatabaseManager,
    files: AccountFileStore,
    notifications: AccountNotificationStore,
) {
    // Coordinator must mark this account logged out
    // before calling this function to block late requests.
    work.cancelAccountWork(accountId)

    // Close DB connections and stop stale writers before deleting.
    database.closeAndDeleteAccountDatabase(accountId)

    // Delete only files/caches inside this account's namespace.
    files.deleteAccountFilesAndCache(accountId)

    // Delete credentials/keys after using them for needed operations.
    credentials.deleteAccountCredentials(accountId)

    notifications.cancelForAccount(accountId)
}
```

**This is an orchestration pattern, not standalone runnable code:** interface signatures must be defined by the app. Callers must handle per-step errors and verify postconditions; if a step fails, never restore logged-in state or ignore leftover data.

**Note on SharedPreferences:** `edit().clear()` is appropriate only if that preferences file belongs exclusively to the account being deleted. If shared, delete exact keys/namespaces. With DataStore, update transactionally and ensure other workers do not re-write data.

**Note on databases:** never delete SQLite files while connections/coroutines are still writing; close connections cleanly using library-supported methods. If multiple accounts share one database, never delete the entire DB file when logging out a single account.

### 8.3. Backup and Restore on Android

OSes may back up/restore app data depending on device config and conditions. Storing tokens or sensitive DBs in backed-up areas allows data to return upon reinstall or device migration.

Ensure you:

- Review **backup / data extraction rules** across supported Android versions.
- Never back up reusable credentials or sensitive session data merely because they sit in default `SharedPreferences` or DB folders.
- Verify encryption mechanisms and keys remain valid post-restore; never rely on arbitrary key recovery.
- On launch after restore, check server session status and **never auto-open sensitive data** without re-authentication.
- Test logout followed by backup/restore, and restoring a backup taken **before logout**: restored data must not be reused improperly.

**Do not rely solely on deleting files on the original device**; older backups may persist per platform policy.

## 9. iOS/iPadOS: Keychain, UserDefaults, Files, and WebKit

### 9.1. Components to Audit

| Component | Data That May Reside There | Handling Approach |
|---|---|---|
| Keychain | Refresh tokens, credentials, symmetric/shared keys | Delete exact items by service/account/access group on logout |
| UserDefaults | Settings, recent account IDs, session state | Remove account-linked keys; keep tokens out of UserDefaults |
| Core Data / SwiftData / SQLite | Offline content, synced rows, profiles | Delete records/stores per account; clear contexts and caches |
| Documents / Library / Caches / tmp | Downloads, thumbnails, temp data | Delete account copies; inspect exported files |
| URLCache / custom image caches | Cached responses, images, or payloads | Purge account-specific caches or enforce partitioned keys |
| WKWebView / WKWebsiteDataStore | Cookies, LocalStorage, IndexedDB from embedded pages | Clear corresponding website data; distinguish persistent vs. nonpersistent stores |
| Background URLSession / BGTaskScheduler | Downloads/uploads and background tasks | Cancel/disable per session; block late callbacks |
| UserNotifications | Old notification content, badges | Cancel delivered/pending notifications linked to account |
| Shared containers / App Groups | Data shared with widgets/extensions | Clean shared data and keys in scope; sync extensions |
| Backup / restore | App data snapshots and certain items per system behavior | Review policies, encryption, restore behavior, and auth state |

**Especially for Keychain:** Keychain items can have a different lifecycle from app sandbox files; never assume "uninstalling and reinstalling always wipes tokens". Apps must explicitly delete items on logout and handle restore/reinstall securely.

### 9.2. Swift: Scoped Keychain Item Deletion

This Swift sample uses `Security.framework`, showing deletion of a `kSecClassGenericPassword` item matching a known service and account:

```swift
import Security

func deleteRefreshToken(accountKey: String) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.app.refresh-token",
        kSecAttrAccount as String: accountKey
    ]

    let status = SecItemDelete(query as CFDictionary)
    if status != errSecSuccess && status != errSecItemNotFound {
        throw NSError(
            domain: NSOSStatusErrorDomain,
            code: Int(status),
            userInfo: nil
        )
    }
}
```

**Limitations:** deletes only items matching the query; does not clear in-memory access tokens, other SDK credentials, files encrypted with other keys, or server sessions. Check **Keychain access groups** if the app and extensions share credentials. Never wipe the whole Keychain if multiple accounts or purposes are supported.

### 9.3. WebView Data on iOS

`WKWebView` stores cookies and website data independently of the app's Keychain. Apps combining native login and web login may need to log out **both contexts**.

When clearing `WKWebsiteDataStore`, identify:

- Which origins host login pages or account data.
- Which cookies are session cookies vs. functional cookies.
- Whether the store is persistent or nonpersistent.
- Which WebViews/extensions share the store.
- Whether wiping all website data breaks another account's session or legitimate functionality.

**SSO:** logging out of the app does not automatically log out of system browser sessions or external identity providers. If federated end-session is required, run the provider's supported flow and accurately describe logout scope to users.

## 10. Photos, Documents, Notifications, and Data Outside the Main Database

### 10.1. Downloaded Photos and Files

Sensitive data can appear in:

- Profile photos and thumbnails downloaded and cached by UI image libraries.
- PDF invoices, document photos, or downloaded attachments.
- Pending upload drafts and resized/converted files in temp directories.
- Files shared to other apps or saved by the user to Downloads/Photos.
- Files stored by SDKs or WebViews inside their own directories.

**Sound design:** namespace files by account, e.g., `private/account-A/documents/` instead of `private/recent/`; use secure storage APIs, encrypt when appropriate, and enforce clear TTLs. Clean the exact namespace on logout to avoid deleting Account B's files.

If the user explicitly shared a file to another app or user-managed folder, the app usually **cannot guarantee recalling every copy**. Communicate clearly and avoid claiming "all data has been erased from the device" without proving that scope.

### 10.2. Notifications and Push Tokens

Push tokens like APNs/FCM typically identify the **app/device notification destination**, not user login credentials. Distinguish:

1. **Displayed notifications:** remove/cancel notifications holding the logged-out account's info.
2. **Server registration:** unbind Account A from the device's push target so A's data is not pushed after logout.
3. **Pending sends:** manage queued push events, delays, and responses; canceling local notifications alone cannot stop server pushes.
4. **Multiple accounts:** if B keeps using the app on the same device, do not delete the app's push token globally; update account–device mappings per design.

A notification reading "You just received lab results..." can leak info on the lock screen **even after app logout** if prior alerts were not canceled or the backend keeps sending new ones. Prefer **minimal push content** and require re-authentication before opening details.

### 10.3. Recent Apps, Screenshots, and Keyboards

Logout may wipe in-app data, yet a recent-apps task switcher snapshot might still show the old screen in some contexts. Apps need privacy overlay screens, snapshot/blur policies on backgrounding, and must hide data before transitioning to logged-out states.

Apps cannot automatically delete:

- Screenshots users actively captured and saved to their gallery.
- Content users copied into other apps.
- Keyboard, autofill, or clipboard data managed by the OS or external apps outside app control.
- Files already shared to third parties.

**Minimize exposure upfront** and be transparent about control limits.

## 11. Designing Storage to Make Deletion Feasible

If multiple accounts' data mixes inside one database, cache, or uncategorized filenames, logout becomes error-prone and misses items. Deletability must be designed **when building storage flows**, not postponed until logout is wired up.

### 11.1. Partitioning by Account

Reference layout:

```text
private-app-storage/
  device-preferences/
    theme.json
  accounts/
    account-A/
      local-db/
      attachments/
      image-cache/
    account-B/
      local-db/
      attachments/
      image-cache/
```

**Never use unvalidated user IDs directly as filesystem paths.** Map folder names to safe internal identifiers with controlled lookups to avoid path traversal or collisions. If the app supports only one account at a time, still tag cache metadata with the session so it is never reused by the next account.

### 11.2. Data Encryption and Key Destruction

For sensitive local data, encrypt using **per-account keys** stored/wrapped in platform security mechanisms. On logout:

1. Block access and stop background tasks.
2. Delete account files/caches/databases or render them inaccessible.
3. Destroy keys capable of decrypting related data when appropriate.
4. Ensure no usable key copies remain in memory, backups, extensions, or servers that would defeat key destruction.
5. Test restore/reinstall and designed recovery paths.

**Crypto-erasure** (key destruction) renders encrypted data unreadable with the destroyed key, yet only when **every remaining copy is properly encrypted and no alternate key exists**. It does not erase plaintext in temp files, screenshots, logs, or exported documents.

**Standard file deletion** does not guarantee every byte on flash storage or backups is overwritten and unrecoverable forensically. Never promise "permanent physical erasure everywhere" unless the organization enforces verifiable mechanisms.

### 11.3. Separating Shared Caches From Private Caches

HTTP or image caches may key purely on URL. If two accounts both call `/users/me/avatar` and the library keys by URL, B may see A's photo after switching accounts.

Solutions include:

- Avoid caching sensitive payloads unnecessarily.
- Safely include an **account/session namespace** in cache keys.
- Never share caches across principals with differing privileges.
- Purge relevant caches on logout or account switch.
- Audit response headers, SDKs, browser caches, and CDNs for private content.

Keep raw access tokens, emails, or ID numbers out of cache keys and logs.

## 12. Multi-Account, Shared Devices, and Remote Logout

### 12.1. When Apps Support Multiple Accounts

Some apps let A and B stay signed in and switch quickly. Clearly separate two actions:

- **Logout A:** purge only A's credentials/data and invalidate A's session; preserve B if supported.
- **Remove all accounts:** wipe all account-scoped data and corresponding credentials within requested scope.

Designs must control account switching when:

- A's request returns after B was selected.
- Analytics/crash SDKs have not reset A's `userId`.
- B's push arrives while A's screen is still open, or A's push arrives post-logout.
- Shared cache keys expose A's docs/photos to B.
- Widgets, notifications, and app extensions still show the previous user's content.

### 12.2. Shared Devices and Kiosks

On shared devices, logout should return UI to a **screen showing zero previous-user data**. Re-evaluate "remember last username": convenient on personal devices, yet identity-exposing on shared ones.

With biometric app lock, **locking the app screen is not logout**. Biometrics may simply unlock an active valid session. Design and label **app lock**, **logout**, and **delete account data** separately.

### 12.3. Remote Logout

If the server revokes a session from another device, the next session check or push/real-time signal triggers local cleanup. Handle **offline** devices: cached data may remain on the phone until the app learns of revocation or local expiry hits. For high-risk data, require re-authentication after an offline window and restrict offline access.

## 13. Server-Side Data, Partners, and Data Subject Rights

Cleanup on logout addresses only **one part of the data lifecycle**. Backends may still retain profiles, orders, support records, logs, analytics, and backups under valid purposes.

| Question | Decision to Clarify |
|---|---|
| Which data stays on-device vs. server? | Data inventory, copy locations, retention limits, and ownership |
| Which sessions does logout revoke? | Current session, all devices, or app credentials only |
| Does it deactivate account push bindings? | Device–account mappings and outbound queues |
| Do analytics/chat SDKs identify users? | Reset/logout identity, verify next account |
| What if the user wants full account deletion? | Separate data subject rights workflow, identity verification, retention/deletion bases, vendor handling |
| How are backups handled? | Backup retention, restore conditions, preventing data re-exposure |
| Is a privacy impact assessment needed? | Depends on sensitivity, scale, technology, risk, and applicable law |

**Transparency:** the "Logout" button should state its exact scope, e.g., "End session on this device". If users want to **delete data from the system**, provide the appropriate request path and info on data subject rights per applicable policy/law.

**Never retain copies for convenience:** logout logs, crash reports, and anti-fraud systems must **minimize** fields, restrict access, and enforce clear retention. Never log refresh tokens or sensitive payloads to "debug logout failures".

## 14. Designing Error Handling and Consistency

Multi-step logout flows can partially fail—e.g., server revoked yet local file deletion failed; or local wiped while network was unavailable.

### 14.1. Handling Matrix

| Scenario | Priority Action | What Not to Do |
|---|---|---|
| Server revoke succeeds, local wipe fails | Keep logged-out state, block data access, run safe retry/remediation, log error | Re-login to "return to a clean state" |
| Server revoke fails (offline), local wipe succeeds | Complete local logout and state server limits accurately; rely on short tokens/revocation policies | Hold refresh token in cache indefinitely waiting |
| Old worker finishes post-logout | Check generation and discard result; block writes and clean if needed | Write into shared DB or new session's UI |
| Delete A's data while B is active | Isolate account namespaces and avoid touching B | Wipe all files/prefs/cookies indiscriminately |
| App killed mid-cleanup | Relaunch in unauthenticated state, resume missing cleanup via non-secret state markers | Use old credentials to auto-restore session |
| SDK lacks clean identity reset | Disable/re-init via supported APIs or replace SDK/design; audit network traffic | Claim ID is deleted while SDK keeps sending old ID |

### 14.2. Resumable Cleanup After Crash

Design a **recoverable logout state**:

```text
state = LOGGING_OUT
sessionGeneration = newGeneration
activeAccount = NONE

cancelAccountOperations()
attemptServerRevocationIfPossible()
wipeAccountLocalData()
verifyLocalPostconditions()

if allLocalPostconditionsPass:
    state = SIGNED_OUT
else:
    state = LOGOUT_CLEANUP_REQUIRED
    blockSensitiveAccountAccess()
    retryOrEscalateCleanup()
```

"Cleanup required" state must use **non-credential metadata** and never provide a path back into the old session. On app launch, this state forces cleanup completion before permitting access to areas containing sensitive data.

**Idempotency:** deleting an already-deleted file or revoking an already-revoked session must succeed gracefully without breaking the flow; design cleanly for retries and crashes.

## 15. Testing: Proving Data Does Not Leak Post-Logout

Do not just verify "the login screen appeared". Test **every data source and race condition**.

### 15.1. Test Matrix

| Scenario | Expectation |
|---|---|
| Login, load profile/photos/files, then logout | No old user data shown on relaunch, back navigation, or cache inspection |
| Kill app mid-logout and reopen | App starts unauthenticated or resumes cleanup; never re-enters old session |
| Go offline before logout | UI and local data cleared; accurate notice about server revocation limits |
| Data request returns after logout | Old-session data is not saved to DB/cache/UI |
| Background upload/download running | Tasks canceled/isolated; contents not restored post-logout |
| Logout A then login B | None of A's profiles, photos, alerts, SDK identity, caches, or data appear in B |
| Switch accounts multiple times | No reuse of wrong account's credentials or repository state |
| Server revocation succeeds | Revoked credentials fail API calls per contract |
| Token still cached in HTTP interceptor | Client cannot silently re-auth or retry for old session |
| WebView holds web session | Old WebView session no longer usable within logout scope |
| Pushes from old account | No sensitive A content shown after unbinding server mapping; check queued pushes |
| Downloaded files, exports, thumbnails | App-area files and caches for A deleted; note limits for externally shared files |
| Backup/restore and reinstall | Logged-out session data does not unexpectedly restore |
| Shared device | Recent apps, notifications, and reopened pages reveal no prior user info |
| One cleanup step fails | Safe blocked state and error path; no false success report |

### 15.2. Concurrency Testing (*Race Test*)

Pseudocode to verify late-arriving responses:

```text
given account A logged in
and API /orders(A) is paused before responding

start fetching /orders(A)
logout A and finish local cleanup
login B
release paused /orders(A) response

assert currentAccount == B
assert ordersShownOnScreen do not contain A
assert accountStore(B) contains no data from A
assert no accountStore(A) was recreated
```

Additional tests: let responses arrive **exactly** while the DB is closing or deleting, and let old workers run post-logout. Use test accounts and synthetic data; never put active credentials in test logs.

### 15.3. Lifecycle Privacy Tests

- Diff local data inventories before/after logout across app versions.
- Inspect SDKs and traffic: do analytics/crash/support still emit A's ID after B signs in?
- Test backup and restore using a backup taken **before logout**, since post-logout storage may look clean while older backups retain data.
- Inspect displayed notifications and queued server pushes.
- Test remote logout and session expiry during offline periods.
- Reconcile results against the **data inventory** and retention limits; document justified exceptions.

To assess deletion on flash storage, never infer from a zero-row SQLite query that bytes were erased from all snapshots, WAL files, or backups. Evaluate deletion and encryption against your chosen threat model.

## 16. Practical Scenario: Healthcare App on a Family Tablet

**Context:** an app displays clinic appointments and lab results. Two family members share one tablet. The app uses email login, displays PDFs, caches photos, and pushes appointment alerts.

**Initial design:** the Logout button merely clears `isLoggedIn=true`. The API client keeps the refresh token; PDFs live in `documents/recent/`; notifications carry detailed text. After Account A logs out, Person B logs in and can open A's PDF under "recent".

**Improvements:**

1. Identify sensitive data needing protection and who may use the device.
2. Use OS-protected credential storage and server session revocation; keep tokens out of ordinary preferences.
3. Partition databases, files, and image caches by account; restrict offline data if unneeded.
4. On logout, lock UI, cancel background tasks, reset state, revoke session where possible, and delete account tokens, offline data, and files/thumbnails.
5. Unbind A's push mapping on the server and cancel local notifications; minimize sensitive lock screen content.
6. Prevent A's callbacks from writing into B's repository; ensure logout remains safe offline or if killed.
7. Test account switching, backup restores, and late responses.
8. Explain in UI that logout ends the session and clears local copies per policy; requesting server medical record deletion is a separate legally governed workflow.

**Expected outcome:** A's data becomes inaccessible via the app when B uses the tablet; the system can still retain medical records server-side under valid bases with separate authorization and lifecycle controls.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Hiding the profile screen means logged out." | Tokens, caches, DBs, files, and workers can keep operating. |
| "Deleting the access token is enough." | Refresh tokens, server sessions, WebViews, and SDKs may still hold access. |
| "Logout means deleting server records." | Logout, session revocation, and data erasure rights are distinct workflows. |
| "Just cancel in-flight requests." | Callbacks can arrive late; session generation guards are needed at write points. |
| "Deleting a file makes it physically unrecoverable." | Flash storage, snapshots, and backups behave differently; encryption and key destruction matter. |
| "Uninstalling always deletes all Keychain/backups." | Keychain and backup lifecycles differ from app sandboxes; test on real devices. |
| "Logout always wipes the entire app's data." | Multi-account apps must delete per-scope to avoid disrupting other accounts. |
| "Clearing local notifications stops pushes." | Server push bindings must be updated and queued pushes accounted for. |
| "Offline logout always revokes on the server immediately." | Offline may guarantee local logout only; report status accurately and bound risk. |
| "Deleting the main DB erases all info." | Thumbnails, exports, logs, SDKs, WebViews, App Groups, caches, and backups also need review. |

## 18. Pre-Release Checklist

- [ ] Defined the meaning and **scope** of Logout: current device vs. all devices.
- [ ] Inventoried data across memory, secure storage, DBs, files, caches, WebViews, SDKs, push, and backups.
- [ ] Separated `account-scoped`, `session-scoped`, and `device-scoped` data; namespaced to prevent cross-account mixing.
- [ ] UI locks out sensitive data **immediately when logout begins**.
- [ ] Refresh tokens/sessions/related credentials are revoked/deleted per design; server rejects revoked sessions.
- [ ] Background workers, streams, queues, callbacks, and stale requests cannot re-write prior session data.
- [ ] Account-specific offline data, attachments, thumbnails, and caches are deleted/restricted.
- [ ] WebView, SSO, and relevant SDKs log out/reset properly; none of A's IDs leak into B.
- [ ] Server push registrations and notifications carrying logged-out account data are handled.
- [ ] App stays safe when offline, killed mid-flow, failing deletion steps, or receiving stale events post-logout.
- [ ] Backup/restore, device switching, reinstall, and extension data tested against threat model.
- [ ] Server data and subject rights are governed independently from local logout.
- [ ] Notices, choices, retention, and privacy impact assessments reviewed per processing purpose.
- [ ] Automated tests or evidenced checks cover critical data paths; defects tracked to fix.

## 19. Self-Check

**Q1.** An Android app logs out using `prefs.edit().remove("access_token")`, yet the refresh token remains in a Keystore-backed store. What can happen?

**Hint:** The app or SDK can mint new access tokens and re-authenticate. Revoke sessions appropriately and delete all related credentials from protected stores.

**Q2.** After logging out A and logging in B, a `GET /profile(A)` callback returns and updates B's screen. What defense is missing?

**Hint:** Block stale-session results using a generation/epoch guard, partition data by account, validate safely at write points, and cancel requests/workers where possible.

**Q3.** Why is deleting the SQLite file insufficient to claim "all personal data has been removed from the device"?

**Hint:** Caches, WAL files, temp files, photos, WebViews, notifications, backups, exports, and SDK stores may remain. Physical recoverability on flash also depends on storage and encryption.

**Q4.** A user logs out while offline. Should the app keep the refresh token to wait for connectivity and revoke later?

**Hint:** Not by default. End the local session, delete credentials securely, and bound unrevoked token risk using short lifetimes/backend controls. Retaining secrets for retries requires strict scrutiny.

**Q5.** An app has both A and B signed in; logging out A calls a function wiping all app data. What goes wrong?

**Hint:** It deletes B's valid data and breaks B's session. Use account namespaces and scoped deletion. If the product intentionally supports only one account, define logout scope clearly.

**Q6.** Local notifications are cleared, yet the server still maps the push token to A. When B uses the device, what can happen?

**Hint:** The device keeps receiving pushes intended for A, risking exposure. Unbind account–device mappings and govern queued notifications.

**Q7.** After logging out, a user requests deletion of their account and medical history on the server. Can a logout confirmation serve as proof the deletion request was fulfilled?

**Hint:** No. A separate data subject rights verification and fulfillment workflow is needed, assessing valid retention bases, recipient data, and copies per applicable law.

### Core Takeaways

**Deleting data on logout** is an app-wide session and data management flow: **block access immediately, stop stale tasks, revoke server authority when possible, purge account-scoped credentials and local copies, prevent data resurrection, and verify outcomes**. On-device logout is part of Privacy by Design—related to, yet **distinct from**, personal data erasure rights across the system. Implementation quality is measured by ensuring **the next user cannot see prior-session data and the system handles every storage, transmission, recovery, and sharing path properly**.
