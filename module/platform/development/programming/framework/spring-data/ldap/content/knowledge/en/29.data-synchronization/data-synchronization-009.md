# Data Reconciliation and Conflict Resolution Across Multiple Write Sources

> **Chapter:** Data Synchronization  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP using repositories and mapping hierarchical entries to Java objects. Learners understand DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

An HR system may receive profile changes from multiple sources: an admin app writes to JDBC, IT edits LDAP directly, an HR system syncs employee data, and an import job ingests records from an external provider. When two sources modify the same attribute, the system must decide which value wins, how to detect drifted data, and how to bring replicas back to a consistent state.

This is the **data reconciliation and conflict resolution** problem. Running a periodic sync job or calling `repository.save()` does not automatically resolve conflicts. The application must define authoritative data sources, per-field ownership, stable identities, merge rules, versioning, deletion handling, and audit/retry workflows.

LDAP provides mechanisms to check write conditions and notify on changes, but you must distinguish them from business policies. Assertion Control can protect a write from updating a stale version; LDAP Content Synchronization can help detect changed entries. Neither mechanism inherently knows that HR data must win over data imported from another system.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish unidirectional sync, bidirectional sync, directory replication, and business-layer reconciliation.
2. Identify the system of record and per-attribute ownership.
3. Use a stable business key instead of treating DN as an immutable identity.
4. Classify conflicts caused by concurrent writes, stale data, format mismatches, deletions, and replication.
5. Choose resolution strategies: single writer, field ownership, source priority, merge, versioning, or manual review.
6. Explain why timestamp-based last-write-wins can pick the wrong data.
7. Use revisions and LDAP Assertion Control when supported by the server.
8. Distinguish RFC 4528 Assertion Control from RFC 4533 Content Synchronization.
9. Design tombstones, change cursors, checkpoints, and incremental reconciliation.
10. Write Spring LDAP/Spring Data LDAP flows with idempotency, auditing, and retries.
11. Test race conditions, duplicate/out-of-order events, DN renames, and partial failures.
12. Monitor data drift without exposing sensitive information.

## 2. Context: Multiple Sources Writing to One Employee

Suppose an employee has data across three systems:

~~~text
             HR application
           (contract, status)
                  |
                  v
          JDBC employee table
                  |
                  | provisioning / sync
                  v
              LDAP DIT
          (uid, cn, mail, groups)
                  ^
                  |
             IT admin tool
           (mail, phone, groups)
~~~

On a given day, the following changes happen:

- HR updates department and contract status in JDBC.
- IT updates the telephone number directly in LDAP.
- An import job writes a new email from an external system.
- An older sync job runs late and writes yesterday's email.

If a job blindly copies the whole object from JDBC to LDAP, the phone number IT just updated gets overwritten. If a job copies all of LDAP back to JDBC, HR can lose the latest department value.

The solution starts by answering: **which system manages which field?**

## 3. Distinguishing Four Concepts

| Concept | Scope | Example |
|---|---|---|
| Data synchronization | Propagating changes between systems | Updating `mail` from HR to LDAP |
| Reconciliation | Comparing actual state against desired state and repairing drift | Recreating `employeeStatus` if missing in LDAP |
| Directory replication | Syncing changes across LDAP replicas/servers | OpenLDAP `syncrepl`, AD replication |
| Conflict resolution | Deciding the outcome when incompatible changes collide | HR and IT both edit `mail` |

LDAP server replication has its own rules for change sequences, metadata, and conflict resolution. It does not replace business rules across HR, JDBC, applications, and LDAP. Likewise, a reconciliation job must not arbitrarily alter the directory's internal replication mechanism.

## 4. Choosing the System of Record and Per-Field Ownership

Never declare a single system as the source of truth for every attribute if different teams manage different subsets of data.

Example ownership matrix:

| Business Attribute | Authoritative Source | Sync Direction | Who Writes Directly? |
|---|---|---|---|
| `employeeId` | HR/JDBC | JDBC → LDAP | HR |
| `departmentNumber` | HR/JDBC | JDBC → LDAP | HR |
| `employeeStatus` | HR/JDBC | JDBC → LDAP | HR |
| `mail` | HR or directory admin per policy | Single defined direction | Designated owner |
| `telephoneNumber` | IT directory admin | LDAP → JDBC or LDAP-only | IT |
| group membership | Identity governance | Per provisioning workflow | Identity service |
| `modifyTimestamp` | LDAP server | Read-only observation | Directory server |

For each field, the design document must specify:

- Owner / source of truth.
- Which system is allowed to write.
- Which systems receive replicas.
- Formatting/canonicalization rules.
- How changes are detected.
- Conflict and tie-break rules.
- Behavior when the owner is unavailable.
- Who is authorized to resolve conflicts manually.

**Single-writer per attribute** is usually the simplest and easiest strategy to govern. For example, HR is the sole writer for `employeeStatus`, while IT is the sole writer for `telephoneNumber`. If multiple writers are necessary, define explicit merge/versioning rules before implementation.

