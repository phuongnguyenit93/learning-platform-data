# Missing Values, Null, and Two- or Three-Valued Logic

## 1. Why Do Missing Values Change the Meaning of Conditions?

In many problems, data does not always have every value populated. A customer may not have provided a birth date; a sensor may lose connection; a JSON field may be absent; a transaction may not yet have a determined status. In those cases, a system must distinguish what is known true, what is confirmed false, and what is unknown.

The issue becomes clear when writing conditions. Given a known numeric value, `age >= 18` evaluates to either true or false. If `age` has no value, we cannot conclude whether the expression is true or false from the available information alone. SQL models this situation using three-valued logic, where a condition can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`.

To design reliable declarative specifications, you must understand four concepts that are frequently conflated: a missing field, a `NULL` value, the logical outcome `UNKNOWN`, and a default value. They may relate, yet they are not synonymous.

## 2. Distinguishing Missing, Null, Unknown, and Default

### Missing Field

A missing field means the input structure does not supply that property at all. For example, a JSON object without a `birthDate` key:

```json
{
  "customerId": "C-104",
  "name": "An"
}
```

We know only that the data source did not send this field. We cannot automatically infer whether the customer lacks a birth date, their birth date is unknown, or they chose not to disclose it. Its meaning depends on the data contract.

### Null Value

`null` is a sentinel value defined by a format or system. For example:

```json
{
  "customerId": "C-104",
  "name": "An",
  "birthDate": null
}
```

Here the `birthDate` property is present and carries the value `null`. The contract may define `null` to mean unknown, inapplicable, or cleared. Without a clear definition, different components may interpret it differently.

In an SQL relational table, the schema specifies which columns exist. A row may contain `NULL` in a nullable column. The notion of a "missing column" usually arises at ingestion boundaries like JSON, CSV, or APIs; the ingestion layer may reject missing fields, assign defaults, or convert them into SQL `NULL`.

### UNKNOWN Is a Logical Outcome

`UNKNOWN` is not necessarily a data value stored in a column. It is a truth state arising when a condition cannot be determined true or false from available information.

For example, in SQL:

```sql
NULL = 10       -- UNKNOWN
NULL = NULL     -- UNKNOWN
NULL > 0        -- UNKNOWN
```

A `NULL` in a column can cause a comparison to produce `UNKNOWN`. Yet not every `null` has to mean "unknown": a column might use `null` to represent "not applicable." In such cases, the business meaning of `null` must be specified separately.

### Default Value

A default value is a value assigned by the system when input is missing or the user omits a value, according to a defined rule. For instance, an API may assign `pageSize = 20` if `pageSize` is omitted.

A default value is a concrete value, not an unknown state. When a system replaces `null` with 0, an empty string, or today's date, it has made a business decision. That can be reasonable, provided it is intentional and documented in the contract.

### Comparison Table

| State | What the System Knows | Example | Question to Clarify |
| --- | --- | --- | --- |
| Missing | Field was not sent | JSON without `birthDate` | Ignore, reject, or apply default? |
| Null | Field is present with `null` | `birthDate: null` | Does null mean unknown, inapplicable, or cleared? |
| Unknown | Truth value of condition cannot be determined | `birthDate < today` when birthDate is null | Is more data required to conclude? |
| Default | System assigned a concrete value | `pageSize = 20` | Under which cases is the default applied? |

## 3. Two-Valued Logic

In classical two-valued logic, every proposition has one of two states:

- `TRUE`: the proposition is true.
- `FALSE`: the proposition is false.

Negation, conjunction, and disjunction are defined by truth tables:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |

| A | B | A OR B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

The two-valued model fits when every condition can always be determined true or false. For example, a required Boolean variable validated at the data boundary can use two-valued logic inside business rules.

In programming languages, a `boolean` type typically holds only `true` and `false`. If data may be missing, the program must represent that state explicitly—such as `Optional<Boolean>`, `Maybe<Boolean>`, or a three-state enum. Automatically turning missing into `false` adopts the policy "no information means false," which is wrong for many business domains.

## 4. Three-Valued Logic

SQL extends conditional logic to handle `null` with three states:

- `TRUE`: the condition is determined true.
- `FALSE`: the condition is determined false.
- `UNKNOWN`: neither true nor false can be concluded.

When an operand is `NULL`, ordinary comparisons typically return `UNKNOWN`. For example, `salary > 50000` is unknown if `salary` is null. `UNKNOWN` is not the same as `FALSE`: it signifies insufficient information to conclude.

### Truth Table of NOT

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Negating something unknown remains unknown. If we do not know whether someone is of legal age, negating "the person is of legal age" still does not tell us they are underage.

### Truth Table of AND

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| TRUE | UNKNOWN | UNKNOWN |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE |
| UNKNOWN | TRUE | UNKNOWN |
| UNKNOWN | FALSE | FALSE |
| UNKNOWN | UNKNOWN | UNKNOWN |

A conjunction is false whenever at least one side is definitely false. Hence `FALSE AND UNKNOWN` evaluates to `FALSE`: even without knowing the second side, the combined condition cannot be true.

### Truth Table of OR

| A | B | A OR B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| TRUE | UNKNOWN | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | UNKNOWN |
| UNKNOWN | TRUE | TRUE |
| UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN |

A disjunction is true whenever at least one side is definitely true. Thus `TRUE OR UNKNOWN` still evaluates to `TRUE`.

## 5. How Does SQL Handle UNKNOWN in WHERE and HAVING?

In SQL, a `WHERE` clause keeps rows only when the predicate evaluates to `TRUE`. Rows evaluating to `FALSE` or `UNKNOWN` are both discarded.

Suppose table `employees` contains:

| employee_id | salary |
| --- | ---: |
| 1 | 60000 |
| 2 | 40000 |
| 3 | NULL |

Query:

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000;
```

