# Using Shadow Traffic to Gather Additional Evidence Before Live Serving

Before shifting production traffic to a new version, a deployment team can send copies of a portion of live requests to the candidate to observe how it handles them. This practice is commonly called **shadow traffic**, **traffic mirroring**, or **request mirroring**. Users still receive responses from the Stable version; the candidate's responses are never returned to the caller and do not determine transaction outcomes. This lets the team verify real request parsing, API compatibility, runtime errors, latency, and resource consumption before allowing the candidate to serve users.

Shadow traffic provides supplemental evidence for Recreate, Rolling Update, Blue-Green, and Canary strategies. It is especially useful when synthetic tests do not sufficiently represent production requests or when validating the candidate against real input data. However, shadow traffic does not by itself prove the candidate is safe to write data or execute side effects: duplicated requests can create duplicate orders, send duplicate emails, double-charge payments, or increase load on shared databases if the candidate is not properly isolated.

This lesson guides designing mirroring flows, choosing traffic percentages, isolating side effects, protecting data, comparing Stable/Candidate results, observing resources, and using evidence to decide next steps. Shadow is a verification phase prior to live serving; it does not replace a live-response Canary, migration testing, or rollback rehearsals.

## Learning Objectives

After this lesson, learners can:

1. Explain shadow traffic and distinguish it from Canary, A/B testing, replay, and dark launch.
2. Design traffic mirroring so candidate responses do not affect callers.
3. Prevent the candidate from producing duplicate side effects and protect databases, queues, payments, emails, or webhooks.
4. Select mirror ratios, sampling, concurrency, and observation windows according to capacity.
5. Compare Stable and Candidate responses/behavior using semantic diffs.
6. Protect PII, credentials, tenant boundaries, and sensitive data in mirrored requests.
7. Validate synchronous requests and asynchronous events/messages with appropriate semantics.
8. Use metrics, traces, logs, and business invariants to build an evidence bundle.
9. Feed shadow evidence into quality gates prior to Canary, Blue-Green, or Rolling Update.
10. Recognize the limitations of shadow traffic and identify checks that still must be run against live-serving traffic.

## 1. What is shadow traffic?

### 1.1. Operating principle

In traffic mirroring, a proxy/gateway or application layer creates a copy of a request and sends it to the candidate. The original request proceeds to Stable, and the response from Stable is returned to the client. The candidate processes the copy in a separate path; candidate responses are used solely for observation, comparison, or recording metrics.

```mermaid
flowchart LR
    C[Client] --> P[Gateway / Proxy]
    P -->|Original request| S[Stable v1]
    S -->|Official response| P
    P -->|Mirror copy| M[Shadow Candidate v2]
    M --> D[Shadow telemetry / diff]
    P -->|Stable response only| C
```

Key point: candidate responses must not be mixed into the official response. If the candidate times out or crashes, the original request still completes along the Stable path, provided the mirror path is designed to be non-blocking and does not make the proxy wait on the candidate.

### 1.2. What evidence does shadow traffic provide?

- Can the candidate parse production requests?
- Are contract/API fields, headers, enums, and payloads compatible?
- Does the candidate throw exceptions, time out, or encounter dependency errors?
- Do calculation results differ from Stable beyond acceptable tolerances?
- How do candidate latency and CPU/memory behave under representative traffic?
- Can the candidate handle requests from older client versions or special tenants?
- Are there bugs triggered only by rare payloads or real traffic patterns?

Shadow reduces uncertainty before the candidate serves live traffic, yet positive results apply only to the scope of mirrored requests, reproduced data, and connected dependencies in the test.

### 1.3. Candidate responses are not user responses

In standard shadow mode:

- Clients only receive responses from Stable.
- Candidate must not determine status codes/bodies sent to clients.
- Candidate failures must not break original requests.
- Candidate responses are collected internally for diff/metrics.
- Candidate side effects are disabled, mocked, or redirected to an isolated environment.

If the system accidentally routes candidate responses to clients, it is no longer a shadow-only path; review the routing policy and test before using production traffic.

## 2. Distinguishing Shadow, Canary, A/B testing, and Replay

| Approach | What input does Candidate receive? | Which response/behavior affects users? | Primary goal |
| --- | --- | --- | --- |
| **Shadow traffic** | Copies of real requests/events | Stable still returns official responses; candidate creates no production side effects | Verify behavior and compatibility before live serving |
| **Canary** | A portion of real requests routed to candidate | Candidate returns real responses to a selected cohort | Measure quality on real users/traffic with bounded exposure |
| **A/B testing** | Variants assigned by cohort | Each cohort experiences a variant | Compare product/UX outcomes via experiment design |
| **Replay** | Previously recorded requests/events replayed | Usually does not directly affect callers; depends on replay environment | Reproduce bugs, regressions, or run offline testing |
| **Synthetic testing** | Test-generated inputs | Not real user responses | Verify known flows and basic health |
| **Dark launch** | New feature/code deployed but hidden from users | New feature is not displayed or publicly activated | Verify deployability and stage feature readiness |

