# Distinguishing Error, Defect, and Failure Through an Example

> **Comprehensive Practice** — This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. In software development and testing, three terms are often used interchangeably: **human error**, **defect** in a product or document, and **failure** observed during operation. They are causally related, not synonymous. Understanding the distinction helps the team trace from an initial decision or action to the flaw in an artifact, identify the trigger conditions causing a latent defect to surface as a failure, design preventive and detective controls, investigate incidents using evidence, and communicate about quality without turning technical analysis into personal blame.

## Learning Objectives

After this lesson, you will be able to:

1. Define and distinguish human error, defect, and failure in a software testing context.
2. Explain the common causal chain from error to defect to failure.
3. Distinguish a human mistake from a defect in code, requirements, configuration, data, or documentation.
4. Identify trigger conditions that cause a latent defect to produce a failure.
5. Explain why not every human error creates a defect, not every defect always causes a failure, and not every failure stems from a coding bug.
6. Analyze a real-world scenario by tracing requirements, decisions, artifacts, operating conditions, and observed results.
7. Distinguish failure from incident, defect report, exception, and environment error.
8. Select prevention, detection, containment, and recovery measures suited to each link in the causal chain.
9. Conduct systematic, timeline- and evidence-based root cause analysis, avoiding hasty conclusions or blame.
10. Write clear defect reports and incident summaries with scope, impact, evidence, and uncertainty levels.
11. Link findings to related test cases, requirements, risks, builds, and changes.
12. Propose improvement actions that reduce the likelihood of recurrence.

## 1. Opening scenario: invoice tax miscalculated after discount

An online store has invoice calculation rules clearly stated in the requirements:

1. Calculate the total merchandise value before discount.
2. Apply valid discounts.
3. Calculate value-added tax on the post-discount amount.
4. Add the post-discount amount and the tax to get the total payable.

Suppose an order has:
- Merchandise value before discount: 1,000,000 VND.
- Discount amount: 100,000 VND.
- Tax rate: 10%.

The correct result must be:

\[
\text{Taxable base} = 1,000,000 - 100,000 = 900,000
\]

\[
\text{Tax} = 900,000 \times 10\% = 90,000
\]

\[
\text{Total payable} = 900,000 + 90,000 = 990,000
\]

During a software change, a developer misunderstood the order of operations and wrote the formula to calculate tax on the pre-discount value, then subtracted the discount afterward:

\[
\text{Wrong total} = 1,000,000 + 100,000 - 100,000 = 1,000,000
\]

The invoice displays and charges the customer 1,000,000 VND instead of 990,000 VND. The customer is overcharged by 10,000 VND.

We have three distinct phenomena:

- **Human error:** the developer misinterpreted the documented rule and chose the wrong formula.
- **Defect:** the formula in the invoice calculator source code does not conform to the requirement; this is a flaw residing in a software artifact.
- **Failure:** when an order with a discount and tax is processed, the live system produces an incorrect total compared to the requirement.

If an order has no discount, the wrong formula produces the same result as the right formula. The defect still exists, yet does not surface. If tests only use orders without discounts, tests can Pass while the defect remains undetected.

This scenario shows the need to distinguish:
- The cause linked to an action or decision.
- The specific flaw stored in an artifact.
- The incorrect result appearing when the system executes under specific conditions.

**Quality analysis does not stop at “who made a mistake”; it must determine what is wrong in the artifact, when the deviation is triggered, what evidence confirms it, and which controls can prevent recurrence.**

## 2. Three core concepts

### 2.1. Human error

In software engineering, **error** usually refers to a human action, decision, or omission that produces an incorrect outcome. Some literature calls this a mistake or human error to distinguish it from a runtime error.

Examples:
- Misunderstanding an acceptance criterion.
- Choosing the wrong business formula.
- Omitting a condition in a design.
- Entering a wrong configuration value.
- Copying a code snippet erroneously.
- Writing a test oracle inconsistent with the specification.
- Deploying the wrong artifact.
- Missing a critical warning during review.

Human error describes an event during work. It is not a label judging a person's character or competence.

Questions to ask:
- What information did the person have at that moment?
- Were the requirements clear and consistent?
- Did tools support detecting the discrepancy?
- Was the review process appropriate?
- Did time pressure or interruptions play a role?
- Was any independent control mechanism in place?

A well-designed work system assumes humans can make mistakes and builds multiple layers of control so errors rarely become incidents.

### 2.2. Defect

A **defect** is a flaw, omission, inconsistency, or non-conformance to requirements residing in a work product or artifact.

