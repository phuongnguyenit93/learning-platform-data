# Conflicts Between Rules

## 1. What Is a Conflict Between Rules?

In a rule and decision DSL, a program typically consists of multiple rules describing conditions and actions. When data changes, multiple rules may satisfy their conditions simultaneously. The rule engine must decide which rule executes first, which rules are deferred, which rules are excluded from the processing pass, and when evaluation terminates.

**Rule conflict** is the situation where two or more rules are simultaneously eligible for consideration or attempt to affect the same state, requiring the engine to apply a policy to select, order, or coordinate them.

Example:

~~~text
rule "premium-discount" {
    when customer.tier == "PREMIUM"
    then order.discount = 20
}

rule "campaign-discount" {
    when order.campaign == "SUMMER"
    then order.discount = 15
}
~~~

If the customer belongs to the `PREMIUM` tier and the order participates in the `SUMMER` campaign, both rules can be activated. Both write to `order.discount` but supply different values. The engine needs rules to determine the outcome: prioritize one rule, combine the two discounts via a formula, reject conflicting cases, or delegate to an aggregate decision rule.

A conflict is not necessarily an error. Many systems are designed to allow multiple rules to match together. The issue is whether the engine has a clear, explainable handling policy that produces outcomes aligned with domain semantics.

## 2. Distinguishing Match, Activation, Firing, and Conflict

The following concepts commonly appear in rule engines:

- **Match:** a dataset or event satisfying a rule's pattern and condition.
- **Activation:** a rule execution opportunity created from a specific match.
- **Conflict set:** the set of activations currently waiting to be processed.
- **Agenda:** the structure managing the order and state of activations.
- **Firing:** the act of executing the `then`/action part of a rule.
- **Conflict resolution:** the policy for selecting the next activation from the conflict set.

Example with three rules:

~~~text
rule "check-age" {
    when customer.age >= 18
    then customer.adult = true
}

rule "verify-email" {
    when customer.emailVerified == true
    then customer.verified = true
}

rule "enable-account" {
    when customer.adult == true and customer.verified == true
    then customer.enabled = true
}
~~~

If age and email satisfy the first two rules, the engine can create two activations. When one rule fires and updates state, the third rule can become eligible. The conflict set can change after each firing.

A rule may match without firing because:
- The activation has lower priority.
- Another activation was selected first.
- The activation was eliminated by a group or agenda policy.
- The condition is no longer true after data changed.
- The rule already fired for the same dataset and the engine applies loop prevention.
- Execution was halted or cancelled.

Therefore, the number of matched rules should not be treated as the number of executed rules.

## 3. Types of Conflicts

### 3.1. Selection Conflict (Agenda Conflict)

Multiple activations are waiting to be processed. The engine must select the next activation by priority, recency, salience, order, or another strategy.

For example, two rules match simultaneously, yet only one rule fires first. This is an execution-order conflict, even when their actions do not write to the same data.

### 3.2. Update Conflict (Write Conflict)

Multiple rules update the same key or the same object field.

~~~text
rule "set-high-risk" {
    when transaction.amount > 100000
    then transaction.risk = "HIGH"
}

rule "set-low-risk-for-member" {
    when customer.member == true
    then transaction.risk = "LOW"
}
~~~

If both conditions are true, the final value may depend on firing order. This indicates a need to specify precedence or change the decision model so only one place owns the `risk` outcome.

### 3.3. Side-Effect Conflict

Two rules may invoke incompatible external actions, such as:
- One rule approves payment while another cancels the transaction.
- One rule sends an approval email while another sends a rejection email.
- One rule creates a reservation while another releases the reservation.

Side effects are harder to reverse than in-memory data updates. Therefore, arbitrary firing order must not decide external actions.

### 3.4. Decision Outcome Conflict

Multiple rules produce different business decisions without directly writing to the same field. For example, one rule returns `ALLOW`, while another returns `DENY`. The engine needs a combination policy such as `deny-overrides`, `permit-overrides`, or an ordered decision table.

### 3.5. Data and Fact Conflict

In a production system, one rule may retract or update a fact that another activation relies on. The old activation may no longer be valid. This is a conflict over data freshness and consistency.

### 3.6. Resource Conflict

