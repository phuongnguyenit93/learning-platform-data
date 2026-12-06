# Parallel Test Distribution and Report Merging

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. As a test suite grows, running all tests inside a single job can lengthen feedback times. GitLab allows creating multiple instances of the same job using `parallel`, so portions of the test suite execute concurrently across runners. Each portion can emit its own report, and GitLab aggregates those results for display in pipelines and merge requests.

This lesson explains how to shard a test suite, collect separate JUnit XML reports per shard, and merge results. After this lesson, learners can:

- Distinguish shard-based parallel execution from environment matrix testing with `parallel:matrix`.
- Use `CI_NODE_INDEX` and `CI_NODE_TOTAL` to distribute a test suite.
- Select balanced, reproducible test-splitting strategies.
- Produce separate JUnit XML files for each parallel job.
- Configure `artifacts:reports:junit` so GitLab collects reports from multiple jobs.
- Avoid artifact overwrites when a downstream job fetches results from all shards.
- Distinguish GitLab UI report aggregation from physically merging XML files.
- Handle failed shards, missing reports, duplicate tests, and size limits.

## 1. Why Distribute Tests?

A test suite can contain hundreds or thousands of tests. Running them sequentially in one job increases feedback time proportionally to the sum of all test durations. If tests are independent, they can be split into groups and run concurrently.

For example, a test suite takes 40 minutes sequentially. Splitting it evenly across four shards with sufficient runners lets each shard finish in roughly 10 minutes. Actual duration also depends on environment startup, dependency downloads, balance across groups, and runner availability.

GitLab provides two commonly used mechanisms:

| Mechanism | Purpose | How It Works |
| --- | --- | --- |
| `parallel` | Split a workload into multiple identical instances | Creates N copies of the same job; scripts use the shard index to run a subset of the test suite. |
| `parallel:matrix` | Test multiple configuration combinations | Creates jobs with varying variable values, such as JDK 17/21 or PostgreSQL/MySQL. |

`parallel` does not split tests automatically. If every instance's script still runs the full test suite, GitLab executes the entire suite N times. To speed up execution, the script or test framework must read the shard info and run only its assigned portion.

## 2. How GitLab Creates Parallel Jobs

Declare `parallel` with an integer:

```yaml
test:
  stage: test
  parallel: 4
  script:
    - ./ci/run-tests.sh
```

GitLab creates four jobs named `test 1/4`, `test 2/4`, `test 3/4`, and `test 4/4`. Each instance receives two predefined variables:

- `CI_NODE_INDEX`: the 1-based index of the instance.
- `CI_NODE_TOTAL`: the total number of instances created for the job.

In this example, the `(index, total)` pairs are `(1, 4)`, `(2, 4)`, `(3, 4)`, and `(4, 4)`. Scripts can use these two values to determine which tests belong to the current shard.

```mermaid
flowchart TD
    A[Job test, parallel: 4] --> B[Shard 1/4]
    A --> C[Shard 2/4]
    A --> D[Shard 3/4]
    A --> E[Shard 4/4]
    B --> F[JUnit report 1]
    C --> G[JUnit report 2]
    D --> H[JUnit report 3]
    E --> I[JUnit report 4]
    F --> J[GitLab Test summary]
    G --> J
    H --> J
    I --> J
```

Jobs only execute concurrently when enough runner slots are available. If a pipeline spawns four shards but only two slots exist, the remaining two jobs wait in a pending state until capacity frees up. GitLab supports `parallel` values from 1 to 200, though the shard count should match runner capacity and actual execution times.

## 3. Splitting the Test Suite into Shards

Distributing tests is the responsibility of the test framework or orchestration script. Common strategies include:

| Strategy | Splitting Approach | Advantages | Things to Watch |
| --- | --- | --- | --- |
| Count-based splitting | Sort the test list and divide counts evenly across shards. | Easy to implement and verify. | Varying test durations can make one shard much slower. |
| Timing-based splitting | Use historical run durations to balance total execution time across shards. | Minimizes wait time on the slowest shard. | Requires updating timing data and handling newly added tests. |
| Hash-based splitting | Compute a deterministic hash from test/class names modulo shard count. | No need to maintain manual assignment lists. | Changing shard counts reshuffles many tests across shards. |
| Framework-native sharding | Use built-in sharding support in the test runner. | Less custom orchestration code to maintain. | Verify how the framework numbers shards and writes reports. |

A general script invocation pattern:

```yaml
test_shard:
  stage: test
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
```

