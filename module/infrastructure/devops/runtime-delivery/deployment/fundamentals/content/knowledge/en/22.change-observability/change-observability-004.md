# Comparing Against Pre-Change Baselines and Control Cohorts

When a new version is deployed, post-release metrics can shift for many reasons: new code, higher traffic, a different request mix, a slow dependency, a marketing campaign starting, or recent infrastructure scaling. Looking solely at post-deploy dashboards makes it hard to tell which shifts are actually tied to the new version. Comparing against a **pre-change baseline** and a **control cohort still running the old version** puts those numbers into proper context.

The baseline shows how the service behaved before the change under similar conditions. The control cohort provides a simultaneous comparison point: during the same time window, a group of workloads or requests continues running the old version. When both new and old groups experience shared traffic, infrastructure conditions, or dependencies, divergence between the two helps reveal signals likely tied to the release.

These two comparisons complement one another without automatically proving causation. To draw sound conclusions, teams must ensure cohorts are comparable, track the right metrics and denominators, control confounding factors, observe for long enough, and record release metadata accurately.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this practice supports canary rollouts, progressive delivery, and decisions to continue, pause, or roll back. The goal is making decisions based on verifiable evidence rather than comparing a single isolated number against a static threshold.

## 1. Why Use Both a Baseline and a Control Cohort?

Evaluating a change raises two distinct questions:

- Is the service currently performing better or worse than before the deployment?
- Over the same time window, does the new version behave differently from the group still running the old version?

The baseline answers the first question. The control cohort helps answer the second.

For example, after deploying version 5.2, p95 latency increases from 180 ms to 230 ms. Looking solely before/after might suggest the new version is slower. However, if during the same period the group running the old version also climbs from 175 ms to 225 ms because the database is under heavy load, the increase may stem primarily from the shared dependency or traffic.

Conversely, if the old-version group stays around 180 ms p95 while the new-version group rises to 230 ms, the new version warrants investigation.

Baseline and control do not replace each other:

- Baselines reveal overall shifts across the service.
- Concurrent controls help separate out shared temporal influences.
- Release analysis still requires context on traffic mix, configuration, dependencies, and business behavior.

## 2. Establishing a Pre-Deployment Baseline

A baseline is a dataset describing normal behavior prior to a change. Do not capture just a single snapshot immediately before deployment, as that moment may be atypical.

A useful baseline should cover:

- A time range representative of traffic cycles.
- Request rate and throughput.
- Latency percentiles such as p50, p95, and p99.
- Error rates by error type and route.
- Business transaction success rates.
- Utilization and saturation of CPU, memory, connection pools, queues, and storage.
- Dependency latency and downstream errors.
- Queue depth, consumer lag, and message age.
- Replica count, resource configuration, and autoscaling state.
- Running release version, artifact digest, and configuration.

The baseline duration depends on service characteristics. An API with relatively steady load may need less history than a system with day/night cycles, weekend patterns, payday peaks, or sales events. Cover load patterns meaningful to the release decision.

### Baselines require context

A single p95 figure is insufficient without knowing request mix and traffic volume. For example, the new version's p95 may rise because the canary receives more complex search requests than the old version. Before comparing, record route, transaction type, region, tenant segment, and relevant load conditions.

Baselines should also record concurrent changes such as database upgrades, cache changes, node pool updates, autoscaler tuning, or dependency updates. When multiple changes happen simultaneously, differences cannot all be attributed to the new artifact.

## 3. Selecting Metrics Tailored to the Change

Not every metric holds equal value for every release. Metrics must reflect the risks a change can introduce.

For example:

| Change type | Metrics to monitor |
|---|---|
| API processing changes | Request rate, p95/p99 latency, 4xx/5xx, timeouts |
| Database query changes | Query latency, lock waits, connection pools, deadlocks, replication lag |
| Worker changes | Queue age, throughput, retries, dead-letter count |
| Cache changes | Hit ratio, miss latency, evictions, backend request rate |
| Routing changes | Error rate by upstream, traffic distribution, connection resets |
| Payment changes | Payment success rate, duplicates, timeouts, reconciliation |
| Authentication changes | 401/403, token exchange failures, auth latency |
| Resource limit changes | CPU throttling, OOMs, restarts, saturation |

