# Writing Bug Reports with Preconditions, Reproduction Steps, and Actual Results

A good bug report helps the recipient understand exactly what is wrong, under what conditions the defect appears, and how to reproduce it without repeatedly asking the reporter follow-up questions. A single line like "API failed", a screenshot without context, or a standalone stack trace is rarely enough to investigate. The assignee needs to know which version of the system was running, what data was used, which actions were performed, what the actual result was, and which requirement the expected result is based on.

A bug report is the bridge between discovery during testing and remediation work. It needs enough detail for an engineer to reproduce the issue, determine the impact scope, find the root cause, and write a regression test. Its content must be accurate, neutral, verifiable, and protect sensitive data.

This article guides you through building a defect report with a focus on **preconditions, reproduction steps, expected results, and actual results**. The following sections cover how to record the environment, frequency, test data, evidence, impact severity, examples across API/UI/database/asynchronous flows, a report template, and post-fix verification criteria.

## 1. Goals of a bug report

A bug report should help the team quickly answer the following questions:

- What is behaving incorrectly?
- What behavior is expected and on what basis?
- When did the defect appear, and on which version and environment?
- What conditions are required before reproducing?
- Which actions must be performed, and in what exact order?
- How does the actual result differ from the expected result?
- How frequently does the defect occur?
- What evidence supports the conclusion?
- Who needs to handle it and at what priority?

A good report does not need to be long at all costs. It needs enough information for someone else to re-run the scenario and observe the same discrepancy.

### 1.1. A report is different from a log

Logs are raw data recorded by the system at runtime. A report selects and organizes evidence to describe a defect. Do not paste an entire log into the description and ask the recipient to find the problem themselves.

A report can reference logs, traces, screenshots, or videos using an Artifact ID or internal link. The description must still state the symptom, preconditions, reproduction steps, expected result, and actual result.

### 1.2. A report is different from an incident report

A defect report focuses on a failing product behavior or test condition. An incident report focuses on an operational event, impact scope, timeline, mitigation, and service recovery. A defect may be the cause of an incident; the two records should be linked, but one does not necessarily replace the other.

### 1.3. A report is a living document

During investigation, initial hypotheses may change. Clearly record what has been confirmed, what is still a hypothesis, and who made the update. Do not silently overwrite the original result and erase the discovery history.

## 2. Minimum structure of a defect report

A report typically includes the following fields:

| Field | Content | Why it is needed |
|---|---|---|
| Title | Component + concise symptom | Quick search and categorization. |
| Summary | One or two sentences describing the defect | Readers understand the issue before inspecting details. |
| Preconditions | Conditions required before execution | Establish the right initial state. |
| Environment | Build, version, OS, runtime, browser, config | Know where the defect appeared. |
| Test data | Fixture, input, redacted account/namespace | Recreate the same data. |
| Steps to reproduce | Ordered, sufficiently specific actions | Make execution repeatable. |
| Expected result | Correct outcome per requirement/contract | Provide a baseline for comparison. |
| Actual result | Observed outcome | Prove the discrepancy. |
| Frequency | Occurrence rate and number of attempts | Assess stability/reproducibility. |
| Evidence | Logs, traces, screenshots, reports, IDs | Support verification. |
| Impact | Affected users, workflows, data, releases | Assess severity and scope. |
| Severity/Priority | Impact severity and handling order | Coordinate remediation work. |
| Owner/Links | Team, component, requirement, related issues | Manage ownership and traceability links. |

Not every defect management tool has dedicated fields for all items above. If a field is missing, place the content in the description under consistent headings so it remains searchable and readable.

## 3. Writing a clear, searchable title

The title should describe the component and the observed symptom. Avoid generic titles such as "Login bug", "API error", "Test fail", or "Cannot run".

### 3.1. Title pattern

You can use the structure:

~~~text
[Component/Workflow] + [Observed symptom] + [Relevant condition]
~~~

Examples:

- [Orders API] Creates duplicate orders when client retries after response timeout.
- [Checkout UI] Total amount does not update after changing product quantity.
- [User import] Records with duplicate email are accepted instead of returning a validation error.
- [JUnit suite] Previous test's request context leaks onto worker thread.
- [Report export] CSV file drops rows when dataset contains Unicode characters.

