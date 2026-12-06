# Deployment Strategies

## Exposing Changes to a Portion of Traffic with the Canary Strategy

Canary deployment is a strategy that exposes a new version to a small share of traffic or a preselected group of users, observes its behavior under real-world conditions, and gradually widens exposure if metrics remain within targets. If signs of degradation appear, the team halts the rollout and limits impact by shifting traffic back to the stable version.

Canary helps uncover defects that only surface in production: configuration differences, real load, real data, client behavior, external integrations, or characteristics of a specific user group. Changes are tested on a small scale before becoming the version serving the entire system.

Canary does not automatically make a release safe. Its effectiveness depends on cohort selection, traffic routing, telemetry quality, observation duration, promote/abort criteria, and recoverability. If the canary group is unrepresentative, metrics cannot distinguish versions, or rollback is incompatible with written data, even a small traffic share can still pose major risk.

Within **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, canary is a rollout control mechanism: the new artifact is deployed alongside the stable version, receives a slice of traffic, and is evaluated through technical and business signals before increasing traffic.

### 1. How Does Canary Deployment Work?

A service running the stable version can be called `stable`. The team deploys one or a few replicas of the new version, called `canary`. The system routes a fraction of requests to canary while the remainder continues going to stable.

For example, the service might start with 95% of requests to stable and 5% to canary. After verifying startup, readiness, errors, latency, and business metrics over a sufficiently representative period, the team can raise canary to 10%, 25%, 50%, and 100%. These percentages are illustrative; step sizes and wait intervals must reflect risk, traffic volume, and system observability.

General flow:

~~~mermaid
flowchart TD
    A["Build and test artifact"] --> B["Deploy canary alongside stable"]
    B --> C["Verify startup and readiness"]
    C --> D{"Canary ready?"}
    D -->|No| X["Stop rollout and investigate"]
    D -->|Yes| E["Shift a share of traffic to canary"]
    E --> F["Measure errors, latency, resources, and business metrics"]
    F --> G{"Guardrails met within observation window?"}
    G -->|Yes| H["Increase traffic share"]
    H --> I{"Reached 100%?"}
    I -->|No| F
    I -->|Yes| J["Confirm new version"]
    G -->|No| K["Stop increasing traffic, shift traffic back to stable"]
    K --> L["Investigate and choose rollback or roll-forward"]
~~~

Throughout the process, stable and canary may serve requests simultaneously. This requires both versions to be compatible with the same data, APIs, message schemas, and supporting services while running in parallel.

### 2. Distinguishing Canary from Other Release Approaches

Canary is often compared with rolling deployment, blue-green deployment, A/B testing, and feature flags. They can be combined, yet they address different goals.

| Approach | How It Works | Primary Goal | Key Distinction |
|---|---|---|---|
| Rolling deployment | Gradually replaces old replicas with new replicas | Update instances with low disruption | Fraction of new instances does not necessarily equal fraction of new traffic |
| Blue-green deployment | Prepares two environments, then switches traffic from blue to green | Switch between two environments with a rollback point | Usually switches in one or a few large steps; canary can test smaller ratios |
| Canary deployment | Exposes a traffic share or cohort to the new version, then ramps up | Limit blast radius and assess risk in production | Promotion depends on signals from the canary group |
| A/B testing | Splits users into variants to compare outcomes | Evaluate product or behavioral impact | Focuses on hypotheses and experiment outcomes, not just technical stability |
| Feature flag | Toggles features via config or runtime flags | Control features independently of artifact deployment | Can define cohorts, but does not replace infrastructure rollout controls |

A single rollout might use blue-green for two environments while using weighted routing to canary on green. Feature flags can also restrict a new feature to a cohort even after the artifact is deployed to many replicas.

Technical canarying and A/B testing can share bucketing mechanisms, yet their decision criteria must remain separate. Canary ensures errors, latency, saturation, and system correctness do not degrade. A/B testing requires experimental measurement design to evaluate a product hypothesis; a variant can boost conversions while still failing reliability requirements.

### 3. Choosing the Canary Unit: Request, User, Session, or Tenant

A traffic percentage only makes sense when you know the unit by which traffic is split. Several grouping units exist:

- **By request:** each request is chosen independently or by weight. Suits stateless requests when both versions are compatible.
- **By user:** a user is assigned to stable or canary so visits stay consistent.
- **By session:** requests within the same session stay in one group to avoid bouncing between versions.
- **By tenant/organization:** a tenant is assigned to a group. Useful in SaaS when testing on specific customers or organizations.
- **By region, cluster, or device group:** limits geographic scope or client types.
- **By header/cookie/claim:** the gateway or service mesh selects a version based on verified attributes.

