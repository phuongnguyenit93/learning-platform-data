# Testing Rule Sets in DSLs

In a system using a Domain-Specific Language (DSL) to describe policies, conditions, and decisions, a **rule set** typically determines how the system responds to input data. For example, a rule set may decide whether a customer qualifies for a loan, when an order gets free shipping, which transactions need additional inspection, or which requests route to an approval step.

An individual rule may look simple, yet multiple rules operating together can create complex interactions. Two rules may match the same input simultaneously, one rule may shadow another due to priority, a boundary condition may be mishandled, or evaluation order may alter the outcome. Therefore, testing individual expressions in isolation is insufficient to prove the entire rule set behaves correctly.

**Rule set testing** is the process of verifying that rules, conditions, actions, priority order, and combination policies produce correct decisions for defined inputs and states. This includes testing individual rules, testing interactions between rules, testing complete decisions, regression testing when rules change, and testing properties that the rule set must always preserve.

The goal is turning business requirements into repeatable test cases with expected outcomes and verifiable evidence. A solid test suite detects bugs before deployment, explains why a decision was made, and reduces the risk of a small edit breaking cases that previously worked.

## 1. Why Is Testing Rule Sets Needed?

### 1.1. Rules Often Interact with Each Other

Suppose a system has three rules:

~~~text
rule PremiumCustomer {
    when customer.tier == PREMIUM
    then discount = 0.15
}

rule LargeOrder {
    when order.total >= 1000000 VND
    then discount = 0.10
}

rule NewCustomer {
    when customer.isNew
    then discount = 0.05
}
~~~

An order may satisfy all three conditions simultaneously. Whether the system sums the discounts, picks the highest discount, or applies only the highest-priority rule yields different outcomes. Testing each rule separately fails to catch errors in combination policies.

### 1.2. Business Rules Often Have Many Boundary Cases

Conditions like `age >= 18` or `amount > 100000` can behave incorrectly right at the threshold. Off-by-one, rounding, timezone, and null bugs often surface only at boundaries.

### 1.3. Rule Changes Can Cause Regressions

Adding a new rule can alter the outcome of a previously working decision. Editing a condition can cause multiple rules to match together or no rules to match at all. Regression suites preserve critical cases to catch unintended shifts.

### 1.4. Decisions Must Be Explainable

In many domains, operators need to know which rules matched, which were skipped, and why an outcome was selected. Trace-verified testing confirms not just the final outcome, but also the path leading to that decision.

### 1.5. Business Impact Can Exceed Technical Errors

A bug in a rule set can:

- Miscalculate fees or prices.
- Approve ineligible transactions.
- Reject valid customers.
- Bypass risk checks.
- Route requests to the wrong approval flow.
- Execute external actions multiple times.

Therefore, test scope should reflect decision impact, not merely DSL code complexity.

## 2. Testing Objectives and Scope

### 2.1. Verifying Individual Rule Correctness

For each rule, confirm:

- True conditions trigger expected actions.
- False conditions do not trigger actions.
- Boundary values are handled accurately.
- Data types and missing values follow the contract.
- Actions produce specified outcomes or side effects.

### 2.2. Verifying Interactions Between Rules

Test scenarios such as:

- No rules match.
- Exactly one rule matches.
- Multiple rules match simultaneously.
- Two rules issue conflicting actions.
- Rules with different priorities match together.
- One rule mutates state so another rule can match.

### 2.3. Verifying Decision Outcomes

A rule set may return:

- A single outcome.
- A list of outcomes.
- A decision with reasons.
- A target state to transition to.
- A set of actions to execute.
- An error or undetermined status.

Tests must verify exact result type, content, and cardinality.

### 2.4. Verifying Invariants

An **invariant** is a condition that must always hold regardless of specific inputs. Examples:

- Discounts are non-negative and never exceed 100%.
- A transaction cannot be both `APPROVED` and `REJECTED`.
- Every request receives only one final decision.
- Disabled rules never activate.
- A payment action never executes twice for the same idempotency key.

### 2.5. Verifying Operational Characteristics

Beyond outcomes, examine:

- Evaluation latency.
- Number of rules inspected.
- Memory usage and data access counts.
- Behavior when dependencies fail.
- Cancellation or timeout behavior.
- Quality of diagnostics and decision traces.

## 3. Modeling a Rule Set Before Writing Tests

### 3.1. Define Inputs and Outputs

Before creating tests, specify the decision contract:

~~~text
DecisionInput:
    customer: Customer
    order: Order
    evaluationTime: Instant

DecisionOutput:
    discount: Money
    shipping: ShippingDecision
    reasons: List<DecisionReason>
~~~

This contract clarifies which data influences the decision and which outputs need verification.

### 3.2. Inventory the Rules

Each rule should have a stable identifier, purpose, condition, action, enablement status, priority, and business group.

| Attribute | Meaning |
|---|---|
| Rule ID | Stable identifier for traces and tests |
| Name | Human-readable name |
| Condition | Activation condition |
| Action | Action or outcome |
| Priority | Priority if used by engine |
| Activation | Enabled/disabled state |
| Group | Evaluation group or phase |
| Owner | Business owner |

