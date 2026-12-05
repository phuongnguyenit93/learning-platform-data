# When to Build a Custom Repository Instead of Using Built-in Implementations

Spring Session separates the session API from the storage layer. The application continues working with `HttpSession` in Servlet or `WebSession` in WebFlux, while `SessionRepository` or `ReactiveSessionRepository` is responsible for creating, finding, saving, and deleting session data. Built-in implementations such as Redis and JDBC cover most common needs while already handling many tricky details like identifiers, timeouts, serialization, indexing, cleanup, and integration with the request lifecycle.

Building a custom repository only makes sense when there is a specific technical requirement that built-in repositories cannot satisfy and lighter-weight extension points cannot resolve. Examples include a mandatory internal data store, a proprietary storage protocol, specialized formatting or encryption requirements, or a data distribution model that existing implementations do not support. Building it yourself means the team takes responsibility for the entire session storage contract, consistency, security, expiration, events, upgrades, and operations.

Do not write a custom repository just to change the cookie name, adjust the timeout, add an attribute, tweak a JDBC schema, or use a different serializer. Those tasks usually already have configuration options or extension points. Also, do not use a session repository to protect account balances, inventory, or business invariants; such data requires its own source of truth and dedicated business transactions.

## 1. Repository as the Boundary Between the Session API and Storage

Spring Session provides two primary contracts:

| Contract | Intended For | Processing Model |
|---|---|---|
| SessionRepository<S extends Session> | Servlet applications | Synchronous |
| ReactiveSessionRepository<S extends Session> | WebFlux applications | Reactive, using Mono |

For Servlet, `SessionRepository<S>` defines the core operations:

- createSession(): creates a new, unsaved session.
- save(S session): persists the session state.
- findById(String id): looks up a session by identifier; returns null if it does not exist or is no longer valid.
- deleteById(String id): deletes the session by identifier.

For WebFlux, `ReactiveSessionRepository<S>` provides corresponding operations via `Mono<S>` and `Mono<Void>`. Do not call `block()` to turn a reactive repository into a synchronous one on the request path.

`Session` describes the data the repository needs to store, including ID, creation time, last accessed time, maximum inactive interval, attributes, and expiration state. The repository must ensure that when restoring a session, these values accurately reflect the saved state.

Spring Session uses the repository beneath its filter/manager. For Servlet, `SessionRepositoryFilter` wraps `HttpSession` and coordinates reads/saves along the request lifecycle. For WebFlux, `WebSessionManager` uses the reactive repository to create and restore `WebSession`. Therefore, a custom repository must fulfill the exact semantics expected by the integration layer above it; simply storing a map of attributes is not enough.

## 2. Start by Asking: Do You Truly Need a New Repository?

Before designing an implementation, describe the unmet requirement:

- Is the required backend an internal system unsupported by Spring Session?
- Does the session need to be written to a proprietary protocol or storage service?
- Are there encryption, partitioning, residency, or data-control requirements that existing configuration cannot meet?
- Are TTL, query, transaction, or failover semantics needed that differ from built-in implementations?
- Does the session need to be shared across multiple applications or geographic regions using a custom protocol?
- Can it be satisfied with a serializer, namespace, schema, index resolver, or customizer?
- Can an existing repository be wrapped with a small adapter/decorator?

Write testable acceptance criteria. For example, "every session must be stored in store X, have its TTL atomically renewed on write, and be recoverable across two regions under policy Y" is much more concrete than "need a more flexible repository".

If you cannot yet describe the requirement in terms of measurable behavior, there is not yet a basis for maintaining a custom implementation. Measure bottlenecks or try existing configurations first.

## 3. When Are Built-in Implementations Sufficient?

Redis and JDBC address two common categories of needs:

| Need | Typically Appropriate Option |
|---|---|
| Shared sessions across multiple instances, fast access needed, and Redis is already operated | Spring Session Redis |
| Want to use an existing relational database, schema, and backups | Spring Session JDBC |
| Only need single-process sessions for development/testing | MapSessionRepository or corresponding test setup |
| Need to find sessions by principal with Redis | Version-appropriate indexed Redis repository |
| Need to change cookie name or cookie attributes | CookieSerializer |
| Need to change session timeout | Repository/Boot property configuration |
| Need to change namespace or table name | Corresponding namespace/table name configuration |
| Need to change serialization | Appropriate serializer configuration |
| Need to customize an auto-configured repository | SessionRepositoryCustomizer or corresponding extension point |

Do not choose `MapSessionRepository` as a multi-instance production backend if each node holds its own map. Sessions will not be shared across nodes and will be lost when a process restarts. It is useful for tests, demos, or an intentionally single-process application.

## 4. Lighter-Weight Alternatives to Building a Repository

Before writing a new implementation, consider these extension points:

1. **Configuration:** timeout, namespace, cookie, table name, cleanup cron, and other already supported properties.
2. **Serializer:** change how attributes are encoded/decoded without replacing the entire repository lifecycle.
3. **IndexResolver:** change how principal or additional indexes are determined if the indexed repository supports it.
4. **Customizer:** customize the bean/repository created by Spring Boot or Spring Session.
5. **Adapter/decorator:** wrap an existing repository to add metrics, audit metadata, or narrow rules without rewriting the storage engine.
6. **Other built-in repositories:** check the Spring Session module suited to your backend or application type before implementing your own.

Example using a customizer to adjust a configured JDBC repository:

~~~java
@Bean
SessionRepositoryCustomizer<JdbcIndexedSessionRepository> jdbcCustomizer() {
    return repository -> repository.setDefaultMaxInactiveInterval(
            Duration.ofMinutes(20));
}
~~~

This is an example of customizing a built-in repository according to the API of the version in use. If you only need to change the default timeout, a customizer is smaller and far less risky than a new repository.

Do not use a customizer to alter out-of-contract semantics that the repository does not support. If new requirements demand a completely different storage model, consider a custom implementation only after evaluating the options above.

## 5. Cases Where a Custom Repository May Be Justified

### Unsupported Backend

The organization has a mandatory internal storage platform with a stable API and appropriate operational capabilities, and there is no compatible Spring Session repository. In that case, an adapter implementing `SessionRepository` can allow the application to continue using the `HttpSession` API.

### Specialized Read/Write Rules

The store requires a custom atomic operation to save the payload and TTL together, or requires a transaction protocol that built-in implementations cannot configure. You must prove those semantics are a real requirement, not an assumption.

### Custom Encryption or Partitioning Model

Session data must be encrypted per tenant/key version, partitioned by organization, or stored in a designated data region. Before writing a repository, verify whether serializers, encryption converters, namespaces, and storage-layer partitioning already suffice.

### Legacy System Integration

The application must read/write an existing session format in a legacy system. An adapter can translate the legacy format to Spring Session's `Session`. There must be a plan for handling corrupt data, schema versioning, and migration.

### Genuine Reactive Need

A WebFlux application requires a backend with a non-blocking API, but no suitable reactive repository exists. A reactive implementation may be justified; wrapping blocking calls with `Mono.fromCallable()` does not make a backend non-blocking and should not be treated as equivalent in performance.

## 6. Insufficient Reasons to Build Your Own

| Commonly Stated Reason | Approach to Try First |
|---|---|
| Want to change the cookie name | CookieSerializer or HttpSessionIdResolver |
| Want a different timeout | Configure max inactive interval |
| Want to add session attributes | setAttribute and a compatible serializer |
| Want to rename JDBC tables | Configure table name and schema |
| Want to log every save | Decorator, listener, or instrumentation |
| Want to add metrics | Micrometer/instrumentation around the repository |
| Want to look up sessions by user | Indexed repository and principal index |
| Want to use sessions as a distributed lock | Choose an appropriate coordination/transaction mechanism; a session repository is not a lock |
| Want balances/inventory to stay consistent | Database transactions, constraints, ledger, or atomic updates |
| Want to fix lost sessions caused by misconfiguration | Fix namespace, topology, persistence, or failover |
| Want higher speed without benchmarking first | Measure latency, payload, serialization, network, and backend first |

