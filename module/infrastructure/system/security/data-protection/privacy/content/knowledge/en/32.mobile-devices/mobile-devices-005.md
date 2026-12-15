# Offline Synchronization and Temporary Data on Mobile Apps: Privacy-Preserving Design

## 1. The Problem: Keeping Apps Functional Without Connectivity

A delivery app must display destination lists when couriers pass through dead zones. The app records delivery completion locally on the device and syncs once connectivity returns. This is a reasonable usability requirement. However, if all customer data, addresses, phone numbers, delivery photos, and order histories are downloaded and retained indefinitely, the app creates a personal data repository outside the central server.

**Offline synchronization** is a mechanism allowing users to read or modify a local dataset while temporarily disconnected, then exchange valid changes with the server. **Temporary data** is information created, downloaded, copied, or processed briefly to serve an action—such as unsent captured photos, extracted files, form drafts, cached API responses, and upload queues.

These two categories often overlap: a photo intended to be held temporarily for a few minutes can sit in an outbox for days if uploads fail. Thus, labeling something "temporary" is not enough; you must design **why it is stored, where it lives, retention limits, read permissions, sync logic, and deletion**.

Within the `SECURITY_DATA_PROTECTION_PRIVACY` module, this lesson places offline sync and temporary storage across the entire personal data lifecycle: purpose specification, data minimization, transparent notice, Privacy by Design, sharing management, retention, deletion, data subject rights, and privacy impact assessment.

### Learning Objectives

After this lesson, learners will be able to:

1. Classify which data may be stored offline versus which should exist only in memory or temporary files.
2. Design local stores, outboxes, incremental sync, and safe conflict resolution.
3. Assess risks from lost devices, account switching, revoked permissions, backup restores, or prolonged offline periods.
4. Establish retention limits, appropriate encryption, authorization, and temporary data cleanup workflows.
5. Prevent deleted or revoked data from being resurrected via caches and delayed sync mutations.
6. Build a functional, privacy, and security test matrix for offline experiences.

## 2. Offline-First Architecture Model

**Offline-first** is a design approach enabling key operations to work locally during unstable connectivity. It does not mean the server surrenders authority over identity, access control, transaction validity, or data retention policies.

A typical model contains:

- **UI and business application:** renders current state and records user actions.
- **Local store:** database or files within app storage containing only data needed for approved offline tasks.
- **Outbox:** queue of user-created mutations not yet acknowledged by the server.
- **Sync engine:** process detecting connectivity, verifying sessions and policies, sending mutations, pulling updates, and resolving conflicts.
- **API/Sync service:** endpoint enforcing authentication, object- and field-level authorization, version checks, idempotency, and deletion states.
- **Server-side source of truth:** ultimate authority for critical business states, access rights, permission revocation, and data deletion.
- **Lifecycle governance:** retention limits, auditing, data deletion, subject requests, and handling inactive devices.

```mermaid
flowchart TD
    U[User on device] --> UI[Mobile App]
    UI <--> LS[(Protected Local Store)]
    UI --> O[(Unsynced Mutations Outbox)]
    UI --> N
    N{Network and session valid?} -->|No| W[Hold pending state, apply TTL]
    N -->|Yes| E[Sync engine]
    O --> E
    E <--> API[Sync API: auth, authz, version check]
    API <--> S[(Server Data)]
    API --> P[Revocation, deletion, retention rules]
    E --> LS
    P --> E
    LS --> C[Cleanup: expiry, account switch, logout]
```

This diagram is logical. In production, authentication and authorization checks must execute on **every API call**; never treat a "previously logged in" flag in the local store as proof the user still holds server permissions.

### Three States to Distinguish

| State | What the App Knows | Appropriate Behavior |
| --- | --- | --- |
| Online, valid session | Can verify permissions and pull fresh state from server | Sync within granted scope, minimizing data |
| Offline, local access within permitted window | Knows only last-verified permissions and cached data may be stale | Allow pre-designed offline tasks, clearly mark pending status |
| Offline past expiry or known revocation | Cannot verify current rights or received denial signal | Lock feature / hide or purge data per policy; require connection to re-verify |

Valid offline windows must match sensitivity and task needs. For sensitive data, offline reading may be disallowed entirely or require re-authentication upon reconnect. Exact durations are risk-based decisions; no single cutoff fits all apps.

## 3. Classify Data Before Permitting Offline Storage

Not all info shown online needs to persist offline. Product teams must identify **which tasks must complete offline** and classify each data field.

| Data Type | Examples | Initial Approach |
| --- | --- | --- |
| Low-sensitivity UI data | Language, layout, error code catalogs | Cache as needed with appropriate lifecycle |
| Business data required for offline work | Task ID, today's assigned delivery stops, processing status | Download only strictly needed scope; cap record count and retention |
| Direct personal data | Name, phone number, address, profile photo | Store only if required by offline task; prioritize reduced granularity |
| High-sensitivity data | Medical records, detailed financials, ID documents | Assess separately; restrict or disable offline if controls cannot be guaranteed |
| Auth secrets | Passwords, refresh tokens, private keys | Keep out of ordinary DBs/caches; manage via dedicated secret stores |
| Temp files, photos, drafts | Unuploaded photos, attachments, form drafts | Minimal storage, short lifetime, cleanup routines |
| Telemetry, crash reports | Stack traces, request IDs, screen names | Exclude PII/secrets beyond assessed need; separate TTL and access controls |

