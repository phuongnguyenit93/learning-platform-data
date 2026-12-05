# Switching Basic Repositories, Indexed Repositories, or Storage Backends

Spring Session separates the `HttpSession` API from where data is stored via `SessionRepository`. Thanks to this abstraction, an application can swap the session storage implementation while controllers and services continue working with `HttpSession`. However, changing repositories is not always just swapping a dependency or property. Basic repositories, indexed repositories, and Redis/JDBC backends can differ in lookup capabilities, key/table structures, serializers, TTLs, events, and how attributes are stored.

When upgrading or migrating, distinguish between two types of changes:

- **Changing repository capabilities:** for example, moving from a basic `SessionRepository` to `FindByIndexNameSessionRepository` to look up sessions by principal.
- **Changing the storage backend:** for example, moving from Redis to JDBC or vice versa. This is a backend change and usually entails migrating data, schemas, serializers, expiration, and operations.

A session ID carried in a cookie is merely an identifier. Session data and indexes live in the repository. If you switch to a new store that does not yet hold the corresponding records, requests carrying old cookies will not find the session and users will need to log in again or have their data migrated via a controlled migration workflow.

## 1. Understanding Spring Session Abstractions

Core APIs:

- `Session` represents a session, including ID, creation time, last accessed time, max inactive interval, and attributes.
- `SessionRepository` provides `createSession`, `save`, `findById`, and `deleteById`.
- `FindByIndexNameSessionRepository` extends the repository to look up sessions by an index name and index value, typically the principal name.
- Concrete implementations store sessions in Redis, JDBC, or an application-built store.

`SessionRepository` is sufficient when the application only needs to work with a known session ID. `FindByIndexNameSessionRepository` is useful when you need to find all sessions tied to a principal, such as a logged-in devices management page or concurrent session limits.

Relationship diagram:

~~~mermaid
classDiagram
    class SessionRepository {
      +createSession()
      +save(session)
      +findById(id)
      +deleteById(id)
    }
    class FindByIndexNameSessionRepository {
      +findByIndexNameAndIndexValue(name, value)
      +findByPrincipalName(principalName)
    }
    class RedisRepository
    class JdbcRepository
    SessionRepository <|-- FindByIndexNameSessionRepository
    FindByIndexNameSessionRepository <|.. RedisRepository
    FindByIndexNameSessionRepository <|.. JdbcRepository
~~~

The diagram illustrates conceptual relationships only. Class names, packages, generic types, and which interfaces a concrete implementation supports depend on the Spring Session version in use. Check your project dependency's API before changing bean types or imports.

## 2. How Do Basic and Indexed Repositories Differ?

A basic repository knows how to store and look up a session by ID. It does not necessarily support reverse querying from a principal to session IDs.

An indexed repository maintains additional lookup metadata, such as mapping principal names to sessions. This enables the application to find a user's sessions without knowing each session ID in advance.

| Need | Basic Repository | Indexed Repository |
| --- | --- | --- |
| Load session from cookie/session ID | Yes | Yes |
| Save and update attributes | Yes | Yes |
| Delete session by ID | Yes | Yes |
| Find all sessions by principal | Not guaranteed | Yes via index API |
| Manage multiple logged-in devices | Must build extra data yourself | Can use principal index |
| Limit user's session count | Must track lookups yourself | Can look up via index and apply policy |

An index does not replace the session record. It is auxiliary metadata for locating sessions. If an index is missing or stale, `findById` may still work while principal lookups return incomplete results or stale IDs.

Do not choose an indexed repository merely because its implementation name includes `Indexed`. Identify the actual functionality the application requires, the supported index types, and the cost of maintaining indexes.

## 3. When Should You Switch to an Indexed Repository?

Common use cases:

- Displaying a user's active devices or sessions list.
- Signing out a specific session from an account management page.
- Signing out all devices after a password change or suspected credential compromise.
- Limiting concurrent sessions per principal.
- Revoking a user's sessions when an account is locked.
- Monitoring active session counts per principal.

If the application only receives a session ID from a cookie and loads that session, a basic repository may suffice. Indexes increase storage and metadata update costs, so avoid adding indexes if there is no reverse-lookup use case.