Building a custom repository increases the surface area of code to maintain. A minor bug in expiration, serialization, or concurrent updates can log users out, resurrect sessions, or expose sensitive data.

## 7. Deciding Using a Cost and Risk Matrix

You can evaluate options according to this table:

| Criterion | Use built-in repository | Customizer/decorator | Custom repository |
|---|---|---|---|
| Implementation time | Low | Low-medium | High |
| Storage semantics ownership | Mostly provided by implementation | Largely preserved | Team owns it |
| Upgrade compatibility | Follows Spring Session releases | Must verify extension points | Must maintain contract manually |
| TTL/expiration | Built-in per backend | Preserves semantics, narrow customization | Must design and test manually |
| Serialization | Built-in configuration | Serializer can be swapped | Must manage format/versioning manually |
| Concurrency | Per implementation/backend | Does not resolve major conflicts alone | Must define explicitly |
| Multi-instance | Supported if using shared store | Preserves shared store mechanism | Must guarantee manually |
| Observability/operations | Baseline docs and metrics available | Add custom metrics | Build dashboards/runbooks manually |
| Long-term risk | Lower when used properly | Medium | Significantly higher |

Do not choose a custom repository just because of a requirement in one row. Look at the whole picture: is that requirement mandatory, do extension points cover it, and can the team operate a new implementation for years?

## 8. Design the Repository Contract Before Writing Code

If you decide to build your own, explicitly specify these behaviors before picking technologies:

- **Create:** new session has a sufficiently random ID, creation time, and default timeout.
- **Find:** returns the session if it exists and has not expired; returns no session if missing or expired.
- **Save:** persists ID, creation time, last access time, max inactive interval, and all attributes per contract.
- **Delete:** deletes session data and all associated secondary indexes/metadata.
- **ID Rotation:** guarantees the old ID can no longer restore the session after rotation.
- **TTL:** synchronizes backend expiration with logical validity time.
- **Concurrency:** defines how multiple concurrent requests reading/modifying/saving the same session are handled.
- **Serialization:** defines format, versioning, class compatibility, and handling of corrupt data.
- **Events:** defines whether create, delete, and expiration events are needed and how they are distributed across nodes.
- **Errors:** distinguishes a missing session from backend unavailability or serialization failure.
- **Security:** protects session IDs, sensitive attributes, connections, and backups.
- **Migration:** defines how data is migrated and rolled back during schema/format upgrades.

The contract must state consistency guarantees clearly. For example, after `deleteById(id)` completes successfully, is a subsequent `findById(id)` on any instance allowed to return the old session? For a revoked identifier, the answer must generally be no within the committed consistency bounds.

## 9. Implementing SessionRepository for Servlet

A synchronous repository can implement `SessionRepository<MapSession>`. `MapSession` is a built-in session implementation that helps avoid rewriting basic attribute structures and metadata.

The example below is a skeleton for an adapter storing records in an application-provided storage service:

~~~java
public final class CustomSessionRepository
        implements SessionRepository<MapSession> {

    private final SessionRecordStore store;

    public CustomSessionRepository(SessionRecordStore store) {
        this.store = store;
    }

    @Override
    public MapSession createSession() {
        MapSession session = new MapSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(30));
        return session;
    }

    @Override
    public void save(MapSession session) {
        store.upsert(toRecord(session));
    }

    @Override
    public MapSession findById(String id) {
        return store.find(id)
                .map(this::restore)
                .filter(session -> !session.isExpired())
                .orElse(null);
    }

    @Override
    public void deleteById(String id) {
        store.delete(id);
    }

    private SessionRecord toRecord(MapSession session) {
        // Convert ID, timestamps, timeout, and attributes to storage format.
        throw new UnsupportedOperationException("Implement mapping");
    }

    private MapSession restore(SessionRecord record) {
        // Restore MapSession and all saved metadata/attributes.
        throw new UnsupportedOperationException("Implement mapping");
    }
}
~~~

