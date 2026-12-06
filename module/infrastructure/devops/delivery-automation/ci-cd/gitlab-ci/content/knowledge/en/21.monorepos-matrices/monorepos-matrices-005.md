# Using `parallel` to Split Work into Multiple Jobs

This lesson belongs to the **Monorepos and Matrices** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches practical GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

In a pipeline, a single job can take a long time because it runs thousands of tests, verifies multiple runtime versions, or processes multiple components in a monorepo. GitLab CI/CD provides the `parallel` keyword to create multiple jobs from a single definition. These jobs are scheduled independently and can run concurrently if Runners have available capacity. When you need to run the same task across multiple variable combinations—such as Node.js versions, operating systems, or components—you can use `parallel:matrix`.

`parallel` creates jobs; it does not automatically split data or test suites. The pipeline designer must determine which portion of work each job handles, how results are aggregated, and how to avoid conflicts on artifacts or shared resources.

## 1. Splitting a single job into multiple parallel runs

Declare `parallel` with an integer from 2 to 200 so GitLab creates that number of jobs from the same definition:

```yaml
unit_tests:
  stage: test
  parallel: 4
  script:
    - echo "Job ${CI_NODE_INDEX} of ${CI_NODE_TOTAL}"
    - ./scripts/run-test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
```

GitLab creates four jobs from the `unit_tests` configuration. Each job has the same `script`, image, variables, and other properties, but receives its own index:

- `CI_NODE_INDEX`: the job's position in the parallel group, starting at `1`.
- `CI_NODE_TOTAL`: the total number of jobs created by `parallel`, which is `4` in this example.

These two variables help the script identify the current job's share of work. The first job has `CI_NODE_INDEX=1`, and the fourth job has `CI_NODE_INDEX=4`; all have `CI_NODE_TOTAL=4`.

If you declare `parallel: 4` without the script using `CI_NODE_INDEX` or an equivalent work-splitting mechanism, all four jobs will run the exact same test suite. The pipeline then consumes four times the resources without meaningfully reducing execution time.

## 2. Splitting a test suite into shards

A *shard* is a subset of a test suite. To split a test suite, the test runner or script must know which job is running and the total number of shards. Every test must be assigned to exactly one shard to avoid accidental omissions or duplicate runs.

Example with Jest, which supports the `--shard` option:

```yaml
jest_tests:
  stage: test
  image: node:22-alpine
  parallel: 4
  script:
    - npm ci
    - npx jest --shard="${CI_NODE_INDEX}/${CI_NODE_TOTAL}"
```

Jest receives the shard index and total shard count, such as `1/4`, `2/4`, `3/4`, and `4/4`. Each job runs its assigned portion of tests. Make sure to use a Jest version that supports `--shard` and configure the test suite so partitioning is reproducible.

If the test tool lacks built-in sharding, you can write a script to partition test files by index:

```bash
#!/usr/bin/env bash
set -euo pipefail

index="$1"
total="$2"

mapfile -t tests < <(find tests -name '*_test.py' | sort)
count=${#tests[@]}

for ((i = 0; i < count; i++)); do
  if (( i % total == index - 1 )); then
    pytest "${tests[$i]}"
  fi
done
```

This script illustrates distributing test files in sorted order. For large test suites, use your framework's sharding mechanism or a dedicated tool to balance runtimes, handle data-dependent tests, and ensure every test runs in exactly one shard.

The script above uses Bash syntax (`mapfile`, process substitution, and an arithmetic loop), so the job environment must include Bash and the Runner must execute the script with Bash. If the image only provides POSIX `sh`, use a `sh`-compatible script or install Bash in the image.

### Choosing a partitioning strategy

| Strategy | How it works | Pros | Cons |
| --- | --- | --- | --- |
| Split by test count | Distributes tests evenly across shards | Simple, easy to implement | Tests with varying durations cause unbalanced shards |
| Split by historical duration | Uses past runtimes to allocate work | Balances duration much better | Requires collecting and updating timing data |
| Split by component or directory | Each job runs tests for one module/service | Clear boundaries, easy to diagnose | Module sizes can be uneven |
| Split by fixed groups | Assigns tests to groups A/B/C | Easy to control special tests or shared data | Needs updating when tests are added or moved |

The goal is minimizing the completion time of the slowest shard, not merely making the test count equal per shard. One shard taking 12 minutes while the other three take 2 minutes still forces the stage to wait 12 minutes.

