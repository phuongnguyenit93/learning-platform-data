# Serialization, data classes, and compatibility across nodes

Spring Session allows multiple instances of an application to share a single session store. One instance can write a session, while the next request is routed by the load balancer to another instance. For this flow to work, every node must understand the same session structure and be able to read data written by the other node. This comes down to serialization, data class design, and compatibility across application versions.

Spring Session provides the `SessionRepository` abstraction to create, find, save, and delete sessions. Each concrete repository decides how to store data: Redis can use `RedisSerializer`, JDBC converts attributes to bytes via converters, and custom repositories can use their own format or schema. Regardless of the mechanism chosen, data written to the shared store must form a stable contract across nodes.

## 1. Why does compatibility across nodes matter?

In a single-instance application, session objects are created and read by the same code version inside a single JVM. When deploying multiple instances or performing a rolling deployment, the situation changes:

- Node A running the old version writes a session.
- Node B running the new version reads that session.
- Node B updates an attribute and saves it back.
- The next request may land on Node A, and Node A must be able to read the data Node B just wrote.

Therefore, compatibility is not only about the new version reading old data. While both versions run concurrently, you must also consider the reverse direction: an older node may have to read data written by a newer node.

If the serializer or class model is incompatible, session metadata might still be found while restoring an attribute fails. Consequences include request errors, lost shopping cart state, users forced to log in again, or authentication failures if `SecurityContext` data cannot be restored.

~~~mermaid
flowchart LR
    A[Node A - old version] -->|writes session| R[(Shared session store)]
    R -->|reads session| B[Node B - new version]
    B -->|updates and writes| R
    R -->|next request| A
    A -->|must deserialize| R
~~~

A shared store creates a data contract between processes. Code versions, serializers, classpaths, and schemas are all part of that contract.

## 2. Distinguishing Session API, data classes, and storage format

Three conceptual layers should be kept separate:

| Component | Responsibility | Examples |
|---|---|---|
| Session API | Describes session operations and state used by the application | `Session`, `MapSession`, `SessionRepository` |
| Data classes | Models application attributes placed in the session | `UserSessionContext`, `CartSnapshot` |
| Storage format | Represents objects as bytes or a storable structure | Java serialization, JSON, custom converters |

`SessionRepository` does not require every implementation to use the same serialization format. A Redis repository, a JDBC repository, and a custom repository can store the same data in different ways. However, within a group of nodes sharing a repository, all nodes must be compatible with the actual format being written.

`Session` provides attribute operations by name, such as `getAttribute`, `setAttribute`, and `removeAttribute`. Attribute values are objects; whether an object must implement `Serializable` depends on the repository and serializer. Do not conclude that every `SessionRepository` requires Java serialization.

## 3. The SessionRepository contract

The repository standardizes the session lifecycle through core operations:

| Operation | Meaning |
|---|---|
| `createSession()` | Creates a new session object |
| `save(session)` | Saves the session or its changes |
| `findById(id)` | Finds a session by identifier |
| `deleteById(id)` | Deletes a session by identifier |

A distributed storage implementation must ensure these operations have consistent semantics when invoked from multiple nodes. For instance, `findById` must restore data written by another node; `save` must persist metadata and attributes according to the configured policy; `deleteById` must render the session no longer accepted.

If the repository also implements `FindByIndexNameSessionRepository`, data supporting principal lookups must likewise be maintained consistently. Never let one node interpret principal indexes differently from another node.

## 4. Designing data classes for sessions

Sessions are often read across many requests and may outlive a specific Java object instance. Therefore, data classes should be simple, stable, and independent of infrastructure.

A suitable DTO might look like this:

~~~java
import java.io.Serializable;
import java.util.List;

public final class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final List<String> productIds;

    public CartSnapshot(String cartId, List<String> productIds) {
        this.cartId = cartId;
        this.productIds = List.copyOf(productIds);
    }

    public String getCartId() {
        return cartId;
    }

    public List<String> getProductIds() {
        return productIds;
    }
}
~~~

