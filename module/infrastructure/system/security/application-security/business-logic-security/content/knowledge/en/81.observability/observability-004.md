# Conflict metric: measuring conflicts in business logic

## 1. Objectives and scope

A **conflict metric** measures processing attempts that encounter a conflict under the business contract—such as modifying based on a stale revision, making an invalid state transition, or reusing an idempotency key with a different payload. This indicator helps identify where commands are contending, clients are holding stale data, or someone is attempting to bypass system rules.

In the **Observability** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, conflict observability must tie into business invariants, state machines, object-level authorization, transactions, and idempotency. The goal is to understand what was blocked and what effects actually occurred, not merely to count an HTTP code.

A conflict can be proof that controls are working properly. Many conflicts can also stem from UI bugs, competing background jobs, or improper retries. Do not infer "conflicts rose" means "we were exploited," and do not infer "zero conflicts" means "the system is safe."

After this lesson, you should be able to:

- Define a conflict and its counting unit at the right processing boundary.
- Separate business conflicts, internal transaction contention, and technical errors.
- Build counters, ratios, and observation thresholds with clear denominators.
- Avoid double-counting from retries and avoid unbounded cardinality.
- Connect metrics with logs, traces, and audits to verify root causes.
- Test that telemetry reflects outcomes accurately without altering business decisions.

## 2. Defining conflicts from the operation's contract

### 2.1. Conflicts must have a specific meaning

A command typically carries preconditions on state, version, or uniqueness. A conflict arises when the command cannot be applied under that contract in the current context.

| Illustrative conflict group | Example | What the system protects |
| --- | --- | --- |
| `version_mismatch` | Editing an order with revision 41 while the order is already at revision 42 | Do not overwrite newer choices with stale data |
| `invalid_transition` | Approving a refund request that was already cancelled | Traverse only valid edges of the state machine |
| `idempotency_payload_mismatch` | Same command key, yet amount or target object differs | Do not reuse an old result for a different intent |
| `operation_in_progress` | A duplicate operation is currently processing and the contract rejects the competing call | Do not produce two unintended side effects |
| `duplicate_operation` | A new command tries to create a business entity that already exists under a business uniqueness key | Uphold uniqueness invariants |
| `other_conflict` | Recognized conflict lacking a standard category yet | Keep a bounded fallback group and detect missing classifications |

The reason names in this lesson are illustrative conventions. Projects should define them from domain outcomes rather than putting raw exception messages into metric labels.

### 2.2. Not every failure is a conflict

Several cases should be kept distinct:

- Request missing quantity or containing negative quantity: input validation error under the contract.
- Caller is not authorized to manage the order: authorization denial, not a version conflict that leaks order state.
- Unable to connect to the database: technical error or unknown outcome, depending on the observation boundary.
- Encountered internal optimistic conflict yet safe retry succeeded: an internal contention event occurred, while the external attempt outcome may be `applied`.
- Same valid command called again and returns stored result: idempotency replay, not a conflict by default.
- New command accepted for asynchronous processing: pending, does not yet mean the business effect is complete.

Merging these cases into a single count prevents the metric from answering what the system is blocking.

### 2.3. HTTP status codes are only a presentation layer

A product might use HTTP 409 for many conflict types. Version preconditions over other protocols may use different codes. An API returning 200 or 202 may also be returning a replay result or pending state.

Do not define conflict metrics by counting all 409 responses at the gateway and treating that as total business conflicts. The gateway may not know whether a transaction committed, which layer blocked the request, or whether a response represents an older command.

Conversely, if gateway and business metrics differ, explain the difference via measurement boundaries before assuming a bug. The two indicators may be measuring two different event sets.

### 2.4. In-progress is not automatically a conflict

With the same key and same payload, an idempotency contract may return a pending status or await the result of an in-flight operation. In that case, do not automatically assign `operation_in_progress` merely because an incomplete record was found.

Use this reason only if the contract genuinely returns a conflict outcome for that call. If returning an existing pending result, classify as replay and keep command status in logs or appropriate result data.

## 3. Choosing the count unit before naming metrics

### 3.1. An attempt differs from a command

In this lesson, an **evaluated attempt** is one call entering the command processing boundary that has passed input validation and authorization needed to evaluate business logic on the object. Every retry from the client is a new attempt, even for the same command.

