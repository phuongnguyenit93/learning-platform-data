# Selecting Operationally Meaningful Control and Treatment Groups

> **Chapter:** Canary Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary based on downtime, resource, and risk requirements. Learners practice shifting traffic, checking health, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of the **control (stable) group** and the **treatment (canary) group** in a Canary release.
2. Select an appropriate assignment unit: request, session, user, tenant, region, partition, or worker group.
3. Design a treatment group representative enough of real behavior and load while limiting blast radius if the new version has bugs.
4. Use stratification, randomization, or consistent routing to avoid bias when comparing the two groups.
5. Choose appropriate health metrics, business metrics, denominators, and observation windows.
6. Distinguish Canary for release safety from A/B testing for product change evaluation.
7. Build a plan to ramp up, pause, roll back, or expand a release based on evidence.

## 1. Why do we need a control group and a treatment group?

Canary is a way of exposing a new version to a portion of traffic or workloads before expanding to the entire system. During that time, the stable version continues serving the rest. Running concurrently provides an opportunity to compare the behavior of both versions under the same operating conditions.

For example, a search API is running version v1. The development team releases v2 with changes to the ranking algorithm and database queries. If you only look at the system-wide error rate, increased errors in v2 can be masked because most requests still go to v1. If you only check a few manual requests, the operations team may miss high load, edge-case data, or devices with different behavior.

Canary requires two clearly defined groups:

- **Control/stable group:** traffic or workload continuing on the currently stable version, providing a contemporaneous comparison baseline.
- **Treatment/canary group:** the group routed to the new version, where the release team observes errors, latency, resources, and business outcomes.

Overview diagram:

```mermaid
flowchart TD
    A[Eligible traffic] --> B[Assignment rules]
    B --> C[Control group]
    B --> D[Treatment group]
    C --> E[Stable version]
    D --> F[Canary version]
    E --> G[Group-segmented metrics]
    F --> G
    G --> H[Compare in same time window]
    H --> I{Guardrails met?}
    I -->|Yes| J[Increase canary share]
    I -->|No| K[Pause / shift traffic to stable]
    J --> L[Observe again]
    L --> I
```

**Key point:** control and canary must be comparable. If canary only receives lightweight requests, few users, or internal traffic while control handles complex production load, metric differences will not accurately reflect the quality of the new version.

## 2. Distinguishing Canary from A/B testing

Both methods may share traffic-splitting techniques, but their questions and success criteria differ.

| Aspect | Canary release | A/B testing |
|---|---|---|
| Primary question | Is the new version safe and operationally stable to expand? | Which product change yields better outcomes for the chosen goal? |
| Control group | Currently serving stable version | Current experience/control |
| Treatment group | New candidate version | New experience/treatment |
| Priority metrics | No degradation in errors, latency, saturation, dependencies, and business flows | Conversion, engagement, retention, or product metrics |
| Duration | Staged per rollout, can be short if signals are sufficient | Duration needed to reach sample size and observe behavior |
| Decision | Continue, pause, roll back, or forward fix | Pick winner, continue experimenting, or inconclusive |
| Risk focus | Limit blast radius of release bugs | Avoid false conclusions about change impact |

A Canary may monitor conversion, but safety decisions should not rely on conversion alone. A new version might boost conversion while payment failures, latency, or infrastructure costs also climb dangerously.

A/B testing may require randomization, statistical power, and longer runtimes. Canary focuses on operational safety and can stop immediately when guardrails are breached. Do not interpret a short Canary with few samples as a statistically solid conclusion on product impact.

## 3. Choose the assignment unit before choosing the percentage

The assignment unit determines which group receives the new version. This is an important choice because it affects experience stability, comparability, and how side effects are controlled.

### 3.1. Request-level assignment

Each request is independently routed to stable or canary, e.g., 95%/5%.

**Suitable when:**

- Requests are relatively independent.
- A user does not need to stay on the same version.
- The service is stateless or state is stored externally and compatible across versions.
- The main goal is checking request handling, latency, errors, and capacity.

**Risks:**

- The same user may get v1 on one request and v2 on the next.
- Cache keys, cookies, sessions, or response formats may differ between versions.
- Long-lived connections/WebSockets/gRPC streams may stay bound to one backend longer than expected.
- Non-independent requests can introduce bias if an action spans multiple steps.

**Examples:** stateless API gateways, independent search requests, catalog read endpoints.

