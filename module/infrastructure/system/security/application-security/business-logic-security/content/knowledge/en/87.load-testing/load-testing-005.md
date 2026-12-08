# Queue Backlog Load

This lesson belongs to the **Load Testing** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on testing asynchronous processing systems when work arrives faster than processing capacity, while protecting rules on authorization, state, pricing, expiration, and business execution count.

An API that still responds quickly while queues grow does not mean the entire business flow is healthy. Jobs can sit waiting until quotes expire, permissions are revoked, or target objects change version. When workers recover, a surge of old jobs may execute together, producing invalid or duplicate effects.

The test must answer two questions at once:

- How does the system accept, bound, and drain backlog?
- During and after backlog periods, does each business operation yield a contractually valid outcome?

After this lesson, you should be able to design workloads that build controlled backlog, measure wait and recovery times, reconcile accepted operations, and uncover logic bugs masked by throughput metrics.

## 1. Which Work Is Actually Backlogged?

### 1.1. Distinguish Messages from Business Operations

One order approval operation can generate multiple messages:

```text
API receives command
  → outbox waiting to publish
  → message sent to broker
  → worker picks up and processes
  → message redelivered if acknowledgement is lost
  → outcome event sent downstream
```

A message redelivered three times can still belong to one business operation. Conversely, a batch message can contain many operations.

Therefore, measure two layers:

| Layer | Quantities to Observe |
|---|---|
| Message transport and handling | Ready, in-flight/unacknowledged, delayed retry, DLQ, delivery rate |
| Business | Unique operations accepted, pending, succeeded, rejected, expired, or unresolved |

Do not sum message counts across all queues and call that unfinished orders if a single operation can appear in multiple places.

### 1.2. Where Backlog Can Hide

- Unpublished outbox rows even when the main queue is empty.
- Messages fetched by workers but not yet finished.
- In-process buffers or executor queues.
- Retries scheduled in separate queues.
- Jobs waiting on an external system's quota.
- Messages routed to a DLQ while the business operation still has no outcome.
- Unprocessed callbacks or unreconciled states.

A main queue depth of 0 is insufficient to conclude processing has finished.

In RabbitMQ, queue length limits do not count unacknowledged messages; how other states are counted also depends on queue type. Understand your broker's exact metric semantics and configuration. [RabbitMQ: Queue Length Limit](https://www.rabbitmq.com/docs/maxlength).

### 1.3. Defining Business Backlog

Within a test scope, define:

```text
B(t) = number of durably accepted operations
       that do not yet have a final business outcome at time t
```

Quarantined error operations may still belong to the unresolved count. Moving a message to a DLQ does not complete the business operation.

An `EXPIRED` status is a valid terminal outcome only if the system recorded expiration per contract and no unauthorized side effects continue executing afterward.

## 2. Why Is Backlog a Business Logic Security Concern?

The gap between admission and execution lets many conditions change:

| At Admission | While Waiting | Risk If Worker Uses Stale Assumptions |
|---|---|---|
| Order pending approval | Order was cancelled | Executes on an invalid state |
| Quote still valid | Quote expired | Applies expired price or terms |
| Actor authorized | Permissions changed | Executes against current authorization policy |
| Version is 7 | Data moved to version 8 | Applies decision to stale data |
| Request not yet executed | Client retried or broker redelivered | Creates multiple effects |
| Quota available | Other jobs consumed remaining quota | Exceeds total limit |
| Tenant has quota | Another tenant creates heavy load | Starvation or bypassing limits to drain fast |

An optimization that drains queues faster by skipping authorization or state checks is a business failure. Likewise, dropping old messages without updating outcomes of accepted operations can silently lose work.

Key invariants:

```text
No business effects from forbidden state transitions.
No using expired data outside contract terms.
One unique operation produces no duplicate success effects.
No exceeding aggregate limits when multiple workers execute concurrently.
Every accepted operation retains a traceable status.
Load limits must not grant cross-tenant access or bypass guards.
```

