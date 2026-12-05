# Synchronizing LDAP Data with Other Systems

## 1. From Directory Queries to Synchronization

An application using **Spring LDAP** may fetch employee information from a directory, while an HR system manages employment contracts, an Identity Management (IdM) system manages accounts, and a business application manages per-workspace permissions. These systems often share some fields, yet **do not share the same responsibilities or data lifecycles**.

For example, HR creates an employee; IdM provisions an account under **ou=people,dc=example,dc=org**; LDAP stores **uid**, **cn**, **mail**, **entryUUID**, and groups. The Spring Boot application must maintain an identity projection in PostgreSQL to display names, link operational history, and check permissions. When an employee transfers departments, the entry's DN may change while remaining the same person. When an account is disabled or deleted, the application must handle access rights without destroying audit records.

**Synchronization** is the process of detecting changes, transforming schemas, updating target systems, handling errors and conflicts, and verifying outcomes. A single **LdapTemplate.search()** call only solves fetching data. A complete solution must tolerate network failures, duplicate events, out-of-order updates, missing read permissions, DN changes, replication lag, and crash recovery.

This topic belongs to the **Application Design** chapter of **Spring LDAP**. Its scope covers designing data boundaries, accessing directories via **ContextSource**, **LdapTemplate**, **LdapClient**, or ODM, controlling DNs/schemas/filters, TLS, pooling, error handling, and safe directory access testing.

## 2. Mapping Authoritative Data Sources

Before choosing a sync mechanism, identify the **system of record** for each field. The directory holds identity data, but it is not automatically the write authority for every employee-related attribute.

| Data | Primary Write Source in Example | Flow to Target | Rule |
| --- | --- | --- | --- |
| Employee ID, employment status, termination date | HR | HR → IdM / provisioning | Do not let the app modify HR records directly |
| Entry identifier, account status, login | IdM/LDAP | LDAP → application | Directory determines account status |
| Work email, display name | HR or IdM, per organizational policy | Primary source → LDAP → app | Only one system decides the canonical value |
| Organizational LDAP groups | IdM/LDAP | LDAP → policy or projection | Do not treat every group as a business role |
| Workspace roles | Business application | Application DB | Do not overwrite with LDAP groups |
| Notification settings, personal nickname | Business application | Application DB → consuming services | Do not push back to LDAP without a contract |

Three common patterns:

1. **Inbound LDAP → app:** sync profiles, account statuses, or groups into a **read model/projection** in the application DB.
2. **Outbound HR/app → LDAP:** provisioning commands create/modify/disable entries or groups allowed by the target; requires ACLs and idempotency.
3. **Controlled bidirectional:** use only when per-attribute write ownership and conflict-resolution policies are defined. Never assume "last writer wins by server clock."

If both sides can edit **mail**, a delayed old event can overwrite a newer address, or edits can bounce back and forth in a loop. The contract must specify **field owner, data direction, event origin, idempotency key, and expected version** where needed.

## 3. Port–Adapter Architecture for Synchronization Flows

~~~mermaid
flowchart TB
    HR["HR / IdM"]
    COMMAND["Provisioning application handler"]
    WRITEPORT["DirectoryWritePort"]
    WRITEADAPTER["Spring LDAP write adapter"]
    DIRECTORY[("LDAP directory")]
    READADAPTER["Spring LDAP reader / change feed"]
    READPORT["DirectoryChangeSource"]
    SYNC["Sync orchestrator"]
    PROJECTION["ProjectionWriter"]
    DATABASE[("Application database")]
    CHECKPOINT[("Checkpoint / ledger")]
    POLICY["Domain policy / use cases"]

    HR --> COMMAND --> WRITEPORT
    WRITEPORT -. "implemented by" .-> WRITEADAPTER
    WRITEADAPTER --> DIRECTORY
    DIRECTORY --> READADAPTER
    READADAPTER -. "implemented by" .-> READPORT
    READPORT --> SYNC
    SYNC --> PROJECTION --> DATABASE
    SYNC --> CHECKPOINT
    POLICY --> DATABASE
~~~

