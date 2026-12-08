# Rule Priority in Rules and Decision DSLs

## Learning Objectives

After this lesson, learners can:

- Explain rule priority in a rule DSL and distinguish it from declaration order.
- Describe how a rule engine builds activations, the conflict set, and the agenda before executing rules.
- Design static or dynamic priority mechanisms and define high/low value conventions.
- Combine priority with specificity, recency, activation order, and other conflict resolution strategies.
- Organize rules using agenda groups, activation groups, ruleflow groups, or phases.
- Understand the impact of priority on forward chaining, fact updates, side effects, and execution order.
- Prevent rule loops and control rule reactivation.
- Design deterministic behavior when multiple rules are simultaneously eligible.
- Apply priority in decision tables and decision-making policies.
- Test, log, explain, and version priority mechanisms.

## 1. What Is Rule Priority?

In a rule DSL, a set of rules may simultaneously satisfy their conditions at a given moment. The rule engine must decide which rule executes first, which rules wait, and which rules are excluded from the processing pass. Rule priority is one of the mechanisms that helps the engine make that decision.

For example, a loan request processing system has the following rules:

- If a customer has a complete profile, move to the evaluation step.
- If a customer shows signs of fraud, block the request.
- If a customer belongs to the priority tier, place the request in the fast-track queue.

An application may simultaneously satisfy the conditions "complete", "signs of fraud", and "priority customer". If the engine runs all rules in an unspecified order, the result may be inconsistent. The priority mechanism defines which rule is considered first or which rule wins when rules conflict.

An illustrative DSL declaration:

~~~text
rule "block_suspicious_request" {
    priority = 100
    when request.riskScore >= 90
    then reject(request)
}

rule "fast_track_vip" {
    priority = 50
    when customer.isVip
    then set request.queue = "FAST"
}

rule "validate_complete_profile" {
    priority = 10
    when request.profile.isComplete
    then set request.status = "READY_FOR_REVIEW"
}
~~~

In this example, assuming the engine specifies that larger priority numbers are considered first, when all three rules are eligible, the request-blocking rule is selected first.

Priority does not automatically mean that a high-priority rule will always win in every case. It only takes effect according to the semantics published by the DSL and engine. Rules may belong to different groups, run in different phases, or be eliminated by an activation group. Therefore, the entire orchestration mechanism must be understood before designing rule ordering.

## 2. Rule Execution Lifecycle

To understand priority, we must first understand how a rule engine processes rules.

A common lifecycle:

~~~text
Rule set + Current facts
          |
          v
     Pattern matching
          |
          v
  Rules matching conditions
          |
          v
      Activations
          |
          v
  Conflict set / Agenda
          |
          v
  Select activation by priority
          |
          v
     Execute rule
          |
          v
  Update / insert / retract facts
          |
          v
  Re-evaluate conditions
          |
          +------> New agenda
~~~

### 2.1. Fact

A fact is data that the rule engine uses to evaluate conditions. A fact can be an object, record, event, or business domain data.

Example:

~~~text
Request {
    id = "REQ-2048"
    amount = 25000000
    riskScore = 92
    status = "NEW"
}

Customer {
    id = "CUS-17"
    isVip = true
    profileComplete = true
}
~~~

### 2.2. Pattern Matching

The engine matches each rule's condition against the set of facts. When a tuple of facts makes a rule's condition true, the engine can create an activation.

### 2.3. Activation

An activation is a specific execution opportunity of a rule with a specific fact combination and binding. A single rule can create multiple activations if multiple fact tuples match simultaneously.

For example, a fee-calculation rule may be activated once for each matching order.

### 2.4. Conflict Set and Agenda

The conflict set is the set of activations that are currently eligible but not yet executed. The agenda is the structure the engine uses to manage and select the next activation. Some engines use the two terms almost synonymously; others distinguish the conflict set from the priority queue.

### 2.5. Execution and Re-Evaluation

After an activation runs, the rule may change facts. Those changes invalidate some existing activations and may create new activations. The engine must update the agenda according to its semantics.

Therefore, priority is usually applied to pending activations at a given moment, rather than simply sorting the rule list once at program startup.

## 3. Distinguishing Priority from Declaration Order

The order in which rules appear in a DSL file is not necessarily the execution order.

Example:

~~~text
rule "rule_a" {
    priority = 5
    when conditionA
    then actionA()
}

rule "rule_b" {
    priority = 20
    when conditionB
    then actionB()
}
~~~

If the engine prioritizes larger numbers, `rule_b` is selected first even though it is declared after `rule_a`.