| Grouping Unit | Benefits | Risks or Limitations |
|---|---|---|
| Request | Flexible distribution, easy to hit target request share | Same user may hit multiple versions within one flow |
| User | Consistent per-user experience | Heavy users skew request volume, making request share differ from user share |
| Session | Keeps interactive flow on the same version | Long sessions can keep traffic on canary longer and skew distribution |
| Tenant | Easy to control customer scope and support tracking | Large tenants can dominate workload; tenant count may be small |
| Region/zone | Limits blast radius geographically | Regional infrastructure and behavior differences can introduce bias |

The grouping unit must align with data and state boundaries. If the first request creates an order and the next reads it, crossing two incompatible versions can cause errors. In that case, user/session affinity or cross-version compatibility design may be required.

When using tenants as the canary unit, pick tenants based on comparable traits: size, usage level, enabled features, region, and workload type. Selecting only internal or tiny tenants may fail to reflect typical production behavior.

### 4. Routing Traffic to Canary

Canary requires a routing mechanism capable of selecting stable or canary. That mechanism may live in:

- Load balancer or ingress controller.
- API gateway or edge proxy.
- Service mesh sidecar or gateway.
- PaaS platform traffic router.
- Client-side routing inside the application, if clients are controlled and updatable.

Common mechanisms:

**Weighted routing.** Assign weights to backends or route groups, such as stable 95 and canary 5. The router uses weights to pick destinations. Check whether weights apply per request, per connection, or another unit.

**Header-based routing.** Requests carrying a gateway-trusted header go to canary. Useful for smoke tests or internal testers. Headers must be authenticated or stripped and added by the gateway; never let external clients attach headers to bypass policy.

**Cookie-based routing.** A cookie assigns users to a cohort and keeps the selection sticky across requests. Secure cookies, set expirations, and handle cases where the canary backend is removed.

**Hash-based routing.** The gateway hashes a user ID, tenant ID, or stable key to pick a group. Ensure keys cannot be easily manipulated by users and yield uniform distribution.

**Region or cohort routing.** A preselected region, tenant, or client group receives canary. Helps cap blast radius, though it may not represent the entire workload.

A critical requirement is tagging stable and canary with clear version metadata. Telemetry must know which release processed each request so the team compares accurately. If the gateway sends 5% of traffic to canary but app logs cannot distinguish versions, result analysis lacks evidence.

### 5. Replica Ratio Does Not Equal Traffic Ratio

Deploying 1 canary replica out of 10 total replicas does not guarantee canary receives 10% of requests. Actual distribution is affected by connection reuse, session affinity, request mix, capacity, and load-balancing algorithms.

Example:

| Allocation | Replica Count | Canary Replica Share | Observed Canary Traffic |
|---|---:|---:|---:|
| One canary, nine stable | 1 + 9 | 10% | May be lower or higher than 10% |
| Two canary, eight stable | 2 + 8 | 20% | May differ from 20% |
| Weighted routing | Not necessarily proportional to replicas | Per provisioned capacity | Follows routing weights, still requires measuring actuals |

If a canary replica has less CPU than stable or is warming up, the same request share can saturate it faster. Conversely, a beefier canary replica may take heavy traffic while looking fine. Therefore, steer traffic with weighted routing if the platform supports it and always measure actual ratios by backend/release.

When canary is a single replica, ensure it has enough resources for test load and does not become a single point of failure. In multi-zone setups, check where canary is scheduled and whether it survives a zone issue.

### 6. Designing Traffic Ramp Steps

Increasing traffic in stages helps catch issues before blast radius grows large. A sample schedule might be:

| Stage | Illustrative Canary Share | Objective |
|---|---:|---|
| Smoke/internal | Test requests or internal cohort only | Verify startup, readiness, and basic flows |
| Small canary | 1–5% | Catch severe errors and configuration issues |
| Early expansion | 10–20% | Gather more data and increase request diversity |
| Mid expansion | 25–50% | Verify under substantial load and multiple cohorts |
| Promotion | 100% | Complete transition once guardrails pass |

This schedule is illustrative, not mandatory. High-traffic services may gather enough samples at 1% in minutes; low-request systems or hourly tasks may need longer windows. For high-risk changes, smaller steps and longer observation windows may be appropriate.

