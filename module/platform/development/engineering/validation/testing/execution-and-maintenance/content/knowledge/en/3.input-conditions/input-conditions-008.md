# Retaining Preflight Evidence Tied to Each Execution Run

Preflight is the step that confirms input conditions are ready before test execution begins. A successful environment check is meaningful only when the team knows which run it was executed for, on which version, with which data and configuration, and at what timestamp. Therefore, preflight evidence must be saved as part of the run record, with clear identifiers and explicit links to test results.

In test operations, storing evidence this way helps teams answer critical questions: did tests run on the right build, were dependent services ready, was data in the right initial state, did configuration match the scenario, and did environment conditions change between the check and when tests started? When a test fails, the team can use the preflight record to distinguish product defects from input incidents, shorten investigation time, and reproduce the run.

## 1. What Are Preflight and Preflight Evidence?

Preflight is a set of checks performed before a test cycle starts. This check suite verifies conditions that can affect the validity of results. Scope may include application version, service reachability, databases, queues, configuration, feature flags, data, test accounts, runners, artifact storage capacity, and external dependencies.

Preflight evidence is a record showing how each condition was checked and what outcome was observed. A single line reading “environment healthy” or a generic overview screenshot is usually insufficient. Useful evidence must tell others:

- Which condition was checked and why that condition matters.
- What the expected value or state was.
- What actual value or state was observed.
- When the check occurred, on which component, and by which runner.
- Which tool, script version, or method produced the result.
- Whether the outcome satisfies policy to start testing.
- Where detailed logs, responses, traces, or artifacts reside.

Preflight does not prove the entire system is defect-free. It provides evidence only that defined input conditions were checked at a point in time and produced specific outcomes. Tests still must verify product behavior against acceptance criteria.

### 1.1. Distinguishing Preflight from Health Checks

Health checks usually answer a narrow question, such as whether a process responds or an endpoint returns a success code. Preflight must verify conditions actually needed for the test scenario.

For example, a payment service endpoint may answer a health check while the sandbox account's transaction permissions have expired. Similarly, a database may accept connections while its schema has not been updated for the build under test. A service being alive does not mean the business flow is ready.

Therefore, combine checks across multiple layers:

- **Infrastructure layer:** runner, network, containers, databases, queues, and storage are reachable.
- **Application layer:** right version deployed, dependent services ready, configuration loaded.
- **Business layer:** accounts, data, permissions, and dependencies meet requirements for the specific scenario.

Not every run needs deep business-layer checks. Choose checks targeting conditions capable of invalidating results.

### 1.2. Why Must Evidence Be Tied to Each Run?

Environments can change over time. A preflight run in the morning does not prove the environment remains unchanged when the pipeline re-runs in the afternoon. A re-run may use a new build, new data, or a different runner. If the team saves only one shared preflight report for the whole day, it is hard to tell whether that report represents the run under investigation.

Tying evidence to each run helps:

- Pinpoint the exact input conditions behind a Pass or Fail result.
- Compare two runs with the same source code but different environments or configurations.
- Prove that a quality gate was satisfied before tests began.
- Detect conditions changing between preflight and execution.
- Trace retries, re-runs, defects, and exception approvals.
- Reproduce results when investigation or regression checking is needed.

The rule is that every execution gets its own preflight record. Check definitions, scripts, and policies can be reused across runs, but observed outcomes must be recorded per run.

## 2. Defining an Identifier and Linkage Model

Before designing file formats, standardize identifiers to avoid confusing a pipeline, a test suite, and retry attempts.

A simple model might include:

| Identifier | Meaning | Example |
|---|---|---|
| Campaign or release ID | Groups verification activities sharing a release target. | release-2026.12 |
| Pipeline run ID | A single triggered pipeline execution. | ci-8421 |
| Test run ID | A single execution of a specific test set. | test-run-8421-checkout |
| Attempt ID | A specific attempt of a test run, including retries. | attempt-02 |
| Preflight ID | A single snapshot of input state for an attempt. | preflight-8421-02 |

