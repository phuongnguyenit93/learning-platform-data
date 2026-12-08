# Result Explanation

In a system using a Domain-Specific Language for rules and decisions (Rule and Decision DSL), the engine typically receives input data, evaluates a set of conditions, applies priority rules, and returns a decision. The outcome may be approving or rejecting a transaction, classifying an application, determining a fee, selecting a workflow, or issuing a follow-up action. However, simply returning a value such as `APPROVED`, `REJECTED`, or `RISK_HIGH` is often insufficient for users and operators to understand what happened.

**Result explanation** (or **decision explainability**) is the ability to present in a structured way how the engine arrived at an outcome: which facts were used, which rules were evaluated, which conditions were true or false, which rules were activated, how conflicts were resolved, and which factors determined the final outcome. Good explanations help end users understand decisions, domain experts verify policies, developers debug the DSL, and auditors trace a specific execution.

Example of an order-approval DSL:

~~~text
decision OrderApproval(order) {
    rule HighValueOrder priority 100 {
        when order.total >= 1000;
        then requireManagerApproval;
    }

    rule TrustedCustomer priority 80 {
        when order.customer.status == TRUSTED;
        then approve;
    }

    rule FraudAlert priority 200 {
        when order.riskScore >= 90;
        then reject;
    }
}
~~~

Suppose the input has a total of 1,500, a customer in the `TRUSTED` group, and a risk score of 25. The engine may activate the first two rules, yet the final outcome depends on the decision DSL's semantics: whether rules apply concurrently, how priority is handled, whether `requireManagerApproval` halts processing, and whether `approve` overwrites an earlier state. A useful explanation must accurately reflect that path rather than simply stating "the order requires approval".

Result explanation is not just plain text logs. It is structured data tied to a specific execution, which can be rendered as prose, tables, timelines, or traces. Explanations must be distinguished from business results, program diagnostics, technical logs, and audit records; these data types are related but serve different purposes.

## 1. What Is Result Explanation?

In a rule and decision DSL, the engine performs an evaluation process. This process may include:

- Receiving and normalizing inputs.
- Constructing the fact set or context.
- Identifying applicable rules.
- Evaluating each condition.
- Activating matching rules.
- Resolving conflicts between rules.
- Executing actions or generating candidate decisions.
- Combining intermediate outcomes into a final outcome.

Result explanation describes the meaningful steps in that process and links them to the final outcome.

An explanation record may contain:

~~~text
DecisionExplanation
  executionId
  decisionId
  decisionVersion
  outcome
  inputSummary
  evaluatedRules[]
  matchedRules[]
  skippedRules[]
  factsUsed[]
  intermediateResults[]
  conflictResolution
  contributingReasons[]
  warnings[]
  traceReference
~~~

This is a conceptual model. A system may store detailed parts in separate records or events, provided it maintains links to the execution and program version.

### Which Questions Does an Explanation Answer?

A reader may need to know:

- What is the final decision?
- Which rules were evaluated?
- Which rules matched and which did not match?
- Which conditions caused a rule to match or not match?
- Which data was used in evaluation?
- Were any rules skipped due to conditions, scope, or policy?
- If multiple rules matched together, how did the engine select or combine them?
- Which actions were executed and what were their results?
- Was any fallback, default, or manual review applied?
- Which DSL and policy versions produced the outcome?
- Was any data unevaluable or missing?

Not every user needs every detail. Business users typically need the primary reasons and next steps; developers need detailed traces; auditors need provenance, versions, and verifiable evidence.

## 2. Distinguishing Explanation, Result, Diagnostic, Log, and Audit

These concepts are often conflated, yet should have clear boundaries.

| Data Type | Purpose | Example |
|---|---|---|
| Decision result | Return business outcome to caller. | `REQUIRES_REVIEW`. |
| Explanation | Explain why the outcome was produced. | `HighValueOrder` matched because order total is 1,500. |
| Diagnostic | Report issues in the program or data. | Rule references a nonexistent field. |
| Runtime log | Record operational events and technical errors. | Action `loadCustomer` took 42 ms. |
| Audit record | Record activities requiring accountability and traceability. | Principal A ran decision version 12 at... |
| Trace | Chronological or causal sequence of events. | Evaluate condition → activate rule → resolve conflict. |

### Result Does Not Replace Explanation

An API may return `REQUIRES_REVIEW` without giving a reason. If the caller needs to display or assist users, a dedicated explanation contract or a response containing both the outcome and an explanation reference is required.

### Explanation Does Not Replace Diagnostics

A rule may not be evaluated due to a program error, missing data, or an unresolved symbol. This may be an execution diagnostic and must not be turned into a fabricated business reason such as "condition did not match".

### Logs Are Not Necessarily Explanations

Logs typically reflect implementation details such as threads, SQL, retries, and latency. They may be too technical, hard to aggregate, and contain data unsuitable for display to end users.

### Audits Do Not Necessarily Store Every Expression

Audits focus on who, what, when, on which data and version, along with required evidence. Explanations can be reconstructed from traces, though if input data changes or the policy no longer exists, reconstruction may be inaccurate. Systems with audit requirements must store snapshots or sufficient evidence to verify historical outcomes.

## 3. Why Do Rule and Decision DSLs Need Result Explanations?

### Building Trust in Decisions

When an engine produces a decision affecting customers, employees, or workflows, recipients need to know the main basis. An outcome without reasons can be hard to accept, especially when adverse.

### Supporting Domain Experts

Experts can verify whether a rule accurately reflects policy, whether conditions are too broad or narrow, and whether priorities lead to unexpected outcomes.

### Debugging Rules

If an application is rejected unexpectedly, traces can reveal which rule matched, which fact held an unexpected value, or which higher-priority rule prevailed.

### Managing Policy Changes

When a new DSL version produces different outcomes, explanations help compare two executions and pinpoint which rule or condition changed the outcome.

### Compliance and Auditing

Certain sectors require proving that decisions were made according to approved policies and specific input data. Structured explanations help provide traceable evidence.

### Supporting Operations and Appeals

Support teams can explain outcomes to users without reading source code or internal logs. For appeal workflows, explanations help identify what needs reconsideration.

### Detecting Bias and Data Errors

Reviewing which features/facts influenced decisions helps governance teams uncover bad data, unreasonable policies, or unintended factor usage. Explanations assist inspection, though by themselves they do not prove a system is fair or unbiased.

## 4. Explanation Layers in a Rule Engine

A system can generate explanations at multiple levels of detail.

### Decision Level

Displays the final outcome and a few primary reasons:

~~~text
Result: Manager approval required
Primary reason: Order total exceeds the 1,000 threshold.
~~~

### Rule Level

Shows which rules were evaluated, matched, or did not match:

~~~text
HighValueOrder: MATCHED
TrustedCustomer: MATCHED
FraudAlert: NOT_MATCHED
~~~

### Condition Level

Displays each predicate and the values on both sides:

~~~text
order.total >= 1000
actual: 1500 >= 1000
result: true
~~~

### Fact and Data Level

Shows where values came from, whether they were transformed, timestamps, and source reliability.

### Execution Trace Level

Shows evaluation order, activations, actions, conflict resolution, retries, and termination steps.

### Technical Level

Includes rule node IDs, source locations, symbol IDs, evaluator operations, correlation IDs, and metadata needed by developers.

These layers can be requested independently. Detailed traces should not always be collected and returned for every request if cost or sensitive data forbids it.

## 5. Rule Evaluation Model

To explain results, we must first model how the engine evaluates rules.

A rule typically consists of:

~~~text
Rule
  id
  name
  scope
  priority
  condition
  action
  activationPolicy
  version
~~~

The engine may perform the following steps:

1. Identify rules belonging to the current decision or scope.
2. Check whether the rule is enabled and valid.
3. Prepare required facts and context.
4. Evaluate the condition.
5. Record match/no-match result or evaluation error.
6. If matched, create an activation or candidate result.
7. Place the activation in the agenda or conflict set if the engine uses one.
8. Select an activation according to strategy.
9. Execute the action or update decision state.
10. Determine termination conditions and the final outcome.

### Match and Execute Are Two Distinct States

A rule can match yet its action may not execute because the activation was eliminated, had lower priority, was cancelled, or the decision halted. Explanations must distinguish `MATCHED` from `FIRED`/`EXECUTED`.

### Non-Matching Rules

A rule may fail to match because its condition returned `false`, the rule was out of scope, facts were missing, the rule was disabled, or it was not evaluated due to short-circuiting. These causes differ and must not be lumped into an ambiguous `NOT_MATCHED` state.

### Evaluation Errors

If an expression errors—such as division by zero or an invalid reference—that is `EVALUATION_ERROR`, not `false`. If the engine uses three-valued logic or unknown values, semantics must be documented clearly.

## 6. Rule Evaluation Result Model

An evaluation record may contain:

~~~text
RuleEvaluation
  ruleId
  ruleVersion
  sourceLocation
  status
  conditionResult
  evaluatedAt
  factsReferenced[]
  conditionTrace
  activationId
  skipReason
  error
~~~

Suggested statuses:

| Status | Meaning |
|---|---|
| `NOT_EVALUATED` | Rule has not been evaluated. |
| `SKIPPED` | Rule was skipped due to scope, disabled state, guard, or short-circuit. |
| `MATCHED` | Condition returned true. |
| `NOT_MATCHED` | Condition was evaluated and returned false. |
| `UNKNOWN` | Insufficient data to conclude per DSL semantics. |
| `EVALUATION_ERROR` | Error occurred while evaluating condition. |
| `ACTIVATED` | Rule matched and created an activation/candidate. |
| `FIRED` | Rule action was executed. |
| `CANCELLED` | Activation or rule execution was cancelled. |
| `SUPPRESSED` | Outcome was excluded from final impact by policy or conflict strategy. |

Actual status names may differ. The key is never conflating condition state, activation state, and action state.

### Why Is a Skip Reason Needed?

If rule `FraudAlert` was not evaluated because the decision stopped at an earlier step, one cannot conclude the application shows no signs of fraud. Explanations should explicitly state the rule was not run due to execution policy, rather than displaying "FraudAlert did not match".

## 7. Explaining Conditions and Expressions

A condition can be a simple expression or a combination of multiple predicates.

~~~text
when order.total >= 1000
  and customer.status == TRUSTED
  and order.country in allowedCountries;
~~~

Condition-level explanation can represent the evaluation tree:

~~~text
AND
├── order.total >= 1000
│   └── 1500 >= 1000 -> true
├── customer.status == TRUSTED
│   └── TRUSTED == TRUSTED -> true
└── order.country in allowedCountries
    └── VN in [VN, SG, TH] -> true
~~~

### Short-Circuit Evaluation

With `A and B`, if `A` is `false` and the DSL specifies short-circuiting, the engine may skip evaluating `B`. Explanations must show `B` as `NOT_EVALUATED` due to short-circuiting, not `false`.

Similarly, with `A or B`, if `A` is `true`, `B` may not be evaluated.

### Nested Conditions

Conditions can nest `not`, `and`, `or`, function calls, and property accesses. Traces should preserve the tree structure or parent–child relationships so readers understand composite causes.

### Functions in Conditions

If a condition calls a function like `isTrusted(customer)`, explanations can show the function result and relevant inputs. If the function reads external systems, record the data source or appropriate action trace.

### Side Effects in Expressions

It is best to keep expressions pure and actions separate. If a function in a condition has side effects, re-evaluating it to build an explanation can produce different behavior. Explanations should come from the original execution trace rather than re-running expressions.

### Unknown and Null

If data is missing, `null`, or undetermined, the DSL must specify whether the condition returns `false`, `unknown`, or an error. Explanations must preserve that exact status. "No data" must not be turned into "condition failed" if semantics distinguish them.

## 8. Facts and Data Sources Used

Rule engines typically evaluate rules over facts, inputs, or contexts. Explanations must show which data actually influenced the outcome.

A fact record may include:

~~~text
FactReference
  factId
  name
  valueSummary
  source
  observedAt
  version
  confidence
  sensitivity
~~~

### Direct Inputs

Values passed in by the caller, such as order total, customer type, or transaction date.

### Queried Data

Values retrieved from databases, services, or providers. Explanations must record the source and observation time so viewers understand data may have changed after execution.

### Derived Facts

A fact may be computed from other facts, such as `customerRisk = combine(history, velocity, signals)`. Explanations should show provenance and transformations at an appropriate level.

### Facts Inferred by Rules

One rule can create a new fact, which then activates another rule. Traces must link created facts to the rule/action that produced them.

### Data Lineage

Lineage describes the origin and transformation path of data. It helps answer which sources, computations, and data versions a result depends on.

### Not Every Input Is a Reason

A request may contain hundreds of fields while only a few affect the decision. Explanations should prioritize facts actually referenced in contributing conditions or actions, avoiding dumping the entire payload.

## 9. Explaining Outcomes When Multiple Rules Match

