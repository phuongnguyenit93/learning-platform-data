# Choosing a store based on requirements and test evidence rather than merely changing dependencies

Spring Session separates the `HttpSession` API from where session data is stored. Servlet applications continue using `getAttribute`, `setAttribute`, `invalidate`, and familiar APIs; `SessionRepositoryFilter` delegates those operations to a concrete `SessionRepository`. The repository can persist sessions in Redis, JDBC, or an extended implementation compatible with your project's version and infrastructure.

Therefore, choosing a session store is an architectural and operational decision. Adding a Redis or JDBC dependency only puts the library on the classpath; it does not prove that the store fits your real workload, does not automatically migrate existing session data, and does not guarantee multiple instances share the same configuration. Make the choice based on measurable requirements, then validate it with repeatable tests.

## 1. Start from application requirements

Before comparing products or adding dependencies, describe how the application uses sessions:

- How many concurrent active sessions exist, and what is the new session creation rate?
- How many times does each request read or write the session? Are there read-only requests, write-heavy requests, or long-running requests?
- What are the average and maximum serialized sizes of a session in bytes?
- Do sessions hold transient, re-creatable data or state that users must never lose?
- Do you only look up sessions by session ID, or do you also need principal lookups to manage multiple devices?
- What are the required idle timeout, absolute lifetime, and data cleanup windows?
- When the data store is disrupted, must the application fail closed, reject requests temporarily, or follow a specific recovery behavior?
- Do instances need to share sessions across regions, clusters, or deployment versions?

These answers establish your selection criteria. For example, an internal app with few sessions and a well-operated relational database may fit JDBC nicely. An application with high session read/write rates, low-latency requirements, and reliable Redis infrastructure may favor Redis. There is no single right choice for every system.

## 2. Criteria to evaluate

Evaluate session stores across at least the following areas:

| Criterion | Questions to answer | Evidence to collect |
|---|---|---|
| Latency | How much extra time can requests tolerate for session reads/writes? | p50, p95, p99 of requests and repository operations |
| Throughput | Can the store sustain peak concurrent requests and session creation rates? | Requests/second, session operations/second, queue depth |
| Capacity | How many sessions exist and what is the average/maximum size per session? | Session count, bytes/session, memory or table storage |
| Durability | Is session loss acceptable if a node or store fails? | Persistence/backup config, transactions, recovery, and RPO/RTO |
| Availability | How does the application behave when a node or the entire store fails? | Failover tests, recovery time, error rate during outages |
| Query patterns | Is lookup by session ID sufficient, or is principal lookup needed? | Query API tests and index overhead |
| Expiration and cleanup | Are expired sessions rejected on time, and how is stale data purged? | TTL, cleanup lag, backlog of expired records |
| Concurrency | Do two requests concurrently updating a session lose data? | Race tests, lost update tests, and business rules |
| Data compatibility | Can running instances read sessions written by other versions? | Serialization fixture tests and rolling deployment tests |
| Operations | Can the team monitor, back up, upgrade, and troubleshoot it? | Runbooks, dashboards, alerts, actual operational overhead |
| Security | Can permissions be restricted, transport encrypted, and stored data protected? | ACL/roles, TLS, secret rotation, backup access reviews |
| Cost | What is the total cost under normal and peak load? | Infrastructure, licenses if any, backups, operations, and staffing |

Never choose solely based on maximum throughput in a single benchmark. Because the session store sits on the request hot path, tail latency, stability under peak load, and failure behavior matter just as much as average throughput.

## 3. Comparing Redis and JDBC by workload

Redis and JDBC have different operational profiles. The table below serves as a guide for forming hypotheses; final decisions must come from actual configuration and load tests.