An artifact can be:
- Requirements or acceptance criteria.
- Design documents.
- Source code.
- Configuration.
- Database schemas or migrations.
- Test cases or test data.
- Build/deployment scripts.
- Infrastructure definitions.
- Operational runbooks.

Examples:
- A tax function applies discounts in the wrong order.
- An API allows users to read another tenant's resources.
- A timeout configuration is shorter than the service contract.
- A migration omits a needed index.
- A test case has an incorrect expected result.
- An operational guide instructs operators to run the wrong command.

A defect lives in an artifact and can exist before execution. It may remain undetected, untriggered, or without observable impact.

Terms like bug, fault, and flaw are used in technical communication with varying nuances. In this lesson, defect is used as the general term for a flaw in a work product; when reading a specific standard or tool, follow its own definition.

### 2.3. Failure — Observed incorrect behavior

A **failure** is an event where a system or component fails to perform a required function within specified limits. Failures are observed during execution or operation.

Examples:
- An invoice shows a higher total than payable.
- An API returns 200 without creating the resource per contract.
- A tenant A user reads tenant B's records.
- A worker fails to process messages within the committed SLA.
- An app crashes when opening a valid file type.
- The system drops connections in a scenario where requirements mandate recovery.

Failures can be detected by:
- Automated tests.
- Manual testing.
- Monitoring or alerts.
- End users.
- Operations teams.
- Data reconciliation.
- Downstream systems.

A failure is what is observed. Identifying the underlying defect or root cause requires further investigation.

### 2.4. Quick comparison table

| Aspect | Human error | Defect | Failure |
| --- | --- | --- | --- |
| Nature | Incorrect action/decision/omission | Flaw in an artifact | Incorrect system behavior at execution |
| Where it occurs | Human activity | Requirements, code, config, tests, docs... | Runtime or operation |
| Timing | When creating, modifying, or using an artifact | May exist before running | When conditions expose the deviation |
| How identified | Process review, interviews, change history | Artifact inspection, review, analysis | Observing actual result vs. expected |
| Invoice example | Misunderstanding tax calculation order | Tax function applies discount in wrong order | Invoice total is 10,000 VND too high |
| Remediation | Improve information, task design, and controls | Fix artifact and run regression tests | Mitigate impact, restore service, and investigate |

## 3. Causal chain: from error to defect to failure

### 3.1. Typical chain

A simple causal chain can be illustrated as:

~~~mermaid
flowchart TD
    A["Requirements and work context"] --> B["Human error: misunderstood tax order"]
    B --> C["Defect: wrong formula in InvoiceCalculator"]
    C --> D{"Trigger condition?"}
    D -- "No discount" --> E["Defect not exposed in this case"]
    D -- "Has discount and taxable" --> F["Invoice calculation function executed"]
    F --> G["Failure: total higher than expected"]
    G --> H["Detected via tests, reconciliation, or reports"]
    H --> I["Investigate, fix defect, regression test"]
~~~

This diagram describes a common sequence, not a mandatory rule for every incident.

### 3.2. Human error does not always create a defect

Someone might enter wrong data in a draft, notice it, and fix it before saving to the official artifact. In that case, a human error occurred, but no defect entered the product.

Examples:
- A reviewer catches a wrong formula before merge.
- A compiler rejects an invalid data type before producing an artifact.
- Validation blocks a bad configuration before deployment.
- A release checklist catches a wrong version before publishing.

These controls break the causal chain before a defect exists in an actively used artifact.

### 3.3. Defects do not always cause failures

A defect can exist without being triggered:
- A faulty code branch only runs under a rare condition.
- A date-handling bug only triggers on the last day of the month.
- A permission bug only triggers when an account has a specific role.
- An overflow bug only occurs when quantities exceed a threshold.
- A compatibility bug only appears on one operating system.

In the invoice example, the wrong formula produces no difference when discount equals 0. Only when discount is greater than 0 and the order is taxable does the discrepancy surface.

This is why tests must be designed using equivalence partitioning, boundary values, business conditions, and risks rather than running only the happy path.

### 3.4. Failures do not necessarily stem from code defects

A failure can arise from:
- Hardware failure.
- Network outage.
- Misconfigured environment.
- Unavailable external dependency.
- Out-of-contract input data.
- Resource exhaustion.
- Component interactions.
- Operational or deployment events.

Investigation must establish whether the failure constitutes incorrect product behavior under its contract, and if so, which artifact or component holds the defect.

For example, a payment provider outage can disrupt transactions. If the product has a degraded-mode requirement yet still returns a false success state, the defect may lie in the integration system's error-handling logic. The provider outage is the trigger or environmental condition; it does not automatically explain the entire failure.

