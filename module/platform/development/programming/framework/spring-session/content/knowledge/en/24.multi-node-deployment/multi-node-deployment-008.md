# Rolling Deployments and Sessions Created by Coexisting Versions

During a rolling deployment, a new application version is introduced into the cluster node by node while old nodes continue serving requests. During this transition window, a user may send one request to the old version and the next request to the new version. Both versions typically share the same session ID and read from and write to the same Redis or JDBC store.

This creates a bidirectional compatibility requirement: sessions created by the old version must be readable by the new version; while both versions run together, data written by the new version must also be readable by the old version if requests can return to an old node. Testing only that the new application works after deployment completes is insufficient.

This lesson explains how to design session data to remain compatible across rolling deployments, how to coordinate serializers, cookies, Redis/JDBC schemas, and Spring Security, how to handle concurrent writes to the same session, and how to deploy and roll back safely.

## 1. Why Do Rolling Deployments Affect Sessions?

Spring Session decouples session data from an individual instance's local memory. When multiple nodes share one repository, a session created on node A can be loaded on node B. This enables horizontal scaling, yet also implies every running application version must understand the same data.

Suppose a cluster runs two versions:

- V1: current version, storing attributes in the old format.
- V2: new version, adding a field or changing a field's data type inside a session attribute.

During rollout, the load balancer can route traffic as follows:

~~~mermaid
flowchart LR
    C[Browser] --> LB[Load balancer]
    LB --> A[Node A - V1]
    LB --> B[Node B - V2]
    A --> R[(Shared Redis or JDBC)]
    B --> R
    A -. reads and writes .-> R
    B -. reads and writes .-> R
~~~

The browser's session ID cookie normally stays unchanged. Subsequent requests do not necessarily return to the same node or the same version. Sticky sessions only reduce node switching; they do not guarantee compatibility when a node restarts, fails over, or the load balancer re-routes traffic.

Common risks:

- V2 cannot deserialize objects written by V1.
- V1 cannot deserialize new objects written by V2 while V1 is still serving requests.
- Both versions use different serializers or Redis namespaces.
- One version changes the cookie name or cookie attributes, preventing the browser from sending the expected session ID.
- The database schema is altered in a way that breaks queries from old nodes.
- Spring Security changes Authentication, principal, or authorities classes, making old `SecurityContext` payloads unreadable.
- Both versions update a session attribute from separate snapshots and overwrite each other's changes.
- A rollback brings V1 back after V2 has already written data that V1 does not understand.

A session is therefore a data contract that outlives a single request and often outlives a single deployment.

## 2. Compatibility Layers to Preserve

SQL schemas or Redis keys are not the only parts requiring compatibility. Inspect the full contract across client, application, and repository.

| Layer | What Must Be Compatible Between V1 and V2 |
|---|---|
| Session ID | Identical ID parsing and repository lookup |
| Cookie/resolver | Cookie or header name, Domain, Path, Secure, SameSite, and cookie clearing |
| Repository | Identical Redis namespace or JDBC tableName/schema |
| Serialization | V2 reads V1 payloads; during mixed rollout, V1 reads V2 payloads if V2 can write |
| Session attributes | Attribute names, data types, and payload semantics |
| Spring Security | `SecurityContext`, Authentication, principal, and authorities |
| Timeout | Max inactive interval, TTL, and refresh rules |
| Save/flush policy | Selection of attributes to save and write timing |
| Event handling | Shared interpretation of expiration/deletion events and revocation flows |
| Business semantics | Shared interpretation of attribute values while both versions run concurrently |

Compatibility breaks down into three questions:

1. Can V2 read sessions created by V1?
2. While V1 and V2 run together, can V1 read sessions written by V2?
3. If the V2 rollout fails and requires rollback, can V1 read sessions updated by V2?

If the answer to question 2 or 3 is no, delay writing the new format until no legacy nodes or rollback targets need to read the old format.

## 3. Distinguishing Session Metadata from Session Attribute Payloads

The repository stores metadata such as session ID, creation time, last accessed time, and max inactive interval. In addition, the application stores attributes such as locale, cart ID, wizard state, or `SecurityContext`.

These two categories carry different migration risks:

- Metadata and repository schemas require compatibility with SQL/key layouts, indexes, and repository configuration.
- Attribute payloads require compatibility with serializers and stored classes/types.