| Aspect | Spring Session Redis | Spring Session JDBC |
|---|---|---|
| Storage model | Keys/values and Redis data structures | Relational tables for session metadata and attributes |
| Access | Typically low latency when Redis is close to the app | Depends on database, connection pool, indexes, and SQL load |
| Expiration | Can use Redis TTL and expiration mechanisms | Repository tracks expiration and runs cleanup for expired rows |
| Transactions | Depends on repository/Redis operations and semantics; not a business transaction by default | Can participate in JDBC transactions and matching transaction manager |
| Principal lookup | Indexed repository supports principal indexing | Indexed JDBC repository supports principal queries per config/schema |
| Operations | Must manage memory, eviction, persistence, replication/failover, and keyspace | Must manage schema, indexes, connection pools, cleanup, and database backups |
| Infrastructure sharing | Needs a Redis deployment with proper availability and isolation | Can leverage existing relational databases, though added DB load must be assessed |
| Notable risks | Eviction/data loss, memory pressure, failover, and TTL configuration | Table growth, slow queries, lock/connection exhaustion, and cleanup lag |

Redis usually fits when low latency and high session throughput are required and the organization has Redis operational capability. JDBC can fit when leveraging an existing relational database, managing schema via migrations, and accepting database latency profiles. If session traffic is heavy, sharing the business database can cause connection and resource contention; benchmark before deciding.

## 4. Determining whether an extended repository is needed

Beyond basic repositories, Spring Session can provide extended implementations with features like principal lookup, events, or integration with a specific backend. Module names and capabilities can change across Spring Session versions. Verify the exact artifacts and documentation for the version you use.

Ask from a business perspective:

- Do you need to find all sessions for a user without knowing the session ID?
- Do you need a screen listing active logged-in devices or a "log out all devices" button?
- Do you need Spring Security concurrent session control backed by a repository-driven registry?
- Do you need creation, deletion, or expiration events to clean up auxiliary metadata?
- Do you need a custom backend for which Spring Session does not ship a suitable implementation?

If principal lookup is not needed, a basic repository may suffice. If indexed features are required, choose an implementation supporting `FindByIndexNameSessionRepository` and verify principals are actually indexed. If events are required, inspect the event source, backend configuration, and delivery reliability; never rely on event listeners as the sole mechanism protecting access control.

A custom implementation must satisfy the `SessionRepository` contract and the semantics the application relies on: creating sessions, finding by ID, saving updates, deleting, timeouts, and behavior when data is absent. If the application uses extended interfaces such as `FindByIndexNameSessionRepository`, the implementation must uphold those contracts properly too. Never build an adapter that only matches method names while ignoring expiration, concurrency, or persistence semantics.

## 5. A dependency is not proof the repository was selected

For example, a project adds the Redis module:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

This places Redis classes on the classpath. The application still needs connection, repository, and filter configuration per the Spring Boot/Spring Session mechanism of your version. If multiple repository modules coexist, verify which implementation is instantiated and wired to `SessionRepositoryFilter`.

With Spring Boot, you can select the store type via properties if supported by your version:

```yaml
spring:
  session:
    store-type: redis
```

Or select JDBC:

```yaml
spring:
  session:
    store-type: jdbc
```

Valid values and auto-configuration behavior depend on the Boot version. Inspect configuration metadata and live beans, not just YAML files. Changing `store-type` does not migrate existing sessions from Redis to JDBC or vice versa.

## 6. Using evidence from the application context

After startup, verify which repository the application actually uses. You can assert the bean in a test:

```java
@SpringBootTest
class SessionRepositorySelectionTest {

    @Autowired
    SessionRepository<?> sessionRepository;

    @Test
    void repositoryIsConfigured() {
        assertThat(sessionRepository).isNotNull();
    }
}
```

This basic test only verifies a bean exists. To prove the right store was chosen, assert the concrete implementation type or required capability interfaces. For instance, if business logic needs principal lookups, verify the bean implements `FindByIndexNameSessionRepository`.

