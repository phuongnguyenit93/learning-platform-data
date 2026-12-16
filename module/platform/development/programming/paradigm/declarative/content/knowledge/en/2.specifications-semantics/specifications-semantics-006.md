# Complete, Incomplete, and Contradictory Requirements

Declarative programming starts by describing what we want the system to achieve: a set of records, a valid work schedule, a set of business rules, or a deployment state. The engine reads that description and then queries, transforms data, finds solutions, or reconciles the system. Therefore, result quality depends directly on specification quality. The engine may execute the written rules faithfully yet still produce results contrary to intent if the specification omits cases, uses ambiguous phrasing, or contains conditions that cannot be satisfied simultaneously.

We must distinguish three states. **Complete requirements** define all necessary behavior within the chosen scope. **Incomplete requirements** leave cases undecided or allow unintended interpretations. **Contradictory requirements** impose conditions that cannot hold simultaneously in a given situation. These three states require different actions: confirming scope and criteria, supplying missing decisions, or resolving conflicts before asking the engine to execute.

## 1. A Specification Is a Contract Between Intent and Engine

A declarative specification usually contains more than a single conditional expression. Depending on the problem, it may include:

- **Data domain:** which entities exist, data types, units of measure, value ranges, and relationships between them.
- **Validity conditions:** rules that must hold for every accepted result.
- **Desired outcome:** the dataset, state, or solution the system must produce.
- **Priority objectives:** criteria to optimize when multiple valid solutions exist, such as minimizing cost or balancing load.
- **Boundary and exception rules:** how to handle missing data, out-of-range values, errors, time, duplicates, and special cases.
- **Execution semantics:** how operators, ordering, undefined values, side effects, and update timing are interpreted.

For example, the sentence "assign employees to shifts" is insufficient to produce a usable schedule. We also need to know how many people each shift needs, which skills are required, whether one person can work two consecutive shifts, minimum rest duration, working-hour limits, and how to handle insufficient staffing.

A good specification is a verifiable contract. Authors, users, and the engine can all answer: which inputs are accepted, which results count as valid, which cases are rejected, and what the system must do when no result can be produced.

### Four Properties Not to Conflate

| Property | Question | Meaning |
|---|---|---|
| Complete | Are cases within scope specified? | Leaves no needed behavioral decisions unmade |
| Consistent | Do the rules conflict with each other? | Rules can be applied together without forcing a condition to be both true and false |
| Satisfiable | Does at least one result meet all mandatory conditions? | The engine can find a valid solution for a specific input |
| Deterministic | Does the specification prescribe a single result when needed? | Prevents multiple differing results from being unintentionally valid |

A specification can be consistent yet incomplete: for example, requiring employees to have sufficient skills without stating how to pick someone when multiple candidates qualify. A specification can also intentionally allow multiple solutions, such as a scheduling problem needing any valid schedule. In that case, unique determinism is not mandatory.

Satisfiability also depends on input data. A rule set may be generally consistent yet have no solution with today's data—for example, required shift headcount exceeding current total staff capacity. Hence, distinguish flaws in the rule set from specific situations unable to satisfy the rules.

## 2. When Is a Requirement Considered Complete?

No specification has to describe everything that could happen in the universe. "Complete" is always judged relative to agreed scope, users, and goals. A specification is complete enough when every case affecting required behavior has a rule or an explicit decision that the case is out of scope.

### Defining Inputs, Outputs, and Boundaries

State clearly:

1. Which objects participate, and what are the types, units, and domains of each attribute?
2. Which conditions must hold before processing?
3. Which data, solutions, or states must the system return?
4. If no solution exists or data is invalid, should the system report an error, skip, wait for input, or apply an approved fallback?
5. Which behaviors are out of scope and which component is responsible for handling them?

For example, the requirement "find orders eligible for express delivery" needs to define eligibility: paid orders or merely confirmed ones, which warehouses must hold stock, which addresses are served, whether delivery deadlines count business days or calendar days, and which timestamp is used to check inventory.

