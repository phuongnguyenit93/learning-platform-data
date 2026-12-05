# The Role of Property Types, Getters, and Setters in Querying

## Context

In Spring Data KeyValue, an entity is an object model mapped to values residing in a keyspace. When an application searches by property, the query condition must match the property name and the object's actual value. Therefore, data types, property naming, getters, and setters all affect how data is read, written, and queried.

The `SPRING_DATA_KEY_VALUE` module provides hands-on practice with entities, keyspaces, `KeyValueTemplate`, and repositories for key-value data. This lesson focuses on an error-prone part of model design: how Spring Data recognizes properties, how the query engine reads values, and why an unsuitable getter or property type can cause queries to return incorrect results or find no data.

We will use a `Customer` entity with properties `email`, `age`, `active`, and `address`. The repository examples use Map repositories; direct queries use the KeyValue API to illustrate expressions over properties. Exact query method and expression support can depend on the Spring Data version and adapter, so verify against your application's actual adapter.

## 1. Properties in the Entity Model

A property is a named attribute with a value in the object model. In a JavaBean, a property is typically exposed through a getter and optionally a setter:

| Property | Getter | Setter | Example Data Type |
| --- | --- | --- | --- |
| `email` | `getEmail()` | `setEmail(String)` | `String` |
| `age` | `getAge()` | `setAge(Integer)` | `Integer` |
| `active` | `isActive()` | `setActive(boolean)` | `boolean` |
| `address` | `getAddress()` | `setAddress(Address)` | `Address` |

The property name is `email`, not `getEmail`. In query methods, the attribute name used to derive the query is also the property name, such as `findByEmail`, rather than `findByGetEmail`.

A property should have a data type that matches its business meaning. Age should be numeric, an on/off flag should be boolean, an instant in time should use a date/time type, and an identifier should have a stable type. Storing a numeric value as a string can prevent comparisons or sorting from preserving numeric semantics.

## 2. Sample Entity

The example below declares a customer entity with an explicit keyspace:

```java
package com.example.keyvaluestore.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private Integer age;
    private boolean active;
    private Address address;

    protected Customer() {
    }

    public Customer(String id, String email, Integer age,
                    boolean active, Address address) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public Integer getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }

    public Address getAddress() {
        return address;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public void setActive(boolean active) {
        this.active = active;
    }

    public void setAddress(Address address) {
        this.address = address;
    }
}
```

```java
package com.example.keyvaluestore.model;

public class Address {

    private String city;
    private String postalCode;

    protected Address() {
    }

    public Address(String city, String postalCode) {
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

In this example, `Customer` is the entity stored in the `customers` keyspace; `Address` is a nested object. `@Id` marks the identifier property. Getters provide a way to read properties according to JavaBean conventions; setters allow updating properties when the mapping mechanism uses property access.

## 3. How Does Spring Data Map Fields and Properties?

Spring Data builds entity metadata to know the entity type, ID, and mappable properties. Two concepts should be distinguished:

- **Mapping access** determines how Spring Data reads and writes values when converting between the entity and the storage structure.
- **Query property access** determines how the query engine retrieves a property value to evaluate query conditions.

By default, Spring Data commonly uses field access for mapping: the framework can read or write fields directly without invoking setters. You can opt into property access with `@AccessType` if you want mapping to go through getters/setters:

```java
import org.springframework.data.annotation.AccessType;

@AccessType(AccessType.Type.PROPERTY)
public class Customer {