A **command** is a business intent with an identifier and an idempotency contract. An **internal try** is one execution loop inside an attempt, such as a transaction retry designed for an eligible operation.

```text
Command A
    Attempt 1 from client
        Transaction try 1: internal contention
        Transaction try 2: commit succeeded
    Attempt 2 from client due to lost response
        Return stored result A
```

Under the example contract:

- There are two evaluated attempts: one applied and one replayed.
- There is one business command applied.
- There is one internal contention event.
- There are zero conflicts in the final outcomes of the two attempts, if both are handled as above.

Do not divide internal contention events by commands and call that an attempt conflict rate. The numerator and denominator use different units.

### 3.2. Identify requests outside the measured set

The main counter in this lesson excludes requests that did not cross the defined evaluation boundary, such as structurally invalid requests or object-level authorization denials. Those requests should be observed in separate request or security-rejection metrics with a bounded taxonomy.

This boundary must be documented and kept stable across versions. Switching from "all HTTP requests" to "authorized attempts" while keeping the same dashboard makes before/after rates incomparable.

Do not read an unauthorized object merely to classify conflict details. Telemetry must not open an access path that the business flow forbids.

### 3.3. A single source of terminal outcome classification

At the chosen boundary, an attempt receives one terminal outcome to record:

| Illustrative `result` | Meaning |
| --- | --- |
| `applied` | Changes committed at the source per contract |
| `no_change` | Command processed without creating changes per defined semantics |
| `replayed` | Returned result of an already-recorded command without re-applying |
| `pending` | Accepted for further processing per contract; final effect not yet asserted |
| `conflict` | Could not be applied due to a classified conflict |
| `rejected` | Denied by another business condition past the evaluation boundary |
| `error` | Error where non-application was established within the observation scope |
| `unknown` | Final outcome undetermined; requires reconciliation |

If the transaction is known to have committed, losing the connection while returning the response does not turn the business outcome into a rollback. If the observing component itself does not know whether commit occurred, do not arbitrarily assign `applied` or `conflict`.

A pending command may complete later. Completion events are measured at a separate background-processing boundary; do not retroactively mutate an intake attempt's past counter sample as if intake always meant completion.

## 4. Designing counters and labels

### 4.1. One metric family with bounded results and reasons

An illustrative design:

```text
business_command_attempts_total{
    operation,
    result,
    conflict_reason
}
```

This is a cumulative counter at the process/measurement source, not a count for a specific five-minute window alone. Conventions:

- `operation`: canonical operation code such as `change_order_quantity` or `approve_refund`.
- `result`: one of the finite values in the table above.
- `conflict_reason`: standard category from section 2 when `result` is `conflict`; other results use `none`.

Example series set:

```text
business_command_attempts_total{operation="approve_refund",result="conflict",conflict_reason="invalid_transition"}
business_command_attempts_total{operation="approve_refund",result="applied",conflict_reason="none"}
business_command_attempts_total{operation="approve_refund",result="replayed",conflict_reason="none"}
```

These lines describe labels, not mandatory syntax for a specific library. Environments may add service or deployment environment per general observability conventions, while keeping combinations controlled.

Using one counter family allows computing outcome shares over the same set of attempts. Do not add extra conflict counters in the repository and middleware for the same denial.

### 4.2. Do not use object identifiers as metric labels

Do not put the following values into labels of this counter:

- User IDs, or individual tenant IDs unless bounded and explicitly designed.
- Order IDs, refund IDs, command IDs, trace IDs, or idempotency keys.
- Raw URLs containing IDs, raw payloads, or free-form exception messages.
- Policy versions or continuously generated build numbers without a series-management plan.

Every label combination can create a different time series. A caller sending many different IDs or error strings can make series counts explode if the system uses that data directly as labels.

Keep investigative IDs in access-controlled logs/audits. Metrics show operation groups; logs or traces explain a specific case. Some environments support exemplar links to traces, though having a link does not guarantee the trace was retained completely.

### 4.3. Normalize reasons on the server side

Mappers must translate domain outcome codes into a bounded taxonomy. Do not let a request send `conflict_reason=version_mismatch` and use that field verbatim to increment metrics.