The `run-test-shard.sh` script belongs to the repository. It must:

1. Collect the list of runnable tests.
2. Assign tests to shards using the chosen strategy.
3. Execute only the tests belonging to the current shard.
4. Write JUnit XML to the exact path passed via `--junit`.
5. Exit with a non-zero status if any test fails so the job reflects the outcome accurately.

Do not use `CI_NODE_INDEX` merely to name output files without actually splitting the tests. Different report filenames do not automatically partition test execution.

## 4. Ensuring Stable Distribution Without Missing Tests

A sound sharding strategy ensures every test runs exactly once in a complete test pass. If a test runs in two shards, reports may double-count it. If no shard picks up a test, the pipeline could pass without ever running it.

For hash-based splitting, the conceptual formula is:

```text
shard_index = hash(test_identifier) modulo shard_total
```

Then convert from 0-based to 1-based indexing to match `CI_NODE_INDEX`. Use a deterministic hash function, never one whose output changes randomly across processes. When using historical timings, add a verification step confirming that every test in the manifest is assigned to a shard.

Useful verification checks:

- Total assigned tests equal the expected total test count.
- No test identifier appears in multiple shards.
- No test is omitted from the manifest.
- Tests have unique names in reports or distinct suite/class identifiers.
- Changing shard counts does not drop tests.
- When one shard fails, the pipeline reports failure even if other shards pass.

For tests relying on shared data, isolate data per shard. For example, create a shard-specific schema or database suffixed with `CI_NODE_INDEX`, or use dedicated ports or namespaces per shard. If shards update the same record, clear the same directory, or share mutable accounts, results become flaky and hard to reproduce.

## 5. Exporting Separate JUnit XML per Shard

GitLab uses JUnit XML to display test results in merge requests and pipeline detail pages. Each shard should write its own report with the shard index in the filename:

```yaml
test_shard:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: "reports/junit-*.xml"
    paths:
      - reports/
```

In this example:

- Each instance writes a file such as `reports/junit-1.xml` through `reports/junit-4.xml`.
- `artifacts:reports:junit` tells GitLab to parse the JUnit XML.
- The `reports/junit-*.xml` pattern matches the report generated in the current job.
- `artifacts:paths` lets users browse or download report files as regular artifacts.
- `when: always` applies to regular artifacts under `paths` so files are kept on test failure as long as the job reaches the upload step. Reports declared in `artifacts:reports` are uploaded regardless of job status.
- `expire_in` defines report artifact retention; choose a window long enough for review and troubleshooting.

Paths in `reports:junit` must point to XML files, not just a directory. You can specify a single filename, a glob pattern, or a list of files. GitLab does not accept a bare directory path in place of file paths.

## 6. How GitLab Aggregates Reports

When multiple jobs in the same pipeline publish `artifacts:reports:junit`, GitLab collects the reports and displays aggregated results in:

- The merge request test summary.
- The Tests tab on the pipeline detail page.

Therefore, if your only goal is viewing results from all shards in the GitLab UI, you usually do not need an extra job to concatenate XML files into a single file. Each shard publishing its own report is sufficient for GitLab to aggregate across jobs.

This also simplifies per-shard debugging: you can see which job failed, open its logs, and inspect its specific report. Reports are uploaded regardless of whether the job passed or failed, provided the file was created and the runner completed the upload.

JUnit reports do not by themselves determine a job's pass/fail status. The test script must return a non-zero exit code when tests fail. Reports drive visibility and analysis; the script exit code controls job status.

## 7. Distinguishing GitLab Aggregation from Merging XML Files

Two requirements are often confused:

| Need | Approach |
| --- | --- |
| View all shard test results inside GitLab | Each shard declares `artifacts:reports:junit`; GitLab aggregates reports across the pipeline. |
| Produce one combined XML file for an external system | Download shard files, run a compatible JUnit merge tool, and store the merged file as an artifact. |
| Archive copies of all raw reports for download | Use a collector job that downloads artifacts from all shards and packages the original files. |

Avoid creating a merged JUnit report and publishing it as `reports:junit` alongside all the original shard reports unless necessary, because the same test cases could be counted multiple times by GitLab. If a physically merged file is needed, clarify the consuming system and avoid feeding duplicate data back into GitLab's UI.

## 8. Collecting Artifacts from All Shards with `needs`

A downstream job can specify `needs` pointing to a `parallel` job. By default, that dependency includes every instance created by `parallel`, and GitLab downloads artifacts from all of them. This is helpful when archiving raw reports or generating an external summary.

