# Load Testing Practice and Determining Safe Operating Limits

A service may pass functional tests and run smoothly with a handful of test users yet still fail as traffic climbs. Requests can slow down, connection pools can exhaust, queue backlogs can swell, retries can pile on load, database locks can stretch out, or external dependencies can enforce rate limits. If a team only finds the maximum request count before collapse, they still lack safe operating limits for production.

Load testing determines how a service behaves under representative workloads, locates saturation points, verifies scaling behavior, and proves protective mechanisms like rate limits, backpressure, load shedding, and graceful degradation. Results must answer what workload the service sustains, under what conditions, at what quality, with how much headroom, and when to shed or reject traffic.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, safe serving capacity is part of pre-production readiness. The module evaluates ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Consequently, tests must link technical performance to business journeys, dependency capacity, on-call operability, and stop conditions. An Operational Readiness Review (ORR) requires workload models, test results, verified limits, dashboards, alerts, runbooks, and accountable owners when load exceeds the envelope.

## 1. Objective: Finding the Workload Envelope Instead of Max RPS Alone

### 1.1. What Is a Workload Envelope?

A workload envelope is the verified load range a service can handle under defined conditions. An envelope may specify:

- Request rate and concurrency.
- Request-type mix, read/write ratio, and query complexity.
- Payload sizes and returned record counts.
- Burst size, burst duration, and sustained duration.
- Tenant counts, per-tenant traffic distributions, and skew.
- Event generation rates, queue depths, and batch workloads.
- Capacities of databases, caches, brokers, networks, and external providers.
- Target SLIs/SLOs, error budgets, and degraded-mode triggers.

Saying "handles 5,000 RPS" is insufficient. Serving 5,000 cached reads looks vastly different from 5,000 order-creation transactions involving DB writes, event publishing, and payment calls. Every load figure must pair with a workload mix and test conditions.

### 1.2. Distinguishing Three Load Levels

- **Expected load:** anticipated load in normal operations, including daily/weekly/seasonal peaks.
- **Safe operating limit:** boundary the service can sustain under defined conditions while meeting quality and safety criteria.
- **Breaking/saturation point:** load region where latency, errors, queues, or resource pressure spin out of control or fail criteria.

Safe operating limits must sit far enough below saturation to leave headroom for variance and component failures. Never run production continuously right at the breaking point.

### 1.3. Measurable Test Objectives

Before running, specify:

1. Which journeys or APIs require verification.
2. Representative workload profiles and variants to test.
3. SLIs/SLOs or service-level targets for latency, errors, and completion.
4. Load levels, ramp duration, hold duration, and cooldown conditions.
5. Resource, quota, and dependency limits that must not be breached.
6. Stop conditions, who holds stop authority, and environment recovery steps.
7. Evidence to collect and who validates results.

### 1.4. Using Results for Operational Decisions

A load test succeeds when it yields concrete decisions—such as endpoint concurrency caps, max worker counts, queue admission rates, autoscaling thresholds, quota increases, failover traffic ceilings, or load-shedding triggers. A report containing only RPS graphs without limits, owners, and operational actions is incomplete.

## 2. Defining SLIs/SLOs and Safety Criteria

### 2.1. Measuring Quality at the User Level

Choose SLIs reflecting real user journeys rather than single-component CPU or HTTP counts. For an Order API:

- Ratio of valid order-creation journeys completing properly.
- p95/p99 latency from client request submission to receiving a meaningful status.
- Rate of failed or timed-out requests.
- Rate of transactions landing in unknown states needing reconciliation.
- Time from request receipt until order/payment/inventory states become consistent.
- Oldest message age in queues and backlog drain time.

An API can return `202 Accepted` while orders stall in queues for too long. Measuring only HTTP successes paints an overly optimistic picture.

### 2.2. Setting Thresholds by Service Objectives

Example criteria for a test plan:

| Group | Metrics | Questions to answer |
|---|---|---|
| Latency | p50, p95, p99 | Do typical requests and tail latency stay inside targets? |
| Errors | 4xx/5xx, timeouts, retries, failed journeys | At what load do errors climb and which error types? |
| Throughput | Completed requests/transactions per second | Does completion pace keep up with offered load? |
| Saturation | CPU, memory, thread/connection pools, IOPS | Which component approaches limits first? |
| Queues | Depth, oldest age, consumer lag, DLQ | Do backlogs grow unbounded? |
| Dependencies | Latency, errors, quotas, throttling | Which dependency caps end-to-end throughput? |
| Business correctness | Duplicates, losses, invalid states, reconciliation mismatches | Does rising load corrupt business outcomes? |

Specific thresholds must be confirmed by the service owner and business owner based on SLOs, criticality, and user expectations. Example figures here are not universal defaults.

### 2.3. Defining Denominators and Windows

Each SLI must define numerators, denominators, filters, aggregation windows, and cohorts. For instance, "99.9% request success" must clarify whether client timeouts, rate-limited calls, health checks, and retries enter the denominator. Changing denominators across runs invalidates comparisons.

