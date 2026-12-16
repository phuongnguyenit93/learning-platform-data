# Reading a Specification via Inputs, Conditions, and Output Properties

When receiving a requirement or a declarative description, the first step is not picking a SQL statement, writing a Java Stream pipeline, or designing an algorithm. We must read the description to identify **which data enters, which conditions determine the result, and which properties the result must satisfy**. These three parts form the framework for reading a verifiable specification.

A specification may be written in natural language, logical expressions, schemas, DSLs, queries, or configuration files. Regardless of form, we can analyze it along the same path: define the input domain, distinguish validity conditions from data-selection conditions, and express the mandatory properties of the output.

## 1. Three Layers of Information to Look For in a Specification

When reading a specification, mark these three layers of information.

### 1.1. Inputs and Value Domains

**Inputs** are the information an operation or engine receives to produce a result. A complete description needs to state:

- What components make up the input: an object, a list, an event stream, a set of relations, or a configuration?
- What is the type of each component: integer, decimal, string, timestamp, enum, set, or structured type?
- What value domains are permitted: can amounts be negative, can IDs be empty, do timestamps include timezones?
- Can values be missing or **NULL**? If so, what does that mean?
- Are there cross-field constraints, such as end time having to follow start time?
- Can data contain duplicates? If so, are duplicates treated as two events or a resent single event?

Do not list field names while omitting value domains. For instance, an **amount** field could be an integer in VND, a decimal in currency units, or a formatted string. Those three representations have different comparison, addition, and rounding rules.

Specifications must also clarify **units and time domains**. A UTC instant differs from a calendar date in a local timezone. A closed interval on both ends differs from a half-open interval. Omitting these details causes two implementations to behave differently at boundaries.

### 1.2. Conditions and the Role of Each Condition

The word "condition" can refer to several different things. When reading a specification, classify them rather than lumping everything into a single filter.

| Condition Type | Question to Answer | Example |
|---|---|---|
| Precondition | What must inputs satisfy before processing? | Interval start must precede interval end |
| Data constraint | What properties must every record satisfy? | Transaction ID is non-empty and unique |
| Selection condition | Which records participate in computing the result? | Include only settled transactions |
| Relational condition | How must records or objects relate? | Every order line item must reference an existing order |
| Output condition | Which properties must the result satisfy? | Each account appears only once |

Distinguishing condition types is crucial. If a record fails a selection condition, it may simply be excluded from the calculation. If a record violates a data constraint, the system may have to reject the entire input or raise a data error. These two treatments carry different meanings.

For example, "count only settled transactions" is a selection condition. "Each transaction must have a unique ID" is a data constraint. A pending transaction simply does not enter aggregation; two records sharing the same transaction ID may indicate corrupt input needing detection. One cannot assume every condition is handled by silently filtering records out.

### 1.3. Output Properties

Output is not just a list of columns to return. A specification can also prescribe:

- **Soundness:** every returned element satisfies required conditions.
- **Completeness:** every element or group that ought to be present appears.
- **Uniqueness:** a key or object does not appear multiple times unexpectedly.
- **Integrity:** relationships and invariants hold, such as detail sums equaling computed totals.
- **Determinism:** the same valid input produces the same result under defined semantics.
- **Ordering:** whether results must be sorted, and if so, what secondary tie-breaker criterion applies.
- **Precision:** how decimals, rounding, units, and allowable tolerances are defined.
- **Emptiness:** when no matching data exists, whether to return an empty list, `0`, **NULL**, or a distinct status.

A requirement stating merely "return matching transactions" is usually insufficient. We need to know whether duplicates are kept, whether ordering matters, and how empty results are represented.

## 2. Reading a Natural-Language Requirement into a Specification

Consider the following requirement:

> Within a time window, calculate the total amount of settled transactions per account. Return each account once, sorted descending by total amount.

This states the goal, yet several points need clarification before implementation:

- Which fields exist in the input?
- Does the time window include the end timestamp?
- Are refunded or reversed transactions counted?
- How are duplicate IDs handled?
- Do accounts with no matching transactions appear with a total of 0?
- How are two accounts with equal totals ordered?
- Can amounts span multiple currencies?

