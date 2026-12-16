# Assumptions and Conditions Preventing a Test Case from Proceeding

> **Assertions and Observation** — Lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. During test execution, testers temporarily accept certain conditions as true without confirmed evidence. Those conditions are assumptions. If an assumption is wrong—or if a precondition, test data, access permission, or dependent service is unavailable—the test may lack the basis to run or conclude. This lesson explains how to identify and record assumptions, verify readiness conditions, distinguish blocked tests from failed tests, handle mid-run condition changes, and preserve evidence to decide whether to continue, stop, or rerun.

## Learning Objectives

After this lesson, you will be able to:

1. Explain assumptions in testing and distinguish them from facts, preconditions, dependencies, and assertions.
2. Identify assumptions capable of affecting test result validity.
3. Convert critical assumptions into verifiable conditions or clarifying questions for accountable owners.
4. Identify conditions preventing a test case from starting or forcing it to stop mid-execution.
5. Distinguish Pass, Fail, Blocked, Not run, Skipped, and Inconclusive per project conventions.
6. Avoid logging Fail against the product when the root cause is unavailable environment, data, permissions, or dependencies.
7. Design readiness checks, stop conditions, and blocker-handling workflows.
8. Record assumptions, evidence, confirming owners, impact, and review triggers.
9. Assess impact when an assumption is refuted or conditions shift between runs.
10. Combine assertions with observations to reach grounded, traceable conclusions.

## 1. Opening Scenario: Is an Unrunnable Test a Failed Test?

A tester is assigned to test card payment on staging. The test case specifies:

- The user has an active account.
- The cart contains in-stock items.
- The payment gateway sandbox accepts transactions.
- The user confirms payment.
- The order transitions to paid status per contract.

The tester logs in successfully and builds a cart. However, the gateway sandbox is under maintenance, so payment requests cannot be sent. The tester cannot observe how the application reacts when the gateway succeeds or declines.

Marking the test Fail would lead readers to think the product mishandled a payment scenario. Yet the test never reached the behavior under test. The more accurate verdict is **Blocked** due to an unavailable dependency.

Another scenario: test documentation states the assumption that the account has `CUSTOMER` permissions. During execution, the account is actually `ADMIN`. The test still runs while attempting to verify customer-role access controls. Results may be invalid because initial data was wrong.

Both scenarios highlight the need to distinguish:

- What was assumed to be true?
- What must be true before testing begins?
- Which conditions were actually verified?
- Did the test actually exercise the target behavior?
- Is there enough evidence to conclude the product Failed?

**Assumptions and readiness conditions determine whether a test can produce trustworthy evidence.**

## 2. What Is an Assumption in Testing?

An **assumption** is a condition or premise temporarily accepted as true for planning or execution while lacking direct confirming evidence at that moment.

In software testing, assumptions may involve:

- The right build is deployed to the environment.
- Test accounts belong to the right roles.
- Seed data remains intact.
- External services are operational.
- Server clocks are synchronized.
- An API maintains a compatible contract.
- A callback arrives within a specified window.
- A feature flag is enabled.
- A user segment falls within supported scope.
- A prior step completed successfully.

Assumptions can be necessary because testers cannot verify everything upfront. Still, assumptions must be recognized and managed. If a critical assumption is wrong, tests may run under invalid conditions or reach false conclusions.

### 2.1. Examples of Assumptions

| Assumption | Why Can It Affect the Test? | Suggested Verification |
| --- | --- | --- |
| Staging build is the designated release candidate | Running the wrong build invalidates representativeness | Check build ID or artifact digest |
| Test account holds `CUSTOMER` role | Different permissions alter behavior | Check role/permissions before testing |
| Gateway is in sandbox mode | Risk of hitting live production services | Verify endpoint and environment config |
| Queue consumer is running | Events may go unprocessed | Check consumer health and status |
| Server uses UTC | Expiration conditions may be misjudged | Verify timezone and clock source |
| Email sandbox isolates by recipient | Test may read stale emails | Use dedicated mailboxes or correlation IDs |

### 2.2. Assumptions Are Not Verified Facts

The statement "the database is running" is an assumption if inferred solely from yesterday's run. Once you verify health endpoints, connectivity, and required queries, it becomes an evidenced fact at the time of inspection.

Evidence also has temporal limits. A healthy check at 09:00 does not guarantee database availability all day. Clarify when evidence was gathered and whether critical steps require re-verification.

### 2.3. An Assumption May Hold in One Scope and Fail in Another

For example, "the API responds within two seconds" may hold in a low-data test environment yet fail under high load. Assumptions must state scope:

- Which API?
- Which version?
- Which environment?
- Which load and dataset?
- Which timeframe?
- Does it depend on external services?

The vaguer the assumption, the harder it is to verify and the easier it is to misuse.

## 3. Distinguishing Assumptions from Related Concepts

### 3.1. Assumption and Fact