### 3.2. Session-level assignment

A session is pinned to either stable or canary for the lifetime of the session.

**Suitable when:**

- A user journey consists of multiple related requests.
- Experience consistency is needed within a session.
- A stable session identifier and affinity-capable routing mechanism exist.

**Risks:**

- Sessions may outlive the rollout window.
- Cookies or session stores may be cleared, expire, or change.
- Sticky routing can create uneven load distribution.
- A user opening multiple sessions may enter both groups.

**Examples:** checkout workflows involving cart viewing, coupon application, and payment; multi-step interactive sessions.

### 3.3. User- or tenant-level assignment

A user or tenant is consistently assigned the same version during an experiment phase.

**Suitable when:**

- Consistent experience is needed across multiple sessions.
- User ID or tenant ID can be used to assign cohorts.
- You want to limit Canary by customer or organization group.
- Behavior needs to be reconciled by cohort.

**Risks:**

- A large tenant can generate most of the Canary load even if few tenants are selected.
- User groups with differing behaviors can cause selection bias.
- One tenant may have multiple applications/clients or workloads sharing data.
- User ID is not always available at the ingress layer before routing.

**Examples:** testing a new API version for 2% of tenants, or a pre-selected group of internal accounts.

### 3.4. Region-, cluster-, or partition-level assignment

Routing by geographic region, cluster, shard, queue partition, or worker group.

**Suitable when:**

- You want to isolate deployment scope by topology.
- Regions or partitions can be controlled independently.
- You want to validate dependencies, networking, and capacity in one region before expanding.

**Risks:**

- The Canary region may differ in load, data, or behavior from the control region.
- One partition may contain hot data or a large tenant.
- Regional/cluster incidents can be mistaken for version bugs.
- Changing consumer group/partition assignments can cause imbalance or duplicate processing.

**Examples:** releasing first in a region with moderate yet representative traffic, or a set of partitions sampled across multiple load tiers.

### 3.5. Assignment unit selection table

| Unit | Preserves stable version? | Advantages | What to control |
|---|---|---|---|
| Request | Not guaranteed across requests | Easy traffic splitting | Independent requests, sessions/caches, and connections |
| Session | Within one session | Keeps a journey's experience consistent | Session lifetime, sticky routing |
| User | Across multiple sessions | Clearer user cohort comparison | Identity, multi-device usage, selection bias |
| Tenant | Within organization scope | Limits impact per customer | Tenant size and load distribution |
| Region/cluster | By region/cluster | Isolates topology and infrastructure | Regional, data, and network differences |
| Partition/queue | By stream or shard | Fits consumers and streams | Ordering, ownership, replay, skew |

There is no single best unit for every system. Choose the smallest unit that still preserves business semantics and observability. If a user requires a consistent experience, do not randomize every request simply because router configuration is easier.

## 4. Criteria for selecting an operationally meaningful treatment group

A good Canary group must simultaneously **limit risk** and **be representative**. If you only choose tiny traffic that differs completely from production, the team may miss bugs. If you pick a group that is too large or involves sensitive data/side effects, bugs can cause significant damage.

### 4.1. Representativeness of traffic and behavior

Evaluate whether the Canary group covers important characteristics:

- Commonly used request types and endpoints.
- Payload sizes, record counts, and query complexity.
- New/returning users, small/large tenants, permissions, and account types.
- Web/mobile/API clients and supported client versions.
- Regions, timezones, languages, and network conditions.
- Peak traffic, off-peak traffic, and bursts.
- Success paths, errors, retries, timeouts, and edge-case data.

It is not necessary to include every rare edge case in the first Canary. However, you need to know which important traffic classes the treatment group omits and plan separate checks for them.

### 4.2. Limiting the blast radius

Before picking the group, determine the consequences if the new version fails:

- Could it drop requests or only slow them down?
- Does it write data, charge money, send emails, or fire webhooks?
- Would a bug affect one request, one user, one tenant, or an entire partition?
- Can traffic be flipped back immediately?
- Can written data still be read by the old version?
- Are there quota or rate limits for the Canary group?

For sensitive business flows, start with a small group with minimal side effects or use shadow/dry-run mode if appropriate. However, shadow traffic must block real data writes and side effects; otherwise, it can duplicate transactions.

### 4.3. Sufficient sample size for observation

A Canary group that is too small may not generate enough requests to detect rare bugs or measure latency stably. A larger group improves observability but increases the blast radius.

