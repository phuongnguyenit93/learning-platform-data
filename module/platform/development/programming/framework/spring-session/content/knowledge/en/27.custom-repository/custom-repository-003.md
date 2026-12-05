# Distinguishing In-Memory Creation from Persistent Store Saving

Spring Session separates the session management API from where data is stored. Servlet applications continue interacting with `HttpSession`, and Spring Session forwards those operations to a `SessionRepository`. The repository may keep sessions in a single process's memory or write them to an external data store such as Redis, JDBC, or a custom storage system.

Two things that are frequently confused are **creating a session object** and **persisting a session into a store capable of surviving request lifecycles, restarts, or multiple instances**. `createSession()` creates a session object and assigns an identifier; it does not necessarily write data to a persistent store. Saving usually occurs when the repository receives `save(session)` according to the filter lifecycle or application logic.

## 1. Session Object, Repository, and Storage Are Three Distinct Layers

A session can be viewed across three layers:

1. **Session object:** represents the state of a session, including ID, creation time, last access time, idle timeout, and attributes.
2. **SessionRepository:** the contract to create, find, save, and delete sessions. In Servlet, the imperative API is typically `SessionRepository<S extends Session>`.
3. **Storage backend:** where the repository keeps data, such as a `Map` in the JVM, Redis, JDBC tables, or a custom store.

`MapSession` is a session object implementation. `MapSessionRepository` is a repository that uses a map as storage. `JdbcIndexedSessionRepository` is a repository backed by a relational database. Two repositories may expose a similar API while differing in sharing scope, durability, latency, and operations.

| Component | Question It Answers |
|---|---|
| `MapSession` or other session implementation | What ID, metadata, and attributes does the session hold? |
| `SessionRepository` | How are sessions created, found, saved, and deleted? |
| `ConcurrentHashMap` | Does data live inside the current JVM's memory? |
| Redis/JDBC/custom store | Across which processes is data shared and recovered? |

Do not conclude a session is durable merely because `createSession()` returned a valid object or because the response issued a cookie containing the session ID.

## 2. Creating Sessions in Memory

An in-memory repository keeps data in the RAM of a single process. A simple example using `MapSessionRepository`:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSessionRepository;

@Configuration
class InMemorySessionConfiguration {

    @Bean
    MapSessionRepository sessionRepository() {
        return new MapSessionRepository(new ConcurrentHashMap<>());
    }
}
```

`MapSessionRepository` stores `MapSession` instances inside the map passed to its constructor. `ConcurrentHashMap` allows multiple threads to access the map structure safely at the level of map operations. It does not make the data durable, nor does it automatically solve every race condition when multiple requests mutate the same session object concurrently.

Example calling the repository directly to illustrate the lifecycle:

```java
import java.time.Duration;

import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;

MapSessionRepository repository =
        new MapSessionRepository(new ConcurrentHashMap<>());

MapSession session = repository.createSession();
session.setMaxInactiveInterval(Duration.ofMinutes(30));
session.setAttribute("cartId", "CART-42");

repository.save(session);

