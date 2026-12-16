# Evaluating Response Time, Stability, and Maintenance Cost

Contract testing helps teams detect integration-breaking changes early between consumers and providers. However, a contract testing program delivers operational value only when it provides sufficiently fast feedback, runs reliably, and incurs reasonable maintenance costs. If provider verification takes tens of minutes, flakes frequently, or demands heavy effort to update contracts, teams may skip tests, disable gates, or lose trust in the results.

Evaluating a contract testing program requires looking simultaneously at three axes:

1. **Response time:** how long it takes from making a change to receiving actionable results; including consumer tests, provider verification, Broker queries, and CI queues.
2. **Stability:** whether results are reproducible, what the flaky/false-failure rate is, whether evidence binds to the right contract and application versions, and whether dependencies like Pact Broker/repositories stay available.
3. **Maintenance cost:** total effort to author, review, update, execute, debug, upgrade, and operate the contract testing system; including infrastructure costs and the cost of slow feedback.

These three axes interact. Increasing parallelism can cut runtime while raising CPU, memory, and test-data contention. Adding interactions improves coverage while increasing maintenance cost. A strict gate can prevent incompatible releases, yet if false failures run too high, teams will seek bypasses. The goal is designing a system fast and trustworthy enough for teams to sustain long-term.

This lesson belongs to the **Operations and Governance** chapter of the Java/Spring contract testing practice module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on measurement, scorecards, internal SLOs, trend analysis, cost of ownership, exception governance, and CI/CD improvement examples. Numeric thresholds in examples merely illustrate target setting; each team must choose thresholds based on its baseline, risk, and actual architecture.

## 1. Identify the Exact Measurement Target

The phrase "response time" can refer to several quantities. Name them clearly before collecting metrics.

| Quantity | Definition | Used to evaluate |
|---|---|---|
| Contract test duration | Execution time of test process/task | Cost of running tests |
| Pipeline feedback time | From commit/PR to contract gate result | Developer feedback speed |
| Broker query latency | Time to fetch Pact/verification data from Broker | Dependency and selection health |
| Provider verification duration | Time to run interactions against provider | Provider test harness efficiency |
| Consumer test duration | Time to run consumer Pact/SCC stub tests | Client test speed |
| Production API latency | Time real API takes to answer requests | Production service performance |
| Broker service latency | Time Pact Broker takes to answer requests | Control-plane service performance |

Never use provider verification duration to conclude whether a production API is fast or slow. Contract verification sends a controlled handful of requests, generating insufficient load to measure production capacity or latency distributions. Assessing endpoint p95/p99 requires performance/load testing with proper workloads and environments.

### 1.1. Distinguishing execution time from wait time

A pipeline's test execution might take only 90 seconds while developers wait 12 minutes because:
- CI runners sit queued.
- Dependencies/artifacts must be re-downloaded.
- Docker image pulls are slow.
- Pact Broker or repositories respond slowly.
- Prior builds occupy workers.
- Automatic retries inflate elapsed time.

Therefore, measure both **execution time** and **end-to-end feedback time**. Optimizing test code will not fix queue times; adding runner capacity will not fix test suites slowed by repeated setup.

## 2. Building a Response-Time Metric Set

A minimal metric set should include:

- p50, p90, and p95 pipeline feedback time.
- p50 and p95 consumer contract test duration.
- p50 and p95 provider verification duration.
- Setup/teardown time for Broker, databases, or containers.
- CI queue time.
- Broker query/download latency.
- Rate of jobs exceeding time thresholds.
- Time from initial failure to actionable diagnostics.

Means help calculate total cost, yet can hide a few very slow runs. p95 shows where most runs sit below a threshold while still capturing tail latency. Track both percentiles and daily/weekly trends.

### 2.1. Calculating pipeline feedback time

It can be modeled as:

```text
Feedback time =
    CI queue time
  + dependency/setup time
  + contract test execution
  + report/publication time
  + result notification delay
```

Illustrative example:

| Component | Duration |
|---|---:|
| CI queue | 2 min 10 sec |
| Dependency and container setup | 1 min 35 sec |
| Consumer tests | 55 sec |
| Provider verification | 2 min 40 sec |
| Publish/report | 25 sec |
| **Total** | **7 min 45 sec** |

If the target is 6-minute feedback, shaving 20 seconds off publish/report will not suffice. Queue and setup dominate the breakdown. Measuring each segment reveals where to invest.

### 2.2. Using percentiles instead of only the mean

Suppose a week has 100 PR runs:

| Metric | Hypothetical value |
|---|---:|
| p50 | 4.2 min |
| p90 | 7.8 min |
| p95 | 10.5 min |
| p99 | 18 min |
| Mean | 5.1 min |

A mean of 5.1 minutes appears to meet a 6-minute target, yet 10% of runs exceed 7.8 minutes. Teams should investigate the tail: runner saturation, image pulls, Broker retries, or specific provider suites with heavy fixtures.

## 3. Measuring Stability and Reproducibility

A trustworthy test yields identical results under:
- Same commit.
- Same contract revision.
- Same provider build.
- Same configuration.
- Same dependency/image versions.
- Equivalent input data or provider states.

Stability does not mean "high pass rate." A test that always passes because it runs zero interactions is useless. A test that fails accurately when the provider breaks a contract is desired behavior. Separate true failures, infrastructure failures, and flaky failures.

### 3.1. Classifying outcomes

| Outcome | Meaning | Action |
|---|---|---|
| Contract mismatch | Provider/consumer fails to satisfy contract | Investigate implementation or contract change |
| Test setup failure | Provider state, Spring context, or test fixture error | Fix test harness |
| Infrastructure failure | Broker, repository, Docker, or network unavailable | Investigate dependency/runtime |
| Flaky failure | Same inputs yield unstable results | Find races, shared state, or timing issues |
| Zero interactions/tests | No real behavior verified | Block false green; fix discovery/selection |
| Stale evidence | Results bound to different contract/provider versions | Fix versioning/provenance |
| Expected pending failure | New Pact under pending/WIP policy | Track policy; do not count as provider pass |

A dashboard showing only pass/fail counts is insufficient for governance. Store categories and root causes so teams know whether time goes to genuine incompatibilities or test environment issues.

### 3.2. Flake rate

One definition:

```text
Flake rate =
  flaky runs / eligible test runs × 100%
```

Count runs as flaky only when rerunning the same revision/configuration alters the outcome without any explanatory code/contract change. Do not automatically classify every failure disappearing on retry as flaky; the first run may reflect a real infrastructure outage or a reproducible race condition.

Example: 12 retries confirm 3 non-reproducible failures on the same commit across 600 runs:

```text
Flake rate = 3 / 600 × 100% = 0.5%
```

This is purely a calculation example. Acceptable targets depend on gate criticality; a critical deployment gate may demand tighter tolerance than an advisory suite.

## 4. Measuring Stability of Pact Broker and Artifact Repositories

Contract pipelines rely on control-plane services:
- Pact Broker to query Pacts, consumer versions, branches, deployments, and verification records.
- Maven/Ivy repositories to fetch SCC stub artifacts.
- CI artifact stores to hold test reports and generated artifacts.
- Container registries to pull broker images for Testcontainers if running transport integration tests.

Metrics to monitor:
- Availability and error rate.
- p50/p95 request latency.
- 401/403/404/5xx counts.
- Timeout/retry rate.
- Artifact resolution success rate.
- Artifact download duration by size.
- Verification publish success rate.
- Count of provider verifications selecting zero Pacts.

Do not conflate a Broker 404 caused by a provider/selector having no Pacts with Broker HTTP 5xx errors. A valid query returning zero Pacts may be a selection/configuration issue; a service outage is a separate problem.

### 4.1. Availability and freshness are distinct dimensions

