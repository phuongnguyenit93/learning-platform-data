# Combining Template with Converters, Callbacks, and Transactions

`Neo4jTemplate` is Spring Data Neo4j's data access API for cases where you need to call operations directly from a service or custom repository fragment without managing entity mapping manually. The template uses domain metadata to read, save, and map nodes and relationships. When combined with custom converters, entity callbacks, and Spring transactions, you can normalize data at the right moment, handle custom Java types, and group multiple graph operations into a consistent unit of work.

This lesson focuses on three collaborating mechanisms: **converters** transform data types between Java and Neo4j, **callbacks** intervene before writing or after reading entities, and **transactions** define commit/rollback boundaries for operations executed through the template.

## 1. Role of Neo4jTemplate

In a Spring Data Neo4j application, data can be accessed via repositories or `Neo4jTemplate`. Repositories fit CRUD contracts and named queries. The template fits when a service needs domain-typed operations, combines multiple reads/writes, or runs custom Cypher while still wanting SDN to map results into entities.

Some commonly used imperative operations:

| Operation | Example API | Purpose |
|---|---|---|
| Read by ID | `findById(id, Person.class)` | Returns `Optional<Person>` |
| Read multiple IDs | `findAllById(ids, Person.class)` | Loads entities by a list of identifiers |
| Read by Cypher | `findAll(query, parameters, Person.class)` | Runs custom Cypher and maps results to `Person` |
| Save entity | `save(person)` | Saves the entity along with its mapped relationships |
| Save multiple entities | `saveAll(people)` | Saves a collection of entities |
| Count entities | `count(Person.class)` | Counts entities by domain type |
| Delete entity | `delete(person)` | Deletes an entity according to SDN mapping rules |

Example usage in a service:

```java
import org.springframework.data.neo4j.core.Neo4jTemplate;

@Service
public class PersonService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Optional<Person> findPerson(String personId) {
        return neo4jTemplate.findById(personId, Person.class);
    }

    public Person save(Person person) {
        return neo4jTemplate.save(person);
    }

    public long countPeople() {
        return neo4jTemplate.count(Person.class);
    }
}
```

`Neo4jTemplate` knows the `Person` domain type, so it can use mapping metadata to convert data from Neo4j into Java objects and vice versa. If a query returns non-entity results or requires custom per-column mapping, `Neo4jClient` is usually more appropriate because it works directly with records.

## 2. Running custom Cypher while still mapping entities

The template supports Cypher queries as strings or Cypher-DSL statements, along with a parameter map. Example of finding active people:

```java
public List<Person> findActivePeople(String city) {
    String query = """
        MATCH (p:Person)
        WHERE p.status = $status
          AND p.city = $city
        RETURN p
        """;

    Map<String, Object> parameters = Map.of(
        "status", "ACTIVE",
        "city", city
    );

    return neo4jTemplate.findAll(query, parameters, Person.class);
}
```

Parameters are passed separately from the Cypher string. `RETURN p` returns the root node so SDN maps it to `Person`. If the entity has relationships that must be loaded, the query must return enough nodes and relationships required for mapping; returning a partial graph and then using that entity to write back can lose unloaded relationships.

When using the template with Cypher-DSL, you can build a `Statement` and pass it together with the parameter map to the corresponding `findAll` or `findOne` overload. This is useful when patterns are constructed dynamically in code and you want to avoid query string concatenation.

## 3. Default converters and when a custom converter is needed

Spring Data Neo4j already supports many common Java types such as `String`, `Long`, `Integer`, `Double`, `Boolean`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `UUID`, enums, and supported spatial types. Before writing a new converter, verify whether the type is already mapped out of the box.

A custom converter is needed when:

- The domain uses custom value objects, such as `EmailAddress`, `PhoneNumber`, or `Money`.
- Data in Neo4j is in a legacy format that needs conversion to a new Java type.
- A property requires a specialized storage format differing from default conversion.
- Custom query parameters use a custom type and need conversion into a Neo4j Java Driver `Value`.

There are two common configuration scopes:

1. A global converter for a domain type, registered in `Neo4jConversions`.
2. A converter applied only to a specific field using `@ConvertWith`.

## 4. Registering a global converter via Neo4jConversions

Suppose the domain uses an `EmailAddress` value object, while Neo4j stores the email as a string property. You can implement `GenericConverter` to convert bidirectionally between `EmailAddress` and the Driver's `Value`:

```java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
```

```java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public class EmailAddressConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
            new ConvertiblePair(EmailAddress.class, Value.class),
            new ConvertiblePair(Value.class, EmailAddress.class)
        );
    }

    @Override
    public Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType) {

        if (source instanceof EmailAddress email) {
            return Values.value(email.value());
        }

        if (source instanceof Value value) {
            return value.isNull() ? null : new EmailAddress(value.asString());
        }

        throw new IllegalArgumentException("Unsupported conversion for this email type");
    }
}
```

