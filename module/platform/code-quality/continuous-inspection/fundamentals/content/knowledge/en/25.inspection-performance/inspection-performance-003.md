# Running Independent Checks in Parallel

As repositories, modules, and pull requests grow, CI wait time can become a bottleneck. A pipeline that runs every step sequentially forces independent checks to wait, even when runners have available resources and their results could be produced simultaneously. Proper parallelization gives developers earlier feedback, shortens the time from commit to Quality Gate decision, and enables checking more aspects of a change within a single run.

However, not every step can run concurrently. Unit tests need build outputs; coverage reports are only available after tests run; some Java analyzers require bytecode and classpath; the Quality Gate must wait for mandatory results. Parallelizing while ignoring dependency relationships can cause pipelines to produce incomplete reports, analyze the wrong snapshot, or report green status before a check has finished.

Effective design starts by modeling the pipeline as a dependency graph. Checks without data or execution-order dependencies can run concurrently. Steps requiring another step's output must wait for the corresponding artifact. Finally, an aggregation step evaluates the complete build, tests, coverage, findings, and Quality Gate on the same commit.

## Goals of Parallel Execution

Running in parallel in CI has three main goals:

- **Reduce wait time:** independent jobs start together instead of queuing sequentially.
- **Increase feedback speed:** developers receive lint, test, security scan, and code analysis results closer together.
- **Preserve decision quality:** all results remain bound to the right commit and configuration and are aggregated before allowing a merge.

Pipeline duration does not necessarily equal the sum of all job durations. When independent jobs run concurrently, completion time is close to the slowest job on the longest dependency path, plus queue time, runner initialization, dependency downloads, and result aggregation.

For example, if lint takes 2 minutes, unit tests take 8 minutes, and dependency scan takes 4 minutes, sequential execution takes about 14 minutes excluding overhead. If all three are independent and run concurrently, execution time is close to 8 minutes plus overhead. But if unit tests must wait 3 minutes for a build and the analyzer must wait 3 minutes for bytecode, actual duration must be calculated along dependency branches rather than just taking the fastest job.

## Identifying Which Checks Are Independent

Two steps can run in parallel when:

1. Neither needs the other's output.
2. They do not write to the same file, directory, or shared resource in a conflicting way.
3. They do not depend on an order of mutating external state.
4. They can run on the same source snapshot and configuration.
5. Runner resources and permissions permit concurrent execution.

For example, source linting can run concurrently with unit tests if linting does not need build outputs and both use separate workspaces. Manifest/lockfile-based dependency scanning can run in parallel with tests. However, importing coverage must wait for test reports to be generated; an analyzer needing bytecode must wait for compilation.

### Common Dependency Matrix

| Check | Can Run Independently Of | Usually Must Wait For |
|---|---|---|
| Format/lint source | Unit tests, dependency scan, some static checks | Source checkout and lint configuration. |
| Dependency/lockfile scan | Lint, unit tests, coverage if reading only manifest | Checkout and lockfile; may require network/registry. |
| Secret scan on diff | Unit tests, build, coverage | Diff/commit metadata and rule set. |
| Unit tests | Lint, dependency scan, some analyzers | Build/compile output and test dependencies. |
| Integration tests | Lint, independent static scans | Build artifacts, auxiliary services/containers, and test environment. |
| Coverage report | Can be processed in parallel with other analyses once report exists | Tests have run and generated execution data. |
| Java static analysis needing bytecode | Tests can run concurrently after compile if workspace/artifacts are isolated | Compile, class files, classpath, and analyzer configuration. |
| Source-only static analysis | Unit tests and dependency scan if build output is unneeded | Source, rules/profile, and SCM metadata. |
| Aggregated Quality Gate | Should not run before mandatory checks | All required results and valid reports. |

This matrix is only a starting point. Actual dependencies are determined by the tools and how they are configured. Check the requirements of your analyzers, test runners, and build system instead of inferring purely from job names.

## Modeling the Pipeline as a Dependency Graph

A Directed Acyclic Graph (DAG) describes which jobs must finish before which other jobs. Each node is a job; each edge represents a wait or artifact dependency.

Example PR pipeline:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Build and compile]
    A --> C[Lint and format check]
    A --> D[Dependency and secret scan]
    B --> E[Unit tests]
    B --> F[Java analyzer needing bytecode]
    E --> G[Coverage report]
    C --> H[Aggregate results]
    D --> H
    F --> H
    G --> H
    H --> I[Quality Gate and required status]