### 3.3. Clarify Engine Semantics

Before writing expected results, know which execution model the engine uses:

- First match: stops at the first matching rule.
- All match: runs every matching rule.
- Priority: selects or orders by priority.
- Agenda: places matching rules onto an execution schedule.
- Sequential: runs in declaration or configuration order.
- Stateful: actions can modify state to trigger subsequent evaluation passes.

Never guess semantics from framework names. They must be specified in the DSL and runtime contracts.

### 3.4. Clarify Termination Conditions

For engines with evaluation loops, specify when execution ends:

- No matching rules remain.
- A final decision has been chosen.
- Iteration limit is reached.
- A terminal state is reached.
- An unrecoverable error occurs.

Tests must confirm the engine does not loop infinitely or execute unintended repeated actions.

### 3.5. Classify Risk Levels

Rules can be classified by impact:

- Low: displaying labels or suggestions.
- Medium: calculating fees, grouping, or routing.
- High: granting permissions, approvals, rejections, or mutating critical data.
- Very high: payments, financial transactions, or strictly controlled compliance decisions.

High-impact rules require deeper testing, independent review, and clear evidence.

## 4. Testing Levels

### 4.1. Rule Unit Tests

Verify a single rule with specific inputs, confirming its condition and action.

### 4.2. Component Tests for Rule Groups

Run a group of rules sharing a purpose, such as a pricing group or credit-eligibility check group. Tests focus on interactions within that group.

### 4.3. Integration Tests

Run the rule set alongside schemas, function providers, connectors, and the real runtime or an integration environment close to production. Goal is verifying boundaries between the DSL and services work properly.

### 4.4. End-to-End Decision Tests

Feed a representative request into the exact entry point used by the application, then check the final decision, trace, and side effects.

### 4.5. Regression Tests

Re-run confirmed cases whenever rules, schemas, the engine, or plugins change.

### 4.6. Performance Tests

Measure time and resources with realistic rule counts, data volumes, and evaluation frequencies.

### 4.7. Acceptance Tests

Domain experts or policy owners verify key business cases. Acceptance tests should read closely to business examples while retaining concrete data and deterministic outcomes.

## 5. Test Cases and Expected Results

### 5.1. Structure of a Test Case

A rule-set test case may contain:

- ID.
- Objective.
- Relevant rule or rule group.
- Input fixture.
- Engine state and configuration.
- Expected decision.
- Expected fired rules.
- Expected side effects.
- Expected trace or diagnostics.

Example:

| Field | Value |
|---|---|
| Test ID | DISC-001 |
| Objective | Premium customer receives discount |
| Input | tier=PREMIUM, order.total=200000 VND |
| Expected | discount=15% |
| Fired rules | PremiumCustomer |
| Side effects | None |

### 5.2. Expected Results Must Be Specific

Never write "correct result" or "rule ran successfully". Specify explicitly:

~~~text
expected.discount = Money(30000, VND)
expected.decision = APPROVED
expected.firedRuleIds = ["premium-discount"]
expected.auditEventCount = 1
~~~

If fired rule order is not part of the contract, compare sets of IDs rather than ordered lists.

### 5.3. Test Both Outcomes and Paths

Two engines can return the same decision while executing different rules. If order or trace is part of semantics, verify fired rules, skipped rules, and reasons.

### 5.4. Negative Tests

Negative tests verify what must never happen:

- Non-matching rules produce no actions.
- Unauthorized users are not approved.
- Disabled rules do not run.
- Rejected transactions do not emit capture commands.
- Wrong-type inputs do not produce guessed decisions.

## 6. Decision Tables

### 6.1. What Is a Decision Table?

A decision table represents condition combinations and outcomes in tabular form. Useful when a decision depends on multiple attributes.

Suppose free shipping applies when the customer is Premium or the order reaches a threshold:

| Customer Premium? | Order >= 1,000,000 VND? | Free shipping? |
|---|---|---|
| No | No | No |
| No | Yes | Yes |
| Yes | No | Yes |
| Yes | Yes | Yes |

This table shows all four combinations of two Boolean conditions.

### 6.2. From Table to Tests

Each row can become a test case. Concrete data must be chosen so other conditions do not accidentally affect the result.

### 6.3. Multi-Valued Conditions

If customer tier has `STANDARD`, `GOLD`, `PREMIUM`, and order channel has `ONLINE`, `STORE`, `PARTNER`, combination counts grow quickly. Decision tables reveal supported combinations and corresponding outcomes.

### 6.4. Don't Care

Some conditions do not affect outcomes in a branch. They can be denoted by `*` or "don't care", provided the business confirms that independence.

### 6.5. Rule Tables vs. Decision Tables

A rule table describes rules configured in the engine. A decision table describes relationships between conditions and expected outcomes. Both may look similar in format yet serve different roles: one is execution configuration, the other is a specification or test oracle.

## 7. Testing Conditions and Boundary Values

### 7.1. Boundary Value Analysis

Bugs often appear at boundaries between two condition regions. For the rule:

~~~text
when order.total >= 1000000 VND
then freeShipping()
~~~

tests should include:

- 999999 VND.
- 1000000 VND.
- 1000001 VND.

### 7.2. Testing Both Sides of a Threshold

If a condition uses `>` instead of `>=`, the outcome at the exact threshold changes. Boundary tests catch comparison-operator mistakes.

### 7.3. Equivalence Partitioning

Partition the input domain into classes with expected identical behavior. For example, age:

- Under 18.
- From 18 to 64.
- 65 and above.

Pick at least one representative per class, then add boundary tests at 17, 18, 64, and 65.

### 7.4. Null and Missing Values

If a field can be `null` or absent, test:

- Valid value.
- `null` value.
- Missing field.
- Wrong type.
- Empty value if distinct from `null`.

`null`, `missing`, and empty string must not be conflated if the DSL distinguishes them.

### 7.5. Numeric Types and Precision

Test cases:

- Integers and decimals.
- Negative values if permitted.
- Maximum and minimum values.
- Half-unit rounding.
- Overflow.
- Incompatible units.

### 7.6. Date and Time

Test immediately before, exactly at, and immediately after time thresholds. For timezones, daylight saving time, or end-of-month dates, use fixed data so outcomes are reproducible.

### 7.7. Compound Conditions

For `AND`, `OR`, and `NOT` conditions, test individual branches and key combinations. Do not test only the case where all conditions are `true`.

## 8. Rule Coverage and Condition Coverage

### 8.1. Rule Coverage

Rule coverage measures the percentage of rules activated at least once in the test suite:

\[
RuleCoverage = \frac{\text{Number of activated rules}}{\text{Total number of rules}} \times 100\%
\]

High coverage shows many rules executed, though it does not prove all condition branches or interactions are correct.

### 8.2. Condition Coverage

Condition coverage checks whether each sub-condition evaluated to both `true` and `false`.

Example:

~~~text
customer.active and order.total >= 100000
~~~

Tests are needed making `customer.active` `true` and `false`, as well as testing both sides of the threshold condition.

### 8.3. Decision Coverage

Decision coverage verifies the entire decision expression evaluated to both `true` and `false`. For multi-condition expressions, decision coverage does not guarantee each independent condition was tested.

### 8.4. Modified Condition/Decision Coverage

MC/DC requires proving each sub-condition can independently alter the decision outcome while other conditions are held fixed. Useful for high-risk logic, though requiring careful test design.

### 8.5. Action Coverage

Action coverage measures the percentage of actions or outcome branches executed. A rule can activate while its action contains multiple internal branches; measure them separately if those branches matter.

### 8.6. Coverage Is Not Quality

A test suite can traverse every rule without verifying expected outcomes. Coverage only signals execution reach; combine it with assertions, mutation testing, and business review.

## 9. Pairwise and Combinatorial Testing

### 9.1. Combinatorial Explosion

Suppose a decision depends on:

- Tier: 4 values.
- Channel: 3 values.
- Region: 5 values.
- Payment status: 4 values.
- Customer age group: 3 values.

Testing all combinations requires \(4 \times 3 \times 5 \times 4 \times 3 = 720\) cases.

### 9.2. Pairwise Testing

Pairwise testing picks a test set such that every pair of values between any two factors appears at least once. It reduces test counts significantly when bugs arise from pairwise interactions.

### 9.3. Limits of Pairwise

Pairwise does not guarantee finding bugs occurring only when three or more factors interact. For deeply dependent or high-risk rules, add higher-order combinatorial tests and domain-knowledge tests.

### 9.4. Parameter Constraints

Some combinations are invalid, such as payment status `REFUNDED` alongside an unpaid order status. Test generators must know constraints to avoid producing nonsensical data.

### 9.5. Choosing the Right Level

Use:

- Exhaustive testing for small domains.
- Pairwise for many attributes with moderate interaction.
- 3-way or higher-order testing for high-risk groups.
- Scenario-based testing for long business flows.

## 10. Testing Conflicts and Rule Priority

### 10.1. Multiple Matching Rules

If the engine allows multiple rules to match simultaneously, test explicitly:

- Which rule executes?
- In what order?
- Do all actions run?
- Is one final outcome selected?
- Are conflicts detected?

### 10.2. Priority

Suppose:

~~~text
rule FraudBlock priority 100 {
    when riskScore >= 90
    then decision = REJECT
}

rule PreferredCustomer priority 20 {
    when customer.tier == PREMIUM
    then decision = APPROVE
}
~~~

If both rules match, tests must confirm the engine's priority semantics. Never assume higher priority always wins if the engine uses an agenda or other tie-break rules.

### 10.3. Tie-Breaking

Two rules with equal priority may be handled by:

- Declaration order.
- Rule ID.
- Registration order.
- Conflict resolver policy.
- Undefined if unspecified by spec.

If business outcomes depend on tie-breaking, make that rule explicit and test it.

### 10.4. Action Conflicts

Two rules can assign different values to the same variable or issue opposing actions. Verify:

- Is the conflict detected?
- Is there a resolution policy?
- Is a diagnostic emitted?
- Can invalid intermediate states occur?

### 10.5. Disabled Rules