Beyond tests, inspect startup logs and Spring Boot's auto-configuration condition report to see which configuration applied. Never log session IDs or sensitive attributes. In multi-instance environments, collect repository type, active profiles, namespace/schema, and application version from each node to catch configuration drift.

## 7. Building a repository contract test suite

Before benchmarking performance, verify the implementation satisfies required behavior. A minimal contract test suite should cover:

1. **Create:** create a new session and check its ID and initial metadata.
2. **Save:** set attributes, save the session, read it back, and verify values.
3. **Find:** retrieve the right session by ID; nonexistent IDs must report no session per the contract.
4. **Delete:** delete the session, then confirm it cannot be restored.
5. **Timeout:** let the session expire and confirm the repository never returns expired sessions.
6. **Update:** modify attributes and timeout metadata, then verify updates persist.
7. **Principal index:** if used, confirm lookups return only that principal's sessions and never another principal's.
8. **Events:** if business logic depends on events, verify publishing config and confirm listeners handle duplicates or late arrivals.
9. **Serialization:** save from one instance and read from another sharing the same serializer/classpath.
10. **Concurrency:** two requests updating the same session concurrently must yield outcomes aligned with defined business rules.

Contract tests should run against a real backend in the test environment, such as a test Redis instance or a DBMS matching production. Mock repositories help unit-test services, but do not verify backend TTL, transactions, serialization, or failover.

## 8. Designing comparable benchmarks

Benchmarks are meaningful only when competing options face identical workloads and infrastructure conditions. Before running, hold constant:

- Identical application, JVM, Spring Boot, and Spring Session versions.
- Identical session attribute shapes, serializers, and payload sizes.
- Identical application instance counts, CPU/memory limits, and network paths.
- Identical concurrent session counts, create/read/update/delete ratios, and timeouts.
- Identical warm-up periods, measurement windows, ramp-up profiles, and peak loads.
- Identical backup, persistence, replication, and availability settings required in production.

A sample workload might simulate:

| Operation type | Assumed share | Purpose |
|---|---:|---|
| Read session | 70% | Simulates requests mainly checking user state |
| Update a small attribute | 20% | Simulates updating locale, workflow, or reference codes |
| Create new session | 7% | Simulates login or session initialization |
| Delete/invalidate session | 3% | Simulates logout or revocation |

These percentages are merely a starting example. Replace them with ratios observed in your live system or grounded projections. If the application writes sessions heavily or holds large sessions, the benchmark must faithfully reflect that profile.

Do not measure only a trivial endpoint. Run tests through `SessionRepositoryFilter` and the HTTP stack to include serialization, cookie/header resolvers, filters, connection pools, and the repository. Also measure the repository directly in a separate test to isolate backend cost from application overhead.

## 9. Measuring key metrics

Capture at minimum:

| Group | Metrics |
|---|---|
| Request performance | Throughput, p50/p95/p99 latency, timeouts, and error rates |
| Repository | find/save/delete durations, backend commands per request |
| Redis | Memory usage, hit/miss if applicable, evictions, connected clients, command latency, replication lag |
| JDBC | Active/idle connections, wait times, pool exhaustion, query latency, lock waits, deadlocks |
| Data | Session count, bytes/session, total size, unpurged expired sessions |
| Application | CPU, heap, GC, serialization time, thread saturation |
| Recovery | Failover time, recovery time, failed requests, and lost sessions |

Tail latency at p99 is especially revealing because a small fraction of slow requests can make the system feel unstable even when average latency looks good. Monitor both steady load and load spikes, node restarts, backups, and failovers.

## 10. Failure and recovery testing

A suitable store must behave predictably when failures occur. Run controlled tests for:

- Temporary unavailability of Redis/database.
- Connection pool exhaustion or timeouts.
- An application node stopping mid-request.
- Backend failover or primary promotion.
- Connection loss after business transaction commit but before session save completes.
- Session TTL expiring while another request is in flight.
- Serializer failures or an instance running a different classpath version.
- Cleanup/event listeners stopping and restarting.

