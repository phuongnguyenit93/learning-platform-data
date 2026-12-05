# Customizing IdGenerator with generatorClass or generatorRef

## Lesson Objectives

When saving a node entity with Spring Data Neo4j (SDN), the application needs an identifier to recognize the node in subsequent reads and updates. For simple cases, the default ID generation mechanism may suffice. When the system requires business codes, UUIDs, or a custom ID generation rule, SDN lets you declare a custom generator via `@GeneratedValue`.

This lesson explains how to implement `IdGenerator<T>`, how to attach a generator to an `@Id` field using `generatorClass` or `generatorRef`, and how to choose between the two configuration styles. You will also learn how to enforce ID uniqueness, test generators, and avoid common pitfalls when running applications across multiple instances.

## 1. Role of IdGenerator in Spring Data Neo4j

A node typically has business properties such as name, email, or status. Beyond those properties, the application needs a stable identifier to locate the right node. In SDN, the field annotated with `@Id` is the entity's identifier field. `@GeneratedValue` instructs SDN to generate a value for this field when creating a new entity for which the application has not supplied an ID.

Example of an entity using a string ID:

```java
@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private String id;

    private String name;

    // Constructors, getters, and setters are omitted.
}
```

When a custom rule is needed, implement `org.springframework.data.neo4j.core.schema.IdGenerator<T>`. The generator receives the node's primary label and the entity being saved, then returns a value compatible with the ID field type.

```java
public interface IdGenerator<T> {

    T generateId(String primaryLabel, Object entity);
}
```

Where:

- `T` is the ID value type returned by the generator, such as `String`, `Long`, or another suitable type.
- `primaryLabel` is the primary label that SDN uses for the node entity.
- `entity` is the entity object being processed; the generator can read needed data from this object if the ID generation rule depends on business data.

A custom generator replaces the default ID generation mechanism for the declared field. It does not create any new node or relationship type. The returned value is used as the entity's identifier and stored by SDN according to the configured ID strategy.

## 2. Writing a Custom IdGenerator

A common use case is generating string UUIDs. UUIDs fit well when multiple applications or instances can create nodes concurrently without requesting sequence numbers from a shared counter.

```java
import java.util.UUID;

import org.springframework.data.neo4j.core.schema.IdGenerator;

public class CustomerIdGenerator implements IdGenerator<String> {

    @Override
    public String generateId(String primaryLabel, Object entity) {
        return "CUS-" + UUID.randomUUID();
    }
}
```

The generator above returns a code prefixed with `CUS-`, followed by a UUID. The prefix makes IDs easy to recognize in logs or cross-system exchanges. The UUID provides a random component with a very low collision probability; if the system requires uniqueness guarantees at the data layer, you still need a uniqueness constraint in Neo4j.

The `primaryLabel` parameter is useful when a generator is shared across multiple entity types. For instance, the generator can choose a prefix based on the primary label. Standardize the rule converting labels to prefixes and handle labels not in the supported list.

```java
public class LabelBasedIdGenerator implements IdGenerator<String> {

    @Override
    public String generateId(String primaryLabel, Object entity) {
        String prefix = switch (primaryLabel) {
            case "Customer" -> "CUS";
            case "Order" -> "ORD";
            default -> "NODE";
        };

        return prefix + "-" + UUID.randomUUID();
    }
}
```

This snippet uses modern Java switch expressions. If the project uses an older Java version, replace it with a `switch` statement or corresponding `if` branches.

Keep generators simple, fast, and predictable. Avoid performing network calls, separate database queries, or business state mutations inside `generateId`. ID generation should finish quickly and avoid creating hard-to-rollback side effects if the node-saving transaction fails.

## 3. Registering a Generator with generatorClass

The first approach is to specify the class implementing `IdGenerator` directly in the `@GeneratedValue` annotation:

```java
@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue(generatorClass = CustomerIdGenerator.class)
    private String id;

    private String name;

    // Constructors, getters, and setters are omitted.
}
```

SDN uses the declared class to instantiate the generator. This fits standalone generators that do not need Spring-managed dependencies. Provide a constructor that the framework's instantiation mechanism can invoke, and do not design this generator around Spring constructor injection.

The advantage of `generatorClass` is that the configuration sits right on the entity, making it immediately clear which generator applies. The drawback is that the generator class cannot easily receive Spring dependencies such as services, configuration, or external clients. If the generator needs those dependencies, consider registering it as a bean and using `generatorRef`.

