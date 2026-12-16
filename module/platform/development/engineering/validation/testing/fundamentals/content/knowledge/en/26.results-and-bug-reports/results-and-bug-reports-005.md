# Recording Steps to Reproduce, Data, Version, and Environment

A tester reports that the assignment submission feature sometimes creates two records for the same student. A developer tries again on their own machine and sees only one record. The initial report says "submission has a bug", accompanied by a screenshot of the success page. There is no request ID, student data, timestamp, build, environment, specific actions, or expected result. The team does not know where to start investigating; the issue could lie in retry behavior, stale data, deployed version, a multi-worker environment, or an unreproduced concurrency condition.

A valuable defect report must help the recipient understand **what happened, what should have happened, how to reproduce it, the conditions used, and supporting evidence**. Among these, steps to reproduce, data, version, and environment are foundational details. Without any one of these elements, the check may not be repeatable or may be misinterpreted.

A **defect report** is a structured record describing a discrepancy found in a product or process. A good report does not require the author to guess the technical root cause. It needs to present facts clearly enough for others to reproduce, confirm, classify, and investigate. The report must also protect sensitive data, preserve evidence integrity, and separate actual observations from hypotheses.

This lesson belongs to the **Results and Bug Reports** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and test types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and assess risk-based coverage. This lesson explains how to record steps to reproduce, data, version, and environment so reports can be reproduced, verified, and handed off effectively.

## Learning Objectives

After this lesson, you can:

1. Explain the purpose and value of a defect report.
2. Distinguish symptom, actual result, expected result, defect, and cause hypothesis.
3. Write concise, searchable titles and descriptions.
4. Record sequential, accurate steps to reproduce with sufficient initial conditions.
5. Describe test data, accounts/roles, data state, and fixture preparation.
6. Record build, commit, artifact, application version, and relevant dependencies.
7. Describe environment, configuration, device, browser, network, and execution conditions.
8. Collect screenshots, video, logs, traces, requests/responses, and file evidence safely.
9. Record reproducibility rate, frequency, impact scope, and triggering conditions.
10. Distinguish severity from priority and support triage with evidence.
11. Handle irreproducible bugs, duplicates, intermittent issues, and under-specified reports.
12. Track the defect lifecycle and verify fixes with appropriate regression/retest.

## 1. Why Is a Structured Defect Report Necessary?

A defect report is the bridge between the finder and the person responsible for verifying, fixing, or making decisions. A good report helps:

- Reproduce the symptom under conditions close to when it was found.
- Identify the relevant build and environment.
- Understand the impact on users or data.
- Distinguish product defects from test setup/environment issues.
- Avoid repeated investigation of the same phenomenon.
- Verify that a fix resolves the right issue.
- Provide evidence for release decisions and risk management.

### 1.1. Reporting a Bug Is Not Just Saying "There Is a Bug"

A message like "API is broken", "screen is wrong", or "does not work" is not enough for others to check. A report must describe a concrete observation:

- Which action was performed?
- With what data and state?
- On which version and environment?
- What was the actual result?
- What was the expected result based on which requirement?
- How many times can it be reproduced?
- Which evidence confirms the phenomenon?

### 1.2. A Good Report Is Not the Longest Report

The goal is enough information for others to reproduce and classify, not copying the entire interaction history or every system log. Prioritize directly relevant information, place detailed data in attached artifacts when needed, and state clearly where evidence was obtained.

### 1.3. Separate Facts from Speculation

Example:

- **Observation:** After the second retry, the database has two registrations with the same student_id and class_id.
- **Hypothesis:** The idempotency key may not be checked in the retry branch.

Observation is what is supported by evidence. Hypothesis is an investigation lead that must be verified. Do not write a hypothesis as a confirmed root cause before evidence exists.

## 2. Concepts in a Bug Report

### 2.1. Symptom

A symptom is an observable phenomenon, for example:

- The page displays an error message.
- The API returns an unexpected status.
- A record is missing or duplicated.
- Calculation output is wrong.
- A job does not run or runs twice.
- An unauthorized user can still view data.

A symptom does not necessarily indicate the root cause. One symptom can stem from many different causes.

### 2.2. Actual Result

The actual result records precisely what was observed:

- Actual values, statuses, or responses.
- Error codes and messages.
- Record counts.
- Timestamp or duration.
- Displayed content.
- Side effects that did or did not occur.

Avoid vague words such as "wrong", "slow", or "intermittent" without concrete figures or examples.

### 2.3. Expected Result

The expected result must be based on requirements, acceptance criteria, API contracts, business rules, or test oracles. State what conditions must be met and what must not happen.

Example:

- Expected: one CONFIRMED registration for one student/class pair.
- Actual: two CONFIRMED registrations for the same pair after retry.

If the expected result is unclear because documents conflict or requirements are undefined, state the ambiguity clearly and request clarification. Do not invent expected results by gut feeling.

### 2.4. Defect

A defect is a flaw in a work product that can lead to behavior failing to meet requirements. A test failure is a signal needing investigation; it may originate from a defect, bad data, environment, test script, or incorrect expected result.

Therefore, a defect report should store enough evidence for the team to classify:

- Product defect.
- Test script/test data issue.
- Environment/configuration issue.
- Requirement ambiguity.
- Known behavior/by design.
- Inconclusive, needing more information.

### 2.5. Root Cause

The root cause is the cause identified after investigation. The reporter is not required to find the root cause before opening a report. Initial reports should focus on symptom, conditions, actual/expected, and evidence.

## 3. Basic Structure of a Defect Report

A report may include the following fields. An organization's issue tracker may name them differently, but the core information is similar.

| Field | Information to Record |
| --- | --- |
| ID | Report identifier assigned by the management system |
| Title | Component/behavior + main symptom + key condition |
| Summary | Brief description of impact and discrepancy |
| Preconditions | Required initial state |
| Steps to reproduce | Sequential steps to reproduce |
| Test data | Input, account/role, fixture, and data state |
| Expected result | Result based on test basis |
| Actual result | Observed result |
| Reproducibility | Rate/attempts and occurrence conditions |
| Build/version | Build, commit, artifact, and relevant dependencies |
| Environment | Environment, OS, browser/device, config, and network |
| Evidence | Screenshots, video, logs, traces, requests/responses |
| Impact | Affected users, data, business flows, or systems |
| Severity | Seriousness of consequences |
| Priority | Remediation priority |
| Reporter/owner | Reporter and assigned person/team |
| Status | Status in the defect lifecycle |
| Related links | Requirements, test cases, incidents, duplicates, or releases |

Not every report needs the same level of detail in every field. For example, a UI bug may need screenshots and viewport; an API bug needs sanitized requests/responses; a race condition bug needs timestamps, request IDs, and concurrency setup.

## 4. Writing the Title and Summary

### 4.1. Title Describes Symptom and Condition

The title should help readers recognize the issue immediately in a list:

**Suggested formula:**

Component/behavior + symptom + important condition.

Examples:

- Good: "Assignment submission creates two submissions when retrying with the same idempotency key".
- Good: "Monthly report misses transactions at start-of-day boundary per organization timezone".
- Good: "Student from another class can view submission file via direct URL".
- Weak: "Submission error".
- Weak: "API bug".
- Weak: "Does not run".

### 4.2. Summary Answers Three Questions

A short summary should answer:

1. Which behavior has an issue?
2. Which prominent condition makes the symptom appear?
3. What is the main impact?

Example:

"When the client resends a registration creation request after the initial response times out, the API returns success but creates two CONFIRMED registrations for the same student and class. This can exceed capacity and record inaccurate enrollment counts."

### 4.3. Do Not Stuff All Steps into the Title

Reproduction details belong in the Steps section. Titles should be short enough to search and classify. If there are multiple conditions, pick the most important distinguishing condition.

## 5. Recording Steps to Reproduce

### 5.1. Each Step Must Be One Clear Action

Steps must be numbered and written in execution order. Each step should state:

- Who acts (if role matters).
- Where it is performed.
- Which action or request.
- Which data is used.
- Intermediate result to observe (if any).

Avoid combining multiple actions into one long sentence such as "log in, enter class, select assignment, then submit and check". When someone else reproduces it, they need to know which points could differ.

### 5.2. Separate Preconditions from Steps

Preconditions are conditions that must exist before starting:

- User is created and has a role.
- Course is OPEN.
- Assignment has a specific deadline.
- Order is in PENDING status.
- Fixtures have been loaded.

Steps describe actions that trigger the symptom. Do not force readers to infer initial state from mid-procedure steps.

### 5.3. Steps Must Be Specific Enough Without Depending on a Personal Machine

For UI, state screen names, menus, controls, and entered values; avoid describing by mouse coordinates when locators or labels can be used. For API, state method, path, required headers, sanitized body, and how the request is sent. For CLI, state the executed command and working directory if meaningful.

Do not include real login credentials. Use account/fixture references provisioned through secure mechanisms.

### 5.4. Example of Good Steps

**Preconditions:**

- Student STU-104 is in ACTIVE status.
- Class CLS-21 is OPEN and has at least two spots remaining.
- STU-104 has no CONFIRMED registration in CLS-21 yet.
- Client is configured to use the idempotency key per test fixture.

