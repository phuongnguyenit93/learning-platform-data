# Incremental Synchronization Based on Server Capabilities

In a system using **Spring Data LDAP**, a Java application can read entries via `LdapRepository` or `LdapTemplate` and persist the required replica in an application database, search index, or another service. If every synchronization run reloads the entire LDAP tree, the system easily incurs heavy load, duplicate processing, and longer change-detection latency. **Incremental synchronization** attempts to fetch only the entries or events that changed since the previous successful run.

However, LDAP **does not have a single universal delta API supported identically across all servers**. Depending on the server, you may have **LDAP Content Synchronization (RFC 4533)**, **Active Directory DirSync**, a vendor-specific **changelog/change tracking** mechanism, or only **polling on a timestamp attribute** paired with periodic full reconciliation. This lesson in the **Data Synchronization** chapter guides you through evaluating server capabilities, designing cursors/checkpoints, handling adds, modifies, deletes, and DN changes, pairing Spring LDAP with server-specific mechanisms, and testing correctness.

> **Overarching principle:** never treat `modifyTimestamp`, a time-filtered LDAP search, or an LDIF export as proof that **all** changes have been captured. Explicitly establish what event types the server provides, whether the cursor is durable, and how to recover when state or connections are lost.

## 1. Real-World Scenario and Sync Objectives

Suppose the source directory contains:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001  → cn=An Nguyen, mail=an@example.org
│   └── uid=u1002  → cn=Binh Tran, mail=binh@example.org
└── ou=groups
    └── cn=developers
```

The application needs to keep a **read-only** copy of identities in an internal table for fast lookup. During the day, the following may occur:

1. **Add:** creating `uid=u1003,ou=people,...`.
2. **Modify:** changing `mail` on `u1001`.
3. **Rename:** changing RDN `uid=u1001` to `uid=u1001-new`.
4. **Move:** moving `u1002` from `ou=people` to `ou=contractors`.
5. **Delete:** removing an entry from the source directory.
6. **Out-of-scope change:** a service account under `ou=service-accounts` is modified, outside the data needing sync.

The replica must accurately reflect **changes within the authorized scope** without arbitrarily processing unrelated entries.

| Change Type | Periodic Full Scan | Delta with Adequate Change Metadata |
|---|---|---|
| Entry added | Detected when the entry appears in a new snapshot | Receives new entry via event/state |
| Attribute modified | Detected via snapshot diff | Receives entry with updated attributes |
| Rename/move within scope | Sees DN changed; must recognize the same identity | Uses stable ID and DN-change metadata if provided by the server |
| Move out of scope | Sees entry absent in a reliable scan | Requires out-of-scope event or reconciliation |
| Entry deleted | Can be inferred by comparing complete snapshots | Requires supported delete/tombstone/changelog |
| Changes while client is offline | Caught on the next full scan | Guaranteed only if the server retains sufficient history/valid cookies |

**Goal:** optimize with deltas while still maintaining **bootstrap** and **reconciliation** paths to restore correctness.

## 2. Distinguishing Snapshot, Delta, and Event Stream

These three data sources differ fundamentally:

- **Snapshot:** the state of existing entries within a scope at read time. For example, `ldapsearch` reading all users under `ou=people`.
- **Delta:** the entries/events needing processing since a confirmed checkpoint. This may be "changed entries" rather than every intermediate mutation.
- **Event stream:** a sequence of near-real-time change notifications; some mechanisms do not retain enough history for an offline client to resume.

For instance, if an account's email changes A → B → C while the client is disconnected, a **final-state** delta mechanism may return only the entry with email C. If the business requires **auditing every edit**, you need a retained event-log mechanism with adequate evidence; state sync does not replace an audit log.

Therefore, answer first: **"Does the target need the final state of entries or the complete operation history?"** This lesson focuses primarily on **final-state** synchronization with add/modify/delete/rename detection aligned with server capabilities.

### Key Invariants

- Maintain **one owning source** per synced attribute, or an explicit conflict-resolution policy.
- Never persist a checkpoint before the corresponding data has been durably processed and saved.
- Reapplying the same change must cause no distortion (**idempotent**).
- Know when a delta is **no longer trustworthy** so you can switch to reconciliation or re-bootstrap.
- Never use truncated or permission-restricted search results as grounds for bulk data deletion.

## 3. Choosing an Identity Key: DN Is Not an Immutable Identifier

Example LDAP entry:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an@example.org
modifyTimestamp: 20261126100000Z
```

**Illustrative LDIF:** `modifyTimestamp` is normally a server-managed operational attribute; when loading test data, follow how the server assigns this attribute rather than treating it as a client-writable field.

Separate the types of identifiers:

| Value | Meaning | Key Notes |
|---|---|---|
| DN: `uid=u1001,ou=people,...` | Current entry address in the DIT | Changes on rename/move |
| `uid=u1001` | Business attribute | Not necessarily unique forest-wide/across suffixes or immutable |
| `entryUUID` (some LDAP servers) | Server-managed entry identifier | Often suitable for linking across entry lifecycle; verify support/ACLs |
| `objectGUID` (Active Directory) | Binary GUID of an AD object | Must decode byte order properly; has distinct lifecycle/migration semantics |
| `modifyTimestamp` | Server timestamp when entry was modified | Insufficient to detect deletes or distinguish all events |

Target state storage should track at least:

```text
source_id            e.g., ldap-people-prod
directory_object_id  stable ID supplied by the source (per server capability)
current_dn           current DN, never treated as immutable
attributes           fields authorized for sync
last_seen_version    version/metadata if offered by the server
last_applied_at      timestamp when the target successfully applied the update
lifecycle_state      active / out_of_scope / deleted per rules
```

If the server does not provide a durable ID, explicitly document **limitations in recognizing renames/moves**; using DN as a temporary key is not equivalent to knowing an entry relocated.

## 4. LDAP Server Capability Matrix

| Change Source | Meaning | Has Cursor/Resume? | Delete/Rename | Portability |
|---|---|---|---|---|
| **LDAP Sync – RFC 4533** | Content sync using `refreshOnly` or `refreshAndPersist` | Server-issued cookie/metadata | Protocol states `present`, `add`, `modify`, `delete`; verify scope behavior | Depends on servers supporting RFC 4533 |
| **Active Directory DirSync** | AD-specific LDAP control to fetch changes within a scope | DirSync cookie | Depends on permissions and deleted-object/tombstone behavior; test separately | AD DS / compatible systems only |
| **Changelog / retro changelog** | Product/config-specific operation log | Usually has sequence/offset and retention | May contain add/modify/delete/moddn depending on product | No universal contract across all LDAP servers |
| **Persistent search / notification** | Watches changes while connection stays open | Does not necessarily have a durable cursor | Depends on control and server | Implementation-dependent |
| **Polling `modifyTimestamp`** | Searches surviving entries with newer timestamps | Client-managed watermark | **Does not guarantee detecting deletes or moves out of scope** | Works across many servers if attribute/filter are supported |
| **Full rescan + diff** | Re-reads dataset and compares | Scan-cycle checkpoint | Detects absences if snapshot is complete and permissions suffice | Few extension requirements, but resource-heavy |

Do not infer that a server "supports LDAP" and therefore automatically supports **LDAP Sync**, **DirSync**, all deletion notifications, or the same cookie format. Specifically:

- **OpenLDAP:** can provide sync/replication features related to LDAP Sync and overlays like accesslog depending on configuration.
- **Active Directory:** uses proprietary change tracking such as DirSync; does not support RFC 4533 with identical semantics by default.
- **389 Directory Server and other directories:** provide their own changelog/replication mechanisms; verify controls, retention, and permissions with the specific server.

**Server-to-server** replication features are not necessarily public APIs intended for every client application. Read the target server's documentation and policies before choosing a mechanism.

## 5. Discovering Capabilities via RootDSE

**RootDSE** is the special entry at the empty DN (`""`) providing metadata about the LDAP server. You can read `namingContexts`, `supportedControl`, `supportedExtension`, and directory-specific capabilities.

Example using the OpenLDAP CLI against an **authorized directory**:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D 'cn=svc-sync,ou=service-accounts,dc=example,dc=org' -W \
  -b '' -s base '(objectClass=*)' \
  namingContexts supportedControl supportedExtension
```

Meaning:

- `-b '' -s base` requests only the RootDSE, not a domain-wide search.
- `supportedControl` advertises LDAP controls the endpoint claims to support.
- `namingContexts` shows the partitions/trees the server exposes; your sync base must align with business scope.
- `-H ldaps://...` uses TLS; the client must trust the CA and verify the hostname—never disable certificate verification.

For example, an LDAP server supporting LDAP Sync may advertise the **Sync Request Control** OID:

```text
1.3.6.1.4.1.4203.1.9.1.1
```

Active Directory DirSync typically uses control OID:

```text
1.2.840.113556.1.4.841
```

**Seeing an OID is a signal to verify further, not a guarantee of permissions or safe execution.** You must check server/version, privilege level, permitted scope, how request/response controls are constructed, cookies, deletion behavior, and load limits.

**Spring LDAP pitfall:** if `LdapContextSource` sets base `dc=example,dc=org`, then `ldapTemplate.lookup("")` usually reads **the entry at the context base**, not the RootDSE. To read RootDSE, use a context without a base DN or a direct connection/API supporting empty-DN queries.

## 6. LDAP Content Synchronization (RFC 4533)

RFC 4533 defines how clients receive **synchronized directory content** within a scope using a set of LDAP controls and intermediate responses. Two key modes:

1. **`refreshOnly`:** the client fetches the required changes/state and completes the sync cycle. Suits periodic polling with a cookie.
2. **`refreshAndPersist`:** after the refresh phase, the client keeps the search active to receive subsequent changes while the connection remains alive.

The client stores the server-issued **cookie** to continue syncing from the state understood by the server. The cookie is **opaque**: do not parse its bytes to increment numbers, and do not treat it as a timestamp or global sequence number.

Sync entry states typically include **`present`**, **`add`**, **`modify`**, and **`delete`**, along with metadata identifying the entry. Exact details depend on the server and permissions; a protocol-compliant client must handle the refresh/present reconciliation phase too, not only a list of modifies.

```text
Initiate search with sync control
             │
             ▼
      REFRESH PHASE
   present/add/modify/delete
             │
             ▼
  sync done + cookie (if present)
             │
       ┌─────┴─────────────┐
       │                   │
   refreshOnly       refreshAndPersist
   end cycle         keep search open to
   & save state      receive further changes
```

### Risks to Design Around

- If the server does not support the control or the cookie expires, **do not continue as if no data was lost**; re-refresh/reconcile from scratch.
- Connection drops in persist mode require a **reconnect + resume** strategy aligned with the server contract; do not treat in-memory notifications as a durable queue.
- `base/scope/filter` must stay consistent with the associated state/cookie; changing scope may require a fresh bootstrap.
- Never reuse a cookie from another endpoint/partition, even if DN structures look identical.
- Implementing controls in Java may require **JNDI `LdapContext`, BER encoding, and response control handling** or a dedicated LDAP SDK—not merely derived repository methods.

**LDAP Sync is content synchronization, not an audit event log containing every intermediate mutation.** If an object changes multiple times during an interval, the client cares about converging to the latest state and handling it appropriately.

## 7. Active Directory DirSync and Its Specific Constraints

On **Active Directory Domain Services (AD DS)**, DirSync is an LDAP control for retrieving changes within an AD scope. The client sends a **DirSync request control**, and the server returns data plus a **cookie** for the next iteration.

```text
AD Domain Controller
    ├── domain naming context
    ├── directory changes
    └── DirSync response + opaque cookie
                  │
                  ▼
        Application saves checkpoint
                  │
                  ▼
      Next run reuses appropriate cookie
```

Differences to remember compared to RFC 4533 LDAP Sync:

- Microsoft-specific OID and control format; does not directly use RFC 4533 requests/responses.
- DirSync is subject to **special AD access rights and requirements**, potentially involving change/replication permissions depending on configuration. Never assume a regular search account can run DirSync.
- Results can involve **deleted objects/tombstones** and special visibility behavior; test how clients receive and handle deletes for your AD version/config, and do not assume every delete includes all original attributes.
- Each AD domain has its own **domain naming context**; searching cross-domain in a forest is not just changing the search base on one DC.
- `objectGUID` (binary), `objectSid`, `uSNChanged`, and AD metadata have different semantics from `uid`/`entryUUID` in standard directories.

### Why Shouldn't `uSNChanged` Be Used as a Universal Cursor?

`uSNChanged` can help track changes **against a specific domain controller under a defined consistency model**, but USN numbers are metadata tied to a single DC's update/replication state—not a global sequence transferable across arbitrary DCs. DC failover, restores, replication lag, and switching query targets make USN watermarks error-prone.

If adopting a USN-based approach, you must track DC identity/replication metadata, handle desynchronization, and reconcile per AD guidance. For typical applications, prefer a server-supported control/mechanism suited to the use case rather than building a naive delta from `uSNChanged` comparisons.

## 8. Changelog, Notifications, and Replayability

Some LDAP servers expose a **changelog**: records describing add, modify, delete, and rename/move operations with a sequence number or marker. Example (logical diagram, **not standard LDIF**):

```text
change 101: ADD uid=u1003,ou=people,...
change 102: MODIFY mail of uid=u1001,ou=people,...
change 103: MODDN uid=u1002 → ou=contractors
change 104: DELETE uid=u1003,ou=people,...
```

If the changelog has bounded **retention**, a client offline too long can miss older records. When a **gap**, invalid cursor, or sequence reset is detected, run a full reconciliation or proper bootstrap.

**Persistent search / notifications** can reduce latency, but you must ask:

- Are notifications persisted durably if the client disconnects?
- Is there a cookie/sequence to **resume from unprocessed events**?
- Does it emit deletes or moves outside the search scope?
- Are there session limits, heartbeats, or event-ordering guarantees?
- Does the server allow the service account to read the change source?

**Near-real-time notifications do not equal replayability.** Without a durable cursor, pair notifications with full reconciliation or a retained change source.

## 9. When No Change Feed Exists: Polling `modifyTimestamp`

Many directories expose the `modifyTimestamp` operational attribute. You can search for **currently existing entries** whose modification timestamp is greater than or equal to the client's watermark:

```ldap
(&(objectClass=inetOrgPerson)(modifyTimestamp>=20261126100000Z))
```

This filter is an example for servers supporting an **ordering matching rule** on `modifyTimestamp` within the read scope. Do not assume every directory supports the same attribute, index, or comparison rule; verify against the real server.

### Conditions You Must Verify

1. The server updates `modifyTimestamp` when attributes tracked by the application change.
2. The bind account has permission to read/filter on `modifyTimestamp`.
3. `>=` comparison on GeneralizedTime syntax works per the schema.
4. Time and timezone are normalized; for example, `20261126100000Z` is UTC.
5. Search scope is fixed, with handling for size/time limits, paging, duplicates, and replication source.
6. **Deleted entries no longer appear in searches**, so this filter alone cannot detect deletes.
7. **Moving out of base** can make an entry vanish from subsequent queries without emitting a new record inside scope.

Even with modification timestamps, **never use the client's `Instant.now()` as an "absolutely safe" checkpoint**: clock skew, replication lag, identical timestamps, and paging windows can drop changes.

### Overlap Windows and Idempotency

With polling fallbacks, you can intentionally rewind the watermark slightly:

```text
Committed checkpoint: 10:00:00Z
Overlap:              00:05:00
Next query:           modifyTimestamp >= 09:55:00Z
```

Re-reading some entries is **intentional**. The target must upsert by stable ID and update only when the version/data is newer to handle duplicates cleanly.

**Overlap only reduces risk; it does not provide a complete guarantee**: replication lag exceeding the window, deletes, renames out of scope, ACLs, page limits, and inconsistent timestamps can still miss changes. Therefore, **periodic full reconciliation** is mandatory.

## 10. Java Example: Polling Fallback with `LdapTemplate`

This snippet illustrates **reading existing entries** with `LdapTemplate`. It is **not** an RFC 4533 or DirSync client, and **does not automatically detect deletes**. Assumptions:

- Spring LDAP context base: `dc=example,dc=org`.
- Approved scope: `ou=people`, including child OUs via `SUBTREE`.
- Test server supports `modifyTimestamp`, `>=` filter, and provides `entryUUID`; on AD, swap in the appropriate `objectGUID` stable ID extraction.
- `readLdapTemplate` uses a read-only account, valid TLS, and an attribute allowlist.

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.GreaterThanOrEqualsFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class TimestampDeltaReader {
    private static final DateTimeFormatter LDAP_TIME =
            DateTimeFormatter.ofPattern("yyyyMMddHHmmss'Z'")
                    .withZone(ZoneOffset.UTC);

    private final LdapTemplate readLdapTemplate;

    public record DirectoryRow(
            String objectId,
            String relativeDn,
            String uid,
            String mail,
            String modifiedAt
    ) {}

    public TimestampDeltaReader(LdapTemplate readLdapTemplate) {
        this.readLdapTemplate = readLdapTemplate;
    }

    public List<DirectoryRow> readSince(Instant inclusiveLowerBound) {
        // Accept timestamps only from a trusted checkpoint,
        // never a filter string submitted by users.
        String generalizedTime = LDAP_TIME.format(inclusiveLowerBound);

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new GreaterThanOrEqualsFilter(
                "modifyTimestamp", generalizedTime));

        LdapQuery search = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes(
                        "entryUUID", "uid", "mail", "modifyTimestamp")
                .filter(filter);

        ContextMapper<DirectoryRow> mapper = context -> {
            DirContextOperations entry = (DirContextOperations) context;
            return new DirectoryRow(
                    entry.getStringAttribute("entryUUID"),
                    entry.getDn().toString(),
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("mail"),
                    entry.getStringAttribute("modifyTimestamp"));
        };

        return readLdapTemplate.search(search, mapper);
    }
}
```

**Explanation and limitations:**

- `GreaterThanOrEqualsFilter` constructs an ordering filter without raw string interpolation. `generalizedTime` is formatted by the application from a controlled `Instant`.
- `entry.getDn()` must be interpreted according to the **relative DN convention of the active Spring LDAP context/query**; do not treat that string automatically as a full cross-system DN.
- `entryUUID` is an illustrative stable ID only for servers that support it. If the ID is missing, **never silently fall back to `uid` or DN and pretend renames are handled properly**.
- `modifyTimestamp` is an operational attribute; it must be explicitly requested and readable by the LDAP account. Never assume it appears in queries requesting only user attributes.
- This example intentionally omits paging, size limits, and checkpoint updates to focus on **how to query**, rather than a production sync program. A real implementation must add paging/limit handling, transactional checkpointing, retry/idempotency, volume guards, and reconciliation.

### Why Use `ContextMapper` Instead of `AttributesMapper`?

`AttributesMapper` receives only the attribute set to build a DTO. For sync, the application usually also needs the entry's **current DN**; `ContextMapper` reads context details and populates the corresponding DN. When a full DN is needed, normalize it against the configured context base and verify with the target directory; never manipulate DN strings with arbitrary comma splitting.

## 11. DirSync / LDAP Sync Clients Are Not Just Repository Methods

`LdapRepository.findBy...` and `LdapTemplate.search(...)` are designed for convenient CRUD/search and ODM mapping. They **do not turn a query method into a cursor-based change feed**.

You can divide the system into two layers:

```text
                  SyncCoordinator
                         │
            ┌────────────┴────────────┐
            │                         │
     ChangeFeedReader           CheckpointStore
      (server-specific)               │
            │                         ▼
            │                  cookie/watermark
            ▼
      ChangeBatch
     + next cursor
            │
            ▼
   IdentityMapper / Projector
            │
            ▼
    Transactional target store
            │
            ▼
     Commit checkpoint
