# Re-measuring and Interpreting Results in Context

A team just optimized a workshop search API. Afterward, the dashboard shows average response time dropped from 180 ms to 120 ms. The team wants to declare the optimization a success. Yet during the same period, traffic fell by nearly half, one large customer paused data sync, and cache hit ratio rose. Comparing only two averages risks misattributing the gain to the code change.

A technical improvement is meaningful only when we know **what was measured, under what conditions, what else changed, and which goal was affected**. Re-measuring is not grabbing one number after merge. It is verifying a hypothesis: did the change produce the desired benefit, did side effects emerge, and is evidence strong enough to decide the next step?

In the **Continuous Improvement** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson explains how to **re-measure and interpret results in context**. The module's goal is understanding the properties that make source code **reliable, understandable, and easy to change**. Therefore, we combine metrics on code quality, change velocity, testing, and operations with product, user, load, and environment context.

After this lesson, you can:

- Define measurement goals and hypotheses before making improvements.
- Select appropriate baselines, outcome metrics, and guardrails.
- Compare before-and-after data under comparable conditions.
- Read distributions, percentiles, sample sizes, and uncertainty.
- Spot confounders, traffic-mix shifts, and Simpson's paradox.
- Interpret outcomes without overclaiming causality.
- Decide to keep, adjust, expand, or roll back improvements based on evidence.

## 1. Measuring to Answer a Concrete Question

Useful measurement begins with a question. Collecting every available metric and hunting for a number that moved up or down often yields nice-looking charts unrelated to the real problem.

For example, instead of setting a vague goal like "make the API faster," specify:

- Which endpoint is slow?
- Which users or consumers are affected?
- At which percentile is it slow: p50, p95, or p99?
- Is the goal lower latency, higher throughput, or fewer timeouts?
- May CPU, memory, and database usage increase?
- Under which workload and environment must results hold?

A clear goal might be:

> For the workshop search endpoint at 300 requests/second with a representative query distribution, reduce p95 latency from roughly 450 ms to under 300 ms while keeping error rate under 0.5% and average CPU increase within 10 percentage points.

This is an illustrative goal. Real targets must come from SLAs/SLOs, user experience, and operational limits.

### 1.1. Hypotheses Must Connect Changes to Expected Outcomes

A strong hypothesis states:

1. **Current problem:** what is causing cost or risk?
2. **Planned change:** which structure, algorithm, or workflow are we modifying?
3. **Mechanism:** why is that change expected to improve results?
4. **Primary metric:** which numbers capture the benefit?
5. **Guardrails:** which metrics must not degrade past acceptable limits?
6. **Measurement conditions:** which workload, timeframe, environment, and user segment?

Example:

- Problem: the search API issues repeated queries to fetch venue names.
- Change: batch venue lookups into one load.
- Mechanism: cut round trips to the database.
- Primary metrics: p95 latency and queries per request.
- Guardrails: error rate, CPU, connection pool, and search result correctness.
- Conditions: same dataset, query mix, load, and configuration.

Without stating the mechanism, a team may see a metric improve without knowing whether their change or another factor caused it.

### 1.2. Distinguish Outcome Metrics from Diagnostic Metrics

| Metric group | Answers question | Example |
| --- | --- | --- |
| **Outcome metric** | What did users or the system gain? | p95 latency, transaction success rate, task completion time |
| **Diagnostic metric** | What explains the outcome? | Query count, cache hit ratio, allocations, lock waits |
| **Guardrail metric** | What must not degrade? | Error rate, CPU, memory, wrong data, security findings |
| **Adoption/usage metric** | Is the improvement actually exercised? | Share of requests hitting new code path, teams adopting API |
| **Process metric** | Did team workflow change? | Lead time, review duration, CI duration |

A change might cut query count while p95 stays flat because serialization is the bottleneck. Here, diagnostics confirm the mechanism worked while outcomes show users did not yet receive the expected gain.

## 2. Establishing a Baseline Before Improving

A **baseline** is the reference dataset and conditions before a change. It shows where the system starts and anchors later comparisons.

A useful baseline records:

- Timestamp and measurement window.
- Code/build/commit version.
- Application and infrastructure configuration.
- Dataset, data size, and generation method.
- Workload: request rate, read/write ratio, input distribution.
- Environment and benchmark execution location.
- Database, runtime, JVM, and key dependency versions.
- Cache state, warm-up, and connection pool state.
- Concurrent events like rollouts, migrations, or campaigns.
- Exact metrics and calculation rules.

