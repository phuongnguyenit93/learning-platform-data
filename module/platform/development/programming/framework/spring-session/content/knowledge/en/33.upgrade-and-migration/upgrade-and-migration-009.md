# Rolling Upgrades, Rollbacks, and Pre-Deployment Session Compatibility Testing

When deploying a new version of a Spring application using Spring Session, multiple old and new instances may serve requests concurrently for a period of time. During a rolling upgrade, an old instance may write a session in the old format and a new instance reads it; then the new instance writes a new attribute and the next request is routed back to an old instance. If the two versions do not understand the same cookies, session attributes, serializers, or authentication state, users may be logged out, lose temporary data, or hit deserialization errors mid-rollout.

Therefore, session compatibility must be treated as part of release planning. A new build running smoothly on a standalone node does not prove compatibility with data written by the previous version. Rolling upgrades require testing both reads and writes across coexisting versions. Rollback must also be designed upfront: if the new version has already written a format the old version cannot read, reverting to the old binary can break requests carrying newer sessions.

In `SPRING_SESSION`, Spring Session enables session sharing across instances via Redis or JDBC, yet does not automatically guarantee all application versions are compatible with one another. The application remains responsible for maintaining the session data contract, cookies, TTLs, and authentication state. This lesson covers the expand-contract strategy, mixed-version testing, phased rollouts, safe rollbacks, and when legacy formats can be retired.

## 1. Why Do Rolling Upgrades Affect Sessions?

Suppose a cluster has four version N instances and is rolling out version N+1. The load balancer routes requests to any healthy instance. All instances share the same Redis namespace or JDBC session tables.

~~~mermaid
flowchart TD
    B[Browser sends session cookie] --> LB[Load balancer]
    LB --> O1[Instance N]
    LB --> O2[Instance N]
    LB --> N1[Instance N+1]
    LB --> N2[Instance N+1]
    O1 --> R[(Shared Spring Session store)]
    O2 --> R
    N1 --> R
    N2 --> R
~~~

During this window, any of the following can occur:

- Instance N writes session attributes using the old schema; N+1 must read them.
- Instance N+1 writes a new attribute; N must read it if the next request may land on N.
- N and N+1 share the same session ID but use different serializers.
- N stores `SecurityContext` with an old principal class; N+1 renamed its package or structure.
- One node changes the cookie name or cookie path; the browser sends the cookie to another node that cannot locate the session.
- One node uses a different Redis namespace or JDBC schema; sessions appear to vanish when requests hit different nodes.

This is why "binary compatibility" must be distinguished from "session data compatibility". Two instances can run side-by-side without startup errors yet still fail to read sessions written by each other.

## 2. What Does the Session Compatibility Contract Include?

Before upgrading, identify the following components as the shared contract across versions:

| Component | What to Keep Compatible |
|---|---|
| Session ID | How IDs are read from cookies and looked up by the repository |
| Cookie | Name, Domain, Path, Secure, HttpOnly, SameSite, and encoding |
| Repository scope | Redis namespace/key prefix or JDBC schema/tables |
| Serializer | Java serialization, JSON, or custom serializer; type metadata and charset |
| Attribute names | Attribute names, data types, and semantics |
| Attribute schema | Required/optional fields, enums, date/time, null semantics, and versioning |
| Authentication | Principal, authorities, `SecurityContext`, and restoration logic |
| Lifecycle | TTL, max inactive interval, expiration, invalidation, and session ID rotation |
| Repository behavior | Save mode, flush mode, indexes, and transaction assumptions |

A controller-only change might not touch sessions at all. Yet renaming an attribute, changing a data type, changing a principal class, or changing a cookie name can break compatibility even when external APIs stay unchanged.

Do not treat internal Spring Session Redis key structures or internal repository schemas as arbitrary contracts to edit directly. Use the APIs/configurations supported by your project version and the corresponding migration scripts.

## 3. Backward Compatibility and Forward Compatibility

These two concepts describe the two directions of reading data:

- **Backward-compatible reader:** the new version can read data written by the old version.
- **Forward-compatible reader:** the old version can read data written by the new version.

