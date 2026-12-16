# Handling Non-Reproducible or Environment-Specific Defects

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, testing teams must handle both consistently reproducible bugs and failures that occur only intermittently or in specific environments. These issues are difficult to investigate because the next run may pass, local developer machines may not exhibit CI failures, or only a specific runtime, OS, browser, or backing service version is affected.

Being unable to reproduce does not mean a defect does not exist. Nor does a subsequent passing run erase evidence from an earlier failure. The goal is to preserve first-failure data, identify relevant conditions, improve reproducibility, classify the true fault source, and verify the fix in the exact environment where the issue appeared.

## 1. Recognizing the two classes of hard-to-reproduce defects

Two patterns frequently appear, sometimes together:

**Intermittent failures** appear in some runs but not all. For example, an API test fails 2 out of 50 runs, a UI test times out under heavy runner load, or a job occasionally loses its database connection. Causes may depend on timing, execution order, load, race conditions, data, or external services.

**Environment-specific failures** appear only on a particular platform or configuration combination. For instance, a file-reading test passes on Windows but fails on Linux, one browser engine behaves differently, or a newer runtime alters library behavior. The fault may reproduce deterministically within that environment while never appearing elsewhere.

| Failure type | Indicators | Key investigation questions |
|---|---|---|
| Intermittent | Same commit and config yield varying outcomes across runs | Which conditions trigger the failure? What are its rate and distribution? |
| Environment-specific | One or a few environment cells fail while others pass | Which environmental difference correlates with the faulty behavior? |
| Combined | Fails randomly only within one environment | Is there an interaction between environment differences and timing/load/order? |

Before choosing a response, identify the type and observed scope. Never label a bug "flaky" simply because it happens on CI and not locally—it may be a deterministic defect under CI-specific conditions.

## 2. Preserving first-failure evidence

When a failure occurs, prioritize saving evidence before retrying, restarting services, or tearing down environments. Those actions can destroy the exact state needed for investigation.

Minimum data to preserve:

| Category | Data to retain |
|---|---|
| Identifiers | Run ID, job ID, commit SHA, branch, test ID, module, and shard |
| Outcomes | Expected/actual, assertions, exit code, per-attempt status, duration |
| Environment | OS, CPU architecture, runtime, browser, compiler, package manager, runner/image |
| Dependencies | Lockfile, image digest, database version, cache, and backing services |
| Data | Fixtures, migrations, seeds, namespaces, initial state, and redacted inputs |
| Configuration | Non-secret environment variables, feature flags, timezone, locale, timeouts, concurrency |
| Technical evidence | Raw logs, stack traces, test reports, trace IDs, request IDs, metrics, screenshots/videos where applicable |
| History | Run counts, pass/fail runs, retries, test execution order, and recent changes |

Record timestamps with timezones, preferring UTC when correlating across systems. Retain runner and backing service logs covering the same time window. Use request IDs or trace IDs to stitch logs across components.

Do not save only a screenshot or a single stack trace line. A screenshot shows UI state at one instant but rarely explains which request failed. Similarly, a stack trace shows where an error was caught, not necessarily where the root cause originated.

Retain both the first run's results and all retry attempts. If a test fails then passes on retry, that pattern is critical evidence for stability assessment. Never overwrite older reports with the latest run.

## 3. Confirming scope and failure conditions

Before trying to reproduce, summarize the failure in one clear conditional sentence:

> Test `checkout_applies_tax` intermittently times out on Linux runners with 4 workers when calling the tax sandbox; local developer runs have not observed the failure.

A good description names the test, symptom, environment, and known conditions. Avoid writing "CI fails randomly", which offers no guidance for choosing the next experiment.

Next, bound the scope:

- A single test or the whole suite?
- One module or multiple modules?
- One shard/worker or every worker?
- One specific runner or all runners using that image?
- One fixed environment or a cluster of configs?
- A specific time window, load level, or test ordering?
- Parallel execution only, or sequential runs too?
- Related to stale data, caches, or shared services?

The clearer the scope, the fewer hypotheses you need to test. If failures happen only on shard 3, compare its test manifest, workers, resources, and logs against other shards before modifying the entire pipeline.

## 4. Increasing reproducibility for intermittent failures

Intermittent bugs typically require repeated runs under controlled conditions. Start by pinning controllable inputs:

1. Use the exact same commit and artifacts.
2. Use the same runtime, dependencies, and service configuration.
3. Use the same initial data and random seed if applicable.
4. Keep worker count, concurrency, timeouts, and test order matching the original failure.
5. Run enough iterations and log every outcome.
6. If load-dependent, recreate equivalent load intensity and cadence.

