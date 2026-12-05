# Identifying the Identifier Property with `org.springframework.data.annotation.Id`

In Spring Data KeyValue, every entity is stored in a keyspace and needs an identifier value to distinguish it from other entities in the same data region. The `@Id` annotation from Spring Data Commons marks the property that the mapping infrastructure treats as the entity's identifier. For a repository, this value serves as the entity's ID and forms the basis for operations such as `findById`, `existsById`, and `deleteById`.

The annotation to use is `org.springframework.data.annotation.Id`. It belongs to Spring Data Commons and is shared across Spring Data modules. Explicitly declaring `@Id` tells both readers and the mapping infrastructure which property represents identity, rather than relying on project naming conventions.

## 1. What Role Does an ID Play in the KeyValue Model?

The KeyValue model organizes data around three components:

- **Keyspace:** the logical region that groups entries, such as `customers` or `sessions`.
- **ID / key:** the value that identifies an entity within that keyspace.
- **Value:** the entity content stored under the corresponding ID.

For example, a `customers` keyspace might contain:

| Keyspace | ID (key) | Entity |
| --- | --- | --- |
| `customers` | `customer-1001` | Customer with email `an@example.test` |
| `customers` | `customer-1002` | Customer with email `binh@example.test` |
| `sessions` | `customer-1001` | Customer login session |

An ID only needs to be unique within the scope of its keyspace. The same key value can appear in two different keyspaces because they belong to two separate logical regions. However, two entities within the same keyspace should not share an ID: one key represents only one entry at a time.

An ID can be a string, a number, or another identifier type that the mapping and adapter/backend can handle. What matters is that the entity's ID type is consistent with the ID type declared in the repository.

## 2. Importing the Right `@Id` Annotation

Use the Spring Data Commons annotation:

```java
import org.springframework.data.annotation.Id;
```

Do not confuse this annotation with JPA's `jakarta.persistence.Id` or `javax.persistence.Id`. They belong to different APIs and carry meaning in their respective mapping infrastructures. For entities using Spring Data KeyValue, use `org.springframework.data.annotation.Id` to declare the identifier in Spring Data metadata.

