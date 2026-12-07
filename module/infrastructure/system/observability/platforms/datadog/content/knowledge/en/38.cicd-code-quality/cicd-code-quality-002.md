# Collecting Pipelines, Jobs, Stages, and Execution States

A source code check lasting 18 minutes might spend 12 minutes waiting for a runner, 4 minutes running tests, and 2 minutes packaging. Simply recording "CI is slow" does not tell the operations team whether to add runners, fix tests, or improve artifact creation. Similarly, a green pipeline does not prove every job inside actually ran: a job might be conditionally skipped or allowed to fail.

Proper CI data collection builds a cross-referenceable history: which run, for which commit, comprising which tasks, running at what time, and ending with what outcome. In Datadog, this data helps development teams investigate failures and latency before software reaches runtime environments. When needed, teams can move from a job to logs or runner resources instead of guessing from a single aggregate number.

This lesson focuses on CI Pipeline Visibility: identifying pipelines, stages, jobs, and steps, and accurately preserving the status of each execution. Examples use the service name `checkout-api`, repository `shop/checkout-api`, and pipeline `checkout-ci`; these are illustrative data and do not require connecting a specific account.

## 1. Distinguish Pipeline Definitions from Executions

A pipeline definition describes the work to be done: formatting checks, compilation, running tests, building artifacts. An execution is a concrete event arising from that definition, such as the run for commit `a1b2c3d` at 09:00.

For example, the same `checkout-ci` pipeline can appear three times:

| Pipeline | CI Run | Branch | Commit | Hypothetical Result |
| --- | --- | --- | --- | --- |
| `checkout-ci` | 701, attempt 1 | `main` | `a1b2c3d` | Success |
| `checkout-ci` | 702, attempt 1 | `feature/coupon` | `d4e5f6a` | Test failure |
| `checkout-ci` | 702, attempt 2 | `feature/coupon` | `d4e5f6a` | Success |

The pipeline name allows analyzing one type of workflow across multiple days. The run ID and attempt allow opening the exact event to investigate. The commit identifies the version of code being checked. These three elements answer three different questions; do not use one element in place of all three.

If you name the pipeline `checkout-ci-702-attempt-2`, every run becomes a new name and historical comparison becomes harder. Conversely, using only the commit as the run ID prevents distinguishing two runs on the same commit. A sound design in this example keeps `checkout-ci` stable and stores separate identity for each attempt.

Observation data must also be separated from detailed test results. "Job unit-test failed" indicates the location in the pipeline; knowing which test case failed requires test data or corresponding logs. A completed pipeline also does not confirm the application is serving users well; that requires post-deployment signals such as application APM, logs, and metrics.

## 2. View Pipelines as an Execution Tree

Datadog models CI executions as traces; spans represent parts of the workflow. Pipeline is the mandatory root. Stage groups jobs and may not exist in some providers. Job represents work on a node; step represents operations inside a job when supported by the integration. Actual granularity depends on the CI provider. [Datadog Pipeline Data Model](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/).

The example below illustrates a CI system with stages:

```mermaid
flowchart TD
    P["Pipeline: checkout-ci / attempt A"]
    P --> V["Stage: verify"]
    P --> K["Stage: package"]
    V --> L["Job: lint"]
    V --> U["Job: unit-test"]
    U --> S1["Step: install dependencies"]
    U --> S2["Step: run tests"]
    K --> I["Job: build-image"]
```

The diagram is a data relationship tree, not a complete depiction of dependency ordering. In this scenario, `lint` and `unit-test` run in parallel; stage `package` starts after the verification part satisfies CI conditions.

| Level | Questions Investigators Typically Ask | Observation Example |
| --- | --- | --- |
| Pipeline | Did this check complete and how long did it take? | `checkout-ci`, attempt A |
| Stage | Which group of tasks concentrated the time? | `verify`, `package` |
| Job | Which specific task is slow or failing? | `unit-test` on Linux runner |
| Step | Within the job, which operation takes time? | Dependency download or running tests |
| Instrumented command | How long did a critical command actually run? | Specific lint or build command |