The title describes what was observed, without concluding the root cause before evidence exists. If the root cause is confirmed later, it can be added in the analysis section.

### 3.2. One report per actionable defect

If a single run discovers multiple independent failures, create a separate report for each defect and link them to the same run. Do not bundle a login failure, an export bug, and a permission error into one ticket just because they appeared at the same time.

You can use a parent issue or incident to group defects that share a common root cause.

### 3.3. Avoid conclusory or subjective wording

Use "response returns status 500 after save operation" instead of "API is terrible". Use "reproduced 4/5 times" instead of "always fails" if you have not measured enough runs. Describe facts so readers can evaluate objectively.

## 4. Recording preconditions

Preconditions describe the state that must exist before starting the reproduction steps. Without these conditions, someone else may follow the exact steps and not encounter the defect.

### 4.1. Account and permission conditions

Record the required role, permissions, or account state:

- Which tenant the user belongs to.
- Relevant role or permissions.
- Whether the account is active, locked, or pending.
- Authentication mode.
- Feature flags or entitlements that must be enabled.

Use test accounts or synthetic identifiers. Never write passwords, access tokens, cookies, or secrets in a report.

### 4.2. Data conditions

Record the data that must exist before execution:

- Record type and state.
- Relationships between records.
- Counts or filter conditions.
- Fixture/dataset version.
- Namespace or tenant.
- Seed if data is randomly generated.

Example: "There is one order in CONFIRMED status, belonging to a test customer in tenant qa-run-42, with two order lines and currency VND." This is far more useful than "test data prepared".

### 4.3. System conditions

State the status of services and dependencies if they affect the scenario:

- Running providers/services.
- Database schema or migration version.
- Available brokers/topics.
- Whether cache must be warm or empty.
- Logged-in browser/session state.
- Active background jobs or consumers.

Record only relevant conditions. Do not turn the report into an inventory of every service in the system.

### 4.4. Time and environment conditions

For defects depending on time, timezone, schedules, or asynchronous state, record:

- Timestamp or time window of occurrence.
- Timezone.
- Clock/fake clock if used by the test.
- Configured deadline or timeout.
- Locale if formatting/parsing is involved.
- Wait duration before observation.

If the defect depends on ordering or parallel execution, record execution order, worker count, shard, and concurrency.

### 4.5. Preconditions must be verifiable

Whenever possible, write preconditions as verifiable conditions. For example, "database contains exactly one record with status=PENDING" can be verified via a query; "database is in a good state" is too vague.

## 5. Recording environment and version

The same test can produce different results across builds, runtimes, or dependency versions. The environment must be detailed enough to identify the exact combination tested.

### 5.1. Build information

Record:

- Application/service name.
- Version or build number.
- Commit SHA or artifact digest.
- API/protocol version.
- Database schema/migration version.
- Feature flag/config revision.
- Relevant dependency versions.

Never write only "latest version", as that label can change after the report is created.

### 5.2. Runtime and runner

Depending on the test type, record:

- OS or container image digest.
- JDK/.NET/Node/Python runtime version.
- Test framework and plugin versions.
- Browser and driver versions.
- Locale, timezone, and charset.
- CPU/memory class or runner type if the defect is resource-related.

### 5.3. Deployment environment

Distinguish local, CI, test, staging, and production-like environments. Record region/cluster/namespace as needed, without exposing sensitive endpoints or internal topology in broadly accessible tickets.

### 5.4. Relevant configuration

Record non-sensitive configuration names and values that affect behavior. For secrets, record only that the secret reference/version was loaded or verified successfully; never record the secret value.

### 5.5. Example environment block

~~~text
Environment
  Service: orders-api
  Build: 4.2.1+build.1842
  Commit: 8f21c9a
  API contract: v3
  Runtime: JDK 21
  Database: PostgreSQL 16
  Schema revision: 2026.12.04-02
  Runner: linux-container, image digest sha256:...
  Test framework: JUnit Jupiter 5.x
  Environment: integration / namespace qa-run-42
  Timezone: UTC
