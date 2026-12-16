# Reusability of Data, Environments, and Evidence

## Learning Objectives

A test case may be executed manually by a tester, run automatically in a pipeline, or reused across multiple test cycles. If each execution method creates its own data, configures environments differently, and stores evidence in separate formats, the team struggles to compare results, convert manual tests to automated ones, and reproduce defects. Conversely, sharing everything mechanically can cause mutable data to make runs interfere with each other, render environments unsuitable, and strip evidence of context.

Reuse is valuable when test assets preserve meaning, provenance, compatibility, and reproducibility. This lesson explains how to design data, environments, and evidence for reuse between manual and automated testing while still controlling state and risk.

After this lesson, learners can:

- Explain which data, environments, and evidence can be reused across multiple tests and execution modes.
- Distinguish asset definition reuse from sharing mutable state.
- Design test data with clear identifiers, parameters, versions, and provenance.
- Create reproducible environment profiles and configurations across local machines and pipelines.
- Standardize evidence so manual executors and automation can read, compare, and trace results.
- Convert a manual test case into an automated one while preserving its goal, data, and oracle.
- Protect sensitive data, avoid stale artifacts, and define limits of reuse.
- Evaluate shared asset quality by correctness, portability, isolation, and maintenance cost.

## 1. What Does Reuse Mean in Testing?

**Test asset reuse** means reusing a defined and verified asset across multiple test runs or execution modes while preserving the meaning of the test objective. Assets can be data, fixtures, environment configurations, scenarios, oracles, report templates, or evidence.

For example, a shipping fee rule can be verified manually and automatically using the same representative data set:

- Order value just below the free-shipping threshold.
- Order value right at the threshold.
- Order value just above the threshold.

Manual testers can enter these values in the UI; automation can send the same values via API. If both use the same data definition, expected result, and linked requirement, the team can compare outcomes and reduce the risk that both approaches are testing different rules.

However, using the same fixture name does not guarantee identical actual state. One run may have consumed a discount code or altered inventory. Therefore, assets should be reused in a controlled way: reuse definitions, create isolated state per run, or reset to a standard baseline.

### 1.1. Three Reusable Asset Groups

| Asset | Example | Value when reused |
| --- | --- | --- |
| Test data | Datasets, fixtures, synthetic accounts, payloads | Consistent input conditions and partitions |
| Test environment | Environment profiles, containers, feature flags, endpoints | Consistent configurations and execution conditions |
| Test evidence | Expected results, logs, screenshots, traces, report schemas | Consistent comparison, traceability, and evaluation |

The three groups are related yet have distinct lifecycles. Datasets may live long-term in a repository; ephemeral environments may spin up per pipeline; evidence from a run must tie to an execution ID and never be overwritten by subsequent runs.

### 1.2. Definition Reuse vs. State Reuse

Distinguish two forms:

- **Definition reuse:** reusing schemas, templates, logical datasets, environment profiles, or expected results.
- **State reuse:** multiple tests operating on the same account, order, database, or queue.

Definition reuse is generally beneficial. Reusing mutable state requires careful evaluation because it can introduce order dependencies, race conditions, or non-reproducible results.

## 2. Start from Test Objectives and Contracts

Before reusing an asset, know which goal it serves. A dataset should not simply be named `common-data`; state which rule or risk it represents.

### 2.1. Link to Requirements and Test Conditions

Each critical asset should link to:

- Requirements or acceptance criteria.
- Test conditions or risks.
- Consuming test cases or test suites.
- Data variations and expected results.
- Compatible environments or configurations.

For instance, dataset `shipping-threshold-v2` can link to the free-shipping requirement from 500,000 VND and contain cases 499,999, 500,000, and 500,001. When the threshold changes, the team knows which dataset needs review.

### 2.2. Do Not Duplicate Rules Across Multiple Places

If expected results are written separately in manual tests, automation scripts, spreadsheets, and report docs, copies can drift apart. Maintain one managed source of definitions that execution methods reference.

This does not mean every tool must directly parse the same file. Conversion steps into appropriate formats are fine, provided the authoritative source, generated version, and ways to detect stale conversions are known.

### 2.3. Keep Oracles Independent

Expected results must derive from confirmed requirements, formulas, or rules. Do not generate expected results by calling the very feature under test. If both manual and automated tests pull expected results from a buggy calculation source, both may agree with each other while still being wrong.

## 3. Designing Data Reusable Between Manual and Automated Testing