Multiple rules request a limited resource, such as a limit, quota, slot, or inventory. Arbitration based on reservations, transactions, or business ordering is needed. Ordering activations alone is insufficient to guarantee quotas are not exceeded under concurrency.

## 4. Conflict Set and Agenda

### 4.1. Conflict Set

The conflict set is the set of activations currently eligible to fire. An activation is typically associated with:
- Rule ID and rule version.
- Match or fact tuple.
- Salience/priority.
- Creation timestamp.
- Agenda group or activation group.
- State of related facts.
- Metadata used for conflict resolution.

Example:

~~~text
Conflict set
------------------------------------------------
Activation A: premium-discount, salience 20
Activation B: campaign-discount, salience 10
Activation C: audit-order, salience  5
~~~

If the engine runs higher salience first, activation A is selected first. However, that policy only determines order; it does not resolve two rules writing `discount` if the second rule still proceeds to fire.

### 4.2. Agenda

The agenda manages pending, cancelled, or processed activations. An engine may use a priority queue, ordered list, or specialized structure.

An agenda can support:
- Adding new activations.
- Removing invalid activations.
- Sorting according to conflict strategy.
- Pausing or activating groups.
- Preventing an activation from repeating per policy.
- Explaining why an activation was selected.

### 4.3. Execution Loop

A conceptual forward-chaining loop:

~~~text
Load facts and rules
       |
       v
Match rules against facts
       |
       v
Build conflict set
       |
       v
Select activation via agenda
       |
       v
Fire rule action
       |
       v
Update / insert / retract facts
       |
       v
Recompute affected matches
       |
       +------> activations left? ----+
       |                              |
       +---------- yes ---------------+
                      |
                      v
                 Select next
                      |
                     no
                      v
                   Complete
~~~

After each firing, the conflict set can change. A previously matched rule may lose its condition, while another rule may be activated by a new fact.

### 4.4. Agenda Is a Mechanism, Policy Is a Rule

The agenda is where activations are managed. The conflict resolution policy specifies how to order or select them. Do not equate the agenda data structure with business policy.

## 5. Salience and Priority

### 5.1. Salience

Salience is a priority value attached to a rule or activation in some rule engines. Higher values are typically selected first, though the exact priority direction depends on the engine.

Example:

~~~text
rule "block-fraud" salience 100 {
    when transaction.fraudScore >= 90
    then transaction.status = "BLOCKED"
}

rule "apply-reward" salience 20 {
    when customer.rewardEligible
    then grantReward(customer)
}
~~~

If both activations exist and the engine picks higher salience first, `block-fraud` fires first.

### 5.2. Fixed Priority and Dynamic Priority

Priority may be:
- Fixed in the rule definition.
- Configured externally.
- Computed from matched data.
- Computed from business policy or context.

Dynamic priority is flexible but can be hard to predict. If priority values change when facts change, the engine must specify when to recompute and how to update the agenda.

### 5.3. Do Not Use Priority to Mask Semantics

If two rules conflict on the same decision, setting priority only resolves ordering. If the lower-priority rule still fires afterward, it can overwrite the earlier rule's outcome.

You may need to:
- Use an activation group so only one rule is selected.
- Use mutually exclusive conditions.
- Use a synthesizing/aggregating rule.
- Halt or cancel remaining activations after a decision.
- Design actions not to overwrite finalized outcomes.

### 5.4. Priority and Fairness

If one rule always has high priority, low-priority rules can be delayed indefinitely. This is starvation. If the system requires all valid activations to eventually be processed, a fairness policy or limit on continuous preemption is needed.

## 6. Conflict Resolution Strategies

No single strategy fits every DSL. Common options:

| Strategy | Principle | Suitable Use Case |
|---|---|---|
| Salience/priority | Higher-priority activation runs first | Urgent rules or ordered policies |
| Recency | Prioritizes activations linked to recently updated facts | Forward-chaining driven by fresh data |
| Specificity | Prioritizes rules with more specific conditions | Exception rules vs. general rules |
| Rule order | Uses declaration or configuration order | Small rule sets with specified ordering |
| Agenda group | Processes only the currently active group | Phasing or domain separation |
| Activation group | Rules in the group are mutually exclusive | Selecting one outcome in a decision group |
| Custom comparator | Compares using domain policy | Decisions with custom criteria |
| Random/tie-break | Selects by secondary or random order | Only when semantics allow and under control |

