# When to Implement a Custom KeyValueAdapter

In the **SPRING_DATA_KEY_VALUE** module, the application interacts with key–value data through entities, keyspaces, `KeyValueTemplate`, and repositories. `KeyValueAdapter` is the bridge at the storage layer: it translates the operations requested by Spring Data into operations on the actual backend. Spring Data Map already provides `MapKeyValueAdapter` for in-memory data. Therefore, a custom adapter should only be implemented when the backend or storage requirements of the application have characteristics that existing adapters cannot satisfy.

A custom adapter is appropriate when you need to connect an internal key-value store, a remote storage service, a legacy system, or a backend with a specialized protocol. The adapter must fulfill Spring Data KeyValue's read/write contract while clearly defining how keyspaces, IDs, data conversion, errors, concurrency, and lifecycle are handled. Implementing an adapter does not automatically create transactions, durability, indexing, or query capabilities that the backend does not provide.

## 1. Where Does KeyValueAdapter Fit in the Architecture?

The data access flow typically passes through the following layers:

```mermaid
flowchart TD
    A[Service] --> B[Repository or KeyValueTemplate]
    B --> C[KeyValueOperations]
    C --> D[KeyValueAdapter]
    D --> E[Specific Backend]
    E --> F[(Map / key-value service / legacy store)]
```

- **Repository** provides an API based on entities and IDs, such as `CustomerRepository`.
- **KeyValueTemplate** provides an API for interacting directly with the key-value store.
- **KeyValueOperations** is the abstraction used by the template and Spring Data components.
- **KeyValueAdapter** is the SPI at the backend boundary, receiving keyspace/ID operations and translating them into storage operations.
- **Backend** is where the data actually resides, such as an in-heap Map, a remote service, or an internal storage system.

Thanks to this boundary, services and repositories do not need to call the backend SDK directly. If the adapter is replaced while preserving the mapping and data contract, most business code can continue using repositories as before.

## 2. When Should You Implement a Custom Adapter?

A custom adapter is worth considering when there is a specific storage requirement that cannot be reasonably satisfied by an existing adapter:

| Scenario | Why a custom adapter is needed? | What needs to be verified |
|---|---|---|
| The organization has an internal key-value service | The backend only provides a proprietary SDK or protocol | Read/write capability by keyspace and ID, timeouts, authentication |
| Must integrate a legacy system | Data already resides in an old store and cannot be replaced immediately | Key rules, data format, errors, and legacy API limitations |
| Using a remote key-value store without a compatible adapter | Need to translate Spring Data's SPI into backend commands | Serialization, connection management, consistency, and retry |
| Special namespace or key-encoding rules exist | Physical key construction must follow system conventions | Prevent two different keyspaces or IDs from colliding on the same key |
| Need to integrate a specialized device or service | The storage API is not a regular Map | Latency, size limits, availability, and hardware errors |
| Want to standardize access across multiple environments | Same application contract but different dev/test/prod backends | Behavior across adapters must be compatible with application expectations |

For example, an enterprise has a task-state storage service over HTTP with the API `read(namespace, key)` and `write(namespace, key, payload)`. If you want Spring Data KeyValue repositories to use that service, an adapter can translate `KeyValueAdapter` calls into requests to the internal service.

An adapter can also be useful when encapsulating a legacy backend to gradually migrate the application to the repository abstraction. However, an adapter does not give an old backend transactions, a query engine, or new scalability on its own.

## 3. When Is a Custom Adapter Not Needed?

Not every customization belongs in the adapter layer. Choose the narrowest extension point that satisfies the requirement:

| Actual need | Better approach |
|---|---|
| Rename a property or entity keyspace | Mapping metadata and `@KeySpace` |
| Convert enums, UUIDs, or domain types | Spring Data converters / conversion service |
| Add a business operation to a repository | Repository fragment or custom repository implementation |
| Query by properties | Derived query, `KeyValueQuery`, or an appropriate query extension |
| Validate data before saving | Bean Validation, domain logic, or an appropriate entity callback |
| Log/record metrics around operations | Decorator, instrumentation, or an appropriate event |
| Only need temporary data storage in a single process | Built-in `MapKeyValueAdapter` |

If you only need to add a `findActiveCustomers` method, there is no need to write a new adapter. A repository method or appropriate query keeps the query logic in the right layer. If you only want to change how a field is represented, a converter is usually far less invasive than rebuilding the entire storage layer.