Shadow and Canary differ in their authority to affect responses and side effects. A Canary candidate actually serves a slice of traffic; a shadow candidate observes copies while Stable remains the response path. A/B testing serves different variants to cohorts to measure outcomes; shadow does not directly measure user behavior with a new variant.

## 3. Where shadow fits in the deployment workflow

### 3.1. Recommended verification chain

A workflow can use:

1. Unit/integration/contract tests on the pinned artifact.
2. Deploy candidate in a mode receiving no user traffic.
3. Run startup/readiness checks and synthetic smoke tests.
4. Enable shadow traffic at a low ratio with bounded concurrency and duration.
5. Compare Candidate vs. Stable, checking side effects and dependency load.
6. Increase mirror ratio if capacity and evidence permit.
7. Evaluate quality gates and record the decision.
8. Proceed to Canary/Blue-Green/Rolling/Recreate per policy.
9. Observe live responses and maintain rollback readiness.

```mermaid
flowchart TD
    A[Build artifact + contract tests] --> B[Deploy Candidate, not yet serving users]
    B --> C[Startup/readiness + synthetic smoke]
    C --> D[Small shadow traffic]
    D --> E[Response diff + health + capacity + side-effect checks]
    E --> F{Sufficient samples and gates pass?}
    F -->|Insufficient| G[Hold / collect more samples / fix telemetry]
    G --> D
    F -->|Fail| H[Pause mirror, investigate or reject candidate]
    F -->|Pass| I[Canary / Blue-Green / Rolling / Recreate]
    I --> J[Observe live traffic + rollback readiness]
```

### 3.2. Shadow is not a standalone deployment strategy

Shadow is an evidence-gathering and candidate-verification technique. It can precede multiple strategies:

- Before Canary: test candidate on traffic copies before letting a cohort receive new responses.
- Before Blue-Green: test Green via mirrored traffic prior to cutover.
- Before Rolling Update: test the new version on candidate instances before replacing batches.
- Before Recreate: verify artifacts and behavior in a similar environment prior to the maintenance window.

Shadow does not replace calculating capacity when Stable is removed from the pool, nor does it prove Recreate downtime or Blue-Green cutover meets targets.

### 3.3. When should it be used?

Shadow is particularly useful when:

- Production requests are diverse and hard to cover fully with test fixtures.
- The candidate modifies parsers, serializers, queries, business calculations, or runtimes.
- You want to verify compatibility with older client/API versions.
- You need to measure latency/resources under realistic traffic shapes.
- You want to detect output differences before the candidate returns real responses.
- Side effects can be isolated and data protected.

Do not mirror requests if the candidate lacks side-effect prevention, if data may not be copied, or if the candidate would overload production dependencies.

## 4. Designing traffic mirroring architecture

### 4.1. Mirroring at the gateway/proxy

The gateway or service mesh receives requests, forwards the primary request to Stable, and sends a copy to the Candidate. This fits when mirroring a percentage of requests without changing much producer code.

Advantages:

- Can select routes, headers, cohorts, or mirror ratios from a central point.
- No need to modify individual clients.
- Keeps candidate responses off the client return path.
- Easy to measure traffic share per route/cluster if the proxy supports it.

Limitations:

- Proxies may not accurately duplicate streaming bodies, connection context, or timing.
- Mirrored requests may be dropped when the proxy is overloaded or the candidate is slow.
- Certain protocols/upgrades/streams are not supported like standard HTTP requests.
- Headers/identities may be altered or stripped.
- Must verify the mirror path does not block the original request.

### 4.2. Mirroring at the application layer

A service can send input copies to the candidate via an internal client, message bus, or shadow adapter. This allows selecting fields and normalizing payloads before mirroring.

Advantages:

- Can strip sensitive data or substitute test tokens.
- Can mirror domain commands/events post-authentication.
- Provides fine-grained control over timeouts, retries, sampling, and metadata.

Limitations:

- Increases coupling between producer and shadow infrastructure.
- Mirroring code risks adding latency if executed synchronously.
- If a mirror error fails the original request, the shadow path is no longer independent.
- Requires managing adapter and schema versions.

### 4.3. Asynchronous mirroring via queue/topic

For event-driven services, producers can emit copies of events to a dedicated shadow topic/queue. The candidate consumer processes the copies to validate schemas, logic, and latency.

```mermaid
flowchart LR
    P[Event Producer] --> B[Production Event Bus]
    B --> C1[Production Consumer]
    B -->|Controlled copy| Q[Shadow Topic / Queue]
    Q --> C2[Shadow Consumer]
    C2 --> X[Diff / Metrics / Logs]
    C2 -.-> S[(Isolated shadow state)]
```

Do not have a shadow consumer read the same production work-sharing queue in competition with the primary consumer when the goal is copying. In work-sharing queues, each message goes to one consumer in the group; adding a new consumer steals tasks from Stable instead of creating a copy. Use fan-out subscriptions, event bus rules, producer-side copying, or dedicated mirroring mechanisms.

### 4.4. Ensuring the shadow path never blocks the primary path

The shadow path requires:

- Short, independent timeouts.
- Bounded queues/buffers if mirroring asynchronously.
- Explicit drop policies when the candidate or shadow broker is overloaded.
- No unbounded retries.
- No propagation of candidate errors into Stable responses.
- A circuit breaker or kill switch to shut off mirroring quickly.
- Metrics for mirrored, dropped, send-failed, and processing-failed requests.

If a mirror copy cannot be sent, the original request must still finish per contract. However, record the mirror loss rate; incomplete samples require quality gates to Hold/Unknown rather than marking the candidate as passing.

## 5. Side-effect safety: the most critical rule

### 5.1. Why duplicating requests can cause harm

A production request may:

- Create an order or invoice.
- Charge/capture/refund a payment.
- Decrement inventory or hold a reservation.
- Send emails, SMS, or push notifications.
- Call webhooks/partner APIs.
- Write audit events or publish messages.
- Create files, objects, or jobs.

If both Stable and Candidate execute side-effect logic against the same production systems, a mirrored request executes the action twice. Discarding the candidate's response does not prevent side effects.

### 5.2. Layers of protection

Prefer defense-in-depth across multiple layers:

1. **Read-only mode:** candidate lacks permissions to write databases or call write APIs.
2. **Side-effect adapters:** replace email/payment/webhook/queue publishers with stubs or sinks that only log intent.
3. **Isolated data stores:** use dedicated databases/schemas/buckets/queues for the candidate.
4. **Sandbox credentials:** use sandbox credentials for payment and partner APIs.
5. **Network policies:** block the candidate from calling production endpoints with side effects.
6. **Feature guards:** enforce shadow mode server-side, never trusting client headers alone.
7. **Auditing:** log every blocked side-effect attempt to catch unexpected code paths.

Do not rely solely on a `SHADOW=true` environment variable if the candidate still holds production credentials and lacks network/permission guardrails.

### 5.3. Shadow mode at the application layer

An interface can decouple business logic from side effects:

```python
class PaymentGateway:
    def capture(self, payment):
        raise NotImplementedError


class ShadowPaymentGateway(PaymentGateway):
    def capture(self, payment):
        # Record intent only; never call the real provider.
        return {
            "mode": "shadow",
            "wouldCapture": True,
            "amount": payment.amount,
            "currency": payment.currency,
        }
```

This is an illustrative example. Ensure every side-effect path goes through a controlled adapter. Code might call an SDK or database directly on another branch; therefore, verify IAM/network permissions and audit logs, not just a single interface review.

### 5.4. Database and cache

The candidate may need to read production data to compute results matching Stable. Risks:

- New queries increase CPU/IO/locks on shared databases.
- Candidate creates a separate connection pool that exhausts connection limits.
- Cache misses push load surges onto the database.
- Candidate writes overlapping cache keys, altering Stable responses.
- Candidate unintentionally runs migrations or background cleanup jobs.

Mitigations:

- Use a database read replica or snapshot/sanitized copy when appropriate.
- If reading production, grant a read-only identity and query budget.
- Cap concurrency, query timeouts, and connection pools.
- Use a separate cache namespace; never overwrite Stable keys.
- Disable migrations, cleanup, schedulers, and write consumers.
- Monitor DB saturation, query latency, lock waits, and cache hit ratios.

Read replicas have replication lag; diff results may diverge from Stable due to non-simultaneous snapshots. Note data freshness when interpreting mismatches.

### 5.5. Queues, emails, and webhooks

The candidate must not publish production messages or send real notifications. Use shadow topics, fake providers, or sinks. If outbound payloads must be inspected, store sanitized payloads without unnecessary tokens/PII.

### 5.6. Payments and non-repeatable operations

Never use production mirrors to execute real charges/refunds. Use sandbox providers, deterministic simulations, or read-only reconciliation. For non-repeatable operations, compare only the decision/calculation prior to the side effect—never execute the side effect in the candidate.

## 6. Data protection and privacy

### 6.1. Mirrored requests may contain sensitive data

Production requests can contain:

- PII such as names, emails, phone numbers, and addresses.
- Access tokens, cookies, API keys, or session identifiers.
- Payment data or identity documents.
- Internal payloads, tenant data, and confidential business details.

Mirroring creates additional copies of data in the candidate, proxy buffers, logs, traces, and storage. Define purpose, access rights, retention, and storage locations before enabling.

### 6.2. Data minimization

- Mirror only the routes that need verification.
- Strip unnecessary headers such as `Authorization`, `Cookie`, or tokens.
- Mask/redact sensitive fields before storing or sending to another environment.
- Use simulated tokens with the same shape/format but no production privileges.
- Limit payload logging; prefer hashes/field summaries over full bodies.
- Restrict evidence retention and access permissions.
- Never transfer production data into unauthorized regions/environments.

If the candidate needs exact data to reproduce logic, use a controlled production environment with read-only permissions per policy; never arbitrarily copy data to lower environments.

### 6.3. Tenant isolation

Never let a shadow candidate for tenant A read or write tenant B's data. Verify tenant context, authorization policies, and database row-level security. While the candidate can share service characteristics with Stable, it should use a distinct identity, least privilege, and separate auditing.

### 6.4. Safe tracing/logging