~~~

Values in this example illustrate formatting only. Actual reports must pull values from the run manifest.

## 6. Writing steps to reproduce

Steps must describe actions in sequence with enough precision for someone else to repeat them. Each step should contain one clear action and avoid bundling unrelated operations.

### 6.1. Principles for writing steps

- Number steps sequentially.
- Use concrete verbs: open, select, enter, send, wait, load, query.
- Specify input data if it affects the outcome.
- State the condition to observe after key steps.
- Do not omit setup actions that were performed.
- Do not insert conclusions or hypotheses into steps.
- Specify whether the action was performed via UI, API, CLI, or database.

### 6.2. Good steps vs. vague steps

| Vague | Specific |
|---|---|
| Log in and create an order. | Log in with an account having role ORDER_EDITOR in tenant qa-run-42. |
| Enter data and save. | Enter quantity=2, currency=VND, and click Save once. |
| Wait a bit. | Wait up to 10 seconds until the status badge changes to CONFIRMED. |
| Open the report. | Open Reports → Monthly → select period 2026-11 → click Export CSV. |
| Send request. | Send POST /orders with the attached payload and the X-Correlation-ID header recorded in the report. |

### 6.3. Steps must be self-contained

Do not assume the reader knows which record is open or which session is logged in. If prior actions are required, put them in preconditions or state them explicitly in steps.

### 6.4. Record the triggering action

If the defect only occurs after a specific action such as refresh, double-click, back navigation, retry, or cancel, describe the exact trigger. Do not replace a double-click with a single click in the report, as that may change the root cause.

### 6.5. Do not insert workarounds into reproduction steps

Workarounds can be recorded separately. Steps must describe the path leading to the original defect—do not add extra refresh or retry steps to "force it to happen" unless that itself is the trigger.

## 7. Expected result and actual result

These are the two most important sections for proving a discrepancy.

### 7.1. Expected result must have an authoritative basis

Expected results should come from:

- Requirements or acceptance criteria.
- API/schema/consumer contracts.
- Business rules.
- Approved design specifications.
- Supported behavior in the support policy.
- Data invariants or security policies.

If the expected result is only the tester's assumption, note that explicitly and confirm with the product owner before concluding it is a defect.

### 7.2. Actual result must be a concrete observation

Record accurately:

- Status code or error code.
- Incorrect field/value.
- Displayed UI state or message.
- Whether records were created/not created.
- Whether events were emitted/not emitted.
- Completion time or timeout.
- Number of side effects.
- Artifact IDs supporting the observation.

Avoid words like "wrong", "incorrect", or "doesn't work" without stating the specific observed manifestation.

### 7.3. Place expected and actual side by side

~~~text
Expected:
  When sending the same idempotency key for the same order-creation intent,
  the system creates only one order and returns the result of that operation.

Actual:
  The first call timed out on the client. When resending the same business request,
  the system created a second order with a different ID.
~~~

This pair shows the violated invariant without speculating on internal root cause.

### 7.4. Record side effects as well

An operation may return the right response while causing wrong side effects. For instance, an API returns 200 while the database creates two records. Record both the response and the final state if they differ.

### 7.5. Explicitly distinguish "not observed"

If a test cannot verify an outcome, do not interpret that as "did not happen". For example, "no event received within the 10-second observation window" differs from "event was not published". The first is an observation; the second is a conclusion requiring further evidence.

## 8. Recording frequency and reproducibility

Frequency helps distinguish consistent defects from flaky behavior and assess impact.

### 8.1. Record attempt counts

Use a format such as:

~~~text
Reproduction rate: 4/5 attempts
Observed on: CI worker-3 and worker-5
Not observed: local run, 3 attempts
First observed: run ci-8421
~~~

Avoid "always" or "sometimes" without counts or observation scope.

### 8.2. Distinguish reproduction rate from user impact rate

A test reproducing 5/5 times does not mean 100% of users are affected. Record separately:

- Reproduction rate under test conditions.
- Percentage of affected requests/users if telemetry is available.
- Number of affected tenants, workflows, or versions.
- Observation time window.

