# Making Ordering, Null, Duplicate, and Determinism Assumptions Explicit

A declarative specification describes a result set, conditions, or desired state without forcing the engine to execute steps in a fixed sequence. This gives optimizers, query planners, stream runtimes, or constraint solvers room to pick an efficient execution strategy. However, that freedom is only safe when the program's contract explicitly states which properties matter to the caller.

In design reviews, four questions are frequently overlooked:

1. Does the result require a deterministic order?
2. What do NULL, absent, or unknown values mean?
3. Are duplicate records valid, meant to be kept, or meant to be removed?
4. Must the same input always yield the same observable result?

If the answers exist only in the author's assumptions, the system may work on sample data yet change behavior when the database picks a different execution plan, a stream switches to parallel, a solver finds solutions in a different order, or real data introduces NULLs and duplicates.

This article establishes a design review framework for SQL, Java Stream, logic/constraints, and DSLs. The goal is to turn implicit assumptions into readable, testable, and maintainable contracts.

## 1. Four Groups of Assumptions to Review

| Aspect | Question to Answer | Failure When Left Unspecified |
|---|---|---|
| Ordering | Which order is guaranteed and at which layer? | Result order changes between runs |
| NULL/absent/unknown | How are missing values interpreted and propagated? | Records are unexpectedly filtered out or accepted |
| Duplicates | Do two identical items represent two distinct events? | Wrong counts, lost data, or join row multiplication |
| Determinism | Do identical inputs and context yield identical outputs? | Flaky tests, differing replays, hard-to-reproduce bugs |

These four aspects are related, yet do not substitute for one another. Adding `ORDER BY` clarifies order but does not resolve duplicates. Using `DISTINCT` removes duplicate rows but does not define order. Using `COALESCE` replaces `NULL` but does not guarantee determinism if inputs still depend on time or external data.

### 1.1. Distinguish Semantics from Execution Plan

A specification need not dictate which table the engine reads first, whether it uses a hash join or nested loop, or which branch runs first. Those are execution plan details. However, if users require results sorted by time, duplicates preserved, or NULLs handled under a specific rule, those are observable semantics and must be specified.

Design reviews must distinguish:

- **Allowed to change:** internal execution order, partitioning strategy, join algorithm, or batching, provided the observable result remains equivalent.
- **Must be preserved:** element set, multiplicity, committed ordering, missing-value handling, business decisions, and ordered side effects.

## 2. Ordering Assumptions

Do not assume that source order equals result order or execution order.

### 2.1. SQL: No Order Unless Requested

SQL describes result relations. A query without `ORDER BY` guarantees no row order:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE status = 'PAID';
~~~

The database may return rows via an index scan, table scan, parallel scan, join plan, or another plan. Order can change when statistics, indexes, data, or the database version change.

If order is part of the contract, specify it explicitly:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC;
~~~

`created_at` defines the primary business order; `id` serves as a tie-breaker when multiple orders share the same timestamp. With only `ORDER BY created_at`, rows with identical timestamps can still shift relative positions.

### 2.2. LIMIT/OFFSET Requires Stable Ordering

The following query does not specify which records are fetched:

~~~sql
SELECT id, total_amount
FROM orders
LIMIT 20;
~~~

Adding `LIMIT` without `ORDER BY` does not produce a stable page. Even with `ORDER BY` on a non-unique column, page boundaries can shift across runs.

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

For large or continuously changing datasets, keyset pagination is typically more stable and efficient than offset:

~~~sql
SELECT id, created_at
FROM orders
WHERE (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

This example uses tuple comparison syntax supported by some databases; in other DBMSs, an equivalent condition can be written using `AND`/`OR`. Sort keys must establish a total order and have consistent NULL semantics.

### 2.3. Java Stream: Encounter Order

A stream from a source with encounter order, such as a `List`, generally preserves that order across operations whose contracts maintain ordering:

~~~java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
~~~

If the source is an ordered `List`, the result of this pipeline preserves the encounter order of remaining elements.

Several operations reflect different choices:

- `findFirst()` selects the first element in encounter order if the stream is ordered.
- `findAny()` may return any matching element.
- `forEach()` does not guarantee action order in parallel streams.
- `forEachOrdered()` preserves encounter order when executing actions, which may limit parallelism.
- `unordered()` drops the encounter-order constraint so the runtime has more optimization freedom.

If the business requires the newest element, do not rely on current position in a collection; sort explicitly by a time key and tie-breaker.

### 2.4. Sorting Requires Tie-Breakers

A comparator checking only one field can return 0 for multiple elements. If the relative order of equal elements matters, add a secondary key:

~~~java
Comparator<Order> orderComparator =
    Comparator.comparing(Order::createdAt)
        .thenComparing(Order::id);

List<Order> ordered = orders.stream()
    .sorted(orderComparator.reversed())
    .toList();
~~~

This snippet demonstrates sorting by `createdAt` and `id`. If a field can be null, the comparator must explicitly specify `nullsFirst` or `nullsLast`; do not let a comparison unexpectedly throw `NullPointerException`.

### 2.5. Logic and Constraint Solvers

A logic query may have multiple solutions. The order in which a solver finds or returns solutions is typically not part of the contract unless the language or API explicitly commits to it.

For example, a scheduling problem may have many schedules satisfying all constraints. If the application needs the lowest-cost schedule, an objective must be specified. If multiple solutions share the same objective value, a tie-breaker is needed, or the system must accept any optimal solution as valid.

Do not rely on incidental solver solution order to pick winners, prioritize transactions, or make financial decisions.

### 2.6. Distinguish Execution Order from Side-Effect Order

An engine may reorder pure expressions if the transformation preserves semantics. However, if each expression logs, sends a message, updates a counter, or calls an API, invocation order becomes observable.

In the review, ask:

- Are the expressions pure?
- Are there side effects?
- Is invocation count guaranteed?
- Is side-effect ordering required?
- Can it be retried or run in parallel?

If side-effect ordering is required, model it explicitly in a workflow or transaction instead of hoping the engine preserves source order.

## 3. Assumptions About NULL, Absent, and Unknown

"No value" can represent multiple distinct states. Before writing queries or rules, define what those states mean.

### 3.1. SQL Uses Three-Valued Logic

In SQL, comparisons with `NULL` generally yield `UNKNOWN` rather than `TRUE` or `FALSE`:

| Expression | Result |
|---|---|
| `5 = 5` | `TRUE` |
| `5 = 7` | `FALSE` |
| `5 = NULL` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `5 <> NULL` | `UNKNOWN` |

`WHERE` keeps only rows where the condition evaluates to `TRUE`. Rows yielding `FALSE` or `UNKNOWN` are filtered out.

Example:

~~~sql
SELECT id
FROM customers
WHERE region <> 'NORTH';
~~~

Customers with `region` equal to `NULL` are not selected by this condition. If the business intends to include unknown regions as well, write it explicitly:

~~~sql
SELECT id
FROM customers
WHERE region <> 'NORTH'
   OR region IS NULL;
~~~

### 3.2. NOT IN and NULL

A common trap:

~~~sql
SELECT id
FROM orders
WHERE customer_id NOT IN (10, 20, NULL);
~~~

If the `NOT IN` list contains `NULL`, comparisons can evaluate to `UNKNOWN` for non-matching values; the result rarely matches the intent "exclude 10 and 20". To exclude specific values, ensure the list has no `NULL`s or use `NOT EXISTS` with an explicit relation:

~~~sql
SELECT o.id
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers b
    WHERE b.customer_id = o.customer_id
);
~~~

If `o.customer_id` can be `NULL`, you still must decide whether `NULL` counts as unblocked or insufficient information. `NOT EXISTS` does not choose business policy on the designer's behalf.

### 3.3. Outer Joins Produce NULLs for Unmatched Rows

`LEFT JOIN` preserves left-side rows even when no right-side row matches:

~~~sql
SELECT c.id, o.id AS order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id;
~~~

When a customer has no orders, `order_id` is `NULL` due to the outer join. This differs from an existing `orders` row whose `id` column stores `NULL`, though in good schemas `id` is a non-null key.

Placing predicates in `ON` vs. `WHERE` can produce different results:

~~~sql
-- Keep all customers, only match PAID orders
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
~~~

~~~sql
-- Keep only customers who have PAID orders
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

