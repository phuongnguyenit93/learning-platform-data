# Condition and Action Rules

## 1. What Is a Condition and Action Rule?

In a Domain-Specific Language (DSL) for rules and decisions, a **condition-action rule** describes an action to be performed when a condition is satisfied.

A rule typically takes the form:

~~~text
WHEN condition
THEN action
~~~

Example:

~~~text
rule "Discount for large orders"
  when order.total >= 2_000_000
  then order.discount = 0.10
~~~

The rule above expresses that when the order total reaches the specified threshold, the system applies a 10% discount.

A system can contain multiple rules:

~~~text
rule "Free shipping"
  when order.total >= 1_000_000
  then order.shippingFee = 0

rule "High value review"
  when order.total >= 10_000_000
  then order.requiresApproval = true
~~~

Each rule represents a relationship between a condition and an outcome. At runtime, the rule engine evaluates conditions against the current data, determines which rules are activated, and executes actions according to the defined orchestration policy.

A condition-action rule typically has the following components:

- **Name or ID:** a stable identifier for the rule.
- **Condition:** an expression or pattern to match.
- **Action:** an operation performed when the rule is selected.
- **Metadata:** description, group, owner, version, or source.
- **Execution attributes:** priority, enable/disable state, limits, or exclusion group.

Not every DSL includes all of these attributes. However, separating conditions, actions, and execution policies makes the rule model easier to understand, test, and maintain.

## 2. Condition-Action Rules and if-then Statements

A rule may look similar to an `if-then` statement in a programming language:

~~~text
if order.total >= 2_000_000:
    order.discount = 0.10
~~~

However, the two concepts are not necessarily the same.

| Characteristic | if-then statement | Condition-action rule |
|---|---|---|
| Location | Inside the program's control flow | Declared in a rule set |
| Orchestration | Usually follows statement order | Can be orchestrated by a rule engine |
| Activation | When execution reaches the statement | When the condition matches during evaluation |
| Multiple rules | Order is usually hardcoded | Can use agenda, priority, or conflict policy |
| Data | Usually reads variables in the current scope | Can match facts or domain objects |
| Management | Usually changed by editing code | Rule set can be managed, enabled/disabled, or versioned |

A simple DSL may compile each rule into an `if` branch. A more general rule engine can separate identifying eligible rules from selecting and executing rules.

### 2.1 When to Use if-then?

`if-then` is suitable when:

- The processing flow is linear and small.
- Evaluation order is already clear in code.
- Conditions change infrequently.
- Independent rule set management is not needed.

### 2.2 When to Use Rules?

Condition-action rules are suitable when:

- There are many independent business rules.
- Domain users need to read or configure rules.
- Multiple rules may match simultaneously.
- The rule set changes frequently.
- It is necessary to explain which rules fired.
- Versioning, priority, or rule groups need to be managed.

Do not put every simple condition into a rule engine if ordinary statements are already clear enough. A rule system adds overhead for matching, conflict resolution, fact lifecycle, and side-effect control.

## 3. General Structure of a Rule

A DSL may define syntax such as:

~~~text
rule "rule-id" {
  description: "Human-readable explanation"
  priority: 100
  enabled: true

  when:
    condition-expression

  then:
    action-statement
}
~~~

This is illustrative syntax. Another DSL may use keywords such as `when`/`then`, `if`/`do`, or `match`/`execute`.

### 3.1 Rule Identity

The display name helps users read the rule. A stable ID helps the system track the rule across renames, versions, and deployments.

Example:

~~~text
id: pricing.large-order-discount
name: "Large order discount"
~~~

Do not use the display name as a unique key if users can rename or translate it.

### 3.2 Description and Metadata

The description explains the purpose of the rule. Metadata may include:

- Business group.
- Owner.
- Effective date.
- Expiration date.
- Version.
- Source or ticket.
- Audit tags.

Metadata assists in governing the rule set, but it should not alter the condition or action unless explicitly defined.

### 3.3 Condition

A condition may be:

- A Boolean expression.
- A pattern matching facts.
- Multiple conditions combined with AND/OR/NOT.
- A condition with type constraints.
- A condition over data from multiple objects.

### 3.4 Action

An action may:

- Assign a value.
- Create or update a fact.
- Emit a decision result.
- Record a diagnostic or audit event.
- Send a message via an adapter.
- Invoke an authorized task.