Reusable data must be both easy for manual executors to understand and stably structured for automation.

### 3.1. Datasets With Clear Schemas

Each dataset should specify:

- Dataset ID and version.
- Purpose or linked requirement.
- Fields, data types, and units.
- Preconditions or cross-field relationships.
- Expected results or oracle codes.
- Partition labels, boundaries, and risk levels.
- Creation, reset, and cleanup procedures.
- Compatible environments or schemas.

Do not leave a column's meaning solely in its author's memory. For example, `amount` must specify units, currency, and whether it is pre- or post-discount.

### 3.2. Parameterized Dataset Example

~~~csv
case_id,cart_total_vnd,shipping_fee_expected_vnd,partition
SHIP-LOW,499999,30000,below-threshold
SHIP-AT,500000,0,at-threshold
SHIP-HIGH,500001,0,above-threshold
~~~

Testers can read the table to enter values into the UI. Automation can load each row as parameters. `case_id` preserves the link between test results and specific data cases.

A dataset is valid only when actual policy confirms the threshold, unit, and calculation. If discounts, taxes, or delivery zones affect outcomes, explicitly document which conditions are held constant.

### 3.3. Separate Logical Data from Environment IDs

A shared dataset should not hard-depend on an account ID existing only in staging A. Instead, describe the required logical role or state:

- Active customer.
- Permitted to place orders.
- Eligible shopping cart.
- Product in stock.

Each environment can map these logical roles to its own account or fixture IDs. The mapping must be verifiable and not alter test meaning.

### 3.4. Independent Data vs. Stateful Data

Classify data:

- **Immutable or read-only:** reference catalogs, fixed code tables, standard configs.
- **Freshly creatable:** accounts, orders, carts, import files.
- **Mutable or consumable:** inventory, quotas, balances, usage-limited codes, single-use tokens.

Immutable assets can be shared broadly. Mutable data typically requires namespaces, dedicated fixtures, or resets per execution.

### 3.5. Parameterize Instead of Duplicating

When multiple cases test the same rule with different data, parameterized templates reduce duplication. Each data row still needs an individual outcome to pinpoint which variant failed.

Do not merge cases with different goals, preconditions, or expected results just to shrink test ID counts. The aim is reusing common structure while retaining traceability per risk.

## 4. Creating and Managing Data per Run

A reusable dataset does not have to mean a shared database record. Keep a shared definition and instantiate dedicated data per run.

### 4.1. Per-Execution Fixtures

Workflow:

1. Read the dataset and identify its version.
2. Create a namespace keyed by execution ID.
3. Instantiate records per logical role.
4. Record the actual created IDs.
5. Verify preconditions.
6. Run manual or automated tests.
7. Collect evidence linked to the execution ID.
8. Clean up data by namespace or retain per investigation policy.

The same dataset can be used across environments while yielding different physical IDs. What matters is that actual data satisfies the same logical conditions.

### 4.2. Data Reset

Resetting fits when restoring resources to a standard baseline:

- Restoring account balances.
- Setting inventory to a defined count.
- Resetting a discount code's remaining uses.
- Deleting or closing test orders.
- Restoring feature flags or configuration.

Resets must be strictly scoped and affect only test-allocated data. Never reset an entire shared environment when multiple teams use it without coordination.

### 4.3. Avoid Order Dependencies

If test A consumes a quota and test B reuses the same code, B's result depends on whether A ran before or after. Solve this by:

- Issuing separate codes per test.
- Creating fresh fixtures per execution.
- Resetting quotas before each run.
- Running sequentially when a resource cannot be isolated.

Do not treat local machine run order as a suite contract. Pipelines may run in parallel or select tests in different orders.

### 4.4. Data for Manual Testing

Manual executors need clear, actionable instructions:

- Account or role to use.
- How to generate data or fixture IDs.
- Values to enter.
- Initial state to verify before starting.
- How to reset after testing.
- Sensitive values not to be shared.

Avoid asking testers to invent data from memory. A concise guide with dataset ID and expected state helps future runs stay reproducible.

## 5. Reusing Environment Profiles

Test environments need well-documented configurations so the same test can run on developer machines, integration environments, or pipelines.

### 5.1. Environment Profile

An environment profile may include:

- Environment ID and purpose.
- Base URL or service endpoints.
- Application and schema versions.
- Feature flags and business configs.
- Locale, timezone, and units.
- Authentication method and test roles.
- Real services, sandboxes, stubs, or mocks.
- Resources and limits.
- Data creation and cleanup procedures.

