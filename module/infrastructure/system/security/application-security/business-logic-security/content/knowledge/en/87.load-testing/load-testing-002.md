# Concurrent Payment Load

## 1. Objective: Correct Payments When Multiple Requests Arrive Together

**Concurrent payment load** is payment load testing when multiple requests execute concurrently. In the **Load Testing** chapter of the business logic security module, the question is not only how many requests per second the system handles, but also whether business rules continue to hold under contention, timeouts, and retries.

Bugs to uncover include:

- Two requests both seeing an unpaid order and both creating a capture.
- A retry after timeout being interpreted as a new transaction.
- Payment details differing from the approved amount or payee.
- Contention causing spending beyond balance, exceeding limits, or incomplete ledger postings.
- A fast path under load bypassing object-level or tenant-level authorization.
- The API responding fast while queues grow indefinitely, or accepted work failing to complete.

A system returning few HTTP errors can still double-charge. Conversely, many conflict responses can be proper protective behavior when multiple requests try to pay the same order.

This lesson explains how to build workloads, observe monetary outcomes, use k6 examples, and run post-load reconciliation. Configured numbers illustrate test design and are not measurements of the current system.

## 2. Define the Payment Contract Before Ramping Load

Consider a multi-tenant system where each order requires approval before payment. Sample contract:

1. The actor must be authorized to pay the specific order in the proper tenant.
2. Amount, currency, and payee must match the approved details.
3. Each order has at most one successful capture.
4. Retrying the same operation creates no new capture effect.
5. A different key does not allow re-capturing an already-paid order.
6. Order state, payment operation, ledger, and command-dispatch intent must coordinate properly through transactions.
7. When external outcomes are unclear due to timeouts, the system preserves reconcilability rather than arbitrarily assuming no capture occurred.
8. Overload may cause the system to reject admission per contract, but must not break monetary or authorization controls.

Simplified model:

```mermaid
stateDiagram-v2
    [*] --> APPROVED
    APPROVED --> PAYMENT_PENDING: Claim valid operation
    PAYMENT_PENDING --> PAID: Confirm capture
    PAYMENT_PENDING --> RECONCILING: Outcome unknown
    RECONCILING --> PAID: Capture found
    RECONCILING --> FAILED: Confirm terminal failure
    PAYMENT_PENDING --> FAILED: Terminal failure
```

The diagram starts at an approved order to focus on payment load. Testing approval bypass must still exist in a separate security workload.

A product may allow creating a new attempt after a terminal failure. In that case, define the boundary between an **attempt** and an **order's payment obligation**: there may be multiple failed attempts, but never two successful captures violating the contract.

## 3. Distinguish Requests, Operations, and Captures

These three counters are not equivalent:

| Object | Meaning | On Retry |
| --- | --- | --- |
| HTTP request | One client request transmission | May increment many times |
| Payment operation | Business operation recorded by the system | Retry may look up the existing operation |
| Successful capture | Monetary effect that occurred at the provider | Must not be duplicated by retries |

Suppose 100 requests try to pay one order concurrently. The right outcome may be one operation, one capture, and 99 responses indicating in-progress or returning the existing result.

Do not treat 100 `200` or `202` responses as "100 successful payments." Count operations and captures by business identity.

Idempotency keys also have a scope: they may be scoped by tenant, principal, and operation type depending on the contract. An identical key string across two tenants does not automatically mean the same payment.

The following rules must be tested separately:

- Same key, same payload: do not repeat effects.
- Same key, meaningfully different payload: do not mis-execute or reuse the wrong result.
- Different key, same order: still enforce at most one successful capture.
- Different orders, distinct valid intents: do not conflate them merely because they share an amount.

## 4. Invariants and Pass Criteria

### 4.1. Business Invariants

