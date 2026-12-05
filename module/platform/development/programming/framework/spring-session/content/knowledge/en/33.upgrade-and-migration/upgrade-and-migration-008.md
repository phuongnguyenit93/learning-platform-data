# Hazelcast, MongoDB Extensions, and Changing the Persistence Unit

Spring Session separates the session management API from the data storage layer. Servlet applications continue using `HttpSession`; WebFlux applications use `WebSession`. The underlying implementation can use Redis, JDBC, or an extension repository such as Hazelcast or MongoDB. Thanks to this boundary, an application can change its session store without rewriting all controllers and business logic.

However, changing repositories is more than swapping a dependency. Each store differs in data model, serialization, TTL, indexing, consistency, fault tolerance, and configuration. When multiple nodes serve requests, every node must share compatible configuration and see the same session data. When switching stores, you need a plan for data migration, handling old session IDs, tracking in-flight requests, and rollback.

In this lesson, "persistence unit" refers to the combination of repository, backend, schema/namespace, serializer, and expiration policy used to persist sessions. This is the Spring Session persistence boundary, not a JPA persistence unit.

## Objectives

After this lesson, you will be able to:

- Distinguish the Spring Session API from per-datastore implementations.
- Choose Hazelcast or MongoDB based on workload characteristics and operational requirements.
- Configure extensions, clusters, serialization, collections, and TTL according to your exact version.
- Recognize differences between official Spring Session modules and community extensions.
- Prevent auto-configuration from selecting the wrong repository when multiple implementations are on the classpath.
- Plan a migration from Redis/JDBC to Hazelcast or MongoDB without unexpected session loss.
- Test cookies, session IDs, attributes, timeouts, logout, and multi-instance behavior after migration.

## 1. Spring Session Persistence Architecture

Applications typically interact with sessions through the Servlet API or WebFlux API. A filter or `WebSessionManager` delegates those operations to the configured repository:

~~~mermaid
flowchart TD
    A[Controller / Spring Security] --> B{Web stack}
    B -->|Servlet| C[SessionRepositoryFilter]
    B -->|WebFlux| D[WebSessionManager]
    C --> E[SessionRepository]
    D --> F[ReactiveSessionRepository]
    E --> G{Store implementation}
    F --> G
    G --> H[Redis]
    G --> I[JDBC]
    G --> J[Hazelcast]
    G --> K[MongoDB]
~~~

Each layer has distinct responsibilities:

| Layer | Responsibility |
|---|---|
| `HttpSession` / `WebSession` | API used by the application to read and update session attributes |
| `SessionRepository` / `ReactiveSessionRepository` | Contract for creating, finding, saving, and deleting sessions |
| Repository implementation | Maps sessions onto Redis, JDBC, Hazelcast, or MongoDB structures |
| Backend | Manages partitioning, replication, durability, indexes, and expiry |
| Cookie resolver/serializer | Exchanges session IDs between client and server |

Spring Session keeps the session model intact at the application layer, yet does not guarantee data is automatically transferred from an old repository to a new repository. Cookies usually carry only the session ID; if the new backend does not yet contain a record for that ID, requests will not restore the old session.

## 2. Official Modules, Community Extensions, and Version Compatibility

Do not assume every integration is released and maintained in the same repository. Spring Session documentation currently lists Hazelcast and MongoDB under community extensions. Spring Boot also changes auto-configuration coverage across release lines.

An example of differences across versions:

| Platform | Documented Auto-Configuration |
|---|---|
| Spring Boot 4.2 | Servlet: Redis and JDBC; WebFlux: Redis |
| Spring Boot 3.4 | Servlet: Redis, JDBC, Hazelcast, and MongoDB; WebFlux: Redis and MongoDB |
| Older Boot lines | Store coverage and precedence depend on the exact version |

Therefore, do not copy Boot 3.x auto-configuration into Boot 4.x. Before upgrading or adding an extension, check:

- Spring Boot, Spring Framework, and Spring Session versions.
- Java baseline of the release in use.
- Hazelcast or MongoDB Java driver version.
- Current artifact coordinates and package namespaces of the extension.
- Whether the extension provides a Servlet repository, reactive repository, or both.
- Whether the extension has its own starter/auto-configuration or requires manual configuration.