You can reuse one generator class across multiple entities if the ID generation rule is the same. However, check the label and ID type to avoid producing codes incompatible with the target entity.

## 4. Registering a Generator with generatorRef

The second approach is to register the generator as a Spring bean, then reference the bean by name in `@GeneratedValue`. This is useful when the generator requires Spring-managed configuration or dependencies.

Registering the bean:

```java
@Configuration
public class IdGeneratorConfiguration {

    @Bean("customerIdGenerator")
    public IdGenerator<String> customerIdGenerator() {
        return new CustomerIdGenerator();
    }
}
```

Entity referencing that bean:

```java
@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue(generatorRef = "customerIdGenerator")
    private String id;

    private String name;

    // Constructors, getters, and setters are omitted.
}
```

The name in `generatorRef` must match the bean name registered in the Spring `ApplicationContext`. If the bean is declared with `@Component("customerIdGenerator")`, the reference name must match that exact name.

When the generator needs dependencies, you can register the implementation itself via component scanning. This is an alternative to the factory method in the previous example; do not register two beans with the same name simultaneously:

```java
@Component("customerIdGenerator")
public class CustomerIdGenerator implements IdGenerator<String> {

    private final CustomerCodePolicy codePolicy;

    public CustomerIdGenerator(CustomerCodePolicy codePolicy) {
        this.codePolicy = codePolicy;
    }

    @Override
    public String generateId(String primaryLabel, Object entity) {
        return codePolicy.createCustomerId();
    }
}
```

In this example, `CustomerCodePolicy` is a business component provided by the application. The generator obtains the code according to the injected policy, while SDN simply looks up the matching bean by reference name. If you choose a factory method instead of `@Component`, declare a `CustomerCodePolicy` parameter on the `@Bean` method and pass it into the generator's constructor.

A generator bean is typically shared across the application context. Therefore, design it to be stateless or ensure it is thread-safe. Do not store an incrementing counter in a regular instance variable because multiple requests can call it concurrently and multiple application instances can run in parallel.

## 5. Comparing generatorClass and generatorRef

Both attributes let SDN use a custom `IdGenerator` implementation, but how the generator is supplied differs:

| Criterion | `generatorClass` | `generatorRef` |
|---|---|---|
| Configuration style | Pass the class in the annotation | Pass the Spring bean name |
| Instance creation source | Framework instantiates the generator class | Spring manages the bean |
| Dependency injection | Not suitable for Spring constructor injection | Supports dependency injection |
| Configuration location | Attached directly to the entity | Bean declared in Spring configuration |
| Suitable when | Simple, self-contained generator | Generator needs services, policies, or configuration |
| What to check | Class instantiability | Bean name and bean type |

Choose `generatorClass` for simple generators like UUIDs or self-contained rules. Choose `generatorRef` when you want to leverage Spring dependency injection, environment-specific configuration, or swap implementations via bean configuration.

On a single ID field, configure one clear way to reference the generator. Do not declare both strategies at the same time on one field because they represent two different generator selection mechanisms and make the configuration ambiguous.

## 6. ID Types, Uniqueness, and Constraints in Neo4j

The generator's generic type must be compatible with the ID field type. For example:

```java
@Id
@GeneratedValue(generatorClass = CustomerIdGenerator.class)
private String id;
```

must be paired with a generator implementing `IdGenerator<String>`. If the ID field is `Long`, the generator must return `Long` and have an appropriate value generation rule.

Do not confuse an application-generated business ID with Neo4j's internal ID. The internal ID is a database node-management detail; applications should generally use a stable business code such as a UUID when exposing identifiers publicly, synchronizing data, or referencing nodes from other systems. Do not use internal IDs as long-lived business codes.

