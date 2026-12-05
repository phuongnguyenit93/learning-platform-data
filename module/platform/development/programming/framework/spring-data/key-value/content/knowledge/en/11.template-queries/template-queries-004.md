# Creating Conditions with SpEL and SpelQueryEngine

Spring Data KeyValue can use Spring Expression Language (SpEL) to describe query conditions. When a `KeyValueAdapter` uses `SpelQueryEngine`, the SpEL expression is evaluated against data in the entity's keyspace to determine which objects satisfy the condition. This approach lets you write conditions directly when using `KeyValueTemplate`, rather than manually iterating over a collection and writing filtering loops in a service.

For example, the expression `lastname == 'targaryen'` selects objects whose `lastname` property equals the string `targaryen`. This article covers how to create a `KeyValueQuery`, execute it via the template, combine conditions, sort results, entity requirements, and performance as well as security limitations.

## 1. What Are the Roles of SpEL and SpelQueryEngine?

SpEL is Spring's expression language. It allows describing comparisons, logical operations, and object property access. In Spring Data KeyValue, `SpelQueryEngine` is a `QueryEngine` implementation responsible for executing queries based on SpEL expressions against a `KeyValueAdapter`.

Related components:

- **`KeyValueAdapter`:** provides data and keyspace-scoped storage operations to the query engine.
- **`KeyValueQuery`:** wraps the query condition and options such as sorting.
- **`SpelQueryEngine`:** interprets SpEL conditions and evaluates them against objects in the keyspace.
- **`KeyValueTemplate`:** provides the `find` API to submit a query and receive matching objects.

When no other query engine is configured, Spring Data KeyValue may use `SpelQueryEngine` for queries. An adapter may also provide its own query engine to leverage native backend capabilities. Therefore, verify the adapter's actual engine if your application depends on a specific query style.

## 2. Creating Your First Query with KeyValueQuery

Suppose the application has a `Person` entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private int age;

    public String getId() { return id; }
    public String getFirstname() { return firstname; }
    public String getLastname() { return lastname; }
    public int getAge() { return age; }

    public void setId(String id) { this.id = id; }
    public void setFirstname(String firstname) { this.firstname = firstname; }
    public void setLastname(String lastname) { this.lastname = lastname; }
    public void setAge(int age) { this.age = age; }
}
```

Create a `KeyValueQuery` containing a SpEL expression, then pass both the query and entity type into `find`:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

List<Person> people = template.find(query, Person.class);
```

In this example:

1. `KeyValueQuery<String>` holds the condition as a string.
2. `lastname == 'targaryen'` is the SpEL expression evaluated by the query engine.
3. `Person.class` specifies the data type and metadata/keyspace to query.
4. `find` returns the list of `Person` instances matching the condition.

The string passed to `KeyValueQuery` is a direct SpEL expression and does not need to be wrapped in `#{...}`. The `#{...}` syntax is common in other Spring value-expression or annotation contexts; do not automatically apply it to `KeyValueQuery` condition strings.

## 3. Property Comparison Conditions

A query expression usually starts with a comparison between an entity property and a value. For example:

| Expression | Meaning |
|---|---|
| `lastname == 'targaryen'` | Last name equals `targaryen`. |
| `age >= 18` | Age is 18 or older. |
| `age < 65` | Age is under 65. |
| `active == true` | Active status is `true`. |
| `nickname == null` | The nickname property is `null`. |

Property names in the expression must correspond to properties on the entity. For SpEL queries in Spring Data KeyValue, the entity needs getters and setters for the queried properties. Therefore, check the entity's JavaBean accessors instead of only declaring private fields and expecting the query engine to always be able to access them.

Example filtering people aged 18 or older:

```java
KeyValueQuery<String> adultsQuery =
        new KeyValueQuery<>("age >= 18");

List<Person> adults = template.find(adultsQuery, Person.class);
```