Example of a customer entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;

    protected Customer() {
    }

    public Customer(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

In this example, `@KeySpace("customers")` specifies the keyspace, while `@Id` identifies the `id` property used as the identifier. `email` and `displayName` are ordinary data properties; they do not become keys simply because their values are unique in the business domain.

## 3. How Does the Mapping Infrastructure Recognize the ID Property?

Spring Data builds entity metadata through the mapping context. This metadata describes the entity type, its persistent properties, and the identifier property. The `@Id` annotation marks the property to be treated as the ID.

For the `Customer` entity above, the mapping can be understood as follows:

```text
Customer
├── id            -> ID property (@Id)
├── email         -> persistent property
└── displayName   -> persistent property

Keyspace: customers
Key:      value of Customer.id
Value:    Customer entity
```

When a repository receives an ID, Spring Data uses the entity metadata to determine the entity type and associated keyspace, then delegates the operation to the KeyValue infrastructure and adapter. For example, `findById("customer-1001")` looks up the entity in `Customer`'s keyspace with the matching ID.

The annotation can be placed on a property recognized by the mapping infrastructure, typically a field or an accessor depending on how the entity is declared. In the example, the annotation is placed directly on the `id` field, making the identifier property clear.

`@Id` is mapping metadata. It does not automatically generate IDs, create sequences, guarantee uniqueness across processes, or enable persistence for the Map adapter. The application is responsible for assigning an appropriate ID value before saving, unless a separate ID generation mechanism is explicitly configured.

## 4. Connecting the ID Type to the Repository

The second type parameter of `CrudRepository<T, ID>` must match the type of the property annotated with `@Id`. Since `Customer.id` is a `String`, the repository is declared as follows:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

Basic operations using that ID type:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer create(String id, String email, String displayName) {
        Customer customer = new Customer(id, email, displayName);
        return customers.save(customer);
    }

    public Optional<Customer> find(String id) {
        return customers.findById(id);
    }

    public boolean exists(String id) {
        return customers.existsById(id);
    }

    public void remove(String id) {
        customers.deleteById(id);
    }
}
```

When calling `findById`, `existsById`, or `deleteById`, the parameter type is `String`, matching `Customer.id` and the repository's ID type. If the entity uses `UUID`, the repository should declare `CrudRepository<Customer, UUID>`; if the entity uses `Long`, the repository should declare `CrudRepository<Customer, Long>`.

Example with `UUID`:

```java
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String status;

    protected Order() {
    }

    public Order(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, UUID> {
}
```

## 5. Assigning an ID Value to the Entity

`@Id` only marks the identifier property. It is not a value-generation annotation. With the Map adapter, the simplest pattern is for the application to explicitly assign an ID before saving.

You can use a UUID:

```java
import java.util.UUID;

UUID id = UUID.randomUUID();
Order order = new Order(id, "CREATED");
orders.save(order);
```

Or use a business-issued code:

```java
Customer customer = new Customer(
        "customer-1003",
        "chi@example.test",
        "Chi Nguyen"
);

customers.save(customer);
```

Business-issued IDs can be human-readable and convenient for integration, but they require generation rules to avoid collisions. UUIDs support distributed ID generation without a shared counter, though they are larger than some numeric ID forms. The choice depends on requirements for uniqueness, readability, key size, and the backend.

Do not assume that `@Id` automatically generates IDs like a database sequence or generator. If the application needs automatic ID assignment, design and configure an appropriate ID generation mechanism and ensure the value is set before the adapter saves the entity.

## 6. How Is an ID Different from Business Properties?

A property may be unique in the business domain without necessarily being suitable as a technical ID. For example, a customer's email may be unique today, yet the customer can change their email later. Using email as the ID means changing the email also changes the storage identifier.

| Property | Role | Should It Be Used as an ID? |
| --- | --- | --- |
| `id` / UUID | Stable entity identifier | Usually suitable. |
| `email` | Contact information that can change | Only if the business truly treats email as an immutable identifier with clear uniqueness rules. |
| `displayName` | Display name, usually not unique | Not suitable. |
| `orderNumber` | Business-issued order code | Potentially suitable if immutable and unique within the orders keyspace. |

An ID should remain stable throughout the entity's lifecycle. Updating `email` or `displayName` only updates the entity's data; it should not change its ID.

## 7. Uniqueness and ID Collisions

Within a keyspace, an ID identifies a storage slot. If two different entities are assigned the same ID in the same keyspace, they target the same key. Depending on the operation and the adapter's semantics, a subsequent write may update or replace the entry at that key. Therefore, do not reuse the same ID for two independent entities.

For example, two customers sharing ID `customer-1001` in the `customers` keyspace will collide. However, the key `customer-1001` can simultaneously exist in the `sessions` keyspace because that is a different identifier namespace.

Practical guidelines:

- Choose IDs that are unique within their corresponding keyspace.
- Use a consistent ID type across the entity, repository, and API calls.
- Review ID assignment rules if multiple requests or instances can create entities concurrently.
- Do not use a default placeholder value or empty string as the ID for multiple entities.
- When a system-wide unique identifier is needed, you can embed a namespace in the ID value itself or use separate keyspaces by design.

## 8. Why Should You Not Change the ID After Saving?

The ID identifies the entry's location. Once an entity has been saved, changing its ID value can cause the next write to target a different key. The old key may remain in the store unless explicitly deleted by the old ID, producing two entries pointing to the same logical data or causing confusing lookup results.

Example of what to avoid:

```java
Customer customer = customers.findById("customer-1001").orElseThrow();
customer.setId("customer-9000");
customers.save(customer);
```

If business rules require changing an identifier, treat it as an intentional identifier migration: verify the target ID is unused, update related references, save the entity under the new ID, and delete the entry under the old ID in the proper order. With many backends, this workflow may require transactions or compensation mechanisms. A better design is usually to keep the technical ID immutable and update a separate business-code property.

## 9. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Repository cannot find a newly saved entity | Passed ID differs from the entity's value or targets a different keyspace | Check the actual ID and `@KeySpace` of the entity. |
| Type error when calling the repository | Generic ID type does not match the `@Id` property type | Align the types in the entity and `CrudRepository<T, ID>`. |
| Multiple entities overwrite the same slot | Duplicate IDs within one keyspace | Improve the ID assignment mechanism and enforce uniqueness checks. |
| ID remains null/empty after saving | Application did not assign a value and no generator is configured | Assign the ID before calling `save()` or configure an explicit ID generation mechanism. |
| Entity appears under a new key after changing ID | The ID was mutated after a previous save | Keep the ID immutable or perform a controlled ID migration workflow. |
| Annotation is not recognized as expected | Wrongly imported `jakarta.persistence.Id` or `javax.persistence.Id` | Use `org.springframework.data.annotation.Id` for Spring Data KeyValue. |

When debugging, check three points in order: whether the annotation import is correct, what value the annotated property holds, and whether the repository ID type matches. Only then check the keyspace and adapter configuration.

## 10. ID Design Checklist

- Annotate the identifier property with `org.springframework.data.annotation.Id`.
- Declare an appropriate `@KeySpace` to partition entities.
- Choose an ID type and use the same type in `CrudRepository<Entity, ID>`.
- Assign a valid ID value before saving if no dedicated generator exists.
- Ensure the ID is unique within the keyspace and stable over the entity's lifecycle.
- Avoid using mutable business properties as technical IDs.
- Do not confuse Spring Data's `@Id` with JPA's ID annotations.
- Verify adapter/backend behavior on duplicate IDs or entity updates.

When Spring Data recognizes the ID property properly, the repository can locate entities consistently by keyspace and ID. This is the foundation for reading, existence checking, updating, and deleting in Spring Data KeyValue; meanwhile, ID assignment, conflict handling, and data durability remain decisions for the application and backend.