MapSession restored = repository.findById(session.getId());
String cartId = restored.getAttribute("cartId");
```

The example calls the repository directly to clarify the difference between creating an object and saving an object. In a web application, `SessionRepositoryFilter` normally coordinates saving sessions along the request lifecycle; regular controllers do not need to call the repository directly as shown in the snippet.

### 2.1. Characteristics of In-Memory Storage

- Data exists only in the heap of the running process.
- Process restarts, crashes, or redeployments wipe the map unless a separate recovery mechanism exists.
- Node A and Node B have independent maps; the same session ID does not cause data to automatically appear on the other node.
- There is no backup/restore or replication merely from using `ConcurrentHashMap`.
- Read/write latency is typically low and requires no network round trips to external storage.
- Capacity is bounded by RAM and JVM garbage collection.

In-memory storage is suited for unit tests, demos, local environments, or single-instance applications that accept losing sessions on restart. It is not the default choice for multi-instance systems that must preserve logins across deployments.

## 3. Saving to a Persistent Store

A persistent repository writes sessions to a system outside the application process's heap. For example:

- The Redis repository writes session attributes and metadata to Redis.
- The JDBC repository writes metadata and attributes to session tables.
- A custom repository can write to a document store, key-value store, another database, or an internal service.

When a process restarts, the new repository reconnects to the backend and can find unexpired sessions if the data still exists, the backend is reachable, and the serializer/schema are compatible.

"Persistent" does not mean data can never be lost under any circumstance. Actual durability depends on backend persistence configuration, replication, backups, transactions, eviction, failover, and retention policies.

| Criterion | In-Memory in One JVM | Shared Persistent Store |
|---|---|---|
| After application restart | Data in the map is lost | Readable again if backend retains data |
| Multiple instances | Each node has its own map | Nodes can access a shared store |
| Latency | Typically low | Includes network/database latency |
| Failure domain | Tied to process/host | Tied to backend and network path |
| Backup/restore | Not built-in | Can leverage backend mechanisms |
| Operations | Simple | Must manage connections, capacity, HA, and security |
| Best suited for | Tests, local dev, simple single instance | Multi-node production or preserving sessions across restarts |

## 4. Creating a Session Does Not Equal Writing to Storage

The `SessionRepository` contract defines these core operations:

```java
public interface SessionRepository<S extends Session> {
    S createSession();
    void save(S session);
    S findById(String id);
    void deleteById(String id);
}
```

This is the conceptual shape of the imperative API; verify generic types and API details against the project's Spring Session version.

- `createSession()` creates a new session object and usually assigns an ID. The repository may not have written that object to the backend yet at this point.
- `save(session)` instructs the repository to persist the current state. With a persistent backend, this is where data is written to Redis/database according to the implementation's semantics.
- `findById(id)` finds a saved and still-valid session. Expired or missing sessions are typically represented by a not-found result (`null` in the standard imperative API).
- `deleteById(id)` deletes the session by ID from the repository.

An application may create a session, modify several attributes during the request, and only save at the final stage. If the process dies before `save` completes, the latest changes may not exist in the store. Across different `FlushMode`, `SaveMode`, and repository implementations, the timing and scope of writes may vary; do not assume every `setAttribute()` call immediately triggers a durable transaction.

## 5. How Spring Session Coordinates Save in Servlet Applications

In Servlet applications, `SessionRepositoryFilter` wraps the request/response so `HttpSession` calls are mapped to Spring Session's session. The filter looks up the session by ID, lets the application manipulate attributes, and then saves changes according to the repository policy and flush mode.

High-level flow:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as SessionRepositoryFilter
    participant App as Controller / Security
    participant Repo as SessionRepository
    participant Store as In-memory or Redis/JDBC

    Browser->>Filter: Request with session cookie
    Filter->>Repo: findById(sessionId)
    Repo->>Store: Read data if needed
    Store-->>Repo: Session or not found
    Repo-->>Filter: Session
    Filter->>App: Continue request with HttpSession
    App->>App: Read/write session attributes
    App-->>Filter: End of filter chain
    Filter->>Repo: save(session) if needed
    Repo->>Store: Write session state
    Store-->>Repo: Save result
    Filter-->>Browser: Response and cookie if needed
```

With an in-memory repository, the read/write steps touch the map inside the JVM. With Redis/JDBC, the repository interacts with an external backend. The `HttpSession` API seen by controllers may look identical, but failure modes and data scope are completely different.

If `save` fails against a persistent backend, the request may fail at the end stage or at write time depending on flush mode. Do not assume a successfully sent response means the session was saved successfully. Observe repository errors and test response commit timing.

## 6. Designing a Persistent Custom Repository

When implementing `SessionRepository` yourself, clearly define the mapping from session object to storage record. A persistent repository typically must handle:

1. **ID:** generate sufficiently random, unpredictable IDs and avoid reusing them outside policy.
2. **Metadata:** store creation time, last access time, max inactive interval, and expiry time.
3. **Attributes:** serialize individual attributes or a versioned payload.
4. **Save semantics:** define insert/update, upsert, transactions, and idempotent/repeated writes.
5. **Find semantics:** never return expired sessions; deserialize data into objects of the right types.
6. **Delete semantics:** consistently delete metadata and related attributes.
7. **Concurrency:** handle two requests reading and updating the same session concurrently.
8. **Cleanup:** purge expired data without corrupting sessions currently being updated.
9. **Failure handling:** timeouts, bounded retries, serialization errors, and backend unavailability.
10. **Observability:** metrics for latency, errors, lookup misses, saves, and cleanup.

Do not simply serialize an entire `MapSession` into a single blob without a plan for versioning, expiration, concurrency, and security. Payload design must remain readable by nodes running concurrently during deployments.

## 7. Example Storage Record Model

A custom JDBC/document repository might store metadata and payload in a structure like this:

| Field | Purpose |
|---|---|
| `session_id` | Session identifier, with unique constraint/index |
| `created_at` | Creation timestamp |
| `last_accessed_at` | Last access timestamp |
| `max_inactive_seconds` | Idle timeout |
| `expires_at` | Expiration deadline for efficient querying |
| `payload` | Serialized attributes |
| `payload_version` | Schema/serializer version |
| `updated_at` | Most recent write timestamp, if needed for audit/optimistic concurrency |

`expires_at` is typically calculated from `last_accessed_at + max_inactive_interval`. However, time units, timezone, and rounding must be consistent. Use UTC for stored timestamps and avoid comparing deadlines using divergent node clocks if the database can provide consistent time.

Illustrative SQL example, not Spring Session's standard schema:

```sql
CREATE TABLE APP_SESSION (
    SESSION_ID VARCHAR(200) PRIMARY KEY,
    CREATED_AT TIMESTAMP NOT NULL,
    LAST_ACCESSED_AT TIMESTAMP NOT NULL,
    MAX_INACTIVE_SECONDS INTEGER NOT NULL,
    EXPIRES_AT TIMESTAMP NOT NULL,
    PAYLOAD_VERSION INTEGER NOT NULL,
    PAYLOAD BLOB NOT NULL
);

CREATE INDEX IDX_APP_SESSION_EXPIRES_AT
    ON APP_SESSION (EXPIRES_AT);
```

Exact binary column types depend on the database. PostgreSQL typically uses `BYTEA`; MySQL may use `BLOB`; SQL Server has `VARBINARY`. In actual implementations, apply proper schema migrations and test against the supported database dialect.

## 8. Expiration and Cleanup

Sessions have an idle timeout. When there are no requests within `maxInactiveInterval`, the session logically expires. The repository must reject expired sessions when `findById()` is called, even if physical data has not yet been deleted.

Separate these two concerns:

- **Expiration check:** ensures overdue sessions are not restored or used for authentication.
- **Cleanup:** deletes expired records/attributes to reclaim storage space.

With an in-memory map, the repository can check expiration on read and run periodic cleanup to remove stale entries. Without cleanup, the map can grow unbounded even after sessions expire. With Redis, TTL helps the backend auto-delete keys; with JDBC, scheduled cleanup and an index on the expiry column are typically needed.

Do not rely on cleanup running exactly on time to protect access. Cleanup may be delayed or fail; the repository must still check the deadline on read. Do not delete sessions using ad-hoc SQL/Redis commands that might leave behind auxiliary data or break repository index structures.

## 9. Local Memory Is Not a Multi-Node Shared Store

Suppose a load balancer distributes requests as follows:

```mermaid
flowchart TD
    C[Browser with session cookie] --> LB[Load balancer]
    LB --> A[Node A: Map in JVM A]
    LB --> B[Node B: Map in JVM B]
    A --> MA[(Map A)]
    B --> MB[(Map B)]
    MA -. Not synchronized .- MB
```