Start with a simple condition, verify the results, and only then combine multiple expressions. When using nested properties or special data types, check the SpEL syntax and entity property accessibility in the version you are using.

## 4. Combining Multiple Conditions

SpEL supports common logical operators such as `and`, `or`, and `not`. For example, finding people with last name `targaryen` and age at least 18:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "lastname == 'targaryen' and age >= 18"
);

List<Person> adults = template.find(query, Person.class);
```

You can use parentheses to clarify the order of combination:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "(lastname == 'targaryen' or lastname == 'stark') and age >= 18"
);
```

Read the expression as a boolean condition: each property is read from the entity, comparisons produce true/false results, and logical operators combine those results. Using parentheses helps readers clearly see which condition group is evaluated first.

## 5. Complete Example with KeyValueTemplate

The following code illustrates the flow of creating and executing a query. Assume `template` is a `KeyValueTemplate` bean configured with an adapter that supports SpEL queries:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonSearchService {

    private final KeyValueTemplate template;

    public PersonSearchService(KeyValueTemplate template) {
        this.template = template;
    }

    public List<Person> findAdultTargaryens() {
        KeyValueQuery<String> query = new KeyValueQuery<>(
                "lastname == 'targaryen' and age >= 18"
        );

        return template.find(query, Person.class);
    }
}
```

In a Spring application, inject the template via constructor as shown. If you have multiple templates for multiple backends or keyspaces, use a qualifier to specify the exact bean to use. Do not create a new adapter on every query call, as doing so could query a store different from the one holding your data.

## 6. Sorting Results Alongside SpEL Conditions

`KeyValueQuery` can also carry sorting information. For example, finding people with last name `baratheon` and sorting by age descending:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'baratheon'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));

List<Person> people = template.find(query, Person.class);
```

The query engine can perform sorting through a property-based comparator mechanism. For SpEL sorting, the entity also needs getters and setters for the properties used for sorting. Sorting capability and cost also depend on the adapter; some backends support native ordering, while other adapters must process results at the query engine layer.

Do not assume the return order of an unsorted query is stable. If the business logic requires a deterministic order, declare the sort explicitly.

## 7. Limitations of SpEL Queries and Performance

SpEL allows flexible condition expressions, but it does not mean every query is executed by the backend using an index or native query. Depending on the adapter, the query engine may need to scan entries in the keyspace and evaluate the expression on each object. As data grows, cost can increase with the number of entries that must be inspected.

Consider the following:

- Check which query engine the adapter is using.
- Measure execution time with a data size close to production.
- Avoid overly complex expressions if a simpler query meets the requirement.
- Use a backend with indexing or native queries when data volume and query patterns demand it.
- Sort only when needed and check the cost of sorting large result sets.

Spring Data KeyValue documentation recommends using SpEL expression compilation to improve performance where appropriate. You can enable compiler mode with the JVM system property:

```bash
-Dspring.expression.compiler.mode=IMMEDIATE
```

Measure before and after enabling it in the Spring Framework version you are using. Compilation does not turn a full keyspace scan into an indexed query; it can only reduce expression evaluation overhead.

## 8. Security: Do Not Accept Arbitrary SpEL Expressions from Users

SpEL is a powerful expression language capable of accessing properties and, in some evaluation contexts, invoking methods or referencing other components. If an application takes a raw string from an HTTP request and passes it straight into `KeyValueQuery`, users can control the logic being evaluated.

Do not do this:

```java
// Unsafe: expression comes directly from the request.
KeyValueQuery<String> query = new KeyValueQuery<>(request.getParameter("filter"));
```

Instead:

- Define fixed expressions in source code or trusted configuration.
- Validate and map user filter choices onto pre-approved queries.
- For dynamic search values, prefer parameterized repository query methods or a query API with a safe binding mechanism.
- Do not concatenate arbitrary user input into SpEL expressions.
- Restrict data and access rights at the service layer; do not treat expression filtering as an authorization mechanism.

