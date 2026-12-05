# Testing QBE, Querydsl, and Multi-Condition Filters

A dynamic filter can return records that look reasonable at a glance yet still violate business rules: one condition was skipped, an `OR` group widened the tenant scope, or `false` was mistaken for “do not filter.” Checking only that the query executes without error or returns a non-empty result usually fails to catch these bugs.

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, this lesson shows how to test Query by Example, Querydsl, and multi-condition filters using counter-example data and explicit expected results. Spring Data's query, pagination, sorting, and metadata abstractions must be verified on the exact store that supports them; do not assume every module offers identical QBE or Querydsl capabilities.

## 1. Write the Filter Contract Before Writing Assertions

A search contract should answer:

- Which conditions are always mandatory?
- Which conditions are ignored when no input is provided?
- Are conditions combined with `AND` or `OR`, and are there parenthesized groups?
- What do `null`, empty strings, whitespace-only strings, and `false` mean?
- Are range bounds inclusive?
- What order and pagination apply to the results?

The example in this lesson chooses these rules:

```text
Mandatory scope:
    tenantId = current tenant

Optional filters:
    name: contains substring after trim, case-insensitive
    city: exact match after trim
    active: null means no filter; both true and false are filter values
    minAge, maxAge: inclusive bounds if provided

Optional mode:
    when activeOrVip = true, add group (active = true OR vip = true)

All provided conditions are combined with AND,
except activeOrVip introduces an inner OR group.
```

`tenantId` is passed separately from the application's established scope context. Never allow an empty optional filter to erase this condition.

This is the contract of the illustrative application, not input-normalization rules that Spring Data automatically applies to every query.

## 2. Choose Fixtures That Separate Right from Wrong

Use a small, purposeful data table. `code` is a unique label in the fixture to make results easier to read; persistence IDs remain managed by the entity mapping.

| code | tenantId | name | city | active | vip | age |
| --- | ---: | --- | --- | --- | --- | ---: |
| A | 42 | Lan Nguyen | Hanoi | true | false | 25 |
| B | 42 | LAN Tran | Danang | false | true | 17 |
| C | 42 | Mai | Hanoi | false | true | 25 |
| D | 42 | An | null | false | false | 40 |
| E | 7 | Lan Ngo | Hanoi | true | true | 35 |
| F | 42 | Lan Le | Hanoi | false | false | 21 |
| G | 42 | Lan Pham | Danang | true | false | 18 |
| H | 42 | Lan Do | Hanoi | null | true | 19 |
| I | 7 | Khach ngoai | Hue | false | true | 45 |
| J | 42 | Thanh Lan | Hanoi | true | false | 60 |

Records are chosen to catch distinct bugs:

- E closely resembles a valid match on name and city but belongs to another tenant.
- I satisfies the VIP condition in another tenant, catching misplaced `OR` grouping.
- F has `active = false`, distinguishing filtering on `false` from skipping the filter.
- H has `active = null`, distinguishing `null` from `false`.
- B is below the 18 bound, G equals the bound, and H is just above it.
- A and C share the same age, exercising the secondary sort key.
- J has `"Lan"` at the end, distinguishing `contains` from `startsWith`.

If all fixture rows were active, in the same tenant, and in the same city, a filter omitting half its conditions could still pass tests.

### 2.1. Example Execution Environment

The code examples choose **Spring Data JPA on a relational database** supporting the operations used. The `Customer` entity has the properties shown in the table, plus ID and version if mapping uses versioning. `active` and `vip` use `Boolean`, `age` uses `Integer`, and `tenantId` uses `Long` so probes can represent omitted values with `null`.

Illustrative repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

In this JPA example, the repository can execute QBE via interfaces inherited by `JpaRepository` while also adding the Querydsl executor. Do not infer that adding the same interfaces to an arbitrary store's repository will always work.

The test snippets below assume the real repository is injected, fixtures are loaded into an isolated test store, and changes are synchronized before querying. With JPA, flush and clear when appropriate to avoid observing only entities in the persistence context. Entity mapping, test configuration, and generated Q-types are not expanded into a full runnable project in this lesson.

## 3. QBE: Test Both Probe and Matcher Together with Outcomes

QBE consists of a probe carrying data and an `ExampleMatcher` expressing how to match. `null` values are typically ignored under default settings, while primitive properties holding default values can still enter criteria if not ignored.

