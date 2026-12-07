# CI/CD Optimization and Its Relationship with CI Visibility and Test Optimization

A slow pipeline can be caused by a shortage of runners, downloading dependencies, a job on the critical path, or a few repeatedly executed tests. A red pipeline can likewise be caused by code checkout, environment errors, build failures, or test failures. You need to look at the right data layer before choosing how to optimize.

This lesson belongs to the **CI/CD and Code Quality** chapter, explaining the role of Datadog CI/CD Optimization, its relationship with CI Visibility and Test Optimization, and how to connect data for investigation. The pipelines, repositories, durations, and tests below are all fabricated for the lab. This lesson does not connect accounts, edit workflows, run tests, or enable test skipping on real systems.

## 1. CI/CD Optimization Is a Unified Experience

According to current documentation, CI/CD Optimization unifies the CI Visibility and Test Optimization experiences into a single interface, from pipeline execution down to individual test runs. The core capabilities of both parts remain within this shared experience. [CI/CD Optimization Documentation](https://docs.datadoghq.com/cicd/)

The relationship can be understood by the questions each addresses:

| Part | Primary Perspective | Typical Questions |
|---|---|---|
| CI/CD Optimization | Connects observing and improving CI/CD | Is the feedback issue at the pipeline, job, or test level? |
| CI Visibility | Execution of the pipeline and its components | Which job is failing, queuing, or extending the completion path? |
| Test Optimization | Test results and behavior | Which test is failing, slow, flaky, or eligible for selection? |

This table is how the lesson organizes the mental model. A shared interface does not make all data appear automatically and does not turn all capabilities into a single toggle.

In older documentation or UI, learners may still encounter the names CI Visibility, CI Pipeline Visibility, or Test Optimization. Cross-reference with the capability being configured instead of assuming they are three unrelated systems.

The name "Optimization" also does not mean Datadog rewrites the entire pipeline for you. Many improvements start from evidence, after which the team adjusts how jobs, runners, caches, tests, or processes are organized according to their own policies.

## 2. CI Visibility Observes How Pipelines Execute

CI Visibility brings pipeline results, performance, trends, and reliability into one place. The data can be used in explorers, dashboards, notebooks, and monitors to investigate CI. [Continuous Integration Visibility Documentation](https://docs.datadoghq.com/continuous_integration/)

Example questions at the pipeline layer:

- Which pipeline frequently fails on the main branch?
- Is the runner queue time increasing?
- Is building, testing, or packaging extending feedback time?
- Did a job fail because of an application command or because of the execution environment?
- Does the set of executions after a change have the same configuration as before?

A pipeline execution can be represented as a trace with corresponding stages/jobs. Do not confuse a CI trace with a trace of a user request in production; they describe two different execution processes. [Pipeline Executions and Traces Documentation](https://docs.datadoghq.com/continuous_integration/explorer/#pipeline-executions-details-and-traces)

Fabricated example:

```text
Pipeline: checkout-pr
Execution: RUN-LAB-104
Commit: COMMIT-LAB-A
  ├─ checkout
  ├─ build
  ├─ unit-tests
  ├─ integration-tests
  └─ package
```

The names and IDs here are not real resources. A red `integration-tests` job only tells you that the job layer failed; to know the test case, assertion, and error history, you need data at the test layer or the corresponding evidence source.

Not all providers report the same level of detail. Check the support matrix for logs, queue time, approval wait, steps, or infrastructure correlation before expecting all columns to look the same. [Supported Features by CI Provider Documentation](https://docs.datadoghq.com/continuous_integration/#supported-features)

## 3. Test Optimization Observes the Contents of the Testing Stage

Test Optimization provides a test-level perspective: results, durations, failures, flakiness, and code context. Teams can navigate from a failed pipeline down to the related tests instead of seeing only a red job block. [Getting Started with Test Optimization Documentation](https://docs.datadoghq.com/getting_started/test_optimization/)

Example questions:

- Which test failed in the commit under test?
- Does it only fail on a specific runtime or operating system?
- Did duration increase because of one test or the entire suite?
- Is a retry masking an unstable result?
- Can tests be selected based on change impact under supported conditions?

Test Optimization does not replace a project's test framework with a new framework just because observability is enabled. You need to set up data reporting suited to the language, framework, and environment.

The documentation covers setup by language, JUnit XML, and Bazel for supported cases. Do not assume these reporting methods all have the same level of automation. [Language Setup Documentation](https://docs.datadoghq.com/tests/setup/)

A summary report like "120 passed, 2 failed" is useful for an overview, but may not be enough to link individual tests, configurations, or retry attempts. Choose a collection method based on the questions you need to answer, then verify the received data.

## 4. Two Complementary Hierarchies

In the unified explorer, Datadog lets you switch between pipelines and tests data. Pipeline levels include Pipeline, Stage, Job, Step, and Command; test levels include Session, Module, Suite, and Test. [Unified Explorer Documentation](https://docs.datadoghq.com/cicd/#unified-explorer)

Conceptual diagram:

```mermaid
flowchart LR
    R["Repository + commit"] --> P["Pipeline execution"]
    P --> J["Test job"]
    J --> S["Test session"]
    S --> M["Module"]
    M --> U["Suite"]
    U --> T["Test run / configuration"]
    J --> L["Job logs / runner context"]
    T --> E["Assertion / error / test history"]
```

The diagram illustrates what we want to link when sufficient data is available. It does not mandate that every framework has identical modules/suites or that every job always corresponds to exactly one session.

One pipeline can run multiple test sessions across matrices, shards, or different jobs. One commit can also trigger multiple pipelines and multiple retries. Therefore, the commit SHA is important context, but not a unique identifier for every execution.

Keep both the aggregate and detailed views clear:

| View Level | Suitable for Asking | What to Avoid |
|---|---|---|
| Pipeline | Completion time, status, and trends | Calling every failure a test failure |
| Job | Which part of the flow is slow or failing | Summing parallel job durations as actual wait time |
| Session/suite | Testing phase and duration distribution | Inferring that every test has run |
| Test run | Per-run results, configuration, and errors | Merging retries or different runtimes into a single result |

Choose the right level before counting or comparing. A chart mixing pipeline-level and job-level events can inflate execution counts without any additional pipelines having run.

## 5. Metadata Is the Condition for Connecting the Two Perspectives

For an investigation to move from pipeline to test, the sources must carry consistent context. Do not rely solely on matching display names.

A lab data contract:

```text
Repository: checkout-lab
Commit: COMMIT-LAB-A
Branch: feature/example
CI provider: provider selected in the lab environment
Pipeline execution: RUN-LAB-104
Job: integration-tests / shard-2
Test service or test group: checkout-integration
Configuration: runtime, OS, and dimensions to distinguish
Result and timestamp: matching the exact execution
```

This is a descriptive template, not an API schema or mandatory tag names. Use the actual fields supported by the integration and instrumentation.

Situations prone to mislinking:

- A report contains a different SHA from the checkout actually tested.
- A rerun keeps the commit but changes the run ID or configuration.
- Multiple repositories share a job named `test`.
- A matrix runs the same tests across multiple runtimes.
- Shard or test service naming changes between runs.
- Test data is uploaded late or partially missing.

In Test Optimization, different configurations are tracked separately; a test across multiple runtimes should not be treated as a single run. [Test Configurations Documentation](https://docs.datadoghq.com/tests/#default-configurations)

Inspect one known execution and one known test before trusting repository-wide charts. If the data does not connect properly on a small sample, broad summaries can lead the team to wrong decisions.

## 6. Pipeline and Test Setup Are Two Parts to Verify

The unified setup flow guides from connecting a CI provider to setting up test suites, yet each part still needs proper configuration. [Continuous Setup Flow Documentation](https://docs.datadoghq.com/cicd/#continuous-setup-flow)

Example reading and preparation roadmap:

1. Select a pilot repository and pipeline with clear ownership.
2. Identify the CI provider, runners, and test language/framework.
3. Choose the corresponding pipeline integration.
4. Choose the test reporting method based on supported capabilities.
5. Verify metadata and the link between an execution and its tests.
6. Only after a reliable baseline is established, evaluate features that alter execution behavior.

You do not need to start with every repository or turn on every automation. A well-scoped pilot helps spot missing data and evaluate impact before scaling out.

Test Optimization can work with CI providers outside CI Visibility's pipeline integration list; test support is not strictly limited by the exact same provider list. [Test Optimization Setup Documentation](https://docs.datadoghq.com/getting_started/test_optimization/#set-up-a-test-service)

Also, do not assume the Agent must be installed in every scenario or that only an agentless path exists. Data reporting methods and support levels depend on language, integration, and environment; check the corresponding documentation. [Test Optimization Reporting Capabilities Documentation](https://docs.datadoghq.com/tests/#supported-features)

This lesson focuses on product relationships and how to read data. Real setup requires following current provider/framework guides and appropriate permissions, rather than copying a single generic command for all CI systems.

## 7. Pipeline Optimization Requires Looking at the Critical Path

Reducing one job's duration does not always reduce pipeline completion time by the same amount. Jobs can run in parallel and depend on each other.

Datadog can identify the critical path and job exclusive time to help select where to improve. Related facets used at the job level include `@ci.on_critical_path` and `@ci.critical_path.exclusive_time`. [Identify CI Jobs on the Critical Path Documentation](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/)

Fabricated example, assuming no queue, retry, or approval wait:

```mermaid
flowchart LR
    C["Checkout: 4 min"] --> A["Tests A: 10 min"]
    C --> B["Tests B: 7 min"]
    A --> P["Package: 3 min"]
    B --> P
```

Completion time is:

```text
4 + max(10, 7) + 3 = 17 min
```

Total job duration is 4 + 10 + 7 + 3 = 24 job-minutes. The two numbers answer two different questions.

If Tests A is reduced from 10 to 6 minutes, the pipeline becomes:

```text
4 + max(6, 7) + 3 = 14 min
```

Job A decreased by 4 minutes, but the pipeline only decreased by 3 minutes because B became the longer branch. If only B were reduced from 7 to 3 in the initial configuration, the pipeline would remain 17 minutes.

Adding 5 minutes of queue wait before the first job starts will lengthen feedback time in the example, even if commands do not change. Therefore, distinguish resource wait time, execution time, and approval wait time when data is available.

Do not equate 24 job-minutes with 24 CPU-minutes or a billing figure. Different jobs have different runner types, resources, and billing rules.

## 8. A Slow Test Job Does Not Automatically Mean Slow Test Cases

A test job may include environment setup, downloading dependencies, compiling, starting services, running tests, and uploading results. Looking solely at job duration does not separate these parts.

Lab example:

| Component | Fabricated Duration |
|---|---:|
| Environment preparation | 3 min |
| Dependency download | 4 min |
| Test execution | 5 min |
| Report collection/upload | 1 min |
| Sequential job total | 13 min |

If test execution is reduced by 20%, the execution part drops by 1 minute. The whole job in the example becomes 12 minutes, not a 20% reduction of 13 minutes.

CI Visibility helps locate the job and pipeline segment; Test Optimization helps drill into test runs. You need appropriate sources to know whether the 7 minutes of setup/dependency download can be improved via caching or environment changes.

A very slow test might also run on a branch that does not determine feedback time. Conversely, several moderately slow tests running repeatedly on the critical path may be worth prioritizing.

State the goal clearly: reducing wall time, reducing total work, reducing runner wait, or reducing failure investigation time. The same change does not necessarily improve all four.

## 9. Distinguish Failure, Flakiness, and Post-Retry Results

A test failing in one run is not enough to call it flaky. You need to examine run history and conditions to determine whether the result is unstable.

In this lesson:

- **Observed failure:** a specific run did not pass.
- **Flakiness to investigate:** unstable pass/fail results when code and test conditions are considered equivalent.
- **Retry:** rerunning; it generates additional evidence but does not fix the root cause by itself.
- **Final pass:** the final result according to an aggregation method, which does not fully reflect prior attempts.

These definitions aid analysis and do not replace the classification algorithms of individual Datadog features or frameworks.

Fabricated example of 100 initial executions:

```text
90 executions pass on the first attempt.
10 executions require handling after the first failure.
7 out of 10 pass after retry.
3 remain failed.

First-attempt pass rate: 90/100 = 90%.
Final pass rate: 97/100 = 97%.
```

If you only report 97%, the team may overlook the time and work spent on seven retries. If you only report the first failure without analysis, you may also miss the difference between a product bug and a test environment error.

Datadog provides Flaky Management to track and handle unstable tests. Quarantine keeps the test running without failures breaking the CI status; Disabled skips running the test. The two states have different impacts on the collected evidence. [Flaky Management Documentation](https://docs.datadoghq.com/tests/flaky_management/)

Quarantining or disabling can reduce blocked pipelines, but does not prove the code is correct. Require an owner, a reason, and review conditions; avoid letting a workaround turn into long-term loss of test coverage.

Capabilities such as Early Flake Detection, Auto Test Retries, or Failed Test Replay depend on support and configuration. Do not assume every report upload method has the same features. [Test Optimization Feature Matrix Documentation](https://docs.datadoghq.com/tests/#supported-features)

## 10. Test Impact Analysis Is a Test Selection Capability

Test Impact Analysis uses coverage information and code changes to select relevant tests, skipping those evaluated as unaffected. Its former name was Intelligent Test Runner, so some tags or documentation still contain `itr`. [Test Impact Analysis Documentation](https://docs.datadoghq.com/tests/test_impact_analysis/)

This is a capability in the test optimization layer; enabling the CI/CD Optimization UI does not automatically skip tests. Setup and compatibility evaluation per project are required.

Distinguish three activities:

| Activity | Meaning |
|---|---|
| Collecting test results | Knowing what ran and the outcomes |
| Impact-based test selection | Changing the set of tests to execute |
| Fixing failing tests or code | Changing the root cause of failure |

A skipped test is not a passed test. In reporting, keep clear counts of what ran, what was skipped by which mechanism, and where data is missing.

The documentation notes out-of-the-box limitations with changes to dependencies, compiler options, external services, and data files. Mechanisms exist for tracked files, unskippable tests, or running the full suite in appropriate cases; design according to the project. [Out-of-the-Box Configuration Limitations Documentation](https://docs.datadoghq.com/tests/test_impact_analysis/#out-of-the-box-configuration-limitations)

Lab example: a test depending on a data file or external service may need a rule to always run or track related changes. Do not make the highest skip rate the sole objective if doing so loses critical signal.

A pilot should compare duration, number of executed tests, bugs detected, scope of changes, and full-run policies. Do not conclude "no bugs escaped" merely from a few faster executions.

## 11. Investigating in the Explorer: From Overview to the Right Execution

Datadog CI/CD Overview provides a high-level view, while the explorer supports drilling down into pipelines and tests. You can switch data layers and filter by investigation scope. [CI/CD Optimization Documentation](https://docs.datadoghq.com/cicd/)

Recommended sequence for the lab:

1. Select the repository, branch, time range, and pipeline experiencing issues.
2. Inspect a known execution, verifying the commit and trigger type.
3. Locate the queue, failing job, or branch extending the completion path.
4. If it is in a test job, look up the related session/suite/test data.
5. Compare errors, durations, configurations, and attempts.
6. Return to the pipeline to see how much time or failure the test findings explain.
7. Record what is confirmed, hypotheses, and actions to verify.

Do not start by lumping all repositories and branches together. A release pipeline with approvals differs from a PR pipeline; a scheduled run has different load than a small commit; a Windows runner can differ from a Linux runner.

The CI Visibility Explorer has facets for status, provider, pipeline, queue time, partial retry, and many execution attributes. Select available fields to scope the investigation; do not assume a single universal schema across all sources. [CI Visibility Explorer Documentation](https://docs.datadoghq.com/continuous_integration/explorer/)

Not seeing related tests may be due to missing instrumentation, reports not arriving yet, mismatched metadata, wrong filters, or viewing permissions. It does not prove the job did not run tests.

## 12. Set a Baseline by Question and Denominator

To know whether an optimization works, the team needs a clear baseline. A faster execution might simply be a smaller commit, a warm cache, or a different runner.

Lab baseline template:

| Metric Group | Question |
|---|---|
| Feedback time | How long does a change take to get the needed CI result? |
| Duration distribution | How do the median and slow tail change within the same execution type? |
| Reliability | How many executions complete as passed, failed, or canceled by definition? |
| Retry | How many runs require reruns and how much extra work is added? |
| Test health | Which tests are slow, failing, or unstable in which configuration? |
| Data coverage | How many expected executions/tests have associated data? |
| Resources | How do total runner work and concurrency demand change? |

This table is a measurement design, not a claim that every metric exists under the exact same name in the product.

Specify clearly:

```text
Target: checkout-lab PR pipeline
Comparison period: two windows with sufficient samples per lab plan
Trigger type / branch / runner: kept equivalent or clearly grouped
Counting unit: initial pipeline execution, attempt, job, or test run
Handling of retry/canceled/skipped: explicitly stated
Change composition and cache conditions: recorded
Newly enabled automation: yes/no, scope, and timing
```

A lower mean can hide a growing slow tail or a dataset missing failed executions. Inspect the distribution alongside sample size and missing data.

If a pipeline appears greener after optimization due to quarantine, explicitly state that policy change. Do not compare as if the same pass/fail criteria remained unchanged.

## 13. Read CI Costs and Datadog Costs Separately

Developer wait time, total runner time, telemetry volume, and product billing are different quantities. A change can reduce wall time by increasing parallelism while increasing total resource usage.

Example: splitting a 12-minute job into three shards does not guarantee a 4-minute wall time. Repeated setup, unbalanced shards, or runner queue wait may arise. Measure rather than inferring from the shard count.

CI/CD Optimization billing documentation specifies how committers and test spans are counted. Retries generated by certain Test Optimization features are handled differently from framework retries; skipped tests also have source-specific rules. Do not infer a bill from a single "number of tests" figure. [CI/CD Optimization Billing Documentation](https://docs.datadoghq.com/account_management/billing/ci_visibility/)

When evaluating, keep separate:

- Feedback time and blocked work.
- Runner resources and CI provider concurrency limits.
- Collected pipeline, test, and log data.
- Actual usage and terms of the product in use.

Do not treat a time-savings percentage from an example as a guarantee of proportional cost savings. Check your organization's usage, billing permissions, and applicable terms before concluding financial impact.

Targeted collection helps balance investigability with cost and sensitive information. Choose pilot repositories, required fields, and needed logs; avoid uploading secrets or user data from test fixtures into CI logs.

## 14. Distinguish Related Capabilities in Software Delivery

CI/CD Optimization sits within a broader software delivery context. To choose the right data and setup, distinguish the following goals:

| Capability | Primary Goal in This Context |
|---|---|
| CI Visibility | Observing pipeline execution and execution segments |
| Test Optimization | Observing and improving the code testing process |
| Continuous Testing | Running Datadog Synthetic tests within appropriate CI/CD flows |
| CD Visibility | Observing deployments |
| Code Security | Analyzing security/quality issues in code, dependencies, or configurations as set up |
| APM/Logs/Infrastructure | Observing applications and infrastructure running in corresponding environments |

Continuous Testing can reuse Synthetic tests and run them on demand in pipelines. That goal differs from sending telemetry from existing pipelines and test frameworks to Datadog. [Continuous Testing and CI/CD Documentation](https://docs.datadoghq.com/continuous_testing/cicd_integrations/)

CD Visibility focuses on deployments and requires corresponding configuration; current documentation lists the product in Preview with limited access for participating organizations. Do not assume every organization with CI/CD Optimization has full deployment data. [Continuous Delivery Visibility Documentation](https://docs.datadoghq.com/continuous_delivery/)

Code Security includes capabilities such as Static Code Analysis and Software Composition Analysis. A fast pipeline or passing unit tests do not prove code is free of the security/quality issues targeted by other checks. [Code Security Documentation](https://docs.datadoghq.com/security/code_security/)

Do not use the term "CI/CD" to assume every type of gate, scan, deployment correlation, or rollback exists automatically. Identify the question, relevant capability, data to collect, and configured behavior.

A release flow can use multiple capabilities simultaneously. What matters is knowing which result comes from where and which organizational rules govern release decisions.

## 15. Pilot Roadmap: Observe First, Make Targeted Changes

A fabricated pilot for the `checkout-lab` repository can be divided into four steps.

### 15.1. Define the Question and Scope

```text
Goal:
Reduce PR feedback time while preserving necessary test signal.

Scope:
One repository, one PR pipeline type, selected runtimes.

Initial question:
Is time lost in queuing, job preparation, test execution, or retries?

Owners:
Platform point of contact for pipeline; code/test owners for test behavior.
```

Defining the goal prevents starting with a preset solution like "add more shards" or "skip more tests" before knowing the bottleneck.

### 15.2. Verify the Data

Pick a known successful execution, a failed execution, and a retry case. Check the pipeline tree, metadata, test data, status, and timestamps.

If a source lacks data, document the unobserved portion before analyzing trends. Do not fill in 0 duration or 0 failures in place of unsuccessful ingestion.

### 15.3. Choose an Improvement with a Hypothesis

Example:

```text
Observation:
The Tests A job frequently sits on the completion path; preparation takes significant time.

Hypothesis:
Improving caching for the preparation phase may reduce feedback time.

Proposed change:
Test within the pilot scope while keeping defined comparison conditions.

Evidence to inspect:
Preparation time, pipeline wall time, cache behavior, failures, and total work.
```

If the bottleneck is in queuing, a test selection feature may address only a small part of the goal. If the bottleneck is unstable tests, evaluate failure mechanisms alongside retry/quarantine policies.

### 15.4. Evaluate and Decide on Expansion

Compare against the baseline and the risk level accepted by the team. Record both improvements and aspects that stayed the same or worsened.

The decision may be to expand, adjust, or halt the change. You do not have to prove every feature fits the repository for a pilot to be considered valuable.

A pilot report should show how far the data reached, other factors that changed at the same time, and what remains inconclusive.

## 16. Comprehensive Scenario: A Slow Pipeline and Blamed Tests

The lab data reuses the pipeline model from the critical path section:

```text
Pre-execution queue: 5 min
Checkout: 4 min
Tests A: 10 min
Tests B: 7 min, parallel with Tests A
Package: 3 min, waiting for both branches

Model execution time: 17 min
Model time from queue to result: 22 min
```

Do not treat model milestones as default definitions for all Datadog duration fields; when reading the product, verify actual measurement semantics.

### 16.1. Pipeline Observation

CI Visibility shows the Tests A branch determines when Package starts. Look inside job A rather than merely concluding "add runners for all jobs".

Suppose the lab source shows:

| Part of Tests A | Duration |
|---|---:|
| Preparation and dependencies | 6 min |
| Running tests | 4 min |
| Sequential total | 10 min |

### 16.2. Test Observation

Test Optimization shows a test `payment_timeout_test` has unstable attempts, yet total test time is currently only 4 minutes of the job. Keep the two issues distinct:

- The unstable test reduces reliability and increases investigation work.
- The 6-minute preparation phase may be a separate candidate for time reduction.

Do not attribute the entire 10 minutes of the job to the flaky test. Nor should you ignore that test simply because it is not the longest part.

### 16.3. Evaluate Improvement Options

Suppose an approved cache change reduces preparation from 6 to 2 minutes, with other parts unchanged. Then A becomes 6 minutes and branch B at 7 minutes determines completion time:

```text
4 + max(6, 7) + 3 = 14 min execution
5 + 14 = 19 min from queue to result in the model
```

This is a model estimate, not an actual result. Measure in a pilot, because cache, load, and concurrency may vary.

On the other hand, fixing the flaky test can reduce reruns and increase reliability even if a retry-free execution is only slightly faster. Report the two improvement values separately.

### 16.4. Make Testable Decisions

Proposed record:

```text
Action 1:
Pilot improving preparation in job A.
Track: preparation time, wall time, failures, and total resources.

Action 2:
Investigate payment_timeout_test by configuration and attempt history.
Track: first-attempt failures, environment/product causes, retry time.

Insufficient basis:
Enabling test selection across all repositories or broad quarantine just to turn pipelines green.
```

Conclusions should rely on evidence from both layers. The unified interface makes switching perspectives convenient; responsibility for interpreting the data still belongs to the team.

## 17. Monitors, Access Control, and Operational Ownership

Once data is reliable, monitors can help detect trends or failures needing human attention. Datadog distinguishes CI Pipeline monitors using CI Visibility and CI Test monitors using Test Optimization. [CI/CD & Test Monitor Documentation](https://docs.datadoghq.com/monitors/types/ci/)

Choose alerts based on the required action. A failure on a feature branch may belong to the PR owner; a prolonged failure on a default-branch pipeline may require the platform contact. Not every test failure needs to page production on-call.

For a planned monitor, record:

- Target and filters.
- Conditions for sufficient data to evaluate.
- Recipients and expected actions.
- How canceled runs, retries, or missing data are handled per the goal.
- When to review usefulness.

Tables or queries should be verified against known data before creating broad notifications. This lesson only describes design; it does not create monitors or send test notifications.

Test data can contain test names, source paths, errors, or fixture data. Test Optimization documentation supports repository-based Data Access Control via Restricted Datasets in Software Delivery. Check appropriate permissions when deploying. [Data Access Control Documentation](https://docs.datadoghq.com/tests/setup/#data-access-control)

Ownership metadata does not prove everyone has permission to view data or edit settings. Clearly define the pipeline owner, test owner, and product configuration administrator.

When a test service is named similarly to a production service, identical names do not prove all correlations are working. Keep repository, commit, test run, environment, and version context clear enough for investigation questions.

## 18. Common Misconceptions

| Misconception | Appropriate Understanding |
|---|---|
| CI/CD Optimization replaces the entire CI provider | It connects observation/improvement experiences; the provider still executes workflows as configured |
| CI Visibility and Test Optimization are automatically identical datasets | Pipelines and tests have different perspectives, collection methods, and granularity |
| Seeing a test job means individual test cases are present | Verify test instrumentation/reporting and metadata |
| Enabling the new UI turns on all automation | Check setup, compatibility, and feature scope |
| Every framework has the same capabilities | Read the support matrix and reporting methods |
| The longest job is always where to reduce pipeline time most | Check critical path, parallelism, dependencies, and exclusive time |
| Total job duration equals developer wait time | Distinguish parallelism, queuing, and start/end timestamps |
| A green pipeline proves tests are stable | Check attempts, retries, and policies affecting status |
| Skipped equals passed | Record what actually ran and the skip mechanism |
| Quarantine means fixed | Track root cause, owner, and reinstatement criteria |
| TIA automatically detects every change outside code | Check limitations and appropriate tracking mechanisms |
| Wall time drops proportionally with billing | Read runner usage, telemetry, and billing rules separately |
| Passing tests prove no quality/security issues exist | Each check type has its own scope and limitations |
| No test events means no tests ran | Check ingestion, filters, metadata, and viewing permissions |

When a metric is hard to explain, go back to the target, counting unit, scope, and source. Do not use a single overall percentage in place of understanding the execution path.

## 19. Exercises and Handover Template

### 19.1. Identify the Right Observation Layer

For each scenario, choose the starting point and additional data needed:

1. A pipeline does not start for 10 minutes, but tests run fast once started.
2. The build job fails before the test runner starts.
3. A test fails on one runtime but passes on another.
4. The final pipeline passes after multiple retries.
5. The pipeline remains slow after reducing the duration of one parallel test branch.
6. Tests are skipped after a dependency-related change.

Answers should explain why the pipeline or test view is chosen, which hypotheses need testing, and what remains unknown—not just name a product.

### 19.2. Design a Pilot on Paper

Use a fabricated repository and write:

```text
Repository / pipeline / trigger type:
Pipeline and test owners:
CI provider / runner:
Language and framework:
Pipeline collection method:
Test reporting method and feature limitations:
Metadata for linking:
One execution and one test for data verification:

Improvement goal:
Baseline, unit, and denominator:
Observed bottleneck or failure:
Proposed change:
Evaluation scope and conditions:
Quality metrics to preserve:
Usage/resources to read:
Outcomes that would trigger stopping or adjusting:
```

This is a descriptive template, not a configuration file to put into CI.

### 19.3. Explain Product Relationships

Learners should state verbally: CI/CD Optimization unifies the experience; CI Visibility explains the pipeline execution path; Test Optimization explains the testing process and appropriate optimization capabilities. Both sources need consistent metadata to support the same investigation.

For the Tests A and Tests B scenario, calculate completion time accurately and distinguish it from total job-minutes. For the retry/skip scenario, explain why the final result alone is insufficient to evaluate signal quality.

### 19.4. Completion Criteria

A good handover lets others know which layer is being observed, how far the data covers, what needs improvement, and how results are verified. It also points out which related capabilities require separate setup rather than inferring from the UI name.

CI/CD Optimization is valuable when it helps teams connect a slow or failing pipeline to the right root cause to investigate and a measurable improvement. Keep the relationships among pipelines, tests, resources, and quality policies clear so you optimize speed while still understanding how trustworthy the results are.