```

In this diagram, lint and dependency scan do not wait for the build. Unit tests and the Java analyzer both wait for compile but can run in parallel once class files are provided. Coverage reporting waits for tests. The Quality Gate evaluates only after mandatory results are available.

If the scanner needs to read the coverage report to import metrics, the final analysis step or report aggregation step must wait for both the coverage report and source/bytecode data. Source analysis can be separated from coverage import if the tool supports it, but a gate pass must never be reported before mandatory metrics are imported.

### Distinguishing Execution Order from Display Order

A dashboard may display jobs in a fixed order, but that does not mean they run sequentially. Conversely, two jobs appearing side by side in the UI are not necessarily independent if one waits on an artifact from the other.

Use declared CI dependencies to express real relationships. Avoid adding dependencies solely to force UI ordering, and avoid removing dependencies just to make a job start earlier.

## Organizing the Pipeline into Tiers

A common structure can be divided into the following tiers:

### Common Preparation Tier

Initial steps include resolving the commit, checking out code, restoring caches, and creating run metadata. Ensure every job uses the same source SHA, target/base SHA, and configuration version. Do not let each job check out a moving branch that could change between job starts.

If jobs run on separate runners, each job must check out the exact SHA from the event or download a verified source artifact. For PRs, record source SHA and base SHA so findings, coverage, and Quality Gate all reference the same snapshot.

### Independent Checks Tier

After preparation, run checks that do not depend on one another:

- Lint and format checks.
- Secret scans on the diff or repository.
- Dependency/SCA scans based on manifests and lockfiles.
- License policy checks if applicable.
- Pipeline, IaC, or schema configuration checks.
- Source-only static analysis.

These jobs should have their own timeouts, resources, and permissions. Even when reading the same source, they should avoid overwriting files created by one another.

### Build and Test Tier

Build/compile produces class files, packages, or intermediate artifacts. Once the build completes, execution can fan out:

- Unit tests by module or test suite.
- Java analyzers requiring bytecode/classpath.
- Integration tests using build artifacts.
- Compatibility tests across supported runtimes.
- Packaging or artifact metadata checks.

If unit tests and analyzers both run after compile, they must receive the same build output without modifying each other's copy. You can upload the build artifact once and have each job download its own copy, or build separately in isolated workspaces if cost and consistency allow.

### Report and Aggregation Tier

After tests complete, generate coverage reports, merge reports from shards if applicable, and import metrics into the scanner. Aggregation steps read results from all mandatory jobs, determine final status, and publish the Quality Gate to the PR.

Do not use `always()` or an equivalent mechanism to make an aggregation job pass regardless of upstream results. The aggregation job should run even when a job fails so it can provide a complete report, yet it must return failure if any required condition failed or data is missing.

## Example: Fan-Out and Fan-In

Fan-out splits work into multiple independent check branches. Fan-in collects results into an aggregation step.

```text
                         +--> Lint -------------------+
                         |                            |
Checkout + metadata -----+--> Dependency scan --------+--> Aggregate --> Gate
                         |                            |
                         +--> Build --> Unit tests ---+
                                      |               |
                                      +--> Coverage --+
```

In practice, the build step may be a prerequisite for both unit tests and analyzers. If an analyzer only needs source, it can sit on a branch independent of the build. If an analyzer needs bytecode, it must sit after the build.

Fan-in is not merely collecting green/red statuses. It must verify:

- Every mandatory job ran or was marked not applicable per policy.
- Every result belongs to the right repository, PR, source SHA, and base SHA.
- Required reports exist and are readable.
- No cancelled or timed-out job is interpreted as success.
- Findings and metrics are aggregated under the right rules/profile.
- Status checks are published for the exact commit under review.

## Example DAG Configuration with GitHub Actions

The example below illustrates independent jobs and an aggregation job. Actual configuration must be adapted to your repository's build tool, runners, token permissions, and scanner requirements.

```yaml
name: PR quality

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/lint.sh

  dependency-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/dependency-scan.sh

  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B -DskipTests package
      - uses: actions/upload-artifact@v4
        with:
          name: compiled-output
          path: target/classes

  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          name: compiled-output
          path: target/classes
      - run: ./mvnw -B test
      - uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/surefire-reports

  bytecode-analysis:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          name: compiled-output
          path: target/classes
      - run: ./scripts/analyze-bytecode.sh

  quality-summary:
    if: ${{ always() }}
    needs: [lint, dependency-scan, build, unit-tests, bytecode-analysis]
    runs-on: ubuntu-latest
    steps:
      - name: Evaluate required jobs
        env:
          LINT_RESULT: ${{ needs.lint.result }}
          DEPENDENCY_RESULT: ${{ needs.dependency-scan.result }}
          BUILD_RESULT: ${{ needs.build.result }}
          TEST_RESULT: ${{ needs.unit-tests.result }}
          ANALYSIS_RESULT: ${{ needs.bytecode-analysis.result }}
        run: |
          test "$LINT_RESULT" = "success"
          test "$DEPENDENCY_RESULT" = "success"
          test "$BUILD_RESULT" = "success"
          test "$TEST_RESULT" = "success"
          test "$ANALYSIS_RESULT" = "success"
