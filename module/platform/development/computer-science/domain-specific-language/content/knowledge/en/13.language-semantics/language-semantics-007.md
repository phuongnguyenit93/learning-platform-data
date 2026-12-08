# Determinism

In the semantics of a Domain-Specific Language (DSL), **determinism** describes the property that a program produces the same result when evaluated multiple times with the same inputs and the same initial state under the same defined execution conditions. A DSL with deterministic semantics helps users predict behavior, reproduce bugs, test outcomes, and explain why a rule was applied.

For example, if a DSL describes a shipping-fee policy and the inputs include the same address, weight, service type, and rate table, users naturally expect the calculated fee not to vary across runs. If the result depends on the iteration order of an unordered collection, the system clock, an external service, or a race between threads, the same program can produce different results.

Determinism is not merely a property of a single function or calculation. It spans the entire DSL semantics: rule selection, evaluation order, conflict resolution, execution scheduling, external data, side effects, errors, and concurrent operations. Therefore, when designing a DSL, specify clearly which inputs are considered identical, which outcomes are considered observable, and which sources of variation are permitted.

## 1. What Is Determinism?

A program is deterministic if the same complete input configuration leads to the same behavior under the chosen observation criteria. The input configuration consists of more than directly passed parameters. It may include:

- Domain data and state at start time.
- The version of the DSL program, domain model, and policy used.
- Environment configuration and execution parameters.
- Clock value, time zone, and locale if used by the program.
- State or snapshot of external systems.
- Random number generator seed if randomness is used.
- Input events and their prescribed ordering.

If these factors are not pinned or included in the input model, two runs may not actually share the same initial conditions even if the DSL text is identical.

### Simple Example

Consider the DSL expression:

~~~text
shippingFee = weightKg * ratePerKg;
~~~

If `weightKg` and `ratePerKg` are two determined numeric values, multiplication has clear rules and no external state dependencies, so the result will be deterministic.

Conversely:

~~~text
shippingFee = weightKg * currentRate();
~~~

If `currentRate()` queries a rate table that can change between two calls, the same `weightKg` can yield different fees. The expression becomes deterministic only when the rate table is pinned by a snapshot, version, or explicit input.

### Same Source Code Does Not Guarantee Same Inputs

Two runs of the same DSL file do not guarantee identical results if environment state differs. For example, the policy:

~~~text
if currentTime() < promotion.endsAt then applyDiscount;
~~~

can produce different outcomes at different times. If the current time is supplied as an explicit input, the same timestamp produces consistent outcomes. If the DSL reads the system clock directly, time becomes an external source of variation.

## 2. Formal Definition

A DSL program can be modeled by an initial state and an evaluation relation. Let `P` be the program, `S` be the initial state, and `E` be the execution environment. The observable outcome is denoted `O`.

~~~text
evaluate(P, S, E) = O
~~~

Semantics is deterministic if for the same `P`, `S`, and `E`, there is only one observable outcome:

~~~text
evaluate(P, S, E) = O1
evaluate(P, S, E) = O2
therefore O1 = O2
~~~

In operational semantics, this can be expressed via the state-transition relation. If a configuration `C` can transition to `C1` and also to `C2` under the same conditions, the transition relation is deterministic when the two resulting states are effectively identical:

~~~text
C -> C1  and  C -> C2  implies  C1 = C2
~~~

This is a simple expression of single-step evaluation determinism. For multi-step systems, one must consider the entire transition sequence or final outcome.

### What Counts as Observable Outcomes?

Depending on the DSL's goals, outcomes are not limited to return values. They may include:

- Generated values or data.
- Post-execution domain state.
- Emitted events and their emission order.
- Service calls or external side effects.
- Errors, exceptions, rejection codes, and failure timing.
- Audit logs or business-significant trace records.
- Whether the program terminates or keeps running.

For example, two runs might produce the same final state `OrderStatus.CONFIRMED`, yet the first emits `PaymentCaptured` before `OrderConfirmed` while the second emits them in reverse order. If downstream integrations observe event ordering, the two runs are not behaviorally equivalent.

Thus, the DSL specification must clarify whether determinism is evaluated at the level of final values, final state, the entire event trace, or another observation set.

## 3. Determinism Across DSL Layers

Determinism can be examined across multiple layers. Determinism at one layer does not automatically guarantee determinism across the whole system.