## 4. Principal Lookup API

Spring Session defines a standard index name for principals:

~~~java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

class ActiveSessionQuery {

    private final FindByIndexNameSessionRepository<? extends Session>
            sessionRepository;

    ActiveSessionQuery(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.sessionRepository = repository;
    }

    Map<String, ? extends Session> findSessions(String principalName) {
        return sessionRepository.findByPrincipalName(principalName);
    }
}
~~~

This snippet illustrates the API shape. Generic types and bean injection behavior depend on the repository implementation/version. If the application only injects `SessionRepository`, you cannot safely call principal lookup methods through arbitrary casting.

The `principalName` value must come from an authenticated identity and be consistently normalized. Never accept an arbitrary username from a request and return that user's sessions unless the caller holds the corresponding administrative privilege.

Principal index lookup also does not automatically verify permissions on each session. Before revoking or displaying details, the application must check authorization and tenant scope.

## 5. How Is the Principal Index Created and Maintained?

An indexed repository needs to know the session's principal name. In Spring Security applications, the principal usually lives in the `SecurityContext` stored inside the session. Spring Session provides built-in mechanisms to extract the principal name from the session depending on the implementation and configuration.

Factors to keep consistent:

- The principal name must remain stable across logins.
- Case normalization must be consistent.
- If usernames can collide across tenants, use an unambiguous principal identifier such as a global subject ID or a tenant-scoped value.
- Changing the principal name or how the resolver extracts the principal requires a plan to update indexes.
- Logout, expiration, and deletion must clean up auxiliary indexes per the implementation.

Do not store a principal index manually via an arbitrary attribute assuming the repository will index it. Use the indexing mechanism supported by the implementation and check the documentation for your exact version.

## 6. Moving from a Basic Repository to an Indexed Repository

This is a lookup capability upgrade, yet existing data does not necessarily receive the new index automatically. Answer these questions:

1. Do the old and new repositories share the same session record format?
2. Do existing sessions contain the necessary principal metadata?
3. Is the index created on the next session save, or is a backfill needed?
4. Is there a public API to rebuild indexes?
5. If an old session's principal cannot be determined, is the policy to keep the session unindexed or require re-login?

Do not assume switching the bean from basic to indexed will automatically scan all existing sessions and build indexes. Some implementations update indexes only when a session is saved or when corresponding events occur. Idle sessions may never be backfilled before expiring.

### Transition Strategies

| Strategy | Approach | When Appropriate |
| --- | --- | --- |
| Wait for new sessions | Deploy indexed repository; indexes are created as sessions are updated or created | Incomplete indexes during transition are acceptable |
| Re-authentication | Delete/expire old sessions; users log in again to create indexed sessions | Simplicity and correctness take priority |
| Controlled backfill | Run a migration job that reads old sessions, identifies principals, and creates indexes | Supported data reading exists and sessions must be preserved |
| Temporary dual-write | Write both old and new structures under an explicit protocol | Only when minimizing downtime with consistency and reconciliation checks |

Do not write internal index keys directly without a supported contract. Key layouts can change between versions. Without a safe backfill API, re-authentication is usually less risky than manually crafting index keys.

## 7. Switching Between Basic and Indexed Redis Repositories

Spring Session Redis provides implementations with different capabilities. In supported versions, the basic repository focuses on session IDs; the indexed repository adds principal indexes and principal lookups.

Before switching:

- Check the implementation class and the interfaces it implements.
- Confirm the Redis namespace.
- Check the serializer and session hash structure.
- Check auxiliary keys, TTL, and expiration handling.
- Confirm how the principal is extracted and how indexes are updated.
- Read the migration notes of the Spring Session version you are upgrading to.

Do not assume two implementations share the entire key schema just because both store data in Redis. Even if the schema is compatible per version documentation, test against a copy of realistic data. Without a compatibility guarantee, treat it as a storage format change.

Redis repository configuration is typically managed via Spring Boot auto-configuration or Spring Session configuration annotations. Choose a single configuration path and inspect the actual repository injected into `SessionRepositoryFilter`. Never create two `SessionRepositoryFilter` beans or two competing repository beans handling requests.