Never put passwords, tokens, or secrets directly into a profile. Profiles should only reference a secret store or secure environment variables.

### 5.2. Configuration as Code

Managing configurations as versioned code or files enables:

- Reviewing changes.
- Comparing across environments.
- Reproducing configurations.
- Detecting drift.
- Automatically spinning up ephemeral environments.

Example configuration without secrets:

~~~yaml
profile: staging-orders
application:
  baseUrl: https://staging.example.test
  build: 4.8.2
  schemaVersion: 2026.11.3
settings:
  locale: vi-VN
  timezone: Asia/Ho_Chi_Minh
  currency: VND
dependencies:
  payment: sandbox
  email: test-sink
  inventory: staging-service
data:
  fixtureVersion: orders-v3
  namespacePerRun: true
~~~

This structure is illustrative. Actual URLs, builds, schemas, and dependencies must come from project-managed config. A profile name does not prove the config was applied; verify actual runtime values.

### 5.3. Same Profile, Different Endpoints

A logical profile can be reused across environments by swapping endpoints and secret bindings. For instance, `orders-integration` and `orders-staging` share locale, currency, and feature flags while pointing to different endpoints.

Do not swap only the base URL if schemas, permissions, or downstream services differ. Every difference affecting outcomes must be documented and verified.

### 5.4. Ephemeral Environments

An ephemeral environment is created for a branch, pull request, or pipeline and torn down afterward. This isolates runs, reduces drift, and enables parallelism. Manage:

- Creation and readiness time.
- Image and schema versions.
- Seed data.
- Temporary endpoints and credentials.
- Artifacts to retain on failure.
- Cleanup even when a pipeline is canceled.

## 6. Bridging Manual and Automated Environments

Manual and automated testing can share logical profiles while having different operational needs.

### 6.1. What Should Be Shared

- Dataset IDs, schemas, and expected results.
- Requirements/test conditions.
- User roles and required permissions.
- Feature flags, locales, and timezones.
- Data creation/reset rules.
- PASS/FAIL criteria and status codes.
- Evidence structures and run metadata.

### 6.2. What Needs Adaptation

- How login or tokens are obtained.
- Opening UI vs. calling APIs.
- Waiting for asynchronous states.
- Capturing screenshots vs. collecting logs.
- Cleaning up data after actions.
- Passing parameters into tools or frameworks.

Do not force manual testers to use automation syntax, nor force scripts to interpret natural-language instructions. Both modes should share meaning and contracts, then use appropriate adapters.

### 6.3. Example of the Same Test Condition

Requirement: a valid discount code applies when the order reaches the 500,000 VND threshold.

| Component | Manual | Automated |
| --- | --- | --- |
| Dataset | Select row SHIP-AT | Load parameters for SHIP-AT |
| Setup | Log in, create cart via UI or fixture | Call fixture API or seed |
| Act | Enter code and click Apply | Send apply-coupon request |
| Assert | Observe discount and total | Check response and saved state |
| Evidence | Screenshot, cart ID, notes | Request/response, logs, assertions |
| Cleanup | Delete cart per guide | Namespace-based cleanup |

Both modes may inspect different layers. Manual UI checks can catch display issues; API automation verifies contracts and persisted data. State scope explicitly rather than treating them as completely equivalent.

## 7. Standardizing Evidence for Comparison

Evidence is valuable only when its origin, conditions, and supported conclusion are clear.

### 7.1. Minimum Metadata

Each execution should record:

- Execution ID.
- Test ID and dataset ID/version.
- Environment profile/version.
- Build or commit.
- Timestamp and timezone.
- Executor (person or automation runner).
- Actual result and status.
- Expected result or oracle reference.
- Artifact references: logs, screenshots, traces, requests/responses.
- Defect ID if applicable.

Metadata lets you compare manual and automated results without confusing runs.

### 7.2. Evidence by Test Type

| Evidence | Manual | Automated |
| --- | --- | --- |
| Inputs | Record dataset ID and entered values | Save parameters or requests |
| Actual result | Record observations, screenshots | Assertion output, responses |
| State | Record before/after states | Queries or API readbacks |
| Environment | Select profile and record build | Runner stores profile/build |
| Time | Timestamp and timezone | Automatic timestamp |
| Failures | Description, repro steps, screenshots | Stack trace, logs, traces |