| Layer | Determinism Question | Example Sources of Variance |
|---|---|---|
| Syntax | Is a given text parsed into a unique structure? | Ambiguous grammar, unclear operator precedence. |
| Name and type resolution | Does a name or expression bind to the same declaration and type? | Multiple declarations with the same name, conflicting imports, module load-order dependence. |
| Static semantics | Does checking the same program yield the same conclusion? | Unstable check rule sets or dependence on environment data. |
| Evaluation semantics | Does the same state pick the same next step or rule? | Multiple matching rules without a priority policy. |
| Execution | Does the program produce the same state and side effects? | Race conditions, external data, time, retries. |
| Code generation | Does the same model produce the same code or configuration? | Unstable map iteration order, auto-generated timestamps, random IDs. |
| Deployment | Do different runtime environments exhibit the same behavior? | Differing runtime versions, locales, time zones, arithmetic, or libraries. |

A deterministic parser can produce the exact same AST, yet the interpreter can still be non-deterministic if the execution schedule of parallel tasks is unspecified. Conversely, a runtime can deterministically handle an AST derived from multiple concrete spellings if those spellings normalize to the same model.

## 4. Distinguishing Determinism from Related Concepts

### Determinism vs. Predictability

**Determinism** is a property concerning how many outcomes or behaviors are permitted under identical conditions. **Predictability** is the degree to which users can understand and anticipate that behavior.

A program can be deterministic yet hard to predict if its rules are complex or involve hidden steps. Conversely, users may find a system predictable because it usually behaves familiarly, yet the system remains non-deterministic if concurrency allows multiple valid outcomes.

### Determinism vs. Reproducibility

**Reproducibility** is the ability to re-run a computation or workflow under identical conditions and obtain equivalent results. Determinism supports reproducibility, but practical reproducibility also requires recording exact versions, data, configuration, seeds, and environmental dependencies.

For example, a randomized program can be reproduced if the seed and random-number algorithm are pinned. The program itself intentionally uses randomness; the complete input includes the seed.

### Determinism vs. Idempotency

**Idempotency** means applying an operation multiple times has the same effect as applying it once:

~~~text
f(f(x)) = f(x)
~~~

Idempotency is not synonymous with determinism. An operation can be deterministic yet not idempotent, such as incrementing a counter by one. An idempotent operation can still depend on external state if effect computation is not pinned.

### Determinism vs. Purity

A *pure function* typically produces the same result for the same arguments and causes no observable side effects. Purity is a powerful building block for deterministic components. However, a program composed of pure functions can still be non-deterministic if the system chooses evaluation order or combines results in an unstable way.

### Determinism vs. Concurrency

*Concurrency* means multiple tasks can make progress in overlapping or interleaved fashion. Concurrency does not inherently cause non-determinism. A concurrent model can be deterministic if schedules, communication ordering, or conflict-resolution rules are defined. Problems arise when multiple valid schedules can produce different observable outcomes.

## 5. Syntactic and Grammatical Determinism

Before discussing runtime behavior, ensure a program is interpreted as a unique syntactic structure. An ambiguous grammar can allow an input string to have multiple parse trees.

Example:

~~~text
a + b * c
~~~

If the grammar does not specify precedence, the expression could be interpreted as:

~~~text
Add(a, Multiply(b, c))
~~~

or:

~~~text
Multiply(Add(a, b), c)
~~~

The two trees can produce different results. The DSL must define operator precedence, associativity, or require parentheses.

### Specifying Precedence and Associativity

A rule table can specify:

| Operator Group | Example | Relative Precedence | Common Associativity |
|---|---|---:|---|
| Multiplication/division | `*`, `/` | High | Left |
| Addition/subtraction | `+`, `-` | Medium | Left |
| Comparison | `>`, `==`, `<=` | Lower than arithmetic | Usually non-associative or chaining restricted |
| AND | `and` | Lower than comparison | Left or per DSL logic rules |
| OR | `or` | Lower than AND | Left or per DSL logic rules |

Exact rules depend on the DSL. What matters is that the same string always yields the same abstract structure. If the DSL uses a parser with alternatives or context-sensitive syntax, those choices must also be resolved by explicit rules.

### Deterministic Name Resolution

If an identifier can refer to multiple declarations, the DSL must specify scope, shadowing, import, and precedence rules. For example, if both the current module and an imported module declare `Order`, define either a conflict error or namespace qualification syntax.

Name resolution results should not depend on the accidental order in which modules are loaded. If import order carries meaning, specify it explicitly; otherwise, build the declaration set in a load-order-independent manner.

## 6. Determinism in Evaluation Order

A DSL must specify the evaluation order of expressions, conditions, and actions. Otherwise, the same program may execute in multiple valid orders.

### Sequential Evaluation

Example:

~~~text
step validateOrder;
step reserveInventory;
step createShipment;
~~~

If the DSL specifies that steps run in textual order, the order is clear. If the DSL lets the runtime schedule steps based on dependencies, define how order is selected when multiple steps become ready simultaneously.

