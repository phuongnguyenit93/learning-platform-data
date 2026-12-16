# Unique Result, Multiple Results, and No Result Cases

When writing a declarative specification, we describe conditions that the result must satisfy. That specification may allow zero results, exactly one result, or multiple results. This is part of **specification semantics**: it tells us which result set is considered valid, not just how the engine executes the statement.

For instance, the requirement "find the customer with this email address" sounds simple, yet has three possibilities. No matching customer exists; there is exactly one customer; or the data contains multiple customers with the same email. If the program assumes there is always one customer, real-world data violating that assumption can lead to errors, picking the wrong record, or masking duplicate data.

In declarative programming, we must clearly define the permitted cardinality of results, how each case is represented, and how the system behaves when the result count does not match expectations. This applies to SQL queries, Java Stream pipelines, logic inference, constraint solvers, DSLs, and desired-state configurations.

## 1. A Specification Defines a Result Set

A specification \(S\) together with input data and environment can be viewed as defining a set of valid results:

\[
R(S) = \{r \mid r \text{ satisfies specification } S\}
\]

The cardinality of this set creates three basic cases:

| Valid Result Count | Meaning | Question to Answer |
|---|---|---|
| 0 | No result satisfies the specification | Is the data absent, the input invalid, or the problem infeasible? |
| 1 | Exactly one result | Can uniqueness be asserted under the current data and assumptions? |
| More than 1 | Multiple valid results | Does the application accept all, need to pick one, or is the specification missing a condition? |

For example, with the condition "orders with status `PAID` belonging to customer `C42`":

- No matching orders: the result set is empty.
- One matching order: the result set has one element.
- Multiple matching orders: the result set has multiple elements; this can be completely valid behavior if the requirement is to list paid orders.

The key point is that **multiple results do not automatically mean an error**. It is only an error when the problem's contract requires exactly one result. Similarly, having no results is not necessarily an error: a search yielding no matches is normal, whereas failing to find a mandatory configuration may be an operational error.

Result cardinality also depends on the evaluation scope. A query against a data snapshot right now may return one row; a query later may return two rows because data changed. A solver may find multiple solutions in the current model, yet adding a new constraint shrinks the solution set. When saying "unique," clarify unique with respect to which data, specification version, assumptions, and point in time.

```mermaid
flowchart TD
    A[Evaluate specification] --> B{How many valid results?}
    B -->|0| C[No result]
    B -->|1| D[Exactly one result]
    B -->|More than 1| E[Multiple results]
    C --> F[Represent empty or report error per contract]
    D --> G[Return unique result]
    E --> H[Return result set or apply selection rule]
```

## 2. SQL: Queries Can Return 0, 1, or Many Rows

A standard `SELECT` statement describes a set of rows to retrieve. The result can be empty, contain one row, or contain many rows:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 'C42'
  AND status = 'PAID';
```

If the customer has no paid orders yet, the query returns 0 rows. If there is one order, the result has 1 row. If there are many orders, the query returns all matching rows. This is the right behavior for a list query.

### 2.1. A Filter Predicate Does Not Prove Uniqueness

Suppose an application looks up an account by email:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email;
```

The condition `WHERE email = :email` only filters rows whose email equals the passed value. It does not guarantee only one row exists. If business rules require each email to uniquely identify one account, that rule must be protected at the data layer, for example:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL
);
```

`UNIQUE` creates a uniqueness constraint on the value or column combination according to the DBMS rules. `NOT NULL` is added because `NULL` handling in unique constraints varies across database systems and configurations. If email is a business identifier, clarify case-normalization, whitespace, and missing-value rules before creating the constraint.

A database constraint is more meaningful than checking only in application code. Two concurrent requests can both read "no such email exists yet" and then both insert a row. A unique constraint lets the database enforce the invariant even under concurrent writes. The application still needs to handle constraint violation errors as a possible outcome.

For composite keys, uniqueness applies to the combination:

```sql
CREATE TABLE memberships (
    organization_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    role_name VARCHAR(40) NOT NULL,
    UNIQUE (organization_id, user_id)
);
```

A user can belong to many organizations, and an organization can have many users, but a given organization-user pair appears only once. This constraint enforces the data rule directly at storage.

### 2.2. `LIMIT 1` Does Not Make Data Unique

A common way to fetch one row is:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email
LIMIT 1;
```