**Steps:**

1. Log in with test account STU-104.
2. Send registration request for CLS-21 with idempotency key TEST-REG-104.
3. At the test proxy, allow the server to process the request but block the response returned to the client per the prepared scenario.
4. Verify the client receives a timeout.
5. Resend the same payload and the same idempotency key TEST-REG-104.
6. Query STU-104's registrations in CLS-21 via an authorized test data source.

**Expected:** Exactly one CONFIRMED registration exists.

**Actual:** Two CONFIRMED registrations with two different IDs exist.

These steps pinpoint where the error occurs, the data, and how to check the outcome.

### 5.5. Do Not Omit Crucial Intermediate Steps

If the bug only happens after:

- Refreshing the page.
- Switching roles.
- Waiting for a background job.
- Retrying a request.
- Opening a second tab.
- Running two requests concurrently.

record that action and timing explicitly. A race or async bug cannot be reproduced if the report only says "click register".

## 6. Describing Test Data

Data is often the deciding condition for whether a defect appears. The report must indicate which data was used and its state.

### 6.1. Identifying Data

Record synthetic IDs or authorized test IDs:

- User ID.
- Tenant/class/course ID.
- Order/submission/transaction ID.
- File fixture ID.
- Request/correlation/idempotency ID.

IDs help others query evidence. Do not use real personal data when synthetic data suffices to reproduce.

### 6.2. Input Values

Record important values:

- Quantities, amounts, currency.
- Dates, times, and timezone.
- File type, size, and checksum.
- Role and permissions.
- Pre-action state.
- Relevant headers or query parameters.

Do not just write "valid data". State concrete values or reference a versioned fixture.

### 6.3. Initial State and Data Relationships

For example, a duplicate registration bug needs to know:

- Did the student already have a registration?
- What status was the prior registration in?
- What was the initial capacity?
- How many spots were already taken?
- Were any other requests running?

Recording only student ID and class ID still leaves the recipient unaware of the data conditions.

### 6.4. Test Data Fixtures and Preparation

Record:

- Fixture name/version.
- Seed or data creation script (if permitted).
- Namespace/tenant.
- State prior to execution.
- Reset/cleanup method.
- Whether mocks/stubs/fakes were used.

If data was prepared manually, describe those steps or provide a reference to a managed fixture. Do not require the recipient to share a mutable database if isolated data can be created.

### 6.5. Sensitive Data

Do not put in a defect report:

- Passwords, access tokens, refresh tokens, cookies.
- Private keys, API secrets, connection strings containing credentials.
- Payment card numbers or real sensitive financial data.
- Personal profiles or private learning content that is unnecessary.

Replace with synthetic data, masked values, or references to an access-controlled evidence store. If production data must be investigated, follow organizational security and access policies.

## 7. Recording Version and Build

A defect may appear on only one build or disappear after a new deployment. Therefore, "testing on staging" is not enough.

### 7.1. Version Information to Record

- Product/application version.
- Build number or build ID.
- Commit SHA or source revision when available.
- Artifact/container image digest.
- Release channel or deployment ID.
- Versions of related services.
- Database schema/migration version.
- Client/mobile app version.
- Browser and driver versions if relevant.
- Test suite/test script version if the error is in automation.

### 7.2. Tags and Artifact Digests

Tags like latest, staging, or qa can be repointed to different artifacts over time. When reproduction is needed, a build ID and immutable artifact digest are more reliable than a mutable tag name.

Example:

~~~text
Application: enrollment-api
Build: qa-2026.12.14.3
Commit: 4f2a... (short SHA in example)
Image digest: sha256:...
Deployment ID: deploy-qa-0182
Schema version: enrollment-v18
~~~

These values are illustrative examples. Real reports must take values from the running build/deployment, not fill them in by date or branch name.

### 7.3. Multiple Service Versions

In distributed systems, errors can stem from version incompatibilities:

- A new API service calling an old worker.
- Event schema changed but consumer has not updated.
- Frontend uses a different API contract.
- Database migration has not run.

Record the versions of directly involved components and deployment topology if possible. Do not list every service in the system if they do not affect the symptom.

### 7.4. Dependency and Tool Versions

For integration- or automation-related errors, record:

- Runtime and framework version.
- SDK/client library.
- Browser/driver.
- Database engine.
- Queue/cache.
- Test runner and plugins.

Information must be just enough to spot potentially impactful differences.

## 8. Describing the Execution Environment

The environment governs how the product runs. Two environments both named staging may differ in build, configuration, dependencies, data, and resources.

### 8.1. Environment Information Groups

