# Feature Flag Changes While Work Is in Progress

Feature flags allow changing application behavior via runtime configuration without redeploying source code. A flag can enable a new algorithm, shift traffic to another dependency, alter calculation rules, or disable a feature during an incident. This mechanism enables rapid rollout and rollback, yet raises an important question: what happens if a flag value changes while a unit of work has already started but has not yet finished?

A request may begin while a flag is enabled, call multiple services, write data, wait for callbacks, and only then complete. If each step re-reads the flag and receives different values, a single unit of work can execute half under old logic and half under new logic. For long workflows, queue workers, multi-step transactions, or retries, such changes can cause inconsistent results, duplicate side effects, or unrecoverable states.

Reliability testing must identify when flags are evaluated, the effective scope of changes, and how in-flight work is handled. This lesson belongs to the **Time and Configuration** chapter of the **Reliability Testing** module, focusing on **Feature flag changes while work is in progress**. The goal is to verify config-version consistency, safe completion or cancellation, impacts on retries and data, and recovery evidence against SLIs/SLOs and RTO/RPO.

## 1. Feature Flags and the Lifecycle of a Unit of Work

A feature flag is a configuration decision evaluated by the application based on context. Values can be on/off, a variant, a rollout percentage, or a multi-option parameter.

Examples:
- Enabling a new pricing algorithm for a group of tenants.
- Routing a fraction of requests to a new API version.
- Disabling exports when the system is overloaded.
- Selecting a cache backend by region.
- Enabling an extra verification step in a payment flow.
- Switching workers to a new message format.

A unit of work typically passes through multiple stages:

1. Request is received and authenticated.
2. Application resolves tenant, user, region, and context.
3. Feature flag is evaluated.
4. Work is enqueued or begins execution.
5. Internal steps and dependency calls occur.
6. One or more side effects are committed.
7. Work finishes or awaits callbacks.
8. Results are returned or checkpoints saved.

A flag can change at any point in this sequence. If the application does not define when the decision is captured, each component may evaluate the flag at its own time and produce inconsistent behavior.

### 1.1. Flag Values Are More Than Just True or False

A flag decision often depends on:
- Flag key and current value.
- Environment or deployment ring.
- Tenant, user, region, or request attributes.
- Percentage rollout and cohort selection mechanism.
- Config version or revision.
- Timestamp when config was published.
- SDK or process-level caching.
- Fallback when the control plane is unreachable.

Therefore, simply logging that a flag is enabled is insufficient. Evidence needs the flag key, evaluated value, sanitized evaluation context, config revision, and evaluation timestamp. Do not log access tokens, secrets, or unnecessary personal data.

## 2. What Can Happen When a Flag Changes Mid-Flight?

Suppose an order placement workflow starts while a flag selects tax engine version A. After reserving inventory, the flag flips to version B. The next step re-reads the flag and uses B to compute tax, even though the prior step created the reservation assuming A.

Primary risks:

- **Mixed behavior:** one logical operation executes multiple logic versions.
- **Partial transition:** some steps commit under old logic, later steps under new logic.
- **Retry inconsistency:** first attempt uses A, retry uses B and produces a different outcome.
- **Duplicate side effect:** operation re-executes under different semantics after a timeout.
- **State incompatibility:** state/checkpoints written by the old version are misunderstood by the new version.
- **Cohort drift:** the same user or workflow switches variants mid-processing.
- **Rollback ambiguity:** disabling the flag cannot undo already-committed side effects.
- **Observability gap:** logs do not reveal which revision each step used.

Not every mid-flight change is wrong. A kill switch may need immediate effect to stop dangerous behavior. What matters is defining semantics by flag type and work stage.

## 3. Choosing Semantics: Snapshot, Live Evaluation, or Stage Boundary

Three patterns are common. No single strategy fits every flag.

### 3.1. Snapshot at the Start of a Logical Operation

The application evaluates flags upon receiving work and stores the decisions in the execution context. Every step of the logical operation uses the same snapshot, even if global flags change afterward.

Appropriate when:
- Steps must share one algorithm or schema.
- Workflows span multiple services.
- Retries must reproduce the exact same semantics.
- Work is queued for delayed execution.
- Audits must explain why a transaction reached a specific result.