### Expression Evaluation

Consider:

~~~text
checkBalance() and reserveFunds()
~~~

If `and` short-circuits and evaluates left-to-right, `reserveFunds()` is called only when `checkBalance()` returns `true`. If the DSL leaves order undefined, runtimes may evaluate the two sides differently. When functions have side effects, outcomes can differ.

A DSL can choose one of the following policies:

- Left-to-right evaluation with short-circuiting.
- Evaluating both sides in a defined order.
- Permitting only pure expressions inside logical operators.
- Permitting parallel evaluation while requiring side-effect-free expressions and safe result combination.

The policy must be recorded in the semantic specification and reflected in the interpreter or code generator.

### Collection Iteration Order

If the DSL permits:

~~~text
for each item in order.items do reserve(item);
~~~

one must know whether `order.items` is ordered. If it is an ordered list, the DSL can specify iterating in list order. If it is an unordered set, one should not implicitly assume a stable iteration order.

This is especially important when `reserve(item)` has side effects or when an error on the first element prevents subsequent elements from being processed.

## 7. Rule Ordering and Conflict Resolution

Policy, business-rule, or configuration DSLs often allow declaring multiple rules. If multiple rules match the same situation, the runtime must know which rules to apply and in what order.

Example:

~~~text
rule "gold customer discount" priority 10
    when customer.tier == GOLD then discount 10%;

rule "large order discount" priority 10
    when order.total >= 5000000 then discount 8%;
~~~

A large order from a `GOLD` customer can match both rules. The DSL must specify:

- Apply both discounts, pick the highest, or select one rule?
- If priorities are equal, is declaration order used as a tie-breaker?
- If two rules produce conflicting actions, raise an error, reject, or select by policy?
- Are multiple rules allowed to update the same property?

### Common Strategies

| Strategy | How It Works | When Appropriate |
|---|---|---|
| Declaration order | Applied in order of appearance in the file. | When textual order is an explicit part of semantics. |
| Priority | Higher-priority rules are evaluated first. | When the business defines explicit priority levels. |
| First match | Only the first matching rule is applied. | When rules represent mutually exclusive branches. |
| Apply all | All matching rules apply in a defined order. | When actions compose and ordering is safe. |
| Conflict detection | Detects conflicting rules and requires fixing configuration. | When arbitrary selection could cause business harm. |
| Explicit tie-break | Uses a stable secondary key such as rule ID or declaration order. | When a unique choice is needed even if priorities match. |

No single strategy fits every domain. For example, a pricing system may stack some promotions while forbidding stacking others. Conflict policies must match the rule type and real business rules.

### Never Use Unordered Container Iteration as an Implicit Tie-Breaker

If rules are stored in a `HashMap` or a set without ordering guarantees, picking the "first" rule can vary across runtimes or versions. When order matters, use an ordered structure or an explicitly defined priority key.

## 8. Runtime Sources of Non-Determinism

A DSL program can depend on many external factors. If these factors are uncontrolled or unmodeled, the same program can yield different results.

### System Time

Functions like `now()`, `today()`, or `currentTime()` return values that change depending on when they are called. They can alter conditions, deadlines, late fees, or validity windows.

Example:

~~~text
if order.createdAt < now() - 30 days then markOverdue;
~~~

For reproducibility, pass the current time via execution context or use an injectable clock in tests. Also specify time zones and business-day calendars if business rules rely on them.

### Random Numbers

Functions such as `random()` or `chooseRandom()` intentionally introduce variation. If the DSL needs reproducible behavior, the seed and generator algorithm must be part of the inputs or persisted alongside execution results.

~~~text
assignAgent = chooseRandom(availableAgents);
~~~

If the business goal is random assignment, varying outcomes may be intentional. Even then, to investigate a specific assignment, record the seed, candidate pool, and algorithm version.

### External Data

Values fetched from databases, APIs, payment services, rate tables, or identity systems can change between runs. Specify snapshots, data versions, or read timestamps.

### Environment and Configuration

Environment variables, feature flags, deployment settings, locales, time zones, library versions, and permission policies can affect results. If they influence semantics, record or pass them explicitly.

### Data Structure Ordering

Maps, sets, or database queries without `ORDER BY` may return elements in unguaranteed order. If the DSL relies on that order to pick actions or emit events, outcomes can become unstable.

### Retries and Timeouts

A network operation may succeed on the first attempt, fail on another, or time out even after the service processed the request. Without idempotency keys or clear retry contracts, side effects may duplicate or observable outcomes may diverge.

## 9. Concurrency and Determinism

Concurrency is a major source of non-determinism in DSLs describing workflows, event processing, rules, or parallel tasks.