| Group | Examples |
| --- | --- |
| Environment identity | dev, integration, staging, UAT; environment ID |
| Deployment | Region, cluster, namespace, deployment ID |
| OS/platform | OS, architecture, container runtime |
| Client | Browser, OS, device model, app version |
| Network | VPN/proxy, DNS, latency, network profile |
| Configuration | Feature flags, timeouts, locale, timezone |
| Dependencies | Database, cache, queue, identity provider |
| Data | Dataset, tenant, namespace, seed version |
| Resources | CPU/RAM/quota/replicas when relevant |
| Observability | Log/trace/metric source and timestamp |

### 8.2. Do Not Write "Normal Machine"

If the bug occurs only on one device or browser, record the exact name/version. Examples:

- OS and version.
- Browser and version.
- Device model or viewport.
- App build.
- Locale/timezone.
- Extensions or proxy if relevant.

Do not list every hardware spec when irrelevant to the bug.

### 8.3. Configuration and Feature Flags

Record flags or settings that can alter behavior:

- New checkout flow on/off.
- Upload limit.
- Retry count.
- Timeout.
- Locale/timezone.
- Tenant policy.
- Authentication mode.

If there are many flags, record a snapshot or reference to a stored config version. Do not copy secret values into the report.

### 8.4. Dependencies and Environment Health

When a bug may involve external services, record health/readiness at test time:

- Are database migrations up to date?
- Is the worker healthy?
- Is there queue lag?
- Does storage have remaining quota?
- Is the identity provider available?
- Is a concurrent deployment or maintenance occurring?

Do not conclude a product defect if the environment fails to meet test conditions. Clearly record dependency status so recipients can classify it.

## 9. Expected Result and Actual Result

### 9.1. Expected Must Be Specific and Grounded

Avoid:

- "Should work normally."
- "Display correctly."
- "No error."

Replace with:

- "API returns status 409 with error code DUPLICATE_REGISTRATION."
- "After retrying with the same idempotency key, only one CONFIRMED registration exists."
- "User not in the class receives 403 and response contains no submission data."

### 9.2. Actual Must Describe Observations, Not Judgments

Avoid:

- "System handles it poorly."
- "Database is wrong."
- "API is unstable."

Replace with:

- "API returned 201 on both requests; test database has two records with different IDs for the same student_id/class_id."
- "Request took 8.4 seconds and gateway returned 504; trace contains no span from worker."
- "Response is 403 yet the body still contains the submission_url field."

### 9.3. Compare Within the Same Scope

Expected and actual must share the same units, timezone, state, and source. For example:

- Compare totals in the same currency.
- Compare timestamps after resolving instant/timezone.
- Compare record counts within the same namespace.
- Compare roles and resources within the same tenant.

If expected is "an email is queued" yet actual only observes the API returning 202, there is insufficient evidence to conclude whether the email was sent or not. Clarify the condition being checked.

## 10. Reproduction Frequency and Triggering Conditions

### 10.1. Record the Reproduction Rate

Do not just write "sometimes". Record the attempt count and occurrence count:

- 5/5 attempts.
- 2/10 attempts.
- 1 occurrence in 40 concurrent requests.
- Only occurs after deploying a specific build.

If the number of attempts is small, note clearly that it is an initial observation, rather than extrapolating a true probability.

### 10.2. Record Triggering Conditions

A bug may depend on:

- Action ordering.
- Number of concurrent requests.
- Wait duration.
- Boundary data.
- Role/permissions.
- Tenant.
- Locale/timezone.
- Browser/device.
- Feature flags.
- Dependency degradation.

Record conditions tested and outcomes. Do not record only conditions where the bug appeared while omitting attempts where it did not appear if those help narrow the scope.

### 10.3. Intermittent Bugs and Race Conditions

For unstable bugs:

- Record run count, concurrency, and duration.
- Record timestamp and request/correlation ID for each run.
- Save seeds or inputs.
- Record event order if available.
- Collect traces/logs before cleanup.
- Explain clearly how load or request synchronization was generated.

Do not add random sleeps until "the bug appears". Precisely describe how to create the concurrency condition and save evidence of the failed run.

### 10.4. Minimal Reproduction

After reproducing, try trimming unnecessary steps or data while preserving the symptom:

1. Remove unaffected actions.
2. Reduce fixture count.
3. Reduce dependencies when allowed by the objective.
4. Preserve triggering conditions.
5. Rerun to confirm the symptom still appears.

Minimal reproduction helps locate the faulty area and lowers investigation cost. However, do not strip away concurrency, data, or configuration conditions required to trigger the bug.

## 11. Collecting Evidence

Evidence is data supporting verification of the phenomenon. Different bug types may require different kinds of evidence.

