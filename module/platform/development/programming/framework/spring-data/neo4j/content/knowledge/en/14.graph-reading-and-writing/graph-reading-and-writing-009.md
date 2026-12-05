# No Dirty Checking: When Java Changes Are Written to Neo4j

## Lesson Objectives

After this lesson, you will be able to:

- Explain why modifying a Java entity does not automatically write changes to Neo4j.
- Identify which operations actually trigger data writes in Spring Data Neo4j (SDN).
- Distinguish the roles of `save()`, `@Transactional`, and transaction commit timing.
- Update nodes and relationships intentionally, and properly use the object returned from a save operation.
- Recognize situations where custom Cypher has modified the database while in-memory Java objects still hold stale data.

## 1. Modifying a Java Object Does Not Mean Modifying Neo4j Data

In a Spring Data Neo4j application, a Java entity is an object model representing nodes and relationships. When reading an entity from a repository, SDN queries Neo4j and maps the result into a Java object.

Once the object is instantiated, the application can modify its fields:

```java
Customer customer = customerRepository.findById("C-100")
    .orElseThrow();

customer.setDisplayName("An Nguyen");
```

The `setDisplayName` call only modifies the object sitting in application memory. Neo4j receives no automatic notification that a Java field changed.

Spring Data Neo4j does not provide automatic dirty checking like JPA/Hibernate. It does not maintain a persistence context that tracks every change on loaded entities to automatically emit update statements when a transaction ends.

To persist changes to Neo4j, the application must invoke an explicit write operation, typically:

- `repository.save(entity)`
- `neo4jTemplate.save(entity)`
- A Cypher write command via `@Query`, `Neo4jClient`, or a corresponding API.

If you merely mutate the object and return from the method, the data in Neo4j retains its old value.

## 2. The Read, Modify, and Write Flow

A standard update flow has three steps:

1. Read the entity from the repository.
2. Modify object state according to business logic.
3. Call `save()` so SDN writes the entity state to Neo4j.

```mermaid
flowchart TD
    A["Repository: findById()"] --> B["Neo4j returns data"]
    B --> C["SDN maps into Java entity"]
    C --> D["Service modifies Java fields"]
    D --> E{"Is a write operation called?"}
    E -->|"No"| F["Object changes only in memory"]
    E -->|"Yes: save() / Cypher"| G["SDN or driver sends write command"]
    G --> H["Neo4j updates graph"]
    H --> I["Transaction commit"]
```

Complete example:

```java
Customer customer = customerRepository.findById("C-100")
    .orElseThrow();

customer.setDisplayName("An Nguyen");

// Write entity state to Neo4j
Customer saved = customerRepository.save(customer);
```

Once `save()` completes successfully, SDN has executed the write operation in the active transaction. Without an enclosing transaction, a repository operation usually runs in a Spring Data-managed transaction. With an enclosing service transaction, the write joins that transaction and commits when the transaction completes successfully.

Distinguish two points in time:

- **Calling save:** the write request is executed within the transaction.
- **Commit:** the transaction is committed and changes become durable and visible to other transactions according to Neo4j's semantics.

Therefore, in a service annotated with `@Transactional`, `save()` may finish its write command before the service method returns, while the transaction only commits once the entire method completes successfully. If an error causes the transaction to roll back, changes inside that transaction are not committed.

## 3. Role of save() in a Repository

A repository extending `Neo4jRepository<T, ID>` provides `save()` to persist entities:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {
}
```

Assuming the `Customer` entity has a constructor taking code and name, you can use it as follows:

```java
Customer customer = new Customer("C-100", "An");
Customer savedCustomer = customerRepository.save(customer);
```

`save()` works for both new and existing entities. SDN uses identity metadata, version, and entity state to execute the appropriate save operation.

Do not treat `save()` as a command that updates only the single field you just modified. SDN maps the entity and its modeled relationships to generate the corresponding write operations. Consequently, you must understand the entity structure, relationship fields, and what data is supplied to the save call.

For instance, when updating an entity with mapped relationships, ensure the object graph contains the exact state the business logic intends to save. If you only have partial data, choose an appropriate query and update approach so you do not accidentally persist incomplete state or alter relationships unintentionally.

## 4. Placing save() in Services and Transactions

A service is normally the right place to combine reading, business validation, entity mutation, and saving within one unit of work.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public Customer renameCustomer(String id, String newName) {
        Customer customer = customerRepository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Customer not found: " + id)
            );

        customer.setDisplayName(newName);

        return customerRepository.save(customer);
    }
}
```