Tests confirm disabled rules do not participate in evaluation, even when their conditions hold true. If enablement varies by workspace or environment, test every relevant configuration.

### 10.6. Rule Groups and Salience

If the engine uses groups, phases, or salience, tests must confirm rules run only in their assigned group and follow exact phase transition order.

## 11. Testing Order and Independence

### 11.1. Order Dependence

A rule set may yield different results if rule order changes. This can be intentional semantics or a design flaw.

### 11.2. Order Independence

If rules are expected to be independent, permuting declaration order should not alter final outcomes. Tests can run the same input across multiple valid permutations.

### 11.3. Commutativity

Two independent rules may be expected to yield the same final state regardless of execution order. Tests can compare:

~~~text
evaluate([RuleA, RuleB], input)
evaluate([RuleB, RuleA], input)
~~~

Results only need to match if the engine and rule-set contract require commutativity.

### 11.4. Idempotency

A rule or rule set is idempotent when repeated application causes no further changes after the first application:

~~~text
applyRules(applyRules(state)) == applyRules(state)
~~~

This property matters for retries and event-driven systems. Not all rule sets need idempotency, though side effects need explicit policies.

### 11.5. Termination

For engines looping until no matching rules remain, test that state converges to a stop. A rule continuously reactivating itself can cause infinite loops.

Cap activation counts or loop iterations and test that the engine returns a clear error when limits are exceeded.

## 12. Test Fixtures and Test Data

### 12.1. Fixtures

A fixture is prepared input data for a test. Good fixtures are small, clear, and include only properties relevant to the case under test.

~~~yaml
customer:
  id: C-101
  tier: PREMIUM
  isNew: false
order:
  id: O-501
  total:
    amount: 800000
    currency: VND
  status: PENDING
~~~

### 12.2. Builders

Test builders construct valid defaults while overriding only the fields under test:

~~~java
Customer customer = customerBuilder()
    .tier(PREMIUM)
    .isNew(false)
    .build();
~~~

Builders reduce duplication without hiding data essential to the test.

### 12.3. Minimal Data

Create only data needed to test the rule. Bloated fixtures make tests hard to read and brittle against unrelated changes.

### 12.4. Boundary Data and Realistic Data

Combine intentional synthetic data with anonymized data or representative samples. Real data exposes unexpected distributions and interactions, yet requires protecting sensitive info.

### 12.5. Avoid Depending on Environment Data

Never let tests query a shared development database whose data changes over time. Each test needs controlled fixtures or snapshots.

### 12.6. Deterministic Clocks and Randomness

If rules depend on current dates, ages, deadlines, or random scores, inject fixed clock and random providers. Tests must never change outcomes just because they run on a different day.

### 12.7. Test Isolation

One test must never mutate data causing another test to fail. Use transaction rollbacks, isolated databases, fixture resets, or fake services depending on side-effect types.

## 13. Testing Actions and Side Effects

### 13.1. Separating Decisions from Actions

A testable architecture often separates:

1. Evaluating rules to produce a decision.
2. Interpreting the decision into commands.
3. Executing commands via services.

This allows verifying decision logic without sending real emails, charging payments, or writing real records.

### 13.2. Verifying Commands

Tests can assert:

~~~text
expected.commands = [
    SendNotification(customerId, "APPROVED")
]
~~~

Separate integration tests then verify command handlers call the right services.

### 13.3. Exactly-Once Does Not Exist Automatically

If an engine retries after a timeout, side effects might execute twice. Tests must verify idempotency keys, deduplication, or transaction/outbox patterns when applicable.

### 13.4. Failure Injection

Mock external services for:

- Timeouts.
- Connection refused.
- Malformed response schemas.
- Permission denied.
- Transient failures.
- Permanent failures.

Verify the rule set and command handlers return clear statuses, retry properly, and avoid wrong decisions.

### 13.5. Transaction Boundaries

If a decision entails multiple updates, test that when one step fails, state rolls back, compensates, or is flagged for follow-up as designed.

## 14. Property-Based Testing

### 14.1. Concept

Property-based testing generates many inputs from generators and checks an invariant property rather than running only fixed examples.

For example, for discount rules:

~~~text
forAll validOrder:
    0 <= discount(order) <= order.total
~~~

### 14.2. Constrained Generators

Generators must build valid data matching schema and domain constraints. Generating nonsensical inputs may only trigger validation errors rather than testing rules.

### 14.3. Shrinking

When an input fails a property, the framework shrinks the input to find a minimal counterexample. This pinpoints the root cause and turns bugs into regression tests.

### 14.4. Invariant Properties

Useful properties:

- Discount is non-negative.
- Total after discount does not exceed total before discount.
- Decisions never contain two mutually exclusive final states.
- Disabled rules never appear in the fired rule set.
- Every final decision carries a reason code.
- Identical inputs in the same context produce identical decisions if the rule set is deterministic.

### 14.5. Properties Must Be Bounded

Never assume mathematical properties not required by business logic. For instance, total discounts may not commute if caps or ordering apply. Properties must originate from business contracts.

## 15. Metamorphic Testing

### 15.1. When No Complete Oracle Exists