Exact names depend on the CI/CD platform. What matters is that IDs are never reused across different runs and can be traced from the test report back to preflight evidence.

### 2.1. Linking by Attempt

A test run may have multiple attempts due to retries, re-runs after fixing data, or re-execution after environment recovery. Each attempt needs its corresponding preflight snapshot.

Example:

~~~text
test-run-8421-checkout
  ├── attempt-01
  │     ├── preflight-8421-01: FAIL
  │     └── execution: NOT_STARTED
  └── attempt-02
        ├── preflight-8421-02: PASS
        └── execution: STARTED
~~~

In this example, the first attempt was ineligible to run tests. After resolving the cause, the team created a second attempt and ran a new preflight. Do not edit the old `FAIL` result to `PASS`, as doing so erases history and misleads readers about the initial run's conditions.

If the CI system generates a new pipeline run ID for every retry, store an additional `parent` or `retry-of` relationship to link them together.

### 2.2. Linking via Standardized Metadata

Preflight evidence, test reports, and artifacts should carry shared linking fields:

- Campaign/release ID if applicable.
- Pipeline run ID.
- Test run ID and attempt ID.
- Preflight ID.
- Commit or build ID.
- Environment name and runner.
- Start timestamp in a standardized time format.

Do not rely solely on file names or directories for linking. Names can be changed, artifacts can be moved, and multiple pipelines can run concurrently. Structured metadata enables more reliable querying and reconciliation.

## 3. Designing a Preflight Check Catalog

A good check has a clear objective, observable result, and decision policy. Avoid vague checks like “check environment” without specifying exactly what must be verified.

### 3.1. Condition Categories to Consider

| Category | Example Condition | Appropriate Evidence |
|---|---|---|
| Product version | Target build, commit, image digest, or release matches. | Deployment metadata, API version response, image digest. |
| Dependent services | API, database, queue, cache, or storage is ready. | Health/readiness response, connection result, dependency status. |
| Schema and migrations | Schema is compatible with the application version. | Migration version, schema revision, or migration report. |
| Configuration | Config revision, endpoints, and feature flags match scenario. | Config version, filtered flag list, secret-free config checksum. |
| Data | Fixtures exist, seed is right version, data is accessible. | Dataset ID, seed version, record counts, or sanitized verification query. |
| Accounts and permissions | Test accounts are active and have required permissions. | Permission check result, redacted roles or scopes. |
| Runner | Runtime, browser, driver, CPU, memory, and disk fit. | Runner image, runtime version, resource specs, and check results. |
| Time | Clock, timezone, and locale suit the test. | Actual timestamp, timezone, and locale. |
| External dependencies | Sandbox or partner service is usable. | Endpoint, status, response code, and request correlation ID. |
| Artifact collection | Runner can write logs, reports, and traces to designated storage. | Test write result, artifact URI, or verified access permissions. |

The catalog must fit the type of testing. API tests may require checking token scopes and endpoints; UI tests may require verifying browser versions, viewports, and drivers; performance tests may require verifying load config, runner resources, and shared system state.

### 3.2. Defining Each Check

Each check should have at minimum:

| Attribute | Purpose |
|---|---|
| Check ID | Stable identifier to track history and trends. |
| Name and description | States the condition to verify. |
| Scope | Component, environment, or test suite to which the check applies. |
| Severity | Blocking, warning, or informational. |
| Expected criteria | Acceptable value, range, version, or state. |
| Method | Command, API, query, or script executed. |
| Timeout | Maximum wait time before concluding the check did not complete. |
| Data source | Inspected endpoint, service, runner, or config store. |
| Owner | Team responsible when the check fails. |
| Definition version | Version of the script or check catalog used. |

Criteria must be specific enough that two operators interpret the same outcome identically. For example, “database works” is vague; “runner connects to staging database, reads schema revision X, and executes a non-writing verification query” is much clearer to evaluate.

### 3.3. Selecting Checks by Risk

Do not put every conceivable check into every pipeline. An oversized catalog slows down preflight, adds dependencies, and introduces more points of failure. Select checks based on:

- Conditions capable of invalidating tests.
- Impact severity if a condition is wrong.
- Likelihood that the condition changes between runs.
- Ability to detect via automation.
- Cost and duration of executing the check.
- Reliability of the evidence source.

You can maintain a shared foundational check group plus suite-specific extensions. For example, all tests verify the build and artifact storage capability; payment tests add sandbox and account permission checks; performance tests add load configuration and resource checks.

## 4. Defining Readiness Criteria and Statuses

Preflight must produce an explainable decision: eligible to start, conditionally eligible to start, or must stop. The aggregate status must not obscure individual check statuses.

A reference status set:

| Status | Meaning | Action |
|---|---|---|
| `PASS` | Check executed fully and met criteria. | Record evidence and continue per policy. |
| `WARN` | Check completed but has a discrepancy permitted by policy. | Record reason, assess impact, and apply approval rules. |
| `FAIL` | Check completed but a mandatory condition was unmet. | Block test run if check is blocking. |
| `BLOCKED` | Cannot evaluate because a dependency is unready or access permissions are insufficient. | Resolve dependency condition then run a new preflight. |
| `ERROR` | Check itself failed, timed out, or failed to produce a reliable result. | Investigate check or execution infra; do not treat as `PASS`. |
| `SKIPPED` | Check bypassed per defined policy. | Record reason, authorizing person or rule, and impact scope. |

Distinguishing `FAIL` from `ERROR` is crucial. If a check successfully reads the build version and detects the wrong build, that is `FAIL`. If the check script crashes before reading the version, that is `ERROR`. If an API is unready because a dependent service is under maintenance, the result may be `BLOCKED`. Teams need consistent conventions and must preserve identical semantics across tools.

### 4.1. Blocking vs. Warning

Each check should be assigned a severity before running. For example:

- Wrong target commit or build: usually blocking.
- Required test database unreachable: blocking.
- Artifact store not writable: usually blocking because the team loses traceability.
- A secondary dashboard not affecting execution: may be warning.
- An optional dependency unused by the test suite: may be informational or skipped per policy.

Do not downgrade a check from blocking to warning merely to turn a pipeline green. Severity changes require a reason, owner, effective date, and proper review.

### 4.2. Determining Overall Status

A simple rule can be applied:

- If at least one blocking check is `FAIL`, `BLOCKED`, or `ERROR`, preflight is ineligible to start.
- If all blocking checks are `PASS` and no other mandatory condition is missing, preflight is eligible.
- If `WARN` or `SKIPPED` exists, decide per published policy, including exception details if needed.

A check that did not run must never automatically count as `PASS`. If a mandatory check is skipped due to pipeline misconfiguration, the overall status must reflect missing evidence.

## 5. Collecting Evidence Through a Consistent Process

Collection should be automated as much as possible to reduce manual steps and ensure every run produces the same structure.

### 5.1. Recommended Sequence

1. **Generate run identifiers:** create pipeline run ID, test run ID, attempt ID, and preflight ID.
2. **Capture initial metadata:** record commit, build, suite revision, environment, runner, and relevant config.
3. **Execute check catalog:** run each check with its defined timeout, criteria, and version.
4. **Collect raw results:** save responses, logs, exit codes, durations, and necessary error details.
5. **Normalize results:** transform data into a standardized schema for reporting and querying.
6. **Aggregate decision:** determine preflight `PASS`, `WARN`, or ineligible status per policy.
7. **Save artifacts and manifest:** create URIs or reference IDs for each piece of evidence.
8. **Attach link to test run:** write preflight ID into execution metadata or non-executed status record.
9. **Verify readability:** confirm the manifest and mandatory artifacts are accessible.
10. **Allow or block execution:** start tests only when the quality gate is satisfied.

If preflight fails, the pipeline must still save the record. A blocked run is also an operational outcome needing traceability.

### 5.2. Saving Both Summary Results and Per-Check Results

Summary reports help readers assess quickly, but do not replace per-check records. Each check should include:

- Check ID and name.
- Status.
- Expected value and actual value.
- Start/end timestamps or duration.
- Checked source and runner.
- Response code or exit code if applicable.
- Sanitized error message.
- URI to detailed logs or artifacts.
- Check definition version.

For instance, the summary result might state “preflight blocked because database schema is incompatible”. The detailed record must show expected schema, observed schema, queried service, timestamp, and supporting logs.

### 5.3. Time Synchronization and Ordering

Use timestamps with timezones or UTC to correlate logs across multiple services. Record start and end timestamps of each check, not only the completion time of the entire preflight. If checks run in parallel, durations and timing relationships help determine whether they observed the same environment state.

When measuring wait times within the same runner, monotonic clocks can compute durations; UTC timestamps still serve to link across systems. Do not use timestamps from different hosts to infer strict ordering unless clocks are synchronized.

### 5.4. Raw Evidence vs. Normalized Records

Maintain two data layers:

- **Raw evidence:** original logs, responses, reports, or tool outputs, stored securely.
- **Normalized records:** status, criteria, observed values, timestamps, and reference URIs following a unified schema.

Raw evidence supports deep investigation; normalized records support dashboards, search, statistics, and cross-run comparisons. Normalized records should point to the exact raw evidence rather than duplicating large payloads across multiple locations.

## 6. Example Preflight Manifest Structure

A manifest can store metadata and summary results as follows:

~~~yaml
schema_version: "1.0"
campaign_id: "release-2026.12"
pipeline_run_id: "ci-8421"
test_run_id: "test-run-8421-checkout"
attempt_id: "attempt-02"
preflight_id: "preflight-8421-02"

target:
  service: "checkout"
  environment: "staging"
  commit: "<commit-sha>"
  build_id: "<build-id>"
  image_digest: "<image-digest>"
  test_suite_revision: "<suite-revision>"

executor:
  runner_id: "<runner-id>"
  runner_image: "<runner-image-digest>"
  runtime_version: "<runtime-version>"

preflight:
  definition_revision: "<preflight-catalog-revision>"
  started_at: "2026-12-11T02:10:00Z"
  completed_at: "2026-12-11T02:10:08Z"
  overall_status: "PASS"
  policy_revision: "<readiness-policy-revision>"

checks:
  - check_id: "APP_BUILD"
    status: "PASS"
    expected: "<target-build-id>"
    actual: "<observed-build-id>"
    duration_ms: 210
    evidence_uri: "<artifact-uri>"

  - check_id: "DB_SCHEMA"
    status: "PASS"
    expected: "<schema-revision>"
    actual: "<observed-schema-revision>"
    duration_ms: 480
    evidence_uri: "<artifact-uri>"

  - check_id: "ARTIFACT_WRITE"
    status: "PASS"
    expected: "writable"
    actual: "writable"
    duration_ms: 95
    evidence_uri: "<artifact-uri>"

artifacts:
  summary_uri: "<summary-uri>"
  raw_log_uri: "<raw-log-uri>"
  check_results_uri: "<check-results-uri>"

decision:
  eligible_to_start: true
  decided_at: "2026-12-11T02:10:08Z"
  policy_revision: "<readiness-policy-revision>"
~~~

This is an illustrative example. Field names, timestamp formats, URI storage conventions, and statuses must be adapted to the platform. Do not store tokens, passwords, connection strings containing credentials, or personal data in the manifest.

A detailed check record can have this structure:

~~~json
{
  "check_id": "DB_SCHEMA",
  "status": "FAIL",
  "severity": "BLOCKING",
  "target": "staging-checkout-db",
  "expected": {
    "schema_revision": "2026.12.4"
  },
  "actual": {
    "schema_revision": "2026.11.9"
  },
  "started_at": "2026-12-11T02:10:02Z",
  "completed_at": "2026-12-11T02:10:03Z",
  "duration_ms": 480,
  "executor": "runner-17",
  "definition_revision": "preflight-catalog-12",
  "message": "Observed schema revision does not match target build.",
  "evidence_uri": "<artifact-uri>"
}
~~~

Illustrative values show how a check can explicitly capture expected and actual. During investigation, engineers do not need to infer from a generic log line.