Consider:

- Requests/second or jobs within the observation window.
- Baseline error frequency and the error increase to detect.
- Latency variance.
- Request success rate per business flow.
- Job processing time and end-to-end journey completion time.
- Count of independent users/tenants, not just request counts.

10,000 requests from one large tenant do not equal 10,000 independent users. If the assignment unit is tenant, the number of tenants and tenant size distribution matter.

### 4.4. Routability and identifiability

A group is only meaningful if the router accurately identifies who belongs where and the system records which version served the request.

Verify:

- Is there a stable assignment key (user/session/tenant/partition ID)?
- Are hash/bucketing rules consistent across all gateways?
- Can a cohort stay on the same version across router restarts or config updates?
- Is the version identifiable in logs, traces, metrics, and response metadata?
- Can health checks, bots, synthetic monitoring, or internal traffic be excluded from analysis samples?
- Can a cohort be reverted to stable immediately when needed?

Do not use sensitive personal data directly as a routing key. Use internal IDs or controlled hashes, and avoid writing user identifiers into metric labels where they cause data leaks and high cardinality.

## 5. Choosing a control group equivalent to the treatment group

### 5.1. Concurrent comparison

Control and treatment should be observed during the same time window to reduce the impact of:

- Hourly traffic variations.
- Marketing campaigns or anomalous events.
- Concurrent dependency incidents.
- Changes in pricing, content, configuration, or data.
- System load and cluster health.

If you compare a morning canary with stable from the previous day, differences may stem from time or load rather than the version.

### 5.2. Randomization or consistent hashing

When units are comparable, randomization reduces sampling bias. In distributed systems, consistent hashing of a chosen ID is commonly used:

```text
bucket = hash(experiment_key + assignment_id) mod 10000

if bucket < canary_basis_points:
    route_to_canary()
else:
    route_to_stable()
```

For example, 500 basis points corresponds to 5%. The exact same algorithm, rule salt/version, and assignment ID must be used at every gateway. Do not change the salt mid-experiment if you want stable cohorts.

**Do not hash by request ID** if the goal is keeping a user or session consistent; each request may land in a different group.

### 5.3. Stratification to avoid sample skew

If traffic has distinct classes, divide it into strata before assigning groups:

- Region: North/South or individual cloud regions.
- Client: web, iOS, Android, partner API.
- User type: new/returning, free/paid, or business tier.
- Tenant size: small/medium/large.
- Request class: read/write, frequent/rare endpoints.
- Traffic class: peak/off-peak hours.

Then select control and canary within each stratum in appropriate proportions. For instance, avoid letting all Canary traffic come from web while control includes mobile and partner APIs.

Stratification does not mean every stratum must have equal counts. Proportions can reflect production distribution, or intentionally oversample a high-risk group while analyzing separately rather than pooling results misleadingly.

### 5.4. Check balance before drawing conclusions

Compare baseline characteristics of the two groups:

| Characteristic | Control | Canary | Question |
|---|---:|---:|---|
| Requests by endpoint | Recorded | Recorded | Do they have the same endpoint mix? |
| Region | Recorded | Recorded | Is one group concentrated in a specific region? |
| Client version | Recorded | Recorded | Is Canary getting newer clients? |
| Tenant size | Recorded | Recorded | Is one large tenant dominating results? |
| Payload size | Recorded | Recorded | Do they share the same size distribution? |
| Read/write mix | Recorded | Recorded | Is the write ratio balanced? |
| Traffic rate | Recorded | Recorded | Which group experiences bursts or different load? |

If groups are noticeably skewed, re-stratify, adjust cohort assignment, or compare within individual strata. Do not try to "fix" results by looking at a single aggregate metric.

## 6. Choosing group size and Canary percentage

### 6.1. Initial percentage is an exposure limit, not a fixed formula

A plan typically ramps up in steps such as:

| Stage | Illustrative candidate traffic share | Objective |
|---|---:|---|
| Smoke / internal | 0.1–1% or controlled internal group | Confirm startup, routing, dependencies, and critical errors |
| Small Canary | 1–5% | Observe errors, latency, saturation, and business flows |
| Expanded Canary | 10–25% | Test additional traffic classes and load levels |
| Near full load | 50% | Evaluate load capacity and behavior with both versions running |
| Promote | 100% | Complete release, continue post-rollout monitoring |

