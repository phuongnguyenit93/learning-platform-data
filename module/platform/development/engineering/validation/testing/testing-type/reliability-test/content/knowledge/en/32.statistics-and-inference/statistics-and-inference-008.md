# Dependence Between Samples and Common-Cause Incidents

In reliability testing, multiple observations can be affected simultaneously by a single common cause. Thousands of requests passing through the same instance, connection pool, and database during an outage are not thousands of independent trials. If the database loses connectivity, all requests during that span may fail together; if the database recovers, they may succeed together. Treating each request as an independent sample makes sample sizes appear larger than reality and produces artificially narrow confidence intervals.

This phenomenon is **dependence between samples** or **within-cluster correlation**. A group of observations sharing influence from a single instance, fault injection wave, failover, run day, or infrastructure change forms a cluster. During analysis, you must identify the true unit of independence, preserve the cluster structure in the data, and select an appropriate inference method.

The goal is not to discard related observations. Request-level data remains useful for measuring SLIs within a window. What must be avoided is using request counts as evidence of independent incident counts when those requests share a single cause. Proper analysis must match the question: request error rate, probability of a failover breaching RTO, or variability across drills.

## 1. What Does Statistical Independence Mean?

Two observations are independent when knowing the outcome of one gives no information about the outcome of the other under the model being used. In real testing, this assumption is frequently violated:

- Requests sharing a connection pool can all fail together when the pool exhausts.
- Instances in the same zone can all lose connectivity when a gateway fails.
- Multiple runs in the same batch may share images, datasets, caches, or replica state.
- Failovers on the same day can share background load and infrastructure configuration.
- Multiple retried requests may be attempts of a single business transaction.

When observations tend to resemble one another due to a common cause, they exhibit positive correlation. Adding more requests inside the same cluster then provides less new information than adding an independent cluster.

Independence is always tied to the question and unit of analysis. Requests within a window can be the right unit to compute the request error rate for that specific window. However, to generalize the probability that a failover drill fails, the closer independent unit is the drill itself, not individual requests sent during that drill.

## 2. Identifying Clusters and Common Causes

A cluster is a group of observations sharing conditions or sources of variation. In reliability testing, clusters can be defined by:

| Cluster structure | Clustered observations | Possible common causes |
| --- | --- | --- |
| Drill wave | Requests within the same fault injection run | Fault profile, timing, topology, and initial state |
| Instance | Requests handled by the same instance | Memory, thread pool, connection pool, and local config |
| Deployment zone | Instances in the same region/zone | Network gateway, storage, DNS, or power |
| Run day/shift | Tests run on the same day or shift | Background load, dependency version, and CI conditions |
| Tenant | Transactions of the same tenant | Data, quota, locks, or distinct traffic patterns |
| Recovery episode | Measurements within the same recovery | Single failover, rebuild, or primary switchover |
| Test host | Tests running on the same worker/host | Shared CPU, memory, disk, Docker daemon, and network |

There is not always just one way to cluster. Requests can be nested inside instances, instances inside zones, and multiple zones participating in one drill. This is hierarchical data. Record the identifiers needed to analyze at the right level.

A practical rule of thumb: ask "if I generate one more observation right now, what could make it resemble prior observations?" If the answer is the same outage, instance, dataset, or infrastructure, there is likely dependence to account for.

## 3. Example: Thousands of Requests but Only One Incident

Suppose a test sends 10,000 requests through a service instance. During a 30-second database outage, 600 requests fail. The observed error rate is 6%.

Treating those 10,000 requests as independent Bernoulli trials makes the standard error very small. Yet all 600 failures concentrated in one outage window and shared one database dependency. The result reflects a single shared event; it is not equivalent to 10,000 independent trials of fault tolerance.

Repeating 10 independent drills with restored data and state gives 10 drill units. Each drill may involve 10,000 requests, yet the question "does an outage push the error rate over the threshold?" should be analyzed across the 10 drill-level results. Request-level data still helps describe impact within each run.

This example highlights two kinds of information:

- **Within-cluster:** magnitude of the outage's impact on requests during a single drill.
- **Between-cluster:** variation across independent outage drills.

Do not pool both questions into one rate with a 100,000 denominator and pretend every request is independent.