This DTO holds only the cart ID and list of product IDs. It holds no ORM entities, services, connections, or request-scoped resources. The list is copied into an unmodifiable structure, reducing unintended external mutations.

Example storing into a session:

~~~java
CartSnapshot cart = new CartSnapshot(
    "CART-908",
    List.of("P-100", "P-205")
);
session.setAttribute("cart", cart);
~~~

Example reading back:

~~~java
CartSnapshot cart = (CartSnapshot) session.getAttribute("cart");
if (cart != null) {
    String cartId = cart.getCartId();
}
~~~

### 4.1. What should be stored?

Typically appropriate values:

- User IDs or business IDs.
- Locale, time zone, or small UI preferences.
- Cart ID, temporary workflow ID, or reference codes.
- A small DTO holding data needed for subsequent requests.
- Security data required by the framework to live in the session, with a compatible serializer.

### 4.2. What should not be stored?

Avoid storing:

- `HttpServletRequest`, `HttpServletResponse`, `ServletContext`.
- JDBC connections, transactions, streams, sockets, file handles.
- Threads, executors, process-bound callbacks, or lambdas without an explicit serialization contract.
- Spring beans, services, repositories, or objects holding container dependencies.
- Hibernate entities/proxies with lazy relationships or large object graphs.
- Large, mutable objects updated concurrently by multiple requests.

Instead of storing an entire `User` entity, store `userId` and load the latest data from the business service. This shrinks the session payload and avoids treating a stale snapshot as the primary source of truth.

## 5. Designing evolvable DTOs

A session data class can live in the store longer than a single deployment. Design from the start so fields can be added or schemas evolved under control.

Example versioned DTO:

~~~java
public final class UserSessionContext {

    private final int schemaVersion;
    private final String userId;
    private final String locale;
    private final String displayZone;

    public UserSessionContext(
            int schemaVersion,
            String userId,
            String locale,
            String displayZone) {
        this.schemaVersion = schemaVersion;
        this.userId = userId;
        this.locale = locale;
        this.displayZone = displayZone;
    }

    public int getSchemaVersion() { return schemaVersion; }
    public String getUserId() { return userId; }
    public String getLocale() { return locale; }
    public String getDisplayZone() { return displayZone; }
}
~~~

The `schemaVersion` field tells the converter which structure the data was written in. Not every DTO needs its own version field; with JSON, versioning can live in an envelope or overall schema. What matters is having a reliable way to distinguish old and new formats when incompatible changes occur.

Useful rules:

- Use stable, meaningful field names.
- When adding new fields, define sensible defaults for older data.
- Never change a field's type silently.
- Avoid renaming packages/classes in Java serialization while older sessions remain active.
- Keep enums stable; adding an enum constant can cause older nodes to reject the new value.
- Use explicit time and timezone formats, such as epoch timestamps or ISO-8601 with offsets.
- Keep business logic out of constructors and deserialization paths.

## 6. Java serialization and class coupling

Java serialization writes object graphs in a format tied to class names and class structures. Classes must implement `Serializable` if the serializer uses this mechanism, and all referenced objects must also be serializable.

`serialVersionUID` helps verify class version compatibility:

~~~java
private static final long serialVersionUID = 1L;
~~~

Declaring an explicit UID avoids unexpected JVM-computed UID changes when class structure changes. However, keeping the same UID does not make every change safe. Removing fields, changing field types, altering class hierarchies, or changing serialization hooks can still break deserialization of old data.

Common issues:

- New nodes lack the old class on the classpath and cannot read old data.
- Old nodes do not recognize new classes or new fields.
- Two modules share a class name with different versions loaded by different classloaders.
- A newly added field defaults to `null` or `0`, altering application logic.
- An enum gains a new value unknown to older nodes.

Java serialization fits Java-only systems with tightly managed classpaths and version lifecycles. It is less convenient when sharing sessions across languages or inspecting data with external tools.

## 7. JSON and explicit data formats

