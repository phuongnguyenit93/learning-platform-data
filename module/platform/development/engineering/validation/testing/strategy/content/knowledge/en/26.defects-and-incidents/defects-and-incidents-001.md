# Standardizing the Defect Logging, Classification, and Handling Process

A defect that is detected but not adequately logged may be reproduced repeatedly, passed across multiple teams without an accountable owner, or closed without evidence of a proper fix. These situations increase resolution time, cause defects to recur, and reduce confidence in the test suite. When a failure occurs in production, the team must also balance restoring service immediately with finding the root cause to prevent recurrence.

Within the scope of **VALIDATION_TESTING_STRATEGY**, the defect logging, classification, and handling process must create a unified flow from detection through verification to closure. Every defect needs enough information for others to understand, reproduce, or investigate it; impact severity and urgency must be assessed consistently; the owner and next step must be clear; and fix results must be verified with appropriate evidence. The process must connect defects from testing, operations, customer support, and production monitoring, while distinguishing immediate incident response from fixing the underlying cause in the product.

## 1. Aligning Definitions of Error, Defect, and Incident

### Defects Detected During Validation

In this process, a **defect** is a behavior, result, data, or attribute of a product that fails to meet requirements, contracts, acceptance criteria, or approved behavior. Defects may be detected through:

- Unit, component, integration, system, or E2E tests.
- Regression, performance, security, resilience, or compatibility testing.
- Code review, static analysis, and configuration checks.
- Acceptance testing or manual evaluation.
- Production monitoring, logs, traces, and alerts.
- Feedback from users, support teams, or integration partners.

A failing test does not automatically prove a product defect. The cause may lie in the test, data, environment, or external dependencies. The process must allow initial observations to be logged and then classified once evidence is gathered.

### Distinguishing Defect from Incident

An **incident** is an event that degrades or disrupts a service, impacting users, data, security, or business operations and requiring a coordinated response. An incident may stem from a defect, or from configuration, infrastructure, a third-party provider, operational actions, or a combination of factors.

| Concept | Focus | Example | Target Outcome |
|---|---|---|---|
| Defect | Product behavior violating requirements | Incorrect tax calculation for a data combination | Fix the root cause and verify regression |
| Incident | Ongoing impact on service or users | Many orders fail to complete payment | Restore service, limit impact, and investigate |
| Test failure | A test run fails or cannot complete | E2E times out waiting for callback | Classify as product, test, environment, or dependency issue |
| Problem/root cause | Underlying cause or condition generating one or more incidents | Non-idempotent retry causes duplicate transactions | Eliminate the cause and prevent recurrence |

An incident's impact may be mitigated through rollback or a workaround while the underlying defect remains. Therefore, incidents must be linked to defects, and both must be tracked until all required actions are complete.

### Distinguishing Product Defects from Testing Activity Failures

When a test fails, at least the following possibilities must be considered:

- **Product defect:** actual behavior violates requirements.
- **Test defect:** wrong oracle, assertion, selector, or test logic.
- **Data issue:** invalid fixture, seed, or initial state.
- **Environment issue:** service unavailable, misconfigured, or out of resources.
- **Dependency issue:** external API, sandbox, or provider experiencing problems.
- **Test infrastructure issue:** runner, container, network, or pipeline failure.
- **Undetermined:** current evidence is insufficient to conclude.

Do not label every timeout an environment issue or every assertion failure a product defect. Initial classification may change as investigation uncovers new data.

## 2. Designing a Unified Defect Handling Process

### Lifecycle Stages

A typical process includes:

1. **Detection:** capture signals from tests, reviews, monitoring, or users.
2. **Logging:** create a record with an identifier, description, evidence, and impact scope.
3. **Classification:** determine defect type, component, environment, severity, and urgency.
4. **Triage:** confirm validity, deduplicate, assess risk, and agree on priority.
5. **Assignment:** designate an owner, collaborating teams, and response deadline.
6. **Investigation:** reproduce, analyze root cause, and determine impact scope.
7. **Remediation:** fix the product, test, data, configuration, or process according to the cause.
8. **Verification:** run targeted checks, regression, and side-effect checks.
9. **Closure or continued tracking:** close when sufficient evidence exists; if incomplete, keep status and next action clear.
10. **Learning:** update tests, documentation, monitoring, review criteria, or process when needed.