## 5. Stable Identity: Business Key Differs from DN

A DN locates an entry within the Directory Information Tree. The DN can change when the RDN changes or the entry moves to another OU.

~~~text
uid=lan,ou=people,dc=example,dc=org
                 |
                 | rename / move
                 v
uid=lan,ou=employees,dc=example,dc=org
~~~

If JDBC stores the DN as the sole identity key, a rename leaves the JDBC record pointing to a stale DN. For multi-source sync, use a stable business key such as `employeeId`:

| Field | Role |
|---|---|
| `employeeId` | Stable business identity, unique within the domain |
| `uid` | Login name; may change per policy |
| `DN` | Current entry address in the DIT |
| `entryUUID`/`objectGUID` | Technical identity assigned by the directory; semantics depend on server |

In the LDAP schema, `employeeId` can be stored using a custom attribute permitted by the schema. Never assume this attribute exists out of the box in `inetOrgPerson`. With Active Directory, `objectGUID` is the object's technical identity; with OpenLDAP, `entryUUID` plays a similar role in sync mechanisms. Clearly establish issuance, formatting, and identity preservation during export/import.

When reconciliation looks up an entry, prefer looking up by the unique business key within a controlled search base. If multiple entries share the same `employeeId`, treat it as an identity conflict requiring quarantine/manual review—never pick the first result.

## 6. Canonicalizing Data Before Comparison

Two values can differ as strings yet be equivalent under business or schema rules. Conversely, two nearly identical strings can carry different meanings.

Examples:

- `LAN@example.org` and `lan@example.org` may be treated as equivalent by email policy.
- DNs may format components differently yet be equivalent under DN matching rules.
- Phone numbers vary in spaces, dashes, or country codes.
- An empty string and an absent attribute are two different states.
- Multi-valued attributes may return values in arbitrary order.

Define field-specific canonicalization:

| Field | Suggested Comparison Rule | What to Avoid |
|---|---|---|
| `DN` | Parse into `LdapName`, compare by DN semantics | Naive raw string comparison |
| `employeeId` | Trim/format per employee-code contract | Arbitrary case folding if IDs are case-sensitive |
| `mail` | Confirmed domain/application policy | Blind case folding on the local-part |
| `telephoneNumber` | Normalize per numbering plan and extension | Stripping all characters without preserving extensions |
| group membership | Compare sets of parsed/normalized DNs | Comparing `List` order |
| timestamp | Parse into `Instant`/offset with explicit timezone | Comparing strings in different formats |

Canonicalization must be applied consistently at write time, read time, and reconciliation time. Do not mutate source data solely to make comparisons easier without a proper migration.

## 7. Classifying Conflicts

| Conflict Type | Example | Question to Answer |
|---|---|---|
| Concurrent update | Two admins edit `mail` simultaneously | Who has write authority over this field? |
| Stale write | An old job writes an earlier snapshot | Which revision was read? |
| Source conflict | HR and CRM supply two different phone numbers | Which source is authoritative? |
| Format conflict | One source sends `ACTIVE`, another sends `active` | What is the canonical value? |
| Identity conflict | Two entries share the same `employeeId` | Is there a duplicate or an unhandled DN rename? |
| Delete/update conflict | One source deletes a user while another updates `mail` | Does delete win or should it be retained? |
| Multi-valued conflict | Two sources modify membership | Merge by union, remove-wins, or another policy? |
| Replication conflict | Two writable replicas accept near-simultaneous edits | Which server/vendor rule decides? |
| Schema conflict | A source sends a disallowed attribute | Update schema/mapping or reject data? |

Do not apply one algorithm to every conflict type. For instance, set union makes sense for low-risk tags but not necessarily for group membership, where granting versus revoking permissions carries security impact.

## 8. Conflict Resolution Strategies

| Strategy | How It Works | Best Suited When | Risks |
|---|---|---|---|
| Single writer | Only one source may write the field | Data has a clear owner | Must block out-of-policy writers |
| Field ownership | Each source owns a subset of attributes | Multiple systems manage distinct parts | Requires clear schema/contract |
| Source priority | Higher-priority source wins | Fixed business hierarchy exists | Higher-priority source could still emit stale data |
| Version-based | Write only if expected revision matches | Reliable versions and conditional writes exist | Requires control/lock support |
| Merge | Combine changes via rules | Dataset has clean merge semantics | Add/remove collisions need explicit policy |
| Last-write-wins | Pick newer timestamp | Reliable clocks and event timestamps exist | Clock skew, precision limits, replays |
| Manual resolution | Route to an operator queue | Sensitive privileges or identity conflicts | Increases resolution latency |

### Field Ownership Example

If HR owns `employeeStatus`, LDAP is merely a projection. When IT edits `employeeStatus` directly in LDAP, reconciliation detects the mismatch and restores the HR value. You can audit the LDAP edit as external drift for investigation, without elevating that edit into a source of truth.