To obtain a deterministic specification, we agree on illustrative assumptions:

1. Input is a list of transactions; each transaction has ID, account ID, amount, currency, status, and occurrence timestamp.
2. Every transaction must have all fields present, unique transaction ID, positive amount, and currency VND.
3. A valid time window is half-open: from **from** (inclusive) to **to** (exclusive), with **from < to**.
4. Only transactions with status **SETTLED** and timestamp inside the window are counted.
5. Only accounts with at least one matching transaction appear in the result.
6. Totals are summed accurately in storage units; no intermediate rounding occurs during aggregation.
7. Results are sorted descending by total amount, then ascending by account ID.

These assumptions are part of the example. A real system may choose different rules, provided the choices are documented explicitly.

## 3. Modeling Inputs

We can describe the data domain with a table:

| Field | Illustrative Type | Condition |
|---|---|---|
| transactionId | String | Non-empty, unique within input |
| accountId | String | Non-empty |
| amount | Decimal | Greater than 0 |
| currency | Enum/String | Must be VND |
| status | Enum | Belongs to defined status domain |
| occurredAt | Instant | Valid timestamp value |
| from, to | Instant | Both present and from < to |

Here there are two groups of conditions. Conditions on each transaction define a valid record. Conditions on **from** and **to** define a valid query request. If any of these conditions fail, the specification must clarify whether the operation rejects the entire request, returns a structured error, or applies another policy.

Do not silently substitute missing data with default values if defaults alter meaning. For example, turning a missing timestamp into the current time could unexpectedly pull a transaction into the calculation window. Likewise, treating missing amounts as 0 can hide data corruption.

### 3.1. Valid Input Domain Differs from Selected Record Set

Let **I** be the input transaction list. A transaction can be structurally valid yet not selected for computation, such as one with status **PENDING**. Conversely, a transaction with status **SETTLED** missing an account ID can still render the entire input invalid.

Distinguish:

- **Valid input domain:** lists and parameters satisfying preconditions, data types, and data constraints.
- **Selected set:** records in valid input satisfying the business predicate used to compute results.

For this example, the selection predicate for transaction **t** is:

\[
P(t) \equiv
t.status = \text{SETTLED}
\land from \leq t.occurredAt < to
\]

Selected transaction set:

\[
F = \{t \in I \mid P(t)\}
\]

This notation is meaningful only after input conditions are validated. If **status** or **occurredAt** can be missing, the specification must define handling before applying the predicate.

## 4. Expressing Output Conditions

For each account ID **a** with at least one transaction in **F**, the total amount is:

\[
S(a) = \sum_{\substack{t \in F\\t.accountId = a}} t.amount
\]

The result is the set of account and total pairs:

\[
O = \{(a, S(a)) \mid
\exists t \in F: t.accountId = a\}
\]

From this expression, we derive properties to verify:

1. **Soundness:** every account in the result has at least one selected transaction.
2. **Completeness:** every account having selected transactions appears in the result.
3. **Accurate sum:** each account's total equals the sum of amounts of all selected transactions belonging to that account.
4. **Uniqueness:** each account ID appears exactly once.
5. **No spurious accounts:** accounts without selected transactions do not appear.
6. **Ordering:** descending by total amount; if equal, ascending by account ID.
7. **Emptiness:** if **F** is empty, the result is an empty list.

Soundness and completeness complement each other. Checking only soundness lets an implementation returning an empty list always pass "no invalid rows." Checking only completeness without soundness lets results include extra disallowed rows. A solid specification requires both sides.

### 4.1. Distinguishing Sets and Lists

The set expression **O** describes result membership without inherently specifying order. Meanwhile, the requirement "sorted descending by total amount" turns the result into an ordered list.

If two accounts share the same total amount, writing only "descending by total" leaves ordering underspecified. Adding ascending account ID as a secondary criterion establishes a total order, making results more stable across runs and engines.

If the business does not care about ordering, do not test incidental order produced by databases or data structures. If the business needs ordering, state it in the specification and enforce it explicitly.