The advantage is predictable, replayable behavior. The downside is that an emergency change may not affect in-flight work until completion or a safe checkpoint.

Snapshots must store the evaluated value and revision, not merely the flag key. Storing only the key and re-reading the latest value on retry breaks snapshot semantics.

### 3.2. Live Evaluation at Each Step

Each stage reads the current flag value. This lets changes take effect rapidly even in running work.

Use only when:
- Each stage is semantically independent.
- Changes apply safely at step boundaries.
- State is versioned with explicit migration rules.
- Prior side effects remain compatible with the new step.
- Work can halt or compensate if new conditions no longer match.

The risk is that a single workflow mixes old and new logic. When using this strategy, log the revision at every stage and define valid state transitions.

### 3.3. Evaluation at Stage Boundaries

The application holds a snapshot per stage or transaction boundary. When entering a new stage, the system may re-evaluate flags; within a stage, values stay fixed.

This balances fast responsiveness with consistency, but requires a clear state machine. Define which stages may transition to a new revision and which must finish on the old revision.

### 3.4. Comparing the Three Strategies

| Strategy | Evaluation timing | Consistency within logical operation | Impact of emergency changes |
|---|---|---|---|
| Snapshot | At work intake/start | High if snapshot is propagated and persisted fully | In-flight work usually retains old decision |
| Live evaluation | Whenever flag is needed | Lower; can mix revisions | Fast effect, but prone to mixed behavior |
| Stage boundary | At the start of each stage | Stable within a stage, may switch between stages | Takes effect at defined boundaries |

Design docs must specify the strategy for every critical flag. Never leave behavior to chance based on SDK caching or where evaluation happens to be called.

## 4. Classifying Flags by Operational Impact

### 4.1. Release Flags

Release flags turn on new features during rollouts. Normally, a logical operation should keep its chosen variant so results stay consistent across steps.

### 4.2. Experiment Flags

Experiment flags assign cohorts or treatments. Assignment should remain stable at the chosen experimental unit, such as user, tenant, or session. If a user changes cohorts mid-flow, experiment metrics suffer cross-contamination.

For long workflows, persist the experiment assignment or cohort ID with the operation context. If an experiment ends while a workflow is still running, define whether the workflow finishes on the old treatment or switches at a safe checkpoint.

### 4.3. Operational Flags

Operational flags tune runtime behavior such as concurrency limits, backend routes, or processing levels. Some values can update live if designed for dynamic tuning. Still, changes must be bounded and avoid leaving in-flight requests on incompatible settings.

### 4.4. Kill Switches

Kill switches quickly disable a risky capability. This requires special care: some in-flight work must be allowed to finish; other work must halt immediately at a safe point.

Define:
- Is new work blocked immediately at admission?
- Does in-flight work continue?
- Is there a cancellation signal?
- If partially committed, is compensation needed?
- Are read or status-lookup capabilities preserved?
- When re-enabled, do old workflows resume?

Never assume turning off a flag automatically reverses side effects that already occurred.

## 5. Snapshots Must Bind to the Logical Operation

One logical operation can spawn multiple internal requests and retries. If each request evaluates flags independently, steps can receive conflicting decisions.

Create an execution context at the start:

~~~json
{
  "operation_id": "order-006",
  "flag_snapshot": {
    "tax_engine_v2": {
      "value": true,
      "revision": 184,
      "variant": "v2"
    },
    "inventory_route": {
      "value": "regional",
      "revision": 52
    }
  },
  "started_at_utc": "2026-12-10T03:00:00Z"
}
~~~

This example only illustrates structure. Real contexts should carry the decisions required to reproduce behavior, without storing full evaluation contexts containing sensitive or unnecessary data.

Principles:
- Bind snapshots to the logical operation ID.
- Record flag key, evaluated value, variant, and revision.
- Propagate context across service calls and messages.
- Persist snapshots with durable workflow state if work survives restarts.
- Retries of the same logical operation use the initial snapshot unless policy permits upgrading revision at a checkpoint.
- Log revisions per stage for investigation.

Do not pass only a boolean flag if logic also depends on variants, parameters, or targeting rules.

## 6. Queue Workers and Work Starting After a Flag Change

A request may be enqueued when a flag is at revision 10, while a worker picks it up after the flag moves to revision 11.