`LIMIT 1` caps the number of returned rows at one. It does not prove only one row satisfies the condition. If the data has five accounts with duplicate emails, the query returns only one of them and hides the remaining four. Without `ORDER BY`, which row gets picked has no guaranteed order either.

If the business truly allows selecting one candidate, the selection criterion must be described:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email
ORDER BY created_at DESC, account_id DESC
LIMIT 1;
```

Here, the query selects the newest candidate; `account_id` is a secondary criterion to break ties among rows with the same `created_at`. The result is selected deterministically if the sort columns establish a sufficiently distinct order in the dataset. Even so, this is **selecting one of multiple results**, not guaranteeing the data has only one result.

### 2.3. Scalar Subqueries Have Their Own Cardinality Contract

A *scalar subquery* is used in a position expecting a single value:

```sql
SELECT
    customer_id,
    (SELECT MAX(total_amount)
     FROM orders
     WHERE orders.customer_id = customers.customer_id) AS max_order
FROM customers;
```

Under SQL semantics, a scalar subquery has these cases:

- Zero rows: the expression evaluates to `NULL`.
- Exactly one row: the expression evaluates to that row's value.
- More than one row: an error is raised because the expression requires a single value.

In the example above, `MAX` is an aggregate function without `GROUP BY`, so each evaluation produces one result row; if there are no matching orders, the aggregated value may be `NULL`. If replaced by a query directly returning multiple rows without aggregation, the query can error when row count exceeds one.

When you only need to know whether a matching row exists, `EXISTS` expresses intent more clearly:

```sql
SELECT customer_id
FROM customers c
WHERE EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

`EXISTS` answers whether at least one row exists. It does not require the query to return or count all matching rows.

### 2.4. Aggregate Results on Empty Sets Must Be Understood Properly

Aggregate functions do not always behave identically when inputs are empty. For example:

```sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE customer_id = 'C-NONE';
```

With no matching orders, `COUNT(*)` returns one row with value `0`. A query with an aggregate function and no `GROUP BY` typically still returns one row for an empty input set. Conversely, if `GROUP BY` is added, no groups are formed and the result can be 0 rows.

Functions such as `SUM`, `AVG`, `MIN`, and `MAX` usually return `NULL` when there are no matching input values, whereas `COUNT` returns `0`. Thus, distinguish three things: zero result rows, one row containing `NULL`, and one row containing `0`. They do not carry the same business meaning.

## 3. Java Stream: Distinguishing Picking One Element from Proving Only One Exists

Java Stream provides operations suited to different cardinality contracts. For example, when filtering accounts by email:

```java
List<Account> matches = accounts.stream()
    .filter(account -> account.email().equals(email))
    .toList();
```

`toList()` keeps all matching elements. An empty list indicates zero elements; a single-element list indicates exactly one element in the examined source; a multi-element list indicates multiple results.

If the business requires exactly one account, the code must check the count:

```java
if (matches.isEmpty()) {
    throw new AccountNotFoundException(email);
}

if (matches.size() > 1) {
    throw new DuplicateAccountEmailException(email);
}

Account account = matches.get(0);
```

This snippet explicitly represents three distinct cases. In a large system, this logic can be encapsulated into a helper or dedicated result type to avoid duplicating the check across many places.

### 3.1. `findFirst()` Does Not Mean Only One Result Exists

```java
Optional<Account> account = accounts.stream()
    .filter(a -> a.email().equals(email))
    .findFirst();
```

`findFirst()` returns the first element in encounter order if the Stream is ordered, or `Optional.empty()` if none is found. It stops at the first match and does not check whether further matching elements follow. Therefore, `findFirst()` fits the requirement "get the first element," and is insufficient for "verify there is exactly one element."