The **LDAP adapter** understands DNs, RDNs, search bases, filters, schemas, LDAP controls, and JNDI/Spring LDAP exceptions. The **sync orchestrator** understands batching, retries, checkpoints, idempotency, and event-handling policies. **ProjectionWriter** handles SQL upserts, unique constraints, and concurrency control. **Domain services** consume only mapped models.

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| DirectoryChangeSource | Read change batches or snapshots, manage opaque LDAP cursors | Expose DirContext or raw NamingExceptions to the application |
| LdapPersonMapper | Convert LDAP attributes and identifiers into neutral models | Decide workspace membership permissions |
| SyncOrchestrator | Run batches, recover from failures, advance checkpoints only at the right time | Build filters or DNs by string concatenation |
| ProjectionWriter | Upserts, tombstones, version checks, and unique constraints | Manage LDAP connections |
| CheckpointStore | Persist progress and coordinate workers | Assume every LDAP cookie survives restarts forever |
| Reconciler | Compare source and target, detect missed changes | Bulk-delete after an incomplete scan |

Domain and application classes **must not import org.springframework.ldap, javax.naming, or Attributes/DirContextOperations**. Switching from **LdapTemplate** to **LdapClient** or ODM should remain confined to the adapter.

## 4. Stable Identifiers When Entries Change DNs

An LDAP entry might start at:

~~~text
uid=lan,ou=engineering,dc=example,dc=org
~~~

After a department transfer:

~~~text
uid=lan,ou=operations,dc=example,dc=org
~~~

If the application uses the DN as the user key, a move can look like deleting one person and creating another. Documents, roles, and history become detached from the original identity.

Reference entries by **directory source ID + stable entry ID**. Many OpenLDAP deployments provide the operational attribute **entryUUID**; Active Directory uses **objectGUID** (binary). Do not assume both systems share the same data type or ID lifecycle. Verify read permissions and confirm ID stability across renames/moves.

~~~java
// domain/DirectorySubject.java
package com.example.sync.domain;

import java.util.Objects;

public record DirectorySubject(String sourceId, String stableId) {
    public DirectorySubject {
        Objects.requireNonNull(sourceId, "sourceId");
        Objects.requireNonNull(stableId, "stableId");
        if (sourceId.isBlank() || stableId.isBlank()) {
            throw new IllegalArgumentException("Missing directory identifier");
        }
    }
}
~~~

In the target database, place a unique constraint on **(directory_source, directory_subject_id)**. **current_dn** and **login** are mutable attributes. Moving OUs merely updates the path rather than creating a new principal.

**Note:** deleting and recreating an entry, switching directories, or migrating data can generate a new stable ID. If identities must remain linked across migrations, use a verified mapping table and reconciliation workflow; never automatically merge accounts based on matching email or login.

## 5. Choosing Full Scans, Incremental Feeds, and Reconciliation

| Mechanism | When to Use | Benefits | Risks |
| --- | --- | --- | --- |
| **Full snapshot scan** | Initial projection seeding, periodic verification | Covers all data within scan scope | Resource-intensive; entries may mutate across pages |
| **Incremental sync** | Reading recent changes from a supported source | Low latency and reduced load | Requires cursors, retention, and reliable resume |
| **Periodic reconciliation** | Recovering dropped events or mapping drift | Detects divergence after outages | Must avoid false deletes if a scan is incomplete |

There is **no single standard change feed available across every LDAP server**:

- **LDAP Content Synchronization (RFC 4533)** can be used when supported and configured on the server. Test cookies, refresh/persist modes, and actual read permissions.
- **Active Directory DirSync** is an AD-specific LDAP control with its own cookie semantics and access permissions.
- Some products offer **persistent search**, changelogs, or proprietary notifications; availability and event semantics vary.
- **modifyTimestamp** helps in limited queries, yet **does not guarantee entry-deletion sync, global ordering, or zero missed updates**. Timestamp resolution, replication, and concurrent writes must be evaluated.

In Active Directory, **uSNChanged** is scoped to a single domain controller; never use a USN read from one DC as a global watermark across other DCs. Pinning cursors to endpoints/servers and handling failover recovery must follow AD's documented mechanics.

A common pattern is: **initial full scan → incremental feed if available → periodic reconciliation**. When a cookie expires or the incremental feed can no longer be trusted, reinitialize per the server's procedure and reconcile the projection.

## 6. Search Scope, Pagination, and LDAP Server Load