For complex rules, knowing the exact right output for every input can be hard. Metamorphic testing checks relationships between outputs of related inputs.

### 15.2. Threshold Example

If only `order.total` increases while all else stays equal, a threshold-based free-shipping rule should not flip from `true` to `false`:

~~~text
total2 >= total1
eligible(total1) == true
=> eligible(total2) == true
~~~

This property holds only if no other condition depends negatively on `total`.

### 15.3. Adding Unrelated Data Example

If a query or rule inspects only a specific `customerId`, adding another `Customer` should not alter the decision for the first customer.

### 15.4. Ordering Example

If input collection order carries no meaning, permuting the collection should not change the decision. If order matters, this property does not apply.

### 15.5. Metamorphic Relations Must Be Grounded

Transformation relations must be confirmed by domain experts. Inventing an incorrect relation produces false alarms or misses real bugs.

## 16. Golden Tests and Snapshot Tests

### 16.1. Golden Tests

Golden tests store verified expected results for a specific input. On re-runs, the system compares new outputs against golden files.

Example:

~~~text
input: premium-customer-large-order.yml
expected: premium-large-order-decision.json
~~~

### 16.2. Decision Trace Snapshots

Can save:

- Fired rule IDs.
- Evaluation order when meaningful.
- Decision result.
- Reason codes.
- Commands.
- Diagnostics.

### 16.3. Updating Golden Files

Never auto-accept new golden files merely because tests flagged differences. Owners must review changes and confirm they reflect intended business changes.

### 16.4. Overly Detailed Snapshots

Snapshots containing timestamps, generated IDs, or unstable data cause noise. Normalize non-contract fields during comparison without stripping meaningful information.

## 17. Regression Testing When Rule Sets Change

### 17.1. Retaining Critical Cases

Every production bug or major policy change should add a regression test. Tests must describe the failing input and expected post-fix behavior.

### 17.2. Categorizing Regression Suites

Can divide into:

- Smoke: key decisions, fast execution.
- Core: common rules and decisions.
- Boundary: thresholds and edge cases.
- Interaction: conflicts and rule combinations.
- Full: entire suite and representative datasets.

### 17.3. Impact Analysis

When a rule or schema changes, determine:

- Which rules depend on the modified field?
- Which queries or functions changed?
- Which tests are relevant?
- Which decisions could be impacted?

Dependency graphs or rule reference indexes help select relevant test subsets.

### 17.4. Baseline Comparison

Run the same input set against the current version and new version, then compare:

- Decision outcomes.
- Fired rule sets.
- Reason codes.
- Side effects.
- Diagnostics.

Differences are not automatically errors; classify them as intended changes or unintended changes.

### 17.5. Engine or Plugin Regressions

Rule edits are not the only source of regressions. Upgrading compilers, runtimes, function providers, or plugins can also alter semantics. Regression suites must run when these dependencies change.

## 18. Simulation and What-If Testing

### 18.1. Simulation

Simulation runs rule sets over sample or historical data without triggering production side effects. It reveals outcome distributions and which rules activate.

### 18.2. What-If

What-if testing compares current outcomes against a modified rule set:

~~~text
Baseline rules: discount threshold = 1,000,000 VND
Candidate rules: discount threshold = 750,000 VND
~~~

Run against identical datasets to determine how many cases switch decisions.

### 18.3. Shadow Evaluation

A new rule version can evaluate in parallel with the serving version, using the new output strictly for observation. Never execute side effects from shadow evaluation.

### 18.4. Historical Replay

Replaying historical data reveals change impact on real workloads. Store sufficient inputs, context, schemas, and dependency versions so outcomes are reproducible.

### 18.5. Differential Analysis

Simulation reports should group:

- Unchanged decisions.
- Decisions shifting from A to B.
- Newly activated rules.
- Rules no longer activating.
- Error or undetermined cases.

### 18.6. Limits of Historical Data

Historical data may not represent the future and may contain sensitive information. Anonymize, restrict access, and record data timestamps.

## 19. Testing Decision Traces and Explainability

### 19.1. Decision Traces

Traces record the engine's evaluation process:

~~~text
Decision: ORDER-501
  Rule premium-customer: MATCH
  Rule large-order: NO_MATCH
  Rule fraud-review: MATCH
  Resolver: PRIORITY
  Selected decision: MANUAL_REVIEW
~~~

### 19.2. Testing Fired Rules

Verify the right rules activated. For multi-phase engines, check fired sets per phase.

### 19.3. Testing Skip Reasons

If the system explains why rules did not run, tests can verify:

- Condition was false.
- Rule disabled.
- Missing permissions.
- Not in active group.
- Eliminated by conflict policy.

### 19.4. Stable Reason Codes

Reason codes should stay stable across message translations. Tests should prioritize codes and structured data over comparing full prose when wording can change.

### 19.5. Not Leaking Sensitive Data

Traces may hold inputs or intermediate values. Tests must confirm secrets, personal data, and restricted fields are masked per policy.

## 20. Testing Stateful and Memory-Retaining Rule Engines

### 20.1. Stateless and Stateful

Stateless engines evaluate each request purely from inputs and context. Stateful engines retain facts, states, or events across evaluations.