The result contains only employee 1. For employee 2, the expression is false. For employee 3, the expression is unknown and thus not selected.

The same applies to `HAVING`: only groups whose `HAVING` predicate evaluates to `TRUE` are retained. A group whose aggregate or condition depends on null may be dropped because of `UNKNOWN`.

Key takeaway: being excluded from `WHERE` results does not mean the data was proven false. It may simply lack enough information to determine the condition.

## 6. Checking for NULL Must Use IS NULL

A common mistake is comparing null with the equality operator:

```sql
-- Does not check null as intended:
WHERE manager_id = NULL

-- Correct way:
WHERE manager_id IS NULL

-- Check non-null value:
WHERE manager_id IS NOT NULL
```

Because `NULL = NULL` yields `UNKNOWN`, `manager_id = NULL` never becomes true on null rows. `IS NULL` and `IS NOT NULL` are specialized predicates returning true or false.

When comparing two values while treating two nulls as equal, some DBMSs support `IS NOT DISTINCT FROM` and `IS DISTINCT FROM`. This is standard SQL syntax supported by many DBMSs; some systems use dialect-specific operators such as `<=>`. Check your SQL dialect.

## 7. The NOT IN Trap When a Subset Contains NULL

`NOT IN` can produce surprising results when the list or subquery contains null.

For example:

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

If the subquery returns a `NULL` and no value matches the current `customer_id`, the `NOT IN` check can become `UNKNOWN`. That row is dropped by `WHERE`, even though the customer matches none of the known blocked IDs.

A generally safer phrasing is `NOT EXISTS`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

`NOT EXISTS` asks whether any row satisfies the correlated condition. A null value in a row of the blocked table does not automatically turn the entire check into `UNKNOWN`. However, decide separately how to handle a null `c.customer_id`: comparisons against it are never true, so `NOT EXISTS` can return true. If customers missing an ID should be excluded, add `c.customer_id IS NOT NULL`.

## 8. NULL in JOIN, GROUP BY, and Aggregate Functions

### JOIN

Join conditions pair rows only when the `ON` predicate evaluates to `TRUE`. If comparing join keys produces `UNKNOWN` due to null, the two rows are not considered a match.

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
  ON o.customer_id = c.customer_id;