A user logs in on Node A; A stores the session in Map A and issues a cookie. The next request goes to B carrying the same session ID, but B checks Map B and finds no session. The user may be treated as unauthenticated.

Sticky sessions can route requests back to Node A most of the time, but they do not provide durability. When A restarts, scales in, crashes, or is replaced, the map is lost and the session vanishes. Sticky sessions are merely a routing strategy; they do not replace a shared session store when availability and shared data are needed.

For multi-instance production, typically choose a supported shared repository such as Redis/JDBC or a suitable backend. All nodes must share the same endpoint/schema/namespace, serializer, timeout, and cookie/session ID resolver configuration.

## 10. In-Memory Can Still Have Concurrency Bugs

`ConcurrentHashMap` protects map structural operations like `get`, `put`, and `remove`; it does not automatically make all operations on a session object atomic. If two requests fetch the same mutable session object and modify attributes concurrently, lost updates or partial state can occur.

Example:

1. Request A reads `cartCount = 1`.
2. Request B also reads `cartCount = 1`.
3. A increments to 2 and saves.
4. B increments from the old value to 2 and saves.

The final result is 2 instead of 3. The same problem can happen with a persistent backend if the repository lacks a concurrency strategy. Durability and concurrency are two separate properties.

Common strategies:

- Defensive copies on read and write so requests do not simultaneously mutate a single mutable object in the map.
- Atomic replace or controlled compute/update for a key.
- Version numbers and optimistic locking to detect updates based on stale snapshots.
- Database transactions/locking when appropriate atomicity is required.
- Moving high-concurrency business data out of the session into a dedicated store.

Do not use sessions to store balances, payment state, or data requiring strong transactions just because the repository can persist durably.

## 11. Choosing Between In-Memory and Persistent Repositories

| Need | In-Memory | Persistent/Shared Store |
|---|---|---|
| Unit testing session logic | Very suitable | Can use separate integration tests |
| Local development | Simple, few dependencies | Closer to production if backend testing is needed |
| Survive restarts without losing sessions | Cannot meet without separate snapshots | Can meet depending on backend configuration |
| Multiple instances reading/writing | Does not meet on its own | Can meet if sharing store and serializer |
| Minimum latency | Typically good | Adds network/database overhead |
| Backup/restore needed | Not built-in | Relies on backend capabilities |
| Centralized audit/retention needed | Hard to manage per process | Easier to manage via shared backend |
| Failure dependency | Few external dependencies | Backend can become a critical dependency |

Base the decision on product requirements: do users need to stay logged in after deploys, how many instances run, do sessions need to be shared across nodes, what is the impact of backend downtime, and what is the operational budget?

## 12. Failure Modes of a Persistent Store

A persistent store lets sessions outlive processes, but introduces new operational dependencies.

| Incident | Impact | Handling Approach |
|---|---|---|
| Redis/JDBC unavailable | Cannot find or save sessions | Explicit timeouts, health checks, circuit/alerts, and request error policy |
| Connection pool exhausted | Requests wait for connections, higher latency | Monitor pools, bound concurrency, and configure timeouts |
| Incompatible serializer | Cannot restore attributes | Version payloads and deploy compatible readers |
| Backend failover | May see brief disruption or lose some writes depending on durability | Test failover, replication, and recovery semantics |
| Eviction/memory pressure | Redis may evict session keys before TTL per policy | Monitor eviction and configure an appropriate memory policy |
| Slow database cleanup | Session table grows and queries slow down | Index expiry, batch cleanup, and monitor locks |
| Partial write succeeds | Metadata and attributes can diverge if transactions are misdesigned | Use transactions or backend-appropriate atomic writes |

Do not automatically fall back to a local map when a shared repository fails without an explicit design. If Node A falls back locally while Node B keeps using Redis, the two nodes can create two separate sessions for the same user. Silent fallback can also cause sessions to vanish when requests switch nodes.

