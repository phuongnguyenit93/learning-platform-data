# Recovery Procedures, Verification Criteria, and When Re-Authentication Is Required

Spring Session stores session state in a shared datastore such as Redis or JDBC so multiple application instances can restore the same session. When the datastore suffers an incident, restoring service is not merely getting Redis/the database running again. Operations must also confirm whether session data is consistent, in the right namespace, readable by the current application version, and still trustworthy from a security standpoint.

A session is time-bounded authentication and interaction state. Whenever safe restoration of sessions cannot be proven, the right choice is usually invalidating affected sessions and requiring users to log in again. A fresh login mints a new `SecurityContext` and session via current authentication flows. This creates controlled disruption while avoiding accepting stale, incomplete, replayed, or untrusted-snapshot-restored sessions.

This lesson establishes recovery procedures for Spring Session with Redis/JDBC, verification criteria before reopening traffic, evaluating RTO/RPO, handling sessions post-restore, and deciding when re-authentication is mandatory. Session state must never be treated as authoritative business data: orders, payments, balances, and inventory must be recovered from their own business datastores.

## 1. Distinguishing Service Recovery from Session Recovery

A backend may answer pings yet still not be ready to serve Spring Session. Examples:

- Redis started, yet the application connects to the wrong database index, namespace, or replica.
- Database accepts connections, yet session tables are missing, schema migrations are incomplete, or `DELETE`/`UPDATE` privileges were not restored.
- Data was restored, yet the newer application version's serializer cannot read legacy attributes.
- Redis holds session keys, yet auxiliary keys/indexes are missing or out of sync.
- JDBC holds session rows, yet linked attribute rows are missing or expiry timestamps are inappropriate.
- Backend works, yet some application nodes still hold stale connection pools or old DNS/endpoints.

Therefore, distinguish these states:

| State | Meaning | Action |
|---|---|---|
| Backend reachable | Can connect to Redis/database | Not yet sufficient to open traffic |
| Repository operational | Can create, save, find, and delete sessions per contract | Continue data and security verification |
| Session data consistent | Sessions, attributes, indexes, and expiries align | Can verify user session recovery |
| Authentication safe | Rejects revoked, expired, or unverifiable sessions | Can reopen auth flows per policy |
| Service recovered | Health checks, real requests, and operational telemetry pass criteria | Ramp traffic incrementally |

Never declare recovery complete merely because a health endpoint returns `200` or connection pools opened sockets.

## 2. Determining Incident Scope Before Restoring

Before touching data, determine what the incident affects:

- One application instance lost connectivity while Redis/JDBC remains healthy.
- One Redis primary or database node failed while replicas remain alive.
- The entire session store became unreachable.
- Data was deleted, corrupted, or restored from backup.
- Secrets, credentials, or session IDs may have been exposed.
- A new release wrote incompatible session attributes.
- Namespace/schema misconfiguration caused apps to read the wrong store.

Scope drives strategy. If one node lost connectivity while shared store data remained consistent, fix connectivity and verify that node. If the entire session store was lost or its integrity is uncertain, prepare for users to re-authenticate. If credential/session ID exposure is suspected, treat it as a security incident and revoke potentially affected sessions rather than restoring availability alone.

Record start time, detection time, affected backend/namespace/schema, running application versions, and operational actions taken. Never put session IDs, cookies, access tokens, or raw session data into incident logs.

## 3. End-to-End Recovery Workflow

A safe workflow breaks into phases:

1. **Contain:** throttle or halt traffic to nodes unable to verify sessions safely; preserve necessary logs and evidence.
2. **Diagnose:** identify backend, data scope, failure mode, and last known trustworthy data timestamp.
3. **Recover backend:** restore Redis/JDBC, networking, credentials, schemas, replication, or backups per backend runbooks.
4. **Validate repository:** verify create, save, find, delete, timeout, and serialization using synthetic data.
5. **Decide session policy:** retain legacy sessions, revoke a subset, or invalidate all sessions within affected scope.
6. **Validate application:** confirm all instances share identical endpoints, namespaces, schemas, and serializers.
7. **Canary:** open a fraction of traffic and watch session errors, logins, logouts, and latency.
8. **Restore traffic:** ramp traffic incrementally once verification criteria pass.
9. **Communicate:** inform users they must log in again if sessions were revoked.
10. **Review:** cross-check metrics, record actual RTO/RPO, and update runbooks.