### 20.2. Testing Event Sequences

For stateful rule engines, tests must specify event ordering:

~~~text
OrderCreated
PaymentAuthorized
PaymentCaptured
OrderShipped
~~~

Decisions may depend on previously occurred events.

### 20.3. Duplicate Events

Send the same event twice to verify deduplication and idempotency. Duplicate events must not trigger a second side effect if contracts require once-per-event-ID processing.

### 20.4. Out-of-Order Events

Send events out of order to verify whether the engine:

- Rejects them.
- Queues them.
- Transitions to a pending/reconciliation state.
- Or accepts them per specified semantics.

### 20.5. Resetting State

Every test must establish deterministic initial state. Sharing state across tests makes outcomes depend on execution order.

### 20.6. Time-Based Rules

Rules relying on timeouts, deadlines, or schedules must be tested with mocked clocks and exact timestamps. Never use real `sleep` in unit tests when clocks can be injected.

## 21. Testing Data and Schema Correctness

### 21.1. Input Validation

Test inputs with missing fields, wrong types, out-of-range values, and constraint violations. Never let rules silently interpret bad data implicitly.

### 21.2. Schema Versions

If rule sets run across multiple schema versions, test mappings or validation for every supported version.

### 21.3. Null Semantics

Test three-valued Booleans if the engine supports `UNKNOWN`. Pay special attention to `AND`, `OR`, and `NOT` when a field is `null`.

### 21.4. Reference Integrity

Rules referencing nonexistent functions, enums, or fields must be caught before execution or return structured runtime diagnostics.

### 21.5. Units and Currencies

For `Money`, `Distance`, or `Duration`, test comparisons and arithmetic across compatible and incompatible units.

### 21.6. Timezones and Locales

If rules depend on language, locale, or timezone, fix context in tests. A date in UTC can differ from a local date.

## 22. Performance and Scalability Testing

### 22.1. Rule Volume

Run benchmarks with:

- Small rule sets.
- Medium rule sets.
- Large rule sets.
- Many rules matching simultaneously.
- Almost all rules not matching.

### 22.2. Data Size

Vary counts of facts, records, or events to measure evaluation latency and memory.

### 22.3. Throughput and Latency

Measure:

- Decisions per second.
- P50, P95, and P99 latency.
- Rule parse or compile time.
- Evaluation time.
- Function provider call latency.

### 22.4. Cold Start vs. Warm Execution

Measure initial runs after rule loading separately from subsequent runs. Caches, JIT, and indexes cause both latencies to differ.

### 22.5. Contention

If multiple requests share a rule engine or cache, run concurrency tests to catch race conditions, lock contention, and cross-request state leaks.

### 22.6. Performance Regressions

Maintain benchmark baselines and compare whenever rule counts, compilers, or runtimes change. Set alert thresholds only when measurement environments are sufficiently stable.

## 23. Security Testing for Rule Sets

### 23.1. Authorization Rules

Test both authorized and unauthorized cases. Verify not just decision outcomes, but also that blocked actions do not execute.

### 23.2. Bypass and Precedence

Check that no low-priority rule accidentally overwrites decisions from security or compliance rules.

### 23.3. Malicious Inputs

Test oversized strings, deeply nested expressions, invalid values, and anomalous payloads to confirm parsers and engines enforce resource limits.

### 23.4. Function Providers

If rules call function plugins, verify permissions and data accessible to those functions. Never let the DSL invoke arbitrary methods on host objects.

### 23.5. Auditing

Sensitive decisions may require audit events. Tests verify actor, timestamp, rule version, decision ID, and reason codes are properly recorded.

### 23.6. Never Use Production Side Effects in Tests

Security tests must run in mocked or sandboxed environments. Never use real accounts to create unintended transactions or notifications.

## 24. Test Harnesses for Rule DSLs

### 24.1. Role

A test harness is a toolset that loads rule sets, prepares contexts, runs test cases, captures decision traces, and compares outcomes.

### 24.2. Components

A harness may include:

- Rule loader.
- Test data builders.
- Mock clock and random providers.
- Fake function providers.
- Decision runner.
- Trace collector.
- Assertion library.
- Report generator.

### 24.3. Example Test DSL

~~~text
test "premium customer receives discount" {
    given {
        customer.tier = PREMIUM
        order.total = 200000 VND
    }

    when evaluate DiscountRules

    then {
        decision.discountRate == 0.15
        firedRules contains "premium-customer"
        commands isEmpty
    }
}
~~~

This is illustrative syntax. A test DSL should use the same parser and explicitly defined semantics; otherwise, tests may verify a different language than the rule source.

### 24.4. Parameterized Tests

A single test can run over multiple input sets:

~~~text
examples:
  - tier: STANDARD
    expectedRate: 0.00
  - tier: GOLD
    expectedRate: 0.10
  - tier: PREMIUM
    expectedRate: 0.15
~~~

Parameterized tests cover many values while keeping a shared description.

### 24.5. Test Tags

Tags can group tests by:

- Rule ID.
- Domain capability.
- Risk level.
- Regression issue.
- Environment.
- Runtime backend.