Decide timing semantics explicitly:
- **Admission-time semantics:** use the flag snapshot captured when the producer accepted the work.
- **Execution-time semantics:** the worker evaluates the flag when starting execution.
- **Checkpoint-time semantics:** the worker holds the current revision for a segment and re-evaluates at checkpoints.

Admission-time fits when the producer committed to a specific contract. Execution-time fits when the queue carries generic intent and workers apply current policy. Checkpoint-time fits long workflows with defined transition boundaries.

Messages should carry a schema version and, if needed, a flag snapshot/revision. When a new worker receives an old message, it must know how to interpret old state. Never blindly read a new flag and apply it to a payload created under an old schema without compatibility rules.

### 6.1. Message Redelivery and Retries

Messages may be redelivered after a worker crash. If each redelivery re-evaluates flags, the same message can be processed under multiple semantics.

To handle this:
- Use stable message IDs and logical operation IDs.
- Persist snapshots or revisions in durable state.
- Define whether retries keep the snapshot or may upgrade revisions.
- Use idempotency to protect side effects.
- Record distinct attempt IDs and final outcomes.
- Inspect old messages after rollout finishes.

To migrate a workflow to a new revision, perform an explicit, versioned, audited migration. Never treat redelivery as a brand-new job.

## 7. Flag Changes Between Steps with Side Effects

A multi-step workflow may create side effects across several systems. For example:
1. Reserve inventory.
2. Authorize payment.
3. Calculate shipping fee.
4. Create shipment.
5. Confirm order.

If a flag flips between step 2 and step 3, earlier steps may use the old algorithm or provider while later steps use the new provider. This is safe only if contracts and data are compatible.

Model state transitions and compensation:
- Which steps have committed?
- Which steps can be retried?
- Which steps can be reversed?
- Which steps must preserve old semantics?
- If a kill switch triggers, where does the workflow stop?
- Who owns reconciliation?

Sagas or workflow orchestration help manage steps and compensation. Still, compensation does not always fully undo an external side effect; it may create an equivalent business-level offsetting transaction.

## 8. Atomicity and Commit Boundaries

When a flag governs multiple operations requiring consistency, define the boundary where the flag decision locks in.

For example, calculating an invoice:
- Select pricing version.
- Compute line items.
- Apply discounts.
- Compute tax.
- Persist invoice.

If each step reads the flag independently, the invoice could combine line items under pricing version A with discounts under version B. Lock the version for the entire invoice calculation and save it alongside the invoice record.

If the flag changes before commit, options are:
- Continue under the old snapshot if contract allows.
- Abort before commit and restart completely under the new revision.
- Transition at a checkpoint with a defined migration.

Never change semantics silently after irreversible side effects have occurred.

## 9. Distributed Propagation and SDK Caching

Flag services typically have a control plane publishing configs and a data plane/SDK read by applications. Changes do not necessarily reach all instances simultaneously.

Sources of skew:
- Different polling intervals.
- Delayed or dropped push events.
- Unexpired SDK cache TTLs.
- Instances disconnected from the control plane.
- Regions receiving configs at different times.
- Restarting processes loading stale cached snapshots.
- Config updates applied out of order.

Thus, multiple revisions may coexist across instances temporarily. This can be acceptable if policy allows, but you must measure and know which revision is active where.

### 9.1. Revisions Are Better Than Raw Timestamps

Use monotonically increasing revisions or versions from the config authority to order changes. Wall-clock timestamps help auditing, but cross-host clock skew can make timestamp ordering misleading.

Each instance should record:
- Currently loaded revision.
- Time revision was received.
- Time revision was applied.
- Sync status.
- Config source and fallback mode.

Never assume an instance applied a config merely because the control plane published it.

### 9.2. Stale Configs and Partitions

When the SDK loses connectivity to the flag service, it may:
- Keep using the last-known-good config.
- Use default values.
- Fail closed.
- Fail open.
- Temporarily reject operations requiring the flag.

The choice depends on flag type. For non-sensitive release flags, last-known-good may be reasonable. For access-control flags or safety kill switches, fallback may need to be stricter. Document the policy and test control-plane loss.

## 10. Flag Changes and Retry Semantics