QBE also cannot express arbitrary nested condition groups such as `x AND (y OR z)`. String-matching capabilities depend on the store. See [QBE concepts and limitations](https://docs.spring.io/spring-data/commons/reference/query-by-example.html).

### 3.1. Build an Example Only from Filterable Fields

Example QBE builder for the simple condition set: tenant, name, city, and active.

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> search(
            long tenantId,
            String name,
            String city,
            Boolean active) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        Customer probe = new Customer();
        probe.setTenantId(tenantId);
        probe.setName(normalize(name));
        probe.setCity(normalize(city));
        probe.setActive(active);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id", "code", "vip", "age", "version")
                .withMatcher("name", match ->
                        match.contains().ignoreCase())
                .withMatcher("city", match -> match.exact());

        return Example.of(probe, matcher);
    }

    private static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String normalized = value.strip();
        return normalized.isEmpty() ? null : normalized;
    }
}
```

This snippet assumes the entity's constructor and setters are usable for a probe and unset fields do not receive other business defaults. Ignored paths must match the concrete entity. If the entity lacks `version` or includes auditing metadata, adjust the list to match actual mapping.

Never reuse an entity just read from the database as a search probe and accidentally carry ID, version, creation timestamp, or default flags into the criteria.

### 3.2. Test That `false` Is Preserved

```java
Example<Customer> example = CustomerExamples.search(
        42L, "  lan  ", "Hanoi", false);

List<String> actual = codes(repository.findAll(example));

assertEquals(1, actual.size());
assertEquals(Set.of("F"), new HashSet<>(actual));
```

Per the fixture, F is the only record matching tenant 42, name containing `"Lan"`, city `"Hanoi"`, and `active = false`. If the filter builder mistakes `false` for “not provided,” records A, H, or J may appear unexpectedly.

Assertions use JUnit Jupiter. A helper turning results into fixture labels can be written as:

```java
private static List<String> codes(Iterable<Customer> customers) {
    List<String> result = new ArrayList<>();
    customers.forEach(customer -> result.add(customer.getCode()));
    return result;
}
```

Collection types use imports from `java.util`. Asserting both size and the set of labels avoids hiding duplicate results. If the application has no suitable unique business code, use the set of IDs returned by the fixture rather than forcing an extra property solely for assertions.

### 3.3. When `active` Is Not Provided

```java
Example<Customer> example = CustomerExamples.search(
        42L, "LAN", "Hanoi", null);

List<String> actual = codes(repository.findAll(example));

assertEquals(4, actual.size());
assertEquals(Set.of("A", "F", "H", "J"), new HashSet<>(actual));
```

H is included because there is no `active` condition, not because `null` is treated as equal to `false` or `true`. J is included because the name contract is `contains`, not prefix-only matching.

This test also verifies case-insensitive matching for the chosen ASCII strings on the example store. It does not automatically prove diacritic stripping or compliance with all Unicode and collation rules.

### 3.4. Null in Input Does Not Default to Matching Null Columns

In the helper above, a null `city` means skipping the `city` condition. To find records with a null `city`, you need a different contract, such as a missing-value lookup mode.

A dedicated QBE for that goal can use:

```java
Customer probe = new Customer();
probe.setTenantId(42L);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths(
                "id", "code", "name", "active", "vip", "age", "version");

Example<Customer> cityIsNull = Example.of(probe, matcher);

assertEquals(List.of("D"), codes(repository.findAll(cityIsNull)));
```

Here, null properties not intended as criteria are explicitly ignored; `city` remains under evaluation. Enabling include-null on a nearly empty probe without ignoring other fields can inadvertently require multiple other columns to be null too.

### 3.5. Primitives and Default Values Need Counter-Example Fixtures

If a version of the entity used `boolean active`, a default probe would already hold `false`; it could not express “active not selected” the way `Boolean null` does. If `int age` existed, `0` could also enter QBE when not ignored.

A case supplying no optional conditions should assert that all records in the tenant are returned per the chosen policy, rather than asserting only that results are non-empty.

With this helper, a whitespace-only name, null city, and null active must return A, B, C, D, F, G, H, J: all 8 records of tenant 42.

## 4. Do Not Use `matchingAny` as a Substitute for Arbitrary `OR` Groups

Suppose a probe carries tenant 42 and name `"Lan"`. Using `matchingAny()` combines those criteria under “match any,” akin to:

```text
 tenantId = 42 OR name contains Lan