`other_conflict` is a bucket for detecting missing classifications, not a place to hide all errors. If this bucket grows after a release, inspect mappers and contracts rather than automatically interpreting it as a new attack type.

### 4.4. Internal contention uses a separate metric

If transaction retries need to be observed, use:

```text
business_concurrency_events_total{
    operation,
    kind,
    resolution
}
```

`kind` and `resolution` must be bounded project-defined sets, such as resolved optimistic retries or processing halted after retry limit.

One attempt can produce multiple internal events. This count is not the number of attempts ending in conflict. Lock timeouts, deadlocks, or connection errors must be classified by what the system actually knows, not assumed to be conflicts from a caller sending a stale revision.

## 5. Computing counts, rates, and distributions

### 5.1. Numerator and denominator must share the measured set

For operation `o` and window `W`, let:

```text
C(o, W) = counter increase with result=conflict during W
N(o, W) = total counter increase across all results during W

Conflict rate(o, W) = C(o, W) / N(o, W), when N(o, W) > 0
```

The denominator includes all attempts that crossed the evaluation boundary and had an observed outcome, including `replayed`, `pending`, `error`, and `unknown`. This is a rate per attempt at that boundary, not the share of unique commands affected or of all HTTP traffic.

If a ratio is needed only over determinate decisions, build a separate metric with an appropriately named denominator excluding `unknown` or `error`. Name and explain it separately; do not silently change the outcome set in an existing dashboard's denominator.

For example, in five minutes, `approve_refund` has 1,000 recorded attempts, of which 160 are conflicts. The rate by the definition above is 16%. If 120 of the conflicts are `version_mismatch`, the share of `version_mismatch` among conflicts is 75%, while the rate of `version_mismatch` across all attempts is 12%.

These three numbers answer three different questions. Do not present "75% of requests had version errors" when the actual denominator was only conflicts.

### 5.2. Do not treat cumulative counter totals as a window's count

Counters can reset when processes restart or measurement sources change. Query systems must use increase/rate functions that handle resets per backend, aggregate instances within the same scope, and understand how the backend handles gaps.

Do not subtract two arbitrary snapshots and turn negative results into "negative conflict counts." Also do not sum an already-aggregated series with its own source series.

Increases estimated by a query system from scrape samples may not be exact integers. Operational metrics are not by default a complete reconciliation ledger for every command.

### 5.3. No traffic differs from no conflicts

- `N > 0`, `C = 0`: attempts were observed with zero conflicts in that set.
- `N = 0`: the rate is undefined because there is no denominator.
- No collection data: situation unknown; must not be converted into 0% success.

Dashboards should distinguish no traffic from no data within the system's capabilities. A metric disappearing after instrumentation breaks is not a signal of a safer system.

### 5.4. Inspect both distributions and absolute counts

A client retrying continuously can push rates up; many legitimate replays can also inflate the denominator and push rates down. Therefore, look at conflict counts, total attempts, and the distribution of results simultaneously.

How many unique commands or objects are affected is a different question. Investigate that via logs/audits or a dedicated aggregation pipeline with clear retention limits and completeness. Do not solve it by adding command IDs as counter labels.

## 6. Placing instrumentation at a trustworthy outcome boundary

### 6.1. Do not increment conflict immediately upon catching an internal exception

A contention exception may be handled inside a transaction retry. If the repository increments a conflict counter and the handler also increments when returning the result, the same attempt may be counted twice or as both `applied` and `conflict`.

The attempt outcome counter must have one owner responsible for classifying and recording. Lower layers may emit separate internal contention metrics, but must not assign the final outcome of the external attempt.

An illustrative flow:

```text
operation = canonical server-determined operation code
context = authentication, request validation, and object-level authorization

observed_result = unknown
conflict_reason = none

TRY
    result = execute command with transaction and idempotency
    observed_result = classify from known source outcome
    conflict_reason = canonical reason if result is conflict
    prepare response per contract
CATCH identified business conflict
    observed_result = conflict
    conflict_reason = map domain code to bounded category
    prepare conflict response per contract
CATCH identified non-applying error
    observed_result = error
    handle error per contract
CATCH undetermined commit outcome
    observed_result = unknown
    reconcile command per procedure, do not blindly re-apply
FINALLY
    attempt to increment counter once at this boundary
    use normalized operation, observed_result, and conflict_reason
```