In newer Spring Boot versions, Redis/JDBC have official starters; Hazelcast and MongoDB require checking their respective extensions. Do not place two implementations on the classpath and leave repository selection to auto-configuration. When multiple implementations are present, configure explicitly or keep only the needed dependency.

## 3. When Should You Consider Hazelcast?

Hazelcast is an in-memory distributed data platform. The Spring Session Hazelcast integration uses an `IMap` to store sessions in the cluster. Member applications or clients connecting to the same cluster can read sessions created by other nodes.

Hazelcast is suitable when:

- Low-latency session access across a cluster is needed.
- Infrastructure already operates Hazelcast for distributed data or caching.
- You want data partitioning and configurable backup replica counts across the cluster.
- Operations teams understand Hazelcast membership, split-brain, partition backups, and serialization.

Hazelcast does not automatically imply durable storage. An in-memory `IMap` configuration can lose data if the entire cluster shuts down or if persistence is not configured and supported by the version/edition in use. Clearly define fault-tolerance requirements: losing one member, losing multiple members, losing the entire cluster, or restarting all infrastructure.

### 3.1. Adding Hazelcast Spring Session

With the current Hazelcast extension, dependencies look like:

~~~kotlin
dependencies {
    implementation("com.hazelcast.spring:hazelcast-spring-session:<compatible-version>")
    implementation("com.hazelcast:hazelcast:<compatible-version>")
}
~~~

Replace placeholders with compatible versions from the Hazelcast Spring Session release matrix. Do not pick the latest version of each artifact independently if they have not been tested together.

Basic Servlet configuration using annotations:

~~~java
@Configuration
@EnableHazelcastHttpSession
class HazelcastSessionConfiguration {
}
~~~

The extension needs a Hazelcast instance or client configured to connect to the cluster. Example embedded instance configuration:

~~~java
@Bean
HazelcastInstance hazelcastInstance() {
    Config config = new Config();

    config.getMapConfig(
            HazelcastIndexedSessionRepository.DEFAULT_SESSION_MAP_NAME)
        .addIndexConfig(new IndexConfig(
                IndexType.HASH,
                HazelcastIndexedSessionRepository.PRINCIPAL_NAME_ATTRIBUTE));

    HazelcastSessionConfiguration.applySerializationConfig(config);

    return Hazelcast.newHazelcastInstance(config);
}
~~~

This example illustrates the Hazelcast 4.x extension API. Class imports and specific settings must match your exact version. Add the principal index only if the application needs to query sessions by user; indexes increase write overhead and metadata footprint.

In a client/server architecture, application nodes typically use a Hazelcast client to connect to the cluster instead of spawning embedded members. This decouples application lifecycles from the data cluster lifecycle. If running embedded members, configure discovery, networking, cluster name, security, and partition backups consistently.

### 3.2. Hazelcast Serialization and Classpath

Sessions may contain principals, `SecurityContext`, business attributes, and application-defined objects. Objects must be serialized and deserialized compatibly across members and clients.

Notes:

- Prefer storing strings, numbers, booleans, UUIDs, and small DTOs with stable schemas.
- Avoid storing large JPA entities, lazy proxies, connections, or non-serializable objects.
- Configure serialization per the extension; for example, Hazelcast 4.x provides `HazelcastSessionConfiguration.applySerializationConfig(config)`.
- In client/server deployments, check the extension's classpath/code deployment requirements on cluster members.
- Rolling deployments must ensure sessions written by the old version remain readable by the new version and vice versa while both coexist.

Do not only test that an application can write a session. Test that another node can read the same session and deserialize all required attributes.

### 3.3. TTL, Backups, and Partitioning

Sessions must expire according to the inactivity timeout. With Hazelcast, verify how the extension maps Spring Session's timeout to map TTL/expiration. Do not assume an `IMap`'s default TTL configuration automatically matches session policy.

Check:

- Entry TTL and the session's max inactive interval.
- Partition backup count and resilience when a member leaves the cluster.
- Eviction policies that might drop active sessions under memory pressure.
- Split-brain and merge policies that can cause conflicts when two sides update the same session.
- Memory limits, heap/off-heap sizing, serialization cost, and network latency.

For authentication sessions, losing a session forces users to log in again; restoring the wrong session or conflicting data can pose security risks. Choose consistency/backup policies based on the impact of data loss, not throughput alone.