### 11.1. Screenshots and Video

Suitable for:

- Incorrect layout or displayed content.
- Control states.
- Navigation.
- Messages.
- Phenomena occurring only after a sequence of UI actions.

Screenshots should include enough context to identify the screen and state, without exposing personal data or secrets. Videos should capture key steps, avoiding recording an entire desktop with unrelated content.

### 11.2. Requests/Responses

For APIs, save:

- Method and endpoint.
- Relevant headers after masking credentials.
- Request body with sensitive data removed.
- HTTP status.
- Response body.
- Request ID/correlation ID.
- Send/receive timestamps.

Do not store authorization tokens, cookies, or secrets in attachments. If the recipient needs access to the request, use an organization-approved secure sharing mechanism.

### 11.3. Logs, Metrics, and Traces

Collect evidence matching the same time window and IDs:

- Application logs.
- Gateway/access logs.
- Worker logs.
- Metrics snapshots.
- Distributed traces.
- Queue lag/dead-letter information if relevant.

Record the source, timezone, and log query time window. Log timestamps with unclear timezones can cause investigators to misalign events.

### 11.4. Database Evidence

When state needs proof:

- Record entity ID and namespace.
- Record authorized query or read-model source.
- Capture only necessary fields.
- Record timestamp and state.
- Do not attach an entire database dump unnecessarily.

If internal queries are used, note clearly that they serve as investigation evidence; test expectations must still derive from the appropriate contract or test basis.

### 11.5. Evidence Integrity

For files or artifacts:

- Keep original files if allowed.
- Record filename, size, and checksum when helpful.
- Do not alter contents in a way that loses traces.
- If data must be masked, keep the original in a controlled location and create a redacted copy for sharing.
- Record collection time and who/what automation collected it.

### 11.6. Evidence Does Not Replace Steps

A video does not automatically explain preconditions, data, or expected results. A log does not automatically tell what actions the tester performed. Reports must link evidence to concrete steps and conditions.

## 12. Severity and Priority

Severity and priority answer two different questions:

- **Severity:** how large is the defect's consequence on users, data, security, business flows, or the system?
- **Priority:** when should the team address the defect relative to other work?

Severity is typically based on impact; priority also depends on release timing, user scope, workarounds, business commitments, and resources.

### 12.1. Examples of the Distinction

| Situation | Possible Severity | Possible Priority |
| --- | --- | --- |
| Users widely unable to log in | High | High |
| Secondary page displays wrong icon but remains usable | Low | Low or Medium |
| Security bug exposing another tenant's data | Critical | Urgent |
| Typo on an upcoming campaign landing page | Low | High due to approaching deadline |
| Rare reporting bug on historical data | Medium/High depending on decision | May be High if regulatory report is about to close |

Specific levels depend on organizational policy. Do not invent a severity/priority scale if the project already defines one.

### 12.2. Factors in Assessing Severity

- Number of affected users or tenants.
- Degree of data loss or corruption.
- Impact on money, transactions, and obligations.
- Impact on security, privacy, or authorization.
- Degree of core functionality disruption.
- Recoverability and persistence of the error.
- Whether a safe workaround exists.

### 12.3. Factors in Assessing Priority

- Nearest release or deadline.
- Whether active customers are affected.
- Whether it blocks other tests or development work.
- Whether a workaround exists and its adoption cost.
- Risk of delaying remediation.
- Cross-team dependencies and fix deployability.

### 12.4. What Should the Reporter Do?

The finder can propose severity/priority and justify it with evidence. The triage owner or authorized role confirms it per policy. Do not lower severity just because a fix is hard, and do not raise priority solely because the reporter wants faster handling.

## 13. Triage: Confirming and Classifying Reports

Triage is the process of reviewing a report to decide validity, scope, impact level, owner, and next steps.

### 13.1. Triage Questions

1. Does the report describe a concrete symptom?
2. Does expected have a clear test basis?
3. Are steps and data sufficient to reproduce?
4. Are build/version/environment identified?
5. Does evidence support the actual result?
6. Is there a similar report or known issue?
7. Is it a faulty test script, fixture, or environment?
8. What are the impact and risk?
9. Who needs to investigate and when is a decision needed?

### 13.2. Common Triage Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| Confirmed defect | Product verified wrong | Assign owner, severity, priority |
| Need more information | Missing data/evidence | Request specific additions |
| Cannot reproduce | Not yet reproducible under current conditions | Keep report, investigate differences |
| Duplicate | Same defect already reported | Link to original report |
| Environment issue | Environment conditions not met | Route to environment owner |
| Test issue | Script or expected is wrong | Fix test basis/script |
| By design | Behavior matches current specification | Explain using requirement source |
| Requirement clarification | Specification unclear or conflicting | Route to requirement owner |
| Deferred/rejected | Decision not to fix now or not to address | Record reason and accepted risk |