In the second query, customers without orders have `o.status` as `NULL`; the `WHERE` condition yields `UNKNOWN` and drops them. The review must confirm whether the intent is "keep all left rows" or "keep only matched rows".

### 3.4. Aggregates and NULL

Some aggregates ignore `NULL`:

- `COUNT(*)` counts rows.
- `COUNT(column)` counts non-NULL values in `column`.
- `SUM(column)` generally ignores `NULL`; if there are no non-NULL values, the result can be `NULL`.
- `AVG(column)` averages non-NULL values.

Example:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(discount_amount) AS known_discount_count,
    SUM(discount_amount) AS discount_sum
FROM order_items;
~~~

If `discount_amount` being `NULL` means "unknown", using `COALESCE(discount_amount, 0)` turns "unknown" into "no discount". Only replace `NULL` with `0` when the business confirms the two states are equivalent.

### 3.5. COALESCE Is Not a Universal NULL Fix

`COALESCE` is useful when a clear default exists:

~~~sql
SELECT COALESCE(display_name, legal_name) AS name
FROM customers;
~~~

However, it can mask differences between not provided, not yet synced, not applicable, intentionally cleared by the user, or corrupted data. Before using `COALESCE`, state what `NULL` means and why the fallback value is business-equivalent.

### 3.6. Java null and Optional

Java commonly uses `null` to represent an absent reference, which does not automatically carry SQL `UNKNOWN` semantics.

`Optional` can represent a value that may or may not be present:

~~~java
Optional<Customer> customer = repository.findById(id);
~~~

`Optional.empty()` does not distinguish between non-existent, not yet loaded, hidden by permissions, or unknown data source; those cases need distinct result types or errors if the business must tell them apart.

For collections, decide whether a `null` collection is valid, whether an empty collection means zero items or unprovided, and whether `null` elements inside the collection are allowed. It is usually best to normalize collections to non-null and use empty for "no elements", unless a separate absent state must be represented.

### 3.7. Null Ordering Must Be Specified

Databases can differ in where `NULL` appears in `ORDER BY ASC/DESC`. Some DBMSs support `NULLS FIRST` or `NULLS LAST`; others follow their own defaults.

If ordering matters, explicitly specify null ordering or normalize the sort key with a compatible expression. In Java, use `Comparator.nullsFirst` or `Comparator.nullsLast`.

### 3.8. Logic Variables Are Not SQL NULL

In logic programming, an unbound variable means the satisfying value is not yet constrained. It is not necessarily equivalent to a SQL `NULL`.

In a constraint solver:

- A variable may be unassigned yet have a domain of values.
- The solver narrows domains through constraints.
- There may be one solution, multiple solutions, or none.
- An `unknown` status can mean the solver has not finished, not null data.

Do not map unbound variables, unknown results, and nulls to the same state if the system must distinguish them.

## 4. Duplicate Assumptions

Duplicates may be bugs, or they may be valid data. An order with multiple line items for the same product, two events with identical payloads but different event IDs, or two customers sharing a name are not necessarily the same entity.

### 4.1. SQL Typically Uses Bag Semantics

SQL usually preserves duplicates under bag/multiset semantics. For example:

~~~sql
SELECT status
FROM orders;
~~~

If 100 orders have status `PENDING`, the result can contain `PENDING` 100 times. SQL does not deduplicate automatically.

`UNION` typically removes duplicates; `UNION ALL` preserves them:

~~~sql
SELECT customer_id FROM web_orders
UNION ALL
SELECT customer_id FROM store_orders;
~~~

If the same customer has orders in both sources, `customer_id` can appear twice. Using `UNION` when unique values are required changes multiplicity and incurs deduplication cost.

### 4.2. Joins Can Multiply Rows

Suppose a customer has three orders and each order has four line items. Joining `customers`, `orders`, and `order_items` can produce twelve rows for that customer.

If you then count orders with `COUNT(*)`, the result can be 12 instead of 3. You may need:

~~~sql
SELECT c.id, COUNT(DISTINCT o.id) AS order_count
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items i ON i.order_id = o.id
GROUP BY c.id;
~~~

`COUNT(DISTINCT o.id)` is right when the goal is unique orders. If the goal is line items, `COUNT(*)` may be right. The review must define the unit being counted.

### 4.3. DISTINCT Can Mask Data Model Bugs