## 4. Within-Cluster Correlation and ICC

The intraclass correlation coefficient (ICC or rho) describes how similar observations within the same cluster are for a given metric. For binary outcomes, ICC reflects shared variation between clusters relative to total variation.

- ICC near 0: observations inside a cluster are less alike; cluster dependence is weak.
- ICC greater than 0: observations in the same cluster tend to match; extra requests in a cluster yield less independent information.
- ICC near 1: outcomes in a cluster are nearly identical; independent information comes mainly from the cluster count.

ICC is not a fixed property of a system under all conditions. It depends on outcome type, clustering method, load, topology, fault profile, and measurement span. Normal latency might have low ICC while errors during a shared outage have high ICC.

You do not need to estimate ICC for every report. However, when using clustered sampling or collecting many observations per instance/run, consider correlation levels and check conclusion sensitivity to plausible ICC values.

## 5. Design Effect and Effective Sample Size

When clusters have roughly equal sizes, a common approximation for design effect is:

    DEFF = 1 + (m - 1) × rho

Where:

- m is the average number of observations per cluster.
- rho is ICC.
- DEFF describes variance inflation from clustered sampling compared to independent sampling of the same observation count.

Effective sample size can be approximated as:

    n_eff = n / DEFF

For example, with 1,000 requests split across 20 clusters of 50 requests each, and an assumed ICC of 0.1:

    DEFF = 1 + (50 - 1) × 0.1 = 5.9
    n_eff ≈ 1,000 / 5.9 ≈ 169.5

Even though 1,000 requests were logged, the information content is roughly equivalent to only about 170 independent observations under this approximation. This illustrates correlation's impact, not a complete replacement for cluster analysis.

When cluster sizes vary unevenly, design effect also depends on cluster size variability. The simple formula above can underestimate dependence if a few clusters are very large. Use methods matched to the actual design or analyze at the cluster level.

## 6. Choosing the Unit of Analysis by Question

Before computing error rates or CIs, write out the question and its matching unit:

| Question | Appropriate unit of analysis | Example result |
| --- | --- | --- |
| What is the valid-request error rate in this load window? | Request, accounting for instance/time-window dependence if generalizing beyond the window | Request error rate and CI |
| How many failovers breach RTO? | Independent failover drill | Proportion of drills breaching RTO |
| Does an instance frequently hit pool exhaustion? | Instance or instance-period | Proportion of breaching instance-periods |
| How does recovery time vary across days? | Day or drill batch | Recovery time distribution across clusters |
| Does a change improve reliability across environments? | Paired equivalent environments/runs | Pairwise differences |

There is no single right denominator for every report. The analysis unit must follow the parameter being estimated. To speak about the likelihood of an independent drill meeting RTO, count drills; to describe request impact during a specific outage, analyze requests while retaining cluster information.

## 7. Sampling Designs for More Independent Units

When you need to infer the repeatability of a recovery mechanism, increasing the number of independent clusters usually helps more than merely increasing requests inside the same cluster.

Design techniques:

- Run drills across independent times with clear state-reset procedures.
- Vary instances, hosts, zones, or topologies in a controlled way when conclusions must generalize across environments.
- Stratify by fault type, load, region, and version to prevent one group from dominating.
- Set minimum run counts per critical stratum.
- Keep enough requests per cluster to characterize within-cluster impact, without inflating infinitely.
- Log all invalid runs and exclusion reasons before analyzing.

For instance, 30 failover drills on one cluster in a single session may fail to represent cross-region or cross-day variability. A design spreading runs across multiple times and topologies can yield stronger evidence even with fewer total requests.

However, do not change too many factors simultaneously. If every cluster differs in image, load, config, and fault, identifying what drove differences becomes difficult. Stratify or design experiments to preserve comparability.

## 8. Analyzing Clustered Data

There are several ways to handle dependence; the choice depends on outcome type, cluster count, and goal:

### Cluster-Level Aggregation

Compute one summary outcome per cluster—such as request error rate per drill, recovery time per failover, or binary RTO breach. Then analyze cluster-level summaries as observation units.