### 3.5. Multiple human errors and multiple defects can contribute together

A real-world failure can result from multiple factors:
- Requirements lacking boundary conditions.
- Design lacking independent controls.
- Code containing a wrong formula.
- Non-representative test data.
- CI skipping a suite.
- Monitoring lacking an appropriate metric.

Do not force every incident into a single linear path. Distinguish direct causes, contributing factors, and conditions that let the issue pass through control layers.

## 4. Analyzing the invoice example link by link

### 4.1. Original requirement

The requirement states:
> Valid discounts are subtracted from merchandise value before calculating tax. Tax is calculated on the post-discount value. Total payable equals post-discount value plus tax.

The requirement is verifiable because it explicitly specifies calculation order and total formula.

### 4.2. Human error

During implementation, the developer skimmed the document and assumed tax must be computed on the pre-discount subtotal. This is an interpretation error.

Record the event neutrally:
- Available information: the requirement described the calculation order.
- Action: logic was implemented in a different order.
- Detection opportunities: code review, business review, or boundary tests.
- Systemic question: why didn't control layers catch the discrepancy before release?

Do not write “careless developer” and stop investigating. That phrasing points to no technical or process improvement.

### 4.3. Defect in the artifact

Code snippet illustrating the bug:

~~~java
int calculateTotal(int subtotal, int discount, int taxRatePercent) {
    int tax = subtotal * taxRatePercent / 100;
    return subtotal + tax - discount;
}
~~~

The issue is that tax is calculated on the pre-discount subtotal.

An implementation conforming to the requirement:

~~~java
int calculateTotal(int subtotal, int discount, int taxRatePercent) {
    int discountedBase = subtotal - discount;
    int tax = discountedBase * taxRatePercent / 100;
    return discountedBase + tax;
}
~~~

This is a simplified example illustrating calculation order. Real systems must handle currency types, rounding, numeric limits, multiple tax rates, and legal rules per specification.

### 4.4. Trigger conditions

The defect surfaces when:
- Subtotal is valid.
- Discount is greater than 0.
- Goods are taxable.
- The total calculation function is invoked.
- No subsequent layer corrects the result.

If tests only use `discount = 0`, both formulas yield the same result. Such tests cannot detect this defect.

### 4.5. Observed failure

The actual result is 1,000,000 VND; the expected result is 990,000 VND. The system computed and displayed the wrong amount—this is a failure.

Evidence to preserve:
- Order ID or test reference.
- Subtotal, discount, and tax rate.
- Expected result.
- Actual result.
- Build ID.
- Timestamp and environment.
- Sanitized request/response or invoice.
- Logs/traces if needed.
- Reproducing test case.

### 4.6. Tracing back from failure to defect

Investigation does not just ask “which test failed?” It must:
1. Confirm the expected result against requirements.
2. Reproduce the failure with defined data.
3. Identify the component producing the actual result.
4. Inspect the related formula or artifact.
5. Find the commit or change that introduced the defect.
6. Determine why prior reviews/tests missed it.
7. Check whether similar flows share the same logic.

After fixing, run regression tests on both discounted and non-discounted flows.

## 5. Types of human error in software work

### 5.1. Misinterpretation errors

The practitioner misinterprets:
- Requirements.
- Business rules.
- API contracts.
- Security rules.
- Units or timezones.
- Boundary conditions.

Prevention:
- Write concrete acceptance criteria.
- Use input/output examples.
- Review with domain experts.
- Use decision tables or state transitions.
- Clarify terminology and units.

### 5.2. Omission errors

A necessary condition or step is left out:
- Not checking resource ownership.
- Not handling null.
- Forgetting a migration.
- Omitting cleanup.
- Failing to store evidence.
- Skipping tests for rejection branches.

Prevention:
- Checklists per change type.
- Risk-based reviews.
- Requirement-to-test traceability.
- Static analysis and automated checks.
- Clear Definition of Done.

### 5.3. Operational errors

Examples:
- Selecting the wrong environment.
- Deploying the wrong artifact.
- Running migrations out of order.
- Typing wrong parameters.
- Toggling the wrong feature flag.

Prevention:
- Verify environment and artifact IDs.
- Use pipelines rather than manual steps where appropriate.
- Require two-step confirmation for high-risk actions.
- Have dry-runs, approvals, and rollbacks.
- Restrict permissions by role.

### 5.4. Communication errors

Examples:
- Product owner describes one rule verbally while docs state another.
- API producer changes schema without notifying consumers.
- Test team uses outdated acceptance criteria.
- On-call shift fails to hand over incident status.

