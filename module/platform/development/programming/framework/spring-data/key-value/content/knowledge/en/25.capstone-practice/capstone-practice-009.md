# Evaluating Solution Limitations and Planning Migration to a Durable Store

Spring Data KeyValue with the Map adapter is a great way to learn keyspaces, entities, `KeyValueTemplate`, repositories, and query engines. However, an in-JVM Map holds data only in process memory. When the process stops or restarts, data can be lost; multiple application instances also do not automatically share the same Map. Therefore, before using this approach for data that needs to persist long-term, you must evaluate business requirements and plan a migration to a durable store.

This capstone puts you in the role of designing a session management system. The current version stores `Session` using Spring Data KeyValue and the Map adapter. The system is about to scale to multiple instances, needs to survive restarts, enforce session expiration, and support operations. Your task is to evaluate the limits of the current design, choose a target backend based on requirements, design a data migration path, and define a controlled testing and cutover plan.

## 1. Capstone Context

The application has a session entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String customerId;
    private String state;
    private Instant createdAt;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(
            String id,
            String customerId,
            String state,
            Instant createdAt,
            Instant expiresAt) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
        this.createdAt = createdAt;
        this.expiresAt = expiresAt;
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getState() { return state; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getExpiresAt() { return expiresAt; }
}
```

Current repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository extends KeyValueRepository<Session, String> {
}
```

Assume the initial version ran on a single JVM with data stored in the Map adapter. The application needs to transition to an environment with the following characteristics:

- At least two service instances running concurrently.
- Sessions must survive restarts or deployments.
- Expired sessions must be handled according to a clear policy.
- Instances must read and update the same session state.
- Data can be exported/imported during a controlled migration window.
- Logs and metrics must never expose session secrets.

These are exercise assumptions. When applying to a real system, replace them with figures and requirements confirmed by the product owner.

## 2. Evaluating Map Adapter Limitations

The Map adapter works well for practice exercises or temporary single-process storage. It does not inherently meet the requirements of a shared, durable store.

| Aspect | In-JVM Map | Deployment Consequence |
|---|---|---|
| Durability | Data lives in the process heap | Restarts/crashes can wipe all data |
| Multi-instance sharing | Each JVM has its own Map | Instance A does not automatically see B's changes |
| Backup/restore | No default durable snapshots | Must export while process is alive or rebuild from another source |
| Replication/failover | No inter-JVM replication by default | Cannot rely on Map to fail over when an instance fails |
| Concurrency | Concurrent Map may protect individual Map operations | Entity read–modify–write sequences can still lose updates |
| Transactions | Does not participate in a transaction manager by default | Cannot assume rollback across multiple operations |
| TTL/expiry | Often requires application logic to check and delete | Expired entries can still occupy memory if not cleaned up |
| Index/query | Property queries may have to scan values | Cost grows with the number of entries |
| Observability | No rich backend metrics by default | Must measure size, throughput, and errors in-process |

An important point: once the process has stopped and the Map is lost, you cannot export data from the old Map. Migration must run while source data still exists, or another source of truth must exist to rebuild the data. Never promise that lost sessions can be recovered merely by switching adapters.

## 3. Classifying Data Before Migration

Not every entry in the Map needs migration. Classify data by business role:

| Data Category | Question | Appropriate Handling |
|---|---|---|
| Rebuildable cache | Can it be reloaded from a source database or API? | Do not migrate; repopulate cache after cutover |
| Active sessions | Does losing a session hurt user experience or security? | Migrate within remaining validity window or require users to sign in again |
| Business data | Is this the source of truth? | Move to a durable store with backups and recovery policies |
| Temporary locks/counters | Can they be recreated safely? | Evaluate atomicity, expiry, and post-restart semantics separately |
| Audits/events | Are retention and traceability required? | Use a durable log/event store; do not keep only in a Map |

For sessions, explicitly decide which sessions must be preserved across cutover. Expired, revoked, or invalid sessions should not be migrated just because they happen to exist in the Map.