The set of actions allowed by the DSL should be restricted. Allowing arbitrary code execution makes rules difficult to control, hard to test, and creates security risks.

## 4. Conditions and Boolean Expressions

Conditions typically return `true` or `false`:

~~~text
order.total >= 2_000_000
customer.tier == GOLD
customer.active == true
~~~

A rule is considered eligible when its condition expression is satisfied according to the DSL's semantics.

### 4.1 Comparisons

Common operators:

| Operator | Meaning |
|---|---|
| == | Equal |
| != | Not equal |
| > | Greater than |
| >= | Greater than or equal |
| < | Less than |
| <= | Less than or equal |
| in | Member of a set |
| matches | Matches a pattern |
| is null | Null value |

Exact semantics must be defined per data type. String comparisons may be case-sensitive or case-insensitive; monetary comparisons must account for currency and scale.

### 4.2 AND

AND requires all sub-conditions to be true:

~~~text
when customer.active
 and customer.tier == GOLD
 and order.total >= 2_000_000
~~~

### 4.3 OR

OR requires at least one sub-condition to be true:

~~~text
when customer.isEmployee
 or customer.hasPremiumMembership
~~~

### 4.4 NOT

NOT negates a condition:

~~~text
when not customer.blocked
~~~

With nullable or unknown data, the DSL must clearly define what `NOT unknown` evaluates to.

### 4.5 Grouping Conditions

Parentheses express precedence:

~~~text
when (customer.tier == GOLD or customer.tier == PLATINUM)
 and order.total >= 2_000_000
~~~

Do not rely on natural reading order if the grammar does not define explicit precedence.

## 5. Data Types in Conditions

Conditions must conform to the DSL's type system.

Valid examples:

~~~text
order.total >= 2_000_000 VND
customer.age >= 18
order.createdAt before today
~~~

Invalid examples if the DSL performs strict type checking:

~~~text
order.total >= "large"
customer.age >= "adult"
~~~

### 5.1 Type Checking

The compiler should check the types of operands and condition results before executing rules. A condition generally must have a Boolean type or a truth value type defined by the DSL.

### 5.2 Null and Missing

A field may:

- Not exist.
- Have a `null` value.
- Have a valid value.

If the DSL distinguishes between `missing` and `null`, conditions must preserve that distinction.

Example:

~~~text
when customer.email is missing
~~~

differs from:

~~~text
when customer.email is null
~~~

### 5.3 Three-Valued Logic

If a condition can be `true`, `false`, or `unknown`, the engine must define how to handle it. One option is to activate the rule only when the result is `true`; both `false` and `unknown` do not activate it, though they can be distinguished in diagnostics.

### 5.4 Domain Types

Types such as `Money`, `Duration`, `Date`, `Percentage`, and `Identifier` should have dedicated semantics. Do not convert everything into strings or doubles and compare them arbitrarily.

For example, comparing 100 USD with 100 EUR requires a currency conversion policy; if no exchange rate is available, the condition may be invalid.

## 6. Single-Object and Multi-Object Conditions

A simple rule may inspect a single object:

~~~text
when order.status == PENDING
then order.requiresReview = true
~~~

Another rule may correlate multiple objects:

~~~text
when customer.id == order.customerId
 and customer.riskScore >= 80
 and order.total > 5_000_000
then order.requiresApproval = true
~~~

The engine must determine which `customer` is linked to the `order` and how many object combinations satisfy the condition.

### 6.1 Pattern Matching

In a fact-based rule engine, conditions can declare patterns:

~~~text
when
  Customer(tier == GOLD, active == true)
  Order(customerId == Customer.id, total >= 2_000_000)
then
  applyGoldDiscount(Order)
~~~

Patterns specify which facts to look up and the constraints between them.

### 6.2 Binding

A condition can bind an object or value for reuse in the action:

~~~text
when
  customer: Customer(tier == GOLD)
  order: Order(customerId == customer.id, total >= 2_000_000)
then
  order.discount = calculateDiscount(customer, order)
~~~

Bindings must have clear scope and must not be confused with global variables or variables declared inside the action.

### 6.3 Number of Matches

A condition may match:

- No objects.
- One object.
- Multiple objects.
- Multiple combinations of objects.

The engine must define whether an activation is created per object, per combination, or per result group.

### 6.4 Duplicate Activation

If the same combination of facts is detected again, the engine needs a policy to avoid creating unintended duplicate activations. Fact identities and match tuples can be used as keys.

