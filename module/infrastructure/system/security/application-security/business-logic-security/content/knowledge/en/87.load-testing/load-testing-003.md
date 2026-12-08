# Promotion Peak Load

## 1. Lesson Objectives

In the **Load Testing** chapter of the business logic security curriculum, promotion peak load testing must answer two questions at once: can the system serve the expected request volume, and are promotion rules preserved when many requests contend concurrently?

An API may respond fast yet over-issue promo codes, allow one user to claim multiple slots, or apply discounts from forged request data. Conversely, a system that rejects everyone immediately can show very low latency while failing its functional purpose. Therefore, results must cover serving capacity, business decisions, and reconciliation of committed data.

After this lesson, you will be able to:

- Model sharp traffic surges when a promotion opens.
- Define invariants for quota, budget, per-user limits, and discount amounts.
- Design fixtures that avoid accidentally measuring only rejection paths or cache paths.
- Write a k6 script for the promotion reservation step with appropriate metrics and assertions.
- Test duplicate submissions, last-slot contention, expirations, cancellations, and post-peak recovery.
- Interpret load metrics alongside business data to draw clearly bounded conclusions.

Numbers, endpoints, and error codes in this lesson form an illustrative contract. They are not capacity measurements of a live tested system.

## 2. Why Do Promotions Put Special Pressure on Business Logic?

### 2.1. Load Concentrates on a Single Finite Resource

Normal traffic may spread across many products. When a promo code opens, thousands of users hit one campaign, one quota counter, or one budget together. Total RPS need not be huge for contention on a single key to become intense.

Common failure points include:

- Reading remaining quota, deciding it is sufficient, and recording usage in a separate step.
- Checking the user has not claimed a benefit while two requests pass the check concurrently.
- Recording a discount before verifying cart ownership.
- Returning a cached idempotency result to an unauthorized caller.
- Reserving quota without releasing it properly on expiration or payment failure.
- Computing discounts from client-supplied prices/totals or stale caches.