Omitting baseline conditions makes before/after numbers hard to interpret. Cold-cache p95 cannot be directly compared with warm-cache p95 when evaluating code changes.

### 2.1. Pick a Representative Timeframe

The window should reflect relevant operational cycles:

- E-commerce APIs vary across peak hours, weekends, and campaigns.
- Nightly batch jobs must be measured across several representative runs.
- Payment systems experience varying load waves over time.
- CI pipelines fluctuate with PR size and concurrency.
- Customer support workloads vary across business days.

Measuring 10 minutes during low traffic works for smoke checks, not for concluding peak-hour improvements.

### 2.2. A Baseline Need Not Be One Single Number

Store distributions, histograms, sanitized raw samples, observation counts, and key segments. A single mean hides variance and affected sub-groups.

For instance, p95 can climb even as median drops if a rare but heavy query group slows down. Inspect histograms and segment by query type, tenant, result size, or cache state.

### 2.3. When No Reliable Baseline Exists

Do not manufacture a baseline from one unrepresentative run and present it as standard data. Instead:

1. Explicitly note no baseline exists yet.
2. Collect data over an appropriate window.
3. Build a reproducible workload if production data cannot be used directly.
4. Define measurement rules and record tool versions.
5. Run exploratory tests and mark findings preliminary.
6. Draw stronger conclusions only once data is trustworthy.

If urgent risk reduction is needed, deploy protective measures first; lacking a baseline does not justify delaying urgent action.

## 3. Choosing Metrics Aligned with the Goal

No single metric describes all of source code quality. Pick a focused set combining outcome, diagnostic, and guardrail metrics.

### 3.1. Latency: Do Not Look Only at the Mean

For APIs, common metrics include:

- **Mean:** total time divided by request count; useful yet sensitive to extreme outliers.
- **Median/p50:** half of requests are faster than or equal to this value.
- **p90/p95/p99:** describe the distribution tail; essential when slow requests hurt users.
- **Maximum:** single slowest observation; noisy and unrepresentative alone.
- **Histogram:** reveals distribution shape and enables valid percentile calculation.

Hypothetical example:

| Metric | Before | After |
| --- | ---: | ---: |
| Mean | 180 ms | 145 ms |
| p50 | 95 ms | 90 ms |
| p95 | 450 ms | 310 ms |
| p99 | 1,200 ms | 980 ms |

In this sample, p95 drops markedly while p50 shifts slightly, suggesting gains concentrated in slower requests. Yet causes remain unproven until workload, cache, and config are controlled.

**Percentiles must be computed from histograms or sufficiently granular data.** Never average p95 values across instances and call that system-wide p95; valid aggregation depends on data shape and tooling.

### 3.2. Error Rates and Throughput

Latency can drop simply because the system rejects requests faster. Always inspect alongside:

- Request rate / throughput.
- Error rate broken down by error type.
- Timeouts and retries.
- Business-level success rate.
- Canceled or rate-limited requests.

If an API drops p95 from 450 ms to 200 ms while HTTP 500s climb from 0.1% to 2%, that is not an overall improvement.

### 3.3. Resources and Cost

A faster algorithm may consume more memory. A cache cutting latency may inflate memory footprint and introduce data staleness.

Guardrails can include:

- CPU utilization and CPU time per request.
- Heap usage, allocation rate, GC pauses.
- Thread, connection, and file descriptor counts.
- Database query count, lock waits, and pool saturation.
- Infrastructure cost per request or task.
- Cache hit ratio alongside data freshness.

Not every metric needs a rigid threshold. What matters is agreeing on **acceptable trade-offs** and watching metrics capable of exposing side effects.

### 3.4. Development and Maintenance Quality

Not every improvement shows up in latency. When improving processes or code structure, consider:

| Goal | Metrics / evidence |
| --- | --- |
| Cut change delivery time | Lead time from start to production, review duration |
| Improve CI reliability | Flake rate, rerun rate, feedback time |
| Reduce post-release defects | Change failure rate, change-linked incidents |
| Recover faster | MTTR or time from detection to restoration |
| Lower maintenance cost | Time for comparable changes, places edited per rule |
| Improve understandability | Module onboarding time, lookups/questions needed |
| Improve testability | Test setup time, stability, dependency isolation |