## 4. Defining Requirements Before Choosing a Backend

Choose a backend based on access patterns and operational requirements, not merely because that backend also has a key-value API.

Answer these questions:

1. Must data survive restarts/crashes?
2. What is the maximum acceptable data loss (RPO)?
3. What is the maximum acceptable recovery time (RTO)?
4. How many instances read/write the same keyspace?
5. Is automatic TTL/expiry needed?
6. Are atomic updates, optimistic locking, or multi-key transactions needed?
7. Are queries primarily by ID or by property/filter/sort?
8. Are relationships, joins, reporting, or data constraints needed?
9. Is the data sensitive, requiring encryption, access control, and auditing?
10. What are the expected entry count, value size, and request rate?

Example requirements for the capstone:

| Property | Assumed Requirement |
|---|---|
| Instance count | 2–5 service instances |
| Data | Expiring sessions, read by ID |
| Durability | Must survive restarts per configured backend persistence |
| Data sharing | All instances see the same session store |
| Expiry | Expired sessions must fail validation; data cleaned per policy |
| Concurrency | Session update/revocation must have clear semantics |
| Queries | Primarily by ID; some queries by customer/state for operations |
| Recovery | Backup/restore and recovery drills in place |

The numbers in the table are example inputs, not default SLAs of Spring Data KeyValue.

## 5. Comparing Durable Store Options

Common options:

| Option | Suitable When | Points to Evaluate |
|---|---|---|
| Spring Data Redis | Key-value data, key-based access, TTL, low latency | Persistence, replication, eviction, transaction semantics, backup, and Redis operations must be configured |
| Relational database via Spring Data JPA/JDBC | Need transactions, constraints, relations, and reporting queries | Schema, indexes, connection pools, migrations, and query cost |
| Document database | Values have document structure and field-level queries are needed | Indexes, consistency, document size, transactions, and schema evolution |
| Other key-value backends | Need specific throughput or distribution characteristics | Client/adapter, consistency, partitioning, backup, and query capabilities |

Redis is often a natural fit for key-value sessions with TTL, but using Spring Data Redis does not guarantee durability automatically. You must configure persistence (e.g. snapshots or append-only logs), replication, backups, eviction, and monitoring to meet RPO/RTO targets. If session data is a critical source of truth, weigh transaction requirements and recoverability before committing.

If sessions are merely rebuildable temporary state or users can sign in again, another strategy is viable: store minimal tokens/session metadata in a durable store while skipping migration for rebuildable cache data. Decisions must rest on the business impact of losing a session.

## 6. Decision Matrix for the Capstone

Score each backend against real requirements, such as 1 (unsuitable) to 5 (well suited). Do not sum scores before identifying mandatory criteria; a backend failing mandatory durability or atomicity requirements can be disqualified regardless of total score.

| Criterion | Example Weight | Map | Redis with Persistence Configured | Relational DB |
|---|---:|---:|---:|---:|
| Survives restart | Mandatory | 1 | 4 | 5 |
| Multi-instance sharing | Mandatory | 1 | 5 | 5 |
| Session TTL | High | 2 | 5 | 2 |
| Transactions/constraints | Per use case | 1 | 2–3 | 5 |
| Key-based lookup | High | 4 | 5 | 4 |
| Relational/reporting queries | Low for sessions | 1 | 2 | 5 |
| Current operational simplicity | High | 5 | 3 | 3 |

Scores only illustrate how to frame the discussion; replace them with evaluations from your operations team and actual backend. In this capstone, assume the team selects Redis because access is primarily by key, TTL is needed, and multiple instances share state. This decision is valid only when persistence, replication, backups, eviction policies, and restore procedures are configured, tested, and monitored.

If sessions require multi-record transactions, relational reporting, or strict constraints, a relational database may fit better. No single backend is optimal for every access pattern.

## 7. Target Architecture and Abstraction Boundaries

Services should not depend directly on the Map adapter or Redis client. Create a business-oriented port so implementations can be swapped without changing use cases:

```java
import java.time.Instant;
import java.util.Optional;

public interface SessionStore {

    void save(Session session);

    Optional<Session> findById(String sessionId);

    boolean revoke(String sessionId);

    void deleteExpired(Instant now);
}
```

Service depending on the port:

```java
import java.time.Instant;
import java.util.Optional;

public class SessionService {

    private final SessionStore sessions;

    public SessionService(SessionStore sessions) {
        this.sessions = sessions;
    }

    public Optional<Session> getActiveSession(String id, Instant now) {
        return sessions.findById(id)
            .filter(session -> session.getExpiresAt().isAfter(now))
            .filter(session -> "ACTIVE".equals(session.getState()));
    }
}
```

The current implementation can be `MapSessionStore`; the target implementation can be `RedisSessionStore`. Both implement `SessionStore`, yet they do not need to share the same persistence entity if metadata differs. For instance, Spring Data KeyValue uses `@KeySpace`, whereas Spring Data Redis typically uses Redis mappings such as `@RedisHash`. You can keep a shared domain model and create separate persistence models/converters per adapter.

```mermaid
flowchart LR
    A["SessionService"] --> P["SessionStore port"]
    P --> M["MapSessionStore"]
    P --> R["RedisSessionStore"]
    M --> K["Spring Data KeyValue / Map adapter"]
    R --> D["Spring Data Redis / Redis"]
    K --> V["JVM heap"]
    D --> S["Configured Redis persistence and replication"]
```

At cutover time, only one implementation is designated as the primary writer. Never let both Map and Redis accept writes outside the planned migration mechanism.

## 8. Designing the Model and Expiration Semantics

Before migration, define how session expiration is represented:

- `createdAt`: session creation timestamp.
- `expiresAt`: timestamp when the session expires.
- `state`: ACTIVE, REVOKED, or defined business states.
- `id`: unique session ID.
- `customerId`: link to user; do not assume a foreign key if the store lacks relational constraints.

The application must check `expiresAt` when validating a session, even when the backend supports TTL. TTL cleans up physical storage; it does not replace business expiration checks. If the backend deletes an expired key slightly late, an expired session must still be rejected.

When moving from Map to Redis, compute TTL based on remaining lifetime:

```text
remainingTtl = expiresAt - migrationTime

If remainingTtl <= 0:
    do not migrate session
Otherwise:
    write session with TTL = remainingTtl
```

Do not reset a full TTL starting from migration time if the session already existed beforehand; doing so unintentionally extends session lifetimes.

## 9. Preparing Source Data Before Migration

Because the Map lives only inside the process, migration must run while the old application is still running and source data has not been lost. Before exporting:

1. Identify which instance holds the Map containing data to migrate.
2. If multiple independent Map instances exist, gather data from all instances and detect duplicate IDs or conflicting states.
3. Define the write-freeze window or change-capture mechanism during export.
4. Check heap capacity and export time limits.
5. Identify which fields must be masked or omitted from intermediate files.
6. Protect export files like production data: encryption, access controls, retention periods, and secure deletion after migration.
7. Record entry counts per keyspace and active session counts.

If data resides in a single JVM, the export can read from the live adapter. If data was already lost after a restart, another source of truth must rebuild it; recovery from an empty Map is impossible.

## 10. Batch Data Export

With Spring Data KeyValue, you can use a repository/template to read entities or `KeyValueAdapter.entries(keyspace)` when both keys and values are needed. `CloseableIterator` must be closed after use.

Conceptual iterator-based export example:

```java
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("sessions")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();
        Object key = entry.getKey();
        Object value = entry.getValue();

        // Validate, transform, and write to export sink in batches.
        exportSink.write(key, value);
    }
}
```

This is pseudocode at the export boundary; `adapter` and `exportSink` are provided by the migration job. Never log raw session secrets. If export files contain session credentials, protect the files with security controls equal to or stronger than the source store.