## 4. When Should You Consider MongoDB?

MongoDB is a document database. The Spring Session MongoDB extension stores sessions as documents using Spring Data MongoDB. It fits well when an organization already operates MongoDB, wants sessions to share the database service, and needs document-structured session storage.

MongoDB can be suitable when:

- Persistence on a database with replica sets and backups is needed.
- Infrastructure already has MongoDB operations, monitoring, and backup procedures.
- You want to use TTL indexes to purge expired documents.
- You want to manage sessions on the same document platform while isolating databases/collections and access privileges.

Sessions are frequently accessed and short-lived. Do not choose MongoDB solely because the application already uses MongoDB if session workloads would impact business workloads or cause resource contention. Use a separate database/collection, restricted permissions, and dedicated capacity.

### 4.1. Current MongoDB Dependency and API

The current MongoDB extension has Maven coordinates of the form:

~~~xml
<dependency>
    <groupId>org.mongodb</groupId>
    <artifactId>mongodb-spring-session</artifactId>
    <version>${mongodb.spring.session.version}</version>
</dependency>
~~~

Manage the version with a property or dependency management verified against your Spring Boot/Spring Session versions. The newer extension changed its package namespace from `org.springframework.session.data.mongo` to `org.mongodb.spring.session`. The Jackson 2 converter is deprecated in the new extension, and a converter for Jackson 3 is available.

Older projects may still use the `org.springframework.session:spring-session-data-mongodb` artifact and old packages. Do not mix the two artifact generations or import old classes with the new dependency. When upgrading, update packages, converters, and configuration per the MongoDB extension migration guide.

### 4.2. MongoDB Configuration

An illustrative Servlet configuration using the extension's annotation:

~~~java
@Configuration
@EnableMongoHttpSession
class MongoSessionConfiguration {
}
~~~

Annotation names and package imports must be verified in the release in use. Configuration must provide MongoDB operations/templates and an appropriate database; Spring Boot can auto-configure the client/template when the Spring Data MongoDB starter and a valid URI are present.

Example connection configuration:

~~~yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
~~~

Never hardcode usernames/passwords directly into committed configuration files. Use a secret manager or environment variables. Use a dedicated session database/collection when independent permissions, retention, and capacity are needed.

### 4.3. Documents, Indexes, and Expiration

The MongoDB extension stores sessions in documents. Exact fields and layouts depend on version/converter, yet generally represent:

- Session ID.
- Creation and last accessed timestamps.
- Inactivity interval or expiration timestamp.
- Principal/index data if supported by the repository.
- Session attributes.

A TTL index can automatically remove documents once the expiry field passes the expiration timestamp. The TTL monitor runs in the background, so deletion does not necessarily occur at the exact millisecond of expiration. The repository must still enforce expiration semantics on read; never treat the temporary presence of an expired document as proof that a session is still valid.

Verify:

- The TTL index is created on the right field and collection.
- Expiry updates when valid requests refresh the session.
- TTL cleanup does not accidentally delete active sessions due to timezone or data-type mismatches.
- Principal/lookup indexes are created only when required by use cases.
- Session document sizes stay well below MongoDB's document size limit.

Avoid storing large objects or unnecessary binary blobs in the session. Sessions should hold minimal identifiers and UI state; long-lived business data belongs in business collections.

### 4.4. Read/Write Consistency and Replica Sets

With multiple application nodes, all must connect to the same MongoDB deployment and database/collection. Choose write concern, read preference, and topology so a subsequent request does not read stale session data after the previous request succeeded in writing.

For authentication data, avoid read preferences that can return stale data if the application requires read-after-write. Test behavior during primary failover, retryable writes, timeouts, and network partitions.

The TTL index only handles cleanup. It does not replace backups, replica sets, write concern, or failover testing.

## 5. Comparing Hazelcast and MongoDB