### Clarifying Edge Cases

The following questions often determine results yet are easily overlooked:

- Are values equal to the threshold accepted? Use `>` or `>=`?
- Do time intervals include the start and end timestamps?
- Which timezone is used? Do storage time and display time differ?
- What do empty values, `NULL`, missing fields, and default values mean?
- Are duplicate records allowed? If so, duplicates by which key?
- Does the result need a stable order? If two elements tie, what is the secondary criterion?
- If one step fails, are prior steps retained?

For instance, "orders from 500,000 VND get free shipping" is not fully clear. We need to determine whether the threshold applies to merchandise subtotal or post-discount total, whether service fees are included, and whether an order of exactly 500,000 VND qualifies. Without settling these, two teams may write two expressions that seem reasonable under their own interpretations yet return different results.

### Distinguishing Mandatory Conditions from Optimization Objectives

In declarative problems, not every desire is a mandatory condition.

- **Hard constraint:** violating it makes the result invalid. For example, an employee cannot cover two locations at the same time.
- **Soft constraint / objective:** the system tries to satisfy or optimize it, but can make trade-offs when not all can be achieved. For example, preferring to assign employees close to home.

If a requirement says "no shift may be understaffed" and "try to assign fairly," the first is usually a hard constraint, while the second is an optimization objective. Distinguishing the two tells the engine what must never be violated and what can be traded off.

When multiple objectives exist, define priority order or weighting rules. "Reduce cost and reduce time" is not enough to know whether a cheaper but slower plan is better. We can specify prioritizing cost first, or define an objective function combining both criteria with clear units and weights.

## 3. Incomplete Requirements: When a Specification Leaves Gaps

An incomplete requirement does not necessarily contain a false statement. The problem is that an important case remains undecided by the specification, allowing multiple different implementations to look reasonable.

### Example: Member Discount Policy

Suppose the initial requirement is:

> Members receive a 10% discount on orders from 500,000 VND.

Several decisions remain open:

- Does "member" mean active membership at order placement time or at checkout/payment time?
- Is order value calculated before or after other discount codes?
- Does an order of exactly 500,000 VND qualify?
- Does the discount apply to shipping fees, taxes, and already-discounted items?
- Can a customer apply multiple discount codes?
- If membership status or prices change between placement and payment, which timestamp does the system use?

Two implementation teams can produce different results without either violating the initial description. This is a sign that the specification is not precise enough.

We can turn the requirement into clearer rules:

```text
Eligibility:
  customer.membership_status = ACTIVE at checkout time

Threshold condition:
  merchandise_subtotal_after_item_discounts >= 500000 VND

Discount amount:
  discount = 10% * merchandise_subtotal_after_item_discounts

Limits:
  Does not apply to shipping fees and taxes.
  Does not stack with order-level promo codes.
```

This is still a draft; the product owner still needs to confirm timing rules, currency rounding, and handling of canceled or returned orders. Writing out missing fields turns vague questions into concrete decisions that can be discussed and tested.

### Gaps Often Hide in Data

SQL offers an obvious example of how missing data affects semantics. `NULL` is not synonymous with 0, empty string, or `false`. In SQL's three-valued logic, comparing with `NULL` usually yields `UNKNOWN`, not `TRUE` or `FALSE`.

```sql
SELECT order_id
FROM orders
WHERE payment_status = 'PAID';
```

The query returns only rows where the `WHERE` condition is `TRUE`. Rows with `payment_status IS NULL` are not returned. If the specification has not stated whether missing data means "unpaid," "unknown," or "corrupt data," developers should not guess and arbitrarily apply `COALESCE` to assign a default.

Similarly, in Java Stream:

```java
List<Order> eligible = orders.stream()
    .filter(order -> order.amount() >= threshold)
    .toList();
```