A DSL may choose declaration order as a tie-breaker, but it is necessary to distinguish:
- Declaration order is the rule's position in source.
- Priority is a declared or computed orchestration attribute.
- Activation order is the moment conditions become true.
- Execution order is the final result of conflict resolution.

If the DSL does not specify this clearly, users may mistakenly assume that rules written earlier will run earlier. This is especially dangerous when actions have side effects or update the same fact.

## 4. Static Priority and the Salience Attribute

Many rule engines provide a numeric attribute to express priority level. Some systems call this attribute `salience`.

Example:

~~~text
rule "fraud_check" {
    salience = 100
    when transaction.riskScore > 80
    then flag(transaction)
}
~~~

Salience is typically evaluated when creating activations or when the engine builds the agenda. Exact rules depend on the engine.

### 4.1. Value Conventions

There are two common conventions:

| Convention | Meaning |
|---|---|
| Larger number is prioritized | 100 comes before 50 |
| Smaller number is prioritized | 1 comes before 10 |

There is no universal convention across all DSLs. Language documentation must clearly state the priority direction, default value, and how missing attributes are handled.

### 4.2. Default Value

If a rule does not declare a priority, the engine may:
- Use a default value such as 0.
- Assign priority by group.
- Use declaration order as a tie-breaker.
- Place the rule in a default agenda group.

Default behavior must be published so existing rules do not change execution behavior when new rules are added.

### 4.3. Value Domain

It should be specified:
- Whether the data type is integer or decimal.
- Minimum and maximum bounds.
- Whether negative numbers are accepted.
- How overflow is handled.
- Whether the value can be null.

For orchestration-oriented priority, a finite numeric domain is usually easier to control and explain than an arbitrary expression.

### 4.4. Priority Is Not the Sole Measure of Business Importance

A rule with priority 100 is not necessarily more important than every rule with priority 50 in every context. Priority may apply only within a single agenda. Transaction-blocking authority, security authority, or mandatory rules may be enforced via separate phases or policies.

## 5. Rule Conflicts and Resolution Strategies

A conflict arises when multiple activations are simultaneously eligible and the engine must select the next activation.

Example:

~~~text
rule "apply_standard_discount" {
    priority = 20
    when order.total >= 100000
    then set order.discount = 5
}

rule "apply_vip_discount" {
    priority = 30
    when customer.isVip and order.total >= 100000
    then set order.discount = 15
}
~~~

If the customer is VIP and the order meets the value threshold, both rules are activated. If both write to `order.discount`, execution order can determine the final value.

### 5.1. Priority

The engine selects the activation with higher priority according to the DSL's convention.

### 5.2. Specificity

Specificity is how specific a condition is. A rule requiring more conditions or narrower constraints may be considered more specific.

Example:
- Rule A: customer is active.
- Rule B: customer is active, is VIP, and has a good payment history.

An engine may use specificity as a tie-breaker when priorities are equal. However, having more conditions does not always mean a rule is more business-appropriate. Specificity must be precisely defined rather than inferred intuitively.

### 5.3. Recency

Recency prioritizes activations associated with recently inserted or updated facts. This mechanism can be useful in event-processing systems, but it can make execution order depend on data arrival timing.

### 5.4. Activation Age

A strategy may prioritize activations that have waited longer to prevent starvation. If only new or highest-priority activations are picked, lower-priority activations might never run.

### 5.5. Declaration Order

If all preceding criteria are equal, the engine may use declaration order or a stable ordering by rule ID.

### 5.6. Random Strategy

Some systems may pick randomly among equivalent activations to distribute load or support experimentation. This is unsuitable when reproducible results are required, unless the seed and semantics are recorded.

### 5.7. Combining Multiple Criteria

An engine may define a tuple-based comparison order:

~~~text
(priority descending,
 specificity descending,
 recency descending,
 activationSequence ascending)
~~~

This is only an example. Other engines may use different criteria orders. The key is that the rule must be deterministic, stable, and documented.

## 6. Agenda and Activation Selection Order

The agenda is central to the rule orchestration mechanism.

### 6.1. Priority Queue

One implementation approach is using a priority queue. Each activation is inserted with a sort key. When the engine needs to run the next rule, it pops the head activation.

The key may include:
- Rule priority.
- Group priority.
- Specificity.
- Recency.
- Sequence number.
- Rule identifier.

### 6.2. Updating Activations

When a fact changes, an activation may be:
- Newly created.
- Cancelled because the condition is no longer true.
- Updated with new bindings.
- Retained if the engine determines it remains valid.

If priority is dynamic, the engine must specify whether priority is recomputed when relevant facts change.