~~~mermaid
flowchart TD
    A[Detect session store failure] --> B[Restrict traffic and assess scope]
    B --> C[Restore Redis or JDBC]
    C --> D{Repository create/find/save/delete pass?}
    D -->|No| E[Keep traffic restricted and continue remediation]
    E --> C
    D -->|Yes| F[Verify expiry, serialization, namespace, and indexes]
    F --> G{Are old sessions still trustworthy?}
    G -->|No or unclear| H[Revoke affected sessions]
    G -->|Yes| I[Retain sessions per policy]
    H --> J[Verify new logins and old-ID replay rejection]
    I --> K[Canary traffic]
    J --> K
    K --> L{Metrics and checks pass?}
    L -->|No| E
    L -->|Yes| M[Open traffic and monitor]
~~~

Never run a backup restore against a production backend without confirming target, timestamp, and overwrite scope. Older backups can erase newer sessions, resurrect logged-out sessions, or reintroduce revoked sessions.

## 4. RTO and RPO Criteria for Sessions

RTO (Recovery Time Objective) is the target duration to restore service. RPO (Recovery Point Objective) is the maximum tolerable data loss measured back to the last recoverable timestamp.

For sessions, RPO means something different than for business data:

- Losing sessions usually requires users to log in again or rebuild transient context.
- Losing orders/payments cannot be treated like losing sessions; they require dedicated backups, transaction logs, and recovery procedures.
- Restoring old session snapshots risks resurrecting sessions logged out or revoked after backup time.
- Near-zero RPO for sessions is not always worth the cost; availability and secure authentication often outweigh preserving every session.

Example targets requiring organizational sign-off:

| Component | RTO/RPO to define | Operational question |
|---|---|---|
| Redis session store | Failover/restore time and tolerable session loss | Can re-login be requested when data is lost? |
| JDBC session tables | Database and transaction-log restore time | Is point-in-time recovery needed or is starting with empty sessions sufficient? |
| Application nodes | Rollout/restart and readiness time | Do all nodes share identical config/secrets? |
| Authentication provider | Readiness to re-authenticate users | Can users log in immediately as the session store returns? |
| Business database | Dedicated business RTO/RPO | Can orders/payments be reconciled after the incident? |

Do not set session RPO equal to business database RPO merely because they share one database server. Sessions can be recreated via login; business records usually cannot.

## 5. Deciding Whether to Retain or Revoke Existing Sessions

Not every incident requires logging all users out. Base the decision on evidence:

| Scenario | Recommendation |
|---|---|
| Single node had brief disconnect, shared store intact, no stale data | Can retain sessions; verify node reads the same repository |
| Redis failover may have dropped recent writes while remaining data is valid | Assess loss scope; missing sessions can require re-login |
| JDBC restored from backup predating logouts/revokes | Revoke sessions in restore scope; prevent old sessions resurrecting |
| Session attributes incompatible with app version | Invalidate undeserializable sessions or convert via tested migration |
| Namespace/schema changed by mistake | Restore correct mapping; check whether another app's data was misread |
| Possible session ID exposure | Revoke affected sessions or the entire at-risk scope |
| Integrity or backup timestamp unknown | Fail closed and require re-authentication |
| Only cleanup job failed while repository enforces expiry properly | Can retain valid sessions and clear backlog separately |

Rule of thumb: retain old sessions only when you can prove the data is intact, unexpired, belongs to the right application/principal, and has not been revoked. Whenever that proof is lacking, re-authentication is the cleaner recovery path.

## 6. Recovering a Redis Session Store

With Spring Session Redis, the procedure depends on Redis topology and persistence policy:

- Redis Sentinel or Cluster may fail over automatically per configuration; applications must use topology-aware endpoints/connection factories.
- RDB snapshots and AOF carry different durability guarantees; determine the latest recoverable timestamp.
- Replicas can lag behind primaries; never assume a replica is caught up simply because its node status is healthy.
- Key TTLs may keep counting down during downtime or post-restore depending on how data and timestamps are restored.
- Session keys, expiration metadata, and principal indexes must be evaluated together.

Reference sequence:

1. Identify primary/replicas, replication state, persistence, and backup timestamps.
2. Restore/fail over per the environment's Redis runbook.
3. Confirm applications connect to the right endpoint, database index, TLS/ACL, and namespace.
4. Create a test session, save attributes, read it back over another connection, and delete it.
5. Check the test key's TTL and expiration event/index policies.
6. Assess whether restore could resurrect keys logged out/revoked after backup time.
7. If old session replay cannot be ruled out, enforce session revocation and re-login policy.

Never run `FLUSHALL`/`FLUSHDB` as a default recovery step. Those commands can wipe other applications' data or every key in a shared Redis database. When purging sessions, scope to the dedicated namespace/database via a verified operation.

## 7. Recovering Spring Session JDBC

With JDBC, sessions live in Spring Session tables, typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. The session table holds IDs, creation/access timestamps, expiration timestamps, and metadata; the attributes table holds serialized session payloads.

Reference sequence:

1. Restore the database per DBMS runbook, including backups and transaction logs if needed.
2. Confirm database/schema/table names match Spring Session configuration.
3. Verify schema version, indexes, foreign keys, and `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges.
4. Confirm cleanup jobs and expiration queries operate properly.
5. Create a test session, store multiple supported attribute types, read back, and invalidate.
6. Verify expired sessions are not returned even when physical rows await cleanup.
7. Compare backup timestamp against logouts, revokes, and password changes; consider revoking legacy sessions.

Restoring a database to an earlier timestamp can reintroduce sessions logged out after the backup. This is a serious security risk. Use credential/session versions, revocation markers, or full-scope invalidation post-restore to prevent old IDs from being reused.

Never run ad-hoc DDL to "quick-fix" session schemas during a restore. Compare against managed migrations and test on a copy before applying. If the attributes table or foreign keys are inconsistent, hold traffic until repository round-trips and delete semantics pass.

## 8. Verifying Namespace, Schema, and Config Across All Instances

After restore or failover, every node must share identical configuration:

- Redis host/cluster, database index, namespace, and serializer;
- JDBC URL, schema, table name, transaction manager, and migration version;
- session timeout and cookie policy;
- application version and session attribute compatibility;
- encryption keys or key versions if session payloads are encrypted;
- principal index and event configuration if the app depends on them.

One node using a different namespace mints fresh sessions while peers restore old ones, producing random load-balancer-dependent login failures. One node using an older serializer may read sessions that newer nodes cannot.

Add startup/readiness verification confirming required backends and schemas. Never expose secrets or session IDs in health responses. Exposing safe status for dependency health, schema version, and repository type is acceptable.

## 9. Criteria Confirming the Repository Has Recovered

Before opening traffic, verify these operations against the live backend:

| Check | How to verify | Pass criteria |
|---|---|---|
| Connectivity | Connect from all application nodes | Zero DNS, TLS, ACL, pool, or timeout errors |
| Create | Create synthetic session | Valid, non-colliding ID issued |
| Save | Write metadata and attributes | Persists cleanly per contract |
| Find | Read session back from another request/connection | Accurate ID, timestamps, timeout, and attributes restored |
| Expiration | Use short test timeout or expired fixture | Expired session not returned as valid |
| Delete | Invalidate/delete test session | ID can no longer be restored |
| Serialization | Read payloads written by current app version | No format/class errors |
| Multi-instance | Write on node A, read on node B | Identical session state |
| Revocation | Test logged-out/revoked ID | Old ID denied authentication |
| Monitoring | Inspect metrics/logs | Error rates and latencies within thresholds |

A `PING` or `SELECT 1` verifies only basic connectivity. It does not prove the repository can serialize, save, restore, expire, and delete sessions properly.

## 10. Canarying and Ramping Traffic Incrementally

Once backend checks pass:

1. Start one application node with verified config/secrets.
2. Run a synthetic login/session round-trip using a test account.
3. Confirm the next request can hit another node and restore the same session.
4. Test logout and replay of the old ID.
5. Watch repository latency, error rates, login failures, session creation, and expiration.
6. Route a small slice of traffic, then ramp incrementally against defined thresholds.
7. Keep rollback ready if errors climb or session data shows inconsistency.

Never use real user accounts or real session cookies in synthetic checks. Test accounts must carry least privilege and clean up data after verification.

## 11. When Must Users Be Required to Log In Again?

Re-authentication is appropriate when:

- the session store lost data and old sessions cannot be recovered;
- restoring from backup may resurrect logged-out or revoked sessions;
- session attributes are incompatible with the application version;
- you cannot verify whether sessions still belong to valid principals or remain unexpired;
- encryption/signing keys rotated or may have been compromised;
- session IDs or cookies are at risk of theft;
- namespaces/indexes are corrupted and mappings cannot be verified;
- security policy mandates revoking all sessions after an incident.

Do not force users to log in again merely because one node briefly lost connectivity while the shared store remained consistent and sessions can be verified once the node recovers. Avoid unnecessary mass logouts, as they trigger login storms, spike identity provider load, and strain a freshly recovered session store.

When re-login is necessary, state clearly that sessions expired and users must re-authenticate. Never ask users to send old cookies, session IDs, or passwords through support channels.

## 12. Controlled Revocation of Legacy Sessions

Several mechanisms exist depending on repository and scope:

### Revoking by Principal

If the repository supports principal lookups, enumerate and invalidate sessions for a user or group of users. Ensure principal indexes are populated and uncorrupted post-restore.

### Revoking by Namespace

If all sessions for one application/namespace are affected, purge data within that scope using approved tools. Verify key patterns/schemas before executing; never wipe a shared Redis database.

### Credential/Session Version

Applications can maintain an authentication version or session generation in an authoritative datastore. Sessions embed the version at login; every protected request checks it against the current authoritative version. Incrementing the version invalidates legacy sessions immediately without locating and deleting every session upfront.

Conceptual example:

~~~java
boolean isCurrentSession(long sessionVersion,
                         long accountSessionVersion) {
    return sessionVersion == accountSessionVersion;
}
~~~

This is an illustrative check only. The authoritative value must come from a trusted source with appropriate consistency and be enforced at the service/filter boundary per policy. Never store the authoritative version solely inside the session itself; otherwise restoring an old session carries the old version and falsely validates itself.

### Revocation Markers

A marker recording that a session ID or generation was revoked prevents replay when the session backend is restored. Markers must live somewhere that does not roll back alongside session snapshots, or be reapplied post-restore. Ensure marker TTLs outlive the window during which old sessions could be replayed.

Never build markers from raw session IDs in logs or metrics; treat IDs like credentials. If the marker store is also untrusted, invalidate all sessions and require re-authentication.

## 13. Re-Authentication and Creating New Sessions

When users log back in:

1. Browser sends login request over HTTPS.
2. Spring Security validates credentials/MFA per current policy.
3. Session fixation protection rotates the session ID at the authentication boundary.
4. Fresh `SecurityContext` is stored in the new session via the repository.
5. Response issues a new session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite`.
6. Subsequent requests restore the new session from Redis/JDBC.

Never reuse an old cookie/session ID simply because the browser still holds it. Post-revocation, the server must reject old IDs. Clearing cookies client-side avoids resending stale IDs, yet never replaces server-side invalidation.

If using MFA or step-up authentication, require additional verification post-incident based on risk severity. Never automatically downgrade authentication strength merely to reduce friction.

## 14. Differences Between Session Recovery and Business Data Recovery

