# @GeneratedValue and ID Generation Strategies

## Lesson Objectives

After this lesson, you will be able to:

- Explain the roles of `@Id` and `@GeneratedValue` in Spring Data Neo4j.
- Distinguish between Neo4j-assigned internal IDs, application-generated external IDs, and application-assigned business keys.
- Configure the built-in UUID generator or a custom ID generator.
- Recognize the limitations of internal IDs and how to ensure key uniqueness.
- Understand why entities using a business ID need a `@Version` field so Spring Data Neo4j can distinguish new and persisted states.

## 1. Why Does an Entity Need an ID?

In Neo4j, a node can be identified by its labels and properties. However, the object mapping layer needs a stable way to determine which node corresponds to a specific Java instance. Spring Data Neo4j (SDN) uses the entity's identifier field to track reading, updating, and saving data.

For example, two nodes both carrying the `Person` label and the same name "An" can still be two different people. Names are not necessarily unique and can change. Therefore, the application needs a dedicated identifier property, such as a customer code, a UUID, or a Neo4j-managed ID.

The two main annotations are:

- **`@Id`:** marks the property that SDN uses as the entity's identifier.
- **`@GeneratedValue`:** specifies that the identifier value is generated automatically and selects the generation mechanism.

`@GeneratedValue` must be paired with `@Id`. If only `@Id` is used, the application is responsible for assigning the identifier value before saving the entity.

```java
@Node("Person")
public class Person {

    @Id
    private String personCode;

    private String name;
}
```

In this example, `personCode` is an application-provided identifier. If you want SDN to use an ID generation mechanism, you can add `@GeneratedValue` and choose an appropriate strategy.

## 2. Generating Internal IDs with Neo4j

The simplest approach is to use `@Id` together with `@GeneratedValue` without specifying a generator:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

When no other generator is configured, SDN uses the default internal ID mechanism. Neo4j assigns an ID when the node is created; SDN receives that value and assigns it to the entity's `id` field. The application does not need to generate a value for this field itself.

You should use the wrapper type `Long` instead of the primitive type `long`. A `null` value indicates that the entity does not yet have an ID and helps distinguish the new state before saving. With a primitive type, the default value `0` can blur the line between an unassigned state and a valid numeric value.

### 2.1. What Is an Internal ID Actually?

An internal ID is a technical identifier managed by Neo4j. It is not a regular property stored on the node. In the current mapping approach, a `Long` field used with `@GeneratedValue` corresponds to the internal node ID; a `String` field used with the internal generator corresponds to the `elementId` in Neo4j 5 and later.

Because this is a database-internal identifier, it should not be treated as a long-lived business code. Internal IDs can be reused after nodes are deleted and are not stable keys for sharing across multiple systems, embedding in public URLs, or using as identifiers in integration events.

Internal IDs are suitable when:

- The application only needs a technical identifier for SDN to manage entities.
- The ID does not need to appear in API contracts or be retained long-term by other systems.
- The ID's lifecycle is tightly bound to data within a single Neo4j database.

Do not use internal IDs as customer codes, order codes, or cross-system reference keys. If an external system stores this ID and keeps referencing it after data is migrated, restored, or recreated, the link may no longer be reliable.

### 2.2. An Internal ID Is Not a Node Property

With internal IDs, the identifier field in Java exists for mapping purposes. It does not appear as a regular property on the node and cannot be renamed with `@Property`.

For example, the following declaration does not mean Neo4j will store a `personId` property:

```java
@Id
@GeneratedValue
@Property("personId")
private Long id;
```

If you need a code stored directly on the node so other systems can query it, use an external ID or a business ID. Do not confuse an entity's internal ID field with an application-managed property.

## 3. Generating External IDs with UUIDs

When an ID needs to be stable and generated across multiple application instances, a common choice is a UUID. SDN provides `UUIDStringGenerator` out of the box, which generates a string UUID value for each new entity.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.support.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String name;

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
```

Here, `UUIDStringGenerator.class` specifies the generator that SDN uses. The value is generated on the application side and stored as a property on the node. Therefore, unlike an internal ID, a UUID ID can be read like any data property and can be renamed with `@Property` if needed.

For example, the node might hold data like:

```cypher
(:Person {
    id: '7f4b8d7a-2c19-4f21-9c7a-6f9d8b2a1c30',
    name: 'An'
})
```

The UUID string in the example merely illustrates the format. During actual persistence, the generator produces a new value.

UUIDs are suitable when:

- The ID needs to be generated before sending data to Neo4j.
- Multiple application instances can create entities concurrently.
- The ID needs to be used in APIs, messages, or cross-service communication.
- You want to avoid relying on a centralized sequential counter.

UUIDs are longer than integer IDs and harder for humans to read. Although UUID collision probability is designed to be extremely low, the application should still establish a unique constraint in Neo4j to protect data integrity.

## 4. Defining a Custom ID Generation Strategy

When ID generation rules have custom requirements—such as adding a prefix by node type, generating per-tenant codes, or integrating with an ID allocation service—you can implement `IdGenerator`.

SDN defines the `IdGenerator<T>` interface. The generator receives the entity's primary label and the instance being saved, and returns an ID of the corresponding type.

For example, a generator that creates a string ID prefixed with the label and a UUID part:

```java
import java.util.Locale;
import java.util.UUID;