~~~mermaid
flowchart TD
    A["Detect failure"] --> B["Log and assign ID"]
    B --> C["Classify and assess impact"]
    C --> D{"Is there an active impacting incident?"}
    D -->|Yes| E["Trigger incident response process"]
    D -->|No| F["Triage and prioritize defect"]
    E --> G["Mitigate impact / restore service"]
    G --> H["Investigate cause and link defect"]
    F --> H
    H --> I["Assign owner and remediate"]
    I --> J["Verify fix and regression"]
    J --> K{"Meets closure criteria?"}
    K -->|No| H
    K -->|Yes| L["Close and capture lessons"]
~~~

The diagram illustrates the general flow. Incident response may need to be coordinated in parallel with defect investigation; do not wait for root cause analysis to finish before starting service restoration.

### A Single Traceable Source of Truth

Teams should agree on where defect records are stored or on linking rules across tools. Not every organization must use a single tool, but critical information must not live only in chat, email, or temporary logs.

Each record should contain:

- A unique ID and links to related records.
- A short title describing the symptom.
- Detection time and occurrence time if known.
- Reporting person or system.
- Product, version, build, commit, and environment.
- Preconditions, reproduction steps, and relevant data.
- Expected result and actual result.
- Evidence: logs, traces, screenshots, videos, requests, or test reports.
- Classification, severity, priority, and status.
- Owner, collaborating teams, and next step.
- Links to pull requests, incidents, test cases, or change requests.

Do not record secrets, tokens, passwords, or unnecessary personal data in the record. Use masked identifiers and link to an access-controlled evidence store.

### Ensuring Defects Are Not Lost During Handoffs

When handing off a defect between QA, development, operations, or support, the record must answer:

- What happened?
- Who or which component is affected?
- How can it be reproduced?
- What evidence has been collected?
- What has been ruled out?
- Who owns the next step?
- When is the next update due?
- What conditions define completion?

Never bounce a defect with just "not on my side." If misclassified, document the evidence, reassign to the right owner, and preserve the decision history.

## 3. Writing High-Quality Defect Reports

### Writing Specific Titles and Descriptions

The title should state the incorrect behavior and key condition. For example:

- Poor: "Payment fails."
- Better: "Orders using a percentage discount code compute a higher total after payment callback."

The description must separate observed symptoms from cause hypotheses. Do not conclude "worker race condition" if you only observe delayed status updates. Instead write: "Order remains in PROCESSING after successful callback; suspect asynchronous update flow, need to check worker trace."

### Documenting Reproduction Steps

A good reproduction report typically includes:

1. Version or build under test.
2. Relevant environment and configuration.
3. Preconditions before execution.
4. Required data or fixtures.
5. Ordered action steps.
6. Expected result.
7. Actual result.
8. Occurrence frequency or number of attempts.
9. Scope of affected users or data.

If the defect does not reproduce consistently, state the number of runs, seed, timestamp, run ID, and varying factors. Do not write "always happens" when observed only once.

### Collecting Useful Evidence

Evidence may include:

- Test reports and test names.
- Structured logs and correlation IDs.
- Cross-service traces.
- Sanitized requests/responses.
- Screenshots, videos, or DOM snapshots for UI defects.
- Authoritative data state.
- Metrics on latency, errors, queue backlog, or resources.
- Application, dependency, schema, and configuration versions.
- Seed, fixture ID, and run ID.

Collect just enough to reproduce and diagnose. Artifacts need appropriate retention periods, access permissions, and deletion mechanisms.

### Distinguishing Facts, Hypotheses, and Conclusions

The record should separate three types of information:

- **Facts:** what was observed with supporting evidence.
- **Hypotheses:** explanations currently being tested.
- **Conclusions:** causes verified with sufficient confidence.

Example:

- Fact: payment callback returned success at 10:03; order API still returned PROCESSING at 10:04.
- Hypothesis: consumer processing the event is slow or did not receive the event.
- Conclusion after investigation: consumer received the event, but the status-update transaction rolled back due to a constraint violation.

This structure prevents recipients from mistaking initial guesses for confirmed causes.

## 4. Classifying Defects Across Multiple Dimensions

### Classifying by Source or Issue Type

A taxonomy may include:

| Category | Description |
|---|---|
| Functional | Incorrect business rules or functional results |
| Data | Incorrect, lost, duplicated, inconsistent, or unpreserved data |
| Integration | Incompatible API, event, schema, or protocol |
| Performance | Latency, throughput, or resource usage fails targets |
| Reliability | Timeout, connection loss, retry, or recovery behaves incorrectly |
| Security | Incorrect authentication, authorization, data exposure, or access control |
| Compatibility | Behavior differs across browsers, devices, runtimes, or versions |
| Usability/accessibility | User flow or accessibility fails criteria |
| Test automation | Incorrect test, fixture, helper, selector, or oracle |
| Environment/configuration | Incorrect configuration, infrastructure, or test environment |

Multiple labels may be applied if a defect spans categories. The taxonomy must be simple enough for reporters to choose accurately and detailed enough for trend analysis.

### Classifying by Detection Stage

Record where the defect was found:

- During development or code review.
- Unit/component test.
- Integration or contract test.
- System/E2E.
- Staging or acceptance.
- Production monitoring.
- Customer or partner support.

This information helps evaluate testing gaps. A functional defect escaping to production may indicate missing tests, unexecuted tests, unrepresentative data, or inadequate quality gates.

### Classifying by Impact Scope

Identify who and what is affected:

- A single user or account.
- A tenant or customer segment.
- A region, zone, or platform.
- A user journey or transaction type.
- Multiple services or the entire system.
- Data already altered or at risk of being unrecoverable.
- Security, privacy, or compliance impacted.

Scope may evolve during investigation. Update it as new evidence emerges and note the assessment timestamp.

### Classifying by Reproducibility

Labels may include:

- Always reproduces under documented conditions.
- Reproduces at a specific rate or under specific conditions.
- Occurs only in a specific environment or under specific load.
- Not yet reproduced, but backed by credible evidence.
- Identified as a test or environment issue.
- No longer reproduces after changes, but root cause unverified.

Do not close a defect just because one rerun passed. For intermittent defects, keep history of failed runs, seeds, and attempted conditions.

## 5. Assessing Severity and Priority

### Severity Measures Impact Seriousness

Severity reflects the consequences if the defect exists. Teams may define levels such as:

| Reference Level | Meaning | Example |
|---|---|---|
| Critical | Severe impact, broad scope, or major safety/data risk | Cross-tenant data exposure, critical data loss, core service outage |
| High | Important functionality broken, many users affected, or no suitable workaround | Cannot complete checkout in primary flow |
| Medium | Partial functionality affected, workaround exists, or limited scope | Report filter yields wrong results for one condition combination |
| Low | Minor impact, no significant effect on primary flows | UI alignment glitch that does not block operations |

This is an example taxonomy; organizations must define specific criteria aligned with their product and risk profile. Severity should not be based on emotion or the reporter's job title.

### Priority Measures Handling Urgency

Priority reflects the order and timing for fixing based on risk, commitments, dependencies, and cost of delay. A high-severity defect often has high priority, though not always identically.

For example, a critical defect in a disabled feature may need fixing before release without causing an active incident. A medium-severity defect blocking the release process may need immediate priority to unblock the critical path.

### Evaluating with Consistent Criteria

When determining severity and priority, consider:

- Impact on users and business operations.
- Scope and number of affected entities.
- Likelihood of data loss, corruption, or exposure.
- Availability of a safe workaround.
- Frequency and trigger conditions.
- Detectability and recoverability.
- Security, legal, or contractual obligations.
- Release timeline and cross-team dependencies.
- Cost of late remediation and risk of defect propagation.

Document the rationale for the rating, especially when severity and priority diverge or when risk acceptance is decided.

### Defining an Escalation Mechanism

Ratings may be escalated when additional users, regions, data, or impacts are discovered. Define who has authority to raise or lower severity and priority, what evidence is required, and how to notify the owner.

Never downgrade severity just to make reports look better or clear the backlog. When lowering a rating, record the reason and decision maker.

## 6. Triage and Defect Backlog Management

### Goals of Triage

Triage is the review process to confirm, classify, prioritize, and decide next steps. An effective triage session answers:

- Is this a valid defect?
- Is there a duplicate record or related defect?
- How clear are the scope and impact?
- What are the appropriate severity and priority?
- Is incident response needed?
- Which team or individual is accountable?
- Are there workarounds, additional tests, or mitigations?
- When is the next update required?

Triage does not need to be a long meeting. It can run as a managed queue with an accountable owner and appropriate review cadence.

### Handling Duplicates

Before creating a new record, search for defects with matching symptoms, conditions, versions, and components. If duplicate:

- Link the new record to the primary defect.
- Add new evidence or impact scope.
- Record occurrence counts and affected user groups.
- Raise priority if frequency or scope increases.
- Preserve reporting source history.

Do not merge two defects merely because they share an error message if their causes or impacts differ.

### Assigning Owners and Collaborators

Every open defect must have an owner accountable for the next step. An owner may be an individual or team, but one clear point of contact is required.

Roles may include:

- Reporter: provides conditions and evidence.
- QA/triage: verifies details and classifies.
- Technical owner: investigates and proposes a fix.
- Product owner: clarifies expected behavior and decides business priority.
- Incident commander or coordinator: coordinates response during an incident.
- Verifier: independently verifies the fix when risk requires.

Never leave a record "in progress" without a person and next action.

### Managing Deadlines and Waiting States

If a defect is waiting on information, environments, or dependent teams, record:

- What condition is awaited.
- Who or which team needs to respond.
- Next update due date.
- Work that can proceed while waiting.
- Impact of delay.
- Condition to resume.

Do not leave Blocked or Pending statuses open indefinitely without review.

## 7. Investigation and Root Cause Analysis

### Reproducing Under Controlled Conditions

Start from the defect record and recreate:

- The same version or commit.
- Relevant configuration and feature flags.
- The environment or an equivalent setup.
- Data, seeds, and initial state.
- Roles, permissions, and tenant.
- Event ordering and concurrency level.
- Timing or random seeds when relevant.

If unable to reproduce, do not discard initial evidence. Inspect differences between the failing run and reruns, such as load, timezone, dependency versions, queue state, or cleaned-up data.

### Using Logs, Metrics, and Traces

For multi-service flows, a correlation ID or trace ID links events end-to-end. Investigation should determine:

- Was the request received?
- Did the transaction commit?
- Was the message published and consumed?
- Did the worker retry or move it to a DLQ?
- Did external provider side effects occur?
- Did read models or caches converge?
- Were there permission, quota, timeout, or lock errors?

Conclusions should rest on authoritative data sources. Missing or unlinked logs are a gap to record as an improvement action.

### Root Cause Analysis

Methods may include:

- **5 Whys:** repeatedly ask "why" to move from symptoms to underlying conditions.
- **Fishbone/Ishikawa:** group causes across people, process, technology, data, environment, and measurement.
- **Fault tree:** analyze combinations of conditions leading to an undesired event.
- **Timeline analysis:** order events chronologically to spot races, timeouts, or wrong ordering.

Do not stop at "user made a mistake" or "missing test." Examine why the system allowed the invalid state, why tests missed it, or why the process failed to prevent it.

### Distinguishing Root Cause from Contributing Factors

An incident may involve multiple factors:

- Trigger: the immediate event causing the failure to surface.
- Root cause: the underlying condition making the system vulnerable to failure.
- Contributing factor: a factor increasing probability or impact.
- Detection gap: why the defect was not caught earlier.
- Recovery gap: why recovery was slow or incomplete.

State confidence levels clearly. If the cause is unverified, keep the investigation open rather than recording a hypothesis as a conclusion.

## 8. Remediation and Change Management

### Selecting Appropriate Actions

Remediation actions may include:

- Fixing product logic or data.
- Changing APIs, schemas, events, or contracts.
- Fixing configuration or infrastructure.
- Adding input, permission, or validation controls.
- Improving retry, idempotency, and recovery.
- Fixing tests, fixtures, helpers, or oracles.
- Adding logs, metrics, traces, or alerts.
- Updating documentation, runbooks, or training.

One defect may require multiple actions. For example, fixing a worker for idempotent handling while adding tests for duplicate messages and metrics for abnormal retries.

### Workarounds and Long-Term Fixes

A workaround reduces short-term impact but may not eliminate the root cause. For instance, disabling a feature flag or rolling back a version can restore service while a permanent fix is developed and verified.