| Criterion | Hazelcast | MongoDB |
|---|---|---|
| Data model | Distributed `IMap` in cluster | Documents in a collection |
| Access characteristics | Typically low-latency, in-memory data | Database access, depends on indexes and topology |
| Durability | Requires backup/persistence config; default in-memory is not durable database storage | Provides persistence, replication, and backups per MongoDB config |
| Expiry | Map TTL/expiration and repository semantics | Expiry field and TTL index |
| Scaling | Partitioning/backups across Hazelcast members | Sharding/replica sets depending on workload and deployment |
| Operations | Cluster membership, split-brain, memory, and serialization | Replica sets, indexes, write concern, connection pools, and storage |
| Integration | Hazelcast Spring Session extension | MongoDB Spring Session extension |
| Migration risks | Map names, serialization, and packages/versions | Collections/schemas, converters, indexes, and BSON representation |

No single backend is best for every application. Choose based on durability, latency, query/index needs, operational cost, team expertise, and user tolerance for re-authentication during incidents.

## 6. Selecting the Right Repository When Multiple Dependencies Exist

An application can inadvertently pull multiple session stores onto the classpath via transitive starters. As a result, Boot may select a different repository than expected or multiple beans may compete.

Before running in production:

1. Inspect the dependency tree to see which implementations are present.
2. Read the auto-configuration docs for your exact Spring Boot version.
3. If Boot supports a store type property for your backend, configure it explicitly.
4. If the extension requires manual configuration, use the extension's exact annotations/configs and avoid creating a second repository.
5. Start the application and confirm exactly one repository is used by the filter/session manager.
6. Test an actual request round-trip and confirm which backend receives the data.

Do not check only that the context starts up. An application can boot with a valid repository that is not the backend the operations team is monitoring.

## 7. What Does Changing the Persistence Unit Affect?

At the application layer, code can continue calling:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartReference", cartId);
~~~

Yet when switching backends, the following can change:

- Artifacts and repository implementations.
- Annotations or Boot auto-configuration.
- Redis namespace, JDBC schema, Hazelcast map name, or Mongo collection.
- Serializers and attribute formats.
- TTLs, cleanup, and indexes.
- Events emitted when sessions are created, expired, or deleted.
- How sessions are queried by principal.
- Consistency and durability when nodes/backends fail.

Cookies do not transfer data automatically. Keeping the cookie name and session ID while pointing to an empty new backend causes requests to carry an ID the new repository cannot find. Changing the cookie name causes browsers to create new sessions even if data was copied.

Therefore, switching backends is a data and behavior migration, not merely swapping a connection string.

## 8. Migration Strategies

There are three common strategies:

| Strategy | Approach | When Appropriate |
|---|---|---|
| Controlled re-login | Switch to new store, invalidate/expire old cookies, require re-login | Sessions are regenerable; simplicity and safety take priority |
| Backfill then cutover | Copy active sessions to the new store before shifting traffic | Sessions must be preserved and writes can pause/throttle during migration |
| Controlled dual-read or dual-write | Read primary, fall back/migrate or dual-write for a short window | Large systems needing minimal downtime, with clear consistency and rollback mechanisms |

Do not implement arbitrary dual-writes in controllers. Two repositories do not share a distributed transaction; a write can succeed in store A while failing in store B. Decide which source is authoritative and how data divergence is repaired.

### 8.1. Controlled Re-Login

This is usually the lowest-risk approach when sessions hold only temporary state:

1. Announce the transition window.
2. Pick the cutover point and pause incoming requests as needed.
3. Switch applications to the new repository.
4. Change or expire cookies per plan so browsers stop sending old IDs.
5. Verify login creates new sessions in the new backend.
6. Monitor authentication errors and support users logging back in.

Do not delete the old store immediately. Keep snapshots/backups per retention policy for investigation or rollback, while preventing the new application from accidentally reading old data.

### 8.2. Backfilling Active Sessions

If sessions must be preserved:

1. Create a source snapshot at a defined checkpoint.
2. Temporarily throttle or pause session-updating requests, or enable change capture during copying.
3. Read sessions via the repository API or an adapter that understands the source schema.
4. Filter out sessions already expired relative to current time.
5. Transfer ID, creation time, last accessed time, max inactive interval, and attributes.
6. Transfer principal indexes and required metadata.
7. Convert serialization into the format readable by the target repository.
8. Write to the target repository and verify counts and integrity.
9. Catch up on changes that occurred after the snapshot.
10. Switch traffic and test cookie round-trips.

Never copy raw Redis bytes into MongoDB or raw MongoDB BSON into Hazelcast expecting the new repository to understand them. Data uses store-specific serializers, wrappers, field names, and index structures.