Do not invent fake stages just to make the tree look complete. For instance, the GitHub Actions integration maps workflows to pipelines, jobs to jobs, and steps to steps; that model has no separate stage layer. When using multiple providers, note which layers truly exist before comparing span counts. [Setting Up GitHub Actions for CI Visibility](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

## 3. Choose the Right Collection Path

There are two main paths: an integration for a supported CI provider, or sending custom pipelines via API. Choose one path as the primary source for the same execution. Sending an entire pipeline manually while also enabling an integration that produces an equivalent pipeline can make the dataset hard to reconcile if the two sources use different identities.

### 3.1. Example with the GitHub Actions Integration

Per Datadog documentation, the integration collects workflows via a GitHub App. The process involves creating or using an appropriate App, granting `Actions: Read Only` permission, installing the App on the account/organization, and enabling CI Visibility for the account or repositories to monitor. Setup UI may sit under **Software Delivery → CI/CD Optimization** or CI Visibility depending on the interface. [Official GitHub Actions Guide](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

When applying to the illustrative repository, the owner needs to specify clearly:

1. Which Datadog organization will receive data for `shop/checkout-api`.
2. Whether the GitHub App is installed on the right account and has permission to view that repository.
3. Whether CI collection is enabled for the repository or if it was only connected for another GitHub feature.
4. Which sample run will be used to cross-check between the two systems.

The expected output is opening a specific workflow in Datadog and navigating back to the exact URL in GitHub. Seeing the repository name in the integration list does not prove execution data has been received.

Instrumenting an individual command is an extension step when wanting finer detail inside a job. Datadog provides the syntax `datadog-ci trace --name <name> -- <command>` for compatible providers. Command spans help measure command execution separately from job setup or cleanup operations. [Custom Commands in Pipeline Traces](https://docs.datadoghq.com/continuous_integration/pipelines/custom_commands/).

Conceptual example:

```shell
datadog-ci trace --name "lint" -- npm run lint
```

This command runs in a CI environment configured according to the relevant guide, not a mandatory command for the GitHub App integration to receive basic pipelines. Add instrumentation only when there is a question to answer, such as "is linting slow or is installing dependencies slow?", and verify the command span attaches to the right job.

### 3.2. With Custom CI

If a workflow is not covered by a suitable integration, events can be sent via HTTP to `POST /api/v2/ci/pipeline`, using the API endpoint for the right Datadog site and the `DD-API-KEY` header. The schema distinguishes pipeline, stage, job, and step resources; choose the right structure for each level. [Send Pipeline Event API](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

Before writing a sender, build a mapping table between source data and needed observability data. Example:

| Source Data in Hypothetical CI | Meaning to Preserve When Sending |
| --- | --- |
| Workflow name `checkout-ci` | Stable name for grouping history |
| Build 702, attempt 2 | Distinct identity of the attempt |
| Job `unit-test`, variant `jdk=21` | Task name and execution variant |
| Time runner picks up work | Execution start timestamp |
| Time job finishes | Execution end timestamp |
| Job conclusion | Job status per defined mapping rules |
| Repository, branch, commit | Source code context |
| Build URL and job URL | Link back to source for verification |

This table is a mapping design, not JSON that can be sent directly to the API. The actual sender must satisfy required fields and enums in the current schema; a log containing the pipeline name cannot replace those requirements.

## 4. Preserve Correct Identity and Parent-Child Relationships

With the custom API, the pipeline name on stages, jobs, and steps must match the parent pipeline name. Execution IDs must be unique within the same level. Reusing IDs across different runs can cause data to be overwritten or attributes to mix. Full and partial retries require a new pipeline ID; `previous_attempt` links the prior run, while `partial_retry` marks a partial retry. [ID and Retry Rules](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/).

For the `checkout-ci` example, identity can be thought of in three groups:

- **Workflow identity:** repository and pipeline name. This groups runs of the same type.
- **Execution identity:** run ID and attempt. This identifies a single unique event.
- **Component identity:** job/step IDs for the corresponding attempt, plus the relation to the parent pipeline. This reconstructs internal structure.

Suppose CI uses build number `702` for both attempts. If the sender directly uses `702` as the sole identity for both, the failed run and the successful run can get mixed together. In a custom design, the application should assign a separate UUID to each attempt and maintain a lookup table to the source ID for reconciliation. Maintaining this link also allows resending events for the same attempt without accidentally creating a new attempt.

Internal data design example, not an API payload:

```text
Workflow:       shop/checkout-api + checkout-ci
Attempt A:      build=702, attempt=1, execution_uuid=A
  unit-test:    job_execution_uuid=A-unit-test
  lint:         job_execution_uuid=A-lint

Attempt B:      build=702, attempt=2, execution_uuid=B
  unit-test:    job_execution_uuid=B-unit-test
  previous:     A
```

`A`, `B`, and the IDs in the diagram are only readable symbols; when the API requires UUIDs, use properly formatted values. Also distinguish progress updates of a single run from an execution retry: a status update does not create a new attempt, whereas rerunning work is a distinct execution event.

For matrix jobs, such as `jdk=17` and `jdk=21`, two jobs can share the logical name `unit-test` yet are two separate executions. If only the name is stored and the variant is dropped, investigators will not know which configuration failed. Conversely, avoid concatenating every dynamic value into the job name if they can be stored as attributes; a stable logical name helps compare the same task over time.

## 5. Map Statuses Accurately by Meaning

Statuses must be attached to the exact level under evaluation. A successful pipeline, a failed job, and a skipped step can coexist if CI has conditional logic or allows certain errors. The collector must reflect the source conclusion while keeping component data to explain that conclusion.

For custom pipelines, terminal values in the API schema include `success`, `error`, `canceled`, `skipped`, and `blocked`; the schema branch for in-progress runs uses `running`. Do not take a display label like `Failure` and guess the API value is `failed`. Other levels have their own schemas; check the corresponding enums. [API Status Schema](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

The following table interprets how to read scenarios and does not replace official per-integration mapping tables:

| Source Situation | How to Interpret During Investigation | What Not to Infer |
| --- | --- | --- |
| Task completes under success condition | Success at that task level | Every test case or environment was checked |
| Check command returns error and CI marks failure | Executed but failed criteria | Definitely a source code bug; runner or dependencies can also fail |
| User cancels old run on new commit | Run terminated before normal completion | Unexecuted tests all failed |
| Job did not run due to branch condition | Skipped per CI policy | Job ran and succeeded |
| Workflow waits for a manual decision | Identify wait status and associated time per provider | Runner CPU was busy for the entire wait |
| No terminal event in Datadog | Insufficient data to conclude | Definitely succeeded or still running |

### 5.1. Do Not Compute Parent Status by Counting Red Jobs

For example, the team decides to allow job `experimental-lint` to fail without blocking the build. This job detects errors while `unit-test` and `build-image` both succeed. When viewing the green pipeline, read the CI policy to understand why the experimental job error did not fail the pipeline.

If the sender converts the pipeline to error simply because one job is red, Datadog data will diverge from CI's conclusion. If the sender changes that job to success to match the green pipeline, the data loses evidence of the error. The design should preserve per-level results and enough conditional context to explain them, rather than forcing all levels to share the same status.

Another example: job `publish` runs only on `main`. On a pull request, no artifact being published is expected behavior by design. Data acceptance must know beforehand that the job is skipped; treating the absence of an artifact as a pipeline failure creates false alarms.

### 5.2. Collect Running Progress and Terminal Events

The custom API supports `running` events followed by a terminal event for the same pipeline using the same `unique_id`. For running jobs, events share the same `id` and `pipeline_unique_id`; the terminal event provides the end time. Datadog recommends adding fields when updating progress rather than repeatedly modifying old values, because the UI does not always display the latest value. [Sending Custom Pipelines and Running Events](https://docs.datadoghq.com/continuous_integration/pipelines/custom/).

Example timeline designed by the collector:

```text
09:00:00  attempt A starts      → pipeline A: running
09:00:05  unit-test starts      → job under A: running
09:04:12  unit-test finishes    → same job: error, with end timestamp
09:04:20  attempt A finishes    → same pipeline A: error, with end timestamp
09:06:00  rerun work            → attempt B, linked back to A
```

If `running` is reported with ID A but completion is reported with an entirely different ID, observers may see one stuck record and one new record. That is a data-linking bug to fix in the sender, not by turning all running records into success after a fixed timeout.

Not every provider reports progress the same way. For example, GitHub Actions may display queued or waiting pipelines with a Running status in Datadog. Therefore, check timing data and source details to know whether a runner has actually started processing the work. [GitHub Actions Running Pipelines Capabilities](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

## 6. Keep Queue Time, Execution Time, and Total Time Separate

A duration value is only useful when readers know what interval it measures. Before sending or using data, identify the request creation timestamp, runner execution start timestamp, job end timestamp, and approval wait interval if any. When sending directly via API, `start` is when execution begins, excluding time in queue; timestamps use RFC3339. `queue_time` is measured in milliseconds. [API Time Fields](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

Fabricated example to distinguish quantities:

| Event | Timestamp |
| --- | --- |
| CI receives request | 10:00 |
| Runner acquired and pipeline starts | 10:03 |
| Both check jobs start | 10:03 |
| `lint` finishes | 10:05 |
| `unit-test` finishes | 10:09 |
| `build-image` runs after checks | 10:09–10:13 |

From these timestamps:

- The requester waited 13 minutes from 10:00 to 10:13.
- Time before acquiring a runner was 3 minutes.
- Pipeline execution time in the example was 10 minutes.
- Total duration of the three jobs was 2 + 6 + 4 = 12 minutes because the first two jobs ran in parallel.

Thus, total job duration exceeding pipeline duration is not proof of bad data. An error would be clearer if the same job had an end timestamp before its start timestamp, or a retry was assigned the start time of the first attempt. Check clocks, time zones, units, and execution relationships before computing aggregate metrics.

Nor can you deduce exact runner cost from 12 total job minutes. Runner types, provisioned resources, provider-billed time, and jobs outside the dataset are missing. At this collection stage, prioritize preserving accurate events and timestamps; cost models can be built later on explainable data.

## 7. Collect Retries While Preserving Failure History

A run that fails and then passes on retry is useful information: the team has both a satisfactory final outcome and evidence that the workflow is unstable. Saving only the latest result per commit erases intermediate failures and makes it hard to distinguish real improvements from repeated retries.

Explicitly describe the type of run being handled:

| Case | What the Collection Design Must Express |
| --- | --- |
| Normal run | One execution with its own components and time span |
| Full rerun | A new attempt, keeping a link to the prior attempt |
| Partial rerun | Distinguish rerun jobs from jobs that did not rerun |
| Progress update | Still the same execution, adding status before completion |

For example, attempt A consists of `lint`, `unit-test`, and `build-image`. `unit-test` fails so `build-image` does not run. The user requests rerunning only the failed portion, creating attempt B. Record B must let readers recognize that `lint` did not rerun, rather than showing a copy of the old job and implying the whole workflow was rechecked.

When reconciling data, record the business question before aggregating:

- To know how many times users triggered pipelines, define what counts as an initial request.
- To know how much CI work had to run, retries still consume work and must remain visible.
- To know the first-attempt pass rate, you cannot use only the final status after retries.

Three perspectives can produce different numbers without contradiction. They become hard to explain when input data mixes attempts, lacks links, or overwrites old records. Therefore, at the collection stage, keep the data clear enough for dashboard builders to choose the right denominator later.

## 8. Design an Observable Data Ingestion Path

With built-in integrations, teams need to monitor access permissions, enabled repositories, and integration error notifications. With custom senders, add observability for the event-sending path itself. A job finishing and Datadog receiving an event are two separate milestones; a network issue between them should not be misinterpreted as a CI job failure.

A custom collection architecture can be designed as follows:

```mermaid
flowchart LR
    A["Status source in CI"] --> B["Event mapper"]
    B --> C["Buffer for sending when needed"]
    C --> D["CI Visibility API"]
    D --> E["Verify execution in Datadog"]
    A --> F["URL and conclusion in CI"]
    F -. "reconcile" .-> E
```

This is a design option for custom systems, not a statement that Datadog provides the queue shown in the diagram. When buffering is needed, the team must determine which component owns it, how long data persists, and API ingestion limits. Do not let old events sit indefinitely assuming they can be backfilled at any time.

### 8.1. Keep Task Conclusion Independent of Delivery Result

An operational record for the sender might store the following information, with internal field names chosen by the team:

```text
execution_key: build-702-attempt-1
component: unit-test
ci_result: error
collection_result: retry_pending
last_http_status: 503
source_url: URL of the job in CI
```

This record indicates that the CI task failed and data transfer is also incomplete. It is not a CI Visibility payload. When HTTP succeeds on retry, the sender updates the delivery result; `unit-test` remains an error per the CI source.

Conversely, if tests succeed but telemetry delivery fails, the sender should leave evidence of missing collection. Whether to fail the pipeline on collection errors is a policy the team must define explicitly. Avoid accidentally overwriting a task's exit code with the exit code of a subsequent upload command, because readers will not know whether the pipeline reflects code quality or an observability failure.

### 8.2. Watch Out for Cancellations, Timeouts, and Lost Runners

A step to "send results at the end of the job" only gets to run while that environment is still alive. A runner killed abruptly can prevent both the task and the final upload step from finishing. The design should rely on a source capable of confirming conclusions, such as events from the CI orchestrator, or a subsequent reconciliation mechanism against the source status.

If data is only available on the runner, note that limitation in the collection criteria. Do not fill in `success` when no error was reported, nor fill in `error` solely because the sender lost connection. "Missing conclusion" is a data issue to investigate separately.

With integrations supporting running pipelines, provider status events may be missed and a finished execution can remain shown as running. When this occurs, check the CI source and event pipeline before concluding the pipeline is hung. [Running Pipelines Limitations and Troubleshooting](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

### 8.3. Choose Attributes Based on Investigation Needs

Keep a set of explainable attributes: owning team, repository, pipeline, Git branch or tag, commit, runner type, task variant, and source URL. Dynamic values like execution ID serve traceability; there is no need to turn every ID into a grouping label on dashboards.

Do not dump all CI environment variables into tags or parameters. Choose values meaningful to investigation questions, such as JDK version or runner pool. Tokens, access keys, and secrets are not analysis context. Across multiple repositories, a shared convention for team names and runner types helps teams compare data without guessing spelling variations.

Logs, runner metrics, and test details are complementary data layers. Seeing a pipeline does not prove those layers are being collected. When expanding, define the question to answer, source scope, and how to link back to the same job; then verify received data instead of turning on all sources at once.

## 9. Verify a Run in Datadog

A good verification starts with a known run in the CI system. Record the repository, branch, commit, ID/attempt, URL, and a time range wide enough to cover that run. These values help find the exact event and avoid using another run with the same name to conclude the integration works.

### 9.1. Look in the Right Screen and Level

CI Visibility Explorer provides Pipeline, Stage, Job, Step, and Command levels. You can select a level, filter by attributes, and open an execution to view its trace. Graphs also depend on the selected level; the number of jobs is not the number of pipelines. [CI Visibility Explorer](https://docs.datadoghq.com/continuous_integration/explorer/).

Verification workflow for `checkout-ci`:

1. Select the right Datadog organization and time range of the sample run.
2. Open CI executions, select the Pipeline level, and filter by provider, repository, or pipeline name present in the data.
3. Cross-check ID/attempt, commit, and source URL before reading results.
4. Open details and inspect the actual jobs and stages supported by the provider.
5. Compare statuses, chronological order, and parallel intervals with the CI page.
6. If inspecting jobs independently, switch to the Job level and confirm filters remain properly scoped.

Using built-in facets in the UI helps identify actual attribute names instead of guessing field names. Datadog does not require creating a facet for every searchable attribute; facets primarily make filtering and analysis more convenient. [Pipeline Execution Facets](https://docs.datadoghq.com/continuous_integration/explorer/facets/).

### 9.2. Distinguish the Pipeline List from the Execution List

The CI Pipeline List page displays aggregate statistics on the repository's default branch along with the latest run result in that scope; pipelines without Git info may also appear. Therefore, a run on a feature branch must be searched in the executions list with appropriate filters. Not seeing it on the summary list is insufficient to conclude data is lost. [Search and Manage Pipelines](https://docs.datadoghq.com/continuous_integration/search/).

For example, a learner runs `feature/coupon`, opens the overview page, and only sees `main` activity. The next action is checking Executions with the right time and branch, not immediately reissuing keys or resending all data.

### 9.3. Close by Reconciling Components

A sample run is only considered properly observed when the verifier can explain the expected components. In an example with stages, `verify` must contain the corresponding verification jobs. For GitHub Actions, having no stages fits the model, whereas a missing executed job requires investigation.

Do not check only total row counts. Two jobs merged under one ID could still yield an approximately plausible number. Better evidence includes the right URL, correct identities, each job variant having its own execution, and timestamps matching the story in CI.

## 10. Exercise: Reconcile Different Outcomes

In a practice repository you control, pick a small pipeline with a check task and a packaging task. Use the appropriate integration or a sender designed to the API; do not run both ways to create the same pipeline without defining source identification.

Prepare an expected table beforehand. Scenarios to run in practice scope, with intentional failure or cancellation and without publishing artifacts to production environments:

| Scenario | Source Data to Record | What to Verify in Datadog |
| --- | --- | --- |
| Successful run | ID, timestamps, and URL | Pipeline and expected jobs, matching results and times |
| One check fails | Failing job and pipeline conclusion | Preserve error at job level, see parent conclusion per CI policy |
| One job conditionally skipped | Branch or dependency condition | Distinguish skipped from successful execution; check provider representation |
| Cancel a run | Who or what canceled it, cancel timestamp | Do not turn unexecuted parts into test errors |
| Rerun failed portion | Original attempt and new attempt | Do not mix timestamps, IDs, or results between the two attempts |
| Two matrix variants | Configuration and ID of each job | Locate the specific variant when one variant fails |

For each scenario, save a short reconciliation record in your practice notes:

```text
CI source:           URL, ID, and attempt
Code context:        repository, branch/tag, commit
Expected components: which jobs ran, which jobs skipped
Source outcome:      pipeline conclusion and jobs to investigate
Datadog observation: execution found, relationships, timing, outcome
Discrepancy:         none / description of unexplained differences
```

Large data volume is not needed to validate the initial model. A small set with known outcomes reveals broken relationships or wrong statuses more clearly than thousands of records checked only via aggregate charts. Once basic cases match, expand to more repositories and variants.

Exercise results should allow someone else to open the exact run from the Datadog record, locate the right job, and explain why the pipeline got that outcome. A chart screenshot with data but lacking source IDs is insufficient for this.

## 11. Troubleshoot Discrepancies by Layer

When data does not match, narrow down from search scope to source and mapper. Avoid changing access permissions, pipeline names, IDs, and timestamps simultaneously, because it becomes hard to tell which change fixed the issue.

| Symptom | First Check | Next Investigation Step |
| --- | --- | --- |
| Run not visible | Organization, time range, branch, and search level | Is the integration enabled for the right repository; did the source actually create an execution? |
| Pipeline exists but jobs are missing | Did the job actually run; what levels does the provider support? | ID relationships, parent/child pipeline names, and component events |
| Two attempts look like one | Attempt identities in the source | Is the mapper reusing IDs across different executions? |
| Unusually long duration | Compare milestones in CI | Is queue time added to execution time, units mismatched, or two attempts merged? |
| Green pipeline with a red job | Error tolerance policy and CI conclusion | Is data kept accurately per level or re-aggregated by the sender? |
| Datadog still shows Running after CI finishes | Source conclusion and final event | Send failure, missing event, or terminal ID mismatching progress ID |
| Two pipelines shown for the same attempt | URL, ID, and collection source | Are two paths creating data or mapping identities differently? |
| No job logs | Log source and separate collection config | Check log-to-execution linking after confirming logs were received |

One detail Datadog highlights in troubleshooting docs is that inconsistent pipeline names between parent and components can prevent stages/jobs from appearing in the summary table. A provider that does not support running pipelines may also deliver component data before the parent execution finishes. [Troubleshooting Missing Pipelines, Stages, and Jobs](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

After finding the root cause, use a run with a known outcome to confirm the mapping or configuration fix. If an unexplained discrepancy remains, document that case in the collection scope rather than using dashboards to hide the gap.

## 12. Completion Criteria for Collection Setup

A collection path can be handed over once the team has verified the following within the chosen provider and pipeline scope:

- Pipeline names are stable; each execution and attempt has a distinguishable identity.
- Repository, Git branch or tag, commit, and source URL are sufficient for reconciliation.
- Pipeline relationships to stages, jobs, and steps match actual structure and integration support level.
- Success, failure, canceled, and skipped statuses are interpreted per the source; missing data is not auto-converted into outcomes.
- Run timestamps, wait times, and parallel tasks are explainable.
- Retries preserve history and do not duplicate old tasks as new work.
- An owner is assigned to the configuration and a way exists to detect collection path failures.

From this data, teams can build CI latency dashboards, investigate unstable jobs, or link to logs and runner resources. The value of subsequent steps depends on initial runs having been recorded with their own accurate identities, timestamps, and conclusions.