## 7. Rule Actions

The action is the part executed when a rule is activated and selected to run.

Example:

~~~text
rule "Block suspended customer"
  when customer.status == SUSPENDED
  then
    decision.allowed = false
    decision.reason = "Customer is suspended"
~~~

### 7.1 Value Assignment

An action can update a field:

~~~text
then order.discount = 0.10
~~~

It should be specified whether the field is mutable, who is allowed to write to it, and that the value type must match.

### 7.2 Creating Facts

A rule can create a new fact:

~~~text
then insert ApprovalRequired(order.id)
~~~

The new fact can cause another rule's condition to become true.

### 7.3 Updating Facts

If the rule engine maintains indexes for facts, updates must go through the engine's API so dependent conditions are re-evaluated.

Modifying an object directly without the engine's knowledge can leave indexes or activations stale.

### 7.4 Retracting Facts

An action can retract or delete a fact:

~~~text
then retract temporaryOffer
~~~

The engine must update matches that depend on the deleted fact.

### 7.5 Emitting Decisions

A rule can produce a result instead of mutating input:

~~~text
then emit Decision(
  outcome = APPROVE,
  reason = "All required checks passed"
)
~~~

This is usually easier to test and audit than mutating multiple shared objects.

### 7.6 Calling External Services

An action may send an email, call an API, or write to a database, but retry, timeout, transaction, and idempotency must be considered. External side effects complicate rule re-execution.

## 8. Condition Matching and Activation

In a rule engine, distinguish between:

- **Rule:** the definition of condition and action.
- **Match:** a set of facts satisfying the condition.
- **Activation:** a potential execution instance created from a specific rule and match.
- **Firing:** the execution of the activation's action.

Example:

~~~text
Rule: "Gold customer discount"

Facts:
  Customer(id=1, tier=GOLD)
  Order(id=10, customerId=1, total=2500000)
  Order(id=11, customerId=1, total=4000000)
~~~

If the condition matches each Order, the engine may create two activations:

~~~text
Activation A: rule + Customer(1) + Order(10)
Activation B: rule + Customer(1) + Order(11)
~~~

Both activations may wait together in the agenda.

### 8.1 Agenda

The agenda is the list of activations waiting to be executed. The rule engine uses conflict resolution to choose the next activation.

### 8.2 Matching Does Not Mean the Action Has Run

A condition may match while the activation has not yet been selected. It may also be cancelled before firing if facts change or a policy eliminates the activation.

### 8.3 Re-evaluation

When facts change, the engine must update dependent matches. It may add new activations, remove old ones, or keep activations if their matches remain valid.

### 8.4 Snapshot and Consistency

An activation needs to know which data state it was created from. If data changes before firing, the engine must decide whether to use the old snapshot, re-check the condition, or cancel the activation.

## 9. Conflict Resolution and Execution Order

Multiple rules may match simultaneously. The engine needs rules to select the next rule.

Example:

~~~text
rule "Standard discount"
  priority: 10
  when order.total >= 1_000_000
  then order.discount = 0.05

rule "Gold discount"
  priority: 50
  when customer.tier == GOLD
  then order.discount = 0.10
~~~

If both rules match, priority may determine which rule runs first. However, running first does not automatically mean the other rule will not run.

### 9.1 Salience or Priority

Some rule engines use salience/priority to order activations. A higher value may be prioritized, but the priority direction must be explicitly specified.

### 9.2 Tie-Breaking

If two activations have the same priority, the engine may use:

- Declaration order.
- Activation creation order.
- Fact recency.
- Rule group.
- Stable ID.
- A dedicated deterministic policy.

Results must not depend on the unstable iteration order of a `HashMap` or similar structure.

### 9.3 Conflict Policy

Common policies:

- First match wins.
- Highest priority wins.
- Run all matching rules.
- Exclusive group: only one rule in the group runs.
- Ordered evaluation: runs in declaration order.

Policy names alone are not enough; it is necessary to define how to handle cases where an earlier rule's action changes a later rule's condition.

### 9.4 Priority Does Not Replace Business Logic

If two rules conflict, raising priority only hides the issue if there is no clear business reason. It may be necessary to define exclusion groups or conditions so that the rules do not match together.

## 10. Firing and the Execution Cycle

A forward-chaining engine typically loops:

~~~text
Facts in working memory
          |
          v
