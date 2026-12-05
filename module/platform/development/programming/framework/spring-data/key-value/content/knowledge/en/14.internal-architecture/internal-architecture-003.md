# EntityInformation and New-Entity Detection

## Background

When calling `save(entity)` on a Spring Data repository, the framework needs to decide whether the entity is being created for the first time or already exists. This decision affects the operation invoked at the storage layer: inserting a new key or updating the value at the corresponding key.

In Spring Data KeyValue, `EntityInformation` provides metadata about the entity type, identifier, and newness state. The repository uses this information to choose the appropriate save path. If new-entity detection is misunderstood, an application may enter the update branch even though the data does not exist yet, or attempt to insert a key that is already in use.

The `SPRING_DATA_KEY_VALUE` module practices entities, keyspaces, `KeyValueTemplate`, and repositories with key-value data. This article explains the role of `EntityInformation`, how KeyValue metadata is supplied to repositories, the default rules for determining whether an entity is new, and how to handle entities with pre-assigned IDs.

## 1. What Is EntityInformation?

`EntityInformation<T, ID>` is a Spring Data abstraction describing the necessary information about an entity `T` and its identifier type `ID`. Key details include:

- The Java type of the entity.
- The data type of the ID.
- The ID value extracted from an entity instance.
- Whether the entity is considered new via `isNew(entity)`.

In Spring Data KeyValue, the repository also needs metadata to determine which keyspace the entity belongs to. The mapping context supplies information about the entity, the `@Id` property, and the keyspace; the repository layer uses this metadata through KeyValue-appropriate entity information.

Responsibilities can be summarized as follows:

| Component | Responsibility |
| --- | --- |
| Entity | Holds the domain object's data and identifier property |
| Mapping context | Builds metadata for entity type, properties, ID, and keyspace |
| `EntityInformation` | Provides ID, entity type, and `isNew` decision to the repository |
| KeyValue repository | Uses entity information to select the save operation and determine the namespace |
| `KeyValueAdapter` | Executes operations on the concrete store after the repository determines the path to run |

`EntityInformation` is neither a record in the store nor a query operation checking existence. It is a metadata/strategy layer that the repository uses to make decisions.

## 2. Why Does the Repository Need to Detect New Entities?

The Repository API exposes a single `save` method for both creating new entities and saving changes. At the application layer, callers may simply call:

```java
Customer saved = customerRepository.save(customer);
```

Underneath, Spring Data needs to choose the appropriate operation:

- If `entityInformation.isNew(entity)` returns `true`, the repository takes the insert branch.
- If `isNew(entity)` returns `false`, the repository takes the update branch.

Conceptual flow:

```mermaid
flowchart TD
    A[repository.save(entity)] --> B[EntityInformation.isNew(entity)]
    B --> C{New entity?}
    C -->|Yes| D[Insert]
    C -->|No| E[Update]
    D --> F[KeyValueAdapter]
    E --> F
    F --> G[Keyspace and key/value]
    G --> H[Return saved entity]
```

This branching allows the repository to offer a unified API while the adapter still maintains separate insert and update operations.

## 3. Default Detection Rules

Spring Data normally uses entity metadata to determine newness state. The default rule prioritizes a version property if the entity declares `@Version`; if there is no version property, it falls back to the ID.

### With a `@Version` Property

If the entity has a version property, the version value is checked before the ID:

- A `null` version typically indicates a new entity.
- For a primitive version type, an initial value of `0` is treated as the initial state.
- A version with a value other than the initial state indicates the entity is no longer new according to this strategy.

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    @Version
    private Long version;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getEmail() {
        return email;
    }
}
```

With this entity, an instance with an assigned `id` but `version == null` can still be detected as new because the version property is evaluated first. This is useful when the application generates IDs before saving.

`@Version` is also used in optimistic locking mechanisms of modules/adapters that support versioning. However, merely adding the annotation does not mean every KeyValue adapter provides full optimistic locking or the same version-incrementing semantics. Verify what the adapter in use supports.

### Without a `@Version` Property

If the entity has no version property, the default strategy usually relies on the ID:

- ID is `null`: the entity is considered new.
- ID is non-`null`: the entity is considered existing according to the detection strategy.
- For a primitive ID type, `0` is treated as the initial value.

Example of an entity with an application-assigned ID:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }
}
```

If `id` already has a value when the object is constructed, the entity can be considered not new under the ID strategy, even if that key has never existed in the Map. This is one of the key differences between "an assigned ID" and "an existing record."

## 4. isNew Is Not an Existence Check in the Store

`EntityInformation.isNew(entity)` evaluates state based on strategy and metadata. It does not necessarily call `findById`, scan the keyspace, or verify whether the key already exists in the adapter.