**Data minimization precedes secure storage:** if a feature only needs a task ID and status, do not download full customer profiles "just in case". An encrypted yet unnecessary copy still introduces retention, access, and deletion risks.

### Example: Data for Delivery Couriers

Inappropriate design: the app downloads all orders across the entire region for 30 days—including full names, phone numbers, notes, addresses, ID photos, and complaint histories.

Bounded design: download **orders assigned to the current shift**, containing order ID, drop-off location, and required contact details; fetch extra data only when task reality demands it, scoped by staff and zone, expiring automatically per policy. Info unneeded for delivery never enters the local store.

## 4. Lifecycle of Offline and Temporary Data

Personal data often passes through more layers than developers see on the main UI:

```mermaid
sequenceDiagram
    actor U as User
    participant A as App
    participant L as Local store / temp files
    participant Q as Outbox
    participant S as Sync API
    U->>A: Enter status or capture photo
    A->>L: Save minimal time-limited data
    A->>Q: Create sync operation and idempotency key
    Note over Q: Unconfirmed, possibly offline
    Q->>S: Send when online with valid session
    S->>S: Authenticate, authorize, check version
    S-->>Q: Result/version, or conflict error
    Q->>L: Apply confirmed result
    L->>L: Delete temp files/unneeded copies
    S-->>A: Revocation or scope change command
    A->>L: Purge/lock out-of-scope data
```

Three requirements emerge from this diagram:

1. **UI success does not equal server confirmation.** While offline, UI must distinguish "saved on device" from "synced".
2. **Outbox data also needs expiry and protection.** A failed photo upload can linger indefinitely without expiration rules.
3. **Cleanup must happen at multiple triggers:** after upload success, on task cancel, on expiry, on logout/account switch, and upon server revocation events.

## 5. Local Storage: Choosing Appropriate Locations and Encryption

Mobile storage options differ in characteristics. Never consider "inside the app directory" complete protection.

| Storage Area | Used For | Risks to Consider |
| --- | --- | --- |
| Process memory | Short-lived processing data | Persists until overwritten; crash dumps/snapshots can copy memory |
| Local database | Structured offline data, states, and outbox | Some local DBMS do not encrypt by default; manage backups and access |
| App-private files | Photos, forms, temp docs | Can be backed up, shared, copied, or orphaned after errors |
| Keychain / Keystore-backed storage | Keys and credentials per platform capability | Requires accurate access flags, device lock, and backup/restore policies |
| System / SDK caches | Thumbnails, network, WebView, third-party libs | Lifetimes and purge mechanisms may differ from local database |
| Shared storage / Downloads | Files actively exported by users | Easily accessed by other apps or forwarded; unsuitable as default temp store |

### Foundational Principles

- Use **app sandbox** and minimal file permissions. Grant external storage/sharing access only when strictly needed.
- Encrypt sensitive stored data using vetted mechanisms. **Standard SQLite does not auto-encrypt the entire database**; integrate appropriate encryption if DB contents need protection.
- Store encryption keys in OS-supported key facilities; avoid placing keys directly in code, configs, or logs.
- Partition data scope by account/tenant. A device signed into multiple accounts must never share identity-blind cache tables.
- Exclude sensitive data not needing recovery from backups; configure backups by data class and analyzed recovery needs.
- Never assume data is inaccessible on rooted/jailbroken or compromised devices. Encryption, screen locks, and OS policies reduce rather than eliminate risk.

### Android and iOS: Points to Verify

**Android:** use Android Keystore for keys per platform capabilities; isolate files in app-private storage, govern Auto Backup / data extraction rules, and keep restricted data out of shared storage. When using encrypted databases, select, integrate, and test appropriate libraries; never assume every Room app has an encrypted DB.

**iOS/iPadOS:** use Keychain for appropriate secrets and Data Protection / file protection for sensitive files; review access attributes while locked, backup protections, and mark unneeded caches as excluded from backup. Never assume all files inside the app container share identical protection or backup policies.

Exact choices depend on purpose, background access needs, supported OS versions, and sensitivity. Security API names and behavior vary by OS version, so verify platform docs during implementation.

## 6. Temporary Data: "Temporary" Must Have Expiry, Scope, and Deletion Points

Apps generate temp data not directly managed by business layers. These copies are frequently missed in inventories:

| Where Temp Data Arises | Examples | Required Controls |
| --- | --- | --- |
| Form drafts | Half-edited addresses, notes, contact info | Store only fields needed for recovery; TTL, delete on submit/cancel or logout |
| Upload files | Photos, signatures, scans | Store in protected private area; delete after processing ack or expiry |
| Intermediate files | Compressed/extracted archives, transcoded images | Clean via `finally` or cleanup job; handle abrupt app kills |
| Image / thumbnail caches | Avatars, proof-of-delivery photos | Define cacheable types; cap size, lifetime, and backups |
| HTTP cache / WebView | API payloads, authenticated HTML | Appropriate cache policies; purge session data and personal content when needed |
| Clipboard, share sheet | Copied addresses, codes, or links | Avoid auto-writing clipboard; disclose exports/shares; do not treat as app-private store |
| Notifications, app switcher preview | Alert lines, recent screen snapshot | Minimize lock screen detail; obscure sensitive screens on background if appropriate |
| Crash / analytics / debug | Payloads inadvertently captured on error | Strip sensitive data before emitting; govern SDKs, retention, and sharing |
| Outbox and retry queues | Unsent or unacknowledged requests | Encrypt, verify session/authz, set expiry, and purge on ack |

**Never place sensitive data in default OS temp directories without understanding backup, sharing, and cleanup policies.** Successful operations need cleanup steps; failed operations or app crashes also need cleanup on next launch or via background jobs where permitted.

### Temp File Handling Pattern With Cleanup

```text
upload_attachment(authorized_task, source_file):
    assert task_is_allowed_for_current_account(authorized_task)
    temp_path = create_private_protected_temp_file()
    try:
        convert_to_approved_format(source_file, temp_path)
        strip_unnecessary_metadata(temp_path)
        validate_size_and_content_type(temp_path)
        response = upload_with_authenticated_scoped_request(temp_path)
        require_server_confirmation(response)
        return response.attachment_ref
    finally:
        best_effort_remove_temp_file(temp_path)
        schedule_cleanup_of_orphaned_files()
```

This is pseudocode, not a production library. File deletion is **best effort**: the process may be killed before `finally` runs; unlinking a filename does not guarantee physical erasure of all blocks on flash memory or backups. Stronger mitigations combine proper encryption, avoiding unneeded copies, storage isolation, and periodic sweeping/cleanup jobs.

## 7. Designing Offline Scope and Retention Limits

Before downloading data, define:

1. **Who:** logged-in user, account, or assigned worker; multi-tenant apps must enforce tenant boundaries.
2. **What:** records and fields needed to finish offline work.
3. **When:** which shift/workday the data serves; expiration timestamp.
4. **How long:** maximum time the device may continue displaying data without re-verifying?
5. **For what:** viewing, drafting, accepting tasks, or completing operations.
6. **Upon change:** what happens if assignment is canceled, account disabled, user logs out, or a deletion request executes on the server?

Example policy descriptor (time values are illustrative, not universal standards):

```yaml
offline_policy:
  purpose: delivery_shift
  authorized_scope: assigned_deliveries
  allowed_fields:
    - delivery_ref
    - route_stop
    - delivery_status
    - recipient_contact_when_needed
  max_offline_age_hours: 12
  max_local_retention_hours: 24
  clear_on_logout: true
  clear_on_account_switch: true
  exclude_sensitive_cache_from_backup: true
  require_reauthorization_on_reconnect: true
```

Actual policies must be governed by policy management systems and enforced server-side on relevant APIs. A local `max_offline_age_hours` value cannot by itself prove permissions remain valid if the device is tampered with. Sensitive workflows should consider **disallowing offline access** or granting very short offline windows.

## 8. Outbox: Offline Mutation Queue

The outbox records operations unconfirmed by the server. It prevents losing input during outages, yet extends the lifespan of personal data.

Operation states may include:

| State | Meaning | Rule |
| --- | --- | --- |
| `local_pending` | Operation saved locally, unsent | Show "pending sync"; protect local data |
| `sending` | In flight; awaiting final ack | Safely retryable using the same idempotency key |
| `acknowledged` | Server confirmed application | Purge temp payload; keep only minimal metadata if needed |
| `conflict` | Server rejected due to version/rule mismatch | Do not silently overwrite; resolve per policy |
| `rejected` | Unauthorized or invalid data | Do not retry indefinitely; notify and purge/retain draft per policy |
| `expired` | Past send deadline or purpose no longer valid | Do not auto-send upon reconnect; delete per policy |

Outbox items should carry **minimal deltas**, not full object clones. For instance, send only the new delivery status, task ID, and base version being edited; do not bundle full customer profiles in every item.

### Outbox Item Example

```json
{
  "operation_id": "op_6F2J",
  "account_scope": "tenant_42:user_187",
  "entity_type": "delivery",
  "entity_ref": "del_903",
  "action": "set_status",
  "base_version": 8,
  "changes": {
    "status": "delivered"
  },
  "created_at": "2026-11-30T03:00:00Z",
  "expires_at": "2026-11-30T15:00:00Z"
}
```

Data is illustrative. `operation_id` must resist collisions for retries; `account_scope` must bind to current identity and server authorization. Outboxes can contain personal data even as task IDs and statuses; apply encryption, internal authorization, and TTL. For photo or address changes, separately assess temp file storage and metadata.

## 9. Sync Protocol: Send, Receive, Acknowledge, and Retry

A sync engine can follow these steps:

1. Check network state and background execution rules, verifying consent/purpose if required.
2. Verify current account, login session, and offline access window.
3. Send valid outbox operations with unchanged `operation_id` across retries.
4. Server authenticates, enforces object/field authorization, checks version and idempotency; returns only needed results.
5. Client marks `acknowledged` only after receiving and durably persisting server confirmation.
6. Pull authorized server changes via cursor, including deletions/revocations.
7. Apply updates inside a local transaction, then persist checkpoint/cursor.
8. Purge stale data and temp files whose purpose ended.

```mermaid
sequenceDiagram
    participant D as Device
    participant Q as Local outbox
    participant API as Sync API
    participant DB as Server DB

    D->>Q: Create op_6F2J, base_version=8
    Note over D,Q: Offline: shows pending sync
    D->>API: POST mutation, op_6F2J
    API->>API: Authenticate, authorize, check expiry
    API->>DB: Check version, apply once
    DB-->>API: version=9
    API-->>D: acknowledged, version=9
    D->>Q: Mark ack and purge unneeded payload
    D->>API: GET changes with valid cursor
    API-->>D: Records and tombstones in scope
    D->>D: Transaction updating local store and cursor
```

### When Connectivity Drops After Server Execution

The device may miss the response and retry the same operation. If the server already succeeded, a properly managed `operation_id`/idempotency key returns the stored outcome without applying it twice.

Idempotency does not appear automatically merely because the client sends a random string. The server must **persist execution state within an appropriate scope and bind results to the same caller, resource, and payload**. If the same key is reused for a different payload, the server must reject it. Idempotency key retention and outbox TTL must be designed compatibly.

### Backoff and Device Resources

Retries need exponential backoff, jitter, and maximum attempt/age caps. Respect OS background limits, battery, cellular data, and network states. Never loop tightly without signal. Android/iOS background execution does not guarantee exact-time syncing; UX must reflect unsynced state.

## 10. Designing Sync APIs With Data Minimization

Sample batch mutation API (contract illustration, not a mandatory standard):

```http
POST /v1/sync/mutations
Authorization: Bearer <short-lived-access-token>
Content-Type: application/json

{
  "operations": [
    {
      "operation_id": "op_6F2J",
      "entity_ref": "del_903",
      "action": "set_status",
      "base_version": 8,
      "changes": { "status": "delivered" }
    }
  ]
}
```

Response:

```json
{
  "results": [
    {
      "operation_id": "op_6F2J",
      "result": "acknowledged",
      "entity_ref": "del_903",
      "server_version": 9
    }
  ]
}
```

For receiving changes:

```http
GET /v1/sync/changes?cursor=opaque_cursor_72Q&limit=100
Authorization: Bearer <short-lived-access-token>
```

Sample response:

```json
{
  "changes": [
    {
      "entity_ref": "del_903",
      "version": 9,
      "data": {
        "status": "delivered"
      }
    },
    {
      "entity_ref": "del_811",
      "version": 12,
      "deleted": true
    }
  ],
  "next_cursor": "opaque_cursor_72R",
  "has_more": false
}
```

**APIs must determine authorized records from server identity and permissions**, never trusting client-declared `account_scope` or `tenant_id` in query/body. Cursors must be bound appropriately to recipient/scope and integrity-protected; cursors do not replace authentication. Enforce limits on change count, payload size, operation count, allowed fields, and processing time.

An overly stale cursor may no longer be valid due to change-log compaction. The server should signal a **controlled resync** rather than silently dumping unbounded data. When issuing a fresh snapshot, re-evaluate all current permissions; clients must never retain out-of-scope old data merely because a cursor errored.

## 11. Version Sync and Conflict Resolution

Offline mode allows multiple devices to modify a record without seeing each other's actions. Upon reconnect, you cannot always "take the latest by client timestamp" because device clocks can drift or be tampered with.

Example:

- Device A views order version 8 and updates status to `delivered`.
- Device B views version 8 and updates it to `cancelled`.
- B submits first; server advances to version 9.
- A submits later with `base_version=8`.

If the server overwrites blindly, B's decision is lost. Appropriate behavior depends on business rules; typically the server flags a conflict rather than auto-overwriting.

| Strategy | When Appropriate | Risk |
| --- | --- | --- |
| Server wins | Authoritative server data, e.g., permissions, assignments, cancellations | Local changes lost if user is not notified |
| Client wins | Very specific cases allowed by business rules | Can overwrite newer changes or revoked data |
| Last-write-wins | Low-sensitivity data, minor conflicts, controlled clock/ordering | Clock skew errors, lost updates, can resurrect deleted data |
| Compare-and-swap / version check | Critical state, record edited by multiple devices | Requires conflict handling in UI/API |
| Field-level merge | Two independent changes with clear rules | Can produce invalid combined state |
| CRDT / operation-based merge | Collaborative data with carefully designed commutative operators | Complex; unsuitable for all business invariants |
| User resolves conflict | Drafts or info needing user decision | Requires clear UX and avoiding exposing excess data in diff UI |

### Server Version and Authorization Check

