# Distinguishing Product Defects, Deployment Errors, and Configuration Errors

## Objectives and Scope

During a test cycle, the same symptom—such as an API returning HTTP 500, a page failing to load, or wrong data displayed—can stem from product source code, the deployment process, or environment configuration. Classifying immediately by symptom makes teams prone to filing invalid defects, routing to the wrong owner, or continuing tests on an environment failing entry conditions.

This lesson explains how to distinguish three cause categories during test preparation and execution:

- **Product defect:** product behavior fails to meet requirements when running the right version under valid configuration conditions.
- **Deployment error:** the process of delivering a version or component to an environment failed to complete properly, or the environment is not running the expected artifact and deployment state.
- **Configuration error:** actual operational parameters do not match the approved configuration for the environment or test scenario.

The goal of classification is to identify the right owner, protect the validity of test results, and preserve enough evidence to reproduce. One symptom may involve multiple cause categories; therefore, record the primary cause, contributing factors, and confidence level rather than forcing every incident into a single label.

## 1. Distinguishing the Three Cause Categories

### Product Defect

A product defect occurs when source code, design, or business logic produces behavior that differs from agreed requirements while both the version and execution conditions are valid.

Examples:

- An API calculates an order total incorrectly with valid input data.
- A user with appropriate permissions is still denied access due to buggy authorization check logic.
- The application fails to handle an edge case stated in acceptance criteria properly.
- After saving successfully, the UI or API returns inconsistent data due to a bug in product logic.

A strong indicator is that the bug can be reproduced on the right artifact, with valid configuration and controlled data. However, the bug does not necessarily appear in every environment: differences in data, load, or platform may cause a bug to surface only under specific conditions.

**Resolution owner:** Developer or Component Owner of the relevant component. QA provides reproduction steps, expected results, actual results, and evidence.

### Deployment Error

A deployment error occurs during distribution, installation, startup, or upgrading a version into an environment. When this happens, the actual state of the environment may differ from the state required by the test plan.

Examples:

- The pipeline deployed the wrong artifact or wrong image tag.
- Some instances updated while others are still running an old version.
- New pods or services fail to start after rollout.
- Database migrations did not run, ran out of order, or failed to complete.
- Required packages, static assets, or dependent services were not delivered to the environment.
- The pipeline reported success at one step, yet post-deployment verification failed.

Deployment errors usually correlate in time with a release, rollout, restart, or migration. Key evidence includes pipeline history, artifact digests, rollout status, running version per instance, startup logs, and migration history.

**Resolution owner:** DevOps, Platform, Release Engineering, or the owner of the deployment process. Developers should be involved if the cause lies in the package or application startup requirements.

### Configuration Error

A configuration error occurs when actual configuration values do not match the baseline or environment requirements. The application may still start and health checks may still pass, yet some functions misbehave because they use inappropriate endpoints, permissions, feature flags, or parameters.

Examples:

- The authentication service URL points to an old endpoint.
- The feature flag for the functionality under test is disabled.
- The application connects to the wrong database or wrong schema.
- Timeouts, connection pools, or resource limits are set too low.
- Certificates, trust stores, or TLS settings are incompatible.
- A service account lacks required permissions.
- An environment variable is missing, misspelled, or differs from the approved configuration.

**Resolution owner:** Environment Owner, Configuration Owner, or the corresponding platform management team. If configuration is packaged and applied automatically by the pipeline, coordinate with the deployment team to determine whether the fault lies in config contents or the config application step.

### Quick Comparison Table