### 6.1. Salience Ordering

Sort activations by priority. If equal, a deterministic tie-breaker such as sequence number or rule ID is required.

### 6.2. Recency

Prioritizes activations with recently updated facts. This can be useful in event-reactive systems, though the newest data is not always the most important from a business perspective.

### 6.3. Specificity

A rule with more conditions or narrower patterns may be considered more specific. However, counting conditions does not always measure true specificity. Two predicates of differing complexity can carry different semantics.

If specificity is used, define how it is measured precisely and test boundary cases.

### 6.4. Rule Order

Some engines use declaration order or file order as a tie-breaker. This is easy to understand for small rule sets, but can alter outcomes when users simply move a rule in a file.

If rule order carries business meaning, express it explicitly in the DSL or decision table.

### 6.5. Custom Conflict Resolver

A DSL can provide a custom strategy:

~~~java
interface ConflictResolver {
    Activation selectNext(List<Activation> candidates);
}
~~~

A resolver can examine tenant, event type, deadline, risk level, or domain criteria. Ensure the resolver is deterministic, time-bounded, and side-effect free.

### 6.6. Tie-Breaking

If two activations match on all priority criteria, specify a tie-breaker. A stable rule ID, activation sequence, or published ordering can be used. Do not rely on unstable collection iteration order.

## 7. Mutual Exclusion and Activation Groups

### 7.1. Mutually Exclusive Conditions

Conditions can be designed so two rules cannot match together:

~~~text
rule "approve" {
    when order.risk == "LOW"
    then decision = "APPROVE"
}

rule "reject" {
    when order.risk == "HIGH"
    then decision = "REJECT"
}
~~~

If `risk` holds only one value at evaluation time, the two conditions are mutually exclusive.

However, if conditions overlap or data can change between evaluations, conflict potential still must be checked.

### 7.2. Activation Group

Some engines support activation groups, also known as XOR-style ruleflow groups or exclusion groups. When one activation in the group fires, other activations in the same group can be cancelled.

Example:

~~~text
activation-group "payment-decision"

rule "approve-payment" {
    when payment.eligible
    then decision = "APPROVE"
}

rule "reject-payment" {
    when payment.blocked
    then decision = "REJECT"
}
~~~

The syntax is illustrative. Exact behavior depends on the engine: the group may cancel other activations after one rule fires, without necessarily preventing new activations from being created later.

### 7.3. Agenda Group

Agenda groups partition rules by processing group. Only the currently focused group is processed in some engines.

Example phases:
1. Validate input.
2. Calculate eligibility.
3. Determine decision.
4. Apply side effects.

Agenda groups help organize staged execution order, but they do not replace validation and conflict policies within each group.

### 7.4. Ruleflow Group

Ruleflow groups typically bind rule execution to a process or workflow. A flow can activate the corresponding rule group at each node. Distinguish between:
- Agenda group: agenda focus.
- Activation group: activation exclusion.
- Ruleflow group: rule group tied to a flow or phase.

Names and semantics may vary across engines.

## 8. No-loop, Refraction, and Preventing Rule Loops

### 8.1. Self-Reactivating Rules

A rule can mutate a fact causing itself to match again:

~~~text
rule "normalize-status" {
    when order.status == "new"
    then order.status = "NEW"
}
~~~

If the engine treats the update as a new change even when the value did not change, the rule can produce repeated activations.

### 8.2. No-loop

Some engines provide a `no-loop` attribute to prevent a rule from reactivating itself due to its own action. This is an engine-specific policy, not a general solution for all loops.

### 8.3. Refraction

Refraction is a mechanism preventing the same rule from firing repeatedly on the same tuple or fact set in a cycle, unless relevant conditions change according to the engine's semantics.

Refraction helps prevent infinite loops, but requires defining clearly:
- Tuple identity.
- When an activation is considered fired.
- Which fact updates allow the activation to be recreated.
- When firing history resets.

### 8.4. Lock-on-Active

Some engines have a mechanism like `lock-on-active` to prevent new activations from being created while an agenda/ruleflow group is active, according to engine-specific rules. This is a tool for controlling loops and reactivation, whose semantics must be understood before enabling.

### 8.5. Idempotent Actions