- **Assumption:** something temporarily accepted without sufficient confirming evidence.
- **Fact:** information verified via an appropriate source or evidence within a defined scope.

Example:
- Assumption: the test account has `CUSTOMER` permission.
- Fact at inspection time: querying permissions for `account-test-07` returned role `CUSTOMER` on the recorded staging build.

Do not call something a fact merely because it is written in a test case. Testware can become outdated too.

### 3.2. Assumption and Precondition

A **precondition** is a state that must hold before starting a test case. Preconditions may be checked against one or more assumptions, yet the two are not synonymous.

Example:

- Precondition: account is in `LOCKED` status.
- Initial assumption: the fixture created a `LOCKED` account.
- Actual check: read account state and confirm `LOCKED`.

If a precondition is unmet, the test is not ready to run. If the fixture assumption is false, fix setup or recreate the fixture before executing.

### 3.3. Assumption and Dependency

A **dependency** is a component, service, data item, permission, or operation required by a test to proceed.

Examples:
- Payment gateway sandbox.
- Identity provider.
- Database.
- Message broker.
- Email delivery service.
- Another setup step that generated data.

Assumptions often describe expectations about dependencies, e.g., "the gateway sandbox is available." A dependency is what is needed; an assumption is a provisional belief about its state or behavior.

### 3.4. Assumption and Assertion

An **assertion** is a condition checked during or after execution to determine whether actual results match expected results.

Examples:
- Assertion: response code is 201.
- Assertion: order status is `CREATED`.
- Assertion: users cannot read data from another tenant.

Assumptions typically occur before or during planning; assertions evaluate observations into verdicts. Never turn an unverified assumption into a product assertion.

Invalid example:
- Assumption: gateway always returns success.
- Assertion: every transaction must succeed.

If the gateway declines per contract, this assertion reaches the wrong verdict. Control responses and expected results per concrete scenario.

### 3.5. Assumption, Risk, and Blocker

- **Risk:** likelihood that uncertainty causes negative impact.
- **Blocker:** actual obstacle preventing a test from starting or continuing reliably.
- **Assumption:** provisionally accepted condition that becomes a risk source if false.

An unverified assumption is not automatically a blocker. If you can verify it during setup, testing proceeds once confirmed. If a critical assumption cannot be verified and results hinge on it, testing may have to stop or be marked Inconclusive per convention.

### 3.6. Quick Comparison Table

| Concept | Role | Question |
| --- | --- | --- |
| Assumption | Provisionally accepted condition | What are we assuming to be true? |
| Fact | Evidenced condition | What did we verify and where is the proof? |
| Precondition | Required state before test | What state is needed to begin? |
| Dependency | Required component or condition | Who/what does the test need working? |
| Assertion | Condition evaluating actual results | What outcome are we checking? |
| Risk | Potential impact from uncertainty | What happens if the assumption is wrong? |
| Blocker | Obstacle preventing reliable execution | What stops us from proceeding? |

## 4. Spotting Assumptions in Test Cases

Assumptions often hide inside statements that sound obvious. When reviewing test cases, watch for words or phrases like:

- "Ready."
- "Running / active."
- "Valid."
- "Configured."
- "Will respond."
- "Always available."
- "Synchronized."
- "Unchanged."
- "Supported."
- "Completed."
- "Accessible."
- "Data already exists."

These phrases are not wrong, yet you must know what evidence backs them up.

### 4.1. Reading Preconditions to Find Unproven Claims

Example:

> The account has administrator permissions and is logged in.

Ask:
- Where are admin permissions assigned?
- Is the account disabled?
- Is the session still valid?
- Does the token have the right audience and scope?
- Is the test pointing at the wrong tenant?

One precondition sentence can conceal multiple independent assumptions.

### 4.2. Reading Test Data to Find Hidden State

Example:

> Use a paid order.

Ask:
- Does the payment record exist?
- Does the amount match the order total?
- Which sandbox does the transaction belong to?
- Was the order subsequently refunded or cancelled?
- Is the event history complete?

A `status = PAID` field alone may not represent the full business state.

### 4.3. Reading Steps to Find Dependencies

Example:

> Wait for the confirmation email to be sent.

Ask:
- Is the email service running?
- Is the worker running?
- Is the test reading the right mailbox?
- Can new emails be distinguished from old ones?
- How is the wait timeout defined?

If dependencies are not ready, the test may block before email assertions mean anything.

### 4.4. Reading Expected Results to Find Contract Assumptions

Example:

> The API returns error 409 when the resource already exists.

Ask:
- Does the API contract specify 409?
- Does the version under test share the same contract?
- Does the resource already exist in the right tenant?
- Did the request send the right identity and payload?

Expected results must rest on confirmed requirements or contracts rather than author guesses.

## 5. Recording and Managing Assumptions

Significant assumptions should be documented so executors and reviewers understand test limits.

### 5.1. Recommended Fields