Do not require screenshots for every test. Pick evidence suited to the verified behavior. Screenshots do not replace structured data when comparing amounts, states, or requests.

### 7.3. Never Overwrite Evidence

Each execution needs its own folder or artifact ID. Do not write every outcome to `latest.log` if parallel pipelines can overwrite it. A structure like this can be used:

~~~text
artifacts/
  RUN-2026-12-14-001/
    manifest.json
    input.json
    actual-response.json
    application.log
    trace-link.txt
    screenshot.png
  RUN-2026-12-14-002/
    manifest.json
    input.json
    actual-response.json
    application.log
~~~

This example illustrates organization. Real artifacts must follow retention and access-control policies.

### 7.4. Link Evidence to Conclusions

Every FAIL conclusion should point to specific actual and expected results. Every PASS conclusion should identify tested conditions and scope. If evidence is missing or the environment is blocked, use BLOCKED or document limitations instead of guessing.

## 8. Reusing Evidence and Data When Converting Manual Tests to Automated

Converting a manual test to automation is more than translating clicks into scripts. Preserve goal, data, oracle, and evidence.

### 8.1. Conversion Workflow

1. Pick a manual test with a clear goal and expected result.
2. Identify needed data, state, and environment.
3. Standardize the dataset and fixtures.
4. Identify which actions can be automated.
5. Select equivalent or stronger observation points.
6. Write automation and link the same Test ID or variant ID.
7. Run both modes under the same logical conditions.
8. Compare actual results and evidence.
9. Document what only manual or only automation can verify.

### 8.2. Preserve the Oracle

If the manual test expects a 540,000 VND total, automation must use the same independent calculation rule. Do not let the script read actual results from the UI and treat them as expected results.

### 8.3. Individual Steps Need Not Be Identical

A human tester may observe a UI notification while automation checks API responses and database state. Different observation points can complement evidence, yet you must specify which attribute each proves.

If the goal is usability, an API test cannot replace observing user interaction. If the goal is data integrity, a screenshot may be insufficient.

## 9. Versioning and Compatibility of Reusable Assets

Datasets, environment profiles, and evidence schemas evolve over time. Without versioning, a test can silently run against different data or configurations.

### 9.1. Versioning Datasets

Increment versions when changing:

- Field structures or data types.
- Value semantics.
- Preconditions.
- Expected results.
- Creation or reset rules.

Label or description edits that do not affect semantics may not require a major version bump, depending on team conventions. What matters is knowing which version an execution used.

### 9.2. Versioning Environments

Record build, schema, image, config, and dependency versions. Environment profiles can carry their own versions, yet each execution must still store the actual deployed versions.

### 9.3. Versioning Evidence Schemas

If report formats change, preserve readability for old artifacts or provide migration steps. Do not rename fields in ways that break querying historical data without migration.

### 9.4. Backward Compatibility

When a new dataset adds fields, older automation may not recognize them. You can:

- Keep new fields optional temporarily.
- Create a new version and declare compatible test runners.
- Update adapters or validators.
- Fail fast explicitly when incompatible.

Avoid silently ignoring unknown fields if they could affect expected results.

## 10. Portability Between Machines and Pipelines

Reusable assets should avoid implicit dependencies on an individual's workstation.

### 10.1. Avoid Local Configuration

Do not hardcode:

- Personal directory paths.
- Fixed ports prone to collisions.
- Usernames or passwords.
- Endpoints existing only on one machine.
- Default machine timezone.
- Data files unmanaged in the repository.

Use environment variables, profiles, and managed secret bindings. Document required values and how to verify them.

### 10.2. Standardize Runtime

Record runtime, dependency, and browser versions as needed. Versioned containers or toolchains reduce discrepancies between developer machines and CI.

### 10.3. Paths and Encoding

Datasets should use explicit encoding, typically UTF-8, and paths relative to the workspace or artifact root. Test Unicode characters, newlines, and delimiters when data spans multiple operating systems.

### 10.4. Re-runnability

A run should be reproducible via a manifest containing:

- Dataset ID/version.
- Environment profile/version.
- Build and test code versions.
- Parameters.
- Random seed if applicable.
- Clock/timezone if applicable.
- Safe account or fixture references.

No need to dump every environment variable; store only variables affecting behavior and containing no secrets.

## 11. Security and Access Control for Shared Assets

Reusable assets are often accessed by multiple people or pipelines, so data risk scales with sharing scope.

### 11.1. Synthetic and Anonymized Data

