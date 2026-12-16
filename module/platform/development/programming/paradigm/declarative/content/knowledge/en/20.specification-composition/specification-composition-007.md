# Empty Values, Identity Elements, and No-Op Specifications

In **Declarative Programming**, a specification describes the conditions an object or result must satisfy. Instead of writing filtering steps one by one, we create small specifications and combine them using operators such as AND, OR, and NOT. This approach yields structures that can be reused, tested, and extended on demand.

When composing specifications, a seemingly minor question has major consequences: what happens when there are no conditions? An empty value, an empty filter list, or a no-op specification can carry several different meanings:

- Add no condition, because the caller did not request filtering.
- No valid options exist, because the allowed set is genuinely empty.
- The condition is always true, so every object satisfies it.
- The condition is always false, so no object satisfies it.

These meanings are not interchangeable. To compose specifications safely, define the operator, the identity element, and the meaning of empty values from the very start.

## 1. A Specification Is a Composable Condition

A specification over type `T` can be viewed as a function deciding whether a value satisfies a condition:

~~~java
@FunctionalInterface
public interface Rule<T> {
    boolean isSatisfiedBy(T candidate);

    default Rule<T> and(Rule<T> other) {
        Objects.requireNonNull(other);
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Rule<T> or(Rule<T> other) {
        Objects.requireNonNull(other);
        return candidate ->
            this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Rule<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

This interface requires importing `java.util.Objects`. It is a small abstraction for explaining Boolean logic; Spring Data JPA has its own `Specification` interface and additional contracts for query predicates. Both AND and OR in `Rule` use Java short-circuiting: the right-hand side is evaluated only when needed. That is a trait of an imperative implementation; when specifications are translated into SQL, do not rely on predicate evaluation order.

Example with customers:

~~~java
Rule<Customer> active =
    customer -> customer.isActive();

Rule<Customer> inVietnam =
    customer -> "VN".equals(customer.getCountryCode());

Rule<Customer> hasVerifiedEmail =
    customer -> customer.getEmailVerifiedAt() != null;
~~~

Each specification describes a single condition. We can compose them:

~~~java
Rule<Customer> eligible =
    active.and(inVietnam).and(hasVerifiedEmail);
~~~

`eligible` is true when the customer satisfies all three conditions simultaneously. Readers see the policy that must hold without worrying about whether the filter runs via a loop, SQL, or a query engine.

### Logical Operators

Given two specifications `A` and `B`:

| Operator | Meaning | True When |
|---|---|---|
| `A AND B` | Both conditions must hold | A is true and B is true |
| `A OR B` | At least one condition holds | A is true or B is true |
| `NOT A` | Negates the condition | A is false |

Example:

~~~java
Rule<Customer> activeOrVip =
    active.or(customer -> customer.isVip());

Rule<Customer> notBlocked =
    customer -> !customer.isBlocked();

Rule<Customer> searchable =
    activeOrVip.and(notBlocked);
~~~

These operators produce new specifications. They do not need to know how sub-specifications are implemented, as long as each conforms to the same contract.

## 2. What Is an Identity Element?

In an operation, an **identity element** is a value that, when combined with any element, leaves that element unchanged. In Boolean logic, AND and OR have two different identity elements:

- TRUE is the identity element of AND: `A AND TRUE = A`.
- FALSE is the identity element of OR: `A OR FALSE = A`.

We can check this with a table:

| A | A AND TRUE | A OR FALSE |
|---|---|---|
| TRUE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

Conversely, the other two values are absorbing elements:

- FALSE absorbs AND: `A AND FALSE = FALSE`.
- TRUE absorbs OR: `A OR TRUE = TRUE`.

| A | A AND FALSE | A OR TRUE |
|---|---|---|
| TRUE | FALSE | TRUE |
| FALSE | FALSE | TRUE |

Crucial point: there is no single Boolean value that is simultaneously the identity of AND and the identity of OR. If a library calls an object a "no-op specification", you must understand precisely how it defines composition.

### Always-True and Always-False Specifications

We can create two basic specifications:

~~~java
static <T> Rule<T> alwaysTrue() {
    return candidate -> true;
}

static <T> Rule<T> alwaysFalse() {
    return candidate -> false;
}
~~~

They play different roles:

- `alwaysTrue()` does not change the result when combined with AND.
- `alwaysFalse()` does not change the result when combined with OR.
- `alwaysFalse().and(A)` is always false.
- `alwaysTrue().or(A)` is always true.

Do not call both an "empty specification" without stating the exact meaning. An always-true condition is a predicate with a specific Boolean value; an always-false condition is likewise specific.

## 3. Composing an Empty List

A common case is building a specification from a list of filters provided by a user or configuration. For example:

~~~java
List<Rule<Customer>> filters = new ArrayList<>();
~~~

An empty list means there are no elements to compose. The result should depend on the operation:

- Composing with AND: no condition is violated, so the result is TRUE.
- Composing with OR: no condition can make the expression true, so the result is FALSE.

This is the convention of logical composition, also called vacuous truth in the AND case. It does not mean every business requirement with an empty list must return all records or zero records; the designer must define what that list represents.

### `allOf` and `anyOf`

Two helpers can be defined using their respective identity elements:

~~~java
static <T> Rule<T> allOf(
        Collection<Rule<T>> specifications) {
    Objects.requireNonNull(specifications);
    Rule<T> result = alwaysTrue();
    for (Rule<T> specification : specifications) {
        result = result.and(Objects.requireNonNull(specification));
    }
    return result;
}

static <T> Rule<T> anyOf(
        Collection<Rule<T>> specifications) {
    Objects.requireNonNull(specifications);
    Rule<T> result = alwaysFalse();
    for (Rule<T> specification : specifications) {
        result = result.or(Objects.requireNonNull(specification));
    }
    return result;
}
~~~

When the collection is empty, the loop does not run:

- `allOf(empty)` returns the always-true specification.
- `anyOf(empty)` returns the always-false specification.

When the collection has elements, the result is the AND or OR of all elements. This behavior is predictable and avoids a separate `if (isEmpty)` branch.

### Java Stream Example

Java Streams follow the same rule:

Suppose `rules` is a collection of `Predicate<Input>`:

~~~java
boolean everyRulePasses =
    rules.stream().allMatch(rule -> rule.test(input));

boolean atLeastOneRulePasses =
    rules.stream().anyMatch(rule -> rule.test(input));
~~~

For an empty stream:

- `allMatch` returns `true`.
- `anyMatch` returns `false`.

That is a consequence of logical identity, not a bug in the Stream API. If the business wants "no filters selected returns no data", express that meaning explicitly instead of accidentally relying on `allMatch`.

## 4. Unrestricted Specifications and Unconstrained Values

In many query APIs, callers can omit a criterion. For instance, a customer search screen has fields `country`, `status`, and `keyword`. If `country` is not sent, the query should not filter by `country`.

This can be modeled with an **unrestricted specification**: it denotes "add no query condition". This is the concept of the absence of a condition in a query builder.

However, an unrestricted specification is not necessarily equivalent to a Boolean TRUE predicate across every operation:

| Value | Meaning | AND with A | OR with A |
|---|---|---|---|
| Predicate TRUE | Condition always true | A | TRUE |
| Predicate FALSE | Condition always false | FALSE | A |
| Unrestricted / no predicate | Omit condition when building query | Usually keeps A | Depends on library contract |

If a query builder treats unrestricted as "no clause to append", it may omit it in both AND and OR. That is API-specific semantics, not standard Boolean OR. If exact Boolean logic is required, use `alwaysTrue` or `alwaysFalse`.

### Null Is Not Always an Empty Specification

A `null` reference can mean several things:

- The caller did not supply a filter.
- A programming bug failed to construct a specification.
- The business value is genuinely null.
- The library uses a null predicate to represent unrestricted.

Do not assume every `null` can simply be ignored. Define the contract at the system boundary and normalize input data into an explicit representation before composing.

In Spring Data JPA, a `Specification` can return `null` from `toPredicate` to indicate it contributes no predicate in certain usages. Newer versions also have dedicated unrestricted APIs. Combinator behavior and available APIs depend on the Spring Data JPA version; check the project version's contract when using the library. Do not use `null` as an undocumented internal convention.

## 5. Distinguishing Absent, Null, Empty, and Concrete Values

A filter request can arrive in several distinct states. Consider the `country` field:

| Input State | Possible Meaning | Handling to Choose |
|---|---|---|
| Absent | Caller did not ask to filter by country | Omit condition |
| Explicit null | Find records with no country | Create `IS NULL` condition |
| Empty string | Empty string sent explicitly | Normalize, reject, or match empty string per contract |
| Value `"VN"` | Retrieve only records where country is VN | Create equality condition |

For a list of statuses:

| State | Possible Interpretations |
|---|---|
| Absent | No restriction on status |
| `[]` | Caller selected no statuses; may mean unrestricted or no results depending on API |
| `["ACTIVE"]` | Retrieve only ACTIVE |
| `["ACTIVE", "PENDING"]` | Retrieve ACTIVE or PENDING |

Do not make the repository layer guess these semantics. Decide at the DTO/API boundary, normalize into an explicit filter model, and only then build specifications.

### Filter Modeling Example

~~~java
sealed interface FilterValue<T>
    permits Absent, ExplicitNull, Present {}

record Absent<T>() implements FilterValue<T> {}
record ExplicitNull<T>() implements FilterValue<T> {}
record Present<T>(T value) implements FilterValue<T> {}
~~~

This model distinguishes omitting a field, sending null, and sending a value. For APIs with dedicated empty semantics, you can also represent `Present(emptyList())` or an explicit `EmptySelection` state.

The `sealed interface` and `record` snippet requires Java 17 or newer. For older versions, use immutable classes or a wrapper with a dedicated presence field. A plain `Optional` is often insufficient if the request decoder collapses absent and explicit null into the same state.

## 6. Business Meaning of an Empty List

An empty list has no single universal semantics. Examine what the list represents:

### List of Simultaneously Mandatory Conditions

For example, a product must satisfy all selected criteria. No criteria means no restrictions have been set, so `allOf(empty)` is usually TRUE.

### List of Alternative Choices

For example, a report must belong to one of the selected departments. No departments selected may mean no matching results, so `anyOf(empty)` is usually FALSE.

### List of Permitted Scope

This is a sensitive case. If a user has zero authorized tenant or resource IDs, an empty list must result in access denial. Never interpret it as unrestricted to return all data.

### List of Optional Filters

A search UI may send an empty list when the user has chosen no filters. If the contract says "empty means no filtering", convert it into unrestricted before constructing the query.

One classification:

| Context | Empty List Usually Means |
|---|---|
| AND of optional conditions | TRUE / unrestricted |
| OR of alternative choices | FALSE / no matching elements |
| List of permitted IDs | No permission on any record |
| Search screen filter list | Possibly no filtering, if API specifies |
| List of excluded IDs | No IDs excluded |

Write the semantics explicitly into the contract rather than letting an empty collection pass accidentally through a helper.

## 7. Composition Algebra and Useful Rules

AND and OR have properties that help simplify specifications:

| Property | AND | OR |
|---|---|---|
| Commutative | `A AND B = B AND A` | `A OR B = B OR A` |
| Associative | `(A AND B) AND C = A AND (B AND C)` | `(A OR B) OR C = A OR (B OR C)` |
| Idempotent | `A AND A = A` | `A OR A = A` |
| Identity | `TRUE` | `FALSE` |
| Absorbing | `FALSE` | `TRUE` |

Thanks to associativity, you can group specifications by use-case section and compose groups without changing logical meaning:

~~~java
Rule<Customer> identity =
    active.and(inVietnam);

Rule<Customer> contactable =
    hasVerifiedEmail.or(customer -> customer.hasVerifiedPhone());

Rule<Customer> target =
    identity.and(contactable);
~~~

### Distributivity

AND distributes over OR and OR distributes over AND:

- `A AND (B OR C)` is equivalent to `(A AND B) OR (A AND C)`.
- `A OR (B AND C)` is equivalent to `(A OR B) AND (A OR C)`.

Distributive rules help rewrite expressions for readability or for query builders to form appropriate structures. However, not all logically equivalent expressions have the same execution cost. Database optimizers may pick different plans depending on structure, statistics, and indexes.

### De Morgan's Laws

Negations of AND and OR can be transformed:

- `NOT (A AND B)` is equivalent to `(NOT A) OR (NOT B)`.
- `NOT (A OR B)` is equivalent to `(NOT A) AND (NOT B)`.

These rules are useful when turning a negated specification into positive conditions that are easier to express. De Morgan's laws still hold in SQL's three-valued logic, though expressions can evaluate to UNKNOWN. For instance, when A is UNKNOWN, `A OR NOT A` remains UNKNOWN; the law of excluded middle from two-valued Booleans cannot be applied mechanically.

## 8. SQL, NULL, and Three-Valued Logic

In simple Java predicates, a condition usually returns TRUE or FALSE. SQL also has UNKNOWN, commonly produced when comparing against NULL:

~~~sql
NULL = 'VN'       -- UNKNOWN
NULL <> 'VN'      -- UNKNOWN
NOT (NULL = 'VN') -- UNKNOWN
~~~

The `WHERE` clause retains only rows where the condition expression evaluates to TRUE. Rows evaluating to FALSE or UNKNOWN are excluded.

This matters when translating specifications to SQL:

- To find null values, use `IS NULL` instead of `= NULL`.
- To exclude a value while retaining NULL rows, express the NULL condition explicitly.
- `NOT` of a condition does not automatically include rows with NULL values.

Example:

~~~sql
-- Only retrieve customers with country different from VN; NULL is excluded.
WHERE country_code <> 'VN'

-- Retrieve customers with country different from VN or undeclared country.
WHERE country_code <> 'VN'
   OR country_code IS NULL
~~~

Therefore, when composing specifications on JPA/SQL, do not assume data always follows two-valued logic. Test nullable columns and write desired semantics explicitly.

### TRUE/FALSE Predicates in CriteriaBuilder

The JPA Criteria API provides two ways to construct constant predicates:

~~~java
Specification<Customer> matchAll =
    (root, query, cb) -> cb.conjunction();

Specification<Customer> matchNone =
    (root, query, cb) -> cb.disjunction();
~~~

`conjunction()` is an empty AND, evaluating to TRUE. `disjunction()` is an empty OR, evaluating to FALSE. They are useful when you want an actual Predicate in the query.

This differs from `toPredicate` returning `null` to signal that the specification contributes no predicate. One is a Boolean predicate with clear logical meaning; the other is a Specification API convention for omitting a condition.

## 9. Composing Spring Data JPA Specifications

Spring Data JPA defines `Specification` to describe conditions over entities using the Criteria API. A specification typically builds a `Predicate` from `root`, `query`, and `CriteriaBuilder`:

~~~java
static Specification<Customer> active() {
    return (root, query, cb) ->
        cb.isTrue(root.get("active"));
}

static Specification<Customer> inCountry(String countryCode) {
    return (root, query, cb) ->
        cb.equal(root.get("countryCode"), countryCode);
}

Specification<Customer> activeInVietnam =
    active().and(inCountry("VN"));
~~~

Constant predicates can be built as:

~~~java
Specification<Customer> matchAll =
    (root, query, cb) -> cb.conjunction();

Specification<Customer> matchNone =
    (root, query, cb) -> cb.disjunction();
~~~

For example, if an ID set represents "permitted to view", the safe semantics for an empty set is permitting zero records:

~~~java
Specification<Customer> hasAllowedId(Collection<Long> ids) {
    if (ids.isEmpty()) {
        return matchNone;
    }

    return (root, query, cb) ->
        root.get("id").in(ids);
}
~~~

If the ID list is only an optional search filter where empty means "no filter", return an unrestricted specification per library contract or omit adding the specification to the list. Do not use `matchNone` for that case.

### Combining Optional Conditions

A builder can add only the conditions actually supplied by the user:

~~~java
List<Specification<Customer>> filters = new ArrayList<>();

if (filter.status() != null) {
    filters.add(hasStatus(filter.status()));
}

if (filter.countryCode() != null) {
    filters.add(inCountry(filter.countryCode()));
}

Specification<Customer> criteria =
    filters.stream().reduce(
        matchAll,
        Specification::and
    );
~~~

Here `matchAll` is the identity of AND, so a filter list with no items imposes no restriction on results. If OR composition is needed, the identity must be `matchNone`:

~~~java
Specification<Customer> anySelectedStatus =
    selectedStatuses.stream()
        .map(this::hasStatus)
        .reduce(matchNone, Specification::or);
~~~

Distinguish omitting a filter from creating a comparison against null. For instance, `countryCode == null` in a DTO might mean absent; if the API allows searching for records where `country_code` is NULL, use a flag or data type expressing explicit null.

## 10. Empty IN and NOT IN

A common bug in dynamic queries is passing an empty list to `IN` or `NOT IN`. Syntax like `IN ()` is not consistently supported across databases and providers; some systems throw errors or behave differently.

Decide semantics before creating the predicate:

| Business Condition | Empty List Should Become |
|---|---|
| ID must belong to one of the selected IDs | FALSE / `matchNone` |
| ID is not in the excluded ID list | TRUE / `matchAll` |
| Optional ID filter, empty means skip | Unrestricted / omit predicate |
| List of authorized IDs | FALSE / deny all |

Criteria API example:

~~~java
Predicate selectedIds;
if (ids.isEmpty()) {
    selectedIds = cb.disjunction();
} else {
    selectedIds = root.get("id").in(ids);
}
~~~

With `NOT IN`, an empty exclusion list usually means excluding no records, i.e., a TRUE predicate. However, if the list contains NULL, the `NOT IN` expression can produce UNKNOWN for non-matching rows; filter nulls out of the list or handle them explicitly.

Do not rely on the provider to guess the meaning of an empty `IN`. Emitting a constant predicate or omitting the predicate per contract keeps behavior consistent across databases.

## 11. No-Op Specifications in Spring Data JPA

In query builders, a specification that contributes no predicate can serve as a neutral value for composing optional filters. Spring Data JPA has a contract allowing `toPredicate` to return `null` to indicate the specification adds no condition. The `unrestricted` APIs in supporting versions express this meaning more explicitly.

In Spring Data JPA versions that support it, you can write directly:

~~~java
Specification<Customer> noConstraint =
    Specification.unrestricted();
~~~

Check your dependency version before using this API. If your project does not support it yet, skip unprovided filters in the builder rather than inventing an undocumented null convention.

Conceptual example:

~~~java
Specification<Customer> noConstraint =
    (root, query, cb) -> null;

Specification<Customer> active =
    (root, query, cb) -> cb.isTrue(root.get("active"));

Specification<Customer> result =
    noConstraint.and(active);
~~~

Under Spring Data JPA's contract, a `null` predicate is ignored during composition; thus `noConstraint` can act as a no-op in both AND and OR. It is not Boolean TRUE: if you used an actual TRUE predicate and OR-ed it with `active`, the logical result would be TRUE and match every row.

An unrestricted specification can also remain unrestricted under NOT in that contract, since there is no predicate to negate. This differs from `NOT TRUE = FALSE` in Boolean logic. Therefore, use unrestricted only when the intent is "add no condition", never as a substitute for `alwaysTrue` in general logical expressions.

### Choosing Among Three Representations

| Intent | Appropriate Representation |
|---|---|
| No query condition | Unrestricted / omit specification |
| Always-true logical predicate | TRUE predicate, e.g., `CriteriaBuilder.conjunction()` |
| Always-false logical predicate | FALSE predicate, e.g., `CriteriaBuilder.disjunction()` |

When composing business rules using Boolean algebra, use TRUE/FALSE predicates. When building dynamic queries from optional fields, omit unprovided specifications or use the `unrestricted` API supported by your library version.

### Avoid Abusing Null

Do not allow every specification factory method to arbitrarily return `null` without a documented contract. That prevents callers from distinguishing "no filter" from programming bugs. You can:

- Create clearly named helpers such as `unrestrictedCustomer()`.
- Use the official `unrestricted` API if supported by your version.
- Normalize inputs before calling the repository.
- Use `Objects.requireNonNull` for mandatory specifications.
- Write composition tests to lock down semantics.

If using an older Spring Data JPA version without an `unrestricted` API, check the documentation for that exact version before relying on null predicates or combinators. Never copy behavior from a newer version into an older application without verifying.

## 12. The Same Concept in SQL and Query Builders

In SQL, an optional filter can be included in or omitted from `WHERE`. If there are no conditions, `WHERE` can be omitted entirely. Some query builders use constant conditions:

~~~sql
-- Add no restriction
SELECT * FROM customer;

-- Always-true predicate
SELECT * FROM customer WHERE 1 = 1;

-- Always-false predicate
SELECT * FROM customer WHERE 1 = 0;
~~~

The three statements return equivalent row sets in simple cases, yet their expressions carry different meanings:

- Omitting `WHERE` expresses no filter condition.
- `1 = 1` expresses an always-true predicate.
- `1 = 0` expresses an always-false predicate.

Query builders may use constant conditions to avoid complex dynamic syntax generation. Database optimizers usually simplify constant conditions, though you should not add them gratuitously when omitting the predicate expresses intent more clearly.

### Avoid Turning Input into SQL Strings

Do not concatenate input strings to form SQL:

~~~java
String sql = "SELECT * FROM customer WHERE " + userInput;
~~~

Instead, build predicates through the Criteria API, parameter binding, or a query DSL. This keeps composition clean and reduces SQL injection risk.

## 13. Designing a Specification Composition API

A good composition API should clarify:

1. Whether the operator used is AND or OR.
2. What the identity element of that operator is.
3. Whether a null collection is permitted.
4. Whether null elements inside the collection are valid.
5. What an empty collection means per use case.
6. Whether specifications are allowed to have side effects.

For example, a general helper can reject nulls so bugs surface early:

~~~java
static <T> Specification<T> allOf(
        Collection<? extends Specification<T>> specifications) {
    Objects.requireNonNull(specifications, "specifications");

    Specification<T> result =
        (root, query, cb) -> cb.conjunction();
    for (Specification<T> specification : specifications) {
        result = result.and(
            Objects.requireNonNull(specification, "specification item")
        );
    }
    return result;
}
~~~

Here:

- A null collection is an API call error.
- An empty collection is an empty AND composition, returning TRUE.
- A null element is a data error, not silently skipped.
- To skip an unprovided condition, the caller must omit adding the element or use `unrestricted` per contract.

Some libraries intentionally treat null elements as no-ops. If you choose that approach, document it because it differs from rejecting nulls and can mask specification-construction bugs.

### Composition Should Preserve Purity

Specifications are often evaluated multiple times, recomposed, or translated into queries. Therefore, specifications should describe conditions and avoid side effects:

- Do not send emails or write to databases inside `isSatisfiedBy`.
- Do not mutate candidate state.
- Do not depend on evaluation timing or order unless explicitly declared.
- Do not perform repeated expensive queries unbeknownst to the caller.

A predicate with side effects means regrouping `(A AND B) AND C` into `A AND (B AND C)` can alter observable behavior, even though the two expressions are logically equivalent. Purity keeps composition predictable.

## 14. Boundary Between Optional Conditions and Mandatory Conditions

Unrestricted specifications are useful for search, yet dangerous if misused in security or mandatory rules.

For example:

- A country filter on a search screen may be omitted when absent.
- A list of tenants the user is allowed to access must not be omitted when empty.
- An optional user-selected date filter can be unrestricted.
- The condition that an account must belong to the logged-in user is mandatory and must not become unrestricted when owner ID is missing.

### Access-Scope Escalation Bug Example

~~~java
Specification<Document> visibleTo(Set<Long> allowedTenantIds) {
    if (allowedTenantIds.isEmpty()) {
        return unrestrictedDocument();
    }
    return tenantIdIn(allowedTenantIds);
}
~~~

This code can return every document when the tenant set is empty. If that set comes from authorization, this is a fail-open bug. A safer approach:

~~~java
Specification<Document> visibleTo(Set<Long> allowedTenantIds) {
    if (allowedTenantIds.isEmpty()) {
        return matchNoneDocument();
    }
    return tenantIdIn(allowedTenantIds);
}
~~~

Not every empty list shares the same semantics. Know whether it comes from optional search or from an authorized permission scope. If provenance is unclear, never default to widening results.

### Mandatory Specifications Should Fail Fast

If a mandatory condition cannot be constructed due to missing input, reject the request or return a configuration error instead of silently skipping it. This is especially critical for:

- Tenant IDs and owner IDs.
- Organization-level data boundaries.
- Status conditions during approvals.
- Authorized resource scopes.
- Cross-customer access prevention conditions.

Unrestricted is a tool to express "this condition is not needed", not a cure-all for nulls or empty collections.

## 15. Testing Empty Cases and Composition

Specification composition easily breaks on zero-element cases. Testing only with two or three concrete conditions will not uncover identity bugs. Test truth tables and boundary inputs.

### Tests for Boolean Rules

~~~java
@Test
void emptyAndIsAlwaysTrue() {
    Rule<Customer> result = allOf(List.of());
    assertTrue(result.isSatisfiedBy(anyCustomer()));
}

@Test
void emptyOrIsAlwaysFalse() {
    Rule<Customer> result = anyOf(List.of());
    assertFalse(result.isSatisfiedBy(anyCustomer()));
}

@Test
void trueIsIdentityForAnd() {
    Rule<Customer> active = customer -> customer.isActive();
    Rule<Customer> result = alwaysTrue().and(active);

    assertEquals(
        active.isSatisfiedBy(anyCustomer()),
        result.isSatisfiedBy(anyCustomer())
    );
}

@Test
void falseIsIdentityForOr() {
    Rule<Customer> active = customer -> customer.isActive();
    Rule<Customer> result = alwaysFalse().or(active);

    assertEquals(
        active.isSatisfiedBy(anyCustomer()),
        result.isSatisfiedBy(anyCustomer())
    );
}
~~~

Helpers like `anyCustomer()` are merely illustrative fixtures. Real tests should use objects with controlled state, covering both true and false predicate outcomes.

### Tests for SQL/JPA

With repositories using Spring Data JPA, verify the returned ID sets rather than merely inspecting the created specification object:

- Match-all returns every row in the fixture.
- Match-none returns the empty set.
- Unrestricted adds no restriction when composed with another filter.
- Unrestricted OR filter matches the contract of the exact Spring Data JPA version in use.
- NOT of unrestricted follows the library's contract and is not confused with NOT TRUE.
- Empty `IN` translates into the chosen predicate without producing invalid SQL.
- Column NULL values are handled according to expected semantics.

### Testing API Semantics

Create tests for absent, explicit null, empty collections, and concrete values. For example:

| Input | Expectation |
|---|---|
| `country` omitted | No `country` predicate added |
| `country = null` in explicit null mode | Finds `country IS NULL` |
| `country = VN` | Retrieves only VN |
| `allowed IDs = []` | Returns zero records |
| Optional `status` list `= []` under "no filter" contract | No `status` predicate added |

These tests protect API contract semantics when DTOs, controllers, or query builders are refactored.

## 16. Query Optimization and Readability

Composition enables flexible queries, yet a logically sound expression can still generate expensive queries:

- Too many ORs can make it hard for the optimizer to pick indexes.
- NOT over expressions or columns can inhibit index usage depending on the database.
- Joins added by specifications can multiply rows or affect pagination.
- A specification invoking a subquery or function on a column can be costly.
- Duplicating the same condition can lengthen queries even though logically `A AND A = A`.

Some good practices:

1. Add predicates only when conditions are actually supplied.
2. Avoid joins or fetch joins inside shared specifications if the query can be called with count/pagination.
3. Measure queries using execution plans and realistic data.
4. Avoid using a no-op predicate to mask builders generating excessive conditions.
5. Separate specifications by purpose when queries involve special joins or fetches.

Never optimize by arbitrarily changing AND to OR or dropping conditions just because a query is slow. That changes semantics and can widen result sets or access permissions.

## 17. Comparing Representations of Unconstrained Values

| Model | No Condition | AND Identity | OR Identity | Empty Collection |
|---|---|---|---|---|
| Boolean predicate | TRUE or FALSE must be chosen explicitly | TRUE | FALSE | Follows reduce operator |
| Java Stream | No predicate to evaluate | empty `allMatch` = true | empty `anyMatch` = false | Defined rules |
| SQL query builder | Omit WHERE or add constant | TRUE predicate | FALSE predicate | Handle manually before IN/NOT IN |
| Spring Data JPA unrestricted | Contributes no predicate | Ignored per contract | Ignored per contract | Depends on API/builder |
| Authorization scope | Must not default to unrestricted | Policy-dependent | Policy-dependent | Empty permission set usually denies |

A good declarative approach does more than produce short expressions. It makes the semantics of "no condition" readable and independent of hidden library assumptions.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Empty specification always means TRUE | Can be unrestricted, TRUE, FALSE, or input error depending on contract |
| TRUE is the identity for both AND and OR | TRUE is only the identity of AND |
| FALSE is the identity for both AND and OR | FALSE is only the identity of OR |
| `allOf(empty)` and `anyOf(empty)` yield the same result | `allOf` is TRUE, `anyOf` is FALSE under Boolean composition |
| Null is equivalent to predicate TRUE | Null may mean absent, bug, data value, or no-predicate marker |
| No-op specification is identical to Boolean TRUE | No-op may be omitted in both AND and OR per query builder contract |
| NOT of unrestricted must be FALSE | Not necessarily; APIs may keep unrestricted because there is no predicate to negate |
| Empty ID list always means no filter | If it is an allow-list, empty must deny all |
| Empty IN is handled identically by databases | Syntax and behavior vary by provider/database; emit explicit predicates |
| Boolean algebra applies verbatim to SQL | SQL has UNKNOWN due to NULL |
| Any null specification can be skipped | Only when contract permits; otherwise null may be a programming bug |
| Side effects can live inside predicates | Composition may re-evaluate or reorder; specifications should be pure |

## 19. Connection to Declarative Programming

Specification composition is a way of describing policies through small conditions. Authors declare the desired outcome, the combination operator, and the meaning of having no conditions; engines or query builders are responsible for translating specifications into appropriate evaluation strategies.

| Approach | What Is Described | Evaluating Component |
|---|---|---|
| Java Predicate | True/false condition on an object | Java code |
| Java Stream | All or any condition over a collection | Stream pipeline |
| Spring Data JPA Specification | Query conditions on entities | Criteria API and database |
| SQL WHERE | Row-filtering predicates | Database engine |
| Authorization policy | Permitted resource scope | Security/policy engine |

Identity elements give composition over empty lists deterministic outcomes. Unrestricted specifications let query builders express adding no condition. These two concepts are close yet not identical: one belongs to logical algebra, while the other belongs to a query-building API's contract.

## 20. Self-Check Questions

A customer search screen has filters `status`, `country`, and `emailVerified`. Another service supplies the list of tenant IDs the user is permitted to view. Design:

- Base specifications for each filter.
- AND composition for optional filters.
- OR composition for the selected status group.
- Appropriate identity when the filter list is empty.
- Semantics for absent, explicit null, empty string, and empty list.
- `match-all` and `match-none` predicates using `CriteriaBuilder`.
- How to represent `unrestricted` in Spring Data JPA and its difference from a TRUE predicate.
- How to handle an empty `IN` for the list of permitted tenant IDs.
- Tests for empty, null, unrestricted, and SQL NULL cases.

Then explain:

- Why is TRUE the identity of AND but not OR?
- Why is FALSE the identity of OR but not AND?
- Why does `allOf(empty)` return TRUE while `anyOf(empty)` returns FALSE?
- Why can `unrestricted` OR a specification differ from `TRUE` OR a predicate?
- Why must an empty list of tenant IDs never become `unrestricted`?
- When should a predicate be omitted from a query versus emitting a TRUE/FALSE predicate?
- How does SQL UNKNOWN affect negating conditions involving NULL?

When the semantics of empty values and identity elements are explicitly defined, specifications can be composed according to stable rules. Readers see which conditions are actually enforced, query builders know when to omit predicates, and empty cases never silently alter result scopes or access permissions.