Adding `DISTINCT` to remove repeated rows can make results look right while hiding wrong join conditions or unexpected cardinality. Before using `DISTINCT`, ask:

- Are duplicates valid under the data model?
- Is the join missing a key or predicate?
- Should we count entities, events, or result rows?
- Does deduplication discard valid information?

Do not use `DISTINCT` as a default bug fix.

### 4.4. Unique Constraints and NULL

Unique constraints ensure a key does not repeat, though how databases handle multiple `NULL`s in a unique column can vary. Many DBMSs allow multiple `NULL`s because `NULL`s are not treated as equal under unique semantics; some systems offer options or behave differently.

If the requirement is "every record must have a unique, non-missing email", both `NOT NULL` and `UNIQUE` are usually required. If `NULL` is allowed and only known values must be unique, verify the target engine's semantics.

### 4.5. Java Stream and Duplicates

`List` preserves equal elements. `distinct()` removes duplicates according to `equals()` and `hashCode()`:

~~~java
List<String> names = List.of("An", "Bình", "An");

List<String> uniqueNames = names.stream()
    .distinct()
    .toList();
~~~

The result contains one `"An"` and one `"Bình"`. For domain objects, results depend on how equality is defined. If `Order.equals()` only compares amount, two orders with different IDs could be treated as unintended duplicates.

`toSet()` also removes duplicates using `Set` semantics. To preserve order and duplicates, use `List`. To deduplicate by a business key, use an explicit key rather than relying on an ill-fitting `equals`.

### 4.6. Logic Programming and Event Sets

Some Datalog or logic engines use set semantics for facts: asserting the same fact multiple times still yields one logical fact. Stream or event-processing systems often use bag semantics, where two events with identical payloads remain two occurrences.

Define fact/event identity:

- Do two records with identical content represent the same event?
- Are event IDs unique?
- How long is the deduplication window?
- How are duplicates handled after the window expires?
- Must every replay be stored for auditing?

Never deduplicate solely by payload if two identical actions can be two valid occurrences.

### 4.7. Idempotency Differs from Deduplication

An idempotent operation can be executed multiple times while leaving the final state equivalent to executing it once. Deduplication removes repeated occurrences based on a key or policy.

For example, processing a payment command with an idempotency key ensures retrying the same command does not create a second charge. However, two commands with different keys and the same amount can be two valid transactions.

Design reviews must specify the idempotency key, key retention period, and response when a key is replayed.

## 5. Determinism and Reproducibility

A system is deterministic when identical inputs, identical context, and the same semantics version produce the same observable result. Define clearly what "same input" includes.

### 5.1. Sources of Nondeterminism

Common sources:

- Unspecified row order.
- Collections or maps with non-guaranteed iteration order.
- `findAny()` or parallel processing.
- Functions reading current time.
- Random number generators.
- External data changing between calls.
- Changing environment variables or configuration.
- Solvers with multiple equivalent solutions.
- Floating-point arithmetic depending on summation order.
- Competing side effects across threads.
- Retries and duplicate message delivery.

### 5.2. Pure Functions Aid Determinism

Pure functions have two properties:

- The same inputs always return the same output.
- They produce no observable side effects.

Example:

~~~java
BigDecimal calculateTax(
    BigDecimal subtotal,
    BigDecimal rate
) {
    return subtotal.multiply(rate);
}
~~~

This function is reproducible if both inputs are identical and scale/rounding rules are defined at the call site.

Conversely, functions calling `Instant.now()`, `Math.random()`, or reading remote configuration can return different results for identical arguments. Make clock, random source, or configuration snapshots explicit dependencies.

### 5.3. Time and Timezones

If a rule depends on "today", determine:

- Which timezone defines the day?
- Is request time, commit time, or processing time used?
- During event replay, is historical time or current time used?
- Is daylight saving time relevant?

Pass a `Clock` or business timestamp into the logic instead of reading the system clock throughout the codebase. Persist the applied timestamp if historical decisions must be reproduced.

### 5.4. Randomness and Solvers

Randomness may be needed for simulation or sampling. When results must be reproducible, save the seed or inject a deterministically seeded generator.

A solver can return one of many valid solutions. If any solution is acceptable, state that in the contract. If a stable solution is needed:

- Define an objective function.
- Add deterministic tie-breakers.
- Pin the solver version and relevant configuration if reproducibility is required.
- Persist the chosen solution and metadata for auditability.

Do not rely on whatever internal order the solver happens to return.

### 5.5. Floating-Point and Parallel Reductions

Floating-point addition is not strictly associative due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

In a parallel stream, the runtime may partition data and combine groups in a different order. Totals can differ in the least significant digits.

For money, typically use `BigDecimal` or database decimal types with explicit scale and rounding rules. With `BigDecimal`, avoid rounding at every intermediate step if the business requires exact summation followed by rounding once at a defined boundary.

### 5.6. Map and Collection Order

Do not rely on `HashMap` or `HashSet` iteration order if the contract requires ordering. When order matters, use collections with appropriate guarantees or sort by an explicit key before serializing, rendering, or hashing.

Even if a current implementation happens to yield stable order in tests, that is not necessarily an API guarantee of the data type.

## 6. Preserving Semantics When the Optimizer Changes Execution

Declarative programming allows the engine to alter execution plans. Reviews must check whether transformations preserve the four properties above.

### 6.1. Predicate Reordering

For two pure, independent predicates, the optimizer may reorder evaluation if semantics allow. However, if a predicate can throw an exception, call a volatile function, or have side effects, reordering can alter observable behavior.

For instance, do not rely on short-circuiting to guard a potential division by zero if the language or optimizer does not guarantee evaluation order. Express safe conditions using constructs with clear semantics or safe checking functions.

### 6.2. Join Reordering

Inner joins generally obey commutativity and associativity under appropriate conditions. Outer joins, NULLs, correlated subqueries, and duplicate semantics impose limits. Reviews must verify equivalence under bag semantics, not just compare sets of unique keys.

### 6.3. Parallel Streams

A collector or reduction for parallel execution must satisfy associativity/combiner contracts. Do not use non-thread-safe mutable accumulators or depend on lambda invocation order.

If results require encounter order, keep the stream ordered and use appropriate operations. If order is unnecessary, you may drop the constraint so the runtime can optimize, but verify consumers do not depend on incidental ordering.

### 6.4. Constraint Solvers

A solver may change search strategies, heuristics, or variable orderings while still finding valid solutions. If the application observes the first solution, changing heuristics can change the result.

Specify whether the goal is:

- Any valid solution.
- An optimal solution under an objective.
- An optimal and stable solution via tie-breakers.
- All solutions, independent of return order.

Do not confuse "has a solution" with "has a unique solution".

## 7. Example Review of a Query and a Pipeline

### 7.1. An Under-Specified SQL Query

~~~sql
SELECT customer_id, total_amount
FROM orders
WHERE status <> 'CANCELLED'
LIMIT 50;
~~~

Review findings:

- No `ORDER BY`: the order of the 50 rows is nondeterministic.
- `NULL` status is excluded because the condition evaluates to `UNKNOWN`; is this intentional?
- Are duplicate `customer_id`s valid because each row is an order?
- If one row per customer is required, what is the criterion for picking the order?
- Is `LIMIT 50` stable when new data is inserted?

A clearer version for fetching the 50 most recent orders with a known, non-cancelled status:

~~~sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE status IS NOT NULL
  AND status <> 'CANCELLED'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

If the business wants to include `NULL` statuses, adjust the condition accordingly. Never assume `NULL` automatically means non-cancelled.

### 7.2. A Java Pipeline with Hidden Assumptions

~~~java
Order selected = orders.parallelStream()
    .filter(Order::isEligible)
    .findAny()
    .orElseThrow();
~~~

This pipeline picks any eligible order. If multiple orders qualify, the result can vary across runs. If the business requires the highest-priority order:

~~~java
Order selected = orders.stream()
    .filter(Order::isEligible)
    .min(
        Comparator.comparing(Order::priority)
            .thenComparing(Order::id)
    )
    .orElseThrow();
~~~

The second example defines selection criteria and a tie-breaker; it assumes smaller priority numbers indicate higher priority and priority is non-null. If the business convention is reversed or priority can be null, adjust the comparator and declare the corresponding null policy.

## 8. Contract Matrix to Record in Design Reviews

For each API, query, rule, or pipeline, specify:

| Property | Question | Contract Example |
|---|---|---|
| Ordering | Is it ordered? | `createdAt DESC, id DESC` |
| Tie-breaking | What if keys are equal? | Unique ID as secondary key |
| NULL | What does NULL mean? | Unknown; exclude from condition or handle explicitly |
| Absent | What does a missing field mean? | Use default version 2 |
| Duplicates | Keep or remove? | Keep each order; deduplicate events by `eventId` |
| Equality | By what are two items equal? | Order ID, not amount |
| Determinism | Same input gives same output? | Yes, given same policy version and clock snapshot |
| Time | Which timestamp is used? | `occurredAt` of the event |
| Random | Is randomness used? | Seed stored for replay |
| Side effects | Is ordering required? | Write outbox in the same transaction |
| Parallelism | Can it run in parallel? | Only with pure predicates |
| Version | Which semantics version applies? | `ruleVersion = 3` |

If a cell in the table cannot be answered yet, mark it as an open decision and name who is responsible for finalizing it.

## 9. Designing Tests to Surface Hidden Assumptions

Good tests intentionally craft data that exposes assumptions rather than relying only on convenient fixtures.

### 9.1. Ordering Tests

- Create multiple rows with identical timestamps.
- Create enough data to span multiple pages.
- Run queries under different indexes or execution plans if possible.
- Verify ordering includes tie-breakers.
- Check `findFirst` and `findAny` against the contract.
- Run parallel pipelines to detect side-effect ordering dependencies.

### 9.2. NULL Tests

- `NULL` values in every nullable column.
- Absent values in requests.
- Explicit `null` in `PATCH`.
- Values `0`, `false`, and empty string.
- Outer joins with no matching rows.
- `NOT IN` with lists containing `NULL`.
- Aggregates on empty or all-`NULL` sets.
- `NULL` sorting under the chosen rule.

### 9.3. Duplicate Tests

- Two rows with the same business key.
- Two events with identical payloads but different event IDs.
- One-to-many joins.
- Duplicates in `List` and `Set`.
- `distinct` with `equals`/`hashCode`.
- `UNION` and `UNION ALL`.
- Retries with the same idempotency key.

### 9.4. Determinism Tests

- Run the same input multiple times.
- Run with different input orderings.
- Run sequentially and in parallel.
- Pin `Clock` and random seeds.
- Vary map/collection iteration orders.
- Replay events with the same policy version.
- Test solvers when multiple optimal solutions exist.
- Test arithmetic and rounding at boundaries.

### 9.5. Property-Based and Differential Testing

Property-based testing generates datasets containing duplicates, NULLs, boundary values, and randomized orders, then verifies general invariants:

- Sorting by a total comparator always yields the same order for the same input.
- Original and rewritten queries return the same result bag when declared equivalent.
- Incremental evaluation and full evaluation yield identical results.
- Deduplication merges only items sharing the defined identity.
- Replaying with the same input snapshot and version produces the same decision.

Differential testing compares two implementations—such as an original vs. optimized query, or old vs. new evaluator. Compare multiplicity, NULLs, and ordering if specified by the contract, not just unique ID sets.

## 10. Reviewer Question Checklist

### Ordering

- Does the API promise an order?
- Does the query have `ORDER BY`?
- Does `ORDER BY` have a unique tie-breaker?
- Is `LIMIT/OFFSET` or pagination stable?
- Does the stream have encounter order?
- Are `findAny`, `unordered`, or parallel `forEach` used?
- Can the solver yield multiple solutions, and are objectives/tie-breakers defined?

### NULL and Missing Data

- Which columns are nullable?
- Does `NULL` mean unknown, not applicable, or intentionally cleared?
- Does absent differ from explicit null?
- Does SQL three-valued logic drop rows?
- Can `NOT IN` receive `NULL`?
- Are outer-join-generated `NULL`s handled explicitly?
- Does `COALESCE` hide business information?
- Is an unbound logic variable confused with null?

### Duplicates

- Does the data use set or bag semantics?
- Is the unit of identity a row, entity, event, or business key?
- Do joins multiply rows?
- Is `COUNT(*)` or `COUNT(DISTINCT ...)` aligned with the business?
- Do `DISTINCT`/`UNION` remove valid data?
- Do `equals`/`hashCode` match the deduplication identity?
- Which idempotency key is required for retries?