These levels are examples only. For a high-load service, 1% can still be thousands of requests per second; for a low-traffic service, 1% may not yield enough samples for hours. Choose based on request rate, cohort count, risk, and error detection goals.

### 6.2. Balancing sample size and risk

Define two bounds:

- **Meaningful minimum:** enough requests/users/jobs to observe target signals.
- **Maximum acceptable exposure:** the number of requests/users/jobs and business impact tolerable if the candidate fails.

If the minimum exceeds the maximum, do not simply increase Canary share. Reduce side effects, use safe shadow traffic, run synthetic tests, pick a lower-risk flow, or improve instrumentation.

### 6.3. Observation time must follow the business cycle

Do not set duration solely in minutes:

- Synchronous APIs may surface technical errors within minutes if traffic is sufficient.
- Checkout may need tracking until order completion and reconciliation.
- Workers may need to wait for a job cycle or sufficient message volume.
- Nightly batches require waiting for output data and reconciliation.
- Weekly scheduled tasks may need a dedicated test environment so you do not wait a week for signals.

Do not expand before observing key business cycles. If waiting for a full cycle is impossible, document unverified parts and use compensating test measures.

### 6.4. Sample size and statistical significance

For rate metrics such as error or conversion rates, a few successes/failures are insufficient to conclude. Define:

- Control baseline.
- Maximum acceptable degradation (non-inferiority margin or guardrail).
- Sample size and variance.
- Confidence level/power if statistical conclusions are needed.
- How to handle repeated peeking when monitoring continuously.

Operational Canaries typically rely on safety thresholds and anomaly detection rather than full statistical hypothesis tests. If the goal is claiming a change improves conversion, design a proper A/B test instead of concluding from a small Canary.

## 7. Metrics to collect per group

### 7.1. Technical and operational metrics

| Metric group | Examples | Used to |
|---|---|---|
| Availability | Ready/Available, request success | Determine whether candidate serves stably |
| Error | 4xx/5xx, exceptions, timeouts, retries | Detect new or rising errors |
| Latency | p50/p95/p99, duration by endpoint | Identify performance regressions |
| Saturation | CPU, memory, throttling, connection pool | Detect resource exhaustion |
| Dependency | DB latency, cache miss, queue lag | Detect pressure cascading to dependencies |
| Runtime | Restarts, OOMKilled, probe failures | Detect Pod instability |
| Cost | CPU-seconds, memory, request cost | Detect increased resource cost in candidate |

### 7.2. Business metrics and correctness

Depending on the domain, track:

- Checkout completion rate.
- Payment success rate and transactions needing reconciliation.
- Duplicate orders or lost state counts.
- Zero-result searches, malformed results, or search errors.
- Job completion, retry, and dead-letter rates.
- Webhook acknowledgment rate.
- Data integrity, record discrepancies, or schema errors.

Business metrics require clear **denominators**. For example, "10 failed payments" cannot be interpreted without knowing the total payment attempts for each group.

### 7.3. Tagging version and cohort

Logs/traces/metrics should identify at minimum:

- Service and release version.
- Stable/canary cohort or route.
- Region/cluster when applicable.
- Endpoint/request class.
- Business outcome and error status.

Do not include user ID, email, phone number, or sensitive data in metric labels. High-cardinality labels make monitoring systems expensive and slow to query. Use controlled traces/logs for deep investigation; keep only bounded-cardinality grouping dimensions in metrics.

### 7.4. Comparing against baseline and control

Do not compare canary solely against absolute thresholds. For example, 300 ms p95 latency might be normal on one endpoint but terrible on another.

Evaluate against:

1. Control and canary in the same time window.
2. Pre-release baseline at comparable load.
3. Absolute and relative differences.
4. Individual critical endpoints/cohorts, not just aggregates.
5. Impact on dependencies and related services.

If both control and canary see rising errors, the cause may be a shared dependency or general traffic event. If only canary degrades, version involvement is more likely, though cohort skew, node placement, and routing should still be checked.

## 8. Stable cohort routing on Kubernetes or cloud

A basic Kubernetes Service distributes connections to eligible endpoints; it does not natively provide a user/tenant Canary policy with stable cohorts. Choose an appropriate routing mechanism.

### 8.1. Two Deployments and two Services

A common deployment pattern uses two Deployments:

- Stable: runs the currently serving image.
- Canary: runs the candidate image.

Each Deployment has its own Service or is managed by a rollout controller. An ingress, gateway, service mesh, or progressive delivery controller handles traffic steering.