Idempotent actions can run multiple times without changing the final outcome unexpectedly. For instance, setting a status to a fixed value is usually easier to control than incrementing a counter or sending an email.

For side effects, use idempotency keys, transactions, or outboxes to handle retries and repeated firings safely.

## 9. Conflicts Between Rules That Mutate Facts

In forward chaining, a rule action can:
- Assert a new fact.
- Update an existing fact.
- Retract a fact.
- Mutate object state.
- Emit events for other rules.

These changes require updating the conflict set.

### 9.1. Stale Activations

An activation created from a fact in an old state may become invalid after another rule updates that fact. The engine must re-check or invalidate that activation.

For example, Rule A activates because `order.status` is `PENDING`. Rule B changes `status` to `CANCELLED`. Activation A must not proceed to approve the order based on the old `PENDING` state.

### 9.2. Truth Maintenance

A truth maintenance system tracks which facts were derived from which facts or rules. When a premise is retracted, derived facts may need to be retracted.

Without this mechanism, the rule engine may retain conclusions that are no longer true after source data changes.

### 9.3. Dependency-Aware Re-Evaluation

The engine can track dependencies from rule conditions to facts/properties. When a fact changes, only affected rules need to be re-evaluated.

This improves performance and helps identify which activations need cancellation.

### 9.4. Atomic Updates

If an action updates multiple related fields, other rules should not observe an invalid intermediate state. Transactions or batch commits can be used to update facts atomically.

## 10. Conflicts in Decision Tables

A decision table expresses conditions and outcomes in rows/columns. A conflict occurs when multiple rows match a single input.

Example:

| Rule | Customer tier | Amount | Decision |
|---|---|---:|---|
| R1 | PREMIUM | > 1000 | APPROVE |
| R2 | Any | > 5000 | MANUAL_REVIEW |
| R3 | BLOCKED | Any | REJECT |

A `PREMIUM` customer with amount 6000 can match both R1 and R2. If the customer is also `BLOCKED`, R3 can match simultaneously.

### 10.1. Hit Policy

A decision table can define a hit policy to specify how multiple matching rows are handled. Common types in decision models:
- **Unique:** at most one row may match; more than one is an error.
- **Any:** multiple rows may match if outcomes are equivalent per policy.
- **First:** selects the first row in table order.
- **Priority:** selects the outcome with the highest priority according to a defined priority order.
- **Rule order:** returns or executes outcomes in row order.
- **Collect:** collects multiple outcomes.
- **Output order:** collects outcomes in output priority order.

Exact names and semantics depend on the standard or engine. Clearly define the DSL's hit policies rather than relying solely on familiar names.

### 10.2. Unique and Any

`Unique` catches table designs with unintended overlap. `Any` allows multiple rows to match if outputs are equivalent. This is useful when declaring different conditions that lead to the same outcome.

### 10.3. First and Priority

`First` depends on row order; `Priority` depends on output priority order or a defined ranking. They are not the same: the first row does not necessarily have the highest-priority output.

### 10.4. Collect

`Collect` is used when multiple rules contribute to an aggregate result, such as a list of reasons or validation errors. Specify ordering, deduplication, and how conflicting elements are handled.

### 10.5. Overlap Checking

Decision tables can be statically analyzed to find:
- Two rows that can match simultaneously.
- An input region matched by no row.
- Two rows matching simultaneously with different outputs.
- A row shadowed by another row.
- Unsatisfiable conditions.

Overlap analysis detects conflicts before runtime.

## 11. Decision Aggregation Policies

It is not always appropriate to select just one rule. Some domains require aggregating multiple outcomes.

### 11.1. Deny-Overrides

If any rule produces `DENY`, the final outcome is `DENY`. Other `ALLOW` results cannot override it.

Suitable for certain authorization policies or safety controls.

### 11.2. Permit-Overrides

If there is at least one `PERMIT` result, the policy can return `PERMIT` despite other `DENY` results. Use only when business semantics truly allow it.

### 11.3. First-Applicable

Selects the first rule whose condition matches in policy order. Order must be versioned and reviewed because changing position can change decisions.

### 11.4. Consensus or Quorum

Some systems require multiple rules or evaluators to agree. For example, at least two out of three policy modules must approve.