In this example:

- `findById()` reads data within the service transaction.
- The service checks existence and mutates the entity.
- `save()` issues an explicit write command.
- When the service method returns normally, the transaction commits.
- If an exception triggers a rollback under Spring configuration, the transaction's changes are discarded.

`@Transactional` defines transaction boundaries. It does not enable dirty checking and does not automatically save every object modified inside the method.

A single transaction can contain multiple reads and writes:

```java
@Transactional
public void transferOwnership(
        String customerId,
        String newOwnerId) {

    Customer customer = customerRepository.findById(customerId)
        .orElseThrow();

    Owner owner = ownerRepository.findById(newOwnerId)
        .orElseThrow();

    customer.setOwner(owner);

    customerRepository.save(customer);
}
```

Placing reads and writes inside the same transaction ensures operations belonging to the same business action commit or roll back as a unit. Even so, the save operation must still be called explicitly.

## 5. save() Returns the Saved Entity

An important practice is using the return value of `save()`, especially when the entity has auto-generated identifiers, versions, or uses an immutable model.

```java
Customer customer = new Customer("An");

Customer savedCustomer = customerRepository.save(customer);

System.out.println(savedCustomer.getId());
```

When saving a new entity, SDN may receive an ID assigned by Neo4j or apply a configured generator. The identifier value is synchronized onto the saved result. For versioned entities, the version value is likewise managed by the mapping mechanism.

For mutable entities, SDN may update writable fields on the object. For immutable entities, SDN may construct a new instance containing the updated values. Therefore, use the object returned from `save()` as the latest state:

```java
customer = customerRepository.save(customer);
```

Do not assume every entity retains the exact same object reference after saving. What matters is using the instance that reflects the outcome of the save operation.

## 6. Relationship Changes Also Require a Write Operation

Dirty checking does not apply only to node properties. Modifying a relationship collection or field in Java does not automatically update relationships in Neo4j either.

Example `Person` entity with a list of friends:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "KNOWS")
    private List<Person> friends = new ArrayList<>();

    public void addFriend(Person friend) {
        friends.add(friend);
    }
}
```

Modifying the collection:

```java
Person person = personRepository.findById("P-100")
    .orElseThrow();

Person friend = personRepository.findById("P-200")
    .orElseThrow();