### 4.2. Empty Results vs. Groups Summing to 0

These two cases are not identical:

- No transactions selected: the result is an empty list.
- Transactions selected whose group sum equals 0: that group can still appear if the data domain allows negative and positive amounts to offset.

In our example, every transaction has a positive amount, so the sum of any group with at least one transaction is positive. If business rules expand to support adjustments or negative refunds, revisit the value domain and derived properties.

Accounts without matching transactions cannot be synthesized solely from the transaction list. If requirements demand displaying all accounts with total 0 when there are no transactions, inputs must also include the account list or a source defining all accounts to display.

## 5. Translating Specifications into Declarative Expressions

Once inputs, conditions, and outputs are understood, choose a representation suited to the tool.

### 5.1. SQL

A query matching the illustrative specification:

~~~sql
SELECT
    account_id,
    SUM(amount) AS total_amount
FROM transactions
WHERE status = 'SETTLED'
  AND occurred_at >= :from
  AND occurred_at < :to
GROUP BY account_id
ORDER BY total_amount DESC, account_id ASC;
~~~

Reading the query via the specification:

- **WHERE** expresses the transaction selection predicate.
- **GROUP BY** forms one group per account having matching transactions.
- **SUM** computes the total within each group.
- **ORDER BY** implements output ordering, including the tie-breaker criterion.

This query assumes data already meets constraints on transaction ID, account, amount, and currency. If violating data must be detected, enforce that via schema constraints, input checks, or a dedicated validation step. **WHERE** does not replace all forms of data validation.

In SQL, **NULL** values can turn comparison expressions into **UNKNOWN**; such rows are not retained by **WHERE**. Hence, if **status** or **occurred_at** is missing, the query above drops those rows. The specification must decide whether that is an intentional filtering policy or corrupt data to report.

### 5.2. Java Stream

A pipeline can express the same selection condition and aggregation:

~~~java
Map<String, BigDecimal> totals = transactions.stream()
    .filter(t -> t.status() == Status.SETTLED)
    .filter(t -> !t.occurredAt().isBefore(from)
              && t.occurredAt().isBefore(to))
    .collect(Collectors.groupingBy(
        Transaction::accountId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Transaction::amount,
            BigDecimal::add
        )
    ));
~~~

This pipeline expresses filtering, grouping, and summing. It assumes inputs have already been validated and accessed values are non-**null**. Without that assumption, add validation steps and specify error reporting.

**Map** does not guarantee output ordering by total amount. When converting to a result list, sort descending by total and ascending by account ID as required by the contract. Avoid relying on iteration order of a **HashMap**.

These two expressions differ in syntax and execution mechanism yet must preserve identical semantics. A SQL query missing the time condition or a Stream pipeline missing sorting criteria fails to fully satisfy the specification, even if both produce plausible-looking data.

## 6. Checking Specifications with Concrete Cases

An effective way to read a specification is building small test cases and deriving expected results before writing code. The table below uses the agreed rules:

| Transaction | Account | Status | Timestamp | Amount |
|---|---|---|---|---:|
| T1 | A | SETTLED | 10:00 | 100 |
| T2 | A | PENDING | 10:30 | 500 |
| T3 | B | SETTLED | 11:00 | 250 |
| T4 | A | SETTLED | 12:00 | 50 |
| T5 | C | SETTLED | 13:00 | 900 |

Assuming timestamps share the same date and timezone, and the query window is from 10:00 to before 12:00:

- T1 is selected because status matches and timestamp at window start is inclusive.
- T2 is excluded because it is not settled.
- T3 is selected.
- T4 is excluded because timestamp equals **to** and the upper bound is exclusive.
- T5 is excluded because it falls outside the window.

Expected result:

| Order | Account | Total Amount |
|---:|---|---:|
| 1 | B | 250 |
| 2 | A | 100 |

This case tests status, time boundaries, grouping, and ordering. Other cases are still needed:

| Case | Expected Result or Behavior to Verify |
|---|---|
| Empty input list | Return empty list |
| No SETTLED transactions in window | Return empty list |
| Two accounts with equal totals | Sort ascending by account ID |
| Transaction exactly at `from` | Included |
| Transaction exactly at `to` | Excluded |
| Duplicate `transactionId` | Reject or report error per data contract |
| Missing `accountId` | Report invalid data per defined policy |
| `from >= to` | Reject query request |
| Currency other than VND | Reject or apply separately specified conversion rule |

Edge cases typically reveal far more ambiguities than ordinary examples. Checking values right at boundaries exposes confusion between less-than and less-than-or-equal, calendar dates and instants, or UTC and local timezones.

## 7. From Output Properties to Testing Strategy

Each property in the specification should lead to at least one verification check.

| Property | Suggested Verification Approach |
|---|---|
| Soundness | For each output row, confirm matching input data exists to form it |
| Completeness | Independently compute keys having matching records and compare with output keys |
| Accurate sum | Recompute totals independently from input data |
| Uniqueness | Check row count equals distinct key count |
| Ordering | Verify adjacent row pairs against stated comparator |
| Emptiness | Supply input with zero matching records |
| Determinism | Re-run with identical inputs and compare results per contract |

**Example-based testing** uses small datasets with known expected outputs. This suits verifying time boundaries, statuses, and missing-data handling.

**Property-based testing** checks assertions across many automatically generated datasets. For instance, adding a **PENDING** transaction without changing other transactions must not change any account's total.

**Metamorphic testing** helps when writing exact answers for large datasets is hard. Shuffling the input list order must leave final aggregated results unchanged if the specification does not depend on input order. Adding an out-of-window transaction must also leave results unchanged.

When comparing results between SQL and Java Stream, compare under the exact same contract: identical data domain, `NULL` handling, time rules, monetary calculation, and ordering. If the two sides use different assumptions, comparison will not tell which engine is wrong.

## 8. Questions That Expose Ambiguous Specifications

Before implementing, re-read the description and ask:

1. Can every input field and its type be listed precisely?
2. Are value domains, units, timezones, and missing-data possibilities clear?
3. Which conditions make the entire request invalid?
4. Which conditions merely select or exclude an individual record?
5. If duplicate data arrives, is it two events or a repeated submission?
6. Can every output condition be verified using concrete data or calculations?
7. Is the output a set, multiset, or ordered list?
8. When no results exist, what is the exact representation?
9. Are there rounding rules, tolerances, or precision requirements?
10. Are there side effects or state mutations during processing?

If two independent readers can arrive at two reasonable interpretations that yield different results, add examples or rules to lock down semantics. Never let critical business details depend on unannounced library or engine defaults.

## 9. Applying the Same Reading Framework to Other Declarative Forms

The three layers—inputs, conditions, and output properties—apply beyond data query problems:

- **SQL:** inputs are relations and parameters; conditions are filters, joins, groupings, and constraints; outputs are rows satisfying query semantics.
- **Java Stream:** inputs are element sources; conditions are filters and transformations; outputs are values or collections produced by terminal operations.
- **Logic and constraints:** inputs are variables, domains, and facts; conditions are predicates to satisfy; outputs are one or more valid solutions, or an infeasible status.
- **DSLs:** inputs are declarations in domain language; conditions are expressed via syntax, types, and domain rules; outputs are models, queries, plans, or actions defined by the DSL.
- **Desired state:** inputs are desired state alongside observed state; conditions describe target state and operational constraints; observable outputs are system states after reconciliation.

In each form, clarify what constitutes input data, validity conditions, selection or constraint rules, and result evaluation criteria. Once these parts are separated, we can read a specification independently of technology and translate it into an appropriate expression.

## 10. Conclusion

Reading a specification is the process of turning descriptions into clear statements about data, conditions, and results. Start from input domains and assumptions, distinguish preconditions from data constraints and selection conditions, and express outputs using properties such as soundness, completeness, uniqueness, integrity, determinism, and ordering when needed.

When every condition carries clear meaning and every output property is testable, the specification becomes common ground for implementing in SQL, Java Stream, logic/constraints, DSLs, or desired state. This allows comparing execution approaches under identical semantics, spotting ambiguous requirements early, and testing systems against what users genuinely need.