Example with two Services:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
spec:
  selector:
    app: catalog-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-canary
spec:
  selector:
    app: catalog-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The two Services separate stable and canary endpoints. Traffic ratio splitting and cohort routing must be performed by the routing layer in front.

### 8.2. Percentage-based traffic splitting at the gateway layer

Example Istio VirtualService configuration illustrating a 95/5 split:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-stable
          weight: 95
        - destination:
            host: catalog-canary
          weight: 5
```

This is an example of request-level weighted routing. Depending on gateway settings, connection reuse, and routing policies, actual observed percentages may differ from configured weights. It does not guarantee the same user stays in the same group.

### 8.3. Stable routing by user or tenant

To preserve cohorts, the gateway can use an authenticated header/cookie or internal identifier to assign groups. The hash rule must ensure:

- The same user/tenant always receives the same bucket during the experiment.
- Stable/canary selection by bucket is auditable and reproducible.
- Arbitrary client-sent headers are not trusted if they allow users to force themselves into Canary.
- Staff/test traffic exclusion and access controls are supported.
- Percentages can be adjusted without unintended cohort churn.

Example pseudocode logic:

```text
assignment_id = verified_tenant_id
bucket = stable_hash(experiment_salt, assignment_id) % 10000

if bucket < 500:
    route = "canary"
else:
    route = "stable"

record_release_cohort(route, release_version)
```

In this example, 500/10,000 buckets equals 5%. The hash must be implemented consistently at the gateway; do not generate a new random salt per request. Changing the salt mid-rollout can shift users between groups and skew results.

### 8.4. Canary with Argo Rollouts

Argo Rollouts can manage traffic weight steps and pauses between steps via an integrated traffic router. Abbreviated example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
spec:
  replicas: 10
  selector:
    matchLabels:
      app: catalog-api
  strategy:
    canary:
      canaryService: catalog-canary
      stableService: catalog-stable
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - setWeight: 10
        - pause: {}
        - setWeight: 25
        - pause:
            duration: 10m
```

This is an illustrative structure. Traffic routers (e.g., Istio/NGINX/ALB depending on integration), Services, selectors, analysis, and controller permissions must be configured per the documentation of your version. A pause does not inherently determine pass/fail; the operations team or an `AnalysisTemplate` must evaluate metrics before promotion.

## 9. Group design for different workload types

### 9.1. Stateless API

Can be grouped by request, session, or user:

- Request-level fits independent, stateless endpoints with versioned metrics.
- Session/user-level fits multi-step journeys or experiences requiring consistency.
- Endpoint splitting can test a subset of features first, though it is unrepresentative if only low-load endpoints are selected.

Verify API contracts, response schemas, cache keys, and session compatibility while stable and canary run concurrently.

### 9.2. Stateful service and database

Do not arbitrarily split write operations to a new database version if the two versions have incompatible schemas/protocols.

Safer options depending on architecture:

- Canary clients/readers first while keeping writers stable.
- Test on replicas/read-only workloads if replication and consistency allow.
- Use non-mutating shadow queries to compare results.
- Test with synthetic data or an isolated tenant.
- Roll out compatible expand schemas before introducing new code into the write pool.

If a canary database node has a distinct role, monitor replication, quorum, lag, and failover per your DBMS guidelines. Canary traffic does not replace stateful upgrade procedures.

### 9.3. Queue worker and background job

The assignment unit can be a queue, partition, consumer group, or a subset of cohort-tagged messages.

Verify:

- Message schemas are compatible between old and new producers/consumers.
- Ordering and partition ownership are preserved.
- Retries do not create duplicate side effects.
- ACKs/offset commits happen only after durable processing.
- Canary does not monopolize hot partitions or large tenants.
- New consumers can be stopped without losing messages and safely replayed.

Do not treat 5% of Pods as 5% of messages. Message distribution can skew due to partitions, consumer concurrency, and key skew.

### 9.4. Batch and scheduled job

For batch jobs, select a data subset or tenant group for trial runs:

- Pick representative data across sizes, types, states, and relationships.
- Run dry-run mode if supported by the application.
- Write output to an isolated namespace/path for reconciliation.
- Allow only one job to produce real side effects if idempotency is absent.
- Verify runtime, memory, retries, checkpoints, and output completeness.

A batch trial on overly clean data can miss production bugs. Use a masked dataset that preserves distributions and edge cases.