In a rule engine, multiple rules may match simultaneously. The result depends on the conflict resolution strategy and DSL semantics.

### Priority

Rules with higher priority may execute first. Specify whether larger or smaller numbers have higher priority, tie-breaking rules, and behavior on equal priorities.

### Salience or Agenda Ordering

Some engines build an agenda containing activations and choose activations by salience, recency, specificity, or another strategy. Explanations should record which criterion determined ordering.

### First Match Wins

The engine may stop after the first matching rule in a defined order. In this case, subsequent rules may be `NOT_EVALUATED`, not `NOT_MATCHED`.

### All Matching Rules

The engine may run all matching rules and combine actions/results. Specify how results are merged, how action conflicts are handled, and execution order.

### Mutual Exclusion

A group of rules may be defined as mutually exclusive. If multiple rules match simultaneously, the engine must report ambiguity or apply a published tie-breaker.

### Rule Groups and Activation Groups

A group can limit how many rules fire or allow only one rule in the group to run. Explanations must show group membership and why an activation was cancelled/suppressed.

### Conflict Resolution Record

Example:

~~~text
ConflictResolution
  candidates:
    - HighValueOrder (priority 100)
    - TrustedCustomer (priority 80)
  strategy: PRIORITY_THEN_SOURCE_ORDER
  selected: HighValueOrder
  suppressed:
    - TrustedCustomer: decision already requires review
~~~

This record distinguishes which rules matched from which rule actually contributed to the outcome.

## 10. Explaining Outcomes in Decision Tables

Decision tables typically have rows as rules and columns as input conditions and output actions/results. Explanations must indicate which row matched and which columns made that row match.

Example:

| Rule | Amount | Customer | Risk | Decision |
|---|---:|---|---:|---|
| R1 | `>= 1000` | Any | Any | Review |
| R2 | Any | Trusted | `< 50` | Approve |
| R3 | Any | Any | `>= 90` | Reject |

Input:

~~~text
amount = 1500
customer = Trusted
risk = 25
~~~

R1 and R2 both match; R3 does not match. If the table uses the `FIRST` hit policy by row order, R1 may determine the outcome. If it uses `COLLECT`, the engine may return multiple outputs or require aggregation. Explanations must state the hit policy explicitly.

### Hit Policies

Decision tables typically have strategies such as:

- **Unique:** at most one rule may match.
- **Any:** multiple rules may match, but outputs must be equivalent per rules.
- **First:** select the first rule in table order.
- **Priority:** select the output with the highest priority.
- **Collect:** gather results from all matching rules.
- **Rule order:** return results in rule order.

Hit policy names and details depend on the DSL/engine. Explanations must show the actual applied policy, not merely list matching rows.

### Aggregation

With `collect`, the engine may `sum`, `min`, `max`, `count`, or union outputs. Explanations should show component outputs and the aggregation operation.

Example:

~~~text
Matched discounts: [5, 10, 3]
Aggregation: SUM
Final discount: 18
~~~

## 11. Aggregated Results and Decision State

A decision can be built across multiple steps rather than by a single rule.

Example state progression:

~~~text
PENDING -> VALIDATED -> APPROVED -> FULFILLMENT_READY
~~~

The engine may maintain a state accumulator or decision context. Explanations must report before/after states, the rule or action causing transitions, and transition conditions.

### Accumulators

Multiple rules can update the same accumulator such as scores, flag sets, or reason lists. Record each contribution and calculation so the final total can be explained.

### Score Aggregation

Example:

~~~text
score = 0
HighUtilization contributes +25
LatePayment contributes +40
TrustedHistory contributes -15
final score = 50
~~~

Explanations should record each contribution, its source, and the running total at each step. If scores have caps, floors, or normalization, those transformations must also be shown.

### Overrides

A rule may override an earlier result. Explanations must state the prior value, new value, overriding rule, and the policy permitting that action.

### Default Decisions

If no rule matches, the engine may use a default outcome. Display `DEFAULT_APPLIED` and the default configuration rather than fabricating a reason as if a rule matched.

### Manual Review

A decision may route to manual review when data is missing, rules conflict, or confidence is low. Explanations should specify the review trigger condition and what reviewers need to inspect.

## 12. Reason Codes and Reason Hierarchy

A reason code is a stable identifier representing a business reason. It allows APIs, reports, UIs, and downstream systems to share a common taxonomy.

Example:

~~~text
HIGH_VALUE_ORDER
CUSTOMER_NOT_VERIFIED
RISK_THRESHOLD_EXCEEDED
MISSING_REQUIRED_DOCUMENT
MANUAL_REVIEW_REQUIRED
~~~

### Why Are Reason Codes Needed?

Do not use verbatim explanation sentences as machine-readable contracts because wording can change, require translation, or be tailored to users. Stable reason codes support analytics and integration.

### Reason Hierarchy

Reasons can be organized into groups:

~~~text
ELIGIBILITY
  INELIGIBLE_CUSTOMER
  MISSING_DOCUMENT

RISK
  RISK_THRESHOLD_EXCEEDED
  SUSPICIOUS_ACTIVITY

POLICY
  HIGH_VALUE_ORDER
  REQUIRES_MANAGER_APPROVAL
~~~

Hierarchies help UIs group reasons and support reporting. Avoid changing codes or meanings without versioning the contract.

### Primary and Contributing Reasons

An outcome may have one primary reason and multiple contributing reasons. For example, a `REJECTED` decision has primary reason `RISK_THRESHOLD_EXCEEDED`, while other reasons provide context.

### Reasons Are Not Rule IDs

A rule ID identifies an implementation/policy element; a reason code describes a business reason. A reason may be produced by different rules across versions. Keeping the two identities separate lets implementations change without breaking display contracts.

## 13. Authoring Explanations in a DSL

A DSL can let rule authors declare reason codes and message templates alongside rules.

Example:

~~~text
rule HighValueOrder {
    when order.total >= 1000;
    then requireManagerApproval;

    explain {
        code = "HIGH_VALUE_ORDER";
        message = "Order total exceeds the automatic approval limit.";
        parameters = [order.total, 1000];
        category = "ELIGIBILITY";
    }
}
~~~

This is illustrative syntax. An implementation must define message templates, parameter binding, localization, and handling when expressions contain sensitive data.

### Explanation Metadata in Rules

A rule may declare:

- Reason code.
- Reason category.
- Message template or message key.
- Parameters allowed in the message.
- Visibility level.
- Authorized audiences.
- Link to policy documentation.
- Explanation contract version.

### Do Not Hardcode All Prose into the Engine