    private String email;

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

This trimmed example illustrates choosing property access. When using that approach, the setter must be able to accept the value written by the mapping framework, and the getter must return the value the framework needs to read. Check the `@AccessType` package and API for the Spring Data version your project uses.

The Map adapter's query engine can use SpEL's property access mechanism to read values on objects. For this style of querying, clear JavaBean getters make property representation easy to understand and verify. Do not conclude that a setter is always required for a query to read a property: setters mainly relate to writing values when using property-based mapping or when the application needs to mutate the object.

An entity with only fields and no getters/setters can still be mapped via field access in appropriate cases. However, if a query expression needs to read a property through a property accessor and cannot find a matching accessor, the query may not behave as expected. Design entities with consistent accessors, especially when querying by properties.

## 4. How Getters Affect Property Reading

A getter is a no-argument method that returns a property's value. Common forms:

```java
public String getEmail() {
    return email;
}

public Integer getAge() {
    return age;
}

public boolean isActive() {
    return active;
}
```

In JavaBeans, `getEmail()` represents the `email` property; `isActive()` typically represents the boolean property `active`. `getActive()` may be used for booleans in some models, but choose one consistent convention and avoid declaring multiple competing getters for the same property.

A getter should return the exact property value, remain stable, and have no side effects. Do not write getters that query another service, mutate entity state, or return a value that changes over time. If the query engine invokes the getter while filtering many entities, a getter with side-effect logic can make results unpredictable and queries expensive.

Example of what to avoid:

```java
public String getEmail() {
    // Do not access the network or mutate data here.
    return emailService.loadCurrentEmail(id);
}
```

An appropriate getter should simply return the object's state:

```java
public String getEmail() {
    return email;
}
```

### Naming Rules

- Use `getXxx()` for regular properties.
- Use `isXxx()` for boolean properties following JavaBean conventions.
- Start property names with a lowercase letter by convention, such as `email`, `displayName`, `active`.
- Avoid getters with parameters or multiple getters for the same property name returning different types.
- For acronyms like `URL` or `ID`, pay attention to JavaBeans rules when deriving property names; the simplest approach is clear field and accessor names such as `url`/`getUrl()` or `id`/`getId()`.

Code-generation libraries like Lombok can generate getters/setters, but verify the generated method names after compilation. Fluent accessor configurations like `email()` instead of `getEmail()` do not follow standard JavaBean conventions and may not be recognized as expected by some introspection mechanisms or property accessors.

## 5. How Setters Affect Writing and Updating Properties

A setter is a method that accepts a value and updates the corresponding property:

```java
public void setEmail(String email) {
    this.email = email;
}

public void setAge(Integer age) {
    this.age = age;
}
```

Setters play their clearest role when mapping uses property access, when the application needs to modify an entity after creation, or when a framework needs to assign values via JavaBean conventions. A setter should accept a data type matching the property and update the correct field.

Guidelines to follow:

- Do not swap fields during assignment, such as `this.email = age`.
- Do not silently discard valid values that mapping needs to write.
- If validation is needed, keep rules simple and clear; consider placing business checks in constructors or services.
- Do not return another type or perform undocumented implicit conversions.
- For immutable properties, use a constructor/factory compatible with mapping instead of creating fake setters just to satisfy a framework.

Setters are not mandatory for every entity. With field access, Spring Data can write directly to fields. With immutable entities, Spring Data can use constructors or appropriate instantiation mechanisms if metadata and constructor binding are properly declared. What matters is that entity creation and writing are consistent with the mapping strategy in use.

## 6. How Data Types Affect Query Conditions

The query engine evaluates conditions against the actual runtime value of a property. Data types must match the operators and literals in the expression.

| Property Type | Example Condition | Notes |
| --- | --- | --- |
| `String` | `email == 'an@example.com'` | Strings are quoted; case sensitivity depends on the operator and query engine. |
| `Integer` | `age >= 18` | Use numeric literals without quotes when numeric comparison is desired. |
| `boolean` | `active == true` | Use boolean literals. |
| `BigDecimal` | `balance >= 100.00` | Keep decimal types consistent and verify how the adapter compares them. |
| `LocalDate` or temporal types | Date/time conditions | Check conversion support and literal representation in the query engine. |
| Enum | Status comparisons | Use the enum representation supported by the adapter and expression; test explicitly. |

For example, if `age` is declared as `Integer`, the query `age >= 18` expresses a numeric comparison. If `age` is stored as a `String`, the data may be compared lexicographically as strings or fail to convert as expected. For complex types, do not rely on implicit conversion without verifying it first.

Wrapper types such as `Integer`, `Long`, or `Boolean` can represent `null`; primitive types such as `int` and `boolean` always have a default value. Choose based on whether the business domain distinguishes "no value yet" from `0` or `false`.

## 7. Querying with a Repository

With Map repositories, you can declare repository query methods by property:

```java
package com.example.keyvaluestore.repository;

import java.util.List;
import org.springframework.data.repository.CrudRepository;
import com.example.keyvaluestore.model.Customer;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

`findByEmail` references the property named `email`. Spring Data parses the method name to construct the query based on the entity's metadata. The `String` parameter type also matches the type of the `email` property.

A service can invoke the repository as follows:

```java
List<Customer> customers = customerRepository.findByEmail("an@example.com");
```

If a property is renamed from `email` to `contactEmail`, update both the entity and related query methods, such as `findByContactEmail`. Renaming a getter alone without understanding property mapping can change how the framework recognizes the property, especially if the entity relies on property access.

Query derivation can support various operators and property paths depending on the query creator. Do not assume every keyword is supported identically across all adapters. When using advanced operators, nested paths, or sorting, check the documentation for your exact version and write tests confirming behavior on the adapter in use.

## 8. Querying Directly via KeyValueTemplate

When conditions need to be expressed directly, the application can use `KeyValueOperations`/`KeyValueTemplate` together with `KeyValueQuery`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class CustomerSearch {

    private final KeyValueOperations operations;

    public CustomerSearch(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Iterable<Customer> findAdults() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("age >= 18");

        return operations.find(query, Customer.class);
    }
}
```

In the Map adapter, the query expression is evaluated against properties of the value. For example, `age >= 18` requires the `age` property to have a value comparable with the greater-than-or-equal operator. If the property does not exist, the getter cannot be resolved, or the data type is incompatible, the query may throw an error or fail to produce the expected results.

String query example:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'an@example.com'");

Iterable<Customer> customers = operations.find(query, Customer.class);
```

This expression uses the property name `email`, not a prefixed field name or getter method name. Supported syntax and operators should be verified against the adapter's query engine.

Do not concatenate untrusted user input directly into a SpEL expression string. Splicing arbitrary input into an expression can alter the expression's meaning and introduce unintended expression-execution risks. For conditions sourced from requests, prefer parameterized query methods or a query API with safe value-binding mechanisms supported by your version, while also validating and constraining input.

## 9. Nested Properties

An entity can contain another object, such as `Customer.address.city`. If the query engine and adapter support nested property access, the expression can reference a property path:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("address.city == 'Da Nang'");

Iterable<Customer> customers = operations.find(query, Customer.class);
```

For this path to work, `Customer` must expose the `address` property, and `Address` must expose the `city` property in a way recognized by the property accessor. If `address` is `null`, reading `address.city` may fail to evaluate as expected; define how missing values should be handled and test that case.

Querying a nested property is not the same as joining two independent entities. `address.city` accesses an object embedded inside `Customer`'s value, whereas a `customerId` pointing to another entity requires a separate read operation orchestrated by the application.

## 10. Sorting Also Uses Property Names

When requesting sorting, property names specify which property to compare. For example, with an API supporting `Sort`:

```java
import org.springframework.data.domain.Sort;

Iterable<Customer> customers =
        operations.findAll(Sort.by(Sort.Direction.ASC, "age"), Customer.class);
```

The `age` property must have comparable values. If the data contains `null` values, mixed incompatible types, or a getter returning shifting values, sorting results may not meet expectations. Keep data types uniform and test edge cases.

Sorting by a property does not automatically create an index. With the Map adapter, filtering and sorting may need to scan or process many values in memory, so cost grows with the number of elements.

## 11. Common Issues and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Query method cannot find the property | Wrong property name or incorrect method name parsing | Compare the property name in the entity with the name in the method. |
| Query results are always empty | Stored value has a different type, format, or letter case | Read back the saved entity; compare actual type and value. |
| Expression reports unable to read property | Getter/property accessor not recognized or wrong property path | Check getter, property name, visibility, and a minimal expression. |
| Value is missing after reading | Mapping access mismatches constructor, field, or setter | Check field/property access strategy and constructor binding. |
| Numeric query produces unexpected results | Numbers stored as strings or inconsistent types | Check type declarations and the actual data written into the Map. |
| Boolean property is not recognized | Non-conventional getter or duplicate getters | Check `isActive()`/`getActive()` and the property name. |
| Nested query fails on some records | Intermediate object is `null` or adapter does not support that path | Check missing data and test the query on a fully populated entity. |
| Sorting behaves unexpectedly | Inconsistent data types, `null` values, or non-deterministic getter | Check types, values, and getter stability. |

An effective diagnostic technique is to reduce the query to a simple condition on a `String` property, then incrementally add numeric, boolean, and nested properties. At the same time, read the entity back after saving to confirm the stored data matches the input. This distinguishes write-time mapping errors from query-time property-access errors.

## 12. Testing Property Behavior

Tests should verify both saving/reading entities and query results. The example below illustrates a repository-level test; the exact test context setup depends on your application configuration:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void findsCustomerByEmailProperty() {
        Customer customer = new Customer(
                "customer-42",
                "an@example.com",
                25,
                true,
                new Address("Da Nang", "550000"));

        customers.save(customer);

        List<Customer> result = customers.findByEmail("an@example.com");

        assertThat(result).hasSize(1);
        assertThat(result.get(0).getAge()).isEqualTo(25);
        assertThat(result.get(0).isActive()).isTrue();
    }
}
```

This example assumes the test resides in a component-scanned package and the application has enabled Map repositories. `@SpringBootTest` boots a real context so Spring provides `CustomerRepository`; in larger projects, you can use a test slice or minimal context configuration if the infrastructure permits. Use distinct IDs per test and clean up data afterward if the Map store is shared across multiple tests.

Additional test cases should cover:

- Properties with `null` values if permitted by the business domain.
- Numeric and boolean types with boundary values.
- Getters returning the expected values after saving and reading back.
- Setters updating properties when mapping uses property access.
- Nested properties with both a populated child object and a `null` child object.
- Query methods with an invalid property name failing fast during repository initialization or test execution.

## Conclusion

Property types define the meaning and comparison semantics of data; getters provide the property reading path per JavaBean conventions; setters support updates when the application or mapping strategy writes through properties. Spring Data can use field access by default, so setters should not be viewed as mandatory for every entity. Still, property access and the query engine rely on consistent metadata and accessors to read values accurately.

When writing query methods or expressions for Spring Data KeyValue, use property names, choose appropriate data types, keep getters side-effect-free and stable, and test against the real adapter. With the Map adapter, property-based queries generally process values in memory and do not automatically create indexes. A clear object model makes queries easy to understand, reduces mapping bugs, and keeps data behavior predictable.
