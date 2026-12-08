# Denied action metric: measuring denied business actions

In the **Observability** chapter, denied action metrics help observe actions rejected by the system for failing authorization or business rules. This indicator can show users attempting to bypass approvals, tamper with prices, act on objects outside their authorization, make invalid state transitions, or reuse an idempotency key with different content.

In business logic security, properly blocking a request and recognizing a pattern of abuse are related yet distinct responsibilities. Invariants, state machines, authorization checks, and transactions enforce prevention. Metrics provide signals to spot trends, investigate root causes, and verify whether those controls are working as intended.

This lesson focuses on how to define the measurement, place recording points, control cardinality, compute ratios, and test denial signals. You cannot conclude an action is an attack solely because a counter increases.

## 1. "Denied action" must have a specific meaning

An action is denied when the system decides not to allow the operation to proceed due to a specific authorization or business rule. Examples:

- Staff member does not own or is not assigned to handle the object.
- An order has not been approved yet a request attempts the payment step.
- Client-submitted price does not match the server-accepted quote.
- A command attempts to transition an object from a terminal state to an invalid state.
- The same idempotency key is used for a different payload.
- The object version in the command is stale and cannot overwrite newer state.

Distinguish this from other cases:

| Situation | Illustrative classification | Reason |
| --- | --- | --- |
| No permission to refund transaction | `denied` | Denial decision made per authorization rule |
| Unable to read authorization service due to timeout | `error` | Insufficient information to decide per rule; action may still be blocked by fail-safe policy |
| Malformed JSON before entering business handler | Separate invalid-input metric | Did not reach the business decision boundary |
| Invalid credentials at gateway | Separate authentication metric | Does not mean a business action was evaluated |
| New command executes and commits successfully | `committed` | Successful business outcome occurred |
| Retry of same command returns stored result | `replayed` | Did not re-execute the command's side effect |
| Database rollback due to technical error | `error` | Must not count as committed business outcome |

HTTP status alone is insufficient for classification. A 409 can be a legitimate version conflict, a 403 can come from either the gateway or the business service, and a system might embed business error codes inside a 200 response. Derive classification from structured results of the rule enforcement layer rather than guessing by counting all 4xx responses.

When a technical dependency is unavailable, the system may block the action to stay safe. However, preserve the distinction between "disallowed by policy" and "unevaluated due to technical failure." Merging both into denied makes an infrastructure outage easy to mistake for an attack, or vice versa.

## 2. Choosing the count unit and measurement boundary

Before naming a metric, answer: what does one counter increment represent?

In this lesson, the unit of measure is **one invocation of the authoritative business execution handler, after basic input intake**. Each completed invocation is classified into one of four outcomes: `committed`, `denied`, `error`, `replayed`.

This definition has consequences:

1. One person sending ten rejected requests produces ten denials, not one attacker and not necessarily ten distinct intents.
2. A client retry is a new invocation. Internal technical retries inside a single unfinished invocation do not create extra final outcomes.
3. A request may pass through a gateway, controller, authorization checker, and business service, yet this metric has only one owner of the final outcome.
4. For asynchronous tasks, receiving a message or enqueuing a job does not mean the business effect has committed. Worker execution points must have measurements suited to that stage.
5. A batch with multiple items must specify whether the metric counts batches or individual items. Do not sum both under the same name and compute shared ratios.

For example, a refund command is blocked for missing approval. Middleware, role checks, and the state machine might all detect issues, but the same denied counter must not increment three times for one processing invocation. Separate spans or metrics can be recorded per step with different semantics and names.

If counting unique logical commands is needed, build a separate aggregation mechanism based on command identifiers and an appropriate retention window. Per-invocation counters do not provide that uniqueness by themselves. Do not use an arbitrary client-supplied request ID to deduplicate security signals, since clients can reuse it to deflate counts.

## 3. Metric contract and reason codes

An illustrative counter family is:

```text
business_action_outcomes_total{
    action,
    outcome,
    reason,
    entrypoint
}
```