Specify which requests feed percentile calculations, over what window, and whether warm-ups are excluded. Tail latency typically matters more than average latency when setting operating limits.

### 2.4. Business Invariants Are Mandatory Gates

Load tests do not measure performance alone. For critical transactions, verify:

- Retries never create duplicate orders/payments.
- Inventory never goes negative or double-reserves.
- Events never regress business state to older versions.
- Every unknown-outcome transaction is reconciled.
- Total received, completed, rejected, and pending transactions balance.
- Queues never silently drop messages under overload.

If throughput rises while business invariants break, that load level is unsafe.

## 3. Building a Realistic Workload Model

### 3.1. Gathering Data from Reliable Sources

Base workload models on:

- Aggregated production metrics stripped of sensitive data.
- Access logs or API analytics broken down by route/status/time window.
- User/tenant counts and traffic distributions.
- Batch schedules, scheduled jobs, and event volumes.
- Business forecasts, campaigns, and seasonality.
- Provider quotas and rate limits.
- Past load test reports and saturation incidents.

Do not export raw production payloads when distributions suffice. Use aggregates or synthetic data; protect customer data and secrets per evidence-handling rules.

### 3.2. Describing the Request Mix

Example commerce workload mix:

| Operation type | Assumed share | Resource profile |
|---|---:|---|
| View order status | 45% | Read-heavy; caching can reduce DB load |
| Search/catalog | 25% | Query/filter; depends on search index |
| Create order | 15% | Transactional; DB writes and event publishing |
| Update order | 10% | Read-modify-write; concurrency and idempotency |
| Payment lookup | 5% | External provider or payment ledger |

Percentages are illustrative. Use actual mixes or business-owner-confirmed forecasts. Testing only cheap read endpoints cannot predict capacity for full order-creation journeys.

### 3.3. Concurrency vs. Arrival-Rate Models

Two common load-generation models:

- **Closed model:** each virtual user sends a request, waits for a response, then sends the next. As the system slows, send rate drops automatically. Fits fixed concurrent-user pools but can mask overload.
- **Open model:** requests arrive at a scheduled rate largely independent of response time. Fits steady real-world traffic arrivals and exposes queueing as latency climbs.

Pick the model matching actual traffic. Testing solely with a closed model drops throughput as latency climbs, hiding backlogs that occur when real arrival rates stay constant. Open models require sizing load generators generously so generators never bottleneck.

### 3.4. Modeling Bursts and Seasonality

Include scenarios for:

- Sharp traffic surges following notifications/campaigns.
- Multiple tenants running batches simultaneously.
- Retry storms following provider timeouts.
- Traffic returning rapidly after service recovery.
- Regional loss shifting traffic to surviving regions.
- Scheduled jobs colliding with peak user traffic.

Never test only flat steady loads. Systems often survive average traffic yet fail during bursts or multi-workload contention.

### 3.5. Standardizing Test Data

Datasets must reflect realistic table sizes, index selectivity, tenant skew, business states, and data relationships. Tiny datasets inflate cache hit ratios artificially; overly clean data hides hot keys or dense record relationships.

Prefer synthetic datasets. When copying data, enforce approvals, masking, and environment isolation. Ensure tests never charge live payments, send real emails/SMS, or trigger callbacks to production.

## 4. Preparing Environments and Safety Guardrails

### 4.1. Selecting the Test Environment

Prefer staging/performance environments mirroring production topology, configs, and quotas. Document differences in:

- CPU/memory/storage and instance types.
- Replica counts, autoscaling, and network paths.
- Database size, indexes, connection caps, and replication.
- Cache size, hit ratios, and warm-up states.
- Broker partitions, retention, and consumer counts.
- Provider sandboxes/quotas and latencies.
- Observability sampling and alert routing.

If environments are scaled down or dependencies mocked, document extrapolation limits explicitly. Staging results do not prove production capacity if configurations diverge materially.

### 4.2. Controlling Load Generators

Load generators need ample CPU, memory, network, and connection capacity to drive target rates. Monitor generator utilization, dropped iterations, scheduling lag, and network saturation. Once a generator saturates, service throughput and latency measurements lose validity.

For large loads, distribute generators across hosts/zones with synchronized clocks. Record actual achieved arrival rates, not merely configured targets.

### 4.3. Preventing Blast Radius Outside Scope

Before running:

- Verify target environment, account, cluster, namespace, and endpoint.
- Use test tenants, test credentials, and provider sandboxes.
- Block egress to unrelated production systems.
- Cap maximum request rates, concurrency, data volume, and test duration.
- Confirm no concurrent batches or releases will skew data.
- Assign an active monitor with stop authority.
- Prepare cleanup procedures for test data, queues, and resources.

Never load-test production or public endpoints without formal approval, bounded scope, notices, rate ceilings, stop conditions, and owner coordination. Never test using unbounded load.