```

Implementations of `ChangeFeedReader` might be:

- `LdapSyncReader`: uses an LDAP client supporting RFC 4533 request/response controls.
- `AdDirSyncReader`: uses the AD DirSync control, handling AD cookies and metadata.
- `ChangelogReader`: fetches records from the server's proprietary changelog.
- `TimestampPollingReader`: uses `LdapTemplate.search` as in Section 10 while accepting the documented limitations.

In Java, control handling may require working with **`javax.naming.ldap.LdapContext`**, `Control`, and BER messages or a specialized LDAP SDK. Because these contracts **vary by server**, do not invent a `repository.findChangedSince(cookie)` method and treat it as universal sync across all LDAP directories.

An application interface can cleanly isolate responsibilities for testing:

```java
import java.util.List;

public interface ChangeFeedReader {
    ChangeBatch readNext(Checkpoint checkpoint);
}

public record Checkpoint(
        String sourceId,
        String scopeVersion,
        byte[] opaqueCookie,
        String timeWatermark
) {}

public record ChangeBatch(
        List<DirectoryChange> changes,
        byte[] nextCookie,
        boolean requiresReconciliation
) {}

public record DirectoryChange(
        String sourceObjectId,
        String currentDn,
        Kind kind
) {
    public enum Kind {
        UPSERT, DELETE, OUT_OF_SCOPE
    }
}
```

This is an **illustrative API abstraction**, not a built-in Spring LDAP API. In real code, protect mutable `byte[]` arrays when storing cookies, manage transaction boundaries, and retrieve changed attributes per schema/ACL. Never accept arbitrary cookies from an HTTP client and never apply source A's cookie to source B.

## 12. Designing Checkpoints So Changes Are Never Lost

**Critical mistake:** receive a batch, save the new cookie, and only then upsert data. If the process crashes after saving the cookie but before persisting data, the next run skips the unapplied batch.

A safer design:

```text
1. Read committed checkpoint C
2. Use C to fetch one batch from LDAP
3. Validate change records, scope, and identity
4. Upsert/tombstone into target DB (idempotent)
5. Save checkpoint C' after successful application
6. Commit in the same target transaction if possible
7. Loop; on error, retain C and replay the batch upon resume
```

If the target DB supports transactions, prefer committing **data changes + checkpoint in the same transaction**. With distributed targets (DB + message broker + search index), you cannot assume a shared atomic transaction; use **outbox/inbox**, event IDs, idempotency keys, version checks, or compensating workflows.

### Crash Timeline Example

| Time | Scenario | Rule |
|---|---|---|
| T0 | Checkpoint C is persisted | Safe to resume from C |
| T1 | Receive changes A, B and cookie C' | Must not commit C' yet |
| T2 | A applies cleanly, B fails | Do not commit checkpoint; retry/compensate |
| T3 | Process restarts from C | A may appear again; handle **idempotently** |
| T4 | Both A and B applied + checkpoint C' committed | Safe to advance to next batch |

**At-least-once + idempotency** is the common practical target. **End-to-end exactly-once** is not guaranteed by a cookie alone; it must be proven across server, pipeline, and target storage properties.

### What to Store Alongside the Checkpoint

- Source/endpoint or logical source identifier.
- Naming context/base DN, filter, scope, and **sync configuration version**.
- Change mechanism type (RFC 4533, DirSync, changelog, timestamp).
- Opaque cookie/offset and DC/server affinity metadata if required by the mechanism.
- Receipt/commit timestamps, batch ID, deployment version, and bootstrap/reconcile state.
- Last error and retry count; metadata must be secured and never contain bind secrets.

Whenever you **change base/filter/scope, server/DC, or mapping version**, treat it as a breaking boundary: validate cookie compatibility and re-bootstrap if needed.

## 13. Handling Add, Modify, Delete, Rename, and Move

This is what separates a delta system that merely "runs" from one that keeps **accurate data**.

### Add / Modify

When receiving a new or modified entry:

1. Use the **server-provided stable object ID** as the target upsert key when available.
2. Update attributes within the **allowlist and authorized scope**.
3. Record the current DN and version/timestamp metadata.
4. Never overwrite newer values with stale late-arriving events; apply server-appropriate versioning/ordering rules.

Example: `entryUUID=E1001` changes email from `a@example.org` to `b@example.org`. The target upserts the record keyed by `sourceObjectId=E1001` instead of creating a second user because the email changed.

### Rename / Move Within Scope

```text
Before: uid=u1001,ou=people,dc=example,dc=org
After:  uid=u1001,ou=staff,ou=people,dc=example,dc=org
```

If the stable ID stays unchanged, the target updates `currentDn` from the new event. Using DN as the primary key would leave a **ghost record at the old DN and a duplicate record at the new DN**.

### Move Out of Scope

```text
Before: uid=u1002,ou=people,dc=example,dc=org
After:  uid=u1002,ou=contractors,dc=example,dc=org
```

The application is authorized to sync only `ou=people`. After the move, the source may stop returning the entry in scope. If the change control **does not emit a scope-exit event**, the client must diff against a sufficiently trusted snapshot or use another mechanism to mark `OUT_OF_SCOPE`. Do not widen scope to `ou=contractors` without authorization.

### Delete

A deleted entry no longer appears in standard searches. To detect deletions you need:

- RFC 4533 sync state/delete events when supported by the server.
- Tombstone/deleted-object records or changelogs per AD/vendor server policy.
- Or comparing a **complete full snapshot** against stored target records within matching scope and permissions.

**Never hard-delete immediately** just because an entry was absent from one polling cycle. A search might have the wrong base, hit size/time limits, lack ACLs, hit a referral, or suffer a paging failure. For sensitive systems, transition records to `pending_delete`, require multiple confirmations, or enforce a retention window before actual deletion.

## 14. Full Reconciliation: The Safety Net for Incremental Sync

A **reconciliation pass** re-reads all existing entries within the approved scope and compares them against the target state. It compensates for polling blind spots, changelog gaps, or prior processing errors.

Recommended workflow:

1. **Freeze scope definition:** endpoint, base, search scope, filter, attributes, ACLs; assign a `scopeVersion`.
2. **Scan all data completely:** handle paging, size/time limits, referrals, permissions, and errors. If completeness cannot be proven, mark the run **incomplete**.
3. **Normalize identities:** use stable IDs, maintaining the mapping between object ID and current DN.
4. **Compare against target:** classify into new, changed, unchanged, missing, and duplicate/collision.
5. **Process missing only when scan is complete:** account for renames/moves, ACLs, and replication lag.
6. **Apply changes per policy:** upsert/tombstone, record audit trail, never bulk-delete blindly.
7. **Restore cursor:** using a server-supported mechanism; you may need to bootstrap a new cookie before resuming delta sync.

A full LDAP scan **is not necessarily an atomic snapshot of the entire directory**. While scanning multiple pages, data can continue changing; combine with a change feed/cookie or repeat reconciliation to converge, rather than claiming a single scan always reflects a strictly consistent instant.

### Distinguishing "Not Found" from "Deleted"

| Reason Entry Was Not Seen | Safe to Mark DELETE Immediately? |
|---|---|
| Server emitted a valid deletion event per tested contract | Can transition to `deleted` per policy |
| Completed full scan with matching scope/ACLs/identity | Can treat as missing after reconciliation and extra safeguards |
| LDAP search returned 0 due to wrong base or changed bind ACLs | **No** |
| Scan truncated by size/time limit | **No** |
| Referral or single-page error occurred | **No** |
| `modifyTimestamp` polling did not return the entry | **No** |
| Entry moved out of scope without explicit event | Must distinguish `out_of_scope` from delete |

## 15. Security, Schema, and Permission Boundaries During Sync

An identity sync service typically has access to read large numbers of entries and must be treated as **sensitive**:

- **TLS:** use LDAPS/StartTLS, verify certificate chains and hostnames, and never fall back to cleartext SIMPLE bind.
- **Least privilege:** the sync account may only read approved entries/attributes and change controls. DirSync may require special privileges; review and approve separately since some replication permissions exceed normal search privileges.
- **Attribute allowlist:** e.g., `uid`, `cn`, `sn`, `mail`, stable ID, and required metadata. Never sync `userPassword`, `unicodePwd`, `objectSid`, ACLs, or sensitive attributes by default.
- **Safe filters:** use builders like `LdapQueryBuilder`, `EqualsFilter`, and `GreaterThanOrEqualsFilter` with validated inputs; never assemble raw filters from external input.
- **Scope:** base DN and search scope fixed by business contract. Never reuse scope A's cursor for scope B.
- **Target authorization:** the replica should serve only authorized consumers; the fact that the LDAP service account can read data does not mean every API may return it.
- **Cookies/checkpoints:** while not passwords, they reveal internal access state/offsets and should be protected and backed up per system requirements.
- **Audit and retention:** log batch IDs, counts, error codes, and source/target—never passwords or full personal data.

In Spring Data LDAP, annotations such as `@Entry`, `@Id Name`, and `@Attribute` describe ODM mapping; they **do not grant permissions**. `@Id` holds the entry's DN, which can change on rename/move. When the source is Active Directory, build mappings around the **actual AD schema** rather than forcing a generic `uid=...` model onto every user.

## 16. Operations: Metrics, Retries, Backpressure, and Load Limits

Track these metrics separately:

| Metric | Meaning |
|---|---|
| `sync_lag_seconds` | Delay between source modification and successful target application, when reliably measurable |
| `checkpoint_age_seconds` | Elapsed time since the last checkpoint commit |
| Events/entries per batch | Detects sudden spikes or oversized batches |
| Duplicate/replayed changes | Measures retry volume and idempotency behavior |
| Deletes/moves/out-of-scope counts | Tracks risky or anomalous mutations |
| Cookie-invalid/gap errors | Alerts when reconciliation/bootstrap is needed |
| LDAP search latency p95/p99 | Identifies LDAP load or connection-pool pressure |
| Page count, size/time limits, referral errors | Verifies scan completeness |
| Reconciliation mismatch count | Evaluates whether deltas are converging properly |
| ACL/TLS/schema errors | Separates security faults from data faults |

**Bounded retries:** flaky networks or LDAP server timeouts may trigger retries, but never poll faster and faster while failing. Use exponential backoff with jitter per operational policy, capping concurrency and connection-pool budget.

**Backpressure:** if the target processes slower than the source, unbounded queuing can cause the server's changelog retention to expire before you catch up. Alert early when checkpoint age approaches retention limits; plan for resync instead of silently dropping batches.

**Never assume one batch = one LDAP request:** a batch may involve searches, paged results, response controls, supplemental attribute lookups, or retries. Measure actual client/server operations when tuning.

## 17. Diagnosing Common Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Polling misses recently deleted user | Deleted entry no longer matches `modifyTimestamp` filter | Use a delete-capable feed or full reconciliation |
| Rename creates two users at target | Using DN instead of stable ID as key | Map via appropriate `entryUUID`/`objectGUID` |
| Cursor rejected by server | Expired cookie, wrong scope, server state changed | Do not manually tweak cookie; bootstrap/reconcile |
| AD switches DC and USN "goes backward" | USN is not a forest-wide counter | Bind to DC/invocation metadata or use DirSync properly |
| Scan returns abnormally few results | Size/time limit, ACLs, paging/referral failure | Mark scan incomplete; strictly forbid mass deletion |
| Duplicate apply regresses data | Missing version/ordering or idempotency | Use stable ID + versioning and atomic checkpoints |
| Changed filter/base while reusing old cookie | Cursor is bound to old scope | Increment `scopeVersion`; verify resumability or re-bootstrap |
| Sync runs but `entryUUID` is null | Operational attribute/ACL restriction or server lacks support | Inspect RootDSE/schema; design server-compatible ID strategy |
| DirSync request rejected | Missing control/replication rights or AD policy | Verify approved permissions with admin; never abuse domain admin |
| Modify timestamps appear "delayed" | Replication lag, clock skew, index/format mismatch | Use overlap + reconciliation; measure actual delay |
| Persist sync dies after network drop | Missing reconnect/resume logic | Detect disconnect, evaluate cookie, and restart safely |
| Target receives sensitive data | Wrong attribute allowlist or overly broad ACLs | Revoke permissions/investigate leak; filter data at the source |

Categorize errors into **transport/TLS**, **bind/authentication**, **authorization**, **LDAP control**, **scope/filter**, **schema**, and **target storage**. Never lump every error into "no changes": doing so can advance checkpoints erroneously or mistake failures for deleted users.

## 18. Integration Testing Against a Directory

Unit tests can verify mappers and checkpoint algorithms, but **mocking `LdapTemplate` does not prove the server supports LDAP Sync/DirSync or emits delete events properly**. You need a test environment with the **real server product and version**, plus bind accounts and ACLs matching production.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Initial bootstrap | Empty target; directory has `u1001` and `u1002` | Both objects created under their stable IDs |
| Add | Create `u1003` after checkpoint | Target adds one record |
| Modify | Update `mail` on `u1001` | Updates existing object; no duplicates |
| Rename | Change RDN while stable ID stays fixed | Updates `currentDn`; does not duplicate identity |
| Move within scope | Move to another permitted child OU | Remains in scope if `searchScope` matches |
| Move out of scope | Move to an OU outside scope | Marked out-of-scope per contract/reconciliation |
| Delete | Delete a test entry | Marked deleted only with trustworthy evidence |
| Missing attribute | `mail` absent or denied by ACLs | Mapper and sync policy handle cleanly |
| Same-second timestamps | Two entries modified in the same second | Neither missed due to `>` without overlap |
| Network drop | Disconnect mid-batch | Retries from last committed checkpoint |
| Crash after apply, before checkpoint | Data saved, cookie unsaved | Idempotent replay; no duplication |
| Simulated broken non-atomic checkpoint | Cookie saved before data written | Test catches non-atomic design |
| Invalid cookie | Server rejects old cookie | Falls back to reconciliation/bootstrap |
| Changelog retention expired | Client offline too long | Detects gap; does not report sync success |
| Size limit / paging | More entries than one page limit | Incomplete scan flagged as error |
| Reduced ACLs | Account loses read access to a branch | Does not infer data was deleted |
| Bad TLS certificate | Endpoint presents invalid certificate | Fails closed; checkpoint untouched |
| `scopeVersion` change | Change `ou=people` to another scope | Rejects incompatible old cursor |
| DC failover | Switch AD domain controller | Follows cookie/USN semantics; reconciles if needed |

**Key pass criterion:** after several delta rounds and at least one full reconciliation, the set of stable IDs and allowed attributes at the target must converge to the source state within the agreed scope. For eventually consistent systems, define acceptable lag and how steady state is verified.

## 19. Design Exercise

A company operates two directories:

- **OpenLDAP A:** expected to support LDAP Sync, holding `dc=example,dc=org` and OU `people`.
- **Active Directory B:** domain `corp.example.com`, users typically have RDN `CN=...`, and operations notes DirSync is available.
- The target is an internal database needing `objectId`, `currentDn`, `displayName`, `mail`, and `active/deleted` status. The target may receive only approved employee data.

Solve the following:

1. What must you check in RootDSE and with each server's administrators before selecting a delta mechanism?
2. Why can't you share a single cookie parser between LDAP Sync and AD DirSync?
3. For OpenLDAP A, which operational modes do `refreshOnly` and `refreshAndPersist` fit? If a persist connection drops, how do you handle it?
4. For AD B, why can using `uSNChanged` from one DC as a watermark cause drift when switching to another DC?
5. If only `modifyTimestamp` polling is available, how do you detect deletes and moves out of the OU?
6. If a batch contains two changes where the first succeeds and the second fails, when may the new cookie be saved?
7. When a user changes CN/OU, which field prevents duplicate records at the target?
8. If a scan is truncated by a size limit or ACL change, may you mark every unseen entry as deleted?
9. How must permissions and secrets/cookies be protected so sync does not become an unrestricted identity extraction channel?
10. Propose at least five test cases proving recovery, idempotency, and correctness.

**Reference Hints:** Control capabilities and naming contexts must be confirmed per endpoint; LDAP Sync and DirSync speak different protocols. Commit the cursor only after durable application. Directory-provided stable IDs bridge renames, whereas DNs are mutable addresses. Timestamp polling cannot handle deletes reliably on its own; pair with an appropriate feed and full reconciliation. When a scan is incomplete or a cookie is invalid, **never** auto-delete data; investigate and recover from trusted sources.

## 20. Checklist and Summary

Before shipping incremental synchronization, verify:

- [ ] Defined **source of truth**, sync direction, and authorized DN/base/filter/attribute scope.
- [ ] Verified **RootDSE, supportedControl, bind permissions**, version, and real server change-tracking support.
- [ ] Selected the right mechanism: **LDAP Sync / AD DirSync / changelog / notification + reconcile / timestamp fallback**.
- [ ] Implemented initial **bootstrap**, source-appropriate checkpoints/cookies, `scopeVersion`, and invalid-cursor/gap detection.
- [ ] Separated a stable object key from DNs that mutate on rename/move.
- [ ] Handled **add, modify, delete, rename, and in/out-of-scope moves** using trustworthy events or reconciliation.
- [ ] Committed **data changes and checkpoints** safely; idempotent retries without assuming exactly-once.
- [ ] Added overlap to timestamp polling, checked pagination/limits/ACLs, and **never treated it as delete-complete**.
- [ ] Planned **full reconciliation**, evaluating missing entries only on complete scans with proper permissions.
- [ ] Enforced TLS with server verification, least-privilege change-feed/LDAP accounts, and authorized target access.
- [ ] Instrumented lag/checkpoint-age/gap metrics, retention alerts, retry/backpressure, and disconnect tests.
- [ ] Integration-tested against the target directory/version, including invalid cookies, renames, deletes, failovers, ACLs, and crashes.

### Standard References for Further Reading

- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533).
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).

**Conclusion:** incremental synchronization in Spring Data LDAP does not start with a timestamp filter—it starts with **the specific capabilities of the LDAP server and the data contract**. Use LDAP Sync, DirSync, or changelogs when genuinely supported; treat `modifyTimestamp` strictly as a bounded fallback backed by reconciliation. Durable checkpoints/cookies, stable IDs, proper delete/rename handling, and fault testing enable your Java system to synchronize safely, recoverably, and within authorized bounds.