## 8. Switching Between Basic and Indexed JDBC Repositories

The JDBC repository uses a table schema to store metadata and attributes. An indexed repository may require extra columns, SQL indexes, or auxiliary structures for principal lookups. Schema details vary by version.

Before migrating:

- Obtain the sample schema from the exact Spring Session version in use.
- Compare the current schema with the target schema.
- Determine the required SQL migrations and deployment order.
- Verify database indexes match query patterns.
- Check whether existing session data can be linked to principals.
- Use Flyway/Liquibase or a controlled migration workflow.

Do not alter Spring Session tables by adding arbitrary columns expecting the repository to use them automatically. Use the supported schema and migrate per version documentation. Run schema migrations before deploying new code if the new code requires the new schema; avoid letting old nodes write to a schema they do not understand.

## 9. When Should You Switch the Entire Storage Backend?

Scenarios:

- Redis to JDBC to leverage an existing relational database.
- JDBC to Redis to lower latency or offload session traffic from the business database.
- One Redis cluster to another cluster or managed Redis.
- Old database/schema to a new database/schema.
- Custom repository to a standard Spring Session implementation.

Changing backends involves more differences than changing capabilities:

| Component | What to Verify |
| --- | --- |
| Session ID | Are IDs preserved or mapped to new IDs? |
| Attributes | Are serializers and data types compatible? |
| Metadata | Are `creationTime`, `lastAccessedTime`, and `maxInactiveInterval` preserved? |
| Expiration | Do TTL and idle timeout preserve exact expiration timestamps? |
| Principal index | Are indexes recreated and updated? |
| Events | Do SessionCreated/Deleted/Expired behave equivalently? |
| Cookie/header | Does the resolver continue reading the right ID? |
| SecurityContext | Are class versions and serialization compatible? |
| Cleanup | Are expired-session cleanup jobs reconfigured? |
| HA | Are backup, replication, failover, and monitoring equivalent? |

If the items above are unverified, do not consider changing a connection string a complete migration.

## 10. Why You Should Not Assume Session Records Can Be Copied As-Is

Redis and JDBC represent data differently. A Redis repository may store sessions in hashes and auxiliary keys; a JDBC repository may split metadata and attributes across multiple rows. Serializers can also differ.

Even when both backends store the same attribute names:

- Byte serialization may differ.
- Class names or packages may have changed.
- One backend may store metadata in dedicated columns while the other stores it in a hash.
- Principal indexes may not exist at the source.
- TTL may be represented via key expiration or timestamps in metadata.
- Events and cleanup may rely on separate mechanisms.

Never copy a Redis dump directly into JDBC tables or vice versa. You need a migration tool that understands both source and target schemas, or a cutover requiring users to re-authenticate.

## 11. Cutover Choice: Preserve Sessions or Require Re-Login?

For many applications, sessions are short-lived and easily recreated via login. In such cases, a clean and safe cutover is usually:

1. Announce maintenance or deploy within an appropriate window.
2. Stop or drain requests writing sessions to the old repository.
3. Switch all instances to the new repository together or via a compatible rollout mechanism.
4. Use a new namespace/schema to avoid misreading old data.
5. Clear old cookies/identifiers if needed, or let old requests hit a session miss.
6. Require re-authentication.
7. Monitor login success, session creation, and repository errors.

The advantage is avoiding conversion of old serialized attributes or principal indexes. The drawback is that users must log in again and temporary in-session workflows may be lost. Critical business data should never exist solely in the session.

If sessions must be preserved, you need a controlled data migration plan covering remaining TTL, principals, attributes, indexes, and rollback. Never reset the entire timeout to a full duration while copying; doing so can extend sessions beyond their original security lifetime.

## 12. Migration with a Transition Period

When you cannot require all users to log in again at once, a read-through migration can be designed:

1. Requests carrying a session ID look up the session in the new repository.
2. If absent, the migration layer can check the old repository.
3. If found and verified compatible, migrate the session to the new repository.
4. Save the new session with the remaining TTL rather than resetting the idle timeout arbitrarily.
5. Delete the old record only after the new record is written and verified.

