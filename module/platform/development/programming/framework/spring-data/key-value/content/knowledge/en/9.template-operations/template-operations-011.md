# Low-Level Operations Using execute and KeyValueCallback

`KeyValueOperations` and `KeyValueTemplate` provide entity-level operations such as insert, update, find by ID, query, and delete. When a component needs to work more directly with the adapter, Spring Data KeyValue exposes an entry point through `execute` and `KeyValueCallback`. The callback lets you execute a block of logic against the `KeyValueAdapter` used by the Template, thereby invoking low-level storage operations.

In the `SPRING_DATA_KEY_VALUE` module, this mechanism is useful for infrastructure tasks needing direct keyspace access, such as checking counts, checking existence, or performing a sequence of adapter operations not conveniently expressed through the entity-level API. Because the callback works close to the adapter, the caller must manage keyspace, key, and data types according to the adapter contract. `execute` does not automatically turn low-level operations into a transaction or guarantee data durability.

## 1. `execute` Exposes the Adapter Entry Point

In Spring Data KeyValue's architecture, `KeyValueTemplate` implements `KeyValueOperations` and holds a `KeyValueAdapter` to interact with the backend. When `execute` is called, the Template passes the callback the adapter it is using. The callback executes its logic and returns a result of type `T` to the caller.

```mermaid
sequenceDiagram
    participant App as Application service
    participant Ops as KeyValueOperations
    participant Template as KeyValueTemplate
    participant Callback as KeyValueCallback
    participant Adapter as KeyValueAdapter
    participant Store as Backend

    App->>Ops: execute(callback)
    Ops->>Template: forward call
    Template->>Callback: execute callback with adapter
    Callback->>Adapter: call low-level operation
    Adapter->>Store: read/write keyspace and key
    Store-->>Adapter: result
    Adapter-->>Callback: return operation result
    Callback-->>Template: return value T
    Template-->>App: execute result
```

`KeyValueCallback<T>` is a callback with result type `T`. Its callback parameter supplies the adapter to the logic being executed. Thus, the caller does not need to look up or instantiate a separate adapter; the operation runs on the adapter managed by the Template.

## 2. Basic Syntax with Lambdas

Because `KeyValueCallback` is a functional interface, you can pass a lambda to `execute`. For example, counting the values in the `customers` keyspace:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerDiagnostics {

    private final KeyValueOperations operations;

    public CustomerDiagnostics(KeyValueOperations operations) {
        this.operations = operations;
    }

    public long countCustomers() {
        return operations.execute(
                adapter -> adapter.count("customers")
        );
    }
}
```

In this example:

1. The service calls `execute` on `KeyValueOperations`.
2. The lambda receives the adapter currently used by the Template.
3. `adapter.count("customers")` performs the count operation at the adapter level.
4. The `long` value is returned from the callback and becomes the result of `execute`.

The callback's return type is inferred from the lambda expression. If the callback returns `long`, the `execute` call returns the corresponding result. If the callback returns an object or collection, type `T` is inferred from that value.

## 3. Using Explicit Callbacks When Logic Is Longer

For multi-step logic, you can extract the callback into a separate class or variable for readability and testability. The example below illustrates checking a key in a keyspace:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerKeyInspector {

    private final KeyValueOperations operations;

    public CustomerKeyInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    public boolean exists(String customerId) {
        return operations.execute(
                adapter -> adapter.contains(customerId, "customers")
        );
    }
}
```

Here, the callback invokes `contains` directly on the adapter and returns `boolean`. The keyspace name is passed explicitly. If the application uses a dynamic keyspace resolver, the low-level callback must receive or compute the exact keyspace name following the same rules used by entity operations.

When a callback grows long, you can write a class implementing `KeyValueCallback<T>` instead of a lambda. This helps when the logic has multiple branches, benefits from a domain-meaningful name, or is reused. Use the exact callback method and signature provided by the Spring Data version in use.

## 4. How Does `execute` Differ from Entity-Level Operations?

Entity-level methods on `KeyValueOperations` are aware of the domain type and typically coordinate metadata to handle entities. A low-level callback works directly with the adapter, so the caller must explicitly supply the required details.

| Criterion | Entity-Level Operations | `execute` with `KeyValueCallback` |
|---|---|---|
| Target of work | Entities and domain types | Adapter and low-level storage structures |
| Keyspace | Can be resolved from metadata or configuration | Usually passed directly by the caller per adapter call |
| ID | Can be extracted from `@Id` property | Caller passes the key/ID to the adapter |
| Mapping | Template coordinates metadata and mapping | Do not assume the callback automatically applies full entity mapping |
| Goal | Standard CRUD and queries | Specialized infrastructure tasks needing the adapter API |
| Coupling level | Depends on Spring Data abstraction | Depends more heavily on the adapter's contract |

For example, `operations.findById(id, Customer.class, "customers")` expresses fetching an entity by domain type. A callback directly calling `adapter.get(...)` or `adapter.contains(...)` works at the adapter level. Choose entity-level APIs for ordinary business flows; use callbacks only when there is a clear reason to operate at the lower level.