| Field | Content |
| --- | --- |
| Assumption ID | Identifier |
| Description | Condition provisionally accepted |
| Scope | Applicable test, suite, environment, or version |
| Rationale | Why this assumption is needed |
| Source | Document, discussion, or observation leading to the assumption |
| Impact | Consequence if assumption is false |
| Verifiability | Whether it can be checked before testing |
| Verification method | Command, API, health check, owner confirmation, or evidence |
| Owner | Person responsible for confirmation |
| Status | Open, Verified, Rejected, Expired, or equivalent |
| Review trigger | When or after what change it must be re-evaluated |

Not every minor assumption needs its own record. Prioritize assumptions capable of skewing outcomes, affecting security/data, or influencing release decisions.

### 5.2. Example Assumption Log

| ID | Assumption | Impact if False | Verification Method | Status |
| --- | --- | --- | --- | --- |
| ASM-01 | Staging build matches release candidate | Results do not reflect target build | Check build ID | Verified |
| ASM-02 | Gateway uses sandbox | Risk of creating live transactions | Check endpoint and account mode | Open |
| ASM-03 | Account belongs to tenant A | Access-control test checks wrong scope | Check tenant ID | Verified |
| ASM-04 | Email worker processes within 30 seconds | Tests may falsely time out | Check worker health and test SLA | Open |

This table is illustrative. `Verified` status should be assigned only after saving appropriate evidence.

### 5.3. Prioritizing Assumptions by Risk

Assess along two dimensions:

- Likelihood the assumption is false.
- Impact if the assumption is false.

Simple classification:

| Likelihood False | Impact | Suggested Action |
| --- | --- | --- |
| Low | Low | Log if needed; verify on schedule |
| High | Low | Quick check before running |
| Low | High | Verify with a trusted source before testing |
| High | High | Do not rely on assumption; verify or block test |

For payments, access controls, sensitive data, and side-effecting operations, critical assumptions must be verified prior to execution.

### 5.4. When Do Assumptions Expire?

Assumptions can become invalid when:

- Builds or releases change.
- Environment configuration changes.
- Dependencies are upgraded.
- Test data is reset or re-seeded.
- Accounts or permissions are updated.
- API contracts change.
- Feature flags flip state.
- Maintenance windows or service incidents occur.
- Verification windows expire.

Do not reuse a `Verified` status from an older run on a changed environment without re-checking.

## 6. Conditions Preventing a Test from Starting

A test case should start only after essential conditions are verified. The following conditions frequently block tests.

### 6.1. Wrong Build or Artifact

Examples:
- Assigned build not yet deployed.
- Build ID unknown.
- Frontend and backend versions mismatched outside the support matrix.
- Migrations not executed.
- Corrupted or missing artifacts.

Actions:
- Check build ID, commit, or image digest.
- Cross-check against the release candidate.
- Confirm deployment completed.
- Mark Blocked if version cannot be confirmed.

### 6.2. Environment Unavailable

Examples:
- Application fails to start.
- Database connection fails.
- Service health checks fail.
- DNS or certificate errors.
- Queue consumer not running.
- Environment under maintenance.

Distinguish:
- Environment broken by config/deployment.
- Environment experiencing outages outside test scope.
- Product failing its health contract.

If the test's primary objective is health checking, a failed health check may be a Fail for that test. If the test verifies payment flows and the environment fails to boot, that is typically Blocked.

### 6.3. Data Preconditions Unmet

Examples:
- Account not created.
- Order not in required state.
- Product unexpectedly out of stock.
- Promo code already redeemed.
- Relational data inconsistent.
- Missing fixtures or seed data.

Actions:
- Inspect data via authorized methods.
- Recreate fixtures or reset per workflow.
- Verify data invariants.
- Do not modify production or shared zones beyond your authority.
- Resume only once preconditions hold.

### 6.4. Missing Permissions or Credentials

Examples:
- Test account lacks needed role.
- Token expired.
- Secret not provisioned.
- Invalid client certificate.
- Account locked.
- Environment access revoked.

If the test specifically verifies access-denial policies, rejection may be the expected result. If testers lack permissions to enter the environment and execute tests, that is an access blocker.

### 6.5. Dependency Unavailable

Examples:
- Payment sandbox under maintenance.
- Email provider unresponsive.
- External API rate-limited.
- Message broker disconnected.
- Mock/stub service not started.

If the test needs that dependency to reach assertions, do not log Fail against the product simply because the dependency is down.

### 6.6. Missing Required Data or Specifications

Examples:
- Unclear which statuses count as valid.
- Expected result unconfirmed by product owner.
- Missing test accounts.
- Missing required boundary data.
- Unaligned API contract.
- Undefined timing or rounding rules.

You may proceed with independent parts if doing so does not distort objectives, but never fabricate expected results where authoritative basis is missing.

### 6.7. Safety Conditions Unverified

Examples:
- Unconfirmed whether endpoint is sandbox.
- Test data might be real customer data.
- Cleanup could delete another team's resources.
- Test might send emails or SMS externally.
- Test might trigger real financial transactions.
- Lacking authorization to perform required operations.