Metrics like lead time, change failure rate, and MTTR are influenced by change size, release process, system complexity, and incident severity. Never credit all shifts in them to a single refactor.

## 4. Measuring Before and After Under Comparable Conditions

A sound comparison keeps key conditions aligned:

- Same or equivalent workload.
- Same dataset and data scale.
- Same environment, resources, and configuration.
- Same runtime/database versions.
- Same warm-up and cache state.
- Same measurement window and calculation rules.
- Same request mix and user segments.

When all conditions cannot be held constant, document differences and assess which direction they bias results.

### 4.1. A Practical Measurement Workflow

1. **Define question and hypothesis.** State goal, primary metric, guardrails, and conditions.
2. **Capture baseline.** Save data and pre-change metadata.
3. **Apply change.** Record commit/version and concurrent changes.
4. **Warm up.** Especially vital for JVM, caches, and connection pools.
5. **Re-measure repeatedly or across a representative window.** Never cherry-pick the best run.
6. **Analyze distributions and segments.** Compare p50/p95/p99, errors, throughput, and request classes.
7. **Check guardrails.** Watch for side effects in resources, correctness, and operations.
8. **Account for confounders.** Note shifts in traffic, data, infra, cache, and concurrent releases.
9. **Draw evidence-proportional conclusions.** Separate observation, hypothesis, and causation.
10. **Decide next step.** Keep, expand, adjust, measure further, or roll back.

```mermaid
flowchart TD
    A["Question and hypothesis"] --> B["Baseline + measurement conditions"]
    B --> C["Apply versioned change"]
    C --> D["Warm up and re-measure"]
    D --> E["Compare outcome + diagnostics"]
    E --> F["Check guardrails and segments"]
    F --> G{"Evidence sufficient and goal met?"}
    G -->|"Met, no side effects"| H["Keep and monitor"]
    G -->|"Unclear"| I["Measure more / control confounders"]
    G -->|"Unmet or guardrail degraded"| J["Adjust or roll back"]
    I --> D
```

### 4.2. Do Not Change Multiple Things at Once If You Need Causation

If a single release bundles:

- Query refactor.
- Database version upgrade.
- Instance count increase.
- Cache TTL change.
- JVM tuning change.

then post-release outcomes reflect the combined package. You can see whether overall behavior improved or worsened, yet cannot isolate the query refactor's specific impact.

When causality matters, isolate the change or use a comparison group. When evaluating overall operations, measuring the whole release still helps—just state conclusions as the **effect of the release bundle**, not one individual commit.

## 5. Analyzing Data: Change Magnitude, Distributions, and Uncertainty

### 5.1. Computing Absolute and Relative Change

For metrics where lower is better:

- Absolute change = After − Before.
- Relative change = (After − Before) / Before × 100%.

For example, p95 falling from 450 ms to 310 ms:

- Absolute change: 310 − 450 = −140 ms.
- Relative change: (310 − 450) / 450 × 100% ≈ −31.1%.

You can state post-change sample p95 is roughly 31.1% lower than baseline. Clarify this is an observed difference, not automatic proof that the refactor caused it.

For metrics where higher is better, such as success rate, percentage-change signs invert. Always include units and good/bad direction to avoid misreading.

### 5.2. Distinguish Relative Percent from Percentage Points

If error rate drops from 2% to 1%:

- Absolute drop is **1 percentage point**.
- Relative drop is **50%**.

The two statements are not interchangeable. Reports should specify the exact form, especially for error rates, success rates, and coverage.

### 5.3. Inspect Distributions Instead of Single Values

Two systems can share a 100 ms mean with opposite shapes:

- System A: most requests cluster around 90–110 ms.
- System B: many requests take 50 ms while a small subset stretches to several seconds.

Tail users in System B suffer far worse experiences despite matching System A's mean. Select percentiles aligned with SLOs and affected user groups.

### 5.4. Observation Count and Stability

A p95 from 20 requests is far less reliable than one from hundreds of thousands of representative requests. Yet high volume alone does not remove bias if all requests share one query pattern or one tenant.

Inspect:

- Total sample count and per-segment sample counts.
- Variance across runs.
- Timeframe and independence of observations.
- Special warm-up, cache state, or outliers.
- Whether the distribution shifted uniformly or changed shape.
- Whether gains repeat across separate runs.

If benchmark runs swing widely, report observed ranges or appropriate confidence intervals. Avoid presenting extra decimal places that imply precision data does not support.