### Race Conditions

A race condition occurs when the result depends on the interleaving order of concurrent operations. For example, two orders both check stock quantity `1` and reserve one unit. If the check and update are not atomic, both may be confirmed despite only one unit existing.

~~~text
Task A: read available = 1
Task B: read available = 1
Task A: reserve 1
Task B: reserve 1
~~~

The outcome can violate the inventory invariant. Use transactions, locks, compare-and-set operations, or appropriate synchronization mechanisms to protect business invariants.

### Completion Order Is Not Start Order

In a parallel workflow:

~~~text
parallel {
    verifyAddress(order);
    checkInventory(order);
    authorizePayment(order);
}
continue createShipment(order);
~~~

The three tasks may finish in different orders on each run. If `createShipment` depends only on all three succeeding, completion order may not affect the final result. If the first task to finish is logged or triggers another action, the execution trace can differ.

The DSL must distinguish clearly:

- Which tasks are independent and eligible to run in parallel?
- What condition allows the next step to begin?
- When multiple tasks fail, which failure is reported first?
- Are remaining tasks cancelled when one task fails?
- Is output event order guaranteed?
- Do tasks share mutable state?

### Deterministic Concurrency

A DSL can enable parallel execution while guaranteeing deterministic outcomes by:

- Restricting parallel tasks to reading immutable data.
- Using pure transformations and combining results via a stable rule.
- Synchronizing state write points.
- Defining commit order or event emission order.
- Using a deterministic scheduler in environments requiring reproducibility.
- Detecting and rejecting unprotected conflicting accesses.

Full serialization is not always necessary. The goal is to allow parallelism where safe and explicitly govern points that affect observable results.

## 10. Arithmetic and Cross-Environment Differences

Some seemingly deterministic computations can yield different results across platforms or execution orders.

### Floating-Point Numbers

Floating-point numbers have finite precision. Addition is not always associative:

~~~text
(a + b) + c  may differ from  a + (b + c)
~~~

Hence, if a DSL permits parallel summation and regroups terms differently, the final sum can drift in the least significant digits. This is critical for monetary calculations, percentages, and large aggregations.

For financial domains, use decimal types with explicit rounding rules or dedicated currency types instead of relying on binary floating point. If floating point is used, specify precision, evaluation order, and comparison tolerances.

### Overflow and Type Widths

Fixed-width integer types can overflow. If different runtimes handle overflow differently or the DSL leaves behavior undefined, cross-environment determinism suffers. Specify clearly whether overflow wraps, saturates, or errors.

### Time and Time Zones

A calendar day does not always equal 24 hours due to time-zone rules and daylight saving transitions in certain regions. DSLs handling deadlines should distinguish instants, local date-times, dates, and durations; do not assume every date/time addition has identical meaning.

### Locales and Formatting

Parsing numbers, dates, or strings in a locale-dependent manner can yield varying results. For instance, a comma can be a decimal separator in one locale and a thousands separator in another. DSLs should use locale-independent literal formats or explicitly specify document locale.

## 11. Deterministic Semantics for Rule Engines

Rule-based DSLs typically need conflict resolution, activation ordering, and re-triggering rules.

### Forward Chaining and Agendas

In forward chaining, the engine evaluates conditions against current facts and places satisfied rules on an agenda. When a rule fires, it may modify facts and trigger other rules.

When multiple rules are on the agenda, the engine needs a strategy to select the next rule. Strategies may use priority, fact recency, activation order, or declaration order. If tie-breaking is unspecified, behavior becomes unstable.

### Salience and Priority

A rule can be assigned a priority level:

~~~text
rule "fraud review" priority 100
    when order.riskScore >= 90 then holdOrder;

rule "standard approval" priority 10
    when order.paymentAccepted then approveOrder;
~~~

The DSL must specify whether higher or lower numbers run first, how ties are broken, and whether a fired rule can fire again after facts change.

### Re-Activation Policies

A rule might:

- Fire only once per event.
- Fire whenever its condition transitions from `false` to `true`.
- Fire whenever its condition remains `true` after a fact update.
- Re-fire until no rules remain eligible.

These choices yield different execution counts and final states. The DSL specification must clarify activation conditions and anti-looping rules.

### Termination and Activation Cycles

Two rules can trigger each other infinitely:

~~~text
rule A when flagA then set flagB;
rule B when flagB then set flagA;
~~~

If each update emits a fresh event, the engine can loop forever. Determinism does not imply guaranteed termination. The DSL needs iteration limits, cycle detection, convergence conditions, or explicit stopping mechanisms.

## 12. Determinism in Event Processing and Workflows