`findAny()` allows taking any matching element. It is useful when the first element need not be prioritized, especially in parallel processing, though the chosen element can vary across runs. Neither `findFirst()` nor `findAny()` proves uniqueness of the result set.

### 3.2. `Optional` Represents Presence or Absence of a Single Value

`Optional<T>` is commonly used for a "zero-or-one" contract. For example:

```java
Optional<Account> account = findAccountByEmail(email);

account.ifPresentOrElse(
    this::openAccount,
    () -> showNotFoundMessage(email)
);
```

This return type makes the not-found case explicit. However, if the underlying query can return multiple accounts and the method just calls `findFirst()`, `Optional` hides potential duplicates. A return type alone does not prove data uniqueness; that requires data constraints or complete validation logic.

### 3.3. Reductions May Need to Distinguish Empty Sets from Default Values

A `reduce` without an identity value returns `Optional<T>`:

```java
Optional<Integer> total = amounts.stream()
    .reduce(Integer::sum);
```

If the Stream is empty, the result is `Optional.empty()`. If elements exist, the result holds the reduced value. Conversely, the version with an identity value:

```java
int total = amounts.stream()
    .reduce(0, Integer::sum);
```

returns `0` when the Stream is empty. This is the right choice if `0` is the additive identity and the business considers the sum of an empty set to be 0. But for another operation, an initial value can blur the distinction between "no data" and "data present whose result equals the default value."

When designing APIs, choose `List<T>` for 0..N results, `Optional<T>` for 0..1 results, and a validated contract or explicit result type when exactly one result is required. Do not use taking the first element as a substitute for verifying uniqueness.

## 4. Logic Programming: No Solution, One Solution, or Multiple Solutions

In logic programming, a query searches for variable assignments that make facts and rules true. For example:

```prolog
parent(anna, ben).
parent(anna, chi).
parent(ben, dan).

grandparent(X, Y) :-
    parent(X, Z),
    parent(Z, Y).
```

The query `grandparent(anna, Y)` can find `Y = dan`. The query `parent(anna, Y)` has two answers: `ben` and `chi`. A query like `parent(unknown, Y)` finds no assignments in the current fact base.

Logic engines typically find solutions via variable unification and *backtracking*. When multiple solutions exist, the engine can yield each assignment one by one. When no solution exists, the query fails according to the language's mechanism.

### 4.1. No Proof Does Not Always Mean False

In traditional Prolog, programs usually adopt the *closed-world assumption*: if a fact cannot be derived from the current fact base and rules, the query fails. This interpretation fits domains where the system treats the fact set as complete.

Under the *open-world assumption*, lacking information to prove a statement does not equate to the statement being false. For instance, the system has no record showing a person completed a course; this might mean they have not completed it, or the system has not received the data yet. Specification design must distinguish "known to be false" from "unknown."

This difference matters when dealing with incomplete data, integrating multiple sources, or building knowledge systems. Collapsing "unprovable" into "false" can cause applications to draw conclusions stronger than the actual data supports.

### 4.2. Multiple Proof Paths Can Produce Duplicate Answers

A value can be derived via multiple rule paths. In that case, distinguish:

- Multiple **proofs** for the same value.
- Multiple distinct **answer values** for the query.

For instance, two relationship paths might both lead to concluding one person is an ancestor of another. If the application cares only about the set of ancestors, it may need to deduplicate answers. If the application needs to explain the derivation's origin, the proof paths carry value and should be preserved.

Hence, the specification must clarify whether the result is a set of distinct values, a list that may contain duplicates, or a set of solutions accompanied by proofs.

## 5. Constraint Problems: Infeasible, Unique Solution, and Multiple Solutions

A constraint model comprises variables, value domains, and conditions. The solver finds assignments satisfying all conditions. Consider the problem:

```text
x, y are integers
0 <= x <= 4
0 <= y <= 4
x + y = 4
```

