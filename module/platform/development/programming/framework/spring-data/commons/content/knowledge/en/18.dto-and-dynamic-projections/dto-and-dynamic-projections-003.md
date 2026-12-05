# Selecting a Constructor with @PersistenceCreator When Needed

In the **DTOs and Dynamic Projections** chapter of the **SPRING_DATA_COMMONS** module, a class-based projection uses a DTO type to represent values read from a repository. When a DTO has multiple constructors, you must clarify which constructor describes the projection data, rather than letting convenience overloads blur the read contract.

**Place `@PersistenceCreator` on the constructor that Spring Data should recognize when constructor selection is ambiguous.** This annotation handles specifying the creator; parameter names, data types, and how the query supplies arguments must still align. Actual instance creation also depends on the store module and the query type.

## 1. How does a constructor participate in a projection?

With a DTO projection, the constructor is more than a way to invoke `new`. Its signature also describes the values that the result type expects to receive.

Suppose a mapped `Customer` domain type has the following properties:

| Property | Java type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Customer ID |
| `fullName` | `String` | Display name |
| `email` | `String` | Contact email |
| `active` | `boolean` | Active status |
| `internalNote` | `String` | Internal note not needed for the contact list |

The contact list DTO needs three values:

```text
CustomerContactDto(Long id, String fullName, String email)
```

Three concerns must be kept separate:

| Concern to identify | Question |
| --- | --- |
| Constructor selection | Which constructor is the DTO instantiation contract for the projection? |
| Determining input data | Which properties are needed from the domain or query? |
| Passing arguments | Which value goes into which parameter, and with what data type? |

Picking the right constructor does not automatically resolve the other two concerns.

Spring Data describes class-based projections using value types initialized through a constructor; when a store optimizes the amount of data read, constructor parameter names can be used to determine which properties to fetch. See [Class-based Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.dtos).

Unlike interface projections, here the result is an instance of the DTO. No interface proxy needs to be generated to provide getters for that DTO.

## 2. When is @PersistenceCreator needed?

`@PersistenceCreator` belongs to the package:

```java
import org.springframework.data.annotation.PersistenceCreator;
```

It is a Spring Data marker annotation to designate the preferred constructor or factory method in mechanisms that support creator metadata. See [PersistenceCreator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/PersistenceCreator.html).

Within the scope of DTO projections, practical choices are typically:

| DTO shape | Approach |
| --- | --- |
| Class with a single suitable constructor | Usually no extra annotation is needed just to select a constructor |
| Class with multiple constructors serving different needs | Mark the constructor used for projection |
| Plain Java record | The canonical constructor already expresses the components; usually no annotation is needed |
| Class with both a no-arg constructor and a data-taking constructor | Clarify the data-taking constructor when using DTO inference |
| Query with an explicit constructor expression | Still verify the expression's argument contract; the annotation does not replace the expression |

Do not assume a rule that "the constructor with the most parameters is always chosen". Also do not rely on the declaration order of constructors in source code.

In Commons' Java constructor discovery mechanism, there are branches for recognizing annotated constructors, no-arg constructors, and other candidates. See [PreferredConstructorDiscoverer](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/mapping/model/PreferredConstructorDiscoverer.java). For projections, proactively express intent rather than relying on a fallback that does not serve the read requirement.

In particular, adding a no-arg constructor is not a way to ensure Spring Data will choose the full-data constructor. It can alter constructor contract inference depending on the processing path in use.

## 3. A DTO with multiple constructors: mark a single creation path

Place the illustrative DTO in package `com.example.read`:

```java
package com.example.read;

import org.springframework.data.annotation.PersistenceCreator;

public final class CustomerContactDto {

    private final Long id;
    private final String fullName;
    private final String email;

    @PersistenceCreator
    public CustomerContactDto(
            Long id,
            String fullName,
            String email) {

        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public CustomerContactDto(Long id, String fullName) {
        this(id, fullName, null);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
```

The class has two valid constructors in Java:

- The three-parameter constructor represents the full data of the contact view.
- The two-parameter constructor serves application code when an email is not yet supplied; it is not the contact-list read contract in this example.

The annotation sits on the three-parameter constructor to indicate which constructor should be recognized for projection. Only one creator is intentionally marked in this design.