The Broker can be available while data is stale because a consumer publish task was skipped. Conversely, a consumer may publish a new Pact yet provider selectors miss that branch/version. Track:
- Latest successful Pact publish per consumer.
- Published consumer version/branch.
- Latest provider verification timestamp.
- Verified Pact revision.
- Provider build/version publishing verification results.

A green Broker dashboard does not prove contract pipelines are using the latest Pacts or deployed consumer versions.

## 5. Measuring Maintenance Cost Across the Lifecycle

Contract testing costs extend beyond writing a contract. Total cost of ownership (TCO) should include:

1. **Authoring:** writing interactions, provider states, message metadata, and matchers.
2. **Review:** reviewing contract changes, evaluating breaking changes, and assessing consumer impact.
3. **Test harness:** maintaining base classes, fixtures, Spring contexts, and broker/container setups.
4. **Execution:** CI runners, container compute, artifact storage, and network.
5. **Debugging:** triaging errors, reproducing failures, and fixing flaky tests.
6. **Broker/repository operations:** upgrades, credentials, backups, access control, and availability.
7. **Version governance:** branch/tag/deployment metadata, retention, and cleanup.
8. **Upgrade/compatibility:** Pact JVM, SCC, Spring Boot, JUnit, Testcontainers, and broker versions.
9. **Onboarding:** documentation, templates, support, and training consumer/provider teams.
10. **Exception handling:** waivers, expirations, risk reviews, and follow-ups.

A fast contract test requiring 30 minutes of manual debugging per failure can cost more than a slightly slower test offering clear diagnostics.

### 5.1. Estimating maintenance effort

Person-hours can be logged by work category per sprint/month:

| Category | Example monthly effort |
|---|---:|
| Authoring/updating contracts | 12 hours |
| Fixing provider states/test harness | 8 hours |
| Debugging flaky/infrastructure issues | 10 hours |
| Broker/repository operations | 4 hours |
| Upgrading dependencies | 6 hours |
| Reviews/governance/onboarding | 5 hours |
| **Total** | **45 hours** |

Numbers are illustrative. Use issue labels, time tracking, or incident records to gather real data. Do not measure merely by lines of DSL or Pact file counts; volume reflects neither effort nor quality.

### 5.2. CI cost

A simple estimation formula:

```text
Monthly CI cost =
  total runner minutes × cost per runner minute
  + container compute
  + artifact storage/egress
  + Broker/repository operating cost
```

Hypothetical example:
- 1,200 contract pipeline runs/month.
- 6 runner-minutes per run.
- Internal rate of 0.012 currency units/runner-minute.

```text
1,200 × 6 × 0.012 = 86.4 units/month
```

This is an illustrative model. With shared runners, allocate costs by team/project or resource consumption. Avoid double-counting container minutes already billed inside runner pricing.

## 6. Three-Axis Scorecard

A scorecard tracks progress over time without collapsing all indicators into a single number.

| Axis | Key metrics | Governance question |
|---|---|---|
| Response time | p50/p95 feedback time, queue time, execution time | Do developers receive feedback early enough? |
| Stability | Flake rate, infrastructure failure rate, zero-test count, evidence freshness | Are results trustworthy and reproducible? |
| Maintenance cost | Person-hours, CI cost, incident/debug time, upgrade effort | Can teams sustain this as consumers/contracts grow? |

Evaluate by trends:
- Improving if p95 drops without increasing flake rate.
- Improving if false failures drop without losing contract mismatch detection.
- Improving if maintenance hours drop while preserving consumer/provider coverage.
- Warning if pass rate spikes simultaneously as interaction counts drop to zero.
- Warning if CI speeds up by skipping provider verification or using stale stubs.

### 6.1. Never optimize a single metric in isolation

For example, cutting provider test time by running only 10% of interactions speeds feedback at the expense of coverage. Increasing retries makes pipelines greener while stretching feedback loops and hiding flaky tests. Deleting old Pacts speeds Broker queries while dropping deployed consumer versions.

Every optimization must include guardrails: actual interactions executed, selected consumer versions, evidence freshness, and false-negative risk.

## 7. Setting Internal SLOs for Contract Pipelines