```

With `LEFT JOIN`, an order without a matching customer still appears; columns from `customers` are filled with `NULL`. Null in this output can mean "no matching row found," distinct from a `NULL` already stored in the customer name column of a matched row. If the application needs to tell them apart, project the right-side identifier key as well to check whether a match occurred.

### GROUP BY and DISTINCT

In SQL, rows with null in the same combination of grouping columns are normally gathered into a single group. Likewise, `DISTINCT` eliminates duplicates under SQL comparison rules where nulls are treated as indistinguishable for deduplication. This differs from `NULL = NULL`, which evaluates to `UNKNOWN`.

In other words, null handling depends on the operation type. You cannot take the rule of the `=` operator and deduce the behavior of `GROUP BY`, `DISTINCT`, or null-checking predicates.

### COUNT, SUM, AVG, MIN, and MAX

SQL aggregate functions generally ignore null values in their input expressions:

- `COUNT(*)` counts all rows.
- `COUNT(column)` counts rows where `column` is non-null.
- `SUM(column)`, `AVG(column)`, `MIN(column)`, and `MAX(column)` ignore null values in that column.
- When there are no non-null values to aggregate, `SUM`, `AVG`, `MIN`, and `MAX` normally return null; `COUNT` returns 0.

For example:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(bonus) AS known_bonus_count,
    SUM(bonus) AS total_bonus
FROM employees;
```

`row_count` counts rows with null bonus as well. `known_bonus_count` counts only rows with a known bonus. `total_bonus` sums non-null bonuses. If the business treats unknown bonuses as 0, `COALESCE` can be used, provided you confirm that rule is right.

## 9. COALESCE and the Risk of Turning UNKNOWN into a Concrete Value

`COALESCE(a, b, ...)` returns the first non-null argument. It is commonly used to supply fallback values:

```sql
SELECT COALESCE(bonus, 0) AS bonus_for_report
FROM employees;
```

This expression helps when a report must display 0 for null bonuses. Yet if null means "unconfirmed," turning it into 0 can mislead readers into thinking zero bonus was confirmed.

Before using `COALESCE`, answer:

1. Which business state does null represent?
2. Does the replacement value preserve meaning or discard information?
3. Should an `is_known` flag or source state be preserved alongside it?
4. Is the replacement value only for display, or will it participate in calculations and decisions?

One option is keeping both value and state:

```sql
SELECT
    bonus,
    CASE WHEN bonus IS NULL THEN 'UNKNOWN' ELSE 'KNOWN' END AS bonus_state
FROM employees;
```

That way, the presentation layer can format appropriately while the business layer still distinguishes a confirmed zero from unknown data.

## 10. Missing Values in JSON, APIs, and Configuration

JSON clearly distinguishes an absent key from a key with value `null`:

```json
{}
```

```json
{"region": null}
```

In APIs, the two forms can carry different meanings:

- Omitting `region`: no change requested for this field.
- Sending `region: null`: request to clear the value or set an unknown state, depending on the contract.
- Sending `region: "north"`: set a specific value.

Especially in partial-update APIs (`PATCH`), an omitted field is often interpreted as keeping the existing value, whereas `null` may mean clearing it. However, that is an API convention, not a universal rule automatically applying to every endpoint.

For desired-state configuration, clarify whether an omitted field uses a default or retains current state. If a controller treats missing and `null` identically, users may be unable to clear a field or may inadvertently overwrite configuration. Schemas and API docs must state this rule explicitly.

## 11. Three States in Functional Programming and Application Languages

Conventional programming languages have two-valued Booleans. To model unknown information, wrap it in an outer type:

```java
Optional<Boolean> approval = Optional.empty();
```

`Optional.empty()` represents the absence of a Boolean result. When present, it is `true` or `false`. This preserves the distinction between "unknown" and "confirmed false," though conversion rules to SQL or JSON must be defined clearly.

In some problems, an explicit enum is better:

```java
enum ApprovalStatus {
    APPROVED,
    REJECTED,
    PENDING_REVIEW
}
```

This enum avoids using `null` to conflate pending review with rejection. When more states or payloads exist, a sealed type or algebraic data type can attach extra data to each case.

Do not coerce every `UNKNOWN` into `false` just to fit a `boolean`. If the domain includes an unknown state, keep that state in the model until a clear resolution rule applies.

## 12. Two/Three-Valued Logic in Logic Programming and Knowledge Bases

In logic systems, distinguish **absence of a fact** from **presence of a fact asserting the opposite**. A system may adopt the closed-world assumption: anything unprovable from the knowledge base is treated as false within the defined scope. Another system may adopt the open-world assumption: lacking a fact is insufficient to conclude falsehood.

For example, if the knowledge base lacks `eligible(mai)`:

- Under closed-world: treat Mai as ineligible in the current dataset.
- Under open-world: treat Mai's eligibility status as unknown.

