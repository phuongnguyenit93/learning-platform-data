# Preparing Test Cases, Data, and Preconditions Before Execution

Manual test execution begins before the tester clicks a button, sends a request, or interacts with the interface. If the expected result of a test case is unclear, the data is in the wrong state, the environment is running the wrong build, or an account lacks permissions, the obtained results will be difficult to evaluate and hard to reproduce. Good preparation helps testers focus on the behavior to verify, reduces time spent handling environment issues, and produces evidence reliable enough for reporting.

In test operations, preparation must connect the test case with requirements, the build, environment, data, accounts, dependencies, and evidence collection methods. Each run needs a clear baseline so others can understand what was tested, under what conditions, and on what criteria conclusions were based.

## 1. Objectives of the Preparation Step

Before executing a test case, the tester needs to be able to answer these questions:

- Which test case will be run, and which design version is in effect?
- Which requirement or acceptance criteria are being verified?
- Which build, environment, and configuration must be used?
- What must the initial state of the system be?
- Which accounts, roles, data, and dependent services are needed?
- Can the test steps be executed safely and repeatably?
- Where is the expected result observed, and what evidence needs to be saved?
- If the test fails, which resources must be preserved for investigation and which data needs cleanup?

Preparation is complete when the necessary conditions have been verified, unclear points have been resolved or recorded, and the tester can begin without guessing business rules or data states.

## 2. Selecting the Right Test Case and Confirming the Baseline

### 2.1. Defining the Scope of the Run

First, identify the objective of the run: verifying a specific change, verifying a bug fix, running a post-deployment smoke test, performing regression, or running acceptance testing. The objective determines which test cases to select and the level of preparation required.

For each test case, record at a minimum:

- Test case ID and title describing the behavior to verify.
- Version or revision of the test case.
- Related requirement ID, user story, defect, or acceptance criteria.
- Priority, risk level, and test type.
- Owner or team who can explain the business logic.
- Current status: active, draft, deprecated, or equivalent status.

Do not run a test case that has been superseded or is awaiting clarification without recording the decision. If a test case is modified after the test run has started, it must be clear which revision the execution used.

### 2.2. Reading the Entire Test Case Before Acting

Read the test case from start to finish to understand the business flow, preconditions, data, execution steps, expected results, and postconditions. Do not just read the test title or the first step and improvise the rest while running.

Check the following:

- Whether preconditions can be verified before starting.
- Whether each step has a clear action, a single main point, and a logical order.
- Whether input data is specified or has data generation rules.
- Whether expected results can be observed, measured, or cross-checked.
- Whether intermediate checkpoints and the final state are specified.
- Whether postconditions, cleanup, or state restoration requirements are specified.
- Whether necessary links to documentation, API contracts, data samples, or reference images are included.

If a step says "verify normal operation" or "confirm data is accurate," clarify what is observed and what values are considered correct. Testers should not define expected results on behalf of the requirement owner.

### 2.3. Cross-Checking Requirements and Acceptance Criteria

Ensure the test case actually verifies the assigned criteria. A test can run through all steps and still fail to verify the right requirement if an important assertion is missing.

For example, the requirement "users must not view orders belonging to another tenant" requires data belonging to at least two tenants and a cross-tenant access attempt. Simply logging in as one user and confirming the order list displays is insufficient to prove tenant boundaries.

If requirements, test cases, and design documents conflict, pause the affected part and ask the authorized owner to confirm the baseline. Record the question, the responsible person, and the decision so subsequent runs use the same basis.

### 2.4. Determining Priority and Execution Order

When there are multiple test cases, prioritize them by objective and risk: critical flows, recent changes, fixed bugs, dependencies needing confirmation, and tests that may modify data. Check tests with interdependent preconditions to avoid running them out of order.

If one test creates data that a subsequent test needs to use, explicitly record the relationship and how to identify the created data. Avoid relying on the tester remembering an ID or state from the previous run.

## 3. Confirming Build, Environment, and Configuration

Manual results are meaningful only when the exact software and configuration under test are known.

### 3.1. Verifying the Build or Application Version

Record the build ID, version, commit SHA, or artifact digest if provided by the system. Cross-check against the release or test plan. If the application has an About page, a version endpoint, or build information in logs, use that source to confirm the actual version running.

Do not rely solely on the environment name or a green pipeline label. The environment may not have been updated yet, some services may be running an older build, or a deployment rollout may not be complete.

For multi-service systems, record the versions of services that directly affect the test. If the test verifies integration between the application and an external service, record the sandbox version or API contract in use when possible.

### 3.2. Confirming the Correct Environment