The engine should produce structured reasons and parameters. The UI or presentation layer can translate, format numbers, and construct prose by audience. This avoids mixing business logic with display language.

### Reasons Can Arise from Rule Combinations

A composite reason may depend on multiple rules. For instance, `MANUAL_REVIEW_REQUIRED` may be emitted when one rule requests review or when two rules produce conflicting results. Explanations must store contribution sources so readers can trace back.

## 14. Designing Explanation Messages and Language

A friendly explanation clearly states facts and meaning while avoiding unnecessary internal jargon.

Comparison:

| Phrasing | Issue or Advantage |
|---|---|
| `Rule HVO_01 fired.` | Useful for developers, but gives no business reason. |
| `Order total is 1,500, exceeding the 1,000 auto-approval limit.` | States meaningful data and threshold. |
| `Decision node 0x8A3 returned false.` | Internal detail, hard for users to understand. |
| `Application lacks verification info, so additional documents are needed.` | States status and next step. |

### Message Templates

A message template can use keys and parameters:

~~~text
messageKey: decision.high_value_order
parameters:
  amount: 1500
  threshold: 1000
~~~

The presentation layer can generate sentences suited to the locale. Do not store only a single-language string if the system must support multiple languages.

### Displaying Values

Numeric values must be formatted by locale, currency, and precision. `1500.00 USD` may render differently per locale. However, structured records must retain typed values to preserve accuracy.

### Avoid Overstating Conclusions

If an engine only detects a risk signal, the explanation should say "shows indicators requiring review" rather than asserting fraud. Explanations must reflect the exact level of evidence provided by rules.

### State Next Steps

When an outcome requires action, clearly specify documents to add, groups needed to approve, or follow-up checks. Suggested actions must come from defined policies, never inferred beyond engine outputs.

## 15. Explaining Non-Matching Rules

Explaining why a rule did not match is often harder than explaining why a rule matched, especially with multiple conditions.

Example:

~~~text
rule TrustedCustomerDiscount {
    when customer.status == TRUSTED
      and customer.ageInMonths >= 12
      and order.total >= 500;
    then applyDiscount(10);
}
~~~

Input:

~~~text
status = TRUSTED
ageInMonths = 8
order.total = 900
~~~

Explanation:

~~~text
Rule: TrustedCustomerDiscount
Status: NOT_MATCHED

Condition 1: TRUSTED == TRUSTED -> true
Condition 2: 8 >= 12 -> false
Condition 3: 900 >= 500 -> true

Overall: false
Primary failed condition: customer.ageInMonths >= 12
~~~

### All Conditions or Only the First Condition?

If the DSL uses short-circuiting, the engine may evaluate only up to the condition sufficient to determine the result. To display all conditions, do not re-run expressions blindly if they have side effects or read changing data. A dedicated explain evaluation mode for pure expressions can be designed, or a full trace captured during the original run.

### Missing Data

If `customer.ageInMonths` is absent, explanations must show `UNKNOWN` or `MISSING_INPUT` per semantics. Do not present it as if the value were 0.

### Scope and Disabled Rules

A rule may not be evaluated due to scope, date windows, tenant, feature flags, or disabled status. These are skip reasons, not failed conditions.

## 16. Explaining Rules That Matched Without Producing the Final Outcome

A rule can match without contributing to the final outcome.

Common cases:

- Activation was overridden by a higher-priority rule.
- Decision used a first-hit policy and stopped earlier.
- Rule belonged to a mutual exclusion group and was eliminated.
- Action was cancelled because execution ended.
- Output was aggregated, yet contribution was 0 or capped.
- Another rule overrode the output.
- Rule matched in an unselected branch.

Explanations should separate statuses:

~~~text
conditionStatus = MATCHED
activationStatus = CREATED
executionStatus = SUPPRESSED
contributionStatus = NOT_INCLUDED
~~~

Showing only `MATCHED` misleads users into thinking that rule decided the outcome. Showing only `NOT_MATCHED` makes the trace factually wrong.

## 17. Explaining Outcomes in Forward Chaining

Forward chaining starts from known facts and applies rules to infer new facts or actions. New facts can activate subsequent rules.

Example:

~~~text
rule VerifyCustomer {
    when customer.documentsVerified == true;
    then assert customer.verified = true;
}

rule EligibleForCredit {
    when customer.verified == true
      and customer.income >= 2000;
    then assert customer.creditEligible = true;
}

rule ApproveCredit {
    when customer.creditEligible == true;
    then approveCredit;
}
~~~

A trace might read:

1. Fact `documentsVerified = true` exists.
2. `VerifyCustomer` matches and creates fact `verified = true`.
3. The new fact activates `EligibleForCredit`.
4. The rule matches because income is 2,500.
5. Fact `creditEligible = true` is created.
6. `ApproveCredit` matches and its action executes.

### Fact Provenance

Each derived fact should store its creation source: rule ID, execution ID, input facts, and action. If a fact is supported by multiple rules, multiple provenance paths can be stored.

### Truth Maintenance

If a source fact is retracted or changed, the engine may need to retract dependent derived facts. Explanations must show which facts were invalidated and which rules lost support.

## 18. Explaining Outcomes in Backward Chaining

Backward chaining starts from a goal or query and finds rules capable of proving that goal.

For example, goal `customerEligible` can be proved by:

~~~text
customerEligible if
    customerVerified
    and incomeAboveThreshold;

customerVerified if
    documentsVerified
    and identityMatched;
~~~

Explanations can present a proof tree:

~~~text
Goal: customerEligible -> PROVED
├── customerVerified -> PROVED
│   ├── documentsVerified -> PROVED
│   └── identityMatched -> PROVED
└── incomeAboveThreshold -> PROVED
~~~

If the goal is not proved, distinguish between:

- Counter-evidence exists.
- Insufficient data.
- No rule supports the goal.
- Unresolved reasoning cycle.
- Search halted due to resource limits.

"Unproved" does not always mean "proved false". Explanations must follow engine logic, especially if the DSL uses non-monotonic reasoning or negation-as-failure.

## 19. Explaining Outcomes in Decision Tables and DMN-Style Decisions

Decision models typically separate input data, decision nodes, decision tables, and outputs. Explanations should link node outcomes to used input nodes and rule rows.

A decision graph may look like:

~~~text
Application
  |
  v
ApplicantRisk -----> Eligibility
  |                     |
  v                     v
CreditLimit <-------- Decision
~~~

### Decision Dependencies

If `CreditLimit` depends on `ApplicantRisk` and `Eligibility`, explanations must indicate which output was computed first, which values were passed in, and which dependency changed the outcome.