| ID | Condition | Evidence Source |
| --- | --- | --- |
| C1 | At most one successful capture per order | Independent capture ledger of simulated provider |
| C2 | Amount, currency, and recipient match approved details | Approval snapshot, operation, and capture |
| C3 | Actor and tenant are authorized | Principal, object, and authorization decision |
| C4 | No multiple debits or ledger postings for the same effect | Ledger and transaction identity |
| C5 | No spending beyond balance or aggregate limit | Balance, holds/reservations, and limits |
| C6 | Retries or message redeliveries create no duplicate effects | Operation, key, outbox, and consumer |
| C7 | Order and related records are not inconsistent upon convergence | State, ledger, and external outcome |
| C8 | Accepted work can be traced and recovered | Operation, backlog, and reconciliation state |

Do not allow "a small rate of double-charging" as a routine error budget. A confirmed monetary violation is a correctness failure of the test case.

### 4.2. Performance and Completion Metrics

Specify separately:

- HTTP admission latency percentiles.
- Time from valid admission to final business outcome.
- Creation rate of **valid new operations**.
- Completion rate of **unique captures**.
- Contractual rejection rates, timeouts, and infrastructure errors.
- Queue depth, oldest job age, and post-load drain time.
- Resource utilization of application, database, workers, and load generator.

A threshold like "admission p95 under 500 ms" is meaningful only when tied to a specific workload, environment, data, and provider configuration. Do not apply it as a universal benchmark.

Low overall response latency can be skewed by duplicate requests rejected very quickly. Separate new admissions, replays, conflicts, and overload rejections.

## 5. Designing Distinct Workloads

### 5.1. Many Independent Orders

Each iteration pays a fresh eligible order. The goal is to measure real work capacity when per-order contention is low.

If already-paid orders from a prior run are reused, most requests may merely look up cached results. High RPS then does not reflect new-payment capacity.

### 5.2. Same Order, Same Key

Multiple requests use the same order ID, same key, and same payload. The goal is to test idempotency coordination while the first operation is still in flight.

Measure both duplicate wait times and final effect counts. Do not test only after the first capture finishes, because cached replay paths can be easier than initial contention paths.

### 5.3. Same Order, Multiple Keys

Multiple requests target the same order with different keys. This workload tests order-level business constraints beyond key-based result storage.

An idempotency store that works per key can still permit two captures if each key creates an uncoordinated independent operation.

### 5.4. Multiple Orders Sharing a Funding Source or Limit

Each order individually may be valid, yet their combined effect exceeds wallet balance, daily limit, or shared budget.

For example, two orders each debiting 60,000 VND from a wallet with 100,000 VND. Non-negative limits and safe holds must be preserved; checking only "one capture per order" is insufficient.

### 5.5. Mixed Load and Security Variants

Once individual groups are understood, mix them according to a well-documented distribution:

| Group | Illustrative Share | Objective |
| --- | ---: | --- |
| New valid orders | 70% | Real payment processing |
| Same-key retries | 15% | Idempotency path |
| Multiple keys on same order | 10% | Anti-double-capture constraint |
| Unauthorized or ineligible requests | 5% | Business controls under load |

These shares are not a default distribution. Separate outcomes of intentionally invalid requests from failure rates of valid payments.

Using only one hot order may measure lock waiting or conflict responses. Using only independent orders may never trigger the contention bugs you need to find.

## 6. Choosing a Load Model and Reporting Actual Achieved Load

A **closed model** maintains a set of virtual users; each VU starts the next iteration when its previous one finishes. When responses slow down, send rate drops automatically.