A migration adding a database index or column can succeed completely while legacy Java payloads still fail to deserialize. Conversely, switching a serializer to JSON does not necessarily require altering JDBC tables, yet can render previously stored bytes unreadable.

Inventory all session attributes written by the application and frameworks. Pay special attention to:

- Custom application DTOs.
- Collections and nested objects.
- Custom principals.
- Custom Authentication implementations.
- `SecurityContext`.
- Attributes stored by login, OAuth2, or remember-me libraries.
- Attributes that may be written by multiple versions within the same session.

Do not assume every attribute shares the same lifetime or serializer. Verify the actual configuration of your Spring Session version.

## 4. Designing Stable Session Payloads

Sessions should hold small data with a stable contract. For instance, store a cart ID instead of the entire entity:

~~~java
session.setAttribute("app.cartId", cartId);
~~~

This prevents V1 and V2 from having to share the full `Cart` class graph, Hibernate proxies, or frequently evolving business objects.

Prefer simple types or dedicated DTOs:

- Strings, numbers, booleans, and timestamps with explicit conventions.
- IDs referencing business records.
- Small DTOs with stable fields.
- Homogeneous collections with bounded sizes.
- Enums using stable names or agreed string codes rather than ordinal values as long-term contracts.

Avoid storing:

- JPA entities or Hibernate proxies.
- Objects holding dependencies, services, connections, or resources.
- Lambdas, anonymous classes, or mutable inner classes.
- Large object graphs or complex cyclic references.
- Classes in packages that are frequently renamed.
- Business data requiring transactions or optimistic locking.

When structural changes are necessary, treat session attributes like versioned message contracts. Example JSON payload:

~~~json
{
  "schemaVersion": 2,
  "cartId": "cart-7f21",
  "displayCurrency": "VND",
  "lastViewedCategory": "books"
}
~~~

V2 can read both `schemaVersion` 1 and 2 and convert them into the current internal model. A compatible reader should populate missing new fields with safe defaults and ignore deprecated fields where safe.

Never automatically apply defaults to security or authorization data. If an essential claim or authority is missing, reject the session or require re-authentication instead of guessing permissions.

## 5. Java Serialization and Class Change Risks

When session attributes use Java serialization, payloads usually depend on class names, class layouts, class hierarchies, and `serialVersionUID`. Renaming packages or classes, changing field types, or altering inheritance can make old payloads unreadable.

For example, V1 stores:

~~~java
public class CartPreference implements Serializable {
    private static final long serialVersionUID = 1L;

    private String currency;
}
~~~

V2 wants to change `currency` into a `Money` object type. Changing the field directly can break reading old objects in unexpected ways.

A safer path is keeping the stored class stable during transition, adding optional new fields, or migrating to a versioned DTO. Even so, keeping the same `serialVersionUID` does not make all class edits safe; you must still follow Java serialization compatibility rules and test with real byte fixtures captured from V1.

When switching from Java serialization to JSON or another serializer, run a phase capable of reading both formats or execute a dedicated migration. Only switch serializer config across all nodes at once if no legacy sessions exist or if readers can identify and convert legacy payloads.

Never attempt to deserialize untrusted payloads with Java serialization without proper class allowlists/filters. The session store must be protected as sensitive data.

## 6. Compatibility with Spring Security

In stateful applications, `SecurityContext` is typically saved in the session so subsequent requests restore `Authentication`. Changes to Spring Security or principal classes can therefore render existing sessions unreadable.

Changes to check:

- Custom principal class renamed or moved to another package.
- Authentication implementation changed.
- `UserDetails` gained fields or changed field types.
- Authorities renamed or changed representation.
- `SecurityContext` attributes serialized with a different serializer.
- `SecurityContextRepository` configuration changed.
- Session fixation or login flow changed how sessions are created.

Avoid storing a full `User` entity inside the principal if that entity class changes frequently. A small, stable principal carrying the user ID and essential fields reduces risk.

If an old `SecurityContext` cannot be read safely, invalidating the session and requiring re-login is a valid policy. Never catch deserialization errors and let the request proceed as an authenticated user, nor reconstruct permissions from unrecognized data.

Test logging in on V1, then sending subsequent requests to V2 and confirming principal/authorities remain intact. Test the reverse during mixed deployments if V2 can write a new `SecurityContext`.