Select an approved profile such as QA, staging, or a dedicated test environment. Verify the base URL, tenant, namespace, or environment identifier through a trusted source.

Before any operation that can create, modify, or delete data, confirm the endpoint belongs to a test environment. For destructive tests, safeguards must be in place to prevent accidentally calling production—such as hostname allowlists, controlled environment profiles, or clear UI labels.

Do not infer the environment solely from UI colors or browser tab titles. Cross-check the hostname, build information, and selected profile.

### 3.3. Checking Configuration That Can Affect Results

Verify the values relevant to the test case:

- Feature flags and the user/tenant scope applied.
- Locale, timezone, date/time format, and currency unit.
- Dependent service endpoints, sandboxes, and mock services.
- Timeouts, retries, data limits, or business thresholds.
- Roles, access permissions, and authentication modes.
- Browser, operating system, device, and client application version.
- Logging or tracing configuration needed to collect evidence.

If configuration changes during the test run, record the timestamp and affected scope. Do not merge results from two different configurations without distinguishing them.

### 3.4. Checking Environment Readiness

Before interacting with the system, confirm:

- The application and dependent services have an appropriate health status.
- Deployment or rollout has completed.
- Required databases, queues, caches, or sandboxes are accessible.
- No environment incident is affecting the test area.
- System clock, timezone, and time data are appropriate if the test is time-dependent.
- No maintenance or background job is modifying data during the run.

A passing health check does not prove all business flows are ready. If a test needs a specific service, check that exact dependency instead of only checking the application homepage.

## 4. Preparing Test Data

Data determines whether the test can traverse the intended execution branch. A good dataset must represent the case under test, have a defined initial state, and not rely on random data existing in the environment.

### 4.1. Identifying Required Data from Preconditions

Read each precondition and translate it into a concrete data list. For example:

- An active, unlocked account.
- An account with a specific role or permission.
- An order in pending payment status.
- A product in stock and permitted for sale.
- An unconfirmed transaction or one with a defined outcome.
- An effective date within the range under test.
- A properly configured tenant or organization.

For each data item, identify the source: read-only standard fixtures, data created fresh for the test run, copies from anonymized snapshots, or data entered by the tester. Do not use real production data without proper approval and safeguards.

### 4.2. Designing Data to Match the Test Objective

Choose data that clearly exercises the branch under test. A test verifying a quantity limit should have values just below, equal to, and just above the limit if the design requires it. Access control tests need both an authorized account and an unauthorized account. Duplicate data handling tests need two operations using the same business identifier under the defined conditions.

Do not create excessive unrelated data. Minimal data makes results easier to explain and reduces the chance of an out-of-scope factor affecting the test.

### 4.3. Using Unique and Traceable Data

When a test creates new records, use run-specific or test-case-specific identifiers to make them easy to find and clean up. For example, a reference code can include a test prefix and the run ID; test emails can use a dedicated test domain; correlation IDs can be stored in the test run record.

Do not share the same order code, username, or email address across multiple parallel tests if operations can mutate each other's state. If an account pool must be used, confirm the account has been granted an exclusive lease and reset before use.

### 4.4. Checking Data State Before Running

Do not just check that data exists; verify its state. For example, an existing account that is locked does not satisfy the precondition "active account." An existing order that is already paid is unsuitable for testing a success callback on a pending transaction.

Use an admin UI, read API, approved query, or fixture setup to verify. Record the data ID and required state. If data must be modified, do so through an approved mechanism and keep a record of the change.

### 4.5. Preparing Boundary and Negative Data

For boundary/negative tests, clearly define valid, invalid, and boundary values. For example:

| Data Type | Cases to Consider |
|---|---|
| String | Empty, whitespace-only, min/max length, Unicode characters, or unsupported characters. |
| Number | Negative, 0, lower/upper bounds, decimals, and out-of-range values. |
| Date/Time | Leap day, day boundaries, timezone, expiration times, and daylight saving transitions if applicable. |
| Email/Identifier | Invalid format, duplicates, uppercase/lowercase, and whitespace. |
| State | Valid state transitions, forbidden state transitions, and repeated operations. |
| File | Supported/unsupported formats, boundary sizes, filenames, and empty content. |

Use only cases relevant to the requirements and design. Do not invent unconfirmed business rules.

### 4.6. Defining Reset Procedures and Data Postconditions

Before running, know which data will be created, modified, or deleted and how to restore the environment to the desired state. For manual tests, postconditions might involve deleting records created by the run, releasing account leases, restoring fixtures, or flagging resources to retain for investigation.

Do not delete data based solely on generic names or creation timestamps. Verify ownership by run ID, test case ID, tenant, or resource identifier. If unsure who owns the data, do not delete it automatically.