## 4. Understanding the KeyValueAdapter Contract

`KeyValueAdapter` is an SPI for operating on data around three core concepts: **keyspace**, **ID**, and **item**. In common Spring Data KeyValue versions, the contract consists of operations similar to the following:

| Operation | Parameters/scope | Expected result |
|---|---|---|
| `put(id, item, keyspace)` | Store the item at ID in keyspace | The previous value if the version's contract returns the old value |
| `get(id, keyspace)` | Read the item by ID in keyspace | The corresponding item or a not-found result according to the contract |
| `delete(id, keyspace)` | Delete the item by ID in keyspace | The deleted item if the API returns that value |
| `contains(id, keyspace)` | Check whether the ID exists | `boolean` |
| `getAllOf(keyspace)` | Read the items in a keyspace | `Iterable` of items |
| `getAllOf(keyspace, sort)` | Read items in the keyspace in the requested order | Sorted `Iterable` if the adapter supports sorting |
| `count(keyspace)` | Count items in the keyspace | Number of items |
| `clear()` | Clear data according to the scope defined by the adapter contract | No data remains in the cleared scope |

This is a summary of the SPI's role; exact signatures and null/return contract details must be checked against the interface of the specific Spring Data KeyValue version in your project before implementation. Do not assume the adapter has native APIs such as TTL, transactions, or atomic updates if those capabilities do not appear in the contract or a dedicated extension.

### Keyspace and ID Must Form a Stable Address

The adapter must distinguish data by the pair of keyspace and ID. For example:

```text
keyspace = "customers", id = "1001" -> Customer
keyspace = "products",  id = "1001" -> Product
```

These two records must not collide merely because their IDs are identical. If the backend only has a flat key space, the adapter must encode both the keyspace and the ID into the physical key, such as `customers:1001` and `products:1001`. The concatenation rule must prevent collisions when components contain the separator character; a reversible encoding or the backend's native key structure can be used.

### Preserve the Semantics of Each Operation

`put` must have clear write/overwrite semantics; `get` must read the exact entry; `delete` must delete only within the target scope; `contains` must distinguish an existing entry from a non-existent one; `count` and `getAllOf` must apply to the exact keyspace. If the backend has different semantics, the adapter must translate them transparently or document the limitation.

Do not return data from another keyspace, count the entire backend instead of the requested keyspace, or treat a connection error as a "not found" case. Such behaviors cause repositories to return incorrect results that are difficult to diagnose.

## 5. How Should the Adapter Handle Data Conversion?

A Map adapter can hold objects directly in memory. A remote backend usually needs to convert objects into bytes, JSON, binary, or another format. The adapter must ensure that data can be read back into a form that the Spring Data mapping layer can process.

A write/read flow typically looks like this:

```mermaid
flowchart LR
    A[Entity from Template] --> B[Adapter]
    B --> C[Codec / Serializer]
    C --> D[Backend Payload]
    D --> E[Backend]
    E --> F[Read Payload]
    F --> G[Codec / Deserializer]
    G --> H[Object returned to Template]
```

When designing serialization, you need to decide:

1. What the payload format is: JSON, binary, or a custom format.
2. How type information is stored so the right entity is deserialized.
3. How new or renamed fields are handled when older data still exists.
4. How enums, date/time values, UUIDs, decimals, and nested types are represented.
5. What errors are raised for invalid data or incompatible schema versions.

Do not use Java native serialization in a distributed system by default. It couples data to Java classes/versions and can create compatibility or security risks when deserializing untrusted data. Choose a codec with explicit schema/versioning and control which types are allowed to be deserialized.

## 6. Designing an Adapter for a Remote Backend

An adapter for a remote store typically needs to manage a client or connection pool, a codec, and a timeout policy. Configuration can be injected via the constructor:

```java
public final class RemoteKeyValueAdapter implements KeyValueAdapter {

    private final RemoteKeyValueClient client;
    private final KeyValueCodec codec;

    public RemoteKeyValueAdapter(
            RemoteKeyValueClient client,
            KeyValueCodec codec) {
        this.client = client;
        this.codec = codec;
    }

    // Implement KeyValueAdapter operations according to the contract
    // of the Spring Data KeyValue version in use.
}
```

`RemoteKeyValueClient` and `KeyValueCodec` in the example are application-defined abstractions, not built-in Spring Data classes. Separating the client from the adapter makes it possible to test the adapter with a fake client and swap the backend SDK without changing keyspace/ID conversion logic.