### Hit Policy Explanation

For decision tables, store the hit policy, matched rows, each row's output, and the aggregation/selection method.

### Decision Requirements Graph

A decision can depend on multiple inputs and other decisions. A trace graph lets readers walk backward from the final outcome to data sources and rule rows.

### Reusing Decision Results

If a decision node is used by multiple other nodes, identify execution/call contexts to explain results along the exact path, avoiding mixing up outputs from two separate evaluations.

## 20. Explaining Outcomes with Missing or Uncertain Data

A decision may lack sufficient information to conclude.

Data statuses may include:

- `PRESENT`: valid value present.
- `MISSING`: no data provided.
- `NULL`: data present with `null` value.
- `INVALID`: data violates schema/type.
- `STALE`: data too old per freshness policy.
- `UNKNOWN`: cannot yet be determined.
- `REDACTED`: value hidden per access permissions.

### Three-Valued Logic

If the DSL supports `TRUE`, `FALSE`, and `UNKNOWN`, truth tables for `and`, `or`, and `not` must be defined. Explanations must record each operand's result so readers understand why the overall expression is unknown.

Example:

~~~text
customer.isVerified == true   -> UNKNOWN (missing data)
order.total >= 1000           -> TRUE
UNKNOWN and TRUE              -> UNKNOWN
decision                      -> MANUAL_REVIEW
~~~

### Confidence

Some engines use confidence or probability. Explanations must distinguish data source confidence, rule-computed scores, and calibrated probabilities. Do not present a score as a probability unless the model defines it as such.

### Data Freshness

If data comes from a slowly updated source, explanations can include timestamps and freshness statuses. A decision based on stale data may warrant a warning or re-evaluation request.

## 21. Explaining Actions and Side Effects

Rules can perform actions like sending notifications, updating state, creating tasks, or calling services. Explanations must show whether an action was requested, started, succeeded, failed, or cancelled.

An action record may include:

~~~text
ActionExecution
  actionId
  ruleId
  status
  startedAt
  completedAt
  inputSummary
  outputSummary
  errorCode
  retryCount
~~~

### Matching Does Not Guarantee Action Success

A rule may match while a service call fails. The business outcome may remain `PENDING` or transition to `ERROR`. Explanations must separate why a rule activated from action execution outcomes.

### Retries

If an action retries, traces should record each attempt or at least attempt count, transient errors, and the final result. Do not make an action look like it succeeded on the first try if it actually retried three times.

### Idempotency

If an effectful action is retried, record the idempotency key or operation identity per policy. Explanations need not expose secret keys, but should indicate deduplication if it affected the outcome.

### Compensation

In workflows or rule processes, a later action may fail and trigger compensation. Explanations should link compensation to the original action and record the rollback result, rather than erasing the original action from the trace.

## 22. Explanation Traces and Event Models

One reliable way to build explanations is emitting structured execution events while the engine runs.

Example events:

~~~text
DecisionStarted
RuleEvaluated
ConditionEvaluated
RuleMatched
ActivationCreated
ConflictResolved
ActionStarted
ActionCompleted
DecisionCompleted
~~~

Each event may contain:

- Event ID and execution ID.
- Parent/cause event ID.
- Decision and rule identity/version.
- Timestamp or logical sequence number.
- Source location.
- Status and reason code.
- Input/output summary.
- Data provenance reference.

### Event Sequence

Sequence numbers determine ordering within an execution. Timestamps alone may be insufficient when events occur close together or clocks across processes are unsynchronized.

### Causality

Cause/parent links show which event triggered the next event. In forward chaining, a `FactAsserted` can cause `RuleActivated`. In distributed decisions, trace context links service calls and callbacks.

### Event Sourcing and Explanation

If the engine stores full events, explanations can be synthesized from the event stream. However, event sourcing does not automatically make explanations readable; a projection layer is needed to aggregate technical events into reasons and narratives.

### Trace Granularity

Recording every operation can generate huge data volumes. Multiple trace levels can be provided: summary, rule-level, condition-level, and full execution. Capture levels should match needs and data policies.

## 23. Designing APIs to Return Explanations

APIs should separate stable outcomes from presentation text and detailed traces.

Example response:

~~~json
{
  "executionId": "exec-2026-00125",
  "decision": "OrderApproval",
  "decisionVersion": "12",
  "outcome": {
    "code": "REQUIRES_REVIEW",
    "label": "Manager approval required"
  },
  "reasons": [
    {
      "code": "HIGH_VALUE_ORDER",
      "category": "ELIGIBILITY",
      "parameters": {
        "amount": 1500,
        "threshold": 1000
      },
      "contribution": "PRIMARY"
    }
  ],
  "trace": {
    "reference": "trace-00125",
    "detailLevel": "RULE"
  }
}
~~~

This is an illustrative API contract. Actual schemas must define required fields, types, versions, and trace pagination.

### Outcome Code

Outcome codes should be stable and machine-readable. Labels can be translated or rephrased.

### Reason Codes and Parameters

The reason code is the reason's identity; parameters hold typed data for the presentation layer to format messages. Specify which parameters may be returned externally.

### Trace References

Detailed traces can be fetched via a separate endpoint to keep primary responses small. Trace references require authorization and retention policies.

### Detail Level

Callers can request `summary` or `detailed` levels if authorized. Clients should not arbitrarily request all internal data if doing so exposes policies or sensitive information.

### API Versioning

Changes to reason taxonomies, trace structures, or outcome semantics require versioning. Clients should not have to parse prose to determine logic.

## 24. Presenting Explanations to Different Audiences

A single execution may need different forms of explanation.

### End Users

Prioritize the outcome, main reasons, information needed, and next steps. Do not display rule IDs, internal variables, or unnecessary implementation details.

Example:

~~~text
Order requires manager approval because the total value of 1,500 exceeds the automatic limit of 1,000.
You can submit an approval request to continue processing.
~~~

### Domain Experts

Show matched rules, failed conditions, priority, policy version, and relevant data to verify rule correctness.

### Developers

Show source locations, rule/node IDs, condition trees, fact bindings, execution order, activations, and runtime errors.

### Auditors / Compliance Reviewers

Show principal, execution time, decision version, input provenance, policy version, reason codes, approvals, and evidence integrity.

### Operators / Support

Show action statuses, service dependencies, retries, timeouts, and correlation IDs needed for operational investigation.

### One Trace, Multiple Projections

A canonical structured trace can be stored and then projected per audience. This avoids maintaining multiple out-of-sync explanation sources.