## 13. Security and Identifier Lifecycle

Session IDs must be sufficiently random, unpredictable, and protected as bearer credentials. Custom repositories must avoid using user IDs, emails, or sequential numbers as session IDs. Upon successful authentication or privilege changes, the application needs a policy to rotate the session ID to mitigate session fixation risks.

Points to protect:

- Use HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` cookies.
- Never write session IDs, cookies, or raw payloads to logs.
- Restrict storage read/write permissions for the application service account.
- Encrypt sensitive data when security requires it and manage key rotation.
- Limit session attributes; do not store passwords or unnecessary credentials.
- Delete the session in the repository on logout/invalidation; clear the cookie with matching scope on the client.
- Ensure `findById()` does not return expired sessions simply because physical cleanup has not run yet.

## 14. Testing the Difference Between Memory and Persistence

A test that only creates a session and immediately reads it back in the same repository does not prove data durability. Test across real failure boundaries.

Recommended scenarios:

1. **Create vs. save:** call `createSession()`, set an attribute, and verify the repository only writes according to `save()` semantics.
2. **Read-after-save:** save a session, create a new repository instance connected to the same backend, and read the session back.
3. **Restart simulation:** restart the application context while keeping the backend; confirm the session remains readable if the backend preserves data.
4. **In-memory restart:** create a new repository with a fresh map and confirm the old session does not exist.
5. **Two nodes:** write on Node A and read on Node B using the same repository backend.
6. **Expiration:** confirm the repository rejects expired sessions even before cleanup deletes the record.
7. **Cleanup:** run cleanup and verify metadata/attributes are purged properly.
8. **Concurrent update:** send two requests for the same session and verify the concurrency strategy does not drop critical updates.
9. **Backend unavailable:** disconnect Redis/database and confirm errors are handled per policy without silent local fallback.
10. **Serialization compatibility:** write payloads using the previous version and read with the new version.

For an in-memory repository, unit tests may suffice for basic logic. For Redis/JDBC/custom persistent repositories, integration tests against a real backend or matching container are required. Restart tests should distinguish restarting the application from restarting the backend; the two events have different semantics.

## 15. Custom Repository Design Checklist

Before choosing or writing a repository, answer:

- Do sessions need to survive application restarts?
- Do they need to be shared across multiple nodes or applications?
- Does the backend provide required durability/replication/backups?
- How does `createSession()` allocate IDs and when is data written?
- Is `save()` atomic; how are partial failures handled?
- Where does `findById()` check expiration?
- How does `deleteById()` delete both attributes and secondary indexes?
- Is the serializer versioned and rolling-deployment compatible?
- How are multiple requests concurrently updating a session handled?
- How are cleanup, metrics, timeouts, retries, and health checks designed?
- Are there tests proving cross-node reads and recovery after restart?

If only local/testing is needed, `MapSessionRepository` is usually simple enough. If multi-node production is needed, pick a supported shared repository or design a custom repository with clear storage, concurrency, expiration, and failure contracts.

## 16. Principles to Remember

- `createSession()` creates the session object; durable writes usually occur when the repository executes `save()`.
- `MapSessionRepository` holds sessions in a JVM map; process restarts wipe data in the map.
- `ConcurrentHashMap` protects map operations but does not automatically solve race conditions on mutable session objects.
- Redis/JDBC/custom backends can preserve sessions across restarts and share across nodes, depending on durability, HA, and backend configuration.
- Persistent storage does not automatically guarantee concurrency safety, transactions, or zero data loss under all failures.
- `findById()` must reject expired sessions even when physical cleanup has not yet deleted the record.
- A custom repository must define IDs, metadata, attributes, serialization, save/delete semantics, concurrency, and cleanup.
- All nodes need the same repository, namespace/schema, serializer, and timeout policy.
- Do not silently fall back from a shared store to a local map when the backend fails.
- Test create/save, restarts, two nodes, expiration, cleanup, concurrent updates, and backend outages.