Do not use Rejected to dismiss a report without explanation. If behavior is by design, point to the requirement or design decision serving as the basis.

### 13.3. Triage Is Not About Finding Someone to Blame

The goal is to identify conditions, risk, and required actions. Do not turn reports into personal critiques or accusations against code authors. Neutral language and concrete evidence keep the team focused on solving the problem.

## 14. Handling Cannot-Reproduce Reports

"Cannot reproduce" is an investigation result at the present time; it does not prove the symptom never happened.

### 14.1. Check Differences in Conditions

Compare between discovery and retry:

- Build, commit, and artifact.
- Config and feature flags.
- Browser/device/client.
- Account, role, tenant.
- Dataset and initial state.
- Timezone, locale, and clock.
- Dependency health.
- Request sequence and concurrency.
- Network profile.

A small change in any factor can make the symptom disappear.

### 14.2. Preserve Evidence from the Failed Run

Do not submit a report only after a passing retry. Keep:

- Request/trace ID of the failed run.
- Timestamp and timezone.
- Relevant logs/metrics.
- Input, seed, and fixture reference.
- Screenshots/video.
- Build and environment snapshot.

The first failure may contain the only evidence of the defect.

### 14.3. Narrow the Scope

Try reproducing with:

- The same build and fixture.
- The same conditions with fewer steps.
- A controlled dependency.
- Recorded frequency/concurrency.
- Another environment with a clear baseline.

Changing one key factor at a time helps pinpoint the relevant variable. Record results even when not reproduced.

### 14.4. When to Close or Pause?

Per workflow, a report may move to Cannot Reproduce, Need Information, or Deferred. Before closing, record:

- Conditions tried.
- Attempt count and results.
- Preserved evidence.
- Reason investigation cannot continue yet.
- Conditions to reopen.

If the bug carries high risk, consider monitoring or mitigations even when not yet reproduced.

## 15. Duplicates, Linking, and Defect Scope

### 15.1. When Is It a Duplicate?

Two reports may be duplicates if they describe the same underlying defect, the same core condition, and the same incorrect outcome. Having the same error message is not enough to conclude duplicate; multiple causes can produce the same symptom.

### 15.2. How to Handle Duplicates

- Keep one report as the primary record.
- Link remaining reports to the primary record.
- Keep unique evidence and conditions from each discovery.
- Update user count/scope if the new report expands impact.
- Do not delete independent reproduction information.

### 15.3. One Defect or Multiple Defects?

For example, an API returning 500 and a worker failing to process an event may be two symptoms of one common cause or two independent defects. Trace and investigate before splitting or merging. Do not create multiple tickets just because multiple assertions failed in one run; equally, do not merge bugs with different causes and owners simply because they appear on the same screen.

## 16. Defect Lifecycle and Fix Verification

Actual workflows vary by tool and organization. An illustrative lifecycle:

1. **New / Reported:** Report created, awaiting triage.
2. **Triaged / Accepted:** Confirmed to need investigation or fixing.
3. **Assigned / In Progress:** Has an owner and is being worked on.
4. **Fixed / Ready for Retest:** Fix deployed to a testable build.
5. **Retest:** Tester reruns reproduction steps on the new build.
6. **Verified / Closed:** Fix meets expected results and evidence is recorded.
7. **Reopened:** Symptom persists or recurs under confirmed conditions.

Statuses such as Deferred, Duplicate, Cannot Reproduce, or Rejected may appear depending on workflow.

### 16.1. Retest and Regression Testing

- **Retest:** rerun the specific defect steps to verify the symptom is fixed.
- **Regression test:** check related behaviors to detect changes that broke other functionality.

Example fix for duplicate registration:

- Retest: resend the same request/idempotency key per old steps, verify only one registration exists.
- Regression: check normal enrollment, retry after timeout, two concurrent requests, full class, and relevant roles.

### 16.2. Verify the Right Build

Do not confirm a fix merely because the environment was deployed. Record:

- Build/commit containing the fix.
- Deployment ID.
- Schema migration if any.
- Relevant config/flags.
- Environment and fixture.

If the test runs on a build without the fix, the result cannot verify the fix.

### 16.3. When Retest Still Fails

Record:

- Steps used.
- New build.
- Actual result.
- New evidence.
- Any difference compared to the initial run.

If the same symptom remains, reopen or update the ticket per workflow. If the symptom changed, a separate defect or broader analysis may be needed; do not automatically assume it is the same bug.

