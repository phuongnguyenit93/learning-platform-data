# Named Binding, Positional Binding, and the `@Param` Annotation

## Lesson Objectives

A query method can accept multiple Java parameters, while the query uses names or position numbers to mark where values should be filled in. Parameter binding is the step that links these two sides. If the link is wrong, the application can throw an error or return wrong data even when the query itself is valid.

After this lesson, you will be able to:

- Distinguish derived query binding from placeholders in declared queries.
- Read and write queries using named or positional binding.
- Use `org.springframework.data.repository.query.Param` correctly and explain its limits.
- Recognize syntax differences across Spring Data modules.
- Handle `null`, collections, `LIKE`, pagination, and sorting intentionally.

## 1. Binding Connects Java Values to Query Parameters

Assume the `Customer` domain model has these properties:

```text
Customer
├── id: Long
├── tenantId: String
├── email: String
├── lastName: String
├── active: boolean
└── createdAt: Instant
```

The application wants to find customers belonging to a tenant with a specific email:

```text
Java call
    tenantId = "tenant-a"
    email    = "an@example.com"
            │
            ▼
Query with two value slots
    tenantId = :tenantId
    email    = :email
            │
            ▼
Query engine receives the query and bound values
```

Values must go into the right slots. If `tenantId` and `email` are both `String`, the compiler cannot catch accidentally swapping their meanings.

In Spring Data, separate three parts:

| Component | Example | Responsibility |
| --- | --- | --- |
| Java method signature | `search(String tenantId, String email)` | Declares the inputs the method accepts |
| Query expression | `c.tenantId = :tenantId` | Describes the condition and value slot |
| Binding metadata | `@Param("tenantId")` | Links a Java parameter to a name in the query, when supported by the store |

Spring Data Commons provides the abstractions and repository parameter metadata. Reading the query language, understanding placeholders, and sending values down to the backend are handled by the store module and the corresponding data access technology.

Therefore, there is no universal rule that every Spring Data repository uses the same placeholder symbol or starting index.

## 2. Derived Queries Do Not Have Hand-Written Placeholders

With a derived query, you describe conditions through the method name:

```java
interface CustomerRepository extends Repository<Customer, Long> {

    List<Customer> findByTenantIdAndEmail(
            String tenantId, String email);
}
```

This example requires importing `java.util.List` and `org.springframework.data.repository.Repository`, plus a `Customer` domain mapped for the store. It assumes the store supports the corresponding derived query.

Here, you do not write `:tenantId`, `?1`, or `?0`. The store parses the method name and pairs bindable values with condition segments according to the derived query contract.

In the example, the first bindable value serves the `TenantId` condition; the next value serves `Email`. Renaming Java variables does not reorder the conditions in the method name.

```java
// Misleading signature: variable names do not match roles in condition order.
List<Customer> findByTenantIdAndEmail(String email, String tenantId);
```

This is not a way to ask Spring Data to match email first and then match tenant by variable name. With this derived query form, keep parameter order aligned with the order of condition segments. Adding `@Param` does not turn it into a declared query with named parameters.

When you need explicit control over placeholder names, use a declared query mechanism supported by the store rather than relying on derived query variable naming.

## 3. Named Binding with `@Param`

### 3.1. Spring Data JPA-Specific Example

```java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface JpaCustomerRepository extends Repository<Customer, Long> {

    @Query("""
        select c from Customer c
        where c.tenantId = :tenantId
          and c.email = :email
        """)
    List<Customer> search(
            @Param("tenantId") String tenantId,
            @Param("email") String email);
}
```

This is a JPQL query, assuming an entity named `Customer` with properties `tenantId` and `email`. The example requires a fully configured JPA environment; it is not a generic query that can be copied verbatim to MongoDB.

Mapping table for the call:

```java
repository.search("tenant-a", "an@example.com");
```

| Java Parameter | Metadata | JPQL Placeholder | Value |
| --- | --- | --- | --- |
| `tenantId` | `@Param("tenantId")` | `:tenantId` | `"tenant-a"` |
| `email` | `@Param("email")` | `:email` | `"an@example.com"` |

The value inside `@Param` does not include the `:` prefix. The `:` belongs to JPQL placeholder syntax; the binding name is `tenantId` or `email`.

### 3.2. Annotation Name Must Match Placeholder Name

Broken example:

```java
@Query("select c from Customer c where c.email = :email")
List<Customer> search(@Param("mail") String email);
```