Do not log raw request/response bodies if they contain PII or credentials. Use request IDs, trace IDs, release IDs, routes, schema versions, payload sizes, and masked fields. If sample payloads must be stored, enforce explicit retention, encryption, access controls, and deletion procedures.

## 7. Selecting mirror ratios and load limits

### 7.1. Mirror percentage is not Canary traffic share

Mirroring 10% means roughly 10% of original requests are copied to the candidate. The candidate is not serving 10% of users; Stable still serves the original requests. If the candidate has higher concurrency or query costs, a 10% mirror can still generate substantial load.

Actual ratios can drift due to sampling, connection-based routing, retries, request size, or route/cohort policies. Measure actual mirrored request counts and dropped mirror counts rather than looking only at the configured percentage.

### 7.2. Estimating candidate load

Let:

- `R`: total request rate of the selected routes.
- `p`: mirror ratio from 0 to 1.
- `k`: candidate cost multiplier relative to Stable per request.

Estimated candidate request rate:

\[
R_{shadow} = R \times p
\]

Estimated relative load on the candidate:

\[
Load_{shadow} \approx R \times p \times k
\]

For example, a route receives 1,000 requests/second, mirror is 5%, and the candidate has 1.5x Stable's query cost:

\[
R_{shadow} = 1000 \times 0.05 = 50\ request/s
\]

Relative processing load can be roughly equivalent to 75 requests/second at Stable cost when `k = 1.5`. This is a rough estimate; only benchmarking CPU, DB queries, payload sizes, and actual concurrency confirms it.

### 7.3. Start small and scale by gate

Example policy:

| Stage | Mirror ratio | Purpose | Expansion condition |
| --- | ---: | --- | --- |
| Smoke | 0% production mirror | Verify startup and synthetic tests | Candidate healthy, side-effect guards pass |
| Shadow 1 | 1% | Verify basic request flows | No critical errors, dependencies have headroom |
| Shadow 2 | 5% | Increase payload/route coverage | Diff and error rates within thresholds, sufficient samples |
| Shadow 3 | 10–20% | Test load and edge cases | Candidate capacity and DB/queue budgets met |
| Pre-Canary | Per policy | Complete evidence for target routes/cohorts | Owner approves moving to live-serving traffic |

Percentages are illustrative. Never increase mirroring when DBs/queues are near saturation or mirror drop rates are high.

### 7.4. Concurrency limits and backpressure

The candidate should have:

- Dedicated maximum concurrency.
- Bounded queues for mirrored events.
- Shorter request timeouts than the Stable path if long waits aren't needed.
- Sampling/drop policies under overload.
- Circuit breakers and kill switches.
- Rate limits per route/tenant where appropriate.

When the candidate is overloaded, drop mirror copies first; never let mirror queues grow unbounded or exhaust Stable's connection pools. Record dropped mirror counts to adjust evidence completeness.

### 7.5. Selecting representative traffic

Do not rely solely on random sampling if critical routes are rare. Stratify sampling by:

- Route/method and business operation.
- Region/zone.
- Client version.
- Approved tenant tier or cohort.
- Payload size/workload class.
- Success/error class when replay can reproduce errors.

Sampling by user ID can introduce bias or privacy risks; if stable cohorts are needed, use approved hashes/identifiers and avoid putting sensitive identifiers into metric labels.

## 8. Comparing Stable and Candidate results

### 8.1. Do not compare raw responses mechanically

Responses can legitimately differ because of:

- Different timestamps, request IDs, or generated IDs.
- Meaningless JSON field ordering differences.
- Random values or nonces.
- Cache state, replication lag, or data changing between two reads.
- The candidate running after Stable and seeing a newer data state.
- Internal fields appearing only in one version.

Before diffing, define normalization and semantic contracts. Never strip critical fields just to lower mismatch counts.

### 8.2. Semantic diff

A comparator can:

1. Parse responses against the schema.
2. Remove/normalize approved volatile fields.
3. Canonicalize collection ordering if the contract does not guarantee order.
4. Compare statuses, business results, amounts, permissions, and invariants.
5. Classify mismatches: `expected`, `harmless`, `compatibility`, `business-critical`, or `unknown`.
6. Correlate mismatches with route, release, trace, and input profile.

Example pseudocode:

```python
def compare_responses(stable, candidate):
    stable_norm = normalize(stable, ignore_fields={"requestId", "servedAt"})
    candidate_norm = normalize(candidate, ignore_fields={"requestId", "servedAt"})

    if stable_norm["status"] != candidate_norm["status"]:
        return "STATUS_MISMATCH"

    if stable_norm["businessResult"] != candidate_norm["businessResult"]:
        return "BUSINESS_RESULT_MISMATCH"

    if stable_norm["amount"] != candidate_norm["amount"]:
        return "CRITICAL_AMOUNT_MISMATCH"

    return "MATCH"
```

This is a simple example. Normalization logic must follow the contract; never ignore amounts, permissions, tenant IDs, or business fields simply because they frequently differ.

### 8.3. Classifying mismatches