This pseudocode expresses responsibilities, not an exception-catching template for every framework. Results such as `rejected`, `no_change`, `replayed`, and `pending` must be classified whenever the contract includes them.

### 6.2. A single recording point does not create durable exactly-once guarantees

Along the normal completion path, the structure above avoids incrementing counters across multiple layers for the same outcome. It does not guarantee every real-world attempt always produces exactly one durable metric sample.

A process may stop after commit but before incrementing the counter; metrics can be lost before the next scrape. An attempt aborted mid-flight may never reach final classification. Do not use counter totals to replace audits or a command store with proper durability guarantees.

If durable statistics by committed event are required, build a pipeline from a durable source designed for that goal. The pipeline still must handle duplicate delivery and define clearly whether it counts commands or attempts. Do not assume a consumer receiving a message multiple times means multiple business changes.

### 6.3. Classify from verified facts

An update affecting zero rows does not by itself prove a version mismatch. The object may no longer exist, may not be in the right scope, or may fail another predicate in the statement.

Mappers must rely on contracts, check outcomes, and observable permitted context. Do not run a query bypassing tenant checks solely to explain metric details. Never turn unfamiliar errors into conflicts to make error charts look prettier.

Similarly, middleware seeing a client disconnect does not prove the command failed. Distinguish business outcomes at the source from transport-layer response delivery outcomes.

### 6.4. Telemetry errors must not change business outcomes

Incrementing a metric must not report a committed transaction as uncommitted, drop a valid response, or trigger retries of business side effects. Never re-execute a command simply because a metric exporter is unavailable.

If the system has a mandatory durable audit requirement before accepting an action, that is a separate evidence-storage contract. Never conflate that requirement with a best-effort operational counter.

## 7. Reading dashboards by operation and context

### 7.1. Minimum set of views

A conflict dashboard should display simultaneously:

| View | Questions supported |
| --- | --- |
| Conflict count by operation and reason | Which conflict types are rising on which operations? |
| Conflict rate alongside attempt count | Does the increase match traffic or did the rate shift? |
| Distribution of applied, replayed, pending, error, unknown | Are conflicts rising alongside retries, source errors, or intake changes? |
| Internal contention and latency | Are there signs of rising contention or internal retry loops? |
| Related security rejections | Are many unauthorized requests falling outside the primary conflict set? |
| Telemetry completeness | Are any measurement sources or collection streams dropping data? |

Co-occurring signals help form hypotheses rather than proving causality. Rising latency and rising conflicts may share a common cause, or be two independent issues.

### 7.2. Overall rate can rise solely from traffic mix shifts

Consider two operations whose individual rates remain unchanged:

| Period | Operation A | Operation B | Overall rate |
| --- | --- | --- | --- |
| Initially | 100 attempts, 20 conflicts | 900 attempts, 0 conflicts | 20/1000 = 2% |
| Later | 100 attempts, 20 conflicts | 100 attempts, 0 conflicts | 20/200 = 10% |

The overall rate rises from 2% to 10%, yet A still has 20 conflicts out of 100 attempts and B still has zero conflicts. The change is traffic share, not evidence that any operation became more conflict-prone.

Therefore, inspect by operation and reason before using a service-wide rate for investigation. When comparing windows, also note whether instrumentation, client flows, or sync/async processing modes changed.

### 7.3. Baselines must match usage flows

A screen edited concurrently by many people may routinely see version mismatches. A one-time approval operation rarely seeing invalid transitions has a different baseline.

Compare against the operation's own history under comparable traffic and deployment conditions. Do not apply a single global threshold just because all cases are called conflicts.

Record UI, policy, and deployment changes where they can be correlated with observation windows. Do not turn all those versions into unbounded persistent labels on counters.

## 8. Designing actionable alerts

### 8.1. Combine ratio, volume, and duration

An illustrative rule for an operation with sufficient traffic:

```text
Window: 5 minutes
Conditions all met:
    conflict rate > 10%
    conflict count >= 30
    evaluated attempts >= 200
Sustained across two consecutive defined evaluation windows
```