Specify:
- Required vote count.
- How abstentions are handled.
- How timeouts are handled.
- Outcome when an evaluator is missing.
- How each vote's reason is recorded.

### 11.5. Weighted Score

Points or weights from multiple rules can be summed to produce a score. Conflict is thereby transformed into an aggregation problem. Define weights, thresholds, missing-input handling, and explanation of each rule's contribution.

## 12. Preventing Conflicts by DSL Design

It is best to clarify semantics so conflicts do not arise unintentionally.

Common approaches:

1. **Mutually exclusive conditions:** design non-overlapping predicates.
2. **Explicit priority:** define priority order with business meaning.
3. **Decision table hit policy:** publish how multiple matching rows are handled.
4. **Rule groups:** separate phases or exclusive groups.
5. **Single-writer principle:** only one rule is responsible for writing a decision field.
6. **Centralized decision rule:** multiple rules supply facts, one rule synthesizes the outcome.
7. **Explicit conflict result:** return a `CONFLICT` status instead of picking implicitly.
8. **Static overlap analysis:** detect rules that can match simultaneously before deployment.

### 12.1. Single-Writer Principle

If multiple rules write `transaction.status`, the outcome depends on order. You can design it so:
- Evaluation rules write separate recommendations.
- One final decision rule reads the recommendations.
- A single action updates `transaction.status`.

Example:

~~~text
rule "fraud-signal" {
    when transaction.fraudScore > 80
    then addRecommendation("BLOCK")
}

rule "credit-signal" {
    when customer.creditScore > 700
    then addRecommendation("ALLOW")
}

rule "final-decision" {
    when recommendations.available
    then transaction.decision = resolve(recommendations)
}
~~~

This makes it clear where the final decision is produced.

### 12.2. Explicit Conflict State

If two outcomes are incompatible, the DSL can represent:

~~~text
decision.status = "CONFLICT"
decision.reasons = ["RULE-A", "RULE-B"]
~~~

The application can ask a user or a dedicated policy to resolve it. This is usually safer than silently choosing an unjustified result.

## 13. Complete Example: Conflict in Order Processing

Suppose a system has the following rules:

~~~text
rule "fraud-block" salience 100 {
    when order.fraudScore >= 90
    then order.decision = "REJECT"
}

rule "vip-approve" salience 50 {
    when customer.tier == "VIP" and order.amount < 5000
    then order.decision = "APPROVE"
}

rule "large-order-review" salience 40 {
    when order.amount >= 5000
    then order.decision = "MANUAL_REVIEW"
}
~~~

### 13.1. Input

~~~text
customer.tier = "VIP"
order.amount = 7000
order.fraudScore = 95
~~~

Matching rules:
- `fraud-block` because `fraudScore >= 90`.
- `large-order-review` because `amount >= 5000`.
- `vip-approve` does not match because `amount` is not less than 5000.

Initial conflict set:

~~~text
1. fraud-block          salience 100
2. large-order-review   salience 40
~~~

### 13.2. If the Engine Uses Priority Alone

`fraud-block` fires first and sets `decision` to `REJECT`. Afterward, `large-order-review` can still fire and overwrite it to `MANUAL_REVIEW` if the engine does not cancel remaining activations.

Therefore, priority alone does not guarantee the final decision.

### 13.3. If Using an Activation Group

If both decision rules belong to the same activation group, when one rule fires, the remaining activation can be cancelled according to engine semantics. In that case, `REJECT` is preserved.

However, ensure the activation group has the right scope and no new activation appears afterward to alter the decision.

### 13.4. If Using a Central Decision

Another approach is having rules emit recommendations:

~~~text
fraud-block      -> BLOCK
large-order      -> REVIEW
vip-approve      -> ALLOW
~~~

Then a resolver has the policy:

~~~text
if any recommendation == BLOCK:
    decision = REJECT
else if any recommendation == REVIEW:
    decision = MANUAL_REVIEW
else if any recommendation == ALLOW:
    decision = APPROVE
else:
    decision = NO_DECISION
~~~

The outcome is determined by the aggregation policy, independent of the order in which actions write to the same field.

### 13.5. Explainability

The decision result should record:
- Matched rules.
- Fired rules.
- Eliminated or cancelled rules.
- Priority and groups.
- Each rule's recommendation.
- Applied aggregation policy.
- Final outcome and reason codes.