Prefer synthetic data or de-identified data. Retain properties needed for testing—such as length, distribution, relationships, and boundaries—without keeping real personal data unnecessarily.

### 11.2. Secrets and Credentials

Never store passwords, API keys, tokens, cookies, or private keys in datasets, environment profiles, or evidence. Use secret stores and least-privilege access. Logs must mask sensitive values.

### 11.3. Authorization

Separate permissions to:

- Read shared datasets.
- Create fixtures in environments.
- Run tests with side effects.
- Delete or reset data.
- Read artifacts containing sensitive details.

Not everyone authorized to read test results needs permission to wipe data or alter environment profiles.

### 11.4. Retention and Cleanup

Define retention periods for datasets, snapshots, logs, and screenshots. Retain evidence needed for investigations per policy; delete obsolete artifacts and revoke temporary credentials.

## 12. Measuring Reuse Effectiveness

Reuse is not judged solely by how many times a file is referenced. Weigh benefits against maintenance costs.

### 12.1. Trackable Metrics

- Number of tests sharing a dataset or environment profile.
- Fixture creation success rate.
- Rate of flaky tests caused by data or environment issues.
- Setup and cleanup duration.
- Share of artifacts with complete metadata.
- Frequency of detected drift or stale datasets.
- Time to reproduce defects after report receipt.
- Number of tests impacted when modifying a shared asset.

### 12.2. Guard Against Over-Reuse

One giant dataset shared by hundreds of tests can become a single point of failure. An environment profile packed with special-case conditions becomes hard to understand and maintain. An overly complex evidence template causes executors to skip fields.

Split assets when goals, states, lifecycles, or access rights differ. Share genuinely stable parts—do not share merely to reduce file counts.

### 12.3. Evaluating Stability

Track failure rates caused by:

- Fixture creation failures.
- Mutated data.
- Environment drift.
- Expired credentials.
- Uncollected artifacts.
- Incompatible adapters between manual and automation.

If these rates are high, the problem likely lies in the reusable asset foundation rather than product logic.

## 13. Running Example: Sharing Access-Control Test Data

Requirement: users may view only profiles within their own tenant; tenant admins may view profiles within that tenant; users from another tenant are denied access.

### 13.1. Logical Dataset

| Dataset ID | Role | Tenant | Profile | Expected |
| --- | --- | --- | --- | --- |
| ACL-OWNER | User | TENANT-A | PROFILE-A1 | Allow |
| ACL-ADMIN | Tenant admin | TENANT-A | PROFILE-A2 | Allow |
| ACL-CROSS | User | TENANT-B | PROFILE-A1 | Deny |
| ACL-NO-ROLE | No valid role | TENANT-A | PROFILE-A1 | Deny |

IDs are synthetic data. Each environment can instantiate separate records and accounts while preserving identical roles, tenants, and logical relationships.

### 13.2. Environment

- Test environment API endpoints.
- Tenant isolation enabled.
- Synthetic accounts with exact roles.
- Compatible database schema.
- Logs include request IDs and tenant context.
- No production data.

### 13.3. Manual Execution

1. Log in as TENANT-A user.
2. Open PROFILE-A1 and verify access is allowed.
3. Log in as TENANT-B user.
4. Attempt to access PROFILE-A1.
5. Record response, request ID, and outcome.

### 13.4. Automated Execution

1. Load the same logical dataset into per-run isolated fixtures.
2. Issue tokens matching roles and tenants.
3. Send profile read requests.
4. Assert response and verify no profile content leaks on denial.
5. Save masked request/response logs.

### 13.5. Comparing Evidence

Both execution modes must link to the same dataset ID and requirement. UI evidence may show the page does not display the profile; API evidence may show the denial code and empty payload. Both complement each other.

If the manual environment has tenant isolation enabled while automation accidentally uses a different profile, results cannot be directly compared. Environment profiles and manifests must record the actual active configuration.

## 14. Test Asset Manifest Template

A manifest can link data, environment, and evidence for an execution:

~~~yaml
executionId: RUN-2026-12-14-001
testId: ACL-CROSS-TENANT-01
requirementId: REQ-ACCESS-07
executionMode: manual | automated
dataset:
  id: access-control-fixtures
  version: 2
  caseId: ACL-CROSS
environment:
  profile: staging-access
  version: 4
  applicationBuild: <commit-or-digest>
  schemaVersion: <schema-version>
  timezone: Asia/Ho_Chi_Minh