## 5. Preparing Accounts, Roles, and Access Permissions

A test may require multiple different roles. Using the wrong account can cause the test to fail before reaching the target behavior or produce a false positive.

### 5.1. Listing Accounts by Role

Example for a purchasing flow:

| Account Alias | Role | Purpose |
|---|---|---|
| `qa-buyer-01` | Buyer | Create cart and place order. |
| `qa-support-01` | Support | Look up orders with support permissions. |
| `qa-admin-01` | Admin | Test admin actions if required by the test. |
| `qa-unauthorized-01` | No access | Verify access is denied. |

Aliases are example identifiers, not credentials. Passwords, tokens, and verification codes must be provisioned through the organization's security mechanism and never written into test cases or reports.

### 5.2. Checking Account Status and Permissions Before Running

Confirm the account:

- Is active, not locked or expired.
- Has the right role, group, and tenant.
- Can log in via the required authentication method.
- Does not require an unexpected password change or extra verification.
- Is not being used by another test run if state can be mutated.
- Has the minimum permissions required for the test case.

For authorization tests, prepare both authorized and unauthorized accounts. Do not use admin for all cases because it masks access control bugs.

### 5.3. Checking Sessions and Authentication Devices

If the test requires a browser, mobile device, MFA, or client certificate, confirm the device and authentication method are ready. Each worker should have a separate browser context/profile to avoid sharing cookies and sessions. If MFA is required, identify how to receive approved test codes; do not record one-time codes or secrets in evidence.

## 6. Checking Dependencies and External Conditions

Manual tests may depend on external services, mock servers, synchronized data, or background jobs. Without checking beforehand, testers may mistake a dependency failure for a product defect.

### 6.1. Listing Dependencies

Record the systems required for the test:

- Relevant APIs or microservices.
- Databases, caches, message brokers, and object storage.
- Email/SMS sandboxes, payment gateway sandboxes, or webhook receivers.
- Mock/stub services and contract versions.
- Device farms, browser grids, or physical devices.
- Data synchronization services, schedulers, or background workers.

For each dependency, record the endpoint/profile, how readiness is verified, the owner, and the action to take when unavailable.

### 6.2. Checking Synchronization Status and Background Jobs

An operation may be processed asynchronously. For example, after creating an order, the system needs a worker to process a message before updating the status. The test must specify the wait condition and a reasonable timeout.

Do not use a fixed sleep duration as proof that a task has completed. Wait for an observable condition such as a record status, callback, event, or API result. If the timeout expires, record the actual state and relevant logs.

### 6.3. Checking Network and Accessibility

Confirm the runner or test machine can reach the required endpoints, DNS resolves properly, and proxies and TLS certificates are valid. For tests with write/delete operations, check that the endpoint is on the test environment allowlist.

If a dependency is unavailable, do not silently substitute another service. Changing a sandbox, mock, or endpoint can alter behavior and invalidate the test result.

## 7. Preparing Tools and Observation Means

Testers need tools to execute actions, observe results, and collect evidence.

### 7.1. Execution Tools

Depending on the test case, prepare:

- Supported browser and version.
- Mobile app, device, and OS version.
- Organization-approved API client or request sender.
- Read-only data query tools or admin interfaces.
- Access to logs, dashboards, tracing, or the defect tracking system.
- API contracts, schemas, sample files, and business guidelines.

Check tool versions and configurations. Do not install or change extensions, proxies, or certificates mid-run without recording it.

### 7.2. Evidence Collection Tools

Determine storage locations in advance:

- Screenshots or videos for UI issues.
- Credential-redacted requests/responses for API issues.
- Logs and traces tagged with a correlation ID.
- Record IDs, before/after states, and timestamps.
- Browser console, network logs, or mobile logs when needed.
- Test run ID, test case ID, and defect ID.

Verify write permissions to the storage location and file naming conventions. For example:

```text
evidence/
  run-1842/
    TC-PAY-021/
      step-03-payment-request.json
      step-03-result.png
      application-log.txt
```

Do not store passwords, tokens, cookies, private keys, or unnecessary personal data in evidence. If a screenshot or trace contains sensitive data, mask or remove it before sharing.

### 7.3. Time Synchronization and Correlation

If correlating multiple log sources, check timezones and system clocks. Use a correlation ID or transaction ID to link events across UI, API, and backend. Record timestamps with timezone information rather than ambiguous local times.

## 8. Verifying Preconditions and Initial State

Preconditions must be checked immediately before execution, not merely checked off in documentation. State can change between preparation and execution.

### 8.1. Turning Preconditions into Verification Steps