Internal SLOs are pipeline quality targets, not production API latency commitments. For example, a team might set:

| SLI | Illustrative SLO | Scope |
|---|---|---|
| PR feedback p95 | ≤ 8 minutes | Consumer + provider contract checks |
| Provider verification completion | ≥ 99% eligible runs | Excludes approved maintenance windows |
| Flaky failure rate | ≤ 0.5% | Identical revision/configuration |
| Zero-interaction runs | 0 outside approved exceptions | Required provider verification |
| Pact publish success | ≥ 99.5% | Consumer CI publication |
| Verification evidence freshness | Every provider release build holds matching record | Provider version/contract revision |
| Debuggable failures | ≥ 95% failures carry category and run link | CI reporting |

Numbers illustrate how to formulate SLOs. Before setting targets, measure a multi-week baseline, define the run population, and cleanly exclude maintenance windows. Do not set 100% availability targets on dependencies the team does not own without corresponding measurement or guarantees.

### 7.1. Error budgets

If an SLO permits a small failure margin, error budgets help teams decide when to invest in reliability instead of expanding coverage or upgrading frameworks. For example, if 1% of eligible runs may suffer infrastructure interruptions, the team has a finite outage budget. Once exhausted, prioritize reliability fixes before adding more contract features.

Never use error budgets to legitimize provider contract mismatches. True incompatibilities are product signals requiring resolution, not infrastructure noise.

## 8. Optimizing Response Time Without Losing Evidence

Optimization directions:

### 8.1. Run the right scope

- Consumer tests resolve only stub artifacts needed by that consumer module.
- Provider verification selects consumer versions per deployment/release policy.
- Separate HTTP and message contracts if harnesses/setups differ.
- Avoid downloading full Pact history when only defined versions are needed.
- Avoid re-running unrelated modules when unaffected contracts change.

Never narrow selectors so far that deployed consumers are dropped. Scope must follow policy, not speed alone.

### 8.2. Cache dependencies and container images

Caching Gradle/Maven dependencies and Docker images lowers setup time. Ensure:
- Cache keys track dependency lockfiles/versions.
- Never cache credentials or tokens.
- Pin image digests/tags.
- Avoid stale caches masking failed artifact publication.
- Log resolved dependency/image versions in build logs.

### 8.3. Controlled parallelism

Independent provider suites can run in parallel, provided you isolate:
- Databases/schemas/test tenants.
- Provider states.
- Stub ports.
- Broker topics/consumer groups.
- Output directories and report files.

If two interactions mutate a shared database or share topics/groups, parallelism increases flakiness. Measure both runtime and flake rate after changes.

### 8.4. Reduce Spring context startup

Spring test context startup can dominate runtime. You can:
- Reuse contexts when configurations match.
- Split test slices when the full application is unnecessary.
- Avoid recreating containers per test method when suite scope is safe.
- Avoid sharing contexts if state leakage causes flakiness.

Never optimize startup by replacing critical provider beans with mocks during provider verification; doing so stops testing the real implementation.

## 9. Improving Stability

Common flakiness sources:
- Shared mutable databases/test data.
- Non-idempotent provider state setups.
- Order-dependent tests.
- Async message delivery with overly tight timeouts.
- Fixed/colliding ports.
- Container lifecycles out of sync with Spring contexts.
- Consumer/provider versions shifting mid-task.
- Non-deterministic `latest` selectors.
- Transient Broker/repository failures.
- Unstable discovery of generated tests.

Improvements:
1. Pin dependency, image, and artifact versions.
2. Use isolated provider states with setup/teardown.
3. Use dynamic ports.
4. Use bounded polling instead of fixed sleeps.
5. Attach unique event/request IDs.
6. Log selected Pact coordinates and interaction counts.
7. Never publish verification on zero interactions outside policy.
8. Bound retries and separate infrastructure retries from test retries.
9. Archive JUnit XML, Broker response summaries, and artifact digests.
10. Rerun the exact commit to confirm flakes without altering code during diagnostic retries.

