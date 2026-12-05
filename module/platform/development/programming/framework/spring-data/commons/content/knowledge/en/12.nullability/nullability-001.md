# Distinguishing No Results, Null Values, and Empty Collections

## 1. Three States Answer Different Questions

When querying data, “no value found” can carry several different meanings. Having no customer with the requested identifier is different from having a customer who does not yet have a phone number. A customer list with no elements is different from a phone number list containing a single `null` element.

If all of these are collapsed into a single default value, the program may display incorrect information, silently ignore errors, or make wrong business decisions. Nullability must start by clearly identifying whether a query is looking for an entity, a scalar value, or a result set.

In Spring Data Commons, repository return types help express the shared contract:

- `Optional<T>` expresses the presence or absence of a single value.
- A direct `T` type must be read alongside a contract that permits or forbids `null`.
- `List<T>`, `Collection<T>`, and supported multi-element result sources use an empty result to represent having no matching elements.

Container contracts do not replace the data semantics inside them. A present `Optional` can still hold an object whose properties are `null`. A non-`null` `List` likewise does not guarantee that every field of its elements has data.

The concrete execution examples in this article use Spring Data JPA and Jakarta Persistence. For other modules, you must verify that module's return type support, mapping, missing-value rules, and parameter handling.

## 2. Separating Four Layers When Reading a Result

You can apply four questions in order:

1. **Did the query execute successfully?** A connection failure or syntax error is not an empty result.
2. **Is there a matching record or result object?** This is the question about result presence.
3. **Does the selected property have a value?** A record may exist while a column or field has no value yet.
4. **How many states can the return type express?** A type that is not expressive enough to distinguish the necessary states will lose information.

| State | Example | Meaning |
| --- | --- | --- |
| No matching entity | Customer id 99 does not exist in the query scope | There is no customer object to return |
| Entity present, one property `null` | Customer id 2 exists, `phone` has no value yet | The object exists; one property value is missing |
| Empty collection | No customers in the searched city | Result container is present, with no elements |
| Collection containing `null` | Query selects only a nullable field of one record | One result row exists; the row's scalar value is `null` |
| Concrete value | Matching count is 0 | A count result exists; 0 is not `null` |
| Error | Unable to connect to the data store | No valid result to interpret |

“No entity” must also be tied to the query scope. Having no results within a tenant, filter, or permitted viewing scope does not prove the entity does not exist anywhere.

## 3. Illustrative Model and Data

Assume a customer management application with the following entity. Types in the implementation examples belong to the `com.example.customer` package, with each `public` type in its own file.

```java
package com.example.customer;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    private String email;
    private String city;
    private String phone;

    protected Customer() {
    }

    public Customer(Long id, String email, String city, String phone) {
        this.id = id;
        this.email = email;
        this.city = city;
        this.phone = phone;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getCity() {
        return city;
    }

    public String getPhone() {
        return phone;
    }
}
```

Data:

| id | email | city | phone |
| --- | --- | --- | --- |
| 1 | an@example.test | Da Nang | `0901000001` |
| 2 | binh@example.test | Da Nang | `null` |
| 3 | chi@example.test | Hue | Empty string `""` |

There is no customer with id 99. Assume the schema allows `phone` to be missing a value and the data store in this example keeps an empty string distinct from `null`. Verify this assumption against your actual column type and database management system.

The table uses `null` to denote a missing value, not the four-character text string `"null"`. The string `"null"`, an empty string, and the `null` value are distinct concepts in the Java model.

The illustrative model does not yet include all validations or business constraints. For example, a product might reject an empty phone number; that is a rule that must be designed explicitly, not something automatically inferred from the `String` type.

## 4. Missing Entity: Optional and Single Results