## 3. Distinguish Pending Commands from Occurred Events

This step is required before defining expected outcomes.

### 3.1. A Command Is an Intent Requiring a Decision

For example, `ApproveOrder` or `RequestRefund` asks the system to execute a business action.

Workers must verify contractually required conditions at execution time, such as:

- The target object remains in a permitted state.
- The version or approval payload still matches.
- The authorization decision still applies.
- Quota remains sufficient.
- The request has not already been executed.

### 3.2. An Event Is an Already-Recorded Occurrence

For example, `OrderApproved` may represent an already-committed decision. Consumers should not arbitrarily negate historical events just because an actor's current permissions changed.

Consumers must properly handle event provenance, ordering/versioning, idempotency, and downstream effect contracts. If downstream requires a fresh authorization decision, model that decision explicitly.

Do not apply one blanket rule of "re-check all current permissions and drop message" to both commands and events. Doing so can lose valid events that already occurred.

### 3.3. Authorization Policy Must Be Explicit

A job may rely on:

- Current permissions at execution time.
- A granted delegation with explicit lifetime and scope.
- A completed decision represented as a trusted event.

The contract defines how to behave when a role is revoked or a client token expires. An expired token does not automatically mean every accepted job must cancel; nor does it mean jobs skip authorization checks.

Propagate verifiable origin context and required identifiers by design. Never treat arbitrary role or tenant fields in a payload as a trusted principal.

## 4. Load Model and Backlog Drain Capacity

### 4.1. Choose the Right Units

In a simple model:

```text
λ = unique operations durably accepted per second
μ = operations reaching a terminal outcome per second
B = operations without a terminal outcome
```

If rates stay roughly constant over an interval:

```text
B(t + Δt) ≈ max(0, B(t) + (λ - μ) × Δt)
```

This is an aggregate work approximation. It does not capture ordering, priorities, retries, batching, or heterogeneous job costs.

Also separate `μ_success`, `μ_rejected`, and `μ_expired`. A system that empties queues by expiring every job does not meet the same objective as one completing valid business work.

### 4.2. Estimation Example

Suppose initial backlog is zero:

```text
Overload phase:
  λ = 400 operations/sec
  μ = 240 operations/sec
  duration = 60 seconds

Approximate backlog growth:
  (400 - 240) × 60 = 9,600 operations
```

When new load drops to 80 operations/sec, if processing capacity remains 240:

```text
Net drain rate:
  240 - 80 = 160 operations/sec

Estimated drain time:
  9,600 / 160 = 60 seconds
```

If new work stops completely:

```text
9,600 / 240 = 40 seconds
```

These figures hold only assuming steady capacity without rising retries or new bottlenecks. Compare them against actual observations.

### 4.3. Backlog Divided by Throughput Is Not p95

Under near-FIFO conditions, uniform job cost, and steady capacity, `B/μ` gives a rough estimate of drain time for work ahead of a position.

It does not automatically give mean, p95, or p99 wait times for every job. Prefetch, priorities, multiple consumers, and heterogeneous job costs can make individual job experiences differ sharply.

If applying Little's law `L = λW`, preserve identical measurement boundaries and valid steady-state averages. Do not plug instantaneous queue depth during backlog buildup into that formula to deduce p95.

### 4.4. Do Not Assume Linear Throughput Scaling with Worker Count

Approximating `worker count / average processing time` helps only when workers run independently without shared bottlenecks.

Adding workers can increase:

- Lock contention or version conflicts.
- Connection pool utilization.
- Provider rate limiting.
- Retries and timeouts.
- CPU, memory, or I/O pressure.

Measure unique completed business outcomes per second rather than counting how many times workers started processing.

## 5. Metrics to Collect

### 5.1. Three Latency Categories

```text
admission_latency = responseAt - requestAt
queue_wait        = processingStartedAt - acceptedAt
processing_time   = terminalAt - processingStartedAt
end_to_end        = terminalAt - acceptedAt
```