If IT owns `telephoneNumber`, LDAP changes should sync back to JDBC. HR must not push full employee snapshots that overwrite this field.

## 9. Why Last-Write-Wins Is Not Simple

Last-write-wins (LWW) selects the value with the highest timestamp. This is trustworthy only when timestamps accurately reflect business order and sources share reliable clocks and precision.

Example:

~~~text
09:00:00.900 HR writes mail A
09:00:01.100 IT writes mail B
09:00:00.500 Old job replays mail C
~~~

If timestamps are client-supplied, an old job can carry a newer timestamp due to clock skew or late retries. If timestamps have only second-level precision, two distinct edits can share the exact same timestamp.

LWW requires defining:

- Is the timestamp event creation time or server receipt time?
- Who issues timestamps and how are clocks synchronized?
- What is the timestamp precision?
- How are ties broken when two events share the same timestamp?
- Are late-arriving events allowed to overwrite?
- Are user edits distinguished from batch replays?

Never use the LDAP operational attribute `modifyTimestamp` as a global version across multiple servers. It helps observe modifications, but is not a distributed logical clock or standard compare-and-swap token.

When reliable ordering is needed, prefer owner-issued revisions/sequences checked atomically at write time. With multiple independent writers, version vectors or conflict ledgers may be required, though complexity rises significantly.

## 10. Revisions and Optimistic Concurrency

One way to detect stale writes is storing an application-managed revision, such as a custom `appRevision` attribute:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: appPersonAux
uid: lan
cn: Tran Thi Lan
sn: Tran
appRevision: 41
employeeStatus: active
~~~

`appRevision` is an example custom attribute. Your test directory must declare the attribute and corresponding auxiliary `objectClass`; do not assume standard schemas include it.

Optimistic concurrency flow:

1. Client reads entry and receives revision `41`.
2. Client computes the update.
3. Client sends a conditional Modify requiring revision to still equal `41`.
4. The same `ModifyRequest` updates the field and sets revision to `42`.
5. If revision is no longer `41`, the server rejects the entire operation.
6. Client re-reads, analyzes the conflict, and decides whether to merge/retry.

If a client simply reads the revision and then sends an unconditional Modify, another writer can mutate the entry between the two steps. That is check-then-act with a race condition, not atomic optimistic concurrency.

All writers must obey the convention of incrementing the revision. If an admin or another application updates a field without bumping `appRevision`, that stale write goes undetected.

## 11. LDAP Assertion Control: Server-Side Conditional Updates

RFC 4528 defines the LDAP Assertion Control with OID `1.3.6.1.1.12`. The client sends a BER-encoded LDAP filter as a precondition. The server executes the update only if the assertion evaluates true against the target entry; if false or undefined, the server returns result code `assertionFailed` (`122`) and skips the operation.

Example condition:

~~~text
(appRevision=41)
~~~

The client wants to update `employeeStatus` and revision:

~~~text
Assertion: appRevision must equal 41

Modify:
  REPLACE employeeStatus = suspended
  REPLACE appRevision = 42
~~~

The assertion is evaluated atomically as part of the update. This enables test-and-set on a single entry with zero race window between reading the revision and writing.

### Server Support and Criticality

- Check RootDSE `supportedControl` for OID `1.3.6.1.1.12`.
- When the control is marked critical, an unsupported server must reject the operation rather than ignoring it silently.
- If the control is non-critical and the server ignores it, the update executes unconditionally—dangerous for optimistic concurrency.
- The assertion protects only the single target-entry operation; it does not create a multi-DN transaction.
- The control does not replace authorization/ACLs.

### Using `LdapTemplate` to Access `LdapContext`

Spring LDAP provides `LdapTemplate.executeReadWrite(ContextExecutor)` to run operations on a template-managed `DirContext`. When the JNDI provider returns an `LdapContext`, you can attach request controls and run Modify on that same context:

~~~java
private static final String ASSERTION_OID = "1.3.6.1.1.12";

public void updateStatusIfRevisionMatches(
        Name personDn,
        long expectedRevision,
        EmploymentStatus nextStatus) {

    byte[] assertionFilterBer =
            assertionFilterEncoder.encodeEquals(
                    "appRevision",
                    Long.toString(expectedRevision));

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute(
                        "employeeStatus",
                        nextStatus.directoryValue())),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute(
                        "appRevision",
                        Long.toString(expectedRevision + 1)))
    };

    ldapTemplate.executeReadWrite(ctx -> {
        if (!(ctx instanceof LdapContext ldapContext)) {
            throw new IllegalStateException(
                    "Provider does not expose LdapContext controls");
        }

        Control[] previousControls = ldapContext.getRequestControls();

        try {
            ldapContext.setRequestControls(new Control[] {
                new BasicControl(
                        ASSERTION_OID,
                        true,
                        assertionFilterBer)
            });

            ldapContext.modifyAttributes(personDn, changes);
            return null;
        } finally {
            ldapContext.setRequestControls(previousControls);
        }
    });
}
~~~