During a rolling deployment, both directions may be required because old and new nodes run concurrently. If N+1 can only read the new format, it cannot serve existing sessions created by N. If N+1 writes the new format as soon as a single node deploys, remaining N nodes may fail to read those sessions.

| Writer | Reader | Required Test During Rolling Window |
|---|---|---|
| N | N | Current baseline |
| N | N+1 | Mandatory: new version must read old sessions |
| N+1 | N | Mandatory if old nodes can still receive requests |
| N+1 | N+1 | Post-upgrade behavior |

If you cannot guarantee N+1 writes are readable by N readers, do not enable writing the new format while N nodes remain. Keep the old format until all old nodes have left the cluster and rollback to N is no longer within the supported window.

## 4. Expand-Contract Strategy for Session Attributes

Expand-contract is a multi-phase data evolution approach giving coexisting versions a compatibility window.

For example, version N stores:

~~~json
{
  "schemaVersion": 1,
  "displayName": "An"
}
~~~

Version N+1 wants to add `preferredLanguage`. A safe change may add an optional field and apply a default when the field is absent:

~~~json
{
  "schemaVersion": 1,
  "displayName": "An",
  "preferredLanguage": "vi"
}
~~~

However, if N deserializes into a strict class that rejects unknown fields, or the new schema changes `displayName` from `String` to an object, N may fail. Verify actual serializer and reader behavior, not just the JSON shape.

General workflow:

1. **Expand:** prepare readers capable of handling both old data and expanded data; do not remove old fields.
2. **Deploy compatibility release:** deploy the new code while continuing to write the old format or the overlapping format understood by both N and N+1.
3. **Drain old nodes:** wait for all N instances to leave traffic and old background workers to stop.
4. **Enable new writes:** only after old readers are no longer in use, turn on writing the new schema if needed.
5. **Migrate gradually:** read old data and convert on request, or run bounded batch migrations.
6. **Contract:** remove old fields/readers only after old sessions expire, the rollback window ends, and no old consumers remain.

Not every change requires dual-writes. When merely adding an optional attribute that the old version safely ignores, a simpler path works. When changes are incompatible, you need a bridge release, feature flags, or a plan to retire old sessions.

## 5. Recommended Three-Phase Rollout

~~~mermaid
flowchart LR
    A[Phase 1: Compatibility release] --> B[Phase 2: Rolling deploy]
    B --> C[Phase 3: Enable new format]
    C --> D[Phase 4: Contract after expiry window]
~~~

**Phase 1 — Compatibility release**

- New code can read the current session format.
- New code still writes a format understood by the old version.
- Keep cookie name, namespace/schema, and TTL unchanged.
- Add metrics to detect deserialization errors and session misses.
- Run mixed-version tests before deploying.

**Phase 2 — Rolling deploy**

- Deploy by instance batch or canary.
- While N and N+1 coexist, both read/write the overlapping contract.
- Monitor login failures, session read/save errors, cookie issuance, and latency.
- Do not enable features that introduce incompatible session schema changes.

**Phase 3 — Enable new format**

- Enable only after all old nodes and workers are drained.
- Keep backward-compatible readers active during the rollback window.
- If rollback to N is needed, prove that binary can read the new format or have a path back to the compatibility release.

**Phase 4 — Contract**

- Wait for old sessions to hit TTL or actively terminate them per policy.
- Wait until the supported rollback window closes.
- Remove old-format reading code, legacy fields, and migration logic.
- Only last, drop old columns/indexes or old namespaces if separately planned.

## 6. Do Not Enable Writing the New Format Too Early

Suppose N only reads `cartState` as a `String`, while N+1 switches to a `CartStateV2` object. If N+1 writes the new object as soon as the first canary boots, the next request may hit N and fail deserialization on N.

A safe approach separates read capability from write capability using feature flags:

~~~yaml
app:
  session:
    read-v2-enabled: true
    write-v2-enabled: false
~~~

During compatibility, N+1 reads both v1 and v2 while still writing v1. Once all N nodes are drained and the rollback policy permits, enable `write-v2-enabled`.

Feature flags must be centrally managed and consistent across instances. If one node writes v2 while another writes v1, clear semantics are needed to prevent back-and-forth overwrites. Never rely on ad-hoc per-node local flags.