import org.springframework.data.neo4j.core.schema.IdGenerator;

public class PersonIdGenerator implements IdGenerator<String> {

    @Override
    public String generateId(String primaryLabel, Object entity) {
        return primaryLabel.toLowerCase(Locale.ROOT)
                + "-"
                + UUID.randomUUID();
    }
}
```

The entity declares the generator via the `generatorClass` attribute:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue(generatorClass = PersonIdGenerator.class)
    private String id;

    private String name;
}
```

The generator in the example is a standalone class that SDN can instantiate without needing access to other beans. For a generator that depends on Spring services, you can register the generator as a bean and reference it using `generatorRef`:

```java
@Component("personIdGenerator")
public class PersonIdGenerator implements IdGenerator<String> {

    private final IdAllocationService allocationService;

    public PersonIdGenerator(IdAllocationService allocationService) {
        this.allocationService = allocationService;
    }

    @Override
    public String generateId(String primaryLabel, Object entity) {
        return allocationService.nextId(primaryLabel);
    }
}
```

Declaration on the entity:

```java
@Id
@GeneratedValue(generatorRef = "personIdGenerator")
private String id;
```

A generator referenced by `generatorRef` must be a bean in the Spring `ApplicationContext` and implement `IdGenerator`. This is useful when ID allocation needs to invoke a service or use logic already configured in the application.

### 4.1. Avoiding Local Counters in Multi-Instance Environments

A common toy example uses `AtomicInteger` to increment sequence numbers. That works in demos or single-instance scopes, but does not guarantee uniqueness when the application runs multiple instances. Each instance has its own counter, so two machines can both generate `person-1`.

In distributed systems, the generator must have a mechanism that guarantees uniqueness across processes and restarts. You can use UUIDs, a centralized ID allocation service, a safely managed sequence, or an algorithm with partitioned ID spaces. If the generator relies on Neo4j or an external service, design error handling, concurrency, and retry logic carefully.

Do not assume that implementing `IdGenerator` automatically guarantees unique IDs. Responsibility for designing the algorithm and controlling conflicts still belongs to the application.

## 5. Using Application-Assigned Business IDs

Not every ID needs to be auto-generated. If the business domain already has a stable, unique key, the application can assign that value and annotate it with `@Id` without `@GeneratedValue`.

For example, a customer code issued by a business system:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Customer")
public class Customer {

    @Id
    @Property("customerCode")
    private String code;

    @Version
    private Long version;

    private String displayName;

    protected Customer() {
    }

    public Customer(String code, String displayName) {
        this.code = code;
        this.displayName = displayName;
    }