Do not issue a single **search()** to pull an entire large directory into a List. The LDAP server may enforce size limits, timeouts, or resource caps; partial results are dangerous if a job mistakes unread entries for deleted ones.

**Simple Paged Results Control (RFC 2696)** is supported by many LDAP servers, though not always enabled. Key principles:

1. Limit **search base, scope, filter**, and requested attributes. For example, scan only users under **ou=people**.
2. Choose a page size suited to server limits and application throughput; apply batching and backpressure.
3. **Page cookies are opaque**. Never alter a cookie or reuse it for another query; account for cookie lifetime and server affinity.
4. Pages **do not automatically form a consistent snapshot** if entries are added, deleted, or renamed during scanning. Reconciliation and feeds must tolerate duplicates and misses.
5. Configure connect/read timeouts, bounded retries, backoff, and confirm a complete scan before evaluating deletions.

Spring LDAP provides search APIs and **DirContextProcessor**, such as paged-results processors in supported library versions. Test cookie extraction and context reuse against a real server; **LdapClient** and ODM do not alter the server's paging/cookie semantics.

### Illustrative Query and Mapper for a Small Subtree

The following example introduces mapping and testing over a small subtree. **Do not use this method for large directories**; production requires a paginated reader or change feed as described above.

~~~java
// infrastructure/ldap/DirectoryPersonSnapshot.java
package com.example.sync.infrastructure.ldap;

import com.example.sync.domain.DirectorySubject;

record DirectoryPersonSnapshot(
        DirectorySubject subject,
        String login,
        String displayName,
        String email
) {}
~~~

~~~java
// infrastructure/ldap/SpringLdapSmallDirectoryReader.java
package com.example.sync.infrastructure.ldap;

import com.example.sync.domain.DirectorySubject;
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

final class SpringLdapSmallDirectoryReader {
    private final LdapTemplate ldap;

    SpringLdapSmallDirectoryReader(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    List<DirectoryPersonSnapshot> readSmallSubtree() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail", "entryUUID")
                .where("objectClass").is("inetOrgPerson");

        return ldap.search(query,
                (ContextMapper<DirectoryPersonSnapshot>) ctx -> {
                    DirContextOperations entry =
                            (DirContextOperations) ctx;
                    String uid = required(entry, "uid");
                    String id = required(entry, "entryUUID");
                    return new DirectoryPersonSnapshot(
                            new DirectorySubject("corp-openldap", id),
                            uid,
                            entry.getStringAttribute("cn"),
                            entry.getStringAttribute("mail"));
                });
    }

    private static String required(
            DirContextOperations entry, String attribute) {
        String value = entry.getStringAttribute(attribute);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required LDAP attribute: " + attribute);
        }
        return value;
    }
}
~~~

Assuming **ContextSource.base = dc=example,dc=org**, **base("ou=people")** is relative to that base. **entryUUID** may require explicit selection and operational-attribute read permissions. If missing, raise a schema/ACL/data error rather than silently falling back to DN as a stable ID.

**LdapQueryBuilder** escapes filter values; for dynamic inputs, never concatenate strings like **"(uid=" + userInput + ")"**. When building DNs dynamically, use **LdapNameBuilder** or **LdapName**, never manual comma splitting/joining. DN escaping and filter escaping follow separate rules.

## 7. LDAP-Independent Change Batch Contract

The application-layer contract should express the **meaning of changes**, rather than returning raw LDAP cookies, ODM entities, or Attributes:

~~~java
// application/DirectoryChange.java
package com.example.sync.application;

import com.example.sync.domain.DirectorySubject;

public record DirectoryChange(
        DirectorySubject subject,
        Kind kind,
        String login,
        String displayName,
        String email,
        String sourceRevision
) {
    public enum Kind { UPSERT, DISABLE, DELETE }
}
~~~

~~~java
// application/DirectoryBatch.java
package com.example.sync.application;

import java.util.List;

public record DirectoryBatch(
        List<DirectoryChange> changes,
        String nextCursor,
        boolean moreAvailable
) {}
~~~

~~~java
// application/DirectoryChangeSource.java
package com.example.sync.application;

public interface DirectoryChangeSource {
    DirectoryBatch readNext(String cursor, int maxBatchSize);
}
~~~

