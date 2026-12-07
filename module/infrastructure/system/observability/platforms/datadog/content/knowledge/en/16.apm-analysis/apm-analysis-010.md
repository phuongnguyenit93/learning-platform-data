# Analyzing Deployment Versions and Performance Changes

After a deployment, latency or error rates can change. The new version is a hypothesis to test, yet close timing alone does not prove cause. Traffic, caches, autoscaling, configuration, and dependencies can also change at the same time.

Datadog APM lets you place service/resource data in the context of versions and deployment milestones when instrumentation, tags, and related capabilities are configured. Accurate analysis requires knowing which version actually receives requests, which groups are comparable, and what evidence explains the mechanism.

This lesson guides you through evaluating performance changes from version identity to group comparison, reading traces, and post-action verification. The metrics are synthetic scenarios; do not treat them as universal production thresholds.

## 1. Version must identify the running artifact

An illustrative context set:

```text
service:checkout-api
env:prod
version:release-42
```

Datadog uses `service`/`env`/`version` in unified service tagging to support correlation. How these are passed into tracers, logs, and metric sources depends on deployment.

### 1.1. Version differs from container ID

A new container or Pod can be recreated from the same artifact. If every restart gets a new random version, data splits by resource lifecycle rather than release.

Keep `version` tied to the artifact/build and use resource metadata to distinguish instances.

### 1.2. Labels must be traceable back

A record can include:

| Item | Purpose |
| --- | --- |
| Service/env | Identify workload and environment |
| Version | Release identity |
| Artifact/image | What was actually deployed |
| Commit/build reference | Locate code or build pipeline |
| Related configuration | Check for runtime/feature flag changes |
| Rollout milestone | Link changes to serving data |

Do not reuse the same version across different artifacts if you need release-based comparisons. If labels are not unique, there must be a reliable distinguishing mechanism and clear explanation.

### 1.3. Declaration does not equal runtime effect

A `version` variable in the repository does not prove the tracer is emitting that value. Open fresh spans from representative instances and confirm the actual version, source, and timestamp.

An incomplete rollout can leave two versions running simultaneously. That is not automatically a tagging error.

## 2. Record complete deployment milestones

There can be multiple milestones:

```text
Deployment starts
  → new process/Pod created
  → passes readiness checks
  → starts receiving traffic
  → scales traffic share
  → rollout completes
```

The deploy start timestamp is not automatically when all requests switch to new code. If `v42` begins receiving traffic several minutes later, comparing latency right at deploy start can lead to wrong conclusions.

Deploy events, CI/CD pipelines, or integrated metadata can provide context depending on capabilities in use. An event is only useful if it carries the right `service`/`env`/`version` and timestamp.

### It is not only code deployments

Changes to feature flags, timeout configs, replica counts, or upstream/downstream schemas can have impact while application version stays unchanged. Record such changes using appropriate events/change-management mechanisms.

Do not stuff all configuration values or secrets into tags just for context. Pick intentional change identifiers and authorized reference sources.

## 3. Choose the comparison question

Questions to keep separate:

| Question | Required data |
| --- | --- |
| Were users affected after the rollout? | Traffic, errors, latency, and service outcomes within scope |
| Does the new version differ from the old version? | Two groups with accurate versions, sufficient samples, and comparable conditions |
| Is the difference caused by new code/config? | Mechanism evidence, concurrent factors, and proper verification |
| Should we halt/roll back? | Impact severity, action thresholds, risk, and operational plan |
| Did an optimization meet its goal? | Service output alongside resources and result quality |

A service chart rising after deploy partially answers the first question. It is insufficient to answer causal questions or pure code-performance comparisons.

## 4. Establish a proper baseline

A baseline should have:

- Matching service, environment, and resource/operation.
- Matching units and success/error definitions.
- Comparable traffic mix, or grouped slices to understand differences.
- A representative active window, not only quiet hours.
- Sample counts and retained/measured data scope.
- Conditions such as resources, dependencies, and process age.

A low-traffic overnight baseline may be unsuitable for comparing a peak-hour rollout. A service-wide baseline can also mask critical endpoints.

### Two comparison modes

