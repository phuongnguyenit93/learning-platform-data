# Changing Key Formats, Namespaces, Cookie Names, and Transition Plans

Spring Session allows multiple instances to share session state in Redis, JDBC, or a custom repository. When upgrading an application, development teams may need to change the Redis namespace, key format, JDBC table name, or cookie name. These changes affect different layers along the session ID and session data path. Bundling them into a single change can cause the application to lose the ability to locate old sessions, unintentionally create new sessions, or prevent coexisting nodes from understanding one another's data.

Clearly distinguish three identifiers:

- **Session ID:** the session identifier value the client sends back in a cookie or header.
- **Repository key/namespace:** how Spring Session maps a session ID to keys, hashes, or rows in the data store.
- **Cookie name:** the cookie name the browser uses to send the session ID to the server.

Changing the cookie name does not automatically migrate data in Redis/JDBC. Changing the namespace does not automatically change the cookie sent by browsers. Changing the key format can affect how the repository locates metadata, attributes, indexes, and TTLs. A safe migration plan must maintain compatibility while versions run concurrently, preserve session lifetimes, provide data verification, and define rollback criteria upfront.

This lesson covers how to plan transitions for Spring Session Servlet and Reactive, focusing on Redis/JDBC, cookie resolvers, dual-read, controlled dual-write, lazy migration, cutover, cleanup, and rollback.

## 1. Separating the Layers to Migrate

A session traverses multiple layers:

~~~mermaid
flowchart LR
    B[Browser] --> C[Cookie name]
    C --> I[Session ID]
    I --> R[SessionRepository]
    R --> N[Namespace / key format]
    N --> S[(Redis or JDBC)]
    S --> D[Session metadata and attributes]
~~~

Each change has its own scope:

| Component | Example Change | Direct Impact |
|---|---|---|
| Cookie name | `SESSION` to `APPSESSION` | Browser sends the session ID under a new name |
| Cookie scope | Domain/Path/SameSite | Whether the browser sends the cookie to a host/path/request |
| Session ID format | Application-customized ID format | Resolver and repository must understand the same value |
| Redis namespace | `spring:session` to `app:session:v2` | Repository key prefix |
| Redis key layout | Different organization of metadata/attributes/indexes | Repository serialization and lookup |
| JDBC table/schema | `SPRING_SESSION` to `APP_SESSION_V2` | SQL repository reads/writes a different table |
| Attribute serialization | Java serialization to JSON | How stored payloads are read |
| TTL policy | Changing max inactive interval | How long sessions are retained |

Before making changes, record the current state of every layer. Do not infer Redis key names or cookie names solely from module or application names; inspect the actual running deployment configuration and the documentation for your exact Spring Session version.

## 2. Cookie Name and Repository Namespace Are Two Separate Contracts

Suppose the browser currently holds the cookie:

~~~http
Cookie: SESSION=abc...
~~~

The resolver reads `abc...` and passes the ID to the repository. The repository looks up data in Redis under the current namespace or queries the corresponding JDBC table.

If you change only the cookie name to `APPSESSION` while keeping the repository's namespace and key layout unchanged, session data can still be found as long as the resolver receives the same ID. Browsers do not automatically rename cookies just because the server is reconfigured; the server must issue `Set-Cookie` for the new name and maintain a phase that reads the old cookie if sessions must be preserved.

Conversely, if you change the Redis namespace while keeping the cookie name `SESSION`, browsers still send the cookie as before, yet the new repository may fail to find the ID in the new namespace. Users may then be treated as having no session even though old data still exists in Redis.

Decision table:

| Change | Requires migrating repository data? | Requires changing resolver/cookie? |
|---|---|---|
| Change only cookie name, keep ID and repository | No | Yes |
| Change only Redis namespace | Yes, or an adapter reading the old namespace | Not necessarily |
| Change only JDBC `tableName` | Yes, or an adapter reading the old table | Not necessarily |
| Change session ID format | Usually needs migration/bridge | Possibly |
| Change serializer | Needs compatible reader or payload conversion | Not necessarily |
| Change cookie scope | Not necessarily | Yes, and requires browser testing |

Do not apply all changes simultaneously without a compatibility plan. Splitting the migration into independent steps reveals exactly which layer caused any failure.

## 3. Inventorying Current Configuration Before Migration

Create an approved configuration record for the running release. At minimum, include:

- Spring Boot and Spring Session versions.
- Repository type: Redis, JDBC, or custom.
- Redis namespace, database/cluster, and serializer.
- Key/table structure used by the actual implementation.
- JDBC `tableName`, schema, indexes, and migration version.
- Cookie name, Path, Domain, Secure, HttpOnly, SameSite.
- Session ID resolver: cookie or header.
- Max inactive interval and any dedicated absolute timeout.
- `SaveMode`/`FlushMode` if supported by the repository.
- Expiration event, cleanup, and index mechanisms.
- Number of application versions that may coexist during rollout.
- Maximum lifetime a session can survive.
- Which data a rollback version must continue reading.

Do not read or modify internal Redis keys directly based on assumptions about layout. A Redis repository may use multiple keys for session, attributes, expiration, and indexes. Exact layouts depend on version and implementation.

## 4. Distinguishing Namespace Changes from Key Format Changes

A namespace is usually a prefix that isolates data for an application or session group. For example:

~~~java
@EnableRedisHttpSession(
    redisNamespace = "spring:session:portal"
)
class SessionRedisConfiguration {
}
~~~

A new release might want to use:

~~~java
@EnableRedisHttpSession(
    redisNamespace = "app:session:portal:v2"
)
class SessionRedisConfiguration {
}
~~~

Changing the namespace directs the new repository to search a different set of keys. Data in the old namespace does not disappear on its own, nor does it appear in the new namespace automatically.

Key format is how the repository organizes subkeys, hash fields, expiration markers, or indexes. This is a detail that can change across implementations or versions. Do not write a migration script assuming you only need to swap a prefix on every key; you must understand all related structures and expiration semantics.

A new namespace helps isolate releases or environments, but does not by itself guarantee payload compatibility. If two namespaces hold the same session ID with different serializers, the repository can still fail to read.

## 5. Changing the Cookie Name While Keeping the Same Session ID

This is usually a lower-risk migration than changing repository layouts, though browsers holding the old cookie must be handled.

Suppose:

- Old cookie: `SESSION`.
- New cookie: `APPSESSION`.
- Session ID remains unchanged.
- Repository and payload serializer remain unchanged.

A transitional resolver must behave as follows:

1. If the request carries `APPSESSION`, prefer the ID from the new cookie.
2. If `APPSESSION` is absent but `SESSION` is present, read the old ID.
3. When issuing a cookie, write `APPSESSION`.
4. Expire the `SESSION` cookie only when no old nodes still need it and browser scopes match.
5. Do not create two distinct sessions for the same browser just because two cookies exist.

Pseudo-logic:

~~~text
resolveSessionId(request):
    if APPSESSION exists:
        return APPSESSION
    if SESSION exists:
        return SESSION
    return no session id

setSessionId(response, id):
    write APPSESSION=id

expireOldCookie(response):
    write SESSION with Max-Age=0 and matching Path/Domain
~~~

Spring Session provides `CookieHttpSessionIdResolver` and `CookieSerializer` for cookie handling. Standard serializer configurations normally support one cookie name. If you need to read two cookie names simultaneously, you need a transitional resolver built against your version's API or an HTTP-layer adapter. Do not simply emit an extra cookie from a controller assuming the resolver will read both.

If implementing a custom `HttpSessionIdResolver`, test requests containing both old and new cookies, empty cookies, duplicate cookies across multiple Paths, and logout responses. When both cookies exist, prioritize the new cookie deterministically; do not pick arbitrarily based on header order.

## 6. Do Not Delete the Old Cookie While Old Nodes Still Need to Read It

During a rolling deployment, V1 may only read `SESSION` while the V2 bridge reads both `SESSION` and `APPSESSION`. If V2 emits `APPSESSION` and immediately deletes `SESSION`, the next request may be routed by the load balancer to V1. V1 will not recognize the ID and will create a new session.

Therefore, split cookie migration into two stages:

- **Bridge stage:** V2 reads both new and old cookies, yet keeps the old cookie in the browser while V1 is still running. V2 may issue the new cookie, but must not delete the old cookie while V1 needs it.
- **Cutover stage:** after all V1 nodes are drained and rollback to V1 is no longer possible, begin expiring the old cookie. Keep the old reader for a defined period if old sessions or old clients may still appear.

If rolling back to V1 remains a goal, V2 must continue ensuring V1 receives a cookie it understands. You can keep the old cookie alongside the new one during the rollback window, or roll back to a bridge release capable of reading both.