For large datasets, avoid collecting every entry into a single `List` when batch writing is possible. Store export metadata such as timestamp, keyspace, record count, schema version, and checksums; never store secrets in the manifest.

## 11. Idempotent Transform and Import

Migrations should be safely rerunnable on the same batch. Each record must be transformed according to explicit rules:

1. Verify the ID is non-empty and validly formatted.
2. Confirm `createdAt` and `expiresAt` parse cleanly.
3. Skip or flag expired sessions.
4. Normalize state to the target schema.
5. Never extend TTLs.
6. Check for duplicate IDs and apply defined conflict rules.
7. Write using upsert/conditional writes appropriate to the target backend.
8. Save batch results so retries do not duplicate side effects.

Example processing rules:

| Condition | Action |
|---|---|
| Valid ID, unexpired, absent in target | Import |
| Valid ID, expired | Skip and count separately |
| ID exists in target, matching checksum | Mark as imported |
| ID exists in target, different value | Send to conflict report, do not blindly overwrite |
| Missing required field | Quarantine record for investigation |
| Transient target backend error | Retry with bounded attempts and backoff |

Do not blindly call `save` if target adapter semantics could overwrite newer data. The migration job must know which record is authoritative and which version/timestamp is permitted to win.

## 12. Verifying Data After Import

Do not compare only total record counts. Verify across multiple layers:

- Total counts of exported, imported, skipped expired, quarantined, and conflicted records.
- Counts by keyspace/state or business group.
- IDs present in target with no duplicates.
- Checksums across normalized business fields.
- `createdAt`, `expiresAt`, and remaining TTL.
- Read back through the target API/repository, not only raw backend reads.
- Test revocation, expiry, and concurrent updates on the new store.

A reconciliation report might look like:

| Metric | Count |
|---|---:|
| Exported | 12,500 |
| Imported | 12,120 |
| Skipped expired | 300 |
| Quarantined | 20 |
| Conflicts | 60 |
| Reconciled total | 12,500 |

Numbers are illustrative only. Group sums must reconcile to the total exported; conflicts/quarantines must be resolved or accepted by business owners before cutover.

## 13. Choosing a Synchronization Strategy During Transition

There are three common strategies:

| Strategy | Approach | Advantages | Risks |
|---|---|---|---|
| Stop-the-world | Stop writes, export, import, verify, then enable new store | Easy reconciliation, avoids dual-write | Involves downtime |
| Controlled dual-write | Write to both source and target during transition | Can reduce downtime | Partial failures, write ordering, retries, and divergence |
| Shadow read | Writer stays on source; parallel reads on target to compare | Tests target before cutover | Added load, requires log filtering and preventing shadow results from affecting responses |

For an in-JVM Map and a session store that can tolerate a brief maintenance window, stop-the-world is usually easiest to control. If low downtime is required, design a change log or dual-write with idempotency, versioning, and reconciliation; never just add a second write call to the service and assume migration is safe.

Independent Maps across multiple instances pose a special problem: if each instance holds separate state, gather and merge data from every instance before shutting them down. If the same ID has different states, you need a rule to pick the winning version or require users to start a new session.

## 14. Cutover Plan

A cutover plan can be broken into phases:

1. **Freeze changes:** lock deployments and announce the maintenance window.
2. **Quiesce writes:** stop creating/updating/revoking sessions on the source or switch requests to maintenance mode.
3. **Final export:** export the final delta from all relevant Map instances.
4. **Import:** transform and batch-import into the target backend.
5. **Reconcile:** compare counts, IDs, checksums, states, and TTLs.
6. **Smoke test:** create, read, revoke, expire, and restart backend/service in the cutover environment.
7. **Switch writer/reader:** configure services to use the target implementation; avoid having two stores act as simultaneous sources of truth.
8. **Observe:** monitor error rates, latency, connections, evictions, memory, persistence, and missing-session rates.
9. **Close migration:** archive sign-off records, metrics, and reconciliation results; delete export files per retention policy.