When side-effect risks are uncontrolled, stop before that action and verify safety boundaries.

## 7. Conditions Forcing a Test to Stop Mid-Execution

A test may start validly yet encounter a blocker mid-run.

### 7.1. Dependency Loses Connectivity

For example, the gateway worked during setup yet drops connection when the test sends the request. Record completed steps, disconnect timestamp, and request ID.

Do not blindly rerun the whole test if prior steps may have created transactions. Verify side-effect status and idempotency before retrying.

### 7.2. Data Mutated by Another Process

For example, another test changes a shared order or account state. Actual results no longer reflect initial conditions.

Actions:
- Stop the affected run.
- Record object IDs and before/after state if available.
- Identify the source of mutation.
- Isolate data or create dedicated fixtures.
- Rerun once conditions are restored.

### 7.3. Environment Drift Mid-Run

An environment may change builds, feature flags, config, or service versions during a test run. When detected, identify affected tests.

If a change occurs mid-test, do not merge pre-change and post-change observations into a single verdict once conditions lose consistency.

### 7.4. Test Runner or Observation Tool Fails

Examples:
- Runner disconnects.
- Logs fail to write.
- Browser session closes.
- Test harness misses callbacks.
- Controlled clock malfunctions.

If observability needed to evaluate expected results is lost, the outcome may be Inconclusive or Blocked per convention. Never mark Pass simply because no error appeared.

### 7.5. Safety or Data Stop Conditions

Stop when:
- Signs point to hitting production by mistake.
- Real transactions might occur.
- Tests touch out-of-scope data.
- Credentials leak.
- Cleanup risks destroying shared resources.
- An action could trigger irreversible side effects outside the sandbox.

Record where execution stopped, impact scope, and collected safety evidence. Do not push forward merely to finish a checklist.

## 8. Distinguishing Pass, Fail, Blocked, and Inconclusive

This distinction is essential for honest reporting.

### 8.1. Pass

Record Pass when:
- Required setup and preconditions hold.
- All in-scope steps executed.
- Actual results match expected results.
- Evidence suffices for evaluation.
- No unverified condition invalidates the conclusion.

Pass applies strictly to the tested scope; it does not prove every variant works.

### 8.2. Fail

Record Fail when:
- Setup and preconditions were valid.
- The test executed the behavior under test.
- Actual results differ from grounded expected results.
- Discrepancy rests on reliable evidence.

Example: gateway sandbox returns valid success while the application marks the order `PAYMENT_FAILED` against contract.

### 8.3. Blocked

Record Blocked when an obstacle prevents a test from starting or continuing reliably.

Examples:
- Gateway sandbox unavailable.
- Required account unprovisioned.
- Wrong build deployed.
- Test database unreachable.
- Precondition data cannot be prepared.

Blocked does not mean the product Failed or Passed. It means no valid verdict exists yet.

### 8.4. Not Run and Skipped

- **Not run:** test has not yet been executed in the current cycle.
- **Skipped:** test was intentionally omitted per documented rules or decisions.

Skipped requires a reason—such as feature excluded from build or suite removed from release scope. Never use Skipped to hide unresolved blockers.

### 8.5. Inconclusive

**Inconclusive** applies when partial execution occurred or outputs were gathered, yet evidence cannot definitively establish Pass or Fail.

Examples:
- Response was lost and transaction state cannot be determined.
- Logs vanished precisely during the discrepancy.
- A dependency returned indeterminate data.
- Two observation sources conflict and remain unresolved.

Some tools lack a distinct Inconclusive status. In that case, use the project's designated status and explain clearly rather than inventing unsupported statuses.

### 8.6. Decision Table

| Situation | Typical Appropriate Status | Reason |
| --- | --- | --- |
| Setup met, behavior right | Pass | Valid supporting evidence |
| Setup met, behavior deviates from expected | Fail | Product-scope discrepancy |
| Wrong build or dependency down before test | Blocked | Cannot execute validly |
| Test running while environment destabilizes | Blocked or Inconclusive | Depends on evidence level and convention |
| Unexecuted because schedule not reached | Not run | No execution yet |
| Deliberately omitted per approved scope | Skipped | Documented decision and reason |
| Output exists without decisive evidence | Inconclusive | Insufficient basis for conclusion |

## 9. Distinguishing Environment Blockers from Product Defects

Not every error appearing during testing is a blocker, and not every blocker is an environment bug. Identify test objectives and ownership boundaries.

### 9.1. When the Environment Is the Test Target

If a test case is designed to verify whether the system boots properly, connects to the database, or catches missing configuration, the environment may be under test. Discrepancies within that scope can be Fail.

Example:
- Deployment health test requires the readiness endpoint to report `healthy`.
- Endpoint reports `unhealthy` because the app failed to start post-deploy.
- This is a Fail result for deployment/health testing.

### 9.2. When the Environment Is Only a Condition for Functional Testing