Choose a small set of primary metrics alongside guardrails. Tracking too many metrics produces noisy alerts and causes operators to miss critical signals.

## 4. SLIs, SLOs, and Guardrails

An SLI measures service quality, such as request success rate or latency. An SLO is the target for an SLI over a time window. Guardrails are protective criteria used to decide whether a rollout can proceed or must stop.

For example:

- SLI: checkout request success rate.
- SLO: 99.9% of checkout requests succeed within the defined evaluation window.
- Guardrail: canary must not increase error rate past approved limits or push latency past budget.

Guardrails should cover both technical quality and business outcomes. A release can return HTTP 200 while creating incomplete orders, processing duplicate payments, or failing to emit events. HTTP metrics alone miss those failures.

Distinguish long-term SLOs from short-term rollout thresholds. A 30-day SLO may be too insensitive to catch a canary issue in 10 minutes. Burn rates or appropriately short windows can protect rollouts, provided teams avoid overreacting to single meaningless spikes.

## 5. What Is a Control Cohort?

A control cohort is the group of requests, users, tenants, or instances that continues running the old version while the treatment group runs the new version.

A good control cohort should:

- Run in the same environment or equivalent infrastructure conditions.
- Receive traffic with characteristics similar to the new group.
- Share dependencies and configuration if the goal is isolating code impact.
- Exclude feature flags or new behavior under evaluation.
- Be consistently identifiable in telemetry.
- Receive enough traffic to produce meaningful measurements.
- Be maintained long enough to evaluate without keeping outdated versions around unnecessarily.

Controls can be a set of Pods running the old image, a tenant group held on the previous version, or a traffic slice routed to the old deployment. Selection depends on architecture and isolation capabilities.

### The control cohort is not a neglected group

The old version must still be monitored for errors and security. Do not retain a version with severe vulnerabilities merely to serve as a control. For urgent security fixes, drop the old control cohort and rely on historical baselines, shadow traffic, or alternative testing.

## 6. Choosing the Unit of Segmentation

The segmentation unit directly affects comparison quality.

Common options:

- **Instance/pod cohort:** some instances run the new version while the rest run the old version.
- **Request cohort:** a router distributes requests by percentage or attribute.
- **User cohort:** users are consistently assigned to treatment or control.
- **Tenant cohort:** all requests for a tenant belong to one group.
- **Region/zone cohort:** one region runs the new version while another keeps the old version.

No single option is best for every system.

Pod-based splitting is easy to deploy but can skew if new Pods land on different nodes or receive different traffic. User/tenant splitting preserves consistent experience but requires stable routing and data isolation. Region splitting is operationally straightforward in some systems yet easily confounded by geographic, network, and load differences.

Choose units so both groups match on non-treatment factors and outcomes can be measured separately.

## 7. Keeping Cohort Assignment Stable

If a user is routed to the new version on one request and the old version on the next, both user experience and metrics get mixed. A transaction started on the new version and continued on the old version can produce hard-to-explain behavior.

Sticky assignment by user, tenant, or session keeps cohorts stable over time. For stateless requests, routers can use consistent hashing on an appropriate key.

Avoid using sensitive data or guessable values as public cohort keys. Assignment must be controlled and never usable to bypass authorization.

For background workloads, assign worker pools or consumer groups to specific versions. Record which version processed each message and prevent a message from being processed by both cohorts in a way that duplicates side effects.

## 8. Ensuring Comparability Between Groups

Control and treatment should match across factors that influence outcomes:

- Request types and route proportions.
- Region, zone, and network path.
- Instance types and CPU/memory allocations.
- Databases, caches, and dependencies.
- Traffic volume and burst patterns.
- Tenant size and activity level.
- Feature flags and configuration outside the tested change.
- Processing time and load cycles.

If the new version runs on newer, faster nodes while control runs on older nodes, latency differences may come from hardware. If the canary receives small-payload requests while control handles complex requests, the comparison is likewise unfair.

When perfect parity is impossible, document differences and analyze within matching segments. Do not hide confounders by comparing service-wide averages alone.

## 9. Before/After Comparisons Under Identical Definitions

For a baseline to hold value, metric definitions must remain consistent before and after the change.

Ensure identical:

- Measurement units.
- Definitions of successful and failed requests.
- Histogram buckets or quantile calculation methods.
- Time windows.
- Sampling and instrumentation.
- Exclusions for health checks or synthetic traffic.
- Denominator calculations.

For instance, compute error rate as errors divided by eligible requests rather than raw error counts. If traffic doubles, raw error counts may rise even when the error rate stays flat.

For latency, do not compare one route's p95 against an aggregate p95 across diverse routes. Compare matching routes or operation classes before taking weighted summaries.

## 10. Side-by-Side Comparison Between New and Old Versions

During a canary, dashboards should show treatment and control side by side over the same time window and metric definitions.

Illustrative example:

| Metric | Pre-release baseline | Control: old version | Treatment: new version |
|---|---:|---:|---:|
| Requests/sec | 1,000 | 1,180 | 1,175 |
| p95 latency | 180 ms | 205 ms | 218 ms |
| Error rate | 0.20% | 0.24% | 0.62% |
| Checkout success | 99.70% | 99.65% | 99.10% |
| Average CPU | 55% | 62% | 64% |

In this example, current load exceeds the baseline, so control also degraded. However, treatment shows worse p95 and error rate than control, plus lower checkout success. That signals a need to halt expansion and investigate the new version.

These numbers only illustrate how to read the table. In production, verify sample sizes, variance, request distribution, and observation duration before drawing conclusions.

## 11. Using Differences Rather Than Absolute Values Alone

Compute the difference between treatment and control:

\[
\Delta = M_{\text{treatment}} - M_{\text{control}}
\]

For latency and error rate, positive values usually indicate regression. For successful throughput or checkout success, negative values usually indicate regression.

For example, if treatment p95 is 218 ms and control is 205 ms, the difference is +13 ms. If treatment checkout success is 99.10% and control is 99.65%, the difference is -0.55 percentage points.

Distinguish **percentage points** from **relative percentage change**. An error rate rising from 0.2% to 0.4% is a 0.2 percentage point increase but a 100% relative increase. The two expressions carry different operational meanings.

Do not compare raw differences across metrics with different scales without normalizing or explaining them.

## 12. Analyzing Change Over Time: Difference-in-Differences

When pre-change baselines exist for both treatment and control, difference-in-differences (DiD) offers an analytical view:

\[
DiD = (T_{\text{after}} - T_{\text{before}})
      - (C_{\text{after}} - C_{\text{before}})
\]

Where:

- T is the treatment cohort's metric.
- C is the control cohort's metric.
- before is the pre-change window.
- after is the post-change window.

Latency example:

- Treatment before release: 180 ms.
- Treatment after release: 218 ms (+38 ms).
- Control before release: 178 ms.
- Control after release: 205 ms (+27 ms).
- DiD = 38 - 27 = +11 ms.

In this example, treatment's extra increase beyond control's trend is roughly 11 ms, removing shared effects experienced by both groups.

DiD is an analytical tool, not automatic causal proof. Interpret it cautiously, especially if the two groups had differing pre-change trends, traffic mix shifted, or treatment spilled over onto control.

### Assumptions to check

- Both groups had parallel trends prior to the change.
- No unrelated change affected only treatment at the same time.
- Treatment does not directly alter control's outcomes.
- Measurement methods and cohort composition stayed stable across windows.
- Traffic distribution between the two groups did not shift substantially.

If these assumptions fail, treat DiD as a directional signal and supplement it with segment analysis, historical comparisons, or controlled testing.

## 13. Caution with Latency Percentiles

p95 or p99 latency is a quantile of a distribution, not an average. Do not average per-Pod p95 values to estimate cohort p95. Proper aggregation requires histograms or underlying distribution data.

When comparing two cohorts:

- Use identical bucket boundaries when using histograms.
- Check request counts in each bucket.
- Compare matching routes, methods, and operation types.
- Inspect p50, p95, p99, and max where relevant.
- Watch timeouts and cancelled requests.
- Do not inspect only successful-request latency if failed or timed-out requests are excluded from samples.

If treatment has low traffic, p99 can swing wildly. Require enough observations and window duration for quantiles to stabilize. A handful of slow requests may not reflect a lasting trend, whereas sustained tail latency growth significantly degrades user experience.

## 14. Caution with Error Rates and Denominators