Once the phenomenon reproduces, vary one factor at a time to isolate it. For example, run the suite with 1 worker vs. 4 workers; or keep concurrency while switching from a shared database to isolated schemas. Changing runtime, seed, workers, and timeouts all at once prevents knowing which change eliminated the failure.

### 4.1. Planned repeated execution

Set a target run count or observation window upfront rather than stopping at the first pass. Rare bugs require more trials. If failure probability per independent run is `p`, the probability of seeing zero failures across `n` runs is:

\[
P(\text{no failure observed}) = (1-p)^n
\]

For instance, if a bug occurs at roughly 5% across independent runs, about 59 runs are needed for at least 95% probability of observing it once. This is only an estimate: runs may not be independent, load varies over time, and the true rate is unknown. Observing zero failures over a batch does not prove the bug is gone.

Record runs in a table:

| Run | Commit | Environment | Workers | Seed | Result | Notes |
|---:|---|---|---:|---:|---|---|
| 1 | `abc123` | Linux image A | 4 | 731 | Fail | Timed out on tax request |
| 2 | `abc123` | Linux image A | 4 | 731 | Pass | No timeout |
| 3 | `abc123` | Linux image A | 4 | 731 | Pass | Low runner load |
| 4 | `abc123` | Linux image A | 4 | 731 | Fail | Same timeout signature |

This data is illustrative. Real tracking tables need run IDs, timestamps, artifacts, and load metrics so runs remain auditable.

### 4.2. Using deterministic seeds and data

If tests generate random data, log each run's seed and support replaying it. Seeds recreate data sequences, though they do not automatically recreate thread scheduling, network conditions, or background load. For order-dependent bugs, log test ordering and worker assignments too.

Do not lock long-term test suites to one permanent seed if the goal is exploring diverse random cases. Use deterministic seeds for reproducing bugs while continuing varied seeds in scheduled suites. Save failing seeds to create stable regression inputs.

### 4.3. Adding observability at key points

Add structured logs, correlation IDs, trace spans, metrics, and timestamps at critical boundaries—such as connection pool waits, API calls, retry counts, transaction states, and worker IDs. Logs should establish event ordering rather than emitting generic lines like "operation failed".

Instrumentation can alter timing. Avoid putting sleeps or breakpoints into baseline measurement runs; enable debug tracing in a separate reproduction run and note that configuration. If extra logging makes the bug vanish, that strongly hints at a race condition or timing sensitivity.

## 5. Investigating environment-specific failures

Do not stop at environment names like "Linux" vs. "Windows". Collect actual runner and service manifests, then compare dimension by dimension.

| Dimension | Example causes | How to check |
|---|---|---|
| OS/filesystem | Case sensitivity, path separators, executable bits, newlines | Check filenames, permissions, paths, and shell commands |
| Runtime/compiler | Behavior shifts, warnings, concurrency handling, API differences | Record exact versions; run the same test across each version |
| Browser/driver | Engine, timing, rendering, or supported API differences | Pin browser/driver; save console and network logs |
| Locale/timezone | Date, number, character formatting, and expiration timestamps | Record locale/timezone; test fixed configs and required matrix |
| Dependencies | Different lockfiles, package managers, dynamically fetched binaries | Clean install from lockfile; diff dependency trees and checksums |
| Database/services | Version, extension, collation, isolation level differences | Compare images, schemas, configs, and query plans |
| Resources | Different CPU/RAM/IO/connection limits | Measure peaks, quotas, pools, and wait times |
| Network | DNS, proxy, TLS, rate limits, latency, firewalls | Use request IDs, traces, proxy logs, and connect timings |
| Security/permissions | Runner user lacks permissions, differing certs or secrets | Compare job identity and least-privilege grants |
| Cache/artifacts | Stale caches or non-identical builds | Run clean builds; record cache keys and artifact digests |

Run the exact same commit across both failing and passing environments. Where possible, align container images or toolchains to reduce drift. Still, containers do not replace native testing when products support multiple OSes: filesystem mounts, networking, CPU architectures, and resource limits can still diverge.

Never assume CI is always right and local machines wrong, or vice versa. Both are environments requiring documentation. If the product commits to supporting a platform, a failure confined to that platform is still a defect requiring resolution.

## 6. Separating product defects, test defects, and infrastructure failures

Similar symptoms can arise from different layers. Accurate classification routes work properly and prevents hiding defects behind retries.