Example where test jobs produced distinct files `reports/junit-1.xml` through `reports/junit-4.xml`, followed by a collector job:

```yaml
collect_test_reports:
  stage: report
  image: alpine:3.20
  needs:
    - job: test_shard
      artifacts: true
  script:
    - mkdir -p collected
    - cp reports/junit-*.xml collected/
    - tar -czf junit-shards.tar.gz -C collected .
  artifacts:
    paths:
      - junit-shards.tar.gz
    expire_in: 1 week
```

The `collect_test_reports` job waits for all `test_shard` instances and downloads artifacts from each one. Because each shard wrote a distinct filename, reports do not overwrite each other inside the collector's workspace.

If all shards wrote to an identical path such as `reports/junit.xml`, downloading multiple artifacts into the collector would overwrite files and leave only one report behind. Always include `CI_NODE_INDEX` or another unique identifier in report paths and other output files.

The collector example above follows the default `on_success` flow. If you need to collect files from failed shards as well, configure the collector's run condition accordingly and check for each file's existence; GitLab can still display JUnit reports already uploaded by shards without requiring the collector to succeed.

## 9. Using `parallel:matrix` for Test Matrices

`parallel:matrix` spawns multiple jobs with distinct variable combinations. It fits compatibility testing across multiple runtime versions, operating systems, or backing services.

Example testing an application across two JDK versions and two database engines:

```yaml
compatibility_test:
  stage: test
  parallel:
    matrix:
      - JDK_VERSION: ["17", "21"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./ci/run-compatibility-tests.sh "$JDK_VERSION" "$DATABASE"
```

GitLab generates four combinations:

- JDK 17 with PostgreSQL.
- JDK 17 with MySQL.
- JDK 21 with PostgreSQL.
- JDK 21 with MySQL.

Each job runs the same script with different variable values. The script, image, or runner must actually select the matching JDK and database. A matrix does not automatically install tools or start services unless configured in the job.

If you combine test sharding with environment matrices, design dimensions carefully to avoid job explosion. For instance, 4 environments times 5 shards creates 20 jobs. Calculate job counts and runner capacity before scaling out.

## 10. Work Distribution and Runner Capacity

Adding shards does not always speed up a pipeline. Total completion time depends on runner slot count, CPU/RAM resources, dependency download times, and the slowest shard.

A rough starting guideline:

```text
Concurrent shards <= Available runner slots for the pipeline
```

If you spawn 12 shards with only 4 runner slots, jobs execute in multiple waves. If each job also spends significant time initializing its environment, adding shards may yield diminishing or negative returns.

Monitor these metrics:

- Queue time per shard.
- Execution duration per shard.
- Duration of the slowest shard (straggler).
- CPU, RAM, and container startup time.
- Dependency download and artifact transfer times.
- Total cumulative job runtime vs. wall-clock pipeline duration.

If one shard runs far longer than the others, rebalance tests by historical duration rather than uniform count. If queue times are high, runners are likely saturated; adding more shards only lengthens the queue.

## 11. Preventing Report Overwrites and Duplicate Tests

When using `needs` against a `parallel` job, GitLab downloads artifacts from all instances by default. If artifacts share identical filenames and paths, they overwrite each other upon download. Structure per-shard outputs uniquely:

```text
reports/
├── junit-1.xml
├── junit-2.xml
├── junit-3.xml
└── junit-4.xml
```

Beyond avoiding file overwrites, prevent duplicate test cases across shards. GitLab may skip duplicate test names in displayed results, keeping only the first test encountered when duplicate names occur. Therefore:

- Ensure the test suite partition is disjoint.
- Use unambiguous suite/class and test case names.
- Verify the list of tests executed in each shard.
- Do not re-run the entire suite across every shard when the goal is test distribution.
- When a test is retried, distinguish retry attempts from independent test cases in reports as supported by the framework.

## 12. Limits and Requirements for JUnit Reports

GitLab requires reports in JUnit XML format with the `.xml` extension. Key limits include:

- Each individual JUnit file must be under 30 MB.
- Combined size of all JUnit files in a single job must be under 100 MB.
- GitLab parses a specific subset of the JUnit XML schema; adhere to supported formats.
- Unmatched patterns or missing files trigger a `no matching files` warning and omit the report.
- Report artifacts expire; after expiration, test summaries may no longer display historical details.

If one shard produces an oversized report, split the XML files, trim `system-out`/`system-err` verbosity, or emit slimmer reports. If a job's total exceeds the limit, partition tests across more shards appropriately.