Error rates require clear definitions for numerator and denominator requests.

For example:

\[
Error\ Rate = \frac{\text{Failed requests}}{\text{Total eligible requests}} \times 100\%
\]

Clarify whether client 4xx, rate-limit 429, timeouts, retries, cancelled requests, and dependency errors are included. Track categories separately to avoid hiding root causes.

If treatment gets 100 requests with 2 errors, its error rate is 2%. Control gets 10,000 requests with 100 errors, a 1% error rate. A 1 percentage point gap may merit attention, yet treatment's small sample carries much higher uncertainty.

Display both percentages and absolute counts. A low error rate across 10 requests lacks the confidence of the same rate across millions of requests.

## 15. Segmenting to Avoid Traffic-Mix Distortion

Aggregate numbers can mask severe degradation in a specific request group. Segment along meaningful dimensions:

- Route or API operation.
- Region, zone, or cluster.
- Tenant tier or customer type.
- Device type or client version where relevant.
- Payload type or processing complexity.
- Dependency or database shard.
- Application version and configuration.
- Interactive requests vs. batch/background work.

For instance, a new version might show better overall latency because canary receives more cache-hit requests, while payment routes actually slow down. Route-level analysis catches this.

Avoid slicing into so many tiny segments that each holds only a few requests. Pick segments driven by hypotheses and maintain adequate sample sizes.

## 16. Controlling Confounding Factors

A confounder correlates with cohort or time while also affecting the metric, which can cause misattribution.

Examples:

- Autoscaler places treatment on newer nodes while control stays on older nodes.
- A database failover happens mid-rollout.
- Marketing traffic surges and shifts request mix.
- One large tenant gets routed solely to treatment.
- Caches were freshly warmed in one group.
- A dependency upgrades simultaneously.
- A batch job runs against the shared database during measurement.
- Another feature flag is enabled only for treatment.

Ways to reduce confounding:

1. Log all concurrent changes in the release timeline.
2. Keep configuration and infrastructure equivalent when isolating code impact.
3. Compare by route, region, and request type.
4. Check control trends.
5. Repeat observations across appropriate windows.
6. Test separable changes independently.
7. Document limitations when full isolation is impossible.

Eliminating every difference is not always feasible. What matters is recognizing and accounting for them so confidence levels match the evidence.

## 17. Avoiding Control Contamination

Control contamination occurs when the control group is affected by the change under test or inadvertently receives part of the treatment.

Examples:

- Control runs old code but reads shared cache entries written by new code.
- Both versions write to the same schema or table in ways that alter shared data.
- A tenant-level feature flag flips both cohorts onto new logic.
- A new consumer processes messages produced by treatment and mutates shared state.
- Control and treatment call a shared dependency whose configuration changed.

When shared state exists, differences between cohorts can shrink or distort. Identify shared components and determine whether treatment can affect control.

For schema or data changes, test in isolated environments, use shadow reads, or choose changes with minimal impact on shared state before establishing a production control cohort.

## 18. Selecting Canary Traffic Share and Observation Duration

Traffic assigned to treatment must balance data collection speed against failure blast radius.

Low shares limit risk but can yield too few samples. Higher shares gather data faster while widening blast radius.

Observation duration should cover:

- Required request counts for metrics.
- Daily traffic cycles.
- Scheduled tasks or batch runs.
- Token refreshes, cache expirations, or connection recycling.
- Infrequent yet critical flows.
- Time for errors to surface and be ingested.

Do not pick durations based solely on a fixed minute count. A low-traffic service may take hours to accumulate enough samples; a high-volume payment system may gather enough samples quickly yet still require watching through a reconciliation cycle.

## 19. Sample Size and Confidence Level

Canary metrics fluctuate randomly. Before deciding, know how many requests, transactions, or independent units sit in each cohort.

Factors to consider:

- Observation counts in treatment and control.
- Baseline error rate.
- Minimum operationally meaningful change.
- Variance over time.
- Independence of observations.
- Effect of repeated requests from the same user or tenant.
- Appropriate confidence intervals or uncertainty bands.

If one user sends many requests, those requests are not strictly independent. A cohort containing a few large tenants can also be dominated by one tenant's behavior. Choose appropriate analytical units and do not treat request counts as independent users.

