# Customizing Key Generation Strategy with `IdentifierGenerator`

Spring Data KeyValue supports generating an ID when inserting an entity that does not yet have an identifier value. The component responsible for deciding the generated value is `IdentifierGenerator`, an interface in the `org.springframework.data.keyvalue.core` package. By providing a custom implementation and passing it to `KeyValueTemplate`, an application can control ID formatting, choose an algorithm suited to each ID type, or integrate a centralized sequence allocator.

`IdentifierGenerator` is responsible only for generating identifier values. It does not choose the keyspace, persist the entity itself, or guarantee uniqueness in the backend. Those responsibilities remain with the mapping metadata, `KeyValueTemplate`, the adapter, and the underlying store in use.

## 1. When Should You Customize the ID Generator?

If the default strategy of the Spring Data version in use satisfies your identification requirements, the application can keep that configuration. However, certain requirements call for explicit control over the ID generation strategy:

- IDs require an entity-type prefix, such as `CUS-...` for customers and `ORD-...` for orders.
- IDs must be UUIDs or a specific data type required by an integration contract.
- IDs must come from a centralized allocator to produce an incrementing sequence.
- IDs must embed partition or node information to support data distribution.
- The application wants to standardize ID generation and test it independently of storage.

Not every requirement needs a custom generator. If an ID is already issued upfront by business logic, the application can assign that ID directly on the entity. If only a random ID is needed and the data type is already supported by the default generator of your Spring Data version, consider keeping the default configuration to reduce code to maintain.

## 2. The `IdentifierGenerator` Contract

The interface resides in this package:

```java
import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.util.TypeInformation;
```

The contract has a single method:

```java
public interface IdentifierGenerator {

    <T> T generateIdentifierOfType(TypeInformation<T> type);
}
```

`TypeInformation<T>` describes the type of the ID property recognized by the mapping metadata. The generator must return a value compatible with that type. For example, if the ID property is `String`, the generator returns a `String`; if the ID property is `UUID`, the generator returns a `UUID`.

Because the method is invoked while inserting an entity, the implementation should:

- Inspect the requested ID type.
- Return a non-null value of the right type that is valid for the adapter/backend.
- Raise a clear error if the ID type is unsupported.
- Be thread-safe under concurrent requests if the generator is registered as a Spring singleton.
- Produce IDs that are sufficiently unique within the keyspace scope required by the application.

## 3. When Does `KeyValueTemplate` Call the Generator?

`KeyValueOperations` provides two insert variants:

```java
// Insert entity; ID is generated if the entity does not yet have an ID.
<T> T insert(T objectToInsert);

// Insert entity using the ID supplied by the caller.
<T> T insert(Object id, T objectToInsert);
```

With `insert(entity)`, `KeyValueTemplate` reads the ID property from the entity metadata. If the ID already has a value, that value is preserved. If the ID is missing, the template calls `IdentifierGenerator.generateIdentifierOfType(...)`, assigns the result to the ID property, and then executes the insert operation.

If you want the generator to populate missing IDs, use wrapper types such as `Long` or `Integer` rather than primitive `long` or `int`. Wrapper types can represent a missing ID as `null`; primitive types always carry a default value such as `0`, so the template may treat it as an already supplied ID.

With `insert(id, entity)`, the caller has already provided an explicit key, so the generator does not need to participate. This is appropriate when the ID comes from another system or was already issued by business logic. This overload uses `id` as the storage key; if other parts of the application read the ID from the entity itself, the caller should also assign the same value to the ID property before inserting.

Map repositories also use `KeyValueOperations`. When `save(entity)` determines that an entity is new, the repository implementation delegates to the entity insert operation and can therefore use the generator configured on `KeyValueTemplate`. For an entity that already has an ID and is considered existing, the repository takes the update branch; do not expect the generator to replace an existing ID on every `save()` call.

## 4. Writing a Generator That Creates Prefixed IDs

The following example generates customer IDs with a `CUS-` prefix and a random UUID. The generator supports only `String` and `UUID`; any other type is rejected immediately with a clear message:

```java
import java.util.UUID;

import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.util.TypeInformation;

public final class CustomerIdentifierGenerator implements IdentifierGenerator {

    @Override
    public <T> T generateIdentifierOfType(TypeInformation<T> type) {
        Class<T> idType = type.getType();

        if (String.class.equals(idType)) {
            return idType.cast("CUS-" + UUID.randomUUID());
        }

        if (UUID.class.equals(idType)) {
            return idType.cast(UUID.randomUUID());
        }

        throw new IllegalArgumentException(
                "Unsupported identifier type: " + idType.getName());
    }
}
```