The query expects the name `email`, whereas the annotation supplies `mail`. Having the Java variable still named `email` does not make the mismatched annotation correct.

The fix is to make the names match:

```java
@Query("select c from Customer c where c.email = :email")
List<Customer> search(@Param("email") String email);
```

Treat placeholder names as part of the method contract and verify spelling consistently, including letter case.

### 3.3. One Value Can Appear in Multiple Positions in a Query

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and (c.email = :term or c.lastName = :term)
    """)
List<Customer> searchByEmailOrLastName(
        @Param("tenantId") String tenantId,
        @Param("term") String term);
```

Both occurrences of `:term` receive the same value. You do not need to declare two Java parameters for a single input just because the placeholder appears twice.

The tenant condition wraps the `Or` group, so both the email branch and the last-name branch are scoped to the same tenant. Correct binding cannot replace writing the right condition structure.

## 4. What Does the `@Param` Annotation Actually Do?

The package to use for repository parameters is:

```java
import org.springframework.data.repository.query.Param;
```

`@Param` gives a name to a method parameter so the query mechanism can link that name to a named parameter, when supported by the store module and query type.

It does not automatically do any of the following:

- Create a query when no suitable query method mechanism is present.
- Convert JPQL to SQL or MongoDB syntax to JPQL.
- Validate the tenant, check permissions, or validate email format.
- Pick a table name, column name, property name, or sort direction from an input value.
- Turn `null` into an optional filter or decide how to handle empty collections.

In particular, do not confuse similarly named annotations:

| Annotation | Role |
| --- | --- |
| `org.springframework.data.repository.query.Param` | Names a repository parameter for binding |
| `org.springframework.web.bind.annotation.RequestParam` | Extracts an HTTP request parameter in the web layer |
| `org.springframework.web.bind.annotation.PathVariable` | Extracts a value from the HTTP URL path |

An HTTP parameter named `email` does not automatically generate binding metadata for a repository parameter. Controllers, services, and repositories are separate contracts; values must be passed deliberately across layers.

## 5. Positional Binding

### 5.1. JPA Uses Positions Such as `?1`, `?2`

Spring Data JPA-specific example:

```java
@Query("""
    select c from Customer c
    where c.tenantId = ?1
      and c.email = ?2
    """)
List<Customer> search(String tenantId, String email);
```

In JPQL, positional parameters start at `1`:

```text
?1 ← first bindable value: tenantId
?2 ← second bindable value: email
```

`@Param` is not needed to name these positions. Nor is a naming annotation a tool for swapping the meanings of `?1` and `?2`.

If you change the signature to:

```java
List<Customer> search(String email, String tenantId);
```

then you must inspect and update the positions in the query as well as update call sites. If the query stays unchanged, the email value goes into the tenant condition and vice versa.

A query method can continue to compile after this mistaken change because both parameters have type `String`. This is a semantic risk, not a Java type error.

### 5.2. MongoDB Uses Placeholders Such as `?0`, `?1`

Spring Data MongoDB-specific example:

```java
import java.util.List;

import org.springframework.data.mongodb.repository.Query;
import org.springframework.data.repository.Repository;

interface MongoCustomerRepository extends Repository<Customer, Long> {

    @Query("{ 'tenantId': ?0, 'email': ?1 }")
    List<Customer> search(String tenantId, String email);
}
```

In this query syntax:

```text
?0 ← first bindable value: tenantId
?1 ← second bindable value: email
```

The `@Query` import here belongs to the MongoDB module. It differs from `org.springframework.data.jpa.repository.Query` even though the simple annotation name is identical.

Do not carry the `?0` rule over to JPQL. Nor change MongoDB placeholders to `:tenantId` merely by adding `@Param` and expecting JPA's named parameter syntax to work.

### 5.3. Scope Comparison Table

| Context | How Inputs Are Expressed in Examples | Key Point to Remember |
| --- | --- | --- |
| Derived query | Name like `findByTenantIdAndEmail` | Conditions are derived; no hand-written placeholders |
| JPA JPQL, named | `:tenantId`, `:email` | Can be linked via `@Param` |
| JPA JPQL, positional | `?1`, `?2` | Numbering starts at `1` |
| MongoDB `@Query` in example | `?0`, `?1` | Numbering starts at `0` |
| Native SQL or other stores | Depends on module, provider, and query type | Must confirm exact syntax and level of support |

Even within JPA, do not extrapolate all JPQL named-parameter capabilities to native SQL across every provider. Native queries also depend on the provider and database; support is not determined by Commons alone.

## 6. Comparing Named Binding and Positional Binding

| Criterion | Named | Positional |
| --- | --- | --- |
| Primary link | Placeholder name and parameter name metadata | Ordinal index of bindable parameter |
| Readability | Easier to see intent with many parameters | Concise for queries with few parameters |
| Reordering Java declarations | Query can stay unchanged if name links remain right | Must re-check all positions |
| Renaming placeholders | Must update matching binding metadata | No placeholder name to rename |
| Common pitfalls | Name mismatch, wrong annotation, missing name metadata | Swapped order, wrong starting index |
| Applicability | Requires store and query type support | Syntax and base index also depend on the store |

For queries with many parameters of the same type, named binding usually makes intent clearer. Even so, it only guards the link between repository parameters and the query. If a call site swaps two `String` values, `@Param` cannot detect that an email was passed into the tenant variable.

Pick one consistent style within a single query. Do not mix `:email` with `?1` to work around confusion; many query engines forbid mixing, and doing so makes the contract harder to verify.

## 7. When Can `@Param` Be Omitted?

Some modules, such as Spring Data JPA, can bind named parameters using Java parameter names when name metadata is retained and the mechanism is supported.

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.email = :email
    """)