In this example, **cursor** is an opaque type at the port. A specific feed may return a resumable cookie, whereas a page cookie from a full search session **is not itself a durable checkpoint**. The adapter must define when a cursor is valid, how it is persisted, and how to reinitialize after restore, failover, or expiry.

**sourceRevision should not be compared with String.compareTo by default.** If the source provides a monotonically increasing per-subject revision with clear semantics, write a matching comparator. Otherwise, store the revision solely for diagnostics and rely on reconciliation/re-reading target state rather than inferring order from timestamps or UUID strings.

In particular, a **full snapshot** does not emit DELETE events for absent records. Never treat "user missing from one page" as DELETE. Evaluate missing subjects only after an appropriately scoped full scan completes and passes guardrails.

## 8. Projection Writer, Idempotency, and Checkpoints

A job may crash after writing part of a batch to SQL. Advancing the checkpoint before writing the full batch drops events. Writing everything and crashing before updating the checkpoint replays the same batch. Therefore, the projection must be **idempotent**.

~~~java
// application/ProjectionWriter.java
package com.example.sync.application;

public interface ProjectionWriter {
    void applyIdempotently(DirectoryChange change);
}
~~~

~~~java
// application/SyncCheckpointStore.java
package com.example.sync.application;

public interface SyncCheckpointStore {
    String load(String stream);
    void advanceIfCurrent(
            String stream,
            String expectedPrevious,
            String nextCursor);
}
~~~

~~~java
// application/DirectorySyncJob.java
package com.example.sync.application;

import org.springframework.stereotype.Service;

@Service
public final class DirectorySyncJob {
    private static final String STREAM = "corp-ldap-people";
    private final DirectoryChangeSource source;
    private final ProjectionWriter projection;
    private final SyncCheckpointStore checkpoints;

    public DirectorySyncJob(
            DirectoryChangeSource source,
            ProjectionWriter projection,
            SyncCheckpointStore checkpoints) {
        this.source = source;
        this.projection = projection;
        this.checkpoints = checkpoints;
    }

    public boolean runOneBatch() {
        String previous = checkpoints.load(STREAM);
        DirectoryBatch batch = source.readNext(previous, 200);

        for (DirectoryChange change : batch.changes()) {
            projection.applyIdempotently(change);
        }

        // Only record the checkpoint after all records have been applied.
        checkpoints.advanceIfCurrent(
                STREAM, previous, batch.nextCursor());
        return batch.moreAvailable();
    }
}
~~~

**This is an illustrative algorithm**, assuming the source supports a durable, resumable cursor. For paging cookies valid only within a single query session, use a dedicated scan loop instead of persisting the cookie as a durable checkpoint. **CheckpointStore** must provide compare-and-set or claim/lease semantics so two workers do not accidentally advance the same stream.

The SQL projection needs a unique constraint on **(directory_source, stable_id)**. Upserts must ensure duplicate events do not create new rows; if the source provides comparable revisions, use them to prevent older events from overwriting newer ones. Otherwise, consider re-reading from the source or reconciling rather than blindly trusting arrival order.

Avoid keeping an SQL transaction open while waiting on LDAP network I/O unless truly necessary. You can write each entry in a short transaction and then commit the checkpoint, or commit the batch and checkpoint in one SQL transaction when supported by your database. Across two independent systems, retries and crash recovery remain necessary.

## 9. Why At-Least-Once and Crash Recovery Are Needed

~~~mermaid
sequenceDiagram
    participant Job as Sync job
    participant Feed as LDAP change source
    participant DB as Projection DB
    participant CP as Checkpoint store

    Job->>Feed: readNext(C0)
    Feed-->>Job: [A, B, C], next=C1
    Job->>DB: apply(A)
    DB-->>Job: committed
    Job->>DB: apply(B)
    DB-->>Job: committed
    Note over Job: Crash before apply(C)
    Note over CP: Checkpoint remains C0
    Job->>Feed: readNext(C0) after restart
    Feed-->>Job: [A, B, C]
    Job->>DB: applyIdempotently(A, B, C)
    Job->>CP: advance(C0, C1)
~~~

If the projection writer handles A and B idempotently, replaying the whole batch is safe. If the consumer also emits notifications or events on upsert, deduplicate side effects—for example by recording event IDs and using a **transactional outbox**. Never promise "exactly once" across LDAP, a message bus, and SQL without an end-to-end protocol supporting it.