### 16.4. When Retest PASSES

Record verification evidence, build, and regression scope executed. Do not delete the original report or edit the initial actual result. History must retain both the initial failure and post-fix results.

## 17. Usable Defect Report Template

The template below is a content framework. Adjust fields according to your team's defect management tool and policy.

~~~markdown
# [Component] Symptom + condition

## Summary
Describe in one to three sentences the incorrect behavior and impact.

## Test basis
- Requirement / acceptance criterion:
- Test case:
- Contract / rule:

## Preconditions
- Account/role/tenant:
- Data state:
- Config/feature flag:
- Dependency:

## Steps to reproduce
1. ...
2. ...
3. ...

## Expected result
- ...

## Actual result
- ...

## Test data
- Fixture/version:
- Entity IDs:
- Input values:
- Namespace:
- Reset/cleanup:

## Build and version
- Application/build:
- Commit/artifact digest:
- Related service versions:
- Schema/migration:
- Test tool/version:

## Environment
- Environment ID:
- OS/browser/device:
- Locale/timezone:
- Network/config:
- Dependency status:

## Reproducibility
- Attempts:
- Failures:
- Trigger conditions:
- Last observed time:

## Impact and classification
- User/business impact:
- Severity proposal:
- Priority proposal:
- Workaround:

## Evidence
- Screenshot/video:
- Request/response:
- Logs/trace:
- Record/query reference:
- Redaction note:

## Notes
- Known differences:
- Hypothesis (clearly labeled):
- Related reports:
~~~

Do not fill in sample values as though they were real events. Every field must come from the actual execution or confirmed source.

## 18. Complete Example: Retry Creating Duplicate Registration

### 18.1. Report

**Title:** Retrying with the same idempotency key creates two CONFIRMED registrations for one student and class.

**Summary:** When a class enrollment request is processed by the server but the first response is lost before reaching the client, the client retries with the same payload and idempotency key. The API returns success, yet test data contains two CONFIRMED registrations for the same student/class. This can exceed class capacity and miscount enrollments.

**Test basis:**

- Rule: a student may have at most one CONFIRMED registration for a class.
- Retry rule: the same idempotency key must represent the same operation.
- Test case: REG-IDEMP-04.

**Preconditions:**

- STU-104 is in ACTIVE status.
- CLS-21 is in OPEN status.
- Initial remaining capacity is at least two spots.
- STU-104 has no CONFIRMED registration in CLS-21.
- The integration-qa environment has a fault proxy configured for the test.

**Steps:**

1. Log in using test account STU-104.
2. Send registration request for CLS-21 with idempotency key TEST-REG-104.
3. Fault proxy allows the server to process but blocks the response returned to client.
4. Confirm the client receives a timeout.
5. Resend the same request body and same idempotency key.
6. Query STU-104's registrations in CLS-21 via the test read interface.

**Expected:**

- Only one registration exists for the STU-104/CLS-21 pair.
- Final status is CONFIRMED.
- Retry returns the result corresponding to the same operation.
- Capacity decreases by only one spot.
- Only one confirmation event is emitted per contract.

**Actual:**

- API returned success on the retry.
- Two registrations with different IDs were found for the same student/class.
- Both records have status CONFIRMED.
- Two confirmation events appeared in the event test view.

**Reproducibility:** 3/5 runs with the fault proxy positioned after the server wrote the registration and before the response reached the client. Did not occur when sending a single request without retry.

**Build/version:**

- enrollment-api: qa build recorded in run artifact.
- Worker: version recorded in deployment snapshot.
- Schema: enrollment schema version recorded in test manifest.
- Test suite: REG-IDEMP-04 revision saved with the run.

**Environment:**

- Environment ID: integration-qa-01.
- Namespace: defect-reg-2026-104.
- Database and broker: test instances.
- Fault proxy: response-loss-after-commit profile.
- Locale/timezone: vi-VN / Asia/Ho_Chi_Minh.

**Evidence:**

- Credential-masked request/response.
- Request IDs and correlation IDs of both submissions.
- Two registration IDs.
- Traces for initial request and retry.
- Relevant event records.
- Test run artifact containing fixture and deployment snapshot.

**Impact:** Can cause duplicate enrollments, corrupt capacity, skew reports, and harm student experience. Assess further impact if the class has only one spot left.

**Hypothesis:** The retry branch may not look up the existing operation by idempotency key before creating a new record. This is a hypothesis and requires verification via trace/code review.

### 18.2. Why Is This Report Investigable?

- Explicitly states the condition that dropped the response after server processing.
- Records the same idempotency key across both requests.
- Includes preconditions on initial state.
- Expected/actual give concrete counts and statuses.
- Includes reproduction rate and trigger conditions.
- Includes build, environment, namespace, and evidence references.
- Separates observations from cause hypothesis.

