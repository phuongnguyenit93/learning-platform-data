# KeyValueQuery Structure and the Role of Criteria Data Types

In the **SPRING_DATA_KEY_VALUE** module, `KeyValueTemplate` provides a direct query API over the key-value store. When you need to find entities by attribute, the application can describe the condition with `Criteria`, wrap that condition in `KeyValueQuery`, and pass both the query and the entity type to the template.

A query typically has three components to distinguish: the **criteria** describing the condition on an attribute, **KeyValueQuery** holding the query structure, and the **target entity type** indicating what type of object the results should be mapped to. The data type of the criteria value must also be compatible with the type of the attribute being compared. Confusing these roles can cause the query to fail to match data or return unexpected results.

## 1. What Is KeyValueQuery Used For?

`KeyValueQuery` is the query object in Spring Data KeyValue. It encapsulates a criteria definition (`CriteriaDefinition`) so the template or query layer can execute it on the configured adapter.

You can visualize the query flow as follows:

```mermaid
flowchart LR
    A[Criteria: field + operator + value] --> B[KeyValueQuery]
    B --> C[KeyValueTemplate.find]
    D[Entity class] --> C
    C --> E[KeyValueAdapter]
    E --> F[Iterable of entity]
```

For example, to find customers with status `ACTIVE`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class);
```

`Criteria` describes the condition `status = "ACTIVE"`. `KeyValueQuery` wraps the criteria. `Customer.class` specifies the entity type that the template should read and map. The template passes the query to the corresponding adapter/query engine.

## 2. Structure of a Criteria

A criteria usually describes three parts:

| Component | Meaning | Example |
|---|---|---|
| Attribute name | Entity field to check | `status` |
| Operator | How the value is compared | `is` |
| Comparison value | Value used in the condition | `"ACTIVE"` |

With the `Criteria` API, you can create a criteria using the `where` method and chain a comparison operator:

```java
Criteria statusCriteria = Criteria.where("status").is("ACTIVE");
```

The attribute name in the criteria must correspond to the property recognized by the mapping context on the entity. Double-check the exact field/property name, including uppercase and lowercase letters according to the mapping rules. Do not use SQL column names or backend physical key names unless those are also the mapped property names.

Example entity:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;
    private Integer age;

    // Constructors, getters, and setters
}
```

With this entity, `status`, `name`, and `age` are properties that can be used to describe conditions, provided the adapter/query engine supports the corresponding comparison.

## 3. Role of the Generic Type in KeyValueQuery

`KeyValueQuery` has a type parameter representing the type of criteria definition the query holds. For standard Spring Data KeyValue criteria, this parameter is usually `Criteria`, or it can be declared more generally via `CriteriaDefinition`.

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");

KeyValueQuery<Criteria> typedQuery =
        new KeyValueQuery<>(criteria);

KeyValueQuery<?> flexibleQuery =
        new KeyValueQuery<>(criteria);
```

This generic parameter is **not** the returned entity type and is **not** the ID type either. The three types have distinct roles:

| Position | Represents | Example |
|---|---|---|
| `KeyValueQuery<Criteria>` | Type of the wrapped criteria object | `Criteria` |
| `find(query, Customer.class)` | Target result entity type | `Customer` |
| `KeyValueRepository<Customer, String>` | Repository ID type | `String` |

Declaring `KeyValueQuery<Criteria>` enables the compiler to check the type of criteria passed into the query. Using `KeyValueQuery<?>` is helpful when a variable or method accepts multiple `CriteriaDefinition` types without needing to know the concrete type.

## 4. Role of the Criteria Value's Data Type

In addition to the generic type of `KeyValueQuery`, the value passed into the criteria itself has a Java type. This type should match the entity property and the desired comparison.

For example, if `age` is declared as `Integer`, the comparison value should be an integer:

```java
Criteria ageCriteria = Criteria.where("age").is(18);
```

If `status` is `String`, use a string:

```java
Criteria statusCriteria = Criteria.where("status").is("ACTIVE");
```

Avoid comparing an `Integer age` with the string `"18"` just because the input arrived from HTTP as text. Convert and validate at the application boundary before building the criteria:

```java
Integer age = Integer.valueOf(requestAge);
Criteria criteria = Criteria.where("age").is(age);
```

For date/time types, UUIDs, enums, or domain types, use a Java type consistent with the entity or with a converter supported by the mapping/backend. Just because one adapter can convert certain types does not mean every adapter follows the same conversion rules.

## 5. Creating a KeyValueQuery and Executing via Template

Complete example with `KeyValueTemplate`:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class CustomerSearchService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerSearchService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Iterable<Customer> findActiveCustomers() {
        Criteria criteria = Criteria.where("status").is("ACTIVE");
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

        return keyValueTemplate.find(query, Customer.class);
    }
}
```

The template takes both the query and the entity class. The entity class is required because the query only describes the condition; it does not itself indicate what object type to construct from the data returned by the adapter.

If the service only needs the results for iteration, keep the return type as `Iterable<Customer>`. If you need to sort or reuse them multiple times in a small operation, you can copy them to a collection after considering memory cost.

## 6. Combining Multiple Conditions

A business query often needs multiple conditions, such as status and region. The `Criteria` API provides ways to build combined criteria; the exact operator syntax should match the Spring Data KeyValue version in use.

Example illustrating combined conditions:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("region").is("north");

KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);
Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class);
```

From a business perspective, this condition requires both `status` and `region` to match. When you need to represent OR conditions, negation, or nested expression groups, check which combinations `Criteria` and the adapter's query engine support. Do not assume every backend executes all complex expressions identically.

## 7. Choosing Operators Appropriate to Data Types

The operator must match both the semantics of the field and the stored data type:

| Property Type | Condition Example | Notes |
|---|---|---|
| `String` | `status` equals `"ACTIVE"` | Pay attention to case normalization and whitespace |
| `Integer` / `Long` | `age` or `quantity` equals a number | Do not pass a number as a string if the field is numeric |
| `Boolean` | `enabled` equals `true` or `false` | Distinguish `false` from a missing/non-existent value |
| Date/Time | `createdAt` compared to a time value | Keep timezone and Java type consistent |
| Enum | `state` equals an enum constant | Check how the adapter stores and compares enums |

Example using an enum:

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED
}

Criteria criteria = Criteria.where("status")
        .is(CustomerStatus.ACTIVE);
```

The example above assumes the entity also stores the `status` property as type `CustomerStatus`. If the entity stores the enum as a string, pass the corresponding converted value or configure a consistent converter.

Do not choose an operator based solely on the Java type. For instance, greater-than comparisons make sense for numbers or timestamps, but do not always make business sense for identifiers. Verify that the operator is supported by both `Criteria` and the adapter, and verify actual behavior with tests.

## 8. Property Names and Property Paths

Criteria usually reference entity properties via the field/property name. If an entity has nested properties, such as `address.city`, the ability to query by path depends on the query engine and adapter. Do not assume nested path syntax or nested collection access is supported.

Example entity:

```java
public class Address {
    private String city;
}

@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private Address address;
}
```

Before writing criteria like `address.city`, verify whether the query engine supports nested properties and how the mapping context resolves that path. If not, consider storing the queried attribute in flat form or creating a dedicated index suited to the backend.

## 9. KeyValueQuery and Data Scope

Queries execute on the adapter used by `KeyValueTemplate` and according to the metadata of the passed entity class. Therefore, results are affected by:

1. The target entity class, e.g., `Customer.class`.
2. The keyspace declared via `@KeySpace` or the default mapping strategy.
3. The adapter/backend attached to the template.
4. The criteria and the execution capabilities of the query engine.

Two different templates may use two separate adapters. Running the same `KeyValueQuery` on two templates will not necessarily return the same data because each adapter may hold a different dataset.

Keyspaces and queries do not replace access control. For multi-tenant data, you must add a tenant condition from an authenticated context and verify permissions before returning results. Do not accept arbitrary property names or query expressions directly from clients without whitelisting and input validation.

## 10. Adapter-Dependent Query Capabilities

`KeyValueQuery` provides a common query structure, but that does not mean every adapter has the same performance or supports the same set of operators. An adapter may process conditions by scanning data in the keyspace, using its own indexes, or delegating the query to the backend.

With the Map adapter, keep in mind:

- ID lookups can use the Map structure directly.
- Attribute-based queries may need to inspect many entities in the keyspace.
- There is no default secondary index for every field.
- Complex queries or large datasets can consume significant time and CPU.
- Results and ordering should not be assumed stable if the API does not guarantee it.

When switching to another adapter, re-test your criteria, operators, data types, and converters. The same `KeyValueQuery` can have different execution costs or limitations on different backends.

## 11. Testing Criteria and Data Types

Query tests should verify both matching and non-matching data. For example:

```java
@Test
void findsCustomersByStatus() {
    customerRepository.save(new Customer("c-1", "Lan", "ACTIVE"));
    customerRepository.save(new Customer("c-2", "Minh", "SUSPENDED"));

    Criteria criteria = Criteria.where("status").is("ACTIVE");
    KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

    Iterable<Customer> result =
            keyValueTemplate.find(query, Customer.class);

    List<Customer> customers = new ArrayList<>();
    result.forEach(customers::add);

    assertEquals(1, customers.size());
    assertEquals("c-1", customers.get(0).getId());
}
```

When writing real tests, add the corresponding imports, constructors, and adapter configuration. Beyond equality checks, test numbers, date/time types, enums, null/missing fields, and any other operators the application plans to use.

Some cases worth testing specifically:

1. Correct and misspelled property names.
2. Correctly typed and incorrectly typed criteria values.
3. Non-matching values and an empty keyspace.
4. Two entities with the same property in different keyspaces.
5. Queries running on the intended template/adapter.
6. Results under concurrent writes, if the application allows parallel reads and writes.

## 12. KeyValueQuery Construction Checklist

| Question | What to Determine |
|---|---|
| Which entity should the query find? | Pass the right target class when calling `find` |
| Which field is being compared? | Use the property name per the entity mapping |
| Which operator is appropriate? | Choose a meaningful comparison supported by the adapter |
| Is the criteria value the right type? | Align the Java type with the entity property or converter |
| What is the generic of KeyValueQuery? | The criteria definition type, not the entity or ID |
| Which adapter does the template use? | Confirm the right data source and keyspace |
| Could the query be expensive? | Evaluate keyspace size and indexing support |
| Is there multi-tenant data? | Add a tenant condition from a trusted context and check permissions |
| Has it been tested? | Verify matching, non-matching, and mistyped data |

`KeyValueQuery` encapsulates criteria so `KeyValueTemplate` can query entities according to the configured metadata and adapter. Properly understanding the query's generic type, the criteria value's data type, and the target entity type makes queries clear, type-safe, and easy to test. Operator support, conversions, and performance still depend on the specific query engine and adapter the application uses.