The record must specify:

- The active workaround.
- Risks and limitations of the workaround.
- Who is responsible for monitoring it.
- Conditions for removing the workaround.
- The long-term fix and target timeline.
- How to verify after the change.

Do not close the underlying defect simply because an incident's impact was mitigated by a workaround.

### Linking Defects to Changes

When fixing, link the defect to:

- Pull requests or commits.
- Reviews and design decisions.
- Migrations or configuration changes.
- New or updated tests.
- Verification builds and environments.
- Releases containing the fix.

Linking enables traceability from defect to change and proves which version includes the fix.

### Assessing Fix Risk

A fix can introduce regressions. Before deploying, assess:

- Affected components and consumers.
- Backward compatibility.
- Legacy data and migrations.
- Permissions and security.
- Behavior under retry or concurrency.
- Rollback or compensation capability.
- Targeted tests and regression scope needed.

Do not run only the previously failing test if the change is shared or affects multiple flows.

## 9. Verifying Fixes and Closure Criteria

### Verifying Exact Failure Conditions

After a fix is available:

1. Identify the build or commit containing the fix.
2. Recreate the data and conditions that caused the defect.
3. Run the reproduction test or equivalent check.
4. Verify the expected outcome.
5. Run regression across related flows.
6. Check side effects and data state.
7. Collect reports and artifacts.
8. Update status and link evidence.

If the defect occurred only in production, verification may be needed in staging or canary under safe conditions, alongside post-deployment metric monitoring.

### Adding Appropriate Regression Tests

Once a defect is confirmed, consider adding tests at the right level:

- Unit tests for rules or logic branches.
- Component tests for internal state and interactions.
- Contract tests for APIs or events.
- Integration tests for databases, queues, or providers.
- E2E tests for high-user-risk journeys.
- Monitoring or synthetic checks for continuously monitored behavior.

Do not default every defect to an E2E test. Choose the test level that catches the defect early, reliably, and with low maintenance cost, adding cross-component tests when integration boundaries contributed to the cause.

### Defect Closure Conditions

A defect may be closed when:

- The cause or scope is understood well enough to resolve.
- The fix has been reviewed and exists in an identified build.
- Previously failing reproduction tests pass, or an approved explanation exists.
- Planned related regression tests have run.
- No unhandled side effects or corrupted data remain.
- Documentation, monitoring, or tests are updated as needed.
- Verification evidence is linked.
- Authorized roles accept any residual risk.

If it simply cannot be reproduced without changes or cause evidence, consider Cannot reproduce or Need information per convention; do not automatically mark it Fixed.

### Reopening Defects

Reopen when:

- The defect recurs under identified conditions.
- The fix is absent from the tested version.
- Regression tests did not cover the right branch.
- Side effects or corrupted data persist.
- A workaround was removed while the defect remains unresolved.
- New evidence shows a broader scope.

Preserve closure and reopen history to analyze fix quality and closure criteria accuracy.

## 10. Handling Defects Related to Production Incidents

### Prioritizing Recovery and Impact Mitigation

During an incident, initial response focuses on safety and service:

- Confirm scope and impact level.
- Designate a coordinator.
- Preserve logs, traces, and investigation data.
- Mitigate impact via rollback, failover, feature flag, or appropriate measures.
- Notify stakeholders per process.
- Verify service recovery.
- Monitor for signs of recurrence.

Do not wait for root cause analysis to finish before restoring service if a safe mitigation action exists.

### Linking Incidents and Defects

One incident may involve multiple defects; one defect may cause multiple incidents. Use links to distinguish:

- Incident record: timeline, impact, coordination, and recovery.
- Defect record: incorrect behavior, technical cause, and fix.
- Problem record: recurring pattern or systemic cause needing long-term action.

Even if an incident is resolved by configuration or rollback, evaluate whether a product defect or process gap still needs tracking.

### Post-Incident Review

Once service stabilizes, conduct a review commensurate with incident severity:

- Timeline and key decisions.
- Impact scope and duration.
- Detection method and response time.
- What helped reduce impact.
- What slowed investigation or recovery.
- Root cause and contributing factors.
- Actions to prevent recurrence.
- Owner, deadline, and verification method for each action.

Reviews should focus on systems and conditions that enabled the failure, not blaming individuals. Actions need completion criteria and tracking until closure.

