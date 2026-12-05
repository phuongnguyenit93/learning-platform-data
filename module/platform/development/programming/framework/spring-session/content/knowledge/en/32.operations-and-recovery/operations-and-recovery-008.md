# Restoring from Backups and the Risk of Resurrecting Revoked Sessions

Restoring Redis or a database from a backup can roll session data back to a past point in time. While this recovers sessions lost to operational mistakes or data corruption, it introduces a security risk: sessions that were logged out, invalidated, or revoked after the backup timestamp may reappear in the restored dataset.

Spring Session stores session state in a repository such as Redis or JDBC. A repository backup reflects only the data persisted at capture time. It does not inherently know whether a user logged out afterward, an administrator revoked a compromised session, or the system rotated a session ID after authentication. Consequently, restoring a session store must be paired with a durable revocation source newer than the backup.

## Objectives

After this lesson, you can:

- Distinguish session data backups from the authoritative source of revocation state.
- Understand RPO, RTO, and consistency points of Redis/JDBC backups.
- Restore into an isolated environment and verify before cutover.
- Recognize the risk of logged-out/invalidated sessions resurrecting after restore.
- Design a revocation ledger or authentication epoch independent of session backups.
- Handle TTLs, indexes, schemas, serializers, and session events post-recovery.
- Build runbooks, tests, and rollback criteria for safe recovery.

## 1. Why Can Restoring Resurrect Revoked Sessions?

Suppose:

1. At 09:00 a user logs in; session ID is S1 and data is stored in Redis/JDBC.
2. At 09:10 the system takes a backup.
3. At 09:20 the user logs out; the application invalidates S1 and deletes the record.
4. At 09:25 an administrator revokes another session due to suspected credential compromise.
5. At 10:00 operations restores the session store from the 09:10 backup.

The backup contains S1 because at 09:10 that session was still valid. Upon restore, record S1 reappears. If the server checks only whether the session ID exists in the repository, the old cookie may be accepted again.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant S as Session store
    participant B as Backup
    U->>A: Log in, create S1
    A->>S: Save S1
    S->>B: Snapshot at 09:10 includes S1
    U->>A: Log out at 09:20
    A->>S: Invalidate and delete S1
    Note over S: S1 is gone from current store
    B->>S: Restore old snapshot at 10:00
    Note over S: S1 reappears unless reconciled against revocation
    U->>A: Replay cookie S1
    A->>S: Look up session S1
    S-->>A: Old record found
~~~

The issue is not a corrupted backup. The backup performed its job of restoring state at capture time. The problem is that revocation state generated after that point has not been reapplied.

Logout, invalidation, and session ID rotation typically work by updating or deleting data in the session repository. Restoring an older snapshot can undo deletions or ID rotations that happened after the snapshot. Therefore, the session store must never be the sole record of whether a session was revoked.

## 2. Distinguishing Backups, Session Stores, and Revocation Sources

Three kinds of data serve distinct purposes:

| Component | Purpose | On restore |
|---|---|---|
| Session store | Active session state: principal, attributes, expiration time | May revert to an older snapshot |
| Backup/session snapshot | Point-in-time data copy for failure recovery | May contain sessions logged out after capture |
| Revocation ledger or authentication epoch | Records revoked sessions/users or forced re-authentication | Must preserve changes newer than the session backup |

The session repository answers "does session data exist for this ID?". The revocation source answers "even if data exists, is this session still permitted?". Both questions must be checked separately.

Spring Session provides session storage and lifecycle management, but it does not automatically supply an independent revocation ledger for every backup restoration scenario. Applications must design a validity verification layer matching their security requirements.

## 3. Defining RPO and RTO for Sessions

Before choosing a backup strategy, determine:

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time. For example, a 5-minute RPO targets recovering data no older than roughly 5 minutes.
- **RTO (Recovery Time Objective):** target maximum duration to restore service after an incident.
- **Session tolerance:** does the product tolerate users logging back in after recovery?
- **Revocation guarantee:** must logouts, compromise revocations, and account locks remain enforced even if the session store rolls back in time?

Sessions are typically ephemeral state. For many applications, forcing users to re-authenticate is safer than restoring old sessions. If UX requires preserving sessions, you must have a mechanism to purge sessions revoked since the backup checkpoint.

Do not equate the session store's RPO with business data's RPO. Losing a few minutes of temporary cart state may be acceptable, whereas resurrecting a locked account's session is never acceptable.

## 4. Backing Up Redis Containing Spring Session