Event-driven DSLs often receive events from multiple sources. Arrival order may differ from occurrence order or business order.

### Event Ordering

Suppose the system receives:

~~~text
PaymentAccepted(orderId)
OrderCancelled(orderId)
~~~

If both events arrive nearly simultaneously, the engine must specify how to handle them. One can use sequence numbers, authoritative timestamps, aggregate versions, or business precedence rules. Relying solely on local machine arrival time may not reflect actual event order.

### Event Time vs. Processing Time

- **Event time:** when the event actually occurred according to the producer.
- **Processing time:** when the system processes the event.

The two times can diverge due to networking, queues, or retries. Streaming analytics DSLs must specify which timestamp governs time windows and how late events are handled.

### Event Sourcing and Replay

If a system stores events and replays them to rebuild state, handlers must have deterministic semantics over the stored event sequence. If a handler fetches live external data during replay, historical outcomes may change.

For reproducible replay, store all required data in the events or snapshots, pin handler versions, and isolate external dependencies. Outbound commands during replay normally must be disabled or mocked to avoid duplicating side effects.

## 13. Side Effects and Execution Order

A *side effect* is an observable change or interaction outside an expression's return value. Examples include database writes, emails, API calls, state updates, audit logs, or emitted events.

When a DSL allows expressions with side effects, evaluation order becomes critical.

Example:

~~~text
if reserveInventory(order) and chargePayment(order) then createShipment(order);
~~~

If `reserveInventory` succeeds while `chargePayment` fails, the system must know whether to release the reserved inventory. Swapping the two operations alters both behavior and risk.

### Separating Pure Expressions and Actions

A design that improves determinism separates:

- **Pure expressions:** compute values or conditions from known input data.
- **Actions:** execute side effects according to a defined order and contract.

Example:

~~~text
let canFulfill = inventory.available >= order.quantity
                 and payment.status == ACCEPTED;

if canFulfill then
    reserveInventory(order);
    capturePayment(order);
    createShipment(order);
~~~

Conditions compute from data; actions follow a sequential order. This separation clarifies what can be evaluated in parallel and what requires transactions or compensation.

### Transactions and Compensation

If multiple actions must succeed as a unit, the DSL can provide a transaction block:

~~~text
transaction {
    reserveInventory(order);
    capturePayment(order);
    createShipment(order);
}
~~~

However, distributed transactions across multiple services are not automatically atomic like local database transactions. The DSL must specify commit, rollback, retry, and compensation. If a step cannot be undone, describe how business recovery works.

## 14. Determinism and Data Queries

A query DSL must define results and ordering when users request a result set.

### Result Ordering

The query:

~~~text
select order from Orders where order.status == PAID;
~~~

specifies only the set of matching orders. Without an ordering clause, result order may not be guaranteed. When users require stable outputs, the DSL should require or default to an explicit ordering.

~~~text
select order from Orders
where order.status == PAID
order by order.createdAt ascending, order.id ascending;
~~~

The secondary key `order.id` disambiguates orders sharing the same `createdAt`. Sorting only by timestamp leaves order among ties non-deterministic.

### Pagination

Offset pagination can return shifting results if data changes between queries. A DSL must distinguish pagination over a pinned snapshot from pagination over live mutating data. Cursors based on a stable sort key mitigate drift, though data consistency semantics still must be defined.

### Parallel Aggregation

An aggregation may be split across parallel workers. If the combining operation is non-associative or merge order alters outcomes, final results can differ. With floating-point numbers, differing summation orders can drift. DSLs should specify numeric types, combinators, and precision guarantees.

## 15. Determinism in Code Generation and Builds

A DSL can generate code, configuration, or artifacts. Determinism here means the same input model and generator configuration produce identical artifacts under chosen conventions.

Sources of divergence include:

- Iteration order of unordered maps or sets.
- Current timestamps injected into headers.
- Randomly generated IDs or temporary names.
- Absolute paths dependent on developer machines.
- Differing library or compiler versions.
- Differing locales, line endings, or encodings.
- Environment-dependent metadata contents.

### Reproducible Generation

To produce reproducible artifacts:

- Sort declarations by a stable key whenever source order has no meaning.
- Omit timestamps or local machine paths unless necessary.
- Pin compiler, plugin, and dependency versions.
- Standardize encoding, line endings, and formatting.
- Use deterministic IDs instead of random UUIDs when randomness is unnecessary.
- Record input model configuration and version.

If declaration order carries meaning, do not reorder merely to make artifacts match. Reproducibility must preserve DSL semantics.

## 16. Deterministic Semantics vs. Intentional Non-Determinism

Not every DSL requires a single unique outcome. Some domains model choice, search, optimization, probability, or multiple valid schedules.