### 4.4. Stop Conditions

Predefine stop thresholds, for example:

- Error rates or critical journey failures exceed limits.
- p95/p99 latencies breach guardrails over defined windows.
- CPU/memory/disk/connection pools enter danger zones.
- Database locks, replication lag, or queue ages climb unchecked.
- Provider throttling or quota breaches exceed test bounds.
- Any sign of data corruption, duplicate side effects, or message loss.
- Load generators stop matching target arrival profiles.
- Test affects external environments or other teams.

Thresholds must be concrete with durations/windows and named stop authorities. Upon stopping, capture current state, preserve evidence, and run safe cleanup.

### 4.5. Baseline Before Stepping Up Load

Run a low-rate smoke test capturing baseline latency, errors, throughput, resource usage, queues, dependencies, and business correctness. Confirm telemetry is fresh and scoped accurately. Never launch long load runs on unstable baselines.

## 5. Choosing Appropriate Test Types

| Test type | Purpose | Question to answer |
|---|---|---|
| Smoke | Verify scripts, endpoints, and telemetry | Does the test run cleanly without unintended side effects? |
| Load | Test expected traffic | Do SLIs pass at normal and peak workloads? |
| Stress | Step above expected load under control | Where is saturation and how does the system degrade? |
| Spike | Sudden traffic surge | How do autoscaling, queues, and admission control react? |
| Soak | Sustain load long-term | Are there leaks, storage growth, queue drift, or degradation? |
| Scalability | Add resources or replicas | Does throughput scale linearly or hit fixed bottlenecks? |
| Failover-under-load | Lose one failure domain under load | Can remaining capacity handle priority traffic? |
| Recovery/drain | Reduce load and clear backlogs | How quickly does the system recover and drain queues? |

You do not need every test type in one session. Pick tests matching recent changes, criticality, failure modes, and open questions.

## 6. Designing Repeatable Tests

### 6.1. Standard Phases

Structure a test into:

1. **Preflight:** confirm environment, data, access, guardrails, and telemetry.
2. **Warm-up:** prime caches, connection pools, and autoscaling if objectives require.
3. **Ramp-up:** step arrival rate/concurrency incrementally.
4. **Steady state:** hold each step long enough for queues and tail latency to settle.
5. **Peak/burst:** simulate peaks or spikes per workload model.
6. **Ramp-down:** step load down gracefully.
7. **Drain/cooldown:** wait for queues and background jobs to stabilize.
8. **Validation:** verify business invariants, metrics, and cleanup.

### 6.2. Stepped Load Increases

Never jump straight to maximum load. Step up gradually to pinpoint inflection points. A plan might step through 10%, 25%, 50%, 75%, and 100% of expected load before controlled overages, adjusting steps to fit the service and guardrails.

Hold each step long enough for queues, autoscalers, caches, and pools to stabilize. Short steps may reflect only burst buffers rather than sustainable capacity.

### 6.3. Repeating for Stability

Re-run critical profiles to measure variance across identical versions, datasets, configurations, warm-ups, and environments. Large variance warrants checking noisy neighbors, cache states, GC, autoscaling lag, or dependency jitter.

### 6.4. Contention Testing

Combine user traffic with batches, scheduled jobs, or consumer backlogs when representative of production. Shared resources allow background workloads to degrade critical journeys. Define priority and resource isolation across workloads.

### 6.5. Full Configuration Capture

Each run must archive source revisions, artifact versions, configs, replica counts, resource limits, autoscaling policies, dataset versions, test script versions, generator counts, arrival profiles, and timestamps. Two runs cannot be compared if configurations shifted untracked.

## 7. Practical Walkthrough: Order API

Suppose an Order API spans an API gateway, order service, relational database, message broker, and payment sandbox. The goal is determining safe operating limits for the critical order-creation journey and verifying order state safety when the payment provider slows down.

### 7.1. Questions to Answer

- What order-creation rate keeps latency inside SLO?
- When do database connection pools or CPUs saturate?
- Do queues grow unbounded when the provider slows?
- Do retries amplify load or create duplicate orders?
- Does admission control reject early with proper retry guidance?
- Once load drops, how quickly do queues drain?

### 7.2. Assumed Workload Parameters

| Parameter | Illustrative value |
|---|---:|
| Baseline arrival rate | 100 requests/second |
| Peak target | 500 requests/second |
| Burst | 800 requests/second for 2 minutes |
| Request mix | 70% read, 20% create, 10% update |
| Steady-state duration | 15 minutes per step |
| Test data | Synthetic tenants and order records |
| External dependency | Payment sandbox with known rate limits |

These numbers illustrate test planning only. Substitute owner-confirmed forecasts and real workloads prior to execution.

### 7.3. Pre-Run Checks

1. Verify endpoints target the performance environment.
2. Confirm test tenants and payment sandbox usage.
3. Verify dashboards for API, database, broker, and provider.
4. Set max arrival rate, duration, and stop conditions.
5. Verify scripts send zero real emails/SMS or production callbacks.
6. Capture baseline and verify cleanup of test business data.