### 5.5. Example of Run-to-Run Variance

Suppose three pre-change p95 runs yield 440, 455, and 448 ms; three post-change runs yield 320, 308, and 315 ms. Post-change numbers are consistently lower across these runs, boosting confidence over a single run.

Yet if post-change runs all occurred during lower traffic or against a smaller dataset, consistency does not remove confounding. **Repeatability and representativeness are distinct questions.**

## 6. Interpreting Results in Context

A metric only makes sense within its producing context. The same 300 ms p95 may be great for a batch report yet terrible for an interactive checkout action.

Place numbers alongside:

- Agreed goals / SLOs.
- User types and business flows.
- Traffic, input sizes, and workload distribution.
- Time of day, seasonality, campaigns, and peak hours.
- Config, environment, dependencies, and cache state.
- Other changes within the measurement window.
- Error, retry, timeout, and business success behaviors.

### 6.1. Product Context Changes How Numbers Read

For example, API response time rises 15% on workshop registration launch day. If concurrent users tripled, higher latency may still be acceptable provided throughput and business success rose while SLOs held.

Conversely, lower latency caused by failing requests fast is a bad result. Always read performance metrics alongside business success metrics.

### 6.2. Segment Data to Prevent Averages from Hiding Problems

Segment by:

- Endpoint or query category.
- Request/response size.
- Tenant or customer tier (respecting privacy rules).
- Cache hit/miss.
- Deployment region.
- Client version.
- Backend component or database shard.

Avoid slicing so finely that random noise looks like a discovery. Choose sensible segments before inspecting outcomes and report sample counts per segment.

### 6.3. Simpson's Paradox: Aggregates and Subgroups Can Tell Opposite Stories

Suppose after an optimization, the system receives a higher proportion of light requests than heavy ones. Overall mean can drop even if every subgroup slowed down. This is Simpson's paradox: shifting group proportions reverses the aggregate trend relative to within-group trends.

Illustrative example:

| Request group | Before: mean | After: mean |
| --- | ---: | ---: |
| Light queries | 80 ms | 88 ms |
| Heavy queries | 400 ms | 420 ms |

Within each group, latency increased. Yet if light queries form a much larger share afterward, overall mean can still drop.

Whenever traffic mix shifts, compare **within identical segments or reweight using constant weights**. Never let mix shifts masquerade as code efficiency.

## 7. Distinguishing Correlation from Causation

If a metric improves after merging a PR, that proves **two events occurred close in time**, not that the PR caused the gain.

Common confounders include:

- Traffic shifts.
- Warmer caches.
- A heavy customer pausing requests.
- Infrastructure scaling.
- Database vacuuming or index rebuilds.
- External dependency latency shifts.
- Client retry or timeout adjustments.
- Runtime/JVM updates.
- Concurrent PR releases.

### 7.1. Use Comparison Groups When Practical

Where feasible, roll out via canary or A/B:

- Group A runs the old version.
- Group B runs the new version.
- Traffic is distributed comparably.
- Both run concurrently in matching environments.
- Compare outcomes and guardrails across groups.

This reduces time-based confounders, though you still check assignment balance, user differences, and spillover effects. Not every system suits A/B tests; database or protocol changes often fit instance/traffic canaries better.

### 7.2. When No Comparison Group Is Possible

Use:

- Repeated benchmarks with fixed workloads.
- Replay of sanitized, privacy-protected traffic.
- Before/after comparisons across multiple comparable cycles.
- Small-percentage canaries with guardrail monitoring.
- Seasonally adjusted time-series analysis where data allows.

Match claim strength to evidence: "Post-deploy, p95 fell under a fixed test workload" is better supported than "The PR cut production p95 by 31%" when production saw concurrent shifts.

### 7.3. Avoid Picking Metrics After Seeing Results

If a team initially targets p95, sees p95 worsen, and switches to reporting mean because mean looks better, conclusions become biased.

Lock primary metrics and guardrails **before measuring**. You can analyze new metrics when fresh questions arise, provided you mark them as exploratory analysis rather than silently swapping the original goal.

## 8. Java 17 Example: Re-measuring After Reducing Repeated Queries

Consider an endpoint returning workshops with venue names. The original version loads workshops, then queries the repository once per workshop for its venue name—a classic N+1 round-trip pattern.

### 8.1. Before Version