## 3. `parallel:matrix` for running multiple configuration combinations

When you need to run the same job across multiple versions or environments, `parallel:matrix` creates jobs from variable combinations. Each combination becomes a separate job, and that combination's variables are provided to the job.

Example testing across two Node.js versions and two test modes:

```yaml
test_node_matrix:
  stage: test
  image: "node:${NODE_VERSION}-alpine"
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        TEST_MODE: [unit, integration]
  script:
    - node --version
    - npm ci
    - npm run "test:${TEST_MODE}"
```

GitLab generates the Cartesian product of values within the same matrix entry:

| Job | `NODE_VERSION` | `TEST_MODE` |
| --- | --- | --- |
| 1 | `20` | `unit` |
| 2 | `20` | `integration` |
| 3 | `22` | `unit` |
| 4 | `22` | `integration` |

That yields four jobs. Each job uses the image matching its Node version and runs the corresponding test script. Ensure image tags exist and package scripts in `package.json` match the `TEST_MODE` values.

## 4. Understanding how GitLab generates matrix combinations

Within a `parallel:matrix` entry, GitLab combines all values of the variables into combinations. If variable A has two values, B has three values, and C has two values, the number of jobs generated is:

\[
2 \times 3 \times 2 = 12 \text{ jobs}
\]

Example:

```yaml
compatibility:
  stage: test
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        RUNTIME: [node20, node22, node24]
        DATABASE: [postgres]
  script:
    - ./ci/test-compatibility.sh "$OS" "$RUNTIME" "$DATABASE"
```

This matrix generates six jobs: two `OS` values times three `RUNTIME` values times one `DATABASE` value.

A matrix can contain multiple map entries. Each entry creates a separate group of combinations; jobs across entries are added together rather than forming a Cartesian product between different entries:

```yaml
test_components:
  stage: test
  parallel:
    matrix:
      - COMPONENT: [payment, catalog]
        REGION: [ap-southeast-1, eu-west-1]
      - COMPONENT: [identity]
        REGION: [ap-southeast-1]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$REGION"
```

The first entry creates four jobs; the second entry creates one job, for five jobs total. This notation is useful when not every component needs to run against the exact same set of environments.

GitLab limits a matrix to at most 200 jobs per job definition. Calculate the number of combinations before expanding a matrix, because a small change like adding a runtime version or region can cause job counts to spike rapidly.

## 5. Comparing integer `parallel` and `parallel:matrix`

| Aspect | `parallel: N` | `parallel:matrix` |
| --- | --- | --- |
| Purpose | Creates N runs of the same job | Creates jobs for variable combinations |
| Differentiating config | Typically uses `CI_NODE_INDEX` and `CI_NODE_TOTAL` to partition data | Each job receives distinct matrix variable values |
| Best suited for | Sharding test suites, batch processing, data analysis by shard | Testing multiple runtime versions, OSes, databases, or components |
| Work splitting | Script/tool must partition work itself | Job typically selects behavior based on combination variables |
| Job count | Integer from 2 to 200 | Up to 200 matrix combinations |

These are two configuration forms of the `parallel` keyword. Do not declare both an integer and a `matrix` map under the same `parallel` attribute.

## 6. Generated job names and environment variables

GitLab generates distinct names for parallel jobs to tell runs apart. For integer `parallel`, job names are usually displayed with an index; for a matrix, job names include the combination's values. Since names are derived from matrix values, keep values short and unique.

Avoid overly long matrix values or values unsuitable for job names. Combinations that generate duplicate names can cause jobs to overwrite one another or make configurations hard to reference. If you need `needs` to reference a specific matrix job, check job name length limits and `needs:parallel:matrix` syntax in your GitLab version.

Matrix variables are scoped only to their corresponding job. For example, `NODE_VERSION` in `test_node_matrix` does not automatically become a variable for other jobs in the pipeline. If a downstream job needs a value, pass it via an artifact/dotenv report, declare the variable in an appropriate scope, or use a supported dependency mechanism.

## 7. Practical limitation: parallel does not guarantee simultaneous execution

When GitLab creates multiple jobs, Runners pick them up according to their capacity and concurrency limits. If a project only has a single Runner with concurrency set to 1, four parallel jobs will still execute sequentially. Creating multiple jobs gives the system the ability to distribute load; actual wall-clock time depends on Runner count, available slots, project/group/instance limits, and per-machine resources.

Before increasing job counts, consider:

- The number of online Runners and how many jobs they can process concurrently.
- `concurrent` and `limit` in GitLab Runner configuration.
- Pipeline/job concurrency limits at the GitLab or project level.
- CPU, RAM, disk I/O, and network capacity on Runners.
- Shared resources such as test databases, registries, APIs, or external services.
- Container startup and dependency installation overhead per job.

Increasing from 4 to 20 jobs when Runners only have 4 slots may not make the pipeline noticeably faster. Creating too many jobs also adds container startup, dependency download, logging, and artifact upload overhead.

## 8. Artifact and report considerations in parallel jobs

Parallel jobs usually share the same `artifacts:paths` definition. If every job writes to the same filename or path when artifacts are downloaded, results can overwrite one another. Create distinct paths or filenames using `CI_NODE_INDEX` or matrix variables.

Example with test shards:

```yaml
parallel_tests:
  stage: test
  image: node:22-alpine
  parallel: 4
  script:
    - npm ci
    - mkdir -p reports
    - npx jest --shard="${CI_NODE_INDEX}/${CI_NODE_TOTAL}" --reporters=default --reporters=jest-junit
    - mv junit.xml "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    name: "test-shard-${CI_NODE_INDEX}"
    reports:
      junit: reports/junit-*.xml
    paths:
      - reports/junit-*.xml
    expire_in: 1 week
```

This example assumes `jest-junit` is configured to output `junit.xml` in the working directory. If your tool writes to a different path, adjust the `mv` command. Saving each shard's report under a distinct name prevents multiple jobs from writing to the same path when artifacts are aggregated or downloaded.

With matrices, include variable values in output filenames, such as `reports/${OS}-${RUNTIME}.xml`. Do not insert arbitrary values from untrusted inputs into file paths without validation and sanitization.

## 9. Splitting monorepo work with a matrix

In a monorepo, each component may require the same test workflow executed separately. A matrix lets you define a single shared job and supply the component name to each run:

```yaml
component_tests:
  stage: test
  image: node:22-alpine
  parallel:
    matrix:
      - COMPONENT: [payment, catalog, identity]
  script:
    - npm ci
    - ./scripts/test-component.sh "$COMPONENT"
  artifacts:
    when: always
    name: "${COMPONENT}-${CI_PIPELINE_ID}"
    paths:
      - "reports/${COMPONENT}/"
    expire_in: 7 days
```

Jobs are created for `payment`, `catalog`, and `identity`. The script runs tests only for the corresponding component. Each component must write reports to its own directory so artifacts do not collide.

You can combine `rules:changes` to create jobs only when relevant monorepo changes occur. However, design carefully because `rules` are evaluated at pipeline creation; expanding jobs via a matrix does not automatically determine which files changed. When you only want to run a subset of components, use a dynamic child pipeline or conditional matrix configuration suited to your pipeline architecture.

## 10. Multi-version and multi-environment testing matrix

Another common use case is testing a library across multiple runtimes and databases. Example:

```yaml
integration_matrix:
  stage: test
  image: "maven:3.9-eclipse-temurin-${JDK_VERSION}"
  services:
    - name: "postgres:${POSTGRES_VERSION}-alpine"
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  parallel:
    matrix:
      - JDK_VERSION: ["17", "21"]
        POSTGRES_VERSION: ["15", "16"]
  script:
    - ./mvnw --batch-mode verify
```

The matrix creates four JDK/PostgreSQL combinations. GitLab substitutes matrix variables into the job config, image, and service so each job tests one combination. Ensure the image tags exist, the Runner supports the Docker executor, and the job includes an application-level readiness check if the database needs startup time.

Do not expand the matrix excessively if the project only needs to verify supported combinations. Define an official compatibility matrix—such as JDK 17/21 with PostgreSQL 15/16—and run only those combinations. Unsupported versions do not need to become mandatory jobs.

## 11. Failure management, retries, and result aggregation

Parallel jobs are independent jobs. If one shard fails, other shards can still continue; the pipeline completes only after required jobs finish. When a job fails, inspect the log of that exact shard and determine whether the failure stems from a test, environment, shared service, or data partitioning.

Do not use `allow_failure: true` to mask failures in required shards. If some matrix combinations are purely advisory or experimental, label their role clearly and separate them from mandatory quality gates.

Retries can help with transient infrastructure failures, but should not be configured to rerun indefinitely to hide flaky tests. Distinguish between:

- Reproducible test failures: fix the code or test.
- Transient environment errors: use bounded retries and record the root cause.
- Shard failures from faulty partitioning: fix the sharding logic to ensure tests are distributed properly.
- Missing artifact/report errors: check output paths and upload steps.

If you need to aggregate results from multiple shards, use a GitLab-supported report format such as JUnit or create an aggregation job that downloads the necessary artifacts. Each shard must produce unique filenames; the aggregation job must receive all required artifacts.

## 12. Estimating the right number of jobs

Suppose a test suite takes 40 minutes when run sequentially. If split into 4 balanced shards with at least 4 Runner slots, theoretical test time approaches 10 minutes, excluding overhead. If the longest shard takes 14 minutes, minimum completion time is governed by that shard.

You can roughly estimate:

\[
T_{pipeline} \approx \max(T_1, T_2, \ldots, T_N) + T_{overhead}
\]

Where `T_i` is the runtime of the `i`-th shard, and `T_overhead` includes Runner queue time, container startup, dependency installation, and artifact upload. This formula assumes shards can run simultaneously; if available Runner slots are fewer than the number of shards, add queueing time.

Measure actual runtimes for each job and tune the shard count accordingly. Increasing job count helps when it reduces waiting time without overloading shared systems.

## 13. Common errors with `parallel` and matrices

| Symptom | Possible cause | Check / Resolution |
| --- | --- | --- |
| Pipeline creates multiple jobs but tests run redundantly | Script does not use shard indices or does not partition the test suite | Use `CI_NODE_INDEX`/`CI_NODE_TOTAL` or framework sharding |
| Some tests never run | Partitioning logic skips files or filters fail to cover all tests | Verify total test count across shards against sequential runs |
| One shard takes much longer than others | Unbalanced test durations | Use duration history or rebalance test groups |
| Matrix job uses wrong runtime version | Matrix variable not substituted properly in image/service or tag does not exist | Check variable names, syntax, and image pull logs |
| Job count grows larger than expected | Cartesian product creates many combinations | Count values per axis before running; keep under the 200 limit |
| Artifacts overwrite one another | Jobs write to the same path/filename | Include index or matrix variables in filenames and directories |
| Pipeline is not faster | Insufficient Runner concurrency or jobs hit resource limits | Check Runner slots, queue, CPU/RAM, and overhead |
| Test database is overloaded | Many shards connect to one shared service or environment | Give each job its own service, reduce `parallel`, or provision proper capacity |
| An unsupported combination fails the pipeline | Matrix includes a version outside the official compatibility matrix | Declare only combinations to test; separate mandatory and advisory jobs |

## 14. Self-check scenarios

**Scenario 1:** A job declares `parallel: 4`. Which variables indicate which job this is and the total number of jobs in the group?

**Answer:** `CI_NODE_INDEX` gives the job's 1-based index; `CI_NODE_TOTAL` gives the total number of jobs, which is 4 here.

**Scenario 2:** A job declares `parallel: 5`, but the script runs the entire test suite without using shard variables. Does the pipeline actually split the tests?

**Answer:** No. GitLab creates five job instances, but each one runs the entire test suite. The script or framework must partition tests based on index/total.

**Scenario 3:** A matrix has 2 `OS` values, 3 `JDK` values, and 2 `DATABASE` values in a single entry. How many jobs are created?

**Answer:** There are `2 × 3 × 2 = 12` combinations, producing 12 jobs.

**Scenario 4:** Four shards all upload `reports/junit.xml`. What can happen when downloading or aggregating artifacts?

**Answer:** Files with the same path can overwrite one another or make it unclear which shard produced a report. Use distinct names like `junit-${CI_NODE_INDEX}.xml`.

**Scenario 5:** `parallel` is increased from 4 to 16, yet Runners only have 4 slots. Why might pipeline duration not decrease?

**Answer:** Jobs exceeding available slots wait in the queue; additionally, there is overhead from container creation, dependency downloads, and shared service load. Measure and tune job counts to match Runner capacity.

## Conclusion

`parallel: N` creates multiple runs of the same job; `CI_NODE_INDEX` and `CI_NODE_TOTAL` allow scripts to partition work into shards. `parallel:matrix` creates jobs across variable combinations to test multiple runtimes, operating systems, databases, or components. Both mechanisms only create and schedule jobs; data partitioning, avoiding duplication, artifact naming, and result aggregation still need careful design. Choose job counts based on actual execution time and Runner capacity to achieve parallelism gains without overloading the system.