Register the converter with Spring:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(List.of(new EmailAddressConverter()));
    }
}
```

When `EmailAddress` appears in an entity or in supported query parameters, SDN can use the registered converter to convert between the domain type and Neo4j values. For entity properties, both write and read directions are needed. If a converter only serves one-way parameter writing for custom queries, you can register the appropriate one-way conversion pair.

When converting between ordinary Java types instead of Driver `Value`, explicitly declare the read/write direction using `@ReadingConverter` or `@WritingConverter` if Spring cannot infer the direction automatically. Avoid registering an ambiguous converter such as `String` to `Long` without a clear direction, as it may affect other string fields across the application.

## 5. Applying a converter to a single property with @ConvertWith

If only one field requires a special format, do not alter how every property of that type is mapped across the application. `@ConvertWith` lets you attach a `Neo4jPersistentPropertyConverter` directly to a field on a node entity or relationship properties class.

For example, only `Customer`'s `contactEmail` property uses `EmailAddress`:

```java
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public class EmailAddressPropertyConverter
        implements Neo4jPersistentPropertyConverter<EmailAddress> {

    @Override
    public Value write(EmailAddress source) {
        return source == null ? Values.NULL : Values.value(source.value());
    }

    @Override
    public EmailAddress read(Value source) {
        if (source == null || source.isNull()) {
            return null;
        }
        return new EmailAddress(source.asString());
    }
}
```

Attach the converter to the field:

```java
import org.springframework.data.neo4j.core.convert.ConvertWith;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    private String name;

    @ConvertWith(converter = EmailAddressPropertyConverter.class)
    private EmailAddress contactEmail;
}
```

The converter needs a default constructor if instantiated directly via `converter`. If it needs Spring bean dependencies or per-property configuration, you can use `converterRef` to reference a bean implementing `Neo4jPersistentPropertyConverter`, or provide an appropriate factory.

`@ConvertWith` can also be placed on a field inside a `@RelationshipProperties` class. This allows the same Java type to be stored under custom rules depending on the mapped property.

Note on query parameters: converters attached individually with `@ConvertWith` apply to the property and repository parameters derived from that property, including derived queries and Query by Example. Do not assume a field-level converter also applies automatically to parameters of a string-based `@Query`; in that case, use a global converter or convert the value to a query-supported type before binding.

## 6. Callback before writing: BeforeBindCallback

Entity callbacks let you intercept an object at a defined point during mapping. `BeforeBindCallback<T>` is called before the entity is converted into a record for saving. The callback can return the original object or a modified instance.

Example of normalizing a person's name before saving:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration
public class PersonCallbackConfiguration {

    @Bean
    BeforeBindCallback<Person> normalizePersonName() {
        return person -> {
            person.setName(person.getName().trim());
            return person;
        };
    }
}
```

When a `Person` entity is saved through Spring Data Neo4j, the callback normalizes whitespace before mapping builds the write payload. Because the callback runs in the mapping layer, it applies consistently to saves through both repositories and the template.

If you need to create a new instance instead of mutating the existing object, the callback can also return a new instance:

```java
@Bean
BeforeBindCallback<Person> normalizePerson() {
    return person -> new Person(
        person.getPersonId(),
        person.getName().trim().replaceAll("\\s+", " ")
    );
}
```

This example assumes `Person` has a constructor accepting `personId` and `name`. For entities with many properties or relationships, make sure to preserve the fields to be written when creating a new instance.

Multiple callbacks can be registered. If deterministic ordering is needed, implement `Ordered` or use `@Order`. Keep callbacks short and deterministic, and avoid calling external services or performing long-running tasks during the bind phase.

## 7. Callback after reading: AfterConvertCallback

`AfterConvertCallback<T>` is invoked after a Neo4j record has been converted into an entity and the entity's associations have been processed. The callback receives three arguments: the mapped instance, entity metadata, and the source record.

Example of adding a display label that exists only in memory:

```java
import org.springframework.data.annotation.Transient;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    @Transient
    private String displayName;

    // getters and setters
}
```

```java
@Configuration
public class PersonReadCallbackConfiguration {

    @Bean
    AfterConvertCallback<Person> assignDisplayName() {
        return (person, entity, source) -> {
            person.setDisplayName(person.getName().toUpperCase(Locale.ROOT));
            return person;
        };
    }
}
```

`displayName` is computed after reading and marked `@Transient`, so it does not become a persisted property in Neo4j. `AfterConvertCallback` does not have a separate reactive variant and can be used for both imperative and reactive flows.