### 8.3. Record conditions under which the defect appears

Examples:

- Occurs only when running with 8 or more workers.
- Occurs only on the pinned Firefox version.
- Occurs only when a record contains Unicode combining characters.
- Occurs only when the first response is lost after commit.
- Occurs only after another test mutates the system timezone.

These conditions help narrow the reproduction scope.

### 8.4. For intermittent defects

Record both passing and failing attempts, seed, worker, execution order, and retry history. Do not attach only the final passing attempt.

## 9. Preparing and describing test data

Data must be specific enough to recreate preconditions without leaking sensitive information.

### 9.1. Use fixture IDs or data namespaces

Record fixture version, dataset ID, namespace, tenant, and seed. If data resides in a database, use synthetic record IDs or redacted keys so authorized engineers can locate the exact record.

### 9.2. Describe the minimal necessary data

You do not need to put the entire dataset in the ticket. State the relevant fields and values needed to reproduce:

~~~json
{
  "customerRef": "customer-test-42",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-100",
      "quantity": 2,
      "unitPrice": 150000
    }
  ]
}
~~~

This payload is an illustrative example. If real data is sensitive, use synthetic data sharing the same defect-triggering characteristics.

### 9.3. Record schema and data state

State schema revision, migration version, and record state. An ID alone is insufficient if the record mutated across runs.

### 9.4. Record seeds for random data

If the test uses a random generator, save the seed and generator version. For property-based tests, save the shrunk counterexample or minimal failing input.

### 9.5. Protect data

Do not record passwords, tokens, cookies, session IDs, private keys, payment credentials, or real PII. Use meaningful placeholders and Artifact IDs with appropriate access controls.

## 10. Collecting evidence and linking artifacts

Evidence should support every claim in the report.

### 10.1. Appropriate artifacts by defect type

| Defect type | Useful evidence |
|---|---|
| API | Redacted request/response, status, relevant headers, trace ID. |
| UI | Screenshot, video, DOM snapshot, browser console, network log. |
| Database | Bounded query results, row IDs, transaction/operation ID. |
| Async/event | Message ID, correlation ID, consumer log, offset/state. |
| Performance | Latency histogram, resource metrics, trace, and load profile. |
| Infrastructure | Health probe, runner log, container event, CPU/memory/disk. |
| Security | Access decision, policy result, access-controlled audit record. |

### 10.2. Tie artifacts to the exact attempt

Every artifact must link to run ID, test ID, execution ID, and attempt ID. On retries, never overwrite screenshots or logs from the initial attempt.

### 10.3. Highlight relevant evidence excerpts

In the report, point to specific timestamps, trace spans, log line ranges, or screenshots. Do not ask readers to download hundreds of megabytes of logs when you can point to the relevant section.

### 10.4. Verify links before submitting

Confirm that artifacts were uploaded, links resolve for intended recipients, and access permissions are correct. Local links on an ephemeral worker become unusable once the job finishes.

### 10.5. Redaction and retention

Redact secrets and PII before storing or sharing. Use an evidence store with retention policies and access controls; never attach raw production data to broadly accessible tickets.

## 11. Classifying defects and describing impact

Reports should include a preliminary category and confidence level. You do not need a complete root cause to file a ticket, but you must distinguish fact from hypothesis.

### 11.1. Initial categories

- Product: behavior violates a requirement or contract under valid conditions.
- Test: incorrect assertion, synchronization, mock, harness, or isolation.
- Data: fixture, seed, schema state, or record violates preconditions.
- Infrastructure: runner, network, dependency, resource, or environment unavailability.
- Unknown: evidence is not yet sufficient to determine.

There can be a primary category and a contributing category. For example, network interruption may be the trigger, while missing idempotency is the product defect.

### 11.2. Severity and priority

Severity describes impact magnitude; priority describes remediation order. The two values do not have to match.

Assess severity based on:

- User or workflow impact.
- Data loss or corruption.
- Security/privacy impact.
- Affected service/tenant scope.
- Availability of a safe workaround.
- Transaction integrity.
- Release or rollback capability.

Priority also depends on deadlines, release windows, number of blocked stakeholders, and engineering capacity.