CI can select test subsets by tag, while still running the full suite on schedule or before major releases.

### 24.6. Reports

Reports should display:

- Passed, failed, and skipped counts.
- Rule coverage.
- Decision coverage if measured.
- Failing inputs.
- Expected and actual results.
- Relevant traces.
- Rule set and engine versions.

## 25. Automating Tests in CI/CD

### 25.1. Pull Request Checks

Pipelines can run:

1. Parse and validate rule source.
2. Type check.
3. Unit tests for modified rules.
4. Core regression suite.
5. Conflict and unreachable-rule checks.
6. Generate coverage and decision diff reports.

### 25.2. Full Suite

The full suite can run on schedule, before releases, or when schemas, engines, or plugins change.

### 25.3. Quality Gates

Quality gates may require:

- Zero critical test failures.
- Zero parse or type errors.
- High-risk rules have corresponding tests.
- Coverage does not drop below agreed thresholds.
- Zero unintended decision changes.

Never use coverage alone as the sole release gate.

### 25.4. Test Artifacts

CI should archive:

- Rule set version.
- Test report.
- Coverage data.
- Sample decision traces.
- Engine and plugin versions.
- Hashes of fixtures and configurations.

These artifacts enable reproducing test outcomes later.

### 25.5. Environment Parity

Test and production environments must use compatible semantics, schemas, and plugin versions. If environments differ, reports must state differences explicitly.

## 26. Managing Tests When Rules Change

### 26.1. Rule Change Reviews

A rule change should include:

- Business description.
- Before and after inputs.
- Expected decision changes.
- New or updated test cases.
- Impact on related rules.
- Approver.

### 26.2. Versioning Rule Sets

Each rule set release should have a version or immutable revision. Decision traces must reference exact revisions so historical decisions remain explainable.

### 26.3. Test Ownership

Every rule group should have an owner responsible for maintaining tests. Domain experts verify semantics; developers maintain harnesses and automation.

### 26.4. Deprecated Rules

When a rule is marked deprecated, verify it continues working during the transition window if contracted, and is no longer invoked after removal.

### 26.5. Test Data Lifecycle

Fixtures and historical samples must be versioned. When schemas change, update or migrate fixtures under controlled review.

## 27. Comprehensive Example: Order Approval Decision

Suppose a rule set contains the following rules:

~~~text
rule BlockedCustomer priority 100 {
    when customer.status == BLOCKED
    then decision = REJECT
}

rule HighRiskOrder priority 90 {
    when order.riskScore >= 80
    then decision = MANUAL_REVIEW
}

rule PremiumApproval priority 30 {
    when customer.tier == PREMIUM
      and order.total <= 5000000 VND
    then decision = APPROVE
}

rule StandardApproval priority 10 {
    when customer.status == ACTIVE
      and order.riskScore < 80
    then decision = APPROVE
}
~~~

Suppose the engine picks the decision from the matching rule with the highest priority. The test suite must explicitly confirm that assumption.

### 27.1. Basic Tests

| Case | Customer status | Tier | Risk score | Total | Expected |
|---|---|---|---:|---:|---|
| A | ACTIVE | STANDARD | 20 | 1000000 | APPROVE |
| B | ACTIVE | PREMIUM | 20 | 4000000 | APPROVE |
| C | BLOCKED | PREMIUM | 20 | 1000000 | REJECT |
| D | ACTIVE | PREMIUM | 90 | 1000000 | MANUAL_REVIEW |
| E | ACTIVE | STANDARD | 90 | 1000000 | MANUAL_REVIEW |

### 27.2. Boundary Tests

For `riskScore >= 80`:

- `79.99` must not match `HighRiskOrder`.
- `80` must match.
- `80.01` must match.

For `total <= 5000000`:

- `4999999` must match `PremiumApproval` if other conditions hold.
- `5000000` must match.
- `5000001` does not match.

### 27.3. Conflict Tests

Case C simultaneously satisfies `PremiumApproval` and `BlockedCustomer`. The outcome must be `REJECT` because priority 100 is higher than 30 under the engine assumption.

Case D satisfies `HighRiskOrder` and `PremiumApproval`. The outcome must be `MANUAL_REVIEW`.

### 27.4. No-Match Tests

Inputs with status `PENDING`, tier `STANDARD`, and `riskScore` 30 may match no rules. The engine must return `NO_DECISION` or a defined default outcome, never implicitly inferring `APPROVE`.

### 27.5. Trace Tests

For case C, the expected trace includes:

~~~text
BlockedCustomer: MATCH
HighRiskOrder: NO_MATCH
PremiumApproval: MATCH
Selected: BlockedCustomer
Decision: REJECT
~~~

### 27.6. Side-Effect Tests

If `REJECT` emits an audit event without emitting a payment command, tests must verify exact command counts and types, not just the decision string.

### 27.7. Regression When Changing Priority

If `PremiumApproval`'s priority increases to 110, case C may flip outcomes when both rules match. Regression tests must flag this change and require business sign-off.

## 28. Reading and Handling Test Results

### 28.1. Classifying Failures

When a test fails, classify as:

- Wrong expected result or test data.
- Wrong rule condition.
- Wrong engine semantics.
- Wrong schema or mapping.
- Wrong ordering/priority.
- Function provider bug.
- Side-effect or transaction bug.
- Non-equivalent test environment.

### 28.2. Comparing Expected vs. Actual

Reports should show differences in structured form:

~~~text
Expected:
  decision: APPROVE
  firedRules: [PremiumApproval]

Actual:
  decision: MANUAL_REVIEW
  firedRules: [HighRiskOrder, PremiumApproval]
~~~

Traces then reveal which rule the resolver picked and why.

### 28.3. Never Edit Expected Results Just to Turn Tests Green

If outputs shift, verify whether it is an intentional business change or a regression. Update expectations only after responsible owners confirm.

### 28.4. Saving Bug Cases

A fixed bug should become a stable regression case. Keep minimal inputs, the offending rule version, and expected outcomes.

## 29. Common Mistakes

### 29.1. Testing Only Individual Rules

Rules may work individually yet conflict when matching together. Test rule sets and resolvers.

### 29.2. Checking Only the Final Outcome

The final outcome may look right because two bugs cancel out. For critical decisions, verify fired rules, traces, and side effects.

### 29.3. Ignoring No-Match Cases

Default behavior must be tested. Zero matching rules must never silently become a permitting decision.

### 29.4. Not Testing Boundaries

Values immediately before, at, and after thresholds are essential cases.

### 29.5. Using Non-Deterministic Data

Clocks, randomness, external APIs, and mutable data make tests flaky. Inject dependencies and pin fixtures.

### 29.6. Confusing Coverage with Correctness

Traversing 100% of rules does not prove expected behavior is right. Assertions, properties, and business tests are needed.

### 29.7. Ignoring Ordering and Priority

If semantics depend on order, test tie-breaking and conflicts. If independent, test order independence.

### 29.8. Testing Side Effects Against Production Services

This can generate real transactions or notifications. Use fakes, sandboxes, or test environments.

### 29.9. Not Maintaining a Regression Suite

Testing only new edits allows today's rule edit to break older scenarios undetected.

### 29.10. Not Versioning Engine and Rule Sets

Without knowing which rule versions and plugin versions tests ran against, outcomes are hard to reproduce.

## 30. Workflow for Building a Rule-Set Test Suite

A practical workflow may include:

1. **Define the decision contract:** inputs, outputs, context, and error semantics.
2. **Inventory rules:** IDs, conditions, actions, priorities, groups, and owners.
3. **Describe engine semantics:** first match, all match, agenda, priority, or stateful.
4. **Build decision tables:** cover key condition combinations.
5. **Select boundary tests:** thresholds, null, missing, arithmetic, dates/times, and units.
6. **Analyze interactions:** multiple rules matching simultaneously, conflicts, tie-breaking, and ordering.
7. **Create deterministic fixtures:** minimal data, fixed clocks, and mocked dependencies.
8. **Write tiered tests:** unit, component, integration, acceptance, and end-to-end.
9. **Add property and metamorphic tests:** check invariants and input relationships.
10. **Save golden and regression cases:** update only after changes are confirmed.
11. **Verify traces and side effects:** fired rules, reasons, commands, and audits.
12. **Run simulations:** compare new rule versions against baselines on representative data.
13. **Measure coverage and performance:** use multiple metrics rather than relying on a single number.
14. **Automate CI/CD:** run relevant tests when rules, schemas, engines, or plugins change.
15. **Version results:** store rule revisions, engine versions, fixtures, and reports.
16. **Maintain ownership:** assign business validators and technical maintainers.

## 31. Self-Assessment Questions

1. Why is testing individual rules in isolation insufficient to validate a whole rule set?
2. How do decision tables help turn business requirements into tests?
3. Distinguish rule coverage, condition coverage, and decision coverage.
4. Which values around a threshold should boundary value analysis test?
5. How does pairwise testing reduce combination counts, and what are its limits?
6. What must be tested when multiple rules match simultaneously?
7. How do priority and tie-breaking affect decisions?
8. When can order independence be tested?
9. What do idempotency and termination mean for a rule engine?
10. How does property-based testing differ from fixed-example tests?
11. When is metamorphic testing useful?
12. Why must decision traces be checked alongside final outcomes?
13. How do you test side effects without calling production services?
14. How do simulation and shadow evaluation help assess rule changes?
15. Which metadata must be stored to reproduce a test run?

## Conclusion

Rule set testing must verify both individual rules and how they cooperate to produce decisions. Decision tables, equivalence partitioning, boundary value testing, rule coverage, condition coverage, pairwise, property-based, and metamorphic testing expand verification reach. Conflict, priority, ordering, idempotency, and termination tests verify engine semantics when multiple rules participate.

A reliable test suite requires deterministic fixtures, specific expected results, explainable traces, side-effect controls, and a versioned regression suite. Simulation and shadow evaluation observe change impact over representative data prior to deployment. When testing is integrated into CI/CD with domain-owner sign-off, rule sets can evolve frequently while retaining proof of correctness, reproducibility, and clear risk visibility for every decision.