## 7. Designing Versioned Session Attributes

If the application stores custom objects in the session, define an explicit versioned schema. Example DTOs convertible from v1 to the current internal model:

~~~java
public record CartStateV1(
        int itemCount,
        String currency) implements java.io.Serializable {
}

public record CartStateV2(
        int itemCount,
        String currency,
        String couponCode) implements java.io.Serializable {
}

public CartStateV2 upgrade(CartStateV1 oldState) {
    return new CartStateV2(
            oldState.itemCount(),
            oldState.currency(),
            null);
}
~~~

Session reading code can detect the version and convert:

~~~java
Object value = session.getAttribute("app.cart.state");

CartStateV2 current;
if (value instanceof CartStateV2 v2) {
    current = v2;
} else if (value instanceof CartStateV1 v1) {
    current = upgrade(v1);
} else {
    current = new CartStateV2(0, "VND", null);
}
~~~

This illustrates cases where the serializer reconstructs the corresponding DTO types. With Java serialization, stored types must satisfy the `Serializable` contract; implementing that interface does not by itself make every class change compatible. With JSON, deserialize into an envelope/Map with `schemaVersion` and map to DTOs; avoid enabling broad polymorphic type handling without safe type restrictions.

Keep attribute names stable when possible. When renaming is unavoidable, read the new name first and fall back to the old name during transition. Write only the new name once old readers are gone; remove the old fallback after the TTL/rollback window.

## 8. The Serializer Is a Critical Compatibility Boundary

### 8.1. Java Serialization

Java native serialization couples data to class names, class layouts, and `serialVersionUID`. Class changes can cause `InvalidClassException`, `ClassNotFoundException`, or object reconstruction failures. Changing the package/class name of a principal or session DTO can prevent old or new versions from reading saved data.

Even with a fixed `serialVersionUID`, not every structural change is safe. Test with real payloads generated by the old binary and read by the new binary; also test the reverse direction if the rolling window requires it.

Never serialize implementation-dependent objects such as Hibernate proxies, servlet requests, service beans, or volatile internal classes. Prefer small, stable DTOs without unnecessary secrets.

### 8.2. JSON or Schema-Based Serializers

JSON reduces coupling to Java class layouts, yet still requires managing:

- Newly added fields having default or optional semantics.
- Whether removed fields are accepted by old/new readers.
- Whether new enum values break old readers.
- Whether data-type changes are compatible.
- Whether type metadata is secure and restricts allowed classes.
- Whether null/missing fields are interpreted identically.

Never assume JSON is automatically compatible. For example, an old reader may reject a new enum value or require a removed mandatory field.

### 8.3. Testing with Fixtures from Previous Versions

Generate session fixtures from the previous build in a test environment. Test:

1. New binary reading old fixtures.
2. New binary writing new sessions and old binary reading them if rollback to the old version is required.
3. Both versions reading/writing the same session in a mixed-version test.
4. Sessions with `SecurityContext`, principals, and authorities restoring accurately.
5. Invalid payloads handled safely without crashing the entire request path uncontrollably.

Fixtures should use synthetic data, stripping production cookies/session IDs and secrets.

## 9. Spring Security and SecurityContext Must Be Compatible

In session-based Servlet applications, Spring Security can store `SecurityContext` inside `HttpSession`. Spring Session persists that session to Redis/JDBC. Consequently, upgrading Spring Security or changing principal classes can affect logged-in sessions.

Verify these components:

- Principal class and package.
- `Authentication` implementation.
- Granted authorities and role mappings.
- Custom user details fields.
- `SecurityContext` serialization.
- Session fixation protection and session ID rotation.
- Remember-me or authorized client attributes if stored in the session.

For example, version N stores `com.example.auth.UserPrincipal`, while N+1 moves the class to `com.example.identity.AccountPrincipal`. If old payloads contain the old class name, N+1 needs class compatibility or migration mapping. Conversely, if N+1 writes the new class and rolls back to N, N may fail to locate the class.