```java
import java.util.List;
import java.util.Optional;

record WorkshopRow(String id, String venueId, String title) {}
record WorkshopView(String id, String title, String venueName) {}

interface WorkshopRepository {
    List<WorkshopRow> findVisibleWorkshops();
}

interface VenueRepository {
    Optional<String> findNameById(String venueId);
}

final class WorkshopSearchService {
    private final WorkshopRepository workshops;
    private final VenueRepository venues;

    WorkshopSearchService(
            WorkshopRepository workshops,
            VenueRepository venues) {
        this.workshops = workshops;
        this.venues = venues;
    }

    List<WorkshopView> search() {
        return workshops.findVisibleWorkshops().stream()
                .map(row -> new WorkshopView(
                        row.id(),
                        row.title(),
                        venues.findNameById(row.venueId())
                                .orElse("Unknown")))
                .toList();
    }
}
```

If 100 workshops return across 100 distinct venues, this can trigger 101 queries: one for workshops plus 100 venue lookups. If workshops share venues or an internal cache absorbs lookups, query counts may be lower; measure actual behavior rather than inferring from code alone.

### 8.2. After Version: Batch-Loading Venues

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

interface BatchVenueRepository {
    Map<String, String> findNamesByIds(Set<String> venueIds);
}

final class BatchedWorkshopSearchService {
    private final WorkshopRepository workshops;
    private final BatchVenueRepository venues;

    BatchedWorkshopSearchService(
            WorkshopRepository workshops,
            BatchVenueRepository venues) {
        this.workshops = workshops;
        this.venues = venues;
    }