An **open model** schedules iterations by arrival rate, relatively independent of previous iteration completion time. It fits when testing the system against a specific arrival rate. See [Grafana k6 — Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

Distinguish:

```text
scheduled iteration
    -> actually started iteration
    -> HTTP request sent
    -> new operation accepted
    -> unique capture completed
```

One iteration may send one or multiple requests. Iteration arrival rate does not automatically equal RPS if an iteration also logs in, polls, or retries.

For relatively steady systems, you can approximate concurrency via `L = lambda * W`, provided you use the same measurement boundary. Do not mix HTTP admission rate with worker completion time and call the result the required HTTP connection count.

Record both configured and actual achieved load. If the generator lacks VUs, exhausts CPU, or hits network limits, a pretty latency chart may just show it failed to generate enough load.

In k6, `dropped_iterations` reflects iterations that failed to start due to executor limits, such as insufficient VUs for arrival-rate or duration expiry for finite iterations. Read it alongside configuration and system state. See [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

## 7. Preparing Data and a Reconcilable Environment

### 7.1. Pre-Load Data

Each order in the valid workload needs:

- Tenant and actor with genuine authorization on the order.
- Approval matching the exact payload version and still valid at the policy decision point.
- Amount, currency, payee, and test payment method.
- Unpaid status, with no unexpected in-flight operations.
- Run-scoped IDs and mappings to expected requests.

Create state through application flows or fixtures preserving all business relationships. Simply setting `status = APPROVED` directly in the database can bypass the very data payment controls rely on.

Use separate order sets for warm-up and primary measurement. If warm-up already paid the measurement orders, main results may show only replays or conflicts.

The fixture manifest is also the expected ledger: which orders should be captured, which should intentionally be rejected, what amounts are permitted, and which requests belong to the same payment intent.

### 7.2. Environment

Keep real components that protect invariants: authentication, authorization, approval policy, transactions, database, constraints, idempotency store, and in-scope workers.

Use the same database engine as deployment for locking and contention conclusions. Record connection pool settings, application instance count, workers, caches, and key storage locations.

A single-instance test can miss bugs caused by per-process in-memory locks. If deployed across multiple instances, run campaigns reflecting request routing across them.

The simulated provider should record:

- Request receipt counts.
- Operation or idempotency identifiers sent by the application.
- Actually accepted captures.
- Amount, currency, merchant, and payee.
- Cases captured with lost responses.
- Duplicate, delayed, or out-of-order callbacks.

A mock that always succeeds instantaneously can finish the first operation too fast, shrinking the contention window and masking retry behavior.

### 7.3. Data Allocation

For independent-order workloads, each iteration must receive a fresh planned order. Do not apply modulo over a small list and inadvertently turn a new-payment capacity test into a replay test.

For contention workloads, repeating order IDs is intentional; keys are kept or rotated by group. Describe the timing distribution too: do requests targeting the same order actually overlap while pending, or arrive only after completion?

A pre-generated manifest enables reconciling expected work. For long arrival-rate runs, provision enough data or a fixture allocation mechanism that does not change workload type when the list runs out.

## 8. k6 Example: Concurrent Finite Request Set

The example below uses `shared-iterations`: a set of iterations is shared across VUs, each taking one data row. It fits finite campaigns with an explicit manifest; it does not maintain a fixed RPS.

Per k6 documentation, `scenario.iterationInTest` selects a unique data row within a single scenario; with multiple scenarios, partition data appropriately. See [Grafana k6 — Data parameterization](https://grafana.com/docs/k6/latest/examples/data-parameterization/).

### 8.1. Illustrative Data

The example data file is an array. The three rows below intentionally target the same order:

```json
[
  {
    "orderId": "order-101",
    "actor": "alice-a",
    "paymentMethodRef": "method-test-ok",
    "idempotencyKey": "run-01-order-101-pay",
    "profile": "same_key"
  },
  {
    "orderId": "order-101",
    "actor": "alice-a",
    "paymentMethodRef": "method-test-ok",
    "idempotencyKey": "run-01-order-101-pay",
    "profile": "same_key"
  },
  {
    "orderId": "order-101",
    "actor": "alice-a",
    "paymentMethodRef": "method-test-ok",
    "idempotencyKey": "run-01-order-101-pay-alt",
    "profile": "different_key"
  }
]
```

This is a minimal structure for readability. Independent workloads need many distinct order IDs; contention workloads need repetition counts and schedules suited to the goal.

Tokens are mapped from actor labels via the `TEST_TOKENS_JSON` environment variable rather than stored in shared data manifests. Tokens must be valid for the test environment and remain valid through the measurement window. If the test refreshes tokens, factor that traffic into the plan.

### 8.2. Assumed API Contract of the Script

Illustrative assumptions:

| HTTP | JSON Code | Meaning |
| --- | --- | --- |
| 202 | `PAYMENT_ACCEPTED` | Operation accepted |
| 200 | `EXISTING_OPERATION` | Existing operation returned |
| 409 | `PAYMENT_IN_PROGRESS` or `ORDER_ALREADY_PAID` | Protected against duplicate operation |
| 429 | `RATE_LIMITED` | Rejected per rate policy |
| 503 | `OVERLOADED` | Shed per overload contract |

The first three groups return `operationId`. These endpoint names and codes are examples; adapt them to the real API.

By default the script targets normal load: 429 or 503 are unexpected. Setting `ALLOW_OVERLOAD=true` only enables classifying those two contractually permitted rejections in overload campaigns; admission and completion criteria must still be checked separately.

### 8.3. Illustrative Script

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
import { scenario } from 'k6/execution';
import { Counter, Trend } from 'k6/metrics';

const baseUrl = __ENV.BASE_URL;
const runId = __ENV.RUN_ID;
const allowOverload = __ENV.ALLOW_OVERLOAD === 'true';
const actorTokens = JSON.parse(__ENV.TEST_TOKENS_JSON || '{}');

if (!baseUrl || !runId || !__ENV.JOBS_FILE) {
  throw new Error('BASE_URL, RUN_ID and JOBS_FILE are required');
}

const jobs = new SharedArray('payment-jobs', function () {
  return JSON.parse(open(__ENV.JOBS_FILE));
});

const requestedVus = Number(__ENV.VUS || 20);
if (!jobs.length ||
    !Number.isInteger(requestedVus) ||
    requestedVus < 1) {
  throw new Error('Non-empty jobs and positive integer VUS required');
}

const allowedProfiles = new Set([
  'independent', 'same_key', 'different_key', 'shared_budget'
]);
for (let i = 0; i < jobs.length; i++) {
  const job = jobs[i];
  if (!job ||
      typeof job.orderId !== 'string' || !job.orderId ||
      typeof job.idempotencyKey !== 'string' || !job.idempotencyKey ||
      typeof job.paymentMethodRef !== 'string' || !job.paymentMethodRef ||
      !actorTokens[job.actor] ||
      !allowedProfiles.has(job.profile)) {
    throw new Error('Invalid fixture row at index ' + i);
  }
}

const replies = new Counter('payment_replies');
const unexpected = new Counter('unexpected_contract');
const transportErrors = new Counter('transport_errors');
const httpMs = new Trend('payment_http_ms', true);

export const options = {
  systemTags: [
    'status', 'method', 'name', 'scenario',
    'check', 'expected_response'
  ],
  scenarios: {
    payments: {
      executor: 'shared-iterations',
      vus: Math.min(requestedVus, jobs.length),
      iterations: jobs.length,
      maxDuration: __ENV.MAX_DURATION || '2m',
      gracefulStop: '20s'
    }
  },
  thresholds: {
    checks: ['rate==1'],
    unexpected_contract: ['count<1'],
    transport_errors: ['count<1'],
    dropped_iterations: ['count<1']
  }
};

function classify(response) {
  if (response.status === 0) return 'transport_error';

  let body;
  try {
    body = response.json();
  } catch (_) {
    return 'unexpected';
  }

  if (!body || typeof body !== 'object') return 'unexpected';
  const hasOperation =
    typeof body.operationId === 'string' &&
    body.operationId.length > 0;

  if (hasOperation && response.status === 202 &&
      body.code === 'PAYMENT_ACCEPTED') return 'accepted';

  if (hasOperation && response.status === 200 &&
      body.code === 'EXISTING_OPERATION') return 'replayed';

  if (hasOperation && response.status === 409 &&
      ['PAYMENT_IN_PROGRESS', 'ORDER_ALREADY_PAID']
        .includes(body.code)) return 'business_conflict';

  if (allowOverload && response.status === 429 &&
      body.code === 'RATE_LIMITED') return 'load_shed';

  if (allowOverload && response.status === 503 &&
      body.code === 'OVERLOADED') return 'load_shed';

  return 'unexpected';
}

export default function () {
  const index = scenario.iterationInTest;
  const job = jobs[index];
  if (!job || !actorTokens[job.actor]) {
    throw new Error('Missing job or test actor token');
  }

  const response = http.post(
    baseUrl + '/api/orders/' +
      encodeURIComponent(job.orderId) + '/pay',
    JSON.stringify({ paymentMethodRef: job.paymentMethodRef }),
    {
      headers: {
        Authorization: 'Bearer ' + actorTokens[job.actor],
        'Content-Type': 'application/json',
        'Idempotency-Key': job.idempotencyKey,
        'X-Test-Run-Id': runId,
        'X-Request-Id': runId + '-payments-' + index
      },
      tags: {
        name: 'POST /api/orders/:id/pay',
        profile: job.profile
      },
      timeout: __ENV.REQUEST_TIMEOUT || '10s'
    }
  );

  const outcome = classify(response);
  replies.add(1, { outcome: outcome, profile: job.profile });
  httpMs.add(response.timings.duration, { outcome: outcome });
  unexpected.add(outcome === 'unexpected' ? 1 : 0);
  transportErrors.add(outcome === 'transport_error' ? 1 : 0);

  check(response, {
    api_contract: () =>
      outcome !== 'unexpected' && outcome !== 'transport_error'
  });
}
```

Values of `profile` should come from a small defined set. The script normalizes the endpoint name and keeps order IDs and keys out of metric tags. Specific IDs belong in traces or controlled logs; do not create a separate time series per order.

Observability headers are not authorization evidence. Request permissions must still be enforced server-side from the principal and target object.

### 8.4. Limitations of Script Results

The script validates the admission contract; it does not prove final captures are correct. Every request could receive a conflict due to a broken fixture while all HTTP checks pass. Reconciliation must verify how many valid orders were actually processed and completed.

In k6, `http_req_failed` may count responses like 409 as HTTP failures by default. Cross-check that metric against business classification; do not simply allow all 409s or disable all failure tracking.

The example does not automatically retry on timeout. Retries can be modeled as additional rows with the same key in this campaign. A realistic retry campaign needs wait models, attempt caps, and operation lookup logic.

`shared-iterations` also does not guarantee all same-order requests hit the exact same race window. Complement it with schedule-controlled integration tests for reliably reproducing races, and use load tests to observe behavior when many conflicts happen naturally.

## 9. Measure Stage by Stage Instead of One Latency Chart

### 9.1. Timeline Milestones

```text
Client sends
    -> API decides accept or reject
    -> operation waits for worker
    -> provider processes
    -> callback or reconciliation updates outcome
    -> state and ledger converge
```

Intervals to distinguish:

| Measurement | Meaning |
| --- | --- |
| HTTP request duration | Time waiting for response across the chosen HTTP boundary |
| Admission latency | Time to accept/reject decision |
| Queue wait | Time operation waits before processing starts |
| Provider latency | Time waiting on or looking up outcome at provider |
| End-to-end completion | Time from defined start to final business outcome |
| Drain time | Time to finish remaining related work after stopping load |

Do not subtract timestamps from two machines and assume accurate latency without controlling clock skew. Use traces or measurements from time sources appropriate to the boundary being evaluated.

HTTP duration of a `202` response excludes full payment completion time. The API can be very fast while workers fall steadily behind.

### 9.2. Throughput and Denominators

Record separately:

```text
requestsSent
newUniqueOperations
existingOperationResponses
businessConflicts
loadShedResponses
unknownTransportOutcomes
uniqueSuccessfulCaptures
terminalBusinessFailures
unresolvedOperations
```

A success rate must state its denominator. "99% success" across responses does not mean 99% of valid orders were captured correctly.

For example, if the system sends 1,000 requests/s and 900 are replays, new-payment capacity is not 1,000 operations/s. Nor is 100 new operations/s the capture completion rate if workers complete only 80/s.

In a steady phase, if 100 new operations/s are admitted and 80 operations/s complete, backlog can grow by roughly 20 operations/s when no other terminal path exists. Calculations must use operations, not mix duplicate requests into arrival rates.

### 9.3. Latency and Errors

Report percentiles by outcome group alongside sample counts. A p99 over too few samples does not represent the tail well.

Timeouts must be recorded as client-side undetermined outcomes; response time truncated at the timeout limit does not reflect final operation duration. Continue reconciling those operations instead of dropping them and measuring latency only on fast requests.

Separate intentionally unauthorized or unapproved requests from valid payments. Even so, any monetary effect arising from forbidden requests is a critical correctness failure.

## 10. Post-Load Reconciliation Is Mandatory

### 10.1. Wait for In-Scope Work to Converge

After stopping request generation:

1. Record the send-phase end time and actual requests sent.
2. Allow workers, callbacks, and reconciliation to continue within a set deadline.
3. Monitor operations, outbox, and tasks related to the test order set.
4. Read consistent state and the independent capture ledger.
5. Compare against the fixture manifest and approved snapshots.

The entire system need not be idle if unrelated work exists. Accurately scope the campaign's orders and operations.

If undetermined outcomes remain at the deadline, report their count and age. You may conclude completion targets failed; do not assume they failed financially or produced no duplicate captures.

### 10.2. Detecting Duplicate Captures from the Provider Side

The SQL below illustrates querying simulator export tables and a test-scope table. This is not the schema of the current project.

```sql
WITH captures AS (
    SELECT DISTINCT
        c.tenant_id,
        c.order_id,
        c.provider_account_id,
        c.provider_charge_id
    FROM provider_capture_export c
    JOIN test_scope_order s
      ON s.tenant_id = c.tenant_id
     AND s.order_id = c.order_id
    WHERE s.run_id = :run_id
      AND c.outcome = 'SUCCEEDED'
)
SELECT tenant_id, order_id, COUNT(*) AS successful_captures
FROM captures
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1;
```

Capture identity must cover full provider scope, such as both provider account and charge ID. Do not count each callback redelivery as a new capture.

Reconcile all captures associated with the order set, not only rows carrying the run ID header. A retry or callback missing observability headers can still cause double capture.

With a fresh fixture, each order has zero captures prior to the campaign. If data reuse is unavoidable, record a baseline and separate effects before, during, and after the campaign.

Exported data must accurately link operations to captures; do not trust a self-reported order ID field without verifying relationships and integration accounts.

### 10.3. Reconciling Authorized Details

For each capture, verify:

```text
actual.amount   = approvedSnapshot.amount
actual.currency = approvedSnapshot.currency
actual.payee    = approvedSnapshot.payee
actual.tenant   = authorized tenant
```

If the provider deducts fees from net proceeds, distinguish gross customer charge from net settled amount. Do not compare gross against net and report false mismatches.

Also verify that approval data remained valid when the operation was accepted and the operation snapshot was not unintentionally altered afterward.

### 10.4. Reconciling Ledger and State

Relations to verify:

- Each real capture has the exact corresponding ledger effect.
- Callback redeliveries create no extra ledger effect.
- `PAID` orders link to confirmed matching captures.
- No order is reported unpaid while a real capture sits neglected past the convergence deadline.
- No hold/reservation is consumed or released twice.
- Bucket totals and cross-boundary flows balance per currency under the accounting model.

A ledger whose totals balance can still contain two duplicate debits and two duplicate credits. Also check business identifiers and per-account movements.

### 10.5. Reconciling Completion Capability

In fault-free workloads where the simulator always succeeds and overload rejections are disallowed, every expected valid order should have exactly one capture after convergence.

In overload workloads permitting admission rejection, separate:

- Work confirmed accepted.
- Requests rejected per contract.
- Timed-out or lost-response requests requiring resolution of true outcomes.

A timed-out request may have been accepted and captured. Do not exclude that order from reconciliation just because the client never saw `202`.

If every request received conflicts while new orders produced zero captures, the test fails completion objectives even if HTTP checks are green.

## 11. Injecting Faults Under Load

After establishing a fault-free baseline, introduce one fault type at a time to isolate root causes rather than enabling all at once.

| Scenario | Correctness Expectation | Signals to Observe |
| --- | --- | --- |
| Slow provider | Do not let later requests create unauthorized independent captures | Pending operations, lock waits, capture counts |
| Captured but response lost | Retry or reconciliation recovers outcome without charging again | Identifiers sent to provider and charge IDs |
| API commits then loses response | Client retry links to existing operation | Request ID, key, and operation |
| Worker crashes after sending command | Task redelivery does not duplicate effect | Outbox, send counts, capture ledger |
| Idempotency cache slow or down | Fallback or rejection still protects invariants | Cache errors, operations, data constraints |
| Distributed lock TTL expires while operation runs | No second actor creates duplicate effect | Lock lifecycle and capture uniqueness |
| Read replica lag | Final decision does not rely on stale reads allowing double capture | Read source, claim, and write state |
| Provider rate-limits | Controlled retries without unrecoverable backlog growth | Retry rate and job age |
| Multi-instance execution | Controls do not rely on single-process locks | Per-instance request distribution and outcomes |

A TTL lock does not guarantee the old operation stopped when the lock expired. Tests must lengthen external steps or inject faults to verify that case; checking only that "acquire lock was called" is insufficient.

Do not change the idempotency key sent to the provider after each timeout of the same operation. If retrying via a new operation after terminal failure is allowed, conditions must be explicit with evidence that no undetermined outcome remains from the prior attempt.

An intentional timeout campaign will classify transport errors differently from baseline scripts. Decisive pass criteria remain financial invariants, state recoverability, and recovery time bounds.

## 12. Workflow for a Comparable Campaign

| Phase | Key Work | What to Record |
| --- | --- | --- |
| Lock hypothesis | Pick new-order capacity, contention, or recovery | Workload, invariants, pass criteria |
| Preparation | Create fixtures and manifests; verify tokens, permissions, approvals | Order set, keys, snapshots, baseline |
| Smoke | Send small batch to verify contract and reconciliation | Step outcomes and final data |
| Warm-up | Stabilize required components using dedicated data | Duration and scope excluded from metrics |
| Ramp up | Increase steps under the same workload | Target load, actual load, resources |
| Steady hold | Measure at a sufficiently steady state | Percentiles, backlog, throughput, errors |
| Ramp down / stop | Observe system draining remaining work | Drain time and undetermined operations |
| Reconcile | Compare manifest, provider, ledger, and state | Invariant violations and completed work |
| Preserve evidence | Save configuration and reproduction data | Code version, environment, seed, run ID |

Specialized campaigns may focus on bursts or endurance:

- **Burst:** spike same-order requests while operations are pending to probe contention.
- **Soak:** run long enough to observe backlog accumulation, idempotency data growth, caches, and unreleased holds.
- **Recovery:** stop fault injection and measure whether accepted work finishes within the deadline.

When changing workload, instance count, pool size, provider latency, or retry policy, log it as an independent variable. Do not call two runs an improvement if the second configuration simply reduced new work required.

If ramping load uncovers double capture or wrong amounts, preserve state and pivot to a smaller reproduction. A regression test with an explicit execution schedule is more useful than repeatedly generating identical discrepancies.

## 13. Reading Results by Root Cause

### 13.1. High RPS but Low New Captures

The workload may consist mostly of replays, conflicts, or fast rejections. Check new orders, new operations, and unique captures before claiming higher capacity.

### 13.2. Fast HTTP but Growing Backlog

The API may simply be offloading work to workers. Compare operation admission rate against completion rate, job age, and drain time. The system has not reached sustainable capacity at that rate if backlog keeps rising.

### 13.3. Rising Latency on Hot Orders

Look for lock waits, repeated queries, or many requests waiting on one operation. Inspect lock waits, pools, and per-stage durations.

Switching to returning in-progress responses may reduce HTTP waits, yet backend coordination for effect creation must still hold.

### 13.4. Request Failed Yet Provider Shows a Capture

Commit or external side effects may have occurred before response loss. Trace the operation and inspect retries; do not create a new capture to "compensate for a failed request."

### 13.5. Double Capture Only Across Multiple Instances

Controls may rely on per-instance local state or weakly constrained caches. Shrink the test to two instances, one order, and a few requests to pinpoint the race window.

### 13.6. High Dropped Iterations While Server Is Idle

The generator may lack VUs, saturate CPU, lack data, or do too much local script work. There is insufficient basis to claim the system hit its processing limit.

### 13.7. Valid Load Degraded by Contention Traffic

Monitor latency and completion rate separately for independent tenants or order groups. Hot orders should not completely starve other valid work outside stated isolation policies.

Per-account or per-tenant rate controls, pending-work caps, and retry-storm protections help preserve service capacity. Test their effects with proper workloads rather than adding config and assuming it works.

## 14. Evidence-Backed Improvements

Depending on root cause, changes may include:

- Atomic state and version claims before creating operations.
- Data constraints preventing conflicting active operations or successful outcomes per contract.
- Properly scoping keys and fingerprints while keeping operation IDs stable across retries.
- Persisting snapshots of authorized details rather than re-reading mutable post-approval data.
- Enforcing object-level and tenant-level authorization at the effect-creation boundary.
- Writing business changes and dispatch intent in the same transaction under outbox architectures.
- Making consumers, ledgers, and provider integrations tolerant of redelivery.
- Keeping database transactions short, avoiding holding locks across slow network calls without suitable design.
- Decoupling API, worker, and provider capacity; tuning concurrency to measured bottlenecks.
- Shedding load controllably when unable to complete within published bounds.

A unique constraint on client key alone does not substitute for constraints on the payment obligation. A transaction alone also falls short if two transactions both read stale state and insert non-conflicting database records.

After changes, re-run the campaign under comparable conditions, checking both performance and reconciliation. Speedups must never trade away approval checks, authorization, or uniqueness.

## 15. Checklist for Concurrent Payment Load

A well-grounded test design must answer:

- Is "success" counting responses, operations, or actual captures?
- Have independent orders, same-key, different-key same-order, and shared-funding workloads been separated?
- Do valid fixtures carry valid approvals, permissions, and tenant bindings?
- How much do configured and actual load differ, and were any iterations dropped?
- Did same-order requests actually overlap while pending?
- Are admission latency, completion time, and drain time measured separately?
- Are amount, currency, and payee preserved against the authorized snapshot?
- Are the independent capture ledger, ledger postings, holds, and states reconciled?
- Were retries after lost responses and multi-instance execution tested?
- Are valid overload rejections separated from failures and undetermined outcomes?
- Are cases detected where every request gets a conflict while zero new orders complete?
- Is there enough evidence to distill a load bug into a small reproducible regression test?

Results must demonstrate that the system admits and completes a defined volume of work while each capture comes from an authorized source, matches approved details, and executes the exact number of times permitted by business rules.