The advantage is ease of explanation and lower risk of treating requests from the same incident as independent samples. Limitations include potential loss of within-cluster detail and precision tied to cluster count.

### Cluster-Robust Standard Errors

With multi-row data per cluster, cluster-robust standard errors adjust standard errors when observations within the same cluster correlate. Sufficient independent clusters are required; with few clusters, standard robust estimators can be unstable and yield overly optimistic CIs.

### Multilevel or Mixed-Effects Models

Multilevel models can represent variation across instances, zones, or drills. For example, logistic mixed-effects can model request failure probability with random effects per instance or outage. These models help separate within-cluster and between-cluster variance, though they require assumptions and enough data to estimate.

### Cluster Bootstrap

Cluster bootstrap resamples entire independent clusters while preserving all observations inside each cluster. This preserves cluster-level dependence structure. Do not bootstrap individual requests if requests in the same outage correlate strongly.

No method rescues a design with only one or two clusters. When cluster count is too small, report the limitation and collect more independent drills.

## 9. Example: Error Rate by Failover Drill

Suppose a team conducts 12 independent failovers. In each, the system sends 2,000 requests and computes the rate of requests missing their deadline. Drill-level results are:

| Drill | Failed requests | Total requests | Error rate |
| ---: | ---: | ---: | ---: |
| 1 | 12 | 2,000 | 0.6% |
| 2 | 8 | 2,000 | 0.4% |
| 3 | 35 | 2,000 | 1.75% |
| 4 | 10 | 2,000 | 0.5% |
| 5 | 60 | 2,000 | 3.0% |
| 6 | 15 | 2,000 | 0.75% |
| 7 | 9 | 2,000 | 0.45% |
| 8 | 22 | 2,000 | 1.1% |
| 9 | 11 | 2,000 | 0.55% |
| 10 | 18 | 2,000 | 0.9% |
| 11 | 7 | 2,000 | 0.35% |
| 12 | 28 | 2,000 | 1.4% |

You can report the pooled request error rate to describe all 24,000 requests across those runs. However, if the goal is variability across failovers, analyze the 12 drill-level rates and note the small cluster count. Do not assume 24,000 independent requests to build a CI for the probability of a failover breaching thresholds.

An intuitive reporting approach presents both:

- Pooled request error rate, with appropriate dependence adjustment if generalizing beyond the run set.
- Distribution of the 12 drill-level rates, threshold breach counts, and a drill-unit CI.

With only 12 clusters, confidence intervals will remain wide. The remedy is running more independent drills or scoping conclusions to observed conditions—not multiplying request counts to create the illusion of large sample size.

## 10. Common-Cause Incidents and Common-Cause Failure

In reliability, many failures can stem from a single common cause (common-cause failure). Examples:

- A faulty DNS resolver stops multiple services from resolving endpoints simultaneously.
- An expired certificate breaks TLS connections for many clients simultaneously.
- A shared gateway or route drops database connectivity across multiple zones.
- A misconfiguration is rolled out to every instance.
- A cloud provider quota is hit, rejecting many requests together.
- A schema bug prevents multiple consumers from processing messages.

Counting only failed requests may describe impact magnitude without showing the count of independent root causes. When evaluating resilience, group events by cause, timestamp, and failure domain.

One incident can produce millions of request failures yet remain a single common-cause event. Conversely, many minor incidents may have low failed request counts yet reveal multiple independent weaknesses. Both incident frequency and impact magnitude matter; neither should replace the other.

### Grouping Events

Record fields that help identify common causes:

- Incident ID or Experiment ID.
- Fault type and fault target.
- Failure domain: process, host, zone, region, network, storage, or provider.
- Dependency and version/config revision.
- Start, detection, propagation, and end timestamps.
- Affected instances/tenants/endpoints.
- Impacted SLIs, request counts, and data.

Assigning the same Incident ID must rest on investigative evidence. Do not merge errors merely because they happened close in time without grounds for a shared cause; nor split one spreading incident into multiple independent events just because multiple instances were impacted.

## 11. Analyzing Recovery Time When Trials Are Dependent

Recovery times derived from multiple requests during a single failover are not multiple independent recovery-time observations. One failover typically has one end-to-end service recovery milestone; per-client first-success timestamps may describe within-cluster dispersion yet still depend on one event.