This is an illustrative naming and label design, independent of any specific Java library. The denied action metric is obtained by selecting series with `outcome = denied`; there is no requirement to maintain an extra duplicate denied counter.

### 3.1. Values must belong to finite sets

| Label | Example values | Rule |
| --- | --- | --- |
| `action` | `APPROVE_ORDER`, `CONFIRM_PAYMENT`, `REFUND_PAYMENT`, `EXPORT_AUDIT` | Drawn from the server's action catalog |
| `outcome` | `committed`, `denied`, `error`, `replayed` | One terminal outcome per invocation |
| `reason` | `none`, `approval_required`, `stale_version` | Normalized code, not arbitrary message text |
| `entrypoint` | `api`, `worker`, `admin` | Execution source with bounded scope |

For `committed` and `replayed`, use `reason = none`. For `error`, use a bounded set of technical codes such as `dependency_unavailable`, `transaction_failed`, `internal_error`. Do not use dynamic exception names or full error messages as labels.

If a denial outcome is unmapped, use a bounded value such as `unclassified_denial` and monitor to add the mapping. Never put raw unfamiliar codes supplied by clients into labels.

### 3.2. Reason codes should reflect the violated rule

| Illustrative reason | Related rule | Legitimate causes that can also occur |
| --- | --- | --- |
| `object_scope_not_allowed` | Object-level and tenant-scope authorization | User recently changed teams or opened an old link |
| `approval_required` | Approvals must not be bypassed | UI displayed stale status |
| `state_transition_not_allowed` | State machine | Two browser tabs operating on the same order |
| `client_price_mismatch` | Server-determined or verified pricing | Quote expired after opening the cart |
| `stale_version` | Do not overwrite a newer version | Normal concurrent updates |
| `idempotency_payload_conflict` | Same key must match same command | Buggy client key generation or key reuse after editing content |
| `quota_exceeded` | Do not exceed business limits | User genuinely exhausted their quota |

Do not name a reason `attacker_detected` merely because a price mismatched or a version was stale. Reason codes describe what the system observed and which rule blocked it; intent requires further investigation.

One request may violate multiple conditions. Pick one primary reason according to a well-defined check order and record one terminal outcome. If related conditions need to be kept for investigation, use structured events with proper data controls; do not increment denied once per condition.

Changing guard order can shift the reason distribution even when user behavior has not changed. Review such changes alongside deployment versions and policies before drawing conclusions about attack trends.

## 4. Recording metrics at the right point in the execution flow

The general flow can be illustrated as follows:

```mermaid
flowchart TD
    A[Business handler invocation] --> B[Resolve trusted identity and object]
    B --> C[Check authorization and rules]
    C -->|Denied by rule| D[Outcome denied and normalized reason]
    C -->|Unable to evaluate| E[Outcome error]
    C -->|Allowed to proceed| F[Check idempotency and execute]
    F -->|Valid replay| G[Outcome replayed]
    F -->|Commit succeeded| H[Outcome committed]
    F -->|Technical rollback| E
    F -->|Business conflict| D
    D --> I[Record one terminal outcome]
    E --> I
    G --> I
    H --> I
```

The diagram only illustrates observation responsibilities. Specific check ordering must suit the business algorithm—for example, re-checking current authorization before returning a receipt and using locks or versions to prevent race conditions. Do not move guards solely to make metric recording more convenient.

### 4.1. Pseudocode for a wrapper outside the transaction

```text
handleObserved(command, trustedContext):
    labels = resolveBoundedLabels(command, trustedContext)
    terminal = outcome(error, internal_error)

    try:
        result = transactionalHandler.executeAndCompleteCommit(
            command, trustedContext
        )

        if result.isSuccessfulReplay:
            terminal = outcome(replayed, none)
        else:
            terminal = outcome(committed, none)

        return result

    catch BusinessDenied denied:
        terminal = outcome(denied, mapToAllowedReason(denied.code))
        throw denied

    catch TechnicalFailure failure:
        terminal = outcome(error, mapToAllowedError(failure.code))
        throw failure

    finally:
        metrics.recordSafely(labels, terminal)
```