List<Customer> search(String tenantId, String email);
```

For this style to be sound, ensure compilation preserves parameter names—such as enabling Java's `-parameters` flag—and that the active module supports name discovery for that query type.

Do not rely on your IDE displaying variable names to conclude that the deployed bytecode contains the required metadata. Build settings on a personal machine and in deployment environments can differ.

There are two clear options:

1. Use `@Param` to state the binding name directly on the repository signature.
2. Omit the annotation when the team has standardized, maintained, and verified parameter-name retention in the build.

When using `@Param`, the Java variable name can change while the binding name stays the same:

```java
@Query("select c from Customer c where c.email = :email")
List<Customer> search(@Param("email") String normalizedEmail);
```

The placeholder stays `:email`; the value comes from `normalizedEmail`. This can be a reasonable choice when you want the variable name to reflect data already processed by the caller. The annotation does not normalize that value itself.

## 8. Special Parameters Are Not Condition Values

`Pageable` and `Sort` are Commons abstractions used to describe pagination and ordering. They are not business values to bind into a condition like `email = ...`.

JPA example with a named parameter:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.active = true
    """)
Page<Customer> findActiveCustomers(
        @Param("tenantId") String tenantId,
        Pageable pageable);
```

This example requires importing `Page` and `Pageable` from `org.springframework.data.domain`. Only `tenantId` appears as a named parameter. `Pageable` is handled by the repository mechanism according to its special role.

Do not add `@Param("pageable")` hoping to pass the whole object into SQL or JPQL. Instead, write the conditions in the query and let the repository apply store-supported pagination.

When using positional binding, count only the **bindable parameters**, rather than blindly counting all Java parameters including `Pageable` and `Sort`. Placing special parameters at the end of the signature helps readers tell the two groups apart.

### 8.1. Data Query and Count Query Must Stay Consistent

For a `Page`, the store may need an extra count query. In JPA, you can declare `countQuery` explicitly when appropriate:

```java
@Query(
    value = """
        select c from Customer c
        where c.tenantId = :tenantId
          and c.active = true
        """,
    countQuery = """
        select count(c) from Customer c
        where c.tenantId = :tenantId
          and c.active = true
        """
)
Page<Customer> findActiveCustomers(
        @Param("tenantId") String tenantId,
        Pageable pageable);
```

Filters in the page data query and total count query must express the same scope. If the data query filters by tenant while the count query forgets the tenant, the total count can be wrong and even leak information about another data scope.

You do not need to write `countQuery` manually for every simple query; the example clarifies responsibility when you explicitly supply both queries. Cost and whether counting runs also depend on the store and pagination scenario.

## 9. Values That Require Explicit Conventions

### 9.1. `null` Does Not Automatically Mean "Skip Filter"

With a JPA declared query:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.email = :email
    """)
List<Customer> search(
        @Param("tenantId") String tenantId,
        @Param("email") String email);
```

Passing `null` for email does not automatically turn the condition into "any email". In relational query semantics, equality comparison with `null` is not equivalent to `IS NULL`.

If the requirement is "if email is absent, skip the email filter", state it explicitly:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and (:email is null or c.email = :email)
    """)