To estimate recovery time distributions:

- Use one end-to-end recovery time per independent drill if the target is service recovery time.
- If measuring by instance or region, define that as a separate metric and preserve nested structure.
- Retain unrecovered runs at deadline as censored observations.
- Analyze by fault type, topology, and load; do not pool distinct regimes with markedly different distributions.
- When bootstrapping, resample by drill or independent cluster, not individual child requests.

If multiple drills share one cluster without full resets, they can remain dependent via cache state, replica state, data state, or resource temperature. Record pre-run state and consider paired designs or day/cluster-level analysis.

## 12. Comparing Versions Under Clustered Structure

When comparing old and new builds, avoid mistaking environmental differences for version effects.

A paired design can:

1. Select representative test conditions: fault profile, load, dataset, and topology.
2. Run both versions under each equivalent condition or cluster.
3. Record pairwise differences in error rate or recovery time.
4. Analyze the distribution of paired differences.
5. Construct CIs for differences or ratios while preserving any cluster structure.

For example, run one pair of drills each day under the same fault profile: once on the old build and once on the new build. Day is the cluster; pair is the comparison unit. Even with many requests per run, do not turn them into independent pairs.

If versions run in different zones or against different dependencies, adjust or stratify. When cluster counts are small, improvement claims must remain cautious and may require additional drills.

## 13. Multiple Levels of Dependence and Nested Structure

A dataset can span multiple levels:

    Request
      └── Instance
            └── Zone
                  └── Region
                        └── Experiment day

For instance, requests sit inside instances, instances sit inside zones, and zones participate in one drill. A zonal network fault can impact every instance in that zone; a provider outage can impact multiple regions.

With multilevel structure:

- Record IDs for every level right at collection time.
- Identify which level serves as the independent unit for the current question.
- Never sum request counts across all levels into one single sample size.
- Use multilevel models or appropriate standard errors when needing to separate sources of variance.
- If region count is small, never claim generalization to all regions solely from many requests in one region.

A complex model is not always needed. You can start with summary tables by run, instance, and zone to expose structure; use multilevel modeling only when the question and data sufficiently support it.

## 14. Common Mistakes

- Treating all requests in the same outage as independent samples.
- Using request count instead of independent drill count when concluding on failover failure probability.
- Ignoring shared instances, zones, days, or test hosts.
- Merging different fault types and topologies into one uninterpretable rate.
- Bootstrapping individual requests instead of bootstrapping clusters.
- Using cluster-robust standard errors with too few clusters without stating limitations.
- Increasing observation counts without increasing independent failure domains.
- Splitting failures with a common cause into multiple independent incidents.
- Merging incidents with distinct causes merely because they happened close together.
- Dropping incomplete recoveries or clusters with ugly data.
- Comparing versions without holding test conditions equivalent.
- Reporting very narrow CIs without checking correlation or sampling design.

## 15. Checklist for Designing and Analyzing Dependent Samples

- [ ] Inference question and observation unit defined beforehand.
- [ ] Cluster levels such as drill, instance, zone, day, and host recorded.
- [ ] Common-cause incidents linked via evidence-backed Incident/Experiment IDs.
- [ ] Retried requests and attempts of the same transaction distinguished.
- [ ] Independent cluster count reported separately from total request count.
- [ ] ICC/design effect considered when many observations fall inside each cluster.
- [ ] Effective sample size not confused with data row count.
- [ ] Aggregation, cluster-robust, mixed-effects, or bootstrap methods suited to structure.
- [ ] Low cluster counts noted as a limitation on CIs and inference.
- [ ] Runs stratified by fault, load, topology, and version when needed.
- [ ] Before/after comparisons preserve cluster structure and equivalent conditions.
- [ ] Recovery time uses the proper drill unit and retains censored observations.
- [ ] Reports separate within-cluster impact from between-cluster variability.

When samples share a common cause, large request counts do not equal large independent evidence. Identify clusters, pick the right unit of analysis, measure independent drill counts, and use methods that preserve dependence structures. Doing so keeps CIs, error rates, and recovery times honest about uncertainty and prevents overconfident claims regarding system fault tolerance.