This is pseudocode; the name `executeAndCompleteCommit` emphasizes that the wrapper only receives success after the transaction has finished committing. With proxy-based transactions, a `finally` block inside the business method can run before the proxy commits. Do not increment `committed` there and miss commit errors occurring after the method returns.

Place the observation layer outside the transaction boundary or use appropriate post-commit notification hooks. Test the actual boundary of your framework rather than assuming an annotation automatically gets metric emission order right.

### 4.2. Denials must not disappear on transaction rollback

A denial decision may be represented by an exception that rolls back the transaction. Process-level metrics must not be tied to a record inside the very transaction that gets rolled back.

Conversely, never partially commit business side effects just to keep a denial record. If a durable trail of blocked decisions is needed, design a separate event-writing path with clear semantics or an appropriate durable store after the business transaction has rolled back.

Metrics and audit logs do not share the same durability guarantees. In-memory counters may not be scraped before a process stops. If an operation committed and the process crashed before incrementing the counter, metrics may miss that invocation. Do not use periodically scraped counters as complete proof of every decision.

If more reliable aggregation from durable events is needed, aggregation consumers must deduplicate by event ID. In that case, clearly state that you are measuring unique decision events rather than accidentally calling it the same direct invocation-based measurement.

### 4.3. Observation failures must not invert security decisions

`recordSafely` must never turn a denied operation into an allowed one, or mask the original business error with an exporter error. Telemetry loss handling must be defined separately: bounded buffering, pipeline alerting, or blocking per auditability requirements of a specific sensitive action.

A failing metric dependency is never a reason to skip authorization checks. If an action has a mandatory requirement to persist an audit trail before executing, implement that as an explicit business or auditability condition rather than assuming a counter is always durably stored.

## 5. How retries, idempotency, and contention change data interpretation

### 5.1. Retries do not mean extra side effects

Suppose `CONFIRM_PAYMENT` commits successfully but the client loses the response. The client resends the same idempotency key and payload. The system checks authorization, returns the stored result, and does not pay a second time.

Under normal process operation and metric recording:

```text
First attempt: committed += 1
Retry attempt: replayed += 1
New payment side effects: 1
```

If the client changes the amount while keeping the same key, the outcome may be:

```text
outcome = denied
reason = idempotency_payload_conflict
```

That is a signal worth noting, though it could be an integration bug. Do not automatically attribute malicious intent from a single case.

If authorization was revoked before the retry, an old receipt must not re-grant permission to view results or perform the action. The retry may end in `denied` under current authorization checks instead of `replayed`.

### 5.2. Distinguish internal retries from new invocations

A transaction may be retried internally due to deadlocks or technical contention and then commit successfully. Under our chosen unit of measure, the final outcome of the invocation is still a single `committed`. If internal technical retry counts are needed, create a separate metric with a different definition.

If each internal retry increments `error` and the final try increments `committed`, the sum of outcomes no longer equals completed invocations. That makes denominators and alerts difficult to interpret.

### 5.3. Version conflicts can be normal behavior

Two staff members working on the same order may both submit `expectedVersion = 7`. One updates successfully to version 8; the other is blocked with `stale_version`. The counter reflects that the anti-overwrite invariant worked.

Inspect action type, frequency, object, and before/after sequences. A few conflicts when multiple people collaborate differ from thousands of continuous requests trying to transition an already-locked object. Aggregate metrics detect trends; logs and traces help distinguish those situations.

## 6. Computing counts, rates, and ratios with matching denominators

In a time window, let:

```text
D = invocations with outcome denied
C = invocations with outcome committed
R = invocations with outcome replayed
E = invocations with outcome error
```

A useful ratio is:

```text
deniedShare = D / (D + C)
```

This ratio represents the share of invocations ending in a business denial within `denied + committed`, excluding successful replays and technical errors. It is not the share of malicious users, not the share of unique commands, and does not include every request reaching the system.