This is an integration pattern; `assertionFilterEncoder` is an adapter you must implement using a tested LDAP SDK/BER encoder. The control value must be the BER encoding of an LDAP Filter per RFC 4528, **not UTF-8 bytes of the filter string**. Never pass raw filter string bytes assuming the server will understand them.

`BasicControl` holds the OID, criticality, and BER control value. `setRequestControls` applies controls to the next operation on the context. The pattern saves and restores previous controls in `finally` to avoid leaking onto subsequent operations if the context is pooled. If the provider does not expose `LdapContext` or lacks assertion control support, fail closed and switch to another locking/serialization strategy.

### Handling `assertionFailed`

When the server returns `assertionFailed` (`122`):

1. Do not retry the same modification with the stale revision.
2. Re-read the entry and its current revision.
3. Inspect which fields changed and from which source.
4. Apply ownership/merge policy.
5. Construct a new modification with the new revision if the conflict auto-resolves.
6. Otherwise, write to the conflict ledger and route to manual review.

Never treat `assertionFailed` as an ordinary transient fault. It is an intentional concurrency-conflict signal.

## 12. Repository and `LdapTemplate` Play Different Roles in Reconciliation

`LdapRepository` fits routine CRUD and entity queries. `LdapTemplate` shines when you need to:

- Select exact attributes to read.
- Build conditional queries/filters.
- Send `ModificationItem` updates for targeted attributes.
- Access JNDI contexts/controls via callbacks.
- Execute DN-based operations and inspect result codes.

Never assume `repository.save(entity)` automatically checks versions or resolves multi-source conflicts. When conditional updates are required, use a mechanism verified at the LDAP protocol/server layer or funnel all writes through a single writer service.

Example targeting a single owned field:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", canonicalPhone))
};

ldapTemplate.modifyAttributes(personDn, changes);
~~~

Avoid reading an entire entity, modifying one field, and saving the whole entity if other fields may have just been modified by another source. Writing only attributes owned by the workflow reduces accidental overwrites. Still, targeted modify alone cannot stop two writers editing the exact same field; add revisions/assertions or a single writer where needed.

## 13. Merging Multi-Valued Attributes

For multi-valued attributes, define per-element semantics.

Group membership example:

~~~text
Read state:        {lan, binh}
Source A adds minh: {lan, binh, minh}
Source B removes binh: {lan}
~~~

If you blindly take the union, the result is `{lan, binh, minh}` and B's removal is lost. Under remove-wins, the result can be `{lan, minh}`. Under add-wins, a removed item might reappear.

Common policies:

| Policy | Outcome When Adding & Removing Same Element | Best Suited For |
|---|---|---|
| Add-wins | Keeps the element | Low-sensitivity tags/metadata |
| Remove-wins | Removes the element | Privileges where revocation takes priority |
| Source owner wins | Membership-owning source decides | Groups managed by identity governance |
| Explicit operation log | Processed per event/version and actor | Strictly audited memberships |
| Manual conflict | Does not auto-merge | High-impact / privileged entitlements |

For access permissions, the policy must be signed off by the security owner. Never default to union if it could preserve a revoked entitlement.

When adding or removing a single value in LDAP, use `ADD_ATTRIBUTE` or `REMOVE_ATTRIBUTE` on that specific value instead of replacing the entire set. Even then, with two concurrent writers, you still need policies/versions for duplicates, add/remove ordering, and ownership.

## 14. Delete Conflicts and Tombstones

Deletions are harder to reconcile than updates because the entry disappears while another source may still hold an old record.

Example:

1. HR terminates a contract and requests account disablement.
2. A lagging old job still sees the employee in an older snapshot.
3. The old job recreates the deleted LDAP entry.

Never interpret "entry not found" as a business requirement to recreate it. Maintain an explicit lifecycle state.

One approach is a business soft-delete / tombstone:

~~~text
employeeId: E-1042
lifecycleState: DEPROVISIONED
deletedAt: 2026-11-26T10:15:00Z
sourceRevision: 83
~~~

The tombstone can reside in JDBC or a durable event ledger. It records that the identity was deprovisioned so stale jobs never resurrect the entry.

Deletion workflow:

1. Record `DEPROVISIONED` state and new revision at the authoritative source.
2. Emit disable/delete event.
3. Worker validates revision and identity.
4. Disable or delete the LDAP entry per retention policy.
5. Record outcome and keep the tombstone long enough for all consumers to pass stale events.
6. Purge the tombstone only after the configured replay/reconciliation window.

LDAP has no single universal soft-delete semantics across all servers. Tombstones and deleted objects in Active Directory follow vendor-specific mechanics. Applications should decouple business lifecycle from whether an entry currently exists in the DIT.

## 15. Renames/Moves and Identity Conflicts

DNs can change via renames or moves. Reconciliation must distinguish:

- The same identity moving to a new DN.
- An old entry deleted and a new entry created.
- Two different entries accidentally sharing the same business key.
- A stale job writing to an old DN after a rename.

Persist a mapping:

| Business Key | Directory Identity | Current DN | Revision |
|---|---|---|---|
| `E-1042` | `entryUUID`/`objectGUID` | `uid=lan,ou=employees,...` | `83` |

When the DN changes:

1. Resolve by business key or stable directory identifier.
2. Confirm the target entry is genuinely the same identity.
3. Update the DN mapping in JDBC.
4. Emit a DN-change event to dependent consumers.
5. Invalidate caches keyed by the old DN.
6. Never auto-create a new entry simply because an old DN lookup returned nothing.

If a directory lacks a lifecycle-stable identifier, the application needs dedicated rename/move rules and its own mapping ledger.

## 16. Product-Specific Operational Attributes and Version Markers

No single standard version attribute works identically across every LDAP server.

| Directory | Common Metadata | Usage and Limitations |
|---|---|---|
| Generic LDAP | `modifyTimestamp`, `createTimestamp` | Operational timestamps; helpful for observation, not global revisions/locks |
| OpenLDAP | `entryCSN`, `contextCSN` | Change sequence metadata tied to `syncrepl`/replication; should not be treated as a portable app-level version |
| Active Directory | `uSNChanged` | Per-DC USN; not replicated, cannot be compared directly across DCs |
| Active Directory | `whenChanged`, replication metadata | Useful for inspection/audits under AD semantics; does not replace app assertion/version contracts |
| Application | `appRevision` / custom version | Can serve as an optimistic token if all writers comply and the server supports conditional updates |

### Active Directory `uSNChanged`

Microsoft documents `uSNChanged` as an update sequence number assigned by the local domain controller. It increments per change on that DC and is **not replicated**. Never compare `uSNChanged` across two DCs as a global ordering. When using it for change tracking, bind the watermark to the specific DC/invocation context and follow AD guidance.

### OpenLDAP `entryCSN` / `contextCSN`

OpenLDAP uses `entryCSN` to track entry changes and `contextCSN` to represent naming-context sync state in `syncrepl`. These values serve the replication engine; they do not replace business revisions or conflict-arbitration policies between JDBC and LDAP.

## 17. LDAP Content Synchronization and Incremental Change Feeds

RFC 4533 defines the LDAP Content Synchronization Operation. Clients can:

- Run `refreshOnly` for an initial pull or to poll changes.
- Pass `syncCookie` to resume a sync session.
- Use `refreshAndPersist` to receive notifications as entries change.
- Receive `add`, `modify`, and `delete` states via sync controls.

RFC 4533 is **Experimental**, not an Internet Standards Track RFC. The server must support the extension and the client must implement the controls. Do not assume every directory or Spring Data LDAP repository provides this sync abstraction automatically.

Key points:

- Sync cookies hold resumption state; store durably and update in order.
- DNs can change; RFC 4533 uses entry UUIDs to identify entries more stably than DNs within the sync stream.
- The server may request a full refresh if incremental sync cannot continue.
- Change notifications update replicas, but do not decide which source owns a business field.
- Refresh/persist does not form a transaction with JDBC.
- Keep the same base, scope, filter, and attribute projection within a sync session per protocol rules.

OpenLDAP `syncrepl` implements LDAP Sync with cookies, `entryCSN`/`contextCSN`, and `refreshOnly`/`refreshAndPersist`. That is a directory-server capability, not an out-of-the-box `LdapRepository` CRUD feature.

## 18. Reconciliation Loop Architecture

A reconciliation loop can be structured into these steps:

~~~mermaid
flowchart TD
    A["Load source state + version"]
    B["Load target LDAP state"]
    C["Resolve stable identity"]
    D["Canonicalize fields"]
    E["Apply ownership / merge policy"]
    F{"Conflict resolvable?"}
    G["Create conflict record"]
    H["Build desired-state diff"]
    I["Conditional LDAP update"]
    J{"Update succeeded?"}
    K["Read back / verify"]
    L["Record checkpoint + audit"]
    M["Retry or re-read latest state"]
    A --> B --> C --> D --> E --> F
    F -->|No| G
    F -->|Yes| H --> I --> J
    J -->|Yes| K --> L
    J -->|Assertion failed / stale| M --> B
~~~

Each iteration must:

1. Read a revision-tagged snapshot from the authoritative source.
2. Read current LDAP state by business key.
3. Verify identity and check for duplicates.
4. Canonicalize fields before comparing.
5. Apply ownership/merge policies.
6. Build a diff containing only workflow-owned attributes.
7. Perform conditional writes when version tokens exist.
8. Read back or verify the result.
9. Persist audit records and checkpoints.
10. Route unresolvable conflicts to a review queue.

If conditional writes are unavailable, serialize all writers through a single service/queue or accept race conditions and re-reconcile. Never assume read-then-write is atomic.