When deleting a cookie, the name, Path, and Domain must match the old cookie. A host-only cookie must be expired under the exact host without adding an unintended Domain. Cookies with the `__Host-` prefix require `Secure`, `Path=/`, and no `Domain`; do not alter those conditions when emitting an expiration header.

## 7. Changing the Redis Namespace: Migration Options

There are four common strategies:

| Strategy | Approach | Pros | Risks/Costs |
|---|---|---|---|
| Freeze and copy | Halt writes, copy data, switch traffic | Easy to reason about consistency | Causes downtime or write pauses |
| Dual-read | Read new namespace first, fall back to old namespace | Gradual traffic-driven migration | Must handle migrate-on-read and races |
| Dual-write | Write both old and new namespaces | Both stores hold parallel data | One write can succeed while the other fails |
| Lazy migration | When old data is read, write it to the new store | Avoids copying everything upfront | Infrequently active sessions stay in old namespace longer |

Choose a strategy based on session volume, availability requirements, downtime tolerance, and rollback window. Do not choose dual-write merely because it sounds safe; without distributed transactions, two writes are not atomic.

## 8. Dual-Read with Old Namespace Fallback

A bridge repository can look up the new namespace first, then fall back to the old namespace:

~~~text
findById(id):
    current = newRepository.findById(id)
    if current exists:
        return current

    legacy = oldRepository.findById(id)
    if legacy absent:
        return not found

    migrate legacy session to newRepository
    verify newRepository can read migrated session
    delete legacy copy only after safe handoff
    return current-format session
~~~

This is pseudocode. Migration must preserve:

- Session ID, unless a separate rotation plan applies.
- Creation time.
- Last accessed time.
- Max inactive interval.
- All required attributes.
- `SecurityContext` and principal using a compatible serializer.
- Expiration semantics and remaining TTL.

Never copy an already-expired session. If `oldRepository.findById` already enforces logical expiry, only valid sessions are migrated. After writing to the new namespace, verify the new record can be read back before deleting the old copy when session preservation is critical.

### Race When Two Requests Migrate Concurrently

Two requests may read an old session concurrently and attempt to write it to the new namespace. Ensure migration is idempotent and never lets an older snapshot overwrite a newer update.

You can use:

- Per-session-ID TTL locks, if truly needed and paired with fencing tokens.
- Storage-level version/CAS.
- Atomic scripts/transactions within a single store.
- Conditional writes when the new namespace does not yet hold the session.
- Re-read and merge per a defined policy.

Distributed locks without fencing can expire while a slow worker is still running. Do not rely on simple locks as absolute proof that no old writer exists.

## 9. Lazy Migration and Inactive Sessions

Lazy migration converts sessions when read by requests. It reduces data copying work and avoids migrating expired sessions. However, unaccessed sessions remain in the old namespace until their TTL expires.

Workflow:

1. Read from the new namespace.
2. If absent, read from the old namespace.
3. If the old session is valid, take an independent snapshot.
4. Write the snapshot to the new namespace with the remaining TTL.
5. Confirm the write succeeded.
6. Only then delete the old copy per a consistency strategy.
7. Emit migration outcome metrics without logging the session ID.

Do not refresh the TTL to a fresh full interval if migration does not represent user activity. If a session has 5 minutes left, moving stores must not automatically turn it into 30 minutes unless policy requires it and the behavior is approved.

For sessions with a dedicated absolute timeout, preserve the absolute deadline as well. Storing only `maxInactiveInterval` without the absolute expiration timestamp can accidentally extend a session past its security limit.

## 10. Dual-Write and Uncertain Write States

Dual-write sends the same change to two repositories. Consider one scenario:

- Write to the old namespace succeeds.
- Write to the new namespace times out.
- The application does not know whether the new command committed.
- A request retry may overwrite with a stale snapshot.

Or the reverse: the new namespace succeeds while the old namespace fails. V1 and V2 subsequently see different data.

If dual-write is unavoidable:

- Designate one authoritative source.
- Define a strict write order.
- Version session snapshots.
- Record the outcome for each target separately.
- Implement idempotent retries and reconciliation.
- Do not return success if the contract requires both stores to stay synchronized and one fails.
- Handle partial failures and unknown outcomes explicitly.
- Never delete the old source before verifying the new source.