If the objective is testing invoice calculation while the staging database drops before the function runs, calculation testing has not occurred. Status is typically Blocked.

### 9.3. Using Classification Questions

1. Does the encountered condition fall within the test's objective or expected results?
2. Were preconditions verified?
3. Did the test reach the target behavior?
4. Can actual results be attributed to the product with evidence?
5. If replaced with a valid baseline environment, does the discrepancy persist?

If answers to questions 1 and 3 are no, there is usually insufficient basis to mark the core feature Fail.

### 9.4. Do Not Jump to Root-Cause Conclusions

A request timeout might stem from:
- Application not sending the request.
- Test network failure.
- Gateway unavailability.
- Overly short timeout configuration.
- Slow downstream processing.
- Test runner disconnect.

Record evidence and tentative classification. Assign defects to specific components only with sufficient grounding.

## 10. Readiness Checks Before Running

A readiness check is a short verification set confirming tests can start under defined conditions.

### 10.1. Readiness Checklist

- [ ] Right build, commit, or artifact ID.
- [ ] Right environment and endpoints.
- [ ] Schema/migrations at expected version.
- [ ] Necessary dependent services available.
- [ ] Appropriate accounts, roles, and permissions.
- [ ] Precondition data exists and is consistent.
- [ ] Feature flags and configuration correct.
- [ ] Clocks/timezones/locales set appropriately where relevant.
- [ ] Sandbox/mocks confirmed; no accidental calls to live systems.
- [ ] Test runner and observability tools ready.
- [ ] No leftover resources skewing conditions.
- [ ] Cleanup plan exists for potential side effects.

Not every test needs every item. Pick relevant conditions, yet critical ones must be verified before side-effecting actions.

### 10.2. Health Checks Do Not Replace Full Readiness

A health endpoint can report `healthy` while:
- Test accounts lack permissions.
- Fixture data is missing.
- Queue consumers cannot handle the required message type.
- Gateway sandbox lacks matching merchant accounts.
- Feature flags are toggled off.

Readiness must verify the exact dependencies and conditions the test will rely on.

### 10.3. Recording Readiness Evidence

Record:
- Timestamp and timezone.
- Build ID.
- Environment ID.
- Health check results.
- Dependency status.
- Data fixture IDs.
- Redacted test account/role IDs.
- Configuration revision.
- Test run ID.

Tie evidence to the specific execution rather than referencing a screenshot from last week.

## 11. Handling Blockers by Workflow

~~~mermaid
flowchart TD
    A["Prepare test run"] --> B["Verify assumptions and preconditions"]
    B --> C{"Critical conditions met?"}
    C -- "Yes" --> D["Execute test"]
    C -- "No" --> E["Log blocker and evidence"]
    E --> F["Identify owner and remediation"]
    F --> G["Remediate / re-verify"]
    G --> H{"Conditions met?"}
    H -- "Yes" --> I["Reset if needed and run test"]
    H -- "No" --> J["Keep Blocked or Escalate"]
    D --> K["Evaluate actual vs. expected"]
    K --> L["Pass / Fail / Inconclusive"]
~~~

### 11.1. Actionable Blocker Descriptions

A blocker report should contain:

- Test case ID and test run ID.
- Required condition.
- Actual condition.
- Time and environment.
- Blocked step.
- Evidence.
- Impact on test scope.
- Owner or resolving team.
- Next action.
- Unblock criteria.

Avoid writing merely "cannot test" or "staging broken." Those tell nobody how to proceed.

### 11.2. Example Blocker Report

> **Title:** Unable to run payment test due to unavailable gateway sandbox.  
> **Test case:** `PAY-01`.  
> **Environment:** Staging, build `RC-42`, recorded sandbox endpoint.  
> **Met preconditions:** Test account, cart, and order ready.  
> **Actual condition:** Gateway health check returned connection error during setup; charge request not sent.  
> **Blocked step:** Submit payment request.  
> **Impact:** No evidence yet for payment success or decline flows.  
> **Evidence:** Timestamp, correlation ID if available, health check output, and redacted logs.  
> **Status:** Blocked.  
> **Unblock criteria:** Gateway sandbox online and re-verified; inspect order state prior to rerunning.

### 11.3. Identifying Owners and Timelines

Blockers may belong to:
- Development team.
- Environment/DevOps team.
- Data management team.
- Dependent service owner.
- Account/access administrator.
- Product owner or requirements confirmer.

Recording owners ensures accountability. Timelines must follow project processes and impact rather than inventing arbitrary SLAs.

### 11.4. Clearing Blockers and Rerunning

Once a blocker is resolved:

1. Re-verify conditions with fresh evidence.
2. Check leftover data and side effects from the prior attempt.
3. Reset or recreate fixtures if necessary.
4. Confirm build and configuration did not shift unexpectedly.
5. Link the blocked run to the rerun.
6. Re-execute the test.
7. Record the new result while preserving historical blocker records.