### Determinism

- Are there hidden dependencies on time, randomness, or environment?
- Are there volatile functions or side effects?
- Does it depend on collection iteration order?
- Is parallel reduction associative and thread-safe?
- Are rounding and precision specified?
- Is execution reproducible for a given policy/schema version?
- Are input snapshots and metadata stored for replay?

## 11. Recording Decisions and Handling Exceptions

A design review does not need to force every system to be ordered, non-null, duplicate-free, or strictly deterministic. Sometimes any order is valid, `NULL` is a valid business state, duplicates must be kept, or a solver may return any optimal solution.

What is mandatory is stating the decision explicitly:

- **Assumption:** what is being assumed.
- **Contract:** the behavior the system guarantees.
- **Rationale:** the business or technical reason.
- **Evidence:** tests, constraints, schemas, or documents proving it.
- **Owner:** who is accountable when the assumption changes.
- **Migration impact:** how consumers or legacy data are affected.

Example:

~~~text
Assumption:
    Order result may contain multiple rows per customer.

Contract:
    One row represents one order; duplicate customer_id is valid.

Evidence:
    order_id is unique; repository integration test covers two orders
    for the same customer.

Migration impact:
    Consumers must not use customer_id as a unique row key.
~~~

Explicitly documenting assumptions lets future reviewers know whether a behavior is intentional or an accidental artifact of the implementation.

## 12. Design Review Process

A review session can follow this sequence:

1. Identify outputs and side effects observed by consumers.
2. List data sources and potentially missing data types.
3. Define identity and duplicate semantics.
4. Specify ordering contracts and tie-breakers.
5. List sources of nondeterminism such as clocks, randomness, external data, and parallelism.
6. Check whether the optimizer or runtime can reorder execution.
7. Define invariants that must hold across all transformations.
8. Design boundary-data tests and comparison tests.
9. Record decisions, owners, and versions.
10. Assess impact when schemas, engines, or policies change.

## 13. Common Review Mistakes

**Assuming source order or physical order.** SQL and declarative engines may pick different plans.

**Using `ORDER BY` on a non-unique key and assuming stability.** Tied rows can shift positions.

**Treating `NULL` as false or zero.** SQL has `UNKNOWN`, and domains may need to distinguish unknown states.

**Using `COALESCE` to mask every `NULL`.** It can turn "unknown" into "none".

**Using `DISTINCT` to fix a join.** It can mask wrong cardinality and drop valid duplicates.

**Using `equals`/`hashCode` misaligned with business identity.** Stream `distinct` or `Set` can merge distinct entities by mistake.

**Relying on solver order or `findAny`.** Multiple valid solutions does not mean the first one found is business-preferred.

**Running parallel pipelines with side effects.** Execution order and invocation counts can change.

**Comparing results as sets when multiplicity matters.** Tests can miss duplicate bugs.

**Not storing versions or input snapshots.** Historical decisions cannot be reproduced once policies or defaults change.

## 14. Viewing Through a Declarative Lens

Declarative programming allows the engine to choose execution strategies and optimizations based on a specification. For that freedom not to alter behavior consumers depend on, the specification must clarify what matters: ordering, missing values, multiplicity, and determinism.

SQL generally guarantees no order without `ORDER BY` and preserves duplicates under bag semantics. Java Stream has encounter order depending on source and operations; parallel execution does not guarantee side-effect order. Logic/constraints can yield multiple solutions and need objectives or tie-breakers if the application observes a specific solution. `NULL`, absent, and unbound variables are also distinct states depending on the model.

A good review does not try to force all technologies into identical semantics. It defines the semantics of each layer, documents the translation points between them, and tests the edge cases where implicit assumptions easily break.

## 15. Conclusion

Ordering, NULLs, duplicates, and determinism are part of the design contract, not details left to runtime discretion if results are observable. Specify ordering and tie-breakers when needed; distinguish NULL, absent, and unknown; define duplicates by identity; and identify sources that cause results to vary across runs.

When assumptions are written into contracts, backed by boundary tests, and stored alongside schema/policy versions, the engine is free to optimize anything that does not alter semantics. That is how you keep the benefits of declarative programming while still producing explainable, testable, and reproducible results.