## 19. Incremental Sync, Watermarks, and Checkpoints

At scale, avoid continuous full scans when a reliable change feed exists. You can use a watermark:

~~~text
lastCompletedWatermark = 5000

Read changes where sourceSequence > 5000
Apply each change idempotently
Persist new checkpoint only after durable application
~~~

Checkpoints must be scoped by:

- Source system/instance.
- Directory server/DC or replication provider.
- Search base, scope, filter, and attribute projection.
- Sync cookie or sequence/watermark.
- Update timestamp.
- Parser/mapping version.

Critical rules:

- Advance the checkpoint only after every prior change is durably persisted or routed to the conflict/dead-letter ledger.
- Handle duplicate events idempotently.
- When events arrive out of order, use revision/source sequence to drop stale updates.
- When a cookie expires or the server requests refresh-required, run a controlled full refresh.
- Changing filters/scopes usually requires starting a new sync session and reconciling corresponding content.
- Never reuse a watermark from one DC to continue polling another DC unless server semantics explicitly allow it.

## 20. Conflict Ledger and Audit Trail

Never just log an exception and drop a conflict. Store an investigable, replayable record:

| Field | Purpose |
|---|---|
| `conflictId` | Unique conflict identifier |
| `businessKey` | Affected employee/object |
| `sourceSystem` | Source emitting the change |
| `targetSystem` | Reconciled target system |
| `attributeName` | Conflicting field |
| `observedSourceVersion` | Source revision |
| `observedTargetVersion` | Target revision |
| `sourceValueHash` | Hash/identifier of source value if needed |
| `targetValueHash` | Hash/identifier of target value |
| `policy` | Policy applied or awaiting approval |
| `status` | `OPEN`, `RESOLVED`, `REJECTED`, `RETRY` |
| `createdAt`/`resolvedAt` | Investigation timeline |
| `resolutionActor` | Service or human approver |

Avoid storing plaintext passwords, tokens, certificates, or full PII unnecessarily. If snapshots must be kept for auditing, enforce encryption, access control, and retention.

Resolved conflicts should retain the policy and version used to resolve them. This explains why current data holds its value and prevents the same conflict from looping endlessly.

## 21. Idempotency and Handling Duplicate Events

Incremental sync, queues, and retries typically provide at-least-once delivery. The same event may arrive multiple times.

An idempotent consumer should:

1. Use `eventId`/`sourceRevision` as the deduplication key.
2. Track `lastAppliedRevision` per business key and source.
3. Ignore events whose revision is less than or equal to the already-applied revision.
4. When revisions jump with a gap, check whether a fresh snapshot fetch is needed.
5. Mark applied only after LDAP state is verified or the operation is accepted per contract.
6. Record outcomes per event so retries never repeat side effects.

Never rely solely on timestamps as dedup keys when multiple events can share a timestamp or events are replayed.

For Add entry, if `entryAlreadyExists` occurs, re-read and compare business key/desired state. For Delete, `noSuchObject` may mean the target state is already achieved. For Modify, a timeout is an unknown outcome—re-read before re-sending.

## 22. Handling Conflicts When Multiple LDAP Replicas Accept Writes

When multiple LDAP servers are writable, replication conflict resolution operates as a separate layer.

For instance, Active Directory multi-master replication maintains per-attribute metadata and version/time/originating-invocation rules to resolve updates. OpenLDAP multi-provider replication uses CSNs and SIDs via `syncrepl`. Details vary across products and versions.

Applications should:

- Write through endpoints designed for writable updates matching the operational topology.
- Avoid reading from a lagging replica and writing stale snapshots to another writer.
- Understand replication convergence and read-after-write lag.
- Never compare vendor-internal metadata as if they were portable versions.
- Verify writes against a writer/replica aligned with consistency requirements.
- Enforce business-layer ownership/versioning whenever multiple systems act as writers.

Reconciliation between JDBC and LDAP must distinguish app dual-write conflicts from internal directory replication conflicts. Otherwise, the app can endlessly "correct" state that directory replication is still converging on.

## 23. Service Code Pattern: Reconciling an Owned Field

Suppose HR owns `employeeStatus`. The service reads desired state from the source and compares against LDAP; if they differ, it updates only this attribute.

~~~java
public ReconcileResult reconcileEmployeeStatus(
        EmployeeSnapshot source,
        DirectoryPerson current) {

    if (!source.employeeId().equals(current.getEmployeeId())) {
        return ReconcileResult.identityConflict();
    }

    EmploymentStatus desired = source.employmentStatus();
    EmploymentStatus actual = current.getEmploymentStatus();

    if (desired == actual) {
        return ReconcileResult.noChange();
    }

    return ReconcileResult.updateRequired(
            source.revision(),
            actual,
            desired);
}
~~~

The snippet above only computes a decision without writing to LDAP. The service writes per policy:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute(
                    "employeeStatus",
                    decision.desired().directoryValue()))
};