### 6.3. Stale Activations

An activation created from an old fact snapshot may no longer be appropriate at execution time. The engine must verify that the activation is still valid before execution or use versioning to detect changed data.

### 6.4. Single-Activation Execution

In a sequential model, the engine typically selects one activation, runs its action, updates working memory, and then re-evaluates the agenda. This allows priority order to affect subsequent activations.

### 6.5. Do Not Confuse Agenda Order with Final Outcome

Even if a high-priority rule runs first, a rule running later may overwrite the fact. Without exclusion mechanisms or write controls, the final value can still be determined by the later rule.

## 7. Rule Groups and Priority Scope

A large system often has many rule groups. Priority in one group does not necessarily compare directly with priority in another group.

### 7.1. Agenda Group

Agenda groups partition activations by work group. The engine may focus on only one group at a time.

~~~text
rule "validate_request" {
    agendaGroup = "VALIDATION"
    priority = 50
    when request.status == "NEW"
    then validate(request)
}
~~~

Groups may represent validation, eligibility, pricing, or notification.

### 7.2. Focus Stack

Some engines use a focus stack to determine which agenda group currently has processing priority. The focused group may run until empty or until the engine switches focus.

Priority within a group and focus order between groups are two distinct mechanisms.

### 7.3. Activation Group

Activation groups typically express exclusive choice: when one activation in the group executes, the other activations in the same group are cancelled.

For example, an approval or rejection decision:

~~~text
rule "approve_request" {
    activationGroup = "REQUEST_DECISION"
    when request.isEligible
    then approve(request)
}

rule "reject_request" {
    activationGroup = "REQUEST_DECISION"
    when request.hasFatalIssue
    then reject(request)
}
~~~

This mechanism helps prevent both decisions from executing together. It must be specified whether the activation group cancels activations immediately when a rule runs or only cancels pending activations.

### 7.4. Ruleflow Group

A ruleflow group binds rules to a step or node in a process. Rules are only activated when the flow reaches the corresponding node or the group is opened.

### 7.5. Phases and Stages

A DSL can use explicit phases:

~~~text
phase VALIDATE {
    rule "check_required_fields" { ... }
}

phase DECIDE {
    rule "approve_or_reject" { ... }
}

phase NOTIFY {
    rule "send_result" { ... }
}
~~~

Organizing by phases avoids using huge priority numbers to simulate the entire business sequence.

### 7.6. Global Priority vs. Local Priority

Specify:
- Is priority compared within the same group or engine-wide?
- Does group priority take precedence over rule priority?
- Can an inactive group accumulate activations?
- When focus changes, are existing activations retained or cancelled?
- Can activations move between groups?

Users should not have to guess scope from attribute names.

## 8. Sequential Execution, Forward Chaining, and Priority

A forward-chaining rule engine continuously applies rules as data changes.

### 8.1. Forward Chaining

Processing flow:

1. Load initial facts.
2. Find rules matching conditions.
3. Create activations.
4. Select an activation from the agenda.
5. Execute action.
6. Update facts.
7. Create or cancel activations.
8. Continue until the agenda is empty or a termination condition is met.

Priority takes effect at the activation selection step.

### 8.2. A Rule Can Run Multiple Times

If a fact change makes a rule's condition true again, the rule can create a new activation. Therefore, "the rule has run" does not necessarily mean "the rule will never run again".

### 8.3. Refraction

Refraction is a mechanism preventing the same rule from firing repeatedly on the same fact combination within a given cycle or state. The scope and reset timing of refraction depend on the engine.

### 8.4. Sequential Mode

Some engines have a sequential mode: rule order or the rule agenda is predetermined and the engine does not continuously recreate activations in the same way as forward chaining. Priority may not apply the same way as in reactive mode. DSL documentation must distinguish execution modes.

### 8.5. Stateless Evaluation

Some rule sets are evaluated once over inputs and return a result. In this mode, priority may determine evaluation order or result selection, without necessarily maintaining a long-lived agenda.

## 9. Priority and Fact Updates

Priority becomes critical when rules can modify the same fact or insert new facts.

Example:

~~~text
rule "mark_high_risk" {
    priority = 100
    when request.score >= 90
    then set request.decision = "BLOCK"
}

rule "mark_eligible" {
    priority = 20
    when request.profileComplete
    then set request.decision = "REVIEW"
}
~~~

If both conditions are true, the `BLOCK` rule runs first. However, if the `REVIEW` rule still has an activation and runs afterward, it can overwrite `decision` to `REVIEW`.