Operators can explain why the order was `REJECT` even though `large-order-review` also matched.

## 14. Determinism and Reproducibility

A rule engine is deterministic if the same input facts, rule version, configuration, and execution context produce the same sequence of observable decisions.

Sources of non-determinism:
- Unstable tie-breaking.
- Collection iteration order.
- Timestamps or randomness used in comparators.
- Concurrent firing.
- Side effects mutating external data.
- Remote data changing between evaluations.
- Rule priority changing with unversioned mutable state.

For reproducibility:
- Specify ordering and tie-breaking.
- Record rule version and input snapshot.
- Record the conflict strategy.
- Pin external data or versions.
- Avoid randomness in conflict resolvers.
- Save activation/firing traces.
- Attach an execution ID and configuration snapshot.

If the engine supports parallel firing, define semantics when two actions update the same fact. Use locks, optimistic concurrency, transactions, or non-conflicting action design.

## 15. Termination, Starvation, and Fairness

### 15.1. Termination

A rule engine needs clear termination conditions. A rule can create facts causing itself or another rule to match again, leading to a loop.

Example:

~~~text
rule "increase-level" {
    when account.level < 10
    then account.level = account.level + 1
}
~~~

This rule can fire multiple times until `level` reaches 10. This is bounded iteration if the value increases properly and has a limit. If the action does not change state or changes it cyclically, the engine may never terminate.

### 15.2. Starvation

If low-priority activations are continuously pushed down by new high-priority activations, they may never fire.

Starvation can be mitigated by:
- Aging: increasing effective priority over waiting time.
- Limiting consecutive selections of a single group.
- Allocating processing budgets per group.
- Deadlines or timeouts.
- Emitting alerts on backlogged activations.

### 15.3. Fairness

Fairness ensures eligible activations get a chance to be processed according to policy. Fairness can matter in multi-tenant or multi-event-type systems.

Balance business priority against fairness. Not every system requires fair scheduling, but if required, it must be tested.

### 15.4. Firing Limits

You can limit:
- Number of activations fired in an execution.
- Maximum duration.
- Chain depth.
- Number of times a rule fires for the same tuple.
- Number of facts created.

When a limit is hit, the engine must return a clear status such as `RULE_LIMIT_EXCEEDED` rather than treating the execution as normally completed.

## 16. Concurrency and Transactions

When multiple threads or workers process activations concurrently, conflict resolution becomes more complex.

### 16.1. Parallel Firing

Two activations can run in parallel if their actions are independent. However, if both write to the same fact or call services with side effects, outcomes may depend on race conditions.

The engine must:
- Analyze dependencies between actions.
- Lock or serialize when updating the same resource.
- Use optimistic version checks.
- Run transactions for fact updates.
- Check conflicts before committing.
- Specify how to retry when a transaction fails.

### 16.2. Read-Write Conflicts

Can be categorized as:
- Read-read: generally safe to run in parallel.
- Read-write: read results may become stale.
- Write-write: requires arbitration or merging.
- External side effects: require idempotency and appropriate transaction boundaries.

### 16.3. Serializable Execution

If sequential-equivalent semantics are required, the engine can serialize conflicting actions. The entire engine does not have to run single-threaded; only dependent activations need serialization.

### 16.4. Event Sourcing and Replay

If the engine stores fact changes and rule firings as an event log, it can replay them for investigation. Events need deterministic ordering and must include rule versions along with the conflict policy.

Replay must distinguish recomputation from re-emitting side effects. Emails must not be re-sent, payments re-charged, or reservations re-created merely from replaying logs.

## 17. Diagnostics and Explaining Conflicts

A good engine should explain not only the outcome but also how it selected activations.

A conflict report can contain:

~~~json
{
  "executionId": "exec-42",
  "decision": "REJECT",
  "conflictSet": [
    {
      "ruleId": "fraud-block",
      "matched": true,
      "salience": 100,
      "fired": true
    },
    {
      "ruleId": "large-order-review",
      "matched": true,
      "salience": 40,
      "fired": false,
      "reason": "CANCELLED_BY_ACTIVATION_GROUP"
    }
  ],
  "resolutionStrategy": "SALience_AND_ACTIVATION_GROUP"
}
~~~

### 17.1. Match Explanation