List<Customer> searchWithOptionalEmail(
        @Param("tenantId") String tenantId,
        @Param("email") String email);
```

This is a concrete semantic choice, not an automatic rule of `@Param`. It still keeps the mandatory tenant condition. Evaluate the suitability and execution plan of this expression against your database.

If the requirement is "find customers with a missing email", the condition should target `c.email is null`, which is a different requirement. Derived queries and other stores may have their own `null`-handling rules; do not mechanically copy declared JPQL behavior onto every query method.

### 9.2. Collections Should Be Bound as Collections

JPA example:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.email in :emails
    """)
List<Customer> findByEmailSet(
        @Param("tenantId") String tenantId,
        @Param("emails") Collection<String> emails);
```

This example requires importing `java.util.Collection`. Pass a collection of values rather than joining emails into a comma-separated string for a single placeholder.

For empty collections, decide the business contract upfront. For instance, "an empty email set means no results" can be handled at the call site by returning an empty list. Do not let an empty collection accidentally mean "drop the filter and return all customers".

How collections expand and whether empty sets are supported depend on the module, provider, and database. Binding does not eliminate backend limits such as maximum parameter counts.

### 9.3. `LIKE` Still Has Wildcard Semantics

Binding a value into a `LIKE` expression does not automatically make `%` or `_` literal characters. There are two different requirements:

- Allowing the caller to supply a search pattern.
- Searching literally for a string that may contain wildcard characters.