### 9.1. Retries must be bounded

Retrying every failure until green breeds false confidence and unpredictable feedback times. Retries fit only categorized transient failures, capped at a maximum count, while preserving initial failure results. A deterministic provider contract mismatch must never be retried like a network blip.

### 9.2. Reproducibility records

Each run should record:
- Git commit/provider build.
- Consumer version/branch.
- Pact revision or SCC contract revision.
- Resolved stub artifact coordinates/digest.
- Pact Broker URL/environment.
- Dependency versions.
- Container image tags/digests.
- Test selectors/configuration.
- JUnit report and run ID.

This data enables run reproduction and detection of stale evidence.

## 10. Reducing Maintenance Cost Through Sound Contract Design

A maintainable contract:
- Captures behavior the consumer genuinely needs.
- Uses matchers for volatile data while preserving semantic invariants.
- Avoids locking fields the provider does not promise.
- Defines clear, reproducible provider states.
- Names interactions after behaviors.
- Avoids unnecessary duplicate interactions.
- Has consumer/provider owners.
- Follows consistent version/branch policies.
- Has a clear retirement path once consumers leave deployments.

Overly strict contracts turn internal refactors into widespread edits. Overly loose contracts miss breaking changes. Reviews must ask: is this field/header/status a real consumer dependency? If yes, protect it; if not, avoid locking it unnecessarily.

### 10.1. Measuring contract churn

Track:
- Interaction edits per month.
- Rate of contract edits causing provider verification failures.
- Consumers requiring updates per change.
- Waiver/override counts.
- Ownerless contracts.
- Old Pacts/versions retained due to deployed consumers.

High contract churn is not inherently bad; an API may be evolving rapidly. Distinguish intentional evolution from constant edits caused by unstable models or poor matchers.

### 10.2. Controlled contract retirement

Never delete a Pact merely because it is old. Before retiring:
- Confirm consumer versions are no longer deployed/released in supported environments.
- Check deployment records.
- Confirm provider release policies no longer require that contract.
- Retain records per audit policy.
- Document decisions/owners.

For SCC stub artifacts, apply retention per release/consumer dependency policies; never delete versions still used by consumer builds or deployed environments.

## 11. The Cost of False Failures and Bypasses

A contract gate with frequent false failures incurs costs beyond CI:
- Developers re-running jobs repeatedly.
- Teams debugging infrastructure instead of product code.
- PRs stalled in queues.
- Eroding trust in the gate.
- Teams filing exceptions or deleting tests.
- Rising release risk as bypassing becomes habitual.

False passes are equally costly:
- Provider mismatches leak into integration environments.
- Consumers break upon deployment.
- Hotfixes/rollbacks and incident response.
- Lost time reconstructing which versions/contracts were checked.

Track:
- Monthly bypasses/waivers.
- Time from first failure to root cause.
- Percentage of failures caused by infrastructure.
- Percentage of test retries flipping from fail to pass.
- Incidents caused by contract drift.
- Post-release remediation cost.

Never measure success solely by passing test counts. A trustworthy gate classifies accurately and keeps traceable evidence.

## 12. Governance: Owners, Exceptions, and Target Changes

Each provider/contract family should have:
- A provider owner.
- Consumer owners or participant teams.
- A contract source owner.
- A CI pipeline owner.
- A Broker/repository platform owner.
- Someone accountable for SLOs and periodic reviews.

### 12.1. Exceptions/waivers

When overriding a verification failure, waivers must include:
- Consumer/provider pair and contract version.
- Specific rationale.
- Accepted risk/impact.
- Approver.
- Expiration date.
- Remediation work item.
- Exit criteria for removing the waiver.

Never grant indefinite waivers or blanket waivers across an entire provider. Waivers must not become a routine shortcut around provider mismatches.

### 12.2. Periodic reviews