The getters allow consumers to read the data, yet they do not replace the constructor signature when the framework infers inputs from the constructor. Having matching getters does not turn two overloads into a single contract.

### The annotation does not alter Java's new call

Application code can still call:

```java
CustomerContactDto local =
        new CustomerContactDto(7L, "Linh Nguyen");
```

Here Java selects the two-parameter overload according to the call written. `@PersistenceCreator` does not redirect that call to another overload.

The same applies to manual calls from application mappers or factories. The annotation supplies metadata for Spring Data mechanisms that consume it; it does not alter Java's overload resolution rules.

### Keep the constructor's mapping contract straightforward

A data-receiving constructor should have clear parameter names and types and assign them to DTO state. Avoid putting service calls, additional data queries, or side effects inside the constructor merely to build a read result.

If the constructor validates data, clearly determine which nulls or invalid values can arrive from the source. An exception thrown by the constructor itself is a data or initialization-rule issue, not necessarily a constructor-selection bug.

## 4. Using the same DTO in fixed and dynamic projections

Suppose `Customer` is a domain type in the current repository package with the properties from section 1. The repository lives in an application configured with a store supporting this projection form:

```java
import java.util.List;

import com.example.read.CustomerContactDto;

import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    List<CustomerContactDto> findByActiveTrueOrderByIdAsc();

    <T> List<T> findByActiveTrueOrderByIdAsc(Class<T> projectionType);
}
```

Two illustrative calls:

```java
List<CustomerContactDto> fixed =
        repository.findByActiveTrueOrderByIdAsc();

List<CustomerContactDto> dynamic =
        repository.findByActiveTrueOrderByIdAsc(
                CustomerContactDto.class);
```

In the first method, the DTO type is already in the signature. In the second method, the caller provides `Class<T>` to choose the result type at call time. The dynamic projection mechanism is described in [Dynamic Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projection.dynamic).

In both cases, `CustomerContactDto` must still have a valid instantiation contract. Passing `CustomerContactDto.class` neither selects a specific constructor overload nor bypasses parameter-name and type requirements.

With sample data:

```text
id       = 7
fullName = "Linh Nguyen"
email    = "linh@example.test"
active   = true
```

the intended projection contract passes the corresponding values into the three-parameter constructor. Whether the query is narrowed to just those three properties must be confirmed against the store, query type, and project version; the annotation itself is neither a measurement nor a guarantee of optimization.

## 5. Parameter names, types, and order are separate requirements

### Parameter names must be readable when the framework infers properties

In the sample DTO, the names `id`, `fullName`, and `email` match properties of `Customer`. If you rename the parameters to `customerCode`, `label`, and `contact` simply because those names look nicer, name-based inference cannot automatically know which properties the new names correspond to.

Commons' return-type metadata implementation inspects the constructor and takes parameter names as the DTO's input properties. See [ReturnedType](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/query/ReturnedType.java).

For regular Java classes, parameter-name information must be preserved in compilation output when the mechanism in use needs to read it. The `-parameters` compiler option stores parameter names so reflection can retrieve them. See [javac documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html).

`@PersistenceCreator` does not synthesize missing parameter names into bytecode. You might select the right constructor and still fail to infer input properties.

### Property names differ from column or physical field names

If the domain property is `fullName` while the database column is `full_name`, do not change the DTO constructor parameter to `full_name` in the derived query example.

Use the model's property in the inference contract and let the store's mapping mechanism handle storage names according to its capabilities. Native queries are a different context, where result names, types, and order must be checked separately.

### Compatible types do not guarantee correct semantics

Two values that are both `String` can be swapped and still satisfy the Java signature. A type-valid constructor can still receive the wrong content if query expressions pass arguments in the wrong order.

Therefore, verify separately:

1. Does the creator point to the intended constructor?
2. Do the parameter names express the right data under the inference mechanism?
3. Are the types and count of values compatible?
4. Is the argument-passing order right for the query type in use?

## 6. Distinguishing creator metadata from how JPA invokes constructors