| Category | Example | Action |
| --- | --- | --- |
| Expected | Different Request ID/timestamp | Normalize or ignore in a controlled manner |
| Harmless | Internal debug field differs without affecting contract | Record and review |
| Compatibility | Candidate fails to parse enum/field from older clients | Fail/hold and fix contract handling |
| Business | Total amount, order status, or access permissions differ | Hard stop, investigate |
| Data freshness | Stable and Candidate read replicas with different lag | Verify snapshot/consistency before concluding |
| Unknown | Unclassified diff | Hold, preserve sample/trace, and investigate |

### 8.4. Never use overall match rate to mask severe mismatches

If 99.99% of responses match but 0.01% of requests return wrong permissions or amounts, the candidate still fails. Set dedicated hard gates for critical business invariants; never let an average score obscure a critical signal.

### 8.5. Candidate latency and resource metrics

Compare:

- p50/p95/p99 candidate duration.
- Error/timeout/exception rates.
- CPU/memory/GC/cold starts.
- DB query count/latency/locks/connections.
- Cache hit/miss and external dependency calls.
- Queue lag/processing duration if asynchronous.
- Mirror delivery/drop rates.

Even though the candidate returns no response to clients, it still consumes resources and can slow down shared dependencies. Monitor both Candidate and Stable to detect cross-impact.

## 9. Shadow for events and background processing

### 9.1. Fan-out events; never compete for messages with the primary consumer

If production uses a work-sharing queue, adding a shadow consumer to the same queue lets it steal messages from Stable. To shadow, copy events to a separate topic/subscription or use broker fan-out. Preserve event ID, schema version, correlation ID, and causation ID for comparison.

### 9.2. Never execute side effects in a shadow consumer

A shadow consumer should:

- Parse and validate events.
- Execute business calculations in read-only/sandbox mode.
- Write results to a dedicated shadow store.
- Never ACK/modify production messages on behalf of the primary consumer.
- Never publish downstream production events.
- Never send emails/payments/webhooks.
- Enforce TTLs/retention on shadow outputs.

### 9.3. Ordering and timing

Mirrored events may arrive late or out of order compared to the Stable consumer. If business logic depends on ordering, store sequence/aggregate versions and compare per entity. Never conclude a mismatch is a bug when the Candidate processed a different point-in-time snapshot without checking data freshness.

### 9.4. Queue replay and visibility timeouts

Replaying old events can trigger logic unlike live requests: messages may have expired, state may have changed, or consumer versions differ. Use shadow topics, idempotent read-only handlers, and clear sample windows. Never reset visibility timeouts or ack production messages solely for shadow testing.

## 10. Observability for shadow traffic

### 10.1. Required metrics

| Metric | Meaning |
| --- | --- |
| `mirror_requests_total` | Requests selected for copying |
| `mirror_delivered_total` | Copies delivered to candidate |
| `mirror_dropped_total` | Copies dropped due to sampling/overload/errors |
| `shadow_candidate_requests_total` | Requests actually processed by candidate |
| `shadow_candidate_errors_total` | Candidate errors by type |
| `shadow_response_diff_total` | Mismatches by category |
| `shadow_duration_seconds` | Candidate processing duration |
| `shadow_inflight_requests` | In-flight requests on candidate |
| `shadow_side_effect_blocked_total` | Blocked side-effect attempts |
| `shadow_dependency_saturation` | Candidate impact on dependencies |
| `shadow_queue_age_seconds` | Age of queued mirrored events |

Metric names are suggestions; keep cardinality low. Use labels like `service`, `release`, `route group`, `region`, and `diff category`. Never use raw URLs, user IDs, order IDs, or payloads as labels.

### 10.2. Correlation and tracing

Link the original request and mirror copy using:

- `traceId` or an appropriate parent span.
- Approved original `requestId`.
- Dedicated `mirrorId` for the copy.
- `releaseId` and candidate version/digest.
- `route`, `region`, `clientVersion` at safe granularity.
- `shadowMode=true` in trusted internal metadata.

Never allow clients to pass `shadowMode=true` to trigger special privileges; only authorized proxy/service identities may mark a mirror. Candidate traces should retain span relationships so reviewers can inspect latency and errors independently.

### 10.3. Comparison dashboard

The dashboard should display:

- Stable request rate and success/error rate.
- Mirror attempted/delivered/dropped rates.
- Candidate request rate and error rate.
- Response diffs by category/route.
- Candidate p95/p99 and resource saturation.
- Database/cache/queue impact on Stable and Candidate.
- Blocked side-effect count.
- Sample count, observation duration, and telemetry freshness.

If mirror delivery rates are lower than expected or telemetry is stale, a candidate pass conclusion is invalid.

### 10.4. Structured logs

Example safe event log:

```json
{
  "event": "shadow.response_compared",
  "releaseId": "rel-2026-11-30-08",
  "candidateVersion": "v2",
  "routeGroup": "order-read",
  "mirrorId": "mir_123",
  "diffCategory": "MATCH",
  "durationMs": 42,
  "dataMode": "read-only"
}
```

This example contains no request bodies, tokens, PII, or business identifiers. When investigating a specific request, use controlled trace access rather than logging full payloads.

## 11. Quality gates before shifting to live serving

