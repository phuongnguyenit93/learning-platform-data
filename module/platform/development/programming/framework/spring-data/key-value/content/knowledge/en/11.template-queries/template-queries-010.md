# Restricting Expression Trust and Avoiding Direct Input Concatenation

## Context

Spring Data KeyValue allows querying data through `KeyValueTemplate` and the adapter's query engine. With the Map adapter, query expressions can be written using Spring Expression Language (SpEL), such as `email == 'an@example.com'` or `age >= 18`. The expression describes the condition to evaluate against values stored in the keyspace.

An expression contains syntax and operators, whereas user input is the value to compare against. If input is concatenated directly into a SpEL string, special characters or operators sent by the user can alter the structure of the expression. When that happens, the application risks executing a different condition than intended, such as expanding query results beyond the authorized scope.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, queries, and adapters. This article explains the trust boundary between query text and data, how to avoid concatenating input directly into expressions, and measures for designing, validating, and testing safe queries.

## 1. Query Expressions Are Query Text

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private int age;
    private boolean active;

    protected Customer() {
    }

    public Customer(String id, String email, int age, boolean active) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public int getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }
}
```

A static SpEL expression can describe a condition:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'an@example.com'");

Iterable<Customer> result = operations.find(query, Customer.class);
```

In this example, the string `email == 'an@example.com'` is query text. The query engine parses and evaluates the expression on each value's properties according to the adapter's mechanism. Property names, comparison operators, and expression structure are all part of the query itself.

Distinguish two kinds of content:

| Content | Example | Required Trust Level |
| --- | --- | --- |
| Expression structure | `email == '...'`, `age >= ...`, `active == true` | Must be controlled by the application or generated from an allowlisted structure |
| Search value | Email, age, or status supplied by a request | Potentially untrusted; must be passed as data and validated per business rules |

Never treat an entire request string as harmless data when it is concatenated into an expression language.

## 2. Risks of Concatenating Input Strings into SpEL

An error-prone approach is building query text via string concatenation:

```java
public Iterable<Customer> findByEmail(String email) {
    String expression = "email == '" + email + "'";
    KeyValueQuery<String> query = new KeyValueQuery<>(expression);
    return operations.find(query, Customer.class);
}
```

The snippet above assumes `email` only ever contains ordinary data characters. However, input can contain quotes, operators, or fragments of SpEL syntax. When concatenated into query text, those characters can close the literal and alter the condition.

For example, a value containing content resembling logical operators can turn the intended expression:

```text
email == '<user value>'
```

into an expression with an extra conditional branch. This can return more entities than intended or cause the query to fail. The exact impact depends on the expression, query engine, and evaluation context used by the adapter.

This is a failure to separate data from syntax. The problem is not solved merely by checking whether the input looks like a valid email if the application still inserts that input directly into the expression string. Validation enforces business rules; it does not replace a safe value-passing mechanism.

## 3. Prefer Repository Derived Queries

For common search conditions, declare repository methods so Spring Data handles arguments as query values:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByEmailAndActive(String email, boolean active);

    List<Customer> findByAgeGreaterThanEqual(int minimumAge);
}
```

The service calls the repository with the value received from the request:

```java
public List<Customer> searchByEmail(String email) {
    validateEmail(email);
    return customerRepository.findByEmail(email);
}
```

Here, `email` is passed as a repository method parameter. The application does not inject its contents into query text. The query creator parses the method name and builds the condition based on entity metadata and the arguments.

Derived queries fit predetermined conditions like `findByEmail`, `findByEmailAndActive`, or `findByAgeGreaterThanEqual`. This keeps the query structure in source code, easy to review and far less risky than accepting an expression string from a client.

Keyword support and execution behavior still depend on the query creator, query engine, and adapter. Verify the methods you plan to use on the configured Spring Data KeyValue version.

## 4. Keep Query Text Static When Using KeyValueQuery

There are cases where an application needs to use `KeyValueQuery` directly. In those cases, keep the expression as a constant or construct it strictly from structures controlled by the application:

```java
private static final String ACTIVE_CUSTOMERS_EXPRESSION = "active == true";