## 7. Bidirectional Compatible Reader and Writer Strategy

During a rolling deployment, V1 and V2 run together. If V2 immediately writes a new payload that V1 cannot parse, subsequent requests routed back to V1 will fail.

A safe strategy generally follows these rules:

- The new reader understands both old and new formats.
- The writer continues writing the old format while any old nodes remain.
- Enable writing the new format only after all incompatible nodes are drained from the cluster.
- The new reader continues reading the old format for the entire period legacy sessions may still exist.
- Rollback is allowed only to versions capable of reading already-written data.

Two-stage rollout diagram:

~~~mermaid
flowchart TD
    A[V1: read/write format 1] --> B[V2 bridge: read format 1 and 2, still write format 1]
    B --> C[Deploy V2 bridge to all nodes]
    C --> D[V2 writer: start writing format 2]
    D --> E[V2 reader continues reading format 1 and 2]
    E --> F[Old session retention window expires]
    F --> G[Remove format 1 reader in later release]
~~~

Crucial point: if the V2 bridge is deployed to only part of the fleet and already writes format 2, remaining V1 nodes can still receive requests and fail to read those sessions. Therefore, the bridge release must keep writing the backward-compatible format until zero V1 nodes remain.

If a bridge release is not feasible, alternatives include preserving the old format longer, separating namespaces/cookies to force fresh sessions, or deliberately invalidating sessions and requiring users to log in again. This is a user-experience change that must be planned explicitly.

## 8. Phased Rolling Deployment Process

A controlled deployment procedure:

### Phase 1: Inventory and Preparation

- Inventory every session attribute written by the application and frameworks.
- Identify the active serializer in Redis/JDBC.
- Record the Redis namespace, JDBC `tableName`, cookie name, and timeout.
- Capture session fixtures written by the current build.
- Identify the minimum version able to read the new payload.
- Determine the maximum lifetime existing sessions can survive.
- Verify whether the rollback target can read data present in the repository.

### Phase 2: Expand Schema and Readers

If JDBC schema changes are needed, use expand-contract:

1. Add new columns/indexes/tables in a backward-compatible way.
2. Do not drop or rename columns still used by V1.
3. Deploy code capable of reading both old and expanded schemas.
4. Keep the writer compatible with V1.
5. Verify every node has picked up the updated configuration.

For Redis, preserve the existing namespace and key structure during mixed deployment if V1 still needs to read them. If new keys are required, add them alongside existing ones with a clear synchronization and cleanup plan.

### Phase 3: Deploy the Bridge Version

Roll out the V2 bridge node by node:

- V2 reads V1 payloads.
- V2 still writes V1 payloads or a format V1 understands.
- V1 and V2 share the same repository/cookie contract.
- Test bouncing requests back and forth between V1 and V2.
- Monitor deserialization and session lookup errors.

When the last V1 node is drained and no longer serving traffic, confirm via deployment state and metrics rather than relying solely on a sleep timer.

### Phase 4: Enable the New Write Format

Once zero V1 nodes remain:

- Enable the format 2 writer via a feature flag or controlled configuration change.
- V2 continues reading both format 1 and format 2.
- Re-check rollback target. If rolling back to V1 is no longer safe, mark the point of no return or keep a bridge release as the rollback target.
- Track the ratio of old/new payloads and conversion errors.

### Phase 5: Contract Compatibility

Remove the format 1 reader only when:

- No format 1 sessions remain accessible.
- Both idle timeouts and absolute timeouts have elapsed per policy.
- The rollback window has closed.
- Backups/restores and related data copies have been checked.
- No nodes or background jobs need to read the old format.

Do not delete old-format reading support immediately after the rolling deployment completes; existing sessions can outlive the deployment itself.

## 9. Redis Repository During Mixed-Version Phases

When using Spring Session Redis, all nodes must understand the same namespace and repository data structure. Settings to align:

- Redis endpoint/cluster and database index if applicable.
- Redis namespace.
- Session attribute serializer.
- TTL setting and expiration refresh behavior.
- `SaveMode`/`FlushMode` policies suitable for the version.
- Cookie serializer and resolver.
- Index or event settings if used by the application.

Do not let V1 write to namespace A while V2 reads namespace B if your goal is sharing sessions. If you deliberately separate namespaces to isolate versions, accept that sessions will not be shared between the two pools and plan migration or re-login flows.