You can also track:

```text
errorShare = E / (D + C + R + E)
replayShare = R / (D + C + R + E)
deniedPerSecond = D / window_length_in_seconds
```

Do not include gateway errors or malformed requests in the denominator above if they never crossed the same measurement boundary. To measure a ratio over total external traffic, use a separate measurement with matching sources and scope.

### 6.1. Numerical example

In five minutes, an action has:

| Outcome | Invocations |
| --- | ---: |
| Committed | 1,900 |
| Denied | 100 |
| Replayed | 600 |
| Error | 20 |

Then:

```text
D + C = 2,000
deniedShare = 100 / 2,000 = 5%
total invocations with outcome = 2,620
errorShare = 20 / 2,620, approximately 0.76%
```

If you divide denied across replays and errors too, the ratio becomes roughly 3.82%. That division is not arithmetically wrong, but it answers a different question. A major retry storm can push this ratio down even when rule-violating attempts have not decreased.

### 6.2. Counters, resets, and time windows

Cumulative counters are not the count of the last five minutes. Use increase or rate functions that handle counter resets, restarts, and per-instance series in your observability platform.

Do not simply subtract two summed multi-instance totals if instances can restart or disappear in between. Typically, compute increases on each source series before aggregating. Missing scrape intervals, short-lived instances, and collection delays can still affect accuracy.

Client-sent timestamps must not determine metric recording windows. With periodically scraped counters, charts reflect observed samples, not a complete event ledger with exact per-request timestamps.

When `D + C = 0`, the denied ratio is undefined. Display "no data" or an equivalent state rather than turning it into 0% and concluding everything is safe. Also distinguish genuinely zero traffic from a broken metric pipeline.

### 6.3. Weighted aggregation

Do not take a simple unweighted average of per-instance or per-group ratios to get a system-wide ratio. One group with 1/1 blocked and another with 1/999 blocked do not produce a system-wide rate near 50%.

For the same window and measurement scope:

```text
globalDeniedShare = sum(D) / (sum(D) + sum(C))
```

Then still break down by action or reason to understand impact. A very high-traffic action can mask anomalies on a sensitive but infrequently called action.

## 7. Controlling cardinality and sensitive data

Every label combination creates a time series. Putting `userId`, `orderId`, `tenantId`, `requestId`, idempotency keys, or full paths into labels can cause series counts to grow with objects and requests.

The consequence is not just storage cost. Uncontrolled cardinality can slow queries, break collection, or be exploited by attackers generating many distinct values.

| Data | Put in metric labels? | Better place when investigating |
| --- | --- | --- |
| Action from bounded catalog | Yes | Metrics and logs |
| Normalized reason | Yes | Metrics and logs |
| User or order ID | Usually no | Access-controlled logs |
| Idempotency key, request ID | No | Safe references in logs or traces |
| URL containing object ID | No | Bounded route template in metrics |
| Error text, request body | No | Necessary sanitized portions in logs |
| Trace ID | Not as regular label | Trace links or exemplars if supported |

Hashing a user ID does not reduce the number of distinct values and does not automatically make data anonymous. With one million users, one million hashes still create one million series. Keep per-user or per-tenant investigative capability in an appropriate event store with clear access controls and retention limits.

Dimensions like environment, service, or deployment region can be useful if kept bounded. Never add a label merely because it happens to be in the request. Estimate combinations before shipping and monitor for abnormal series growth.

## 8. Designing alerts with business context

Good alerts require both magnitude and context. Alerting on "denied greater than 0" usually creates excessive noise because the system actively denies normal situations like stale versions or exhausted quotas.

Combine:

- Minimum denied count in the window to avoid high percentages from very few requests.
- Denied ratio over the defined denominator.
- Persistence across multiple windows to reduce reactions to brief spikes.
- Action and reason, especially for high-impact operations.
- Baselines by time of day, release, or product campaign.
- Errors and replays to separate integration bugs, dependency disruptions, and probing signals.