JPA example searching by pattern:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.lastName like :pattern escape '!'
    """)
List<Customer> searchLastName(
        @Param("tenantId") String tenantId,
        @Param("pattern") String pattern);
```

If you want to search for a text snippet literally, prepare the pattern using the escape convention just declared:

```java
static String escapeLikeLiteral(String input) {
    return input.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

// keyword must have null handling per the caller's contract.
String pattern = "%" + escapeLikeLiteral(keyword) + "%";
List<Customer> customers = repository.searchLastName(tenantId, pattern);
```

This handles pattern semantics separately from safe parameter binding. Case-sensitivity and collation rules are still governed by the underlying query engine.

## 10. Value Binding Is Not Query Structure Injection

A normal placeholder represents a value, such as an email, timestamp, or tenant code. It does not represent an arbitrary syntax fragment.

The following example is not a way to select a property to sort by:

```java
// Do not use this approach to sort by an input property.
@Query("select c from Customer c order by :property")
List<Customer> sortByProperty(@Param("property") String property);
```

Even if a provider accepts that expression, `:property` remains a bound value, not a property name substituted into the query tree. Passing `"email"` does not turn it into `order by c.email`.

When supported by the store and query type, use `Sort` or `Pageable` for dynamic ordering. At the boundary receiving external inputs, map a finite set of choices onto known properties:

```text
UI choice        Domain property
newest       →   createdAt
last-name    →   lastName
```

If you need to change joins, column sets, operators, or condition structures, use a query-building API or custom fragment suited to the store. Never concatenate untrusted input fragments directly into the query.

### 10.1. Binding and Data Safety

With a fixed-structure query, value binding makes the backend treat input as data rather than interpreting it as query syntax. For example, a string containing quotes does not need to be concatenated directly into JPQL.

However, binding does not verify that the caller is authorized to access the passed-in tenant. The service layer must still obtain the tenant from a trusted context or perform appropriate authorization checks. If the caller can freely pick another tenant, a cleanly bound query can still return unauthorized data.

Similarly, binding does not ensure every `Or` branch includes the tenant condition. Both the query structure and the source of values must be right.

## 11. Refactoring Signatures Without Breaking Links

Suppose a named-parameter query uses two parameters:

```java
@Query("""
    select c from Customer c
    where c.tenantId = :tenantId
      and c.email = :email
    """)
List<Customer> search(
        @Param("tenantId") String tenantId,
        @Param("email") String email);
```

If you genuinely need to reorder the declarations:

```java
List<Customer> search(
        @Param("email") String email,
        @Param("tenantId") String tenantId);
```

the query links remain valid thanks to the names. Yet call sites must be updated to match:

```java
// Per the new signature: email first, tenant second.
repository.search("an@example.com", "tenant-a");
```

Because both parameters are `String`, an un-updated call site still compiles. Named binding does not protect you from passing arguments in the wrong order at the Java layer.

A sound refactoring process is:

1. Identify whether the method is a derived query or a declared query.
2. For a declared query, identify whether binding is named or positional.
3. Update annotations or position indices to reflect the new choice.
4. Update call sites to match the new Java signature.
5. Verify with data capable of distinguishing swapped email and tenant values.

For repository APIs with too many parameters of the same type, consider reorganizing the query request into a custom implementation or a dynamic query API supported by the store. Merely wrapping values inside an object does not make every `@Query` automatically know how to bind each property of that object.

## 12. Diagnosing Errors by Symptom

| Symptom | Possibilities to Check | How to Resolve |
| --- | --- | --- |
| Named parameter not found | `@Param` name mismatches the query | Match each placeholder against parameter metadata |
| Named binding only fails in deployment | Build strips parameter name metadata when `@Param` is omitted | Check compiler flags or use explicit annotations |
| Parameter index error | Confusing `?0` and `?1`, missing argument, or wrong order | Confirm module, query language, and bindable parameters |
| Query runs but returns no results | Two parameters of the same type swapped or wrong value | Inspect Java call site and binding mapping |
| Query leaks data outside the tenant | Wrong condition structure or untrusted tenant source | Inspect `Or` branches and tenant resolution context |
| Passing `null` does not skip filter | Query does not define optional semantics | Write condition explicitly or adjust query construction |
| Empty collection throws error | Backend or provider does not support generated form | Define and handle empty sets before calling |
| `LIKE` returns broader results than expected | Input contains active wildcards | Separate pattern search from literal search and escape properly |
| `Pageable` treated as a data parameter | Wrong signature or wrong binding expectation | Preserve special-parameter role and use paging APIs |
| Total pages mismatch data | `countQuery` has different filters or bindings | Compare conditions and parameters across both queries |

Many errors are caught when the repository or query is prepared, though you should not promise every binding error surfaces at startup. Lazy initialization, query type, provider, and actual data can defer errors until execution time.

When reading logs to diagnose issues, inspect both the query structure and the role of values, avoiding simply concluding "the query ran". Values such as emails or tenant IDs may be sensitive data; use test data to observe mappings whenever possible.

## 13. Self-Check Exercises

### Exercise 1: Variable Name or Annotation Name?

```java
@Query("select c from Customer c where c.email = :email")
List<Customer> search(@Param("mail") String email);
```

Is this binding correct?

**Answer Hint:** No. Metadata names the parameter `mail`, whereas the query expects `email`. Change `@Param("mail")` to `@Param("email")`, or align the placeholder name. The Java variable name does not override a mismatched annotation name.

### Exercise 2: Two Numbering Conventions

A JPA query uses `?1`, `?2`; a MongoDB query uses `?0`, `?1`. Should both be normalized to the same starting index just because both belong to Spring Data?

**Answer Hint:** No. Indexing belongs to each module's syntax and binding mechanism. Commons does not merge them into one shared language.

### Exercise 3: Reordering Parameters

A JPQL query uses `:tenantId` and `:email`, each annotated with the matching `@Param`. If you swap their order in the Java declaration while keeping each annotation paired with its parameter, does the query need to change? Do call sites need to change?

**Answer Hint:** The query does not need to change solely because of the new order; linking still works by name. Call sites must follow the new Java signature order. Two parameters of the same type can still be passed in the wrong order while compiling cleanly.

### Exercise 4: Special Parameter

```java
Page<Customer> search(
        @Param("tenantId") String tenantId,
        Pageable pageable);
```

Must the query contain `:pageable`?

**Answer Hint:** No. `Pageable` is handled by the repository for pagination; it is not a regular condition value. This example assumes the store and query type support this contract.

### Exercise 5: Verifying Mappings with Data

You need to verify a query searching for an email within a tenant. Choose data such that the same email exists in two tenants, a different email exists in the same tenant, and one call has no matches.

**Answer Hint:** The result must depend simultaneously on tenant and email. That dataset detects missing tenant conditions, swapped arguments, or misbound names far better than a single test case with just one customer.

## Key Takeaways

- Before reading placeholders, confirm the store, `@Query` import, and query type.
- Derived queries pair values by condition structure; declared query named binding is a separate mechanism.
- `@Param` supplies the binding name; it does not create queries or alter query structure.
- In JPQL, positional examples use `?1`; in MongoDB `@Query`, examples use `?0` for the first value.
- `Pageable` and `Sort` are special parameters; `null`, empty collections, and wildcards need explicit contracts.
- Correct binding must be paired with correct condition logic, trusted tenant sources, and Java calls passing arguments with the right meaning.