Prevention:
- Version contracts.
- Record decisions with confirmed approvers.
- Review related changes.
- Specify owners and effective dates.
- Maintain a single source of truth.

### 5.5. Do not equate error with personal incompetence

An error can happen because of:
- Ambiguous documentation.
- Silent tools that do not warn.
- Error-prone interfaces.
- Frequent work interruptions.
- Unrealistic workload and deadlines.
- Overly broad permissions.
- Lack of independent controls.

Analysis should uncover conditions that make errors easy to commit and easy to slip past controls. The goal is to lower recurrence probability, not to find a scapegoat.

## 6. Types of defects in artifacts

### 6.1. Defects in requirements

- Contradictions between two rules.
- Missing boundary value definitions.
- Unspecified units.
- Undescribed timeout behavior.
- Missing authorization rules.
- Unverifiable acceptance criteria.

Requirement defects can cause multiple components to be implemented differently while each team thinks they are right.

### 6.2. Defects in design

- Omitting a state.
- Failing to isolate tenants.
- Lacking idempotency for operations needing safe retries.
- Cache design ignoring invalidation.
- Lacking recovery when dependencies disconnect.

### 6.3. Defects in code

- Wrong formulas.
- Wrong `if` conditions.
- Improper exception handling.
- Race conditions.
- Memory leaks.
- Wrong access permissions.
- Wrong encoding or timezone.

### 6.4. Defects in configuration and deployment

- Wrong endpoints.
- Wrong timeouts.
- Feature flag enabled by mistake.
- Missing environment variables.
- Wrong network policies.
- Deployed artifact of wrong version.
- Mismatched migrations or secret references.

### 6.5. Defects in test artifacts

- Wrong expected results.
- Tests omitting key assertions.
- Test data failing to trigger the defect.
- Tests filtered out of pipelines.
- Mocks behaving differently from real dependencies.
- Cleanup deleting data outside the test.

Tests are also work products and can contain defects. A passing test does not prove reliability if the oracle is wrong or the test does not actually check the needed behavior.

### 6.6. Defects in documentation and operations

- Incorrect runbook instructions.
- Rollback procedures missing steps.
- Dashboards using wrong alert thresholds.
- Support guides describing obsolete states.
- Data recovery procedures omitting a component.

These artifacts can trigger subsequent human errors or prolong incidents.

## 7. Failure and related terms

### 7.1. Failure and exception

An exception is a mechanism representing an abnormal situation in code/runtime. An exception may be handled properly per contract, so not every exception is a failure.

Examples:
- An API receives invalid input, throws a validation exception, and returns 400 per contract: this can be correct handling.
- A NullPointerException causes a valid request to return 500: this can lead to a failure.

Compare actual behavior against requirements, rather than just looking at exception names.

### 7.2. Failure and incident

An incident is an operational event requiring management because it impacts or threatens services, users, data, or business operations.

A failure may:
- Occur only in testing without creating a production incident.
- Be caught by monitoring before affecting users.
- Contribute to causing an incident.
- Be one symptom in an incident involving multiple failures.

Incidents typically span wider scope than a single failure and require impact management, communication, recovery, and post-incident review.

### 7.3. Failure and defect report

A defect report is a record describing an observed discrepancy for investigation and resolution. A good report can start from an observed failure, but the underlying defect must be confirmed via artifact or behavior analysis.

If the cause is unknown, report the observed failure and evidence; do not assert a specific file or developer as the cause without verification.

### 7.4. Error messages do not mean human error

In logs or UI, the word “error” can refer to:
- HTTP error responses.
- Runtime exceptions.
- Validation messages.
- Hardware or network faults.
- User data-entry mistakes.

Context determines meaning. Do not infer human error merely because a screen displays “Error”.

### 7.5. Term comparison table

| Term | Meaning | Example |
| --- | --- | --- |
| Human error | Incorrect action/decision/omission | Misinterpreting the tax rule |
| Defect | Flaw in an artifact | Incorrect tax formula |
| Failure | Incorrect runtime system behavior | Invoice charged 10,000 VND too much |
| Exception | Runtime mechanism signaling an abnormal condition | IllegalArgumentException |
| Incident | Operational event needing impact/recovery management | Multiple customers misbilled |
| Defect report | Record logging and tracking a discrepancy | Ticket with steps, expected/actual, and evidence |
| Root cause | Underlying cause established via analysis | Missing control verifying tax rules before merge |
| Contributing factor | Factor enabling the issue to happen or spread | Test data only used discount = 0 |