    List<WorkshopView> search() {
        List<WorkshopRow> rows = workshops.findVisibleWorkshops();

        Set<String> venueIds = rows.stream()
                .map(WorkshopRow::venueId)
                .collect(Collectors.toSet());

        Map<String, String> venueNames =
                venues.findNamesByIds(venueIds);

        return rows.stream()
                .map(row -> new WorkshopView(
                        row.id(),
                        row.title(),
                        venueNames.getOrDefault(
                                row.venueId(), "Unknown")))
                .toList();
    }
}
```

This snippet illustrates batching strategy. Real implementations must decide null `venueId` handling, empty ID sets, `IN (...)` parameter limits, result ordering, and missing venues. Large lists may require chunked batches.

### 8.3. State Hypothesis and Metrics

Hypothesis:

> Batch-loading venue names will reduce query count scaling with returned workshops, lowering tail latency when database round trips are the bottleneck.

Metrics:

- Primary: endpoint p95 latency.
- Diagnostic: queries/request and database wait time.
- Guardrails: response correctness, error rate, DB CPU, memory, and connection pool.
- Conditions: identical dataset, returned workshop count, venue distribution, request rate, cache state, and configuration.

### 8.4. Hypothetical Measurement Dataset

Suppose a fixed-workload benchmark runs 100,000 requests per version with identical dataset and environment. Numbers below are **illustrative exercises for reading data**, not runs from a real repository.

| Metric | Before | After | Observed change |
| --- | ---: | ---: | --- |
| Mean latency | 180 ms | 145 ms | −19.4% |
| p50 latency | 95 ms | 90 ms | −5.3% |
| p95 latency | 450 ms | 310 ms | −31.1% |
| p99 latency | 1,200 ms | 980 ms | −18.3% |
| Queries/request | 42 | 3 | −92.9% |
| Error rate | 0.10% | 0.11% | +0.01 percentage points |
| DB CPU | 68% | 51% | −17 percentage points |
| App heap peak | 420 MB | 455 MB | +~8.3% |

### 8.5. Grounded Interpretation

From the hypothetical data:

1. Queries/request dropped sharply, matching the predicted batching mechanism.
2. p95 dropped much more than p50, suggesting tail requests gained most.
3. DB CPU fell, consistent with fewer round trips and queries.
4. Heap peak rose, potentially from holding the venue map in memory; verify result caps and allocations.
5. Error rate edged up 0.01 percentage points. Across 100,000 requests, that is roughly 100 errors before vs. 110 after; examine error types, distribution, and variance before judging significance.
6. p99 remains high at 980 ms, leaving a slow request cohort to investigate.

Sound conclusion:

> In this fixed benchmark, batching reduced queries/request and improved p95; DB CPU also dropped. Heap peak increased and p99 stays high, so inspect batch sizes, allocations, and slow-query groups before broad rollout. Error rate stayed roughly flat within scope, though verify error details given low error counts.

Do not write "optimization made production 31.1% faster" when evidence comes solely from a benchmark. Nor claim all SLOs are met solely because p95 passed; check guardrails and functional correctness.

### 8.6. Functional Tests to Keep Alongside Benchmarks

Benchmarks never replace functional tests. After batching:

- Workshops without venues preserve the promised fallback.
- Multiple workshops sharing a venue display the right name.
- No workshops are dropped or duplicated.
- Result ordering matches contract.
- Empty ID sets do not trigger invalid SQL.
- Large datasets stay within batch or query-parameter limits.
- Venues deleted between reads behave as defined.

Use unit tests for mapping and integration tests for repository queries. Benchmarks evaluate performance only under the chosen workload.

## 9. Measuring Code-Quality and Workflow Improvements

Not all improvements surface in latency. When refactoring a module for readability, track change cost and development reliability.

### 9.1. Example: Reducing Places Edited per Rule

Previously, a fee policy lived in three services. After consolidating into a shared policy, the team wants to verify policy edits take less effort.

Track comparable changes:

| Evidence | Before | After |
| --- | --- | --- |
| Independent threshold conditions | 3 | 1 |
| Business files edited per change | 3–4 | 1–2 |
| Completion time for similar change | Median 4 hours | Median 2.5 hours |
| Policy-drift regressions | 2 in 6 months | 0 observed in 2 months |

Interpret cautiously:

- Two months do not prove regressions are eliminated.
- Subsequent changes may have been simpler than earlier ones.
- Fewer edited files alone do not prove lower coupling.
- Completion time reflects author familiarity and requirement complexity.

A reasonable conclusion: "The current structure reduces rule sources requiring edits; early follow-up changes took less time in our sample; keep tracking over further changes."

### 9.2. Example: Improving CI Reliability

If the goal is cutting flaky tests, measure:

- Rate of test runs failing irreproducibly.
- Rerun rate.
- Time from PR open to first feedback.
- Pipeline block rate from infrastructure failures.
- Escaped product defects after reducing flakiness.

Cutting test failures merely by raising retry counts improves dashboards while masking real bugs. Guardrails must confirm regression detection stays intact.

### 9.3. Example: Improving Recoverability

When updating retry or transaction handling, inspect:

- Task success rate after retries.
- Duplicate-processed task count.
- Oldest backlog item age.
- Detection and recovery time.
- Errors needing manual intervention.
- Dropped or dead-lettered task rate.

Rising retry success looks good, yet if average retries per task also surge, the system may be masking a degrading dependency. Inspect both outcomes and incurred cost.

## 10. Traps When Interpreting Results

### 10.1. Cherry-Picking Favorable Metrics Post Hoc

Define primary metrics and guardrails before testing; if adding metrics afterward, label them exploratory analysis.

### 10.2. Reporting Only Means

Means mask tail latency, slow cohorts, and outliers. Inspect percentiles and distributions suited to your goal.

### 10.3. Comparing Mismatched Workloads

If pre-change saw heavy queries and post-change saw light ones, aggregates cannot compare directly. Segment or normalize.

### 10.4. Confusing Correlation with Causation

Metric shifts after release do not automatically prove that release caused them. Control concurrent changes or use comparison groups where possible.

### 10.5. Ignoring Guardrails

Lower latency paired with rising errors, memory, or corrupted data may be unacceptable. Never declare success on the primary metric alone.

### 10.6. Treating Small Samples as Certain Proof

A handful of runs or incidents rarely establish stable trends. Report sample counts and uncertainty.

### 10.7. Treating Proxy Metrics as Ultimate Goals

Fewer lines, higher coverage, fewer queries, or fewer warnings help, yet rarely equal the end goal themselves. Connect proxies to real outcomes.

### 10.8. Ignoring Data-Composition Shifts

Changes in light/heavy ratios, large/small tenants, or cache hit/miss rates flip aggregate metrics. Analyze subgroups before concluding.

### 10.9. Local Optimizations Raising System-Wide Cost

Batching cuts queries yet raises heap; caching cuts latency yet adds staleness; async lifts throughput yet complicates error tracking. Examine end-to-end flow and operational cost.

### 10.10. Assuming Up/Down Always Means Good/Bad

More logging improves observability yet raises storage cost. Longer test runs might reflect essential integration checks. Interpret metrics against goals and guardrails.

### 10.11. Failing to Refresh Baselines After Context Shifts

When traffic, infra, or product shifts sharply, old baselines go stale. Preserve history and establish a new baseline with explicit conditions.

### 10.12. Closing Conclusions Too Early

One good run does not prove durable improvement. Monitor across load cycles, multiple releases, and varied request types before scaling.

## 11. Deciding Next Steps After Re-Measuring

Measurement should drive concrete decisions.

| Result | Appropriate response |
| --- | --- |
| **Primary met, guardrails hold, repeatable** | Keep change, roll out per plan, continue monitoring |
| **Primary met, guardrail degraded** | Weigh trade-offs; tune, cap rollout, or roll back |
| **Primary flat, diagnostics improved** | Find next bottleneck; mechanism worked yet failed to move outcome |
| **Primary worsened** | Verify conditions, hunt regressions, consider rollback |
| **Results swing wildly** | Gather larger sample, refine measurement, cut confounders |
| **Only one segment worsened** | Investigate that cohort; avoid letting overall mean hide it |
| **Insufficient baseline or data** | State limits, design follow-up measurement |
| **Positive effect, higher cost** | Weigh gains against infra/ops cost and product goals |

### 11.1. Keep and Monitor

If primary targets hit, guardrails hold, and results repeat, keep the change—while continuing to:

- Monitor post-rollout in production.
- Check traffic segments absent from benchmarks.
- Record a new baseline if system structure shifted meaningfully.
- Update dashboards/runbooks if needed.
- Document active assumptions.

### 11.2. Adjust Instead of Declaring Total Failure

If query count drops while p95 stays flat, the next bottleneck might be network, serialization, or another dependency. That result still has value: the query hypothesis passed partially, even though user goals remain unmet.

Stop optimizing an exhausted bottleneck. Profile again and pick the next bottleneck based on evidence.

### 11.3. Roll Back When Guardrails Trip

If error rates spike, data corrupts, or resources breach limits, apply pre-defined rollback criteria. Never wait for statistical significance when clear safety, data, or user harm is occurring.

Rolling back is also an improvement-loop outcome: it reveals the hypothesis or implementation failed under current conditions. Record causes and evidence so the next attempt starts stronger.

## 12. Documenting Measurements for Verification

A brief measurement report should include:

- **Question:** what problem are we testing?
- **Hypothesis:** why is the change expected to work?
- **Change scope:** commit, version, config, and rollout.
- **Baseline:** window, dataset, workload, and environment.
- **Primary metric:** definition, unit, and before/after values.
- **Guardrails:** secondary indicators and results.
- **Segments:** cohorts showing meaningful differences.
- **Sample size and uncertainty:** run counts, variance range, data limits.
- **Confounders:** concurrent changes and handling.
- **Conclusion:** what is supported vs. unproven?
- **Decision:** keep, adjust, scale, roll back, or measure more.
- **Follow-up:** owner, metrics, and review trigger.

### 12.1. Illustrative Report Template

```markdown
## Measurement Report: Batch-load venue names