This is a semantic choice, not merely a syntactic difference. In systems receiving data from multiple sources or delayed synchronization, open-world may fit better. In a table considered complete for a specific scope and point in time, closed-world may make sense.

Some languages and knowledge systems offer other many-valued logics to express unknown, inconsistent, or undefined. Do not assume every logic system uses SQL's exact truth tables; consult the specific engine's semantics.

## 13. Constraints: Deciding Whether Null Can Participate in Solutions

In constraint modeling, variables usually have explicit value domains. If an attribute may be missing, decide how to represent it before writing constraints:

- Exclude the missing state from the domain and require complete inputs.
- Use a presence Boolean variable indicating whether a value exists.
- Use a state variable with cases like `KNOWN`, `UNKNOWN`, `NOT_APPLICABLE`.
- Enforce a constraint only when the presence or state variable permits.

For instance, a scheduling problem with an unknown duration cannot silently assume duration equals 0. You can model `has_duration` and apply timing constraints only when `has_duration = true`; or reject the input because duration is required. Which choice is right depends on the domain.

Solvers generally require each constraint to be interpreted under the solver's deterministic semantics. Do not carry SQL's `UNKNOWN` straight into a solver without defining the mapping. If skipping a constraint when data is missing, verify that doing so does not make an invalid solution spuriously valid.

## 14. When to Use Two-Valued, Three-Valued, or Explicit States?

| Model | Use When | Watch Out For |
| --- | --- | --- |
| Two-valued Boolean | All conditions are determined and required inputs are validated | Do not silently coerce missing to false without a rule |
| Three-valued logic | Evaluations may lack information, as in SQL with `NULL` | Understand how `UNKNOWN` propagates through `NOT`/`AND`/`OR` and filters |
| Explicit states (enum/Option) | Business domain distinguishes multiple kinds of "no value" | Design clear conversions across API, storage, and logic |

An effective design pattern is using explicit states at business boundaries, then converting to two-valued Booleans once all necessary data is verified. If unknownness must persist across computations, choose types or logic that intentionally support it.

## 15. Testing and Verifying Missing-Data Cases

Null-handling specifications must be tested across many scenarios, not just complete data. Use the following check table:

| Scenario | What to Verify |
| --- | --- |
| Omitted field | Is it rejected, defaulted, or left unchanged? |
| Field set to null | Is null interpreted per contract? |
| Value of 0 or empty string | Is it confused with null/missing? |
| Comparison with null | Are `IS NULL` or equivalent predicates used? |
| `NOT IN` with null | Could results turn `UNKNOWN` unexpectedly? |
| `JOIN` with null keys | Are unmatched rows and outer-join nulls interpreted properly? |
| `COUNT(*)` vs. `COUNT(column)` | Do counts match business definitions? |
| `COALESCE` | Does replacing null erase unknown state? |
| Late-arriving data | Is unknown state updated when data arrives? |

Property tests can verify invariants—for example, if a field is required, no input lacking it is accepted; if null denotes unknown, outputs never report it as a confirmed fact. Integration tests should confirm the same state is interpreted consistently across JSON, APIs, application layers, and the database.

When changing engines or schemas, re-run null-related tests, as DBMSs may differ on details such as null-safe comparison syntax, `UNIQUE` constraints, or connector behavior.

## 16. Process for Designing Nullable Fields

When introducing a field that may lack a value, follow these steps:

1. Determine whether the field is required and at which lifecycle stage.
2. Distinguish an omitted field from a field sent as `null`.
3. Document the business meaning of `null`: unknown, inapplicable, hidden, uncomputed, or cleared.
4. Define default values and when defaults apply.
5. Specify how comparisons, filters, joins, grouping, and aggregations handle that state.
6. Choose Boolean, three-valued logic, or enum/Option for application logic.
7. Test missing/null/known states and conversions across system boundaries.
8. Monitor missing-value rates and detect anomalous shifts from data sources.

## Conclusion

Missing describes an unprovided field; `null` is a system-defined data marker; `unknown` is a logical outcome when no conclusion can be drawn; default is a concrete value assigned by a rule. Two-valued logic has only true and false, while SQL adds unknown to handle evaluations involving `NULL`.

Good design preserves the business meaning of missing data. Specify handling rules explicitly at inputs, expressions, queries, rules, constraints, and APIs; avoid automatically equating unknown with false or null with 0. When states are modeled transparently and tested across layers, declarative specifications yield consistent, explainable results.