These numbers only illustrate combining conditions, not recommended thresholds for every system. Choose them from baselines, operation criticality, response time, and noise cost for your product.

If using overlapping windows, two evaluations are not two independent observations. Document the calculation and sustain period so operators understand what the alert actually asserts.

### 8.2. Low traffic requires separate evaluation

Four conflicts out of ten attempts gives a 40% rate, which has different operational meaning than four thousand conflicts out of ten thousand attempts. Look at absolute counts and context, not percentages alone.

Conversely, do not use minimum traffic conditions to ignore every anomaly on rare but critical operations. You may need separate rules based on consecutive conflicts, behavioral patterns, or verified invariant violations from trustworthy sources.

A confirmed unauthorized side effect can be critical even when conflict counters are zero. Alerts on broken invariants must never depend on whether conflict counts are large enough.

### 8.3. Alert payloads must state measurement scope

Notifications should include:

- Operation, primary reason, environment, and measurement source.
- Window, conflict count, attempt count, and corresponding rate.
- Notable outcome distribution shifts, such as rising `replayed` or `unknown`.
- Data reliability: whether collection sources are missing or schemas changed.
- Links to dashboards and permissioned log/audit lookup.
- Initial investigation direction, without automatically concluding an attack succeeded.

Do not put payloads, personal data, or idempotency keys into alert text just for lookup convenience.

### 8.4. Do not reduce conflicts by removing controls

The following make metrics look prettier while making logic security worse:

- Removing revision checks or blindly overwriting via last-write-wins.
- Auto-refreshing expected revisions and replaying a decision the user never confirmed against the new data.
- Changing the idempotency key upon payload mismatch to try re-applying.
- Dropping state or approval preconditions because they block too many requests.
- Renaming conflict to applied or rejected without updating contracts and dashboards.

The right fix addresses root causes—such as refreshing data and requesting fresh confirmation when needed, fixing client flows, or tuning safe retries per invariants. Not every command can be retried automatically after reading new state.

## 9. Distinguishing abuse signals from legitimate contention

### 9.1. Hypotheses to check

| Signal | Possible hypotheses | Additional evidence needed |
| --- | --- | --- |
| Version mismatch rises after a UI release | Clients hold stale revisions or multiple users edit concurrently | Client version, command flow, and revision audits |
| Repeated invalid transition on approval action | Old workers, stale clients, or attempt to bypass state machine | Authoritative state, actor, and command sequence |
| Idempotency payload mismatch rises | Client reuses keys wrongly or tries altering intent under same key | Protected fingerprint/reference and client contract |
| Operation in progress rises with latency | Slow backend or caller retrying too fast | Processing duration, command state, and retry loop |
| Duplicate operation rises | Duplicate delivery, missing reconciliation, or multiple commands created for same business item | Business uniqueness key and actual side effects |
| Conflicts drop sharply while applied spikes abnormally | Traffic shift, lost instrumentation, or bypassed controls | Telemetry health and source invariant verification |

Each row is a set of hypotheses. Aggregate metrics are insufficient to attribute intent to a user or confirm successful exploitation.

### 9.2. Blocked behavior differs from realized impact

If an actor repeatedly approves a cancelled request and the system properly denies it, that may be blocked abuse. Investigate per authorization and context; do not state that money was refunded improperly merely because conflicts rose.

If audits or reconciliation prove a cancelled request still produced a refund side effect, that is different evidence of a broken invariant. Response severity must be driven by verified impact, not conflict rates alone.

An attacker can also generate many accepted or replayed requests to inflate the denominator. Thus, absolute counts, outcome distributions, and scoped analysis from logs/audits remain essential.

### 9.3. Inspect requests outside the main metric set too

An unauthorized caller may be blocked before reaching revision or state-machine checks. Conflict metrics may stay flat while security rejections climb visibly.

Preserve this separation in dashboards and runbooks. Do not move unauthorized requests into the conflict group solely to plot them on one chart, especially if doing so leaks object state.

## 10. Connecting metrics with logs, traces, and audits

### 10.1. Each data type answers a different question

| Data type | Role |
| --- | --- |
| Metrics | Detect scale, rates, trends, and anomalous timing |
| Structured logs | Explain one attempt's outcome and standard reason code |
| Traces | Follow execution paths, latency, and component calls |
| Audit/command store | Cross-check decisions, revisions, and persisted outcomes per contract |