Do not treat the mere existence of a session record as proof the user remains authenticated. Tests must restore `Authentication`, verify the principal and authorities, and call protected endpoints. When safe compatibility cannot be preserved, proactively invalidate sessions and require re-login; treat this as a product decision with user communication and support planning.

## 10. Redis: Keeping Namespace and Storage Stable During Rolling Windows

With Spring Session Redis, instances of the same application typically share a Redis namespace. During a rolling upgrade:

- Keep `redisNamespace` stable.
- Keep serializers compatible across nodes.
- Never alter key prefixes or internal Redis structures manually.
- Never flush the entire namespace during deployment.
- Do not change default TTLs without assessing impact on existing sessions.
- If changing attribute formats, apply expand-contract.

Example namespace configuration kept consistent across instances:

~~~java
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "portal:session",
        maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
}
~~~

Exact annotations and attributes depend on the Spring Session version. In environments using Spring Boot auto-configuration, avoid creating duplicate configurations that register multiple repositories/connection factories. The essential requirement during rollout is that all nodes in the same session domain use the same repository scope and understand the same data.

The example above uses the Servlet stack with `HttpSession`. WebFlux applications require a reactive session repository and corresponding Redis `WebSession` configuration, such as `@EnableRedisWebSession` with `ReactiveRedisConnectionFactory` in supported versions. Do not use `@EnableRedisHttpSession` for WebFlux or mix Servlet and reactive repositories in the same session domain without an explicit transition design.

Redis key layouts are an implementation detail that can change across versions. Do not write migrations that rename/delete keys based on internal prefixes without a supported contract. If migrating namespaces, build an explicit read/write migration with observability and a rollback plan; never treat changing namespaces as a harmless config tweak, because old sessions will not be found in the new namespace.

## 11. JDBC: Schema Migration Using Expand-Contract

Spring Session JDBC uses session and attribute tables according to the schema provided for the corresponding version/dialect. Upgrades may require schema migrations, yet columns or indexes must never be renamed or dropped while old binaries are still running.

A safe workflow:

1. Read the migration/schema guidance for your exact Spring Session version and database dialect.
2. Back up and test the migration against a copy of test data.
3. **Expand:** add nullable columns, new indexes, or auxiliary tables that old binaries can ignore.
4. Deploy new code capable of reading both the old schema and the expanded schema.
5. Backfill in small batches with checkpoints and rate limits if needed.
6. Wait for all old nodes and jobs to stop.
7. **Contract:** drop old columns/indexes/tables only after the rollback window closes and no old readers remain.

Never run destructive DDL during a rolling deploy while old nodes still depend on the old schema. DDL can lock tables or slow queries; measure lock duration and pick a migration strategy suited to your database.

### 11.1. Verifying Indexes and Cleanup Queries

Session cleanup typically relies on expiration timestamps and schema indexes. Index changes can impact both performance and compatibility. Check execution plans, write amplification, and lock/build costs before creating large indexes.

Do not drop the `SPRING_SESSION_ATTRIBUTES` table or alter primary keys just because column names look internal. Use schema scripts/migrations appropriate for the version. If a schema migration fails mid-way, halt the rollout and inspect DDL state before retrying; some databases auto-commit DDL while others have different transaction semantics.

## 12. The Cookie Contract Must Stay Stable During Rolling Upgrades

Browsers send session IDs according to cookie attributes. If N emits cookie `SESSION` with `Path=/` while N+1 changes it to `PORTAL_SESSION` or `Path=/app`, subsequent requests may lack the ID expected by new nodes.

During the rolling phase, keep stable:

- Cookie name.
- Domain and Path.
- Secure and HttpOnly.
- SameSite.
- Session ID encoding/decoding.
- Cookie deletion rules on logout.

Changing the cookie name is a browser protocol migration, not a variable rename. If required, design a dual-read/accept-old-cookie strategy, new cookie issuance, old cookie expiration, and rollback support. This mechanism must be designed and tested explicitly; Spring Session does not automatically make cookie renames transparent.

Do not overly broaden cookie `Domain` or `Path` merely for rollout convenience. A domain-wide cookie sends session credentials to more subdomains. Keep the previous security scope unless a separate architectural decision says otherwise.