### 11.3. State impact scope factually

Instead of "affects all users", write "observed across 3 test tenants on provider build X; no production telemetry is included in this report". Do not extrapolate beyond the evidence.

## 12. Example report for an API defect

Scenario: client sends an order-creation request, the server commits, but the response is lost. Retrying may create a duplicate.

~~~text
Title:
[Orders API] Creates two orders when retrying after response timeout

Summary:
The same order-creation intent is resent after a client timeout.
The system creates two orders with different IDs.

Preconditions:
- Provider build: 4.2.1
- API contract: v3
- Database schema: revision 2026.12.04-02
- Tenant: qa-run-42
- Client sends idempotency key K-test-8421
- No order with this business reference exists before execution
- Fault-injection proxy configured to drop the first response after upstream commit.

Steps:
1. Send POST /orders with payload in Artifact art-request-1.
2. Allow server to process and commit the transaction.
3. Use fault-injection proxy to drop the first response after server commit; verify commit via trace or record evidence.
4. Client resends the same payload with the same idempotency key.
5. Query orders by the business reference used.

Expected:
Only one order exists. Retrying with the same idempotency key returns the result
of the original operation or an equivalent state per the API contract.

Actual:
Two different order IDs exist for the same business reference.

Frequency:
Reproduced 3/3 attempts in the integration environment.

Evidence:
- Run: ci-8421
- Trace: trace-91ab
- Request artifact: art-request-1
- Response/timeout log: art-client-2
- Record IDs: order-1001, order-1002

Impact:
Risk of duplicate orders when a response is lost after commit.

Category:
Primary: Product (idempotency behavior)
Contributing: Network interruption

Environment:
Provider 4.2.1, JDK 21, PostgreSQL 16, integration namespace qa-run-42
~~~

The report does not assert internal mechanisms without trace/database evidence. If only a client timeout and two records were observed, state those two facts and add deeper analysis later.

## 13. Example report for a UI defect

Scenario: total amount fails to update after changing quantity.

~~~text
Title:
[Checkout UI] Total amount does not update after quantity changes

Preconditions:
- User has role CUSTOMER.
- Cart contains SKU-100, quantity=1.
- Displayed unit price is 150000 VND.
- Browser and viewport are recorded in the environment manifest.

Steps:
1. Log in with the test account.
2. Open the cart containing SKU-100.
3. Change quantity from 1 to 2.
4. Wait up to 5 seconds for cart update.
5. Observe line total and order total.

Expected:
Line total and order total update for quantity=2; with unit price 150000 VND
and no additional discount/tax, line total is 300000 VND.

Actual:
Quantity shows 2, but line total remains 150000 VND.

Frequency:
Reproduced 5/5 attempts on the Chromium build recorded in the run.

Evidence:
Before/after screenshots, browser console, request trace, and recalculation
endpoint response linked via Artifact IDs.

Impact:
Users may confirm an order displaying an incorrect total amount.
~~~

If the backend returns the right total while the UI retains the stale value, the evidence isolates a rendering/state update issue. If the API also returns the wrong value, the defect may lie in the pricing service or the UI-API contract.

## 14. Example reports for data and asynchronous processing

### 14.1. Fixture violating preconditions

~~~text
Title:
[User search test] User not found because fixture creates DISABLED status

Preconditions:
Dataset fixture-users-v7, namespace qa-run-51.

Steps:
1. Run setup fixture create-user-42.
2. Call GET /users?status=ACTIVE.
3. Look for user test-42 in the response.

Expected:
User test-42 appears because the scenario requires ACTIVE status.

Actual:
Fixture record has status=DISABLED so the query does not return the user.

Evidence:
Fixture setup log, sanitized row snapshot, and test report.

Category:
Data (primary), Test setup assertion (contributing).
~~~

### 14.2. Event not reflected within the observation window

~~~text
Title:
[Order projection] Read model does not reflect order after 10 seconds

Preconditions:
Order was created successfully and API returned an operation ID.
Contract specifies read model must reflect CONFIRMED status within 5 seconds.

