# Balancing Feedback Speed with Quality Assurance

Continuous inspection must deliver feedback fast enough for developers to fix issues while context is fresh, yet inspect deeply enough to safeguard quality before merges and releases. If every rule, test, and repository-wide analysis runs on every file save, IDEs and CI slow to a crawl, runner costs surge, and developers may look for ways to bypass checks. Conversely, running only fast lint or analyzing only the diff while skipping dependencies, integration, and legacy debt lets pipelines turn green while critical risks slip through.

The solution is designing tiered checks with distinct goals, scopes, feedback windows, and assurance levels. Lightweight checks run early; PRs enforce mandatory conditions on changes and related dependencies; full scans, integration tests, and deep checks run on schedules or before release. Tiers must share policies and evidence while clearly distinguishing pass, fail, error, skipped, and unknown states. This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to balance feedback speed with quality assurance through tiered checks, pipeline optimization, and real-world measurement.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain trade-offs among feedback latency, check scope, analysis depth, and cost.
- Design check tiers for IDEs, pre-commit, PRs, main branches, scheduled runs, and releases.
- Classify checks by speed, risk level, and required inputs.
- Scope incremental/changed-code analysis while preserving dependencies and baselines.
- Optimize step ordering, parallelization, caching, and controlled test selection.
- Keep mandatory quality gates trustworthy while optimizing pipelines.
- Handle flaky tests, timeouts, retries, missing reports, and unavailable analysis services.
- Set feedback-time SLOs and monitor p50/p95, queue time, failure rates, and costs.
- Evaluate optimizations by both speed and issue-detection effectiveness.

## 2. Four Factors to Balance

Pipeline speed is not the sole objective. A sound design balances at least four factors:

| Factor | Question | If Over-Optimized in One Dimension |
|---|---|---|
| **Feedback latency** | How quickly do developers get results? | Overly shallow or sparse checks miss risks. |
| **Assurance/coverage** | Which defect types and scopes are verified? | Running everything on every change makes pipelines too slow. |
| **Reliability** | Are results stable, complete, and bound to the right commit? | Uncontrolled retries/skips produce false greens. |
| **Cost/capacity** | How much runner capacity, CPU, memory, and operational effort are required? | Over-restricting resources causes long queues or timeouts. |

A fast pipeline that checks too little delivers no real assurance. A deeply thorough pipeline that makes developers wait too long for simple errors also hurts development velocity. Checks must be distributed to the right moment and risk tier.

### Distinguishing Queue Time from Execution Time

Runner wait time (queue time) and active runtime (execution time) have different root causes. Adding runners cuts queue time without making the scanner faster. Optimizing an analyzer cuts execution time without fixing an overloaded runner pool. Reports must measure both components separately.

## 3. Designing Check Tiers

A six-tier reference model:

| Tier | Timing | Goal | Appropriate Checks |
|---|---|---|---|
| **IDE/on-save** | While writing or saving files. | Catch simple errors immediately in context. | Syntax, formatter, light lint, select local inspections. |
| **Pre-commit** | Before creating a commit. | Keep cheap, easily fixed errors out of history. | Format checks, fast lint, selective unit tests, local secret scan if suitable. |
| **PR fast checks** | Immediately upon opening/updating a PR. | Return early results to reviewers and authors. | Build/compile, unit tests, source analysis, new-code checks, and mandatory policies. |
| **PR deep checks** | After fast steps or in parallel once inputs are ready. | Check risks needing richer data. | Bytecode analysis, integration tests, architecture tests, coverage, and deep security analysis. |
| **Scheduled/full scan** | Daily/weekly or on an appropriate cadence. | Monitor the whole codebase and legacy debt. | Full static analysis, dependency scans, hotspots, duplication, and trends. |
| **Release validation** | Before release. | Confirm artifact and release criteria. | Full required suite, integration/e2e, security, artifact integrity, and release gate. |

Not every project needs six separate workflows. A single pipeline with staged jobs and conditions works well. What matters is each tier having explicit contracts, owners, inputs, outputs, and success criteria.

### Fast Tiers Do Not Replace Deep Tiers

IDEs and pre-commit hooks offer convenient feedback yet can be bypassed, run in different environments, or analyze only fragments. PR CI and release validation are the authoritative control points. Scheduled scans uncover legacy debt or issues outside current diffs.

## 4. Classifying Checks by Cost and Risk

To decide which tier runs a check, weigh runtime, resources, scope, and the cost of missing an issue.