## 7. Ensuring Evidence Represents the Actual Execution Time

An easily missed detail is that an environment can change after preflight finishes. For instance, a new deployment rolls out, a feature flag changes, or the database resets before tests begin. When that happens, preflight evidence remains true for the check time yet no longer represents the environment the tests actually use.

### 7.1. Limiting Evidence Age

Set a validity expiration for preflight based on the environment's rate of change and test risk. A shared staging environment may need a shorter expiration than an isolated environment provisioned exclusively for the pipeline.

Expiration should not be an arbitrary number. Consider:

- Frequency of deployments or configuration changes.
- Degree of environment sharing across pipelines.
- Likelihood of data and dependency changes.
- Sensitivity of tests to system state.
- Elapsed time from preflight completion to test start.

If preflight expires before tests start, re-run mandatory checks and create a new snapshot.

### 7.2. Re-Checking Volatile Values

For conditions that can change quickly, perform a lightweight verification right before tests or inside the initialization step:

- Deployment revision is still the target build.
- Critical feature flags still hold recorded values.
- Dataset or namespace is still right.
- Dependent services remain ready.
- Runner resources have not exceeded allowed thresholds.

There is no need to re-run heavy checks if a lightweight check can verify a fingerprint or revision. However, if a discrepancy is detected, mark the old snapshot stale and apply the rule to run a new preflight.

### 7.3. Using Fingerprints and Revisions

When full configuration cannot be saved, record a revision or safely generated fingerprint. For example, record the config revision or a checksum of the secret-free portion of configuration. Upon comparison, the team knows whether configuration changed without putting secret contents into artifacts.

Fingerprints do not replace detailed evidence when investigation is needed. Save the reference source, algorithm, or version of the fingerprinting method so operators understand what the value represents.

### 7.4. Avoiding Race Conditions Between Preflight and Tests

If multiple pipelines share an environment, one pipeline may verify state only for another pipeline to alter the environment before tests start. Ways to reduce risk:

- Provision dedicated environments per pipeline or attempt.
- Use leases or time-bounded locks when exclusive resource access is needed.
- Capture deployment/config revisions immediately before execution.
- Namespace data by run ID.
- Re-check sensitive conditions right at test start.

Do not hold exclusive locks longer than necessary. If using leases, enforce timeouts and release mechanisms when pipelines stop.

## 8. Integrating Preflight Evidence into CI/CD

Preflight creates value only when the pipeline uses its results to make decisions. If the pipeline always runs tests regardless of failed checks, evidence becomes merely a post-incident report.

A reference CI/CD flow:

~~~text
Trigger pipeline
      |
      v
Create run and attempt IDs
      |
      v
Capture target metadata
      |
      v
Run preflight checks
      |
      v
Persist raw evidence and manifest
      |
      v
Evaluate readiness policy
      |
      +---- Not eligible ----> Mark blocked / notify owner
      |
      v
Verify evidence can be read
      |
      v
Start test execution
      |
      v
Attach preflight_id to test report
      |
      v
Publish linked run record
~~~

### 8.1. Creating a Record Even When Tests Do Not Run

If preflight fails, the pipeline must save:

- Test run and attempt identifiers.
- Checks that ran and checks that did not run.
- Result, reason, and evidence of failing checks.
- Decision not to start tests.
- Owning person or team picking up resolution.

Do not generate an empty report saying only “pipeline failed”. This record helps the team see that the pipeline was blocked by inputs and avoids misunderstanding that test cases executed and failed.

### 8.2. Attaching the Preflight ID to Test Reports

When tests start, record the preflight ID in report metadata, JUnit XML extra properties, JSON reports, or the test management system. Reports need a backward link to the manifest and detailed artifacts.

If a standard report format does not allow custom fields, store an external index record mapping test run ID to preflight ID. What matters is that the link is durable and queryable.

### 8.3. Making Evidence Persistence a Quality Gate Too

If preflight passes yet the artifact store fails to save the manifest or mandatory logs, the team can lose traceability. Therefore, include a step verifying write and read-back of essential artifacts before allowing tests to start.