**Before–after:** compares periods before and after a change. Easy to use, yet exposed to many factors changing over time.

**Concurrent old–new groups:** compares versions receiving traffic at the same time. Can reduce some time-based differences, yet still requires checking how traffic is distributed.

Do not assume a canary group is random or representative of all users. Routing may select by region, tenant, request type, or network location.

## 5. Read traffic before latency

An initial table might include:

| Group | Requests in window | Version | Region | Notes |
| --- | --- | --- | --- | --- |
| Old | 100,000 | `v41` | Multiple regions | Group serving most traffic |
| New | 1,000 | `v42` | One region | Narrowly scoped canary |

Comparing two p99 values while skipping this table invites overconfident interpretation. The new group may differ in location and sample count.

Check:

- Does each group actually receive traffic?
- Did distribution ratios shift within the window?
- Do resources/routes have the same composition?
- Are any request groups or versions missing metadata?
- Are errors/cancellations recorded in the latency source per contract?

If the new group has little data, further observation within operational allowances may be needed. Do not blindly expand traffic just for more samples if impact already warrants action.

## 6. Inspect multiple quantities together

| Data group | Question |
| --- | --- |
| Traffic/throughput | Is activity comparable and is the system still serving? |
| Errors and timeouts | Did failures increase, and in which unit? |
| Average/median | Did typical cases shift? |
| p95/p99 or suitable distribution | Did the tail degrade? |
| Business outcomes | Is required work still completing? |
| Resources/pools/queues | Do resource or wait-time shifts explain it? |
| Telemetry health | Was data dropped, schema changed, or selection altered? |

Latency falling can result from fail-fast causing requests to error early. Error rate falling can happen because critical traffic is no longer arriving. Lower CPU can mean less work is being completed.

An improvement must be judged against targets, not merely a downward curve.

### Error rate with the right denominator

When comparing per version, the error numerator and total denominator must share the same version, service/env, operation type, and window.

Dividing `v42` errors by total traffic across all versions dilutes `v42`'s error rate. Averaging rates between two groups with different request counts is also not the overall rate.

### Percentiles need proper aggregation

Do not average per-host or per-minute p95s to infer a version-wide p95. Use distribution sources and appropriate aggregations.

## 7. Example where composition raises average even though each group got faster

Suppose the same resource has two validly classified request types:

| Request type | `v41` avg duration | `v41` share | `v42` avg duration | `v42` share |
| --- | --- | --- | --- | --- |
| Small | 100 ms | 90% | 80 ms | 50% |
| Large | 1,000 ms | 10% | 800 ms | 50% |

Overall `v41` average:

```text
0.9 × 100 + 0.1 × 1000 = 190 ms
```

Overall `v42` average:

```text
0.5 × 80 + 0.5 × 800 = 440 ms
```

Both small and large types are faster on `v42`, yet the overall average rose because the share of large requests is much higher.

### Takeaway

Do not conclude a regression solely from an overall average. Inspect composition and compare meaningful subgroups.

The table uses weighted averages; do not apply the same arithmetic to percentiles. If an overall p95 across types is needed, use appropriate distribution data.

Nor is this a reason to ignore real impact: users are currently seeing higher overall latency. It simply means the cause may lie in workload distribution rather than code in each subgroup slowing down.

## 8. Narrow down by resource, version, and deployment placement

```mermaid
flowchart TD
    D[Rollout markers and version identity] --> S[Service/env and dataset]
    S --> R[Key resource/operation]
    R --> V[Old and new version groups]
    V --> C[Compare composition, traffic, and resources]
    C --> T[Representative traces/logs/profiles]
    T --> H[Hypotheses and verification checks]
```

### Resource

Prioritize critical endpoints, high-change routes, or target violations. An inherently slow reporting route should not automatically overshadow checkout just because its raw p95 is larger.

### Region/cluster/instance

If `v42` runs in only one region, compare against `v41` in that same region when possible and note limits. Regional dependencies or network policies can alter latency.

### Work type

Normalized routes, workflow classes, or authorized size buckets can aid comparison. Do not collect full payloads or personal IDs just to slice every case.

### Time