For each scenario, define which requests retry, which must fail, whether sessions may be lost, and when users must log in again. Never silently turn backend errors into `session == null`; an unreachable store does not mean the session does not exist.

When sessions hold only auxiliary state, forcing re-login after an outage may be acceptable. For systems requiring higher state retention, configure durability/backup/replication appropriately and verify via real recovery drills rather than relying solely on product docs.

## 11. Multi-instance and rolling deployment testing

Run at least two instances pointing to the same backend. Create a session via instance A, capture the cookie or session ID header, and send a request carrying that identifier to instance B. B must restore the identical attributes. Next, update the session on A and confirm B reads the change after saving under your chosen policy.

Also test:

- Logging out on A, then sending the old ID to B.
- TTL expiration while requests alternate between A and B.
- Rolling deployments with new and old versions running concurrently.
- Two requests concurrently updating a session attribute.
- Changing serializers or attribute classes and confirming compatibility.

Nodes must align on repository, endpoints, namespace/schema, cookie/header names, serializers, and timeout policies. Load-balancer sticky sessions do not replace a shared backend. If each node uses a local store or mismatched configuration, cross-node testing will expose that sessions are not shared.

## 12. Evaluating operational cost and total cost of ownership

Session store cost goes beyond server hardware. Account for:

- Redis memory or database storage based on session count and serialized size.
- CPU and network overhead for serialization, Redis commands, or SQL queries.
- Replicas, backups, snapshots, and recovery environments.
- Connection pools and database resources when using JDBC.
- Monitoring, alerting, cleanup, and incident response time.
- Engineering effort for schema, serializer, and compatibility upgrades during new releases.
- On-call readiness, runbooks, and access control requirements.

Redis can require more memory than anticipated if session attributes hold large objects or secondary/index keys; JDBC can experience table bloat and index/cleanup pressure. Measure actual serialized sizes rather than estimating from heap object sizes.

If session traffic impacts the business database, factor in the cost of isolating a separate database or connection pool. If Redis is shared with non-critical caches, evaluate eviction policies and the risk of cache workloads evicting session keys. Never allow critical sessions to be evicted just because another cache shares the same memory cap.

## 13. Migration when switching repositories

Changing dependencies or `spring.session.store-type` does not move active sessions from the old backend to the new one. Client cookies may still hold old session IDs, yet the new repository will find no matching records. Typically, users must log in again or the application issues a fresh session where permitted.

Before switching, choose one of the approaches:

1. **Expire old sessions:** announce in advance, cut traffic over during a deployment window, and require re-authentication. This is the simplest path when sessions are re-creatable.
2. **Data migration:** read legacy sessions, convert attributes and serializers, write to the new repository, verify counts and payloads, and then switch traffic. Handle remaining TTL, per-record failures, incompatible data, and retries.
3. **Time-boxed transition:** a migration layer reads from the old backend and writes to the new one under explicit rules. This is complex, must avoid split-brain dual writes, and requires a firm sunset date.

Never run half the cluster on Redis and the other half on JDBC with the same cookies unless an explicit compatibility layer is designed. Rolling deployments need a unified session source of truth throughout the transition. You may use a new namespace to isolate experiments, provided clients are routed and identifiers transitioned under controlled rules.

## 14. Evidence-based decision workflow

A practical selection workflow:

1. **Document requirements:** session count, sizes, read/write ratios, timeouts, query patterns, RPO/RTO, and p95/p99 targets.
2. **Shortlist candidates:** Redis, JDBC, or an extended implementation satisfying functional needs.
3. **Verify capabilities:** check repository interfaces, principal indexes, events, TTL, and supported serializers.
4. **Build test setup:** identical application version, security config, data shapes, and production-like infrastructure.
5. **Run contract tests:** create, find, save, delete, expiry, principal lookup, and multi-instance sharing.
6. **Run benchmarks:** representative workload, ramp-up, peak load, and p50/p95/p99 measurements.
7. **Run fault tests:** backend outage, failover, connection exhaustion, restarts, and serialization mismatches.
8. **Compare costs:** resources, backups, monitoring, operations, and upgrade effort.
9. **Record the decision:** document criteria, test evidence, known limitations, and triggers for re-evaluation.
10. **Roll out safely:** canary release, monitoring, rollback plan, and legacy session policy.