## 8. Trigger conditions and defect latency

### 8.1. Defects can lie dormant

A defect can exist in code without causing a failure if:
- The branch containing the defect has not run.
- Data has not met the condition.
- A feature flag is off.
- Users do not hold the relevant role.
- The OS or browser is outside the execution environment.
- Dependencies have not returned the edge response.

This explains why one passing run cannot prove the absence of defects.

### 8.2. Common defect triggers

| Factor | Example |
| --- | --- |
| Boundary values | Quantity equals 0 or maximum limit |
| Condition combinations | Discount applied and taxable |
| State | Account LOCKED while session remains active |
| Time | Day rollover, token expiry, end of month |
| Concurrency | Two requests updating the same balance |
| Environment | Different TLS version or timezone |
| Dependency | Gateway timeout after commit |
| Historical data | Legacy records missing a new field |

### 8.3. Designing tests to trigger defects

Testers should:
1. Understand conditions needed to enter a branch or state.
2. Identify minimal triggering data.
3. Establish reproducible preconditions.
4. Define an independent expected result.
5. Execute and capture the actual result.
6. Test variations to determine scope of impact.
7. Check whether similar cases share the same logic.

In the invoice example, at minimum include:
- No discount, taxable.
- With discount, taxable.
- With discount, tax-exempt if allowed by the domain.
- Discount value equal to 0.
- Discount value equal to subtotal.
- Rounding cases per rules.

## 9. Prevention, detection, and impact reduction

No single measure prevents every mistake. Use layered controls across stages.

### 9.1. Preventing human errors and defects

| Stage | Control | Example |
| --- | --- | --- |
| Requirement | Clarify rules and examples | Decision table for discount/tax |
| Design | Review boundaries and states | Define calculation order and units |
| Coding | Conventions, type safety, pure functions | Use explicit currency types |
| Review | Independent review and checklists | Reviewer checks formula against requirement |
| Test design | Traceability and independent oracle | Tests toggling discount conditions on/off |
| CI | Mandatory automated checks | Unit tests, static analysis |
| Deployment | Artifact and config controls | Verify build ID, canary |
| Operation | Guardrails and alerts | Reconcile anomalous total amounts |

### 9.2. Detecting defects before failures impact users

- Requirement reviews.
- Design reviews.
- Code reviews.
- Static analysis.
- Unit tests.
- Component/integration tests.
- Contract tests.
- Regression tests.
- Configuration validation.
- Security scans.
- Build verification.
- Canary or synthetic tests.

Each method catches a different class of problems. Static analysis can find coding bugs, for example, but cannot automatically verify business discount rules unless those rules are encoded in the tool.

### 9.3. Detecting failures in operation

- Monitoring and alerts.
- Structured logs.
- Distributed traces.
- Synthetic transactions.
- Business metrics.
- Reconciliation.
- User feedback.
- Support tickets.
- Audit trails.

For financial features, reconciling orders, invoices, and transactions can detect discrepancies invisible to technical health checks.

### 9.4. Containment and impact reduction

When a failure is happening:
- Disable a feature flag if safe.
- Pause processing flows risking further discrepancies.
- Switch to degraded mode per design.
- Limit blast radius.
- Roll back artifacts if rollback is safe.
- Preserve logs, traces, and investigation data.
- Reconcile and repair data per procedure.
- Notify responsible teams.

Do not manually edit production data directly without proper procedures, controls, and evidence.

### 9.5. Recovery and post-fix verification

After remediation:
1. Confirm the defect is fixed in the right artifact.
2. Run the test reproducing the failure.
3. Run regression tests for related behaviors.
4. Inspect affected data or transactions.
5. Confirm monitoring returns to normal.
6. Monitor after deployment.
7. Update incident/defect records and inform stakeholders.

## 10. Evidence-based incident root cause analysis

### 10.1. Start from the observed failure

Do not start by guessing who made a mistake. Record:
- What happened?
- What is the expected behavior?
- What is the actual behavior?
- Who or which component was affected?
- When and in which environment?
- Which conditions were present?
- Which evidence supports the observation?

### 10.2. Building a timeline

Example invoice timeline:
1. Requirement on discount and tax order is approved.
2. Change to InvoiceCalculator is authored.
3. Code review completes without checking a discounted example.
4. Existing unit tests only use `discount = 0`.
5. Build is deployed.
6. Customer places a discounted order.
7. Invoice records a total higher than expected.
8. Reconciliation detects the discrepancy.
9. Related feature is restricted during investigation.

Timelines must rely on commits, build metadata, logs, tickets, and timestamps. If clocks across systems drift, note the confidence level of event ordering.