Sessions can be rebuilt via login; business data requires dedicated recovery processes:

| Data | Recovery source | Can re-login replace restore? |
|---|---|---|
| Session ID and attributes | Redis/JDBC session repository | Yes, invalidate and create new sessions |
| `SecurityContext` | Fresh session after authentication | Yes, re-authenticate |
| Shopping cart | Business database/cache per design | Never assume losing a session means losing carts |
| Orders | Order database | No; must recover business records |
| Payments | Payment ledger/provider reconciliation | No; requires transaction reconciliation |
| Balances/inventory | Database/ledger/inventory service | No; requires transactions and reconciliation |
| In-progress workflows | Workflow store or database | Recover from authoritative business state |

Never use session snapshots to recover orders, balances, or inventory. Never assume a transaction failed merely because the browser lost its session; query transaction state via idempotency keys or business reference IDs.

## 15. Incompatible Session Attributes After Deployment

Rolling deployments can leave nodes running two application versions simultaneously. Sessions written by the newer version may hold attributes the older version cannot deserialize. During post-incident restores, this issue surfaces readily if backups came from an earlier version.

Strategies:

- prefer stable primitive/DTO types or reference IDs over large object graphs;
- version payloads if the application manages serialization explicitly;
- support reading legacy formats during transition periods when needed;
- deploy in read/write-compatible stages;
- test session fixtures from prior versions;
- if safe conversion is impossible, invalidate incompatible sessions and require re-login.

Never catch deserialization errors and proceed with a partial `SecurityContext`. If authentication payloads are corrupted or incomplete, fail closed.

## 16. Security When Restoring from Backups

Backups can contain bearer session state and personal data. Restore procedures must:

- verify backup origin and access permissions;
- record timestamps, checksums, or platform integrity metadata;
- restore strictly into the intended cluster/database/namespace;
- enforce separation between approvers and executors;
- never copy production session backups into lower-security environments;
- protect encryption keys and secrets independently of backups;
- evaluate sessions logged out/revoked after the backup timestamp;
- invalidate sessions whenever revocation state cannot be guaranteed;
- purge temporary copies post-recovery per retention policy.

If session secrets or encryption keys were compromised, restoring data alone is insufficient. Rotate secrets following a compatibility plan, invalidate sessions decryptable/forgeable with compromised keys, and audit related credentials.

## 17. Health Checks and Readiness Post-Recovery

Health checks should distinguish:

- **Liveness:** the application process is alive and able to continue running.
- **Readiness:** the node can serve functional traffic, including mandatory session dependencies.
- **Dependency health:** Redis/JDBC is reachable and able to execute required operations.

Restarting the application simply because the session store blips is unnecessary. Liveness can stay healthy while readiness flips to refusing traffic if protected requests cannot operate safely.

Readiness probes must be lightweight and bounded by timeouts. Running full create/save/find/delete probes too frequently adds load or junk data; if synthetic repository checks are needed, run them on a separate cadence and clean up test records.

After backend recovery, do not flip readiness back on based solely on a single ping. Verify repository round-trips, schemas/namespaces, and legacy-session policies first.

## 18. Sample Runbook When Redis Session Store Loses Data

1. Pause or throttle traffic to nodes unable to restore sessions safely.
2. Identify Redis topology, primary/replicas, persistence, and last trustworthy data timestamp.
3. Restore/fail over per Redis runbook; verify endpoint, TLS, ACLs, database index, and namespace.
4. Check keyspace/replication/memory and notification status if the app depends on them.
5. Use a synthetic session to verify create, save, find, expire, and delete.
6. Assess whether restore risks resurrecting logged-out/revoked sessions or exposed session IDs.
7. If safety cannot be proven, revoke the affected session namespace or bump credential/session generations.
8. Start one application node, verify new logins succeed, and confirm old-ID replays are rejected.
9. Canary traffic while watching repository errors, login rates, session creation rates, and latency.
10. Ramp traffic incrementally and notify users to log in again if required.