If `amount()` returns a boxed type that can be `null`, the expression can throw an error upon auto-unboxing. If missing data is allowed to exist, the specification must clarify: exclude that order from results, route it to an inspection list, or treat it as invalid data and reject the entire request.

Do not merge "no data," "unknown data," and "data equal to 0" into a single state if the business distinguishes them.

### Missing Rules Do Not Mean the Engine Malfunctioned

If a specification permits two results, the engine returning either of them may still conform to the contract. For example, a query without `ORDER BY` makes no commitment regarding result row order. If the application displays the first row as the "latest order" when the query specifies no chronological order, the bug lies in the application's assumption or specification, not in the database optimizer.

When discovering a gap, document the scenario, possible interpretations, the impact of each interpretation, and the decision owner. Introduce defaults only when the default is agreed upon and verifiable.

## 4. Contradictory Requirements: When All Conditions Cannot Be Satisfied

Contradictory requirements arise when two or more mandatory rules cannot both hold simultaneously within the same data scope or at the same time.

### Example of a Direct Contradiction

Suppose a task must start after 09:00 and simultaneously must start before 08:30:

```text
start_time >= 09:00
start_time <  08:30
```

No `start_time` value satisfies both conditions. A constraint solver can conclude the model is unsatisfiable (UNSAT). Adding compute resources will not make these two inequalities compatible.

Another example is requiring a single employee to be assigned to two overlapping shifts while a rule also forbids working two shifts simultaneously. If both shifts must be assigned to that person, the input data and constraints cannot be satisfied together.

### Contradictions Due to Phrasing or Scope

Not every pair of seemingly opposing statements is a logical contradiction. "The system must respond fast" and "the system must process complete data" can both be achieved if resources and architecture allow; they are simply unquantified requirements. "Retain data for 30 days" and "delete data after 7 days" conflict if applied to the same data type from the same reference point, but do not conflict if one rule refers to temporary logs and the other to transaction records.

Before concluding a conflict exists, check:

1. Do both requirements apply to the same object?
2. Are they in effect over the same time window and environment scope?
3. Is one requirement a soft objective while the other is a hard constraint?
4. Is there a priority rule or defined exception?
5. Does the conflict stem from specific input data or from the rule set itself?

### Hard Constraints vs. Soft Constraints Under Conflict

If two hard constraints conflict, the system has no right to silently drop one constraint to produce a plausible-looking result. Report no solution, list the involved conditions, and escalate the decision to the business owner.

If multiple soft objectives conflict, the engine can find a trade-off according to published policy. For example, a scheduler might prioritize covering all shifts first, then minimizing shift switches, and finally balancing hours worked. This priority order must be part of the specification, rather than letting the result depend on random details of the search algorithm.

For weighted objectives, check units and scales. An overly large or small weight can cause a criterion to be nearly ignored. With lexicographic priorities, the engine optimizes the highest-priority criterion first before considering the next.

### Diagnosing Conflicts

In logic or constraint systems, a useful technique is finding an **unsatisfiable core**: a small subset of conditions that is already sufficient to create a contradiction. Development teams can use this core to explain why no solution exists and ask stakeholders to review the exact rules involved.

Not every engine provides an unsatisfiable core. When unavailable, group constraints, disable groups in a test environment, or narrow input data to isolate conflicting conditions. This is strictly for diagnosis; never silently remove conditions from production specifications.

A solver timing out before finding a solution is not equivalent to UNSAT either. Distinguish at least three states: solution found (SAT), proven no solution exists (UNSAT), and inconclusive within time or resource limits (UNKNOWN/TIMEOUT). Accurate status reporting prevents users from mistaking "not yet found" for "does not exist."

## 5. Technology Semantics Can Expose Gaps

A specification only has meaning when we know the rules by which the engine interprets it. The same business sentence can be expressed in multiple technologies, yet each technology has its own conventions.