runner:
  identity: <tester-or-ci-job>
  toolVersion: <tool-version>
result:
  status: PASS | FAIL | BLOCKED | NOT_RUN
  expectedReference: REQ-ACCESS-07
  actualSummary: <observed-result>
evidence:
  requestId: <request-id>
  artifacts:
    - <safe-artifact-reference>
  defectId: <optional-defect-reference>
~~~

The manifest is an illustrative structure, not a mandatory standard. Never record tokens, passwords, or personal data here. For manual runs, runner may be the human executor; for automation, it may be a CI job or agent.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Sharing a single mutable record | Tests interfere with each other | Use per-execution fixtures or resets |
| Datasets without schemas | Users interpret fields differently | Document types, units, domains, and expected results |
| Expected results duplicated across places | Manual and automation diverge | Use a versioned authoritative rule source |
| Environment profiles containing secrets | Credentials exposed when shared | Reference a secret store |
| Recording only environment name | Unknown actual build and config | Store profile version, build, and schema |
| Evidence lacking execution ID | Hard to trace and easily overwritten | Assign unique IDs and artifact folders per run |
| Relying only on screenshots | Missing structured data for debugging | Capture requests, responses, logs, or state |
| Automating while changing the oracle | New test no longer checks same goal | Keep confirmed requirements and expected results |
| Overly broad fixture sharing | Small edits break many suites | Split by goal and lifecycle |
| Unversioned datasets | Historical results cannot be reproduced | Attach dataset version to each execution |
| Not checking for drift | Results differ between workstation and pipeline | Compare actual runtime configurations |
| Keeping artifacts indefinitely | Increases security risk and cost | Set retention and cleanup policies |

## 16. Pre-Publish Checklist for Reusable Assets

1. **Goal:** Which requirement, test condition, or risk does the asset link to?
2. **Semantics:** Are data and expected results clearly defined?
3. **Schema:** Are types, units, nullability, and constraints documented?
4. **Identifiers:** Do datasets, profiles, and executions have stable IDs?
5. **Versioning:** Are versions tracked and compatible with build/schema?
6. **Isolation:** Is mutable data created per run or safely reset?
7. **Environment:** Can actual config be verified and reproduced?
8. **Manual/automated:** Can both modes share identical semantics and oracles?
9. **Evidence:** Do artifacts have metadata, timestamps, and test links?
10. **Security:** Are secrets and personal data protected?
11. **Portability:** Do assets run across other machines and CI?
12. **Maintenance:** Who owns and updates the asset when requirements change?
13. **Retention:** Are retention limits and cleanup procedures defined?
14. **Limitations:** Are unsimulated or untested conditions documented?

## 17. Self-Check Exercise

A testing team is testing the login feature. The manual team shares one account with the password stored in a spreadsheet. Automation uses that exact account too. After each login attempt, the system increments a failed-attempt counter and may lock the account. Screenshots are saved under the same filename `login-result.png`, so runs routinely overwrite each other. Manual and CI environments use two different feature-flag versions.

Propose how to reorganize data, environments, and evidence so both modes can reuse assets without interfering with each other.

<details>
<summary>Suggested answer</summary>

- Create a logical dataset describing states: active account, locked account, valid password, and wrong password. Never store real passwords in spreadsheets.
- Provision isolated fixtures per execution or reset counters and lock states before runs. Do not let manual and automation mutate the same mutable account concurrently.
- Use a secret store for test credentials; restrict permissions and lifetimes.
- Create versioned environment profiles recording actual feature flags and build/schema. Only compare outcomes when configs affecting login are compatible.
- Share the same requirement, dataset ID, expected result, and test ID across both modes; use separate adapters for UI and API actions.
- Give every run a unique execution ID. Store screenshots, requests/responses, logs, and traces in isolated folders or artifact stores without overwriting.
- Record executor or CI job, timestamp, timezone, profile version, and result.
- Define safe cleanup/reset and artifact retention; do not delete evidence needed for active investigations.

</details>

## Key Takeaways

Effective reuse means sharing definitions, rules, configurations, and evidence structures while isolating per-run state. Datasets need schemas, goals, expected results, and versions; environments need verifiable profiles; evidence needs execution IDs, provenance, and dedicated artifacts. Manual and automated testing should share meaning and oracles while using tailored adapters and observation points. Avoid sharing mutable data, hardcoding local settings, or overwriting evidence. Every reusable asset needs a clear owner, boundaries, security policy, and maintenance lifecycle.