For example, the precondition "order is in pending payment status" should be turned into concrete verification actions:

1. Look up the order by the prepared ID.
2. Confirm the order belongs to the right tenant and account.
3. Confirm the current status is `PENDING_PAYMENT`.
4. Confirm no successful transaction is associated with it.
5. Record the order ID and verification timestamp.

Do not proceed with the test if the state is wrong. If manually adjusting the state to satisfy a precondition, it must be permitted by the test design and recorded as a preparation step.

### 8.2. Independent Verification When Possible

For critical tests, use a verification source appropriate to the layer under test. For example, order status displayed in the UI can be cross-checked against the API or backend data using an approved tool. Do not use the same source that might contain a display bug to both generate and conclude the result if the test requires verifying actual data.

However, do not access the database directly if the plan or permissions forbid it. Use approved observation sources and clearly state which source was used to draw conclusions.

### 8.3. Defining Stop Conditions Before Starting

Pause the test case if:

- The build or environment does not match the baseline.
- Preconditions are not met or data is in the wrong state.
- The account lacks permissions or is in use by another run.
- A critical dependency is unavailable.
- Expected results are ambiguous or conflict with requirements.
- There is a risk of impacting production or out-of-scope data.
- Evidence collection tools or permissions are not ready for tests requiring mandatory evidence.

Record the blocked reason and owner. Do not mark a test as fail if the target behavior could not be executed due to unmet preparation conditions; use blocked/not run status per project conventions.

## 9. Preparing Execution Approach and Evaluation Criteria

### 9.1. Splitting Steps into Actions and Observation Points

Each step should clearly state the action and the observation point. For example:

| Step | Action | Observation Point |
|---|---|---|
| 1 | Log in using the prepared buyer account. | User enters the right tenant and sees the right role. |
| 2 | Open a product with verified inventory. | Price, status, and quantity match prepared data. |
| 3 | Add the product to the cart. | Cart displays the right SKU and quantity. |
| 4 | Create the order. | System returns order ID and expected initial status. |
| 5 | Perform the payment action per the test case. | Transaction and order statuses change per acceptance criteria. |

Do not combine multiple actions into a single step if each action has an independently verifiable result. This helps pinpoint the exact step where deviation first occurred when a test fails.

### 9.2. Defining Observable Expected Results

Expected results should describe specific values, states, messages, events, or behaviors. For example:

- "HTTP response returns status `201` and body contains a non-empty `orderId`."
- "Order transitions from `PENDING_PAYMENT` to `PAID`."
- "Unauthorized user receives an access denied message and cannot view another tenant's data."
- "When resending the same callback, the system does not create a duplicate transaction or order."

Avoid subjective phrases such as "fast," "pretty," or "works well" unless an agreed criterion or rating scale exists.

### 9.3. Defining How to Record Unexpected Results

Before running, know how to record:

- Pass: all critical results match criteria.
- Fail: test steps were executed, but actual results are incorrect.
- Blocked: cannot execute due to environment, permissions, data, or dependencies.
- Not run: test was not executed in this run.
- Inconclusive: results were observed, but evidence or conditions are insufficient to conclude.

Status names may differ by test management tool. The key is distinguishing product defects from conditions that prevent testing.

## 10. Example: Preparing a Payment Test Case

Suppose a test case needs to verify that a successful payment callback updates exactly one order. Before interacting with the system, the tester prepares as follows.

**Test Case and Baseline**

- Test case ID: `TC-PAY-021`.
- Requirement: `REQ-PAY-014`.
- Objective: a successful callback updates transaction and order statuses without creating duplicate records.
- Build: obtain Build ID and commit SHA from the approved release record.
- Environment: QA, with both the application endpoint and payment sandbox under the QA profile.

**Data and Accounts**

- Account alias `qa-buyer-01`, buyer role, active, and belonging to the test tenant.
- A product `SKU-TEST-01` in stock with confirmed pricing.
- A new order or run-specific fixture in `PENDING_PAYMENT` status.
- No successful transaction linked to the order yet.
- Unique transaction ID and idempotency key for the test run.

**Conditions and Dependencies**

- Payment sandbox is active and callback URL points to QA.
- Feature flag for the new callback handler version is set per the test plan.
- Callback processing worker and related queue are ready.
- Tester has permission to view logs by correlation ID.
- Storage location is ready for redacted requests/responses and required screenshots.

**Pre-Checks**

1. Confirm the application build ID matches the baseline.
2. Confirm hostname belongs to QA and payment provider is sandbox.
3. Log in with the account alias and confirm tenant/role.
4. Look up the order, confirm `PENDING_PAYMENT`, and confirm no successful transaction exists.
5. Record the order ID, timestamp, and run ID in the test execution record.