## 25. Security and Access Control for Explanations

Explanations can reveal personal data, anti-fraud conditions, internal thresholds, or policy logic. Not everyone should see the same level of detail.

### Data Minimization

Collect and display only data needed to explain. If knowing `incomeBelowThreshold` suffices, there is no need to expose the entire income profile.

### Redaction

Sensitive values can be masked or replaced with categories. Structured traces can still retain references to separately protected evidence.

### Role-Based Access

End users see reason codes and messages; policy experts see conditions; developers see technical traces; auditors see provenance per permissions. Authorization must be enforced on the server, not merely hidden in the UI.

### Policy Confidentiality

In some systems, exposing all rules or thresholds lets users game outcomes. Reasons can provide sufficient transparency without revealing anti-fraud internals. Disclosure levels must follow policy and legal requirements, never falsifying explanations.

### Tenant Isolation

Executions, traces, and evidence of one tenant must not be accessible from another tenant. Unpredictable trace IDs do not substitute for authorization.

### Retention and Deletion

Explanations may contain personal data or business information. Appropriate retention, deletion, and legal holds are required. Reason codes may be kept longer than raw inputs if policy permits.

### Integrity

For critical decisions, execution evidence can be signed or hashed to detect tampering. Integrity metadata must bind to versions and the protected data scope.

## 26. Reproducibility and Decision Replay

An explanation is valuable when it is clear which data and policy produced the decision.

### Pin Decision Version

Each execution must record decision/rule versions, language version, and engine version. If rules are edited later, historical explanations must still point to the executed version.

### Pin Input Snapshot

Record normalized inputs or references to retrievable snapshots. Storing only a request ID is insufficient if source data can change or be deleted.

### External Data

If rules read data from external services, record appropriate values/versions/timestamps or evidence references. Replaying by calling current services may produce different outcomes.

### Clock and Randomness

Rules may depend on time, random values, or sequences. For reproducibility, record clock instants, timezones, random seeds, or generated values. Do not assume replaying with the current clock recreates historical results.

### Engine Semantics

Engine versions can change rule ordering, type coercion, or behavior. Replay requires the exact semantics version or an intentional compatibility layer.

### Replay Is Not Always Safe

If rule actions send emails, charge payments, or mutate systems, re-running an execution can duplicate side effects. Provide a dry-run/replay mode that evaluates without executing actions, or use a sandbox with idempotency controls.

## 27. Comparing Explanations Across Two Decision Versions

When a policy changes, organizations may want to know how the same input behaves differently.

Process:

1. Keep the input snapshot fixed.
2. Run the old decision version in replay/dry-run mode.
3. Run the new version with the same input semantics.
4. Compare outcomes, matched rules, reason codes, and contributions.
5. Identify which rule or threshold caused the difference.

Example:

| Component | Version 11 | Version 12 |
|---|---|---|
| HighValueOrder threshold | 1,500 | 1,000 |
| Rule matched | No | Yes |
| Outcome | APPROVED | REQUIRES_REVIEW |
| Primary reason | AUTO_APPROVAL | HIGH_VALUE_ORDER |

### Counterfactual Explanations

Counterfactuals explain what minimal change would produce a different outcome. For example: "If the order total were below 1,000, the manager-approval rule would not match."

Counterfactuals must be computed based on real semantics and constraints. Do not suggest artificial or uncontrollable data changes as guaranteed instructions to achieve a desired outcome.

### What-If Analysis

What-if allows modifying hypothetical inputs and re-running decisions safely. Results must be labeled as simulations, not mistaken for official decisions.

## 28. Explaining Scores and Hybrid Decision Models

A DSL can combine rule-based logic with scores or predictive models.

Example:

~~~text
score RiskScore(application) {
    base = 20;
    if latePayments > 2 then base += 30;
    if verifiedIncome then base -= 10;
    if suspiciousDevice then base += 40;
}

decision RiskOutcome(application) {
    when RiskScore(application) >= 80 then REJECT;
    when RiskScore(application) >= 50 then REVIEW;
    otherwise APPROVE;
}
~~~

Explanations must separate:

- Initial score or baseline.
- Contribution of each rule/feature.
- Transformations, clamping, or normalization.
- Decision thresholds.
- The rule determining the final outcome.

### Contribution Does Not Imply Causation

A feature contributing to a score does not automatically prove it is the sole cause of the outcome. Explanations should say "contributed to the score" or "used by rule" rather than claiming causality unless proven by the system.

### Score Calibration

If a score is presented as a probability, proper calibration is required. If it is merely a heuristic score, the UI must call it a score and explain the scale.

### Feature Attribution

If external models exist, explanations can pull attribution from the model service. Record model versions and attribution methods; do not infer feature importance solely from the final output.

## 29. Explainability for Adverse Decisions and Appeals

When an outcome is adverse, explanations must be specific enough for recipients to understand the issue and know how to request review.

A useful explanation should:

- State the outcome in clear language.
- Provide stable reason codes.
- Describe key influencing factors or conditions.
- Distinguish missing data from unmet criteria.
- Indicate updatable information or appeal workflows if available.
- Record decision version and timestamp.
- Allow authorized personnel to inspect detailed traces.

### Do Not Provide Fabricated Reasons

If the decision engine rejects due to a misconfigured technical rule, do not present it as if the customer violated a business criterion. Separate business rejections from execution failures and route technical errors appropriately.

### Human Review

An authorized reviewer can inspect data and policy. Explanations should provide evidence rather than implying automated outcomes are unchangeable.

### Correction and Appeals

If users can correct data or appeal, explanations should indicate channels and required information. Do not expose details that reveal anti-fraud mechanisms beyond policy limits.

## 30. Designing a Versioned Explanation DSL

Reason codes and message contracts should be managed as part of the public interface of the decision DSL.

A conceptual structure:

~~~text
explanationDefinition HighValueOrderReason {
    code = "HIGH_VALUE_ORDER";
    category = "ELIGIBILITY";
    severity = "INFO";
    messageKey = "decision.high_value_order";
    parameters {
        amount: Money;
        threshold: Money;
    }
    audience = [CUSTOMER, OPERATOR, AUDITOR];
}
~~~

### Reason Schema

Each reason must define code, category, parameter types, audience, localization key, and semantics. Changing required parameters can be a breaking change for clients.

### Message Catalog

Message text can be managed in separate resource bundles. Reason codes map to message keys; locale resolvers pick appropriate translations.

### Backward Compatibility

Changing message wording while keeping codes and parameters lets API clients continue working. If a reason code's meaning changes, create a new code or version the contract.