You cannot achieve an atomic transaction across two Redis clusters or between Redis and JDBC simply by calling `save` twice in sequence. When strong consistency is required, consider freeze/copy, a single-authoritative adapter, or a migration flow with a write barrier.

## 11. Preserving TTL and Expiration When Moving Redis Data

TTL is part of session data. Copying payloads without TTL can create immortal sessions. Copying with a fresh full TTL can unintentionally extend sessions.

When moving Redis keys directly, consider:

- Fetching remaining TTL, not just the initial max inactive interval.
- Distinguishing missing keys, keys with no expiration, and expired keys.
- Using appropriate precision, such as `PTTL` when milliseconds are needed.
- Never migrating already-expired keys.
- Preserving expiration markers and auxiliary indexes per the repository layout.
- Checking cleanup/event semantics in the new namespace.
- Avoiding races as TTL counts down during copying.

When migrating at the Session API layer, computing remaining TTL from metadata can be easier to control, but requires synchronized clocks and accurate `lastAccessedTime` semantics. When migrating raw Redis keys, you must understand every related key used by the repository in the current version.

Do not run a simple prefix-rename script across all keys if some keys have different structures or hold auxiliary indexes. Test on a data copy and compare key/session counts before applying to production.

## 12. JDBC Migration: `tableName`, Schema, and Transactions

With Spring Session JDBC, changing `tableName` or the schema points the new repository at a different set of tables. Old data still exists, yet goes unseen by the new configuration.

An expand-contract strategy:

1. Create new tables/schemas compatible with the bridge code.
2. Retain the old tables for V1 and rollback.
3. Deploy the bridge to read the new tables first, falling back to the old tables.
4. Migrate valid sessions to the new tables inside transactions.
5. Verify metadata and attribute rows.
6. After all nodes use the new tables, switch writers to the new tables.
7. Drop the old tables only after old sessions expire and the rollback window closes.

Exact schemas depend on the Spring Session JDBC version and database vendor. Do not guess column names or data types; use the schema provided by the documentation or migration scripts for your exact version.

When moving a session consisting of one metadata row and multiple attribute rows, use transactions to avoid half-written states. Preserve expiration time, creation time, last access time, and max inactive interval. Indexes and foreign keys must be in place before traffic shifts to the new tables.

Use a dedicated migration account with DDL privileges. Runtime accounts should hold only minimal DML privileges. Never let individual application nodes run competing DDL at startup.

## 13. Changing Key Formats or Serializers

Changing key layout and changing serializers are separate tasks, though often related.

For example:
- Old keys use a namespace prefix and one hash layout.
- New keys use a versioned prefix or a different layout.
- Attribute payloads move from Java serialization to JSON.
- A principal class changes package or structure.

A bridge reader must identify formats deterministically. You can use a version prefix, metadata field, or an envelope containing the schema version. Avoid trying multiple serializers sequentially while swallowing all exceptions; that can mask corrupted data and create hard-to-control code paths.

Example JSON envelope:

~~~json
{
  "formatVersion": 2,
  "sessionId": "opaque-id",
  "creationTime": "2026-11-26T09:00:00Z",
  "lastAccessedTime": "2026-11-26T09:12:00Z",
  "maxInactiveSeconds": 1800,
  "attributes": {
    "app.locale": "vi-VN",
    "app.cartId": "cart-42"
  }
}
~~~

This illustrates structure only, not Spring Session's standard wire format. Do not replace repository payloads with JSON like the above if the implementation expects a different format. Use a clearly designed serializer/repository adapter.

With Java serialization, class names, packages, hierarchies, and `serialVersionUID` can affect readability of old data. Retain fixtures from the previous release and test with the new artifact. Do not treat matching `serialVersionUID` values as a guarantee that every change is compatible.

## 14. Changing the Session ID Format

Changing the session ID format can affect cookies, resolvers, repository keys, and any external integrations storing IDs. Distinguish ID format from key prefix.

For example:
- Old IDs are random opaque strings.
- New IDs add a version prefix or use a different encoding.

Do not transform IDs via arbitrary string manipulation when old IDs may already have been issued to browsers. During transition, the resolver/repository bridge may need to recognize both formats.

If IDs are rotated:
- Generate new IDs using a cryptographically secure random source.
- Copy attributes and metadata.
- Revoke the old ID.
- Issue a new cookie.
- Ensure every node understands the new ID.
- Verify session fixation protection is not bypassed.