| Category | Common indicators | Evidence to gather | Action |
|---|---|---|---|
| Product defect | Behavior violates requirements, often with reproducible steps or traces showing bad logic | Expected/actual, requests/traces, data, confirming test | File defect, fix logic, add regression test |
| Test design defect | Order dependence, wrong assertions, shared fixtures, fixed sleeps | Isolated vs. suite runs, fixture state, execution timeline | Fix test, isolate data, synchronize on conditions |
| Data/environment defect | Fails only with certain seeds, schemas, locales, permissions, or configs | Environment manifest, seed, migration, config diff | Standardize or expand test environment |
| Infrastructure failure | Runner disconnect, OOM, service outage, quota exhaustion | Runner events, metrics, service logs, exit codes | Fix infrastructure and perform controlled re-run |
| External dependency | Unstable sandbox API, DNS, or shared external service | Traces, upstream status, latency, incident history | Use stubs for lower-tier tests; manage integration dependencies |

Do not classify a failure as infrastructure merely because it occurred on CI. If the application mishandles an allowed network error, that error-handling gap can still be a product defect. Equally, do not label a test flaky if an assertion fails deterministically under the same conditions.

## 7. Investigating race conditions and order dependence

Race conditions arise when outcomes depend on concurrent timing or ordering. Common signs:

- Test passes alone but fails inside the suite.
- Failure rate rises as worker count or load increases.
- Logs show overlapping reads/writes or unexpected state mutations.
- Retries make failures disappear without code changes.
- Test fails only on slower or faster runners due to shifted timing.

Investigation steps:

1. Run the failing test in isolation with identical data and seed.
2. Run it alongside tests likely to share state.
3. Reverse order or vary worker counts under control.
4. Audit shared fixtures, global state, database rows, files, ports, queues, and accounts.
5. Log timestamps and worker IDs around key reads/writes.
6. Assign per-test or per-worker data/namespaces and verify if failures stop.

If resources must be shared, identify synchronization mechanisms and lock scopes. Coarse global locks may eliminate races while sacrificing parallelism. Prefer isolating data or narrowing critical sections when possible.

Avoid using `sleep` to force ordering. Sleeps only shift timing probabilities and can make bugs harder to reproduce. Use barriers, latches, events, or condition waits with explicit timeouts to exercise concurrency cleanly.

## 8. Investigating timeouts, load, and resource limits

A timeout alone does not show which component was slow. Break total elapsed time into segments: runner startup, service initialization, acquiring connections, sending requests, server processing, queue waiting, and cleanup. Per-segment traces or metrics pinpoint where time went.

Check:

- Average and peak CPU/RAM, OOM events, throttling, and swap.
- Disk I/O, temp space, and artifact write duration.
- Database connection counts, pool wait times, locks, deadlocks, and query latency.
- Request rates, API quotas, rate limits, DNS/TLS/connect timeouts, and network latency.
- Queue depth, worker wait time, and concurrent job counts.
- Per-test timeouts, service timeouts, and overall job timeouts.

Separate **queue time** from **execution time**. A job waiting on a busy runner is not a slow test. Increasing test timeouts does not fix scarce runner capacity. Conversely, if tests stall waiting on connections or services, raising timeouts only masks a real bottleneck.

Compare load between failing and passing runs. If failures occur only when pipelines run concurrently, test throttling concurrency in a sandbox while watching connection pools, CPU/RAM, and latency. Then evaluate system scalability; never treat lowered concurrency as a final fix if it merely sidesteps a product defect.

## 9. Checking data, state, and backing services

Developer machines often retain long-lived data, whereas CI spins up clean environments. Tests may inadvertently rely on leftover records, ID sequences, or prior run state.

Verify:

- Is the database freshly created or reset identically?
- Did migrations run completely and at the right version?
- Do fixtures depend on test order or auto-incrementing IDs?
- Do tests share tenants, accounts, sessions, buckets, queues, or files?
- Does cleanup run even when tests fail, time out, or abort?
- Can another concurrent job modify data mid-test?
- Are backing services at the expected version and healthy state?

Use synthetic data and replayable seeds. Scope namespaces by run ID, environment, and shard—such as `run42-linux-shard2`—so workers do not clobber each other's state. For shared services, record version, endpoint, health status, and resource limits.

## 10. Approach when local reproduction fails

If an issue happens only on CI, do not blindly tweak your local machine to "look like CI" via undocumented changes. Instead, rebuild conditions incrementally from evidence:

1. Check out the exact failing commit and ensure a clean working tree.
2. Read the runner's environment manifest: OS, architecture, runtime, dependencies, and image.
3. Match command, flags, seed, timezone, locale, and worker count.
4. Start the exact backing service versions or matching containers.
5. Recreate initial data and relevant cache state.
6. Run the test alone, then inside the exact suite/shard to check order dependence.
7. If still unreproducible, run on an identical runner class or resource-matched staging environment.
8. Document which conditions could not be replicated and the confidence level of conclusions.

Never close a bug just because it passes locally. Hold it as "not yet reproduced" with original evidence, impact level, attempt counts, and a plan to capture richer telemetry. If critical flows are affected, assess risk using current evidence and release policy.

## 11. Workflow for environment-specific failures

For defects confined to one environment, proceed step by step:

1. **Verify support scope:** is that environment in the product commitment or release matrix?
2. **Verify actual environment labels:** pull real versions from the runner rather than trusting job names.
3. **Compare manifests:** list differences in OS, runtime, dependencies, browsers, databases, locales, permissions, and resources.
4. **Narrow differing dimensions:** hold commit and test constant, changing one factor at a time where possible.
5. **Reproduce on the target environment:** re-run the test and preserve evidence.
6. **Fix the right layer:** code, test, config, data, image, or infrastructure depending on proven cause.
7. **Cross-check:** run on the failing environment plus at least one other representative environment to catch regressions.
8. **Update the matrix:** add or adjust tests if the environmental difference poses an ongoing risk.

If the product does not support the failing environment, clarify whether it is truly out of scope or production deployments mistakenly use an unsupported setup. Record the support decision and boundaries explicitly instead of silently ignoring the failure.

## 12. Retries, quarantine, and avoiding masked defects

Retries help gather extra data or recover from known transient infrastructure blips. However, showing only the final result lets retries hide product defects or race conditions.

Enforce these rules:

- Retain the first attempt's result and all retry outcomes.
- Cap retry counts and document why retries are permitted.
- Separate retries triggered by infrastructure errors from assertion failures.
- Track `retry_pass` rates per test, environment, and version.
- Never report a test as cleanly passing if it only passed after retry.
- Never raise timeouts or retry counts indefinitely to force a green pipeline.

If a test must be quarantined to protect release velocity, record test ID, owner, reason, blast radius, ticket, review deadline, and any substitute coverage. Quarantined tests must stay visible in reports and dashboards—never exclude them from quality metrics.

Remove quarantine only with evidence: root cause fixed, test passes reliably across adequate repetitions, and required environments verified. If purely infrastructure-driven, document that condition and verify infrastructure monitoring is in place.

## 13. Prioritization and defect management

Priority does not depend on reproducibility alone. Weigh user impact, environment scope, data-loss potential, security, observed frequency, and workaround availability.

| Assessment level | Examples | Suggested action |
|---|---|---|
| Critical | Data corruption, wrong transactions, security vulnerabilities, critical release flows | Block release per policy, investigate immediately, preserve full evidence |
| High | Core feature fails on a supported environment or CI cannot verify release | Prioritize remediation; allow exceptions only with explicit approval |
| Medium | Workaround exists, narrow scope, or affects a lightly used supported config | Assign owner, target date, and risk-acceptance conditions |
| Low | Minor impact, blocks no critical flow, clear evidence | Place in backlog and monitor trends |

This is a reference framework; use your organization's official severity/priority scales where defined. Never downgrade severity just because a defect is hard to reproduce. A rare bug causing data loss still carries severe impact.

Defects should retain known conditions, reproduction rates, environments, steps, expected/actual, evidence, active hypotheses, unknowns, owner, and next steps. Update conclusions as data arrives, keeping hypotheses separate from verified root causes.

## 14. Investigation decision flowchart

```mermaid
flowchart TD
    A[Receive test or pipeline failure] --> B[Save logs, reports, run, and environment manifest]
    B --> C{Reproduces under identical conditions?}
    C -->|Yes| D[Narrow test, data, and relevant changes]
    C -->|No| E[Run controlled repetitions and add observability]
    E --> F{Clear correlating condition found?}
    F -->|Not yet| G[Keep inconclusive status, gather more evidence]
    F -->|Yes| H[Compare environment, load, seed, and ordering]
    D --> I[Classify product defect, test, data, or infrastructure]
    H --> I
    G --> E
    I --> J[Fix the right layer and add regression test]
    J --> K[Verify on the environment where failure occurred]
    K --> L{Meets stability criteria?}
    L -->|No| E
    L -->|Yes| M[Update defect, evidence, and status]
```