Illustrative educational example: consider alerting when an action has at least 20 denials in five minutes, `deniedShare` exceeds 10%, and the condition persists across consecutive windows. These numbers only illustrate combining conditions, not universal thresholds for all systems.

Very low-traffic actions may need separate rules. For example, a single attempt to bypass approval on a sensitive admin action warrants more investigation than many stale-quote errors in normal shopping carts.

### 8.1. Interpreting signal patterns

| Observed pattern | Hypotheses to check |
| --- | --- |
| `client_price_mismatch` rises right after frontend release | Price formatting mismatch, quote handling, or rounding rule discrepancy |
| `object_scope_not_allowed` rises from one access source | Stale links, misconfigured permissions, or probing out-of-scope objects |
| `approval_required` rises alongside consecutive state-transition attempts | Client calling wrong flow or attempt to bypass approval |
| `idempotency_payload_conflict` rises after internal SDK update | Key-generation bug, key reuse, or payload mutation on retry |
| Denials rise slightly across many identities | Possible slow or distributed abuse; inspect event data |
| Denials drop to 0 while successful actions spike abnormally | Possible telemetry loss, bypassed guard, or genuine traffic shift |
| Errors spike, denies drop | Not necessarily safer; requests may be failing before reaching rule evaluation |

Aggregate metrics cannot tell whether one or many identities generated a signal. Detecting slow and distributed behavior requires aggregating events in a suitable model. Never solve this by placing every actor into metric labels.

### 8.2. Alerts do not auto-authorize and do not prove attacks

Never automatically bypass guards because a high deny rate hurts UX metrics. Also never automatically lock out every user of a tenant just because a tenant-wide counter crosses a threshold. Attackers can deliberately trigger denials to cause disruption for others.

If automated responses such as rate limiting or step-up verification exist, they require independent rules with clear scope, trusted identity sources, and impact assessment. Dashboard thresholds do not replace designing those controls.

## 9. Linking metrics with logs, traces, and business trails

Metrics answer "how many, rising where, since when." Logs and traces help answer "which invocation, which object, which condition." Business audits prove which changes actually applied under their durability commitments.

A structured denial event may contain:

```text
serverDecisionId
correlationId
trustedActorReference
trustedTenantReference
action
reasonCode
resourceReference at permitted level
policyRevision or ruleVersion
expectedVersion and currentVersion if applicable
entrypoint
recordedAt
```

Do not copy tokens, cookies, credentials, full bodies, or unnecessary sensitive content. Idempotency keys can also contain data set by external integrations; have a policy to store safe references rather than logging them verbatim by default.

Identity fields must come from trusted context, not a self-asserted `actorId` in the body. Correlation IDs or trace context help trace request paths, not prove authorization.

Traces can be sampled and therefore do not guarantee a trace exists for every denial. If fuller trails are needed for a class of decisions, design an appropriate storage mechanism rather than assuming a counter increment guarantees a trace is available to open.

Access to logs and traces must also be controlled. An internal reason can reveal that a resource exists or disclose check rules, even when external responses are standardized to avoid information leakage.

### An illustrative investigation sequence

Suppose the dashboard shows `approval_required` spiking on `REFUND_PAYMENT`:

1. Verify the metric pipeline is operating and the denominator has sufficient data.
2. Compare the timing of the spike against frontend, backend, and approval policy changes.
3. Open representative events by correlation ID within permitted access scope.
4. Check whether requests are skipping a step, using stale versions, or coming from a broken legitimate flow.
5. Cross-check snapshots and history: confirm whether denied requests actually failed to create unauthorized refunds.
6. Only with evidence, decide whether to fix an integration bug, adjust rules, or apply appropriate anti-abuse controls.

A high denied counter can show controls are blocking well. It can also mask a small number of unauthorized effects that slipped through. Therefore, still verify invariants on resulting data—such as total refunded amounts not exceeding allowed limits and no state transitions bypassing approval.

## 10. Testing measurements alongside logic attack scenarios