| Criterion | Product Defect | Deployment Error | Configuration Error |
|---|---|---|---|
| Primary origin | Logic, design, or source code | Distribution, installation, rollout, migration | Parameter values and environment settings |
| Typical condition | Right build, valid environment, yet wrong behavior | Artifact or runtime state does not match plan | Application may run yet receives wrong settings |
| Priority evidence | Reproduction steps, request/response, app logs, test assertions | Pipeline, artifact digest, rollout, instance status, migration logs | Baseline, redacted effective config values, feature flags, endpoints, permissions |
| Primary owner | Developer / Component Owner | DevOps / Platform / Release Engineering | Environment Owner / Configuration Owner |
| Verification direction | Reproduce under valid input conditions and compare against requirements | Reconcile artifact and deployment state against plan | Reconcile effective config against approved baseline |

This table guides initial investigation. Final labels must be grounded in causal evidence, not merely the team name or where the issue was first spotted.

## 2. Easily Confused Cases

All three categories can produce the exact same symptom. For example, a login API returning 503 could be caused by product logic mishandling dependencies, the auth service not being deployed, or the service URL being misconfigured.

Cases requiring careful distinction:

- **Application running an old version:** if the pipeline picked the wrong artifact or rollout did not replace all instances, this is a deployment error. If the test plan specified the wrong target version, that is a coordination or test input preparation error.
- **Feature flag disabled:** if the baseline specifies the flag must be on yet the effective value is off, this is a configuration error. If the flag is properly enabled yet code logic still ignores the flag, that is likely a product defect.
- **Missing migration:** if the release process skipped a mandatory migration, this is usually a deployment error. If the migration ran properly yet the SQL statement or schema design is wrong, investigate the product or migration change.
- **Database connection failed:** wrong endpoints, secrets, or permissions are usually configuration errors; un-deployed services or migrations may be deployment errors; code constructing a malformed connection despite valid configuration may be a product defect.
- **Only some instances return different results:** check uneven rollouts, configuration drift across instances, caches, or data. There is not yet sufficient basis to conclude a product defect.

Also distinguish **root cause** from **contributing factor**. For example, a pipeline applied the wrong ConfigMap, making an endpoint wrong. The primary cause may be a bug in the configuration deployment step; the wrong endpoint value is the immediate manifestation. Reports should link the events and clearly record both pieces of information.

If valid configuration exposes a bug in code, the product defect remains the cause that needs fixing. A product may need safer handling when a dependent service is slow or unavailable. Conversely, do not log a product defect solely because the environment points to an off-baseline service.

## 3. Verification Procedure Before Concluding

When encountering a failed test case, inspect in the sequence below. This sequence determines whether input conditions are valid before evaluating product behavior.

### Step 1 — Preserve Current State and Record Symptoms

Record timestamp, test case ID, run ID, executor, environment, expected build, observed behavior, and available evidence. If the issue might vanish after a restart or rollout, save logs and state before making any changes.

Describe what was observed with facts. For example: “login request returned HTTP 503, request ID abc..., occurred on QA-02” is more useful than concluding “the auth service is broken”.

Do not put secrets, tokens, passwords, or personal data into defects. When sharing configuration is necessary, store only parameter names, statuses, fingerprints, or masked values per security rules.

### Step 2 — Verify the Running Artifact and Version

Compare the requested version against the actual version:

- Build number, commit SHA, release tag, or image digest.
- Artifact produced by the pipeline versus artifact deployed.
- Version on each instance, pod, or node.
- Rollout timestamp and completion status.
- Dependent components or migrations bundled with the release.

Do not rely solely on display labels like `latest` or environment names. Prefer immutable identifiers such as digest or commit SHA. If instances are running unexpected mixed versions, hold off on concluding a product defect until deployment state is clarified.

### Step 3 — Verify Deployment State

Inspect the pipeline and operational status:

- Did build, package, deploy, migration, and post-deploy check stages all complete?
- Does the rollout have enough replicas and are all instances ready?
- Are there restart loops, image pull errors, volume mount errors, or startup failures?
- Did post-deployment health checks and smoke tests pass?
- Were there any manual changes or rollbacks after the pipeline?

A green pipeline does not automatically prove the environment is right. Verify the actual artifact and runtime state.