### 4.1. Optional Expresses Result Presence

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {
    Optional<Customer> findById(Long id);

    List<Customer> findByCityOrderByIdAsc(String city);
}
```

Meaningful calls:

```java
Optional<Customer> found = repository.findById(1L);
Optional<Customer> missing = repository.findById(99L);
```

- `found` contains the customer entity with id 1.
- `missing` is `Optional.empty()`.
- Under this contract, the `Optional` container itself must not return `null`.

For id 2, the result is still a present `Optional` because the entity exists. The fact that `customer.getPhone()` is `null` does not make the entire customer disappear.

### 4.2. Do Not Use Optional to Swallow All Errors

`Optional.empty()` expresses the absence of a value, not a way to report a connection error. If the query fails, preserve the appropriate exception handling path.

A single-result query also does not randomly pick one record when multiple records match. For a single-result contract requiring at most one result, multiple results are a cardinality issue; Spring Data repositories may throw `IncorrectResultSizeDataAccessException` according to the underlying execution mechanism.

To fetch the first element, you must define a clear limit and ordering contract supported by the module. To guarantee business uniqueness, appropriate data rules must be in place.

### 4.3. Returning T Directly Must Be Read Alongside Nullability

A method of the following form does not on its own fully specify how missing data is handled:

```java
Customer findByEmail(String email);
```

If the contract permits a nullable result, the absence of a single result can be expressed by `null`. If the contract requires non-null and corresponding checks are enabled, the no-result case must be handled according to that contract; in Spring Data's repository nullability checking mechanism, it may be reported via `EmptyResultDataAccessException`.

You should not rely solely on `find` or `get` in the method name to decide whether the result can be `null`. Check the return type, annotations, nullability configuration, and documentation for the version in use.

This article does not fix a single nullability annotation package across all Spring generations. A project must use the annotation set and checking mechanism compatible with its platform. What must be preserved is consistency between the contract and actual behavior.

## 5. Empty Collection: No Matching Elements

With the method:

```java
List<Customer> findByCityOrderByIdAsc(String city);
```

The illustrative results are:

| Argument | Result |
| --- | --- |
| `"Da Nang"` | List containing customer id 1 and 2 |
| `"Hue"` | List containing customer id 3 |
| `"Unknown City"` | Empty list |

Having no customers in the searched city does not mean the repository should return `null` instead of a list. Under the Spring Data contract for supported collection return types, the caller receives a corresponding empty result.

```java
List<Customer> customers = repository.findByCityOrderByIdAsc("Unknown City");

if (customers.isEmpty()) {
    showNoCustomers();
}
```

A custom-written fragment must also respect the chosen contract. Returning `null` on the no-data branch does not become right simply because the method is implemented by the application.

### 5.1. No Need to Wrap in Optional Just to Express an Empty List

If the question is simply “which customers match?”, an empty list already expresses the case where nobody matches. Adding an extra `Optional<List<Customer>>` layer just to signal not found usually adds no useful meaning and also requires checking module return-type support.

If there truly is a separate state such as “search has not been run yet”, express it with a clearly named contract at the application layer. Do not force callers to guess the difference between `Optional.empty()` and an empty list if the domain has not defined those two states.

### 5.2. Empty Does Not Mean Error-Free at Every Other Step

A successfully executed query can find zero elements. Conversely, if mapping fails or the data store is unreachable, do not turn the error into an empty list and display “no customers”.

Preserving this distinction ensures the system responds accurately and keeps error tracking from being hidden.

## 6. A Non-Null Collection Can Still Contain Null Values

If a query returns entities, each element represents a matching entity. However, if a query selects only a nullable field, the multi-element result can contain `null` values for that field.

JPA example:

```java
@Query("select c.phone from Customer c "
     + "where c.city = :city order by c.id")