## 15. Decision matrix template

Use the following table in an architecture decision record (ADR). Weights and scores must be set by the project team from requirements rather than treating sample values as universal conclusions.

| Criterion | Weight | Redis | JDBC | Evidence to attach |
|---|---:|---:|---:|---|
| p99 latency |  |  |  | Same-workload benchmark |
| Peak throughput |  |  |  | Load test |
| Durability/RPO |  |  |  | Backup/restore and failover tests |
| Principal lookup |  |  |  | Principal contract test |
| TTL/cleanup |  |  |  | Expiration and cleanup tests |
| Existing operations |  |  |  | Runbooks, team capability |
| Total cost |  |  |  | Resource and staffing estimates |
| Migration/compatibility |  |  |  | Rolling deployment test |

Tie every score to evidence. When data is missing, mark it unknown instead of guessing a score. An option scoring high on performance that fails mandatory RPO, resilience, or security requirements must be disqualified regardless of its apparent total score.

## 16. Common mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Picking Redis just because it sounds fast | Increases cost and operational complexity without fixing real bottlenecks | Benchmark identical workloads including failover/durability |
| Picking JDBC just because a database already exists | Session traffic can exhaust connection pools or overload queries | Isolate pools, measure load, and assess impact on business DB |
| Only adding the dependency and deploying | Repository or filter may not be configured as intended | Verify beans, auto-configuration, and HTTP behavior |
| Benchmarking only the repository directly | Ignores filter, serializer, cookie/header, and app overhead | Run end-to-end HTTP benchmarks too |
| Measuring only average latency | Hides slow requests at p99 | Track percentiles and peak loads |
| Using mocks to conclude the backend works | Misses TTL, transactions, serialization, and failover | Use real backends in integration tests |
| Switching store type without a migration plan | Old session IDs are missing in the new store | Intentionally expire or migrate sessions |
| Treating backend errors as expired sessions | Can spawn empty sessions and mask auth outages | Distinguish repository unavailable from session missing |
| Ignoring rolling deployments | Old and new instances may fail to read the same sessions | Test serializers, schemas, and config across versions |

## 17. Pre-finalization repository checklist

- [ ] Session requirements are quantified by session count, size, read/write ratio, and latency targets.
- [ ] Principal lookup, concurrent session control, and session event requirements are determined.
- [ ] Actual repository and capabilities are verified in the application context.
- [ ] Contract tests pass against a real backend.
- [ ] Benchmarks pass through the HTTP filter using production-like workloads.
- [ ] Metrics exist for p50/p95/p99, throughput, errors, memory, or connection pools.
- [ ] TTL, cleanup, logout, and concurrent requests have been tested.
- [ ] Backend outages, restarts, and failovers have been tested per requirements.
- [ ] Two instances reading/writing the same session have been verified.
- [ ] Rolling deployments and serializer/schema compatibility have been verified.
- [ ] A migration or legacy-session expiration plan exists when switching backends.
- [ ] Dashboards, alerts, backup/restore procedures, and operational runbooks are in place.
- [ ] The decision is documented along with test evidence and remaining limitations.

Choosing a repository for Spring Session is not a matter of swapping one dependency. It is a decision covering session storage semantics, request-path performance, resilience, required query patterns, and operational capability. When requirements are quantified, implementations are verified, and choices are validated through contract tests, benchmarks, and fault tests, engineering teams gain concrete evidence to select the right store—and clear criteria for when to revisit that decision.