A generator does not replace uniqueness constraints in the database. For instance, to ensure `Customer.id` does not duplicate among nodes with the `Customer` label, create a uniqueness constraint:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.id IS UNIQUE;
```

The constraint lets Neo4j reject data violating uniqueness even if there is a bug in the generator, data is written by another application, or multiple requests race. Create constraints matching your Neo4j version and existing data before rolling changes out to production.

If the generator uses prefixes by node type, you should still have separate constraints for each corresponding label and property. Prefixes reduce the risk of collisions across ID domains, but they are not a uniqueness enforcement mechanism.

## 7. When the Generator Is Invoked and Key Considerations

A custom generator handles ID creation for new entities. For entities that already have an ID, SDN uses the existing identifier to recognize the entity according to the mapping strategy. Therefore, do not arbitrarily change the ID of an already persisted entity as if it were a regular property.

Key points to control:

- **Return value:** Do not return `null`, an empty string, or a value incompatible with the ID field type.
- **Uniqueness:** Choose an algorithm suited to the node count and instance count; create a uniqueness constraint so the database protects the data.
- **Stability:** An issued ID must stay unchanged throughout the node's lifecycle. Do not generate a new ID on every update.
- **Concurrency:** Do not rely on an in-memory counter if the application runs multiple threads or multiple instances.
- **Performance:** Avoid calling external services or performing expensive work inside the generator.
- **Scope:** If a generator is shared across multiple entities, inspect `primaryLabel` and each entity's ID type.
- **Spring configuration:** With `generatorRef`, verify the bean exists, has the exact name, and implements `IdGenerator<T>`.

If sequential or domain-scoped allocation is required, use an atomic allocation mechanism shared across instances. An `AtomicLong` variable in a single process cannot guarantee uniqueness across application restarts or multiple instances.

## 8. Testing IdGenerator and Entity Mapping

You can unit-test the generator independently to verify its output is valid:

```java
class CustomerIdGeneratorTest {

    private final CustomerIdGenerator generator =
            new CustomerIdGenerator();

    @Test
    void shouldGenerateCustomerId() {
        String id = generator.generateId("Customer", new Customer());

        assertNotNull(id);
        assertTrue(id.startsWith("CUS-"));
    }

    @Test
    void shouldGenerateDifferentIdsForDifferentCalls() {
        String first = generator.generateId("Customer", new Customer());
        String second = generator.generateId("Customer", new Customer());

        assertNotEquals(first, second);
    }
}
```

For a UUID-based generator, asserting non-equality across two calls checks basic behavior; it is not a mathematical proof against collisions.

Alongside unit tests, add integration tests with Neo4j to verify the full flow:

1. Save a new entity with `@Id` and `@GeneratedValue`.
2. Confirm SDN assigns the ID according to the configured generator.
3. Read the entity back via the repository and confirm the data is found by that ID.
4. Save multiple entities and confirm IDs do not collide.
5. Verify the database uniqueness constraint when conflicting data occurs.
6. With `generatorRef`, initialize the application context to verify the bean name and dependency injection work.

If switching from the default generator to a business ID, consider existing data and a migration strategy. Adding a new generator does not automatically convert IDs on old nodes.

## 9. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Generator not found | `generatorRef` name does not match bean name | Check bean name in Spring configuration and annotation |
| Cannot instantiate generator class | Class does not meet framework instantiation requirements | Use a self-contained generator class or switch to a bean via `generatorRef` |
| Wrong ID type | Generic type of `IdGenerator<T>` does not match ID field | Align return type and field type |
| Duplicate IDs under high load | ID generation algorithm relies on local state or small value space | Use UUID or an atomic distributed allocation mechanism; add a uniqueness constraint |
| ID changes on update | Generator is invoked or reassigned at the wrong lifecycle stage | Generate IDs only for new entities and keep IDs stable |
| Generator performs heavy external operations | ID generation logic depends on external services or another database | Separate ID allocation from business side effects |
| Using internal ID as a public code | Confusing storage details with business identity | Use a stable application ID if external references are needed |

## 10. Self-Check

1. Which parameters does `IdGenerator<T>` receive in the `generateId` method?
2. When should you choose `generatorClass` instead of `generatorRef`?
3. Why is a generator that needs Spring dependencies usually suited for `generatorRef`?
4. If the ID field has type `String`, which generic type should the generator implement `IdGenerator` with?
5. Why can using an in-memory counter produce duplicate IDs when deploying multiple instances?
6. Can a generator replace Neo4j's uniqueness constraint?
7. When an entity already has an ID and is being updated, why should you not regenerate its ID?

Try implementing a UUID generator using `generatorClass`, then switch to a named bean using `generatorRef`. Save multiple entities through the repository, read them back by ID, and verify the constraint in Neo4j to confirm the identity strategy works properly.