Evaluate / update matches
          |
          v
Build activation agenda
          |
          v
Select next activation
          |
          v
Execute action (fire)
          |
          v
Update facts
          |
          +------> evaluate affected rules
~~~

The cycle continues until no matching activations remain, a limit is reached, or execution is halted.

### 10.1 Insert Facts

Load data into working memory so the rule engine can use it.

### 10.2 Match

The engine finds satisfied conditions. For large systems, an optimized matching network may be used to avoid re-evaluating every rule from scratch.

### 10.3 Agenda Selection

The engine selects an activation based on priority and conflict policy.

### 10.4 Fire

The engine executes the selected activation's action.

### 10.5 Update and Retract

An action may modify facts. These changes can create or cancel other activations.

### 10.6 Halt

The process ends when no activations remain to run, a halt command is encountered, a limit is reached, or an error occurs according to policy.

## 11. Forward Chaining and Backward Chaining

Condition-action rules are commonly used in forward chaining, though a rule DSL can support multiple reasoning modes.

### 11.1 Forward Chaining

Forward chaining starts from known facts and finds rules whose conditions match. Actions can create new facts, thereby triggering subsequent rules.

~~~text
Fact A
  |
  v
Rule 1: A -> B
  |
  v
Fact B
  |
  v
Rule 2: B -> C
  |
  v
Fact C
~~~

Suitable when events or new data arrive and the system needs to infer conclusions.

### 11.2 Backward Chaining

Backward chaining starts from a goal or query and finds rules that can prove that goal.

Example:

~~~text
Goal: customerEligible

To prove customerEligible:
  check customerActive
  check accountInGoodStanding
~~~

Suitable for queries like "why is this condition true?" or "what data is needed to prove the conclusion?".

### 11.3 Hybrid

A system can use forward chaining to update conclusions and backward chaining to explain or query goals. Semantics and recursion limits must be clearly defined.

## 12. Chaining and Dependencies Between Rules

Chaining occurs when one rule's action changes data so that another rule is activated.

Example:

~~~text
rule "Identify preferred customer"
  when customer.totalSpent >= 50_000_000
  then insert PreferredCustomer(customer.id)

rule "Offer premium support"
  when PreferredCustomer(customer.id)
  then customer.supportLevel = PREMIUM
~~~

The first rule creates the `PreferredCustomer` fact. The second rule matches that fact and updates `supportLevel`.

### 12.1 Positive Chaining

An action creates additional facts or makes conditions true, leading to new activations.

### 12.2 Negative Condition

A rule may depend on the absence of a fact:

~~~text
when not ApprovalRecord(order.id)
then insert ApprovalRequired(order.id)
~~~

When a new fact arrives, the negated condition may no longer be true. The engine must handle activations created from absence conditions.

### 12.3 Dependency Graph

Relationships between rules can be represented as:

~~~text
Rule A --creates CustomerRisk--> Rule B
Rule B --creates ManualReview--> Rule C
~~~

A dependency graph helps analyze ordering, cycles, and parallelization potential.

### 12.4 Do Not Assume Order from Rule Names Alone

A rule's name or position in a file does not automatically create a dependency. If rule B needs rule A's result, express it through facts, phases, or a dependency contract.

## 13. Loops and Termination Conditions

A rule set can trigger itself infinitely if an action creates conditions that cause the same rule or another rule to run again.

Example:

~~~text
rule "Increase score"
  when customer.score >= 0
  then customer.score = customer.score + 1
~~~

The condition remains true after each firing, so the rule can run forever.

### 13.1 No-loop

Some engines offer an option to prevent new activations of a rule caused by its own action. This is a useful convenience policy, not a substitute for system-wide loop analysis.

### 13.2 Activation Groups

An activation group can specify that when one rule in the group fires, the remaining activations are cancelled. This is useful for mutually exclusive choices.

### 13.3 Rule Firing Limit

The engine can enforce a maximum number of firings or inference steps for a single run.

### 13.4 Time Budget

Processing time can be bounded to prevent a rule set from consuming infinite resources. When the budget is exceeded, the engine must return a clear status rather than pretending full evaluation completed.

### 13.5 Cycle Detection

Fact state or fingerprints can be tracked to detect a repeating cycle. State comparison must consider semantically meaningful data, not just object identity.

### 13.6 Termination Policy

An execution may terminate due to:

- No activations remaining.
- Encountering `halt`.
- Reaching the firing limit.
- Exhausting the time budget.
- Cancellation.
- An unrecoverable error.

These outcomes must be distinguished in the response and audit.

## 14. Action Ordering and Side Effects

Actions can mutate state or interact with external systems. Therefore, execution order often matters.

Example:

~~~text
rule "Reserve inventory"
  when order.status == NEW
  then reserve(order.items)

rule "Charge payment"
  when order.inventoryReserved
  then charge(order.payment)
~~~

If `charge` runs before `reserve`, behavior may be incorrect.

### 14.1 Pure Actions and Effectful Actions

Pure actions only compute results without mutating external state. Effectful actions may write data, emit events, or call services.

Separating the two types helps with:

- Easier testing.
- Easier retries.
- Easier parallel execution of pure parts.
- Better transaction and error management.

### 14.2 Action Order

The DSL must define:

- In what order statements inside an action execute?
- What happens if the first statement succeeds but a later statement fails?
- Is there a rollback?
- Does execution continue with subsequent statements?

### 14.3 Transactions

If an action updates multiple records requiring consistency, it can execute within a transaction. The transaction boundary should be defined at the rule, activation, batch, or decision session level.

### 14.4 External Side Effects

Sending an email or calling an API does not automatically roll back when a rule fails. Consider the outbox pattern, idempotency keys, or workflow compensation.

### 14.5 Do Not Perform Side Effects in Conditions

Conditions may be evaluated multiple times as facts change. If a condition sends an email or increments a counter, the engine may repeat side effects unintentionally.

Keeping conditions pure and placing effects in actions makes semantics clearer.

## 15. Idempotency and Retry

A rule engine may re-execute an activation due to retries, session recovery, or at-least-once message processing.

An idempotent action is one whose repeated execution does not change the outcome beyond the first execution according to defined semantics.

For example, setting an order status to `APPROVED` is usually easier to make idempotent than adding an amount to a balance.

### 15.1 Idempotency Key

A key can be formed from rule ID, fact identity, and decision ID:

~~~text
idempotencyKey =
  ruleId + decisionId + factId
~~~

The system receiving the action can reject reprocessing the same key.

### 15.2 Retry Policy

Retries must specify:

- Which error types are retried.
- Maximum attempts.
- Backoff.
- Timeout.
- Idempotency.
- Behavior when retries are exhausted.

Do not retry every error, such as validation errors or permission errors.

### 15.3 At-Least-Once and Exactly-Once

In distributed systems, guaranteeing end-to-end exactly-once is usually difficult. In practice, at-least-once delivery is combined with idempotent processing and deduplication.

## 16. Decision Outcomes and Explanation

A rule system must not only execute; it must also explain why a decision was made.

Example:

~~~text
Decision: REVIEW_REQUIRED

Matched rules:
  - high-risk-customer
  - large-order-review

Facts:
  - customer.riskScore = 85
  - order.total = 12_000_000
~~~

### 16.1 Activation Trace

A trace can record:

- Which rules were evaluated.
- Which conditions matched.
- Which facts participated in the match.
- Which activations were created.
- Priority and firing order.
- Which actions ran.
- Which facts changed.

### 16.2 Explanation Tree

For complex decisions, an explanation tree can be displayed:

~~~text
REVIEW_REQUIRED
   |
   +-- high-risk-customer
   |      |
   |      +-- riskScore >= 80
   |
   +-- large-order-review
          |
          +-- total >= 10,000,000
~~~

### 16.3 Why Did a Rule Not Run?

The system can explain:

- The rule was disabled.
- Condition evaluated to false.
- Condition evaluated to unknown.
- No matching facts existed.
- Activation was eliminated by the conflict policy.
- Rule was outside its effective date.
- Rule was restricted by execution mode.

### 16.4 Audit

For critical decisions, store the rule version, input snapshot or reference, timestamp, actor, outcome, and reasons. Do not log personal data or secrets beyond audit requirements.

## 17. Rule Sets, Groups, and Scope of Application

A real-world system can have hundreds or thousands of rules. They need to be organized.

### 17.1 Rule Package

Packages group rules by domain or function:

~~~text
pricing/
  discounts.rules
  shipping.rules

risk/
  customer-risk.rules
  transaction-risk.rules
~~~

### 17.2 Rule Group

Groups can be used to:

- Run a rule set in phases.
- Enable/disable a group.
- Apply dedicated priority.
- Manage versions.
- Limit scope.