JSON is generally easier to inspect and less tightly coupled to Java packages. With Spring Session Redis, you can customize the serializer via the `springSessionDefaultRedisSerializer` bean according to your version's API. With JDBC, extension points typically involve `ConversionService` and converters transforming objects to bytes.

Example Redis configuration using a JSON serializer:

~~~java
@Bean
public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
    return new GenericJackson2JsonRedisSerializer();
}
~~~

This is a conceptual configuration example; use the exact Jackson/Spring Data Redis APIs from your project's dependencies. If using type metadata to restore polymorphic objects, restrict allowed deserialization types and test the actual format.

A JSON payload might look like:

~~~json
{
  "schemaVersion": 2,
  "userId": "u-42",
  "locale": "vi-VN",
  "displayZone": "Asia/Ho_Chi_Minh"
}
~~~

JSON does not solve compatibility automatically. Nodes must still agree on schema and field interpretation rules. If one node expects `displayZone` as a string while another writes a complex timezone object, deserialization can fail or yield wrong values.

### 7.1. Avoiding class names in payloads

If payloads embed full Java class names, renaming a package can prevent old or new nodes from restoring the object. When a durable format is needed, prefer DTOs with explicit schemas, application-managed type discriminators, and explicit converters rather than letting payloads specify arbitrary classes to instantiate.

Do not enable overly broad polymorphic default typing. Allowlist only the specific types your application needs and deserialize data only from trusted, protected stores.

## 8. Custom repositories and storage formats

When building a custom repository, clearly define what gets serialized and at which boundary. One clean design separates the internal session model from persistence DTOs:

~~~text
Session API
    |
    v
Domain/session model
    |
    v
Persistence mapper
    |
    v
Versioned payload / record
    |
    v
Redis, JDBC, or another store
~~~

An example storage record might contain:

| Field | Purpose |
|---|---|
| `formatVersion` | Envelope or format version |
| `sessionId` | Session identifier |
| `createdAt` | Creation timestamp |
| `lastAccessedAt` | Last accessed timestamp |
| `maxInactiveInterval` | Maximum inactive duration |
| `attributes` | Map of attribute names to converted DTOs/payloads |

You do not have to store these exact fields in the same layout for every repository. This is an illustration of a persistence contract. Metadata must suffice for the repository to execute create, find, save, delete, and expiration per its policy.

A custom repository must define:

- Serializer/deserializer for each attribute type.
- Handling for missing fields, unknown fields, and unsupported versions.
- Rules for setting TTL and updating last access time.
- How attribute updates and removals are persisted.
- Behavior upon deserialization failure or corrupted data.
- How concurrent writes from multiple nodes are synchronized.
- How principal indexing works if the repository implements principal lookup APIs.

Never let controllers or business services manipulate raw repository bytes directly. Keep serialization logic inside an independently testable component.

## 9. Compatibility across versions during rolling deployments

Suppose the system is running version N and preparing to roll out N+1. For a period, both versions may handle traffic concurrently. Build a read/write matrix:

| Reading node | Data written by N | Data written by N+1 |
|---|---|---|
| N | Must be readable | May need to be readable during rolling deployment |
| N+1 | Must be readable | Must be readable |

If N+1 writes a field or type that N does not understand, the next request hitting node N can fail. A safe rollout strategy for evolvable schemas:

1. **Reader expansion phase:** deploy a version capable of reading both old and new formats, while still writing the old format.
2. **Ensure all nodes are compatible:** wait until no nodes exist that only understand the old format.
3. **Switch writer:** enable writing the new format once every serving node can read it.
4. **Maintain dual-read:** keep reading the old format while legacy sessions still exist.
5. **Retire legacy support:** remove the old decoder only after maximum legacy session TTL has elapsed or old data has been migrated.

If deploying a backward-compatible reader is impossible, use a separate namespace/version store and plan a scheduled re-login. Never allow two incompatible versions to write into the same namespace.

## 10. Making safe changes to data classes

Changes carry varying risk levels:

| Change | Risk | Mitigation |
|---|---|---|
| Adding an optional field | Usually low if defaulted | Test against old fixtures missing the field |
| Renaming a JSON field | Medium/high | Support aliases or read both old and new names |
| Changing a field type | High | Use versioned converters, never silent coercion |
| Removing a field | Medium | Ensure new code no longer needs it and old nodes stopped writing it |
| Renaming a Java class/package | High for Java serialization | Keep compatible classes or migrate format |
| Adding an enum value | Can break old nodes | Use fallback/unknown handling or phased rollout |
| Changing serializer | High | Dual-read, fixture tests, and a migration plan |
| Changing principal mapping | High for indexes | Synchronize resolvers and rebuild indexes safely |

For JSON, keep aliases for old field names during transitions. For Java serialization, use adapter classes or data migration rather than simply refactoring classes in place. Always test changes against real data serialized by the prior version.

## 11. Handling incompatible attributes or deserialization errors

A deserialization failure is a data or contract error, not something to silently ignore across all attributes. Handling should reflect attribute criticality:

- **Non-essential UI attributes:** may drop the corrupt value and fall back to defaults if policy permits; emit metrics to investigate.
- **Cart or workflow state:** do not silently initialize an empty state if that discards user data; return a controlled error and recover from business sources if possible.
- **Authentication / `SecurityContext` data:** never grant access when authentication data cannot be restored. Require re-authentication or safely reject the request.
- **Unrecognized payload version:** reject processing and record a compatibility error; do not guess data types.

Never log entire session payloads or session IDs. Log the format version, attribute name/type, application node/version, exception type, and a sanitized correlation ID.

## 12. Concurrency and updates from multiple nodes

Serialization compatibility does not prevent lost session updates. Two nodes can read the same snapshot and write changes back in a different order:

1. Node A reads a cart with two items.
2. Node B reads the same state and adds a third item.
3. Node A adds a fourth item based on its stale snapshot.
4. Node A saves after Node B and overwrites B's change.

This is a lost update. Custom repositories must define a concurrency policy—such as version fields, optimistic locking, compare-and-set, or store-level atomic updates. Not every Spring Session implementation provides automatic optimistic locking across the entire object graph.

For critical business data, store it in a business database with appropriate versioning/transactions. Keep only IDs or small snapshots in the session. That reduces contention and prevents turning the session into a store for strongly consistent data.

## 13. Serialization and data security

Serialization is not encryption. Java bytes or JSON still contain user data and authentication state. Protect both the store and transport:

- Restrict Redis or database read/write permissions to the application's service account.
- Use TLS for network connections and encryption at rest per infrastructure capabilities.
- Never store plaintext passwords, long-lived secrets, or unnecessary sensitive data in sessions.
- Deserialize data only from trusted repositories.
- Restrict permitted classes/types if the serializer supports polymorphic typing.
- For Java serialization, consider JDK deserialization filters and object graph depth/size limits appropriate for your runtime.
- Redact session IDs and payloads from logs, traces, metric labels, and error reports.

If application-layer payload encryption is required, design key management, key rotation, and decryption of older data during transitions. Never bolt on encryption without defining how all nodes share and rotate decryption keys.

## 14. Testing compatibility across nodes and versions

Single-JVM round-trip unit tests only prove the current serializer reads what it just wrote. Distributed compatibility requires fixtures and multi-version testing:

| Test | How to execute | Expected outcome |
|---|---|---|
| Same-version round-trip | N writes, N reads | Data restores accurately |
| Reading legacy data | N writes fixture, N+1 reads | No critical fields lost |
| New node reads old data | Node N+1 reads an active session | Requests continue functioning |
| Old node reads new data | N reads payload written by N+1 during rollout | Readable, or rollout guarantees N receives no traffic |
| Adding a field | Old fixture missing new field | Valid default values applied |
| New enum value | Payload contains new enum | Old node handles fallback or never receives new payload |
| Deserialization error | Corrupted payload or unknown version | Rejected safely with metrics and clean logs |
| Multi-node | Node A writes, Node B reads and updates | Both nodes understand the same format |
| Concurrent update | Two nodes update the same session | No lost updates per configured policy |
| Serializer migration | Read old format, write new format | Data converts in a controlled manner |