This is a custom migration architecture, not default Spring Session behavior. You must handle:

- Two concurrent requests migrating the same ID.
- Logout/deletion in the old store during migration.
- The old session expiring between read and write.
- New write succeeding while old delete fails.
- New write failing while the cookie ID is still returned.
- One node running the new version while another still uses the old repository.
- Rollback when part of the sessions has already migrated.

If implementing read-through, use migration markers/versions, idempotent operations, and appropriate locking or compare-and-set. Avoid dual-writes without distributed transactions: the two backends can drift if one write succeeds while the other fails.

## 13. Preserving TTL and Session Expiration

Sessions have an idle timeout; repositories can store `lastAccessedTime` and `maxInactiveInterval`. When migrating, calculate the remaining lifetime:

\[
remaining = maxInactiveInterval - (now - lastAccessedTime)
\]

If `remaining` is less than or equal to 0, the session has already expired and must not be migrated as a fresh session with a full lifetime.

For example:

- `maxInactiveInterval`: 30 minutes.
- `lastAccessedTime`: 12 minutes ago.
- Remaining time: approximately 18 minutes.

If migration writes the target session with a 30-minute timeout starting at copy time, the session is extended by 12 minutes beyond the original policy. This bug can widen the credential exposure window.

Calculations must use consistent clocks and account for clock skew between instances. For offline migrations, halting writes or taking a consistent snapshot prevents access timestamps from shifting while calculating TTLs.

## 14. Keep the Same Session ID or Issue a New ID?

Keeping the session ID allows browsers to continue sending the existing cookie, but is only safe when:

- Target data is migrated accurately and completely.
- The ID remains unique in the target namespace.
- There is no risk of session fixation or ID exposure.
- Old and new nodes do not interpret the ID against different stores.

Issuing a new ID can reduce risk when changing security boundaries or storage formats. However, you must issue a new cookie, map requests, and ensure the old ID is revoked.

In Spring Security, login typically applies session fixation protection to rotate the session ID after authentication. Migrating between repositories does not replace this mechanism. Never reuse an old ID if security requirements or session fixation policies require rotation.

## 15. Repository and Resolver Configurations Must Change Consistently

All instances in a cluster must agree on:

- Repository implementation.
- Backend endpoint/database/schema.
- Redis namespace or JDBC table/schema.
- Serializer and classpath.
- `FlushMode`/`SaveMode` if supported by the backend.
- Session timeout.
- `HttpSessionIdResolver` and cookie/header name.
- Principal index resolver.
- Expiration/cleanup configuration.

Never deploy one node using a new Redis repository and another node using an old JDBC repository if both receive requests with the same cookie without an explicitly designed routing/migration layer. Requests can hit any node and one node will fail to find the session.

If rolling deployment forces two versions to run in parallel, maintain data compatibility or isolate traffic/namespaces cleanly. Do not rely on sticky sessions to mask schema mismatches.

## 16. Testing Before and After Migration

A migration test must use representative data:

| Scenario | What to Verify |
| --- | --- |
| Basic session | ID and attributes are read back accurately |
| Session with `SecurityContext` | Principal and authentication state are handled properly |
| Session with many attributes | Serializers are compatible |
| Session near expiration | Remaining TTL is not extended |
| Expired session | Not migrated into a valid session |
| Principal index | Lookup by principal returns all expected sessions |
| Logout | Deletion in the new store prevents old sessions from continuing to work |
| Two concurrent requests | Do not produce two conflicting migrations |
| Redis/JDBC outage | Does not return a synthetic session or fail-open |
| Rollback | Old version can read new data or an invalidation plan is in place |
| Cookie/header | Clients continue using the right resolver or receive the new identifier |
| Expiration event | Events/cleanup work per the new implementation |

Run tests against real Redis/JDBC or Testcontainers. Mock repositories do not verify SQL schemas, Redis TTLs, index keys, serialization, or transaction behavior.

## 17. Safe Deployment Plan

A migration plan should include these phases:

### Phase 1: Assessment