`TypeInformation<T>` allows the same implementation to serve multiple ID types. If the application uses only one ID type, you can restrict the generator to that type for a simpler contract. Do not cast arbitrarily or return a string for a numeric ID property, because type errors may surface late during persistence or retrieval.

## 5. Passing the Generator to `KeyValueTemplate`

`KeyValueTemplate` has a constructor accepting three components: the adapter, mapping context, and `IdentifierGenerator`. This constructor has been provided since Spring Data KeyValue 2.4. Configuration can create a dedicated template like this:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.IdentifierGenerator;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.mapping.context.KeyValueMappingContext;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    IdentifierGenerator identifierGenerator() {
        return new CustomerIdentifierGenerator();
    }

    @Bean
    KeyValueOperations customKeyValueTemplate(
            KeyValueAdapter adapter,
            IdentifierGenerator identifierGenerator) {

        return new KeyValueTemplate(
                adapter,
                new KeyValueMappingContext(),
                identifierGenerator
        );
    }
}
```

The key point is that the generator is passed directly into the template's constructor. Merely registering a bean of type `IdentifierGenerator` in the Spring context is not enough to guarantee that an existing `KeyValueTemplate` will automatically use that bean. Check how the template is constructed and pass the generator into the right constructor.

## 6. Using the Custom Template for Map Repositories

If repositories need to use the same generator, point `@EnableMapRepositories` to the `KeyValueOperations` bean you created using the `keyValueTemplateRef` attribute:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepository.class,
        keyValueTemplateRef = "customKeyValueTemplate"
)
public class CustomerRepositoryConfiguration {
}
```

The name `customKeyValueTemplate` must match the bean name. When the repository is registered, its operations flow through the selected `KeyValueOperations` bean and therefore use the generator attached to that template.

Illustrative entity and repository:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public void setId(String id) {
        this.id = id;
    }
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

Because `Customer.id` is `String`, `CustomerIdentifierGenerator` can generate IDs with the `CUS-` prefix. If you add an entity with a different ID type to the same template, the generator must support that type or the application must configure an appropriate template/generator for the corresponding module.

## 7. Calling `KeyValueOperations.insert()` Directly