## 5. Types of Tasks Suited for Callbacks

Callbacks are suitable when you need an adapter operation not directly exposed by the entity-level API or when grouping technical logic close to the backend:

- Counting values in a keyspace for diagnostics or operational metrics.
- Checking whether a key exists before proceeding to the next step.
- Reading or manipulating adapter-level data structures per the backend contract.
- Building a shared utility for several low-level storage operations.
- Returning a small aggregated result from adapter operations.

Do not use callbacks merely to replace an entire Repository. If a callback ends up reading entities, checking IDs, converting data, and re-implementing mapping rules in many places, the code becomes harder to maintain than using a Repository or `KeyValueOperations`.

## 6. Boundaries of Mapping, Keyspace, and Data Types

When working directly with the adapter, the caller must understand the data the adapter accepts. Several points to verify:

1. **Keyspace:** use the entity's exact namespace. A typo in the keyspace name can cause reads to find nothing or writes to land in another region.
2. **Key/ID:** pass the exact ID type and value used by the adapter. Do not arbitrarily reformat the ID if the backend does not apply the same rule.
3. **Value:** understand whether the adapter stores raw objects, converted types, or encoded payloads. Do not assume callbacks always receive fully mapped entities.
4. **Result:** check the return type from the adapter before casting or forwarding it to the calling layer.
5. **Keyspace resolver:** if the application uses `@KeySpace` or a custom resolver, callbacks must follow the same namespace rules to avoid creating two inconsistent access paths.

For example, if `Customer` maps to the `customers` keyspace, a callback using `"customer"` accesses a different namespace. That is a configuration or caller logic mistake, not a bug in `KeyValueTemplate`.

## 7. Limitations and Considerations When Using `execute`

`execute` grants adapter-level access; it does not add capabilities that the adapter/backend does not support. Keep in mind:

- **Does not create transactions:** running inside a single `execute` call does not mean every operation inside is wrapped in an atomic transaction. Rely on transactions only when the adapter/backend and configuration explicitly confirm support.
- **Does not guarantee thread safety:** a callback does not make an adapter safe under concurrent multi-threaded access. Check the backend's concurrency characteristics.
- **Does not generate IDs:** if a callback writes values, the caller must supply a valid key or invoke a separately configured ID generator.
- **Does not enforce business rules:** validation, authorization, and reference checks still belong in the appropriate application layers.
- **Does not guarantee durability:** with `MapKeyValueAdapter`, data remains in process memory and does not survive process termination.
- **Increases adapter coupling:** callbacks call the adapter API directly, which can make switching backends harder if logic relies on implementation-specific traits.

Keep callbacks short and focused on storage operations. Complex business rules belong in the service/domain layer, where they can be tested independently.

## 8. Error Handling in Callbacks

Errors raised by the adapter can propagate back through the callback and `execute` to the caller. Do not swallow exceptions and return a default value, as that prevents callers from distinguishing "no data" from "backend unreachable."

Service-layer handling example:

```java
public long countCustomers() {
    try {
        return operations.execute(
                adapter -> adapter.count("customers")
        );
    } catch (RuntimeException ex) {
        // Log the technical error and translate it into an application exception
        throw new CustomerStorageException(
                "Cannot count customers", ex);
    }
}
```

`CustomerStorageException` is an application-defined exception. In practice, catch specific exception types thrown by the adapter/backend whenever possible. Retrying is only appropriate when the operation is safe to repeat; for write operations, evaluate idempotency and duplicate-write risks.

## 9. Testing Callbacks

You can test components invoking callbacks by mocking `KeyValueOperations` to verify that a callback is passed and the result is handled properly. However, this kind of unit test does not verify real adapter behavior.

Integration tests should use `KeyValueTemplate` with the configured adapter to verify:

1. `execute` invokes the callback with the adapter bound to the template.
2. The callback passes the right keyspace and key.
3. Selected operations such as `count`, `contains`, or other adapter calls return expected results.
4. Errors from the adapter propagate to the caller in an observable, handleable way.
5. The callback does not accidentally use a different namespace from Repository/Template operations.

With `MapKeyValueAdapter`, tests verify that adapter's in-memory behavior. If the application deploys another adapter, run integration tests against the actual backend to verify data types, concurrency, transactions, and durability according to requirements.

## 10. Key Takeaways

- `execute` is an extension point allowing you to run a `KeyValueCallback<T>` with the `KeyValueAdapter` currently used by `KeyValueTemplate`.
- `KeyValueCallback<T>` returns a result of type `T`; lambdas keep callbacks concise.
- Callbacks suit low-level infrastructure tasks like counting or key existence checks; Repositories and entity-level methods remain better suited for business CRUD.
- When calling the adapter directly, the caller must manage keyspace, ID, value types, and results according to the adapter contract.
- `execute` does not itself provide transactions, thread safety, ID generation, validation, or durability.
- With `MapKeyValueAdapter`, callbacks operate on in-memory data; do not generalize those characteristics as guarantees of other backends.