### 11.1. Mandatory conditions

A shadow stage should only pass when:

- Candidate artifact/config matches the verified release identity.
- Candidate startup/readiness and synthetic smoke tests pass.
- Side effects are blocked or isolated with evidence.
- Mirror delivery achieves required sample/coverage per policy.
- Candidate errors/timeouts are within thresholds.
- Business-critical response diffs have zero mismatches.
- Shared dependencies retain headroom; Stable shows no degradation from mirroring.
- Telemetry is fresh, version-mapped, and traceable.
- Event/schema/API compatibility passes for supported client/consumer versions.

### 11.2. Pass, Warn, Hold, Fail, and Unknown

| Status | Condition | Action |
| --- | --- | --- |
| `PASS` | Sufficient samples/coverage, side-effect isolation passes, zero critical diffs, stable capacity | Eligible to proceed to Canary/next strategy |
| `WARN` | Minor classified mismatches or regressions within tolerance | Hold mirror stage, require review/owner sign-off |
| `HOLD` | Insufficient samples, high mirror drops, uncovered routes, or additional cycles needed | Do not promote; gather more evidence |
| `FAIL` | Business-critical mismatch, side effect leaked to production, shared dependency saturation, or security issue | Disable mirror/candidate, investigate and fix |
| `UNKNOWN` | Telemetry stale, broken correlation, or untrusted evaluator | Do not promote; restore observability |

Do not count dropped mirrors as successful candidate requests. Do not treat zero candidate errors as passing when the candidate received no requests. Lack of evidence must be `Hold`/`Unknown`.

### 11.3. Observation window and sample floor

Set upfront:

- Minimum duration.
- Minimum mirrored request/event count.
- Route/cohort/region coverage.
- Candidate concurrency/throughput.
- Mirror delivery/drop thresholds.
- Business invariant checks.
- Telemetry freshness.

If the candidate receives 20 requests/second and requires 12,000 valid requests, the sample floor takes 600 seconds (10 minutes). If a critical route receives only 0.1 requests/second at the current mirror ratio, it would take ~33 hours to reach 12,000 samples; supplement with targeted tests or pick representative cohorts rather than blindly increasing global mirroring.

### 11.4. Shadow pass does not equal production canary pass

Shadow does not prove:

- Clients accept candidate responses.
- Client retry/cancel behaviors work properly.
- Candidate real side effects work properly.
- Write transactions and concurrency controls are safe.
- Rollback after the candidate successfully writes real data.
- Candidate has sufficient capacity at 100% traffic.

Therefore, after a shadow pass, a live-response Canary/Blue-Green/Rolling test under controlled exposure plus appropriate migration/rollback evidence is still required.

## 12. Applying shadow before the four deployment strategies

### 12.1. Before Recreate

Recreate stops old workloads before new workloads serve. Shadow helps validate the candidate against real requests before the maintenance window:

- Deploy the candidate separately without registering it in user-facing pools.
- Mirror routes needing verification.
- Compare business results and latency.
- Verify startup, config, schema, and dependencies.
- Rehearse restarting the old artifact and measure downtime/recovery.

Shadow does not eliminate downtime if Recreate lacks another pool/failover. It reduces logic risk ahead of stopping the old version.

### 12.2. Before Rolling Update

A shadow candidate can run alongside Stable before starting batch replacements:

- Verify the candidate handles real request shapes.
- Check mixed-version API/schema behavior.
- Measure CPU/DB query costs to size `maxSurge`/batch size.
- Verify side effects and worker compatibility.
- Once passed, roll out in batches and continue monitoring Candidate/Stable.

Shadow does not prove capacity after removing some Pods/VMs; run separate load/capacity tests for reduced-pool states.

### 12.3. Before Blue-Green

Green can receive mirrored traffic while Blue continues returning responses:

- Deploy Green with pinned artifact/config.
- Do not switch user-facing traffic yet.
- Mirror requests to Green and compare with Blue.
- Warm caches and evaluate Green capacity.
- Verify schema/data compatibility so Blue stays rollback-ready.
- Cut over only when routing and business gates pass.

Green needs side-effect adapters or sandboxes; if Green writes to the production database, Blue might fail to read new state even if shadow response diffs look clean.

### 12.4. Before Canary

Shadow serves as a pre-canary step:

- Start low-ratio mirroring.
- Reach sample floor and critical route coverage.
- Classify mismatches and fix the candidate.
- Verify dependency load and side-effect isolation.
- Then shift a small percentage of live requests to the candidate and let it return real responses to that cohort.

Canary needs separate gates for user-facing responses, client behavior, transaction correctness, and rollback. Never jump straight to 100% just because shadow diffs match.

## 13. Limitations and common mistakes

### 13.1. Shadow does not reproduce identical state

Stable and Candidate may process the same request at slightly different times; database, cache, or inventory state may have changed. Response diffs may reflect state drift rather than code regressions. Record data snapshots/versions and check consistency.

### 13.2. Shadow candidate loads production dependencies

A read-only candidate still adds queries, connections, and cache misses. Bound concurrency, use read replicas/snapshots, and monitor shared dependencies. Read-only does not mean zero impact.