Monthly or per release cycle, review:
- Is p95 feedback time creeping upward?
- Are flake/infrastructure failures breaching budgets?
- Which consumer versions are no longer deployed?
- Which contracts lack owners?
- Do Broker/repositories have errors or backlogs?
- Which dependency upgrades are overdue?
- Is CI cost rising due to run count, duration, or container setup?
- Which waivers are nearing expiration?

Reviews must produce actions with owners and deadlines, not merely refreshed dashboards.

## 13. Example Operational Scorecard

A team might use the following hypothetical scorecard for illustration:

| Metric | Baseline | Target | Monthly result | Assessment |
|---|---:|---:|---:|---|
| PR feedback p95 | 11 min | 8 min | 7.5 min | Met |
| Provider verification p95 | 6 min | 4 min | 4.8 min | Needs improvement |
| Flake rate | 1.2% | ≤ 0.5% | 0.4% | Met |
| Broker publish success | 98.7% | ≥ 99.5% | 99.7% | Met |
| Zero-interaction runs | 2 | 0 | 0 | Met |
| Maintenance effort | 52 hrs/month | 40 hrs | 43 hrs | Near target |
| CI cost | 100 units | 90 units | 92 units | Near target |

Numbers above are examples. Never use colors or composite scores to mask root causes. Missing the provider verification p95 target calls for inspecting slow suites, interaction counts, provider state setup, and Spring context startup. Maintenance effort near target may justify investing in shared test harnesses or clearer contract ownership.

### 13.1. Calculating delta

If baseline p95 was 11 minutes and the new result is 7.5 minutes:

```text
Improvement = (11 - 7.5) / 11 × 100%
            ≈ 31.8%
```

If maintenance effort drops from 52 to 43 hours/month:

```text
Reduction = (52 - 43) / 52 × 100%
          ≈ 17.3%
```

Place these numbers beside flake rates, interaction counts, and consumer coverage to ensure gains did not come from silently dropping checks.

## 14. Investigation Workflow When Metrics Degrade

### When feedback time increases

1. Split queue, setup, execution, and publication times.
2. Identify the suite/provider/consumer driving the increase.
3. Compare interaction counts and selectors.
4. Check dependency/image downloads and Broker latency.
5. Inspect Spring context/container startup.
6. Check whether new tests run sequentially or parallelism was disabled.
7. Apply one targeted optimization and re-measure p50/p95.

### When flake rate increases

1. Categorize failures across contract/setup/infrastructure/timing.
2. Re-run the exact commit/configuration to reproduce.
3. Inspect shared databases, provider states, ports, and async waits.
4. Check Broker/repository retries.
5. Identify recent changes to parallelism/dependencies/images.
6. Fix root causes and monitor flake rate afterward.

### When maintenance cost increases

1. Break effort across authoring, debugging, operations, and upgrades.
2. Identify duplicate or ownerless contracts.
3. Spot copy-pasted test harnesses/fixtures.
4. Inspect waiver and exception backlogs.
5. Evaluate overly strict or overly loose contract matchers.
6. Calculate CI costs by runner/container/storage.
7. Pick the highest-impact investment with an assigned owner.

## 15. Pact and Spring Cloud Contract: Shared and Tool-Specific Metrics

Some metrics apply to both:
- Consumer/provider feedback time.
- Verification success/failure categories.
- Flake rate.
- Interaction count.
- Contract churn.
- Maintenance effort.
- CI compute cost.
- Evidence freshness.

Some metrics are tool-specific:

| Aspect | Pact/Pact Broker | Spring Cloud Contract |
|---|---|---|
| Source selection | Broker selectors, branches, deployments, tags | Contract DSL directory/build configuration |
| Artifact access | Pact Broker API | Stub JAR via Maven/Ivy or classpath |
| Verification evidence | Broker verification records | Generated test reports + publication gate |
| Consumer stubs | Pact mock server | Stub Runner mappings/server |
| Tool-specific operational metric | Broker query/publish/verification API latency | Stub artifact resolution/startup latency |
| Failure investigation | Pact selection, participant/version metadata | DSL generation, classifier, mappings, Stub Runner mode |