| Check Group | Relative Cost | Typical Scope | Suitable Placement |
|---|---|---|---|
| Format/naming/simple lint | Low | Changed files | IDE, pre-commit, PR. |
| Compile/type checks | Low to medium | Module and dependency compile | Local build, PR. |
| Unit tests | Low to medium, suite-dependent | Component/function | PR fast checks; full suite in deeper tiers. |
| Source static analysis | Medium | File/module/project | IDE subset, PR changed code, scheduled full scans. |
| Bytecode analysis | Medium | Compiled modules | Post-compile in PR or full scan. |
| Architecture tests | Medium | Package/module dependency graph | PR when relevant; full suite in CI. |
| Integration/e2e tests | High | Multiple services and environments | PR deep, nightly, or release by risk. |
| Full repository/security scan | Medium to high | Entire repository/dependency graph | PR per policy and scheduled/release scans. |
| Coverage aggregation/duplication/hotspots | Medium to high | Multiple modules or whole codebase | PR new-code metrics and periodic full scans. |

Actual costs depend on repository size, caching, runners, tooling, and parallelism. Measure on your own system rather than treating the table as a timing guarantee.

## 5. Front-Loading the Most Valuable Checks

Step ordering governs how quickly developers learn something is wrong. Checks that are fast, fail early often, and run independently should go first.

A reference order:

1. Validate workflow/configuration and check out the exact commit.
2. Run fast format, lint, and secret pattern checks.
3. Resolve dependencies and compile.
4. Run critical unit tests and static checks that need not wait for the entire suite.
5. Run analyzers needing class files, coverage aggregation, and architecture tests.
6. Run integration/e2e or full scans per dependencies and policy.
7. Aggregate reports, verify metadata, and evaluate the quality gate.

Exact ordering follows the dependency graph. For example, Error Prone runs during compilation; SpotBugs needs post-compile bytecode; coverage needs test execution data. Never move a step ahead before its inputs exist just to save time.

### Selective Fail-Fast

Fail-fast stops early on failing conditions to avoid wasting resources in later steps. Dependent steps can stop when compilation fails. Yet if an independent job still supplies useful diagnostics, letting it finish can collect full feedback in one CI run, subject to cost and policy.

Do not abort the entire pipeline over a minor lint error if running independent security checks remains valuable for triage. Conversely, never proceed with expensive steps when required inputs are corrupt or missing.

## 6. Incremental Analysis and Changed-Code Scope

Incremental analysis inspects only changed or impacted portions to save time. This helps large PRs and multi-module repositories, provided analyzers retain sufficient context.

### Ways to Scope

- Files changed in the diff.
- Modules containing changed files.
- Direct or indirect dependent modules.
- Packages or services impacted per the dependency graph.
- New code relative to the PR's merge base/baseline.
- Full repository when a full scan is required.

### Risks of Changed-Files-Only

A public API edit can break consumers in other modules. A build configuration edit can alter the whole project. A rule/profile change can shift results in every module. Running analyzers strictly on diff files risks missing bugs in callers, dependencies, or generated code.

Use dependency graphs, build systems, and analyzer incremental capabilities to expand scope accurately. When exact impact cannot be proven, run module suites or full scans rather than assuming diff files suffice.

### When Is a Full Scan Needed?

- Changes to analyzers, rule profiles, exclusions, or build configurations.
- Changes to shared libraries, public APIs, or heavily consumed modules.
- Changes to the dependency graph, compiler/JDK, or generated-code strategy.
- Severe security findings or incidents requiring broad assessment.
- On schedule to surface legacy debt outside diffs.
- Before release or when policy mandates.

## 7. Quality Gates for New Code vs. Legacy Debt

To keep PR feedback fast and fair, quality gates can focus on new code relative to an established baseline. Legacy issues are tracked via full scans and backlogs.

A PR gate might require:

- Mandatory builds and tests pass.
- No verified new blocking findings.
- New-code coverage meets agreed thresholds.
- New duplication stays within policy limits where applicable.
- Relevant architecture rules are unbroken.
- Scanner reports are complete and bound to the exact commit SHA.

### Never Lower Assurance Just for Pipeline Speed

Mandatory risks such as critical vulnerabilities, secret leaks, authorization flaws, or data-loss hazards must never be dropped simply because a check is slow. You can optimize execution, parallelize, or tier scans, yet release conditions must uphold policy.

### Handling Missing Reports

If a scanner times out, coverage reports are missing, or an analyzer skips a mandatory module, the gate must return error/unknown or a pending state per policy. Never treat a missing report as zero findings or pass.

## 8. Safe Parallel Execution

Parallelism trims total time when steps are independent and runners have sufficient resources.

Run steps in parallel when:

- Steps share the exact same revision and input snapshot.
- They do not overwrite each other's artifacts or caches.
- They do not depend on unbuilt outputs.
- Runners have adequate CPU, memory, and I/O.
- Test services/databases will not saturate under concurrent jobs.

Examples:

- Checkstyle and parts of PMD can run in parallel post-checkout if compile outputs are unneeded.
- Unit tests and source analysis can run concurrently if build models and resources do not collide.
- SpotBugs and ArchUnit can run post-compile on generated class files.
- The quality gate must wait for all required reports and metadata verification.

### Parallelism Is Not Always Faster

Running too many jobs simultaneously can cause CPU contention, memory pressure, disk I/O bottlenecks, dependency registry throttling, or overloaded test databases. Execution time may drop while queue time and failure rates climb.

Cap concurrency to runner capacity and track p95 duration. For tests needing shared resources, use worker pools or data partitioning to prevent cross-test interference.

## 9. Caching Properly

Caching dependencies and build outputs cuts resolve/download/compile times. Yet flawed caching yields non-reproducible results or stale artifacts.

### Appropriate Caches

- Dependency artifacts keyed by lockfile and repository identity.
- Build caches keyed by compiler, build tool, platform, and relevant inputs.
- Analyzer caches keyed by version, profile, source revision, and supported configs.
- Generated outputs only when the build system tracks inputs/outputs and validity.

### Cache Keys Must Cover Influencing Factors

Example keys can incorporate:

- OS/architecture and runner image.
- JDK/compiler version.
- Maven/Gradle wrapper and plugin versions.
- Dependency lockfile hash.
- Analyzer/scanner version and quality profile revision.
- Build configuration and relevant source sets.

Never share overly broad cache keys across trust levels or branches where contents could be poisoned. Never cache secrets or credential files.

### When Caches Look Suspect

Run once with a fresh cache or clean build to compare. If outcomes differ, inspect cache keys, stale class files, and dependency resolution. Do not wipe all caches routinely without finding root causes, as that slows pipelines without fixing the underlying defect.

## 10. Optimizing Test Selection Without Losing Assurance

Test selection runs only tests relevant to a change. It cuts runtime substantially in large repositories yet risks missing indirectly coupled tests or tests relying on reflection/dynamic loading.

Safeguards:

- Rely on trustworthy dependency graphs or test impact analysis.
- Run full tests for impacted modules and related consumers.
- Run full suites on schedule and before release.
- When impact is indeterminate or metadata is missing, fall back to broader scope.
- Track escaped bugs/incidents to evaluate selection quality.
- Never allow PRs to self-declare tests irrelevant when policy demands independent verification.

### Example

Editing a helper shared by `pricing`, `orders`, and `refunds` requires running tests across all three modules or the full consumer graph, not just tests in the helper's folder. If edits only touch documentation without affecting code, application compile/tests may be skipped under verified path filters while required documentation checks still run.

## 11. Reducing Static Analysis Duration

Static analysis can be slow due to parsers, semantic resolution, dataflow, file counts, dependency graphs, or report uploads.

Optimization techniques:

- Analyze only required source scope on PRs while keeping periodic full scans.
- Use analyzer caches when cache keys and invalidation are reliable.
- Run lightweight rules first and deep rules once build outputs exist.
- Split modules and analyze in parallel if supported by the tool.
- Avoid re-analyzing generated/vendor code outside scope.
- Trim classpaths to avoid resolving redundant dependencies.
- Pin analyzer versions to prevent uncontrolled downloads of new tools.
- Measure parse, semantic analysis, rule execution, and report upload times separately when exposed by the tool.
- Raise heap or runner size only after confirming memory pressure is the bottleneck.

Do not drop an important rule just because it is slow. Weigh detection risk, run cadence, and appropriate placement. Heavy rules can live in PR deep checks or full scans while early-catching rules stay fast.

## 12. Flaky Tests, Retries, and Feedback Reliability

A fast yet unstable pipeline forces developers into repeated reruns. Flaky tests pass and fail inconsistently with unchanged code.

### Distinguishing Statuses

- **Fail:** test ran and observed unmet behavior.
- **Error:** runner, environment, or service failed to complete the test.
- **Flaky:** identical inputs yielded inconsistent outcomes across runs.
- **Skipped:** test did not run under declared conditions.
- **Unknown/incomplete:** report missing or insufficient data to conclude.

### Controlled Retries

- Retry transient infrastructure errors with caps and backoff.
- Never automatically retry assertion failures to turn red into green.
- If flaky tests are retried, preserve initial and retry results and tag them flaky.
- Track flaky tests and assign owners to fix them.
- Never allow infinite retries that drag out feedback or mask regressions.