Do not retain the old session ID long-term as a secondary key once revoked. If an old-to-new mapping is needed during migration, protect the mapping like a sensitive credential, give it a short TTL, and never log it.

## 15. Transition Plan Using a Bridge Release

A rolling deployment plan is generally safer when an intermediate release first expands reading capability:

~~~mermaid
flowchart TD
    A[V1: read/write old cookie and repository] --> B[V2 bridge: read old/new, write old]
    B --> C[Deploy V2 bridge to every node]
    C --> D[Drain all V1 nodes]
    D --> E[Enable new cookie/repository writer]
    E --> F[Read old and new during migration window]
    F --> G[Expire old cookie and clean old namespace]
    G --> H[V3: remove legacy reader]
~~~

Explanation:

- V1 understands only the old contract.
- The V2 bridge understands both old and new, yet still writes the old format while V1 remains active.
- After V1 is drained, enable the new writer via a feature flag or release configuration.
- The new reader continues supporting old data for as long as old sessions survive.
- V3 removes the old reader only after old sessions expire and the rollback window closes.

If a bridge release is not feasible, consider a maintenance window, planned re-login, or traffic segmentation. Never introduce a new binary writing incompatible data into a cluster while old nodes can still receive requests.

## 16. Feature-Flag Configuration and Cutover Ordering

Split decisions into independent flags/configurations:

~~~yaml
app:
  session:
    read-legacy-namespace: true
    write-new-namespace: false
    emit-new-cookie: false
    accept-legacy-cookie: true
~~~

This is an illustrative application configuration, not standard Spring Boot properties. Feature flags should be centrally managed with safe defaults.

A cutover sequence:

1. Deploy bridge code with old/new reading and old writing.
2. Confirm all nodes are running the bridge.
3. Drain old nodes and confirm the load balancer no longer routes to them.
4. Enable writing to the new namespace.
5. Enable emitting the new cookie per policy.
6. Monitor lookup misses, migration success, save failures, and cookie adoption.
7. Keep the old reader active.
8. After maximum old session lifetime and the rollback window pass, clean up old data.
9. Remove legacy reading code only in a subsequent release.

Do not flip multiple flags simultaneously without understanding their impact. Enabling the new writer before all nodes are compatible is a common cause of per-node session loss.

## 17. Rollback Must Account for Both Data and Cookies

Rolling back a binary does not automatically restore Redis/JDBC data or cookies already received by browsers.

| Current State | Safe to Roll Back to V1? | Conditions |
|---|---|---|
| V2 reads new format only, has not written yet | Usually yes | V1 still reads the old source |
| V2 dual-reads, still writes old source | Possible | Old cookies are still issued and old repository is intact |
| V2 has written to new namespace | Not directly | V1 needs a bridge or data must be reverse-migrated |
| Browser holds only the new cookie | No | V1 must read the new cookie or old cookie must be restored |
| JDBC schema dropped old columns/tables | No | Compatible schema must be restored first |
| New serializer wrote payloads V1 cannot read | No | Needs reader bridge or payload conversion |
| Both old and new cookies exist | Possible | V1 still receives the old cookie and ID points to data it understands |

Before cutover, write a concrete rollback runbook:

- Binary rollback target.
- Repository namespace/table that binary reads.
- Cookie name that its resolver accepts.
- Serializer/format that binary reads.
- Whether new data has been written.
- How to migrate new data back to the old store if needed.
- Conditions requiring session invalidation and re-login.
- Who owns the rollback decision.

If new sessions are incompatible with V1, a safe rollback may mean restoring the bridge release, or invalidating unreadable sessions and requiring re-authentication. Never pretend to preserve sessions when data cannot be safely restored.

## 18. Preserving Lifetimes and Session Policies

Migration must never unintentionally extend sessions. When copying a session, preserve:

- Creation time.
- Last accessed time.
- Max inactive interval.
- Remaining TTL.
- Absolute expiration if used by the application.
- `SecurityContext` and required details.
- Invalidated or expired state.

If migration occurs while the user is active, `lastAccessedTime` may be updated concurrently. Define a policy for which snapshot wins and prevent migration from overwriting a newer change.

Do not set the new TTL to the full `maxInactiveInterval` when the session has already lived part of its lifetime. Calculate remaining TTL using metadata and controlled clocks. If an old key has no TTL due to corrupted data or legacy configuration, do not assign an infinite TTL; handle it per an approved policy.