With multiple attempts, record both per-attempt and full-lifecycle durations. A single attempt's `processing_time` excludes overall retry elapsed time.

Timestamps across machines require clock-skew handling. Whenever possible, measure intervals from the same clock source or document skew bounds and synchronization.

### 5.2. Minimal Dashboard

| Group | Metrics |
|---|---|
| Admission | Offered rate, actual requests sent, durably accepted, explicit rejections, unknown outcomes |
| Queue | Ready, in-flight/unacknowledged, waiting retry, DLQ, oldest job age |
| Worker | Active workers, processing duration, timeouts, errors by type, attempt counts |
| Business | Unique successes, rejections, expirations, cancellations, unresolved |
| Correctness | Duplicate effects, invalid states, wrong tenant, stale-version executions |
| Dependencies | DB/pool usage, locks, provider latency, quota, integration errors |
| Fairness | Latency and outcomes by tenant or load group |
| Recovery | Backlog drain rate, drain time, remaining work post-load |

Do not turn every operation ID into a high-cardinality metric label. Use aggregate metrics to monitor load, while detailed IDs live in traces, logs, or test-scoped reconciliation tables.

### 5.3. Measure Job Age from the Right Point

A redelivered retry may have a recent enqueue timestamp yet represent a very old operation. Therefore track:

```text
operationAcceptedAt
attemptEnqueuedAt
attemptStartedAt
terminalAt
```

Measure operation age from initial admission, not only from the latest attempt's message timestamp. Otherwise, retries can make dashboards appear artificially "young."

## 6. Backlog-Inducing Scenario Matrix

| Scenario | How Backlog Is Created | What to Verify |
|---|---|---|
| Baseline | Load below steady-state capacity | Contract correctness and baseline numbers |
| Step overload | Bounded arrival-rate increase | Backpressure, job age, and protected data |
| Consumer pause/resume | Pause workers then resume | Stale jobs, post-resume burst, drain time |
| Slow downstream | Increase sandbox/fake latency or limits | Retries, pools, timeouts, duplicate effects |
| Worker crash | Stop worker after a chosen boundary | Redelivery, idempotency, in-flight states |
| Poison jobs | Controlled permanent-error group | No infinite retries, traceable DLQ |
| Multi-tenant | One high-load tenant, others low-load | No scope leaks or starvation of small groups |
| Hot object | Many jobs targeting the same object | Versioning, ordering, aggregate limits |
| Redrive | Reprocess quarantined work per procedure | Re-check conditions and create no duplicate effects |

Do not mix all faults on the first run. Run baseline first, then vary one factor at a time to pinpoint bottlenecks and violation classes.

Independent-object workloads measure capacity differently from same-order contention workloads. Include both when contention risk exists, and report their results separately.

## 7. Verifying Data and Authorization Changes While Jobs Wait

### 7.1. Partition Groups with Explicit Expected Outcomes

For example, with an approval command:

- Group A: permissions, version, and payload remain valid.
- Group B: order cancelled before the worker is allowed to proceed.
- Group C: version changed and the stale decision no longer applies.
- Group D: quote expired per policy at execution time.
- Group E: actor lost permissions under a contract requiring current permissions.
- Group F: same operation redelivered multiple times.

Use barriers or coordination hooks in the test environment to ensure conditions changed before the corresponding group executes. Do not rely purely on timing luck.

### 7.2. Outcomes to Verify

```text
Valid group:
  completes exactly once per contract

Cancelled / invalidated group:
  explicit rejection, expiration, or cancellation recorded
  no unauthorized state transition or success effect

Redelivered group:
  no additional success effect
  still traceable to the same operation
```

If the contract permits executing under a previously granted delegation, expected outcomes must reflect that delegation's scope and lifetime. Do not use tests to enforce a different policy than the product's.

### 7.3. Never Build a Fast Path That Skips Guards

During backlog phases, verify workers still consult required data sources and guards. Optimizations like permission caching, batching, query reduction, or scaling workers must preserve decision correctness.

