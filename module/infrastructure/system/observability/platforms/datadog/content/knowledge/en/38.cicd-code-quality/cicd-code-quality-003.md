# Integrating GitHub Actions or Supported CI Platforms

When a pipeline slows down or fails, operators need to know which run was affected, which job had an issue, and where the change started. Opening individual pages of the CI platform can resolve a single investigation; integrating CI with Datadog brings runs into a shared observability context.

This lesson uses GitHub Actions as the main hands-on flow. It then shows how to apply the same verification workflow to GitLab or Jenkins. The goal is to collect pipeline data reconcilable with the CI source, understand permission boundaries, and know which additional observation layers still need configuration.

CI Visibility provides insight into pipeline results, performance, and reliability. Support levels depend on the provider and feature; read the compatibility matrix for your source instead of assuming all platforms have the same granularity. [Continuous Integration Visibility](https://docs.datadoghq.com/continuous_integration/).

## 1. Define What to Observe Before Enabling the Integration

A suitable initial goal:

> For the test repository, locate one successful workflow run and one failed run in Datadog, matching the commit, branch, jobs, and link back to the CI platform.

This goal is more specific than "GitHub is connected". An account appearing in the integration without properly scoped pipelines does not yet meet observation needs.

Create a context table for the integration:

| Component | Learning Example |
| --- | --- |
| Platform | GitHub Actions |
| Account or organization | Permitted test organization |
| Repository | `checkout-ci-lab` |
| Workflow | `Datadog integration smoke` |
| Default branch | Actual repository default branch |
| Test branch | Per team workflow |
| Runner | Permitted runner |
| Datadog organization/site | Target organization and data region |
| Owner | Team managing the repository and pipeline |
| Results to verify | Run, job, status, timestamps, metadata |

The names above are examples, not resources that must be created outside the lesson scope. In practice, choose an existing or permitted repository and runner.

If the repository already has a critical workflow, you can use a known run instead of creating a smoke workflow. What matters is having a clear reference source.

## 2. Distinguish CI/CD Data Layers

A job named `test` failing does not mean Datadog knows which test case failed. A successful pipeline also does not mean artifacts have been deployed to production.

| Data Layer | Questions Answered |
| --- | --- |
| Pipeline/workflow execution | Which run succeeded, failed, or was canceled? |
| Job/step per support level | Which part took time or did not complete? |
| Job logs | What did commands and tools output? |
| Test-level data | Which test suite or test case had what result? |
| Code analysis | What issues did analysis tools find in code? |
| Artifact/deployment | What component was produced and where was it deployed? |
| Runtime telemetry | How are errors or latency behaving in the live service? |

These are operationally distinct layers. One integration may support multiple layers, but enabling one layer does not prove all other layers are configured.

Test Optimization has setup guides by language, JUnit XML, and scenarios like running tests in containers. If detailed test data is needed, follow the setup flow matching the test framework and environment. [Language Setup for Test Optimization](https://docs.datadoghq.com/tests/setup/).

In the initial integration, get pipeline data clear first. Then add test instrumentation, log storage, or code analysis based on concrete questions. Stepping layer by layer helps pinpoint which collection path has an error.

## 3. Understand the GitHub Actions Data Path

Conceptual diagram:

```mermaid
flowchart LR
    R[Repository and workflow] --> E[GitHub Actions run]
    A[Installed GitHub App] --> G[Repository scope and permissions]
    E --> I[CI Integration]
    G --> I
    I --> D[Datadog CI pipeline data]
    D --> X[Reconcile run and jobs]
    X --> S[Link back to GitHub source]
```

The GitHub App and pipeline workflow play different roles. The App is the connection between the two systems according to granted permissions. The workflow is the job configuration executed by GitHub Actions.

Therefore, when data does not appear, check both:

- Did the workflow actually create a run in GitHub?
- Is that repository within the enabled integration scope?

Do not start by adding an ad-hoc upload step to every job before knowing whether the official integration path is working. Two parallel ingestion paths can make tracing harder if you do not understand what data each collects.

## 4. Prepare Permissions and Repository Scope

When installing a GitHub App, GitHub displays requested permissions and lets you choose which repositories the app can access when it requests repository permissions. Installing on an organization depends on organization permissions and policies. [Installing a GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-a-github-app-from-a-third-party).

For a pilot deployment, choosing a narrowly scoped repository helps verify data and permission management before expanding.

Responsibility table:

| Task | Who Must Be Identified |
| --- | --- |
| Configure integration in Datadog | Someone with permissions for integrations and related products |
| Create/install GitHub App | Someone with appropriate permissions on the account or organization |
| Select repositories | Person responsible for installation scope |
| Edit test workflow | Someone permitted to change the repository per workflow policy |
| Trigger workflow | Someone permitted to run workflows per CI policy |
| Read data in Datadog | Team needing data for investigation |

Permission to view Datadog does not mean permission to edit the repository. Conversely, a developer may be able to run workflows without having permission to install an app on the organization.

If the UI requires an organization owner to handle installation, record the exact pending step and repositories needing access. Do not work around it by switching to another repository and claiming the original repository is integrated.

## 5. Set Up GitHub Actions in Datadog

According to the official flow:

1. Open the GitHub integration tile in Datadog.
2. Choose to create a GitHub App or use an appropriate existing app.
3. Select the account/organization and required features.
4. Grant `Actions: Read Only`, finish creating and installing the app on GitHub.
5. Go to Software Delivery → CI/CD Optimization → Add a Pipeline Provider → GitHub.
6. Select Enable Account, enabling CI Visibility for the selected account or repositories.

Older interfaces use the name CI Visibility. [GitHub Actions Setup](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

Once complete, record a brief configuration profile:

```text
Datadog organization/site:
GitHub account/organization:
GitHub App installation:
Selected repositories:
Time enabled:
Owner / team:
Verification goal:
```

Do not record private keys, tokens, or secrets in this profile.

Two items to confirm independently:

| In GitHub | In Datadog |
| --- | --- |
| App installed on right account and repositories | CI Visibility enabled for right account/repositories |
| Permissions reflect chosen configuration | Viewing the right organization/site |
| Workflow has runs to reconcile | Time window contains that run |

"App installed" and "repository enabled for observation" are two parts of the process. Checking each part helps isolate errors faster than tearing down and reinstalling the whole integration.

## 6. Keep Credentials Where They Are Used

In this lab, you do not need to create a custom API call step to Datadog just to make a workflow look instrumented. The flow above uses the GitHub App for pipeline integration.

If adding an upload tool, test instrumentation, or another platform, identify the specific credentials of that tool. Do not copy authentication configs from one provider to another.

Distinguish the types of values:

| Value | Role |
| --- | --- |
| GitHub App permissions | Integration permissions to access GitHub resources |
| GitHub App installation scope | Repositories the installation is allowed to use |
| Job's `GITHUB_TOKEN` | Permissions of the job when interacting with GitHub |
| Datadog API key if a specific flow needs it | Authentication for sending data per tool and config |
| Datadog site | Target data region |
| Metadata such as branch/commit | Context to identify the run |

Changing `permissions` in workflow YAML adjusts the workflow token's permissions, not the permissions of the installed GitHub App. When investigating permission errors, identify the right layer before editing.

Do not print secrets with shell commands to "check if the variable was received". Check presence and auth errors using tool diagnostics, keeping secrets in the proper secret store.

## 7. Create a Small Test Workflow with Predictable Outcomes

If a dedicated workflow is needed in a learning repository, the example below creates two jobs and lets the second job fail intentionally:

```yaml
name: Datadog integration smoke

on:
  workflow_dispatch:
    inputs:
      simulate_failure:
        description: "Create an intentional failure for integration validation"
        required: true
        type: boolean
        default: false

permissions: {}

jobs:
  prepare:
    name: Prepare integration sample
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Write a sample marker
        shell: bash
        run: |
          printf '%s\n' 'CI integration sample started'

  verify:
    name: Verify integration sample
    needs: prepare
    runs-on: ubuntu-latest
    timeout-minutes: 5
    env:
      SIMULATE_FAILURE: ${{ inputs.simulate_failure }}
    steps:
      - name: Produce the selected result
        shell: bash
        run: |
          if [ "$SIMULATE_FAILURE" = "true" ]; then
            printf '%s\n' 'Intentional integration sample failure' >&2
            exit 1
          fi
          printf '%s\n' 'Integration sample completed successfully'
```

This workflow does not check out code, build the app, or deploy. Its outcome solely serves to verify the pipeline observation flow.

Place it in `.github/workflows/` per the repository's change management process. For `workflow_dispatch`, the workflow file must exist on the default branch to accept manual triggers. `inputs` supports booleans; `needs` defines dependencies between jobs, and `permissions` adjusts `GITHUB_TOKEN` permissions. [GitHub Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

In the example, `permissions: {}` fits because no step calls the GitHub API or checks out code. For real workflows, grant the permissions the pipeline actually needs; do not apply this setting mechanically to every workflow.

If organization policy disallows `ubuntu-latest`, use a team-permitted runner and compatible shell. Record the actual runner in practice results to avoid unknowingly comparing performance across different machine types.

## 8. Run Successfully Then Reconcile from Source

Run the workflow with `simulate_failure=false`. In GitHub, record:

```text
Repository:
Workflow name:
Run URL:
Run ID:
Run attempt if applicable:
Branch/ref:
Commit SHA:
Final status:
Start/end time:
Per-job results:
```

Then open Datadog in the right time window and find the corresponding execution. Use repository, workflow, and commit to narrow down. Pick actual fields/facets available in the UI rather than guessing query paths.

A reconciliation table:

| Item | Value in GitHub | Value in Datadog | Result |
| --- | --- | --- | --- |
| Repository | Per source run | Per execution | Match/mismatch |
| Workflow | Sample name | Corresponding pipeline | Match/mismatch |
| Commit | Specific SHA | Git metadata | Match/missing |
| Branch/ref | Per source | Corresponding metadata | Match/missing |
| Outcome | Success | Per collected data | Explain if different |
| Jobs | Prepare, Verify | Observed execution parts | Check against support scope |
| Source link | Run URL | CI provider link | Opens exact run |

Do not conclude the integration is correct simply because a pipeline with the same name exists. Two repositories can share a workflow name; one workflow can have multiple runs on the same day.

## 9. Use the Right Page to Find the Run

Pipeline List displays statistics by default branch. The execution list and branch/time range filters are used to find specific runs; the execution view provides a flame graph or span list and a link back to the CI provider. [Search and Manage CI Pipelines](https://docs.datadoghq.com/continuous_integration/search/).

Therefore, if a test on a feature branch does not appear in the summary list, first search executions using the appropriate branch and time range. Do not use a summary page with a different scope to conclude ingestion is broken.

When the execution is found:

1. Reconcile metadata with the source run.
2. Inspect the job structure.
3. Read timing and status for each part.
4. Open the provider link to confirm the exact object.
5. Note which parts lack data yet.

The goal is proving the link between the two systems works. Pipeline trend analysis requires more runs and suitable comparison samples, done once this step is clear.

## 10. Create an Intentional Failure to Verify Status

Run the sample workflow with `simulate_failure=true` in the test repository. Expected outcome:

```text
Prepare integration sample: success.
Verify integration sample: failed at step Produce the selected result.
Workflow: failed per sample configuration.
```

In Datadog, verify this execution is distinct from the successful run, has the right commit/ref, and links back to the GitHub source.

A record note:

> Test run with intentional failure reconciled against the exact execution in Datadog. Verify job failed at the expected location. Test case coverage or log storage not yet evaluated.

This check confirms failure status is observed. It does not prove Datadog understands the root cause of failures in every real job.

Do not add `continue-on-error` or a command that always exits `0` just to make the test pipeline look green. Those changes can make status semantics differ from what the check expects.

If a real workflow has custom error handling, record whether a step error causes the job/pipeline to fail. Log errors and pipeline status may differ by design.

## 11. Distinguish New Runs, Reruns, and Partial Reruns

After a failure, a new run or rerun may be triggered per provider capabilities. When reconciling, do not use only commit SHA as a unique identifier.

The same commit can have:

- Different workflows.
- Multiple runs of the same workflow.
- Multiple attempts.
- A subset of jobs rerun.
- Different queue times and environmental conditions.

Record template:

```text
Commit: an identified SHA
Workflow: Datadog integration smoke
Source run: specific URL
Attempt or execution: actual value if shown by provider
Rerun scope: full or partial per selected action
Final outcome: per the run/attempt under review
```

Do not merge a successful job from a later attempt with the timing of a prior attempt and call it a single run.

If data represents retries differently from expectations, use the source link and metadata to explain before altering the integration. Failure-rate analysis rules must clearly define the counting unit: initial run, all attempts, or final outcome of a build intent.

## 12. Read Pipeline Timing by Operational Question

Once data matches the right run, you can ask why duration increased. Distinguish:

| Time Component | Question |
| --- | --- |
| Resource wait | Were runners available or did tasks queue? |
| Job execution | Did commands or tools run slower? |
| Manual condition wait | Was the workflow waiting on a human decision? |
| Inter-job dependencies | Which job kept downstream parts from starting? |
| Retries | Did time increase due to reruns or one slow run? |

The provider and integration determine which components are provided. Do not automatically label a gap on a chart "slow CPU" when it may be wait time.

An example inference:

```text
Baseline:
Workflow completes in about 8 minutes.
Test job runs about 5 minutes.

After change:
Workflow completes in about 18 minutes.
Test job still runs about 5 minutes.
Wait interval before jobs start increased noticeably.
```

This data favors a hypothesis about runner provisioning or scheduling capacity. It does not support editing test code solely to reduce execution time.

Conversely, if wait time is stable while a test job jumps from 5 to 14 minutes, examine that job's workload, cache, dependencies, and resources.

Compare runs of the same kind: matching branch, trigger, runner, matrix, and configuration. A nightly full build is not a direct baseline for a pull request running a trimmed test subset.

## 13. Add Logs Based on Investigation Needs

If Logs Storage is enabled for the provider, related logs can be viewed in the Logs tab of the pipeline execution. [Pipeline Logs](https://docs.datadoghq.com/continuous_integration/search/).

For GitHub Actions, enable Logs Storage in CI/CD Repository settings for the needed scope; logs are stored in Log Management and billed separately. [GitHub Actions Logs Storage](https://docs.datadoghq.com/continuous_integration/pipelines/github/#logs-storage).

Before expanding log collection, answer:

- What failure types need logs for investigation?
- Which repositories and jobs have high observation value?
- Is there sensitive content or large payloads in output?
- Which team needs to read the logs?
- Are retention and storage appropriate for the needs?

With the sample workflow, the string `Intentional integration sample failure` is an identifier created by the lesson. If log storage is configured, it can be used to verify the right job log. If not yet enabled, opening logs in the provider still helps verify results; do not call the absence of a log tab a failure of the entire pipeline integration.

Distinguish two outcomes:

```text
Pipeline status and metadata have been collected.
Job logs have been stored and linked.
```

One outcome can be achieved while the other is not yet set up.

Do not copy entire failure logs into a freeform tag or field as a substitute for log storage. That makes data hard to manage and can place inappropriate content where it does not belong.

## 14. Add Runner Infrastructure Info When Needed

If the question is "is the runner short on resources?", pipeline data needs to be linked to the right infrastructure. For GitHub Actions, docs explain using the Agent on the job host and configuring correlation appropriate to the runner type. [Infrastructure Correlation](https://docs.datadoghq.com/continuous_integration/pipelines/github/#correlate-infrastructure-metrics-to-jobs).

Do not look at data from a machine running the Agent elsewhere and assume it belongs to the runner executing the job.

The Agent can collect system metric groups such as CPU, memory, disk, and network depending on the platform. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

When cross-referencing, you need:

| Information | Why Needed |
| --- | --- |
| Job and execution window | Keep the exact time window |
| Runner or host identity | Avoid attaching the wrong machine |
| Runner type | Distinguish team-managed infrastructure from other environments |
| Concurrent workload | One host may run multiple tasks |
| Relevant CPU/memory/I/O | Test resource hypotheses |
| Container limits if any | Free host capacity does not guarantee container capacity |

A CPU spike during a slow job is a signal to check, not proof that CPU is the sole cause. Cache misses, dependency changes, or runner type changes can also play a role.

If a job is very short or lacks infrastructure correlation, note that the source is insufficient to conclude. The smoke workflow above primarily checks ingestion and metadata; it is not a runner benchmark.

## 15. Keep Metadata Consistent to Link with Services

Pipeline data becomes more valuable when searchable by exact repository, branch, commit, workflow, and owner.

A context model defined by the team:

```text
Repository → where code lives
Workflow → build/test/release process
Run → specific execution
Artifact → produced output
Deployment → applying artifact to an environment
Service/version → actual running component
```

Do not collapse everything into a single `service` tag. One repository can contain multiple services; one pipeline can produce multiple artifacts; one artifact can be deployed multiple times.

In deployment records, you can maintain the link:

```text
Commit SHA → run URL → artifact ID/digest → deployment → runtime version
```

This is a traceability model to build from real data, not an automatic feature guaranteed simply by turning on CI Visibility.

Suppose a successful pipeline produces artifact A, but deployment uses artifact B from an earlier run. Observing pipeline A does not directly explain B's runtime behavior. Cross-check artifacts and deployments before blaming operational bugs on the latest commit.

For environments, distinguish the pipeline running on CI infrastructure from a deployment targeting production. An `env` tag on an integration may be used to distinguish CI instances or collection environments. Do not automatically assume every `env:production` on CI data is proof that code ran in production.

## 16. When Using GitLab Instead of GitHub Actions

For GitLab.com, the integration is configured under Settings → Integrations → Datadog at the project or group level. Fields include Active, Datadog site, API key, and Enable CI Visibility; configuration depends on the GitLab version and scope in use. [GitLab Setup](https://docs.datadoghq.com/continuous_integration/pipelines/gitlab/).

The difference from the lesson's GitHub flow is the configuration path and credentials. Do not look for a GitHub App for a repository hosted on GitLab.

The verification workflow stays the same:

1. Identify the selected project/group.
2. Select the target site and appropriate credentials.
3. Enable the right CI collection features.
4. Save configuration per version documentation.
5. Run a pipeline with a known outcome.
6. Reconcile project, branch, commit, jobs, and source link.
7. Note which data layers are not yet configured.

A comparison table for team rollout:

| Question | Value to Record When Using GitLab |
| --- | --- |
| Scope | Project or group |
| Config source | Where the integration is applied |
| Site | Target Datadog data region |
| Credentials | Mechanism and owner, without recording secrets |
| Reference run | Specific pipeline URL |
| Branch/commit | Per source pipeline |
| Additional features | How far logs, test data, or runner correlation are configured |

Do not assume every project in a group uses the exact same effective configuration. When a project behaves differently, check that project's actual configuration.

If a pipeline variable does not appear in Datadog, check the pipeline type and fields supplied by the provider. Do not turn secrets into custom parameters just to make them easy to search in the explorer.

## 17. When Using Jenkins

Jenkins uses the Datadog Jenkins plugin for CI Visibility in both Agentless and Agent-based modes. The Agent is needed when correlating infrastructure metrics. Choose configuration suited to your controller, workers, and network connectivity. [Jenkins Setup](https://docs.datadoghq.com/continuous_integration/pipelines/jenkins/).

A setup roadmap:

| Step | What to Confirm |
| --- | --- |
| Check compatibility | Jenkins, plugin, and needed features |
| Choose ingestion path | Agentless or via Agent per documentation |
| Configure credentials/site | Belonging to the right Datadog organization |
| Check connectivity | Controller/plugin to destination per architecture |
| Pick test pipeline | Build with clear name and predictable result |
| Reconcile execution | Pipeline, jobs/stages per supported model |
| Expand | Add targeted logs or worker metrics |

Do not merely install the Agent and assume the plugin and CI configuration are complete. Infrastructure Agent collection and pipeline integration are parts that must be verified along the actual ingestion path.

With Jenkins using multiple workers, a pipeline running on worker A does not necessarily reflect the controller's resources. Cross-check which node ran the job before reading CPU or memory.

If one controller serves multiple teams, identify who owns the plugin, credentials, and global configuration. A change meant for one pipeline can affect multiple teams if configuration scope is broad.

Start with a test pipeline or a workflow approved for observation. When shared plugin or controller settings must change, follow that system's operational process.

## 18. Choose Provider Capabilities Based on Needs

You do not need to switch CI platforms just to follow an example in this lesson. Select the provider you use and check these questions:

| Need | Compatibility Question |
| --- | --- |
| Track running runs | Does the provider support running status? |
| View job/step level | What granularity is sent? |
| Read job logs in Datadog | Is Logs Storage available and enabled? |
| Correlate runner metrics | What Agent, hostname, or metadata is needed? |
| Track retries | How are partial retries represented? |
| Search by team | What metadata or tags are supported? |
| View test cases | What instrumentation or report upload is needed? |

The compatibility matrix is the source for selecting a setup path. Verification on real data is the source for confirming setup is effective.

If a provider does not support a capability, record that as a feature limitation instead of trying to tweak queries to make data appear. If the provider supports it but data is missing, then investigate configuration and the collection path.

For custom providers, use the corresponding official guide and schema. Do not manually craft JSON mimicking another provider just because the UI structure looks similar.

## 19. Troubleshoot Missing Data Layer by Layer

Investigate starting closest to the source:

```mermaid
flowchart TD
    A[Run not visible in Datadog] --> B{Source run exists?}
    B -->|No| C[Check triggers and CI configuration]
    B -->|Yes| D{Right account and repository?}
    D -->|No| E[Fix installation or integration scope]
    D -->|Yes| F{Right site and time range?}
    F -->|No| G[Reselect view scope]
    F -->|Yes| H{Viewing right branch and execution?}
    H -->|No| I[Search for specific execution]
    H -->|Yes| J[Check permissions, connectivity, and ingestion status]
```

Verification check table:

| Question | Appropriate Evidence |
| --- | --- |
| Did the workflow run? | Run URL and status at provider |
| Did the run finish? | Timestamp and final outcome |
| Is the repository granted? | Current app/integration scope |
| Is CI enabled for the repository? | Effective configuration in Datadog |
| Viewing the right organization/site? | Selected organization and site |
| Is the query too narrow? | Search by run/commit and widen systematically |
| Is the branch filtered out? | Scope of list/execution view in use |
| Are there send errors? | Logs or connectivity checks of collection mechanism |

Some providers only have full info after pipeline completion; "Pipeline not found" can relate to partially ingested data. For running status, missed events from the provider can also leave status un-updated relative to the source. [CI Visibility Troubleshooting](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

Therefore, confirm status at the provider before concluding "the pipeline is still running" or "the pipeline never existed".

Do not delete and recreate the integration as a first step. Doing so can forfeit the chance to learn whether the error lay in scope, permissions, network, or filters.

## 20. Handle Data That Exists but Differs from Expectations

| Symptom | Investigation Direction |
| --- | --- |
| Workflow exists, feature branch run missing | Summary page, branch filter, and time range |
| Same name but different commit | Viewing wrong run or repository |
| Run succeeded but has error logs | Do commands handle errors or allow continuing? |
| Job skipped | Source workflow dependencies/conditions |
| Execution exists without test cases | Language/framework test-level data setup |
| Status exists without logs | Logs Storage and log ingestion scope |
| Job exists without host metrics | Runner identity and Agent/correlation path |
| Duration differs from source | Comparing queue, wall-clock, execution, or retries? |
| Multiple executions for same commit | Different workflows, runs, or attempts |
| Running in Datadog when source finished | Data freshness and status events |

Not seeing one field does not mean the whole pipeline needs changing. Pick the right data layer and look for the related configuration.

If data fails for one specific job, compare it with a normal job in the same run. Differences can lie in containers, runners, reusable workflows, or how metadata is produced; do not assume the entire repository lost observability.

When reporting an issue to the integration owner, provide a specific source run and a specific execution. "Pipelines aren't showing up" without identifiers usually forces the recipient to start from scratch.

## 21. Name and Tag for Manageability

Workflow names should reflect stable processes. Information that varies per run such as commit or run number should use corresponding metadata instead of packing everything into the workflow name.

Team convention example:

```text
Workflow: Checkout build and test
Job: Unit tests
Job: Integration tests
Job: Package artifact
Owner: Commerce team
Repository: checkout-service
```

If every run changes the workflow name to a random string, trend comparison becomes fragmented.

Data management principles:

- Teams have clear identities and owners.
- Repositories are identified consistently.
- Branches and commits preserve source semantics.
- CI environments are distinguished from deployment targets.
- Grouping dimensions serve operational purposes.
- Sensitive data does not become tags or job names.

Do not turn tokens, customer email addresses, request payloads, or entire error messages into custom tags. Investigation details belong in appropriate sources with matching access controls.

Standardizing does not mean renaming everything currently existing at once. Start with conventions for new integrations and record mappings for existing data.

## 22. Control Costs and Collection Scope

Expanding from one repository to an entire organization is a data-scope change. Look at both value gained and added data volume.

CI/CD Optimization has its own usage/billing model; current docs describe committers based on Git author email and monthly counting rules, along with rules for test spans. Cross-check the billing page and your organization's contract when scaling. [CI/CD Optimization Billing](https://docs.datadoghq.com/account_management/billing/ci_visibility/).

Do not estimate costs solely from the number of workflow files. Two repositories with the same file count can differ greatly in contributor counts, run frequency, and log volume.

Expansion tracking table:

| Item | What to Record |
| --- | --- |
| New repository | Owner and purpose |
| Run frequency | PR, push, scheduled, or manual |
| Logs | Needed or not, which type, which retention |
| Tests | Collect test-level data or not |
| Runners | Additional infrastructure observation or not |
| Consumers | Which team investigates the data |
| Expected value | Reduce failure triage time, track bottlenecks, or other goal |

If a repository has no data consumer and no clear goal, revisit the need before turning on more collection layers.

For logs, prioritize content supporting CI failures and performance. Do not turn on maximally verbose output for every tool just to have more data; volume and content should match the questions asked.

## 23. Distinguish Observation from Automated CI Actions

An integration for viewing pipelines can coexist with analysis, commenting, retry, or workflow automation features. These capabilities impact the CI workflow differently.

Classification table:

| Behavior | Impact |
| --- | --- |
| View status and metadata | Serves observation |
| Store logs | Adds data and access/retention policies |
| Failure analysis | Adds interpretation requiring verification |
| Write PR comments | Writes content onto the repository |
| Retry jobs | Generates additional execution work |
| Block merge or deployment | Alters release flow |

Do not jump from observation to automated actions simply because the integration is connected.

If you want to use retries or comments, separately check permissions, repository scope, and the specific behavior of that feature. An observation model using read permissions is not automatically a model for write features.

When an analysis tool suggests a cause, cross-check with logs and execution results. Suggestions are helpful to start an investigation, but do not replace verifying the command, dependency, or condition that failed.

In the first lab, simply prove pipeline data is accurate. Automated decisions can be designed later with separate permissions and criteria.

## 24. Handover-Ready Integration Record

A brief record should answer:

```text
Scope:
Provider, account/organization, repository/project, Datadog site.

Mechanism:
GitHub App or integration/plugin per provider.

Permissions and ownership:
Team managing installation, credentials, and configuration.
Do not record secrets.

Verified:
- Successful run: source URL and execution in Datadog.
- Failed run: source URL and execution in Datadog.
- Commit, branch, and jobs reconciled.
- Link back to provider opens exact run.

Not yet configured:
Logs Storage, test-level data, runner correlation, or other features
if outside current scope.

Limitations:
Known provider features, permissions, network, or coverage limits.

Operations:
Recipient owner, how to check when data stops appearing,
and next expansion scope if any.
```

Do not write "End-to-end CI/CD observability completed" if only two pipeline runs have been verified. Accurate scope descriptions help subsequent teams know what still needs setup.

Nor should you use a successful smoke pipeline as evidence of application code quality. The sample workflow runs no product tests; it only validates the observation path.

## 25. Step-by-Step Practice Exercise

Perform on a permitted repository and account.

### Step 1: Choose Provider and Repository

Record organization, site, repository/project, and owner. Confirm the setup doc matches your provider and version.

### Step 2: Configure Integration

With GitHub, finish app installation and CI Visibility scope. With GitLab or Jenkins, follow the corresponding official flow. Record config location, not credentials.

### Step 3: Prepare Reference Runs

Use the sample workflow or an existing pipeline with known results. If using the sample, place the file in the repository per team process and ensure manual triggers work.

### Step 4: Reconcile Success

Run or pick a successful run. Find the exact execution, comparing repository, workflow, commit, branch, jobs, and source link.

### Step 5: Reconcile Failure

Use the sample workflow's intentional failure or a known failed run. Identify the exact failing job and how status is represented.

### Step 6: Test Another Search Case

Find a run on a different branch or inspect another run/attempt on the same commit. Explain why workflow name alone cannot identify runs.

### Step 7: Pick One Additional Observation Layer

If needed and permitted, check logs or runner metrics. If not set up, document prerequisites and do not mark it complete.

### Step 8: Write the Handover Record

Using the template above, state what passed, what remains undone, and how to locate the two runs again. Someone else must be able to open the exact source without asking the practitioner which run it was.

The exercise deliverable is an integration with reconcilable evidence. From that foundation, the team can analyze wait times, recurring failures, and release quality using data with clear identity and scope.