Retries are where inconsistency strikes easiest because one attempt may start before a change and the next after it.

Example:
- Attempt 1 uses payment route A and times out after the provider already received the request.
- Flag switches to payment route B.
- Attempt 2 uses route B.
- The same logical payment may now have states in two providers.

Decide:
- Do retries keep the original route/provider snapshot?
- If the old provider is unavailable, is switching routes permitted?
- Can the status of the previous attempt be queried before trying a new provider?
- Are idempotency keys shared across routes/providers?
- Who reconciles if both providers receive the request?

For operations with side effects, the safe default is usually retaining the same semantics and idempotency identity for the logical operation until its outcome is resolved. Switching providers requires a controlled migration/fallback protocol.

### 10.1. Retries Must Not Become New Workflows

Every retry must keep the original operation ID and generate a new attempt ID. If retries generate new operation IDs, the system loses deduplication and reconciliation capability.

When a flag changes:
- Record the attempt's revision.
- Record the revision locked for the logical operation.
- Distinguish intentional policy overrides from unintended drift.
- Do not silently switch cohorts or variants on old operations.

## 11. Kill Switches and Safe Cancellation

A kill switch can block new work or stop running capabilities. Distinguish:

- **Admission stop:** reject new logical operations.
- **Stage stop:** do not enter the next stage.
- **Cooperative cancellation:** signal work to halt at a safe point.
- **Immediate abort:** terminate processing immediately, safe only when cleanup and consistency are guaranteed.
- **Drain:** stop accepting new work while letting in-flight work finish.
- **Compensation:** execute offsetting actions for already-committed side effects.

A kill switch for an unsafe capability might require immediate admission stop plus cooperative cancellation at checkpoints. For transactions mid-commit, abrupt process termination leaves outcomes ambiguous. Define status lookup and reconciliation paths.

### 11.1. Draining Before Shutdown

For workers or pipelines, a strategy might be:
1. Disable admission for new jobs.
2. Mark workers as draining.
3. Allow running work to complete within a deadline.
4. Halt at a checkpoint if deadline is exceeded.
5. Persist state and idempotency records.
6. Verify queues and transactions.
7. Disable the old feature or route.

If an emergency immediate stop is required, maintain a dedicated path so accepted work is not lost or left with ambiguous side effects.

## 12. Compatibility Between Old and New Revisions

During rollouts, instances may run different code versions or config revisions simultaneously. A workflow started on old code and resumed on a new worker can hit state incompatibility.

Verify:
- Are message schemas backward-compatible?
- Is serialized state versioned?
- Can new workers read old checkpoints?
- Are old flag revisions supported for the maximum workflow lifetime?
- Can rolled-back code read state created by the new version?
- Does the database schema support both versions?

For long workflows, you cannot delete old logic just because rollout reached 100%. Old work may stay alive for hours or days. Maintain a compatibility window or provide explicit migrations.

### 12.1. Version Pinning and Migration

Version pinning keeps an operation on its chosen revision. Migration transitions state to a new revision in a verified, audited step.

Migration needs:
- Clear start preconditions.
- Source and target versions.
- Pre-transition state checks.
- Idempotent or resumable execution.
- Rollback or compensation paths.
- Proof that no old workers still write state after migration.

Never mutate a snapshot actively used by another worker without concurrency control.

## 13. Flag Targeting and Cohort Stability

Flags may target by user, tenant, region, or percentage. If evaluation context changes across requests, a logical operation can switch cohorts.

For example, a percentage rollout hashes user ID to select 10% of users. If one step hashes session ID and another hashes request ID, the same user can receive two different variants.

Ensure:
- Pick one stable assignment key.
- Keep cohort ID in the logical operation context.
- Record the targeting rule revision.
- Define behavior when user/tenant attributes change mid-workflow.
- Verify region failover does not unintentionally alter cohorts.
- Do not use unnecessary sensitive identifiers as log keys.

For experiments, define the randomization unit: user, tenant, session, or request. This unit must align with outcome analysis.

## 14. Interactions Among Multiple Feature Flags

One task may depend on multiple flags simultaneously: pricing algorithm, inventory route, payment provider, and workflow schema. Changing one flag can render a configuration combination invalid.