Do not use post-read callbacks to silently mutate data in the database. If persisted data needs to change, perform an explicit write operation in a separate service or transaction. This callback should serve post-mapping object completion, such as computing derived fields or populating non-persisted data.

## 8. How do callbacks, auditing, and application events differ?

Spring Data Neo4j supports auditing and entity callbacks. Annotations such as `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` can be handled via auditing configuration. `BeforeBindCallback` can also be used to normalize or populate data before the entity is written.

Do not confuse entity callbacks with Spring application events:

| Mechanism | Timing | Suitable purpose |
|---|---|---|
| `BeforeBindCallback` | Before the entity is bound for writing | Normalize or populate fields prior to saving |
| `AfterConvertCallback` | After the record has been mapped to an entity | Enrich or complete the object after reading |
| Auditing | During the entity write flow | Automatically populate creator, creation timestamp, and updates |
| Application event | When an application event is published | Notify other components, integrate, or trigger post-processing |
| `DomainEvents` on aggregate root | Following the aggregate save lifecycle | Publish domain events tied to aggregate changes |

Application events can be configured to run asynchronously, so do not rely on asynchronous listeners to mutate entities before writing or to perform work that must run within the transaction. If an object needs modification prior to persistence, entity callbacks are the better choice.

## 9. Managing transactions with @Transactional

Neo4j requires write operations to execute within a transaction. Spring Data Neo4j integrates with Spring's transaction manager, so services can define a unit of work with `@Transactional`.

Example of creating a person and an address in the same transaction:

```java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationService {

    private final Neo4jTemplate neo4jTemplate;

    public RegistrationService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    @Transactional
    public Person register(Person person, Address address) {
        neo4jTemplate.save(address);
        person.setAddress(address);
        return neo4jTemplate.save(person);
    }
}
```

Both save operations participate in the same Spring-managed transaction. If an error causes the transaction to roll back, all changes in that unit of work roll back together. This avoids a state where the address is saved while the user linked to that address is not created.

For read-only flows, you can mark:

```java
@Transactional(readOnly = true)
public Optional<Person> getPerson(String personId) {
    return neo4jTemplate.findById(personId, Person.class);
}
```

`readOnly = true` expresses read-only intent and can help a Neo4j cluster route queries appropriately. Do not use a read-only transaction for methods that perform write operations.

`@Transactional` is applied via Spring proxies. Therefore, external calls into a managed method trigger the transaction interceptor as expected. Calling another method within the same class (self-invocation), or placing the annotation on a private method, does not establish the expected transaction boundary.

## 10. Using TransactionTemplate when explicit control is needed

When you want to run a transaction around an internal code block, a private method, or cases where proxying is inconvenient, you can use `TransactionTemplate`:

```java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ImportService {

    private final Neo4jTemplate neo4jTemplate;
    private final TransactionTemplate transactionTemplate;

    public ImportService(
            Neo4jTemplate neo4jTemplate,
            PlatformTransactionManager transactionManager) {
        this.neo4jTemplate = neo4jTemplate;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
    }

    public Person importPerson(Person person, Address address) {
        return transactionTemplate.execute(status -> {
            neo4jTemplate.save(address);
            person.setAddress(address);
            return neo4jTemplate.save(person);
        });
    }
}
```

`execute` opens a transaction, runs the callback, and commits upon normal completion. If an exception escapes the callback, the transaction rolls back according to transaction manager rules. `TransactionTemplate` also lets you configure read-only mode, isolation, or propagation when business logic requires it.

If a service already has `@Transactional`, operations via `Neo4jTemplate` and `Neo4jClient` can join the active transaction. Avoid opening a session/transaction manually with the Neo4j Java Driver and assuming it automatically participates in the Spring-managed transaction; a Driver-managed transaction is a separate management scope.

## 11. Combining converters, callbacks, and transactions in one flow

The three mechanisms have distinct responsibilities yet collaborate in a single workflow:

1. The service receives input data and checks business rules.
2. `@Transactional` or `TransactionTemplate` opens the transaction boundary.
3. The service calls `Neo4jTemplate.save(entity)`.
4. `BeforeBindCallback` normalizes the entity before mapping.
5. Converters transform value objects into Neo4j Driver `Value` types.
6. SDN generates the write statements and sends them to Neo4j in the active transaction.
7. When reading back, converters turn properties into Java types and `AfterConvertCallback` completes the entity after mapping.

For example, an entity has an `EmailAddress` using `@ConvertWith`, while the name is normalized by `BeforeBindCallback`. When the service saves the entity, both mechanisms run automatically without the service manually converting the email to a string or trimming the name at every repository/template call site.

To keep this flow maintainable, keep business validation in services/domain models, keep converters focused on representation conversion, keep callbacks focused on cross-cutting mapping hooks, and wrap units of work in transactions.