### Step 4 — Reconcile Effective Configuration

Compare the configuration currently used by the application against the approved baseline for the environment and scenario:

- Endpoints for APIs and dependent services.
- Feature flags and per-tenant or user-group parameters.
- Connections to databases, caches, and message brokers.
- Timeouts, retries, pool sizes, and resource limits.
- Service account permissions, roles, and policies.
- TLS, certificates, DNS, and proxies.
- Environment variables, ConfigMaps, secret references, and mounted configs.

Check effective runtime values whenever possible; reading only source config files can miss overrides from environment variables, secret stores, command-line flags, or configuration management systems. Do not output secret values to logs or reports.

### Step 5 — Check Data and Dependent Services

Confirm test data is in the right state, accounts have necessary permissions, dependent services are ready, and shared components have not changed unexpectedly. Check system clocks, DNS, certificates, and network connectivity if symptoms are related.

This step is critical because data or dependency errors can be mistaken for both product defects and configuration errors. If input conditions are unmet, log an appropriate blocker or incident and pause the affected testing scope.

### Step 6 — Reproduce Controllably and Isolate the Cause

Once the environment is verified, re-run a minimal case with controlled data and conditions. When possible, compare:

- The same test case on a known-good build versus the build under test.
- The same build on a valid-baseline environment versus the failing environment.
- The same build and data while changing a single approved config parameter.
- Different instances within the same rollout.

Change only one factor per comparison. Record each change and outcome. Do not modify configuration or restart arbitrarily before collecting evidence; doing so can erase traces and destroy reproducibility. Every change must follow environment control procedures.

### Step 7 — Classify, Hand Off, and Update Status

Draw a preliminary conclusion based on evidence:

- If artifact and configuration are valid, test conditions are met, yet behavior still violates requirements: create or update a product defect.
- If artifact, rollout, migrations, or runtime state do not match the plan: open a deployment incident and hand off to the release owner team.
- If effective configuration differs from baseline: open a configuration incident and hand off to the Environment Owner or Configuration Owner.
- If data is still insufficient: keep an under-investigation status, specifying what information must be gathered and who owns the next step.

When multiple related causes are found, create a primary record for the coordination issue and link secondary defects or incidents. Do not close a report simply because it was handed off to another team.

## 4. Classification Decision Tree

The diagram below serves as an initial triage guide. Each branch must be confirmed with run data.

~~~mermaid
flowchart TD
    A["Test case produces anomalous result"] --> B["Record symptoms and preserve evidence"]
    B --> C{"Artifact matches version and digest?"}
    C -->|No| D["Deployment incident"]
    C -->|Yes| E{"Rollout, instances, and migrations in right state?"}
    E -->|No| D
    E -->|Yes| F{"Effective config matches baseline?"}
    F -->|No| G["Configuration incident"]
    F -->|Yes| H{"Data and dependent services valid?"}
    H -->|No| I["Data or dependency incident"]
    H -->|Yes| J{"Behavior still violates requirements on repro?"}
    J -->|Yes| K["Product defect"]
    J -->|No| L["Investigate further; record uncertainty level"]
    D --> M["Restore condition and re-run affected tests"]
    G --> M
    I --> M
    M --> N["Save new results and link incident to test run"]
~~~

The diagram does not replace engineering judgment. A deployment error can simultaneously leave configuration wrong; a product defect may surface only when valid configuration activates a particular code branch. When multiple pieces of evidence exist, record the primary cause and the links among records.

## 5. Evidence to Collect

Evidence must enable someone else to understand the run conditions, reproduce the phenomenon, and verify the classification conclusion.