Shows which conditions were true or false. Predicate results can be recorded without necessarily storing all sensitive data values.

### 17.2. Agenda Explanation

Shows:
- Which activations were pending.
- Priority order.
- Which activation was selected.
- Tie-break reason.
- Which activations were cancelled or stale.

### 17.3. Firing Explanation

Shows which actions ran, which facts changed, which actions failed, and which rules activated next.

### 17.4. Conflict Reason Codes

Use stable reason codes, for example:
- `PRIORITY_LOWER`.
- `CANCELLED_BY_GROUP`.
- `CONDITION_NO_LONGER_TRUE`.
- `ACTIVATION_STALE`.
- `DUPLICATE_ACTIVATION`.
- `RULE_DISABLED`.
- `AGENDA_GROUP_NOT_FOCUSED`.
- `FIRING_LIMIT_REACHED`.

Messages may change, but stable codes enable dashboards and automated analysis.

## 18. Testing Rule Conflicts

### 18.1. Multiple-Match Tests

Create inputs that cause multiple rules to match simultaneously. Verify the conflict set contains the right activations without omitting any rules.

### 18.2. Priority Tests

Verify:
- Higher priority is selected first.
- Equal priorities use the right tie-breaker.
- Dynamic priority is recomputed per policy.
- Low-priority activations do not suffer unintended starvation.

### 18.3. Activation Group Tests

Verify:
- Firing one activation properly cancels the rest in the group.
- Activations outside the group are unaffected.
- New activations afterward follow defined semantics.
- Groups reset properly between executions.

### 18.4. Update/Retract Tests

Test when facts change:
- Stale activations are cancelled or recomputed.
- Derived facts are retracted when premises vanish.
- Rules can reactivate according to refraction policy.
- No outcomes are based on stale data.

### 18.5. Write Conflict Tests

Create two rules writing to the same field. Verify:
- Policy picks the right outcome.
- Outcome does not depend on collection iteration order.
- Diagnostics are emitted if conflicts are unresolved.
- Side effects do not run twice unintentionally.

### 18.6. Decision Table Hit Policy Tests

Test Unique, Any, First, Priority, Rule Order, and Collect according to the DSL's actual semantics. Create inputs matching zero rows and inputs matching multiple rows.

### 18.7. Termination and Fairness Tests

Verify:
- Rule loops stop at the limit.
- Firing limits produce an appropriate error state.
- Low-priority activations still get processed if fairness is required.
- Cancellation stops execution promptly.

### 18.8. Determinism Tests

Run multiple times with the same facts, rule version, and context. Compare:
- Firing sequence.
- Decision result.
- Fact changes.
- Reason codes.
- Side-effect intents.

If the engine permits non-determinism, test the allowed range of outcomes.

## 19. Performance and Scalability

Conflict resolution can become costly when the conflict set is large or many rules match simultaneously.

Points to consider:
- Index fact types and properties used in conditions.
- Use incremental matching to avoid re-evaluating all rules.
- Keep the agenda data structure suited to the comparator.
- Avoid comparators performing I/O or overly expensive logic.
- Limit duplicate activations.
- Track counts of created, cancelled, and fired activations.
- Measure match time separately from action time.
- Partition by tenant or rule group if semantics allow.
- Avoid global locks if only certain facts conflict.
- Cap firing counts and resource budgets.

Useful metrics:
- `rule_matches_total`.
- `activations_created_total`.
- `activations_cancelled_total`.
- `rule_firings_total`.
- `conflict_set_size`.
- `agenda_wait_duration`.
- `rule_firing_duration`.
- `stale_activation_total`.
- `rule_loop_limit_hits`.

Do not use high-cardinality execution IDs or fact IDs as metric labels. Per-execution details belong in traces or controlled logs.

## 20. Security and Business Safety

Rule conflicts can affect sensitive decisions such as payments, access permissions, limits, and approvals.

Principles:
- Do not let low-priority rules overwrite critical protective decisions.
- Specify deny/allow precedence explicitly.
- Restrict who has permission to change salience or activation groups.
- Audit all policy changes affecting decisions.
- Validate rule sets before publishing.
- Do not execute side effects before the decision is finalized.
- Use transactions or outboxes for external actions.
- Bound execution time and firing counts.
- Do not expose sensitive data in unprotected conflict explanations.
- Have fail-safe mechanisms for critical policies.