Two concepts to distinguish:

| Concept | Question | Example |
| --- | --- | --- |
| Newness | According to the strategy, should this object take the insert or update branch? | Null ID or null version |
| Existence | Does the store currently hold a value at this key? | `findById(id)` returns an entity or `Optional.empty()` |

For an entity with a pre-assigned ID, the ID strategy may return `false` for `isNew` even when the store does not yet have the key. The repository then selects update. With the Map adapter, update writes through the Map, and a `put` operation can create the entry if the key does not exist yet. This may allow `save` to still create data in some situations, but that is the adapter's behavior—not proof that `isNew` checked existence.

Do not rely on the Map adapter's upsert behavior to assume another adapter handles updates for non-existent keys the same way. When switching backends, semantics can change.

## 5. Entities with Pre-Assigned IDs

Many systems use UUIDs, customer codes, or business keys assigned by the application before saving. For an entity without `@Version`, a non-null ID typically causes the entity to be treated as not new.

Example:

```java
Customer customer = new Customer("customer-42", "an@example.com");
Customer saved = customerRepository.save(customer);
```

Under the default ID strategy, `customer` may enter the update branch because its ID is already set. With the Map adapter, update can create a new key; with other adapters, update may require an existing key or have different semantics.

If business logic strictly requires creation and must reject when the ID already exists, use an explicit insert operation or a service flow with appropriate checks:

```java
public Customer create(Customer customer) {
    if (operations.findById(customer.getId(), Customer.class).isPresent()) {
        throw new DuplicateCustomerException(customer.getId());
    }

    return operations.insert(customer.getId(), customer);
}
```

This example assumes the service injects `KeyValueOperations` and `DuplicateCustomerException` is an application exception. `insert` carries creation semantics and can fail if the key is already taken. However, checking first and inserting afterward are two separate operations; if multiple threads create the same ID concurrently, you must rely on the adapter's duplicate rejection or an appropriate atomic mechanism rather than the check step alone.

## 6. Customizing Detection with Persistable

Spring Data provides the `Persistable<ID>` interface so an entity can supply its own ID and newness state via `getId()` and `isNew()`. When an entity implements `Persistable`, Spring Data can use the entity-provided `isNew()` instead of the default version/ID rule.

Example entity skeleton:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer implements Persistable<String> {

    @Id
    private String id;

    private String email;

    @Transient
    private boolean newEntity = true;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markNotNew() {
        this.newEntity = false;
    }
}
```

This is an illustrative skeleton for a custom newness strategy. The `newEntity` field is marked `@Transient` so it is not persisted as business data. The application must manage state transitions completely:

- A new entity starts with `newEntity = true`.
- After a successful insert, mark the entity as not new.
- When an entity is read back from the store, restore `newEntity = false` using an adapter-appropriate callback/lifecycle hook.
- When cloning or creating a new entity from an existing one, set the newness state according to business rules.

If you forget to mark a saved entity, the next `save` may continue taking the insert branch and hit a duplicate key error. If an entity is loaded from the store while the transient flag remains `true`, the repository may likewise take the insert branch by mistake. Therefore, only use `Persistable` when there is a clear reason and you have tested the full lifecycle of creation, saving, reloading, and updating.

## 7. Comparing Ways to Determine New Entities

| Approach | Detection Condition | Best Fit When | Risks to Manage |
| --- | --- | --- | --- |
| Default ID strategy | Null ID or initial value | ID is generated on save or null denotes a new object | Pre-assigned ID causes the object to appear not new even if the key does not exist |
| Version strategy | Null/initial version | Entity has a version property and mapping supports it | Not every adapter fully supports versioning/optimistic locking |
| `Persistable.isNew()` | Entity decides itself | Pre-assigned IDs or custom newness rules | Must synchronize state across both save and load |
| Existence check in service | Read store by ID | Business logic needs explicit feedback when key exists/does not exist | Race condition if check and write are not atomic |

There is no single best strategy for every application. Choose the approach that matches your ID assignment policy, adapter capabilities, and create/update requirements.

## 8. How Does EntityInformation Participate in the Repository?

In the repository architecture, the factory builds the repository for the domain type and supplies the corresponding entity information. Entity information connects mapping metadata to CRUD decisions.

Conceptual flow when calling `save`:

```mermaid
sequenceDiagram
    participant App as Service
    participant Repo as KeyValue Repository
    participant Info as EntityInformation
    participant Ops as KeyValueOperations
    participant Adapter as KeyValueAdapter

    App->>Repo: save(entity)
    Repo->>Info: isNew(entity)
    Info-->>Repo: true / false
    alt New entity
        Repo->>Ops: insert(entity)
    else Existing entity per strategy
        Repo->>Ops: update(entity)
    end
    Ops->>Adapter: Write value by keyspace and ID
    Adapter-->>Ops: Result
    Ops-->>Repo: Saved entity
    Repo-->>App: Saved entity