Each stage should specify beforehand:

1. Percentage or cohort shifted to canary.
2. Minimum duration or sample-sufficiency condition for evaluation.
3. Guardrail metrics and acceptance thresholds.
4. Person or automation authorized to promote.
5. Abort conditions and actions upon abort.
6. Handling when traffic is insufficient or telemetry is incomplete.

Do not increase traffic merely because a timer expired if sample count is too low, metrics are missing, or a key business flow has not occurred. When evidence is insufficient, hold the ratio or stop the rollout for further assessment.

### 7. Selecting Metrics and Guardrails for Canary

Canary must be evaluated with signals reflecting both technical health and business outcomes. Watching only CPU or HTTP 200 is not enough.

| Category | Suggested Metrics | What to Detect |
|---|---|---|
| Availability | Request success rate, 5xx, timeouts, connection resets | New version fails to serve requests |
| Latency | p50, p95, p99 by route and release | Slower requests or rising tail latency |
| Saturation | CPU, memory, thread/worker pools, connection pools, queue depth | Canary lacks capacity or leaks resources |
| Dependency | Database errors, pool waits, broker publish/consume, cache misses, API failures | New version overloads or breaks dependencies |
| Correctness | Validation failures, duplicates, bad data, mismatches, invariant violations | App returns wrong results even when requests succeed |
| Business | Order creation, payment, login, task completion rates | Core business flows degrade |
| Security | Authentication/authorization failures, policy violations | New version mishandles permissions or identity |

A **guardrail** is a boundary condition the version must obey. For instance, 5xx rate must not exceed a set threshold, p95 must not degrade past acceptable limits, connection pools must not saturate, and transaction success rate must stay within baseline range.

Thresholds must reflect SLOs, baselines, and risk levels. Do not apply one universal number to all services. If baselines fluctuate naturally, use comparison windows and thresholds sensitive enough to catch meaningful shifts without reacting to brief noise.

### 8. Fairly Comparing Canary with Stable

A reliable comparison must control for differences unrelated to the version:

- Same time window or equivalent load conditions.
- Same route, method, request type, and business group.
- Same region/zone, or analyze separately by locality.
- Same user/tenant type or comparable cohorts.
- Identical definitions of success, error, and latency.
- Accurate release/version labels on requests, metrics, logs, and traces.
- Recorded replica counts, capacity, weights, and autoscaling state.

For example, if canary receives heavy order-creation database writes while stable serves cached reads, canary's average latency will be higher even with bug-free code. Compare by route or request class to isolate workload differences from version impact.

Do not average per-replica p95 latencies to estimate group p95. Percentiles cannot simply be added or averaged. Use histograms with matching buckets and aggregate observations properly, or query group-level distributions directly.

For user/session canaries, measure user/session share, request share, and workload volume. Five percent of users can generate 30% of requests if that cohort is more active. That is not necessarily a routing bug, but must be understood when evaluating load and outcomes.

### 9. Sufficient Samples and Observation Time

A small canary may miss rare errors. If a bug occurs in 1 out of 10,000 requests, a phase with only a few hundred requests cannot prove low risk. Likewise, bugs triggered only during end-of-day user actions or scheduled tasks may not surface in short test windows.

When sizing the observation window, consider:

- Minimum requests or transactions for each critical flow.
- Frequency of periodic, batch, or scheduled tasks.
- Metric pipeline delay and ingestion lag.
- Warm-up time for caches, connection pools, and runtime.
- Session lifetime and end-to-end transaction completion lag.
- Load patterns by hour of day, day of week, or business cycle.
- Effects that appear only after data accumulates.

Do not promote simply because canary ran for 10 minutes if no important transactions passed through. Set both minimum duration and minimum sample counts. For changes touching batch jobs, wait at least one batch cycle or run equivalent controlled tests.

Statistical analysis helps separate true signals from noise, but does not replace system understanding. For severe issues such as data corruption, data leaks, or authorization bypass, one confirmed case can warrant aborting without waiting for full sample size.

### 10. Automating Promote and Abort Decisions

A progressive delivery system can analyze metrics automatically and adjust traffic shares. However, automated decisions are only trustworthy when signals, thresholds, and actions have been tested.

**Promote** when:

- Startup and readiness are stable.
- No critical errors or security violations occur.
- Error rate, latency, and saturation stay within guardrails.
- Core dependencies do not degrade due to canary.
- Key business metrics meet expectations.
- Sufficient samples and observation window have been collected.
- Telemetry has enough data to conclude.