### 10.3. Separating direct causes from contributing factors

- **Direct cause:** tax calculation formula used pre-discount subtotal.
- **Contributing factor:** test data lacked cases with discount > 0.
- **Missing control:** review lacked a step verifying business rules with examples.
- **Late detection factor:** no business reconciliation on invoice totals.
- **Impact:** some invoices were billed higher than expected.

Do not label every factor “root cause.” Assess the evidence supporting each conclusion.

### 10.4. Using 5 Whys with limits

5 Whys can help dig deeper into a causal chain, though it does not always take exactly five questions and answers should not be forced without evidence.

Example:
1. Why was the invoice total wrong? Because tax was computed on the pre-discount subtotal.
2. Why did the formula use subtotal? Because the implementation followed a misunderstood order.
3. Why wasn't the misunderstanding caught in review? Because review didn't check a calculation example.
4. Why didn't tests catch it? Because test data only used `discount = 0`.
5. Why did the dataset lack this case? Because test design did not fully link requirements to input partitions.

Answers must be verified against documents, change history, and discussions with participants. If multiple causal branches exist, use a causal tree or fishbone diagram rather than forcing a single straight line.

### 10.5. Systemic analysis without blaming individuals

A good review examines:
- Requirement quality.
- Interface and algorithm design.
- Workload and interruptions.
- Tooling and automation.
- Review process.
- Independence of controls.
- Test data quality.
- Observability and alerting.
- Deployment and rollback mechanisms.

The aim is to improve working conditions and control layers so human errors rarely produce defects and defects rarely become failures.

## 11. Communicating about failures and defects

### 11.1. Defect reports should describe what was observed

A defect report can include:

| Field | Content to record |
| --- | --- |
| ID/title | Identifier and brief summary |
| Context | Build, environment, module, account role |
| Preconditions | Required state and data |
| Steps | Steps to reproduce |
| Expected | Behavior per requirement |
| Actual | Observed behavior |
| Evidence | Screenshots, responses, logs, traces |
| Impact | Affected users, data, or business flows |
| Frequency | Reproducibility rate and trigger conditions |
| Severity | Impact level |
| Priority | Remediation urgency/order |
| Related items | Requirement, test, commit, incident |

Do not record unverified cause guesses as facts.

### 11.2. Severity and priority

- **Severity** describes the seriousness of the impact.
- **Priority** describes the order or urgency for fixing.

A defect can have high severity yet managed priority under a mitigation plan; conversely, a minor bug may get high priority if it blocks a release or affects broad visibility. Exact rules belong to the project workflow.

### 11.3. Incident communication

Incident updates should answer:
- Observed impact.
- Duration and scope of impact.
- Current status.
- Mitigation measures.
- What has been verified.
- What remains unknown.
- Time of next update.
- Contact channel or owner.

Do not wait for root cause confirmation before communicating verified impact. Conversely, do not announce an unverified cause as a final conclusion.

### 11.4. Sample defect report for the invoice example

~~~text
Title:
Invoice total is higher than expected when discount and tax both apply

Build / Environment:
RC-42 / Staging

Preconditions:
- Taxable order
- Subtotal = 1,000,000 VND
- Valid discount = 100,000 VND
- Tax rate = 10%

Steps:
1. Create the order with the stated values.
2. Request invoice calculation.
3. Read the invoice total.

Expected:
Discounted base = 900,000 VND
Tax = 90,000 VND
Total = 990,000 VND

Actual:
Invoice total = 1,000,000 VND

Evidence:
- Test run reference
- Sanitized request/response
- Invoice reference
- Build ID and timestamp

Impact:
Customer may be charged 10,000 VND more for this case.

Status:
Reproduced; root cause under investigation.
~~~

This template illustrates logging a failure. Once the faulty formula in the artifact is confirmed, link the defect ID and relevant commit.

## 12. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| Human error is a defect | A mistaken action and a flaw in an artifact are different event types | Human error can create a defect, but not always |
| Defect is a failure | A defect can be latent and untriggered | Failure is incorrect behavior observed at runtime |
| Any failure means a developer wrote buggy code | Failure can come from dependencies, hardware, config, or interactions | Investigate artifacts and operating conditions |
| No observed failure means no defect | Tests may not trigger the branch containing the defect | Check coverage, data, and conditions |
| Exceptions are always failures | Exceptions can be handled properly per contract | Compare final behavior with expected behavior |
| A failed test always proves a product defect | Test oracle, fixture, or environment may be wrong | Verify test artifacts and environment |
| Bad user input is always a dev team error | Input may be outside contract and handled properly | Assess against requirements and responsibility boundaries |
| Root cause is a specific person | Individual blame fails to explain failed controls | Analyze systemic conditions and contributing factors |
| Fixing code is enough | Affected data and regression risk may remain | Fix, regression test, reconcile, and monitor |
| One defect causes only one failure | One defect can cause many failures; one failure can have multiple causes | Track many-to-many relationships when needed |