This model has multiple solutions: `(0, 4)`, `(1, 3)`, `(2, 2)`, `(3, 1)`, and `(4, 0)`. Adding `x > y` narrows the solution set to two solutions: `(3, 1)` and `(4, 0)`. Adding `x = 2` alongside `x > y` eliminates the only candidate `(2, 2)` via the greater-than constraint, making the model infeasible.

Three solver statuses carry different meanings:

- **SAT / feasible:** at least one solution satisfies the constraints.
- **UNSAT / infeasible:** no solution satisfies all constraints.
- **Unique solution:** exactly one assignment exists within the modeled domains and constraints.

A solver stopping after finding the first solution only proves at least one solution exists. It has not proven that solution is unique. To test uniqueness, one can find a solution `s`, then add a constraint excluding `s` itself and ask the solver to search again. If no solution remains, the initial solution is unique in the model; if another solution is found, the model has multiple solutions.

For example, with two integer variables, after finding `(3, 1)`, add the condition:

```text
x != 3 OR y != 1
```

If the solver reports infeasible for this augmented model, no assignment other than `(3, 1)` exists. The actual syntax of exclusion depends on the solver and variable encoding.

### 5.1. Having an Optimal Solution Does Not Mean the Optimal Solution Is Unique

In optimization problems, a solver may find the best objective value while multiple assignments achieve that same value. For instance, two different work schedules may share the lowest total cost. Distinguish:

1. Whether a valid solution exists.
2. What the best objective value is.
3. How many solutions achieve that optimal value.

If the application only needs any optimal solution, multiple equally optimal solutions are acceptable. If deterministic repeatability is required, add a secondary criterion or lexicographic objective to break ties. If all optimal plans must be enumerated, configure the solver to continue searching for objective-equivalent solutions.

Do not add arbitrary constraints just to force a unique solution if doing so alters business meaning. Decide beforehand whether the problem requires any solution, an optimal solution, a unique optimal solution, or the entire solution set.

## 6. DSLs and Desired-State Configurations: Multiple States May Be Equally Valid

A declarative DSL often allows describing conditions, rules, or *desired state* within a specific domain. Configuration may specify only part of the state:

```yaml
service:
  replicas: 3
  image: example/web:v2
```

This description requires the service to have three replicas running a given image version. It does not necessarily specify the name, host machine, IP address, or creation order of each replica. Many different concrete states can satisfy the same desired configuration.

In desired-state control systems, the controller observes the actual state and reconciles it against the specification via a *reconciliation loop*. If running replicas are fewer than three, the controller can create more; if more than three, it can scale down. Once the state meets the requirement, subsequent reconciliation passes may require no changes.

Here, distinguish:

- **Valid specification:** configuration has accepted syntax and values.
- **Converged state:** actual state satisfies the target conditions.
- **Single unique concrete state:** every detail of state is specified enough that only one valid state exists.

A valid declarative configuration does not guarantee the system converges immediately. Resource scarcity, permissions, image errors, or policy conflicts can prevent the controller from reaching the desired state. Conversely, when multiple resource layouts satisfy the configuration, that is not an error if the specification does not require a specific layout.

## 7. Designing Contracts for 0, 1, and Many Results

An API or function should represent result cardinality faithfully to business semantics. The following contract forms can be used:

| Contract | Meaning | Representation Examples |
|---|---|---|
| 0..N | Zero or many results | `List<T>`, result set, paginated data |
| 0..1 | Zero or at most one result | `Optional<T>`, nullable with explicit convention |
| 1..1 | Mandatory exactly one result | `T` after validation; error if 0 or more than 1 |
| 1..N | Mandatory at least one result | Non-empty list; error or distinct status if empty |

If an account lookup function returns `Optional<Account>`, callers know not-found is a modeled scenario. If it returns `Account`, the contract must specify what happens when no account exists: throwing an exception, returning a domain error, or guaranteeing existence by constraint. If duplicates can occur, the contract must specify whether that is a data error or a single record is selected by rule.

An explicit result type can distinguish statuses:

```java
enum LookupStatus {
    NOT_FOUND,
    FOUND_ONE,
    DUPLICATE
}

record AccountLookup(LookupStatus status, Account account) {}
```