A trace may be sampled or not retained. Not finding a trace does not prove a request did not happen. Likewise, a log saying "processing" does not prove a transaction committed.

Counters for all attempts at this boundary should not simply be derived from a sampled trace set. If only sampled estimates exist, state the limits and methodology rather than calling it an exact attempt total.

### 10.2. Example log for a verified conflict

```json
{
  "event_type": "BUSINESS_COMMAND_ATTEMPT_FINISHED",
  "operation": "approve_refund",
  "result": "conflict",
  "conflict_reason": "invalid_transition",
  "tenant_ref": "tenant-demo",
  "object_ref": "refund-318",
  "actor_ref": "staff-12",
  "command_ref": "command-772",
  "attempt_ref": "attempt-905",
  "trace_ref": "trace-218",
  "observed_revision": 12,
  "observed_state": "CANCELLED",
  "effect_applied": false,
  "policy_ref": "refund-approval-policy@3"
}
```

This is illustrative data for a case where the caller was authorized to evaluate the operation and the system established no change occurred from this attempt. Do not set `effect_applied=false` if commit outcome is genuinely unknown.

These references and states live in access-controlled logs, not metric labels. There is no need to log monetary amounts, recipient account info, or raw keys to explain every invalid transition.

### 10.3. Reconcile using the right unit

When investigating a window, select attempts sharing the same operation, source scope, and classification rules. You may see one applied command, multiple replays, and multiple conflicts from other commands on the same object.

Do not expect applied audit events to equal total attempts. Do not expect sampled traces to account for an entire counter. When reconciling discrepancies, verify unit, boundary, retention, duplicate delivery, and completeness of each source first.

## 11. Case study: rising conflicts on refund approval

### 11.1. Initial signal

Suppose `approve_refund` normally has about 3% conflicts under comparable usage. In a new five-minute window, the measurement source records:

```text
Total evaluated attempts: 1000
Conflicts: 160
    version_mismatch: 120
    invalid_transition: 25
    idempotency_payload_mismatch: 10
    operation_in_progress: 5

Conflict rate: 16%
```

The signal warrants opening an investigation per product rules, yet does not point to a single cause. Do not equate 160 conflicts with 160 fraudulent refund transactions.

### 11.2. Investigation sequence

1. Check metric sources, counter resets, and instrumentation boundary changes.
2. Confirm traffic and operation mix are comparable to baseline.
3. Break down reasons; prioritize `version_mismatch` since it accounts for most of the spike in the example.
4. Query authorized logs/traces to examine client patterns, revisions, and command flows.
5. Cross-check audits or the command store to determine which changes actually committed.
6. For the remaining reasons, form and test separate hypotheses rather than applying the largest group's conclusion.

Suppose evidence shows a new screen holds the revision from page load while a background job updates the object's display state. This may explain part of the version mismatches; inspect the actual object revision and contract rather than relying solely on release timing.

The ten payload mismatches may be a different key-reuse bug not explained by the revision issue. Both groups can rise in the same window yet require two different fixes.

### 11.3. Remediation and verification

Fix the client to handle conflicts per contract: reload needed data, show users the changes, and ask for a fresh decision if the approval content changed. Keep revision checks and approval bindings tied to the exact object and content.

For idempotency, fix command identification and fingerprint verification. Do not mechanically swap keys whenever a conflict occurs, as that can create a new side effect instead of returning the old result.

After fixing, re-observe conflict counts/rates, distributions of replay/error/unknown, and audit outcomes. A drop in rates is only positive when controls and invariants still hold—not because requests were reclassified to another error or metrics stopped recording.

## 12. Protecting telemetry and managing change

### 12.1. Do not trust metric-controlling data from callers

Operation, result, and reason must be chosen from server-side code. Headers, dynamic paths, exception messages, and payloads must never generate series names.

If receiving an external trace reference, process it per tracing policy and validate its format; that reference does not become evidence of actor or authorization. Investigative identifiers must have clear provenance and limits.

### 12.2. Data limits and access control

Metrics can reveal activity scale or error timing. Scrape endpoints, dashboards, and detailed data require appropriate access controls.