## 13. Additional example: cross-tenant authorization bug

A system stores records by tenant. The requirement states users may only read records belonging to their own tenant.

- Human error: while designing the query, the engineer assumed resource ID sufficed to establish ownership.
- Defect: the query filters solely by resource ID, without checking tenant ID or caller permissions.
- Trigger condition: a user in tenant A sends a request with the ID of a record belonging to tenant B.
- Failure: the API returns tenant B's record data to user A.

Defective pseudocode example:

~~~text
get_record(record_id):
    return database.find_by_id(record_id)
~~~

A design must verify permissions by caller and tenant:

~~~text
get_record(record_id, caller):
    record = database.find_by_id(record_id)

    if record is missing:
        return not_found

    if record.tenant_id != caller.tenant_id:
        return forbidden_or_not_found_according_to_contract

    return record
~~~

Key tests:
- User A reads record A: permitted behavior.
- User A reads record B: rejected per contract.
- Response does not leak B's data.
- Logs/audits have appropriate references.
- Rule applies consistently across related endpoints.

Do not check only status 403; verify the body, side effects, and other channels do not leak data.

## 14. Practice exercise: tracing from error to failure

### Context

A subscription renewal application states in its requirements:

- Users can cancel auto-renewal before the renewal timestamp.
- If cancelled successfully before the deadline, the system creates no new charge.
- If cancelled after processing has started past the deadline, the system displays an appropriate status and directs users to support.
- All cancellation actions must be recorded in account history.

A recent change:
- Developer used condition `now <= renewal_time` to determine eligibility to cancel.
- Existing tests only cover cancelling one day before the deadline.
- In production, some accounts cancelling right at the start of renewal were still charged.
- Logs show the payment worker picked up the job before the cancellation request finished.
- Exact ordering between the two operations across all occurrences has not been confirmed.

### Tasks

1. Identify where a human error might have occurred.
2. Point out which artifacts might contain a defect.
3. Describe the observed failure using expected and actual results.
4. Identify trigger conditions and concurrency factors.
5. List evidence to gather to verify the causal chain.
6. Distinguish direct causes from contributing factors.
7. Propose boundary tests just before, exactly at, and just after renewal time.
8. Propose prevention, detection, and impact-reduction measures.
9. Write an incident update paragraph without blaming individuals.

### Analysis guide

**1. Human error**

May involve misinterpreting “before the renewal timestamp” or assuming inclusive comparison (`<=`) was valid. Must cross-check requirements and design decisions to verify.

**2. Defect**

May reside in the time comparison condition, synchronization logic between cancellation and the payment worker, or transaction/locking. Insufficient evidence yet to blame a single line of code.

**3. Failure**

Actual: an account that requested cancellation at cycle start was still charged. Expected: no charge created if cancellation is accepted under the contract. Verify timestamps and final state.

**4. Trigger conditions**

Two operations occur nearly concurrently; the worker picks up the job while the cancellation request is processing. Race conditions or event ordering may be involved.

**5. Evidence**

- Request ID and account reference.
- Timestamps with timezone and clock reliability.
- Event/job ID.
- Trace between cancellation API and payment worker.
- Transaction/audit history.
- Build and configuration.
- Reproduction results using a controlled clock.

**6. Contributing factors**

Tests lacked an exact-boundary case; the system may lack serialization or idempotency mechanisms; logs lacked sufficient correlation. These are hypotheses to verify.

**7. Boundary tests**

Using a fixed/controllable clock:
- `now` less than `renewal_time` by one small unit.
- `now` equal to `renewal_time`.
- `now` greater than `renewal_time` by one small unit.

Then add contention tests between cancellation and worker, verifying only one valid business outcome occurs.

**8. Controls**

- Clarify the timestamp contract.
- Design safe transactions/state transitions.
- Add boundary and concurrency tests.
- Add correlation IDs and audits.
- Reconcile charges.
- Monitor after fixing.

**9. Sample incident update**

> The team has confirmed that some renewal cancellation requests submitted at cycle start still resulted in a charge. Timing and processing order between the cancellation request and the payment worker are under investigation. We are currently cross-referencing request, job, and audit references to determine the scope of impact. Temporary mitigations and handling for affected transactions will be shared once reconciliation completes. The final root cause is not yet confirmed.

