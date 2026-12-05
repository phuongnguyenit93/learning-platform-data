# Binding Parameters with $name, @Param, and Java Parameter Names

When declaring custom Cypher in Spring Data Neo4j (SDN), queries often need to receive data from a repository method or a service. Instead of concatenating input values directly into the Cypher string, use named parameters with the `$name` syntax. Spring Data binds those parameters to Java arguments through `@Param` or Java parameter names preserved at compile time.

Parameter binding allows a query to be reused with different values, maintains a clear boundary between query structure and input data, and prevents syntax errors and Cypher injection risks caused by unsafe string concatenation.

## 1. Parameter Syntax in Cypher

In Cypher, named parameters are written with a `$` prefix before the name. For example, `$email`, `$minimumAge`, and `$status` are parameters:

```cypher
MATCH (p:Person)
WHERE p.email = $email
  AND p.age >= $minimumAge
  AND p.status = $status
RETURN p;
```

Values are passed when executing the query. Cypher parses the query structure separately from parameter values, so the same statement can run with many different emails, ages, or statuses.

Parameter names in Cypher must correspond to the names bound from Java. For instance, if the query contains `$email`, the repository side must supply a parameter named `email`.

## 2. Using `@Param` to Link Java Names with `$name`

For repository methods with `@Query`, the clearest and most reliable approach is annotating each parameter with `@Param("...")`. The `@Param` annotation is imported from `org.springframework.data.repository.query.Param`.

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {email: $email})
        RETURN p
        """)
    Optional<Person> findByEmail(@Param("email") String email);
}
```

In this example:

- `$email` is the placeholder in the Cypher statement.
- `@Param("email")` declares the parameter name Spring Data uses for binding.
- `email` after `String` is the Java variable name in the method.

The name inside `@Param` must match the `$email` placeholder. The Java variable name can differ if the annotation specifies the binding name explicitly:

```java
@Query("MATCH (p:Person {email: $email}) RETURN p")
Optional<Person> findPerson(@Param("email") String address);
```

Here the Java variable is named `address`, yet Spring Data binds its value to the Cypher parameter named `email`. This is useful when the parameter name in the Java API differs from the name used in the query.

## 3. Using Java Parameter Names Without `@Param`

Spring Data can infer parameter names from the method signature if the Java code is compiled with the `-parameters` option. In that case, the following method can bind `email` to `$email` without an annotation:

```java
@Query("""
    MATCH (p:Person {email: $email})
    RETURN p
    """)
Optional<Person> findByEmail(String email);
```

To preserve parameter names in bytecode, you can enable `-parameters` in Gradle using the Groovy DSL:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

If this option is not enabled, parameter names may not be available at runtime for Spring Data to infer. Name-based binding can then fail during query initialization or execution. For code that needs to behave consistently across build configurations, declaring `@Param` explicitly is easier to verify.

Do not rely on local variable names or parameter names displayed in the IDE; what matters is the parameter name Spring Data can actually read from bytecode or annotations.

## 4. Binding Multiple Parameters in One Query

A method can accept multiple arguments. Each placeholder has its own name and is linked via a corresponding `@Param`:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (p:Product)-[:IN_CATEGORY]->(c:Category {code: $categoryCode})
        WHERE p.priceMinor <= $maxPriceMinor
          AND p.status = $status
        RETURN p
        ORDER BY p.priceMinor
        """)
    List<Product> findProducts(
            @Param("categoryCode") String categoryCode,
            @Param("maxPriceMinor") long maxPriceMinor,
            @Param("status") String status);
}
```

Parameter mapping in the example:

| Cypher Placeholder | Java Parameter | Sample Value |
|---|---|---|
| `$categoryCode` | `categoryCode` | `HARDWARE` |
| `$maxPriceMinor` | `maxPriceMinor` | `2500000` |
| `$status` | `status` | `ACTIVE` |

Conditions can reuse the same parameter multiple times. There is no need to create extra Java arguments if the same value is used in multiple places within the query.

## 5. Binding Lists and Maps

Cypher parameters do not only accept scalar values. You can pass collections to use with `IN`, or pass maps to work with multiple properties.

### Passing a List

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (p:Product)
        WHERE p.sku IN $skus
        RETURN p
        """)
    List<Product> findAllBySkus(@Param("skus") List<String> skus);
}
```

`$skus` receives a list of values. Cypher checks whether `p.sku` is in the list. If the list is empty, the query finds no products; decide beforehand how the API should handle empty input.

### Passing a Map

Cypher can receive a map to update a set of properties:

```cypher
MATCH (p:Product {sku: $sku})
SET p += $changes
RETURN p;
```

Here `$changes` is a map of key-value pairs. `SET p += $changes` adds or updates the provided properties; other properties on the node are preserved. If the map contains keys with `null` values, Cypher may remove the corresponding properties. Therefore, validate map contents and only allow business-permitted keys to be updated. Do not pass an arbitrary map directly from an external request onto a node without validation.

## 6. Parameterization Prevents Cypher Injection

Do not concatenate user input directly into Cypher strings. The following example is unsafe:

```java
String query = "MATCH (p:Person) WHERE p.email = '" + email + "' RETURN p";
```