### 17.3 Effective Date

A rule can have effective start and end dates. Define the timezone, inclusive/exclusive boundaries, and behavior when the clock is unreliable.

### 17.4 Tenant or Organization Scope

In multi-organization systems, rules can apply per tenant. The engine must ensure facts from one tenant are not used to activate rules of another tenant.

### 17.5 Rule Inheritance

A rule group can inherit common rules and override certain attributes. Specify clearly whether overriding a condition/action replaces it entirely or merges partially.

### 17.6 Enablement

Enabling/disabling a rule should have explicit status and provenance. A disabled rule must not create activations even if its condition is true.

## 18. Decision Tables and Condition-Action Rules

A decision table represents multiple condition cases and outcomes in tabular form. It is often compiled into a rule set or decision logic.

Example:

| Customer tier | Order total | Discount |
|---|---:|---:|
| STANDARD | Under 1 million | 0% |
| STANDARD | 1 million or more | 5% |
| GOLD | Under 1 million | 5% |
| GOLD | 1 million or more | 10% |

### 18.1 Hit Policy

If multiple rows match simultaneously, a decision table needs a hit policy:

- Unique: only one row may match.
- First: use the first row in order.
- Priority: select the outcome with the highest priority.
- Any: multiple rows may match if outputs are equivalent.
- Collect: gather or aggregate multiple outcomes.

Exact names and semantics depend on the standard or DSL used.

### 18.2 Converting Tables to Rules

Each row can become a condition-action rule. However, the hit policy must be preserved during compilation; simply generating independent rules can alter results when multiple rows match.

### 18.3 When to Use Decision Tables?

Decision tables are suitable when:

- There are many simple condition combinations.
- Users need to view all cases at once.
- Gaps or overlaps need to be detected.

Condition-action rules are more flexible when actions are complex, chaining is involved, or interaction with facts is needed.

## 19. Rule Matching Performance

As the number of rules and facts grows, checking every condition on every fact can become very expensive.

### 19.1 Naive Evaluation

A simple engine may iterate over every rule and evaluate conditions whenever data changes. This is easy to implement, but cost grows with the number of rules and facts.

### 19.2 Indexing

Facts can be indexed by type, field, or value to quickly eliminate candidates that cannot match.

### 19.3 Rete-Style Network

Some rule engines use a Rete-style matching network to share test results across rules and update only affected parts when facts change.

Conceptual model:

~~~text
Facts
  |
  v
Type / attribute tests
  |
  v
Join nodes
  |
  v
Partial matches
  |
  v
Activations
~~~

Rete is a matching strategy, not a mandatory requirement for every rule DSL engine.

### 19.4 Incremental Matching

When a fact is updated, the engine can re-evaluate only nodes that depend on the changed fact type and field.

### 19.5 Cardinality

Joining multiple fact sets can produce a huge number of combinations. Joins must be bounded or optimized to avoid activation explosion.

### 19.6 Profiling

Useful metrics:

- Number of condition evaluations.
- Number of partial matches.
- Number of activations created/cancelled.
- Firing time per rule.
- Number of fact updates.
- Number of rule re-evaluations.

## 20. Determinism and Reproducibility

Given the same set of facts, the same rule version, and the same configuration, the engine should produce stable results if the contract requires deterministic execution.

### 20.1 Sources of Non-Determinism

- Collection iteration order.
- Current timestamp.
- Random numbers.
- Changing remote data.
- Parallel firing.
- Priority ties without a tie-breaker.
- Environment-dependent side effects.

### 20.2 Stable Ordering

If deterministic ordering is required, use priority and a stable tie-breaker such as rule ID or activation key.

### 20.3 Parallel Execution

Only run activations in parallel when they can be proven independent or have appropriate synchronization. Two actions writing the same fact can cause a race and non-deterministic results.

### 20.4 Execution Record

Store:

- Rule set version.
- Engine version.
- Input/fact snapshot reference.
- Configuration fingerprint.
- Clock or effective time.
- Execution policy.

This enables reproducing or explaining the decision later.

## 21. Testing Condition-Action Rules

Rules must be tested at multiple levels.

### 21.1 Condition Tests

Test conditions for:

- True.
- False.
- Null or unknown.
- Boundary values.
- Type mismatch.
- Missing facts.

### 21.2 Action Tests

Test actions for:

- Post-execution state.
- Facts inserted/updated/retracted.
- Diagnostics or decision outputs.
- Error handling.
- Idempotency on re-execution.

### 21.3 Rule Integration Tests

Create facts, run the engine, and verify:

- Activations are created properly.
- Rules fire the expected number of times.
- Conflict policy is respected.
- Chaining produces expected results.
- No infinite loops occur.

### 21.4 Negative Tests

Verify rules do not activate when:

- Condition is false.
- Rule is disabled.
- Fact belongs to another tenant.
- Rule has not reached its effective date.
- A required field is missing.

### 21.5 Conflict Tests

Create scenarios where multiple rules match and verify ordering, exclusivity, or collect policy.

### 21.6 Property-Based Tests

Generate many inputs within the value domain and check invariants:

~~~text
for every order:
  discount >= 0
  discount <= configuredMaximum
~~~

### 21.7 Regression Tests

Save critical decision cases alongside the rule version to detect unintended behavioral changes after modifying rules or the engine.

## 22. Diagnostics and Errors in Rules

The compiler should detect errors before execution:

- Rule missing a condition or action.
- Condition not returning a valid Boolean/truth value.
- Undeclared variable or fact.
- Incompatible comparison types.
- Action writing to a read-only field.
- Duplicate rule ID.
- Wrong priority type.
- Non-existent dependency or group.
- Disallowed action.

Diagnostic example:

~~~text
Error: Condition must produce a Boolean value.
Rule: pricing.gold-discount
Expression: order.total + customer.tier
~~~

### 22.1 Runtime Errors

Runtime errors may include:

- Fact deleted prior to firing.
- External service unavailable.
- Action timeout exceeded.
- Transaction failure.
- Value no longer satisfies an invariant.

### 22.2 Rule-Level Error Policy

The engine must specify how to handle an action error:

- Halt the entire session.
- Cancel the current activation and continue.
- Retry according to policy.
- Send the activation to a dead-letter or error queue.

Errors from critical rules must not be silently ignored.

### 22.3 Source Location

Each rule and expression should retain its source range so diagnostics point to the exact line, column, or node causing the error.

## 23. Security and Action Execution Permissions

Condition-action rules can execute critical actions. A malicious or misconfigured rule can modify data, send messages, or call unintended endpoints.

Principles:

- Only allow actions on an allowlist.
- Do not execute arbitrary code from untrusted rule files.
- Verify permissions of the rule author or deployer.
- Restrict fact access by tenant and scope.
- Limit firing counts and execution time.
- Validate data before executing actions.
- Audit rule versions and action results.
- Do not write secrets into traces.

### 23.1 Capability-Based Actions

Actions can be divided into capabilities:

~~~text
read-order
update-decision
publish-event
send-notification
~~~

A rule may only use granted capabilities. A discount-calculation rule does not necessarily need permission to send emails or delete data.

### 23.2 Sandbox

If actions contain scripts, the sandbox must restrict files, network, reflection, threads, and resources. Running a script in a separate interface or class loader does not automatically create a secure sandbox.

### 23.3 Separation of Duties

The rule author, approver, and deployer may be separate roles for sensitive decisions.

## 24. Common Pitfalls

### Conditions with Side Effects

Conditions are evaluated multiple times and may repeatedly send notifications or mutate state.

**Remedy:** Keep conditions pure; place side effects in actions.

### Unspecified Conflict Policy

Multiple rules match and overwrite results in an unclear order.

**Remedy:** Define agenda, priority, tie-breakers, and exclusion groups.

### Treating Priority as Mutual Exclusion

A high-priority rule runs first, but a lower-priority rule can still run afterward.

**Remedy:** Use an exclusive group or a first-match policy if only one rule is allowed.

### Actions Updating Facts Outside the Engine

The engine does not know data changed, so match indexes become stale.

**Remedy:** Update through the working-memory API or an invalidation mechanism.

### Uncontrolled Loops

An action creates conditions that infinitely re-trigger the same rule.

**Remedy:** Perform dependency analysis, use no-loop, firing limits, and cycle detection.

### Calling External Services Directly in Actions Without Idempotency

Retries can send emails or deduct money multiple times.

**Remedy:** Use idempotency keys, outbox, transactions, or compensation.

### Not Preserving Rule Versions

Hard to explain why an old decision differs from a current decision.

**Remedy:** Store the rule set version and execution metadata.