```

This is a structural example, not a complete workflow for every project. In GitHub Actions, jobs without `needs` can run in parallel; jobs with `needs` wait for the specified jobs. `if: always()` gives the summary job a chance to run even after upstream failures or skips. Result checks in the script cause the summary job to fail if any required job did not succeed.

Items to adapt before using:

- Pin actions to full commit SHAs if policy requires immutability; `@v4` in the example is just for readability.
- `mvn package -DskipTests` must produce the exact outputs subsequent jobs need. If plugins or projects have other tasks, replace with the appropriate compile step.
- The test job needs proper test dependencies and may need to run `test` without repeating compilation; multi-module Maven configs may require adjustment.
- If coverage needs execution data, the test job must produce and upload coverage files too, not just Surefire reports.
- Analyzers may need dependency classpaths, generated sources, or SCM metadata; supply sufficient data.
- Artifact upload/download must preserve directory structure and prevent jobs from overwriting the same name.
- The summary job must handle intentional `skipped` statuses separately if path filters are used; do not treat skipped as success by default.
- Add timeouts, concurrency, and cancellation handling per repository policy.

## Parallelizing Tests by Module or Matrix

For monorepos or multi-module projects, tests can be split into jobs by module, runtime, or test group. Each job runs an independent portion and then fans in results.

Example:

| Job | Scope | Dependencies |
|---|---|---|
| `test-orders` | Orders module unit tests | Build output and test dependencies of Orders. |
| `test-identity` | Identity module unit tests | Build output and test dependencies of Identity. |
| `test-reporting` | Reporting module unit tests | Build output and test dependencies of Reporting. |
| `integration-contracts` | Contract tests between modules | Module artifacts and test environment. |
| `coverage-merge` | Merge execution data | Completed test shards. |

Only split modules into independent jobs if the build graph permits. If the Reporting module needs Orders built first, use a shared build stage or job dependencies. Do not split a matrix purely by directory when dependency graphs and shared test fixtures are complex.

### Test Sharding

Sharding splits a large test suite into multiple smaller groups. Splits can be by class, package, test file, historical runtime, or an explicit test list. Each shard must:

- Run an exact non-overlapping subset of tests or follow clear overlap rules.
- Use the same source SHA and toolchain.
- Have an appropriate timeout and record its shard ID.
- Output its own report so reports do not overwrite each other.
- Be aggregated to detect missing or unexecuted shards.

If shard 2 is skipped while the remaining shards pass, aggregation must not conclude the whole test suite passed. Verify expected shard count, actual executed shards, and discovered test count.

### Merging Coverage from Multiple Shards

Coverage often requires combining execution data from shards before generating an overall report. With JaCoCo, save separate `.exec` files and run a merge/report step after all test jobs finish. Do not let shards write concurrently to the same execution data file or report path.

After merging, verify:

- All mandatory shards contributed reports.
- Class files used to generate the report match the build of the same commit.
- Source mapping matches the correct modules and source sets.
- No unintended double-counting occurred.
- The scanner imports the report under the right project/branch/new-code scope.

Overall coverage is only meaningful if the tests and class files correspond to the same snapshot. Never merge reports from different commits or builds simply because they share the same module name.

## Isolating Workspaces and Artifacts Between Jobs

Parallel jobs typically run on separate runners or workspaces. Do not assume files created in one job automatically appear in another. Transfer data explicitly via artifacts or caches.

### Artifacts and Caches Have Different Roles

- **Artifacts** transfer the output of a specific run, such as class files, test reports, coverage reports, or packages. They must be bound to run ID and commit SHA.
- **Caches** reuse data to speed up runs, such as dependency caches or compiler caches. Caches should not be the source of truth for test results or release artifacts.

Never use a cache in place of a verified artifact. Caches can be evicted, stale, or written by a job with a different trust level. When a downstream job needs exact output from an upstream job, use an artifact with clear identity and metadata.

### Avoiding File Collisions

Jobs should not write concurrently to the same shared path such as `coverage.xml`, `analysis-report.json`, or `target/classes` on a shared filesystem. You can:

- Use a separate workspace per job.
- Scope output paths by module, shard ID, or run ID.
- Upload separate artifacts and merge in a later step.
- Use locks if a tool must operate on a shared resource.
- Assign only one job to produce the final aggregated file.

If two jobs run the same build command in the same shared workspace, they can delete or overwrite each other's outputs. Isolating workspaces is usually simpler and safer than trying to share mutable build directories.

## Managing Resources and Limiting Parallelism

Running all jobs simultaneously can slow CI down if they contend for CPU, RAM, disk I/O, network, or runner quota. Some Java analyzers consume heavy memory; multiple concurrent test suites can overload test databases; many jobs downloading dependencies at once can saturate registries or the network.

Measure resources and set limits on:

- Maximum concurrent jobs per repository/team.
- CPU and memory for analyzers/test runners.
- Workers/forks inside the test framework.
- Concurrent dependency downloads and cache usage.
- Limits on auxiliary databases/containers/services.
- Separate concurrency settings for PRs, main branch, releases, and scheduled scans.
- Timeouts and runner queue wait times.

Do not increase runner counts without measuring the bottleneck. If wait time is mostly driven by a build or one slow integration test, adding more lint jobs may not improve the critical path.

### Choosing a Reasonable Worker Count

Appropriate parallelism depends on job size and runner resources. Start with a moderate level, measure CPU/memory/IO and completion time, then tune. For test suites with shared side effects, running many workers can introduce flaky tests due to data collisions or execution order.

An independent test must manage its own data, ports, temporary files, and service resources. If tests depend on global state, isolate fixtures or run that part sequentially until the tests can be made concurrency-safe.

## Optimizing the Critical Path Instead of Just Adding Jobs

The critical path is the longest dependency chain determining when the pipeline can finish. To reduce overall time, find the jobs on this path.

Example:

```text
Checkout (1m)
   |