Observe rejection counts by group and actual post-processing states. Measuring only guard-function invocation counts does not prove guards checked fresh authoritative data.

## 8. Retries, Acknowledgements, and Prefetch

### 8.1. Ack Is Not Proof of Correct Business Execution

An acknowledged message means the broker can end delivery responsibility under its protocol. It does not prove the order was approved by an authorized user or that a refund was not duplicated.

In flows using application transactions, decide explicitly when to ack: business outcomes or durable continuation records must be persisted by design.

If a worker commits then crashes before acking, the message may be redelivered. If it acks before persisting required data, subsequent errors can lose work.

### 8.2. Redelivery Must Be Part of the Workload

RabbitMQ can requeue unacknowledged deliveries when a consumer disconnects. Documentation also notes that tight requeue/redelivery loops can consume significant resources; consumers must handle redelivered messages safely. [RabbitMQ: Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

Test at least:

```text
Commit outcome → drop connection before ack → redeliver
Receive message → fail before commit → redeliver
Redeliver same operation on a different worker
```

Expect continuation or returning the existing outcome per contract, never creating a new success effect.

### 8.3. Prefetch Can Shift Backlog into Consumers

Prefetch caps unacknowledged deliveries per configured scope. Raising prefetch can shrink the ready queue while plenty of work still sits waiting inside workers. [RabbitMQ: Channel Prefetch Setting](https://www.rabbitmq.com/docs/confirms#channel-qos-prefetch).

Therefore monitor ready alongside unacknowledged counts, worker memory, execution start times, and operation age. Do not mistake shrinking ready depth from aggressive prefetching for higher business throughput.

Tune configuration by measuring real job types. High prefetch does not guarantee more completed business operations when workers wait on the same DB pool or provider quota.

### 8.4. Classify Errors for Proper Retries

| Error Type | Illustrative Behavior |
|---|---|
| Transient connectivity | Retry with backoff and budget |
| Business expiration | Record expired outcome; do not retry like network error |
| Unauthorized or invalid state | Reject per contract |
| Unprocessable data | Quarantine with reason and operation link |
| Undetermined provider outcome | Reconcile/retry with proper deduplication identifier |

Retries need attempt caps, intervals, and terminal handling policy. If a permanent error requeues continuously, delivery rates can soar while zero additional operations complete.

## 9. Designing an Open Load Generator with k6

### 9.1. Why Is Arrival Rate Needed?

In models keeping only a fixed number of synchronous clients, slower responses automatically reduce new requests per second. That often fails to create enough pressure to evaluate backlog behavior.

k6's `constant-arrival-rate` executor starts iterations at a target rate independently of response times, within available VUs. One iteration may make multiple requests; know exactly how many requests the script sends. [Grafana k6: Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/).

### 9.2. Assumptions of the Illustrative Script

- Runs strictly against a provisioned test environment.
- Fixtures hold independent pending orders, all at version 7.
- The token's actor is authorized to request approval for those orders.
- Illustrative async endpoint is `POST /orders/{id}/approval-requests`.
- Environment contract returns 202 with an operation ID; 429 rejects before durable acceptance.
- Timeouts or gateway errors count as undetermined outcomes needing reconciliation by client operation ID.
- Each iteration sends one request without automatic retries.
- The script measures admission only; a separate observer tracks workers and business outcomes.

Endpoint names, headers, and fields are illustrative designs; replace them with the real contract.

```javascript
import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const acceptedResponses = new Counter('accepted_responses');
const backpressureResponses = new Counter('backpressure_responses');
const uncertainResponses = new Counter('uncertain_responses');
const unexpectedResponses = new Counter('unexpected_responses');

const baseUrl = (__ENV.BASE_URL || '').replace(/\/$/, '');
const runId = __ENV.RUN_ID;
const token = __ENV.TEST_TOKEN;
const rate = Number(__ENV.RATE || 120);

if (!baseUrl || !runId || !token) {
  throw new Error('BASE_URL, RUN_ID and TEST_TOKEN are required');
}
if (!Number.isInteger(rate) || rate <= 0) {
  throw new Error('RATE must be a positive integer');
}

export const options = {
  scenarios: {
    backlog_admission: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration: '60s',
      preAllocatedVUs: 40,
      maxVUs: 120,
      gracefulStop: '10s',
    },
  },
  thresholds: {
    dropped_iterations: ['count==0'],
    unexpected_responses: ['count==0'],
    uncertain_responses: ['count==0'],
    http_req_duration: ['p(95)<300'],
    checks: ['rate==1'],
  },
};

export default function () {
  const index = exec.scenario.iterationInTest;
  const orderId = runId + '-order-' + index;
  const clientOperationId = runId + ':approve:' + index;

  const response = http.post(
    baseUrl + '/orders/' + encodeURIComponent(orderId)
      + '/approval-requests',
    JSON.stringify({
      clientOperationId,
      expectedVersion: 7,
    }),
    {
      headers: {
        Authorization: 'Bearer ' + token,
        'Content-Type': 'application/json',
        'Idempotency-Key': clientOperationId,
        'X-Test-Run-Id': runId,
      },
      tags: {
        name: 'POST /orders/:id/approval-requests',
        phase: 'backlog_admission',
      },
      timeout: '5s',
    }
  );

  let operationId;
  if (response.status === 202) {
    try {
      operationId = response.json('operationId');
    } catch (_) {
      operationId = undefined;
    }
  }

  const accepted = response.status === 202
    && typeof operationId === 'string'
    && operationId.length > 0;
  const backpressured = response.status === 429;
  const uncertain = response.status === 0
    || response.status === 502
    || response.status === 503
    || response.status === 504
    || (response.status === 202 && !accepted);

  if (accepted) {
    acceptedResponses.add(1);
  } else if (backpressured) {
    backpressureResponses.add(1);
  } else if (uncertain) {
    uncertainResponses.add(1);
  } else {
    unexpectedResponses.add(1);
  }

  check(response, {
    'admission outcome is explicit': () => accepted || backpressured,
  });
}
```

### 9.3. Interpreting Script Results Accurately

- `http_req_duration` measures admission request time, not end-to-end job time.
- `accepted_responses` counts valid HTTP acceptances, not completed unique operations.
- 429 is backpressure per the illustrative contract; still reconcile that no work was accepted contrary to the rejection.
- Timeouts or 503s may happen after the system accepted the work. Never resend with a new operation ID.
- Test headers aid correlation only; they do not replace authentication or authorization.
- Fixtures must have enough objects for the index space used. Do not modulo onto a small set if measuring independent orders.

`iterationInTest` is scenario-scoped; with multiple scenarios, include scenario name in keys. Distributed runs can leave gaps in indices, so fixture allocation must tolerate non-contiguous local sequences. [Grafana k6: Execution Context](https://grafana.com/docs/k6/latest/javascript-api/k6-execution/).

### 9.4. Generator Thresholds Are Not Overall Pass Criteria

The script accepts both `202` and `429` to represent the admission contract. If the system returns `429` for every request, response checks can pass while creating zero backlog.

The overall test must still require minimum durable acceptance volume, target backlog depth/age, and valid business outcomes. Durations and VU counts in the script are examples only.

In k6, `dropped_iterations` can indicate insufficient VUs or slow iterations keeping the generator from sustaining the target rate. When this rises, actual sent load differs from planned load and must be reported. [Grafana k6: Dropped Iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

Do not add `sleep` at the end of iterations to throttle this executor. To measure ramp-down and drain phases, orchestrate separate phases or runs and keep observers running after the generator stops.

## 10. Per-Operation Reconciliation After Drain

### 10.1. Do Not Reconcile Aggregate Counts Alone

Within a test run, require:

```text
Set of durably accepted operations
  = set of operations with traceable status
```

With mutually exclusive states at a snapshot:

```text
N_accepted_unique
  = N_succeeded
  + N_rejected
  + N_expired
  + N_cancelled
  + N_unresolved
```

`N_unresolved` covers operations waiting, running, waiting for retry, or quarantined without resolution. Never replace it by naively summing queue depths.

At the contractual drain boundary, verify `N_unresolved` reaches the allowed bound—usually 0 in scenarios not intentionally leaving quarantined work.

Client-side timeouts can leave operations whose admission is unknown. Reconcile that group by client operation ID/key before concluding lost work or sending new requests.

### 10.2. Oracles Need Per-Group Expected Outcomes

Checking only that "every job reached a terminal state" is insufficient. If every valid job expired, queues can still drain empty and counts still balance.

Define separate expected outcomes for valid, cancelled, stale-version, expired, and replay groups. Compare outcomes, protected data, and resulting side effects.

### 10.3. Java Oracle Example

This snippet uses Java 17+ and JUnit Jupiter. It is an illustrative utility for an **approval command** where a successful operation produces exactly one durable approval effect. It does not run a broker or generate load itself.

```java
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

final class BacklogOutcomeAssertions {
    enum Status {
        PENDING, RUNNING, RETRY_WAIT, QUARANTINED,
        SUCCEEDED, REJECTED, EXPIRED, CANCELLED
    }

    record Expected(
            String tenantId,
            Status status,
            long approvalEffects) {}

    record Observed(
            String tenantId,
            Status status,
            long approvalEffects) {}

    private static final Set<Status> TERMINAL = Set.of(
            Status.SUCCEEDED,
            Status.REJECTED,
            Status.EXPIRED,
            Status.CANCELLED);

    static void verifyAfterDrain(
            Map<String, Expected> acceptedOperations,
            Map<String, Observed> observedOperations) {
        assertEquals(
                acceptedOperations.keySet(),
                observedOperations.keySet(),
                "Every accepted operation must remain traceable");

        acceptedOperations.forEach((operationId, expected) -> {
            Observed actual = observedOperations.get(operationId);

            assertNotNull(actual, operationId);
            assertTrue(
                    TERMINAL.contains(expected.status()),
                    "Expected outcome must be terminal: " + operationId);

            assertAll(
                    operationId,
                    () -> assertEquals(
                            expected.tenantId(), actual.tenantId()),
                    () -> assertEquals(
                            expected.status(), actual.status()),
                    () -> assertEquals(
                            expected.approvalEffects(),
                            actual.approvalEffects()),
                    () -> assertTrue(
                            actual.approvalEffects() >= 0
                                    && actual.approvalEffects() <= 1));
        });
    }
}
```

Build the maps from unique accepted operations filtered accurately to the test run. When building maps from queries, never silently overwrite duplicate keys and hide evidence. `approvalEffects` must come from a source capable of detecting duplicate effects.

Expected outcomes are derived from the contract and test-group conditions, never copied from the SUT's observed statuses. This utility does not yet check monetary totals, versions, or event provenance; add those fields if within scope.

## 11. Backpressure, Queue Limits, and the Truth About Durable Acceptance

### 11.1. State the Point of Responsibility Explicitly

One contract may stipulate the API returns `202` only after durably persisting the operation and outbox record. Another may rely on broker publisher confirms.

Verify the exact design:

- What has been persisted when the client receives `202`?
- If the broker has not received it or publishing fails, what state is the operation in?
- Can workers recover work from durable storage?
- Which identifier does the client use to query outcomes?
- How does a retry after an undetermined response link back to the same operation?

An HTTP `202` code does not create durability by itself. Guarantees come from the tested implementation and contract.

### 11.2. Full Queues Must Not Silently Drop Work

A broker may be configured to reject publishes, drop messages, or dead-letter when hitting limits. Different policies yield different results.

Tests must confirm:

```text
If work was not accepted:
  client receives an explicit contractual rejection

If work was accepted:
  a traceable record and processing/recovery path exist
  it does not vanish simply because a queue hit its limit
```

Queue depth dropping due to message eviction is not business throughput. Messages entering a DLQ are not successes either.

### 11.3. Limits by Tenant and Load Source

A high-volume tenant must not let actors bypass authorization or consume another tenant's quota. If the design promises fairness, separately measure latency and acceptance rates of low-volume groups.

Ingress rate limits, queue bounds, and downstream quotas protect different boundaries. Never assume one alone protects the entire pipeline.

## 12. Idempotency Must Cover Wait Times and Recovery Windows

A long-waiting job may be redelivered after:

- Client timeouts.
- Worker crashes.
- Broker redeliveries.
- Delayed retries.
- DLQ redrives.
- System recovery after an outage.

If deduplication records expire while the same operation can still be redelivered, duplicate effects can occur. Designs must define retention windows, durable business constraints, and handling for overly stale operations.

Do not pick an arbitrary TTL and assume it covers every recovery schedule. Check the relationship among:

```text
maximum expected backlog duration
+ retry/redelivery window
+ redrive or recovery window
+ result retention policy and business constraints
```

These are design inputs, not a mandatory additive formula across every system.

New keys must still obey object invariants. Key-based idempotency does not replace protections like "an order can be validly approved only once" or "total refunds never exceed captured amount."

## 13. Execution Plan with Explicit Phases

An illustrative plan:

| Phase | Load and Conditions | Objective |
|---|---|---|
| Preparation | Clean fixtures, active observers, baseline dependencies | Verify telemetry sources and permissions |
| Baseline | Load below measured capacity | Verify valid flow and baseline latency |
| Build backlog | Raise load or temporarily scale down consumers within bounds | Reach target job count/age |
| Mutate conditions | Cancel, bump version, or expire selected groups | Test execution-time decisions |
| Recovery | Restore consumers/dependencies, lower new load | Measure drain rate and burst behavior |
| Drain | Stop or hold defined low load | Observe until conclusion boundary |
| Reconcile | Compare operation sets, states, and effects | Catch lost work, duplicates, and wrong outcomes |

Numbers like 400 operations/sec or 9,600 backlog in this lesson are illustrative. Start from known environment limits and ramp controllably.

Set abort thresholds on resources, job age, unresolved work, or business violations. When aborting early, keep observers running to see where accepted work goes rather than shutting down generators and ignoring backlog.

Never clean up queues, outbox, or ledgers before reconciliation. If test work must be cancelled, do so through explicit stateful mechanisms and verify no unintended late effects occur.

## 14. Pass/Fail Criteria Should Have Two Groups

### 14.1. Performance and Recovery

Illustrative internal criteria for a concrete environment:

- Generator achieved the defined offered rate or clearly reported unsent load.
- Admission achieved minimum phase acceptance targets.
- Backlog depth and job age stayed within agreed bounds.
- Valid-group end-to-end latency met SLOs.
- Backlog drained within the defined recovery window.
- Low-load tenants met separate targets if fairness is contracted.

### 14.2. Business Correctness

- Zero success effects violating authorization, state rules, or stale-data rules.
- Zero duplicate effects per operation or business rule.
- Zero aggregate quota overruns under multi-worker concurrency.
- Zero loss of traceability for accepted operations.
- Valid groups were not mostly converted to rejections to flatter throughput.
- Expired, cancelled, or quarantined jobs have clear outcomes and ownership.
- Retries/redrives never take paths bypassing controls.

A test fails correctness even if API p95 is tiny or queues empty fast. Conversely, intact correctness with drain times exceeding targets remains a distinct issue to report separately.

## 15. Interpreting Misleading Signals

| Observation | Possibility to Check |
|---|---|
| Ready drops sharply while unack rises | Work moved into consumers; not necessarily faster processing |
| High ack rate, low business success | Mass rejections/expirations or acking at the wrong point |
| Delivery rate rises while backlog stays flat | Requeue/redelivery loop |
| Main queue empty, operations still pending | Outbox, retries, DLQ, or abandoned states |
| Throughput rises with more workers while version errors spike | Contention or hot objects |
| API stays fast while end-to-end grows | Backlog hidden behind the admission layer |
| All jobs reach terminal states while success rate falls | Mass expirations or rejections |
| Backlog grows with no new incoming requests | Retries, fan-out, or internally spawned work |
| Sequential idempotency tests pass, crash tests duplicate effects | Gap between commit, external call, and ack |
| Only high-volume tenant achieves throughput | Starvation or improper resource allocation |

Never pick a single root cause from one chart. Correlate timelines, job classes, and reconciliation records to confirm what actually happened.

## 16. Results Report Template

A report may include:

```text
Scope:
  Commands/business flows, broker, workers, database, and related dependencies

Configuration:
  Worker count, prefetch, pools, queue limits, retry and expiration policies

Workload:
  Offered rate, actual sent load, unique operations, tenant mix, and hot objects

Timeline:
  Timestamps of load ramp, backlog buildup, condition changes, and recovery

Performance:
  Admission latency, queue wait, end-to-end, job age, and drain time

Reconciliation:
  Accepted unique = succeeded + rejected + expired + cancelled + unresolved

Correctness:
  Duplicate effects, invalid states, unauthorized actions, stale versions, limit overruns

Evidence:
  Operation IDs/correlations, snapshots, provider/ledger records if in scope

Limitations:
  Mocked/faked parts, undetermined outcomes, early-stopped phases, untested paths
```

Align metrics and outcomes to the exact same time window. If unresolved operations remain, never report "fully drained" merely because the main queue has zero messages.

## 17. Hands-On Exercises

### Exercise 1: Compute Backlog and Recovery Time

With an admission rate of 300 operations/sec and completion rate of 180 operations/sec over 90 seconds, estimate the accumulated backlog.

Then lower admission to 60 operations/sec. Calculate drain time under the simple model and list three conditions that could make real measurements diverge from the prediction.

### Exercise 2: Quote Expiring While Queued

A command group requires a quote valid at execution time. Build enough backlog that part of the quotes expire.

Define expected-outcome groups, metrics to measure, and how to prove workers never used expired prices. Explain what changes if the message is an event representing an already-committed decision.

### Exercise 3: Crash After Commit Before Ack

Stop a worker after persisting the outcome but before acking. Allow redelivery and specify the evidence needed to prove no second success effect occurred.

Distinguish what an in-memory fake proves from what requires a real broker/database.

### Exercise 4: Cross-Tenant Fairness

Tenant A generates most of the traffic while tenant B sends light valid requests. Propose latency/outcome goals for B and ways to preserve tenant isolation end-to-end.

Do not report only combined throughput across both tenants.

### Exercise 5: Empty Queue Yet Incomplete

After recovery, the main queue is at 0 while pending operations and DLQ messages remain. Design a reconciliation check identifying which work remains unresolved.

Explain why marking every DLQ item as "succeeded" is not a valid way to pass the test.

## 18. Self-Check Criteria

- [ ] Distinguished message backlog from business-operation backlog.
- [ ] Metrics cover outbox, in-flight, retries, and related quarantined work.
- [ ] Reported offered rate, actual sent load, and durable acceptances.
- [ ] Measured queue wait and end-to-end time, not API latency alone.
- [ ] Included baseline, backlog-building, and recovery/drain phases.
- [ ] Expected outcomes accurately reflect commands vs. events and authorization policy.
- [ ] Tested mutated data, expirations, cancellations, and stale versions.
- [ ] Redeliveries, retries, and crashes produce no duplicate effects.
- [ ] Reconciled per operation, not solely aggregate message counts.
- [ ] Correctness and performance have separate gates and are both evaluated.
- [ ] Inconclusive cases and environment limitations are documented explicitly.

Queue backlog load proves its worth when the system preserves business contracts throughout waiting and recovery. A fast-emptying queue is only one signal; the true goal is that every accepted operation completes or terminates per policy, remains traceable, and creates zero unauthorized effects.
