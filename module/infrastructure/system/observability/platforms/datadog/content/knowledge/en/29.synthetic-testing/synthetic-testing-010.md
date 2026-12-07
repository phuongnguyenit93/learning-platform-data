# Integrating Continuous Testing into CI/CD

A passing build only proves source code passed build-time checks. It does not prove the deployed version can log in, read data, or complete critical journeys from outside the application.

Continuous Testing brings Synthetic tests into the release process. A pipeline deploys a version, waits for environment readiness, runs an appropriate test suite, and uses the outcome to decide whether to proceed. The value of this step lies in binding **the exact version, the exact environment, the exact tests, and the release decision**.

This lesson uses a staging release gate for Catalog, with GitHub Actions and CLI examples adaptable to other CI platforms. Domains, test IDs, timings, and policies in the examples are learning data. Snippets containing placeholders must be updated with details for your authorized environment.

## 1. What does Continuous Testing add to a pipeline?

Datadog allows re-running Synthetic tests on demand via CLI or API inside CI/CD. Results can gate broad rollouts or verify deployments right after rollout. Collecting pipeline metrics via CI Visibility is a separate scope. [Continuous Testing and CI/CD](https://docs.datadoghq.com/continuous_testing/cicd_integrations/).

Three testing layers can coexist:

| Layer | Typical timing | What is verified |
| --- | --- | --- |
| App unit/integration tests | Before or during build | Logic, components, and contracts inside test environments |
| Continuous Testing with Synthetic tests | Once a runnable environment exists | Endpoints or journeys of the newly deployed version |
| Scheduled Synthetic Monitoring | While the environment operates | Ongoing availability from selected locations |

You do not need to make every Synthetic test block every commit. A small, focused, explainable suite usually fits a release gate better than a long, unstable set of journeys.

A release model:

```mermaid
flowchart TD
    B["Build and check code"]
    D["Deploy candidate or staging"]
    R["Wait for readiness"]
    V["Verify exact version"]
    T["Run mandatory Synthetic tests"]
    E{"Sufficient passing results?"}
    P["Allow next release step"]
    H["Halt and classify failure"]
    A["Save batch URL and reports"]

    B --> D --> R --> V --> T --> E
    E -->|"Yes"| P
    E -->|"No or unknown"| H
    T --> A
    H --> A
```

This diagram describes a policy. The CLI or action running tests does not create your organization's deployment workflow, rollbacks, or approval rights. The pipeline must connect those steps with explicit dependencies.

## 2. Define the release gate contract

In this example, the Catalog team wants to protect two conditions:

1. Staging's version endpoint returns the exact commit just deployed.
2. The fixture-product lookup journey renders the right result.

Short design plan:

```text
Environment:        staging
Base URL:           https://staging.shop.example.com
Candidate version:  full commit SHA of the deployed artifact
Mandatory tests:    version API + browser catalog lookup
Execution venues:   properly configured locations
Passing outcome:    all mandatory tests yield valid passing results
Unknown outcome:    halt gate, investigate execution infrastructure
Evidence:           batch URL, JUnit, commit, and deployment identity
Owners:             Catalog team and CI platform team
```

A release gate must be able to answer:

| Question | Example evidence |
| --- | --- |
| Which artifact was tested? | Commit/build ID and image digest from deploy step |
| Where was it tested? | Base URL, environment, locations |
| What was tested? | Test IDs, test names, blocking rules |
| Are results fresh? | Batch ID, execution timestamp, CI run/attempt |
| Did tests actually run? | Selected test count, skipped, missing, per-run outcomes |
| Who acts on failure? | App owner, test owner, and runbook |

A job named "E2E passed" does not replace this evidence. In particular, a job succeeding while selecting zero tests proves nothing about the journey.

## 3. Select tests around release goals

### 3.1. Pick few tests that protect critical paths

A suggested tiering:

| Suite | Role in pipeline | Examples |
| --- | --- | --- |
| Mandatory smoke | Blocks next step on failure | Exact version, login, read fixture product |
| Extended regression | Runs after smoke or on matching changes | Multiple browsers, broader business flows |
| Experimental observation | Collects evidence while tests stabilize | New journeys or flakiness investigations |
| Operational schedule | Ongoing environment monitoring | Checks across regions and real user paths |

A fast content check can be high value: verifying SKU, status, and currency catches failures a `/health` endpoint returning `200` misses.

Mandatory tests need stable data, owners, and reasonable runtimes. Do not put a test relying on random data into a gate and then handle it by having the pipeline ignore all failures.

### 3.2. Public IDs, test files, and search queries

Selection can use explicit ID lists, config files, or queries. Whichever you choose, know the expected result set.

| Selection method | Fits when | What to manage |
| --- | --- | --- |
| Specific Public IDs | Gate has a small critical test set | Deleted IDs, replaced tests, or access permission changes |
| Test files in repository | Want list and overrides reviewed with code | Accurate file paths, configs, avoiding stale overrides |
| Search query/tags | Want test sets managed via metadata | Missing/wrong tags, selection shifting unexpectedly |

Learning query example:

```text
tag:"gate:release" tag:"service:catalog-api" tag:"env:staging"
```

Build and test queries against your org's test inventory before putting them into CI. For critical gates, record selected IDs or verify against the mandatory list.

Never select "all tests in the org" simply because the CLI supports search. That can make pipelines run other services' tests, add load, waste time, and emit unrelated results.

### 3.3. Test count does not always equal result count

A single test can run across multiple locations or devices. Thus, `passed-count` of results does not necessarily equal the count of public IDs.

Never write a condition like "two passing results is enough" when one test alone can yield two results across two locations. Protect the **full mandatory test set and each test's execution configuration**.

In the example, the two-test list is managed explicitly, both carry blocking rules, and old results are never reused for the gate. If selecting by tags, add matching scope verification.

## 4. Verify the exact version and environment

### 4.1. Readiness and version are two separate conditions

Suppose the pipeline just deployed commit `A`, while a load balancer still serves version `B`. A health endpoint returning `200` can pass readiness while business checks run against the old build.

Version endpoint design for the sample exercise:

```json
{
  "service": "catalog-api",
  "version": "<ARTIFACT_COMMIT_SHA>",
  "environment": "staging"
}
```

The API test must check proper status and confirm the version field equals `EXPECTED_VERSION` passed by the pipeline. You can use a JSONPath assertion on `$.version` against `{{EXPECTED_VERSION}}` as supported by the feature's config.

Do not merely check whether the body contains a SHA string anywhere. An error message or non-serving metadata could also contain that string.

Readiness serves a different purpose: confirming the environment is ready to begin testing. Waiting for readiness with bounded retries separates normal startup time from business errors.

### 4.2. Source the version from the deployed artifact

In real pipelines, `EXPECTED_VERSION` should come from metadata of the succeeded artifact/deployment. Never automatically grab the branch's latest commit at runtime and assume that is the deployed artifact.

Distinguish:

```text
Workflow or repository commit
Commit used to build the artifact
Artifact/image actually deployed
Version returned by the endpoint
```

These often match in simple flows, yet diverge during reruns, promoting older artifacts, monorepos, or cross-pipeline deployments.

With multi-replica rollouts, a single version request succeeding does not prove every replica serves that version. When that matters for release decisions, combine rollout evidence with routing-aware checks rather than stretching a single endpoint beyond its scope.

### 4.3. Changing start URL does not change every request

A browser test starting on staging can still load JavaScript or call production APIs if the app hard-codes URLs. A multistep test can likewise keep absolute URLs in later steps.

Therefore, when parameterizing:

- Check starting URLs.
- Check API requests in subsequent steps.
- Check redirects, SSO, and UI assets.
- Confirm data and credentials belong to the right environment.

If the goal is testing a staging artifact whose backend still calls production, document it explicitly as a mixed check. Never report the outcome as an isolated full-staging validation.

### 4.4. Keep the candidate stable while the gate runs

A shared staging environment can be overwritten mid-run by another pipeline:

```text
Pipeline A deploys commit A
Pipeline A starts tests
Pipeline B deploys commit B to the same URL
Pipeline A receives results from the altered environment
```

You can mitigate this with per-deployment preview environments, deploy locks, or appropriate serialization. Version assertions catch part of this scenario, yet environment lifecycle management still must be designed.

Never tear down a preview the instant the trigger call completes. The environment must remain up throughout test execution and result collection.

## 5. Credentials, permissions, and execution venues

### 5.1. Prepare CI permissions

The GitHub Actions example uses an API key and application key stored in CI environment secrets. The CI identity needs permission to read tests/results and trigger tests appropriately. Datadog's CI trigger endpoint requires `synthetics_write`; per-test access rights must also be verified. [Trigger tests from CI/CD pipelines](https://docs.datadoghq.com/api/latest/synthetics/trigger-tests-from-cicd-pipelines/).

Separate three credential groups:

| Credential | Purpose |
| --- | --- |
| Datadog API/application keys | CLI/action communicating with Datadog |
| App test accounts | Journeys logging in or calling APIs |
| Deployment credentials | Provisioning environments, deploying, or rolling back |

Never use an application admin account merely because a test needs to log in. Test accounts should have just enough rights for the chosen journey with managed data.

If your organization uses short-lived auth or federation supported by your tool versions, follow those corresponding guides. Examples below retain API/application keys to keep the basic flow clear; do not assume every integration accepts the same token type.

### 5.2. Untrusted code and secrets

GitHub does not pass secrets to workflows from forks by default; an unset secret can resolve to an empty string. Design where the gate runs with credentials and pass secrets through appropriate inputs/envs. [Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

Never work around fork PRs lacking secrets by letting untrusted code run arbitrarily with deployment environment credentials.

A sensible flow can be:

```text
Untrusted PR:
  code checks and steps needing no sensitive secrets

Once in an authorized context:
  deploy test environment
  run Continuous Testing using managed CI identity
```

Document this boundary clearly in workflows and environment policies. Choosing events, branches, and permissions is part of the integration, not just adding an action.

### 5.3. The CI runner is not necessarily where test requests originate

With managed locations, the CI runner triggers and waits for results; Datadog workers actually execute requests/journeys. Thus, `curl` succeeding from the runner does not prove managed locations can reach staging.

Choose the execution path:

| Target environment | Approach |
| --- | --- |
| Controlled public staging | Reachable managed locations |
| Long-lived private-network staging | Private locations with proper routing and permissions |
| Local app or short-lived CI preview | Testing tunnel if suitable for test type and environment |

The testing tunnel opens a short-lived connection to the client environment; it supports HTTP and browser tests and adjusts execution location by account region. DNS/requests through the tunnel can even reach the client machine's `localhost`. [Testing with proxies, firewalls, or VPNs](https://docs.datadoghq.com/continuous_testing/environments/proxy_firewall_vpn/).

`localhost` must be understood relative to the relevant process's network namespace. Apps running in another container from the client may need port mapping or exact service names; not every `localhost:3000` in CI points to the target app.

When using tunnels or private locations, verify secondary targets like SSO, APIs, and UI assets. Keep the runner/client and environment alive long enough for the batch to finish.

## 6. Prepare two tests in Datadog

The example assumes two tests exist:

### Test 1: Version confirmation API

```text
Name:        Catalog - candidate version
Type:        HTTP test
Path:        /api/version
Conditions:  right status, valid JSON,
             right service, version = EXPECTED_VERSION
CI rule:     blocking
```

This test verifies which version is being hit; it does not replace all business checks.

### Test 2: Browser lookup of fixture product

```text
Name:        Catalog - lookup synthetic fixture
Path:        /catalog
Journey:     interact with search -> select fixture SKU -> read result
Conditions:  exact SKU, state, and displayed details
Data:        staging-dedicated fixture
CI rule:     blocking
```

The journey should end with business-state assertions. Do not end at "clicked search" or "page has an element."

Before using them as a gate, verify each test passes against the right environment and fails on intentional negative controls—for example, returning a wrong version or wrong SKU. A clean CLI integration with overly broad assertions still produces a weak gate.

Tests writing data need per-CI-run namespaces or fixtures to avoid collisions. If cleanup exists, design it to still run when middle steps fail. Prefer read-only paths for smoke checks when they protect the goal sufficiently.

## 7. Shared configuration files for the action and CLI

The files below are examples to place in the **application repository when applying this lesson**. They do not require changing this documentation module's structure.

### 7.1. General policy in `datadog-ci.json`

```json
{
  "batchTimeout": 600000,
  "failOnCriticalErrors": true,
  "failOnMissingTests": true,
  "failOnTimeout": true,
  "selectiveRerun": false,
  "defaultTestOverrides": {
    "executionRule": "blocking"
  }
}
```

This example sets a ten-minute batch budget. Never commit keys into checked-in files; site and credentials pass through CI.

Three failure options must be chosen intentionally: critical errors cover auth/rate-limit/infrastructure errors; missing tests cover unselectable or missing tests; timeout covers batches not finishing within budget. `blocking`, `non_blocking`, and `skipped` govern how test failures impact batches. [Continuous Testing configuration](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/).

In the sample gate, all three missing-evidence scenarios are rejected. This does not assert the app is buggy; it asserts the pipeline lacks sufficient results to release under the chosen policy.

### 7.2. Test list in `tests/release-gate.synthetics.json`

```json
{
  "tests": [
    {
      "id": "<VERSION_TEST_PUBLIC_ID>",
      "testOverrides": {
        "startUrl": "{{BASE_URL}}/api/version",
        "executionRule": "blocking"
      }
    },
    {
      "id": "<CATALOG_BROWSER_TEST_PUBLIC_ID>",
      "testOverrides": {
        "startUrl": "{{BASE_URL}}/catalog",
        "executionRule": "blocking"
      }
    }
  ]
}
```

Replace both placeholders with real IDs of prepared tests. This file selects and overrides existing tests in Datadog; it does not contain full journey definitions.

Do not set a static `variables.BASE_URL` per test and expect CI variables to override it. Test Config takes precedence over Global Config, env, and CLI for relevant overrides. When a value fails to update as expected, check all configuration layers. [Test files and precedence](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/#test-files).

In this example, the test file declares URLs using variables and blocking rules; variable values are supplied by CI.

### 7.3. Values CI must supply

```text
DD_API_KEY        Datadog secret
DD_APP_KEY        Datadog secret
DD_SITE           Organization's Datadog site
BASE_URL          Confirmed staging/candidate address
EXPECTED_VERSION  Commit of the deployed artifact
```

For the CLI, the site variable used by the tool is `DATADOG_SITE`. For GitHub Actions, the example passes it via the `datadog-site` input. The `DD_SITE` variable in the workflow below is a team-chosen config variable managing the site in GitHub.

Keep the difference clear between CI variable names and tool input names. A familiar-looking variable name does not mean every SDK/CLI reads it automatically.

## 8. Sample GitHub Actions workflow

The workflow below runs on `workflow_dispatch` to practice gating a pre-deployed staging environment. The triggerer enters the deployed artifact's SHA. In real deployment pipelines, take this value from deployment outputs instead of manual input.

Prerequisites:

- Environment `staging` with appropriate access policies.
- Secrets `DD_API_KEY`, `DD_APP_KEY`.
- Variable `DD_SITE` holding the right site.
- Both config files from the previous section.
- Both real tests in Datadog with matching locations and data.

Datadog provides the `DataDog/synthetics-ci-github-action` integration; the example uses `v4.1.1` as documented. In production use, pin versions/SHAs per organizational dependency policy. [Continuous Testing and GitHub Actions](https://docs.datadoghq.com/continuous_testing/cicd_integrations/github_actions/).

```yaml
name: Catalog staging Continuous Testing

on:
  workflow_dispatch:
    inputs:
      expected_commit:
        description: Full commit SHA of the deployed artifact
        required: true
        type: string

permissions:
  contents: read

jobs:
  synthetic_gate:
    name: Catalog Synthetic release gate
    runs-on: ubuntu-latest
    environment: staging
    timeout-minutes: 15

    env:
      BASE_URL: https://staging.shop.example.com

    steps:
      - name: Checkout test configuration
        uses: actions/checkout@v4

      - name: Validate metadata and wait for readiness
        shell: bash
        env:
          EXPECTED_COMMIT: ${{ inputs.expected_commit }}
          DD_SITE: ${{ vars.DD_SITE }}
        run: |
          set -euo pipefail

          if [[ ! "$EXPECTED_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
            echo "expected_commit must be a full lowercase commit SHA"
            exit 1
          fi

          if [[ -z "$DD_SITE" ]]; then
            echo "DD_SITE is required"
            exit 1
          fi

          mkdir -p reports

          curl --fail --silent --show-error \
            --connect-timeout 5 \
            --max-time 10 \
            --retry 6 \
            --retry-all-errors \
            --retry-delay 5 \
            --retry-max-time 90 \
            "$BASE_URL/ready" > /dev/null

      - name: Run required Datadog tests
        id: synthetics
        uses: DataDog/synthetics-ci-github-action@v4.1.1
        with:
          api-key: ${{ secrets.DD_API_KEY }}
          app-key: ${{ secrets.DD_APP_KEY }}
          datadog-site: ${{ vars.DD_SITE }}
          config-path: datadog-ci.json
          files: tests/release-gate.synthetics.json
          batch-timeout: 600000
          fail-on-critical-errors: true
          fail-on-missing-tests: true
          fail-on-timeout: true
          selective-rerun: false
          junit-report: reports/synthetics-junit.xml
          variables: |
            BASE_URL=${{ env.BASE_URL }}
            EXPECTED_VERSION=${{ inputs.expected_commit }}

      - name: Save JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: synthetics-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/synthetics-junit.xml
          if-no-files-found: warn
          retention-days: 7

      - name: Link the Datadog batch
        if: always()
        shell: bash
        env:
          BATCH_URL: ${{ steps.synthetics.outputs.batch-url }}
        run: |
          if [[ -n "$BATCH_URL" ]]; then
            printf 'Datadog CI batch: %s\n' "$BATCH_URL" >> "$GITHUB_STEP_SUMMARY"
          else
            printf '%s\n' 'No Datadog batch URL was returned; inspect the failed step.' >> "$GITHUB_STEP_SUMMARY"
          fi
```

### 8.1. Read the workflow by intent

The readiness step uses bounded retries. It only confirms the endpoint is ready from the runner. Datadog's version API test continues verifying the exact candidate from Synthetic execution venues.

SHA format is validated before passing into action variables. That is this example's metadata contract: artifacts use full lowercase commit SHAs. If your system uses another identifier, adapt the rule to that contract.

The action does not set `continue-on-error: true`. Failures in the test step must propagate so the job fails.

Report-saving steps use `if: always()` to try gathering evidence when tests fail. Never use that condition to let a promote step run after a failed gate.

The `batch-url` output and inputs for test selection, timeout, and failure policy are published in this version's action contract. [Action definition v4.1.1](https://raw.githubusercontent.com/DataDog/synthetics-ci-github-action/v4.1.1/action.yml).

### 8.2. Why does the upload step allow a missing file?

If the job stops at readiness or the action fails before initializing a batch, no JUnit file may exist. `if-no-files-found: warn` keeps the evidence-gathering step from masking the root error with a secondary upload error.

That does not make the gate pass: the readiness/action failure remains intact. If policy requires a report as mandatory evidence once the action completes, add an explicit check for the artifact/report.

Inputs `path`, `if-no-files-found`, and `retention-days` belong to GitHub's upload artifact action. [Upload Artifact v4](https://raw.githubusercontent.com/actions/upload-artifact/v4/action.yml).

### 8.3. Sample workflow is not yet a deployment step

This workflow checks an existing staging site. To wire it into a real pipeline:

```text
build
  -> deploy candidate
  -> pass deployment URL and candidate version
  -> synthetic_gate
  -> promote or next decision step
```

In GitHub Actions, dependent jobs use `needs` to require earlier jobs to succeed; conditionals can alter that behavior. [Using jobs in a workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-jobs).

A snippet illustrating relationship, not a complete deploy job:

```yaml
promote:
  needs: [deploy_candidate, synthetic_gate]
```

Real deployment logic must pass exact outputs, use exact artifacts, and enforce matching environment policies. Never add a job named "promote" that merely echoes a message and claim the gate is wired into releases.

If using branch protection or rulesets, configure required checks with exact names/contexts and test cases where jobs do not run, are skipped, or are canceled. A misconfigured required check fails to guard the intended release path.

## 9. Use the CLI on GitLab, Jenkins, or other CI platforms

The same contract can be implemented with `datadog-ci synthetics run-tests`. Prepare a compatible CLI and Synthetics plugin alongside a supported Node/runtime version.

The documented setup flow starts from `@datadog/datadog-ci` and installs the Synthetics plugin. [CLI setup](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/#install-the-package).

```bash
npm install --save-dev @datadog/datadog-ci
npx --no-install datadog-ci plugin install synthetics
```

This is initial setup for a learning repo/environment. In operational CI, manage CLI, plugin, and dependency versions via repeatable processes. Never assume pinning the base CLI package automatically pins dynamically fetched components.

Once dependencies are ready, a Bash script can read:

```bash
set -euo pipefail

test -n "$DD_API_KEY"
test -n "$DD_APP_KEY"
test -n "$DATADOG_SITE"
test -n "$BASE_URL"
test -n "$EXPECTED_VERSION"

mkdir -p reports

npx --no-install datadog-ci synthetics run-tests \
  --config datadog-ci.json \
  --files tests/release-gate.synthetics.json \
  --override variables.BASE_URL="$BASE_URL" \
  --override variables.EXPECTED_VERSION="$EXPECTED_VERSION" \
  --jUnitReport reports/synthetics-junit.xml
```

CI injects secrets into the job environment; the script never writes keys into config files or prints them to logs. Before running the script, you still need deploy/readiness and metadata validation steps like the GitHub flow.

Preserve the test command's exit code. Patterns like the following neutralize the gate:

```bash
# Ignores all failures:
datadog-ci synthetics run-tests || true
```

If piping through `tee` to save logs, the shell must preserve the test command's error, such as via `pipefail`. On other shells, use the equivalent mechanism; never copy Bash rules into PowerShell assuming identical exit-code behavior.

Collect artifacts in a post/finally stage of your CI platform, without turning a failure status into success merely because the report saved.

### When calling the API directly

A successful trigger request only proves Datadog accepted the request, not that tests passed. An API client must store the batch ID, poll until final status, and read results before returning an exit code to the pipeline.

The design needs timeouts, API error handling, and rules for missing data. Merely calling trigger and letting deploy continue is asynchronous test triggering, not a release gate.

## 10. Classify results before making release decisions

An internal classification model:

| Logical state | Meaning | Sample policy |
| --- | --- | --- |
| Passed | All mandatory tests have valid fresh passing results | Next step may be considered |
| App/journey failure | Mandatory assertion or behavior failed | Block and investigate candidate |
| Execution failure | Insufficient evidence due to keys, network, workers, infra | Block and investigate testing pipeline |
| Incomplete run | Missing, skipped, or mis-selected test suite | Block and fix config |
| Canceled/timed out | Evaluation incomplete | Do not treat as passed |

Logical states in this table are for designing team policies, not an official Datadog API enum list.

### 10.1. Non-blocking and skipped must be intentional

A test still being calibrated can be set to non-blocking to gather evidence without blocking pipelines. However, do not label it a condition protecting the release.

Skipped means the test did not run. It does not mean passed, nor does it mean the app is safe. Maintain the mandatory test list so items cannot accidentally flip to skipped or non-blocking.

If a test must be temporarily removed from a gate, record owner, reason, expiration date, and alternative observation. Never let an undocumented exception become the permanent default.

### 10.2. Critical errors are not necessarily application bugs

Examples include an application key lacking permissions, rate limits, or connectivity issues to Datadog. The gate stops properly per policy without yet proving the candidate is faulty.

Separate technical outcomes from ownership:

```text
Decision:   hold release due to missing mandatory evidence
Diagnosis:  integration auth failure, not yet a Catalog bug
Owner:      CI credential management team
```

If an organization has a release-exception workflow when testing infrastructure breaks, follow that defined process. Never turn all critical errors into passed automatically just to preserve deploy speed.

### 10.3. Batch timeout does not prove every test stopped

`batchTimeout` is a batch budget. Runs already started may finish executing; it is not a guarantee canceling every active execution. [Synthetics CLI reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/plugin-synthetics/README.md).

Therefore, when pipelines time out or cancel, handle environment and test-data lifecycles intentionally. Never tear down a dependency shared with other jobs simply because one CI job ended.

For dedicated preview environments, set lifetimes and cleanup accommodating active runs, alongside upper limits so resources do not linger forever.

## 11. Timeouts, retries, and selective rerun

### 11.1. Multiple clocks exist

| Limit | Purpose |
| --- | --- |
| Readiness budget | Time for candidate startup before testing |
| Request/step timeout | Limit per request or step |
| Test duration/timeout | Journey limit per test type |
| Batch timeout | Budget for the CI batch |
| Job timeout | Job limit on the CI platform |
| Preview lifetime | How long the environment stays alive |

In the sample workflow:

```text
Readiness:       bounded retries around startup window
Batch:           10 minutes
Job:             15 minutes
Report/cleanup:  must retain adequate remaining margin
```

These numbers are examples. Picking a job timeout shorter than batch timeout can kill the client before receiving results. Conversely, an overly long batch delays feedback and holds previews unnecessarily.

Batch time is also affected by capacity queuing, test counts, locations, devices, retries, and per-test durations. Do not just take one test's fastest duration and multiply by test count.

### 11.2. Retries must preserve initial failure evidence

Retries help filter transient errors, yet can collide on business data if every attempt creates the same order or uses the same account incompatibly.

When rerunning, record:

- Which test/candidate failed.
- How many times it was rerun.
- Whether data or environment conditions changed.
- Whether intermittent results require separate tracking.

Never keep rerunning until green and retain only the final attempt. A checkout path failing part of the time can still be a real bug despite one passing run.

### 11.3. Selective rerun and fresh-evidence requirements

Selective rerun can skip re-running tests that already passed for the same commit in a prior batch. The action exposes counts for previously passed and skipped tests. [Synthetics GitHub Action outputs](https://raw.githubusercontent.com/DataDog/synthetics-ci-github-action/v4.1.1/action.yml).

This helps cut duplicate work, yet you must examine what "same conditions" means. The same commit can deploy to a different URL, use different config, different fixtures, or different feature flags.

The sample gate sets `selective-rerun: false` to require re-running the entire selected set. This is the example's choice for fresh candidate evidence, not a rule every pipeline must copy.

If using selective rerun, explain why old results still apply to the current release decision. An identical commit alone does not guarantee all dependencies match.

## 12. Parallelization, private workers, and cost

Datadog provides parallelization settings for Continuous Testing; modifying them requires appropriate permissions. Raising the number of CI jobs does not automatically raise Datadog execution concurrency limits. [Continuous Testing Settings](https://docs.datadoghq.com/continuous_testing/settings/).

If running via private locations, you also need enough worker slots and resources. A batch delayed because workers picked up jobs late differs from a slow application response.

A planning approximation:

```text
Ideal service time
    ≈ sum of run capacity times
      / parallel executable runs
```

Example with 12 browser runs at roughly 40 seconds each:

```text
Total work:             12 × 40 = 480 run-seconds
At parallelism of 4:    minimum roughly 120 seconds
```

This is a rough model. Tests have unequal durations, jobs may burst together, retries happen, and overhead exists. Never treat this division as a strict timing guarantee.

Execution counts can scale with:

- Pipeline run and rerun counts.
- Selected test counts.
- Location and device counts.
- Retries.
- Multiple pipelines running concurrently against shared capacity.

This estimate helps understand load; it does not replace pricing or billing for your plan. Track actual usage and feedback times when choosing schedules, smoke suites, and parallelism.

Splitting a short smoke suite for frequent changes, an expanded suite at key milestones, and scheduled checks for operations balances speed and coverage. Partitioning must match app risk, not merely reduce run counts.

## 13. Save evidence and link to operational investigation

A useful CI report should link:

```text
Repository + commit
  -> CI run + attempt
  -> artifact/deployment identity
  -> base URL + environment
  -> Datadog batch
  -> specific test/result
  -> failure/assertion and related evidence
```

Place the batch URL in the CI summary. JUnit lets the CI platform display checks; Datadog results generally provide deeper context on steps, locations, timings, or resources.

Do not treat JUnit as a full copy of all evidence. When errors need step screenshots, requests, or traces, open the corresponding result per access permissions.

Retain reports/artifacts long enough for investigation per data policies. Never dump raw results, bodies, or sensitive variables into summaries just for convenience.

If logs or APM traces exist for the candidate, correlate by timestamp, environment, request ID, and version. Never assume every test request retains a trace, or that a nearby trace belongs to the failed run.

### CI runs differ from scheduled monitor state

CI/CD-triggered runs do not evaluate Synthetic monitor alerts the same way scheduled runs do. Therefore, never use a currently green monitor as proof a candidate batch passed; nor wait for a monitor alert to block a pipeline. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

CI batches answer questions about that candidate check. Scheduled monitors answer ongoing operational questions under their own policy. The two complement each other without replacing each other.

## 14. Gate before promotion and design conditional rollbacks

### 14.1. Before broad rollout

A model:

```text
Build artifact once
  -> deploy staging/candidate
  -> verify exact artifact
  -> mandatory smoke passes
  -> promote that exact artifact
```

If another artifact is built after the gate, evidence from the old candidate does not directly protect the new artifact. Whenever possible, promote the exact verified artifact and preserve immutable identifiers.

Also manage elapsed time between gate and promotion. Results from hours earlier may no longer reflect current dependency states.

### 14.2. After canary or production deployment

Synthetic tests can run immediately after canary to verify the new path. When deciding on rollback, confirm:

- Did tests actually hit the canary?
- Do results belong to the newly deployed version?
- Is the error in the application or in the test execution system?
- Is rollback supported given current data/schema changes?
- Which components does rollback affect?

Never automatically roll back production solely due to a CLI auth error. Halting traffic ramps, preserving evidence, and triaging the error may be safer depending on policy.

Automated rollback is a separately engineered action. It needs bounds, conditions, owners, and verification; enabling Continuous Testing does not supply those conditions on its own.

### 14.3. Cleanup must not destroy evidence

Previews and test data need sweeping, yet cleanup should happen in an order that preserves troubleshooting info.

A flow can be:

```text
Test completes or exceeds limit
  -> record status and result links
  -> save permitted reports/evidence
  -> clean up run-specific data
  -> tear down preview per lifecycle policy
```

If middle steps fail, CI `finally`/`always` hooks should run needed cleanup. Never let cleanup alter test pass/fail status, and never let it delete another run's data.

## 15. Common integration failures

| Symptom | Possibilities to check | Goal-oriented remediation |
| --- | --- | --- |
| Green job yet no batch | No tests selected, skipped step, or swallowed error | Check selection and exit codes |
| Tests pass yet old version | Wrong URL or deployment metadata | Verify candidate identity |
| Only triggered then kept deploying | Did not wait for batch result | Add wait and final status evaluation |
| API key present yet permission error | Wrong app key/scope/test access | Fix identity and required permissions |
| Runner curls fine, Synthetic cannot reach | Different network perspective | Pick right location/tunnel and routing |
| Changing `BASE_URL` has no effect | Higher-precedence override | Check Test Config and test variables |
| Browser starts on staging yet API hits prod | Hard-coded secondary URL or redirect | Parameterize and verify full journey |
| Pipeline slower than expected | Slot queue, many locations/devices, retries | Review capacity and selection scope |
| Many tests skipped on rerun | Selective rerun or execution rules | Verify old evidence and mandatory scope |
| Report missing | Failed before generating report | Keep original error; inspect logs/batch |
| Gate fails yet promote runs | Wrong job dependencies/conditionals | Fix job relationships, test failure path |
| Parallel runs collide on data | Shared fixtures or unsafe concurrent writes | Isolate data per run and clean up |

Each row is an investigation hypothesis, not an automatic diagnosis. Inspect logs, batches, and metadata of the specific execution.

When a journey fails, check which assertion failed before raising timeouts. When a pipeline lacks evidence, inspect the integration before blaming the candidate.

## 16. Verify the gate with a control matrix

A gate tested only on happy paths can still be misconfigured on failure paths.

In a learning environment, prepare these scenarios:

| Control | Expected test/job behavior | Release decision |
| --- | --- | --- |
| Right candidate, both tests pass | Fresh batch with complete results | Eligible for next step |
| Version endpoint returns old commit | Version test fails | Block |
| Catalog returns wrong SKU | Business test fails | Block |
| Nonexistent Test ID | Reports missing/selection error | Block |
| Query selects zero tests | Must not count as verified | Block per policy |
| Wrong or under-privileged app key | Integration errors | Block, classify infra/permissions |
| Batch exceeds budget | Job must not count as passed | Block |
| Mandatory test marked skipped | Incomplete scope detected | Insufficient evidence |
| Report upload succeeds after test failure | Gate still fails | Block |
| Preview overwritten mid-run | Version/metadata reveals wrong candidate | Block or rerun on stable env |
| Rerun same commit, changed config | Re-check per fresh-evidence policy | Do not rely blindly on old result |

Controls can use mocks or controlled fixtures without breaking production.

For the "test fails" path, verify all the way to the final decision: did the promote job actually stay blocked, or did only the Datadog step turn red? For "no tests found," verify the job did not turn green due to an unexpected default.

These controls verify integration mechanics. They do not prove the rest of the application outside the selected journeys is bug-free.

## 17. Practice from configuration to evidence-backed decision

### Step 1: Pick a release journey

Use Catalog or an equivalent learning service. Record environment, candidate identity, two mandatory tests, locations, and owners.

Deliverable: a short gate contract others can read and explain.

### Step 2: Prepare tests and variables

Create or select a version test and a business journey. Verify both success and an intentional content failure. Confirm secondary URLs and data match the environment.

Deliverable: real test IDs, clear names, and managed fixture data.

### Step 3: Build CI configuration

Replace placeholders in sample files. Place credentials in secrets; pass site, base URL, and version through exact inputs/envs. Preserve exit codes and missing-result policies.

Deliverable: a CI run receiving a batch URL and report.

### Step 4: Prove the candidate is being tested

Deploy an artifact with a clear identifier. Run the gate with the right expected version, then test a wrong expected version in the learning environment.

Deliverable: matching run passes and mismatched run is blocked by the version assertion.

### Step 5: Test integration failure paths

Try an invalid ID or empty selection in the learning config. Confirm the pipeline does not report "tested successfully."

Deliverable: failure classified as missing evidence/config with an assigned owner.

### Step 6: Wire into the release step

Connect dependencies across deploy, gate, and next step per your CI platform. Verify the failing-test path keeps promotion from running.

Deliverable: evidence from pipeline behavior, not merely job names.

### Step 7: Evaluate speed and scope

Measure readiness, execution wait, test duration, and total job time. Consider load under concurrent pipelines. Tune suite or capacity using data.

Keep review notes: test suite, candidate, results, timings, evidence boundaries, and blocking/retry choices.

### Self-check questions

- Why does a passing build not prove a user journey works?
- How does a successful trigger API call differ from a completed passing batch?
- Why verify version alongside readiness?
- Why do two passing results not guarantee both mandatory tests ran?
- Which config layers can keep `BASE_URL` from CI from taking effect as expected?
- When a critical error occurs, what can be concluded about the candidate and what cannot?
- Why should a scheduled monitor not be used as the result of a CI batch?
- When can selective rerun reuse evidence that no longer fits the current deployment?
- Why does runner reachability to staging not prove Synthetic workers can reach it?
- How can a passing artifact-upload step erase gate failure status in a poorly written workflow?
- On shared staging, how can another pipeline skew your evidence?
- What evidence shows the gate genuinely stops the next release step?

A trustworthy Continuous Testing integration preserves the chain from artifact to result and release decision. When the right tests are selected, candidates are confirmed, failures are preserved, and evidence is stored, pipelines produce release conditions that can be explained and investigated.