OWASP notes that read-decide-write operations, such as checking an unused coupon and then recording redemption, are vulnerable to races if checks and mutations are not properly protected. Peak load makes those interactions occur much more frequently. [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

### 2.2. Legitimate Customer Load and Abuse Load Have Different Shapes

| Load Source | Behavior | What to Verify |
| --- | --- | --- |
| Legitimate customers | One eligible cart per user, claiming one benefit | Served ratio and latency |
| Single account flooding | Multiple carts or multiple keys from the same user | Per-user limits and atomicity |
| Timeout retries | Same command, same key, potentially hitting multiple instances | At most one logical effect |
| Multi-account runs | Many identities contending for the campaign | Global quota and budget |
| Tampered requests | Modified price, discount amount, owner, or tenant | Authorization and server-side pricing |
| Concurrent lifecycle flows | Checkout, cancellation, expiration executing closely | State machine and resource release |

Account-level limits do not automatically prevent one person from creating multiple accounts. If the product enforces customer-, organization-, device-level, or anti-fraud rules, define those as separate policies and prepare matching fixtures. Do not infer Sybil resistance solely from a unique key on `userId`.

## 3. Defining the Sample Campaign and Invariants

### 3.1. Assumed Policy

Campaign `PEAK10` has these rules:

| Attribute | Illustrative Value |
| --- | --- |
| Scope | Single tenant; only eligible users within that tenant |
| Discount | 10% of eligible item subtotal, capped at 50,000 VND |
| Minimum threshold | Eligible item subtotal of at least 200,000 VND |
| Quota | 1,000 slots currently occupying quota or redeemed |
| Budget | 30,000,000 VND currently reserved or spent on discounts |
| Per-user limit | One slot currently occupying quota or redeemed |
| Active window | Interval `[startsAt, endsAt)` by server time |
| Hold duration | Per configured reservation TTL |
| Stacking | Cannot stack with another campaign in the same exclusion group |

In this example, eligible item subtotal already excludes non-discountable charges such as shipping fees. The server computes the discount in whole VND:

```text
discountVnd = min(floor(eligibleSubtotalVnd / 10), 50_000)
```

If the product uses another currency, taxes, discount allocation, or rounding rules, put those rules into the oracle. Do not compare totals using an arbitrary tolerance to hide pricing-policy discrepancies.

### 3.2. Reservation and Redemption State Machine

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Hold quota and budget
    RESERVED --> COMMITTING: Start checkout commit
    RESERVED --> RELEASED: Valid cancellation
    RESERVED --> EXPIRED: Expired before commit
    COMMITTING --> REDEEMED: Confirm successful redemption
    COMMITTING --> RELEASED: Confirm failure per workflow
```

In this model, `RESERVED`, `COMMITTING`, and `REDEEMED` all occupy quota and budget. `RELEASED` and `EXPIRED` no longer occupy resources. A user whose slot was released may try again while the campaign is open; a user with `REDEEMED` may not claim again. If the product caps claims at once in entire history, including cancellations, use a different counting rule.

Do not automatically release `COMMITTING` solely on client timeout: payment outcome may still be unknown. Reconciliation is required before deciding whether quota/budget can be returned. Whether refunding after `REDEEMED` restores eligibility must also be an explicit business decision.

The example contractually allows an active reservation to proceed to commit even if the campaign just closed. Creating new reservations must obey the open/close timestamps at the server-determined decision point. Timing conditions for reserving and redeeming must not be conflated.

### 3.3. Invariants That Must Hold

Let `A` be the set of reservations in resource-occupying states:

```text
A = reservations with state in {RESERVED, COMMITTING, REDEEMED}

|A| <= campaign.quota
sum(discountVnd of A) <= campaign.budgetVnd

For each user u:
    count(A of u) <= 1

For each accepted reservation:
    tenant and cart owner satisfy policy
    discountVnd is computed from valid server data
    no disallowed promotion stacking occurs
```

Beyond state invariants, verify before/after relationships:

- The same idempotent command creates no duplicate reservation or logical order.
- A transition to `RELEASED`/`EXPIRED` releases its resources exactly once.
- Commit-success and cancellation branches never both win on the same version.
- Unauthorized commands or rejected payloads mutate no business data.
- Payment events or commands are emitted only on valid state transitions.

Do not check only a `remainingQuota` column. A summary column may look right while actual reservations or payment commands sent have already exceeded limits.

## 4. Designing Workloads Around the Questions to Answer

### 4.1. Distinguish Users, Requests, and Logical Commands

A customer may view the offer repeatedly, send one reserve command, then retry twice. That is one user, multiple HTTP requests, and potentially one logical reserve command.

Metrics to separate include:

- Rate of new commands introduced into the system.
- Total requests, including reads, retries, and polling.
- New reservations, replay responses, and final redemptions.
- Rejections by quota, budget, user eligibility, or authorization.
- Technical errors, timeouts, and throttled requests.

If each test iteration calls three endpoints, 200 iterations/s does not equal 200 requests/s. If each iteration sends one reserve command as in the k6 example below, the new-iteration rate closely matches the request rate of that step.

### 4.2. Use Open Load When Simulating Independent Arrivals

In a closed model with fixed VUs, when the system slows down, each VU completes fewer rounds, so new request volume drops. That may fail to represent a wave of users continuing to arrive at launch hour.

k6's `ramping-arrival-rate` executor schedules iteration start rates independently of response time, up to the provisioned VUs. It fits promotion-claim surges with steep arrival ramps. [Grafana k6 — Ramping arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/ramping-arrival-rate/).

An illustrative profile:

| Phase | Duration | New Command Start Rate |
| --- | --- | --- |
| Baseline | 20 s | 20/s |
| Ramp up | 10 s | From 20/s to 200/s |
| Peak | 20 s | 200/s |
| Ramp down | 10 s | From 200/s to 20/s |
| Post-load observation | Per defined processing window | Stop sending; observe and reconcile |

The area under the four command-issuing phases is roughly 6,400 iterations. Obtain actual counts from run output; do not substitute this estimate for commands actually issued and completed.

That profile ramps over 10 seconds and does not model a near-instant step jump or everyone racing for the last slot. If needed, add a short spike and a synchronized contention scenario. Arrival-rate iterations are paced across the schedule rather than starting simultaneously.

### 4.3. Provision VUs and Track Actual Load

An initial estimate of concurrent in-flight iterations can multiply arrival rate by average duration. For example, 200 commands/s with 0.4 s average duration yields roughly 80 in-flight iterations in steady state. Add headroom for the tail, full iteration duration, and generator characteristics.

If idle VUs run out, k6 records `dropped_iterations`. The cause may be generator sizing or rising system latency; cross-check generator resources and latency to tell them apart. With significant dropped iterations, you cannot conclude the system received the full planned profile. [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

## 5. Separating Test Campaigns to Avoid Wrong Conclusions

| ID | Scenario | Data and Purpose |
| --- | --- | --- |
| P01 | Valid command capacity | Many users, one cart each; quota/budget large enough to measure success path |
| P02 | Quota or budget exhaustion | Many eligible users contending for intentionally small resources |
| P03 | Per-user limit | One user, multiple carts and multiple distinct keys; must not exceed limit |
| P04 | Retries and duplicates | Same command/key across multiple requests or instances; one logical effect |
| P05 | Final slot | Only one slot left; multiple eligible commands race concurrently |
| P06 | Pricing and authorization under load | Controlled probes tampering with price, owner, tenant, or invalid stacking |
| P07 | Expiration, cancellation, and checkout | Competing branches on reservations; no double release or invalid reclaim |
| P08 | Post-peak recovery | Stop new commands; monitor backlog, reservations, and undetermined states |

P01 should not reuse the 1,000 quota to fire ~6,400 new commands and claim the success path handles 200/s. Most requests after quota exhaustion may hit only a fast rejection branch.

For P01, provision a dedicated test campaign with 10,000 quota and 500,000,000 VND budget, enough for the profile and max discount in the example. For P02/P05, use small targeted quotas. Record each campaign's configuration before running; do not alter quotas or delete data mid-run to make numbers look better.

P03 and P04 must also stay separate: different keys test the per-user limit; the same key tests idempotency. A system can get one rule right and fail the other.

## 6. Preparing Data and Oracles

### 6.1. Data for Valid Runs

For P01, each data row represents one new command:

```json
[
  {
    "token": "<test credential for user 001>",
    "cartId": "cart-test-001",
    "expectedDiscountVnd": 20000
  },
  {
    "token": "<test credential for user 002>",
    "cartId": "cart-test-002",
    "expectedDiscountVnd": 50000
  }
]
```

Carts must exist, belong to the right user and tenant, have valid pricing data, meet eligibility rules, and not have used the campaign. With a one-slot-per-user limit, reusing a few accounts for thousands of new commands mostly measures per-user rejections.

`expectedDiscountVnd` is precomputed from the fixture and agreed policy, never copied from the system-under-test response. It serves as the test oracle and is not sent to the server to request a discount amount. If carts can mutate during the test, specify a pricing snapshot/version.

Provision enough rows for the entire profile plus headroom. Do not use modulo to wrap around exhausted rows and keep calling that new-command load. With multiple scenarios or distributed runs, partition data and namespace keys to each scenario's scope.

### 6.2. Separate Risk Probe Data

Probes need another user's cart, a cross-tenant cart, ineligible carts, expired campaigns, mutually exclusive codes, and boundary-price carts. Record the probe share so workloads remain comparable across runs.

For P05, set up a state with one slot left or budget insufficient for two commands. Both commands must be valid individually. If one fails authorization upfront, it creates no meaningful quota contention.

### 6.3. Separate Fixture Setup from the Measured Path

If measuring reservation capacity, pre-create users, carts, and credentials before the measurement phase. Do not accidentally mix signup, login, or thousands of cart creations into promotion endpoint metrics.

If measuring the entire shopping journey, explicitly specify proportions of browsing, pricing, reserving, checkout, retries, and cart abandonment. A single-endpoint script does not represent that whole journey.

## 7. k6 Example: Peak Load for the Reservation Step

### 7.1. Contract Used by the Script

The illustrative script measures only:

```http
POST /promotions/{code}/reservations
Authorization: Bearer <test credential>
Idempotency-Key: <command key>
Content-Type: application/json

{"cartId":"cart-test-001"}
```

The sample system returns:

| Response | Meaning and Evaluation |
| --- | --- |
| `201` | New reservation recorded per contract; body includes `id`, `cartId`, `state`, and `discountVnd` |
| `409` + `PROMOTION_QUOTA_EXHAUSTED` | Rejected due to quota exhaustion; accepted only in intentional exhaustion runs |
| `409` + `PROMOTION_BUDGET_EXHAUSTED` | Same for budget |
| `429` | Throttled; includes `Retry-After` per sample contract, tracked separately |
| Network error, timeout, `5xx`, or unexpected code | Technical error or contract violation requiring investigation |

Codes like `USER_LIMIT_REACHED` must not be treated as normal in P01 because P01 fixtures use fresh eligible users/carts. P03 will have different expectations.

### 7.2. Illustrative Script

The example assumes `promotion-cases.json` has been prepared as shown above. Both the file and script are artifacts to create when implementing tests in a project; the code here does not auto-generate fixtures or application endpoints.

```javascript
import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
import { Counter, Rate, Trend } from 'k6/metrics';

const baseUrl = (__ENV.BASE_URL || '').replace(/\/$/, '');
const runId = __ENV.RUN_ID;
const promotionCode = __ENV.PROMOTION_CODE;
const minimumCreated = Number(__ENV.MIN_CREATED);
const allowExhaustion = __ENV.ALLOW_EXHAUSTION === 'true';

if (!baseUrl || !runId || !promotionCode
    || !Number.isSafeInteger(minimumCreated) || minimumCreated < 1) {
  throw new Error('Require BASE_URL, RUN_ID, PROMOTION_CODE and MIN_CREATED >= 1');
}

const cases = new SharedArray('promotion-cases', () => {
  const rows = JSON.parse(open('./promotion-cases.json'));
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error('Promotion fixtures must be a non-empty array');
  }
  return rows;
});