## 10. Practice example: selecting control and canary for a catalog API

### 10.1. Context

A catalog system has:

- 70% requests from web, 20% from mobile, and 10% from partner APIs.
- 60% read requests; 40% write or state-update operations.
- Small and large tenants with vastly different load levels.
- v2 changing search queries and result caching.
- Some older clients still relying on the current response schema.

Goal: verify whether v2 increases latency, API errors, or search inaccuracies before expanding.

### 10.2. Choosing unit and stratification

Select tenant ID as the assignment unit so users within the same tenant do not constantly switch versions. Within each tenant-size and client-mix stratum, hash tenant IDs into buckets. Start with 5% Canary buckets, 95% stable.

Do not simply pick the first 5% of tenants by ID order; that can produce an unrepresentative cohort. Stratify by tenant size, client type, and region, then sample tenants within each stratum.

For very large tenants or partners with special traffic, decide separately: either place one tenant in a closely monitored pilot group, or keep them out of the initial Canary and verify API contracts with a test suite.

### 10.3. Defining metrics

Guardrails:

- HTTP 5xx and timeouts by endpoint/client.
- p95/p99 latency by endpoint.
- Cache errors/misses and database query latency.
- CPU/memory, connection pool, and saturation.
- Anomalous zero-result search rate.
- Response schema validation failure rate.
- Business metrics tied to catalog operations.

Compare stable and canary over the same time window and within the same strata. If canary contains more large tenants, analyze per stratum rather than pooling directly.

### 10.4. Stop and ramp-up rules

- Start with a 5% cohort and observe enough representative requests/tenants.
- If errors/latency breach guardrails or result discrepancies appear, pause traffic increases and revert affected cohorts to stable via the router.
- If a specific stratum fails, hold that stratum on stable and investigate; do not let aggregate metrics hide it.
- Once all guardrails pass and sample size is sufficient, ramp to 10%, 25%, and 50% per plan.
- After promoting to 100%, keep monitoring because new load and cohorts can expose bugs unseen at smaller scales.

Do not expand just because the first 5 minutes were error-free. Duration and sample volume must match business frequency and risk level.

## 11. Common biases when selecting groups

### 11.1. Selection bias

Picking a canary group from internal employees or technical users can yield overly optimistic results: they use newer devices, less legacy data, fewer complex workflows, and interact differently than real customers.

An internal cohort works for initial smoke tests, not full production representation. Follow smoke testing by opening to a stratified production cohort.

### 11.2. Survivorship bias

Analyzing only users who completed a journey omits users who hit errors and abandoned mid-way. Include failed requests/sessions, timeouts, and abandonments using clear definitions.

### 11.3. Unbalanced traffic

Canary may receive fewer write requests, fewer large payloads, or fewer big tenants than stable. Overall latency might look good even if candidate performs worse on a critical segment. Stratify and analyze by endpoint/tenant/client.

### 11.4. Changing multiple factors simultaneously

Changing image, config, schema, feature flags, and routing all at once makes root-cause identification difficult when metrics degrade. Keep changes explainable, record each revision, and separate migrations when needed.

### 11.5. Cross-contamination between groups

Cross-contamination happens when control is affected by treatment or vice versa:

- Both versions write the same cache key using different formats.
- Canary produces messages that stable consumers cannot parse.
- Control users read data mutated by candidate.
- Both groups call a shared dependency overloaded by candidate.
- A request starts on stable, while its callback or job continues on canary.

Evaluate shared state, caches, queues, databases, events, and downstream side effects. If full isolation is impossible, design for compatibility and monitor cross-impact.

### 11.6. Looking at configured percentage instead of actual percentage

A router configured for 5% may yield 2% or 15% actual requests due to connection reuse, sticky sessions, tenant skew, or endpoint distribution. Always measure actual requests and assignment units served by each version.

## 12. Canary runbook: from group selection to decision

### Before starting

- Record release ID, image digest, config revision, and schema version.
- Choose assignment unit and document rationale.
- Define control/treatment, cohort key, hash/bucket, and salt.
- Document strata, exclusion groups, and handling of large tenants.
- Confirm the router can steer traffic, identify versions, and revert traffic to stable.
- Define guardrails, business metrics, denominators, and observation windows.
- Confirm compatibility during dual-version operation and shared state.
- Ensure on-call coverage, dashboards, alerts, and a rollback runbook.

### During Canary

