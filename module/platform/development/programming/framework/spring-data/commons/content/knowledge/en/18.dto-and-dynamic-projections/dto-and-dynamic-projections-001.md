# Constructor-Based DTOs and Parameter Names

## 1. DTO projections created from query data

A customer list screen might only need an identifier and a full name. A repository can return a DTO dedicated to that need, instead of exposing the entire entity to the caller.

With class-based projections, the framework or the store's query mechanism instantiates the DTO object via its constructor. When a store optimizes field selection based on the DTO type, the constructor parameter names help identify which properties need to be read. See [Spring Data Commons — Class-based Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.dtos).

Two questions must be answered separately:

1. Which properties need to be fetched from the data source?
2. In what order and types are the fetched values passed to the constructor?

In derived queries, constructor metadata plays a key role in answering the first question. In an explicit JPQL constructor expression written with `new`, the expression list in the query determines the arguments of the DTO instantiation call.

This lesson focuses on the constructor and parameter-name contract. The JPQL illustrations are specific to JPA; how DTOs are instantiated in other stores must be verified against the corresponding module.

## 2. Example DTO with a single explicit constructor

### 2.1. The domain model to read

Suppose the application maps a `Customer` domain type with the following properties:

| Domain property | Type | Role |
|---|---|---|
| `id` | `Long` | Customer ID |
| `firstName` | `String` | First name |
| `lastName` | `String` | Last name |
| `email` | `String` | Contact information |
| `active` | `boolean` | Active status |

The DTO for the list screen takes only the first three values. The examples assume the application's Java and Spring Data versions support the APIs used, along with a store that supports the corresponding projection path.

### 2.2. DTO using a regular class

```java
package example.readmodel;

public final class CustomerSummary {

    private final Long id;
    private final String firstName;
    private final String lastName;

    public CustomerSummary(
            Long id,
            String firstName,
            String lastName) {

        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public String getDisplayName() {
        String first = firstName == null ? "" : firstName;
        String last = lastName == null ? "" : lastName;

        return (last + " " + first).trim();
    }
}
```

The public constructor provides all the inputs required for the DTO shape. The `final` fields are assigned at object creation time; the example does not need setters or a no-arg constructor.

`getDisplayName()` only computes a label from already-available data. It does not trigger a request to read a `displayName` property from the database because it is not a constructor parameter used to select inputs.

This DTO is not declared as an entity and does not belong to the `Customer` type hierarchy. It represents a separate read result.

### 2.3. Repository returning a DTO

```java
import java.util.List;

import example.readmodel.CustomerSummary;
import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    List<CustomerSummary> findByActiveTrueOrderByIdAsc();
}
```

The query method selects active customers. The returned element type is `CustomerSummary`, while the repository's domain type remains `Customer`.

For a row of data:

```text
id        = 41
firstName = An
lastName  = Nguyễn
active    = true
```

creating the DTO is equivalent in meaning to:

```java
new CustomerSummary(41L, "An", "Nguyễn");
```

This describes the expected outcome, not an assertion that every store uses the exact same internal instantiation layer.

## 3. Constructor parameter names are part of the read contract

### 3.1. Field and getter names do not automatically fix parameter names

In the DTO above, the parameters `id`, `firstName`, and `lastName` match the domain properties.

If you change the constructor to:

```java
public CustomerSummary(
        Long id,
        String givenName,
        String familyName) {

    this.id = id;
    this.firstName = givenName;
    this.lastName = familyName;
}
```

Java still understands the field assignments. However, when the projection path uses parameter names to determine which properties to read, `givenName` and `familyName` no longer match the `Customer` model described above.

Keeping the field named `firstName` or the getter named `getFirstName()` does not automatically make the `givenName` parameter equivalent. The framework does not inspect the constructor body to infer the meaning of each assignment.

For derived DTO projections in the example, keep parameters named after the properties to read:

```java
CustomerSummary(Long id, String firstName, String lastName)
```

### 3.2. Domain property names differ from column names

Suppose the JPA mapping has:

```java
@Column(name = "first_name")
private String firstName;
```

The DTO parameter name is still `firstName`, because that is the domain's Java property. `first_name` is the column name handled by the persistence mapping.

| Component | Correct name in the example |
|---|---|
| Domain property | `firstName` |
| DTO parameter for property-based discovery | `firstName` |
| Database column | `first_name` |
| DTO getter for callers | `getFirstName()` |

Renaming the parameter to `first_name` just to match the schema can break the property-name contract.

For native queries or custom result mappings, column names and aliases belong to a different contract. You must identify which conversion path is being used before applying naming rules.

### 3.3. @Param does not name constructor parameters

`@Param` on a repository method serves to bind query parameters, such as `:lastName`. It does not replace the DTO's parameter-name metadata.

Similarly, annotations meant for JSON do not implicitly instruct the query engine how to select properties for the DTO. Each metadata layer has its own responsibility:

| Metadata | Responsibility |
|---|---|
| DTO constructor parameter names | Describe the inputs used to construct the DTO |
| `@PersistenceCreator` | Indicate which constructor to use when multiple options exist under a supported mechanism |
| `@Param` on the repository | Bind method arguments to query parameters |
| Entity mappings such as `@Column` | Relate properties to stored data |
| Serialization configuration | Determine the shape of data when serialized externally |

## 4. Source names must remain available at runtime

### 4.1. Role of -parameters

Seeing `firstName` in the source code does not prove that reflection can read that name at runtime. For regular Java classes, you need to ensure the compilation pipeline retains parameter-name metadata.