The diagram shows an iterative investigation loop. When evidence is insufficient, keeping status inconclusive and continuing observation is a valid outcome—do not force a premature conclusion just to close a ticket.

## 15. Example 1: Test fails only on Linux

A config-file test passes on Windows developer machines but fails on Linux CI runners with "file not found", using the exact same commit and test.

Investigation steps:

1. Log the exact path the test looked for and filenames inside the build artifact.
2. Compare filesystems: Linux is case-sensitive, whereas default setups on many Windows systems are case-insensitive.
3. Discover the test references `Config.json` while the repository file is `config.json`.
4. Fix the reference to match exact casing and audit similar paths.
5. Run the test on both Linux and Windows, then run the related CI suite.

Here, the defect reproduces consistently on Linux; it is not a flaky test. Passing on Windows does not prove file references work across all supported platforms.

## 16. Example 2: Test intermittently times out on CI

An integration test calling a payment sandbox API fails 3 times in 40 CI runs. Failing runs show duration hitting the configured timeout; local runs show no errors.

The team can:

1. Preserve request IDs, traces, service logs, and timestamps for all three failures.
2. Compare sandbox-call span latencies between failing and passing runs.
3. Record queue time, worker count, connection pool stats, and background runner load.
4. Re-run the exact commit with fixed worker count and seed without immediately raising timeouts.
5. If traces show slow sandbox responses, check sandbox logs or run a controlled unit/component check with stubs.
6. Keep the real integration test to continue validating contract and connection reliability; do not replace everything with stubs.

If the external sandbox caused the latency, classify those failures as dependency/infrastructure per evidence. If the application failed to handle timeouts per requirements, open a separate product defect. Both issues can coexist.

## 17. Verifying the fix

A fix is effective only when verified under the conditions that triggered the bug and across related areas.

Before signing off:

- A regression test reproduces the defect, or an explicitly justified alternative check exists.
- The new test fails before the fix if reproducible on the old revision.
- The test passes post-fix on the environment where the failure occurred.
- Sufficient repetitions ran for intermittent bugs given risk and observed frequency.
- Other representative environments were checked to avoid fixing one platform while breaking another.
- Related tests and mandatory quality gates passed.
- Post-fix reports, logs, seeds, commits, and artifacts are linked to the defect.

For rare bugs, do not claim "completely eliminated" solely after a few clean runs. State exact attempt counts, conditions, observation period, and remaining limits—for example, "did not reproduce across 100 runs on runner X with config Y" rather than an absolute guarantee.

## 18. Monitoring after defect closure

Some bugs surface only as load, uptime, or environment state accumulates. After closure, monitor relevant pipelines for:

- Failure and retry rates by test, module, shard, and environment.
- p50/p95 durations and timeout counts.
- Runner OOMs, disconnects, quotas, and backing service errors.
- Quarantined test counts, ticket age, and resolution SLAs.
- Recurrence rates following runtime, dependency, or image upgrades.

If the same failure reappears, link the new occurrence to the earlier defect and compare conditions. Do not spawn unlinked duplicate tickets, nor merge distinct causes merely because error messages look alike.

## 19. Checklist for hard-to-reproduce defects

- [ ] First-failure evidence saved before retrying or cleaning environments.
- [ ] Run ID, commit, test ID, environment, shard, worker, and timestamp recorded.
- [ ] Symptoms, scope, and observed frequency documented.
- [ ] Both initial run and all retry outcomes preserved.
- [ ] Commit, dependencies, seed, data, and configs pinned during reproduction.
- [ ] Planned repetitions executed with per-run outcomes recorded.
- [ ] Actual manifests compared between failing and passing environments.
- [ ] Test order, concurrency, resources, network, and backing services inspected.
- [ ] Product defects separated from test, data/environment, and infrastructure issues.
- [ ] Retries/quarantine bounded with owner, rationale, and expiry; never masking bugs.
- [ ] Priority reflects impact, not just reproducibility.
- [ ] Fix verified on the original failing environment and related environments.
- [ ] Conclusions state attempt counts, scope, and remaining limitations.
- [ ] Dashboards and defects updated to watch for recurrence.

Handling non-reproducible or environment-specific defects demands discipline in evidence preservation and controlled experimentation. When teams retain first failures, document exact conditions, compare real manifests, and verify fixes in the failing scope, elusive failures become investigable, manageable, and progressively reduced across test cycles.