A required check should pass only under defined policy. For example, if run 1 fails and a retry passes, policy must define whether final status counts as flaky/unstable or passed-on-retry; never silently erase failure history.

## 13. Setting Feedback Time SLOs

SLOs quantify feedback targets. Each tier can carry its own target.

Illustrative targets:

| Tier | Illustrative SLO | Meaning |
|---|---|---|
| IDE feedback | p95 under a few seconds for light rules | Does not interrupt coding flow. |
| Pre-commit | p95 around one minute | Developers catch errors quickly before committing. |
| PR fast checks | p90 within a few minutes | Early results to kick off reviews. |
| PR required suite | p95 within a project-agreed window | Sufficient mandatory checks before merge. |
| Scheduled full scan | Completes within allotted maintenance window | Monitors full codebase without blocking pushes. |

These timeboxes are examples, not standards for every repository. Measure baselines, align with developers/reviewers, and set SLOs based on repository size, risk, and runner capacity.

### Measuring p50, p90, and p95

Averages mask very slow runs. p50 reflects typical experience; p90/p95 reveal how often PRs stall in the slow tail. Also monitor queue time, execution time, and time from push to first feedback.

## 14. Pipeline Performance Metrics to Track

| Metric | Meaning | Used to Detect |
|---|---|---|
| **Queue time** | Time from job creation to runner start. | Runner shortages, concurrency caps, or peak load schedules. |
| **Execution time** | Active job runtime. | Slow analyzers/tests/builds or resource bottlenecks. |
| **Time to first feedback** | Time from push to first useful result. | Fast steps placed too late or flawed dependencies. |
| **Total PR validation time** | Time until all required checks finish. | Slow overall pipeline dragging out merge lead time. |
| **p50/p90/p95 duration** | Runtime percentiles. | Stability and typical experience for most PRs. |
| **Failure/error rate** | Rate of failed or errored jobs. | Code quality, environment, or tool instability. |
| **Retry/flaky rate** | Rate of jobs/tests needing retries or showing unstable results. | Test reliability and rerun overhead. |
| **Cache hit rate** | Rate of successful cache reuse. | Cache effectiveness and poorly scoped cache keys. |
| **Runner utilization** | CPU, memory, disk/network, and concurrency. | Resource shortages or misallocation. |
| **Cost per PR/build** | Runner/storage/service cost per run. | Cost efficiency and optimization opportunities. |

Do not optimize solely for total pipeline duration. Time to first feedback may matter more to developers, while release validation still demands deep verification.

## 15. Reference Pipeline Design

A PR pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Push / PR event] --> B[Checkout and validate revision]
    B --> C[Fast checks: format, lint, config]
    B --> D[Resolve dependencies]
    D --> E[Compile]
    E --> F[Unit tests]
    E --> G[Static analysis requiring build model]
    F --> H[Coverage aggregation]
    E --> I[Bytecode and architecture checks]
    C --> J[Collect fast results]
    G --> K[Validate all required reports]
    H --> K
    I --> K
    F --> K
    J --> L[Early PR feedback]
    K --> M[Quality gate]
    M --> N[Required check result]
```

In this design:

- Fast checks return early results while compilation/testing proceed.
- Compilation is a prerequisite for bytecode analysis and certain architecture tests.
- Unit tests generate execution data for coverage.
- The quality gate runs only when all mandatory reports exist and metadata matches the commit.
- A failing fast check surfaces early; the pipeline can still collect required independent results per policy.

Repository-wide full scans, dependency inventories, and hotspot trends can run on schedule. Release workflows must verify the target artifact itself was inspected, rather than relying on stale PR results.

## 16. Example Multi-Tier Pipeline Configuration

The YAML below illustrates conceptual structure, not the schema of any specific CI provider:

```yaml
stages:
  - name: fast-feedback
    trigger: pull_request
    checks:
      - format
      - lint
      - workflow-validation
    output: early-feedback

  - name: required-pr
    trigger: pull_request
    depends_on:
      - fast-feedback
    checks:
      - compile
      - unit-tests
      - static-analysis-new-code
      - coverage-new-code
      - architecture-tests
    success_criteria:
      reports_complete: true
      revision_matches: true
      blocking_conditions_pass: true

  - name: scheduled-full-scan
    trigger: scheduled
    checks:
      - full-static-analysis
      - dependency-analysis
      - duplication-and-hotspots
      - technical-debt-trend

  - name: release-validation
    trigger: release_candidate
    checks:
      - full-tests
      - security-analysis
      - artifact-integrity
      - release-quality-gate