This is an illustrative example of the contract idea; in production code, use data types ensuring each status carries the right associated data. For instance, `NOT_FOUND` should not carry a dummy account, while `DUPLICATE` could carry a list of duplicate identifiers for investigation.

Do not overload the same value with multiple meanings. `null`, an empty list, the number `0`, an empty string, and an error can all convey distinct information. Merging them makes it hard for callers to distinguish "no data," "valid value of 0," "not found," and "system unable to answer."

## 8. Uniqueness, Determinism, and Ordering Are Three Different Concepts

A specification allowing multiple valid results can still yield repeatable outputs if the engine applies a stable selection rule. Conversely, a specification with a single result value does not necessarily have a unique execution path.

| Concept | Question | Example |
|---|---|---|
| *Uniqueness* | How many valid results exist? | Is there only one account with this email or multiple? |
| *Determinism* | Does the same input yield the same observable result? | Does the query have stable ordering or pick an arbitrary row? |
| *Ordering* | By what rule are results arranged? | Is the newest order first, or does order not matter? |

For example, `SELECT ... LIMIT 1` may return one row on each run without guaranteeing it is always the same row if there is no ordering. The output is capped at one element, yet the underlying matching row set may still contain multiple elements.

Similarly, `findAny()` can return a matching element without committing that the same element is chosen across runs. A solver may return a different first solution depending on search strategy, even though the valid solution set has not changed.

In parallel processing, task completion order can vary. If the specification cares only about the result set, order differences may have no impact. If the application needs an ordered list, state the sort criteria and tie-breaking rules. In SQL, add a tie-breaker key to establish a total order for pagination or stable single-row selection.

## 9. Testing Specifications by Result Cardinality

A test suite using only single-result cases misses many important bugs. For every query or search specification, test at least three scenarios:

| Scenario | Test Data | What to Verify |
|---|---|---|
| No result | No records match condition | Returns empty, `Optional.empty()`, not-found status, or error per contract |
| Exactly one result | Exactly one matching record or solution | Returned value is correct and unaltered unexpectedly |
| Multiple results | Two or more matching records/solutions | Returns all results, selects by clear rule, or reports duplicate error per contract |

Beyond cardinality, check edge cases:

- Two records with the same business key but different technical identifiers.
- `NULL` values, empty strings, whitespace, or case differences.
- Multiple rows sharing the primary sort key when queries use `LIMIT` or pagination.
- Concurrent data modification between check and write steps.
- Solver having multiple solutions achieving the same optimal objective.
- Logic rules having multiple derivation paths leading to the same answer.
- Valid desired state where resources or execution permissions fall short.

For uniqueness invariants, test at both application and data layers. Application tests verify error handling; database constraints protect the invariant under concurrent writes. For solvers, when proving a unique solution, test by excluding the found solution and solving again rather than merely checking that the solver returned one solution.

For APIs, verify return types and statuses for each case. A list endpoint should generally return an empty list when empty; a resource-by-ID endpoint can return a not-found status. Contracts must be consistent so callers never have to guess how to interpret responses.

## 10. Checklist When Specifying Result Cardinality

1. Is the output a single value, a list, a solution set, or a system state?
2. Is the valid cardinality 0..N, 0..1, exactly 1, or at least 1?
3. Is having no results normal or a business error?
4. If multiple results exist, should all be returned, deduplicated, one selected, or an error raised?
5. If selecting one, is the criterion clear and stable enough to break ties?
6. Is uniqueness guaranteed by the specification, data constraints, or merely an application code assumption?
7. Is "no result" distinct from `NULL`, default value, no proof, or execution error?
8. Does the result depend on data snapshot, timestamp, execution order, or external state?
9. Have 0, 1, many results, and edge cases been tested?

A good specification clarifies the permitted result set and how the application reacts to each cardinality. That enables the engine to optimize or pick execution strategies within the stated semantics, while callers handle zero results, exactly one result, or multiple results properly without relying on hidden assumptions.