Never delete prior Blocked records; they document initial run conditions and progress.

## 12. Assumptions Shifting Mid-Execution

An assumption verified at start may become invalid mid-test.

### 12.1. Configuration Changes

For example, a feature flag is turned off mid-run. Tests checking the enabled feature lose validity.

Actions:
- Note discovery time.
- Identify affected tests.
- Stop or isolate flag-dependent steps.
- Verify current config.
- Rerun against a stable baseline.

### 12.2. Data Changes

For example, another worker modifies an order. When tests check before/after states, external mutations render outcomes uninterpretable.

Use dedicated IDs, check versions or locks where appropriate, and save before/after state. If the mutating actor cannot be identified, mark results Inconclusive.

### 12.3. Dependency Interruptions

If an external service disconnects after receiving a request, never assume the operation did not execute. Query status or reconcile before retrying.

Example payment request timeout:
- Gateway may never have received the request.
- Gateway may have processed it while the response dropped.
- Gateway may still be processing.
- The test may have sent the request twice.

This requires Inconclusive or Blocked until side effects are determined rather than blind reruns.

### 12.4. Contract or Requirement Changes

If expected results change between test runs, specify which basis version applies. Never merge results evaluated against two different requirement versions into one report.

## 13. Turning Assumptions into Verifiable Conditions

A strong way to harden testware is turning critical assumptions into readiness checks, setup assertions, or controlled conditions.

### 13.1. Conversion Examples

| Initial Assumption | Verifiable Condition | Evidence |
| --- | --- | --- |
| Build is `RC-42` | Running build ID equals `RC-42` | Build metadata |
| User has `CUSTOMER` role | Effective permissions include `CUSTOMER` in expected tenant | Access/identity query |
| Gateway is sandbox | Endpoint and account mode belong to sandbox | Environment config |
| Order is `PAID` | Order and payment records consistently show `PAID` | API/fixture verification |
| Worker is active | Consumer health OK and test message processed | Health check and correlation ID |
| Session is valid | Token/session valid per server | Auth introspection or test fixture |

### 13.2. Placing Conditions at the Right Layer

- Check build and service health in setup.
- Check roles, tenants, and sessions in preconditions.
- Check business data before the main action.
- Check responses, states, and side effects in assertions.
- Check cleanup after test completion.

Do not duplicate suite-wide checks inside every test body. Use fixtures or readiness hooks while preserving clear diagnostics when tests block.

### 13.3. Do Not Turn Every Assumption into a Code Assertion

Some assumptions are scope limits or accepted decisions that cannot be coded into every test.

Examples:
- "Only browsers within the support matrix are in test scope."
- "Supplied data has been anonymized per policy."
- "The sandbox provider is responsible for simulating responses."

These require document review, sign-off, or owner confirmation rather than runtime assertions.

## 14. Assertions and Observations for Reaching Conclusions

### 14.1. What Do Assertions Check?

Assertions compare actual results against expected conditions.

Examples:
- Total amount equals 250,000 VND.
- Order status is `PAID`.
- Response schema matches contract.
- No session exists after failed login.

Assertions are meaningful only when:
- Expected basis is clear.
- Test runs under valid conditions.
- Input data is confirmed.
- Observations are sufficiently trustworthy.
- Related side effects have been processed or awaited to completion.

### 14.2. Incomplete Observations Cause Wrong Conclusions

For example, a test sees HTTP 202 and concludes an email was sent. Yet 202 may mean only that the request was accepted for async processing.

Verify the right conditions:
- Request accepted.
- Job created.
- Worker processed it.
- Email sandbox recorded the message.
- Message matches expected recipient/correlation ID.

Do not claim final outcomes from an intermediate signal unless the contract defines it that way.

### 14.3. Failed Assertions Do Not Always Mean Product Defects

If an assertion checking preconditions fails, it may be a setup failure or blocker. If an assertion checking product behavior fails after all conditions hold, the discrepancy may be a test failure caused by a defect.

Classify assertions by purpose:
- Setup/precondition assertions.
- Product behavior assertions.
- Integration/dependency assertions.
- Teardown/baseline assertions.

This clarifies which layer failed in reports.

### 14.4. Hard Assertions and Soft Assertions

- **Hard assertion:** on failure, test stops immediately because further steps are invalid or risk side effects.
- **Soft assertion:** records multiple mismatches in one run and summarizes afterward when continuing remains safe and meaningful.

Examples:
- If sandbox mode cannot be confirmed, apply a hard stop before sending payments.
- When verifying independent display labels on a page, soft assertions help gather multiple discrepancies.

Never continue past a hard precondition failure just to gather unreliable downstream data.

## 15. Designing Test Cases with Clear Assumptions

### 15.1. Extended Test Case Template

~~~text
Test case ID:
Objective:
Requirement / test condition:
Basis scope and version:

Assumptions:
- ASM-01:
- ASM-02:

Preconditions:
- PC-01:
- PC-02:

Readiness checks:
- Build/environment:
- Data:
- Account/permission:
- Dependencies:
- Configuration/sandbox:

Test data:
Steps:
Expected results:
Stop conditions:
- SC-01:
- SC-02:

Evidence:
Execution status:
Blocker / defect reference:
Cleanup / restore:
~~~

This template is particularly valuable for integration tests, side-effecting tests, external-dependency tests, and shared-environment runs.

### 15.2. Payment Test Case Example

**`PAY-01` — Successful Payment via Sandbox**

- Objective: confirm an order transitions to payment-succeeded status when the gateway sandbox returns a valid success result.
- Assumption `ASM-01`: endpoint is configured to sandbox.
- Assumption `ASM-02`: test account is authorized for simulated transactions.
- Precondition: order is `PENDING_PAYMENT`, total defined, no successful transaction exists yet.
- Readiness: right build, healthy gateway, active sandbox account, right clock and currency.
- Step 1: verify endpoint and account mode.
- Step 2: submit payment request with a unique idempotency key.
- Step 3: wait for response or callback per contract.
- Expected: exactly one transaction recorded; order status follows contract; amount and currency match.
- Stop condition: endpoint is not sandbox or sandbox mode cannot be verified.
- Evidence: build ID, gateway mode, request ID, redacted transaction reference.
- Cleanup: cancel/refund sandbox transaction and clean data per test run.

If sandbox mode cannot be verified, stop before sending the request. Do not mark payment functionality Fail because the test never exercised the primary behavior.

## 16. Practical Classification Scenarios

### 16.1. Account Lacks Permissions

Test objective: confirm a `CUSTOMER` user cannot access the admin page.

- If account is actually `ADMIN`: wrong precondition, test invalid; recreate the right account.
- If account is `CUSTOMER` and the app still grants access: Fail per expected result.
- If the tester lacks credentials to log into the environment: Blocked on environment access.

### 16.2. Missing Data

Test objective: confirm API returns 404 when order ID does not exist.

- If the test intentionally passes a nonexistent ID: valid test data.
- If the test requires an existing order that setup failed to create: Blocked by setup.
- If the order exists yet API returns 404: possible Fail after verifying tenant, permissions, and ID.

### 16.3. Missing Email

Test objective: confirm email is sent after registration.

- Worker not running: Blocked if worker is an out-of-scope dependency.
- Worker running, job finished, yet no email in sandbox: possible Fail.
- Email exists while mailbox holds old messages without correlation IDs: Inconclusive if run ownership cannot be identified.
- Email sent to right recipient past SLA: Fail if SLA is part of expected results in a valid environment.

### 16.4. Expired Login Session

Test objective: confirm expired tokens are rejected.

- Test clock uncontrolled and expiry not reached yet: precondition unmet.
- Token expired per server clock yet API still accepts it: Fail.
- Identity provider unresponsive: Blocked or Inconclusive depending on how far execution got.
- Client clock differs from server clock: verify authoritative time source before concluding.

### 16.5. Wrong API Version

Test objective: test old client against new backend.

- Backend deployed wrong version: Blocked due to wrong environment.
- Backend on right version yet breaks old client contract: Fail.
- No info confirming server version: Inconclusive until verified.

## 17. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Failing to record assumptions | Executors do not know what is provisionally assumed | Record key assumptions and verification steps |
| Treating assumptions as facts | Conclusions rest on unproven claims | Save sources and timestamped evidence |
| Confusing preconditions with product assertions | Logs Fail at the wrong layer | Separate setup/precondition assertions from behavior assertions |
| Logging Fail when a dependency goes down | Misattributes blame to the product | Classify Blocked or Inconclusive per evidence |
| Logging Pass when test ran partially | Produces false evidence | Pass only after full steps and expected outcomes |
| Using Skipped to hide blockers | Loses blocker visibility | Log Blocked with accountable owner |
| Retrying after timeout without checking side effects | Risk of duplicate transactions or records | Reconcile status and idempotency before retrying |
| Using one generic health check for all dependencies | Misses test-specific conditions | Verify readiness per actual dependency |
| Omitting build/config records | Results irreproducible | Save fingerprints and test run IDs |
| Ownerless assumptions | Nobody confirms or updates them | Assign responsible person/team |
| Not reviewing assumptions after changes | Tests rely on stale assumptions | Set expiry conditions and review triggers |
| Continuing past stop conditions | Risks unintended side effects | Stop before risky actions and record evidence |
| Checking only intermediate responses | Misjudges final state | Observe side effects and state per contract |

## 18. Practice Exercise: Classifying Assumptions and Blockers for Refunds

### Context

A system supports refunding paid orders. A test case verifies that when a valid refund request is accepted, the system sends a command to the payment sandbox, records a refund reference, and updates status per contract.

The team receives this context:

- Build is believed to be `RC-52` but unverified.
- Test order has status `PAID` per fixture.
- Gateway sandbox account recently had its credentials rotated.
- Queue consumer passed its health check earlier that morning.
- Tester does not know whether the refund sandbox uses the right merchant account.
- An earlier refund request timed out, and whether the gateway processed it remains unknown.