| Form | Semantic Points to Clarify | Risk If Omitted |
|---|---|---|
| SQL | `NULL`, comparisons, joins, duplicate records, transactions, and result order | Query drops rows, counts unexpectedly, or returns results in unguaranteed order |
| Java Stream | Encounter order, `null` handling, short-circuiting, parallelism, and side effects | Result depends on order, runtime errors, or different behavior under parallel execution |
| Logic/constraint | Variable domains, quantifiers, closed/open-world assumptions, hard/soft constraints, stopping criteria | Wrong conclusions about absent facts, infeasible models, or unfinished solves |
| DSL | Data types, operator precedence, default values, name scoping, and language version | Two places interpret the same expression differently |
| Desired state | Config ownership, reconciliation method, actual state, retries, and convergence | Controllers contend, state oscillates, or configuration cannot be reached |

### SQL: Ordering and Unknown Values

Relations in SQL have no default display order. If a requirement needs "newest first," the query must specify the sort column and a tie-breaker criterion for equal timestamps:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

Without `ORDER BY`, the application should not rely on the incidental order of an execution plan. Likewise, conditions involving `NULL` must be written explicitly with `IS NULL` or `IS NOT NULL` when checking for missing state.

### Java Stream: Ordering and Side Effects

Streams can run sequentially or in parallel. Side-effecting operations such as updating a shared variable inside `forEach` can create race conditions or order-dependent results when executed in parallel. If the specification requires stable order or each element to be written once, choose appropriate operations and structures, and avoid hiding side effects in `map` or `filter`.

```java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .sorted()
    .toList();
```

This pipeline expresses filtering, mapping, and sorting names. If the business needs to preserve order by order creation time, parameterless `sorted()` is insufficient; specify a comparator on `createdAt` and a rule for missing timestamps.

### Logic and Constraints: Absence of Facts

In some logic systems, undeclared facts can be treated as false under the closed-world assumption. In others, unknown facts remain undetermined under the open-world assumption. This interpretation directly impacts questions like "is the customer blocked?" if no block record is found.

The specification must clarify where data comes from, whether the source is complete, and whether absence carries negative meaning. One cannot infer that "no evidence found" always equates to "the opposite is proven."

### DSLs and Desired State: Defaults and Ownership

A DSL may permit default values, configuration inheritance, or environment overrides. Without defining precedence order, two teams may read the same config file yet infer different final values.

In the desired-state model, a controller continuously reconciles actual state against desired state and performs adjustments. If two controllers manage the same field or two configurations demand conflicting values, the system can oscillate by overwriting back and forth. Clarify who owns each slice of state, how configs merge, and what counts as converged.

## 6. Process for Turning Requirements into Verifiable Specifications

A practical process can follow these steps:

### Step 1: Rewrite Requirements as Verifiable Statements

Replace "the system must be fast" with measurable targets, such as "95% of search requests complete within 300 ms at 500 requests/second." Replace "do not over-assign" with hour or shift limits over a period. Quantify words like fast, reasonable, recent, frequent, and preferred.

### Step 2: List Conditions, Data Domains, and Assumptions

Record entities, attributes, data types, units, value domains, data sources, and completeness assumptions. Separate mandatory conditions from optimization objectives. If defaults exist, record who approved them and when they apply.

### Step 3: Build Decision Tables for Edge Cases

Example for discount threshold:

| Membership Status | Eligible Amount | Result |
|---|---:|---|
| ACTIVE | Less than 500,000 VND | No discount |
| ACTIVE | Equal to 500,000 VND | 10% discount on defined base (condition uses `>=`) |
| ACTIVE | Greater than 500,000 VND | 10% discount on defined base |
| INACTIVE | Any | No discount |
| NULL/unknown | Any | Reject or route to exception handling per agreed policy |

This table forces the author to decide behavior for easily forgotten cases. If a row lacks an outcome, that is a gap to resolve before implementation.

### Step 4: Check Consistency and Satisfiability