Therefore, simply assigning high priority to the `BLOCK` rule may not be enough.

### 9.1. Guard on Current State

Conditions can be added so ordinary rules do not overwrite a finalized decision:

~~~text
rule "mark_eligible" {
    priority = 20
    when request.profileComplete
      and request.decision == null
    then set request.decision = "REVIEW"
}
~~~

### 9.2. Terminal States

Certain decisions should be terminal states:

~~~text
decisionState = oneOf("PENDING", "APPROVED", "REJECTED", "BLOCKED")
~~~

Once transitioned to `BLOCKED`, other rules must not be allowed to revert to `PENDING` or `APPROVED` without a separate override flow.

### 9.3. Decision Facts

Decision outcomes can be separated into dedicated facts with a final commit rule. Evaluation rules only produce recommendations, while an arbitration step selects the valid decision.

~~~text
Recommendation {
    requestId
    outcome
    reason
    priority
}
~~~

This approach reduces multiple rules writing directly to the same field.

### 9.4. Update and Retraction

When a rule updates or deletes a fact, the engine must eliminate activations depending on the old fact. Otherwise, rules may run on stale data.

### 9.5. Idempotent Actions

If a rule is allowed to run again, actions should be idempotent whenever possible. For example, "set status to REVIEW" is generally safer than "increment notification count" if the engine can produce repeated activations.

## 10. Dynamic Priority

Static priority is declared as a fixed value in the rule. Dynamic priority is computed from context or data at activation time.

Illustrative example:

~~~text
rule "urgent_case" {
    priority = 50 + request.urgencyLevel
    when request.isOpen
    then assignUrgentQueue(request)
}
~~~

### 10.1. When Is Dynamic Priority Needed?

- Urgency levels vary across requests.
- Queues need adjustment according to SLA.
- A customer segment has a dedicated processing weight.
- Tasks nearing expiration need to be promoted.

### 10.2. When Priority Is Computed

Specify whether priority is computed:
- When compiling the rule.
- When matching conditions.
- When creating the activation.
- Every time the agenda selects an activation.
- When a dependent fact changes.

Recomputing too frequently can incur overhead and make ordering changes hard to explain.

### 10.3. Priority Snapshot

A predictable approach is computing priority when creating the activation and storing that value in the activation. If data affecting priority changes, the engine cancels the old activation and creates a new one.

### 10.4. Bounding Dynamic Values

Dynamic priority should have a bounded value range. Arbitrary user input must not supply a massive number that overrides all system rules.

### 10.5. Avoiding Unfair Prioritization

If priority is based on continuously changing data, some activations may be pushed down indefinitely. Age-based promotion, deadlines, or quotas can be combined to reduce starvation.

## 11. Preventing Loops and Controlling Reactivation

A rule set can create a loop if a rule's action keeps its own condition or another rule's condition true.

Example:

~~~text
rule "increase_level" {
    when customer.level < 10
    then set customer.level = customer.level + 1
}

rule "normalize_level" {
    when customer.level > 0
    then set customer.level = customer.level - 1
}
~~~

The two rules can trigger each other and prevent the engine from ever terminating.

### 11.1. No-loop

Some engines support `no-loop` to prevent a rule from reactivating itself due to changes made by its own action. `no-loop` does not necessarily prevent another rule from reactivating this rule.

### 11.2. Lock-on-Active

Some engines support `lock-on-active` to prevent reactivation while an agenda group is active. Exact semantics depend on the engine and may affect valid updates.

### 11.3. Activation Group

If only one rule in a group should run, an activation group can cancel the remaining choices after one activation wins.

### 11.4. Fired Marker

A marker can be stored indicating that an action has been executed for a specific fact version:

~~~text
Processed {
    ruleId = "calculate_fee"
    factId = "ORDER-2048"
    factVersion = 7
}
~~~

The marker must be invalidated or updated when a new fact version appears if the rule is allowed to run again.

### 11.5. State Transition Conditions

Instead of checking data alone, a rule can require a specific source state:

~~~text
when request.status == "PENDING"
then transition request.status to "APPROVED"
~~~

Explicit state transitions help limit repeated rule runs or overwrites.

### 11.6. Firing Limits

The engine can enforce `max firing count`, `max execution time`, or activation count limits. These are safety guardrails when a rule set has bugs, not substitutes for designing proper termination logic.

### 11.7. Monotonic Rules

A system can design rules to only add conclusions or advance state in one direction. If rules do not continuously retract prior results, loop and conflict risks decrease. However, not every business domain can be modeled monotonically.

## 12. Priority in Decision Tables