public Iterable<Customer> findActiveCustomers() {
    KeyValueQuery<String> query =
            new KeyValueQuery<>(ACTIVE_CUSTOMERS_EXPRESSION);

    return operations.find(query, Customer.class);
}
```

This example puts no external input into the expression. The `active == true` condition is defined in code and does not change per request.

When filtering by a user-supplied value is required, prefer parameterized derived queries. If the backend or query engine provides a safe variable-binding API, use it only when the documentation for your exact version explicitly confirms that mechanism. Do not assume `KeyValueQuery` supports SQL-style placeholders such as `?` or `:email` unless the API in use provides that contract.

## 5. Do Not Accept Arbitrary SpEL Expressions from Clients

Do not design an endpoint that accepts a raw expression string and forwards it straight into `KeyValueQuery`:

```java
// Avoid: queryText comes directly from the HTTP request.
public Iterable<Customer> search(String queryText) {
    return operations.find(new KeyValueQuery<>(queryText), Customer.class);
}
```

Doing so allows clients to control query structure, property paths, and operators. This can exceed the search permissions the endpoint was intended to grant. An expression language can express arbitrary logic; the permitted expression scope also depends on the evaluation context configured by the application and adapter.

Instead, define a search DTO with permitted fields:

```java
public record CustomerSearchRequest(
        String email,
        Boolean active,
        Integer minimumAge) {
}
```

Then the service inspects each field and selects a pre-declared query. For example:

```java
public List<Customer> search(CustomerSearchRequest request) {
    if (request.email() != null && request.active() != null) {
        return repository.findByEmailAndActive(
                request.email(), request.active());
    }

    if (request.email() != null) {
        return repository.findByEmail(request.email());
    }

    if (request.minimumAge() != null) {
        return repository.findByAgeGreaterThanEqual(request.minimumAge());
    }

    return List.of();
}
```

This illustrates a finite set of conditions. If business requirements call for combining multiple optional filters, design a structured search API and control the supported combinations instead of letting clients send expression code.

## 6. Allowlist Property Names, Operators, and Sorting

Data values and property names are two different kinds of input. Derived queries can accept values as parameters, whereas property names, operators, and sort directions must be chosen by the application from an allowlist.

For example, if a client sends a field name to sort by, do not pass that string directly into `Sort.by` or a dynamic expression. Map external values onto a fixed set of choices:

```java
public enum CustomerSortField {
    EMAIL,
    AGE,
    FULL_NAME
}

public String resolveSortProperty(CustomerSortField field) {
    return switch (field) {
        case EMAIL -> "email";
        case AGE -> "age";
        case FULL_NAME -> "fullName";
    };
}
```

Sort direction must also be constrained to `ASC` or `DESC`. Never accept an arbitrary sort expression from a request. When using `Sort`, build the object from an allowlisted property and a validated direction.

This principle also applies to dynamic filters: the client can choose a field from a permitted set and supply a value; the application decides how to interpret the field and operator. Never let clients define query syntax.

## 7. Validation Remains Essential

Even after separating query structure from input values, business validation is still required:

- Emails must match the expected format and have a length limit.
- Search strings must have length limits to prevent oversized requests.
- Ages or numeric ranges must fall within valid bounds.
- Enums must accept only declared values.
- Null, empty, and whitespace-only values must have a clear policy.
- Lists of IDs or filters must bound the number of elements.

Simple validation example in a service:

```java
private void validateEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }

    if (email.length() > 254 || !email.contains("@")) {
        throw new IllegalArgumentException("Email is invalid");
    }
}
```

This check is only an abbreviated example and does not replace a full email validator if the application requires strict format validation. What matters is that validation runs before querying and the value is still passed through a repository parameter rather than concatenated into an expression.

## 8. Why Manual String Escaping Is Usually Not a Good Solution

A common workaround is replacing quotes or special characters before concatenating input into an expression. This approach is error-prone because:

- Escaping rules depend on SpEL syntax and literal types.
- An expression can contain multiple kinds of literals, operators, or property paths.
- Escaping only a few characters does not guarantee the remaining input cannot alter expression structure.
- Writing a custom escaper risks missing edge cases or parser differences across versions.

If a query API does not provide a safe value-binding mechanism, do not write a general-purpose escaper to turn external strings into SpEL. Switch to derived queries, a supported parameterized query API, or filter data in code within a small, bounded scope.

## 9. Filtering in a Service When No Suitable Query Exists

With the Map adapter and small datasets, it is sometimes practical to read entities and filter in Java:

```java
import java.util.stream.StreamSupport;