Build (5m)
   |
   +--> Unit tests (8m) --> Coverage merge (1m) --+
   |                                              |
   +--> Bytecode analysis (6m) -------------------+--> Gate (1m)
   |                                              |
   +--> Integration tests (10m) ------------------+
```

In this example, the build → integration tests → gate path may dominate total duration. Optimizing lint from 2 minutes down to 30 seconds will not change much if lint is not on the critical path. High-value opportunities typically include:

- Reducing build time or using controlled build caches.
- Running tests in parallel across balanced shards.
- Reducing runner startup and dependency download times.
- Separating fast tests for early feedback and long tests on main or appropriate schedules.
- Optimizing integration tests and auxiliary services.
- Running source-only analyzers in parallel with the build if bytecode is unneeded.
- Producing compiled artifacts once and reusing them with verification across dependent jobs.

Do not remove important tests or rules just to shorten the critical path. Instead, eliminate redundant work, optimize data flow, and improve distribution.

## Feedback Ordering: Fail-Fast vs. Full Result Collection

Fail-fast stops the pipeline early when a critical condition fails. It saves resources, though developers may have to re-run multiple times to discover other errors.

Conversely, letting independent checks continue after a failure can provide complete feedback from a single push. For example, if the build fails, the bytecode-dependent analyzer cannot run, yet secret scanning and dependency scanning can still complete.

A balanced policy:

- Stop steps that depend on invalid outputs.
- Let independent branches continue if cost is reasonable.
- Cancel old runs when a new commit supersedes them and stale results are no longer useful.
- Always run the aggregation step to clearly report which jobs passed, failed, were skipped, or lack data.
- Use fail-fast for foundational environment errors that render every branch untrustworthy.

Never let `continue-on-error` hide mandatory failures. If a scanner is permitted to warn without blocking, represent it as advisory in policy and report its status separately. Never turn a failure into a success just so subsequent steps continue.

## Aggregating Findings and the Quality Gate

Analysis jobs can produce varied outputs: lint, static analyzers, dependency scans, coverage, duplication, and complexity. The aggregation step must know which conditions are mandatory and which are informational.

### Bind Results to the Same Snapshot

Each job should record minimal metadata:

- Repository/project key.
- PR ID or branch.
- Source/head SHA and base SHA if applicable.
- Run ID and job ID.
- Tool, rule/profile, and configuration versions.
- Artifact/report name with digest or identifier.
- Completion status and duration.

If the lint job analyzed SHA `A` while tests ran on SHA `B`, do not aggregate the two results into one PR decision without verifying their relationship. For rapidly updated PRs, older runs can be superseded; only results for the current head may govern the merge decision.

### Handling Missing or Not-Applicable Results

The Quality Gate must distinguish:

| Status | Interpretation |
|---|---|
| Pass | Check ran, data is valid, and condition passed. |
| Fail | Check ran and detected an unfulfilled condition. |
| Error | Tool did not complete or could not reach a conclusion. |
| Missing | Mandatory report or result does not exist. |
| Skipped | Job did not run; must know whether by valid policy or misconfiguration. |
| Not applicable | Condition does not apply per defined and documented rules. |
| Cancelled/superseded | Run is no longer the authoritative result for the current snapshot. |

Missing, error, and cancelled are not equivalent to pass. If a coverage report is missing, you cannot treat coverage as 100% or bypass the gate without an explicit policy. If an analyzer errors, report a pipeline failure or insufficient-evidence status.

### New-Code Gates

For PRs, evaluate findings and metrics against the exact new-code reference. Requirements can include:

- No new blocking-severity vulnerabilities or bugs introduced.
- New-code coverage meets the target.
- New duplication within limits.
- New complexity does not exceed thresholds without review.
- Mandatory tests completed.
- Scanners/reports have complete data.

Legacy findings can be managed via baselines and separate backlogs. Do not let parallel jobs submit only repository-wide totals and use them to gate a PR when policy requires new-code checks.

## Observing and Measuring Parallelization Effectiveness

After implementation, measure both speed and result quality.

Useful operational metrics:

- Time from event to runner start.
- Individual job execution time and dependency wait time.
- Total pipeline duration and critical path.
- CPU, RAM, disk, network, and runner quota utilization.
- Average and peak concurrent jobs.
- Count of job retries, timeouts, cancellations, or flaky runs.
- Rate of skipped jobs or missing artifacts.
- Time from commit to Quality Gate result.

Quality metrics to monitor alongside:

- New findings count by type and severity.
- Coverage, duplication, and complexity on the exact new-code scope.
- Report import success rate.
- Rate of PRs merged only after all required checks completed.
- Regressions or escaped defects after shortening the pipeline.

Do not judge success solely by reduced pipeline duration. If a test shard is dropped or a scanner stops running, the pipeline may be faster yet decision quality drops. Compare before and after on the same repository types and workloads to avoid false conclusions.

## Common Failures in Parallel Execution

| Failure | Cause | Fix |
|---|---|---|
| Analyzer runs before bytecode exists | Missing `needs` dependency or untransferred artifact. | Set build as prerequisite and verify classpath. |
| Abnormally low coverage or empty report | Tests unfinished, wrong report path, or merge missing shards. | Inspect test execution data, artifacts, and merge step. |
| Overwritten reports | Multiple jobs share the same output path. | Separate workspaces and name by module/shard/run ID. |
| Flaky tests when increasing workers | Shared data, ports, or fixtures. | Isolate test resources, use private data, or reduce parallelism for that test group. |
| Fast pipeline yet false-green gate | Failed job ignored or aggregation fails to check status. | Check all required results; missing/error must never count as pass. |
| Overloaded runners | Too many jobs or too many internal workers per job. | Set concurrency limits and measure resources. |
| Two jobs analyze different commits | Checking out a moving branch or old run not filtered out. | Pin source SHA from event and verify before aggregating. |
| Cache produces inconsistent results | Shared cache or key omits toolchain/lockfile. | Refine cache keys and do not use cache in place of artifacts. |
| Summary job does not run after failure | Default condition only runs when upstream succeeds. | Use CI always/finally mechanism while still evaluating upstream results. |
| Green matrix despite missing shard | Expected job/test count not verified. | Track shard list and confirm all completed. |

## Design and Implementation Process

1. **Measure baseline timings:** record total time, per-job time, wait time, and runner utilization.
2. **List checks:** specify inputs, outputs, tools, reports, and pass/fail criteria for each job.
3. **Identify dependencies:** distinguish whether each needs source, build output, test execution data, coverage reports, or artifacts.
4. **Draw the DAG:** add edges only where genuine data or ordering dependencies exist.
5. **Separate workspaces and artifacts:** define which job produces outputs, which consumes them, naming conventions, and metadata.
6. **Choose parallelism level:** base on CPU/RAM, runner quota, duration, and test independence.
7. **Design aggregation:** wait for all required results, distinguish missing/error/skipped, and return accurate status.
8. **Test failure scenarios:** a job fails, times out, gets cancelled, lacks a report, an old run finishes late, and a PR is updated.
9. **Compare effectiveness:** measure critical path, total time, stability, and findings/metrics completeness.
10. **Roll out gradually:** pilot on a test repository, tune concurrency, then expand.

## End-to-End Example: PR in a Java Monorepo

A monorepo has three modules: `identity`, `orders`, and `reporting`. A PR only modifies the Orders module yet could affect a shared library. The pipeline needs fast checks while retaining evidence for the Quality Gate.

The team designs:

1. Check out the source SHA and determine diff/base SHA.
2. Run lint, secret scan, and dependency scan in parallel because they read source/manifests and do not require bytecode.
3. Build the shared module and Orders according to the dependency graph.
4. After build, run Orders unit tests and the bytecode analyzer in parallel on separate workspaces/artifacts.
5. Run contract tests with the Identity module if shared APIs changed; run Reporting if the dependency graph or contracts show impact.
6. Merge JaCoCo execution data after test shards finish.
7. Import coverage, findings, duplication, and complexity into the PR analysis.
8. The aggregation step confirms every mandatory job ran on the same source SHA, reports are valid, and the Quality Gate passes.

If the dependency scan finds a new vulnerability, the job still finishes and submits findings even if unit tests fail. If the build fails, the bytecode analyzer and build-dependent tests are marked blocked; lint and dependency scan still deliver feedback. The aggregated Quality Gate fails because build/tests did not pass, while still displaying the independent findings discovered.

When a developer pushes a new commit, the old run is marked superseded. Old artifacts and reports are not used for the new head. The new pipeline runs on the new SHA and publishes required status only after fan-in completes.

## Safe and Effective Parallelization Checklist

- [ ] Every job has clear inputs/outputs and purpose.
- [ ] The DAG accurately reflects data dependencies without unnecessary edges.
- [ ] Lint, dependency scan, and source-only checks run independently where appropriate.
- [ ] Compilation finishes before tests or analyzers requiring bytecode.
- [ ] Coverage is aggregated only after mandatory tests/reports complete.
- [ ] All jobs analyze the same source SHA and exact base/new-code reference.
- [ ] Workspaces and output paths do not collide across jobs.
- [ ] Artifacts are tagged with run ID, module/shard, and commit SHA.
- [ ] Caches are not used instead of artifacts or shared unsafely across trust levels.
- [ ] Matrices/shards are fully verified; a missing shard must not count as pass.
- [ ] Concurrency matches CPU, RAM, network, and runner quotas.
- [ ] Tests use isolated data/ports/resources when running concurrently.
- [ ] The aggregation job runs after both success and failure while accurately propagating upstream status.
- [ ] Missing reports, analysis errors, skipped, and cancelled states are distinguished from pass.
- [ ] The Quality Gate evaluates only when all mandatory data is present and bound to the right commit.
- [ ] Superseded old runs cannot overwrite the status or reports of newer runs.
- [ ] Critical path, total time, stability, and findings quality are measured after optimization.

Running independent checks in parallel shortens CI feedback when the pipeline is organized around true dependency relationships. Model work as a DAG, run independent branches concurrently, pass build outputs and reports via identified artifacts, and aggregate all mandatory results before the Quality Gate. When snapshots, workspaces, resources, and failure states are controlled, teams can accelerate pipelines while keeping coverage, findings, and merge decisions trustworthy.