Decision tables express conditions and actions in rows or columns. When multiple rows match, a hit policy or priority mechanism is needed.

Example:

| Rule | Risk score | VIP | Outcome | Priority |
|---|---:|---|---|---:|
| R1 | >= 90 | Any | BLOCK | 100 |
| R2 | >= 50 | Yes | MANUAL_REVIEW | 60 |
| R3 | < 50 | Yes | FAST_TRACK | 40 |
| R4 | < 70 | No | STANDARD_REVIEW | 10 |

If a request has `riskScore = 95` and `VIP = true`, both R1 and R2 can match. Priority lets R1 be chosen if the policy specifies that larger numbers win.

### 12.1. Hit Policy FIRST

`FIRST` selects the first matching row according to table order. Row order becomes part of the semantics.

### 12.2. Hit Policy UNIQUE

`UNIQUE` requires only one row to match. If multiple rows match, the engine reports an error or conflict.

### 12.3. Hit Policy ANY

`ANY` allows multiple rows to match if all produce the same outcome according to the engine's equality rules.

### 12.4. Hit Policy PRIORITY

`PRIORITY` selects the outcome with the highest priority according to defined output order or priority attributes.

### 12.5. Hit Policy COLLECT

`COLLECT` gathers results from all matching rows. It can be combined with aggregates such as `sum`, `min`, `max`, or `list`.

### 12.6. Hit Policy RULE ORDER

`RULE ORDER` returns results in the order of matching rows in the table. It is not necessarily the same as `FIRST` because `FIRST` selects only one result.

### 12.7. Do Not Confuse Hit Policy with Salience

Hit policy determines how to combine results of matching rows in a decision table. Salience or rule priority orchestrates activations in a rule engine. The two mechanisms can work together, but they should not be treated as the same concept.

## 13. Priority by Decision Stage

A business decision often has multiple layers:
1. Exclusion or safety conditions.
2. Validity checks.
3. Classification.
4. Scoring or recommendation.
5. Outcome selection.
6. Recording and notification.

This can be modeled using phases:

~~~text
decision "loan_review" {
    phase "eligibility" {
        rule "reject_missing_identity" { ... }
        rule "block_fraud_signal" { ... }
    }

    phase "scoring" {
        rule "calculate_credit_score" { ... }
        rule "calculate_debt_ratio" { ... }
    }

    phase "decision" {
        rule "approve_low_risk" { ... }
        rule "manual_review_medium_risk" { ... }
    }

    phase "notification" {
        rule "notify_result" { ... }
    }
}
~~~

### 13.1. Why Are Phases Useful?

Phases express business sequence more clearly than assigning huge priority numbers to every rule. Rules in the current phase can be resolved by internal priority before transitioning to the next phase.

### 13.2. Blocking Rules and Regular Rules

A blocking rule can produce a terminal outcome or transition to an ending phase. At that point, regular classification rules no longer have permission to alter the decision.

### 13.3. Phase Transition Conditions

Define when a phase transitions:
- The phase's agenda is empty.
- A rule produces a terminal outcome.
- A flow condition is satisfied.
- An error or timeout occurs.

### 13.4. Do Not Use Priority to Replace Process Flow

If business requirements dictate "validate first, price second, notify last", phases or workflows usually express this better than a global priority list.

## 14. Concurrent Execution and Priority

A sequential priority queue is easy to explain because only one activation is selected at a time. However, large systems may run multiple activations concurrently.

### 14.1. Priority in Single-Threaded Engines

In a single-threaded model, the engine can pick the highest-priority activation, execute it, update facts, and then pick the next. Relative ordering is fairly clear if conflict resolution is deterministic.

### 14.2. Priority in Parallel Engines

In a multi-threaded engine, a batch of activations may be dispatched to multiple workers. Priority may only determine insertion order into the worker queue, without guaranteeing that higher-priority activations finish first.

### 14.3. Race Conditions

Two rules may read the same fact and write different values. When run in parallel, the outcome may depend on commit timing.

Needed:
- Transactions or compare-and-set.
- Partitioning facts by instance.
- Locks or actors when serialization is needed.
- Identifying which rules can run in parallel.
- Separating pure actions from side effects.

### 14.4. Priority and Fairness

If workers always pull the highest-priority activation, low-priority activations may suffer starvation. Aging, quotas, deadlines, or weighted scheduling can be used.

### 14.5. Priority Is Not a Lock

Priority does not guarantee two rules will not update the same fact concurrently. If exclusion is required, use activation groups, transactions, state transitions, or appropriate synchronization mechanisms.