```

Stage names and fields in this example serve purely to explain the design. In implementation, translate them into provider-specific syntax with proper dependencies, permissions, timeouts, and artifact identities.

## 17. Handling High-Risk Changes

Not every PR should receive the exact same level of scrutiny. Scale scope based on change category:

- Authentication/authorization changes: run security rules, access-control tests, and related consumer tests.
- Payment/pricing changes: run boundary, rounding, transaction, and dedicated regression tests.
- Shared library/public API changes: run broader consumer suites or full compatibility tests.
- Build/CI/profile changes: run pipeline validation and appropriate full analysis.
- Dependency or JDK changes: run compatibility checks, dependency/security scans, and test matrices.
- Migration/schema changes: run integration tests and data-compatibility checks.

Risk-based pipelines save time on routine changes while raising assurance when critical areas change. Classification rules must be centrally managed rather than relying solely on self-applied labels from PR authors.

## 18. Scheduled Scans Must Not Hide PR Defects

Scheduled full scans work well for legacy debt, yet mandatory conditions for new code should not be deferred to nightly jobs merely to speed up PRs.

A sensible split:

- PR gate: enforces new blocking conditions, relevant tests, and complete reports.
- Scheduled scan: catches legacy issues, codebase-wide hotspots, dependency drift, and trends.
- Release gate: confirms full artifact state and release risk.

If a security or compatibility check is mandatory before merge, keep it in required PR checks or enforce a reliable synchronous mechanism tying results to the exact revision. Never count last night's scan of an old commit as evidence for a new commit.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running every check on every push. | Slow feedback, expensive runners, impatient developers. | Tier checks by timing, cost, and risk. |
| Running only fast lint in PRs. | Misses compile, bytecode, integration, and security issues. | Maintain a risk-appropriate required PR suite. |
| Analyzing only diff files. | Misses consumers, dependencies, or impacted modules. | Use dependency graphs and expand scope when needed. |
| Uncontrolled parallelism. | Resource contention, flaky tests, and longer total duration. | Measure resources, cap concurrency, and map dependencies. |
| Caches lacking toolchain/profile keys. | Stale outputs and non-reproducible results. | Key caches on influencing inputs and verify artifacts. |
| Retrying every failure. | Masks assertion failures and creates false greens. | Retry transient errors, keep attempt logs, and flag flaky tests. |
| Replacing required PR checks with scheduled scans. | New commits can merge before mandatory checks run. | Keep blocking rules on PR/release per policy. |
| Treating missing reports as pass. | Gate merges without evidence. | Return error/unknown and block passing when required inputs are absent. |
| Tracking only average duration. | Very slow PRs stay hidden. | Track p50/p90/p95, queue, and execution separately. |
| Optimizing speed without measuring detection quality. | Runtime may drop simply by missing bugs. | Track escaped defects, regressions, and check coverage. |

## 20. Checklist for Balancing Speed and Quality Assurance

### Tiering and Scope

- [ ] IDE/pre-commit run only checks suited to fast feedback.
- [ ] PRs enforce required check sets matched to risk and policy.
- [ ] Full scans and legacy debt are tracked on schedule.
- [ ] Release validation inspects the exact artifact and revision.
- [ ] Incremental analysis accounts for relevant dependencies and consumers.
- [ ] Fallback to broader scope exists when impact analysis is uncertain.

### Execution Optimization

- [ ] Steps have clear dependencies and parallelize only when safe.
- [ ] Fail-fast is applied selectively.
- [ ] Cache keys include relevant toolchain, dependencies, analyzers, and profiles.
- [ ] Test selection has full-suite fallbacks and periodic full runs.
- [ ] Retries are bounded; flaky tests are tracked separately.
- [ ] Timeouts and concurrency match runner capacity.

### Assurance and Measurement

- [ ] Quality gates never pass when mandatory reports are missing or stale.
- [ ] Mandatory risk checks are never dropped solely to shorten pipelines.
- [ ] Every result binds to the exact commit SHA, run ID, and tool/profile version.
- [ ] Queue time, execution time, time-to-first-feedback, and total PR time are measured.
- [ ] p50/p90/p95, retry rate, flaky rate, and cost are monitored.
- [ ] Defect escapes, regressions, and detection effectiveness are evaluated post-optimization.

Balance feedback speed with quality assurance by moving lightweight checks early, keeping mandatory conditions on PRs and releases, and using full scans to manage accumulated risk. Incremental analysis, parallelism, caching, and test selection add value only when inputs, dependencies, and fallbacks are controlled. By measuring latency, stability, cost, and detection effectiveness together, teams can accelerate pipelines while retaining the evidence needed for merge and release decisions.