For object storage, verify the object exists, has a valid size, and has appropriate read permissions. For internal report systems, verify the record was created and is queryable by run ID. Downloading huge artifacts is unnecessary if metadata and checksums suffice to prove integrity per policy.

## 9. Handling Failed Preflights and Re-Running

When preflight fails, first identify which check failed and which condition needs restoration. Do not jump straight to modifying test cases when tests were never executed.

### 9.1. Classifying Causes

| Symptom | Possible Cause Category | Handling Direction |
|---|---|---|
| Observed build differs from target build | Deployment or pipeline selected wrong artifact. | Verify build source, deployment revision, and job config. |
| Outdated database schema | Migrations not run or environment not updated. | Check migrations, deploy right schema, then run a new preflight. |
| Dependent API times out | Service unready, network issue, or resource limit. | Check readiness, logs, and dependency state. |
| Account lacks permissions | Expired credentials or wrong role/scope. | Re-provision permissions per process; do not log secrets into evidence. |
| Missing or wrong-version fixture | Seed didn't run, data altered, or tests used wrong dataset. | Initialize versioned data and create a new snapshot. |
| Cannot write artifacts | Storage error, write permissions, or insufficient quota. | Restore permissions or capacity; verify read-back capability. |
| Check script error | Tool bug, timeout, or incompatible script version. | Investigate check definition and runner; never treat as `PASS`. |

### 9.2. Never Overwriting Previous Checks

After fixing the condition, create a new attempt or preflight ID per convention. Store a link to the prior run using `retry-of` or `supersedes` fields if supported. The old record must still be retained per retention policy to explain why the initial run was blocked.

If a single check is re-run individually, clearly record it as a check retry and link it to the original snapshot. When part of the conditions change, do not merge old and new results into one combined snapshot without indicating the timestamp and version of each part. A manifest should clearly represent a snapshot of one specific evaluation.

### 9.3. When Should a Defect Be Opened?

Not every preflight failure is a product defect. Categories include:

- **Environment incident:** staging service or runner unready.
- **Configuration error:** wrong endpoint, feature flag, or revision.
- **Data error:** fixture or seed fails conditions.
- **Storage infrastructure error:** unable to save or read artifacts.
- **Preflight tooling error:** script or check definition has a bug.
- **Product defect:** only when the check actually verifies an in-scope product behavior and observes a violation of defined criteria.

A defect requires preflight ID, check ID, expected/actual, logs, timestamp, environment, and reproduction steps. If tests did not run, explicitly state that test execution never started to avoid creating the impression that test cases failed.

## 10. Protecting, Preserving Integrity, and Setting Retention for Evidence

Preflight evidence can reveal architecture, internal endpoints, configuration, access permissions, and data states. Manage it as controlled operational data.

### 10.1. Preventing Secret Leakage

Never store directly:

- Passwords, tokens, API keys, private keys, or session cookies.
- Connection strings containing credentials.
- `Authorization` headers or payloads containing secrets.
- Real personal data unnecessary for investigation.
- Response bodies containing sensitive info not permitted for storage.

Sanitize logs before saving, restrict collected data fields, and inspect raw artifacts as well. Dashboard masking is insufficient if raw files still contain secrets. When proving access rights, store role/scope check outcomes or secret version references, never secret values.

### 10.2. Access Control

Apply least privilege by role. Pipelines get write access to their designated artifact area; assigned engineers get read access during investigation; administrators manage retention and policies. Never make artifacts public merely for convenient linking from reports.

If using signed URIs, expiration lifetimes and access scopes must suit investigation needs. Long-lived reports can retain a stable artifact ID rather than an already expired temporary URL.

### 10.3. Ensuring Integrity

Store artifact checksums, sizes, content types, and creation timestamps. Checksums detect file tampering or corruption during transfer. For stricter audit requirements, use versioning-enabled storage or append-only mechanisms.

Do not modify original evidence contents once bound to a run. If metadata errors are discovered, create a correction record noting editor, timestamp, and reason; retain prior history per policy.