If `email` contains quotes or Cypher syntax fragments, the query string can be altered unintentionally. The right way is to keep the query structure fixed and bind the value:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {email: $email})
        RETURN p
        """)
    Optional<Person> findByEmail(@Param("email") String email);
}
```

The driver sends parameter values separately from the Cypher statement. Input values therefore cannot become part of the query syntax.

Parameterization also helps Neo4j reuse query plans when the query structure remains unchanged and only values vary. Actual effectiveness also depends on the query plan cache, schema, indexes, and server version.

## 7. Parameters Are for Values, Not Arbitrary Cypher Structure

The `$name` placeholder is meant for data such as strings, numbers, booleans, dates/times, points, lists, or maps. It is not an arbitrary replacement for label names, relationship types, property keys, or Cypher keywords.

For example, you cannot treat the following query as a way to bind a label dynamically:

```cypher
MATCH (n:$label)
RETURN n;
```

If you need to choose between different labels or relationship types, design fixed query branches, or use dynamic token syntax supported by the project's Neo4j version. If you must construct part of the query structure dynamically in the application, only choose from a code-level allowlist of identifiers; never insert raw user-supplied identifiers into the query string.

Similarly, `$propertyName` does not automatically replace a property name in every syntactic position. Check the dynamic property access capabilities of the Neo4j version in use if the business logic genuinely requires dynamic property access.

## 8. Binding Parameters with `Neo4jClient`

In addition to repository `@Query`, SDN provides `Neo4jClient` for more flexible Cypher execution. You can use `.bind(value).to("name")` to bind a value to the `$name` placeholder:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonLookup {

    private final Neo4jClient neo4jClient;

    public PersonLookup(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<Long> countByEmail(String email) {
        return neo4jClient.query("""
                MATCH (p:Person {email: $email})
                RETURN count(p) AS total
                """)
                .bind(email).to("email")
                .fetchAs(Long.class)
                .mappedBy((typeSystem, record) -> record.get("total").asLong())
                .one();
    }
}
```

`.bind(email).to("email")` links the Java value to the `$email` placeholder. The name in `to(...)` does not include `$`; the `$` sign appears only in the Cypher statement. `mappedBy(...)` converts the `total` column in the record into a Java `Long`.

When binding multiple values, call `.bind(value).to("parameterName")` for each parameter. This preserves the same principle: data is transmitted separately, and the Cypher statement needs no string concatenation.

## 9. Naming Conventions and Checking Binding Errors

To keep code readable and less error-prone, follow consistent naming conventions:

1. Use meaningful names, such as `$customerId`, `$fromDate`, `$maxPriceMinor`.
2. For repository methods, make `@Param` match the placeholder in Cypher exactly.
3. Declare `@Param` for all custom query parameters if you want to avoid relying on compiler options.
4. Do not reuse the same name for two values with different meanings in the same query.
5. Check that Java types are compatible with the data types Cypher expects.
6. Handle `null`, empty collections, and empty results explicitly according to business rules.

Example of a parameter naming mistake:

```java
@Query("MATCH (p:Person {email: $email}) RETURN p")
Optional<Person> findByEmail(@Param("mail") String email);
```

The placeholder is `$email`, but the annotation declares the binding name `mail`. Spring Data cannot infer that these two names mean the same thing. Fix it to:

```java
Optional<Person> findByEmail(@Param("email") String email);
```

When encountering an unbound parameter error, check three places: the `$...` placeholder name in Cypher, the `@Param("...")` value, and the Java parameter name if relying on parameter name discovery. With `Neo4jClient`, check whether the name in `.to("...")` matches the placeholder.

## 10. Practice Exercise

Create a repository to search for products by category, status, and price limit:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (p:Product)-[:IN_CATEGORY]->(c:Category {code: $categoryCode})
        WHERE p.status = $status
          AND p.priceMinor <= $maxPriceMinor
        RETURN p
        ORDER BY p.priceMinor
        """)
    List<Product> search(
            @Param("categoryCode") String categoryCode,
            @Param("status") String status,
            @Param("maxPriceMinor") long maxPriceMinor);
}
```

Complete these tasks:

1. Call the method with `categoryCode = "HARDWARE"`, `status = "ACTIVE"`, and a specific price limit.
2. Rename the Java variable `categoryCode` to `category` while keeping `@Param("categoryCode")`; verify the query still binds by the annotation name.
3. Remove `@Param` and enable `-parameters`; verify Spring Data reads the Java parameter names properly.
4. Disable `-parameters` in a test environment and observe the difference when `@Param` is not declared.
5. Write a method accepting `List<String> skus` and using `p.sku IN $skus`.
6. Test an input containing quotes to verify parameterization preserves the data value without altering Cypher syntax.
7. Use `Neo4jClient` with `.bind(value).to("name")` to run a query counting results by email.

After the exercise, be able to explain how `$name` binds to `@Param`, when you can rely on Java parameter names, why `-parameters` matters, and why input strings should never be concatenated into Cypher.

## Conclusion

In Spring Data Neo4j custom Cypher, `$name` is the placeholder for data values. `@Param("name")` explicitly links a Java argument to the placeholder; without the annotation, Spring Data needs Java parameter names preserved in bytecode, typically via the `-parameters` compiler option. With `Neo4jClient`, use `.bind(value).to("name")`. Parameterize all input values, keep binding names consistent, and only construct dynamic query structure from controlled identifiers. This approach keeps queries safe, readable, and maintainable.