Illustrative configuration example:

~~~java
@Configuration
@EnableRedisHttpSession(
    redisNamespace = "spring:session:application",
    maxInactiveIntervalInSeconds = 1800
)
public class SessionConfiguration {
}
~~~

Never change the namespace just because a new release has a different release name. The namespace is part of the storage contract. Changing it during a rolling deployment causes the new version to miss existing sessions even though the data remains in Redis.

When changing serializers, test reading legacy fixtures using the exact serializer and dependencies of the new release. If a dual-format reader is needed, build an explicit format-detecting converter; never guess formats by trial-and-error deserialization while swallowing errors.

## 10. JDBC Repository and Schema Migrations

With Spring Session JDBC, versions typically share the session table and attributes table. All nodes must use the same `tableName` and compatible schemas.

Deployment rules:

- Use Flyway/Liquibase migrations or a controlled DDL process.
- Add new structures before deploying code that depends on them.
- Keep old columns, indexes, and constraints until V1 is completely retired.
- Never let individual nodes auto-create or mutate schemas in production.
- Use a dedicated migration account with DDL privileges.
- Grant the runtime account only necessary DML privileges.
- Test SQL repository behavior on the actual database vendor.

If V2 adds an auxiliary table for new metadata, V1 can ignore that table during mixed deployment. However, if V2 alters how existing tables are read incompatibly, a transition phase is mandatory.

Separate schema migration from payload migration. Adding a column to `SPRING_SESSION` does not convert serialized bytes inside `SPRING_SESSION_ATTRIBUTES`. If old payloads reference removed classes, you still need a compatible reader or a re-authentication policy.

## 11. Cookies and Session IDs Must Remain Stable Across Rollouts

The session ID is the identifier the repository uses to locate a session. The cookie or header resolver is how the client sends that ID to the server. During a rolling deployment, every node must recognize the same identifier.

Verify these settings:

- Cookie name.
- Domain and Path.
- Secure and HttpOnly.
- SameSite.
- Header name if using `HeaderHttpSessionIdResolver`.
- How cookies are cleared on logout.
- Proxy and TLS termination configuration.

Do not change cookie name, Domain, or Path between V1 and V2 if both must accept the same session. If a change is required, run a compatibility phase that reads both old and new cookies, or plan an intentional session reset.

Do not issue a new session ID merely because the application version changed. The session ID should continue pointing to existing data unless changed for security reasons such as session fixation protection or revocation policies.

## 12. Timeouts and Lifetime of Legacy Data

Sessions typically have an idle timeout. As users stay active, expiration can keep refreshing. Consequently, legacy payloads can survive longer than a fixed duration measured from deployment time.

Before removing the old reader, determine:

- Max inactive interval.
- Whether an absolute session timeout exists.
- Which requests refresh `lastAccessedTime`.
- Whether WebSocket/STOMP messages update activity.
- Whether remember-me or auto-session recreation exists.
- Whether sessions can be restored from backups or delayed by replication.
- How late cleanup jobs might run.

If the session timeout is 30 minutes yet users remain continuously active, a session created before deployment can live far beyond 30 minutes after deployment. The old reader can be removed only after all old sessions have expired or been converted/deleted by policy.

For systems enforcing an absolute timeout, use that bound to determine maximum payload age. Do not rely on a current Redis TTL if the application refreshes expiration on activity.

## 13. Concurrent Writes from Two Versions to One Session

During a rolling deployment, two requests for the same session can be handled by two different versions. For example:

1. V1 loads the session with cart snapshot S1.
2. V2 also loads the session with snapshot S1.
3. V2 updates the locale and saves.
4. V1 updates the cart from its stale snapshot and saves afterward.
5. Depending on the repository and `SaveMode`, V1 may overwrite part or all of the data V2 updated.

This is a concurrency issue, not merely serialization compatibility.

Risk-reduction measures:

- Avoid having two versions modify the same attribute within the same rollout window.
- Use a new attribute name for new data if semantics diverge, while planning readers and cleanup.
- Prefer immutable DTOs and explicit attribute updates.
- Never store business data requiring atomic updates in the session.
- Use versioning/CAS or dedicated transactions where lost updates must be prevented.
- Keep `SaveMode`/`FlushMode` uniform across nodes during mixed-version phases.
- Test deliberate interleavings of reads/writes between V1 and V2.