Example:
- Flag A enables message schema v2.
- Flag B enables worker parser v2.
- If A turns on before B, new messages arrive at workers that cannot parse the schema.
- If B turns on before A, new workers can parse both old and new schemas.
- Rolling back B while A stays on breaks compatibility.

Identify dependencies among flags and rollout ordering. Use a configuration bundle or compatibility gate to publish valid combinations as an atomic revision.

Test:
- Valid and invalid flag combinations.
- Enable/disable ordering.
- Rolling back one flag while dependent flags stay on.
- Instances receiving bundles at different times.
- In-flight workflows crossing a bundle change.

The combination space grows fast with multiple flags. Prioritize testing dependencies, state transition paths, and high-risk combinations rather than testing flags only in isolation.

## 15. Observability and Evidence to Preserve

Every logical operation needs enough metadata to answer: which flag decisions did it run with, at which revision, in which stage, and when did changes occur?

Record:
- Logical operation ID and attempt ID.
- Flag key, evaluated value, and variant.
- Config revision and targeting rule revision.
- Evaluation timestamp and stage name.
- Code version, worker version, and schema version.
- Config propagation state if relevant.
- Cancellation/kill-switch events.
- Side effect ID, transaction ID, and masked/pseudonymized idempotency key.
- State transitions and checkpoint versions.
- Final outcome and recovery result.

Event timestamps should use UTC; internal durations use monotonic clocks within the same clock domain. Revisions are the primary authority for config order; do not rely solely on timestamps across hosts.

Never log entire contexts containing tokens, emails, payment details, or sensitive data. Use test IDs, redaction, and safe correlation IDs.

## 16. Designing Mid-Flight Feature Flag Change Tests

A good test picks the exact change point in the work lifecycle and specifies expected behavior.

### 16.1. Define Hypothesis

Example: "When flag pricing_v2 flips from off to on after an order workflow has started, the existing logical order keeps its initial snapshot until completion; new orders use the new revision; retries preserve pricing semantics; all side effects reconcile."

### 16.2. Record Baseline

- Current flag value and revision.
- SDK cache TTL and propagation mechanism.
- Instance/worker count and code versions.
- Workload, concurrency, and operation mix.
- Workflow duration and checkpoint locations.
- Retry policy, idempotency, and side effect map.
- SLIs/SLOs and data invariants.

### 16.3. Create In-Flight Work

Start a logical operation and hold it at a known checkpoint. Record its snapshot, revision, operation ID, and stage.

### 16.4. Change Flag in a Controlled Way

Publish a new revision while the operation is processing. Pick timing:
- After admission, before queue.
- In queue before worker pickup.
- During a pending dependency call.
- Between two stages with side effects.
- During retry.
- After process restart before resume.

Change one factor at a time to isolate causality.

### 16.5. Observe and Verify

- Which revision did each stage use?
- Have other workers received the new revision?
- Did old logical operations retain snapshots per policy?
- Do new operations use the new revision?
- Do retries preserve semantics and idempotency identity?
- Did kill switches halt at safe points?
- Any state incompatibilities or duplicate side effects?
- Were SLIs/SLOs and queues impacted?

### 16.6. Recovery

- Complete or cancel work per policy.
- Reconcile side effects and checkpoints.
- Verify flag revisions across instances.
- Drain queues if rollout requires.
- Confirm no workflows remain on unsupported revisions.
- Measure stabilization time after the change.

## 17. Fault Injection and Config Change Scenario Matrix

| Scenario | Flag change timing | What to verify |
|---|---|---|
| Change after admission | After request accepted | Is operation snapshot preserved? |
| Change while queued | Producer enqueued, worker not started | Uses admission-time or execution-time semantics? |
| Change between stages | One stage committed | Does next stage switch revisions safely? |
| Change during pending dependency call | Request outcome unknown | Do retries/fallbacks keep same provider and idempotency? |
| Change during retry | First attempt failed, next ready to run | Does logical operation switch semantics outside policy? |
| Change during worker restart | Checkpoint resumed on new process | Is snapshot/revision restored from durable state? |
| Kill switch mid-workflow | Work has partial side effects | Do admission stop, cancellation, drain, or compensation work properly? |
| Slow config propagation | Instances receive revision at different times | Are revisions observed and mixed-version windows managed? |
| Flag service unavailable | SDK loses control plane | Do last-known-good/fail-open/fail-closed match policy? |
| Code/config rollback | Old workflows still running | Are state and messages compatible? |
| Targeting attribute changes | User/tenant context changes | Does logical operation cohort stay stable? |
| Dependent flags | Bundle updates asynchronously | Any invalid configuration combinations? |