## 11. Status Management and Transition Rules

### Reference Status Set

Statuses may include:

| Status | Meaning |
|---|---|
| New | Newly logged, not yet triaged |
| Triaged | Classified and next step determined |
| Accepted | Confirmed as a defect to address |
| Assigned | Owner assigned |
| In progress | Under investigation or remediation |
| Blocked | Waiting on a condition or another team |
| Ready for verification | Fix available awaiting verification |
| Verified | Verified against criteria |
| Closed | Closure criteria completed |
| Reopened | Defect recurred or fix failed |
| Deferred | Postponed by decision with recorded risk |
| Duplicate | Linked to primary record |
| Rejected/Not a defect | Evidence shows it is not a defect |

Status names may vary by tool. What matters is clearly defining entry/exit criteria and transition authority.

### Transition Controls

Key principles:

- New to Triaged requires minimum information or an information request.
- Triaged to Assigned requires an owner and priority.
- In progress to Ready for verification requires a linked change and fix description.
- Ready for verification to Verified requires test evidence.
- Verified to Closed requires meeting closure criteria and handling residual risk.
- Closed to Reopened requires evidence that the defect persists or recurred.
- Deferred requires an owner, rationale, and review date.

Never allow status transitions solely to satisfy backlog metrics. Preserve status transition history.

### Managing Deferred Defects or Accepted Risks

If not fixed immediately, record:

- Reason for deferral.
- Current severity and priority.
- Scope of affected users or features.
- Workaround or compensating controls.
- Risk acceptor.
- Review date or trigger condition.
- Impact if the risk materializes.

Deferred does not mean resolved. Re-review when the product, usage, or risk conditions change.

## 12. Measuring and Improving the Defect Process

### Selecting Metrics Reflecting Handling Quality

Teams may track:

- New defects by type, component, and detection stage.
- Backlog by severity, priority, and defect age.
- Time from detection to triage.
- Time from triage to owner pickup.
- Time to root cause identification.
- Time from fix to verification and closure.
- Defect reopen rate.
- Defect recurrence rate.
- Rate of incidents with linked defects and postmortem actions.
- Escaped defect rate across testing layers.
- Number of deferred defects and age of deferral decisions.

Define measurements consistently. For example, resolution time should not start only when coding begins if waiting for triage or owner assignment is part of the process.

### Analyzing Trends Instead of Chasing Counts

Rising defect counts may signal declining quality, or improved detection and logging. Falling defect counts do not necessarily prove higher quality if the team under-reports or closes defects prematurely.

Combine metrics with:

- Severity levels.
- Production escape rate.
- Test coverage.
- Recurrence and reopen rates.
- Time to detect and recover.
- User feedback.
- Evidence and classification quality.

### Periodic Backlog Review

In each review:

- Confirm owners and next steps.
- Inspect overdue or long-blocked defects.
- Check whether severity/priority changed.
- Deduplicate and link related defects.
- Review deferred defects and compensating controls.
- Identify defects solvable via shared improvements.
- Update regression plans or testability.

A cluster of defects sharing a root cause may point to a larger architectural or process issue than a single defect.

## 13. Example: Logging and Handling a Payment Defect

Suppose in E2E testing, a user applies a discount code and pays successfully in the sandbox. The provider reports success, but the order in the product stays in PROCESSING after the configured wait time.

### Initial Logging

**Title:** Order remains PROCESSING after successful payment callback when discount code is applied.

Required details:

- Tested build and commit.
- Test environment and tenant.
- Masked order ID, payment reference, and event ID.
- Discount code, currency, and expected amount.
- Order creation and payment steps.
- Callback timestamp and observed status.
- Expected: order transitions to PAID within the defined limit.
- Actual: order remains PROCESSING after timeout.
- Correlation ID, trace, and worker logs.
- Reproduction count and seed/fixture if any.

### Classification and Triage

Initially classified as an integration or reliability defect, with severity and priority assessed by affected transaction scope and workaround availability. If occurring in production and blocking payment completion, trigger the corresponding incident process.

Triage must verify whether the callback was received, the event published, the consumer processed it, and the update transaction committed. Do not blame the provider merely because final state is delayed.

### Investigation and Remediation