### Deprecated Reasons

Old reasons can be marked deprecated while remaining readable in historical records. Do not reuse old codes for new meanings.

### Unknown Reason Codes

Older consumers may receive new codes. Provide safe display fallbacks such as generic labels or message keys, while keeping the raw code for telemetry and support.

## 31. Performance and Cost of Collecting Explanations

Recording detailed explanations can consume CPU, memory, and storage, especially when decisions evaluate thousands of rules.

### Trace Levels

Can provide:

- Summary: outcome and primary reasons.
- Rule: status of each rule.
- Condition: each predicate and operand result.
- Full: all events, fact lineage, activations, and actions.

### Lazy Detail

The engine can store compact traces or references to an event store, loading condition details only when authorized users request them. However, if data is not captured at execution time, exact later reconstruction may not always be possible.

### Sampling

Sampling can be used for performance telemetry, but is unsuitable when every decision requires explanation or audit. Separate observability sampling from mandatory explanation persistence.

### Aggregation

For rules running repeatedly across many records, match counts and reason counts can be aggregated rather than storing full payloads. For individual decisions, preserve identity and evidence per business requirements.

### Storage Tiers

Summaries may be retained longer than full traces; raw inputs may have shorter retention; audit metadata can follow policy. Ensure trace references do not point to purged data when APIs promise accessibility.

## 32. Observability and Correlation

Explanations often span multiple services or asynchronous executions. IDs are needed to connect events.

Useful identifiers:

- `executionId`: a single decision run.
- `decisionId` and `decisionVersion`: program identifiers.
- `ruleId` and `ruleVersion`: rule identifiers.
- `traceId`: links distributed traces.
- `correlationId`: links activities in the same business flow.
- `causationId`: identifies the event/action that caused the current step.
- `factId`: identifies facts or data snapshots.
- `actionExecutionId`: identifies one action execution.

### Structured Logging

Logs should include identifiers and event codes, not just free-form messages. This enables querying executions, aggregating errors, and linking to explanation records.

### Metrics

Metrics may include:

- Execution counts by outcome/reason.
- Rule match and non-match rates.
- Evaluation error frequency.
- Evaluation latency by decision/rule.
- Suppressed activation counts.
- Trace sizes and storage costs.
- Rate of executions with complete explanations.
- Requests denied due to authorization.

### Avoid Unbounded Cardinality Metric Labels

Execution IDs or user IDs should not become metric labels if they create huge cardinality. Use traces/logs for fine-grained IDs and metric labels for bounded dimensions.

## 33. Testing Explanations

A correct decision with a wrong explanation can still mislead users. Therefore, explanations must be tested as contracted outputs.

### Rule Trace Tests

Given fixed inputs, verify which rules were evaluated, matched, fired, skipped, or errored.

### Condition Trace Tests

Verify operand values, short-circuiting, null/unknown, and overall results.

### Conflict Resolution Tests

Create inputs where multiple rules match and verify priority, hit policy, agenda order, or mutual exclusion are explained accurately.

### Reason Code Tests

Verify outcomes attach the right primary/contributing reasons, parameters are properly typed, and codes are stable.

### Negative Explanation Tests

Test non-matching rules, skipped rules, cancelled actions, and rules that matched without contributing to the final result.

### Data Lineage Tests

Verify derived facts show correct sources and transformations, and external data carries timestamps/versions.

### Security Tests

Verify different roles receive appropriate detail levels, secrets are redacted, and tenant isolation is preserved.

### Replay Tests

Re-run with the same version/input snapshot and verify outcome and explanation semantics, including when clocks or external dependencies are mocked.

### Contract Tests

Check JSON schemas, reason code catalogs, localization fallbacks, and client handling of unknown reasons.

### Snapshot/Golden Tests

Save sample explanations to catch unintended changes. Do not compare exact prose if localization or wording may vary; compare structured reasons and trace semantics.

## 34. Java Example: Representing Structured Explanations

An implementation can use dedicated data types for outcomes, reasons, and rule evaluations.

~~~java
enum EvaluationStatus {
    NOT_EVALUATED,
    SKIPPED,
    MATCHED,
    NOT_MATCHED,
    UNKNOWN,
    EVALUATION_ERROR,
    FIRED,
    SUPPRESSED
}

record Reason(
    String code,
    String category,
    Map<String, Object> parameters,
    boolean primary
) {}

record RuleEvaluation(
    String ruleId,
    String ruleVersion,
    EvaluationStatus status,
    String skipReason,
    String sourceLocation
) {}

record DecisionExplanation(
    String executionId,
    String decisionId,
    String decisionVersion,
    String outcomeCode,
    List<Reason> reasons,
    List<RuleEvaluation> ruleEvaluations
) {}
~~~

This is an illustrative model. In production systems, `Map<String, Object>` can be replaced by a typed value model or JSON value schema to preserve types and better control serialization.

### Recording Evaluations at Runtime

~~~java
final class ExplanationCollector {
    private final List<RuleEvaluation> evaluations = new ArrayList<>();
    private final List<Reason> reasons = new ArrayList<>();

    void record(RuleEvaluation evaluation) {
        evaluations.add(evaluation);
    }

    void addReason(Reason reason) {
        reasons.add(reason);
    }

    List<RuleEvaluation> evaluations() {
        return List.copyOf(evaluations);
    }

    List<Reason> reasons() {
        return List.copyOf(reasons);
    }
}
~~~

The collector should belong to the execution context or be passed explicitly, avoiding shared static mutable state across concurrent executions. In concurrent engines, each execution needs an independent collector or event stream.

### Separating Execution from Presentation

The engine records `HIGH_VALUE_ORDER` along with typed parameters. A presentation service selects Vietnamese or English messages, formats currencies, and applies redaction rules. This keeps decision logic independent of UI or locale.

## 35. Complete Explanation Example

Input:

~~~json
{
  "orderId": "ORD-1042",
  "total": 1500,
  "currency": "USD",
  "customerStatus": "TRUSTED",
  "riskScore": 25
}
~~~

Decision DSL:

~~~text
decision OrderApproval(order) {
    rule FraudAlert priority 200 {
        when order.riskScore >= 90;
        then reject;
        explain code "RISK_THRESHOLD_EXCEEDED";
    }

    rule HighValueOrder priority 100 {
        when order.total >= 1000;
        then requireManagerApproval;
        explain code "HIGH_VALUE_ORDER";
    }

    rule TrustedCustomer priority 80 {
        when order.customerStatus == TRUSTED;
        then approve;
        explain code "TRUSTED_CUSTOMER";
    }
}
~~~