For example, if users may only choose between `ACTIVE` or `INACTIVE` status, validate that enum and call a fixed query method instead of allowing them to submit arbitrary SpEL expressions.

## 9. SpEL Queries with Repositories

If the application uses repositories, you can declare query methods so Spring Data generates queries from method names. For example:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByLastnameAndAgeGreaterThanEqual(String lastname, int age);
}
```

Map repositories can use `SpelQueryCreator` to build conditions and sorts from method names. This is the repository-abstraction path; when you need to write conditions directly through the template, you can create a `KeyValueQuery` with a SpEL expression and call `find`.

| Approach | Strengths | Things to Watch |
|---|---|---|
| `KeyValueQuery` + `SpelQueryEngine` | Direct condition specification, flexible when working via template | The author must manage expressions and avoid untrusted input. |
| Repository derived query | Domain-oriented API, parameters passed separately from method name | Depends on the parsing and support of the query creator/adapter. |
| Adapter-specific query engine | Can leverage native queries or backend indexes | Depends on the specific backend and implementation. |

Choose the style that fits the application layer. Repositories are usually well-suited for recurring business queries; templates and query engines are useful when direct query control at the data layer is needed.

## 10. Common Errors

| Error | Cause | How to Fix |
|---|---|---|
| Wrapping the entire query string in `#{...}` | Confusing value expression syntax with `KeyValueQuery` expressions | Pass the SpEL expression directly, e.g., `lastname == 'targaryen'`. |
| SpEL cannot read property | Entity is missing getter/setter or property name is misspelled | Add accessors and check the spelling of the property name. |
| Query returns empty | Data, comparison type, or literal value does not match | Inspect sample entities and test a simpler condition first. |
| Query slows down on large datasets | Query engine/adapter has to inspect many entries or sort a large set | Measure performance, consider indexes or native queries. |
| Concatenating request strings into SpEL | Users can control the evaluated expression | Use trusted expressions and map inputs to allowed queries. |
| Unstable result ordering | No sort declared | Add `Sort` when ordering is a business requirement. |
| Query behaves differently across adapters | Different query engines and backend capabilities | Test against the actual adapter and check backend documentation. |

## 11. Practice Exercises and Checklist

**Exercise 1 — String comparison:** save several `Person` instances with different last names, create a `KeyValueQuery` filtering `lastname == 'targaryen'`, and verify the results.

**Exercise 2 — Numeric comparison:** create a query `age >= 18`, then combine it with a last name condition using `and`.

**Exercise 3 — Logical OR:** find people with last name `targaryen` or `stark`, and age 18 or older. Use parentheses to express the intended logical precedence.

**Exercise 4 — Sort:** add a descending `Sort` on age and verify the result order. Ensure the entity has the required accessors.

**Exercise 5 — Comparing query styles:** write a derived query in `PersonRepository` and a direct query with `KeyValueTemplate`; compare clarity and reusability.

**Exercise 6 — Expression safety:** design a filter API allowing users to pick from a limited set of fields and operators. Map the selection to controlled queries and do not accept raw SpEL from the request.

- [ ] I can explain the roles of `KeyValueQuery` and `SpelQueryEngine`.
- [ ] I can create a SpEL expression and execute it using `template.find`.
- [ ] I know an entity needs getters/setters for queried properties.
- [ ] I can combine conditions using `and`, `or`, and parentheses.
- [ ] I can declare a sort when deterministic ordering is needed.
- [ ] I understand performance depends on the query engine and adapter.
- [ ] I do not accept raw SpEL expressions from user input.
- [ ] I know when to use repository derived queries or backend native queries.

When using SpEL with Spring Data KeyValue, start with a simple expression, verify property mapping and results on the adapter in use, and only then increase complexity. `SpelQueryEngine` provides flexible condition expression, while query capability, performance, and safety still depend on the query engine, adapter, and how the application controls expressions.

## References

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — SpelQueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