Suppose traces show the worker received the event, but the transaction rolled back because the discount amount field was mapped incorrectly. Actions may include:

- Fixing data mapping and validation.
- Adding tests for orders with and without discounts.
- Adding integration tests for callbacks and order states.
- Adding metrics for events received, processed, retried, and rolled back.
- Reconciling affected orders if the defect occurred in production.

If an incident is open, a workaround could be a controlled reconciliation or manual processing procedure for affected transactions. The workaround must have an owner and removal conditions.

### Verification and Closure

After the fix:

- Run the reproduction test with the discount fixture.
- Run callback contract/integration tests.
- Run related checkout and refund E2E tests.
- Verify no duplicate transactions or events are created on retry.
- Verify order data and payment references.
- Store reports, traces, and the fixing commit.
- Close the defect once sufficient evidence is present; close the incident per separate recovery and post-incident criteria.

This example shows that the defect record, incident, root cause analysis, remediation actions, and verification must be linked yet maintain separate completion criteria.

## 14. Common Mistakes

- **Writing only a brief title:** recipients cannot reproduce or assess impact.
- **Mixing hypotheses into facts:** misleads the investigation team.
- **Equating test failures with product defects:** ignores test, data, and environment issues.
- **Using severity and priority as one field:** fails to distinguish seriousness from execution order.
- **Leaving no owner:** defects sit in the backlog without next steps.
- **Handing off defects in chat without updating the record:** loses history and evidence.
- **Merging defects solely by error message:** hides distinct causes or scopes.
- **Closing defects after one passing run:** ignores flakiness or un-recreated trigger conditions.
- **Closing the defect when the incident recovers:** leaves the root cause intact.
- **Retrying or applying workarounds without reconciliation:** may cause duplicate side effects.
- **Skipping regression tests:** fixed defects can reappear.
- **Keeping deferred defects indefinitely:** risks go unreviewed.
- **Measuring only defect counts:** incentivizes closing defects rather than improving quality.
- **Running blame-focused incident reviews:** discourages reporting and learning.
- **Failing to store evidence securely:** hinders investigation or accidentally exposes sensitive data.

## 15. Required Outputs Before Finalizing the Defect Process

A viable process should establish:

1. **Glossary of terms:** defect, incident, test failure, problem, and root cause.
2. **Lifecycle flow:** detection, logging, triage, owner assignment, investigation, fix, verification, and closure.
3. **Defect record template:** symptom, conditions, expected/actual, reproduction steps, environment, and evidence.
4. **Taxonomy:** defect type, detection source, scope, and reproducibility.
5. **Severity/priority matrix:** criteria, decision authority, and escalation rules.
6. **Triage rules:** deduplication, acceptance, rejection, deferral, and handling undetermined failures.
7. **Role matrix:** reporter, QA, technical owner, product owner, and incident coordinator.
8. **Investigation workflow:** reproduction, logs/traces, root cause analysis, and confidence levels.
9. **Remediation workflow:** workaround, long-term fix, change linking, and risk assessment.
10. **Verification/closure criteria:** targeted tests, regression, evidence, and reopening conditions.
11. **Incident workflow:** impact mitigation, recovery, defect linking, and post-incident review.
12. **Metrics and review cadence:** backlog, defect age, resolution time, reopened defects, and escape trends.

Before applying, review:

- Do reporters know where to log defects and the minimum information required?
- Do records have IDs, versions, environments, reproduction steps, and expected/actual results?
- Is evidence traceable and protected against sensitive data exposure?
- Are defects, incidents, and test failures clearly distinguished?
- Do severity and priority have clear criteria and decision makers?
- Does every open defect have an owner and next step?
- Are duplicates, blocked, and deferred defects actively managed?
- Does investigation distinguish facts, hypotheses, and conclusions?
- Are fixes linked to commits, builds, and regression tests?
- Do closure and reopening criteria require evidence?
- Are incidents recovered first, then linked to defects and recurrence-prevention actions?
- Do metrics measure handling quality rather than just counting defects?

Standardizing the defect logging, classification, and handling process ensures information is not lost across teams, priorities accurately reflect risk, and every fix is verified before closure. When the process connects testing, development, and operations, teams shorten the time from detection to root cause, reduce recurring defects, and turn every defect or incident into an opportunity to improve both the product and the testing system.