Spring Session Redis typically stores sessions as keys/values or Redis structures depending on implementation and version. Redis may use:

- **RDB snapshots:** point-in-time data snapshots that can be copied to backup storage.
- **AOF (Append Only File):** logs write operations to rebuild state; fsync policy governs potential loss on crash.
- **Replication/managed backups:** Redis services may offer replicas, snapshots, or point-in-time recovery with specific characteristics.

Replicas do not replace backups. Accidental deletes, overwrites, or logic bugs replicate straight to replicas. Separate backups, access controls, and restore testing are required.

### 4.1. Backups Must Be Consistent with Session Structure

Do not focus solely on primary session keys. Spring Session Redis may maintain indexes, metadata, expiration keys, and related structures depending on the repository. If a backup or export captures only part of a namespace, post-restore state may exhibit:

- Session records present without principal indexes.
- Indexes present after session records disappeared.
- Out-of-sync expiration metadata.
- Mixed namespace keys from older and newer versions.

Prefer consistent backups at the Redis deployment or managed-service level. If exporting a partial keyspace is unavoidable, understand the exact version's structure and reconcile via repository/APIs rather than assuming one key represents the entire session.

### 4.2. Checking TTL After Restore

Redis stores expiration times alongside keys. RDB snapshots record expiration as absolute timestamps; keys already expired at load time are generally not restored as live keys. However, managed-service backups/restores, AOF, import tools, and multi-key structures can behave differently.

Do not rely solely on one key's TTL. Check:

- Does the session record exist?
- Does remaining TTL align with inactivity timeout?
- Do related metadata/index keys carry corresponding TTLs?
- Are server and restore-environment clocks synchronized?
- Do cleanup/expiration jobs resume running properly?

Never extend TTLs to keep sessions alive after a restore. Doing so can prolong sessions that should already have expired or been revoked.

## 5. Backing Up Spring Session JDBC

Standard Spring Session JDBC stores session data in a session table and session attributes table, typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. Table names and schemas can be customized.

JDBC backups must capture both datasets consistently. If a snapshot contains the session table without the attributes table, sessions exist without required data. If attributes are restored without matching session rows, attribute rows become orphaned depending on schema and cleanup policy.

Common options:

- Consistent snapshots of the database volume/managed database.
- Logical backups using an appropriate transactional snapshot.
- Point-in-time recovery from full backups plus transaction logs/WAL/binlogs per database engine.

When restoring, verify:

- Exact database, catalog, and schema.
- Both session and attributes tables.
- Indexes, constraints, sequences, and application user privileges.
- Expiry columns and already-expired rows.
- Schema/migration scripts matching the Spring Session version.
- Schema changes deployed between backup capture and the incident.

Read-only verification query for a session:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, CREATION_TIME, LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL, EXPIRY_TIME
FROM SPRING_SESSION
WHERE SESSION_ID = :sessionId;
~~~

Check attribute counts without reading sensitive values:

~~~sql
SELECT SESSION_PRIMARY_ID, COUNT(*) AS ATTRIBUTE_COUNT
FROM SPRING_SESSION_ATTRIBUTES
GROUP BY SESSION_PRIMARY_ID;
~~~

Column names must be verified against the version- and database-specific schema. Use bind parameters for test IDs. Never export session attribute values into backup reports or logs.

## 6. Why Aren't Logout/Invalidate Sufficient Against Post-Restore Resurrection?

During normal operation:

1. Application receives session ID cookie.
2. Spring Session loads session from repository.
3. Logout invokes `invalidate` or session deletion.
4. Repository deletes or invalidates the session.
5. Resolver issues an expired cookie so the browser stops sending the ID.

Expiring a cookie affects only browsers obeying the response. A client can retain a copy of the old cookie. Repository deletion removes the ID from live state, yet an older backup brings the record back.

Therefore, post-restore checks require an independent revocation source. If the application authenticates solely by checking session record presence, restored legacy records become valid credentials once again.

Pay special attention to:

- Single-device logout.
- All-device logout.
- Session revocation due to suspected compromise.
- Account locking or disabling.
- Password changes or authentication factor changes.
- Session ID rotation after login or privilege elevation.

These events must remain enforced even after the session store rolls back to an earlier snapshot.

## 7. Designing an Independent Revocation Ledger

A revocation ledger is a durable data source recording revoked sessions or users. It must persist independently of the session store backup being restored, or rely on durable audit logs replayable to reapply every revocation since the checkpoint.

A session revocation record might contain:

| Field | Meaning |
|---|---|
| Session fingerprint | Hash/HMAC of session ID; never store plaintext session ID |
| Revoked at | Timestamp of revocation |
| Reason | Logout, suspected compromise, admin revoke, or rotation |
| Actor/source | User, administrator, or security workflow |
| Correlation ID | Related request/audit trace |
| Expire after | Timestamp when the tombstone can safely be purged |

Never store raw session IDs in audit logs. When using HMAC, protect the HMAC key separately and never bundle it inside the session store backup.

### 7.1. The Ledger Must Outlive the Restore Window

If backups can be restored from any point within 30 days, revocation tombstones must be retained long enough to block stale sessions from every restorable backup. A practical rule is that revocation record retention must cover:

`max session lifetime + maximum backup restore horizon + operational safety margin`

Exact retention depends on backup policy, session timeout, and replay capabilities. Do not delete tombstones immediately once sessions expire in the live store if older backups remain restorable.

### 7.2. The Ledger Must Not Roll Back with the Backup

This is the core requirement. If the revocation ledger resides inside the same database snapshot and rolls back to the same past point, the ledger loses all post-backup revocations too.

Options:

- Store the ledger in a separate database or service with independent backups/replication.
- Write revocation events to an immutable audit log and replay post-checkpoint events.
- Use an identity store holding current versions/epochs shielded from session store rollbacks.

Never treat a revocation table inside the same database snapshot as independent if both session data and that table roll back together.

## 8. Authentication Epochs for Per-User Revocation

For logout-all, account locking, password changes, or broad security incidents, use an authentication version/epoch stored in an independent authoritative source.

For example:

- User record stores `authEpoch = 12`.
- When creating a session, the app writes `authEpoch = 12` into the session.
- To revoke all sessions for a user, increment the authoritative epoch to 13.
- Every session-validating request compares the session's epoch with the current epoch.
- On mismatch, the application rejects and invalidates the session.

After restoring an older session store, sessions carrying epoch 12 remain invalid because the authoritative identity store holds 13.

~~~mermaid
sequenceDiagram
    participant R as Request
    participant S as Spring Session
    participant I as Identity store
    R->>S: Load session and authEpoch
    S-->>R: principal, authEpoch=12
    R->>I: Read current authEpoch
    I-->>R: authEpoch=13
    R->>R: Compare 12 != 13
    R-->>R: Reject and invalidate session
~~~

Spring Session does not add this epoch check automatically. Applications must integrate the check in the authentication/session validation layer before treating the request as authenticated. Do not check the epoch only at login; checking once allows stale sessions to remain valid for their entire lifetime.

Per-user epochs revoke all old sessions for a user. They do not replace a per-session ledger when revoking one device while keeping other devices active.

## 9. Revoking a Specific Session

To log out one device or revoke a compromised session, record the session ID fingerprint in an independent revocation ledger. When a request arrives:

1. Resolver reads the session ID.
2. Application computes the fingerprint using an appropriate HMAC or hash.
3. Check whether the fingerprint appears in the ledger.
4. If revoked, deny authentication, invalidate the record if present, and require re-login.
5. If not revoked, proceed with normal session and authorization checks.

Place the check in the security layer before the application trusts the principal in the session. For Servlet, integrate via a Spring Security filter/provider or session-context validation component. For WebFlux, use the reactive security chain without blocking on ledger lookups.

Revocation ledger cache staleness must be accounted for. Stale caches can allow revoked sessions to keep working. For urgent revocations, invalidate caches promptly or query the authoritative source per security requirements.

## 10. Session ID Rotation and Older Backups

When a session ID rotates after login or privilege elevation, the old session ID must lose validity. Yet backups captured before rotation may still contain the old record.

Mitigations:

- Record rotation as a revocation event for the old ID in the independent ledger.
- Increment the authentication epoch on events requiring prior sessions to be invalidated.
- Post-restore, force re-authentication for sessions predating a trust boundary.
- Test that old IDs fail access even if legacy records exist in the restored environment.

Never rely on the browser having received the new ID cookie. A malicious client can replay the old ID if the server accepts it again post-restore.

## 11. Controlled Restore: End-to-End Procedure

Never restore directly over a live production session store serving requests. Divide a safe procedure into phases:

1. **Contain:** determine incident scope, halt conflicting data mutations, and manage traffic/maintenance mode appropriately.
2. **Select checkpoint:** identify backup, capture timestamp, RPO, and acceptable data loss.
3. **Restore isolated:** restore Redis/JDBC into a separate environment before production apps read from it.
4. **Verify integrity:** schema, keyspace, record counts, indexes, TTLs, serializers, and deserialization errors.
5. **Reconcile revocations:** fetch latest ledger/audit logs and apply every post-checkpoint revocation.
6. **Apply epoch/policy:** bump epochs or force re-login if full revocation state cannot be proven.
7. **Filter expired sessions:** validate expiration against current wall-clock time, not just backup time.
8. **Test:** valid sessions restore per policy; logged-out/revoked sessions are rejected.
9. **Cutover:** switch traffic to the verified store and monitor metrics.
10. **Retain evidence:** log checkpoint, restore logs, purged record counts, and approvers.

~~~mermaid
flowchart TD
    A[Select backup and checkpoint] --> B[Restore into isolated environment]
    B --> C[Verify schema, keys, TTL, serialization]
    C --> D[Cross-check latest revocation ledger]
    D --> E[Purge revoked or expired sessions]
    E --> F{Can full revocation be proven?}
    F -->|No| G[Bump epoch or force re-login]
    F -->|Yes| H[Run acceptance tests]
    G --> H
    H --> I{Tests pass?}
    I -->|No| J[Stay in maintenance, investigate/rollback]
    I -->|Yes| K[Cutover and monitor]
~~~

## 12. Reconciling Data Post-Restore

Reconciliation compares restored data against authoritative events that occurred after the checkpoint.

Minimum rules:

- Delete or reject any session fingerprint with a revocation record.
- Reject sessions whose `authEpoch` is below the current epoch.
- Reject sessions whose expiration time has passed according to current clocks.
- Check accounts locked, deleted, or modified after the backup.
- Check sessions belonging to principals that no longer exist or are no longer permitted to log in.
- Verify indexes/metadata match session records consistently.

Do not merely delete raw rows/keys from the backup and assume safety. Some repositories maintain secondary indexes or metadata; use appropriate repository APIs or tested cleanup procedures to avoid leaving inconsistent indexes.

If all revocations since the backup cannot be verified completely, the safe option is invalidating legacy sessions within the affected scope and requiring re-authentication. Never guess that "there were probably only a few logouts".

## 13. Session Events and Auditing Post-Restore

Session events such as created, expired, or deleted fire during normal application execution. However, restoring snapshot data does not cause the framework to replay every historical event from the backup window.

Therefore:

- Never rely on event listeners as the sole audit log.
- Never assume restoring a Redis key replays session destroy events.
- Never assume Redis Pub/Sub or keyspace notification subscribers received events emitted while offline.
- Maintain a separate durable audit/revocation log for logins, logouts, admin revokes, rotations, and account disables.
- Post-restore, run active reconciliation instead of waiting for events to appear automatically.

If downstream consumers update indexes, active session metrics, or security alerts, maintain procedures to rebuild/reconcile derived data from durable sources.

## 14. Version and Serialization Compatibility

A backup may be captured on an older application version and restored onto a newer version. Session attributes may hold Java objects or serializer-dependent payloads.

Risks:

- Classes changed package or name.
- Fields changed type or meaning.
- Serializer/`ObjectMapper` configuration changed.
- Newer version cannot read older payloads.
- Older sessions carry incompatible `SecurityContext` or principal representations.
- Redis namespace or JDBC schema changed between releases.

Mitigations:

- Prefer simple, versioned, stable data types in sessions.
- Use versioned DTOs or reference IDs instead of large entities.
- Test restoring legacy backups against the exact binary planned for cutover.
- Maintain schema and serialization migration/compatibility plans.
- If payloads cannot be read safely, invalidate affected sessions and require re-login.

Never deserialize session data from an untrusted backup in a high-privilege environment. Session backups contain application-written payloads that may include user input or serialized objects.

## 15. Protecting Backups and Restore Environments

Session backups can hold principals, roles, workflow info, CSRF-related state, or personal data. Enforce:

- Encrypt backups in transit and at rest.
- Restrict read/restore access by least privilege.
- Audit every access and restore operation.
- Isolate restore environments from production until verification finishes.
- Never log session IDs, cookies, or sensitive attributes in restore logs.
- Tear down temporary restore copies per procedure once finished.
- Protect encryption keys, HMAC keys, and secrets independently of session store backups.

Never grant production write access to operators who only need to verify backups. An older backup can contain live session credentials if restored verbatim.

## 16. Testing the Backup/Restore Strategy

Periodic tests should simulate both valid and revoked data:

1. Create session S1 and save a test attribute.
2. Capture backup checkpoint C1 while S1 is valid.
3. Log out/invalidate S1 after the checkpoint.
4. Write a revocation record to the independent ledger.
5. Restore C1 into an isolated environment.
6. Run reconciliation.
7. Replay cookie S1 and verify the application rejects it.
8. Create a valid session S2 via post-restore flow and verify it works.
9. Check TTL, expiry, indexes, and event consumers.
10. Repeat with user-wide epochs, locked accounts, and session ID rotation.

Outcome matrix:

| Case | Expected outcome post-restore |
|---|---|
| Valid session at checkpoint, never revoked | Restored if policy permits and unexpired |
| Session logged out after checkpoint | Rejected even though record appears in snapshot |
| Session admin-revoked after checkpoint | Rejected per ledger |
| User locked after checkpoint | Session not authenticated |
| Old session ID prior to rotation | Rejected or forced to re-authenticate |
| Session expired by current wall-clock time | Not restored as a live session |
| Revocation ledger unreachable | Fail closed per policy; never silently accept old sessions |
| Unable to verify revocation history | Invalidate affected session scope or force re-authentication |

Tests must replay old cookies directly against the restored application. Checking only that rows were deleted in the database or cookies expired in the browser is insufficient.

## 17. Operational Runbook

A recovery runbook should explicitly document:

**Before an incident**

- Backup frequency, retention, encryption, and storage locations.
- Service-owner-approved RPO/RTO.
- Revocation ledger source and replay procedure.
- Where current authentication epochs are stored.
- Personnel authorized to approve restores and cutovers.
- Most recent restore drill scenario.

**During an incident**

- Identify the backup checkpoint and data-loss window.
- Preserve the latest audit/revocation source intact.
- Restore the session store into an isolated environment.
- Block production traffic from reading restored data until reconciliation completes.
- If the ledger or epoch is untrusted, enforce forced re-authentication across the affected scope.

**After restore**

- Verify valid sessions, revoked sessions, and expired sessions.
- Verify login/logout, ID rotation, and user locks.
- Monitor session lookup miss rates, new logins, serialization errors, and repository latency.
- Record purged session counts, forced re-login user counts, and cutover timestamps.
- Retain audit evidence per retention policy.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Restoring Redis snapshot straight into production | Logged-out sessions may reappear | Restore isolated, reconcile revocations before cutover |
| Revocation ledger inside the same snapshot | Ledger rolls back too, losing recent revokes | Store independently or replay from durable audit log |
| Relying solely on expired cookies | Clients can replay old cookies | Check revocation server-side |
| Relying solely on Redis TTL | Metadata/indexes or expiry policies may drift | Verify repository-level semantics and expiration times |
| Restoring only the session table | Missing attributes or inconsistent data | Restore consistent DB snapshot covering schema and related tables |
| Assuming session destroy events replay automatically | Historical events may not replay | Reconcile from audit/revocation ledger |
| Using old backup with new serializer untested | Deserialization errors or wrong principals | Test compatibility, migrate, or invalidate |
| Lacking an independent revocation source | Cannot tell which sessions revoked post-backup | Force re-authentication if state cannot be proven |
| Checking only store records | Does not prove server rejects old cookies | Run replay tests through the app post-restore |

## 19. Pre-Cutover Checklist

- [ ] Identify backup checkpoint, RPO, and RTO.
- [ ] Restore into an isolated environment before opening traffic.
- [ ] Verify Redis namespace or complete JDBC schema/tables.
- [ ] Verify TTL, expiry, and cleanup against current wall-clock time.
- [ ] Verify index, metadata, and serialization compatibility.
- [ ] Ensure a revocation ledger/audit source newer than the checkpoint exists.
- [ ] Confirm the ledger did not roll back alongside the session backup.
- [ ] Apply post-checkpoint logouts, admin revokes, account locks, and session rotations.
- [ ] Compare current authentication epochs against session epochs.
- [ ] If revocation cannot be verified, force re-login within affected scope.
- [ ] Replay cookies of revoked sessions and verify server rejection.
- [ ] Verify valid sessions restore per policy.
- [ ] Check event consumers, indexes, and dashboards post-restore.
- [ ] Obtain cutover approval, rollback plan, and audit records.

Backups restore session data at a past point in time, not the complete history of current session validity. Restoring an old snapshot can reintroduce records logged out or revoked after the checkpoint. Keep revocation ledgers or authentication epochs in an independent data source, restore into an isolated environment, reconcile changes newer than the backup, and test replaying old cookies before cutover. Whenever full revocation enforcement cannot be proven, forcing re-authentication is safer than accepting legacy sessions.