## 13. TTL and Session Lifecycle During Upgrades

Changing `maxInactiveIntervalInSeconds` affects active and new sessions according to repository/version semantics. A TTL change can cause:

- Sessions to expire earlier, logging users out.
- Sessions to survive longer, increasing memory/database footprint.
- Cleanup workloads to shift abruptly.
- Expiration events to fire at different times.

Before changing TTL, determine:

1. Desired idle timeout.
2. Absolute lifetime if the application enforces an upper bound.
3. Actual TTL of persisted sessions.
4. Whether cookie `Max-Age`/`Expires` stays synchronized.
5. Redis/JDBC expiration and cleanup policies.
6. Behavior when rolling back to an old version with a different timeout.

Do not assume changing configuration immediately alters the TTL of all existing sessions. Test the repository implementation and real data. If lifetime must be shortened for security reasons, consider proactive invalidation or controlled migration rather than expecting new config to apply retroactively.

## 14. Canary and Phased Rolling Deployments

A practical deployment plan can include:

1. Run compatibility tests on the new build against old session fixtures.
2. Deploy one N+1 canary instance into the cluster while keeping the write format compatible.
3. Shift a small fraction of traffic and monitor deserialization errors, session misses, login failures, and latency.
4. Verify requests alternating between N and N+1 with the same cookie.
5. Continue replacing instances in batches.
6. Drain old nodes, background workers, scheduled jobs, and any consumers reading sessions.
7. Confirm zero remaining traffic to N.
8. Enable writing the new schema if needed.
9. Monitor session error rates and datastore load throughout the rollback window.
10. After the rollback window closes and old sessions expire/migrate, contract old code/schemas.

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant N as Old nodes N
    participant N1 as New canary N+1
    participant R as Shared session store
    LB->>N: Current traffic
    N->>R: Read/write v1 format
    LB->>N1: Canary traffic
    N1->>R: Read v1, write compatible format
    Note over N,N1: Mixed-version compatibility window
    LB->>N: Drain old nodes
    N-->>LB: No longer receiving traffic
    LB->>N1: Route all traffic to N+1
    N1->>R: May enable v2 format after gate
~~~

Canary checks go beyond health endpoints. Run real test requests creating a session on N and reading it on N+1 and vice versa when policy demands it. A health check can stay green even while the session serializer is failing.

## 15. Rollback: Can the Old Binary Read New Data?

Rollback is often described as shifting traffic back to the old image. With Spring Session, another question must be answered: can the old image read all session data written by the new image?

| Pre-Rollback State | Risk | Resolution Direction |
|---|---|---|
| N+1 wrote only v1 format compatible with N | Lower | Can roll back to N per testing |
| N+1 wrote v2 attributes but N safely ignores extra fields | Rollback possible | Verify actual serializer and reader |
| N+1 wrote classes/enums/types unknown to N | Deserialization failure | Roll back to compatibility bridge or invalidate/migrate sessions |
| N+1 changed cookie name | Browsers may hold only the new cookie | Requires dual-cookie migration or planned forced re-login |
| N+1 changed Redis namespace | N cannot find sessions in the new namespace | Requires migration/dual-read or returning to old namespace with data |
| N+1 ran destructive JDBC schema changes | N queries may fail | Restore compatible schema before running old binary |
| N+1 changed TTL/rules | Sessions may expire differently than expected | Assess remaining data and rollback policy |

Never roll back binaries before confirming session data and schema compatibility. A safer option is rolling back to a bridge version N+0.5 capable of reading both v1/v2, rather than all the way back to old N.

If backward compatibility cannot be maintained, accept one of these options: verified reverse data conversion, keeping a compatibility service, or invalidating sessions and requiring users to log in again. This is a UX and security trade-off that must be approved prior to release.

## 16. Session Migration When Formats Are Incompatible

If session data must be converted, prefer lazy or bounded batch migration:

**Lazy migration**

- When N+1 reads a v1 session, deserialize and map it to the internal v2 model.
- Write v2 back only once all active readers understand v2.
- Retain v1 reading throughout the TTL/rollback window.
- Emit metrics on v1/v2 sessions read and converted.