### 14.6. Deterministic Outcomes

If the same input must produce the same outcome, control all of:
- Conflict resolution order.
- Commit order.
- How fact updates are handled.
- Event arrival order.
- Action purity.
- Retries and concurrency.

Static priority alone is insufficient to guarantee deterministic execution in distributed systems.

## 15. Prioritizing by SLA, Deadlines, and Waiting Age

In queue-processing systems, priority can reflect deadlines or waiting time.

Example:

~~~text
priority = basePriority
         + urgencyBonus
         + deadlineBonus
         + waitingAgeBonus
~~~

### 15.1. Deadline-Based Priority

Requests approaching expiration can be prioritized to meet SLAs. Specify which timezone deadlines use and how expired deadlines are handled.

### 15.2. Aging

Aging increases priority over waiting time. This prevents low-priority activations from starving indefinitely.

### 15.3. Capping Bonuses

If bonuses are unbounded, a request waiting for a very long time could bypass blocking or security rules. Priority should be split into tiers or mandatory policies separated from queue scheduling.

### 15.4. Priority Does Not Guarantee Timing

Priority only affects relative order. It does not guarantee an activation runs before a specific time if resources are scarce or workers fail. SLAs also require capacity planning and monitoring.

## 16. Priority and Side-Effect Reliability

Rule actions may send emails, create orders, charge payments, or call external services. Rule order affects when side effects occur.

### 16.1. Separating Evaluation from Execution

One design approach is for rules to only create recommendations or commands. A separate step selects the outcome and executes the action.

~~~text
rule "suggest_approval" {
    when request.score >= 80
    then emit Recommendation("APPROVE", priority = 20)
}

rule "suggest_rejection" {
    when request.fraudFlag
    then emit Recommendation("REJECT", priority = 100)
}
~~~

A decision resolver picks the valid recommendation before executing side effects.

### 16.2. Transaction Boundaries

If multiple actions must update the same data, use transactions to avoid partial commits.

### 16.3. Outbox and Idempotency

For notifications or service calls, commands can be written to an outbox within the same transaction as the decision. Consumers process commands using an idempotency key for safe retries.

### 16.4. Do Not Use Priority as a Rollback Mechanism

If a low-priority rule has already run and sent an email, a high-priority rule running later cannot automatically recall the email. Design phases, decision arbitration, or defer actions until the final decision is committed.

## 17. Debugging and Explaining Why a Rule Ran First

A rule DSL needs the ability to explain execution order. When results are unexpected, operators need to know which activations competed and which criteria decided the winner.

### 17.1. Agenda Trace

A trace can record:

~~~text
10:00:00.010 Activation created: block_suspicious_request
10:00:00.012 Activation created: fast_track_vip
10:00:00.013 Activation created: validate_complete_profile
10:00:00.014 Selected: block_suspicious_request (priority=100)
10:00:00.018 Fired: block_suspicious_request
10:00:00.019 Cancelled: fast_track_vip (decision became terminal)
10:00:00.019 Cancelled: validate_complete_profile (decision became terminal)
~~~

### 17.2. Explaining Selection Criteria

A debugger can display:
- Activation priority.
- Current group.
- Tie-break criteria.
- Which activations ranked ahead.
- Which activations were cancelled.
- Which facts caused conditions to change.

### 17.3. Audit Records

For critical decisions, record:
- Rule ID and version.
- Input or fact version.
- Priority used.
- Rule outcome.
- Initiating user or service.
- Timestamp and correlation ID.

Do not log full sensitive data unnecessarily.

### 17.4. Reproducibility

To reproduce a decision, store the rule set version, configuration, input snapshot, and orchestration policy. Storing only the final rule name may not be enough to explain the outcome.

## 18. Versioning and Changing Priority

Changing priority can alter business outcomes even when rule conditions and actions remain unchanged.

For example, raising the priority of a VIP rule may cause it to run before a general discount rule. If both rules write to the same field, the final value may change.

### 18.1. Priority Is Part of Semantics

Do not treat priority merely as presentation metadata. In many systems, it directly affects program behavior.

### 18.2. Reviewing Changes

A priority change should be reviewed alongside:
- Affected rules.
- Rules with overlapping conditions.
- Facts read and written.
- Activation groups or agenda groups.
- Outcomes on representative data.

### 18.3. Versioning

Rule sets or decision models can be versioned. Audits should record the exact version used for each decision.

### 18.4. Migration

When changing priority semantics, review older rule sets. For instance, previously smaller numbers had priority, whereas the new version prioritizes larger numbers. Transitions require explicit migration to prevent unintended order reversals.