Examples:

- Scheduling DSLs may permit multiple schedules satisfying constraints.
- Logic query DSLs may return multiple solutions.
- Optimization DSLs may select one of several equal-cost plans.
- Simulation DSLs may use random variables to model real-world behavior.
- Concurrent DSLs may permit multiple valid interleavings.

In such cases, non-determinism can be an intentional part of semantics. It is essential to state clearly whether the program returns one solution, all solutions, a solution selected by priority order, or a solution chosen using a seed.

### Nondeterministic Choice

A construct such as:

~~~text
choose one available route;
~~~

may let the runtime select any valid route from the eligible set. When users need stable results, the DSL can provide selection criteria:

~~~text
choose route with minimum estimatedCost;
tieBreak by route.id ascending;
~~~

Selection then becomes deterministic once data and comparison criteria are fixed.

### Result as a Solution Set

A logic DSL may define semantics as returning a set of solutions rather than a single solution. If the set is unordered, two runs may list solutions in different orders while still remaining semantically equivalent. If downstream interfaces or systems observe order, specify sorting rules.

## 17. Confluence and Determinism

In *term rewriting systems*, **determinism** and **confluence** are related but not identical.

- **Determinism:** from a given state, at most one next step is permitted under the chosen evaluation relation.
- **Confluence:** if multiple distinct transformation paths branch from a state, those paths can continue and converge back to a common state.

For example, a rewrite system may allow applying rule A first or rule B first. The system is non-deterministic per step because multiple choices exist, yet it can still be confluent if all paths reach the same normal form.

If a rewrite system is both terminating and confluent, the final normal form is independent of rule application order. This achieves a deterministic final outcome despite intermediate choices.

### Conceptual Example

~~~text
      term
      /  \
   stepA stepB
      \  /
    common
~~~

The diagram shows that two different steps can lead to states that subsequently converge. Confluence is useful when optimizing or normalizing trees, but it does not automatically ensure that side effects during transformation are equivalent. When rewriting operates solely on pure expressions and only the final normal form is observed, confluence reasoning fits well.

### When Determinism vs. Confluence Is Needed

- Require determinism when you need the exact next step, rule order, or execution schedule.
- Require confluence when multiple transformation orders are acceptable as long as the final normalized result is identical.
- Require both when the system needs both a unique step progression and a stable final result.

## 18. DSL Design Techniques to Increase Determinism

### Make Environment Dependencies Explicit Inputs

Instead of letting expressions read time, locale, or global configuration implicitly, pass those values into the context:

~~~text
evaluate OrderPolicy with {
    clock: fixedInstant("2026-11-15T09:00:00Z"),
    pricing: priceList(version = "2026-11"),
    locale: "vi-VN"
}
~~~

The same program and same context establish clear reproducibility conditions.

### Use Snapshotted or Versioned Data

If policies depend on price lists, catalogs, or account states, identify the data version or snapshot used. This helps explain why a historical decision was made.

### Specify Ordering Explicitly

For rules, events, lists, or queries, specify declaration order, priority, sort keys, or tie-break policies. Avoid relying on accidental container or runtime ordering.

### Separate Pure Computation from Effects

Keep conditions and pure calculations in independently evaluable parts. Place side effects inside actions with explicit ordering, transactions, and error contracts.

### Restrict Shared Mutable State

Favor immutable data or isolated per-run contexts. If multiple tasks must update shared state, apply synchronization mechanisms or transactions with clear rules.

### Define Errors and Retries

Specify which errors are retryable, retry counts, backoff, idempotency keys, and handling when it is unknown whether an external service finished an operation. Never let automatic retries alter the user-observed count of side effects.

## 19. Testing Determinism

Determinism must be verified through tests sharing identical input conditions and checking all observable outputs. A single passing run does not prove stable behavior.

### Repeated-Run Tests

Run the same program multiple times with the same data snapshot, configuration, seed, and clock. Compare outputs against the chosen criteria:

- Return values.
- Final domain state.
- Event traces.
- Recorded side effects.
- Error codes and failure types.

Comparing only final state can miss differences in event ordering or audit logs.

### Deterministic Replay

Record inputs and external dependencies from a run. Then replay the same data in a test environment and verify identical traces or results. This is effective for workflows, event processing, and rule engines.

### Property-Based Testing

Generate diverse input sets to check general invariants. For instance, with the same context, evaluating a policy twice must yield the same result; or permuting elements in an explicitly unordered set must not alter the decision.

### Differential Testing

Run the same program across two backends or two interpreter versions and compare outcomes. This detects semantic drift across environments, provided inputs and dependencies are pinned.

### Concurrency Stress Tests