```text
apply_mutation(identity, mutation):
    assert valid_session(identity)
    assert policy.allows(identity, mutation.entity_ref, mutation.action)
    assert mutation.not_expired()
    assert allowlisted_fields(mutation.changes)
    prior = idempotency.lookup_scoped(identity, mutation.operation_id)
    if prior exists:
        assert prior.payload_matches(mutation)
        return prior.result
    begin_transaction()
      entity = load_and_lock_authorized_entity(identity, mutation.entity_ref)
      assert entity.not_deleted_and_not_revoked()
      if entity.version != mutation.base_version:
          result = conflict_with_minimal_fields(entity.version)
      else:
          result = apply_business_validated_changes(entity, mutation)
      persist_idempotency_result(identity, mutation.operation_id, result)
    commit_transaction()
    return result
```

This is illustrative pseudocode. Ensuring atomicity between business updates and idempotency records depends on storage architecture; distributed implementations require transactional design, unique constraints, or equivalent mechanisms. Do not store sensitive payload values in audit/idempotency tables longer than needed. When returning a conflict, responses should contain minimal fields needed for resolution and never expose another user's records.

### Special Case: Deleted Data

**Deletion must beat stale sync mutations when policy requires.** If a user deleted a draft or the server canceled an assignment, old offline operations must never silently recreate the record. Server-side versions, tombstones, or rejection rules are required.

## 12. Tombstones, Permission Revocation, and Preventing Data "Resurrection"

A **tombstone** is a marker indicating a record was deleted or became unavailable, telling clients to remove local copies. Example:

```json
{
  "entity_ref": "del_811",
  "version": 12,
  "deleted": true,
  "effective_at": "2026-11-30T03:30:00Z"
}
```

A sync system returning only "currently existing" records can leave long-offline devices holding stale data forever. Tombstones or scoped full-resync/lease mechanisms propagate deletion states so clients do not resurrect data.

### Mandatory Design Points

1. **Deletion ID and version:** identify deletions newer than stale edits.
2. **Tombstone retention window:** long enough to cover valid sync windows, or enforce mandatory resync when devices are too stale.
3. **Revoking assignments / read access:** server must stop serving data immediately upon permission loss, and signal cache cleanup when the device reconnects.
4. **Offline clients:** immediate deletion on a powered-off or disconnected device cannot be guaranteed. Hence offline TTL, encryption, download minimization, and lock mechanisms are essential.
5. **Stale outbox:** upon reconnect, server must reject mutations targeting deleted or unauthorized records; never apply them merely because the client claims creation occurred earlier.
6. **Backup / restore:** when restoring from an old snapshot, reconcile permissions and deletion states before resuming use/sync.

Tombstones are technical records requiring bounded retention and scope. If they contain personal IDs or enable linkage, they also fall under personal data controls.

### Example: Personal Data Deletion Request

A customer submits a valid deletion request and the server processes it within applicable scope. A courier's device may still be offline holding old customer details. The system must:

- Halt server-side access immediately per deletion/revocation decision.
- Block any stale sync mutations from restoring deleted data.
- Deliver tombstones or resync policies when the device reconnects.
- Enforce configured offline read limits to shrink how long data remains visible on-device.
- Document processed scope and real technical limits; never claim all copies are erased while disconnected devices or backups remain outside immediate reach.

Valid exceptions or legal retention duties must be managed through dedicated workflows, never assuming a deletion request justifies wiping legally required evidence.

## 13. Login, Session Expiry, Logout, and Shared Devices

An often-missed risk is **another person holding the same phone or switching accounts on a device**. Designs must bind local data to a specific identity, tenant, and device scope.

### On Logout or Account Switch

- Stop sync processes and never send outbox items using the new account's credentials.
- Revoke or remove session tokens from secret storage per policy.
- Delete local stores, caches, drafts, temp files, and indexes holding old account data within control.
- Clear UI state, sensitive notifications, and data inside SDKs that support reset mechanisms.
- Lock or delete per-account encryption keys if policy uses crypto-erasure.
- Load data for the new permissions only after authenticating and fetching the new scope from the server.

### When Permissions Change While Offline

Clients cannot immediately learn of server-side account deactivation while completely offline. Mitigations include limiting cache age, allowing only approved offline actions, requiring appropriate local auth, and **re-checking on the server upon reconnect**. For highly sensitive data, disallowing offline mode may be the right choice.

### App Lock and Biometric Authentication

PINs or biometrics can guard app launch, yet must be implemented properly using OS-supported mechanisms. Local biometrics do not verify server access rights and do not replace session management. On shared devices, consider session timeouts, auto-lock on backgrounding, and hiding sensitive content from previews.

### Remote Logout and Remote Wipe

Remote wipe commands only execute when the device receives the signal over an active channel. **Immediate erasure cannot be guaranteed on offline, powered-off, or out-of-control devices.** Thus, minimizing stored data, enforcing TTLs, and protecting local keys must already be in place before an incident.

## 14. Backups, Recovery, and Data Lifecycle

Device, user, and enterprise backup mechanisms can retain unexpected copies. For example, an app clears its local DB on logout, yet an older backup still contains the DB and attachments.

Decide per data category:

| Data | Should It Be Backed Up? | Approach |
| --- | --- | --- |
| Cache reloadable from server | Usually no | Exclude from backup; purge on expiry |
| Unconfirmed outbox | May need recovery depending on criticality | Weigh data loss vs. security risk; conditionally store/recover |
| Temp conversion files | No | Proper temp area, exclude from backup, clean after processing |
| Non-sensitive config | Possible | Back up per policy |
| Secret keys / credentials | Do not copy via ordinary file backups | Use platform-supported secure mechanisms |
| Sensitive offline personal data | Only with clear need and controls | Minimize volume, encrypt, assess recovery/revocation/deletion |

**After restore**, the app must never assume restored caches and permissions remain valid. Re-authenticate, verify tenant, lease/cursor, record versions, and revocation status before resuming use. If verification fails, lock restored data until verified or purge per policy.

### Retention and Time-Based Deletion

Schedule cleanup by events and data age:

- Shift end, task completion, or user cancellation.
- Upload acknowledged by server.
- Offline data expiry.
- Account switch, logout, permission revocation.
- App relaunch after crash or interrupted sync session.
- Schema migrations where legacy data is no longer needed.

Cleanup must account for incomplete tasks: purging the outbox too early can lose valid user work; keeping it indefinitely violates retention policies. Design pending states with clear lifetimes, warnings, and responsible error handling.

## 15. Data Paths Outside the Local Database

Not all copies are managed directly by the sync layer. Temporary data inventories must cover:

1. **Photos and documents:** photo albums, file pickers, image editors, thumbnails, shared folders, compression/extraction libs.
2. **Network stack:** HTTP caches, request replay, cookies, WebView storage, and libraries retaining retry payloads.
3. **Background tasks:** background workers/services, delayed job queues, info inside notifications or job histories.
4. **Crashes and observability:** stack traces with request/response bodies, breadcrumbs holding names, form values, or user IDs.
5. **Clipboard and sharing:** data copied to clipboard or passed to other apps; the app loses full control over recipient copies.
6. **OS and backups:** app switcher snapshots, device backups, cloud copies, and data restores.
7. **Third-party SDKs:** analytics, A/B testing, ads, customer support, anti-fraud SDKs collecting or caching independently.

When unnecessary, **do not pass personal data to these components**. If an SDK or file share is required, document purpose, recipients, data types, access rights, retention, and deletion workflows. Hiding UI content is insufficient if previews or crash reports still carry raw data.

## 16. Sync APIs and Privacy: Never Trust the Client

An offline device can generate commands that look valid yet lack authorization by the time they are sent. The server must enforce all controls independently:

| Check | Why Needed |
| --- | --- |
| Identity and session | Reject expired tokens or tokens from another account |
| Tenant, subject, and role | Prevent cross-user/cross-customer access and over-broad reads |
| Record-level authorization | Operate only on currently assigned jobs/orders |
| Field-level authorization | Client cannot inject sensitive fields into payloads |
| Purpose and expiry | Reject data from ended workflows or past TTL |
| Version and deletion state | Prevent overwriting newer changes or resurrecting records |
| Idempotency | Prevent duplicate application on retry |
| Data limits | Prevent bulk scraping, oversized batches, or abnormal attachments |
| Response control | Return minimal results; do not echo unneeded personal data |

Technologies like TLS, certificate validation, short-lived tokens, service-to-service mTLS, or device attestation can assist defense, yet must match the threat model. **Never treat certificate pinning, root detection, or device attestation as absolute guarantees** against compromised devices.

Key principle: **server integrity and authorization must never rely solely on device clocks or client-asserted "created while authorized" flags**. When business rules require accepting pre-authorized offline actions, dedicated cryptographic/scoped/bounded authorization designs must be built and risk-assessed.

## 17. Monitoring Sync and Handling Errors Without Duplicating Personal Data

Operations teams need to know whether sync succeeds, fails, lags, or conflicts. This **does not require logging full payloads**.

Example data-minimized telemetry event:

```json
{
  "event": "mobile_sync_batch",
  "schema_version": 1,
  "operation_count": 5,
  "acknowledged_count": 4,
  "conflict_count": 1,
  "duration_ms": 381,
  "network_category": "wifi",
  "result": "partial_success"
}
```

Limited technical reference IDs may be used to correlate errors, yet never log addresses, photos, draft contents, access tokens, encryption keys, phone numbers, or response bodies in logs/analytics. Stable IDs can still link personal activity, so govern access, retention, and usage scope.

**Do not emit analytics events to "measure sync" when the user opted out of non-essential purposes or policy forbids it.** Technical signals for security/operations may be justified, yet require separate purpose and basis evaluation; never mix with advertising or profiling.

### Categorizing User-Facing Errors

- **Network lost:** "Saved on device, pending sync."
- **Session/permission expired:** "Re-authentication required to continue." Never auto-submit under another session.
- **Conflict:** "Data has changed on the system. Please review."
- **Expired:** "Draft has expired and cannot be sent." Explain clearly and handle data per policy.
- **Validation error:** actionable message without echoing sensitive data to screen or logs.