## 12. Choosing imperative vs. reactive template

Spring Data Neo4j provides both `Neo4jTemplate` and `ReactiveNeo4jTemplate`:

| Imperative | Reactive |
|---|---|
| `Neo4jTemplate` | `ReactiveNeo4jTemplate` |
| Returns entity, `Optional`, `List`, or synchronous types | Returns `Mono<T>`, `Flux<T>`, or corresponding publishers |
| `BeforeBindCallback<T>` | `ReactiveBeforeBindCallback<T>` |
| `AfterConvertCallback<T>` works for both flows | `AfterConvertCallback<T>` works for both flows |
| `PlatformTransactionManager` and `TransactionTemplate` | Reactive transaction manager and `TransactionalOperator`/reactive transaction support |

Do not call the blocking `Neo4jTemplate` inside a reactive pipeline. Use `ReactiveNeo4jTemplate` with reactive transaction support to keep the flow asynchronous end to end. `AfterConvertCallback` is the exception that can be shared because it has no separate reactive variant and is designed for both workload types.

## 13. Testing converters, callbacks, and transactions

Integration tests against an isolated Neo4j instance should test each layer individually and then verify how they work together:

1. Save an entity with a value object, read it back, and verify the converter restores the right Java type.
2. Verify that the converter handles null according to defined rules.
3. Save an entity with extra whitespace and verify `BeforeBindCallback` normalizes it before writing.
4. Read the entity and verify `AfterConvertCallback` populates derived fields properly.
5. Verify that callbacks apply to saves via both repositories and `Neo4jTemplate`.
6. Execute two write operations in one transaction, intentionally throw an error on the second operation, and verify both changes roll back.
7. Verify that a read-only transaction does not perform write operations.
8. If there are multiple callbacks, verify ordering with `@Order` or `Ordered`.

Do not inspect only in-memory objects. Query the properties back from Neo4j via repository, template, or Cypher to confirm data was stored in the intended representation.

## 14. Common pitfalls and fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Value object field fails to map | Converter not registered or missing read/write direction | Register in `Neo4jConversions` or attach `@ConvertWith` to the field. |
| Converter affects unrelated fields | Global converter registered too broadly or ambiguously | Narrow type pairs and use read/write qualifiers when needed. |
| `BeforeBindCallback` does not run in expected order | Multiple callbacks without configured order | Use `@Order` or implement `Ordered`. |
| Callback changes are not saved | Callback did not return the modified instance or modified the wrong object | Return the updated entity; check callback ordering. |
| Derived field appears in Neo4j despite being read-only | Forgot to mark the derived field `@Transient` | Mark `@Transient` or compute in DTO/service. |
| `@Transactional` fails to roll back multiple operations | Internal call via self-invocation or using an independent Driver transaction | Place transaction on a proxied public service method or use `TransactionTemplate`. |
| Partial data still gets written when a later operation fails | Operations are not in the same transaction | Ensure the same Spring transaction manager is used and no independent transaction is opened. |
| Reactive pipeline gets blocked | Calling imperative `Neo4jTemplate` in a reactive flow | Use `ReactiveNeo4jTemplate` and reactive transaction support. |

## 15. Project adoption workflow

1. Use `Neo4jTemplate` for domain operations invoked from services or custom repository fragments.
2. Check whether a Java type is supported by SDN by default before writing a converter.
3. Choose `Neo4jConversions` for shared value object types, or `@ConvertWith` for field-specific rules.
4. Use `BeforeBindCallback` to normalize entities before mapping; use `AfterConvertCallback` to enrich objects after reading.
5. Keep callbacks short, deterministic, and ordered with `@Order` when multiple exist.
6. Place `@Transactional` at business boundaries; use `TransactionTemplate` when programmatic control is needed or calls bypass proxies.
7. Do not mix manually managed Driver transactions with Spring transactions if shared atomicity is expected.
8. Test database state in Neo4j, mapped objects, and rollback behavior.

## 16. Takeaways

`Neo4jTemplate` provides a domain-aware API to read, save, count, delete, and run custom Cypher mapped to entities. Converters handle data representation translation: use `Neo4jConversions` for shared types or `@ConvertWith` for a single property. `BeforeBindCallback` hooks in before an entity is written, while `AfterConvertCallback` runs after records and associations are mapped.

Transactions define which operations must commit or roll back together. `@Transactional` suits Spring-managed service boundaries; `TransactionTemplate` suits explicit programmatic control. When these three mechanisms are combined properly, the Neo4j data layer keeps mapping consistent, handles domain types cleanly, and executes graph changes within reliable transaction boundaries.

## References

- [Spring Data Neo4j – Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j – Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j – FAQ: Entity callbacks and transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – BeforeBindCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j – AfterConvertCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