    public String getCode() {
        return code;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Here, `code` is the business ID. The value must be supplied before calling the repository or template to save the entity. `@Property("customerCode")` maps the Java property `code` to the `customerCode` property on the node.

### 5.1. Why Do Business IDs Need `@Version`?

When the ID already has a value upon object creation, SDN cannot rely solely on whether the ID is null to tell a new entity apart from an already saved entity. Therefore, when using a business ID, SDN requires a `@Version` field to determine the entity's state.

The version field also supports optimistic locking. When an entity is updated, SDN checks the current version and increments it after a successful write. If another process has already updated the same entity in the meantime, an operation with the stale version can fail with `OptimisticLockingFailureException`. The application must reload the latest data before deciding whether to retry.

Do not manually assign or increment the version field in business code. Let SDN manage this field.

### 5.2. Choosing Business Keys Carefully

A business key has direct meaning in the business domain, such as a customer code issued by an authoritative system. The advantage is that the ID is intuitive and can be used in business communication. However, the business key must truly be stable and unique.

Person names, emails, or phone numbers can change, be shared, or be reused. They are usually not good choices for a primary ID if the business does not guarantee their uniqueness and lifecycle.

If a business key changes, updating the identifier can affect references and integrations. When you are unsure whether a property will remain stable throughout the entity's lifecycle, a surrogate key such as a UUID is usually a safer choice.

## 6. Ensuring Uniqueness in Neo4j

A generator producing ID values on the application side does not replace database constraints. To prevent two nodes with the same label from sharing the same business ID or UUID, create an appropriate unique constraint.

Example with customer code:

```cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (customer:Customer)
REQUIRE customer.customerCode IS UNIQUE
```

This constraint ensures that nodes with the `Customer` label cannot share the same `customerCode` value when that property is set. The application must still validate inputs and handle constraint violation errors on save.

You can check for duplicate data before creating the constraint:

```cypher
MATCH (customer:Customer)
WITH customer.customerCode AS code, count(*) AS total
WHERE code IS NOT NULL AND total > 1
RETURN code, total
ORDER BY total DESC
```

If the query returns results, resolve the duplicate records before creating the unique constraint. Constraint management should be carried out through migrations or the project's schema management process so development, testing, and production environments stay consistent.

## 7. Comparing ID Strategies

| Strategy | Declaration | Pros | Considerations |
| --- | --- | --- | --- |
| Internal ID | `@Id @GeneratedValue Long id` | Simple configuration, Neo4j assigns ID | Tied to the database; do not use as a long-lived reference code |
| Internal element ID | `@Id @GeneratedValue String id` | String format managed by Neo4j | Still an internal identifier, not a business property |
| External UUID | `@Id @GeneratedValue(UUIDStringGenerator.class) String id` | Generated independently of internal ID, suitable for multi-service integration | Longer, requires a constraint and management as a property |
| Custom generator | `generatorClass` or `generatorRef` | Flexible per application rules | Must ensure uniqueness, concurrency safety, and error handling yourself |
| Business ID | `@Id String code` | Carries business meaning, easy to look up | Must be stable and unique; requires `@Version` |

No single strategy fits every system. Choose based on where the ID is used, how the application is deployed, integration requirements, and how likely the business data is to change.

## 8. ID Lifecycle When Saving an Entity

For entities using an internal ID, the ID is typically absent before saving. After the repository saves successfully, SDN receives the ID from Neo4j and assigns it back to the saved entity.

```java
Person person = new Person("An");

Person savedPerson = personRepository.save(person);

Long generatedId = savedPerson.getId();
```

Overview flow:

```mermaid
flowchart TD
    A["Create new entity"] --> B{"ID Strategy"}
    B -->|"Internal ID"| C["Leave ID null"]
    B -->|"UUID / generator"| D["SDN invokes generator"]
    B -->|"Business ID"| E["Application assigns key"]
    C --> F["Repository / Template save"]
    D --> F
    E --> F
    F --> G["Neo4j writes node"]
    G --> H["SDN syncs ID and version"]
    H --> I["Entity ready for use"]
```

For immutable entities with a `final` ID field, the application needs to provide a mechanism to create a new instance containing the ID after saving, commonly called a *wither*. For mutable entities, SDN can assign the ID through a setter or an appropriate mapping mechanism.

When using a UUID generator, the ID is generated on the application side during saving. With a business ID, the value exists beforehand. Therefore, how entities are initialized and how new entities are recognized depend on the chosen strategy.

## 9. Common Mistakes

| Mistake | Consequence or Resolution |
| --- | --- |
| Using `@GeneratedValue` without `@Id` | SDN has no identifier field to apply the strategy to |
| Manually assigning a value to an internal ID field | Breaks assumptions about Neo4j-managed IDs; leave this field unset when creating a new entity |
| Using an internal ID as a long-lived API key | The ID may no longer match after deletion, restoration, or data migration |
| Using a business ID without `@Version` | SDN lacks the version information needed to distinguish new and persisted entities |
| Using a name or email as an ID without ensuring stability | Conflicts may arise or identifiers may have to be changed |
| Generating IDs with an in-memory counter across multiple instances | Instances can generate the same value |
| Trusting only the generator without a unique constraint | Duplicate data can still slip in on concurrency bugs or algorithm errors |
| Manually updating the `@Version` field | Can break optimistic locking; let SDN manage it |

## 10. Self-Check Questions

1. How do `@Id` and `@GeneratedValue` differ in role?
2. When using only `@Id @GeneratedValue`, which ID generation mechanism does SDN use by default?
3. Why should Neo4j's internal ID not be used as a business code or public reference key?
4. What kind of ID does `UUIDStringGenerator` create, and how does it differ from an internal ID?
5. When should you implement a custom `IdGenerator` or register a generator using `generatorRef`?
6. Why can a generator using an in-memory counter produce duplicate IDs when the application runs multiple instances?
7. Why does an entity using a business ID need a `@Version` field?
8. How does a unique constraint in Neo4j protect data when two save operations use the same ID?

## Conclusion

`@Id` defines the field that identifies an entity; `@GeneratedValue` specifies how that value is created. SDN supports Neo4j-assigned internal IDs, external generators like UUID, custom generators via `IdGenerator` or beans, and application-assigned business IDs.

Internal IDs are convenient for technical identification within the scope of a database. UUIDs or a well-designed generator help applications create stable IDs for integration. Business IDs work well when the business domain has a truly unique and rarely changing key; in that case, `@Version` is needed so SDN can manage entity state and optimistic locking.

When choosing a strategy, determine where the ID is used, who creates it, whether it can change, and what mechanism guarantees uniqueness. Combining an appropriate generator with a unique constraint in Neo4j will help the data layer manage identity more consistently.