Avoid letting users believe a transaction is final before server confirmation. Likewise, never put sensitive data into push notifications or lock screens to report sync failures.

## 18. Risk and Control Table

| Scenario | Root Cause | Control |
| --- | --- | --- |
| Lost phone containing customer list | Overly broad cache, unencrypted, or missing app lock | Store fewer records, encrypt sensitive data, enforce session protection and offline expiry |
| Account B sees Account A's cache | Shared DB/keys or missing purge on account switch | Partition by account and tenant; clear/lock old data before opening new session |
| Offline action restores deleted data | Missing tombstones/versions and server applies stale update | Server checks version, deletion state, and current permissions |
| Failed photo upload sits in cache for months | Missing TTL and temp file cleanup jobs | Outbox expiry, post-error/crash cleanup, and scheduled sweeps |
| Order marked delivered twice on retry | Server lacks idempotency | Scope operation keys + persist single-application outcome |
| Personal data remains in backup after logout | Backup includes sensitive DB/cache | Classify backups, exclude unneeded data, and test restores |
| Offline access after employee leaves | Device hasn't received revocation command | Short offline leases, minimal data, key protection; reject on server at reconnect |
| Personal info leaked in crash report | SDK logs bodies/exceptions | Telemetry allowlists, redact at source, review vendors |
| Cross-tenant sync | Relying on client-supplied `tenant_id` | Server binds permissions by verified identity and policy |
| Sync errors from device clock skew | Using client timestamps for update ordering | Use server versions/ordering, avoid blind LWW |
| Excess data kept after task finishes | Missing terminal state and TTL | Enforce lifecycle closure, cleanup, and deletion audits |
| File exported to another app | Uncontrolled shared storage / share sheet | Share only on valid user action; clearly communicate control boundaries |

When evaluating controls, prioritize **data minimization at the source** first, followed by encryption/locks/monitoring. Encryption does not fix illegitimate collection or over-retention.

## 19. Practical Scenario: Courier Working Offline

### Context

A delivery app has three requirements:

1. Couriers view current shift stops even without connectivity.
2. Can mark `delivered` and capture handover photos while temporarily offline.
3. Upon reassignment or offboarding, customer data ceases to be available on the device.

### Suggested Design

**Step 1 – Define scope:** server syncs only orders assigned to the shift. Never download out-of-shift histories, sensitive notes unneeded for delivery, or full customer profiles.

**Step 2 – Prepare local store:** partition data by account/tenant, encrypt appropriately, attach download timestamp and expiry. App shows "last updated" and warns when cache is stale.

**Step 3 – Offline capture:** state changes enter outbox as `entity_ref + action + base_version`. Photos reside temporarily in a protected private directory, stripping unneeded metadata, without auto-copying to the photo gallery unless required.

**Step 4 – Sync:** when connected with a valid session, server verifies the courier is still assigned, checks version and idempotency. Only after ack does UI switch to "confirmed" and purge payloads/temp files per policy.

**Step 5 – Revocation / deletion:** when shift ends, revocation commands or tombstones reach the device when online; while offline, policy caps continued viewing time. Logout/account switch clears old caches and outboxes per policy; invalid operations never auto-upload under a new account.

**Step 6 – Monitoring:** track retry counts, conflicts, and sync latency as technical metrics without sending handover photos or customer addresses to telemetry.

### Difficult Decision

If an unsynced handover photo exists when the user logs out, keeping it may be needed to fulfill delivery proof yet risks leaving old account data on the device. Never pick one default rule for every system. Decide upfront in business design: lock temporarily in an encrypted area accessible only to that exact account within a short window, or delete and require alternative proof. Users must receive clear notices about incomplete state and handling; never retain photos indefinitely.

## 20. Privacy Impact Assessment and Subject Rights

Offline sync should be reviewed in Privacy Impact Assessments (PIA/DPIA) when data types, processing scope, or risks trigger assessment criteria. Practical questions:

- Which data genuinely needs to function offline? Can fewer fields or aggregates be used?
- Who might hold the device, share accounts, view notifications, or restore backups?
- How long does offline data persist, even if the app is unused or disconnected for days?
- What happens when permissions are revoked or a user requests deletion while offline?
- Do outboxes, temp files, photos, caches, logs, and third-party SDKs share consistent retention policies?
- Is there risk of linking location, travel history, and sensitive personal data from offline stores?
- Can data be copied to other apps or backup systems?
- Can the organization verify deletion, revocation, and restore tests?

### Exercising Data Rights

**Right of access:** verify requester and locate in-scope data across source systems, managed offline data, and applicable recipients. Never hand over raw device caches blindly to requesters or unauthorized staff.

**Right to rectification:** update at server and sync versioned updates; offline devices may show stale values, so flag potentially outdated data. Never let stale offline data overwrite corrected records.

**Right to erasure / restriction:** locate copies in caches/outboxes/attachments and build deletion, invalidation, or restriction workflows per policy; handle legal retention exceptions separately. When devices are offline, clearly state limits of immediate erasure and implement preventive minimization upfront.