### 18.5. Rollback

If a priority change causes incorrect results, rule versions or configs can be rolled back. For in-flight workflows, specify whether instances continue with the old version or migrate to the new version.

## 19. Testing Rule Priority

Priority testing should focus on cases where multiple rules are simultaneously eligible and may conflict.

### 19.1. Single-Rule Tests

Verify:
- Eligible rules activate.
- Ineligible rules do not create activations.
- Default priority is correct.
- Negative or out-of-range priorities are handled properly.

### 19.2. Two Competing Rules Tests

Create inputs where two rules match simultaneously. Verify the higher-priority rule is selected per convention.

### 19.3. Tie-Break Tests

Provide two activations with equal priority. Verify the next criterion such as specificity, recency, or sequence number is applied correctly.

### 19.4. Group Tests

Verify:
- Priority within the same agenda group.
- Focus order across groups.
- Activation group cancels remaining activations.
- Ruleflow group runs only when activated.

### 19.5. Fact Update Tests

The first rule updates a fact causing another rule to activate or cancel. Verify the agenda updates and stale activations do not run.

### 19.6. Loop Tests

Create a rule set capable of mutual triggering. Verify `no-loop`, refraction, firing limits, or state transitions prevent loops as designed.

### 19.7. Dynamic Priority Tests

Change urgency, deadlines, or related facts. Verify priority recomputation timing is correct and values remain bounded.

### 19.8. Concurrency Tests

Have multiple activations concurrently update a fact. Check transactions, conflict detection, locks, or actors protecting state.

### 19.9. Determinism Tests

Re-run the same input snapshot, rule version, and config multiple times. Outcomes and traces must match if the DSL promises deterministic execution.

### 19.10. Regression Tests

When changing priority, re-run representative business scenarios to detect unexpectedly altered decisions.

## 20. Common Design Mistakes

### 20.1. Assuming High Priority Always Wins

Priority may apply only within an agenda group or phase. Activation groups and flow states may eliminate activations before priority is compared.

### 20.2. Not Specifying Priority Direction

If authors do not know whether 100 or 1 comes first, configuration errors easily occur. DSL documentation and validators must publish the convention.

### 20.3. Using Priority to Model the Entire Workflow

A multi-stage process should be modeled with phases or ruleflows. Using priorities like 10000, 9000, 8000 to emulate workflows makes configurations hard to understand.

### 20.4. Letting Multiple Rules Write the Same Field

A high-priority rule runs first, only to be overwritten by a lower-priority rule afterward. Use guards, terminal states, activation groups, or a decision resolver.

### 20.5. Lacking a Deterministic Tie-Breaker

Two activations with equal priority might be selected in an unstable internal order. A final criterion such as sequence number or rule ID is required.

### 20.6. Unbounded Dynamic Priority

Inputs can inflate priority abnormally, bypassing system rules or causing starvation. Bounds and control policies are required.

### 20.7. Using Side Effects in Conditions

If conditions send requests or mutate data, engine re-evaluation or predicate reordering can cause repeated side effects. Conditions should be pure.

### 20.8. Not Handling Stale Activations

Activations created from old facts might run after a decision is finalized. Check versions or cancel activations when facts change.

### 20.9. Ignoring Concurrency

Priority does not prevent two workers from writing data simultaneously. Separate transaction and synchronization mechanisms are needed.

### 20.10. Not Recording Traces

When unexpected outcomes occur, lacking an agenda trace and rule version makes investigation very difficult. Store sufficient information to explain decisions.

## 21. Workflow for Designing Priority in a Rule DSL

A workflow may follow these steps:

1. Define the execution model: forward chaining, sequential, stateless, or ruleflow.
2. Define activation, conflict set, and agenda concepts.
3. Choose the priority convention, default value, and value domain.
4. Define comparison scope: global, per agenda group, or per phase.
5. Choose tie-breakers and precedence among criteria.
6. Define dynamic priority handling and recomputation timing.
7. Group rules using agenda groups, activation groups, or phases if needed.
8. Identify which rules are permitted to write to the same fact.
9. Design guards, terminal states, refraction, and firing limits to prevent loops.
10. Specify behavior under parallel execution and update conflicts.
11. Design agenda traces, auditing, and versioning.
12. Test multi-rule matches, ties, stale activations, and concurrency.
13. Evaluate priority changes against regression scenarios before release.

## 22. Comprehensive Example: Loan Application Decision

Suppose a loan application evaluation system has the following rules:

~~~text
decision "loan_application" {
    phase "screening" {
        rule "block_fraud" {
            priority = 100
            when application.fraudScore >= 90
            then set application.decision = "BLOCKED"
        }

        rule "reject_invalid_identity" {
            priority = 90
            when not application.identityVerified
            then set application.decision = "REJECTED"
        }
    }

    phase "assessment" {
        rule "vip_manual_review" {
            priority = 60
            when application.customer.isVip
              and application.creditScore < 650
            then emit Recommendation("MANUAL_REVIEW")
        }

        rule "approve_low_risk" {
            priority = 40
            when application.creditScore >= 750
              and application.debtRatio < 0.3
            then emit Recommendation("APPROVE")
        }

        rule "review_medium_risk" {
            priority = 20
            when application.creditScore >= 650
              and application.creditScore < 750
            then emit Recommendation("MANUAL_REVIEW")
        }
    }

    phase "resolve" {
        resolve recommendations
        commit application.decision
    }

    phase "notify" {
        rule "notify_final_decision" {
            when application.decision is not null
            then sendDecisionNotice(application)
        }
    }
}
~~~

### 22.1. Screening Before Assessment

If an application has `fraudScore >= 90`, `block_fraud` is activated. The process can terminate in the `BLOCKED` state or jump directly to the `notify` phase depending on the flow.

### 22.2. Priority Within the Same Phase

In `assessment`, if multiple recommendations are generated simultaneously, priority can determine which recommendation is selected first. However, an explicit resolve policy is needed: select one recommendation, combine multiple recommendations, or require `UNIQUE`.

### 22.3. Separating Recommendations from the Final Decision

`assessment` rules do not write directly to `application.decision`. They emit recommendations. The `resolve` phase picks one result and commits once, reducing the risk of later rules overwriting earlier results.

### 22.4. Notifying After the Decision Is Finalized

The notification rule only runs after the `resolve` phase has committed the decision. This avoids sending notices based on an intermediate result.

### 22.5. Trace

A trace can explain:
- Which rules matched.
- Priority of each activation.
- Which phase was running.
- Which rule was selected.
- Which recommendations were discarded.
- Why the final decision was committed.

## 23. Self-Check Exercises

### Exercise 1: Priority Convention

A DSL specifies that larger numbers take precedence and the default priority is 0. Determine the order of four rules with priorities 10, 0, 50, and -5. Explain why a tie-breaker is needed when two rules share the same priority.

### Exercise 2: Conflict Set

Three rules match the same fact simultaneously. Describe the steps from pattern matching to activation, conflict set, agenda, and firing.

### Exercise 3: Priority and Specificity

Rule A has priority 20 with one broad condition. Rule B has priority 20 with three specific conditions. Propose tie-break semantics and state the limitations of using condition count to measure specificity.

### Exercise 4: Overwriting Facts

Two rules update the `decision` field. Rule A has higher priority, but Rule B still runs afterward and overwrites it. Propose at least two design approaches to protect the decision.

### Exercise 5: Agenda Group and Activation Group

Explain the difference between an agenda group used to orchestrate processing stages and an activation group used to mutually exclude competing activations.

### Exercise 6: Dynamic Priority

A queue computes priority from urgency and waiting time. Design a bounded formula and explain how to avoid starvation or prevent untrusted requests from inflating their own priority.

### Exercise 7: Rule Loops

Two rules mutually update the same fact. Analyze how to use `no-loop`, refraction, guards, and terminal states. State the limitations of each mechanism.

### Exercise 8: Decision Table

A decision table has multiple matching rows. Compare `FIRST`, `UNIQUE`, `PRIORITY`, and `COLLECT`, then select a hit policy for a specific scenario.

### Exercise 9: Parallel Execution

Two activations read and write the same state simultaneously. Explain why priority does not prevent race conditions and propose an appropriate synchronization mechanism.

### Exercise 10: Audit and Regression

When changing a rule's priority from 20 to 80, list the information to record in the audit and the regression scenarios to run before release.

## Conclusion

Rule priority helps a rule engine select activations when multiple rules satisfy their conditions simultaneously. For this mechanism to be reliable, the DSL must clearly define priority direction, default values, comparison scope, and tie-breakers. Priority must be understood alongside the agenda, activation groups, agenda groups, phases, fact updates, and execution modes. When multiple rules can write to the same data, guards, terminal states, or an arbitration step are required to prevent overwrites. For systems with side effects or parallel execution, transactions, idempotency, and concurrency control must be added; priority alone does not guarantee mutual exclusion or completion order. Agenda traces, versioning, and conflict-scenario testing enable operators to explain why a rule ran first and control the impact when priority policies change.
