# Automatic ID Generation and Supported ID Types by Version

In Spring Data KeyValue, a record is identified by a **keyspace** and an **ID**. The keyspace identifies the data group, while the ID identifies an entity within that group. When using a repository, the ID is typically declared with Spring Data's \`@Id\` annotation.

An important distinction is that **declaring the ID field**, **generating the ID value**, and **saving the record** are three separate concerns. The \`@Id\` annotation helps Spring Data recognize the identifier property; it does not automatically prescribe a universal ID generation strategy across all adapters. With the Map adapter, the application should usually generate the ID before calling \`save()\`. If you want to use Spring Data Commons' ID generation mechanism or another backend, you must verify support for the exact release train and adapter in use.

## 1. Keyspace and ID Form the Logical Identifier

Example of a customer entity:

\`\`\`java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
\`\`\`

In this example:

- \`@KeySpace("customers")\` places the entity in the \`customers\` keyspace.
- \`@Id\` marks the entity's identifier property.
- The \`id\` value distinguishes customers within that keyspace.

You can think of the logical identifier of a record as a pair:

\`\`\`text
(keyspace, id)
("customers", "cus-001")
("customers", "cus-002")
("products",  "cus-001")
\`\`\`

Two entities in two different keyspaces can share the same ID value while belonging to two different data groups. Therefore, an ID needs to be unique within the keyspace used by the application, unless the backend has different scoping rules.

A keyspace is neither an ID nor an ID generation strategy. Changing the keyspace does not generate a new ID; generating a UUID does not decide which keyspace an entity is stored in.

## 2. Declaring the ID for a Repository

The ID type in the repository's generic parameter must match the type of the property annotated with \`@Id\`:

\`\`\`java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
\`\`\`

Here, \`Customer\` is the entity type and \`String\` is the ID type. If the entity uses \`UUID\`, the repository should declare \`KeyValueRepository<Customer, UUID>\`; if it uses \`Long\`, the corresponding generic type is \`Long\`.

Use Spring Data's \`org.springframework.data.annotation.Id\` annotation. \`jakarta.persistence.Id\` belongs to JPA and is not the identifier annotation for the Spring Data KeyValue model.

## 3. Generating IDs at the Application Layer

With the Map adapter, a simple and controllable approach is generating the ID in the service before saving. UUID is a suitable choice when you need nearly unique IDs without a shared counter across multiple instances.

Example of an entity using \`String\`:

\`\`\`java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(String name, String email) {
        String id = UUID.randomUUID().toString();

        Customer customer = new Customer(id, name, email);

        return repository.save(customer);
    }
}
\`\`\`

The flow proceeds as follows:

1. The service generates a UUID.
2. The UUID is converted to a string and assigned to the \`id\` property.
3. The repository receives the entity with its ID and stores it in the corresponding keyspace.
4. The value returned from \`save()\` is used as the result of the save operation.

You should return the entity returned by \`save()\` instead of assuming you can continue using the input object. Some stores may return an updated or converted instance.

This approach has the following advantages:

- No need to query a counter before creating a record.
- IDs can be generated across multiple instances without synchronizing a counter.
- IDs can be generated before writing, which is convenient for logging, events, and linking objects.
- Does not depend on a database-specific auto-increment feature.

UUID does not provide an absolute guarantee against collisions, though the collision probability of random UUIDs is designed to be extremely low. If the system has specific ID format requirements, you can use ULID, Snowflake ID, or another generator; those mechanisms require additional libraries or logic and are not automatically generated ID types provided by Spring Data KeyValue by default.

## 4. Common ID Types

Spring Data KeyValue uses generic ID types in repository and adapter APIs. With the Map adapter, the Map key is a Java object; therefore, types with stable \`equals()\` and \`hashCode()\` implementations can usually be used as IDs. Other backends may restrict ID types or require specific conversion/serialization.

| ID Type | Example | When to Use | Notes |
|---|---|---|---|
| \`String\` | \`"cus-001"\` or a string UUID | Readable IDs that are easy to pass over REST and in logs | Requires rules for format, length, and normalization |
| \`UUID\` | \`UUID.randomUUID()\` | Distributed ID generation without a shared counter | External backends must support or convert UUIDs |
| \`Long\` | \`10001L\` | Numeric IDs assigned by the application or another system | Map adapter does not create a sequence just because the type is Long |
| \`Integer\` | \`1001\` | Small datasets or compatibility with legacy system IDs | Limited value range; requires overflow control |
| Custom type | \`TenantCustomerId\` | When the business domain needs a structured ID | Requires stable \`equals()\`, \`hashCode()\`, and adapter conversion support |

### 4.1. UUID IDs

You can declare the ID using the \`UUID\` type instead of converting it to a string:

\`\`\`java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class UuidCustomer {

    @Id
    private UUID id;

    private String name;

    protected UuidCustomer() {
    }

    public UuidCustomer(UUID id, String name) {
        this.id = id;
        this.name = name;
    }

    public UUID getId() {
        return id;
    }
}
\`\`\`

When creating the entity:

\`\`\`java
UUID id = UUID.randomUUID();
UuidCustomer customer = new UuidCustomer(id, "An");
\`\`\`

With the Map adapter, `UUID` is a valid key object if used consistently. When switching to an external backend, verify that the backend and serializer can store and read the `UUID` type; some systems only work directly with strings or bytes.

### 4.2. Long IDs

If the business requires sequential IDs, you can manage a single-process counter for learning examples:

\`\`\`java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Component;

@Component
public class LocalCustomerIdGenerator {

    private final AtomicLong sequence = new AtomicLong(0);

    public long nextId() {
        return sequence.incrementAndGet();
    }
}
\`\`\`

The service can use that value to create an entity:

\`\`\`java
long id = idGenerator.nextId();
CustomerWithLongId customer =
        new CustomerWithLongId(id, "An");
repository.save(customer);
\`\`\`

This counter is only thread-safe within a single application instance. It resets to 0 when the JVM restarts, and two different instances can generate the same value. Do not use an in-memory counter as a production sequence when running multiple instances or when durable data is required.

If you need sequential IDs in a real-world environment, use a sequence or atomic ID allocation mechanism from an appropriate storage system, or a shared ID allocation service. The Map adapter does not provide a durable sequence automatically.

### 4.3. Avoiding Primitives When Detecting Unassigned IDs

A \`long\` property always defaults to \`0\`, whereas \`Long\` can be \`null\`. If new-entity detection logic relies on a null ID, the wrapper type clearly represents the unassigned state:

\`\`\`java
@Id
private Long id;
\`\`\`

However, using \`Long\` does not mean Spring Data generates numbers automatically. The application must still supply the ID or use a backend-supported mechanism. Establish a clear convention for unassigned IDs, because some systems may treat 0 as a valid value.

## 5. Does Spring Data Automatically Generate IDs?

Do not assume that simply adding \`@Id\` causes Spring Data KeyValue to generate values automatically. \`@Id\` only provides metadata to identify the identifier field. ID generation also depends on the Spring Data Commons version, how the mapping context is configured, and the capabilities of the adapter or store.

With the Map adapter, the predictable approach is for the application to assign the ID before calling \`insert()\` or \`save()\`. If the ID is null, do not assume Map will auto-increment a number or auto-assign a UUID. Check the behavior of the version in use and write a small test to confirm.

Also distinguish two operations:

- **Generating an ID:** creating a new identifier value.
- **Detecting a new entity:** deciding whether the repository should insert or update the entity.

An entity with a non-null ID is usually considered to already have an identifier, though new-entity detection rules also depend on \`EntityInformation\`, \`Persistable.isNew()\`, or store configuration. The fact that a repository accepts a new entity does not by itself prove that it will generate an ID.

## 6. Notes on IdentifierGenerator and Version Changes

Spring Data Commons added the \`IdentifierGenerator\` abstraction for cases requiring customized identifier generation in the mapping infrastructure. This API appears in newer Spring Data Commons lines (starting from the 3.4 branch). However, having a common API does not mean every store, adapter, or Spring Data KeyValue version automatically invokes the generator in the same way.

When you want to use this mechanism:

1. Identify the actual Spring Data Commons version from the BOM or dependency tree.
2. Check the Javadoc and reference documentation for that exact release train.
3. Confirm that the KeyValue module and adapter in use have an integration point with that generator.
4. Verify that the object type returned by the generator can be assigned or converted to the \`@Id\` property type.
5. Write tests confirming that IDs are generated, saved, and read back as expected.

Older lines should not be assumed to have the same SPI. For projects that need compatibility across multiple release trains, generating IDs at the application layer is usually simpler and more stable than depending on a newer API.

Do not add a JPA-style annotation like \`@GeneratedValue\` expecting Spring Data KeyValue to apply \`IDENTITY\`, \`SEQUENCE\`, or \`TABLE\` strategies. That belongs to JPA providers; Spring Data KeyValue does not define such a universal auto-increment contract.

| Aspect | Older Spring Data Lines | Newer Spring Data Commons Lines with IdentifierGenerator |
|---|---|---|
| ID detection via \`@Id\` | Yes | Yes |
| Repository uses generic ID type | Yes | Yes |
| Common SPI for generators | Should not be assumed to exist | Has \`IdentifierGenerator\` abstraction since Commons 3.4 |
| Automatic ID generation for every KeyValue adapter | No | Not guaranteed merely by the existence of the SPI |
| Safe, predictable approach | Assign IDs in the application or use adapter-specific capabilities | Check integration per release train; can configure generator if the module supports it |

This table describes the contract at the Spring Data Commons and KeyValue levels. Use the dependency tree to verify the exact running version; do not rely solely on the Spring Boot version declared in the build file, because a BOM may manage a different Spring Data version than initially assumed.

## 7. Validating IDs Before Saving

Validate IDs right at the service boundary to avoid creating records without identifiers or accidentally overwriting an existing record.

Example of a simple check:

\`\`\`java
import java.util.Objects;
import java.util.UUID;

public class CustomerFactory {

    public Customer create(String name, String email) {
        String id = UUID.randomUUID().toString();

        if (id.isBlank()) {
            throw new IllegalStateException("Generated customer ID is blank");
        }

        return new Customer(id, name, email);
    }
}
\`\`\`

When saving, you can verify that the returned entity has an ID:

\`\`\`java
Customer saved = customerRepository.save(customer);

if (saved.getId() == null || saved.getId().isBlank()) {
    throw new IllegalStateException("Customer ID was not assigned");
}
\`\`\`

This is an application-layer check. If the ID is generated by the backend or mapping infrastructure, read the ID value from the returned object and validate it against the store's contract.

To check uniqueness within a keyspace, you can attempt a lookup before saving, though a "read-then-write" check does not prevent duplicates when multiple processes run concurrently. When uniqueness is a strict requirement, you need an ID allocation mechanism with an appropriate collision probability or a uniqueness constraint enforced by the backend.

## 8. Custom IDs and Composite IDs

A custom ID class can be useful when you want to encapsulate multiple components of a business identifier:

\`\`\`java
import java.util.Objects;

public final class CustomerId {

    private final String tenant;
    private final String value;

    public CustomerId(String tenant, String value) {
        this.tenant = Objects.requireNonNull(tenant);
        this.value = Objects.requireNonNull(value);
    }

    public String getTenant() {
        return tenant;
    }

    public String getValue() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof CustomerId that)) {
            return false;
        }
        return tenant.equals(that.tenant) && value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenant, value);
    }
}
\`\`\`

If using this type as an ID, the entity can declare:

\`\`\`java
@Id
private CustomerId id;
\`\`\`

With the Map adapter, \`equals()\` and \`hashCode()\` determine how the Map recognizes keys. Therefore, do not modify fields participating in identity after the object has been used as a key. If the storage backend needs to serialize the ID, configure the corresponding converter/serializer.

Composite IDs are not always supported directly by every adapter. Some backends only accept strings or keys in specific formats. In those cases, convert the domain ID into a normalized string, such as \`tenant-42:cus-001\`, and control escaping rules to prevent ambiguity.

## 9. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Null ID after calling save | Application did not assign an ID and adapter does not auto-generate | Generate ID before saving or configure a supported generator mechanism |
| Two records overwrite each other | Reusing the same ID in the same keyspace | Use a proper ID generator and verify uniqueness |
| Repository generic does not match entity | Repository ID type differs from the \`@Id\` property type | Align the generic type and the ID field type |
| Record not found | Read ID has a different type or value than when written | Use the same type, normalize strings, and verify the keyspace |
| Map cannot find custom key | Unstable or mutated \`equals()\`/\`hashCode()\` | Use an immutable ID with stable equality rules |
| Duplicate Long IDs after restart | Counter exists only in heap memory | Use a durable sequence or distributed IDs |
| Backend rejects UUID or object ID | Adapter/serializer only supports certain key types | Convert the ID or use a backend-supported type |
| Assuming \`@GeneratedValue\` takes effect | Confusing JPA annotations with Spring Data KeyValue | Assign IDs in the application or use version-appropriate SPI/adapter |

## 10. Rules for Choosing an ID Strategy

- Use **String UUID** when you need IDs that are easy to pass across APIs, logs, and storage.
- Use **UUID** when application classes can work directly with the UUID type and the backend supports conversion.
- Use **Long** when IDs are issued by a consistent sequence or service; do not use a local \`AtomicLong\` for multi-instance systems.
- Use a **custom ID** when the business domain genuinely needs its own structure and the adapter supports that type.
- Rely on **IdentifierGenerator** only after verifying the API and integration of the exact Spring Data version running in your project.

When designing identity, clearly define the uniqueness scope, data type, where IDs are generated, and how the backend represents keys. In Spring Data KeyValue, \`@Id\` provides identifier metadata and keyspace groups entities; the ID generation strategy must be chosen separately to fit your application's version, adapter, and data lifecycle.