Operational decisions do not require turning every rollout into a complex research study. Still, avoid strong conclusions from a handful of observations or a brief spike. For high-risk metrics, set conservative guardrails and stop early on severe signals.

## 20. Practical Significance vs. Statistical Significance

A difference can be statistically significant yet operationally negligible; conversely, a small shift affecting critical transactions may warrant action before reaching statistical significance.

Examples:

- A 2 ms p95 increase on a low-priority endpoint may not affect SLOs.
- A 0.1 percentage point rise in failed payments can cause substantial losses.
- A 5% CPU rise with unchanged latency and errors may be acceptable if headroom remains.
- An access-control error on an admin API may require an immediate stop even from a single request.

Define practical thresholds prior to rollout: what is acceptable, what triggers investigation, and what requires an immediate stop. Do not rely solely on p-values or red/green dashboard indicators.

## 21. Attaching Release Metadata to Metrics, Logs, and Traces

Comparing two cohorts requires telemetry that identifies which version handled each request or operation.

Useful attributes:

- service name.
- environment.
- release version.
- artifact digest.
- deployment ID.
- cohort: treatment or control.
- region/zone.
- route or operation.
- feature flag revision if applicable.
- configuration revision.
- dependency name.

Avoid placing high-cardinality user IDs, request IDs, or session IDs into metric labels. Those belong in logs or traces when debugging specific requests.

Apply release metadata consistently across application instrumentation, gateways, workers, and jobs. Missing version tags on part of telemetry can silently blend metrics from both cohorts.

### Metric label example

~~~text
http_server_request_duration_seconds{
  service="orders-api",
  environment="production",
  version="5.2.0",
  cohort="treatment",
  route="/checkout"
}
~~~

This is an illustrative example. Control label value sets and cardinality in production metrics systems.

## 22. Designing Comparison Dashboards

A release dashboard should help on-call engineers quickly answer:

- How much traffic does the new version receive?
- How much traffic does control receive?
- Do both groups share similar request mixes?
- How much do primary metrics differ?
- Is the divergence sustained or just a spike?
- Are any dependencies affecting both groups?
- Are specific segments hit harder?
- Which rollout step is active, and are any stop conditions met?

A reference layout:

| Section | Content |
|---|---|
| Release context | Version, digest, deployment ID, start time, canary share |
| Cohort health | Request volume, error rate, latency for control and treatment |
| Business outcomes | Checkout success, payment completion, order correctness |
| Dependency | Database, cache, broker, external API latency/errors |
| Capacity | CPU, memory, connection pools, queues, and saturation |
| Segments | Route, region, tenant tier, client version |
| Decision | Guardrails, rollout status, decision owner, and rationale |

Plot control and treatment on the same timeline and units. Mismatched windows on a dashboard cause misread differences.

## 23. Distinguishing Version Bugs from Shared Incidents

If both control and treatment degrade almost simultaneously, the cause may lie in a shared dependency, infrastructure, or traffic shift. If only treatment degrades, investigate the new change.

Treat this as a heuristic, not an automatic rule. A new version can overload a shared database and slow down control too. In that case both cohorts suffer, yet treatment triggered the issue. Watch database load, query rates, connection pools, and change timestamps as well.

Similarly, if treatment increases call volume to a dependency, dependency slowness can be an indirect effect of the new code. Do not rule out a dependency from release analysis merely because it is shared.

Combine:

- Treatment/control differences.
- Dependency metrics.
- Request traces.
- Rollout and infrastructure change timestamps.
- Traffic distribution.
- Business outcomes.

## 24. Criteria to Continue, Pause, and Roll Back

Rollout decision rules should be predefined with assigned owners.

### Continue

Expand traffic when:

- Primary guardrails remain within bounds.
- Treatment is not meaningfully worse than control.
- Business outcomes stay stable.
- No new severe errors appear.
- Sample counts and observation duration meet plan requirements.
- Dependencies and capacity retain headroom.

### Pause

Hold the current canary share when:

- Metrics fluctuate without sufficient data yet.
- One segment shows warning signs with unclear scope.
- Concurrent infrastructure changes muddy interpretation.
- Telemetry lacks version or cohort labels.
- Control and treatment lose comparability.

### Roll back or disable feature

Halt expansion and consider rollback when:

- Error rate or latency breaches defined guardrails.
- Business success drops noticeably.
- Data loss, corrupted transactions, or security bugs occur.
- Dependencies saturate due to new-version behavior.
- A severe error repeats with evidence linking it to the release.

For high-severity failures, do not wait for full sample size or window completion. Stop the rollout first and investigate second. Conversely, do not roll back over brief noise on a secondary metric while guardrails and business outcomes remain healthy.

## 25. Preserving Comparability During Rollback

During rollback, continue emitting version and cohort metadata so teams can confirm where traffic returns. If telemetry drops labels or dashboards merge versions, verifying rollback effectiveness becomes hard.

After rollback:

- Confirm error-version traffic share drops to expected levels.
- Check for lingering instances or workers still running the new version.
- Verify business outcomes recover.
- Monitor dependencies if the new version left backlog or extra load.
- Record incurred side effects and required reconciliation.
- Retain telemetry from the release for post-incident analysis.

Rolling back code does not automatically undo database migrations, emitted messages, committed transactions, or external config changes. Evaluate those effects separately.

## 26. Example: Canary for orders-api Version 5.2

Suppose `orders-api` version 5.1 runs across all of production. The team deploys 5.2 to 10% of selected tenants while the remaining 90% stay on 5.1. Both cohorts share the database and `pricing-service`.

Before rollout, the team captures baselines across representative traffic windows and defines guardrails: checkout success, p95 latency, error rate, database connection wait, and payment timeouts.

During the canary:

- The gateway attaches release version and cohort to telemetry.
- Routing pins tenants to the same cohort throughout the test.
- Dashboards compare request volume and checkout types across groups.
- Traces reveal the new version issues an extra pricing query per request.
- Treatment shows higher database connection wait and lower checkout success than control.
- The team halts expansion at 10%, inspects query plans, and limits concurrency.
- After fixing and redeploying, they run a fresh canary window and verify metrics before expanding.

Illustrative data table:

| Metric | Treatment before | Treatment after | Control before | Control after |
|---|---:|---:|---:|---:|
| p95 checkout | 190 ms | 242 ms | 188 ms | 205 ms |
| Error rate | 0.18% | 0.55% | 0.17% | 0.22% |
| DB connection wait | 4 ms | 19 ms | 4 ms | 7 ms |
| Checkout success | 99.72% | 99.20% | 99.74% | 99.60% |

Treatment p95 rose 52 ms while control rose 17 ms; DiD is +35 ms. Treatment error rate rose sharper than control, and checkout success dropped more noticeably. These converging signals justify stopping expansion and investigating.

~~~mermaid
flowchart TD
    A["Lock baseline and guardrails"] --> B["Split 90% control and 10% canary"]
    B --> C["Tag version/cohort in telemetry"]
    C --> D["Compare metrics in same window"]
    D --> E{"Sufficient samples and comparable cohorts?"}
    E -->|No| F["Hold rollout, fix instrumentation or wait longer"]
    F --> D
    E -->|Yes| G{"Guardrails and business outcomes pass?"}
    G -->|Yes| H["Expand canary step by step"]
    H --> D
    G -->|No| I["Halt expansion and investigate"]
    I --> J{"Severe release-related error?"}
    J -->|Yes| K["Roll back or disable feature"]
    J -->|Unclear| L["Hold current share, gather more evidence"]
    L --> D
~~~

This example shows how comparing treatment against control exposes regressions above shared trends, while traces and dependency metrics isolate the technical fix required.

## 27. When Not to Keep the Old Version as Control

Control cohorts are valuable, but not always safe or appropriate.

Do not retain the old version when:

- The old version has a critical security vulnerability.
- The old version corrupts data or violates compliance.
- A new schema is incompatible and two versions cannot coexist.
- Dependencies or vendors cannot support both protocols simultaneously.
- Changes must roll out synchronously for consistency.
- Keeping the control increases user risk.

Alternatives include:

- Comparing against seasonally adjusted historical baselines.
- Using shadow traffic if new code can run without side effects.
- Using synthetic tests or replaying anonymized data.
- Testing in staging with representative data and load.
- Using a control patched for security without enabling the new feature.

When no concurrent control exists, document lower certainty and do not present before/after comparisons as controlled experiments.

## 28. Shadow Traffic and Its Limitations