A small change in priority can alter outcomes for many cases. Therefore, rule priority and conflict policies must be reviewed and versioned like business logic.

## 21. Conflict Resolution Architecture in a Rule Engine

A conceptual architecture:

~~~text
Facts / Events
      |
      v
Pattern Matcher
      |
      v
Activation Builder
      |
      v
Conflict Set
      |
      v
Agenda Manager
      |
      v
Conflict Resolver
      |
      v
Selected Activation
      |
      v
Rule Executor
      |
      v
Fact Store / Side-effect Boundary
      |
      +------> Update matcher and agenda
      |
      v
Execution Trace / Diagnostics
~~~

Components:
- **Pattern matcher:** finds rules matching facts.
- **Activation builder:** creates an activation for each valid match.
- **Conflict set:** holds pending activations.
- **Agenda manager:** manages groups, focus, and activation state.
- **Conflict resolver:** selects an activation according to strategy.
- **Rule executor:** executes the action.
- **Fact store:** manages assert/update/retract.
- **Truth maintenance:** tracks derived facts.
- **Side-effect boundary:** manages transactions, outboxes, and idempotency.
- **Trace collector:** records matches, selections, firings, and cancellations.

Each component does not have to be a separate service. However, separating responsibilities enables changing the conflict strategy without rewriting the matcher or action execution.

## 22. Example Conflict Resolver API

A conceptual API:

~~~java
interface ConflictResolver {
    ResolutionResult resolve(
        List<Activation> candidates,
        RuleExecutionContext context
    );
}

record ResolutionResult(
    Activation selected,
    String strategy,
    List<ConflictReason> reasons
) {}
~~~

A comparator can sort by salience and then activation sequence:

~~~java
Comparator<Activation> order =
    Comparator.comparingInt(Activation::salience)
        .reversed()
        .thenComparingLong(Activation::sequence);
~~~

This example only illustrates a comparator. A real implementation must:
- Define a stable tie-breaker.
- Handle stale activations.
- Check group/focus.
- Support cancellation.
- Not invoke side effects in the resolver.
- Record the reason for selection.

The resolver should be a pure function if possible: the same candidate set and context yield the same result. This makes testing, replay, and explainability reliable.

## 23. Workflow for Designing a Conflict Policy

The following workflow can be applied:

1. **List rule outputs:** identify which rules read/write which facts or invoke which side effects.
2. **Classify conflicts:** agenda, write, side-effect, decision, or resource conflicts.
3. **Define business semantics:** are multiple results allowed to coexist?
4. **Choose a policy:** priority, specificity, groups, hit policy, aggregation, or explicit conflict.
5. **Define tie-breaking:** ensure deterministic ordering when criteria are equal.
6. **Handle activation lifecycle:** stale, duplicate, cancelled, refraction, and reactivation.
7. **Specify termination:** firing limits, timeouts, loop detection, and cancellation.
8. **Design transactions:** handle fact updates and side effects atomically or safely on retry.
9. **Design explanations:** store matches, agenda decisions, firings, and reason codes.
10. **Test overlaps:** create inputs matching multiple rules and verify outcomes.
11. **Test determinism:** re-run the same snapshot and compare firing traces.
12. **Measure performance:** conflict set size, matching cost, agenda wait, and firing duration.
13. **Version policies:** store rule versions and conflict strategy alongside executions.
14. **Control changes:** review and audit changes to priority, groups, or hit policies.

If conflict is an intentional part of the model, express it in the DSL or decision table. If conflict is invalid, emit diagnostics prior to deployment rather than waiting for runtime to pick an arbitrary rule.

## 24. Conclusion

Conflicts between rules arise when multiple activations are simultaneously eligible or multiple actions can affect the same data, decision, or resource. A rule engine must distinguish matching from firing, manage the conflict set and agenda, and apply a conflict resolution policy with clear semantics.

Priority, salience, recency, specificity, agenda groups, activation groups, and decision table hit policies are common tools, though each solves a different class of problem. A sound design must also handle stale activations, rule loops, starvation, concurrency, transactions, and side effects. When conflict policies are versioned, tested, and explained via firing traces, DSL outcomes become deterministic, reproducible, and more reliable.