Do not check only the final value after rollout. Capture all revisions and transitions while work is alive.

## 18. Example: Flag Change in a Payment Workflow

Suppose a payment workflow has steps:
1. Receive order.
2. Select payment provider.
3. Send authorization.
4. Persist authorization status.
5. Capture payment.
6. Complete order.

Flag payment_route currently selects provider A. An order starts and sends authorization to A. While awaiting response, operations toggle the flag to route new traffic to provider B.

If retries on the old order re-read the live flag, they might send the same logical payment to B even though A already processed the request and its response was lost. The system risks holding authorizations at two providers simultaneously.

A safe policy can:
- Bind provider A and config revision to the operation snapshot at order start.
- Retry/query status at provider A using the same idempotency key.
- Route new orders after the new revision to provider B.
- Move old orders to B only via an explicit migration protocol once status at A is resolved.
- Log audits and reconcile authorizations/captures before completion.

If the flag is a kill switch blocking new payments, admission stop can apply immediately to new orders; orders awaiting authorization must follow a dedicated policy rather than silently switching providers.

## 19. Example: Flag Change in a Message-Processing Worker

A producer creates a message using schema v1 and enqueues it. The flag switches to schema v2 before the worker consumes the message.

Two valid designs exist depending on contract:
- Messages carry a schema version and workers support both v1/v2, picking the parser matching the message version.
- Producers snapshot config and tag the message with an explicit processing mode; workers execute the locked mode.

The risky design is a worker reading the live flag and assuming every message uses schema v2. Old messages may be misparsed or dropped.

When a worker crashes and the message is redelivered, the same message must preserve its chosen semantics or undergo explicit migration. Never re-evaluate the flag to process the message differently without tracking it.

## 20. Pass Criteria and Stop Conditions

### Pass Criteria

- Every critical flag has explicit semantics: snapshot, live, or stage boundary.
- Logical operations retain the right revision per defined policy.
- New operations adopt the new revision once config is applied.
- Queue workers and retries restore snapshots/revisions accurately.
- No unexpected mixed behavior outside permitted stages.
- Kill switches block new work and handle in-flight work per policy.
- Zero duplicate, missing, or unknown-state side effects.
- State, messages, and schemas remain compatible across rollout/rollback.
- Config propagation delay is measured and within limits.
- SLIs/SLOs are maintained or degraded mode applies properly.
- After changes, workflows reach a stable window and data reconciles.

### Stop Conditions

- Duplicate or missing side effects detected.
- A logical operation runs an incompatible revision without migration.
- State transitions violate invariants.
- Kill switch fails to block unsafe behavior within its deadline.
- Config update leaks outside the test environment or tenant.
- Critical SLIs breach safety thresholds.
- Operation revision or audit trail cannot be determined.
- Rollback cannot restore safe state.

Stop conditions must be defined before publishing flag changes during testing.

## 21. Interpreting Results and Classifying Issues

- **Snapshot preserved:** old operations retain initial revision, new operations use new revision per policy.
- **Unexpected live drift:** stages within one operation switch values by reading the flag independently.
- **Propagation lag:** instances apply the new revision slower than allowed.
- **Stale SDK cache:** workers keep using an old revision beyond the allowed window.
- **Queue semantic mismatch:** messages created under an old contract are processed under an incompatible new flag.
- **Retry drift:** subsequent attempts switch providers/algorithms outside policy.
- **Unsafe kill switch:** new work is still accepted or in-flight work aborts mid-side-effect.
- **Rollback incompatibility:** old code/config cannot read new state.
- **Cohort contamination:** the same experimental unit switches variants mid-workflow.
- **Audit gap:** cannot reconstruct which revision and flag decisions applied.

Reports should distinguish application bugs from control-plane propagation delays and state the exact scope of affected workflows. Never declare a rollout successful just because 100% of instances received the new revision; old workflows may still be running.

## 22. Experiment Specification Template