**Batch migration**

- Target exact keys/tables via supported APIs/schemas.
- Process in small batches with checkpoints and rate limits.
- Avoid reading or logging sensitive payloads beyond conversion needs.
- Ensure safe re-runs after interruption.
- Emit success/failure record counts and backlog metrics.
- Delete old data only after verification and rollback window expiration.

Spring Session does not provide a generic, automatic dual-repository/migration mechanism for arbitrary custom session attributes. Custom migrations must be tailored to your repository and serializer, handle concurrency, and never modify internal structures based on unsupported assumptions.

## 17. Pre-Deployment Compatibility Testing

A compatibility test suite must use data produced by real versions, not solely newly instantiated objects inside current test code.

### 17.1. Golden Fixtures

Generate session fixtures with binary N:

- Anonymous sessions with basic attributes.
- Logged-in sessions with principals and authorities.
- Sessions containing custom DTOs or workflow state.
- Sessions with optional/missing attributes.
- Sessions close to TTL expiration.
- Sessions after login/session fixation rotation if applicable.

Then have binary N+1 read the fixtures. If rollback to N is required, have N read fixtures written by N+1.

Fixtures should use synthetic data, stripping production cookies/session IDs and secrets. Manage fixtures as versioned test artifacts and never commit credentials or real user payloads.

### 17.2. Reader/Writer Matrix

| Writer | Reader | Test to Verify |
|---|---|---|
| N | N+1 | New version reads old sessions |
| N+1 compatibility mode | N | Old version reads data written by new version during rolling window |
| N+1 | N+1 | New version reads/writes new schema accurately |
| N+1 v2 format | N | Permitted only if rollback is still required and old reader supports v2 |
| N+1 | N+1 after restart | Sessions survive restarts/deployments |

Also test full round-trips: writer creates session, reader loads and updates it, original writer reads it back. This exposes incompatible serializers or attribute mutations.

## 18. Testing with Real Redis and JDBC

### Redis Integration Tests

- Run a Redis version matching production via Testcontainers or a dedicated test environment.
- Configure a production-like namespace isolated per test run.
- Run N and N+1 applications against the same session repository.
- Create a session on N, send the cookie to N+1, and verify attributes/principal.
- Write a session on N+1 and read it back on N if rollback compatibility is required.
- Verify TTL, expiration, invalidation, and key cleanup.
- Verify instance restarts and reconnects.

Do not use only a mock `SessionRepository`; mocks do not verify serialization, Redis commands, TTLs, or namespaces.

### JDBC Integration Tests

- Use a database engine/dialect close to production.
- Run schema migrations before the new binary in the exact deployment order.
- Verify N and N+1 access the schema concurrently during the expand phase.
- Test session and attribute insert/update/delete.
- Test index/expiration cleanup and transaction boundaries.
- Verify whether a schema rollback can still serve the old binary.

H2 or another in-memory database can help with fast unit/integration tests, but does not replace testing dialects/DDL/locking on the production database engine when migrations depend on vendor behavior.

## 19. Mixed-Version and Concurrency Testing

A key test simulates two instances:

1. Send a request to node N to create a session and capture the cookie.
2. Send a request with that cookie to node N+1.
3. N+1 updates a compatible attribute.
4. Send a subsequent request to N.
5. Verify N still reads the session with no deserialization errors.
6. Run additional concurrent requests across both nodes if the application permits.
7. Check for lost updates, last-write-wins, or version conflicts per repository semantics.

Specifically test:

- Two nodes reading and updating the same attribute concurrently.
- New node writing an optional attribute while the old node ignores it.
- Old node saving a snapshot after the new node wrote data.
- Session ID rotation occurring while another request is in flight.
- Logout on one node concurrent with a request to the other node.
- TTL refreshes from multiple nodes sharing identical timeout settings.

Do not assume Spring Session provides optimistic locking for every repository. If session attributes can be written concurrently, understand your version's save mode/flush mode and repository behavior.

## 20. Testing Cookies and Browser Behavior

A compatible session store is not enough if browsers do not send the right cookie:

- Verify cookie name and value after login.
- Verify `Domain`/`Path` across old and new versions.
- Verify `Secure`/`HttpOnly`/`SameSite` do not change unintentionally.
- Verify responses when the session ID rotates.
- Verify logout clears the cookie with exact name/path/domain.
- Verify browsers send cookies to both old and new instances behind the load balancer.
- If renaming cookies, test dual-read/expiration and rollback.

Use browser automation or an HTTP client with a cookie jar for end-to-end tests. Tests passing `MockHttpSession` directly do not prove the browser cookie contract. Also never take real session IDs from production as fixtures.

## 21. Testing TTL and Session Lifetimes Across Rollouts

A rolling upgrade can span many minutes or hours; sessions may be created before, during, and after deployment. Test:

- Sessions created before rollout remain readable during rollout.
- New sessions created by N+1 remain readable by N if mixed-version policy requires it.
- Sessions near TTL expiration are not unintentionally extended merely by a migration read.
- Post-update TTLs are set according to policy.
- Sessions that expired during the rollback window are not resurrected simply because the old binary returned.
- Cleanup jobs do not delete active sessions due to timestamp/schema changes.

The waiting period before contracting old data should be based on the actual maximum session lifetime, not just idle timeout if the system also enforces an absolute lifetime or separate cookie lifetime. If sessions exist without TTLs or cleanup is delayed, measure the backlog before removing old readers.

## 22. Monitoring Canary and Mixed-Version Metrics

During rollout, track separately:

- Session lookup miss rate by application version.
- Serialization/deserialization errors by version and repository.
- Session save/delete timeouts.
- Authentication failures and user re-login rate.
- Cookie issuance/rotation anomalies.
- TTL/expiration rate and evicted session counts.
- Redis/JDBC latency, connection pool pressure, and error rates.
- Request volume by old/new version.

Never use session IDs or principals as metric labels. Use `application_version`, `repository_type`, `operation`, `outcome`, and `environment` with low cardinality.

Define rollback triggers before release—such as deserialization errors exceeding baseline, abnormal session miss spikes, increased login failures, or repository latency exceeding SLOs continuously. Thresholds must be grounded in real baselines; do not reuse a fixed number across all systems.

## 23. Rollback Runbook

When a canary or rolling upgrade runs into trouble:

1. Pause the rollout so no additional new nodes launch.
2. Isolate whether the fault lies in the binary, serializer, cookie, schema, Redis topology, or datastore availability.
3. Check which version has written the new session format and current feature-flag states.
4. Check whether JDBC schema migrations applied any destructive changes.
5. If the old binary can still read the data, roll traffic back to N per procedure.
6. If the old binary cannot read the data, roll back to the compatibility bridge or disable `write-v2` if old readers still support the stored data.
7. If no compatible path exists, consider a verified reverse migration or approved session invalidation.
8. Verify old/new cookies, login, logout, and session lookups after rollback.
9. Monitor orphan sessions, TTL cleanup, retry rates, and datastore load.
10. Record writer/reader versions and modified data to prepare the next deployment attempt.

Never wipe the Redis namespace or truncate JDBC session tables as a default rollback step. Doing so logs out every user and destroys forensic evidence.

## 24. When Is Full Session Invalidation Acceptable?

Sometimes security or serializer changes cannot preserve compatibility. Forcing users to log in again can be reasonable when:

- Session payloads may no longer be safe to trust.
- Principal/authority contracts changed significantly.
- Session ID/cookie policies changed for security reasons.
- Migration risks mis-deserializing data or granting wrong privileges.
- Old/new reader compatibility cannot be guaranteed for the required window.

If choosing invalidation:

- Clearly communicate the re-login impact.
- Pick a low-impact maintenance window.
- Execute using a supported, controlled mechanism.
- Avoid accidentally deleting Redis/JDBC data shared with other applications.
- Ensure old cookies are not accepted after invalidation.
- Measure post-rollout login success rates and prepare user support.

Preserving sessions at all costs is less important than authentication correctness and security.