Do not log raw tokens, cookies, payout details, or full requests when conflicts rise. If log throttling is needed to protect operability, know which data may be sampled and which audit data has separate mandatory retention contracts.

Telemetry load-shedding policies must not turn into silently dropping critical business evidence. At the same time, do not let each blocked request generate huge log payloads that abuse the observation pipeline itself.

### 12.3. Preserve comparability across versions

When adding reasons, renaming operations, or changing evaluation boundaries, update metric contracts, dashboards, and alerts. Annotate change windows so before/after history is not misread as pure behavioral change.

Monitor `other_conflict`, invalid labels, and missing measurement sources. A classifier failing to recognize new error codes can produce an artificially falling conflict chart.

## 13. Testing instrumentation and abuse scenarios

| Scenario | What to verify |
| --- | --- |
| Valid command commits | One `applied` outcome at attempt boundary; reason is `none` |
| Stale expected revision | Conflict with right reason, no unauthorized modification |
| Forbidden state transition | `invalid_transition` recorded, state machine not bypassed |
| Same key and same completed payload | `replayed` per contract, no extra side effects or false conflicts |
| Same key with altered critical payload | Payload mismatch detected and new intent not applied |
| Command still pending | Outcome matches contract, not defaulted to conflict or applied |
| Internal contention then retry succeeds | Internal metrics increment properly; attempt outcome not double-counted as conflict |
| Retries exhausted or lock timeout | Not misclassified as caller's `version_mismatch` |
| Middleware and handler both involved | Result counter not incremented twice for one attempt |
| Rollback before commit | No `applied` recorded for unpersisted data |
| Commit succeeds then response lost | Source outcome distinguished from response-delivery failure; retry does not re-apply |
| Undetermined commit outcome | `unknown` per contract, neither guessed as rollback nor applied |
| Wrong-scope or wrong-tenant caller | Properly blocked; state not leaked and not miscategorized into main denominator |
| Caller sends arbitrary reason or operation | Does not create arbitrary labels or corrupt classification |
| Many distinct IDs/payloads/exception messages | Metric label combinations remain within controlled set |
| Zero traffic or missing data | Dashboard distinguishes undefined rate from 0% conflicts |
| Process restarts and multiple instances | Queries handle resets and aggregate cleanly without double-counting sources |
| Telemetry exporter fails | Does not alter business outcomes and does not re-execute commands |
| Sampled traces or throttled logs | Does not claim detailed set is complete when it is incomplete |
| Business check accidentally omitted | Invariant verification catches it even though conflict counters may drop |

Tests must verify both data/side effects and telemetry. Asserting only that a metric increment method was called does not prove transactions, object authorization, or idempotency work correctly.

For concurrency, use synchronization barriers to establish the read/write ordering under test. For retries, separate internal tries, client attempts, and unique commands. For alerts, use simulated data with numerators, denominators, resets, and data gaps—not just a single threshold-crossing curve.

## 14. Self-check questions

**Does rising conflict prove the system was exploited?**

No. It shows more attempts were classified as conflicts within the measured set. Check reasons, baselines, detailed data, and actual impact.

**Can HTTP 409 counts serve as the entire conflict metric?**

Not by default. Transport codes may not align with business outcome classifications and boundaries. They can be used as a complementary view with their own definition.

**If an attempt retries a transaction twice and succeeds, how many conflicts are counted?**

In this lesson's attempt-outcome metric, the outcome is `applied`. Internal contention events are counted separately under their own definition rather than turning into multiple conflict attempts.

**Why examine both conflict count and conflict rate?**

Because rates depend on denominators and traffic mix. Absolute counts, result distributions, and per-operation baselines prevent false conclusions from standalone percentages.

**Should order IDs and command IDs be added to labels to find error sources?**

Not on this aggregate counter. Keep IDs in access-controlled detailed data and use proper investigative links, avoiding unbounded series counts.

**If a metric fails to emit, should the command be rolled back or re-run?**

Not solely for an operational counter emission failure. Business decisions and durable audit contracts have separate boundaries; do not let telemetry errors cause duplicate effects.

**Does zero conflicts prove there are no invariant violations?**

No. There may be no traffic, missing data, misclassification, or bypassed controls. Monitor telemetry health and verify business outcomes from authoritative sources.