Compare over windows reflecting rollout phases. A window spanning both `v41`-only and 100%-`v42` is not equivalent to a concurrent old–new comparison.

## 9. Warm-up, caches, and autoscaling

### 9.1. Process age

JVM/runtimes may load classes, JIT-compile, initialize connections, or populate caches after startup. A freshly started version has different conditions from long-running older instances.

Distinguish the initial traffic-receiving phase from steady state. If warm-up hurts users, it is still a rollout issue to manage, even if steady-state code is faster.

### 9.2. Caches

Cold caches can increase database/dependency calls. Pre-warmed caches can make a benchmark look better without representing a fresh rollout.

Check cache hits/misses via supported sources, call counts, and traces. Do not conclude from CPU or overall latency alone.

### 9.3. Replica counts and resources

A version with more replicas or higher CPU limits can achieve better latency while using more resources. A new version running under a lower quota can be throttled even if logic is unchanged.

Compare capacity, utilization, queues, and throughput. Lower average CPU per instance after scaling out does not prove each request is more efficient.

## 10. Select representative traces to explain differences

You can pick:

| Case | Goal |
| --- | --- |
| Normal `v41` on same resource | Execution structure baseline |
| Normal `v42` | See whether structure changed outside slow cases |
| Slow or failing `v42` | Locate operations tied to symptoms |
| Different region/workflow group | Test hypothesis scope |

Found traces are subject to ingest/retention policies. Use appropriate metrics/statistics to measure prevalence, and traces to examine mechanisms in observed cases.

### Signals to look for

- Dependency call count increased or formed N+1.
- Retries/timeouts differ from before.
- An internal processing segment is longer.
- Changed resource/operation altered statistical grouping.
- Parallel paths turned sequential.
- Pool/queue wait times if data exists.

Do not sum all spans to compare latency; nesting and parallelism exist. A gap without child spans is not automatically CPU time.

## 11. Connect logs, profiles, and deployed code

### Logs

Correlated logs can explain config errors, fallbacks, retries, or business states. Confirm valid trace/span context; do not assume request ID is trace ID.

A new log message can result from changed logging, not necessarily a new error. Log counts can also rise because each request emits more lines.

### Profiles

If in-process CPU/allocation/lock contention is suspected and supported by the runtime, compare profiles for the same service/version under matching conditions. A CPU profile does not explain all network wait time.

### Source code

Open the exact commit/artifact of the version, not just the current default branch. Line numbers in stack traces can differ across commits.

### Effective configuration

Code may carry defaults overridden by environment variables or feature flags. Inspect active runtime configuration before attributing behavior to a line of code.

Do not put secret values into tags or reports to prove configuration. Use authorized references or categorical values.

## 12. Telemetry changes can also alter charts

A deployment may simultaneously upgrade a tracer or modify schemas. Check:

| Change | Possible effect |
| --- | --- |
| Service/resource naming | Data splits/merges into different groups |
| Span boundaries | Duration no longer measures the same interval |
| Error classification | Error rate changes even if business outcomes do not match |
| Sampling/retention | Detailed trace set changes representativeness |
| Tags/metadata | Version/region groups missing or inconsistent |
| Collection capability | New sources have extra/missing spans |

Verify using known operations and source definitions. A metric shifting due to instrumentation should not be read as a business regression without classification.

### Do not equate statistics with trace lists

APM metrics, ingested span data, and searchable retained traces may go through different stages. If counts disagree, cross-check sources and semantics before claiming lost requests.

## 13. From correlation to testable hypothesis

Observation:

```text
After v42 received traffic, checkout p95 increased in one region group.
```

Hypothesis:

```text
New retry config caused some payment calls to execute sequentially,
lengthening checkout requests.
```

Additional evidence needed:

- `v42` carries that changed config at runtime.
- Representative traces show sequential attempts.
- Logs confirm matching timeouts/retry reasons.
- Affected resource/region scope matches the pattern.
- After controlled change or rollback, signals decline under sufficiently comparable conditions.

Even rollback with recovery requires checking concurrent factors: did traffic drop, did a dependency recover, or did routing change?

Confidence in a conclusion must match the evidence. Do not pretend you ran a controlled experiment when you only have observational data.