The `javac -parameters` option stores constructor and method parameter names in the class file so reflection can read them. See [javac — -parameters](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html#standard-options).

An illustrative compile command for a standalone DTO:

```text
javac -parameters -d out src/example/readmodel/CustomerSummary.java
```

In a real project, the equivalent compiler configuration must be applied to the module that produces the DTO. If the DTO resides in a precompiled JAR library missing this metadata, adding the option to a module that consumes the JAR will not fix the class files inside that library.

Do not rely solely on the IDE displaying variable names or having debug information as proof that the discovery mechanism in your framework version can read constructor names.

### 4.2. Inspecting metadata via reflection

The Java snippet below illustrates how to inspect a DTO class's constructor:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

import example.readmodel.CustomerSummary;

Constructor<CustomerSummary> constructor =
        CustomerSummary.class.getDeclaredConstructor(
                Long.class, String.class, String.class);

for (Parameter parameter : constructor.getParameters()) {
    System.out.println(
            parameter.getName()
            + " / namePresent="
            + parameter.isNamePresent());
}
```

With parameter-name metadata properly preserved for the declared constructor, the expected output is:

```text
id / namePresent=true
firstName / namePresent=true
lastName / namePresent=true
```

If metadata is absent, reflection may supply synthetic names like `arg0`. `Parameter.isNamePresent()` helps distinguish real names stored in the class file from synthetic names. See [Java Parameter API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Parameter.html).

This is a diagnostic example, not output from running against a specific project's artifact. Valid metadata also only confirms part of the picture; you still need to check the domain properties and the actual query.

### 4.3. Name-based discovery differs from normal constructor calls

Java can invoke `new CustomerSummary(...)` based on type signatures and argument positions without needing parameter names at runtime.

Therefore, the fact that manual DTO instantiation code runs does not prove the framework can determine which properties to select for a derived projection. The two operations use different information.

## 5. Multiple constructors require an explicit choice

A projection DTO should have a single constructor serving the shape of the data to be read. If the class has multiple constructors, the Commons documentation advises marking the intended constructor with `@PersistenceCreator`.

Example extending the `CustomerSummary` class with a convenience constructor while marking the full constructor:

```java
import org.springframework.data.annotation.PersistenceCreator;

// Constructors placed inside CustomerSummary;
// fields and getters remain the same as in the previous example.
public CustomerSummary(String firstName, String lastName) {
    this(null, firstName, lastName);
}

@PersistenceCreator
public CustomerSummary(
        Long id,
        String firstName,
        String lastName) {

    this.id = id;
    this.firstName = firstName;
    this.lastName = lastName;
}
```

The two-parameter constructor lets callers explicitly create a DTO when no ID is available yet. The three-parameter constructor is designated for the projection path.

When applying this variant, replace the old three-parameter constructor with the annotated one; do not keep two declarations with the same signature.

`@PersistenceCreator` resolves constructor selection. It does not:

- Rename `givenName` to the `firstName` property.
- Synthesize metadata that was stripped from the class file.
- Add a missing property to the domain.
- Fix the expression order in an explicitly written JPQL query.

Store-specific domain object materialization rules can be broader than these DTO projection rules. The general object mapping documentation also states its scope as modules that have their own mapper; JPA delegates mapping to the provider. Do not carry over one module's entity creation algorithm unchanged to every DTO query. See [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

## 6. Records express the constructor contract concisely

If the project's Java version supports records, the `CustomerSummary` class can be replaced with:

```java
package example.readmodel;

public record CustomerSummary(
        Long id,
        String firstName,
        String lastName) {
}
```

This is an alternative definition; do not place a class with the same name in the same package.

The record components clearly express the three input fields. A record has a corresponding canonical constructor and accessors:

```java
summary.id();
summary.firstName();
summary.lastName();
```

When switching from a class with getters to a record, callers must use the record's API. Component names must still conform to the property-based projection contract.

Records also have `equals`, `hashCode`, and `toString` generated from their components. A record's immutability is shallow; a component referencing a mutable collection still requires separate design if you want its contents fixed. See [Java Record API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html).

For the example's `Long` and `String` components, a record is a concise read-model result. It does not automatically produce valid mapping for a mismatched query or make every store support the same constructor projection path.

## 7. Names, order, and types play different roles by query type

### 7.1. Derived queries rely on DTO metadata

In the pattern:

```java
List<CustomerSummary> findByActiveTrueOrderByIdAsc();
```

constructor metadata helps the query path identify properties such as `id`, `firstName`, and `lastName`. The store produces results suitable for building the DTO.

The filter condition `active = true` does not require the DTO to have an `active` parameter. Properties used for filtering and properties returned can differ.

### 7.2. JPQL constructor expressions pass arguments positionally

With JPA, you can explicitly write DTO instantiation in JPQL:

```java
import java.util.List;

import example.readmodel.CustomerSummary;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

// Method placed in CustomerRepository.
@Query("""
        select new example.readmodel.CustomerSummary(
                c.id, c.firstName, c.lastName)
        from Customer c
        where c.lastName = :lastName
        order by c.id
        """)
List<CustomerSummary> findSummaryByLastName(
        @Param("lastName") String lastName);
```

The DTO class name in the `new` expression is the fully qualified name including package. The order `c.id, c.firstName, c.lastName` corresponds to the `Long, String, String` constructor.

If you accidentally write:

```text
new example.readmodel.CustomerSummary(
    c.id, c.lastName, c.firstName)
```

the two string arguments are swapped. The signature still has the shape `Long, String, String`, so type checking may fail to catch the semantic error. The result may place the last name into the first-name field and vice versa.

Constructor parameter names do not turn a JPQL constructor expression into a named-argument call. Once the query lists arguments, you must verify the position and meaning of each expression.

Do not put an `as firstName` alias inside the arguments of a JPQL constructor expression. Aliasing rules for interface projections do not copy over verbatim to `select new`. See [Spring Data JPA — JPQL Queries](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa.queries).

### 7.3. Query rewriting and native queries depend on version

Spring Data JPA has the ability to rewrite certain queries into constructor expressions. That capability depends on the query form and version; do not assume every `select` statement will automatically be transformed into a DTO correctly.

For native queries, you must evaluate how the JPA module version in use maps results. If results do not match the constructor directly, a result-set mapping or a separate conversion step may be needed.

| Execution path | Points to verify |
|---|---|
| Derived DTO projection | Selected constructor, parameter names, and domain properties |
| JPQL `select new` | Fully qualified class name, expression order, and constructor types |
| Native query | Order, actual data types, and supported result mapping |
| Store with its own object mapper | That module's DTO instantiation and metadata rules |
| Manual DTO creation in service | Application-authored mapping code |

Do not use the success of a single query row to conclude that every DTO with the same number of fields will be compatible.

## 8. Nulls, calculations, and data scope

### 8.1. Parameter types must accommodate actual values

If a query expression can return null, primitive parameters such as `long` or `boolean` cannot represent that state. You must decide whether to use an appropriate reference type, handle the value in the query, or enforce a well-founded invariant.

For example, a DTO for a left-join result might need `Long relatedId` instead of `long relatedId` if no related record exists.

A constructor can validate data, but a newly added `Objects.requireNonNull` can also cause previously valid rows to fail DTO construction. Required constraints must align with the query and business logic.

### 8.2. A DTO does not automatically compute an unsupplied parameter

If you add a `String displayName` parameter to the constructor, the property-name query path will need a way to supply that value. The framework does not automatically infer that it should concatenate first and last names.

If you only need a display label from already-fetched fields, you can use a computed method such as `getDisplayName()` in the initial class. If you want it computed in the database, you need a query that expresses the computation and a matching constructor.

Similarly, the support for nullable wrappers on interface projection getters does not prove that a DTO constructor with an `Optional<String>` parameter will be bound from a nullable scalar via the same mechanism.

### 8.3. A DTO only holds the data passed into it

DTO projections do not use getter proxies like interface projections do. Do not assume that a DTO field holding another interface will automatically become a nested projection.

If you need multi-level data, choose a query and mapping approach supported by the store. One option is fetching the required scalars and constructing nested DTOs in the service. Another is a constructor expression query supported by the provider, once verified.

Having fewer fields in a DTO also does not prove the query necessarily has fewer joins or fewer columns. You should observe the actual query path, especially when relationships, aggregations, or explicitly declared queries are involved.

## 9. Practice scenarios to understand the contract

The following scenarios are intended for applying to a target project. They are expectations to verify, not results already run on a specific set of libraries.

| Scenario | What to observe |
|---|---|
| DTO has one constructor, parameter names match domain | `id`, `firstName`, `lastName` are read accurately |
| DTO class compiled with name metadata | Reflection sees real names instead of only synthetic names |
| Constructor renames `firstName` to `givenName` | Property contract change is detected on the name-based discovery path |
| Two constructors exist | Projection constructor is explicitly chosen via a supported mechanism |
| Adding a no-arg constructor | Do not expect that addition alone to complete DTO mapping |
| Column is `first_name`, property is `firstName` | Keep parameter name matching the property in derived projections |
| JPQL swaps two `String` expressions | Swapped values are detected despite matching type signature |
| Query has null values | Constructor and parameter types handle them per the chosen invariant |
| Switching from class to record | Metadata, caller API, and mapping remain accurate |
| DTO packaged in another module | Inspect the actual artifact of the module containing the DTO |
| Switching stores or upgrading versions | Re-verify constructor projection support and fetched data |

Sample test data should use distinct first and last names, such as `firstName = "An"`, `lastName = "Nguyễn"`. If the two values are identical, a swapped-order bug can be masked.

When diagnosing issues, follow the dependency chain: which constructor is selected, what the parameter names and types are, whether the domain has the corresponding properties, and then how the query supplies the values. Reading it this way helps distinguish metadata errors from query errors and business-logic errors.

## 10. DTO contracts must be preserved during refactoring

For constructor projections, parameter names can directly affect which data is requested. Therefore, renaming a parameter is not always a harmless local change.

A maintainable DTO has a clear input shape, available metadata, and appropriate null rules. The repository expresses the right domain type; declared queries preserve argument order and types; callers treat the DTO as a read-result model.

When those pieces align, class or record DTOs help constrain and express the needed data without forcing callers to depend on the entire entity.