You can test the generator without going through a repository:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class CustomerRegistrationService {

    private final KeyValueOperations keyValues;

    public CustomerRegistrationService(
            @Qualifier("customKeyValueTemplate") KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Customer register(String email) {
        Customer customer = new Customer(email);
        return keyValues.insert(customer);
    }
}
```

After calling `insert(customer)`, the object's ID property is populated with the value returned by the generator. You can use that ID to read the entity back:

```java
Customer saved = customerRegistrationService.register("an@example.test");

Customer loaded = keyValues
        .findById(saved.getId(), Customer.class)
        .orElseThrow();
```

If the caller already has an ID, assign it to the entity before inserting or use the `insert(id, entity)` overload. The generator is designed to fill in missing IDs, not to replace an identifier already supplied by the caller.

## 8. Choosing an Appropriate ID Generation Strategy

There is no single optimal ID algorithm for every system. Choose based on deployment scale, integration requirements, multi-instance support, and retry handling.

| Strategy | Characteristics | Considerations |
| --- | --- | --- |
| Random UUID | Distributed ID generation without a shared counter | Long and hard to read; collision probability is very low, though storage-layer conflicts should still be handled. |
| Prefix + UUID | Easy to identify entity type while still generating independently across instances | Prefix only aids classification; uniqueness comes primarily from the UUID portion. |
| Incrementing counter in one JVM | Easy to read, sort, and implement with `AtomicLong` | Can collide across instances and after restarts if the counter resets; unsuitable as a distributed allocator. |
| Centralized sequence allocator | Multiple instances obtain numbers from one shared allocation source | Must handle availability, atomicity, latency, and sequence gaps. |
| Time/node-based ID | Can support near-chronological ordering and distribution | Must handle clock skew or rollbacks, node IDs, and ID limits per time unit. |
| Deterministic ID from business key | Same normalized input produces the same ID, supporting idempotency | Requires normalization rules, collision handling, and control over input data changes. |

In multi-instance systems, avoid using a local `AtomicLong` as if it produces system-wide unique numbers. If you need sequential numbers, use an allocator with atomic increments on a shared backend. If the requirement is merely unique IDs without strict sequential order, UUID or a distributed ID algorithm can be simpler.

## 9. Principles When Implementing a Generator

**Uniqueness:** IDs must be unique within the target keyspace. If a generator only guarantees uniqueness within a single process, state that limitation clearly and do not deploy it as a distributed mechanism.

**Concurrency safety:** a generator bean is typically shared across multiple requests. Avoid unsynchronized mutable state. If you must maintain a counter, use atomic mechanisms appropriate for the deployment scope; in-JVM atomics still do not replace a distributed allocator.

**Data types:** the generator must accurately support the ID types used by entities. Reject unsupported types rather than returning an incompatible value.

**Existing values:** the generator should only be invoked when the ID property has no value yet. If the caller has already assigned an ID, keep that ID intact so business-managed identity is not broken.

**Retries and idempotency:** if each retry generates a new UUID, one business request may create multiple distinct entities. For operations requiring idempotency, consider accepting an idempotency key from the caller or deriving a deterministic ID from a normalized business key.

**No secrets:** IDs can appear in URLs, logs, or observability systems. Do not embed tokens, credentials, or sensitive personal data into IDs.

**Do not confuse with durability:** unique IDs do not make the Map adapter a durable store. The generator only creates keys; value lifecycle and durability depend on the adapter/backend.

## 10. Testing the Generator

Test the generator both in isolation and integrated with `KeyValueTemplate`.

Unit test with the `String` type:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.util.TypeInformation;

class CustomerIdentifierGeneratorTest {

    private final CustomerIdentifierGenerator generator =
            new CustomerIdentifierGenerator();

    @Test
    void createsCustomerIdWithPrefix() {
        String id = generator.generateIdentifierOfType(
                TypeInformation.of(String.class));

        assertThat(id).startsWith("CUS-");
    }
}
```

Integration test via `KeyValueOperations`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class CustomerIdentifierIntegrationTest {

    @Autowired
    @Qualifier("customKeyValueTemplate")
    KeyValueOperations keyValues;

    @Autowired
    CustomerRepository customers;

    @Test
    void assignsGeneratedIdWhenInsertingCustomerWithoutId() {
        Customer customer = new Customer("an@example.test");

        keyValues.insert(customer);

        assertThat(customer.getId()).startsWith("CUS-");
        assertThat(keyValues.findById(customer.getId(), Customer.class))
                .isPresent();
    }

    @Test
    void repositoryUsesTheConfiguredTemplateAndGenerator() {
        Customer customer = customers.save(new Customer("binh@example.test"));

        assertThat(customer.getId()).startsWith("CUS-");
        assertThat(customers.findById(customer.getId())).isPresent();
    }
}
```

In real projects, use an appropriate test framework to bootstrap the Spring context and inject beans. When using a Map store, each test should have isolated data or clean up the store after running to avoid interference between tests.

Additional cases to test:

- The generator returns the correct ID type for every supported entity.
- Unsupported ID types produce a clear error.
- Pre-assigned IDs before insert are not modified.
- Repeated ID generation produces no duplicates within the required scope.
- Concurrent calls from multiple threads do not corrupt internal state.
- Repositories actually use the configured `KeyValueTemplate` via `keyValueTemplateRef`.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Entity still uses default generator | Custom generator was registered as a bean but not passed to `KeyValueTemplate` | Construct the template using the three-argument constructor. |
| Repository does not use custom generator | Repository is referencing a different template bean | Check `keyValueTemplateRef` and the bean name. |
| Type error when saving entity | Generator returns a type that does not match the ID property | Inspect `TypeInformation<T>` and support types explicitly. |
| Null ID after insert | Entity lacks a matching ID property or generator returns null | Verify `@Id` metadata, return value, and mapping context. |
| Duplicate IDs across instances | Generator relies solely on an in-memory counter per JVM | Use UUID or a centralized atomic allocator. |
| Unexpected ID change | Generator expected to run even when an ID already exists | Keep existing IDs intact; generate only when the ID is missing. |
| Retries create multiple entities | Each retry generates a new random ID | Use an idempotency key or a deterministic ID strategy as required by the business. |

## 12. Checklist Before Introducing a Generator into an Application

- Choose a strategy based on uniqueness, ordering, readability, and instance count requirements.
- Implement `IdentifierGenerator.generateIdentifierOfType(TypeInformation<T>)`.
- Return a non-null value of the exact type for every supported ID type.
- Pass the generator into the three-argument constructor of `KeyValueTemplate`.
- If using repositories, configure `@EnableMapRepositories(keyValueTemplateRef = "...")` pointing to that template.
- Preserve IDs supplied by the caller or business logic before insert.
- Verify concurrency safety, retries, and uniqueness scope of the algorithm.
- Write tests for valid types, unsupported types, pre-assigned IDs, and repository integration flows.

`IdentifierGenerator` provides a small yet important extension point in Spring Data KeyValue. When wired properly into `KeyValueTemplate`, an application can standardize ID allocation while keeping repository APIs and the keyspace–key–value model intact. How effective this choice is depends on whether the algorithm satisfies your deployment scope and backend identification requirements.

## References

- [Spring Data KeyValue — `IdentifierGenerator` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/IdentifierGenerator.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