Never run `FLUSHALL` or `FLUSHDB` if Redis holds other workloads. Deletion scope must be verified by namespace/database with appropriate backups.

## 19. Sample Runbook When JDBC Session Tables Are Corrupted

1. Identify database/schema and backup/transaction-log timestamps.
2. Restore the database per DBA procedure; never edit production tables directly without testing on a copy.
3. Verify `SPRING_SESSION`, `SPRING_SESSION_ATTRIBUTES`, indexes, foreign keys, and privileges.
4. Confirm migration/schema versions match the application.
5. Run repository round-trips: create, save, find, update, and delete.
6. Verify `EXPIRY_TIME`; expired sessions must not restore even if rows await cleanup.
7. Compare backup timestamps against logouts, revokes, and password changes.
8. If restore could resurrect old sessions, invalidate the affected scope or enforce version/revocation markers.
9. Canary one node, test fresh login, and verify requests routed through a second node.
10. Open traffic while monitoring query latency, pools, cleanup backlogs, and serialization errors.

Never wipe all session rows just to get the application booting without communicating and assessing impact. When forcing all users to log in again, document scope, rationale, and execution timestamp.

## 20. Criteria Confirming Recovery Is Complete

Close the incident only once all relevant conditions pass:

- Redis/JDBC primary/cluster/database is healthy with proper topology.
- All application nodes share identical endpoints, namespaces/schemas, serializers, and timeouts.
- Repository create/save/find/delete works end-to-end across real integration paths.
- Expired sessions are not restored.
- Logged-out/revoked sessions cannot be replayed.
- Session attributes deserialize cleanly on the current application version.
- Fresh logins issue new session IDs restored cleanly on follow-up requests.
- Nodes share sessions accurately per design.
- Health/readiness reflects true serving capability.
- Error rates, latencies, connection pools, and cleanup backlogs sit within thresholds.
- Affected users were notified to re-authenticate if required by policy.
- Business data was reconciled independently if the incident touched business databases.

Record before/after metrics, recovery duration, revoked session counts, re-login rates, and canary errors. Never rely on "all dashboards green" as the sole criterion.

## 21. Recovery Drill Testing

Recovery must be rehearsed periodically in staging or isolated environments:

| Scenario | Execution | Proof required |
|---|---|---|
| Redis failover | Stop primary or switch endpoint per drill | App reconnects and sessions verify cleanly |
| Old Redis restore | Restore snapshot predating several logouts | Revoked sessions do not resurrect |
| JDBC restore | Restore backup into test database | Schema and repository function properly |
| Schema mismatch | Apply mismatched migration version | Readiness refuses traffic safely |
| Serialization mismatch | Generate session fixture from old app version | Migration or re-login applies per policy |
| Secret rotation | Rotate encryption/connection secrets | Nodes adopt new keys/secrets and handle old sessions |
| Partial node failure | Cut store access on one node | Load balancer/readiness removes node per policy |
| Session replay | Replay old cookie post-revocation | Server rejects old ID |
| Login burst | Many users re-authenticate simultaneously | Identity provider and session store absorb load |
| Recovery rollback | Canary fails | Can revert to stable config/backend without corrupting data |

Measure RTO from detection until safe traffic is served; measure RPO from the last trustworthy data point. Note manual bottlenecks and automate where appropriate.

## 22. Preparing for Sudden Re-Login Bursts

When many sessions must be invalidated, login traffic can spike sharply in a short window. Prepare:

- capacity across identity providers, MFA providers, and user databases;
- sensible rate limits blocking brute force without locking out legitimate users;
- connection pools and write throughput for Redis/JDBC;
- autoscaling for application nodes;
- client backoff mechanisms and clear retry messaging;
- support workflows for users locked out of email/MFA;
- dashboards tracking login success/failure, session creation rate, and repository latency.

Never automatically mint anonymous sessions in place of login to shed load. Never lower MFA requirements or skip credential checks during an incident. When ramping traffic by cohorts, prefer controlled canaries or user cohorts.

## 23. Communicating with Users and Support Teams

Communications should clarify:

- users may need to log in again;
- business data such as confirmed orders remains accessible via their account after login if business systems were unaffected;
- never ask users to send session cookies, session IDs, passwords, or MFA codes to support staff;
- if an action right before the incident had an uncertain outcome, look up status by transaction ID rather than resubmitting a new transaction;
- official support channels and MFA recovery steps if needed.

Never claim business data is intact without reconciling it. Session stores and business databases can suffer distinct failures.

## 24. Common Recovery Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Opening traffic right after Redis ping succeeds | Repository or namespace may still be wrong | Run full app-level session round-trips |
| Restoring old session backups without checking logouts | Revoked sessions may resurrect | Compare backup and revoke timestamps; invalidate if unsure |
| Running `FLUSHALL` on shared Redis | Wipes other applications' data | Scope by namespace/database and operation bounds |
| Checking only JDBC `SELECT 1` | Schemas/permissions/serialization may still fail | Test real create/save/find/delete |
| Keeping sessions with deserialization failures | May run with incomplete `SecurityContext` | Fail closed and require re-login |
| Treating lost sessions as lost orders | Wrong business handling or duplicate transactions | Look up orders/payments from authoritative stores |
| Deleting cookies client-side only | Old IDs can still be replayed | Invalidate server-side or enforce revocations/versions |
| Opening all nodes simultaneously | Misconfiguration repeats cluster-wide | Canary and verify node-by-node |
| Ignoring login burst preparation | Identity provider or store gets overwhelmed | Capacity plan, backoff, and autoscaling |
| Never rehearsing restores | Actual RTO misses targets | Run recovery drills and verified runbooks |

## 25. Recovery Checklist

- [ ] Incident scope and last trustworthy data timestamp determined.
- [ ] Session store separated clearly from business datastores.
- [ ] Redis/JDBC recovered per backend runbook.
- [ ] Endpoints, credentials, TLS, namespaces/schemas, and migrations verified.
- [ ] All nodes share identical configuration and compatible serializers.
- [ ] Repository create/save/find/delete tested end-to-end.
- [ ] Expiration logic and cleanup verified independently.
- [ ] Evaluated risk of restore resurrecting logged-out/revoked sessions.
- [ ] Old session IDs rejected after revocation/rotation.
- [ ] Explicit decision made: retain sessions, revoke by principal/namespace, or invalidate all.
- [ ] Fresh logins and new sessions work across multiple instances.
- [ ] Readiness, metrics, logs, and alerts meet criteria.
- [ ] Login-burst plan ready if broad re-authentication is required.
- [ ] Users and support teams received clear guidance.
- [ ] Actual RTO/RPO, data loss, and follow-up actions documented.

## 26. Concluding Principles

- Reachable backend does not mean the session repository has recovered.
- Verify create, save, find, delete, expiration, serialization, and multi-instance sharing before opening traffic.
- Distinguish valid active session data from lingering physical records.
- Evaluate backup timestamps against logouts, revokes, and credential changes.
- Never restore old sessions blindly; doing so can resurrect revoked identifiers.
- Whenever integrity cannot be proven, fail closed and require re-authentication.
- Clearing cookies in the browser does not replace server-side session revocation.
- Sessions can be rebuilt via login; orders, payments, balances, and inventory must be recovered from business sources.
- Reopen traffic via canaries, monitor metrics, and keep a rollback plan.
- Rehearse RTO/RPO and login bursts before real incidents strike.

Spring Session recovery completes when the application authenticates securely, the repository behaves consistently across all nodes, and legacy sessions are handled under an explicit policy. Whenever session data can no longer be trusted, requiring users to log in again is a valid recovery outcome. What matters is guaranteeing that new sessions originate from current authentication flows, old IDs cannot be replayed, and business data is reconciled against its authoritative store.

## References

- Spring Session – HttpSession integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Session – Redis configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session – JDBC configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Security – Session management: https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html
- Redis – Persistence: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- PostgreSQL – Backup and restore: https://www.postgresql.org/docs/current/backup.html