1. Confirm actual traffic ratio and cohort counts.
2. Check that control/canary have comparable composition.
3. Monitor health, errors, latency, saturation, and business outcomes.
4. Inspect by endpoint, region, client, and tenant size.
5. Record checkpoints, observation time, and decisions.
6. Pause or reduce share if guardrails are breached.
7. Do not expand with insufficient samples or unexplained metrics.

### When promoting

- Increase percentage according to predefined steps.
- Verify routing and metrics at each step.
- Upon reaching 100%, retain dashboards and alerts through the post-release monitoring window.
- Store outcomes, anomalies, decisions, and owner in the release record.
- After stabilization, clean up canary config and old revisions per retention policy.

### When rolling back

- Stop sending further traffic to candidate or set weight to 0.
- Confirm stable is healthy and has capacity for 100% traffic.
- Verify routing, session affinity, and connection draining.
- Reconcile requests/jobs handled by candidate and side effects created.
- Check whether data/schemas/messages remain compatible with stable.
- Record root cause, affected cohort scope, timestamps, and recovery evidence.

## 13. Checklist for evaluating a cohort design

| Question | Passing criteria |
|---|---|
| Is the assignment unit clear? | Assignment unit fits business semantics |
| Is the cohort stable? | Same user/session/tenant stays on its designed version |
| Is it representative of production? | Covers key strata and traffic classes |
| Is risk bounded? | Limits on cohort size, side effects, and ability to revert to stable |
| Is control comparable? | Concurrent execution with equivalent composition |
| Are samples sufficient? | Enough requests/users/jobs to evaluate goals |
| Are metrics version-tagged? | Logs/traces/metrics clearly distinguish stable/canary |
| Are business guardrails defined? | Denominators, SLOs, and correctness indicators exist |
| Is shared state handled? | Schemas/caches/queues/events are compatible or isolated |
| Are decisions explicit? | Clear criteria for continue, pause, promote, and rollback |
| Is evidence captured? | Dashboards, release records, routing reports, and checkpoints |

## 14. Self-check questions

**Question 1.** Why shouldn't a Canary group consist only of internal employees to conclude a new version is safe for customers?

*Suggested answer:* Internal employees have different behaviors, devices, data, and usage paths than real customers. They are suitable for smoke tests but not representative of production; expand to a stratified cohort afterward.

**Question 2.** A checkout API consists of multiple sequential requests. Should we randomize each request or assign by session/user?

*Suggested answer:* Generally assign by session or user to keep experience and state consistent. Request-level is only appropriate when requests are independent and the system handles mid-flow version switches compatibly.

**Question 3.** The router is configured for 5% Canary, but metrics show 18% of requests hitting candidate. What should be checked?

*Suggested answer:* Sticky sessions, tenant skew, connection routing, bucket assignment, endpoint mix, and denominator calculation. Measure actual traffic per version rather than trusting configured weights.

**Question 4.** Both Control and Canary show increased database errors at the same time. Can we conclude the new version is the cause?

*Suggested answer:* Not yet. A shared dependency or common load spike may be failing. Compare error increases by version, query mix, connection pools, and node/region; look for evidence of candidate causing cascading impact.

**Question 5.** Why stratify by tenant size or client version?

*Suggested answer:* These groups have different loads and behaviors. Stratification prevents cohort skew, catches bugs isolated to specific segments, and ensures fairer comparisons.

**Question 6.** A 1% Canary has zero errors for a few minutes. Is that enough basis to promote to 100%?

*Suggested answer:* Not necessarily. Sufficient sample volume, business cycles, critical traffic classes, and guardrails are required. A tiny share may not encounter rare bugs or high load.

**Question 7.** Can traffic be shadowed to candidate for validation?

*Suggested answer:* Yes, provided candidate causes no real side effects, does not mutate shared data unintentionally, and results are compared safely. Shadowing is not equivalent to serving real users.

## Conclusion

A Canary is valuable when **control and treatment groups are chosen with the right assignment unit, are representative, comparable, and risk-bounded**. Decide which users/sessions/tenants/requests/partitions must stay consistent; stratify diverse traffic; measure actual percentages; and tag both technical and business metrics by version.

Increase share only when samples are sufficient and guardrails pass. When anomalies appear, keep cohorts controlled, assess shared-state impact, and shift traffic back to stable per the runbook. Canary is not just splitting a request percentage; it is a structured experiment with deliberate design, observation, and evidence-based decisions.