Steps:
1. Create order with business reference BR-42.
2. Save operation ID from response.
3. Poll read model every 250 ms for up to 10 seconds.
4. Check order status by operation ID.

Expected:
Read model transitions to CONFIRMED within 5 seconds per contract.

Actual:
After 10 seconds, read model still returns PENDING.

Frequency:
Reproduced 2/5 attempts; the other three updated within 2 seconds.

Evidence:
Producer trace, event ID, consumer log, read-model query, and timestamps.

Category:
Inconclusive; need to inspect consumer lag, poison messages, and projection logic.
~~~

Do not write "event was not published" if you only observed an un-updated read model. Inspect the producer, broker, and consumer to determine whether the event was lost, delayed, or failed processing.

## 15. Example reports for flaky or infrastructure failures

### 15.1. Flaky test

~~~text
Title:
[Payment UI test] Submit button occasionally clicked before enabled

Preconditions:
Payment form has one valid payment method; running on pinned runner image.

Steps:
1. Open payment form.
2. Select prepared payment method.
3. Wait for form validation to complete per current test logic.
4. Click Submit.
5. Observe submit state and payment creation outcome.

Expected:
Button is clicked only when enabled; one payment is created.

Actual:
On some attempts, click occurs while button is still disabled;
test hits timeout or no payment is created.

Frequency:
Failed 2/20 attempts; observed only on shard 3.

Evidence:
Video and DOM snapshot of failing attempts, test log, worker ID,
validation request trace, and attempt history.

Category:
Inconclusive; hypothesis is test synchronization or product validation latency.
~~~

### 15.2. Infrastructure failure

~~~text
Title:
[Integration runner] Database container restarts during suite execution

Preconditions:
CI run ci-8422, shard 4, runner image digest recorded.

Steps:
1. Start integration suite.
2. Tests begin creating fixtures in the PostgreSQL container.
3. Observe container restart event.
4. Subsequent tests receive connection refused.

Expected:
Database remains healthy throughout the execution window per runner config.

Actual:
Container restarted; 18 tests failed to complete setup.

Frequency:
Observed 1 time in this run; insufficient data to determine recurrence rate.

Evidence:
Container event, runner metrics, database startup log, and test report.

Category:
Infrastructure (provisional).
~~~

For infrastructure failures, record the number of affected tests and blocked phase. Do not file 18 separate product defects if all failures stem from a single database restart.

## 16. Recording verifiable reproduction rate, environment, and evidence

A report is valuable when the recipient can verify every part independently.

### 16.1. Reproduction rate with a denominator

Record attempt count, conditions, and outcomes. For example, "3/10 attempts on Linux workers, 0/5 locally" is much more useful than "occurs occasionally".

If the environment changes between attempts, separate the rates by environment rather than merging them into one number.

### 16.2. Recording attempts and order

For retries, parallel tests, or races, save attempt ID, worker ID, shard, execution order, and seed. Never delete the first attempt after a retry passes.

### 16.3. Evidence must support claims

If the report states the database created two records, attach row IDs or redacted query evidence. If it states the browser did not send a request, provide the corresponding network log or trace. A screenshot proves UI state only, not whether the backend processed anything.

### 16.4. Timing and correlation

Record timestamps with timezone and correlation/operation IDs. When services run across multiple hosts, clock skew can make timestamp ordering inaccurate; use trace parent/child relationships or sequence IDs when available.

## 17. From report to triage, fix, and verification

Bug reporting does not end when the ticket is created. Follow through until the cause is addressed and the behavior is verified.

### 17.1. Workflow states

A reference workflow:

~~~text
NEW
 |
 v
TRIAGED
 |
 +----> NEEDS_INFO
 |
 +----> DUPLICATE
 |
 +----> NOT_A_DEFECT
 |
 v
ASSIGNED
 |
 v
IN_PROGRESS
 |
 v
FIX_READY
 |
 v
VERIFICATION
 |
 +----> REOPENED
 |
 v
CLOSED
~~~

State names depend on the tool. What matters is having an owner, transition rationale, and audit history.

### 17.2. When more information is needed

If unable to reproduce, request specific missing details: fixture ID, build, unclear step, or missing evidence. Never reply "cannot reproduce" without stating the environment and number of attempts tried.