Metric tests must prove both counting semantics and business behavior correctness. Metrics incrementing properly while an unauthorized action still commits is a security failure.

| Scenario | Metric expectation | Business expectation |
| --- | --- | --- |
| Request modifies out-of-scope object | One denied with appropriate scope reason | No unauthorized object modification |
| Request rejected by multiple guards | One primary denied outcome | No side effects; reason follows defined rule order |
| Client sends unacceptable price | Denied `client_price_mismatch` | Client-supplied arbitrary price not used |
| Executing without approval | Denied `approval_required` | State machine not bypassed |
| Two commands with same expected version | One committed, one denied for stale version in deterministic scenario | Only one change wins, no blind overwrite |
| Retry with same key after success | Increments replayed, does not increment committed for retry | One business side effect |
| Same key with different payload | Denied `idempotency_payload_conflict` | New content not executed under old key |
| Authorization revoked before retry | Denied under current authorization check | Receipt does not re-grant permission |
| Authorization dependency times out | Technical error, not classified as confirmed permission violation | Blocked or awaited per defined policy |
| Transaction rolls back at commit | Error, does not increment committed | No partially applied state left behind |
| Internal transaction retry then succeeds | One final committed outcome | Side effects and final outcome not multiplied |
| Gateway also has its own counter | Does not double-increment the same business metric | Recording ownership remains clear |
| Exception message contains IDs or odd characters | Reason remains in bounded set | Labels do not grow with client data |
| Exporter or collector unavailable | Data loss behavior observed as designed | Denial decisions never turned into allow |
| Counter reset or instance restart | Window queries handle resets and report missing intervals properly | Never infer negative counts or fake 0% safety |
| Neither D nor C in window | Ratio undefined or no data | Never conclude no attacks solely from a gap |

When using an in-memory metric collector for tests, compare before-and-after deltas or create a fresh registry per scenario to avoid counts from other tests. For concurrency, synchronize starting points and inspect committed data rather than counting responses alone.

Test the actual commit ordering of the observation layer. A test calling the business method directly without going through the active transaction mechanism can miss bugs where `committed` increments before commit.

Exact count expectations in tests assume the process and metric sink operate per test setup. In production, account for crashes or dropped samples causing gaps; do not elevate a counter's guarantees into an absolute audit ledger.

## 11. Common design mistakes

- **Counting all 4xx as logic violations:** mixes authentication, input syntax, and business decisions, making reasons unhelpful for investigation.
- **Recording the same metric across multiple layers:** one request becomes multiple denials, corrupting both counts and ratios.
- **Incrementing committed before commit:** hides rollbacks or commit failures occurring after the method returns.
- **Using retries in the denominator without explanation:** a replay storm can make the denied rate look lower.
- **Putting IDs into labels:** causes cardinality spikes and risks putting sensitive data into the metric system.
- **Treating every stale version as an attack:** ignores normal concurrency and UI synchronization bugs.
- **Assuming zero denials means safe:** fails to detect bypassed guards or broken observation pipelines.
- **Relying solely on metrics to investigate:** lacks event IDs, authorization context, and committed-state evidence.
- **Relaxing guards to make dashboards look better:** reduces denials by weakening controls instead of fixing the real root cause.

## 12. Design completion criteria

A denied action metric can be evaluated with these questions:

- Does one increment represent an invocation, a logical command, or a decision event?
- Who owns the final recording point and how is cross-layer double-counting prevented?
- How are rule denials, technical errors, commits, and replays distinguished?
- Is success recorded strictly after the true commit boundary?
- Are reasons and labels bounded, server-controlled sets?
- Are denominators, time windows, resets, and no-data cases clearly interpreted?
- Do alerts account for count, ratio, action, baseline, and deployment changes?
- Can signals be linked to logs, traces, and business state without exposing unnecessary data?

A well-defined measurement helps identify where controls are blocking invalid behavior, where the product is failing users, and where deeper investigation is warranted. Its value lies in supporting evidence-based decisions alongside properly protected invariants and security enforcement.