An illustrative execution trace:

~~~text
Decision: OrderApproval@12
Execution: exec-1042

FraudAlert
  condition: 25 >= 90 -> false
  status: NOT_MATCHED

HighValueOrder
  condition: 1500 >= 1000 -> true
  status: MATCHED
  activation: CREATED

TrustedCustomer
  condition: TRUSTED == TRUSTED -> true
  status: MATCHED
  activation: CREATED

Conflict resolution
  strategy: PRIORITY
  selected: HighValueOrder (100)
  suppressed: TrustedCustomer (80)

Outcome: REQUIRES_REVIEW
Primary reason: HIGH_VALUE_ORDER
~~~

User-facing explanation:

~~~text
Order ORD-1042 requires manager approval because the total of 1,500 USD exceeds the 1,000 USD automatic limit.
The customer is in the trusted tier, but under current policy, the high-value order rule has higher priority.
~~~

This example illustrates why explanations must show both rule matching and conflict resolution. Showing only "trusted customer" or "high-value order" would leave readers wondering why the final outcome was review instead of approval.

## 36. Common Design Mistakes

**Storing only the final outcome.** Impossible to know which rules or data led to the outcome; store structured reasons and appropriate traces.

**Treating every matched rule as fired.** Match, activation, execution, and contribution are distinct states.

**Treating non-matching rules as unevaluated.** Short-circuiting, scope, disabled state, and evaluation errors need separate statuses.

**Re-running expressions to generate explanations.** Expressions may depend on time, randomness, external services, or side effects; explanations should come from the original execution.

**Storing only free-form prose.** Messages are hard to aggregate, translate, and keep compatible; use reason codes with typed parameters.

**Not recording conflict resolution.** When multiple rules match together, a match list cannot explain why one rule won.

**Turning missing data into false.** This corrupts semantics and can create unfounded adverse decisions.

**Not recording decision versions.** Policy changes make historical explanations impossible to reproduce or verify.

**Dumping entire inputs into explanations.** Leaks sensitive data and makes real reasons harder to find.

**Exposing too many policy details.** End-user explanations can inadvertently leak thresholds or anti-fraud logic. Audience-based access is required.

**Using reason codes as rule IDs.** Implementation changes will break display and reporting contracts.

**Conflating action failures with decision outcomes.** A rule may match while its action fails; do not report the decision as successful.

**Not retaining provenance of derived facts.** Cannot trace back data or rules that created used facts.

**Not testing explanations.** Outcomes can be right while messages or reasons are wrong, causing misunderstandings and operational risk.

## 37. Workflow for Designing Result Explanations in a Rule and Decision DSL

A practical workflow may include:

1. **Identify audiences:** end users, domain experts, developers, operators, and auditors.
2. **Define outcome contract:** outcome codes, statuses, and semantics for defaults, manual review, and errors.
3. **Model rule lifecycle:** evaluated, skipped, matched, activated, fired, suppressed, and cancelled.
4. **Define condition traces:** operand results, short-circuiting, unknown/null, and evaluation errors.
5. **Track facts:** inputs, external data, derived facts, sources, versions, and timestamps.
6. **Record conflict resolution:** priority, agenda, hit policy, groups, and aggregations.
7. **Design reason taxonomy:** primary/contributing reasons, categories, codes, and typed parameters.
8. **Separate messages from logic:** localization, formatting, and audience projections.
9. **Design execution events:** sequence, parent/cause, trace ID, and source location.
10. **Define APIs:** summary, detailed trace, pagination, versioning, and authorization.
11. **Design security:** redaction, data minimization, policy confidentiality, and retention.
12. **Ensure replay:** pin decision/engine versions, input snapshots, external data, and clocks.
13. **Test:** positive/negative rules, conflicts, missing data, reason contracts, security, and replay.
14. **Measure:** trace cost, explanation coverage, latency, storage, and display errors.

## 38. Checklist for a Decision Explanation

Before releasing explanations for a decision, verify:

- Are outcome codes and labels clear?
- Are decision/rule/engine versions recorded?
- Which rules were evaluated, matched, skipped, or errored?
- Are match, activation, firing, and contribution distinguished?
- Can condition traces explain operands and short-circuiting?
- Do missing, null, and unknown preserve proper semantics?
- Do facts have required sources, timestamps, and provenance?
- Are conflict resolution and hit policies recorded?
- Are primary and contributing reasons accurate?
- Are reason codes stable and parameters typed?
- Are messages suited to audience and locale?
- Do action statuses distinguish success, failure, retry, and cancellation?
- Is sensitive data redacted according to permissions?
- Do traces link execution/correlation IDs?
- Can historical outcomes be reproduced or verified?
- Does the explanation distinguish business rejection from technical failure?
- Are there tests for non-matching rules and suppressed rules?

## 39. Deliverables After Designing Result Explanation

A complete explanation mechanism for a rule and decision DSL typically provides:

- **Outcome contract:** machine-readable results, statuses, and decision semantics.
- **Rule evaluation model:** evaluated, skipped, matched, activated, fired, suppressed, and error statuses.
- **Condition trace:** expression trees, operand values, short-circuiting, and unknown handling.
- **Fact provenance:** data sources, derived facts, versions, timestamps, and freshness.
- **Conflict resolution record:** priority, agenda, hit policy, rule groups, and aggregation.
- **Reason taxonomy:** reason codes, categories, primary/contributing roles, and typed parameters.
- **Presentation layer:** message templates, localization, formatting, and audience-specific projections.
- **Execution trace:** event sequence, causality, action status, source locations, and correlation.
- **API contract:** summary, detailed trace, versioning, pagination, and authorization.
- **Security policy:** data minimization, redaction, policy confidentiality, tenant isolation, and retention.
- **Replay evidence:** decision version, engine version, input snapshot, external data, and clock context.
- **Test/observability strategy:** trace correctness, reason contracts, privacy, replay, coverage, latency, and storage costs.

Result explanation turns rule engine outputs into understandable, inspectable, and traceable decisions. For explanations to be trustworthy, the engine must capture evaluation processes during execution: data used, condition results, rule activations, conflict resolution, action statuses, and reason codes. Match, skip, fire, and contribute states must be distinguished; missing data must preserve semantics; decision versions and input provenance must be pinned for historical explanation. The presentation layer can generate tailored renderings for each audience, provided all draw from the same structured explanation. Combining a stable reason taxonomy, causal traces, access controls, and independent testing enables rule and decision DSLs to deliver transparent results while protecting sensitive data and confidential policy logic.