**Abort or pause** when:

- Error rate or latency breaches thresholds.
- Correctness errors, data loss, duplicates, or permission violations occur.
- Dependencies are overloaded by the new version.
- Canary fails readiness or restarts repeatedly.
- Metrics are unreliable, lack release labels, or telemetry is disrupted.
- User-impacting incidents occur or risk widening.

Not every signal warrants an immediate rollback. For instance, a minor metric warning might require pausing and investigating. However, security defects or bad data writes require halting new traffic and triggering the corresponding response procedure.

Conceptual state machine:

~~~text
PREPARED
   |
   v
DEPLOYED (canary receiving no traffic yet)
   |
   v
OBSERVING
   |-- guardrail fail / evidence missing --> PAUSED or ABORTED
   |
   | guardrail pass + sufficient samples
   v
PROMOTING (increase traffic)
   |-- guardrail fail --> ABORTED
   |
   | target reaches 100%
   v
PROMOTED (100% traffic)
   |
   v
COMPLETED
~~~

If metrics have no data, do not interpret that as zero errors. Missing evidence must be treated as `UNKNOWN` or `PAUSED` per policy. Automation should never promote when it cannot distinguish stable from canary.

### 11. Stopping Rollout and Recovering the Version

When canary fails, the first action is typically halting traffic expansion and shifting traffic back to stable. Next steps depend on the error type:

1. Stop promotion and lock further routing changes.
2. Reduce canary traffic to 0 or the planned isolation level.
3. Stop creating additional canary replicas if that increases risk.
4. Drain in-flight requests/connections; avoid abrupt cuts when avoidable.
5. Confirm stable is healthy and has capacity to absorb returned traffic.
6. Inspect data, messages, and side effects generated during the canary window.
7. Decide whether to roll back the artifact, roll forward with a fix, or keep canary isolated for debugging.
8. Record timestamps, traffic shares, metrics, release digests, and actions taken.

Shifting traffic back to stable does not mean every impact of canary was undone. The new version may have written data, published messages, sent emails, called external APIs, or created transactions. Inspect these side effects and determine whether business compensation is needed.

Application rollback can also fail if database or message schemas changed incompatibly for the old version. Keep migrations backward compatible while stable and canary coexist. Some changes require rolling forward rather than restoring the old artifact.

### 12. Data and Dependency Compatibility in Canary

Canary typically runs alongside stable, so both versions read/write data and call shared supporting services. Before deploying, check:

- Are APIs and message schemas compatible between both versions?
- Can stable read data written by canary?
- Can canary read legacy data created by stable?
- Does any migration destroy columns, indexes, or fields stable still needs?
- Do both versions share the same meaning for feature flags and config?
- Can consumers process messages from both versions?
- Will background tasks or schedulers run twice while both versions operate?

A common strategy is expand-and-contract:

1. **Expand:** add new fields, columns, or schemas so the old version still works.
2. **Deploy compatible code:** deploy the new version capable of reading old and new data.
3. **Migrate/backfill:** migrate data incrementally and verify.
4. **Promote:** finish rollout once both versions are compatible.
5. **Contract:** remove old fields or structures only after no version uses them and the rollback window has closed.

For message brokers, use compatible schema evolution and control consumer/producer versions. For periodic tasks, ensure only one group is authorized to trigger side effects or use leader/lease/idempotency mechanisms to avoid double execution.

### 13. Canary for Synchronous APIs and Asynchronous Workloads

Canary does not apply only to HTTP requests.

**Synchronous APIs:** traffic is split at the ingress, gateway, load balancer, or service mesh. Monitor request rate, error rate, latency, connection pools, and business outcomes.

**Queue workers:** run a group of new-version workers and control the share of messages they receive. Avoid having stable and canary process the same message; use consumer groups, partition assignment, or routing keys as supported by the broker.

**Batch jobs:** run canary on a limited dataset or partition, compare outputs, and check idempotency before expanding.

**Event producers:** emit messages in the new schema to a test topic or shadow consumer before entering the main stream. Avoid sending duplicate side effects to users.

**Scheduled jobs:** control leader election or locking so stable and canary do not simultaneously run a transaction-creating schedule.

For asynchronous workloads, the share of messages reaching canary may not reflect CPU share or processing duration. Large messages or hot tenants can create skew similar to session affinity. Measure by message type, partition, retries, and completion time.

### 14. Shadow Traffic and Its Limitations