### Confusing No-Match with Error

No matching rule can be a valid result; an execution error is a different state.

**Remedy:** Define separate result types and diagnostics.

### Parallel Execution with Shared State

Actions writing the same fact can race.

**Remedy:** Analyze dependencies and parallelize only when safe.

## 25. Workflow for Designing Condition-Action Rules

When designing a rule or rule set, follow these steps:

1. **Identify business objective:** Which decision or reaction needs to be described?
2. **Identify facts:** What data serves as input, and what are their identities and scopes?
3. **Write conditions:** Expressions, types, null semantics, and bindings.
4. **Write actions:** Required outputs or state changes.
5. **Identify effects:** Are actions pure or do they have side effects?
6. **Assign rule identity and metadata:** ID, description, owner, and version.
7. **Define conflict policy:** Priority, order, exclusivity, or collect.
8. **Analyze chaining:** Do actions create or delete facts that trigger other rules?
9. **Control termination:** Firing limits, timeouts, and cycle policies.
10. **Define transaction/idempotency:** How are retries and errors handled?
11. **Design explanation:** Record matches, firings, and decision reasons.
12. **Check permissions:** Which capabilities are actions allowed to access?
13. **Write tests:** Boundary, no-match, conflict, chaining, and regression tests.
14. **Version and deploy:** Maintain reproducible rule set snapshots.

## 26. Comprehensive Example: Order Approval Decision

Suppose a DSL receives facts:

~~~text
Customer(id, tier, riskScore, active)
Order(id, customerId, total, status)
~~~

Rule set:

~~~text
rule "Reject inactive customer"
  priority: 100
  when
    customer: Customer(active == false)
    order: Order(customerId == customer.id, status == NEW)
  then
    emit Decision(order.id, REJECT, "Customer is inactive")

rule "Require review for high risk"
  priority: 80
  when
    customer: Customer(riskScore >= 80)
    order: Order(customerId == customer.id, status == NEW)
  then
    emit Decision(order.id, REVIEW, "Risk score is high")

rule "Approve standard order"
  priority: 10
  when
    customer: Customer(active == true, riskScore < 80)
    order: Order(customerId == customer.id, total < 10_000_000, status == NEW)
  then
    emit Decision(order.id, APPROVE, "Standard checks passed")
~~~

### 26.1 Matching

The engine finds `Customer` and `Order` pairs with a matching `customerId` relationship, then evaluates the remaining conditions.

### 26.2 Conflict

If a customer is inactive and also has a high `riskScore`, the first two rules may both match. Priority can make the reject rule run first, but it must be clearly specified whether the review rule is still permitted to run.

If only one result is allowed to exist, use an exclusive group or design conditions so the rules are mutually exclusive.

### 26.3 Action

The rules emit a `Decision` instead of directly mutating multiple fields on `Order`. `Decision` has an outcome and reason, aiding auditing and testing.

### 26.4 No Match

If no rule matches, the engine returns a `NO_DECISION` status or applies a default handler per contract. Do not implicitly treat no-match as `APPROVE`.

### 26.5 Explanation

The result can include rule ID, version, matched facts, and condition evaluations so operators understand why the order was rejected, reviewed, or approved.

## 27. Self-Check Questions

1. What components does a condition-action rule consist of?
2. How does a condition-action rule differ from an `if-then` statement in code?
3. How are AND, OR, and NOT conditions evaluated?
4. Why are type checking and null semantics necessary for conditions?
5. Distinguish between rule, match, activation, and firing.
6. What roles do the agenda and conflict resolution play?
7. Does priority automatically prevent other rules from running?
8. How do forward chaining and backward chaining differ?
9. How do `insert`/`update`/`retract` fact actions affect activations?
10. Why should conditions be pure and side effects placed in actions?
11. How can chaining create an infinite loop?
12. What problems do `no-loop`, activation groups, and firing limits solve?
13. How does idempotency help handle retries?
14. How do decision table hit policies affect outcomes?
15. How does Rete-style matching improve performance?
16. What information is needed in an execution trace to explain a decision?
17. Why must the rule set version and input snapshot be stored?
18. What measures restrict dangerous or unauthorized actions?

Condition-action rules separate business descriptions from execution orchestration mechanisms. When conditions have clear types and semantics, actions are controlled, conflict policies are published, and the activation lifecycle is managed, a DSL can express complex decisions in a way that is easy to explain, test, and operate.