With Spring Data JPA, distinguish queries that are derived or rewritten to build a DTO from queries that already declare an explicit constructor expression. The JPA documentation advises using `@PersistenceCreator` when a DTO has multiple constructors; it also notes that queries already containing a constructor expression are not rewritten further through that DTO mechanism. See [DTO Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html).

A separate JPA example, continuing with the DTO in package `com.example.read`:

```java
import java.util.List;

import com.example.read.CustomerContactDto;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;

public interface JpaCustomerContactRepository
        extends Repository<Customer, Long> {

    @Query("""
            select new com.example.read.CustomerContactDto(
                c.id, c.fullName, c.email
            )
            from Customer c
            where c.active = true
            order by c.id
            """)
    List<CustomerContactDto> findActiveContacts();
}
```

The example uses Java 17 or later for text blocks, a JPA entity named `Customer`, and the properties stated above. The fully qualified DTO class name in the expression must match the actual package.

Here the expression explicitly states:

```text
new CustomerContactDto(c.id, c.fullName, c.email)
```

The provider must find a constructor matching the expression's arguments. `@PersistenceCreator` does not reorder expressions, supply missing arguments, or make incompatible types valid.

### An example that is semantically wrong yet type-valid

The following expression swaps email and name:

```text
new com.example.read.CustomerContactDto(
    c.id, c.email, c.fullName
)
```

The last two values are both `String`, so the signature can still match `(Long, String, String)`. However, the meaning is reversed:

| Constructor parameter | Expected value | Value passed by the wrong expression |
| --- | --- | --- |
| `id` | `c.id` | `c.id` |
| `fullName` | `c.fullName` | `c.email` |
| `email` | `c.email` | `c.fullName` |

Annotating the right constructor does not fix this bug. The query expression itself must be corrected.

If a two-parameter constructor exists for application code, a two-argument constructor expression will not automatically turn into three arguments just because the three-parameter constructor is annotated. You must examine the explicit contract of the expression written.

### For native queries, the annotation does not replace result mapping

When using native queries, verify the result columns, received Java types, and the ordering or result-mapping mechanism supported by JPA/the provider. If using `@SqlResultSetMapping`, that configuration must still be correct.

Do not treat `@PersistenceCreator` as a way to automatically map any `Object[]`, tuple, or arbitrary map into a DTO. It selects or clarifies the creator in paths that consult that metadata; it does not define the full contract of native results.

## 7. Java records often simplify the constructor contract

If a DTO is simply a set of values, a record can be a concise choice:

```java
package com.example.read;

public record CustomerContactRecord(
        Long id,
        String fullName,
        String email) {
}
```

A record directly expresses its three components and corresponding canonical constructor. In this typical case, there is no need to add `@PersistenceCreator` just to reconfirm the canonical constructor.

Convenience constructors are also possible:

```java
package com.example.read;

public record CustomerContactRecord(
        Long id,
        String fullName,
        String email) {

    public CustomerContactRecord(Long id, String fullName) {
        this(id, fullName, null);
    }
}
```

Commons' constructor discovery mechanism has dedicated handling for records to recognize the canonical constructor. Thus, do not mechanically apply the multi-constructor class rule to conclude that every record with an overload must also annotate a creator.

Records do not erase mapping requirements: component names, value types, and query contracts must still match. When using an explicit constructor expression, expression arguments must still match just as with a class.

When choosing between a class and a record, weigh the needs of the data type. A class with multiple valid instantiation paths can still be an appropriate design; `@PersistenceCreator` helps clearly express the creation path meant for Spring Data when needed.

## 8. Do not conflate DTO rules with all object-creation mechanisms

Spring Data's object mapping documentation specifies constructor or static-factory selection rules for modules that perform mapping themselves, such as MongoDB, Redis, Cassandra, and Relational. That documentation clearly states that JPA delegates entity mapping to the JPA provider. See [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

This matters because the same annotation can appear in many contexts, yet not every context passes through the same algorithm.

| Context | What to verify |
| --- | --- |
| DTO projection inferred from constructor | Which constructor and which input properties are recognized |
| JPQL constructor expression | Class, count, types, and order of arguments in the expression |
| Native query | The store/provider's result-mapping mechanism |
| Entity materialization in self-mapping modules | The module's creator and property-mapping rules |
| Interface projection | Proxy/accessor mechanism, not DTO constructor selection |
| Spring bean instantiation or JSON reading | The respective mechanism of the framework handling the object |