Shadow traffic sends copied requests to the new version to measure latency, errors, or computation results without returning shadow responses to users.

This helps when live user traffic cannot be routed to the new version. However:

- Shadow requests must never create duplicate transactions or side effects.
- Sensitive data must be protected.
- Copied requests may not represent the entire workload.
- Caches and dependencies can face extra load from duplicated traffic.
- Shadow results do not fully mirror live serving behavior.

If shadow code writes databases or publishes messages, enforce sandboxes, read-only paths, or side-effect blockers. Shadowing is not automatically safe.

## 29. Preserving Evidence and Recording Release Decisions

After each canary or progressive rollout, archive:

- Artifact digest and release version.
- Configuration commit and policy revision.
- Start/end timestamps for every phase.
- Control/treatment definitions and splitting rules.
- Baseline and cohort observation windows.
- Primary metrics, guardrails, and business outcomes.
- Sample counts and traffic distribution.
- Treatment/control deltas.
- Concurrent incidents or infrastructure changes.
- Decision to continue, pause, or roll back.
- Decision maker and rationale.
- Links to dashboards, traces, or incidents.

Evidence enables historical comparisons on future releases and helps investigations when metrics drift. Follow retention policies and exclude personal data or secrets from report artifacts.

## 30. Common Misconceptions

**"Just compare before and after deployment."** Traffic, time of day, and dependencies shift. Concurrent controls help identify shared trends.

**"A control cohort proves causation definitively."** Controls only work when cohorts match and treatment does not affect control. Check confounders and contamination.

**"Averaging Pod p95 values represents cluster p95."** Quantiles cannot be averaged directly. Use histograms or underlying distribution data.

**"A lower error rate means fewer errors."** If traffic grows, absolute error counts can increase even as error rate drops. Inspect both numerator and denominator.

**"A 5% canary always gives enough samples."** Sample size depends on traffic, baseline error rate, and metric type. Low-traffic services may lack samples over short windows.

**"Two groups running simultaneously are automatically comparable."** Regions, nodes, routes, tenants, and request mixes can still differ.

**"Healthy technical metrics mean business logic works."** Track business outcomes such as payments, order creation, data integrity, and events.

**"Rollback completes incident recovery."** Migrations, emitted messages, committed transactions, and side effects may persist.

**"Always keep the old version as control."** Unsafe when the old version is vulnerable or incompatible. Choose alternative validation methods.

## 31. Baseline and Control Cohort Comparison Checklist

Before starting rollout, confirm:

- Does the baseline cover representative traffic cycles?
- Does the baseline record version, artifact digest, and configuration?
- Do metrics share consistent definitions and denominators?
- Are SLIs, SLOs, and guardrails defined in advance?
- Is the control cohort running a stable, safe old version?
- Does the segmentation unit fit the architecture?
- Is cohort assignment sticky and unmixed?
- Do treatment and control share comparable request mix, regions, and infrastructure?
- Is there control contamination risk via database, cache, or messaging?
- Does telemetry carry release version and cohort tags?
- Do dashboards plot both groups on identical windows and units?
- Are sample sizes and observation windows sufficient?
- Are latency percentiles aggregated properly?
- Are segments and dependencies analyzed?
- Are concurrent changes and confounders documented?
- Are continue, pause, and rollback criteria agreed upon?
- Can expansion stop immediately on severe errors?
- Are evidence and release decisions archived?

## 32. Connecting Baselines and Controls to the Deployment Lifecycle

Comparing against pre-change baselines shows how the service shifted; comparing against a control running the old version places that shift alongside concurrent trends. Combining both views with business metrics, release metadata, traffic segmentation, and traces helps teams spot new-version impacts early.

A sound workflow locks baselines and guardrails before rollout, establishes comparable cohorts, maintains sticky assignment, observes long enough, and logs concurrent changes. If treatment performs significantly worse than control, teams halt expansion to investigate. If data is insufficient or cohorts lose comparability, teams hold and improve measurement. Expand only when evidence shows technical quality and business outcomes stay within limits.

Baselines and controls do not remove all uncertainty, yet they keep release decisions transparent and auditable. They turn post-deploy observation into a structured stage of progressive delivery, guiding teams on when to advance, when to wait, and when to roll back.