**Results to Evaluate**

- Callback is accepted per the integration contract.
- Transaction transitions to success status.
- Order transitions to paid status.
- Only one transaction/order corresponds to the same processing identifier.
- Logs and evidence can be linked via correlation ID.

If any precondition fails, do not proceed with sending the callback. Mark the test as blocked and state which condition is not ready. If the test fails after execution, preserve the necessary IDs and evidence before cleaning up run-owned data.

## 11. Manual Test Run Preparation Sheet

The template below can be used to prepare a manual run. Bracketed placeholders should be replaced with actual values from the test management and release systems.

```yaml
test_run:
  id: "<test-run-id>"
  objective: "<run-objective>"
  tester: "<executor-or-team>"
  planned_at: "<timestamp-with-timezone>"

baseline:
  test_case_id: "<test-case-id>"
  test_case_revision: "<revision>"
  requirement_ids:
    - "<requirement-id>"
  build_id: "<build-id>"
  commit_sha: "<commit-sha>"
  environment: "<qa/staging/...>"
  config_revision: "<config-revision>"

preconditions:
  - "<initial-state-to-verify>"

accounts:
  - alias: "<account-alias>"
    role: "<role>"
    tenant: "<tenant-id-or-alias>"

test_data:
  - id: "<data-id>"
    state: "<expected-initial-state>"
    owner_run_id: "<test-run-id>"

dependencies:
  - name: "<service-or-sandbox>"
    readiness: "<verification-method>"

tools:
  browser_or_client: "<tool-and-version>"
  evidence_location: "<approved-evidence-location>"
  defect_tracker: "<approved-tracker>"

execution:
  steps_revision: "<test-case-revision>"
  expected_results_confirmed: false
  cleanup_plan: "<cleanup-or-retention-reference>"

readiness:
  build_verified: false
  environment_verified: false
  data_verified: false
  accounts_verified: false
  dependencies_verified: false
  evidence_ready: false
  decision: "<READY/BLOCKED>"
  blocker: "<none-or-description>"
```

Do not include passwords, tokens, cookies, or secrets in the sheet. Use account aliases and secret references per policy. The `false` fields must be updated only after actual verification—do not mark ready merely because the fields are filled in.

## 12. Checklist Before Starting Execution

### Test Case and Baseline

- [ ] Objective, scope, and test case ID identified.
- [ ] Full test case read and active revision confirmed.
- [ ] Requirements/acceptance criteria linked.
- [ ] Steps and expected results are clear and observable.
- [ ] Ambiguities or contradictions confirmed.

### Build, Environment, and Configuration

- [ ] Actual build ID/commit or version matches baseline.
- [ ] Correct environment selected and endpoint confirmed.
- [ ] Feature flags, locale, timezone, and related settings are correct.
- [ ] Application and required dependencies are ready.
- [ ] No environment incidents or maintenance affecting the test.

### Data and Accounts

- [ ] Data has the right initial state and traceable identifier.
- [ ] Boundary/negative data matching the test objective is prepared.
- [ ] No production or out-of-policy personal data is used.
- [ ] Accounts are active, have the right role/tenant, and are not occupied by another run.
- [ ] Session, browser context, or authentication device is ready.
- [ ] Cleanup/reset plan exists and data to preserve on failure is identified.

### Tools, Dependencies, and Evidence

- [ ] Browser/client/device matches required version and configuration.
- [ ] External services, mocks/sandboxes, and background jobs are ready.
- [ ] Access to required logs, dashboards, and inspection tools is available.
- [ ] Evidence location is writable with appropriate access permissions.
- [ ] Correlation ID, timestamp, and evidence naming conventions are clear.
- [ ] Defect reporting process and distinction between fail vs. blocked/not run are clear.

Begin only when all mandatory items in the test case and test plan pass. If an approved exception exists, record its scope, approver, and impact on conclusions.

## 13. Handing Off from Preparation to Execution

After preparation, the tester should have a concise record to begin execution and allow others to resume if needed. The record should state the test case/revision, run ID, build, environment, data and account aliases, verified preconditions, dependencies, evidence location, and cleanup plan.

During execution, update each step's result as soon as it is observed, record actual values, and link evidence. Do not wait until the end of the session to recall all actions. If the environment or data changes mid-run, record the timestamp and evaluate whether previously executed steps need to be re-run.

Systematic preparation turns manual testing into a controlled and traceable activity. When test cases are clear, data is in the right state, the environment is confirmed, and evidence collection is ready, test results provide a solid basis for analysis, defect reporting, and next-step decisions.