## 19. Practice Exercise: Completing an Under-Specified Report

A tester submits a report:

> "File upload failed on staging. Tried a few times. Please fix soon."

Additional information from the tester:

- Used an ACTIVE student account.
- Assignment AS-10 is OPEN.
- PDF fixture file size is 18 MiB.
- Upload limit per test plan is 20 MiB.
- Browser is the pinned version in the test matrix.
- API returned 413 Payload Too Large.
- Test only reproduces on the new build deployed this morning.
- Some runs succeeded, some runs failed.

### Questions

1. Write a clearer title.
2. Which preconditions and steps need to be added?
3. How should expected and actual be written?
4. Which build/environment details need to be gathered?
5. What evidence is needed to distinguish API, gateway, and storage errors?
6. How should reproducibility be recorded?
7. Can we conclude the root cause is a misconfigured upload limit?

### Guided Solution

**1. Title:** "18 MiB PDF upload intermittently returns 413 despite 20 MiB test plan limit on new build".

**2. Preconditions/steps:** record synthetic user ID, role, assignment state, file fixture ID/checksum, namespace, upload endpoint, and upload method. Steps must clarify whether the same file or different files were re-uploaded, whether a new session was used, and timestamps of each attempt.

**3. Expected:** a request with an 18 MiB file not exceeding the 20 MiB limit must be accepted per contract, assuming the limit applies to the specified size measure. Actual: API returned 413 on some attempts; record response body/error code and request ID. Clarify whether 20 MiB applies to file size or the entire multipart request.

**4. Build/environment:** application build/commit/digest, gateway/reverse proxy config, upload service version, storage adapter version, deployment ID, feature flags, browser version, network profile, and config snapshot.

**5. Evidence:** request Content-Length and multipart metadata, response headers/body, gateway access logs, application logs/traces, storage quota/policy, and actual upload limits at each layer. Mask cookies/tokens.

**6. Reproducibility:** record attempt count and 413 count, e.g., 3/10; record timestamps, request IDs, and conditions for each attempt. Do not write merely "sometimes".

**7. Cannot conclude yet:** the gateway may enforce a different limit, multipart overhead may push the request past 20 MiB, configuration may differ across replicas, or storage may reject it. Evidence is needed to distinguish these. Record misconfiguration as a hypothesis until verified.

## 20. Pre-Submission Defect Report Checklist

### Problem Description

- [ ] Title describes component, symptom, and prominent condition?
- [ ] Summary states incorrect behavior and impact?
- [ ] Actual observations are separated from hypotheses?
- [ ] Expected is grounded in a requirement/contract/rule?
- [ ] Actual has concrete values, statuses, or error codes?

### Reproduction and Data

- [ ] Preconditions are clear?
- [ ] Steps are numbered and followable?
- [ ] Each step includes necessary actor, action, and input?
- [ ] Test data, fixture version, IDs, and namespace are recorded?
- [ ] Initial data state and cleanup are described?
- [ ] Concurrency/timing/retry conditions are recorded if relevant?

### Version and Environment

- [ ] Build ID, commit/artifact digest, and deployment are identified?
- [ ] Relevant service/dependency versions are recorded?
- [ ] Schema/migration version is recorded if needed?
- [ ] Environment ID, OS/browser/device, and relevant configs are recorded?
- [ ] Locale/timezone/network and feature flags are recorded when impactful?

### Reproducibility and Evidence

- [ ] Attempt count and occurrence count are recorded?
- [ ] Trigger conditions and last observed time are recorded?
- [ ] Appropriate screenshots/video/request/response/logs/traces are attached?
- [ ] Evidence includes request/correlation IDs and timestamps?
- [ ] Secrets and sensitive data have been masked?
- [ ] Evidence is tied to specific steps and actuals?

### Triage and Lifecycle

- [ ] Severity and priority are proposed per policy with rationale?
- [ ] Impact and workaround are described?
- [ ] Searched for duplicates/related issues?
- [ ] Owner and next status are clear?
- [ ] Target build and conditions for retest are specified?
- [ ] Related regressions have been identified?

**Key takeaway:** a good defect report enables others to reproduce and verify a discrepancy without guessing. Clearly record preconditions, steps, test data, expected/actual, reproduction rate, build/version, environment, and evidence. Use queryable IDs and fixtures, preserve failure context, mask sensitive data, and separate facts from hypotheses. Severity reflects consequences; priority reflects handling order. When a fix is deployed, retest on the right build and run risk-based regressions, keeping original evidence history alongside verification results.