When adding `artifacts:paths` to browse report files, GitLab stores files as regular artifacts alongside report artifacts. Add `paths` only when direct file download or inspection is needed; otherwise, `artifacts:reports:junit` alone is enough for GitLab parsing.

## 13. Complete Pipeline Example: Shards, Reports, and Collector

The following example shards tests across four instances, publishes JUnit reports from each shard, and includes an optional job to archive the raw report files:

```yaml
stages:
  - test
  - report

test_shard:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: "reports/junit-*.xml"
    paths:
      - reports/

collect_test_reports:
  stage: report
  image: alpine:3.20
  needs:
    - job: test_shard
      artifacts: true
  script:
    - mkdir -p collected
    - cp reports/junit-*.xml collected/
    - tar -czf junit-shards.tar.gz -C collected .
  artifacts:
    paths:
      - junit-shards.tar.gz
    expire_in: 1 week
```

Execution flow:

1. GitLab spawns four instances of `test_shard`.
2. Each instance receives its shard index and total shard count.
3. The script executes its assigned test slice and generates a dedicated JUnit XML file.
4. GitLab ingests each job's report and aggregates results in the pipeline/merge request UI.
5. `collect_test_reports` waits for all shards and fetches their artifacts.
6. The collector packages the original XML files into an archive for download or external tooling.

The collector in this example is optional and is not required for GitLab to render the Test summary. If you only need results inside GitLab, omit the collector job. If the collector must run even when a shard fails, configure an appropriate `when` condition and handle missing report files from failed shards.

## 14. Troubleshooting Test Distribution and Report Merging

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Test time does not decrease | Every shard runs the full suite or runners lack slots. | Inspect sharding logic and runner concurrency. |
| One shard takes much longer than others | Tests are imbalanced by duration. | Use historical durations or a balanced sharding strategy. |
| GitLab does not show Test summary | Missing `reports:junit`, wrong path, or invalid XML. | Check logs for `no matching files`, filenames, and XML validity. |
| Report only shows results from one shard | Shards wrote to identical paths and overwrote each other in the collector. | Include `CI_NODE_INDEX` in filenames. |
| Tests appear duplicated | Shards have overlapping test sets or reports contain duplicate test names. | Check distribution manifest and test identifiers. |
| Some tests are missing | Tests were omitted from shards or reports exceeded size limits. | Diff test list against XML; check individual and combined file sizes. |
| Collector job does not run | Upstream test job failed under default `on_success` flow or dependencies were omitted. | Check `when`, `rules`, shard statuses, and `needs`. |
| Collector fetches incomplete files | A shard failed to write its report, path was wrong, or artifacts expired. | Verify each job, `artifacts:paths`, and expiration settings. |
| Pipeline creates too many jobs | Combining multi-dimensional matrices with high shard counts. | Calculate total combinations upfront and trim unnecessary matrix/shard counts. |

When investigating, verify step by step: did GitLab spawn all instances; did each instance receive a distinct index; did the script execute only its slice; was valid XML written; were artifacts uploaded; and did the collector fetch artifacts from every instance.

## 15. Principles for Test Distribution and Report Merging

- Use `parallel` to create shards and confirm scripts actually partition the test suite.
- Use `CI_NODE_INDEX` and `CI_NODE_TOTAL` to determine each shard's workload.
- Choose a deterministic splitting strategy with no missed or duplicated tests.
- Isolate data, ports, schemas, and shared resources per shard.
- Write a separate JUnit XML per shard with the shard index in the filename.
- Declare `artifacts:reports:junit` using a file path or glob matching actual output.
- Remember GitLab automatically aggregates reports across pipeline jobs; no XML-merging job is needed solely for the Test summary UI.
- Use `needs` referencing a parallel job when fetching artifacts from all shards; keep filenames unique to prevent overwrites.
- Use `parallel:matrix` for multi-environment compatibility testing, distinct from test sharding.
- Monitor queue time, straggler shards, and JUnit report size limits.
- Ensure test scripts exit non-zero on failure; JUnit reports do not fail jobs on their own.

Proper test distribution shortens feedback loops without sacrificing test suite reliability. When each shard has clear boundaries, isolated reports, and complete GitLab collection, teams gain unified visibility in pipelines, trace failures to exact shards, and scale testing capacity as needed.

## References

- [GitLab Docs: Parallel and parallel:matrix](https://docs.gitlab.com/ci/yaml/#parallel)
- [GitLab Docs: Unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab Docs: CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