List<String> findPhoneValuesByCity(@Param("city") String city);
```

This snippet lives in an appropriate repository interface, importing `java.util.List`, `org.springframework.data.jpa.repository.Query`, and `org.springframework.data.repository.query.Param`.

Based on the illustrative data:

| City | List of phone values |
| --- | --- |
| `Da Nang` | `["0901000001", null]` |
| `Hue` | `[""]` |
| `Unknown City` | `[]` |

The three results have different meanings:

- `[]`: no rows matched the query.
- `[null]`: one row matched, but the selected value of that row is `null`.
- `[""]`: one row matched and its value is an empty string under the example's data-store assumption.

Do not use `list.isEmpty()` to conclude that every element has data. Nor should you invoke methods on each string without checking the contract for nullable elements.

If the caller needs to know which customer a missing value belongs to, returning a standalone list of phone numbers is an under-specified contract. Return a DTO or projection containing the identifier together with the corresponding value.

Container nullability and element nullability are two independent layers. An annotation stating that the container is non-`null` does not automatically mean every element or every nested field is non-null.

## 7. Optional of a Scalar Can Lose the Distinction

### 7.1. Query Selecting Only One Nullable Property

Add the following JPA method to the repository:

```java
@Query("select c.phone from Customer c where c.id = :id")
Optional<String> findPhoneValueById(@Param("id") Long id);
```

With this query, two different paths lead to the exact same `Optional.empty()` result:

- Id 99 has no matching row.
- Id 2 has a matching row, but the selected scalar value is `null`.

`Optional<String>` only expresses the presence or absence of a string. It has no separate state meaning “row exists, but the string is null”. `Optional` itself has no valid state holding a `null` value inside.

If the caller only needs to know whether a phone number is available, collapsing the two paths may be an acceptable contract. If the caller must distinguish a nonexistent customer from a customer without a phone number yet, this signature lacks sufficient information.

### 7.2. Using a DTO to Preserve Row Presence

You can return an object containing both the identifier and the nullable property. An example using a record, requiring Java 17 or later:

```java
package com.example.customer;

public record CustomerContact(Long id, String phone) {
}
```

In this contract, `phone` is allowed to be `null`. If the project applies non-null defaults, the nullable exception must be expressed with the project's compatible annotation set.

JPA query:

```java
@Query("select new com.example.customer.CustomerContact(c.id, c.phone) "
     + "from Customer c where c.id = :id")
Optional<CustomerContact> findContactById(@Param("id") Long id);
```

The result now preserves the distinction:

| Argument | Result |
| --- | --- |
| `1L` | Optional containing DTO with id 1, phone `"0901000001"` |
| `2L` | Optional containing DTO with id 2, phone `null` |
| `3L` | Optional containing DTO with id 3, phone `""` under the example's assumption |
| `99L` | `Optional.empty()` |

The constructor projection creates a result object for the matching row even when the row's `phone` field is `null`. The id keeps the customer's presence clear.

This is an example of designing a projection around the domain question. There is no need to load the entire entity if the caller only needs two properties, yet you should not select so little data that essential information is lost.

### 7.3. A DTO Does Not Explain Why a Value Is Missing

`phone == null` indicates that no value exists in this data contract. On its own, it does not tell you whether the customer did not provide it, the system has not entered it, the data was deleted, or the information is not permitted to be shown.

If the business domain needs to distinguish those reasons, model that state explicitly. Do not use a single `null` to implicitly encode multiple situations that callers have to guess.

## 8. Optional.map Can Also Collapse Two States

Even when the repository returns an entity, the application layer can still accidentally discard information:

```java
Optional<String> phone = repository.findById(customerId)
        .map(Customer::getPhone);
```

`Optional.map` returns empty if the value produced by the mapping function is `null`. Therefore:

- No customer: result is empty.
- Customer exists, but `getPhone()` is `null`: result is also empty.
- Customer exists with an empty string phone: result contains an empty string, not empty.

If you need to preserve row presence, map to an object that is always constructed when the customer exists:

```java
Optional<CustomerContact> contact = repository.findById(customerId)
        .map(customer -> new CustomerContact(
                customer.getId(), customer.getPhone()));
```

This is a difference in what information is preserved, not merely a shorter or longer syntax.

### 8.1. Default Values Can Lose Even More Meaning

```java
String displayedPhone = repository.findById(customerId)
        .map(Customer::getPhone)
        .orElse("");