Shadow traffic (mirroring) copies a fraction of production requests to the new version for observation without returning the new version's responses to users. Stable remains the authoritative response source.

Shadowing is useful when checking compatibility, latency, or processing behavior on real requests before canary serves real traffic. However, shadow is not the same as canary:

- Mirrored requests can execute write logic and produce side effects unless blocked or isolated.
- The shadow version may read live data, requiring appropriate access controls.
- Shadow responses are typically unused by clients, so user experience is not fully evaluated.
- Load increases from processing requests twice; bound mirror rate and capacity.
- Requests containing tokens, personal data, or sensitive fields must be protected when duplicated.

Only mirror safe requests or use simulation modes that block side effects. Shadowing complements testing; it does not replace canary when evaluating actual served responses.

### 15. Example: Canary for orders-api

Suppose `orders-api` runs version 2.4.0 and the team wants to deploy 2.5.0. The new version updates shipping fee calculation and optimizes database queries.

**Preparation:** the pipeline builds artifact 2.5.0, records its digest, and runs tests and scans. The team confirms the database schema was expanded so 2.4.0 still reads it. The gateway can route by cookie cohort and tag release labels in telemetry.

**Internal check:** deploy one 2.5.0 replica, wait for startup/readiness, run smoke tests, and check read-only queries. Production traffic still goes to 2.4.0.

**5% Canary:** assign 5% of the user cohort to 2.5.0 for a window covering a representative number of orders. Monitor 5xx, p95, CPU, database pool waits, order creation success rate, and shipping fee variance against rules. If metrics hold and data suffices, expand to 10%.

**25% Canary:** broaden exposure and inspect across tenant groups, regions, and order types. If database pool waits climb while error rates stay flat, pause to inspect query load before expanding further.

**Hypothetical abort:** if a batch of orders receives wrong fees, halt promotion, shift traffic back to 2.4.0, and isolate 2.5.0. Inspect orders created during the canary phase, determine whether adjustments or refunds are needed, and roll forward with a fix. Shifting traffic back to stable does not automatically fix orders already written.

**Completion:** after guardrails pass across stages, shift 100% traffic to 2.5.0. Continue post-promotion monitoring and save release digest, stage percentages, observation windows, analysis outcomes, and approvers. Old schema structures are contracted only after the rollback window closes.

### 16. Risks That Lead Canary to False Conclusions

**Unrepresentative cohort.** Picking only internal staff or a tiny tenant yields data unreflective of real load and behavior.

**Sample too small.** Rare bugs or single-flow defects go unseen. Define sufficient samples per critical transaction.

**Traffic share differs from cohort share.** A small set of active users can generate most requests. Measure user/session share, request share, and workload share.

**Different request mixes.** Stable and canary handle requests with different costs. Compare by equivalent routes, operations, or cohorts.

**Session affinity pinning users to old groups.** Some users may not switch to canary or may stay on canary longer than intended. Measure cohort assignment and affinity hits.

**Metrics missing release tags.** Stable and canary telemetry gets mixed, making outcomes impossible to attribute per version.

**Delayed or lost telemetry.** Analytics may lag behind promotion decisions. Missing data must be treated as insufficient evidence.

**Canary load too low.** A single replica getting tiny traffic may hide connection-pool, memory-leak, or saturation bugs that surface only under load.

**Spillover into shared dependencies.** Canary can emit heavy queries or messages that slow down stable too. Comparing per-version error rates alone can miss shared degradation.

**Unsafe rollback.** The new version altered data or side effects such that stable cannot proceed cleanly. Design compatibility before rollout.

### 17. Protecting the System When Canary Fails

A canary plan should predefine actions on failure:

- Stop automatic traffic increases.
- Set canary to 0% or the defined isolation state.
- Keep enough capacity on stable to absorb returned traffic.
- Do not delete canary immediately if logs, traces, or state are needed for investigation.
- Drain in-flight requests and handle connection/session affinity.
- Inspect queues, messages, database writes, and side effects.
- Disable or revoke feature flags if the defect lies in a feature.
- Execute rollback or roll-forward per data compatibility.
- Notify on-call teams and the release owner.
- Save evidence, timestamps, and decisions for post-incident review.

If canary impacts shared dependencies, shifting traffic back to stable alone may be insufficient. Verify whether queries, messages, or connections initiated by canary are still running. For workers, pausing consumers or stopping producers may be needed to keep bad data out of failing flows.

### 18. Security in Canary Routing

Canaries often use headers, cookies, or tenant metadata to select versions. These attributes must be protected:

- The gateway should strip client-supplied routing headers before adding trusted internal headers.
- Do not use raw user IDs or sensitive data as public routing keys.
- Sign or encrypt affinity cookies if they hold routing info; set `Secure`, `HttpOnly`, and `SameSite` appropriately.
- Only authorized groups should enable internal cohorts or force requests onto canary.
- Logs and metrics must not record tokens, session cookies, or unnecessary personal data.
- Routing policies require auditing, versioning, and clear ownership.
- Canary must enforce the same TLS, authentication, authorization, and network policies as stable.

Never let an unauthenticated header allow users onto an experimental version with different configuration or non-production data. Internal testing paths must be gated by explicit identity and policy.

### 19. Auditable Canary Process

To explain why a version was promoted or aborted, each canary run should record:

- Service, environment, and release identifier.
- Artifact digest and source revision.
- Stable and canary versions.
- Cohort selection mechanism and target traffic percentages.
- Actual traffic share over time.
- Observed users/sessions, requests, and workload counts.
- Guardrail metrics, baselines, thresholds, and evaluation windows.
- Readiness and dependency health states.
- Automated or manual analysis outcomes.
- Person or automation deciding promote, pause, or abort.
- Timestamps of routing changes and recovery actions.

These records support incident investigation and release comparisons. Avoid storing raw session IDs, auth cookies, or sensitive payloads just for rollout analysis.

### 20. Common Misconceptions

**Assuming 5% of replicas equals 5% of traffic.** Instance ratio does not guarantee request ratio. Use weighted routing and measure actual traffic.

**Assuming canary only needs to run for a few minutes.** Observation windows must cover enough requests, business flows, and representative task cycles.

**Assuming zero errors means the version is safe.** Metrics might be missing, samples too small, or cohorts unrepresentative. Verify correctness and sufficiency of evidence.

**Confusing canary with A/B testing.** Canary evaluates operational safety and release quality; A/B testing evaluates product hypotheses. They may share bucketing mechanisms, but their criteria differ.

**Assuming rollback is merely shifting traffic back.** Data, messages, and side effects created by canary may remain. Plan cleanup after halting traffic.

**Assuming canary cannot affect stable.** Both versions may share databases, caches, brokers, and external APIs. Load or bugs from canary can affect the entire service.

**Assuming aggregate metrics suffice for promotion.** Faults may concentrate in one route, tenant, region, or replica. Break down metrics along meaningful slices.

**Assuming automation can promote on missing data.** `UNKNOWN` is not `PASS`. Missing telemetry must pause or stop per policy.

### 21. Pre-Canary Checklist

Before sending production traffic to a new version, the team should confirm:

- [ ] Artifact has an immutable digest, source revision, and clear test results.
- [ ] Stable and canary can coexist with compatible schemas, APIs, and messages.
- [ ] Appropriate cohort unit is chosen: request, user, session, tenant, or region.
- [ ] Routing mechanism can tune ratios, measure actual traffic, and stop rapidly.
- [ ] Header/cookie/tenant routing is authenticated and cannot be spoofed by clients.
- [ ] Canary has sufficient capacity and appropriate distribution across zones/regions.
- [ ] Startup, readiness, and smoke tests pass before accepting traffic.
- [ ] Metrics separate stable/canary by release, route, and cohort.
- [ ] Technical, business, and security guardrails have concrete thresholds.
- [ ] Sample size and observation window are sized by volume, tasks, and risk.
- [ ] Request mixes and equivalent cohorts can be compared fairly.
- [ ] Promote, pause, and abort criteria exist; missing data never counts as passing.
- [ ] Stable has enough capacity to take traffic back if canary stops.
- [ ] Plans exist for draining, session handling, and side effects.
- [ ] Data and message migrations are compatible with both stable and canary.
- [ ] An owner is assigned for monitoring, decisions, and communication on rollout failure.
- [ ] Rollout evidence is saved without secrets or unnecessary personal data.

### Conclusion

Canary deployment bounds risk by exposing a new version to a portion of traffic or a cohort, observing results, and expanding gradually. To make canary valuable, teams must select the right grouping unit, steer traffic controllably, compare stable and canary on equivalent data, collect enough samples, and define explicit guardrails. The process must also address shared data, dependencies, sessions, async workloads, and side effects during rollback. When every promote or abort decision rests on evidence and clear ownership, canary becomes a controlled release mechanism rather than merely sending a small slice of traffic to a new version.