## 14. Set action criteria before expanding rollout

A plan might record:

| Item | Content |
| --- | --- |
| Scope | Service/env/resource and canary group |
| Data conditions | Accurate version, active traffic, and healthy telemetry sources |
| Metrics | Latency, errors, outcomes, and related resources |
| Targets | Acceptable thresholds/degradation per system |
| Observation window | Sufficient cycles and representative activity |
| Stop criteria | Impact exceeds limits or loss of essential evidence |
| Decision owner | Service owner and operational path |
| Recovery verification | Fresh data after action, matching appropriate scope |

Specific values must follow operational targets and requirements. Do not take an example p95 from this lesson as a threshold for every endpoint.

In cases with clear user impact, mitigation may be needed before root-cause analysis finishes. Note remaining uncertainties and continue verification once the system stabilizes per process.

## 15. Verify after optimization or rollback

1. Record version/config and actual traffic milestone.
2. Confirm enough fresh requests exist in the groups to compare.
3. Compare errors, latency, and service outcomes—not a single metric.
4. Check resources/capacity and composition.
5. Open new traces to confirm the suspected mechanism changed.
6. Check missing data or selection policies if results are empty.
7. Monitor across relevant cycles and note side effects.

A version having zero error spans because it receives no traffic is not proof the code is healthy. A latency improvement that uses more resources or alters output quality must be presented as an intentional trade-off.

## 16. An evaluable comparison report

You can use this structure:

```text
Scope: service/env/resource, version, region, and time
Identity: confirmed artifact/commit and relevant config
Traffic: volume and composition, non-equivalent points
Statistics: latency, errors, outcomes, resources, and calculation sources
Traces/logs/profiles: cases testing the mechanism
Concurrent changes: deploys, flags, scaling, or dependencies
Conclusion: which observations are supported and confidence level
Action: scope and post-action verification results
Limitations: sample size, sampling, missing data, or differing conditions
```

Example of a bounded conclusion:

> Within the selected checkout group, region, and workflow, `v42` exhibited more payment retries in observed traces. Runtime config and logs align with the new timeout hypothesis. After reverting the config, latency and error rate dropped while traffic remained comparable. There is insufficient evidence to generalize across all regions because the canary ran in only one region.

Do not turn a tested slice into a fleet-wide conclusion if data does not cover it.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Deploy was near incident so it must be the cause | Ignoring concurrent factors | Check scope and mechanism |
| Version contains Pod ID/randomness | Fragmented releases | Stable artifact identity |
| Comparing p99 while ignoring sample size | Overconfidence on low traffic | Place counts next to statistics |
| Comparing overall average while ignoring composition | Can invert result meaning | Compare meaningful groups and weights |
| Dividing new-version errors by total traffic | Diluting new-group rate | Match numerator/denominator version/scope |
| Viewing only success latency | Missing timeouts or early-failing errors | Inspect outcomes and measurement scope |
| Lower CPU per instance treated as higher efficiency | Ignoring replica count/capacity | Compare total resources and work done |
| Not checking tracer/schema changes | Confusing telemetry shift with performance shift | Verify measurement contracts |
| Stopping at chart drop after rollback | Missing traffic/dependency shifts | Verify post-action with context |

## 18. Lab exercise: comparing two versions

In a lab environment or with authorized data:

1. Identify service/env, artifact, and version for both groups.
2. Record timestamps for resource creation, readiness, and receiving traffic.
3. Choose a meaningful resource/operation and baseline.
4. Cross-check request counts, composition, and capacity.
5. Inspect latency, errors, and service outcomes under the same scope.
6. Try a composition table like the example to separate overall vs. subgroup results.
7. Open representative old/new traces and inspect one concrete mechanism.
8. Cross-check logs/profiles/config or exact-version source when needed.
9. Write stop/expand criteria and a post-change verification plan.
10. Report conclusions alongside sample sizes and non-equivalent conditions.

This lesson is complete when you can evaluate a deployment's performance change using well-scoped data and clear conditions. Datadog APM provides version context and execution paths to test hypotheses; understanding traffic, timing, resources, and measurement definitions keeps conclusions from confusing correlation with causation.