Registering the adapter and template in Spring:

```java
@Configuration
public class RemoteKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter(
            RemoteKeyValueClient client,
            KeyValueCodec codec) {
        return new RemoteKeyValueAdapter(client, codec);
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
```

Next, configure repository scanning using the registrar corresponding to the store extension in use. `@EnableMapRepositories` is for Spring Data Map; do not assume that annotation is the right registrar for every custom adapter. If the project uses the general KeyValue infrastructure, check the repository configuration mechanism provided by your version/module.

## 7. Errors and Exception Translation

The adapter sits at the boundary between Spring Data and the backend, so it must clearly distinguish:

- Key not found: a normal outcome under the read contract.
- Unreadable/undeserializable data: a data or schema error.
- Timeout/connection loss: an infrastructure error, not a missing key.
- Access denied: an authentication/authorization error.
- Overloaded or rate-limited backend: a resource/transient error.

Do not turn every error into `null` or `false`. For example, if the backend times out on `get`, returning `null` misleads the service into thinking the entity does not exist, which may cause it to create a duplicate or mistakenly delete data.

The adapter should preserve the cause when translating exceptions to types appropriate for the Spring Data ecosystem, such as the data access exception hierarchy when supported by the extension and backend contract. Only retry well-defined transient errors; avoid infinite retries or retrying non-idempotent writes without a request ID/idempotency strategy.

## 8. Concurrency and Atomicity

The basic `KeyValueAdapter` SPI describes store, read, delete, count, and listing operations. Do not assume that a `get` followed by a `put` is executed atomically. If business logic requires conditional updates, compare-and-set, or transactions, verify whether the backend provides those primitives.

For instance, a flow like "read quantity → check sufficiency → subtract quantity → write back" can lose updates when two requests run concurrently. Even if the backend itself is thread-safe, that alone does not protect the entire sequence of operations.

If atomic updates are needed:

1. Prefer native backend primitives such as CAS, conditional writes, or scripts.
2. If all writers run inside a single JVM and data is process-local, synchronization locks in the service layer may suffice.
3. If multiple instances write concurrently, JVM locks are not enough; coordination at the backend or a distributed service is required.
4. If multiple keys must be updated in a single rollback unit, a backend and transaction manager supporting appropriate transactions are needed.

If the `KeyValueAdapter` SPI cannot express a native feature, do not cram that feature into `put` or `get` via obscure side effects. Provide a dedicated extension, repository fragment, or store-specific API for the business logic that requires that primitive.

## 9. Durability, Backup, and Lifecycle

Implementing an adapter does not make data durable by itself. Durability depends on the backend and its actual configuration:

| Backend | What to evaluate |
|---|---|
| In-heap Map | Data is lost when the process exits; bounded by heap size |
| Remote in-memory store | Persistence, replication, snapshot, and failover policies of the product |
| Database or durable key-value engine | Commit, journal/log, backup, restore, and consistency |
| Legacy service | SLA, backup, recovery capability, and API limits of the source system |

The adapter must manage client lifecycle properly: connection pools are created and closed along with bean lifecycles, timeouts are bounded, and resources do not leak. If the backend supports TTL, the adapter should apply TTL only when the contract and application requirements explicitly specify it; never delete data just because a read request failed.

## 10. Sorting, Querying, and Backend Capabilities

`KeyValueAdapter` provides basic operations to read a keyspace and can accept a sort request. However, that does not guarantee the backend has secondary indexes or a full query engine. Filtering by properties, combining multiple conditions, sorting, and pagination may require scanning the entire keyspace if the backend does not support the corresponding queries.

Before implementing an adapter, determine:

- Whether `getAllOf(keyspace)` can return all data or must be batched.
- Whether `getAllOf(keyspace, sort)` is executed by the backend or must be sorted in the application.
- Whether `count(keyspace)` is cheap or must count every entry.
- Whether field queries execute on the backend, through a query engine, or by in-memory filtering.
- Whether pagination, cursors, or streaming are needed; if so, whether the basic SPI can represent them.

If the backend has a native query API, the basic adapter may not be enough to leverage all of those capabilities. Consider a dedicated query engine or repository extension instead of making the adapter hard to understand and overloaded with responsibilities.

## 11. Non-Functional Requirements to Design For

A production-ready adapter must evaluate several factors beyond basic read/write success:

| Topic | Design questions |
|---|---|
| Connection | Is the client thread-safe? Is the pool bounded? |
| Timeout | Where are connect/read/write timeouts configured? |
| Retry | Which errors are retryable? Are writes idempotent? |
| Consistency | Is read-after-write guaranteed? Is there replica lag? |
| Security | How are credentials, TLS, tenants, and access permissions managed? |
| Observability | Are there metrics for latency, error rate, timeouts, and pool usage? |
| Serialization | How are schema versions, legacy data, and deserialization errors handled? |
| Capacity | Are there limits on value size, number of keyspaces, and storage capacity? |
| Shutdown | Are clients/pools closed properly with the Spring bean lifecycle? |

Do not log full payloads if they contain sensitive data. Logs should contain the operation, allowed keyspace, error code, and correlation ID; avoid logging credentials or unnecessary personal data.

## 12. Contract-Testing the Adapter

An adapter should have a test suite verifying contract behavior independently of services. A fake client or test backend can be used to verify:

1. `put` followed by `get` returns the exact object after a serialization round-trip.
2. The same ID in two different keyspaces does not collide.
3. `contains` accurately reflects existence state.
4. `delete` removes only the entry in the requested keyspace.
5. `count` and `getAllOf` do not mix data across keyspaces.
6. Sorting orders items according to the contract; if unsupported by the backend, the behavior is explicit.
7. Timeouts, connection failures, and deserialization failures are not mistaken for missing keys.
8. The client is properly closed when the Spring context stops.
9. Concurrent operations do not violate the guarantees the adapter claims to support.

Conceptual test example:

```java
@Test
void keepsSameIdSeparateAcrossKeyspaces() {
    adapter.put("1001", customerPayload, "customers");
    adapter.put("1001", productPayload, "products");

    assertEquals(customerPayload, adapter.get("1001", "customers"));
    assertEquals(productPayload, adapter.get("1001", "products"));
}
```

This example illustrates a key keyspace invariant. Variable names and payload construction must be adapted to the actual adapter, codec, and interface signatures in your project version.

In addition to unit tests, you should have integration tests against a real backend or corresponding container to verify serialization, consistency, timeouts, retries, and semantics that a fake client cannot fully reproduce.

## 13. Decision Process for Implementing a Custom Adapter

Before writing an adapter, walk through the following steps:

1. Identify the backend and specific requirements that existing adapters do not satisfy.
2. Check whether a narrower extension point exists, such as a converter, repository fragment, query extension, or wrapper.
3. Review the exact version of `KeyValueAdapter` to confirm all method signatures and return contracts.
4. Design the mapping from keyspace + ID to physical key, ensuring no collisions.
5. Choose a codec and schema/versioning rules for payloads.
6. Define semantics for missing keys, overwrites, deletes, counts, enumeration, and sorting.
7. Define exception translation, timeouts, retries, and idempotency.
8. Clarify what concurrency, atomicity, transactions, and durability the backend actually supports.
9. Register the adapter and `KeyValueTemplate` in Spring, then enable repository scanning using the mechanism appropriate for the store extension.
10. Run contract tests and integration tests against the target backend.

## 14. Pre-Production Checklist

| Question | Required outcome |
|---|---|
| Is there a clear reason to build a custom implementation? | A specific backend or requirement is not met by existing adapters |
| Was the right extension point chosen? | The adapter is not used solely to solve mapping/query/business issues |
| Are keyspace and ID isolated? | Physical keys do not collide across namespaces |
| Is the data round-trip accurate? | The codec deserializes the exact entity and schema is managed |
| Are missing keys distinct from backend errors? | Timeouts are not turned into empty results |
| Is concurrency clearly documented? | Known which operations are atomic and what scope is protected |
| Does durability meet requirements? | Backup, restore, and restarts are evaluated according to the backend |
| What are the query/sort limitations? | Actual cost and capabilities are understood |
| Is the resource lifecycle safe? | Clients/pools are created, managed, and closed properly |
| Are contract/integration tests in place? | Keyspace, ID, CRUD, errors, sorting, and concurrency are verified |

Only implement a custom `KeyValueAdapter` when you genuinely need to connect Spring Data KeyValue to a specialized backend or storage policy. The adapter must uphold the keyspace–ID contract, convert data safely, distinguish backend errors from missing data, and clearly state its limits on querying, concurrency, and durability. If the requirement only involves mapping, validation, business queries, or a few repository methods, use the corresponding extension point to keep the adapter small and maintainable.