person.addFriend(friend);
```

No relationship is written just because `addFriend()` was called. You must save the entity:

```java
Person savedPerson = personRepository.save(person);
```

Upon saving, SDN uses `@Relationship` metadata to map the associations in the object graph into relationships in Neo4j.

When removing an element from a collection, you must also invoke a write operation to instruct SDN to synchronize the relationship state according to the mapped model. Be careful with partially populated object graphs: if the business action only wants to update a single relationship, a clearly scoped Cypher statement may be easier to control than saving an incomplete aggregate.

## 7. Neo4jTemplate Also Requires an Explicit Write Operation

If you do not use a repository, the application can call `Neo4jTemplate`:

```java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerWriter {

    private final Neo4jTemplate neo4jTemplate;

    public CustomerWriter(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    @Transactional
    public Customer update(Customer customer) {
        customer.setDisplayName("An Nguyen");
        return neo4jTemplate.save(customer);
    }
}
```

`Neo4jTemplate.save()` is an explicit write operation. Mutating the object beforehand does not trigger a write on its own; it is the `save()` call that instructs SDN to persist the entity.

You can choose repositories when you want familiar CRUD APIs and templates when you need more flexible data-layer control. Both still follow the same principle: mutating a Java object and writing to Neo4j are two separate actions.

## 8. Custom Cypher Updates the Graph Without Automatically Syncing Java Objects

A Cypher query can update a node or relationship directly:

```cypher
MATCH (c:Customer {id: $id})
SET c.displayName = $newName
RETURN c
```

When executing this query via `@Query`, `Neo4jClient`, or the driver, data in Neo4j is updated within the transaction. However, a `Customer` object previously loaded into memory does not automatically update to match the Cypher result.

For example:

```java
Customer customer = customerRepository.findById("C-100")
    .orElseThrow();

customerRepository.renameWithCypher("C-100", "An Nguyen");

// The previously read object does not automatically receive the new value.
System.out.println(customer.getDisplayName());
```

If you need the latest state, use the query's mapped return value when appropriate, or reload the entity:

```java
Customer refreshed = customerRepository.findById("C-100")
    .orElseThrow();
```

Do not hold onto an old object and assume it always reflects the latest data in Neo4j. When multiple write paths exist, in-memory data can become stale after another query updates the graph.

## 9. @Version Is Not Dirty Checking

SDN supports optimistic locking via a `@Version` field. Version detects when an entity has been modified by another transaction since it was read.

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    @Version
    private Long version;

    private String displayName;
}
```

When saving an entity, SDN can use the version to verify consistency and update the version. If an update no longer matches the current version, the save operation can fail with an optimistic locking error.

However, `@Version` does not track individual field changes and does not automatically issue a write command when the object changes. It only participates in concurrency control when the application executes a properly managed save operation.

Custom Cypher queries also do not automatically inherit the full optimistic-locking behavior of `save()`. If a custom query updates a versioned entity, incorporate the version condition and increment rule into the query or choose an appropriate update mechanism.

## 10. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Calling a setter immediately updates Neo4j data | A setter only changes the Java object in memory |
| Having `@Transactional` automatically saves every entity | Transactions manage commit/rollback; an explicit write operation is still required |
| The repository automatically detects which fields are dirty | SDN does not provide automatic dirty checking like JPA/Hibernate |
| Calling `findById()` and modifying the object is enough | You must call `save()` or an explicit write command |
| Modifying a relationship collection syncs automatically | A write operation is required for SDN to update the graph |
| Custom Cypher automatically updates already-read objects | Existing Java objects keep their prior state until updated or reloaded |
| `@Version` enables dirty checking | Version supports optimistic locking, not automatic change tracking |
| Transaction commit means SDN saved all objects | Only write operations actually executed within the transaction are committed |

## 11. Checklist When Data Is Not Updated

When you see that a Java object changed but Neo4j still holds the old value, check in order:

1. Identify where the field was modified: setter, collection, mapper, or business logic.
2. Check whether `repository.save()`, `neo4jTemplate.save()`, or a write Cypher query was actually called.
3. Verify the write call actually executed, especially when using reactive APIs.
4. Check whether the transaction rolled back due to an exception or optimistic locking failure.
5. Check whether the entity has the right ID and mapping metadata.
6. If using custom Cypher, confirm the query includes `SET`, `CREATE`, `MERGE`, or the appropriate write clause.
7. Re-read the node or relationship from Neo4j to verify the committed state.

With reactive APIs, operations are typically represented as `Mono` or `Flux`; publishers are lazy and must be subscribed to or chained into the framework pipeline before the query runs. Simply creating a `Mono` from `save()` and discarding the return value does not mean the write ran. In reactive applications, wire the publisher into the execution chain and use the corresponding reactive transaction manager.

## 12. Self-Check Questions

1. Why does changing a Java field not automatically update the node in Neo4j?
2. How does dirty checking in JPA differ from entity saving in Spring Data Neo4j?
3. Which calls typically trigger writing an entity through a repository?
4. What does `@Transactional` manage, and what does it not do automatically?
5. Why should you use the result returned from `save()`?
6. Does modifying a collection annotated with `@Relationship` automatically write the relationship?
7. After a custom Cypher query updates a node, does a previously read Java object update automatically?
8. What is the role of `@Version`, and why does it not replace dirty checking?
9. In a reactive application, why must you pay attention to subscribing to the publisher from `save()`?

## Conclusion

Spring Data Neo4j does not automatically track changes on Java entities to write data when a transaction ends. Modifying fields or relationships in memory only mutates the object. The application must call `repository.save()`, `Neo4jTemplate.save()`, or execute an explicit Cypher write command.

`@Transactional` defines commit and rollback boundaries for database operations; it does not replace the write call. Save entities after modifying them, use the result returned from `save()`, manage relationships intentionally, and reload data when custom Cypher or another write path may have made in-memory objects stale.