Failure safeguards:

- **Unique constraints** prevent duplicate projections for the same subject when two jobs run concurrently.
- **Checkpoint compare-and-set or distributed leases** restrict which worker processes a stream.
- **Retries with backoff** for transient network errors; never infinitely retry schema/ACL failures.
- **Controlled quarantine/dead-letter queues** for entries failing mapping, with repair and replay capability.
- **Reconciliation** to catch source changes that were never emitted or fell out of retention.

When a failing entry prevents a batch from completing, never silently skip it and advance the checkpoint unless durable error storage and explicit replay are in place. Monitor checkpoint age and unprocessed record counts.

## 10. Reading Snapshots and Safely Detecting Deletions

A full scan can stamp a **generation** on every observed entry. Once complete, subjects absent from the new generation become deprovision candidates—provided all of these conditions hold:

1. The scan used the exact published **search base, filter, and scope**, without accidentally narrowing the branch.
2. All pages completed successfully; no size limit, timeout, or skipped referral occurred.
3. The job marked the generation **COMPLETED** after the final page before evaluating missing entries.
4. The policy accounts for LDAP replication lag, recent read-permission changes, and temporary OU moves.
5. Abnormal deletion counts trigger a **guardrail**, preventing accidental mass deletion of tens of thousands of users due to misconfiguration.

A single lookup returning no entry is **not enough** to prove an account was deleted. The directory may have experienced a network glitch, served a stale replica, hidden the entry behind ACLs, or moved it to an OU outside the search scope. Deletion/tombstone workflows require reliable evidence and a retention policy.

When deleting or locking an account, applications typically **do not delete workspace history, audit logs, or created content**. Retain a tombstone identity record with the stable ID and inactive status. Access rights must be revoked within SLA, while historical data follows security and retention policies.

## 11. Lifecycle of Create, Update, Rename, Disable, and Delete

| Source Event | Observable Signal | Target Behavior |
| --- | --- | --- |
| CREATE | New stable ID | Upsert projection; grant memberships only if business rules allow |
| UPDATE | Same stable ID, changed attributes | Update only directory-owned fields |
| RENAME / MOVE | Same stable ID, changed DN/login | Preserve business links; update login or current DN |
| DISABLE | Account status changes per schema/IdM | Revoke permissions per policy; keep audit trail |
| DELETE | Reliable feed/tombstone or complete scan | Deprovision/tombstone; never blindly cascade-delete |
| DELETE + CREATE with same login | Different stable ID | Treat as a new principal unless a verified mapping exists |
| Group change | Membership added/removed | Update projection and invalidate related caches |

For **groups**, depending on the server you may encounter **member**, **uniqueMember**, **memberOf**, nested groups, or dynamic groups. Do not assume **memberOf** is always available; DN values must be parsed per LDAP syntax, and multi-valued attributes should be handled as sets without relying on returned order.

**LDAP groups do not automatically equal workspace roles.** If the application owns OWNER/EDITOR roles, do not let the sync worker overwrite them from LDAP groups unless an approved role-mapping policy exists.

## 12. Bidirectional Sync and Preventing Loops

A clean authoritative flow typically looks like:

~~~text
HR department -> Provisioning service -> LDAP organizational attributes
LDAP identity -> Sync reader -> Application identity projection
Application role -> Application DB (do not write LDAP groups automatically)
~~~

If bidirectional sync is genuinely required, define:

- **Per-field owner** and conflict-resolution rules when both sources emit differing values.
- **Origin/correlation ID** so a consumer distinguishes changes it originated from fresh external updates.
- **Idempotency key** when a command is resent after a timeout.
- **Version/expected state** when stale events must not overwrite newer changes.
- **Partial-failure response**: when SQL succeeds and LDAP fails, or vice versa.

With **LdapTemplate.modifyAttributes()**, a **REPLACE_ATTRIBUTE** with the same value is usually idempotent on the final attribute value; it does not prevent extra audit entries or secondary notifications. After a timeout, the server may have committed the write while the response was lost. Verify state before retrying write commands. If conditional updates are a strict requirement, use an LDAP control or concurrency mechanism supported by the server.