This is a skeleton illustrating the contract, not a production-ready implementation. `SessionRecordStore`, `SessionRecord`, `toRecord`, and `restore` are application-specific types/methods that must be implemented. The mapping must preserve session ID, creation time, last access time, max inactive interval, and all attributes.

When `findById` detects an expired session, the implementation must ensure data is handled according to the expiration policy. It may delete immediately or let a cleanup job purge it physically later, but it must never return an expired session as valid. If `store.find` fails because the backend is unavailable, it must throw an appropriate exception instead of returning null; null means the session was not found, not that the data store is failing.

Registering the repository with Spring Session Servlet:

~~~java
@Configuration
@EnableSpringHttpSession
public class CustomHttpSessionConfiguration {

    @Bean
    SessionRepository<MapSession> sessionRepository(SessionRecordStore store) {
        return new CustomSessionRepository(store);
    }
}
~~~

`EnableSpringHttpSession` configures `HttpSession` integration backed by the provided `SessionRepository`. In a Spring Boot application, check auto-configuration to avoid creating two repositories or two session management mechanisms simultaneously. Only one repository should be wired to the application filter.

## 10. ReactiveSessionRepository for WebFlux

If the application runs on WebFlux, the repository must implement `ReactiveSessionRepository<S>` and keep all I/O inside the reactive pipeline:

~~~java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();
    Mono<Void> save(S session);
    Mono<S> findById(String id);
    Mono<Void> deleteById(String id);
}
~~~

These methods represent the core reactive contract. The implementation must use a non-blocking backend client or a mechanism genuinely suited to the workload and scheduler. Do not call `block()` in a repository or controller to wait for a synchronous database.

WebFlux can enable reactive repository integration via `EnableSpringWebSession` and provide a `ReactiveSessionRepository` bean. Do not use `EnableSpringHttpSession` in a pure WebFlux application and do not put a synchronous Servlet repository on the reactive request path.

If the backend only exposes a blocking API, evaluate an adapter running on a dedicated blocking-I/O scheduler with bounded concurrency and pooling. This can be a transitional step, but it does not deliver the true non-blocking characteristics of reactive Redis or a natively reactive backend.

## 11. Do You Need to Support Finding Sessions by Principal?

A basic `SessionRepository` only looks up by session ID. If the application needs to list or revoke all sessions for a user, indexing capability is needed:

- Servlet: `FindByIndexNameSessionRepository<S>`.
- WebFlux: `ReactiveFindByIndexNameSessionRepository<S>`.

These interfaces support lookup by index name/value, including the principal name index. If implementing this yourself, you must define how the index is populated from the authenticated identity, how it is updated when the principal changes, how it is deleted when the session is deleted/expired, and how the index is recovered if the backend encounters an error.

Do not extract the principal name from a request body or a client-modifiable session attribute. The index value must come from an authenticated `Authentication` or a trusted identity source.

If you do not need lookup by principal, do not implement indexing "just in case". Indexes add write operations, storage overhead, and cleanup work. Only support capabilities the application actually uses.

## 12. TTL and Expiration Must Be Consistent

Spring Session's timeout is represented by the maximum inactive interval and the last accessed time. Backends typically have a physical TTL, an expiration timestamp, or a cleanup job. Both mechanisms must be compatible:

1. When saving a session, compute expiration from last access time and max inactive interval.
2. Write the payload along with TTL/expiry metadata in a consistent operation.
3. When reading, verify whether the session has expired before returning it.
4. When renewing, update metadata and TTL so there is no window where the session is logically valid yet deleted by the backend, or logically expired yet still returned as valid by the backend.
5. When deleting, clean up both data and related indexes.

Do not rely solely on backend TTL. Some stores delete keys asynchronously or emit expiration events late. The repository must check logical expiration when finding a session. Conversely, do not just check timestamps and leave keys around forever; physical cleanup is needed to prevent storage leaks.

## 13. Concurrency and Lost Updates

One request may read a session at T1, another reads the same session at T2, and both modify attributes and save at T3/T4. If the repository writes the entire snapshot, the later save can overwrite changes from the earlier request.

A custom repository must choose a strategy:

- optimistic locking using a version;
- compare-and-set or conditional update;
- per-attribute merging with clear semantics;
- per-session-ID locking with timeout/lease and recovery;
- accepting last-write-wins for non-critical attributes and documenting the limitation.

Do not assume using Redis or a database automatically solves lost updates. A final upsert command can still overwrite an older snapshot if there is no version/condition. Also, do not use sessions to hold balances or inventory requiring atomicity; business data needs dedicated transactions and constraints.

## 14. Serialization and Compatibility During Deployments

Session attributes may contain application objects. If a custom repository serializes Java objects directly, a rolling deployment can produce data that older-version nodes cannot read. A change in class name, field type, or `serialVersionUID` can cause session restoration to fail.

Design a versioned storage format:

- use stable data types or an explicit serialization schema;
- avoid storing complex objects when only a reference ID is needed;
- support reading both the current format and the previous format during rolling deployments;
- define how to migrate or discard old sessions when incompatible;
- test deserializing fixtures generated from previous application versions;
- do not deserialize arbitrary data from untrusted sources.

If you only need to swap the serializer in a Redis repository, prefer configuring the serializer rather than rewriting the repository. A custom repository should only own serialization when extension points cannot meet the requirement.

## 15. Lifecycle Events and Dependent Components

The application may depend on `SessionCreatedEvent`, `SessionDeletedEvent`, or `SessionExpiredEvent` to update metrics, clean up auxiliary data, or close WebSockets. A basic `SessionRepository` does not automatically guarantee that every custom backend will distribute events the same way Redis/JDBC implementations do.

If the application needs events, determine:

- which events are emitted on creation, explicit deletion, or expiration;
- whether events are emitted once or may be duplicated;
- whether events are dispatched in-process or over a message bus to all instances;
- whether events can arrive late or be lost during backend/network disruptions;
- whether listeners are idempotent and retryable;
- how to reconcile events against current repository state.

Events should not be the sole source of truth determining whether a session is valid. Requests should check the repository and current expiration. Events primarily support cleanup and notifying other components.

## 16. Distinguishing Not-Found from Storage Errors

This is a critical boundary:

| Outcome | Meaning | Behavior |
|---|---|---|
| No record found | Session ID does not exist | Return no session per contract |
| Session expired | Session is no longer valid | Do not return session; clean up per policy |
| Backend timeout/unavailable | Cannot determine session state | Throw infrastructure error; do not pretend session is missing |
| Serialization failure | Data exists but cannot be restored | Log error, apply fail-closed policy, and handle corrupt data |
| Version/schema mismatch | Node does not understand stored format | Apply compatibility/migration policy |

If the backend is unavailable and the repository returns null, the application might create a new session or treat the user as anonymous while the store is actually failing. That hides errors and can lead to inconsistent security behavior. Classify exceptions clearly and let the filter/error handling respond appropriately.

## 17. Security of a Custom Repository

A custom repository becomes part of the security trust boundary:

- generate sufficiently random, unpredictable IDs;
- protect data in transit and at rest;
- restrict read/write/delete permissions under least privilege;
- encrypt sensitive attributes if required;
- never log session IDs, cookies, or `SecurityContext`;
- validate expiration before returning a session;
- ensure old IDs cannot be reused after delete/rotation;
- protect backups and administrative tools;
- avoid deserializing arbitrary payloads;
- test tenant isolation if data is partitioned.

If a user can guess another tenant's ID or access an incorrect namespace, the repository can become an authorization bypass path. Do not rely on controller authorization to compensate for broken storage partitioning.

## 18. Contract Testing Before Deployment

Create shared contract tests for any repository implementation. Minimum test suite:

| Category | Test | Expected Result |
|---|---|---|
| Create | Create new session | Unique ID, valid initial metadata |
| Save/find | Save then read back by ID | Attributes and metadata preserved |
| Update | Modify attribute and last access time | Subsequent read receives updated values |
| Delete | Delete session | Subsequent findById returns no session |
| Expiration | Read session after timeout | Expired session is not returned |
| TTL | Renew session | Backend TTL/expiry matches policy |
| ID rotation | Change ID | Old ID does not restore new session |
| Attributes | Store multiple supported types | Serializes/deserializes accurately |
| Corrupt data | Read malformed payload | Error classified, no fabricated data returned |
| Concurrent writes | Two requests update same session | Conflict/merge follows chosen semantics |
| Index | Lookup by principal if supported | Index accurate and cleaned on delete |
| Events | Create/delete/expire | Events match semantics and listeners are idempotent |
| Multi-instance | Write on A, read on B | Identical data and revocation state |
| Backend outage | Disconnect data store | Throws infrastructure error, does not fake missing |
| Rolling version | Old/new nodes read same session | Format compatible or migration controlled |

Mock storage is only suitable for unit testing mapping logic. To prove TTL, consistency, transactions, failover, and multi-instance behavior, run integration tests against a real backend or a production-equivalent test environment.

## 19. Measure Maintenance Costs Before Committing

A custom repository needs a long-term owner. Estimate the ongoing work:

- upgrading with every major/minor Spring Session and Spring Framework release;
- checking contract/API changes and compatibility;
- operating the backend, connection pools, TTL, and cleanup;
- schema/serialization migrations;
- handling failover, backup/restore, and disaster recovery;
- monitoring metrics, logs, alerts, and event delivery;
- load testing, race condition testing, and rolling deployment testing;
- supporting incidents where users are logged out or sessions fail to restore.

Without a team owning these responsibilities, a custom repository can become infrastructure nobody understands. Multi-year maintenance costs typically outweigh the time spent writing the initial few CRUD methods.

## 20. Decision Flow

~~~mermaid
flowchart TD
    A[New session requirement] --> B{Do Redis/JDBC or built-in stores meet it?}
    B -->|Yes| C[Use built-in repository]
    B -->|Unclear| D[Benchmark and inspect configuration]
    D --> B
    B -->|No| E{Are customizer, serializer, index resolver, or decorator enough?}
    E -->|Yes| F[Use narrow extension point]
    E -->|No| G{Mandatory requirement and operational owner?}
    G -->|No| H[Adjust requirement or architecture]
    G -->|Yes| I[Design custom repository and contract tests]
    I --> J[Test load, failures, concurrency, and multi-instance]
    J --> K[Canary deploy and runbook]
~~~

Recommended sequence:

1. Document the unmet requirement and how to measure it.
2. Check configuration options for built-in repositories.
3. Try a customizer, serializer, index resolver, or decorator.
4. Evaluate backend, consistency, TTL, security, and costs.
5. Identify an owner and an upgrade/maintenance plan.
6. Write contract tests before finalizing the implementation.
7. Test failures, concurrency, multi-instance, and rolling deployments.
8. Perform a canary rollout, monitor metrics, and keep a rollback plan.
9. Document semantics and limitations for consuming teams.

## 21. Pre-Build Checklist

- [ ] There is a specific requirement that Redis/JDBC or built-in repositories cannot satisfy.
- [ ] Lighter-weight configurations and extension points have been tried.
- [ ] Servlet vs. WebFlux is identified and the right repository contract is chosen.
- [ ] Create, find, save, delete, expiry, and ID rotation semantics are defined.
- [ ] Concurrent update / lost update handling strategy is decided.
- [ ] Serialization format and version compatibility are defined.
- [ ] Whether principal index and session events are needed is decided.
- [ ] Missing session is distinguished from backend unavailable.
- [ ] Security model, TTL, backups, and multi-tenant isolation are in place.
- [ ] Contract tests run against a real backend.
- [ ] Benchmarks, failure tests, and multi-instance tests exist.
- [ ] Owner, dashboards, alerts, runbook, and upgrade plan are in place.

Building a custom repository is a decision to own a piece of session infrastructure, not merely swapping a data access class. Use Redis/JDBC implementations when they meet your requirements; use a customizer, serializer, index resolver, or decorator when only narrow changes are needed. Only implement a custom repository when there is a mandatory requirement, a clearly defined contract, and a team capable of thoroughly testing and operating expiration, concurrency, security, events, and long-term compatibility.