const created = new Counter('promotion_created');
const exhausted = new Counter('promotion_exhausted');
const fixtureErrors = new Counter('promotion_fixture_errors');
const contractErrors = new Rate('promotion_contract_errors');
const throttled = new Rate('promotion_throttled');
const successMs = new Trend('promotion_success_ms', true);

// Expected HTTP status does not mean the business contract is correct.
const expectedStatuses = http.expectedStatuses(201, 409, 429);

export const options = {
  scenarios: {
    promotion_peak: {
      executor: 'ramping-arrival-rate',
      startRate: 20,
      timeUnit: '1s',
      preAllocatedVUs: 120,
      maxVUs: 300,
      gracefulStop: '30s',
      stages: [
        { duration: '20s', target: 20 },
        { duration: '10s', target: 200 },
        { duration: '20s', target: 200 },
        { duration: '10s', target: 20 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    promotion_contract_errors: ['rate==0'],
    promotion_fixture_errors: ['count==0'],
    promotion_throttled: ['rate<0.02'],
    promotion_created: [`count>${minimumCreated - 1}`],
    promotion_success_ms: ['p(95)<500'],
    dropped_iterations: ['count==0'],
  },
};

function readJson(response) {
  try {
    return response.json();
  } catch (_) {
    return null;
  }
}

export default function () {
  created.add(0);
  exhausted.add(0);
  fixtureErrors.add(0);

  const index = exec.scenario.iterationInTest;
  const item = cases[index];
  if (!item || typeof item.token !== 'string' || !item.token
      || typeof item.cartId !== 'string' || !item.cartId
      || !Number.isSafeInteger(item.expectedDiscountVnd)
      || item.expectedDiscountVnd <= 0) {
    fixtureErrors.add(1);
    exec.test.abort('Missing or invalid promotion fixture');
    return;
  }

  const key = `${runId}:${exec.scenario.name}:${index}`;
  const response = http.post(
    `${baseUrl}/promotions/${encodeURIComponent(promotionCode)}/reservations`,
    JSON.stringify({ cartId: item.cartId }),
    {
      headers: {
        Authorization: `Bearer ${item.token}`,
        'Content-Type': 'application/json',
        'Idempotency-Key': key,
        'X-Test-Run-Id': runId,
      },
      tags: { name: 'reserve_promotion', operation: 'reserve' },
      timeout: '5s',
      redirects: 0,
      responseCallback: expectedStatuses,
    }
  );

  const body = readJson(response);
  let valid = false;
  throttled.add(response.status === 429);

  if (response.status === 201) {
    created.add(1);
    successMs.add(response.timings.duration);
    valid = body !== null
      && typeof body.id === 'string' && body.id.length > 0
      && body.cartId === item.cartId
      && body.state === 'RESERVED'
      && body.discountVnd === item.expectedDiscountVnd;
  } else if (response.status === 409) {
    exhausted.add(1);
    valid = allowExhaustion && body !== null
      && ['PROMOTION_QUOTA_EXHAUSTED', 'PROMOTION_BUDGET_EXHAUSTED']
        .includes(body.code);
  } else if (response.status === 429) {
    valid = Boolean(response.headers['Retry-After']);
  }

  check(response, { 'promotion response matches contract': () => valid });
  contractErrors.add(!valid);
}
```

`MIN_CREATED` must be chosen upfront based on the scenario and target capacity, never lowered after a run to force a pass. For instance, P01 might require at least 6,000 created responses out of ~6,400 planned commands while checking throttle and error rates. P02 needs thresholds suited to finite resources and prepared fixtures rather than reusing P01 targets.

### 7.3. Key Design Choices in the Script

Each iteration uses a fresh row and a fresh key. `scenario.iterationInTest` is the scenario-scoped iteration identifier, suited to selecting unique rows within that scope. When multiple scenarios exist, partition data separately; adding the scenario name to the key does not automatically isolate fixture rows across two scenarios. [Grafana k6 — Data parameterization](https://grafana.com/docs/k6/latest/examples/data-parameterization/).

The script does not wrap around exhausted rows and does not auto-retry. Thus, it measures the new-command flow. Add P04 to test same-key retries and a realistic retry profile to measure load amplification.

`responseCallback` classifies expected statuses for HTTP metrics; assertions still validate bodies and context. A `409` with the wrong reason or occurring in P01 still fails `promotion_contract_errors`. Marking a status as expected does not verify business rules were enforced. [Grafana k6 — Params.responseCallback](https://grafana.com/docs/k6/latest/javascript-api/k6-http/params/).

Latency of `201` responses is tracked separately so fast quota-exhausted rejections do not skew success-path numbers downward. Still inspect overall latency, technical errors, and creation counts. If successes are too few, the count threshold fails rather than relying on an under-sampled percentile.

`check()` records pass/fail evaluations; custom metrics and thresholds turn chosen conditions into automated pass/fail gates. Checks alone without failing thresholds are insufficient for an automated gate. [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

### 7.4. Limitations of the Example

Values like 120/300 VUs, 500 ms, and 2% throttling are illustrative parameters. Calibrate them to SLOs, environment, and generator resources. The script does not yet check checkout, retries, releases, queues, exact quota exhaustion, or post-run database state.

`promotion_created` counts `201` responses, not reconciled unique reservations. Timeouts can happen after server commit; conversely, a success response may misrepresent actual effects if the implementation is buggy. The reconciliation step below is required.

The `X-Test-Run-Id` header is solely for observability correlation in test environments. It grants no permissions, does not replace verified tenants, and must not be used as the sole basis to ignore anomalous records lacking the header.

## 8. Testing Abuse Cases During Peak Load

### 8.1. One User, Multiple Keys, and Multiple Instances

Keep the same identity while sending multiple commands with fresh keys across multiple eligible carts. Requests should reach multiple instances to expose limits kept only in per-instance memory.

Reconcile that user's quota-occupying or `REDEEMED` reservations. If the limit is one, at most one logical command may occupy a slot. High `409`/limit-code rates can be entirely right in P03; classify them by P03's contract rather than new-customer expectations.

Rotating keys must not bypass the per-user limit. Conversely, sending the same key for everyone does not properly test per-user limits, as requests mainly contend on a single idempotency record.

### 8.2. Resending the Same Command on Undetermined Outcomes

Create a case where the server commits while the response is delayed or lost, then resend with the same key, payload, and identity. Expect either contractual retrieval of the original result or continuation of the in-progress command, never a second reservation.

Also test reusing the same key with a modified payload, cart, user, or tenant. Never return another user's private result before verifying authorization. A `429` or timeout on the replay branch does not prove duplicate completion; distinguish unobserved outcomes from data-confirmed idempotency violations.

### 8.3. Last Slot and Last Budget

Prepare two or more valid commands, each eligible alone, whose combined total exceeds remaining resources—for example, only one slot left, or 30,000 VND left while each command tries to reserve 20,000 VND.

Load tests can catch races, but arrival-rate does not guarantee hitting the exact contention window. Supplement with integration tests using latches/barriers or test hooks at the read-check-write point across separate transactions to force that condition. Post-commit, check counters, reservations, budget ledger, and events.

### 8.4. Pricing, Authorization, and Stacking Must Not Relax Under Overload

While background load runs, inject traceable probes:

- Carts belonging to another user or tenant.
- Bodies injecting `discountVnd`, `finalPrice`, `ownerId`, or forged item prices.
- Two non-stackable campaigns on the same cart.
- Minimum thresholds just below, exactly at, and just above the cutoff.
- Requests before open time, right on close boundary, or after reservation expiration.

Keep all other conditions valid so you know which guardrail was tested. A request with a wrong owner does not count as "blocked price tampering" if it was rejected before pricing ran. Probes require dedicated assertions and snapshots rather than being lumped into aggregate HTTP error rates.

Never fall back to client-side pricing or skip authorization as a load-shedding mode. If a safe decision cannot be made, the system must reject or defer per contract rather than granting unvalidated discounts.

## 9. Post-Run and In-Run Reconciliation

### 9.1. Choosing a Consistent Observation Point

Stop issuing new commands, wait for in-flight requests to finish within bounds, and monitor related workers. Set an explicit observation deadline; if `COMMITTING` records or unprocessed messages remain, report their count and inconclusive status rather than assuming all succeeded or failed.

A load tool's graceful stop does not mean server queues are empty. Track completion by logical operation or specific backlog criteria rather than sleeping a fixed duration and assuming data has settled.

Read quota, budget, reservations, and related tables in an appropriate consistent snapshot. Running queries at different times while workers keep mutating state can produce false contradictory reconciliation results.

### 9.2. Required Reconciliation Checks

| Evidence | Question |
| --- | --- |
| Unique reservation set by operation/key | Is there more than one logical outcome for the same command? |
| Record counts by state | How many slots are reserved, committing, redeemed, released? |
| Grouped by campaign and user | Did anyone occupy more than the per-user limit? |
| Sum of discounts in budget-occupying states | Did it exceed budget or drift from the budget ledger? |
| Cart/order pricing and version | Which data produced the discount, and did it match policy? |
| Owner and tenant | Were any records created for unauthorized objects? |
| Order/payment/outbox | Were multiple financial effects or unauthorized events emitted? |
| Timed-out requests | Did they actually commit, and how did replays behave? |

An illustrative query to detect per-user limit breaches:

```sql
SELECT user_id, COUNT(*) AS occupied_slots
FROM promotion_reservation
WHERE promotion_id = :promotion_id
  AND state IN ('RESERVED', 'COMMITTING', 'REDEEMED')
GROUP BY user_id
HAVING COUNT(*) > 1;
```

The result must be empty under the sample policy. Also check campaign-wide totals and amounts in the same consistent scope; a per-user query alone does not prove global quota.

If the initial snapshot already held data, reconcile opening balances, deltas, and closing balances. Do not count only records tagged with `runId` and miss buggy reservations lacking `runId`. Use campaign/tenant and known baseline data as the primary business scope; `runId` assists correlation.

### 9.3. Final Snapshots Do Not Catch Every Historical Violation

A system can over-allocate quota at peak and then expire part of it before re-reading. The final snapshot then sits within limits even though it temporarily oversubscribed and may have triggered side effects.

To catch this, collect decision/transition history or metrics at a reliably ordered update point, combined with active contention tests. Periodic metric scraping can miss brief spikes; never treat max observed gauge values as absolute proof limits were never breached.

Similarly, if every record looks fine yet two payment commands were sent for one operation, checking only reservations is insufficient. A unique logical outbox event also does not guarantee single physical message delivery; receivers must handle redelivery by design.

## 10. Reading Latency and Throughput Alongside Business Metrics

### 10.1. Minimal Metric Set

| Group | Metrics to Observe |
| --- | --- |
| Actual load | Scheduled, completed, and dropped iterations/requests; rate over time |
| Responses | p50/p95/p99 latency by endpoint and outcome group |
| Useful work | Valid new reservations/s, completed checkouts, served ratio for eligible users |
| Rejections | Quota exhausted, budget exhausted, per-user limit, unauthorized, throttled |
| Integrity | Quota overruns, budget overruns, duplicate operations, wrong prices, wrong owners |
| Contention | Lock wait time, version conflicts, deadlocks/retries, connection pool usage |
| Async | Processing lag, backlog, stuck `COMMITTING` count, recovery time |
| Load generator | CPU, memory, network, VUs, and dropped iterations |

Do not put high-cardinality values like `userId`, `cartId`, or idempotency keys into metric tags. Keep tags by endpoint/scenario/outcome; use traces or controlled logs to inspect specific operations. Never log credentials.

### 10.2. Result Patterns to Interpret Accurately

| Observation | Possible Conclusion | What to Check Next |
| --- | --- | --- |
| Low p95, mostly 409 after a few seconds | Fast rejection branch | Was the success path loaded long enough? |
| Low HTTP errors but quota exceeded | Business integrity failure | Which check/update point is non-atomic? |
| Quota intact but everything gets 429 | Protection is blocking traffic | Are legitimate users served per SLO? |
| Sufficient throughput but `COMMITTING` keeps growing | Unstable at commit step | Which worker or dependency is falling behind? |
| High dropped iterations | Actual load lower than planned | Is generator under-resourced or server slowing iterations? |
| HTTP timeouts with committed reservations | Undetermined client outcome | Do retries retrieve the right result without duplicate effects? |
| Quota counter looks right while receipts/orders exceed it | Possible lost update or ledger drift | Detailed reconciliation and external side effects |

Report legitimate customer groups and abuse probes separately. A blended error rate cannot distinguish sound protection from service failure.

## 11. Analyzing Bottlenecks Without Compromising Rules

### 11.1. Hot Rows and What Must Stay Atomic

A campaign-wide counter can become a contention hotspot. Growing connection pools or adding instances may not raise throughput if commands still serialize on the same lock. Conversely, sharding counters naively can let each shard think quota remains and oversubscribe overall.

Changes such as conditional updates, optimistic versioning, locking, quota pre-allocation, or ledger designs must be tested against the exact defined invariants. Measure wait times and throughput before/after without dropping resource reconciliation.

Do not simply raise lock wait timeouts to hide visible errors. Long wait queues can push latency past client deadlines and trigger retries, compounding load further.

### 11.2. Caches and Authoritative Data

Caching may suit campaign descriptions or approximate remaining-slot displays. Granting decisions must remain tied to authoritative state and limit-preserving updates.

Test both cold and warm caches per objective. If measuring only fully warmed runs, state that limitation clearly. Also verify that campaign config or cart price-version changes do not cause the redemption path to use data that is no longer valid per contract.

### 11.3. Rate Limits, Backpressure, and Retries

Request rate limiting and business limits are distinct mechanisms. Rate limiting relieves pressure but does not prove one-per-user limits or budget conservation.

An IP-based limit may block legitimate users behind shared NAT, while one user across multiple IPs bypasses limits lacking identity checks. Choose policies and workloads reflecting both cases when relevant to the product.

Retries need budgets, appropriate wait/backoff, and key preservation for the same command. If three layers each retry a command up to three times, attempts can multiply rather than add. Measure real request volume under realistic retry policies while distinguishing attempts from new operations.

With `429`, returning `Retry-After` alone does not prove serving capability: verify clients respect the contract, avoid synchronized retry storms at the same instant, and do not inadvertently mint new keys turning retries into new commands.

## 12. Execution Workflow and Conclusion Criteria

An applicable workflow:

1. Lock discount, limit, timing, and state-transition policies; select invariants to protect.
2. Choose appropriate P01–P08 scenarios, load profiles, retry rules, and pass/fail criteria upfront.
3. Prepare fixtures, credentials, and test campaigns; record configuration and opening snapshots.
4. Run a small smoke batch to verify success paths, rejections, and oracles behave as expected.
5. Generate load in a suitable test environment, observing both the system and generator.
6. Stop issuing new commands, monitor remaining work to the deadline, and reconcile consistent data.
7. Separately report serving capacity, business integrity, abuse protection, and inconclusive items.

Passing a run means more than "p95 under 500 ms." It requires matching the planned profile within acceptable tolerance, serving targeted valid flows, properly rejecting invalid cases, and finding zero invariant violations within collected evidence. If undetermined operations remain or target load was not achieved, state those conclusion limits explicitly.

Do not let an average threshold mask financial violations: even one mispriced discount, budget overrun, or duplicate effect can fail integrity criteria despite passing latency and throughput.

## 13. Applied Exercises

Suppose a campaign has 100 quota, 3,000,000 VND budget, and still offers 10% capped at 50,000 VND. Prepare carts with varied expected discounts so quota and budget do not always exhaust simultaneously.

1. Design two separate runs: one measuring success-path capacity with ample resources and one intentionally exhausting resources.
2. Build P03 for one user with multiple carts/keys, and P04 for the same command/key retried across multiple instances.
3. Set up a case with 30,000 VND budget left and two users each reserving 20,000 VND; list the data and side effects to reconcile.
4. Add a race between expiration and checkout commit, with an undetermined payment outcome on one branch.
5. Define criteria for latency, success count, throttling, backlog, and recovery deadline; explain how to prevent passing when all requests are rejected.
6. Write a report template recording planned load, actual load, campaign config, unique operations, discovered violations, and undetermined outcomes.

Before optimizing, preserve the baseline run's invariants and oracles. After changes, compare runs with equivalent workloads and configurations to verify capacity improved while promotion limits, object-level authorization, and duplicate protection remained intact.