## 19. Session Attributes and SecurityContext

Do not migrate metadata alone. Attributes may include:
- Locale, theme, or UI preferences.
- Cart IDs or workflow state.
- Principal and `SecurityContext`.
- OAuth2 authorization requests or integration-specific login state.
- Data added by framework libraries.

Inventory attribute names and types. For payloads with custom classes, check compatibility across old/new artifacts. If a class was removed or moved to another package, you may need a conversion DTO or forced re-authentication.

Never migrate a broken or unverifiable `SecurityContext` and continue granting access. If principal/authorities cannot be read reliably, invalidate the session and require re-login per policy.

Do not store large business entities merely for migration convenience. Sessions should hold small, stable, migratable data.

## 20. Observing Migration Without Exposing Session IDs

Metrics should use low-cardinality dimensions:

~~~text
spring_session_migration_total{
  source="legacy",
  target="v2",
  outcome="success"
}

spring_session_migration_duration_seconds_bucket{
  source="legacy",
  target="v2",
  outcome="success",
  le="0.5"
}
~~~

Measurements to track:
- Sessions read from the old namespace.
- Sessions read from the new namespace.
- Successful/failed lazy migrations.
- Partial dual-writes.
- Lookup misses.
- Serialization errors.
- Old/new cookies received, counted without logging values.
- Remaining TTL distribution.
- Rate of sessions forced to re-authenticate.

Never use session IDs, user IDs, cookie values, or raw keys as metric labels. Logs may record `traceId`/`requestId`, migration phase, source/target, outcome, duration, and application version. If a fingerprint is needed, use a key-managed HMAC with short retention and keep it out of metrics.

## 21. Testing Before Cutover

Use session fixtures from the previous release. Fixtures should include:
- Metadata-only sessions.
- Sessions with application attributes.
- Sessions with `SecurityContext`/principal.
- Sessions close to TTL expiration.
- Expired sessions.
- Sessions with nested collections/objects.
- Sessions with old serialization payloads.
- Requests carrying both old and new cookies in test cases.

Testing matrix:

| Writer | Reader | Outcome to Confirm |
|---|---|---|
| V1 | V1 | Old baseline |
| V1 | V2 bridge | Reads old sessions cleanly |
| V2 bridge | V1 | V1 reads cleanly while V2 still writes old format |
| V2 writer | V2 | Reads new format accurately |
| V2 writer | V1 rollback | Passes only if compatibility is proven |
| Old cookie | V2 resolver | Resolver falls back properly |
| New cookie | V2 resolver | Resolver prefers new cookie |
| Old + new cookies | V2 resolver | Deterministic precedence rule |
| Logout | Both versions | Session revoked and cookies handled properly |
| Expired session | V2 migration | Expired sessions are not migrated |

Test against real Redis/JDBC with production-like namespaces/schemas. Mock repositories do not uncover all key layout, TTL, or transaction issues.

## 22. Testing Cookie Migration

If changing the cookie name, verify:
- Browsers can send the old cookie.
- The bridge resolver reads the old cookie.
- The resolver prefers the new cookie when both are present.
- Responses issue the new cookie with accurate `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`.
- During mixed rollout, the old cookie is not deleted while V1 nodes still need it.
- Once cutover completes, responses expire the old cookie with the matching scope.
- An expired old cookie does not recreate a session.
- The new cookie references a session in the repository under the right namespace.

Never log cookie values in tests. Use synthetic markers in test harnesses and verify redaction.

## 23. Testing Redis/JDBC Migration

With Redis:
- Verify old and new key prefixes/namespaces.
- Check all auxiliary keys used by the repository version.
- Preserve TTL and expiration semantics.
- Test keyspace notifications/listeners if relying on events.
- Test races when two requests migrate concurrently.
- Test storage restarts and partial copies.
- Ensure the old namespace is deleted only after verification.

With JDBC:
- DDL migrations run before new code needing the schema deploys.
- V1 continues accessing old tables during the bridge phase.
- Transactions moving metadata and attributes leave no partial rows.
- New indexes and constraints are ready.
- Runtime credentials hold minimal privileges.
- Rollback does not require dropping new tables.
- Old table cleanup happens only after old sessions expire and the rollback window ends.

## 24. Cutover, Reconciliation, and Cleanup

During migration, compare source and target counts:

- Total unexpired sessions in the old source.
- Total migrated sessions.
- Sessions failing serialization.
- Sessions that expired while copying.
- Sessions sharing the same ID across both namespaces.
- Which source holds a newer version of overlapping sessions.
- Remaining TTL distribution across groups.
- Requests still falling back to the old source.

Do not compare raw key counts alone. One session may span multiple keys or rows; key count does not equal session count. Use repository APIs or scripts that understand your exact version's data layout.

Cleanup in order:

1. Stop legacy writers.
2. Confirm no nodes read/write legacy outside the required bridge.
3. Wait for remaining legacy sessions to expire or complete migration.
4. Confirm the rollback window is closed.
5. Take backups or snapshots per policy.
6. Delete legacy data in bounded batches.
7. Monitor lookup errors and session misses after cleanup.
8. Remove legacy readers/configs only in a subsequent release.

Do not delete the entire old namespace the moment migration success hits 100% over a short window. Low-activity sessions, offline clients, or sessions with long absolute timeouts may still exist.

## 25. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Users logged out after cookie rename | Browsers still send old cookie, new resolver reads only new name | Dual-cookie reader in bridge |
| Sessions lost after namespace change | New repository searches only new prefix | Dual-read or data copy |
| V1 cannot see sessions created by V2 | New V2 writer enabled while V1 still running | Keep old writer during mixed phase |
| Sessions live forever after copy | TTL dropped during migration | Preserve remaining TTL |
| Sessions expire prematurely | TTL copied with wrong units or clock skew | Compute expiry from metadata/remaining TTL |
| Logout fails to clear old cookie | Wrong Path/Domain or clearing only new name | Expire each cookie with its exact scope |
| Some sessions have missing attributes | Metadata copied while auxiliary rows/keys skipped | Migrate full payload and verify |
| Dual-write produces divergent data | One target succeeded, the other timed out | Authoritative source, versioning, and reconciliation |
| Lazy migration overwrites newer updates | Two requests migrated the same stale snapshot | CAS/versioning/atomic writes |
| Rollback cannot read sessions | V2 wrote new format or new cookie | Bridge rollback or planned re-auth |
| Expiration events lost | Listener/keyspace notifications unconfigured | Check event source and cleanup |
| Cleanup deletes active sessions | Deleting by key age instead of expiration semantics | Verify remaining TTL and session state |

## 26. Migration Checklist

Before migration:
- Inventoried cookies, resolvers, namespaces, key layouts, serializers, and schemas.
- Identified Spring Session/Boot versions in use.
- Generated old session fixtures and tested reading with the new release.
- Determined maximum session lifetime and rollback window.
- Selected freeze/copy, dual-read, dual-write, or lazy migration strategy.
- Defined the authoritative repository for each phase.

During rolling deployment:
- Bridge release reads both old and new.
- Bridge writer preserves compatibility with old nodes.
- Old cookie is not deleted while V1 still needs it.
- New writer is not enabled before old nodes are drained.
- TTL, metadata, and attributes are preserved.
- Partial failures and unknown write outcomes have reconciliation.
- Cookie name, Path, Domain, and security flags are tested.
- Metrics/logs never contain session IDs or raw keys.

After cutover:
- All nodes use the new configuration.
- Old reader remains active while legacy sessions are valid.
- Lookup misses, serialization errors, migration rates, and TTLs are monitored.
- Rollback target is verified.
- Legacy data is deleted only after old sessions expire and the rollback window ends.
- Legacy readers/configs are removed only in a subsequent release.

Changing the cookie name, repository namespace, and key format are three distinct migrations. Cookie name determines which name browsers use to send the ID; namespace/key format determines where the repository stores and looks up data; serializer determines whether payloads can be read. Separate the changes, deploy a bridge reader first, keep writers compatible during mixed rollout, preserve remaining TTL and metadata, and only then cut over and clean up. Rollback planning must cover binaries, browser cookies, and written data. Remove legacy formats only after old sessions are no longer valid and the rollback window has closed.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — CookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieSerializer.html)
- [Spring Session — HttpSessionIdResolver API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/HttpSessionIdResolver.html)
- [Spring Boot — Database Initialization and Migration](https://docs.spring.io/spring-boot/how-to/data-initialization.html)
- [Flyway — Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Redis — EXPIRE and PTTL](https://redis.io/docs/latest/commands/pttl/)