```

It does not mean:

```text
 tenantId = 42 AND some optional group of conditions
```

Record E belongs to tenant 7 yet has `"Lan"` in its name, serving as a counter-example to catch scope-widening bugs. With fixtures only in tenant 42, this bug is very hard to spot.

When business rules require an `(active OR vip)` group inside a tenant scope, use a query mechanism that expresses that exact grouping and is supported by the store, such as Querydsl in this JPA example. Do not write tests expecting QBE to provide a capability the abstraction does not promise.

## 5. Querydsl: Test Expression Semantics, Not Debug Strings

Assume the project has Querydsl configured for its dependency versions and has the generated `QCustomer` type. The Q-type represents the entity's properties and must be generated from the right mapping; it does not appear automatically simply because the repository extends `QuerydslPredicateExecutor`.

Input filter:

```java
public record CustomerFilter(
        String name,
        String city,
        Boolean active,
        Integer minAge,
        Integer maxAge,
        boolean activeOrVip) {
}
```

Predicate builder:

```java
import com.querydsl.core.types.Predicate;
import com.querydsl.core.types.dsl.BooleanExpression;

public final class CustomerPredicates {

    private CustomerPredicates() {
    }

    public static Predicate search(long tenantId, CustomerFilter filter) {
        if (tenantId <= 0 || filter == null) {
            throw new IllegalArgumentException("Missing scope or filter");
        }
        if (filter.minAge() != null && filter.maxAge() != null
                && filter.minAge() > filter.maxAge()) {
            throw new IllegalArgumentException("Invalid age range");
        }

        QCustomer customer = QCustomer.customer;
        BooleanExpression predicate = customer.tenantId.eq(tenantId);

        String name = normalize(filter.name());
        if (name != null) {
            predicate = predicate.and(customer.name.containsIgnoreCase(name));
        }

        String city = normalize(filter.city());
        if (city != null) {
            predicate = predicate.and(customer.city.eq(city));
        }

        if (filter.active() != null) {
            predicate = predicate.and(customer.active.eq(filter.active()));
        }
        if (filter.minAge() != null) {
            predicate = predicate.and(customer.age.goe(filter.minAge()));
        }
        if (filter.maxAge() != null) {
            predicate = predicate.and(customer.age.loe(filter.maxAge()));
        }
        if (filter.activeOrVip()) {
            BooleanExpression selectedGroup = customer.active.isTrue()
                    .or(customer.vip.isTrue());
            predicate = predicate.and(selectedGroup);
        }

        return predicate;
    }

    private static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String normalized = value.strip();
        return normalized.isEmpty() ? null : normalized;
    }
}
```

Other policies, such as disallowing negative ages or treating null as a special state, may require separate validation. Do not treat this illustrative builder as complete validation for every domain.

### 5.1. Case Catching `AND`/`OR` Grouping Bugs

```java
CustomerFilter filter = new CustomerFilter(
        null, null, null, 18, null, true);
Predicate predicate = CustomerPredicates.search(42L, filter);

List<String> actual = codes(repository.findAll(predicate));

assertEquals(5, actual.size());
assertEquals(Set.of("A", "C", "G", "H", "J"),
        new HashSet<>(actual));
```

The expression must match:

```text
 tenantId = 42
 AND age >= 18
 AND (active = true OR vip = true)