### Question
Does batch-loading venue names cut tail latency in workshop search?

### Hypothesis
Cutting DB round trips lowers p95 when DB wait is the bottleneck.

### Scope
- Before build: build A
- After build: build B
- Dataset and request mix held constant
- Identical JVM and cache warm-up steps

### Hypothetical Results
- p95: 450 ms -> 310 ms (-31.1%)
- Queries/request: 42 -> 3 (-92.9%)
- DB CPU: 68% -> 51%
- Heap peak: 420 MB -> 455 MB
- Error rate: 0.10% -> 0.11%

### Limitations
Data from fixed benchmark; does not yet cover all tenants or peak hours.
Heap increase needs checking with larger datasets.

### Decision
Keep change in test environment; run canary on representative traffic,
watching p99, heap, error rate, and DB pool before broad rollout.

### Follow-up
- Check max batch size.
- Check null/missing venueId handling.
- Inspect slowest query group.
```

This template uses hypothetical figures from the prior example. For real reports, plug in observed data and cite exact dashboards or benchmark tools.

## 13. Checklist Before Concluding an Improvement Succeeded

1. **Is the question clear?** Does the primary metric match user/system goals?
2. **Does the hypothesis state a mechanism?** Which bottleneck does the change target?
3. **Is the baseline trustworthy?** Version, dataset, workload, environment, and timeframe?
4. **Are pre/post conditions comparable?** If different, documented and adjusted?
5. **Are metrics properly defined?** Mean, percentiles, rates, and units calculated consistently?
6. **Is sample size sufficient?** Are results repeatable and representative?
7. **Were distributions and segments checked?** Did averages hide any degraded group?
8. **Did guardrails hold?** Errors, correctness, security, resources, and cost?
9. **Were confounders checked?** Traffic, cache, infra, runtime, dependencies, concurrent releases?
10. **Are correlation and causation separated?** Comparison group or bounded claims used?
11. **Were metrics locked beforehand?** Exploratory post-hoc metrics clearly marked?
12. **Do conclusions match evidence strength?** No turning benchmarks into production claims?
13. **Is the next decision clear?** Keep, adjust, roll back, measure more, or scale?
14. **Are owner and review trigger assigned?** Who tracks, which metrics, for how long?

## 14. Self-Check Exercises

**Question 1.** p95 dropped 30% after merging a PR. Can you conclude the PR caused it?

*Hint:* Not yet. Check workload, cache, traffic, infra, and concurrent changes; use controlled benchmarks or comparison groups where feasible.

**Question 2.** Mean latency dropped while p99 rose. How should this be interpreted?

*Hint:* Most requests may have sped up while the slowest cohort worsened. Check histograms, segments, and tail request types.

**Question 3.** Error rate ticked from 0.10% to 0.11%. Is this a serious regression?

*Hint:* Cannot tell from two rates alone. Check sample counts, absolute error counts, error types, impact, and variance. If safety/data errors appear, act on risk rather than waiting on statistics.

**Question 4.** Why measure query count alongside latency when batching DB reads?

*Hint:* Query count checks the hypothesized mechanism; latency measures user outcome. If queries drop yet latency stays flat, another bottleneck dominates.

**Question 5.** Pre- and post-change p95 were measured under different cache states. Can you compare directly?

*Hint:* Avoid doing so. Measure under identical conditions or segment by cache hit/miss and state limits.

**Question 6.** Tests run faster after removing DB integration tests. Is CI more reliable?

*Hint:* No. Runtime fell at the cost of losing DB-boundary defect detection. Watch flakiness, feedback speed, and escaped defects.

**Question 7.** Overall mean fell while mean for every query type rose. Is that possible?

*Hint:* Yes, when request-mix shares shift—a form of Simpson's paradox. Compare within matching groups or apply constant weights.

**Question 8.** A laptop benchmark shows 40% speedup. Can you claim production improved 40%?

*Hint:* No. Benchmarks prove behavior only for that workload and environment. Use guarded canary/production metrics to assess real impact.

**Question 9.** Heap grew 8% after cutting query counts sharply. What next?

*Hint:* Inspect allocations, map/batch sizes, peak loads, and GC. Compare against memory budgets/SLOs rather than assuming a small bump is fine.

**Question 10.** The team picks p95 as primary metric only after seeing results and noticing p95 looks nicer than mean. What is the risk?

*Hint:* Metric-selection bias / cherry-picking. Lock primary metrics and guardrails upfront; mark post-hoc metrics exploratory.

**Question 11.** Query count fell 90%, yet users see no faster API. Was the change useless?

*Hint:* Not necessarily. Diagnostics confirm fewer round trips, while another bottleneck dominates outcome. Re-profile and evaluate DB cost savings if relevant.

**Question 12.** When should you roll back despite lacking enough samples for statistical certainty?

*Hint:* When guardrails show clear risk—corrupted data, leaks, error spikes, or operational budget breaches. Safety and real harm justify immediate action.

## Key Takeaways

**Re-measuring is verifying a hypothesis in context, not hunting for a pretty post-change number.** Lock baseline, primary metrics, diagnostics, and guardrails upfront; keep conditions comparable; inspect distributions, segments, sample sizes, and confounders.

Good results require proportional interpretation: separate observations from causes, benchmarks from production, and proxies from user outcomes. If primary metrics hit while guardrails fail, tune or roll back; if mechanisms improve while outcomes lag, find the next bottleneck; if data lacks certainty, measure more.

An improvement loop closes only when **results are documented, next decisions are grounded, and the system stays monitored**. This habit helps teams raise code quality responsibly, keeping software **reliable, understandable, and easy to change** over time.