## 15. Investigation and communication checklist

### Confirming the failure
- [ ] Expected behavior is sourced from requirements or contracts.
- [ ] Actual behavior is documented with evidence.
- [ ] Build, environment, data, and time are identified.
- [ ] Failure is reproducible or has an occurrence reference.
- [ ] Impact on users, data, or business is described.

### Tracing the defect
- [ ] Relevant artifacts and versions are identified.
- [ ] Changes around the onset time are checked.
- [ ] Direct causes are separated from contributing factors.
- [ ] Trigger conditions are examined.
- [ ] Defects in requirements, code, config, tests, and runbooks are considered.
- [ ] Unverified hypotheses are explicitly labeled.

### Remediation and prevention
- [ ] Impact containment measures are in place.
- [ ] Defect is fixed in the right artifact.
- [ ] Reproduction and regression tests exist.
- [ ] Affected data is checked.
- [ ] Post-deployment monitoring is active.
- [ ] Control or process improvement actions exist.

### Communication
- [ ] Factual, event-based language without personal blame.
- [ ] Fact, inference, and unknown are distinguished.
- [ ] Impact level and scope are stated.
- [ ] Root cause is not announced before evidence supports it.
- [ ] Owner, next action, and next update time are noted.

## 16. Self-check

**Question 1.** What is human error in software development?

**Answer:** A human action, decision, or omission producing an incorrect outcome, such as misunderstanding a requirement or misentering config. It is not a judgment of personal worth.

**Question 2.** Where does a defect reside?

**Answer:** In an artifact/work product such as requirements, design, code, configuration, test cases, data, scripts, or documentation.

**Question 3.** What is a failure?

**Answer:** An event where a system or component fails to perform a required function within specified limits, observed during execution or operation.

**Question 4.** Can a human error occur without introducing a defect into the product?

**Answer:** Yes. A mistake can be caught and fixed by review, compiler, validation, or other controls before the faulty artifact is used.

**Question 5.** Why can a defect exist without producing a failure?

**Answer:** Because the branch containing the defect has not been triggered, data has not met the condition, the feature is off, or the environment has not created the relevant situation.

**Question 6.** Do failures always stem from code defects?

**Answer:** No. Failures can relate to configuration, hardware, network, dependencies, or component interactions. Investigate artifacts and operating conditions.

**Question 7.** Is an exception always a failure?

**Answer:** No. An exception can be handled properly per contract. Only when final behavior fails requirements is there a failure.

**Question 8.** Why shouldn't an incident review conclude “careless developer”?

**Answer:** Because that phrasing fails to identify the artifact, trigger conditions, and failed control layers. Systemic analysis yields verifiable preventive actions.

**Question 9.** Can one defect cause multiple failures?

**Answer:** Yes. One defect can be triggered across multiple workflows or environments. Conversely, one failure can result from multiple contributing factors.

**Question 10.** What must a defect report distinguish?

**Answer:** Expected result, actual result, reproduction steps, environment/data, evidence, and cause hypotheses. Never state speculation as fact.

## 17. Summary

Human error, defect, and failure are related yet distinct concepts:

- **Human error** is an incorrect action, decision, or omission during work.
- **Defect** is a flaw residing in an artifact such as requirements, design, code, config, tests, or documentation.
- **Failure** is incorrect system behavior observed during execution relative to required functions and limits.
- Human error can introduce a defect into an artifact, though reviews, validation, or other controls can intercept it earlier.
- Defects can remain latent and only produce a failure when trigger conditions arise.
- Failures do not necessarily originate from code; environment, dependencies, hardware, configuration, and interactions can participate.
- Exception, incident, and defect report are distinct concepts; use each appropriately in context.
- Incident analysis should start from an evidenced failure, build a timeline, trace artifacts, and separate direct causes from contributing factors.
- Prevention, reviews, static/dynamic testing, monitoring, containment, and recovery are complementary control layers.
- Communication must separate fact, inference, and unknown; describe impact and scope without personal blame.
- After fixing a defect, run reproduction tests, regression tests, data reconciliation, and monitoring to confirm recovery.

**Practical principle:** when encountering a failure, record what the system actually did, determine what should have happened, and trace evidence back to the artifact and conditions that created the deviation. Understand human error to improve how work is designed and controlled; locate the defect to fix the right work product; manage the failure to reduce impact and confirm system recovery. Properly distinguishing these three concepts helps teams learn from incidents and prevent errors systematically.