### 8.3. Dual-Read/Dual-Write

In zero-downtime migrations, an intermediate adapter can be used:

- Initial phase: old store is primary; additionally write to the new store.
- Backfill: copy currently active sessions.
- Catch-up: process updates/deletes since the snapshot.
- Shadow read phase: read the new store in shadow mode and compare results without using shadow results to authenticate users.
- Cutover: switch primary reads to the new store; continue writing per the chosen policy.
- Stabilize: monitor miss rates, serialization errors, TTLs, and data drift.
- Retire: decommission the old store only after the defined rollback window.

If logout/invalidation happens during migration, deletion events must propagate to both stores. Dual-writing only on save while skipping delete/expire can allow revoked sessions to reappear on fallback or rollback.

## 9. Keeping Cookies and Session IDs Compatible

If browsers should continue sending existing cookies:

- Keep cookie name, Domain, Path, Secure, HttpOnly, and SameSite compatible.
- Keep a session ID format readable by the target resolver.
- Transfer session IDs along with attributes and expiry.
- Ensure all cutover nodes read the same new store.
- Never run old nodes reading the old store alongside new nodes reading the new store for the same cookie without a migration bridge.

If IDs or serializers cannot be transferred safely, expiring the old cookie and requiring re-login is cleaner. Do not rename cookies to hide migration bugs; know which clients still send old cookies and when they will be retired.

## 10. Serialization and Schema Changes

Session attributes may contain Java objects, principals, `SecurityContext`, or DTOs. Changing backends often entails changing serializers:

- Java serialization can depend on class names, packages, and `serialVersionUID`.
- JSON depends on type metadata, naming strategies, and Jackson modules.
- BSON has its own mappings for MongoDB data types.
- Hazelcast has its own serializers and cluster class-deployment requirements.

Recommendations:

- Store only small, stable attributes needed across requests.
- Prefer versioned DTOs or primitives/strings/UUIDs.
- Never store persistence entities with lazy associations.
- Provide explicit converter/migration versions.
- Test reading sessions written by the old version using the new version.
- If an attribute cannot be converted safely, drop that attribute or require re-authentication per policy.

With the current MongoDB extension, check Jackson 2/Jackson 3 converters per version. With the current Hazelcast extension, use the extension's serialization configuration and ensure cluster members can decode the corresponding objects.

## 11. TTLs, Indexes, and Session Events When Switching Stores

Each backend has its own expiry mechanics:

| Backend | What to Verify |
|---|---|
| Hazelcast | Entry TTL/max-idle, eviction, backup maps, and cleanup |
| MongoDB | Expiry field, TTL index, BSON date types, and TTL monitor |
| Redis | Key TTL, related metadata/indexes, and expiration events |
| JDBC | Expiry column, cleanup job, and session table indexes |

Do not transfer a timeout number while ignoring semantics. For example, MongoDB TTL indexes purge documents in background sweeps; Hazelcast entry expiration can rely on TTL/max-idle; JDBC can rely on a cleanup job. Repositories must reject expired sessions even before the backend physically deletes them.

Session events can differ across implementations. If the application relies on events to update active-session lists, concurrency control, or auditing, verify which events the extension emits and when. Never assume every repository emits the exact same events at the exact same timing.

During migration, handle creates, updates, deletes, expirations, and ID rotation. Copying only current records without rebuilding auxiliary indexes/events can break "logout all sessions", principal queries, or active-session dashboards.

## 12. Testing Before and After Cutover

Test at the HTTP layer rather than only checking repository beans:

1. Request A creates a session and stores a test attribute.
2. Capture the session cookie from the response.
3. Request B sends the cookie to another node and reads the attribute back.
4. Update the attribute, finish the response, and verify Request C reads the new value.
5. Verify last access time and inactivity timeout.
6. Logout/invalidate and verify the old ID does not restore the session.
7. Send a request with an expired session.
8. Restart an application node and verify sessions remain usable.
9. For Hazelcast, remove a member in a test scenario and test backup/failover.
10. For MongoDB, test primary failover, TTL indexes, and connection failures.
11. For migrations, replay cookies created before cutover and verify planned behavior.

Additional tests:

| Case | Expected Result |
|---|---|
| Session created on node A | Node B reads the same attributes |
| Session updated | Subsequent request sees the new value |
| Logged-out session | Old cookie does not restore the session |
| Expired session | Repository rejects the session even if not physically purged |
| Undeserializable attribute | Observable error or policy-based rejection; never authenticate on partial data |
| Temporary backend outage | Error handling follows policy, never silently creates fake sessions |
| Two implementations on classpath | Application uses only the explicitly designated repository |
| Rollback to old store | Post-cutover updates are not lost or rollback plans re-login |

## 13. Rollback and Safety Boundaries

Rollback is not simply flipping a property back to the old store. After cutover, sessions may have been created, updated, logged out, or rotated solely in the new store.

Before migrating, decide:

- Will dual-writes continue throughout the rollback window?
- Is there a reverse-sync mechanism from the new store back to the old store?
- If reverse sync fails, is a full logout acceptable?
- Are cookies/session IDs still compatible with the old store?
- Can indexes, TTLs, and event metadata be restored?

Without reliable reverse sync, rollback should include expiring cookies and requiring re-login. Avoid returning the old store to service with IDs that may have been revoked or altered after cutover.

## 14. Common Errors

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| Boot starts using Redis instead of Hazelcast | Auto-configuration picks another store due to classpath dependencies or version | Inspect dependency tree and configure the repository explicitly |
| Hazelcast cluster has session but another node cannot read it | Different cluster name, map config, serializer, or member classpath | Align configs and test cross-node serialization |
| Hazelcast loses sessions after full cluster restart | Using in-memory `IMap` only without proper durability config | Design persistence/backups or accept re-login |
| Mongo document remains after session expired | TTL monitor has not swept the document yet | Repository must check expiry; verify TTL index |
| Mongo fails to purge sessions | TTL index on wrong field/data type or not created | Verify index and BSON date field |
| Mongo sessions fail to deserialize after upgrade | Package/converter/Jackson version changed | Follow migration guide and test old data |
| Everyone logged out after store switch | New store lacks data or mismatched cookie IDs | Planned backfill/cutover or intentional cookie expiration |
| Logged out in old store yet session persists in new store | Delete events unsynchronized during dual-write | Synchronize invalidate/delete and replay events |
| Only one node loses sessions | Node uses a different backend, namespace, or serializer | Compare runtime configs across instances |
| Principal session lookup fails | Missing index or repository lacks principal index support | Create supporting index/config and test queries |

## 15. Checklist for Choosing Extensions and Changing Persistence

- [ ] Determine Servlet vs. WebFlux and the matching repository interface.
- [ ] Verify the Hazelcast/MongoDB extension is compatible with Spring Boot, Spring Session, and Java versions.
- [ ] Distinguish official modules from community extensions and old artifacts that changed namespaces.
- [ ] Include only the needed implementation on the classpath.
- [ ] Properly configure Hazelcast cluster/map/serialization or MongoDB database/collection/converter/indexes.
- [ ] Verify TTLs and cleanup per backend semantics.
- [ ] Define cookie name, Domain, Path, and session ID policies clearly.
- [ ] Choose re-login, backfill, or dual-read/write before cutover.
- [ ] Synchronize saves, deletes, expirations, and ID rotation during migration.
- [ ] Have a plan for legacy serialization/schemas.
- [ ] Test request round-trips across multiple nodes and backend failover.
- [ ] Prepare a rollback plan; if reverse sync is impossible, prepare cookie expiration and re-authentication.

## 16. References

- [Spring Session Reference and community extensions list](https://docs.spring.io/spring-session/reference/index.html)
- [Spring Boot: Spring Session auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
- [Hazelcast Spring Session extension and 3.x to 4.x migration guide](https://github.com/hazelcast/hazelcast-spring-session)
- [MongoDB Spring Session extension and package/converter migration](https://github.com/mongodb/mongo-spring-session)

Hazelcast and MongoDB expand repository options for Spring Session, yet each backend imposes its own requirements on clustering, durability, serialization, indexing, and expiry. When changing the persistence unit, clearly identify the target repository, version compatibility, cookies/session IDs, attribute data, and deletion events. If sessions must be preserved, migrate via a tested backfill/catch-up process; if data and semantic compatibility cannot be proven, expiring cookies and requiring re-login is safer than letting old session IDs point to an empty or misformatted store.