Review rules sharing the same scope, units, and timestamps. For constraint models, run satisfiability checks on representative datasets. For SQL or DSLs, check whether conditions exclude all valid data or create unreachable branches. For desired state, verify whether controllers own overlapping fields.

### Step 5: Convert Rules into Tests

Each critical rule needs at least one positive example, one negative example, and boundary cases. Add tests for `NULL`, threshold-equal values, time intervals, duplicate data, and no-solution cases. For rules expressible as properties, use property-based testing to generate many inputs and verify invariants.

For instance, if a rule states total discount cannot be negative, a test property is that for every valid cart, `discount >= 0`. If a rule states an employee cannot be double-booked, every pair of shifts assigned to the same employee must be disjoint.

### Step 6: Measure the Engine and Check Side Effects

Only after results match the specification should engine execution be evaluated: inspect SQL query plans, Stream pipeline cost, constraint solve time, or controller convergence latency. Check transactions, retries, idempotency, and side effects. A fast plan does not prove a specification is right; a passing test does not prove requirements are complete.

## 7. How to Respond When Issues Are Found

| Finding | Appropriate Action | What to Avoid |
|---|---|---|
| Incomplete requirement | Surface the unspecified case, present interpretations, and ask the authorized stakeholder to decide | Picking a business default yourself and treating it as the requirement |
| Ambiguous requirement | Rewrite using explicit conditions, units, timestamps, and concrete examples | Rewording while leaving multiple interpretations open |
| Contradictory requirement | Identify scope, isolate conflicting rules, request priority decision or condition fix | Silently dropping a hard constraint |
| No solution for current data | Clearly report data and constraints causing infeasibility; suggest additional inputs if appropriate | Relaxing rules without approval |
| Engine inconclusive | Report timeout/unknown status and encountered limits; review resources or model | Calling a timeout UNSAT or claiming no solution exists |
| Correct result but slow | Profile and optimize execution plan while preserving semantics | Altering conditions for speed without assessing business impact |

When changing a specification, version it and record the rationale. A tiny change like switching `>` to `>=` can affect invoices, reports, and historical data. Critical systems should maintain golden examples or regression test suites to compare behavior across versions.

## 8. Common Misconceptions

**"Longer specifications are more complete."** Not necessarily. A long document failing to define units, timestamps, or edge cases can still be incomplete. Completeness is judged by ability to decide behavior, not page count.

**"If the engine runs successfully, the requirement is right."** False. The engine can flawlessly execute a wrong or incomplete specification. Technical success only means the engine processed the expression according to its semantics.

**"No data means the condition is false."** Not always. SQL has `NULL` and three-valued logic; some logic systems use the open-world assumption. Define the meaning of absence and unknown data.

**"Soft objectives can replace hard constraints."** False without a priority policy. An optimizer can trade off soft objectives, but must never arbitrarily violate mandatory conditions.

**"No solution found means definitely infeasible."** False. The solver may have run out of time or resources before concluding. Distinguish SAT, UNSAT, and UNKNOWN/TIMEOUT.

**"Full test coverage proves the specification is complete."** False. Tests only cover scenarios thought of and encoded in the suite. Decision tables, business reviews, and assumption analysis remain necessary to catch overlooked cases.

## 9. Self-Check Questions

1. Before writing SQL or a DSL, which decisions are missing from "members receive a 10% discount on orders from 500,000 VND"?
2. Why can a SQL query return results conforming to SQL semantics yet violate expectations of a screen showing "latest orders"?
3. Distinguish an incomplete specification from a contradictory specification using an example for each.
4. In a scheduling problem, how should the condition "no overlapping shifts" and the objective "minimize shift changes" be modeled differently?
5. A solver reports a timeout. What information is needed to distinguish a timeout from concluding no solution exists?
6. Why must the meanings of `NULL`, absent facts, and default values be defined before implementing rules?

Treat the specification as a contract the engine must obey. Before optimizing how it runs, ensure the contract describes the right scope, leaves no critical behavior open, and does not demand things that cannot happen simultaneously.