```

The diagram shows that entity information determines the save branch; the adapter executes the actual operation. Entity information does not replace the adapter and does not provide transactions on its own.

## 9. Impact on insert, update, and save

These operations carry different meanings:

- `insert` expresses the intent to create a new key; with the Map adapter, an already-existing key raises a duplicate error instead of overwriting.
- `update` writes a value at the specified key; with the Map adapter, `Map.put` may add an entry if the key does not exist yet.
- Repository `save` uses `isNew` to choose the insert or update branch.

Consequently, if an ID is pre-assigned and `isNew` returns `false`, `save` may select update even though the key does not exist yet. On the Map adapter, update can create an entry; on another adapter, the outcome depends on the implementation. If you need create-only guarantees, use the insert API or a dedicated creation policy.

Conversely, if `isNew` returns `true` for an entity whose key already exists, the repository may enter the insert branch and receive a duplicate error. This is usually a sign that `Persistable` state or a version property is not managed properly, or that the caller is creating a new object with an already-used ID.

## 10. Testing New-Entity Detection

You should test the `isNew` strategy independently from adapter tests. Basic cases:

| Case | Expected Under Default Strategy |
| --- | --- |
| No version, null ID | New |
| No version, assigned ID | Not new |
| Wrapper version, null version | New, even when ID is assigned |
| Wrapper version, non-null version | Not new |
| `Persistable.isNew()` returns true | New according to entity-supplied state |
| `Persistable.isNew()` returns false | Not new according to entity-supplied state |

Example test for an entity implementing `Persistable`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class CustomerNewnessTest {

    @Test
    void startsAsNewAndCanBeMarkedPersisted() {
        Customer customer = new Customer("customer-42", "an@example.com");

        assertThat(customer.isNew()).isTrue();

        customer.markNotNew();

        assertThat(customer.isNew()).isFalse();
    }
}
```

This only verifies state managed by the entity itself. Additional integration tests are needed to verify that the repository picks the right save branch and that callbacks restore state after reading the entity from the adapter.

## 11. Common Pitfalls

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Entity has an ID but is treated as not new | ID strategy treats non-null ID as existing | Use version strategy, `Persistable`, or an explicit insert flow |
| Insert reports duplicate | `isNew` returns true for an existing ID | Check version/Persistable state and ID assignment policy |
| Save enters update even though key is absent | ID was already assigned so ID strategy returns false | Check adapter semantics; use insert if create-only is needed |
| Reloaded entity still reports new | `Persistable` transient flag not updated after load | Add callback/lifecycle hook and test rehydration |
| Another adapter behaves differently from Map | Update semantics differ | Check adapter contract; do not rely on Map upsert behavior |
| Primitive ID defaults to 0 | Primitives cannot represent null | Consider wrapper types or explicit ID rules |

## 12. Strategy Selection Workflow

When designing an entity, answer these questions:

1. Is the ID generated by the application before saving, or generated during the insert flow?
2. Does the entity have a version property?
3. Does the adapter in use support versioning and optimistic locking?
4. Should `save` choose insert/update automatically, or does business logic require create-only/update-only?
5. Could a pre-assigned ID not yet exist in the store?
6. If using `Persistable`, how is state restored when the entity is read back?
7. Can multiple threads or multiple instances create/update the same ID concurrently?

For KeyValue data, also check keyspace metadata. An entity can have a valid ID, yet if the keyspace resolves differently from when it was written, lookups will still not find the value. Entity information and mapping context must align with the adapter/store in use.

## Conclusion

`EntityInformation` supplies metadata about an entity and determines its newness state via `isNew`. KeyValue repositories use that result to choose insert or update when `save` is called. Under Spring Data's default strategy, a version property is evaluated before the ID; if there is no version property, a null ID or initial primitive value usually indicates a new entity.

`isNew` is not a check for whether the key exists in the Map or backend. In particular, an entity with a pre-assigned ID may be treated as not new even when the store has no data yet. `Persistable` lets you customize this rule, but requires managing state across both saving and reloading. When create-only or update-only behavior is needed, express that intent with the appropriate API and business rules while verifying the semantics of the actual adapter.

## References

- [Spring Data Commons — Persisting Entities](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
- [Spring Data Commons — Persistable API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/Persistable.html)
- [Spring Data Commons — EntityInformation API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/core/EntityInformation.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