## 25. Common Errors and Fixes

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| Users logged out during rolling deploy | New node cannot read old serializer/attributes | Check fixtures from version N and backward reader |
| Old node errors after new node writes | N+1 wrote a format N does not understand | Keep old write format until N is drained or provide forward compatibility |
| Binary rollback succeeds yet sessions fail | Old binary cannot read new payloads | Roll back to bridge release or migrate/invalidate sessions |
| Sessions not found after deploy | Namespace/schema/cookie name changed | Compare configs across versions; avoid unplanned repository scope changes |
| `InvalidClassException` after upgrade | Java serialized class changed | Use versioned DTOs/schemas or compatibility classes; test old fixtures |
| Old JDBC app fails after migration | DDL dropped/altered columns while old nodes remained active | Use expand-contract and defer destructive DDL |
| Cookies not sent to new nodes | Domain/Path/name/SameSite changed | Inspect browser cookie jar and `Set-Cookie` responses |
| TTL change expires sessions prematurely | New config applied to session updates or changed cleanup | Test old/new TTLs and plan migration |
| Session attributes lost after concurrent requests | Old snapshot overwrote newer update | Minimize shared mutable attributes; use versioning/CAS for critical state |
| Canary health green yet users log out | Health checks bypass the session serializer | Add mixed-version login/session tests and metrics |
| Migration batch overloads datastore | Oversized batches or too many workers | Reduce batch size/concurrency, rate-limit, and checkpoint |
| Feature flag to write v2 enabled on only some nodes | Inconsistent configuration | Manage flags centrally and verify effective config per instance |

## 26. Pre-Release Deployment Checklist

When preparing to deploy a new Spring Session version:

1. Record baseline: Spring Boot/Spring Session/Spring Security, Java runtime, Redis/JDBC drivers, serializer, namespace/schema, cookies, and TTL.
2. Inventory stored session attributes and classes/types, especially principals and `SecurityContext`.
3. Create golden fixtures from the running version and test reading them with the new binary.
4. If rollback to the old version is required, test the old version reading data written by the new version.
5. Design expand-contract for attributes, serializers, and JDBC schemas.
6. Keep cookie contracts, repository namespaces, and TTLs stable during the mixed-version window.
7. Run Redis/JDBC integration tests against production-like datastores.
8. Run mixed-version tests, concurrency tests, and browser cookie tests.
9. Define canaries, rollout batches, metrics, and rollback triggers.
10. Deploy the compatibility release before enabling the new format.
11. Drain all old nodes/background workers before contracting.
12. Wait for old sessions to expire or finish migrating and for the rollback window to close before deleting old readers/schemas.

## 27. Go/No-Go Decision Checklist

- [ ] New version reads session fixtures created by the old version.
- [ ] Old version reads data the new version will write during the supported rollback window, or new writes remain disabled.
- [ ] `SecurityContext`, principals, and authorities are compatible.
- [ ] Cookie name/domain/path/flags preserve the contract.
- [ ] Redis namespace or JDBC schema does not change outside tested migrations.
- [ ] Serializers and custom session attributes have a versioning/defaulting strategy.
- [ ] TTL, expiration, and cleanup behaviors are verified.
- [ ] JDBC migration follows expand-contract and old binaries keep working during the expand phase.
- [ ] Redis changes do not rely on unsupported internal key layouts.
- [ ] Mixed-version tests passed against real repositories.
- [ ] Concurrent updates, session fixation, logout, and cookie rotation are tested.
- [ ] Canary metrics and rollback thresholds are defined.
- [ ] A compatibility bridge or approved session invalidation plan is ready.
- [ ] Contracting/destructive migrations run only after the rollback window and session retention window close.

Safe rolling upgrades require coexisting versions to understand the session data written by one another. Keep cookies and repository scopes stable, deploy compatible readers first, maintain an overlapping write format during the mixed-version window, and only then enable new schemas. For Redis, never edit internal key layouts manually; for JDBC, use expand-contract and defer destructive DDL. Rollbacks must account for data already written by the new version, not just binary images. Test with old fixtures, real Redis/JDBC, mixed-version requests, cookie round-trips, `SecurityContext`, TTLs, and concurrent updates before releasing. Contract legacy formats only after old nodes have stopped, the rollback window has closed, and old sessions have expired or been migrated in a controlled manner.