```

This snippet collapses at least three cases into the same empty string: no customer, customer with `null` phone, and customer whose phone was originally `""`.

Collapsing them may be appropriate at a specific presentation step once the customer's existence has already been handled. Do not collapse early and let downstream business decisions rely on a value that has lost information.

Similarly, `orElse(null)` puts the caller back into a nullable contract; it does not retain the benefit of explicitness if downstream layers continue forgetting to handle `null`.

### 8.2. Choosing Business Errors at the Appropriate Boundary

If an operation requires the customer to exist, the service can turn empty into a business error:

```java
Customer customer = repository.findById(customerId)
        .orElseThrow(() -> new CustomerNotFoundException(customerId));
```

`CustomerNotFoundException` is an application-defined exception type. Only after confirming the customer exists does the service separately handle the policy for `customer.getPhone()`.

Do not use a “customer not found” exception to report a case that is only missing a phone number. The two states may require different messages, error codes, or next steps.

## 9. Zero, False, and Null Aggregates

### 9.1. Count and Exists Return Meaningful Values

In modules that support the corresponding query methods:

```java
long countByCity(String city);
boolean existsByCity(String city);
```

For a city with no customers, the results are 0 and `false`. These are valid results of counting and existence checks, not empty containers or nullability errors.

Do not turn every 0 into “no result”. A total amount of 0 or a count of 0 can be an exact business result.

### 9.2. Aggregate Queries Have Their Own Semantics

In relational queries, separate the number of input rows from the number of aggregate result rows:

- `COUNT` reports the count for the counted expression; when there are no matching elements, the count is 0.
- `SUM`, `AVG`, `MIN`, `MAX` can return `null` when there are no matching input values for the aggregation.
- An aggregate without `GROUP BY` can return a single row containing a `null` value, even when zero input rows match the filter.
- A grouped aggregate may produce zero groups, resulting in no grouped result rows.

This is the difference between **no result row** and **a result row containing a null aggregate value**. When mapped to a scalar `Optional`, both paths can again be expressed by the same empty state.

For example, `COUNT(c)` counts customers, whereas `COUNT(c.phone)` counts only non-null phone values according to the corresponding aggregate semantics. With the two customers in `Da Nang` in the illustrative data, those counts are 2 and 1, respectively.

If a report needs to distinguish “no transactions” from “transactions exist, but amounts are missing”, it may need to return the row count, the count of non-null values, and the sum. A scalar `Optional<BigDecimal>` cannot distinguish all of those cases on its own.

Using defaults such as `coalesce` or turning `null` into 0 must be a deliberate decision. You must know which states the chosen contract allows to be collapsed.

## 10. Input Null Is a Different Question from Output Null

A method returning `Optional` does not mean every parameter is allowed to be `null`.

### 10.1. A Null Identifier Is Not a Nonexistent Identifier

Under Spring Data's CRUD contract, `findById` requires a non-null id. For the corresponding `CrudRepository` method, passing `null` is invalid input and may result in `IllegalArgumentException`, rather than `Optional.empty()`.

Keep them separate:

```java
repository.findById(99L);  // valid id, entity may not exist
repository.findById(null); // violates the input precondition of the CRUD contract
```

Input validation must not be folded into the “not found” branch. This helps callers fix invalid requests instead of misinterpreting them as missing data.

### 10.2. A Null Parameter Does Not Automatically Mean Skip the Filter

With Spring Data JPA, an equality condition in a derived query can be translated into an `IS NULL` check when the parameter is null and the contract permits receiving null:

```java
List<Customer> findByPhone(String phone);
```

Therefore, do not call `findByPhone(null)` assuming it means “fetch all customers without filtering by phone”. It can be a request to find customers whose phone is null.

When the intent is to find missing values, an explicit name is easier to read:

```java
List<Customer> findByPhoneIsNull();
```

Operator support and parameter handling must be checked against the actual module. If the parameter contract forbids null, invalid input may be caught before the query runs.

### 10.3. Declared Queries Need the Right Expression

In JPQL or SQL, do not assume `c.phone = :phone` when bound to null is automatically equivalent to `c.phone is null`. Comparisons with null have their own semantics.

If the design intends a null parameter to skip the filter, a JPA query can express that intent with a condition like:

```sql
where (:phone is null or c.phone = :phone)
```

If the design intends null to search for missing values, use a condition matching that meaning. If null is forbidden, reject the input.

| Intended meaning when parameter has no value | Required contract |
| --- | --- |
| Invalid input | Appropriate validation or non-null declaration |
| Skip the phone filter | Explicit optional predicate design |
| Find only missing phone values | `IS NULL` condition or equivalent operator |
| Undecided whether to filter or not | Criteria model needs to express an extra state |

No single null rule automatically fits all four of these requirements.

## 11. Java Nullability Does Not Replace Data Constraints

Multiple contract layers may need to coordinate:

| Layer | Question addressed |
| --- | --- |
| Repository return type | Are there one or many results, and how is absence expressed? |
| Nullability annotations | Which parameters, results, or elements are allowed to be null per tooling and runtime support? |
| Mapping and schema | Which fields can store null, and which constraints are actually enforced? |
| Validation | Does incoming data satisfy format and business rules? |
| Service | When an entity is absent or a property is missing, what must the workflow do? |

A `NOT NULL` column does not guarantee a lookup by id will always find an entity. Conversely, a present `Optional<Customer>` result does not guarantee every column on the entity is `NOT NULL`.

Java-layer annotations also do not automatically fix legacy data or create properly deployed DB constraints. Schema generation settings, migrations, and actual schema state must be managed separately.

Likewise, declaring a non-null collection result does not mean the runtime will recursively check every element and child field. The level of static analysis and runtime checking depends on the annotation set, tooling, and platform in use.

When changing a contract from nullable to non-null, identify which data sources and return paths must change. Simply adding an annotation can turn a case that previously returned null into an exception without handling its business meaning.

## 12. Translating Semantics to Services and APIs

### 12.1. Finding a Single Object

For an operation reading one customer by id, the application layer can choose to report not found if the `Optional` is empty. If the customer exists with a null phone, there is still a valid customer object to return, along with a property that has no value under the contract.

Example API payload for an existing customer:

```json
{
  "id": 2,
  "phone": null
}
```

Do not turn a null phone property alone into the conclusion that the entire customer does not exist.

### 12.2. Finding a Set of Objects

For a listing operation, having no matching elements can be expressed with an empty array:

```json
[]
```

That is a successful query result within the defined scope. It differs from an error response caused by an unavailable data store.

### 12.3. Preserve Distinctions Until There Is a Reason to Collapse

A UI may want to display “No phone number provided” in place of a null property. That should happen where display context is understood, after the customer's existence has already been established.

Serialization configuration may also omit null fields. If consumers need to distinguish an omitted field from a field whose value is null, the API contract must state this clearly and the configuration must match.

On update inputs, “omitting the phone field” can also differ from “sending phone as null”. That is a question of the update contract and cannot be solved solely by repository return types.

## 13. Patterns That Easily Corrupt Semantics

### Catching All Errors and Returning Empty

Do not turn query errors or lost connections into `Optional.empty()` or `List.of()` just to avoid exceptions. Users and monitoring systems will be unable to tell missing data apart from a failed query.

### Converting Null to Empty String at Every Layer

This approach may make display easier in one scenario, but it erases the difference between a missing value and a string that was explicitly provided. Normalization policies must remain consistent with validation, storage, and querying.

### Filtering Out Null Elements Without Revisiting Counts

If a scalar query returns two rows, one of which is null, filtering out null leaves only one element. The new result counts populated values and no longer fully represents the number of matching records.

If a report needs the percentage of customers missing a phone number, this early filtering can skew the denominator or drop the identifiers that need follow-up.

### Using Optional as a Box for Null

`Optional.of(null)` does not create an Optional “holding a null value”; it throws an error. `Optional.ofNullable(null)` returns empty and therefore also fails to preserve the state “row exists, value is null”.

To preserve row presence, use a result object such as the DTO illustrated above, or an explicitly named state model.

### Treating Null as a Single Business Reason

A missing value does not explain why it is missing. When a workflow needs to know the cause, add explicit data states rather than letting multiple business branches infer different meanings from the same null.

## 14. Designing and Verifying the Contract

Before writing a repository method, walk through these questions:

1. Is the result an entity, scalar, projection, or collection?
2. Is the valid element count zero, one, or many?
3. Is it necessary to distinguish no row from a row containing a null value?
4. At which layers are the container, elements, and properties allowed to be null?
5. Is a null parameter forbidden, used to represent a missing value, or meant to skip the filter?
6. Do default values like 0 or empty strings lose a necessary state?
7. Is having no data normal, or is it a business error for the operation?
8. How are infrastructure errors kept separate?

In a real project, verification cases should reflect those answers:

| Case | What to observe |
| --- | --- |
| Id 99 does not exist | Entity query returns empty per the contract |
| Id 2 exists, phone null | Entity or DTO remains present |
| Scalar phone of id 2 | Scalar Optional may be empty; do not infer missing entity |
| City with no customers | Empty list, not a null container |
| Multi-row scalar with null field | Preserves row count and element semantics |
| Phone is empty string | Not automatically equated with null unless the contract chooses so |
| Single query with multiple results | Does not silently pick one row outside the contract |
| Null id parameter | Handled as invalid input per the CRUD contract |
| Null filter parameter | Behavior matches the chosen policy |
| Count with no data | Meaningful 0 value, not reported as missing result |
| Aggregate missing values | Not confused with 0 when distinction must be kept |
| Data store failure | Not converted into an empty result |

A mock returning a predefined `Optional` or list can verify service logic. It does not prove that JPA mapping, aggregate queries, null parameters, or runtime nullability behave properly. Those characteristics require an integration-level verification suited to the module and data store.

## 15. Self-Assessment Scenarios

### A. No Phone Number or No Customer?

A repository uses `Optional<String>` to fetch phone by id. Both a nonexistent id and an id with a null phone return empty. The service returns the same “customer does not exist” error.

Identify what information was lost and redesign the result so the service can distinguish the two cases. Explain the role of the identifier in a DTO or projection.

### B. Empty List vs. List Containing Null

A scalar query returns `[null]`, but the author treats it as equivalent to `[]` because “there is no phone number”. A report needs to count matching customers and the missing-phone rate.

Explain the difference in row count and why replacing `[null]` with `[]` can corrupt the report. Propose a better data contract when you need to know which customers are missing values.

### C. Optional.map Losing State

A service computes `findById(id).map(Customer::getPhone).orElse("")` and then relies on the empty string to decide whether to create a new customer.

List the states that were collapsed and explain why the creation decision should not rely on that result.

### D. What Does Null Mean in a Filter?

An endpoint receives `phone = null`. The first team member interprets it as skipping the filter, the second interprets it as finding only records missing a phone, and the third considers it invalid input.

Design a criteria contract clear enough for the chosen requirement. Distinguish derived equality, `IS NULL` conditions, and optional predicates in declared queries.

### E. Total of 0 vs. No Values to Aggregate

A report converts every null aggregate result into 0. Afterwards, users can no longer distinguish having no transactions from having transactions totaling 0.

Identify the additional information that needs to be returned and the appropriate place to decide whether to display a default value.

### F. Adding Non-Null to Fix a Bug

A team adds a non-null contract to a method returning an entity without handling the no-row case. Null errors on the caller side are replaced by exceptions at the repository boundary.

Explain what changed and what remains unresolved. Propose how to choose among Optional, nullable results, and business errors appropriate to the operation.