### 13.3. Mirrors drop while dashboards look green

Proxies may drop copies under overload; the candidate receives fewer requests than expected. If you look only at candidate error rates without mirror delivery ratios, samples can be severely insufficient.

### 13.4. Side effect missed on one code branch

A route might send an email directly or publish a message via an SDK bypassing the adapter. Audit IAM/network egress, audit logs, mock providers, and test every side-effect branch.

### 13.5. Masked data is no longer representative

Masking can alter formats, lengths, uniqueness, or cross-field relationships. Design synthetic data that preserves testable properties without exposing real data. Document limitations when drawing conclusions.

### 13.6. Mirrored requests miss client behavior

Mirroring does not reproduce how clients handle responses, read cookies/headers, retry, cancel, or follow redirects. Those behaviors require Canary, contract tests, or end-to-end tests.

### 13.7. Shadow pass mistaken for rollback readiness

Shadow typically performs no real writes and tests no cutover. It does not prove rollback after migrations or side effects is safe. Rehearse rollback separately.

### 13.8. Missing kill switch

If the candidate overloads the DB or mirroring adds latency, you need to disable mirroring quickly without impacting primary requests. Test kill switches and fallbacks before enabling production mirroring.

## 14. Runbook for enabling and disabling shadow traffic

### 14.1. Preflight

1. Identify release ID, artifact digest, and candidate endpoint.
2. Confirm candidate is not in any user-facing target pool.
3. Verify side-effect guards, IAM, network policies, and sandbox credentials.
4. Verify request data handling, redaction, and retention.
5. Verify timeouts, concurrency, queue capacity, and kill switch.
6. Confirm dashboards include Stable/Candidate versions, mirror delivery/drop, and dependency metrics.
7. Run synthetic smoke tests before turning on mirroring.

### 14.2. Enabling mirroring

1. Start with low ratios and narrow routes/cohorts.
2. Confirm original requests still return only Stable responses.
3. Confirm candidate receives copies and writes no production side effects.
4. Monitor mirror delivery, candidate errors, response diffs, and shared dependencies.
5. Wait for sufficient samples/windows before increasing ratios.
6. Record policy version, actual ratio, and decision.

### 14.3. Disabling mirroring

1. Set mirror ratio to 0 or disable route policy.
2. Confirm no new request copies arrive.
3. Drain shadow queues/in-flight candidate work per policy.
4. Retain required evidence/logs per approved retention.
5. Delete/expire shadow data and resources upon expiration.
6. Confirm Stable is completely unaffected by the candidate.

### 14.4. Emergency stop triggers

Disable mirroring immediately if:

- Any production side effect leaks from the shadow candidate.
- Candidate causes DB/cache/queue saturation or impacts Stable.
- PII/credentials are sent to unauthorized storage.
- Mirror path increases latency/errors on original requests.
- Candidate triggers a retry storm or uncontrolled queue backlog.
- Telemetry drops out, making mirror behavior unobservable.

After stopping, preserve evidence and reconcile any occurred side effects. Do not purge logs or queues before determining impact.

## 15. Evidence bundle for the shadow stage

An evidence bundle should include:

1. Release manifest: service, release ID, commit, digest, config, and candidate version.
2. Shadow policy: routes/cohorts, mirror ratio, sampling, concurrency, and timeouts.
3. Data handling: redaction, identity, network policies, retention, and side-effect controls.
4. Mirror statistics: attempted, delivered, dropped, candidate processed.
5. Response diffs: matches/mismatches by category, route, and version.
6. Runtime evidence: errors, timeouts, duration, CPU/memory/cold starts.
7. Dependency evidence: DB/cache/queue saturation and impact on Stable.
8. Business evidence: invariant checks, blocked duplicate/side-effect counts.
9. Sample/window report: request count, duration, route/region/cohort coverage.
10. Decision record: Pass/Warn/Hold/Fail/Unknown, owner, timestamp, and next strategy.

### 15.1. Sample decision record

```yaml
shadowDecision:
  service: orders-api
  releaseId: rel-2026-11-30-08
  candidateDigest: sha256:<verified-digest>
  environment: production-shadow
  policy:
    mirrorPercent: 5
    routes: [order-read, order-preview]
    maxConcurrency: 20
  observation:
    durationMinutes: 15
    mirrorAttempted: 15000
    mirrorDelivered: 14980
    candidateProcessed: 14980
    telemetryFresh: true
  checks:
    readiness: PASS
    sideEffectIsolation: PASS
    criticalResponseDiff: PASS
    candidateErrors: PASS
    dependencyHeadroom: PASS
    dataHandling: PASS
  decision: PASS
  nextStage: CANARY
  recordedAt: "2026-11-30T08:30:00Z"
```

This is an illustrative schema, not production data. `mirrorAttempted`, `mirrorDelivered`, and `candidateProcessed` must come from actual metrics/logs. Large discrepancies among these numbers must be explained before evaluating sample floors.

### 15.2. Sample conclusion statement