~~~yaml
experiment_id: REL-FLAG-INFLIGHT-006
scenario: feature-flag-change-during-workflow
objective: Verify stable flag semantics for in-flight operations

scope:
  environment: reliability-test
  workflow: checkout-payment
  flag_key: payment_route_v2
  logical_operation_id: test-order-006

initial_config:
  revision: 41
  flag_value: provider-a
  evaluation_policy: snapshot-at-operation-start

workload:
  concurrent_operations: 20
  operation_mix: checkout-payment-v3
  include_retry: true
  include_worker_restart: true

injection:
  type: publish-flag-revision
  new_revision: 42
  new_value: provider-b
  timing: after-authorization-request-before-result-persist
  target_environment: reliability-test

expected_behavior:
  - Existing operation retains provider-a snapshot
  - New operations use provider-b after revision 42 is applied
  - Retry of existing operation uses the same idempotency identity
  - Provider status is reconciled before any route migration
  - No duplicate authorization or capture is created

observations:
  - evaluated_flag_value_by_operation
  - config_revision_by_instance
  - config_apply_timestamp
  - sdk_cache_age
  - operation_stage_revision
  - retry_attempt_revision
  - payment_authorization_count
  - duplicate_side_effect_count
  - workflow_resume_count
  - checkout_success_rate
  - p95_latency
  - recovery_duration

acceptance:
  - In-flight operations follow the declared snapshot policy
  - New operations use the new revision after propagation
  - No operation has an unexplained mixed revision
  - No duplicate or missing payment side effect
  - Queue and retry processing remain bounded
  - Critical journey meets the approved SLO

stop_conditions:
  - Duplicate payment side effect detected
  - Operation revision cannot be determined
  - Flag change escapes test environment
  - Critical data invariant is violated
  - Safety SLI exceeds stop threshold

recovery:
  - Stop admission if required by the kill-switch policy
  - Reconcile all in-flight operation IDs
  - Verify provider authorization and capture state
  - Confirm config revision on all test instances
  - Drain or resume queued work according to its snapshot
  - Verify stable SLI window

evidence:
  - Flag audit events and revision history
  - Operation context and stage logs
  - Queue and worker attempt records
  - Provider test audit
  - Transaction reconciliation report
  - UTC timeline and run manifest
~~~

Manifest values are illustrative. Replace revisions, providers, concurrency, timeouts, and thresholds for your test environment. Never use real providers or real transactions to test side effects.

## 23. Mid-Flight Feature Flag Testing Checklist

- [ ] Classified flags as release, experiment, operational, or kill switch.
- [ ] Defined snapshot, live evaluation, or stage boundary semantics.
- [ ] Logical operations have stable IDs and clear execution contexts.
- [ ] Snapshots store evaluated value, variant, and config revision.
- [ ] Queue messages and durable workflow state preserve required revisions.
- [ ] Retries follow proper semantics and idempotency identity.
- [ ] Side effects, transactions, and compensation are mapped.
- [ ] Kill switches define admission stop, cancellation, drain, or compensation policies.
- [ ] Config propagation, SDK caching, and stale revisions are measured.
- [ ] Flag targeting/cohorts remain stable per randomization unit.
- [ ] Dependent flags have rollout ordering and compatibility rules.
- [ ] Code rollbacks can read existing state/messages.
- [ ] Audit trails log revisions per operation and stage.
- [ ] Tested flag changes at admission, in queue, between stages, during retries, and across worker restarts.
- [ ] Zero duplicate/missing side effects or invalid state transitions.
- [ ] SLIs/SLOs, recovery time, and stable windows verified.
- [ ] Stop conditions and reconciliation procedures prepared.

## 24. Takeaways

Feature flags can change while requests, workflows, or messages are still being processed. If stages read live values independently without clear semantics, a single logical operation can mix multiple revisions, causing data corruption, inconsistent retries, or duplicate side effects.

Explicitly choose snapshot, live evaluation, or stage boundary semantics per flag type. Bind decisions to the logical operation ID, persist revisions in durable state, propagate them through queues and retries, and define kill switches at safe points. Test flag changes at multiple lifecycle points, measure propagation and SLIs/SLOs, and reconcile state and side effects before concluding the system recovered safely.