| Evidence Group | Information to Save | Purpose |
|---|---|---|
| Test execution | Test case, run ID, step executed, expected/actual, timestamp, executor | Link symptoms to scenario |
| Artifact | Build, commit, release tag, image digest, package version | Confirm right version |
| Deployment | Pipeline run, rollout history, instance status, migration logs | Detect wrong or incomplete deployment |
| Configuration | Config baseline/version, parameter names, masked values or fingerprints, feature flags | Identify config drift |
| Runtime | Application logs, platform logs, metrics, traces, request/correlation IDs | Trace processing flows and dependencies |
| Dependencies and data | Health checks, endpoints, data states, access permissions | Confirm input conditions |
| Recent changes | Releases, config changes, restarts, rollbacks, manual actions | Correlate incident with changes |

A defect or incident should link to the run, test case, build, and environment. For intermittent failures, record attempt counts, failure counts, time intervals, and conditions per run. Do not attach only a screenshot when logs or request IDs are required for traceability.

## 6. Practical Examples

### Example 1 — API Returns Errors After a Version Update

An order-creation test case receives HTTP 500 after a new release.

- QA records the request ID, timestamp, build, and test data.
- Operations checks image digests and discovers some instances are still running the previous version.
- The rollout did not finish, so requests hit instances with differing behaviors.

**Classification:** deployment error. Until the environment is uniform, test results are ineligible to conclude that order-creation logic is buggy. After rollout completes, QA re-runs the test to check whether the error persists.

### Example 2 — Login Cannot Connect to Authentication Service

Login smoke tests fail on QA-02 while the same build works on QA-01.

- Artifacts and rollout states on both environments are identical.
- QA-02's effective configuration points to an old authentication hostname.
- QA-02's baseline specifies the new hostname.

**Classification:** configuration error. The Environment Owner fixes configuration through the approved process, verifies connectivity, and notifies QA to re-run. If the configuration was misapplied by the pipeline, also link a deployment incident to track the root cause in the release process.

### Example 3 — Incorrect Fee Calculation Under Valid Configuration

A fee-calculation test case returns a higher amount than expected. The team verifies the build is right, rollout is complete, tax and currency configs match baseline, and input data is valid.

When re-running the same request on a stable environment, the wrong result reproduces and logs show rounding logic applying the wrong business rule.

**Classification:** product defect. QA files a defect with input data, expected result, actual result, and request ID; Developer investigates the fee-calculation logic. Once fixed, QA retests and runs regression on related fee cases.

### Example 4 — Feature Flag Off After Deployment

The report export feature does not appear after a release. The build is right and all instances are ready. The environment's feature flag is turned off even though the test scenario requires it on.

**Initial classification:** configuration error. If investigation shows the release pipeline failed to apply the declared config file, also log a deployment error as the cause of the misconfiguration. After restoring the baseline, QA verifies the feature and resumes testing.

## 7. Rules for Updating Test Status and Managing Defects/Incidents

Not every test case showing a failure symptom should be logged as `Failed` due to the product. Choose status based on test conditions:

| Status | When to Use |
|---|---|
| `Passed` | Input conditions are valid and actual result meets expected result |
| `Failed` | Input conditions are valid yet product behavior fails requirements |
| `Blocked` | Cannot execute reliably due to unready deployment, configuration, data, or dependencies |
| `Not Run` | Test case not yet executed |
| `Inconclusive / Needs Investigation` | Executed, but evidence is insufficient to determine verdict per project rules |

Status names may differ by test management tool. Crucially, do not flip a `Blocked` test to `Passed` simply because it was re-run after the environment was fixed; the new run must have its own result and evidence. Preserve history of the first run to trace incident impact.

Product defects and deployment/configuration incidents serve different tracking purposes:

- **Defect:** records product behavior failing requirements, with reproduction steps and fix verification criteria.
- **Incident:** records an outage preventing an environment or service from meeting required operational state, with blast radius, assignee, and recovery criteria.

If an incident leads to discovering a defect, link the two records. Do not merge them if they have different owners, corrective actions, or close criteria.

## 8. Prevention via Input Condition Checks and CI/CD