### 17.3. When marking as duplicate

Link the report to the canonical defect and preserve distinct evidence from the new discovery if it adds new conditions or scope. Being a duplicate does not mean the new occurrence is unimportant.

### 17.4. Verifying a fix

After a fix:

- Run the reproduction steps on the build containing the fix.
- Verify the expected result.
- Run relevant regression tests.
- Check versions/configurations listed in the support policy.
- Verify side effects and data integrity.
- Save post-fix evidence.
- Record build, run ID, and reviewer.

### 17.5. Conditional defect closure

Do not close solely on a single passing run. For intermittent defects, require an adequate number of repetitions, run under the concurrency or environment that triggered the failure, and check post-deployment telemetry if necessary.

## 18. Bug report template and checklists

### 18.1. Copyable defect report template

~~~text
TITLE:
[Component] Symptom observed under relevant condition

SUMMARY:
Brief description of the incorrect behavior and observed scope.

CATEGORY:
Primary:
Contributing:
Confidence: Confirmed / Probable / Unknown

PRECONDITIONS:
- Account/role/tenant:
- Required data and state:
- Service/dependency state:
- Feature flags/configuration:
- Other relevant conditions:

ENVIRONMENT:
- Environment:
- Build/version/commit:
- Runtime/OS/container:
- Browser/driver (if relevant):
- Database/schema:
- Dependency/API version:
- Locale/timezone:
- Runner/worker/shard:

TEST DATA:
- Fixture/dataset version:
- Seed:
- Namespace:
- Sanitized input or Artifact ID:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
State the correct behavior and requirement/contract source.

ACTUAL RESULT:
State the exact observed status, field, UI state, record, or side effect.

FREQUENCY:
- Attempts:
- Failures:
- Reproduction rate:
- Conditions where not observed:

IMPACT:
- Affected workflow/users/tenants:
- Data/security/release impact:
- Workaround:

EVIDENCE:
- Run/test/execution/attempt ID:
- Logs/traces/screenshots:
- Correlation/operation ID:
- Artifact links:

SEVERITY:
PRIORITY:
OWNER:
RELATED REQUIREMENT/CONTRACT:
RELATED DEFECT/INCIDENT:

NOTES:
Separate facts, hypotheses, and open questions.
~~~

### 18.2. Pre-submission checklist

- [ ] Title describes the component and symptom.
- [ ] Summary is concise and does not overclaim beyond evidence.
- [ ] Preconditions are sufficient to establish initial state.
- [ ] Build, version, environment, and configuration are recorded.
- [ ] Test data/fixture/seed are identifiable.
- [ ] Steps are numbered, concrete, and in exact order.
- [ ] Expected result cites a requirement/contract source.
- [ ] Actual result describes concrete observations.
- [ ] Frequency includes attempt count and denominator.
- [ ] Evidence is linked to the exact run/test/attempt.
- [ ] Impact, severity, and priority are separated.
- [ ] Secrets and personal data have been redacted.
- [ ] Owner and related links are identified.
- [ ] Reproducible or reproduction limits are explicitly documented.

### 18.3. Verification and closure checklist

- [ ] Reproduction steps no longer reproduce the defect on the fixed build.
- [ ] Regression test verifies the exact invariant.
- [ ] Key preconditions and environment conditions were preserved.
- [ ] Attempt history and post-fix evidence are saved.
- [ ] Side effects/data integrity were verified.
- [ ] Defect links to the commit/build/run containing the fix.
- [ ] Reviewer or owner accepts the verification result.

## Conclusion

An actionable defect report must describe preconditions before execution, triggering steps, an authoritative expected result, and a verifiable actual result. Environment, version, fixture, frequency, and evidence allow the recipient to reproduce the exact context instead of guessing. Reports should distinguish facts from hypotheses, symptoms from root causes, and severity from priority.

When reports follow a consistent structure, artifacts link to the right run/attempt, sensitive data is protected, and post-fix verification is documented, the team shortens triage time, reduces back-and-forth clarification, and turns every failure into a valuable regression case for future testing.