### Tasks

1. List at least five assumptions in this scenario.
2. Convert critical assumptions into readiness checks.
3. Identify preconditions for the refund test.
4. State stop conditions before sending the refund request.
5. Classify which situations are Blocked, Fail, or Inconclusive.
6. Describe evidence to collect.
7. Explain how to handle the earlier timed-out refund request before rerunning.

### Analysis Hints

**1. Assumptions**

- Running build is `RC-52`.
- Fixture created a valid `PAID` order.
- New credentials are active.
- Endpoint points to sandbox.
- Merchant account is right.
- Queue consumer is actively processing messages.
- Earlier timed-out request created no refund.

**2. Readiness Checks**

- Check build ID.
- Read order status and payment reference.
- Verify new credentials load and authenticate against sandbox.
- Verify endpoint, merchant account, and mode.
- Check queue consumer and test message.
- Query refund reference for the earlier request.

**3. Preconditions**

- Order belongs to test account.
- Order has a confirmed payment.
- No completed refund or unexpected in-progress refund exists.
- Refund amount lies within limits.
- Sandbox and permissions match.

**4. Stop Condition**

Stop before sending the request if sandbox endpoint/merchant cannot be verified or if it remains unknown whether the earlier timed-out request produced side effects.

**5. Classification**

- Build is not `RC-52`: Blocked by wrong environment.
- Invalid credentials: Blocked if test cannot send requests.
- Sandbox valid yet product sends wrong amount: Fail.
- Earlier request timed out and gateway refund status unknown: Inconclusive on transaction state until reconciled.
- Queue consumer down while queue processing is a test dependency: Blocked.

**6. Evidence**

Build ID, environment config revision, endpoint/mode, merchant test ID, order/payment/refund references, timestamp, correlation ID, health outputs, and redacted logs.

**7. Prior Timed-Out Request**

Do not resend with a new key. Query status by idempotency key or transaction reference; reconcile with sandbox. Rerun only after establishing state and following contract retry rules.

## 19. Self-Check Questions

**Question 1.** What is an assumption?

**Answer:** A condition or premise provisionally accepted as true while lacking sufficient confirming evidence at the time of use.

**Question 2.** How does an assumption differ from a precondition?

**Answer:** An assumption is provisionally assumed; a precondition is a state required before a test starts. Assumptions can inform preconditions, yet critical ones must be verified.

**Question 3.** When should a test be marked Blocked?

**Answer:** When an obstacle prevents a test from starting or continuing reliably—such as wrong build, unavailable dependency, or missing precondition data.

**Question 4.** If a test ran yet critical logs vanished, should it be marked Fail?

**Answer:** Not automatically. If evidence is insufficient to determine actual results, Inconclusive may be required per project conventions.

**Question 5.** Can a Verified assumption be reused forever?

**Answer:** No. It can expire whenever builds, configs, dependencies, data, or versions change. Re-verify on triggers and schedules.

**Question 6.** What if the gateway sandbox goes down during a payment test?

**Answer:** Usually Blocked if the gateway is a needed dependency and the test could not check core behavior. If the test's main goal was checking gateway readiness, the verdict may be Fail.

**Question 7.** Do assertions replace assumptions?

**Answer:** Not completely. Assertions verify observable conditions; some assumptions require document, owner, or configuration confirmation. Critical assumptions should become readiness checks where possible.

**Question 8.** Why should you avoid retrying immediately after a payment timeout?

**Answer:** Because the gateway may have processed the transaction while the response dropped. Reconcile status and use idempotency keys per contract to prevent duplicate side effects.

## 20. Summary

Assumptions and conditions blocking test execution must be managed explicitly to protect result validity:

- An **assumption** is provisionally accepted without full verification.
- A **precondition** is a mandatory state before starting; a **dependency** is a component or condition a test requires.
- An **assertion** checks actual against expected results; it does not replace verifying preconditions.
- Key assumptions require scope, source, impact, verification method, owner, and review triggers.
- Wrong builds, unavailable environments, missing data, wrong permissions, or disrupted dependencies can Block tests.
- Tests should Fail only under valid execution conditions when actual results deviate from grounded expectations.
- Inconclusive fits when observations exist yet evidence cannot establish a verdict; Not run and Skipped must be distinguished by convention.
- Readiness checks verify pre-test conditions; stop conditions halt actions when risks or critical assumptions remain uncontrolled.
- Once blockers clear, re-verify conditions, inspect leftover side effects, restore clean state, and link reruns to prior history.
- Setup, test, and teardown results should be recorded separately so reports do not obscure failure sources.

**Practical rule:** before concluding a test Failed, verify it ran on the right build, environment, data, permissions, and dependencies. If an essential condition remains unproven, log a blocker or inconclusive result; never turn uncertainty into a product defect.