Several practical boundaries:

- The annotation API allows marking factory methods, yet do not infer that every DTO projection path will call an annotated static factory. Check the module's and query type's mechanism; the examples in this lesson use constructors.
- Do not place the annotation on a getter expecting to change which constructor is selected.
- Do not use this annotation in place of bean-creation rules or JSON deserialization configuration.
- Do not add `@Entity` to a DTO just to fix a constructor-mapping error.
- Do not generalize DTO constructor requirements to JPA entity constructor requirements.

In the example, the goal is a read result type with three values. Keeping that goal clear prevents turning the DTO into an object that tries to act as persistence entity, Spring bean, and response contract all at once with indistinguishable initialization paths.

## 9. Diagnosing failures by the right root-cause layer

When a DTO-returning query fails, do not sprinkle the annotation onto every constructor. Identify which layer the error belongs to:

| Symptom | Questions to check |
| --- | --- |
| Cannot infer a suitable constructor | How many constructors actually exist? Has the intended constructor been made unambiguous? |
| Cannot determine input properties | Were parameter names preserved at compile time and do they match domain properties? |
| Constructor not found for query | Are the query's argument count, order, and types accurate? |
| Result has all fields populated, but values are swapped | Are expressions of the same type transposed? |
| Error occurs only with native query | Do the native result and result mapping match the DTO signature? |
| Exception originates inside the constructor | Does the data source violate checks or assumptions in the constructor? |
| Dynamic projection fails while another projection works | Does the selected DTO type have a valid creator contract of its own? |

A concise diagnostic sequence for `CustomerContactDto`:

1. List the constructors the class actually has, including any generated by code-generation tools.
2. Identify the three-parameter constructor as the creation path needed for the projection.
3. Place `@PersistenceCreator` exclusively on that creation path if selection needs disambiguation.
4. Check that the names `id`, `fullName`, and `email` can be read by the framework under the inference mechanism in use.
5. Cross-check those names against domain properties and query expressions.
6. Inspect data types, especially numeric values, null values, and computed expressions.
7. Identify whether DTO instantiation is performed by Spring Data, a JPA constructor expression, or another result mapping.

This is a troubleshooting sequence for learners during integration, not a test execution report from the documentation.

### A no-arg constructor is not a universal fix

A DTO that already has a data-taking constructor does not need a no-arg constructor added merely because a query reports a mapping error. Read the error and identify the processing path first.

In the example, adding a no-arg constructor and setting fields to null will not explain why the query needs `id`, `fullName`, and `email`. It also introduces a DTO state that lacks required data.

### Do not mask errors by widening types overly broadly

If the `id` field or getter uses `Long`, do not rush to change it to `Object` just to avoid a DTO construction error. Check what the query actually returns and what the constructor expects.

Similarly, renaming parameters to `arg0`, `arg1` does not solve missing name metadata. The contract needs meaningful property names; compiler settings must preserve the information the inference mechanism requires.

## 10. Practice: one clear creator for one read view

Use the `Customer` domain with the properties in section 1 and a store supporting DTO projections:

1. Create `CustomerContactDto` with a three-parameter constructor and a two-parameter overload as in the example.
2. Explain why the three-parameter constructor is the contact-list read contract.
3. Mark the right constructor with `@PersistenceCreator`; verify the annotation's import.
4. Use the DTO via both a fixed-return method and a dynamic projection method taking `Class<T>`.
5. Verify how the project preserves constructor parameter names at compile time; do not confuse that with placing the annotation.
6. If using JPA, compare a derived query against an explicit constructor expression.
7. Analyze the case of swapping `fullName` and `email` in a constructor expression: why might there be no type error while data is still wrong?
8. Write a record alternative and explain why the canonical constructor makes intent clearer.
9. Distinguish creator-selection errors, property-name errors, and argument-order errors.

The desired outcome is a DTO whose projection creation path is clearly recognized, paired with a data contract that fits the query in use. `@PersistenceCreator` is the tool to specify the creator when needed; the correctness of the projection also rests on parameter metadata, source data, and each store's execution mechanism.