### 10.4. Setting Retention Periods

Retention periods should be based on:

- Importance of the release or test run.
- Needs for defect and incident investigation.
- Contractual, audit, or internal policy requirements.
- Storage capacity and cost.
- Privacy risks and data sensitivity.

Manifests and normalized results can be kept longer than verbose logs or large videos. For critical releases, consider longer retention per policy. Upon expiration, delete or archive through controlled workflows; do not leave sensitive artifacts lying around indefinitely simply because no one cleaned them up.

## 11. Searching, Comparing, and Using Evidence During Investigation

Evidence is useful only if the team can find it. Enable querying by test run ID, preflight ID, commit, build, environment, check ID, status, and time window.

### 11.1. Comparing Two Runs

When two runs on the same commit yield different results, compare:

1. Build ID and image digest.
2. Config revision and feature flags.
3. Dataset/seed version and data state.
4. Schema revision and migration status.
5. Runner, runtime, browser, or driver versions.
6. Dependent service status and response codes.
7. Timestamps, durations, and resources.
8. Skipped checks, warnings, or approved exceptions.

Diffs should focus on fields capable of influencing results. Avoid plain-text diffing entire logs when volatile values can be normalized beforehand.

### 11.2. Using Evidence to Separate Test Issues from Environment Issues

If multiple unrelated tests fail together and preflight shows a shared service was unready, that signals an environment investigation. If preflight passed and build and data are right, yet one test consistently observes wrong outcomes under stable conditions, the team has stronger grounds to investigate the product or test case.

However, a `PASS` preflight does not rule out every environmental issue. Checks may not cover the right dependency yet, or state may have changed after checking. Combine preflight evidence with execution logs, traces, data, and timestamps to conclude.

### 11.3. Tracking Trends

From normalized data, teams can track:

- Preflight pass rate by environment and by check.
- Checks frequently resulting in `FAIL`, `BLOCKED`, or `ERROR`.
- Preflight duration and long-running checks.
- Number of test runs blocked prior to execution.
- Rate of successful artifact writes and read-backs.
- Count of preflights expiring before tests start.
- Count of environments changing between preflight and execution.
- Count of active warning or skipped exceptions.

Metrics must include denominators, time windows, and calculation formulas. For example, preflight pass rate should separate completed evaluations from tool failures; lumping everything into one rate can mislead the team about root causes.

## 12. Practical Example: Preflight for Payment Testing

Suppose the team is preparing to run checkout payment flow regression in staging. Tests require the new checkout build, a compatible database schema, a sandbox account permitted to create transactions, the payment feature flag enabled, and a runner able to store reports.

**Creating the run:** The pipeline generates test run ID, attempt ID, and preflight ID. Metadata records commit, build, environment, test suite revision, and runner image.

**Checking the build:** The metadata API returns the target build ID. A `PASS` result is stored alongside the sanitized response and query timestamp.

**Checking the database:** The schema check detects that the current revision is older than required. Outcome is `FAIL` with `BLOCKING` severity; the manifest records expected and actual along with related migration logs.

**Making the decision:** The pipeline does not start payment tests. The record sets execution status to `NOT_STARTED` and pinpoints check `DB_SCHEMA` as the failing gate. Operations applies the migration per process.

**Re-running:** The pipeline creates a new attempt and new preflight ID. The schema check now returns the matching revision; account, feature flag, dependency, and artifact store checks all `PASS`. The new manifest links to the new attempt, while the initial `FAIL` record remains preserved.

**Execution:** Tests start and the report carries the new preflight ID. If a test fails, engineers can open the report, trace back to the input-condition snapshot, and correlate with transaction logs.

This example shows that preflight is more than a red/green step in a pipeline. It produces inspectable evidence, explains why tests were allowed to start, and provides context to investigate subsequent results.

## 13. Implementation Checklist

### Before Designing

- [ ] Identify the test suite and input conditions affecting its validity.
- [ ] Categorize foundational checks and test-type-specific checks.
- [ ] Define expected value, method, timeout, and owner for each check.
- [ ] Specify blocking, warning, and exception policies.
- [ ] Standardize run ID, attempt ID, and preflight ID.