```

In this set:

- C and H are selected via VIP.
- G is selected because it equals the exact age bound 18.
- B is excluded due to age 17.
- D and F are excluded because they are neither active nor VIP.
- E and I are excluded due to belonging to a different tenant.

If chained mistakenly as `(tenant AND age AND active) OR vip`, records E, I, and B could leak through the VIP branch. The fixture lets you observe that bug via outcomes rather than trying to compare parentheses in `predicate.toString()`.

A predicate's debug string is not a stable contract for SQL or results. Nor does it prove how the store handles nulls, collation, or mapping.

### 5.2. Boundary Cases for Age Range

For tenant 42 without the active/VIP group:

| minAge | maxAge | Result per fixture | Goal |
| ---: | ---: | --- | --- |
| 18 | 18 | G | Both bounds inclusive |
| 17 | 18 | B, G | Verify exact equality at each bound |
| 19 | 25 | A, C, F, H | Do not confuse `>` with `>=` or `<` with `<=` |
| null | 18 | B, G | Upper bound only |
| 60 | null | J | Lower bound only |
| 25 | 18 | Reject input | Do not silently build a nonsensical query |

These cases can be written as a parameterized test. Expected data must come from the contract table, not by calling the same predicate-building helper.

### 5.3. Boolean `false` Is Still a Provided Condition

The check must be `filter.active() != null`, not merely checking whether it is true.

With `active = false` and all other filters omitted in tenant 42, the expected result set is B, C, D, F. H does not belong in this set because `null` is not `false`.

## 6. Testing Filter Combinations by Risk Class

With multiple optional filters, exhaustive combinations are not always necessary. Start with a targeted matrix:

| Case group | Input data | What is protected |
| --- | --- | --- |
| Baseline | No optional filters | The tenant condition remains intact |
| Single | One condition at a time | No omitted branch or misread property |
| Combined | Two conditions whose intersection differs from each alone | `AND` was not replaced by `OR` |
| Grouped | Tenant and age range plus `(active OR vip)` | Parentheses do not widen scope |
| Special values | `active = false`, `null`, blank strings | Value is not confused with absence |
| Bounds | Below, equal to, and above bounds | Right range operators |
| No match | Valid filter matching no entities | Empty result of the right type |
| Ties and paging | Equal sort values | Stable order and no out-of-contract duplicates |

If extending the filter with a list of cities, decide explicitly whether an empty list means “ignore the condition” or “match nothing.” Never let the default behavior of an `in(emptyList)` call accidentally become business policy.

Similarly, if `%` or `_` characters in a search string must be treated as literal characters, write a dedicated test against the real store with fixtures containing those characters and near-matches. Never infer every store's escaping policy from a test using purely alphabetic names.

## 7. Cross-Checking QBE and Querydsl on the Equivalent Subset

You can use the same simple requirement to verify both execution mechanisms, but only when the conditions are equivalent and supported by the store.

Example: tenant 42, name containing `"lan"` case-insensitively, city `"Hanoi"`, `active = false`.

```java
Example<Customer> example = CustomerExamples.search(
        42L, "lan", "Hanoi", false);

Predicate predicate = CustomerPredicates.search(42L,
        new CustomerFilter("lan", "Hanoi", false, null, null, false));

List<String> qbeCodes = codes(repository.findAll(example));
List<String> querydslCodes = codes(repository.findAll(predicate));

assertEquals(1, qbeCodes.size());
assertEquals(1, querydslCodes.size());
assertEquals(Set.of("F"), new HashSet<>(qbeCodes));
assertEquals(Set.of("F"), new HashSet<>(querydslCodes));
```

Comparing `qbeCodes` only against `querydslCodes` is not enough: both helpers could share a normalization bug or both drop `active`. The expected set `F` is the independent reference point from requirements and fixtures.

Do not use equivalence tests to force QBE into supporting age ranges or nested `OR` groups. When contracts differ, maintain dedicated tests for each capability.

## 8. Testing `count`, `exists`, and Cardinality

With the predicate selecting A, C, G, H, J, you can verify:

```java
assertEquals(5L, repository.count(predicate));
assertTrue(repository.exists(predicate));
```

For a valid condition matching no fixture rows, verify `count` is 0, `exists` is false, and `findAll` returns empty. Do not take the size from the same query as the sole source of expectation for every assertion; use counts derived independently from the fixture.

`findOne` does not mean arbitrarily picking a first result. Three cases are needed:

1. Zero results: `Optional.empty()`.
2. Exactly one result: returns that entity.
3. Multiple results: reports a cardinality error per API.

Querydsl example on the fixture:

```java
QCustomer customer = QCustomer.customer;

assertTrue(repository.findOne(
        customer.tenantId.eq(42L).and(customer.code.eq("Z")))
        .isEmpty());

assertEquals("A", repository.findOne(
        customer.tenantId.eq(42L).and(customer.code.eq("A")))
        .orElseThrow().getCode());

assertThrows(IncorrectResultSizeDataAccessException.class, () ->
        repository.findOne(customer.tenantId.eq(42L)));