Run repeatedly under varying interleavings, loads, and synchronization points. Check domain invariants, traces, and final states. Stress tests can uncover races, though they cannot prove every buggy schedule has been eliminated.

### Model Checking and Exhaustive Exploration

For small systems or finite-state models, enumerate valid states and execution schedules to search for paths yielding divergent outcomes or invariant violations. This is stronger than random testing, though cost grows rapidly with state space size.

## 20. Example: Testing Determinism for a Policy DSL

Suppose a DSL computes order discounts. Initial policy:

~~~text
rule "gold tier" priority 10
    when customer.tier == GOLD then discount 10%;

rule "large order" priority 10
    when order.total >= 5000000 then discount 8%;
~~~

An input can satisfy both rules. If the DSL has not defined how two equal-priority rules are handled, outcomes can depend on iteration order.

### Adding Conflict-Resolution Rules

For instance, the specification states that only the maximum discount applies, with rule ID as tie-breaker:

~~~text
discountPolicy OrderDiscount {
    selection: maximumDiscount;
    tieBreak: ruleId ascending;
}
~~~

Given identical inputs and rule sets, the chosen outcome is stable provided IDs are unique and discount calculation is deterministic.

### Test Scenarios

| Input | Matched Conditions | Expected Result |
|---|---|---|
| GOLD customer, 2M order | Only `gold tier` | 10% discount. |
| Regular customer, 6M order | Only `large order` | 8% discount. |
| GOLD customer, 6M order | Both rules | Pick 10% per maximum discount. |
| Both yield 10% | Two rules yield equal discount | Pick per `ruleId ascending`. |
| No rule matches | No rule applies | No discount. |

### Repeated Verification

With the same customer, order, policy version, and data snapshot, evaluate repeatedly and verify:

- The same rule is selected.
- The same discount amount is computed.
- The same explanation code or decision trace is produced.
- No dependence on physical ordering of maps or rule collections.

## 21. Example Involving Time and Execution Environment

Consider the policy:

~~~text
if order.createdAt < now() - 30 days then markOverdue;
~~~

Two runs separated by minutes may produce different outcomes if the order is near the 30-day boundary. This is not necessarily a bug; the policy intentionally depends on the current time.

For reproducible testing, pass an explicit clock:

~~~text
evaluate OverduePolicy with {
    now: instant("2026-11-15T00:00:00Z"),
    timezone: "Asia/Ho_Chi_Minh"
}
~~~

When clock and time zone are pinned, the same `createdAt` evaluates consistently. In production, the runtime can supply the system clock; however, each run should persist the actual timestamp used if decisions must be reproduced later.

## 22. Handling Intentional Non-Determinism

If a DSL supports randomness or multiple solutions, do not hide the non-determinism. Make it explicit in syntax and results.

### Explicit Seeds

~~~text
simulation RunA {
    randomSeed: 481516;
    run 1000 iterations;
}
~~~

Seeds allow reproducing random sequences provided the algorithm and runtime version are also pinned.

### Returning Multiple Results

~~~text
routes = find all routes where
    route.cost <= budget
    and route.arrivalTime <= deadline;
~~~

The DSL may return a solution set. If order carries no meaning, results should be compared as sets. If users need a stable list, add `order by` with sufficiently distinguishing tie-break keys.

### Selecting a Solution by Criteria

~~~text
route = choose route minimizing cost
    tieBreak by arrivalTime ascending, route.id ascending;
~~~

Embedding selection criteria into the program turns an indeterminate choice into a deterministic decision under identical conditions.

## 23. Specifying Determinism in Language Documentation

Determinism must be documented as part of the semantic specification, not left as an implicit property of runtime code.

Items to specify:

1. **Complete inputs:** which data, state, context, versions, clocks, seeds, and external dependencies affect evaluation.
2. **Evaluation order:** expressions, logical operators, statements, rules, events, and workflow steps.
3. **Iteration order:** which collections are ordered, which are unordered, and how to sort when stability is needed.
4. **Conflict resolution:** priority, tie-breaking, apply-all, first-match, or error on conflict.
5. **Concurrency:** which tasks may run in parallel, commit order, synchronization, and race handling.
6. **Side effects:** call ordering, transactions, rollbacks, compensation, and retries.
7. **Time and randomness:** clocks, time zones, seeds, and algorithms.
8. **Arithmetic:** numeric types, precision, overflow, rounding, and units.
9. **Errors:** trigger conditions, error selection order, retryability, and post-failure state.
10. **Observable outcomes:** values, states, traces, events, and side effects treated as part of semantics.

If a behavior is not guaranteed, documentation should state clearly whether it is unspecified, implementation-defined, or permitted to vary. Users should not have to infer rules from an accidental single run.