Keep representative serialized fixtures generated by prior releases in test resources. Whenever modifying DTOs or serializers, run those fixtures again to catch compatibility breaks before deployment.

### 14.1. Testing with a real repository

For Redis, use a test Redis instance or container and start two application contexts with identical store configuration. For JDBC, use the same database engine as production. Sequence:

1. Node A creates a session and writes representative attributes.
2. Node B uses the same session ID to look up and restore the session.
3. Node B updates an attribute.
4. Node A reads back the data written by B.
5. Run tests across old and new DTO/serializer versions.
6. Verify session expiration, logout, and deserialization failure handling.

Tests must use the same serializer, schema, namespace, and classpath configuration as the deployment environment.

## 15. Monitoring compatibility errors in production

Useful metrics:

| Metric/log | Purpose |
|---|---|
| Serialization error count | Detects unsupported session objects |
| Deserialization error count | Detects stale, corrupt, or incompatible payloads |
| Errors by format/schema version | Identifies which nodes write/read which versions |
| Forced re-authentication rate after deploy | Detects user-facing impact |
| Session payload size | Tracks session bloat |
| Serialization/deserialization duration | Measures CPU and latency overhead |
| Repository errors per node | Detects configuration drift between instances |
| Lost update or conflict count | Tracks concurrency issues if repository uses versioning |

Attach application and format versions to logs/metrics, but never put session IDs or sensitive principals into high-cardinality labels. During deployments, compare error rates across nodes and monitor throughout the full lifetime window of older sessions.

## 16. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| New nodes cannot read old sessions | Class or serializer changed | Keep old decoder, add migration, or perform planned session expiration |
| Old nodes fail after new nodes write | New payload is not backward-compatible | Deploy reader first, switch writer after old nodes drain |
| `InvalidClassException` | Incompatible `serialVersionUID` or class structure | Check class versions and legacy fixtures |
| `ClassNotFoundException` | Node missing class or package renamed | Align dependencies/classpath or adapters |
| JSON returns a Map instead of a DTO | Missing type mapping or unclear schema | Use explicit DTOs/schemas and converters |
| New enum breaks old nodes | New enum value unsupported by old nodes | Use fallback handling or defer writing the new value |
| Session loads with missing attributes | Field renamed, ignored by converter, or SaveMode skipped saving | Check schema mapping and save policy |
| Session gets overwritten | Multiple nodes updating stale snapshots | Use versioning/CAS or move business data to a dedicated store |
| Errors appear only during rolling deploy | Two versions reading/writing the same namespace | Verify the writer-reader compatibility matrix |
| Logs contain sensitive data | Debug serializer logs payloads or session IDs | Redact logs and limit observability fields |

## 17. Deployment principles

- Treat serializers and data classes as a shared contract across all nodes using the repository.
- Separate the session API from attribute DTOs and persistence formats.
- Prefer small, stable DTOs free of requests, ORM proxies, or Spring beans.
- Choose Java serialization or JSON intentionally; understand each option's compatibility and security constraints.
- Version payloads/schemas whenever incompatible evolution is needed.
- Deploy compatible readers before switching writers during rolling deployments.
- Retain old decoders at least for the lifetime of existing sessions or until migration completes.
- Test N reading data written by N+1 whenever two versions can run concurrently.
- Design safe deserialization failure policies, especially for authentication data.
- Handle concurrent updates separately; serialization does not solve lost updates by itself.
- Monitor serialize/deserialize errors, payload sizes, and configuration drift across nodes.

Spring Session enables multiple instances to share session state, but that sharing remains reliable only when all nodes understand the stored data. Designing stable DTOs, picking appropriate serializers, versioning schemas, and rolling out readers before writers prevent failures when scaling clusters or upgrading applications. For custom repositories, serialization contracts and compatibility policies must be treated as core parts of storage design rather than controller afterthoughts.