Accurate classification starts with standardizing environments before running tests. The Test Lead and Environment Owner should define a traceable baseline for each environment, covering versions, configurations, dependent services, and required data.

Pre-run checks that can be automated in the pipeline:

1. **Artifact verification:** confirm build, commit, and digest match the requested release.
2. **Deployment verification:** check rollout completion, ready replicas, migration success, and passing health checks.
3. **Configuration validation:** check schemas, required variables, endpoints, feature flags, and config version. Do not print secrets to logs.
4. **Dependency readiness:** check connectivity to dependent services, databases, brokers, and required components.
5. **Smoke test:** run a short set of tests confirming critical flows work on the newly deployed environment.
6. **Evidence capture:** save build, sanitized configuration, deployment state, and check step logs.

A preflight gate can block the test suite when the artifact is wrong, rollout is unstable, or mandatory configuration is invalid. The pipeline must return the cause and owning group to avoid generic alerts.

Configuration should be version-controlled and modified via a reviewed workflow. Each change needs an author, reason, scope, timestamp, and rollback capability. Periodic configuration drift detection helps prevent two identically named environments from behaving differently.

For automated tests, add an input-condition check step before running the suite. If conditions fail, the pipeline should mark the suite blocked and save the preflight report. Do not use continuous retries to mask deployment or configuration errors; retries make sense only under clear policy for transient errors while still preserving the initial run result.

## 9. Role Assignment and Handoff

| Role | Responsibility in Classification |
|---|---|
| Test Executor | Record symptoms, run conditions, outcomes, and evidence; do not jump to root-cause conclusions without sufficient data |
| Test Lead | Assess blast radius, decide to pause or continue test groups, ensure an owner picks up resolution |
| Defect Triage Owner | Review reports, perform preliminary classification, spot duplicates, and route defects to Component Owner |
| Environment Owner | Verify baseline, effective config, dependencies, and environment state; coordinate recovery |
| DevOps / Release Owner | Investigate artifacts, pipelines, rollouts, migrations, and release processes |
| Developer / Component Owner | Investigate logic bugs or product behavior after input conditions are verified |

Each handoff needs an assignee, timestamp, impact severity, evidence, and next action. If the final owner cannot yet be determined, the Defect Triage Owner or Test Lead retains coordination ownership until receipt is confirmed.

After remediation:

- For deployment errors, confirm artifact and runtime state match the plan.
- For configuration errors, confirm effective config matches baseline without exposing secrets.
- For product defects, confirm the fix is deployed and run retest plus related regression.
- For all categories, update the incident or defect, link new test results, and save evidence.

## 10. Checklist Before Concluding a Failure

**Confirm input conditions**

- [ ] Correct environment, build, commit, and artifact digest.
- [ ] All instances running the right version and rollout complete.
- [ ] Migrations and required post-deploy steps succeeded.
- [ ] Effective configuration matches approved baseline.
- [ ] Feature flags, endpoints, permissions, and dependent services match the scenario.
- [ ] Test data and accounts valid.

**Verify the phenomenon**

- [ ] Expected result and actual result recorded.
- [ ] Timestamp, test case, run ID, and request/correlation ID included where applicable.
- [ ] Logs and evidence saved before modifying the environment.
- [ ] Controlled reproduction attempted.
- [ ] Recent changes and potential confounding factors checked.

**Handoff and tracking**

- [ ] Preliminarily classified as product defect, deployment incident, configuration incident, or other group.
- [ ] Assignee and next action specified.
- [ ] Affected tests marked `Blocked` or equivalent when conditions are invalid.
- [ ] Related records linked to test run and build.
- [ ] Post-fix retest/regression results have separate evidence.

A good conclusion states what happened, which conditions were verified, which evidence supports the classification, and who owns the next step. When teams preserve this information from environment preparation through execution and failure analysis, test results remain reproducible, traceable, and reliable throughout the CI/CD lifecycle.