Do not lump "Pact Broker latency" and "Maven repository artifact resolution" into one undifferentiated metric. Both affect feedback time yet have distinct owners and causes.

## 16. Anti-Patterns in Operational Evaluation

Avoid:
- Measuring only the mean while ignoring p95/p99.
- Inferring provider verification from passing consumer tests.
- Counting task success without counting executed interactions.
- Retrying every failure until green.
- Selecting non-deterministic `latest` Pacts/stubs in release gates.
- Keeping waivers indefinitely.
- Deleting old Pacts/stubs without checking deployed consumers.
- Optimizing runtime by silently cutting coverage.
- Calling provider verification duration "production API latency."
- Measuring cost solely by CI bills while ignoring engineering hours.
- Comparing two months with differing PR/interaction volumes without normalization.
- Using dashboard pass rates to mask zero-test false greens.

## 17. 30-Day Improvement Plan

A practical plan can be split by week:

| Phase | Activities | Expected output |
|---|---|---|
| Week 1 | Instrument queue/setup/execution/publication; categorize failures | Baseline p50/p95, flake, infrastructure errors |
| Week 2 | Fix top 2–3 causes across state isolation, caching, or runner saturation | Faster feedback without higher flake |
| Week 3 | Audit contract owners, selectors, waivers, and artifact retention | Clear ownership and evidence policies |
| Week 4 | Compute maintenance/CI costs, set SLOs, and review dashboard | Scorecard and owner-assigned improvement backlog |

Never pursue runtime reduction at all costs. Every change must document:
- Before/after metrics.
- Before/after coverage/interaction counts.
- Before/after flake rates.
- Compute/person-hour costs.
- Accepted risks or trade-offs.

## 18. Periodic Evaluation Checklist

### Response time
- [ ] End-to-end PR feedback time is measured.
- [ ] Queue, setup, test execution, and publication are separated.
- [ ] p50/p90/p95 are tracked, not only mean.
- [ ] Dominant suites/providers in runtime are known.
- [ ] Test duration is not confused with production API latency.
- [ ] Runtime optimizations do not silently reduce interaction coverage.

### Stability
- [ ] Failures are classified as contract/setup/infrastructure/flaky.
- [ ] Flake rate is measured on identical revisions/configurations.
- [ ] Provider states and test data are isolated.
- [ ] Dependencies, images, and artifact versions are pinned.
- [ ] Pact selection/interaction counts are tracked.
- [ ] Zero-interaction/zero-test runs never pass by default.
- [ ] Verification evidence binds to accurate contract/provider versions.
- [ ] Broker/repository availability and freshness are monitored.
- [ ] Retries are bounded and never mask contract mismatches.

### Maintenance cost
- [ ] Effort is logged across authoring/review/debug/operations/upgrades.
- [ ] CI/container/storage costs are calculated.
- [ ] Contracts have owners and lifecycle policies.
- [ ] Waivers include rationales, approvers, and expirations.
- [ ] Retention does not purge contracts of deployed consumers.
- [ ] Upgrade cadence exists for Pact/SCC/Spring/Testcontainers.
- [ ] Periodic reviews assign action owners.
- [ ] Bypasses and remediation effort are tracked.

## Conclusion

Evaluating contract testing requires combining **response time, stability, and maintenance cost**. Response time reveals how long developers wait and which pipeline stage adds latency. Stability confirms results are trustworthy, reproducible, execute full interactions, and bind to exact versions. Maintenance cost shows whether teams can sustain contracts, test harnesses, Brokers, repositories, and CI as consumers and providers scale.

Never optimize one axis by silently weakening the other two. A fast yet flaky pipeline loses trust; a stable yet sluggish pipeline gets bypassed; a contract-rich pipeline with runaway maintenance costs becomes a burden. Establish baselines, track percentiles and failure categories, set internal SLOs, assign ownership to contracts and evidence, and iterate from trends. With Pact/Pact Broker and Spring Cloud Contract, this governance enables CI/CD to deliver fast, traceable, and sustainable compatibility evidence long-term.