// If an assertion control is available, attach the expected revision to the same Modify.
ldapTemplate.modifyAttributes(personDn, changes);
~~~

If HR is the sole owner and all LDAP edits are treated as drift, you can overwrite with the HR snapshot value. If another writer is allowed to edit the same field, add revisions/assertions or route conflicts to review. Never treat an earlier read result as proof that the state is still unchanged at Modify time.

## 24. Observability and Operations

Monitor reconciliation using PII-free metrics:

- `reconciliation_runs_total{source,target,result}`
- `reconciliation_entries_scanned`
- `reconciliation_entries_changed`
- `reconciliation_conflicts_total{attribute,policy}`
- `reconciliation_assertion_failed_total`
- `reconciliation_stale_events_total`
- `reconciliation_retry_total{reason}`
- `reconciliation_dead_letter_total`
- `reconciliation_checkpoint_age_seconds`
- `reconciliation_lag_seconds`

The names above are suggested metrics, not built-in Spring LDAP metrics.

Dashboards should display:

- Open conflict count and oldest conflict age.
- Ratio of auto-resolved vs. manual conflicts.
- Late, duplicate, and stale events skipped.
- Current checkpoint and time of the latest full refresh.
- `assertionFailed` rate.
- Entries with duplicate business keys.
- Convergence time after a source change.
- Active tombstone count.

Never use DNs, emails, or `employeeId` values as high-cardinality metric labels. Logs may include correlation IDs/conflict IDs and policy-protected business keys.

## 25. Security and Write Permissions

Reconciliation jobs often hold broad privileges because they read and update many entries. Minimize permissions:

- Bind identity can read/write only the OUs and attributes within the job's responsibility.
- Prevent the job from modifying attributes owned by other sources.
- Separate read credentials from write credentials if policy requires.
- Use TLS and verify certificates.
- Validate business keys before constructing DNs via proper DN APIs.
- Use filter builders or an LDAP SDK to encode assertion filters.
- Never accept raw LDAP filters from users.
- Protect the conflict ledger and outbox from unauthorized access.
- Audit manual resolutions with actor, reason, and revision.
- Provide a kill switch to halt reconciliation if widespread erroneous writes occur.

A single mapping or ownership-policy bug can overwrite thousands of entries. Before enabling in production, run dry-runs, cap per-batch entry counts, canary by OU, and prepare stop/rollback procedures.

## 26. Testing Reconciliation and Conflicts

### Functional Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Two sources update differently owned fields | Each field follows its respective owner |
| Old event arrives after newer event | Stale event is ignored |
| Duplicate event delivered twice | Zero repeated side effects |
| Two writers use same revision | Only one conditional modify succeeds |
| Assertion revision is stale | `assertionFailed`; re-read and resolve |
| LDAP lacks assertion control support | Fail closed or route through writer queue |
| Two entries share same business key | Identity conflict; never pick arbitrarily |
| DN is renamed | Business-key mapping updates; no duplicate created |
| Absent attribute vs. empty string | Distinguished per contract |
| Concurrent add and remove on membership | Configured add-wins/remove-wins/owner policy applies |
| Delete arrives before stale update | Tombstone prevents entry resurrection |
| Sync cookie becomes invalid | Controlled full refresh executes |
| Lagging replica | Does not overwrite with stale snapshot |
| Manual resolution | Audits actor, policy, and revision |

### Race Condition Test with Assertion Control

1. Create an entry at revision `10`.
2. Two clients both read revision `10`.
3. Client A sends Modify with assertion `revision=10` and updates revision to `11`.
4. Client B sends Modify with assertion `revision=10`.
5. Confirm A succeeds and B receives `assertionFailed`.
6. B re-reads revision `11` and re-evaluates the conflict.
7. Verify zero partial updates from B were persisted.

Run tests against a real LDAP server supporting Assertion Control; mocking `LdapTemplate` does not prove the server enforces atomic control evaluation.

### Testing Incremental Sync

If implementing RFC 4533 or a vendor-specific change feed:

- Test initial refresh.
- Test add/modify/delete notifications.
- Test DN rename.
- Test reconnect and cookie resume.
- Test invalid cookie / refresh-required.
- Test duplicate and out-of-order events.
- Test that checkpoints advance only after durable apply.
- Test that changing search base/filter starts a new session.

## 27. Common Mistakes