## 24. Common Mistakes

**Assuming the same source code always produces the same output.** Data, clocks, seeds, configuration, and external services are also part of evaluation conditions.

**Confusing determinism with idempotency.** Incrementing a counter can be deterministic yet not idempotent; the two concepts address different concerns.

**Relying on map or set order.** When order is not guaranteed, using it to pick rules or emit events produces varying results.

**Omitting tie-breakers.** Two equal-priority rules or two records with equal sort keys can be selected in accidental order.

**Assuming parallel execution is always safe.** Two tasks updating shared state can cause race conditions and invariant violations.

**Reordering expressions with side effects.** Logical or arithmetic transformations are safe only when semantics and purity permit them.

**Failing to pin external dependencies during replay.** Querying live APIs while replaying historical events can produce different results from the original run.

**Ignoring arithmetic and locale differences.** Floating-point math, time zones, number formats, and rounding can vary results across environments.

**Equating confluence with determinism.** Multiple transformation paths can converge to the same normal form even when individual steps admit choices.

**Checking only final state.** Event traces, side-effect order, and errors may also be observable outcomes.

**Leaving non-deterministic behavior undocumented.** Users will come to depend on accidental behavior of one runtime and break during upgrades.

## 25. Process for Designing and Implementing Determinism

A practical workflow can proceed as follows:

1. **Define observables:** decide what counts as output — values, states, events, errors, or full traces.
2. **Define complete inputs:** list data, context, clocks, seeds, versions, and environment dependencies.
3. **Specify syntax and resolution:** ensure unambiguous grammar, precedence, scoping, and naming rules.
4. **Specify evaluation order:** govern expressions, collections, rules, workflows, and events.
5. **Design conflict resolution:** choose priority, tie-breaking, first-match, apply-all, or conflict detection.
6. **Control state and side effects:** define transactions, action ordering, retries, rollbacks, and compensation.
7. **Design concurrency:** identify independent tasks, synchronization points, and shared-state protections.
8. **Pin variable factors when needed:** clocks, seeds, snapshots, time zones, locales, and dependency versions.
9. **Build reproducibility tests:** repeated-run, replay, property-based, differential, and concurrency tests.
10. **Observe and trace:** persist context, versions, decision traces, and data needed to explain outcomes.
11. **Document guarantees:** state clearly which behaviors are deterministic, which may vary, and under what conditions.

Not every DSL needs to eliminate all non-determinism. In simulation or search DSLs, non-determinism can be a feature. In those cases, the design task is to define boundaries, observe choices, and provide reproducibility mechanisms when required.

## 26. Checklist for Deterministic Semantic Specifications

Use the following questions when writing a specification or reviewing a new DSL construct:

- Does the same program, data, and context yield the same result?
- Which hidden dependencies might change between two runs?
- Is evaluation order for operators and expressions clear?
- Which collections are ordered and which are unordered?
- When multiple rules match, is the selection rule defined?
- When multiple tasks run in parallel, how are commit order and result merging defined?
- Are side-effecting operations ordered or protected by transactions?
- Can retries duplicate side effects? Are idempotency keys used?
- Are clocks, time zones, random seeds, and data snapshots supplied or recorded?
- Are arithmetic, rounding, and overflow rules consistent across environments?
- When multiple errors occur, are error selection order and post-error state clear?
- Do tests compare traces as well when event ordering matters?
- Can users reproduce a historical decision from persisted data and versions?

## 27. Deliverables After Establishing Determinism

A DSL design that thoroughly addresses determinism typically yields:

- **Input and environment specification:** data, context, snapshots, clocks, seeds, and dependency versions.
- **Evaluation rules:** precedence, associativity, expression order, statement order, and collection order.
- **Rule and conflict-resolution policy:** priority, tie-breaking, first-match, apply-all, or conflict errors.
- **Concurrency model:** parallel tasks, synchronization, transactions, and state protection.
- **Side-effect contract:** action ordering, retries, rollbacks, compensation, and idempotency.
- **Observable outcome definition:** values, states, events, traces, and errors.
- **Determinism test suite:** repeated-run, replay, property-based, differential, and concurrency tests.
- **Traceability metadata:** program version, data, configuration, and decision traces to reproduce outcomes.

Determinism makes DSL semantics clear and verifiable. When designers fully define inputs, evaluation order, conflict resolution, concurrency behavior, and environmental factors, users can understand what will happen under identical conditions. For domains needing randomness or multiple solutions, the DSL can still allow intentional non-determinism while documenting its scope and reproducibility controls. What matters is that language behavior stems from published rules rather than accidental runtime details.