### 7.4. Executing the Ramp Test

Start smoke testing at 10 requests/second, then step up per plan. At each step, watch completed RPS, p95/p99, error rates, DB connection usage, lock waits, queue oldest age, and payment throttling. Do not advance steps if metrics have not stabilized or stop conditions appear.

### 7.5. Simulating Slow Dependencies

In the test environment, configure the payment sandbox or fault proxy to inject controlled latency/throttling. Watch timeouts, retries, circuit breakers, queue growth, and unknown states. Confirm requests do not retry infinitely and idempotency blocks duplicate charges/orders.

### 7.6. Testing Recovery

Drop arrival rate back to baseline, restore dependency speed, and watch queue draining. Verify consumers scale concurrency sensibly without overloading the DB on replay and that business states reconcile. Record elapsed time from load reduction until queue age returns to target.

## 8. Example Load Test Script with k6

The script below demonstrates an open workload against a test endpoint. Run only after substituting an approved performance URL, configuring synthetic data, and verifying guardrails. Never aim directly at production.

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = __ENV.BASE_URL;
const token = __ENV.TEST_TOKEN;

export const options = {
  scenarios: {
    create_order_load: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 200,
      stages: [
        { target: 50, duration: '2m' },
        { target: 100, duration: '5m' },
        { target: 200, duration: '5m' },
        { target: 0, duration: '2m' },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const payload = JSON.stringify({
    customer_ref: `load-test-${__VU}`,
    items: [{ sku: 'SYNTHETIC-SKU-01', quantity: 1 }],
    idempotency_key: `run-${__VU}-${__ITER}`,
  });

  const response = http.post(`${baseUrl}/test/orders`, payload, {
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    tags: { journey: 'create-order' },
    timeout: '3s',
  });

  check(response, {
    'accepted or created': (r) => r.status === 201 || r.status === 202,
    'has correlation reference': (r) => Boolean(r.headers['X-Correlation-Id']),
  });

  sleep(0.1);
}
```

Script thresholds are illustrative, not default SLOs. Verify units, test routes, response semantics, and synthetic data. `TEST_TOKEN` must be a securely managed test credential; never commit tokens to scripts or repositories. Confirm the load generator has sufficient VUs to sustain arrival rates; if k6 logs dropped iterations or misses target rates, results do not prove the service sustained the configured load.

## 9. Reading Results and Locating Saturation Points

### 9.1. Inspect Completed Throughput, Not Just Sent Requests

Distinguish:

- Offered load: rate load generators attempt to send.
- Accepted/admitted rate: rate the service accepts requests.
- Completed throughput: rate valid processing finishes.
- Rejected rate: requests intentionally shed by admission control/rate limits.
- Failed rate: errors outside designed rejection behavior.

When offered load rises while completed throughput stalls and queues or latencies climb, the system has likely hit a bottleneck. If generators fail to push target load, do not conclude the service reached its limit.

### 9.2. Interpreting Latency Distributions

Average latency conceals tail behavior. Track p50, p95, and p99 per route/cohort and dependency. When p99 diverges sharply from p50, a subset of requests is waiting on locks, queues, connection pools, or providers. Inspect histograms and traces rather than single summary figures.

### 9.3. Spotting Saturation Signals

Common indicators:

- Sustained high CPU, growing run queues, or CPU throttling.
- Memory pressure, GC pauses, high allocation rates, or OOMs.
- Exhausted thread, worker, or connection pools.
- Rising DB lock waits, slow queries, IOPS saturation, or replication lag.
- Network retransmissions, bandwidth saturation, or socket exhaustion.
- Queue depth/oldest age climbing faster than drain speed.
- Providers returning 429/throttling or latency spikes.
- Autoscaling lagging, hitting quotas, or spinning replicas against an unchanged shared bottleneck.

Never diagnose bottlenecks from a single metric. Correlate timelines, traces, resource metrics, and throughput to pinpoint the limiting component.

### 9.4. Pinpointing the Saturation Point

The saturation point is where raising offered load yields no commensurate rise in completed throughput while latency, errors, or backlogs rise sharply. Confirm across multiple runs and workload mixes. One brief spike cannot establish sustainable capacity.

### 9.5. Illustrative Simulated Results

| Offered RPS | Completed RPS | p95 latency | Error/reject | Queue oldest age | Notes |
|---:|---:|---:|---:|---:|---|
| 100 | 99 | 180 ms | 0.2% | 1 s | Stable |
| 200 | 198 | 230 ms | 0.3% | 2 s | Stable |
| 300 | 296 | 310 ms | 0.5% | 4 s | Within illustrative targets |
| 400 | 360 | 720 ms | 2.5% | 35 s | Tail latency and queues climb |
| 500 | 365 | 1,800 ms | 8% | 180 s | Throughput flat; saturated |

All numbers are purely illustrative. In this simulated dataset, do not set the safe limit at 365 completed RPS simply because it was the peak throughput. Since latency/error targets break by 400 RPS and queues grow, the safe limit sits below the transition zone with headroom for peaks and failures. Repeat runs to verify stability and evaluate alternate mixes.

## 10. Establishing Safe Operating Limits

### 10.1. Limits Are Conditional on Configuration

No safe limit exists independent of configuration. Document:

- Version and configuration.
- Replica counts, resource requests/limits, and autoscaling bounds.
- Database/queue/cache topology and quotas.
- Workload mix, tenant distribution, and dataset.
- Region/failure mode under evaluation.
- SLIs/SLOs and sustained duration.
- Dependency assumptions and headroom levels.

Changing replica counts, instance types, or regions invalidates prior limits until re-assessed.

### 10.2. Setting Headroom

Headroom is reserve capacity covering bursts, variance, autoscaling lag, background tasks, and component losses. It can be defined per resource or as a throughput envelope. For example, if tests prove 300 RPS sustainable for the chosen mix, teams may set normal operating targets lower to retain margin for bursts and degradation. Headroom percentages should reflect criticality, variability, and scaling speed rather than an arbitrary universal constant.

### 10.3. Testing N-1 or Failure-Under-Load

Evaluate load after losing a node, zone, or region per architecture. If production must serve through losing a failure domain, safe limits must calculate from surviving capacity, not healthy aggregate capacity.

Factor in traffic-shift times, cache warm-ups, connection re-establishment, replication lag, and provider quotas. Degraded modes may enforce lower traffic ceilings.

### 10.4. Separating Limits by Request Class and Tenant

Heavy endpoints consume far more resources than lightweight reads. Consider distinct limits per route, tenant, API key, priority class, or operation. Prevent one tenant or batch from starving shared pools and breaking other users' critical journeys.

### 10.5. Enforcing Limits Across Layers

Limits may be needed at:

- Edge/API gateway: request rates, bursts, payload sizes, connection caps.
- Application: concurrency, worker pools, timeout budgets.
- Queues: admission rates, max depth/age, consumer concurrency.
- Database: connection pools, query timeouts, transaction caps.
- Provider clients: quotas, rate limits, retry budgets.
- Tenants/priorities: dedicated quotas and fairness.

Gateway caps alone fail if internal batches or message consumers can still overwhelm the database.

### 10.6. Writing a Safe Operating Envelope Statement

A solid limit statement follows this pattern:

> Under version/configuration X, workload mix Y, and topology Z, the service has been verified to sustain up to A arrival rate for B minutes with p95/p99, error rates, business completion, and queue age within approved thresholds. Upon losing one zone, the traffic ceiling drops to C. If metric D breaches threshold over window E, admission control throttles or load shedding activates; owner F receives alerts and follows runbook G.

This is a template phrasing. Replace A–G with actual measured figures, approved thresholds, owners, and runbooks.

## 11. Protecting Services When Limits Are Exceeded

### 11.1. Admission Control

Admission control decides whether to accept incoming work based on capacity, queues, concurrency, or priority. Near limits, rejecting excess requests early avoids holding resources unproductively and breaking in-flight work.

Designs must define:

- Acceptance/rejection criteria.
- Scope by route, tenant, or priority.
- Response/status codes and retry guidance.
- Admitted/rejected rate metrics.
- Safeguards against client retry storms.
- Owners and runbooks when thresholds trip.

Controlled rejection is safer than accepting every request only to let them time out slowly.

### 11.2. Rate Limiting and Quotas

Rate limiting caps request velocity per client, tenant, route, or resource. Pick fitting algorithms like token bucket or leaky bucket, defining burst allowances and quota distribution. Check clocks, distributed counters, and behavior if the rate-limit store fails.

Return actionable retry guidance where possible. Discourage immediate client retries; prescribe backoff and jitter. Rate limits protect both provider quotas and multi-tenant fairness.

### 11.3. Backpressure

Backpressure signals upstream to slow down when downstream falls behind. Producers throttle, queues cap admissions, or consumers tune concurrency. Without backpressure, queues grow unbounded and turn brief overloads into prolonged outages.

Set max queue depth/age, producer responses, consumer scaling rules, and broker-unavailable behaviors. Never track queue counts alone; oldest message age typically reflects business impact better.

### 11.4. Load Shedding

Load shedding deliberately drops or rejects low-priority work to protect the critical path—pausing heavy reports, deferring non-urgent tasks, or rejecting over-quota tenant calls while preserving capacity for checkout/login.

Load shedding must obey business-owner-confirmed priorities. Never discard valuable transactions or drop messages without auditing/reconciliation.

### 11.5. Graceful Degradation

Degraded modes retain core features while trimming optional ones:

- Disabling recommendations or secondary reports.
- Serving timestamp-labeled stale cache data for select queries.
- Pausing non-urgent batches.
- Restricting features per tenant priority tier.
- Accepting writes into pending reconcilable states where business permits.

Every degraded mode needs an owner, trigger, scope, notification, invariant, and exit criteria. Never present stale data as live if doing so misleads critical decisions.

### 11.6. Bulkheads and Resource Isolation

Bulkheads isolate resources across request groups/tenants/dependencies so one overloaded stream cannot exhaust total capacity—using dedicated thread pools, connection pools, queues, or quotas. Test whether isolation genuinely holds when one group overloads.

### 11.7. Retry Budgets and Timeouts

Retries amplify load during outages. Align timeouts with end-to-end budgets, add exponential backoff, jitter, attempt caps, and retry budgets. Classify retryable vs. non-retryable faults. For unknown outcomes, rely on idempotency and reconciliation instead of blind retries.

## 12. Autoscaling Does Not Replace Operating Limits

### 12.1. Measuring Scale-Up Delay

Autoscaling takes time to detect metrics, provision nodes, pull images, warm up, and accept traffic. Brief spikes can end—or cause outages—before new replicas arrive. Run ramp and spike tests to measure actual scale-up lag.

### 12.2. Identifying Shared Bottlenecks

Adding API replicas fails when database connections, broker partitions, or provider quotas bottleneck the flow. Verify downstream capacity before raising max replicas. Scaling apps can multiply DB connections and crash databases faster.

### 12.3. Checking Quotas and Platform Limits

Check cloud quotas, IPs/ports, load balancer limits, storage IOPS, broker partitions, and provider caps. Autoscalers may request resources past quotas and silently stall short of desired replicas.

### 12.4. Scale-In and Oscillation

Scaling in too aggressively strips capacity while load persists; rapid up/down flapping creates churn and cold caches. Configure stabilization windows, cooldowns, and sensible minimum replicas. Test traffic dropping and rebounding.

## 13. Analyzing Bottlenecks and Selecting Actions

### 13.1. Correlated Timelines

Plot offered load, completed throughput, latency, errors, resource saturation, queues, and dependency metrics on one timeline. Spot where curves diverge and correlate with traces/logs plus concurrent config or scaling events.

### 13.2. Symptoms vs. Root Causes

High CPU might be a root cause or a symptom of a retry storm. Rising queues might stem from slow consumers, provider throttling, or DB locks. High API latency might come from connection pools rather than route code. Use traces and profiling in test environments to isolate true bottlenecks.

### 13.3. Layered Inspection

1. Client/load generator: offered rate, dropped iterations, networking.
2. Gateway/network: connections, TLS, routing, rate limits, queues.
3. Application: CPU, memory, GC, thread pools, locks, request times.
4. Data layer: queries, indexes, locks, IOPS, connections, replication.
5. Messaging: partitions, consumer lag, retries, DLQs, oldest age.
6. External dependencies: latencies, errors, quotas, throttling.
7. Business layer: completion, duplicates, pending, unknown, reconciliation.

### 13.4. Verifiable Improvement Actions

Each action states hypothesis, change, expected metric improvement, risks, and retest plan. Adding an index may cut query latency yet raise write overhead; raising consumer concurrency may drain queues faster yet boost DB pressure. Verify trade-offs rather than optimizing one metric blindly.

## 14. Practice Scenarios and Exercises

### Scenario A – Finding Limits Under Normal Load

**Context:** Service experiences steady traffic growth from new tenants.

**Practice:** Build a representative workload mix, run stepped load tests, and measure completed throughput, p95/p99, error rates, saturation, and business completion.

**Questions:** Which metric shifts first? What load meets SLOs? Do results hold steady across repeated runs?

**Evidence:** Test plan, workload profile, run ID, dashboards, summary report, and safe envelope.

### Scenario B – Post-Campaign Spike

**Context:** Traffic jumps severalfold briefly before subsiding.

**Practice:** Run spike tests; observe autoscaling delay, queues, rate limits, and recovery. Confirm backlogs do not linger post-spike.

**Questions:** Is pre-scaling needed? Where does admission control engage? How long does queue drain take?

### Scenario C – Slow Provider and Retry Storm

**Context:** Payment provider slows down and returns throttling errors.

**Practice:** Run controlled fault injection in sandbox, increase load, and observe timeouts, retry budgets, circuit breakers, unknown outcomes, and queue growth.

**Questions:** Do retries amplify load? When do breakers open? Which transactions require reconciliation?

### Scenario D – Losing a Zone Under High Load

**Context:** One availability zone stops serving traffic.

**Practice:** Run failover-under-load in an approved environment; measure surviving capacity, traffic shifts, latency, and error rates. Check priority workloads and N-1 limits.

**Questions:** Does the safe limit drop? Are lower traffic ceilings or load shedding needed?

### Scenario E – Queue Backlog After Recovery

**Context:** Dependency recovers while a large backlog remains.

**Practice:** Reduce ingress load, step up consumer concurrency, measure drain rates and downstream saturation; verify idempotency and business reconciliation.

**Questions:** Which concurrency drains fastest without overloading the DB? When do backlogs return to baseline?

## 15. Documenting Results and Updating Operating Limits

### 15.1. Minimum Test Report Contents

Reports should cover:

- Objectives and test questions.
- Service/version/configuration/environment.
- Workload model, dataset, and load generators.
- Test types, stages, durations, and run IDs.
- Offered/admitted/completed/rejected/failed rates.
- Latency distributions, errors, saturation, and queues.
- Dependency/provider behaviors.
- Business invariants and reconciliation results.
- Whether stop conditions triggered.
- Bottlenecks, assumptions, and extrapolation limits.
- Safe operating envelope, headroom, and degraded-mode limits.
- Owners, reviewers, action items, and review triggers.

### 15.2. Test Plan Template

```yaml
load_test_plan:
  id: <test-id>
  service: <service-name>
  environment: <approved-performance-environment>
  version: <artifact-version>
  owner: <service-or-performance-owner>
  approver: <authorized-approver>
  objective: <question-to-answer>
  workload:
    model: <open-or-closed>
    request_mix: <mix-reference>
    arrival_rate: <rate-profile>
    concurrency_limit: <maximum>
    burst_profile: <profile-or-none>
    dataset: <synthetic-dataset-reference>
  acceptance:
    latency: <p95-p99-target>
    error_rate: <target>
    business_completion: <target>
    queue_age: <target>
    invariants: <validation-reference>
  guardrails:
    max_duration: <duration>
    max_rate: <rate>
    stop_conditions:
      - <measurable-condition>
  telemetry:
    dashboards: <references>
    alerts: <references>
  cleanup: <procedure-reference>
```

### 15.3. Safe Operating Envelope Template

```yaml
safe_operating_envelope:
  service: <service-name>
  version: <validated-version>
  configuration: <config-reference>
  topology: <replica-zone-region-reference>
  workload_profile: <mix-and-dataset-reference>
  validated_conditions:
    sustainable_arrival_rate: <rate>
    max_concurrency: <count>
    sustained_duration: <duration>
    p95_latency: <measured-value>
    p99_latency: <measured-value>
    error_rate: <measured-value>
    business_completion: <measured-value>
  degraded_mode:
    failure_condition: <n-1-or-dependency-degraded>
    safe_traffic_ceiling: <rate>
    disabled_features: <feature-list>
  protection:
    admission_control: <threshold-and-owner>
    rate_limit: <policy-reference>
    backpressure: <queue-policy>
    load_shedding: <priority-policy>
  stop_conditions: <dashboard-or-runbook-reference>
  evidence: <test-report-and-run-id>
  reviewed_by: <service-platform-business-owners>
  review_trigger: <date-or-change-event>
```

### 15.4. Post-Enforcement Monitoring

After applying rate limits, autoscaling, queue policies, or traffic ceilings, monitor production per change plan. Compare offered/admitted/completed rates, latency, rejection rates, customer impact, and error budgets. Overly tight limits reject legitimate traffic; overly loose limits fail to protect the service. Adjustments require evidence and approval.

## 16. Evidence for Operational Readiness Reviews

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Workload model | Request mix, arrival/concurrency, bursts, tenant skew, dataset | Service/business owners confirm representativeness |
| Test environment | Topology, resources, quotas, production differences | Review parity and extrapolation limits |
| SLIs/SLOs | Metric definitions, thresholds, business invariants | Verify queries, denominators, and synthetic journeys |
| Test execution | Scripts/versions, run IDs, stages, generator metrics | Reproduce a representative run |
| Performance results | Offered/completed throughput, latency, errors, saturation | Analyze timelines and bottlenecks |
| Safe envelope | Sustainable limits, headroom, N-1/degraded ceilings | Compare against workload forecasts and failure modes |
| Protection controls | Admission control, rate limits, backpressure, load shedding | Controlled threshold-breach tests |
| Observability | Dashboards, alerts, runbooks, paging | Synthetic threshold breach reaching right recipients |
| Recovery | Queue drain, dependency recovery, data reconciliation | Post-spike/provider-failure rehearsals |
| Governance | Owners, approvals, stop conditions, review triggers | Check change records and authority |

### 16.1. Readiness Criteria

Safe serving capacity can be deemed ready when:

- Workload models represent realistic mixes, peaks, bursts, and dependencies.
- SLIs/SLOs, business completion, and invariants are clearly defined.
- Test environments and production differences are documented.
- Load tests measure offered, admitted, and completed throughput.
- Bottlenecks and saturation points are verified with repeatable evidence.
- Safe operating envelopes state conditions, headroom, and degraded limits.
- Admission control/rate limits/backpressure/load shedding are tested over limits.
- Autoscaling, quotas, and dependency capacities are evaluated.
- Stop conditions, owners, dashboards, alerts, and runbooks are ready.
- Results trace to exact versions, configs, datasets, and test runs.
- Re-evaluation triggers exist for traffic, topology, owner, or dependency shifts.

Knowing only the crash point without defining sustainable capacity, headroom, and critical-journey protections is insufficient to set production limits.

## 17. Practice Checklist

### Before Testing

- [ ] Objectives, scope, and questions documented.
- [ ] Workload mix and peak profiles confirmed by owners.
- [ ] SLIs/SLOs, business invariants, and acceptance thresholds clear.
- [ ] Correct environment, version, config, and synthetic dataset ready.
- [ ] Load generators have adequate capacity.
- [ ] Provider sandboxes and egress guardrails confirmed.
- [ ] Max rates, durations, concurrency, and stop conditions set.
- [ ] Monitors, dashboards, alerts, and cleanup owners ready.

### During Testing

- [ ] Offered/admitted/completed rates monitored.
- [ ] p95/p99, errors, and business completion tracked on dashboards.
- [ ] CPU/memory/GC/pools/DB/queues/dependencies observed.
- [ ] Ramp-up and steady-state phases follow plan.
- [ ] Zero unhandled dropped iterations or generator bottlenecks.
- [ ] Stop conditions triggered promptly if needed.
- [ ] Zero out-of-scope side effects.

### After Testing

- [ ] Queue drains and cooldowns completed.
- [ ] Business invariants, duplicates, and reconciliation verified.
- [ ] Bottlenecks and saturation points backed by evidence.
- [ ] Safe envelope/headroom/degraded limits documented.
- [ ] Test artifacts, run IDs, configs, and reports archived.
- [ ] Action items have owners, deadlines, and acceptance criteria.
- [ ] Dashboards, alerts, rate limits, and runbooks updated if needed.
- [ ] Re-test triggers defined for workload or dependency shifts.

## 18. Common Mistakes

**Reporting max RPS alone.** RPS omits request mix, latency, errors, and business correctness. Report workload envelopes and completed throughput alongside SLIs.

**Using average latency.** Tail latency can spike while averages look low. Track p95/p99 by route and dependency.

**Skipping bursts and tenant skew.** Average traffic hides peaks and hot tenants. Use representative workload profiles.

**Relying solely on closed workloads.** Slowing services throttle generator rates and mask backlogs. Match open/closed models to real traffic.

**Letting load generators bottleneck.** Offered load stalls and teams mistakenly blame the service. Monitor generator usage and dropped iterations.

**Testing on tiny datasets.** Cache hits and query plans diverge from production. Use representative synthetic datasets and document differences.

**Running until the system crashes.** Risks damaging environments or shared dependencies. Set max rates, stop conditions, and stop authority beforehand.

**Adding replicas without checking downstream.** Databases/providers still bottleneck and overload faster. Assess end-to-end capacity.

**Skipping failure-under-load tests.** Healthy totals hide capacity after zone loss. Establish N-1/degraded limits.

**Infinite retries when dependencies slow.** Retry storms multiply load. Set timeouts, backoff, jitter, retry budgets, and idempotency.

**Flat queue counts masking climbing oldest age.** Consumers may miss business deadlines. Track queue age and completion.

**Skipping business invariant checks.** High throughput can still duplicate or drop transactions. Reconcile state and side effects.

**Updating limits without updating runbooks.** On-call misses thresholds and actions. Link limits to alerts, owners, and procedures.

## 19. Maintaining Operating Limits Over the Service Lifecycle

Safe operating envelopes must be revisited whenever traffic forecasts, request mixes, tenant counts, data volumes, topologies, instance types, autoscaling, SLOs, or dependencies change. After saturation incidents, compare actual load against the envelope to spot wrong assumptions. After code optimizations or capacity upgrades, re-run equivalent profiles to confirm updated limits.

The service owner approves workload envelopes and business impacts; SRE/performance owners design tests and analyze results; platform/database/broker owners confirm per-tier capacities; dependency/vendor owners confirm quotas and behaviors; operations/on-call owners maintain dashboards, alerts, runbooks, and stop actions; business owners confirm priorities and degraded modes. Approvers must appear in test/change records.

Watch production metrics for drift: offered/completed throughput, p95/p99, error budget burn, saturation, queue ages, throttling, and rejection rates. Alert before touching safe limits, not only after outages start. When watch thresholds cross, review forecasts and prepare scaling/limits; when stop thresholds trip, enforce admission control, load shedding, or incident procedures per runbooks.

Communicate limits clearly to release teams and on-call: which workloads were tested, normal/degraded traffic ceilings, load-shedding triggers, who may adjust quotas, and what evidence is required before raising limits. Keep service catalogs, capacity plans, and ORR evidence current so teams never rely on stale figures outside tested assumptions.

Load testing adds value when observations become concrete operational actions. With representative workload models, clear SLIs/SLOs, guarded tests, identified saturation points, and rehearsed protections, teams can enforce safe operating limits, preserve headroom, and safeguard critical business journeys as demand grows or dependencies degrade.