### During Collection

- [ ] Generate identifiers before running checks.
- [ ] Record build, commit, environment, configuration, data, and runner.
- [ ] Save per-check results with expected/actual.
- [ ] Record timestamps, durations, check versions, and data sources.
- [ ] Save raw logs and normalized manifest.
- [ ] Sanitize secrets and sensitive data before saving.
- [ ] Verify artifacts can be read back.
- [ ] Attach preflight ID to test report or test run record.

### Before Starting Tests

- [ ] All blocking checks satisfy policy.
- [ ] Warnings or skipped checks have reasons and approvals if needed.
- [ ] Snapshot is within its validity window.
- [ ] Build, config, and data remain valid at start time.
- [ ] Evidence and links persisted successfully.

### When Handling Failures

- [ ] Preserve the original preflight record.
- [ ] Distinguish `FAIL`, `BLOCKED`, and `ERROR`.
- [ ] Assign an owner for failing checks.
- [ ] Create a new attempt/preflight after remediation.
- [ ] Record links across attempts.
- [ ] Do not mark tests as Failed if tests never executed.

### Periodic Maintenance

- [ ] Review obsolete or duplicate checks.
- [ ] Version and review check definition updates.
- [ ] Monitor checks that are frequently slow or unstable.
- [ ] Audit retention, access permissions, and artifact readability.
- [ ] Re-evaluate validity windows and conditions needing verification close to run time.

## 14. Practices That Easily Erode Evidence Value

**Sharing one preflight report across multiple runs.** When the environment changes, the team cannot tell which run the report represents. Create a separate snapshot per attempt.

**Storing only the aggregate status.** A `FAIL` result does not show which check failed or what expected/actual were. Save per-check details too.

**Treating errored checks as PASS by default.** Timeouts or script crashes do not prove conditions passed. Use `ERROR` or the appropriate status and block per policy.

**Overwriting old results after re-running.** This erases investigation history. Create new IDs and link the new attempt to the old one.

**Taking screenshots without metadata.** An image alone does not convey build, environment, timestamp, or run ID. Attach metadata and link screenshots to specific checks.

**Running tests even when evidence failed to save.** If the team cannot read back the manifest or mandatory artifacts, result traceability degrades. Make storage verification a quality gate.

**Collecting excessive sensitive data.** Full logs containing tokens or personal data create major risks. Collect only needed fields, sanitize before storing, and enforce read permissions.

**Ignoring elapsed time between preflight and execution.** Stale snapshots may no longer reflect the environment. Set TTLs and re-check volatile values.

## 15. Responsibility Assignment and Long-Term Operations

A preflight process needs owners across three layers:

- **Check owner:** defines conditions, expected values, timeouts, evidence collection methods, and handles check failures.
- **Execution platform owner:** maintains runners, access permissions, environments, artifact stores, and observability.
- **Test suite owner:** determines required input conditions, evaluates warnings/exceptions, and confirms preflight covers suite scope.

The team must specify who is authorized to alter readiness policy, who approves exceptions, and who is accountable when artifacts are unreachable. Changes to check definitions, blocking severities, TTLs, and schemas should be versioned and reviewed like source code changes.

Periodically review checks that no longer catch risks, checks generating false alarms, or checks taking too long. A check should exist only if it provides actionable information or guards a critical condition. When removing or altering checks, record the policy version so historical runs remain accurately interpretable.

## Conclusion

Preflight evidence must be tied to the exact test run and attempt so it reflects input conditions at execution time. A solid record contains identifiers, metadata, per-check results, expected/actual values, timestamps, tool versions, and links to raw artifacts. The pipeline uses that record to decide whether tests may start, while preserving evidence even when a run is blocked.

When snapshots are saved consistently, teams can compare environments across runs, pinpoint input-condition root causes, reproduce conditions, and trace defects. This puts test outcomes on clearer footing and keeps operational processes sustainable across runs, operators, and product versions.