| Symptom | Root Cause | Resolution |
|---|---|---|
| Sync job overwrites IT-managed field | Missing field ownership | Create ownership matrix and update only owned fields |
| Stale snapshot overwrites newer data | Missing revisions / conditional writes | Assertion Control or single-writer |
| Newer timestamp holds older data | Clock skew or event replay | Use source revision/sequence |
| Broken DN comparison | Comparing raw strings | Parse with `LdapName` |
| Rename creates duplicates | Using DN as business identity | Use business key / stable directory ID |
| Deleted entry reappears | Stale event recreates entry | Tombstones and revisions |
| Group membership drops changes | Replacing entire set | Operation log/policy and conditional add/remove |
| `uSNChanged` differs across DCs | Local non-replicated attribute | Scope watermarks per DC |
| `entryCSN` used as app version | Confusing replication metadata with business version | Introduce dedicated `appRevision` |
| Sync cookie rejected | Session/cookie expired | Controlled full refresh |
| Assertion Control ignored | Non-critical control or unsupported server | Check `supportedControl` and fail closed |
| Infinite conflict loop | Missing ledger or policy | Persist conflict state and bound retries |
| Reconciliation repairs wrong replica | Misunderstanding topology/replication lag | Pick writer and consistency policy carefully |
| Unaudited manual edits | Missing conflict ledger | Record actor, reason, and revision |

## 28. Practical Exercise

**Context:** An HR system uses JDBC as the authoritative source for `employeeId`, `departmentNumber`, and `employeeStatus`. LDAP is managed by IT for `telephoneNumber` and group membership. A bidirectional sync job runs every 5 minutes.

Execute against a test database and test directory:

1. Write an ownership matrix covering at least six attributes.
2. Add custom `employeeId` and `appRevision` attributes to the test schema, or use organization-approved attributes.
3. Create a user entry and persist the `employeeId ↔ DN ↔ stable directory identifier` mapping.
4. Write canonicalizers for DN, email, phone, and multi-valued membership.
5. Have two sources concurrently update `employeeStatus` and `telephoneNumber`; verify field ownership decides the winner.
6. Simulate a stale event arriving after a newer event; use `sourceRevision` to discard the stale event.
7. Inspect RootDSE `supportedControl` for Assertion Control OID `1.3.6.1.1.12`.
8. Use `LdapTemplate.executeReadWrite` and JNDI `LdapContext` to send a conditional Modify using a tested BER encoder.
9. Run two concurrent clients with the same revision; confirm only one update succeeds.
10. Add a conflict ledger tracking `assertionFailed`, duplicate identities, and manual reviews.
11. Simulate a DN rename; confirm reconciliation does not create a duplicate entry.
12. Simulate a delete followed by a stale event; verify the tombstone prevents recreation.
13. Create a multi-valued membership conflict; apply the chosen add-wins/remove-wins or owner policy.
14. If your directory supports LDAP Content Sync, test initial refresh, cookies, modify/delete, and reconnect; note RFC 4533's Experimental status.
15. Implement full reconciliation and checkpointed incremental reconciliation jobs.
16. Simulate replica lag and verify the job never writes a stale snapshot back to a writer.
17. Measure conflict count, stale event count, checkpoint age, convergence lag, and manual review count.
18. Write a runbook for halting jobs, replaying events, and resolving widespread conflicts.

**Completion criteria:** learners can explain authoritative sources per field, detect stale/concurrent writes, apply revisions and conditional assertion controls properly, distinguish change feeds from conflict resolution, and build reconciliation with auditing, tombstones, checkpoints, and race-condition tests.

## 29. Summary and References

Data reconciliation is more than finding two differing values and picking one. A system must know **who owns each field, whether two values belong to the same identity, which version is newer by trusted rules, and whether updates apply atomically against what was read**.

Principles to remember:

- Define the system of record and field ownership before syncing.
- Use business keys / stable identifiers; DNs can change.
- Canonicalize according to each field's schema and contract.
- Never rely on client timestamps as global ordering without guaranteed clocks and semantics.
- Use revisions and LDAP Assertion Control for conditional updates when supported by the server.
- Never confuse assertion control with LDAP transactions or change synchronization.
- Retain tombstones to prevent stale events from recreating deprovisioned entries.
- Persist sync cookies/checkpoints durably and advance only after successful apply.
- Distinguish application-level conflicts from directory-server replication conflicts.
- Maintain a conflict ledger, auditing, retries, reconciliation, and manual review.
- Test race conditions against a real LDAP server, not solely mocked repositories.

References:

- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): conditional operations, atomic assertion evaluation, and the `assertionFailed` result code.
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533): `refreshOnly`, `refreshAndPersist`, `syncCookie`, and add/modify/delete states; currently Experimental status.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `executeReadWrite` and managed `DirContext` access.
- [Spring LDAP — ContextExecutor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextExecutor.html): callback executing operations on `DirContext`.
- [OpenLDAP 2.6 Administrator's Guide — Replication](https://openldap.org/doc/admin26/replication.html): `syncrepl`, `entryCSN`, `contextCSN`, `refreshOnly`, and `refreshAndPersist`.
- [Microsoft Learn — Polling for Changes Using uSNChanged](https://learn.microsoft.com/en-us/windows/win32/ad/polling-for-changes-using-usnchanged): using `uSNChanged` and limitations because values are not replicated across DCs.
- [Microsoft Open Specifications — uSNChanged](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adls/b2bce146-f6e3-4d68-8348-3b71aeafdc9d): USN attribute assigned by the local directory and not replicated.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repository abstraction and Spring Data LDAP configuration.