**Transparent notice:** privacy notices and relevant UIs should explain that the app may store data on-device for offline use, purposes, data categories, sync recipients, retention criteria/periods, and how users can manage data where appropriate.

## 21. Testing: Functional Correctness Is Not Enough

An offline test suite must combine network states, login sessions, permissions, and data lifecycles:

| Test Case | Expected Result |
| --- | --- |
| First app launch while offline | Does not assume existing permissions/data; handles UX gracefully |
| Lose network while reading data | Only data within valid offline scope remains visible; status badge shown |
| Create action while offline | Saves minimal outbox item, shows pending sync, data protected |
| Network drops after server applies action | Retrying same operation produces no duplicate side effects |
| Two devices edit one record | Server checks version, reports conflict, no silent data loss |
| User logs out with pending outbox | Other accounts cannot access or transmit prior account's outbox |
| Device switches tenant or account | Caches and keys do not bleed across scopes |
| Read permission revoked while offline | Client capped by lease/TTL; server rejects upon reconnect |
| Server deletes record while device offline | Tombstone or resync deletes locally; stale edits do not resurrect record |
| Cursor too old or snapshot restored | Forces re-authentication and resync per current permissions |
| Upload crashes mid-flight | Orphaned files detected and cleaned up in appropriate cycle |
| App uninstall/reinstall or backup restore | Does not restore expired permissions, caches/secrets without verification |
| Device locked / app backgrounded | No sensitive data exposed in previews/notifications per policy |
| Crash report triggers on sync error | No payloads, keys, addresses, or sensitive photos transmitted |
| Device clock skewed | Server version/expiry protects business rules accurately |
| Offline/outbox expired | Stops sending expired ops; runs cleanup and notifies clearly |
| Switch Wi-Fi to cellular | Retries per policy without losing or duplicating actions |
| Data TTL expires while app unopened for days | Purged/locked immediately upon app launch, not relying solely on background jobs |

Additionally, test on real devices across supported Android/iOS versions, checking backups and background behavior; test large files, low disk space, timezone changes, clock skew, flaky networks, and expired sessions. Test permissions with at least two accounts/tenants to catch cross-leakage.

### Verifying No PII Enters Logs

Use tagged synthetic test data to confirm logs, crash reports, and telemetry contain no emails, phones, addresses, photos, or tokens. Real user data is never needed just to test filtering mechanisms.

## 22. Pre-Release Design Checklist

- [ ] Approved list of offline use cases and purposes documented.
- [ ] Downloads only needed records/fields; limits quantity, tenant scope, and time.
- [ ] Classified offline data, temporary data, outbox, attachments, caches, and SDKs.
- [ ] Local store enforces proper access permissions, sensitive data encryption, and safe key management.
- [ ] No secrets in ordinary databases/caches; no tokens/PII logged.
- [ ] Backup decisions made per data class; tested restore after permission changes.
- [ ] Offline TTL/lease enforced; cleanup on completion, crash, logout, account switch, and revocation.
- [ ] Outbox includes idempotency, clear states, retry caps, expiry, and cleanup.
- [ ] Server authenticates/authorizes every sync, checking owner/tenant/fields and versions.
- [ ] Conflict resolution, tombstones, or resync mechanisms prevent resurrection of deleted data.
- [ ] Sync responses return only necessary fields; cursors do not replace authorization.
- [ ] Protections prevent leakage via temp files, photos, clipboard, notifications, app previews, and crash/analytics.
- [ ] Users clearly see "pending sync", "confirmed", "conflict", or "expired" states.
- [ ] Workflows support access, rectification, erasure rights, and contextual transparent notice.
- [ ] Conducted privacy impact assessment and tested lost device, prolonged offline, revocation, and restore scenarios.

### Self-Assessment Questions

1. If an app only needs the current shift's task list, why shouldn't it download a full month of customer data?
2. Why might files named "temporary" or placed in OS caches not be deleted when a user logs out?
3. When the server processes an action successfully yet the network drops before the client receives the ack, how do you prevent double execution?
4. Why are versions/tombstones required when a long-offline device submits old mutations?
5. What limitations prevent remote wipe from guaranteeing immediate erasure on a lost device?
6. Why does local database encryption not replace storage minimization, TTLs, and subject rights handling?
7. What must happen to the outbox, caches, and keys when a user switches to another account on the same phone?

## 23. Conclusion

**Offline synchronization** keeps mobile apps usable under unstable networks, yet moves personal data outside centrally managed servers. **Temporary data** can persist unexpectedly long in caches, outboxes, photos, backups, logs, and SDKs. Safe design starts from legitimate purpose, stores only necessary scope, governs keys and locations, enforces server authorization, uses versions/idempotency, resolves conflicts, and deletes copies throughout the lifecycle.

In the spirit of **Privacy by Design**, apps must be transparent with users about offline data, retention limits, rights, and technical constraints when disconnected. One cannot rely on encryption, a logout button, or remote wipe alone to claim all data is protected and erased. Only by combining **data minimization, sharing controls, retention limits, data subject rights, and privacy impact assessments** can offline experiences meet both operational and personal data protection requirements.