- Identify the current repository and interface in use.
- Measure active session counts, attribute sizes, and TTLs.
- Identify use cases requiring a principal index.
- Inspect serializers, schemas, namespaces, and event behavior.
- Decide between a cutover requiring re-login or preserving sessions.

### Phase 2: Target Preparation

- Provision the target Redis/database/schema.
- Set up ACLs, TLS, backups, and monitoring.
- Apply schema migrations if using JDBC.
- Configure namespaces, timeouts, serializers, and indexes.
- Run contract/integration tests against the target repository.

### Phase 3: Cutover

- Drain requests or enable the tested migration layer.
- Switch configurations across all instances according to plan.
- Verify health, session lookups, saves/deletes, and principal indexes.
- Monitor login failures, session misses, repository latency, and errors.

### Phase 4: Verification and Old Store Cleanup

- Confirm no nodes are still writing to the old store.
- Reconcile session/index counts if data migration was performed.
- Retain backups per retention policy and protect old data.
- Delete the old store only after the agreed rollback window expires.

## 18. Rollback Must Account for Data Written to the New Store

Rolling back code does not automatically move data from the new repository back to the old repository. If users logged in or updated sessions in the new store, the old version may not see those changes.

Options:

- If the cutover already invalidated sessions, rollback will also require users to log in again.
- If using read-through migration, keep the old record until the rollback window ends and have a reconciliation procedure.
- If the two formats are incompatible, do not let old nodes read new data.
- Do not delete the new store before confirming rollback no longer needs that data.

Define rollback conditions, old store retention periods, handling of post-cutover sessions, and logout behavior during the transition window upfront.

## 19. Common Errors

| Symptom | Possible Cause | Resolution Direction |
| --- | --- | --- |
| Principal lookup API returns empty | Basic repository does not support indexes or old sessions lack indexes | Use indexed repository and plan backfill/re-auth |
| `findById` works but `findByPrincipalName` misses sessions | Index not created or stale | Check principal resolver and index lifecycle |
| Users logged out after switching repositories | New store lacks old session IDs | Data migration or cutover requiring re-login |
| Session deserialization error | Incompatible serializer/classpath | Convert DTOs or perform planned invalidation |
| Sessions extended after migration | TTL reset instead of preserving remaining time | Compute remaining lifetime from `lastAccessedTime` |
| Logged out in new repository but old session persists | Unsynchronized dual-write/delete | Revoke in both places or use migration markers/tombstones |
| Some nodes read fine, others fail | Divergent repository/namespace/schema configs | Synchronize configs before opening traffic |
| Slow JDBC principal queries | Missing SQL indexes or unsuitable query | Check schema/indexes and query plan |
| Principal index leaks across tenants | Principal name not unique or wrong resolver | Use subject/tenant-qualified keys and verify authorization |

## 20. Upgrade and Migration Checklist

- [ ] Determine whether the application needs basic `SessionRepository` or `FindByIndexNameSessionRepository`.
- [ ] Verify which interfaces and indexes the actual implementation supports.
- [ ] Check how the principal name is extracted, normalized, and stored.
- [ ] Determine whether old sessions have indexes or require backfill/re-authentication.
- [ ] Check the Redis key schema or JDBC tables/schema for the exact version.
- [ ] Verify serializers, DTOs, `SecurityContext`, and the classpath.
- [ ] Plan whether to preserve sessions or require users to log in again.
- [ ] If migrating data, preserve remaining TTL and handle races/logout.
- [ ] Synchronize repository, namespace, resolver, timeout, and cleanup across all nodes.
- [ ] Test find/save/delete, principal index, expiration, failover, and rollback.
- [ ] Keep backups of the old store and delete only after the rollback window closes.
- [ ] Monitor session misses, login failures, repository latency, and index consistency.

Switching from a basic repository to an indexed repository primarily adds lookup capabilities and index data; switching from Redis to JDBC or vice versa also changes schemas, serializers, TTLs, and operations. Spring Session provides the abstraction so applications use `HttpSession` consistently, yet it does not automatically migrate every session record or principal index across implementations. Inspect the repository contract, select an appropriate cutover, preserve session lifetimes if migrating data, and test logout, indexes, concurrency, and rollback before moving to production.