"Candidate digest X received 14,980/15,000 mirrored requests across two routes over 15 minutes. Zero business-critical mismatches were detected; side-effect adapters blocked all payment/email publishers; DB headroom and Stable latency remained within thresholds. Route `order-write` was not mirrored due to read-only policy, so no write-path evidence exists. Decision: Pass for read/preview Canary; Hold for write path until sandbox transactions and compatibility tests are complete."

Conclusions must explicitly state unverified routes. Never extrapolate conclusions beyond actual mirrored inputs and behaviors.

## 16. Checklist before shifting to live serving

### Architecture and routing

- [ ] Official responses still come from Stable.
- [ ] Candidate is not in user-facing target pools.
- [ ] Mirror path is non-blocking with independent timeouts.
- [ ] Mirror ratio/routes/cohorts are measured in practice.
- [ ] Bounded queues, drop policies, circuit breakers, and kill switches exist.

### Side effects and data safety

- [ ] Candidate is read-only or uses sandbox/isolated state.
- [ ] Payment/email/webhook/queue publishers are stubbed or blocked.
- [ ] IAM/network policies prevent candidate from writing to production unintentionally.
- [ ] Database/cache load has budgets and metrics.
- [ ] PII/credentials are redacted/minimized.
- [ ] Tenant isolation and retention are verified.

### Evidence and quality gates

- [ ] Candidate artifact/config has clear release identity.
- [ ] Sample floor, observation duration, and route coverage are met.
- [ ] Mirror delivery/drop rates are within thresholds.
- [ ] Response diffs are contract-normalized and classified.
- [ ] Zero mismatches on critical business invariants.
- [ ] Candidate resources and shared dependencies retain headroom.
- [ ] Telemetry is fresh, correlated, and version-mapped.
- [ ] Decision record includes owner, timestamp, and evidence limits.

### Next steps

- [ ] Shadow pass is not mistaken for Canary/rollback pass.
- [ ] Canary/Blue-Green/Rolling/Recreate have separate test plans.
- [ ] Write paths/migrations/side effects are tested in appropriate environments.
- [ ] Rollback/roll-forward and data compatibility are rehearsed.

## 17. Practice exercises

### Exercise 1 — Distinguishing Shadow and Canary

The gateway mirrors 10% of requests to v2. Clients still receive responses from v1; v2 only records metrics and has no permission to write to the database. Explain whether this is shadow or Canary, and state two pieces of evidence required to confirm.

**Hint:** This is shadow traffic. Verify client responses originate from v1 and candidate side effects are blocked/read-only; inspect mirror delivered counts and candidate traces.

### Exercise 2 — Candidate causing duplicate side effects

Candidate receives copied order-creation requests and calls the production payment provider. The response diff dashboard shows all matches, yet two payments are detected for the same order. Identify the design flaw and immediate emergency actions.

**Hint:** Discarding shadow responses does not stop side effects. Turn off mirror/candidate, prevent further payments, reconcile provider/orders, and refund/repair per business procedure. Replace the payment adapter with a sandbox/stub, enforce IAM/network denies, and test all write branches.

### Exercise 3 — Calculating mirror load

A route receives 800 requests/second. Mirror is 4%; candidate processing cost per request is 2x Stable. Estimate the candidate request rate and relative load. State two required guardrails.

**Hint:** Candidate receives ~32 requests/second; relative load is roughly equivalent to 64 requests/second at Stable cost. Enforce concurrency limits, DB connection/query budgets, timeouts, and a kill switch.

### Exercise 4 — Response mismatch due to data drift

Stable reads from the primary database; Candidate reads from a read replica lagging by 3 seconds. Several order statuses differ in response diffs. Identify what to check before concluding the candidate is buggy.

**Hint:** Check replication lag, snapshot/time consistency, and request timing. Include data freshness in evidence; never normalize away the status field if it is business-critical.

### Exercise 5 — Shadow passes, write path unverified

Candidate passes 20,000 mirrored requests for read and preview APIs. The order-creation API was not mirrored because side effects were blocked. Can it be promoted straight to 100%? State the next steps.

**Hint:** No. Evidence covers only read/preview. You need contract tests, sandbox transactions, idempotency, schema compatibility, and business invariants for the write path; then a live-response Canary at small exposure with a rollback plan.

## Key Takeaways

- Shadow traffic sends copies of requests/events to the candidate; Stable still returns official responses to clients.
- Candidate responses do not affect users, yet the candidate can still execute side effects and consume resources.
- Shadow differs from Canary: a Canary candidate serves real responses to a portion of traffic; shadow only observes copies.
- Never let a shadow consumer compete for messages with production consumers when the goal is fan-out copying.
- Use read-only identities, sandboxes/stubs, isolated state, network policies, and audits to prevent side effects.
- Protect PII/credentials via data minimization, redaction, access controls, and retention.
- Mirror percentages must be paired with concurrency caps, dependency budgets, drop metrics, and kill switches.
- Compare responses by semantic contracts; never ignore business-critical mismatches to inflate match rates.
- A shadow pass validates only the scope of mirrored requests; it does not prove write paths, user experience, 100% capacity, or rollback.
- Save an evidence bundle and transition to Canary/Blue-Green/Rolling/Recreate only with dedicated plans for subsequent gates.