```

`IncorrectResultSizeDataAccessException` is in `org.springframework.dao`. The same cardinality principle applies to `QueryByExampleExecutor.findOne` when an `Example` matches multiple results, per the [QBE executor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/QueryByExampleExecutor.html) and [Querydsl executor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/QuerydslPredicateExecutor.html).

If the application genuinely wants “the first result,” use an explicit API and ordering; do not switch to `findOne` and rely on test data happening to have only one row.

## 9. Pagination and Sorting Must Preserve the Filter

Use the grouped predicate from above and sort by ascending age, then ascending code:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by("age").ascending()
        .and(Sort.by("code").ascending());

Page<Customer> first = repository.findAll(
        predicate, PageRequest.of(0, 2, sort));
Page<Customer> second = repository.findAll(
        predicate, PageRequest.of(1, 2, sort));
Page<Customer> third = repository.findAll(
        predicate, PageRequest.of(2, 2, sort));

assertEquals(List.of("G", "H"), codes(first.getContent()));
assertEquals(List.of("A", "C"), codes(second.getContent()));
assertEquals(List.of("J"), codes(third.getContent()));
assertEquals(5L, first.getTotalElements());
assertEquals(3, first.getTotalPages());
assertTrue(first.hasNext());
assertFalse(third.hasNext());
```

A and C share age 25, so `code` acts as the tie-breaker deciding order. Do not test the order of two entities sharing the primary sort value without a tie-breaking rule.

Beyond page content, verify that `totalElements` is computed under the exact filter rather than the entire tenant or entire table. If the query joins to a to-many relationship, include fixtures exposing duplicate-entity risks and verify both data and counts under the concrete query contract.

In these static pagination tests, the fixture does not change between reads. Concurrent insertions or updates between pages represent a separate consistency requirement that must be designed and tested independently.

## 10. Splitting Unit Tests and Integration Tests

### 10.1. Unit Tests for Input-Construction Policy

Rules that can be verified fast without a store:

- Whitespace-only strings normalize to no filter.
- `min` greater than `max` is rejected.
- Missing valid tenant scope is rejected.
- `active = false` is preserved as a provided value.
- “Find null city” mode stays separate from “do not filter city.”

Do not lock unit tests onto Querydsl's exact string representation. If the goal is checking real filtering outcomes, unit-testing that a predicate object is non-null is insufficient.

### 10.2. Integration Tests for Store Semantics

A real repository is needed to verify:

- Matchers are translated and executed properly against the entity mapping.
- Nulls, Booleans, and numeric types have the intended semantics.
- `AND`/`OR` conditions combine properly.
- String matching honors the chosen casing, collation, and special-character policy.
- Sorting, paging, counts, and cardinality are consistent.

A mock returning a desired list for `findAll(any(Predicate.class))` only tests how the service layer consumes a list. It does not test whether the predicate filters data properly.

Nor should you use the predicate builder itself to filter fixtures in memory and treat that output as the sole oracle. When both expectation and query share the same buggy logic, tests can still pass.

## 11. Signs Your Test Suite Is Missing Bugs

| Symptom | Bug that can stay hidden | Fixture or assertion improvement |
| --- | --- | --- |
| Data belongs to only one tenant | Missing scope condition or `OR` widening scope | Add E and I in another tenant |
| Only `active = true` records | `active = false` ignored | Add `false` and `null`; test each mode separately |
| Only asserting non-empty results | Returning too much or missing part of data | Compare expected ID or code set plus count |
| Name only appears at the start | `startsWith` passes instead of `contains` | Add J with `"Lan"` at the end |
| No boundary data | Wrong range operator | Include ages 17, 18, and 19 around bound 18 |
| No equal sort values | Missing tie-breaker stays hidden | Add A and C with the same age |
| Persisted entity reused as probe | ID or metadata makes query overly narrow | Create a fresh probe and manage ignored paths |
| Only comparing QBE to Querydsl | Both wrong in the same way still match | Use independent expected results |
| Comparing `predicate.toString` | Couples to representation without observing store | Run real repository on counter-example fixtures |
| Only checking page content | Count query may drop conditions | Assert `totalElements` and subsequent pages |

A useful test suite must show which records are selected and which must be excluded, along with why for each group. Whenever QBE, Querydsl, or dynamic filters change, these counter-examples keep business conditions, query scope, and return types aligned on the exact store the application uses.