Never assume a Redis or JDBC repository merges two snapshots automatically. Never use JVM `synchronized` as a lock across separate nodes.

## 14. Expand-Contract Attribute Evolution

When renaming or restructuring an attribute, transition step by step.

For example, V1 stores `app.profile` in an old structure. V2 needs to add `displayName` and `timeZone`.

One approach:

- Bridge release: read legacy `app.profile`, optionally read `app.profile.v2` if present, while continuing to write the legacy structure.
- Once all nodes run the bridge, enable writing the new structure while keeping the old reader.
- Over time, the new reader converts legacy profiles to the new model upon reading.
- Once no legacy sessions remain, stop writing and later drop support for the legacy structure.

Example payload:

~~~json
{
  "schemaVersion": 1,
  "locale": "vi-VN"
}
~~~

V2 can read version 1 and convert it internally:

~~~java
ProfilePreferences toCurrent(ProfilePayload payload) {
    return switch (payload.schemaVersion()) {
        case 1 -> new ProfilePreferences(
                payload.locale(),
                "Asia/Ho_Chi_Minh",
                "default"
        );
        case 2 -> new ProfilePreferences(
                payload.locale(),
                payload.timeZone(),
                payload.displayName()
        );
        default -> throw new UnsupportedSessionSchemaException();
    };
}
~~~

This snippet illustrates a version-based mapper. Defaults are safe only when new fields genuinely have valid business defaults. For permissions, tenant IDs, consent, or security state, never assign defaults that escalate privileges.

Do not dual-write two structures without a consistency plan. Writing old and new structures in two independent operations risks one succeeding while the other fails. If dual-writing is unavoidable, use a transaction/atomic operation or reconciliation mechanism.

## 15. Rolling Back After Sessions Have Been Updated by V2

Rolling back application binaries does not automatically roll back session data. Redis/JDBC can still contain payloads created by V2 after V1 binaries are restarted.

Before rollout, define a rollback matrix:

| Data State | Can V1 Read It? | Action |
|---|---|---|
| Old format only | Yes | Safe to roll back to V1 |
| New format, backward-compatible | Yes | Safe to roll back after test verification |
| New format unreadable by V1 | No | Do not roll back directly to V1 |
| Incompatible `SecurityContext` | Possibly no | Revoke sessions and require re-login, or use a bridge |
| New schema only added compatible structures | Usually yes | Keep expanded schema during rollback |
| Schema dropped/altered columns V1 needs | No | Restore compatible schema before rolling back |

A safe rollback procedure:

1. Disable the new format writer via feature flag if available.
2. Keep or deploy a bridge version capable of reading both formats.
3. If V1 cannot read the new data, do not return V1 to serving those session requests.
4. Invalidate incompatible sessions and require users to re-authenticate if that is the approved fallback plan.
5. Never mass-delete session data to "fix" errors without assessing the impact.
6. Confirm cookies, repositories, and schemas remain compatible with the rollback build.
7. Monitor deserialization errors, login failures, and session lookups after rollback.

If instant rollback to V1 is a requirement, V2 must continue writing the V1 format throughout the entire rollback window. This is why binary deployment must be decoupled from flipping on the new format writer.

## 16. Pre-Deployment Compatibility Testing

Testing must use real build artifacts of both versions, not merely two classes inside the same source tree.

### Fixture Suite

Capture session fixtures generated by V1, including:

- Application session attributes.
- `SecurityContext` and principal.
- Nested collections.
- Attributes created by login/remember-me if used.
- Active sessions and nearly expired sessions.

Store fixtures securely without real user data, as live sessions may hold tokens or personal information.

### Read/Write Matrix

| Writer | Reader | What to Verify |
|---|---|---|
| V1 | V1 | Baseline behavior |
| V1 | V2 | V2 reads legacy sessions |
| V2 bridge writing old format | V1 | V1 still reads during mixed rollout |
| V2 writer writing new format | V2 | V2 reads back cleanly |
| V2 writer writing new format | V1 | Required to pass only if V1 remains in rollout/rollback window |
| V1 fixture | V2 post-upgrade | Zero serializer or `SecurityContext` errors |
| V2 session | V1 rollback | Permitted only if backward compatibility was proven |