public List<Customer> findAtLeastAge(int minimumAge) {
    return StreamSupport.stream(repository.findAll().spliterator(), false)
            .filter(customer -> customer.getAge() >= minimumAge)
            .toList();
}
```

This example uses the entity's `age` property shown earlier, and the repository returns all entities via `findAll()`. It avoids constructing expressions from input, but reads all data and filters on the heap. Use this only when entity counts are small, bounded, and the cost has been accepted.

For large datasets, do not use `findAll()` as a workaround to avoid safe querying. Choose an adapter/backend with an appropriate parameterized query API, design supported query methods, or build a query engine with an explicit value-passing mechanism.

## 10. Distinguishing Stored Data from Query Structure

Values stored in entities can also come from untrusted sources. When the query engine evaluates an expression over a value, properties are read via the adapter's mapping/property-access mechanism. Therefore:

- Never turn data stored inside an entity into part of query text.
- Never build expressions by concatenating fields read from a database or message queue.
- Never allow property getters to have side effects or execute sensitive logic just because a query might read that property.
- Only expose the object model needed for filtering to the query engine.

For applications with a custom evaluation context, review which capabilities are permitted in that context. Do not expand the context to expose beans or access unnecessary for ordinary data queries.

## 11. Handling Query Errors

Malformed expressions, nonexistent properties, or incompatible data types can cause the query engine to raise errors when parsing or evaluating a query. Applications should:

1. Build and verify static expressions during code review or tests.
2. Permit only pre-defined property/operator combinations.
3. Validate input before calling the repository/template.
4. Log errors with enough information for diagnosis without logging secrets or full sensitive payloads.
5. Return appropriate input error messages without exposing stack traces or evaluation context details to clients.

If query text is loaded from internal configuration, validate that configuration at application startup or in tests. Internal configuration can also be wrong or accidentally edited; do not treat every string read from a config file as valid by default.

## 12. Testing to Verify Input Is Treated as Data

Tests should verify both correct results and resistance to unintended syntax changes:

| Case | Expectation |
| --- | --- |
| Normal valid email | Returns only entities matching that email |
| Email containing quotes or special characters | Rejected by validation or passed as a literal value; does not alter query structure |
| String containing logical keywords such as `or` | Treated as data, does not become an expression operator |
| Empty or overly long string | Handled according to validation rules |
| Sort field not on allowlist | Rejected before constructing `Sort` or query |
| Nonexistent property path in code | Caught by tests or startup checks, never client-controlled |
| Syntactically invalid static expression | Caught by tests before deployment |

Example test for a derived query:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerSearchTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void treatsEmailAsAValue() {
        customers.save(new Customer(
                "customer-1", "an@example.com", 25, true));
        customers.save(new Customer(
                "customer-2", "binh@example.com", 30, true));

        List<Customer> result = customers.findByEmail("an@example.com");

        assertThat(result).extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

This example assumes the entity and repository have the corresponding constructors/properties and that the test context has Map repositories enabled. Add tests with strings containing special characters and verify the service does not build query text via string concatenation. Each test should use distinct IDs and isolate the store so outcomes do not depend on execution order.

## 13. Safe Query Design Checklist

- [ ] Query text is a constant or built strictly from application-controlled structures.
- [ ] HTTP input, messages, or stored data are never concatenated directly into SpEL.
- [ ] Derived queries are preferred for common search conditions.
- [ ] Placeholders/bind variables are used only when confirmed supported by the version's API.
- [ ] Properties, operators, and sort directions are allowlisted.
- [ ] Input values are validated against business rules and size limits.
- [ ] Arbitrary raw expressions are never accepted from clients.
- [ ] Evaluation context exposes only necessary functionality.
- [ ] Tests cover special characters, logical operators, empty data, and unknown sort fields.
- [ ] Detailed parser or evaluation errors are not returned to clients.

## Conclusion

SpEL expressions used in Spring Data KeyValue queries are query text with syntax. When input data is concatenated directly into that string, users can alter the condition structure instead of merely supplying a search value. Keep expressions under application control, use derived queries to pass values as parameters, allowlist properties and operators, and validate data according to business rules.

When dynamic querying is required, represent the request with a DTO or bounded filter structure and translate it into controlled queries. Only use value-binding mechanisms if the adapter/query engine API in use explicitly supports them. Never accept raw SpEL from clients and do not rely on a custom escaper to turn untrusted input into safe expressions.

## References

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
- [Spring Framework — Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html)