```mermaid
flowchart TD
    A["Assess requirements and choose backend"] --> B["Prepare target adapter and contract tests"]
    B --> C["Freeze/Quiesce writes on Map"]
    C --> D["Export from all live Map sources"]
    D --> E["Transform and idempotent import"]
    E --> F["Reconcile count, ID, checksum, TTL"]
    F --> G{"All criteria pass?"}
    G -- "No" --> H["Quarantine / fix data / rollback"]
    H --> E
    G -- "Yes" --> I["Switch traffic to new store"]
    I --> J["Monitor and confirm stability"]
```

Do not switch traffic while unclassified conflicts remain or before the target backend satisfies agreed persistence/restore requirements.

## 15. Rollback Plan

Rollback must be designed before cutover, not improvised during an incident:

- Keep previous release artifacts and configurations ready.
- Keep export snapshots secure throughout the rollback window.
- Define when reverting to Map is permitted; if the new store has already accepted writes, handle newly created data before rolling back.
- Because Map is ephemeral, rolling back to Map may lose changes created after cutover. Reverse export or forcing users to create fresh sessions may be required.
- Set rollback thresholds: read/write error rates, latency, invalid session ratio, persistence or restore failures.
- Rehearse rollback in staging with representative data.

Do not treat flipping config back to Map as a complete rollback if new data exists solely in the target backend. Rollback must account for data flow and consistency, not only code deployment.

## 16. Pre-Cutover and Post-Cutover Testing

### Contract Tests

- Insert, find, update, and delete by keyspace and ID.
- Duplicate ID behavior per chosen semantics.
- Criteria queries, count, exists, sorting, and ranges in use.
- Mapping, converters, type metadata, and entity inheritance.
- Session expiration and revocation.
- CloseableIterator/Stream and resource lifecycle if the adapter supports scanning.

### Integration and Operational Tests

- Multiple instances reading and updating the same session concurrently.
- Restarting services and backend, verifying data survives as required.
- Backup/restore rehearsal.
- Backend unavailable, timeouts, and retries.
- Connection pool exhaustion or network interruptions.
- TTL, eviction, and memory pressure.
- Load testing at expected session counts and throughput.
- Verifying logs contain no session secrets.

### Migration Tests

- Re-running batch import does not duplicate or overwrite newer data.
- Expired sessions are skipped accurately.
- Conflicts and malformed records are quarantined.
- Checksums and record counts reconcile cleanly.
- Cutover and rollback are rehearsed.

## 17. Phased Implementation Plan

| Phase | Tasks | Outputs |
|---|---|---|
| 1. Discovery | Measure keyspaces, record counts, access patterns, NFRs, and sensitive data | Baseline and requirement matrix |
| 2. Backend decision | Compare Redis/JPA/document store against mandatory criteria | ADR with rationale and trade-offs |
| 3. Abstraction | Extract `SessionStore` port from service | Service decoupled from Map API |
| 4. Target adapter | Implement RedisSessionStore or chosen implementation | Target adapter and operational config |
| 5. Contract tests | Run identical tests against old/target adapters | Compatibility report |
| 6. Migration rehearsal | Export/import/verify on a data copy | Reconciliation results and execution timing |
| 7. Cutover | Freeze, final export, import, and traffic switch | New store is primary write source |
| 8. Stabilization | Monitor, run backups, restore tests, and fix issues | Stability sign-off and migration closure |

Each phase needs an owner, timeline, entry/exit criteria, and rollback steps. Do not bundle backend selection, code refactoring, and production cutover into one uncheckpointed change.

## 18. Capstone Acceptance Criteria

The capstone plan is sufficiently thorough when reviewers can answer "yes" to every question below:

- Classified data requiring migration vs. rebuildable data.
- Explicitly documented Map limits regarding restarts, multi-instance, backups, transactions, and concurrency.
- Defined concrete RPO/RTO requirements and expiration policies.
- Selected the target backend based on access patterns and mandatory criteria.
- Configured/tested persistence, replication, backups, eviction, and restore on the target backend.
- Service depends on a business abstraction rather than directly on the legacy adapter.
- Shared contract tests exist for both old and new adapters.
- Export/import covers idempotency, conflict handling, and reconciliation.
- Cutover and rollback plans address data direction as well as code.
- Migration rehearsal and operational monitoring are in place.
- Logs, export artifacts, and secrets are protected.
- Does not claim lost Map data can be recovered without another source of truth.

## 19. Practice Exercises

Produce the following deliverables for the session system in the capstone context:

1. Write a functional and non-functional requirements table including RPO, RTO, TTL, throughput, and instance count.
2. List at least five Map adapter limitations directly affecting requirements.
3. Compare at least two durable backends and justify the selection.
4. Diagram current and target architectures showing repository/adapter/service boundaries.
5. Define the export format, schema version, and checksum; exclude secrets from logs/manifests.
6. Write migration pseudocode with expired-skipping, idempotent import, and conflict quarantine.
7. Write contract tests for CRUD, keyspace, mapping, and queries.
8. Write integration tests for restarts, multiple instances, and expiration.
9. Build a cutover checklist with rollback thresholds.
10. Write an ADR explicitly documenting trade-offs, assumptions, and remaining risks.

### Compact ADR Template

```text
Decision: Migrate Session store from Map KeyValue to <target backend>

Context:
- Map exists only for the JVM lifecycle.
- Application needs to share sessions across multiple instances.
- Sessions require expiry policies and backup/restore.

Decision drivers:
- Durability / RPO / RTO
- Read/write patterns and latency
- TTL and atomic updates
- Backup, restore, replication, and operations
- Cost and team capability

Chosen option:
- <backend, adapter, persistence configuration>

Rejected options:
- <option> — <reason>

Migration:
- Freeze, export, transform, import, reconcile, cutover

Rollback:
- <conditions, data direction, trigger threshold>

Risks and follow-ups:
- <remaining risks and owner>
```

## 20. Mistakes to Avoid

**Swapping only the dependency while keeping Map assumptions.** The new backend has different query, serialization, concurrency, and transaction semantics.

**Assuming choosing Redis automatically provides durability.** Persistence, replication, backups, and restore must be configured, tested, and monitored.

**Migrating every entry without checking expiration.** Expired or revoked sessions should not return to active status.

**Attempting to export after the Map is lost.** In-heap data cannot be recovered by a migration job alone.

**Dual-writing without handling partial failures.** One store can succeed while the other fails.

**Comparing only total record counts.** Matching counts do not prove IDs, values, states, and TTLs are correct.

**Rolling back solely via configuration changes.** New data may exist only in the target backend.

**Substituting mocks for backend integration tests.** Mocks do not verify real persistence, serialization, failover, or transactions.

## 21. Final Checklist

- [ ] Scope and categories of data to preserve are defined.
- [ ] Map adapter limitations are documented.
- [ ] RPO/RTO and session expiry policies are agreed upon.
- [ ] Target backend is chosen via decision matrix and ADR.
- [ ] Persistence, backup, replication, eviction, and restore are tested.
- [ ] Service depends on the `SessionStore` abstraction.
- [ ] Adapter contract tests pass on both source and target.
- [ ] Export/import supports batching, idempotency, and conflict handling.
- [ ] Data is reconciled by count, ID, checksum, state, and TTL.
- [ ] Cutover and rollback are rehearsed.
- [ ] Multi-instance, restart, concurrency, and expiry are covered by integration tests.
- [ ] Monitoring, alerting, and runbooks are ready.
- [ ] Export files and logs do not expose session secrets.

Evaluating solution limits and planning a migration to a durable store is simultaneously an architectural, data, and operational problem. The Map adapter works well for practice and temporary single-JVM storage; when requirements demand durability, multiple instances, and disaster recovery, select a backend matching verified requirements, keep services decoupled from adapters, and execute migration through a disciplined process with reconciliation, cutover, and rollback.
