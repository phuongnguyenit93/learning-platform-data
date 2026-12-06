# Balancing Feedback Speed with Test Coverage

This lesson belongs to the **Monorepos and Matrices** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

In a monorepo, one repository may contain multiple services, shared libraries, web apps, tools, and infrastructure configurations. Running the entire test suite after every change catches cross-component bugs but can lengthen pipelines and slow down developer feedback loops. Running tests only for the modified directory is faster, yet risks missing indirect impacts on services that depend on a shared library.

Effective pipeline design balances two goals: delivering reliable feedback to developers early and maintaining broad enough coverage before merging or releasing. In practice, this means tiering checks, computing impact scopes from a dependency graph, running independent work in parallel, and keeping comprehensive validation at appropriate milestones.

## 1. Why does a monorepo need a tiered testing strategy?

Suppose a repository has the structure:

~~~text
.
├── services/
│   ├── api/
│   ├── billing/
│   └── web/
├── libs/
│   ├── auth/
│   └── contracts/
├── infra/
└── tools/
~~~

A change in `services/api/` usually affects the API directly. However, a change in `libs/contracts/` can affect API, billing, and web. A change in `tools/` can also affect how every service is built or tested.

If every commit runs all unit, integration, end-to-end, and security tests, CI costs can scale roughly with the size of the entire repository. If tests run solely for the modified folder, the pipeline can miss dependency links and regressions in other components.

A balanced strategy typically uses four tiers:

1. **Fast feedback:** lint, formatting, type checks, small unit tests, and config validation; run on every relevant change.
2. **Impact-scoped checks:** tests for modified services/libraries and their direct or indirect dependents.
3. **Integration checks:** contract tests, integration tests, and selected end-to-end flows across component boundaries.
4. **Comprehensive checks:** full suite, security scans, and release validation on the default branch, on a schedule, or prior to release.

~~~mermaid
flowchart TD
    A[Commit or merge request] --> B[Lint, type check, fast unit tests]
    B --> C{Fast checks pass?}
    C -->|No| D[Early failure feedback]
    C -->|Yes| E[Analyze changed files and dependencies]
    E --> F[Test affected components]
    F --> G[Contract and integration tests]
    G --> H[Merge gate]
    H --> I[Full suite, security, and release validation]
    I --> J[Release]
    K[Scheduled full suite] --> I
~~~

Not every tier must run sequentially in a single pipeline. Independent jobs can run in parallel; what matters is deciding which tiers act as mandatory merge gates and which serve as scheduled or pre-release checks.

## 2. Defining measurement metrics

A pipeline cannot be evaluated by total runtime alone. A fast pipeline that misses bugs is not optimized. Track these metrics together:

| Metric | Meaning | Question to answer |
| --- | --- | --- |
| Time to first feedback | Time from push to the first check result | How early do developers learn about failures? |
| Pipeline duration | Time from pipeline start to completion | How long until the final result is ready? |
| Queue time | Time jobs spend waiting for a Runner | Is the bottleneck Runner capacity or the tests? |
| Impacted test coverage | Checks run across affected components | Are changes verified on relevant consumers? |
| Full-suite pass rate | Pass rate of the full suite on default branch/schedule | Are regressions surfacing only during repo-wide integration? |
| Flaky test rate | Rate of tests alternating between pass and fail under identical conditions | Are results reliable enough to act as a merge gate? |
| CI cost per change | Runner, storage, and test service cost per change | Is the feedback level proportional to the cost? |

The typical goal is lowering time to first feedback and pipeline duration while preserving merge gate reliability. Tracking queue time separately distinguishes slow tests from insufficient Runners. If a job spends 20 minutes waiting for a machine, speeding up test code will not address the root bottleneck.

## 3. Classifying tests by speed and scope

Different test types carry different costs and fault-detection capabilities:

| Check type | Scope | Characteristics | Typical placement |
| --- | --- | --- | --- |
| Format/lint | File or package | Fast; catches style and structural errors | Every MR with relevant files |
| Type/static analysis | Package or workspace | Catches type errors and certain logic bugs | Every MR with relevant files |
| Unit test | Function/module | Fast; isolates dependencies | Every MR affecting the component |
| Component test | Single service or app | Tests component behavior close to runtime | MRs modifying that component |
| Contract test | Producer/consumer boundary | Catches API, schema, or event contract drift | When interfaces or dependencies change |
| Integration test | Multiple components/services | Catches interaction and configuration bugs | Per dependency graph or high-risk change groups |
| End-to-end test | Cross-system user flows | Covers realistic journeys, but slower and more prone to flakiness | Small subset on MR; expanded on default branch/release |
| Full regression | Entire repository | Broad coverage, high cost | Default branch, schedule, and pre-release |

Unit tests should not be treated as a replacement for integration tests. Unit tests verify a service's internal logic but do not prove compatibility with a consumer's schema, message, or API expectations. Conversely, running the entire end-to-end suite on every change usually creates long wait times without proportional value.

## 4. Mapping components and dependencies

To pick the right tests, the repository needs a component map. For each service or package, identify:

- Paths owning source code and tests.
- Internal libraries used by the component.
- Services, APIs, or event contracts provided by the component.
- Consumers depending on those contracts.
- Corresponding build tools and test commands.
- Owning team and release criticality.

Example dependency graph:

~~~mermaid
flowchart TD
    A[libs/contracts] --> B[services/api]
    A --> C[services/billing]
    A --> D[services/web]
    E[libs/auth] --> B
    E --> C
    B --> F[api integration tests]
    C --> G[billing integration tests]
    D --> H[web e2e tests]
~~~

If `libs/contracts` changes, verification must cover all three consumers. If only `services/api` changes without touching shared interfaces, you can prioritize API tests and related contract/integration tests. When the dependency graph is incomplete or impact cannot be determined, choose the safe option of expanding tests instead of skipping them.

A changed file does not always map neatly to one component. Root files like `package-lock.json`, `gradle/libs.versions.toml`, shared Dockerfiles, build scripts, or pipeline templates can impact many packages. Classify these foundational files as broad-impact groups.

## 5. Using `rules:changes` to run jobs by changed files

GitLab CI can use `rules:changes` to create jobs only when specified paths change. This is a simple way to avoid running unrelated tests.

Example job checking the API:

~~~yaml
test_api:
  stage: test
  script:
    - ./services/api/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/auth/**/*
          - libs/contracts/**/*
          - tools/api-test/**/*
    - when: never
~~~

The job is added to merge request pipelines only when changes touch the API, libraries used by the API, or API testing tools. Patterns must reflect actual dependencies; omitting `libs/contracts` could prevent interface changes from triggering API tests.

`rules` are evaluated in order and GitLab uses the first matching rule. In this example, both the pipeline source condition and `changes` must be satisfied in the first rule. `when: never` at the end ensures the job is not created if no prior rule matches.

### Distinguishing merge request pipelines and branch pipelines

For merge request pipelines, `rules:changes` compares the merge request's changes against the target branch. For branch push pipelines, GitLab typically compares against the previous commit. For pipelines not tied to a push event—such as schedules, tags, or manual runs—`rules:changes` can evaluate to true without `compare_to` because there is no default push diff.

Therefore, do not write a generic `changes` rule assuming it behaves identically across every pipeline type. Constrain by `CI_PIPELINE_SOURCE` or set `compare_to` when an explicit baseline is needed.

Example job running unconditionally on the default branch, by changed files in MRs, and comparing feature branches against `main`:

~~~yaml
test_billing:
  stage: test
  script:
    - ./services/billing/scripts/test.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - when: never
~~~

In projects whose default branch is named something other than `main`, update `compare_to` accordingly. The first rule keeps checks running on the default branch; the next handles MRs; the third handles pushes to regular branches. Other pipeline sources do not create this job.

## 6. Limitations of path-based filtering

`rules:changes` is a file-path filter, not a dependency analyzer. It does not automatically know which packages depend on a modified library. The team must maintain relevant path lists or use a dependency analysis tool to compute the check scope.

Cases requiring attention:

- **Shared library changes:** must trigger tests for affected consumers.
- **Build/toolchain changes:** can affect every component even when source files are unchanged.
- **Root config changes:** package manifests, lockfiles, compiler configs, pipeline includes, or base Docker images can have wide impact.
- **Renamed/moved files:** older patterns may no longer match the new paths.
- **Scheduled/tag/manual pipelines:** must specify a clear comparison baseline or proactively run the full suite.
- **Large change scale:** in very large repositories, manual pattern lists become hard to maintain, and GitLab's `changes` evaluation limits must be checked for your version.

Keep a fallback rule or job for foundational changes, unclassified files, or dependency-analysis errors. Never allow an impacted-project selection script to fail silently, return an empty list, and skip all tests.

## 7. Computing impacted components via a dependency graph

When a monorepo has many components, maintaining dozens of `rules:changes` lists easily causes duplication and drift. A scalable approach uses the build system or a dependency graph analysis script.

General workflow:

1. Obtain the list of changed files relative to the merge base or target branch.
2. Map files to their owning packages/services.
3. Find packages that directly and indirectly depend on the modified packages.
4. Expand scope if root configs or build tools changed.
5. Select corresponding lint/test/build commands.
6. If scope cannot be determined reliably, run the full suite or a broader test group.

Example script that prints the list of affected components:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

base_sha="$CI_MERGE_REQUEST_DIFF_BASE_SHA"
if [ -z "$base_sha" ]; then
  echo "Missing merge request base SHA; must fall back to full suite" >&2
  exit 2
fi

git cat-file -e "$CI_MERGE_REQUEST_DIFF_BASE_SHA^{commit}"
git diff --name-only "$CI_MERGE_REQUEST_DIFF_BASE_SHA" "$CI_COMMIT_SHA" > changed-files.txt

./tools/monorepo/affected-components \
  --changed-files changed-files.txt \
  --include-dependents \
  --format json > affected-components.json

test -s affected-components.json
~~~

This illustrates an internal tool interface, not a built-in GitLab command. `affected-components` must read a verified dependency graph and return dependent consumers as well. If the base SHA is missing or output is unexpectedly empty, the job must fail so the pipeline takes the fallback path rather than assuming nothing needs testing.

Build systems often offer similar capabilities, such as Gradle's task graph, Nx affected, Bazel query, or JavaScript workspace tooling. Use the right comparison baseline and make sure the dependency graph captures runtime, build-time, and test-time dependencies.

## 8. Running tests across component and environment matrices

After identifying affected components, the pipeline can run independent combinations using `parallel:matrix`. This checks multiple runtime or database versions without writing repetitive job definitions.

Example:

~~~yaml
test_api_matrix:
  stage: test
  parallel:
    matrix:
      - RUNTIME: ["node20", "node22"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./tools/test-component.sh api "$RUNTIME" "$DATABASE"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
~~~

This matrix creates four jobs: two runtimes times two databases. Each job receives distinct variables so the script selects the matching toolchain and test service.

Do not multiply matrices along every dimension on every MR. With 5 runtimes, 4 databases, and 3 operating systems, a single component would spawn 60 jobs. Pick a representative subset for MRs, and run the full matrix on a schedule or on the default branch.

## 9. Sharding to cut test execution time

A large test suite can be split into parallel shards. In GitLab CI, `parallel` spawns multiple job copies and provides `CI_NODE_INDEX` and `CI_NODE_TOTAL` so scripts know the active shard.

Example:

~~~yaml
api_unit_tests:
  stage: test
  parallel: 4
  script:
    - ./services/api/scripts/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
~~~

`test-shard.sh` must partition tests deterministically, without omissions or excessive duplication. Sharding can be by file, historical runtime, or test ID. If one shard consistently takes longer than others, total pipeline duration is still bounded by the slowest shard.

To balance load, measure individual test durations and redistribute according to runtime history. Ensure each shard outputs its own report, followed by an aggregation job if combined results are needed. Never let shards write concurrently to the same report file on a shared workspace.

## 10. Using `needs` to build a DAG and get faster feedback

By default, stages execute sequentially: jobs in a later stage wait for the prior stage to complete. In a monorepo, this forces unrelated jobs to wait on each other. `needs` lets you declare direct job dependencies and run as a DAG.

Example:

~~~yaml
stages:
  - validate
  - test
  - package

lint_api:
  stage: validate
  script:
    - ./services/api/scripts/lint.sh

lint_web:
  stage: validate
  script:
    - ./services/web/scripts/lint.sh

test_api:
  stage: test
  needs: ["lint_api"]
  script:
    - ./services/api/scripts/test.sh

test_web:
  stage: test
  needs: ["lint_web"]
  script:
    - ./services/web/scripts/test.sh

package_api:
  stage: package
  needs: ["test_api"]
  script:
    - ./services/api/scripts/package.sh
~~~

API tests do not need to wait for web linting; web linting/testing does not need to wait for API. `needs` shortens the critical path when jobs are genuinely independent. If a job needs an artifact from another job, declare appropriate artifact dependencies and confirm the artifact is produced before the consumer runs.

Do not add `needs` just to make a pipeline look more parallel. A faulty DAG can allow packaging/deployment to run before mandatory tests or cause missing artifact errors. Diagram the dependency graph and define merge gates clearly before making changes.

## 11. Splitting pipelines by component with child pipelines

When a monorepo has multiple independent teams, CI configurations can be split into child pipelines by service or domain group. The parent pipeline orchestrates; child pipelines hold component-specific build and test logic.

Example parent pipeline:

~~~yaml
stages:
  - dispatch

api_pipeline:
  stage: dispatch
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: depend
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
    - when: never

web_pipeline:
  stage: dispatch
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: depend
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/web/**/*
          - libs/contracts/**/*
    - when: never
~~~

`strategy: depend` ties the trigger job's status to the child pipeline's outcome. Check how `workflow:rules` and `rules:changes` are structured so the parent neither spawns duplicate child pipelines nor omits components. Child configs must match the parent/child pipeline context and not assume identical `CI_PIPELINE_SOURCE` values.

Child pipelines separate configurations and domain ownership, but do not solve dependency selection automatically. The parent still must know when to trigger consumer child pipelines. If `libs/contracts` changes, the example triggers both API and web; if `billing` also depends on it, billing must be added to the list.

## 12. Selecting test depth by change risk

Not every change carries the same risk. You can classify changes:

| Change type | Recommended MR checks | Additional checks |
| --- | --- | --- |
| Docs edits inside a service | Markdown/link validation if available | No full integration needed unless docs contain executable config |
| Internal service logic edits | Lint, type check, unit and component tests | Related integration on default branch |
| Public API/schema/event edits | Unit, producer/consumer contract, integration tests | Full regression before release |
| Shared library edits | Library tests and all affected consumers | Full suite if dependency graph is incomplete |
| Build tool, lockfile, or pipeline template edits | Validate and build affected components or whole repo | Full suite on default branch |
| Auth, permissions, payment, or sensitive data edits | Broader security and integration tests | Pre-release security/regression gate |

Classification rules must be documented and reviewed alongside code. Never use a docs-only label to skip tests if the change actually affects configuration, generated code, or contracts.

## 13. Keeping the full suite as a safety net

Impact-scoped testing speeds up feedback, but depends on the accuracy of the dependency graph and path mappings. Running the full suite on the default branch, on schedules, and before releases catches bugs that MR filters missed.

Example job running the full suite on the default branch or schedule:

~~~yaml
full_monorepo_regression:
  stage: regression
  script:
    - ./tools/ci/run-full-suite.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

If the project requires the full suite on tag/release pipelines, add an explicit rule for `CI_COMMIT_TAG`. Never assume scheduled runs automatically share the same diff behavior as push pipelines.

Periodic full suites should produce traceable reports, distinguish new regressions from known flaky tests, and link to specific commit SHAs. Whenever a bug surfaces only in the full suite, add targeted tests or refine impact analysis so future occurrences give earlier feedback.

## 14. Measuring coverage and test results

Coverage is a useful signal, though it does not prove all behaviors are tested. Track line/branch coverage alongside test reports, test durations, and skipped tests.

Example job outputting JUnit and Cobertura reports:

~~~yaml
api_tests:
  stage: test
  script:
    - ./services/api/scripts/test-with-coverage.sh
  coverage: '/TOTAL.* ([0-9.]+)%/'
  artifacts:
    when: always
    reports:
      junit: services/api/reports/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: services/api/reports/coverage.xml
    expire_in: 1 week
~~~

This example assumes the script creates both reports at the declared paths and outputs a log line matching the regex. Adjust the coverage regex to match your test tool's actual output format. JUnit reports let GitLab display test results; Cobertura reports display line-level coverage in supported UI views.

With shards, each job should output its own report or use distinct filenames. An aggregation job can later merge reports. Never let multiple shards write concurrently to the same file on a shared workspace.

## 15. Managing flaky tests so they do not slow everyone down

Flaky tests produce inconsistent results and waste developer time on reruns. Avoid relying on broad retries to mask failures.

- Assign owners to flaky tests and track fail/rerun frequencies.
- Separate environment failures, race conditions, test data issues, and application bugs.
- Prioritize fixing root causes rather than raising retry counts.
- Use retries only for classified transient infrastructure errors; monitor retry rates.
- If a test must be quarantined, make its scope visible and set a remediation deadline.
- Keep a stable test set as the merge gate; do not allow critical tests to stay quarantined indefinitely.

Flaky tests in the fast tier hurt productivity heavily because they block every MR. Flaky tests in the full suite also require attention because they can mask real regressions. Track flaky rates per package to prioritize fixes where they hurt most.

## 16. Avoiding duplicate pipelines and unnecessary jobs

Monorepos commonly deal with multiple pipeline sources: push, merge request, schedule, trigger, and tag. `workflow:rules` controls which pipelines are created; job-level `rules` control which jobs appear inside a pipeline.

Creating both a branch pipeline on push and an MR pipeline for the same commit can cause jobs to run twice. Establish a clear strategy: once an MR is open, you might use only MR pipelines for change feedback while keeping default-branch pipelines post-merge and scheduled full suites.

Do not add a broad `when: always` rule to work around missing jobs if it accidentally spawns extra pipelines or jobs for every source. Check `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, and `CI_OPEN_MERGE_REQUESTS` against your project's goals.

## 17. Example consolidated monorepo pipeline

The following example combines fast checks, path-based tests, and a full suite on default branch/schedule:

~~~yaml
stages:
  - validate
  - test
  - integration
  - regression

default:
  interruptible: true

validate_ci:
  stage: validate
  script:
    - ./tools/ci/validate-config.sh
  rules:
    - changes:
        paths:
          - .gitlab-ci.yml
          - .gitlab/ci/**/*
          - tools/ci/**/*
    - when: never

test_api:
  stage: test
  script:
    - ./services/api/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/auth/**/*
          - libs/contracts/**/*
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

test_billing:
  stage: test
  script:
    - ./services/billing/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

integration_contracts:
  stage: integration
  needs: ["test_api", "test_billing"]
  script:
    - ./tools/ci/contract-tests.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

full_regression:
  stage: regression
  script:
    - ./tools/ci/full-regression.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

This illustrative config demonstrates tiering. Here, the integration job runs only on the default branch, where both test jobs are also created by their default-branch rules. If a dependency job might be excluded by rules, use `needs:optional` only when that job is genuinely non-mandatory; for a contract test requiring both API and billing, keep `needs` mandatory so it never runs with missing inputs.

To run integration tests on MRs, align rules and dependencies with component jobs. One approach is having separate integration jobs for API and billing with matching `needs`; another is an always-present orchestrator job receiving the list of impacted components. Never declare mandatory `needs` to a job that rules can exclude.

## 18. Fallback rules when scope cannot be determined

Impact analysis is an optimization. Whenever input data is missing or analysis tools are uncertain, the pipeline must choose the safe path.

Cases where scope should be expanded:

- Merge base or diff base SHA cannot be obtained.
- The dependency graph is missing, unparseable, or out of sync with source code.
- Root files, build plugins, shared CI templates, or dependency lockfiles change.
- Files are moved or ownership changes.
- The impact analysis tool returns an unexpectedly empty list.
- A critical consumer has not yet been added to the dependency map.

You can use a control variable like `RUN_FULL_TESTS=true` emitted by the analysis script, or have the scope-check job return a status triggering the full suite. Never let a parser error turn into "zero components affected".

## 19. Common errors and resolutions

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Shared library changed but consumers were not tested | `rules:changes` lists only the library path or misses consumers | Update the dependency map and add tests for direct/indirect consumers |
| Job runs on schedule even with no new files | `rules:changes` has no default push diff for this pipeline source | Restrict `CI_PIPELINE_SOURCE` or use `compare_to` |
| MR job does not run even after editing files | Wrong path pattern, unmatched source rule, or renamed file | Check diff, globs, and rule order |
| Pipeline fails with `needs` job does not exist | Dependency job was excluded by rules | Use `needs:optional` when appropriate or align job creation rules |
| Full suite is too slow | Running all tests on every MR or lacking parallelism | Split into tiers, select impacted tests, shard, and run full suite at key milestones |
| MR pipeline is fast but regressions reach `main` | Impact analysis misses dependencies or lacks a full suite | Update consumer maps, contract tests, and scheduled/default-branch regressions |
| Matrix spawns too many jobs | Combining too many runtimes/OSes/databases in every pipeline | Use a small matrix on MRs and a broad matrix on schedule/release |
| Shards have unbalanced runtimes | Splitting by file count instead of duration | Use runtime history and rebalance test distribution |
| Coverage report does not display | Wrong format, path, or regex | Verify report files and log output; check Cobertura/JUnit format |
| Flaky tests force repeated MR reruns | Tests depend on timing, data, or shared state | Isolate test data, fix race conditions, and track retries/quarantine |
| Job runs twice for the same change | Both branch and MR pipelines are created | Design `workflow:rules` and classify `CI_PIPELINE_SOURCE` |
| Affected tool returns empty list on error | Parser errors treated as no changes | Fail closed and trigger the full suite/fallback |

## 20. Self-check scenarios

**Scenario 1:** `libs/contracts` is used by API, billing, and web. When a file in this library changes, which tests should run?

**Answer:** Run the library's tests plus tests for API, billing, and web since all three are consumers. If public contracts changed, add contract/integration tests to verify producer and consumer compatibility.

**Scenario 2:** A job with `rules:changes` works properly on push pipelines, but is always added to scheduled pipelines even when no files changed. Why?

**Answer:** Schedules have no default push diff for GitLab to compare, so `rules:changes` may evaluate to true. Constrain `CI_PIPELINE_SOURCE` or set `compare_to` when an explicit comparison baseline is needed.

**Scenario 3:** `integration_contracts` declares `needs` on `test_api` and `test_billing`, but an MR modifies only API so `test_billing` is not created. How should this be handled?

**Answer:** Align conditions so the integration job runs only when required dependencies exist, use `needs:optional` if a dependency can genuinely be absent, or split integration jobs by group. Never bypass mandatory dependencies.

**Scenario 4:** An MR pipeline runs only impacted tests and passes, yet the full suite on the default branch fails. What does this indicate?

**Answer:** The impacted-test filter may be missing a dependency, or the bug only surfaces under broader integration. Add the missing tests/dependency links and keep the full suite on the default branch/schedule as a safety net.

**Scenario 5:** A matrix of 4 runtimes, 3 databases, and 2 operating systems creates how many jobs? Should all of them run on every MR?

**Answer:** It creates 4 × 3 × 2 = 24 jobs per component. Select representative combinations on MRs and run the full matrix on the default branch, on a schedule, or before release if cost permits.

## Conclusion

Balancing feedback speed and test coverage in a monorepo requires tiered testing, understanding the dependency graph, and choosing the right scope per change. `rules:changes` skips unrelated jobs but only compares file paths, so shared libraries, root configs, pipeline types, and fallbacks for uncertain impact analysis must all be handled explicitly. `needs`, child pipelines, parallel matrices, and test sharding shorten the critical path when dependencies are declared accurately. Maintain a full suite on the default branch, on a schedule, or pre-release to catch regressions that fast filters might miss.