### HTTP and Repository Testing

- Log in through V1, then send the next request to V2.
- Log in through V2 bridge, then send the next request to V1.
- Reuse the exact same session cookie across requests.
- Verify principal and authorities remain unchanged beyond intended updates.
- Verify logout on another node deletes the shared session.
- Verify TTL and cleanup behavior.
- Send two concurrent requests across both versions to detect lost updates.
- Run against real Redis/JDBC with production-like serializers and schemas.
- Test rollback using the actual old artifact, not just mock objects.

Tests can use Testcontainers, embedded servers, or a staging environment running two separate deployments. What matters is that each request genuinely traverses the real binary/version and shared repository.

## 17. Observability During Rollout

Measure compatibility while V1 and V2 run side by side:

- Request count by application version.
- Session lookup miss rate.
- Deserialization errors by exception type and node version.
- Session save failures and serialization errors.
- Count of invalidated sessions or forced re-logins.
- Redis/JDBC latency and connection pool metrics.
- Ratio of session payloads by schema version if safely measurable.
- Number of requests routed across both versions.
- Logout rate, login failures, and 401/403 responses.
- Count of sessions converted on read.

Never log session IDs, cookies, tokens, or `SecurityContext`. Metric labels should use bounded values such as `applicationVersion`, `serializerVersion`, `operation`, and `outcome`. Never use principal names or session IDs as labels.

You can emit a dedicated telemetry field for payload schema version without recording payload contents. This helps identify when no legacy-format sessions remain, provided it does not create high metric cardinality.

## 18. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Users logged out randomly during rollout | V2 cannot read V1 payloads or legacy `SecurityContext` | Test old fixtures and deploy a bridge reader |
| Requests fail depending on node | V1/V2 nodes use different serializers or namespaces | Align configuration and run cross-version tests |
| V1 fails after V2 starts running | V2 writes new format while V1 is still serving | Keep old write format until V1 is drained |
| Rollback breaks all sessions | V1 cannot read V2 payloads | Keep a rollback-compatible writer or bridge |
| V2 cannot find old sessions | Cookie name, repository namespace, or `tableName` changed | Keep ID transport and repository contracts stable |
| Old JDBC nodes throw SQL errors | Migration dropped/altered columns too early | Follow expand-contract |
| Redis session exists but fails deserialization | Serializer or payload class changed | Use a dual reader/migration or controlled invalidation |
| `SecurityContext` loses authorities | Principal/Authentication schema changed | Test security fixtures and force re-auth if needed |
| Lost updates when requests switch nodes | Two versions overwrite different snapshots | Test concurrency, use versioning/CAS, or move business data out |
| Unsure when to drop old format | Schema version and session lifetimes not tracked | Track payload versions and wait out TTL/absolute timeout |

## 19. Rolling Deployment Checklist

Before starting rollout:

- Every session attribute and active serializer has been inventoried.
- Session fixtures have been captured from the current version.
- The new version reads legacy payloads cleanly.
- During mixed deployment, writers never emit payloads unreadable by old nodes.
- The rollback target can read data written by the new release.
- Redis namespace or JDBC `tableName` does not change unexpectedly.
- Database schemas are expanded before new code needs them.
- Cookie name, Domain, Path, Secure, HttpOnly, and SameSite stay compatible.
- `SecurityContext`, principal, and authorities have been cross-version tested.
- Timeouts and cleanup behavior are clearly understood.
- `SaveMode`/`FlushMode` are not changed inconsistently across nodes.
- Concurrent requests updating the same session have been tested.
- Metrics exist by version and deserialization error type.
- A re-authentication plan exists for sessions that cannot be converted safely.
- Legacy readers are removed only after old sessions expire and the rollback window closes.

A rolling deployment is safe only when every coexisting version can read and handle sessions created by the other versions. Keep session payloads small, stable, and versioned; deploy compatible readers first, defer new writers until old nodes are drained, and keep old-format readers active as long as legacy sessions may survive. Redis/JDBC schemas, cookies, `SecurityContext`, and TTL policies are all part of that contract. Testing with real old/new artifacts against real repositories catches incompatibilities before users get logged out or session data gets overwritten.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Security — SecurityContext Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Boot — Database Initialization and Migration](https://docs.spring.io/spring-boot/how-to/data-initialization.html)
- [Flyway — Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