Spring's **@Transactional** for JPA does not place LDAP calls in the same transaction. For commands emitting multiple events, use an outbox and reconciliation to achieve eventual business consistency.

## 13. Freshness and Authorization

Sync lag affects data differently:

| Data | Acceptable Lag | Consequence of Lag |
| --- | --- | --- |
| Display name / avatar | May be several minutes per SLA | UI shows old name |
| Notification email | Tighter depending on feature | Sends to wrong address |
| Groups for analytics | Batch cadence may suffice | Dashboards update slowly |
| Groups controlling confidential document access | Strict revocation SLA | Revoked accounts retain access |
| Account lockout status | Dedicated security policy | Allows access by invalid users |

Suppose an organization requires permission revocation within **30 seconds**, yet an LDAP replica can lag by **2 minutes**. Lowering projection cache TTL to 30 seconds **still fails the SLA** if the read source itself has not seen the change. Choose a source with adequate freshness, reliable revocation events, session/token revocation, or a different authorization flow.

When LDAP is unavailable, never turn **unable to verify** into **access granted**. For sensitive data, a **fail-closed** policy or bounded trust window is an application/security requirement, not a mapper concern.

## 14. Connection Configuration, TLS, and Resource Controls

Spring Boot configuration example with LDAPS; credentials are supplied via secrets in the deployment environment:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Essential safeguards:

1. Use **LDAPS** or **StartTLS** with valid certificates, hostname validation, and truststore; never disable TLS verification when troubleshooting errors.
2. Readers should hold read access only to necessary subtrees/attributes; writers should hold minimal write ACLs, potentially using a separate principal.
3. **Connect/read timeouts**, connection limits, page sizes, search scopes, and retry bounds are configured centrally in infrastructure.
4. **Pooling** must be compatible with TLS/StartTLS and bind state; never arbitrarily reuse connections authenticated under a different principal.
5. Never put passwords, **userPassword**, credentials, raw filters with sensitive data, or full entries into logs, queues, or dead-letter stores.
6. Never load the entire directory into RAM or hold an SQL transaction open across multi-page LDAP calls.

**LDAP authentication BindRequest** differs from **entry-creating LdapTemplate.bind()**. When provisioning, use the proper entry-creation API and protect credentials; never aggressively retry end-user authentication, as that can increment failed-login counters and lock accounts.

## 15. Error Classification and Job Monitoring

| Error Category | Examples | Response |
| --- | --- | --- |
| Transient | Timeouts, connection resets, server unavailable | Bounded retries, exponential backoff + jitter, keep checkpoint |
| Auth/ACL | Wrong service account, cannot read operational attributes | Alert on config/permissions; avoid tight retry loops |
| Schema/data | Missing stable ID, unexpected objectGUID type | Quarantine, fix mapping/data, then replay |
| Cursor | Expired cookie or server change | Recover per source mechanism, then reconcile |
| Conflict | Conflicting writes from two sources, stale event arrives late | Apply field-owner, version policy, or reconcile |
| Projection DB | Unique violation, SQL outage | Safe transactions; never advance checkpoint before applying |
| Uncertain LDAP write | Modify times out when server may have written | Re-read to verify; never blindly retry |

Track **sync lag**, checkpoint age, processed entry counts, duplicate event counts, errors/quarantined items, retry counts, LDAP search duration, per-page payload size, full reconciliation duration, and unusual DELETE/DISABLE spikes. Measure p95/p99 latency to detect LDAP overload during scans.

Metric labels should use **directory source, operation, error code**—never logins, emails, or full DNs, which inflate cardinality and leak personal data. Use correlation IDs and access-controlled logs for diagnostics.

## 16. Testing Each Boundary

**Orchestration unit tests:** fake **DirectoryChangeSource**, **ProjectionWriter**, and **SyncCheckpointStore**. With cursor C0 and batch A/B/C, have A and B succeed while C throws an error. The checkpoint must remain C0. On rerun, A/B apply idempotently, C succeeds, and only then does the checkpoint advance to C1. Also test compare-and-set contention between two workers, duplicate events, and stale out-of-order events.

**Spring LDAP integration tests** require a test LDAP server supporting the relevant schemas and controls:

| Scenario | Expected Behavior |
| --- | --- |
| Valid entry read | Maps uid, cn, mail, entryUUID accurately |
| Missing stable ID | Data/permission error; never fabricates an ID from DN |
| Rename/move OU | Projection preserves DirectorySubject |
| Full scan fails mid-page | Does not delete unseen entries |
| Paging / size limit | Never treats a partial result as a full snapshot |
| Expired cookie / change feed | Clear recovery and reconciliation path |
| Account deletion | Deprovisions/tombstones per policy without deleting audit trail |
| Duplicate or out-of-order events | No duplicate rows and no overwriting newer data |
| Group membership change | Membership/authorization sets update within SLA |
| LDAP disconnect, bad bind, bad ACL, or TLS error | Error is classified and checkpoint remains unchanged |
| Login with special characters | Filter properly escaped; no LDAP injection |

**Failure injection:** crash after reading a batch, after partial writes, after full writes before checkpointing, and after checkpointing before responding. Switch replicas mid-sync, test differing read ACLs, move OUs in bulk, and delete-then-recreate an employee with the same login.

For **RFC 4533** or **AD DirSync**, run integration tests against real servers/controls. Embedded LDAP test servers help verify mapping, yet do not prove production semantics for change feeds, cookies, tombstones, or replication.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using DN/email as primary key | Renames/moves or email changes create fake new identities | Stable ID + source ID |
| Treating modifyTimestamp as a complete feed | Misses deletions, ordering bugs, replica skew | Supported change feed + reconciliation |
| Single search over entire directory | Out of memory, size limits, incomplete results | Paging, batching, scoped searches, and backpressure |
| Writing checkpoint before projection | Drops events on crash | Apply-before-checkpoint |
| Non-idempotent retries | Duplicate records, repeated side effects | Unique constraints, deduplication/outbox |
| One empty scan triggers mass delete | Bad ACL or outage wipes users | Consider DELETE only after a complete, guardrailed scan |
| Overwriting all DB fields from LDAP | Loses app-owned roles/data | Field-ownership map |
| Assuming later arrival means newer | Old events can arrive late | Guaranteed versions or reconciliation |
| Retrying every LDAP modify on timeout | Duplicate writes, conflicts | State verification / idempotent commands |
| Authorizing from stale group cache | Permission revocations take effect late | Freshness SLA, fail-closed when needed |
| Merging empty lookups with connection errors | False deletes/deprovisioning | Separate absent, unavailable, ACL, and schema errors |

## 18. Design Exercise

An enterprise uses OpenLDAP for 200,000 employees, HR manages departments, and a Spring Boot application manages workspace memberships in PostgreSQL. The system runs three instances, reads from two LDAP replicas, and supports paged search. The **restricted-readers** group governs confidential document access. Employees frequently move OUs, change emails, or leave the company.

Design:

1. **Source-of-truth map:** which fields are owned by HR, LDAP, and the application? Which fields must not sync backward?
2. **Identity:** choose a suitable stable ID and describe how links persist across renames/moves; how do you handle delete-then-recreate with the same login?
3. **Initial load:** paged full scan, search base, page size, load limits, and how to confirm a scan completed.
4. **Incremental sync:** select a feed if supported by the server, describe cookies/checkpoints, and define recovery when a cursor expires.
5. **At-least-once:** design idempotent apply, compare-and-set checkpoints, and recovery from a crash after writing A/B before C.
6. **Deprovisioning:** specify when an account may be marked deleted/disabled and how business history is preserved.
7. **Authorization:** set a revocation SLA; handle replica lag exceeding SLA, stale caches, and LDAP outages.
8. **Testing:** build a test matrix for duplicate/out-of-order events, partial scans, TLS, ACLs, connection resets, stable ID migrations, and full reconciliation.

Before signing off on the system, verify: **explicit data ownership**, **durable identifiers**, **crash-safe checkpoints**, **zero accidental deprovisioning**, and **reconciliation to catch missed events**.

**Conclusion:** synchronizing LDAP with other systems requires designing for data ownership and reliability, not merely writing a search query. Spring LDAP provides directory connectivity and operations through **ContextSource**, **LdapTemplate**, **LdapClient**, or ODM; the application layer defines systems of record, identity keys, batches/cursors, idempotency, conflict handling, account lifecycles, and authorization policies. Combined with failure testing, TLS, load controls, and reconciliation, data stays consistent within each system's realistic guarantees.
