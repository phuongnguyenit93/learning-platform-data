# Using Checklists or Procedures Based on Evidence Needs

**Chapter:** Approach  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

When organizing testing activities, a team often needs guidance to ensure critical steps are carried out thoroughly and results can be verified. There are two common formats: **checklists** and **procedures**. Both support consistency, but fit different kinds of tasks and evidence needs.

A checklist helps the executor confirm items to review or complete. A procedure describes how to perform work according to a specific sequence, conditions, and responsibilities. Choosing which format to use should depend on complexity, the risk of omission, step interdependencies, and the type of evidence stakeholders need to see.

This lesson explains how to choose, design, and combine checklists with procedures in testing activities. The focus is on ensuring work can be performed consistently with evidence matching control objectives.

After this lesson, learners will be able to:

- Distinguish the purpose and structure of checklists and procedures.
- Select the appropriate format based on complexity, risk, and proof requirements.
- Design observable, verifiable checklist items and procedure steps.
- Define evidence, responsibilities, exceptions, and completion criteria.
- Combine checklists and procedures without creating redundant or unwieldy documentation.

## 1. Two Formats Supporting Work Execution

### 1.1. Checklists

A checklist is a list of questions, conditions, or items to confirm during an activity. The executor reviews each item and records status, comments, or evidence as required.

Checklists are typically suitable when:

- The task involves multiple points to remember that do not necessarily require a fixed order.
- Executors already possess expertise and know how to handle each item.
- The primary goal is preventing omissions, aiding reviews, or confirming completeness.
- Stakeholders need to know whether each condition has been reviewed.

For example, before running regression tests, a checklist can remind the team to verify the deployed version, test data, dependent service status, test suite scope, and where results are stored.

A good checklist uses specific, answerable, or observable phrasing. An item like "verify system works well" is too vague. "Confirm `/health` endpoint returns ready status on the test environment" is clearer, though how evidence is recorded still needs specification if the activity is critical.

### 1.2. Procedures

A procedure is a structured guide describing how to perform a task. Procedures typically state step sequence, roles, inputs, tools, preconditions and postconditions, decision points, error handling, and required records.

Procedures are suitable when:

- Execution order affects outcomes or safety.
- A subsequent step depends on the outcome of a preceding step.
- Multiple processing branches, stop conditions, or approval requirements exist.
- Work is complex, high-risk, or needs others to repeat it accurately.
- The organization must prove not only that an item was checked off, but also how, by whom, and with what result the activity ran.

For example, a procedure to recover a test environment after an incident must specify the order of halting tasks, preserving logs, checking backups, restoring data, verifying consistency, and resuming environment operations. Reversing order or skipping evidence preservation could destroy data needed for investigation.

### 1.3. Quick Comparison

| Criterion | Checklist | Procedure |
|---|---|---|
| Primary purpose | Remind and confirm items to verify | Guide how to execute work |
| Structure | List of questions or conditions | Steps, roles, conditions, and handling branches |
| Order | Can be flexible if items are independent | Usually critical and must be stated explicitly |
| Target users | Practitioners able to decide how to execute each item | Practitioners needing detailed guidance or uniform execution |
| Evidence | Status, notes, links, or result of each item | Step-by-step logs, inputs, outputs, approvals, and generated records |
| On change | Easy to update a single item or question | Requires assessing impacts on sequence, dependencies, and branches |

Both formats can appear in one document. A procedure can end with a post-execution confirmation checklist; a checklist can link to a procedure explaining how to check a complex item.

## 2. "Checked Off" Is Not Necessarily Evidence

Proof needs dictate how much information must be retained. A checked completion box only indicates the user selected that status. Depending on the activity, stakeholders may also need to know who ran it, when, on which version, with what data, what actual results appeared, and which exceptions were accepted.

Distinguish three layers of information:

1. **Condition to verify:** the requirement or behavior the team needs to validate.
2. **Execution guidance:** how to check, sequence, tools, and evaluation criteria.
3. **Evidence record:** data showing the activity ran and the observed outcome.

For instance, a checklist item "confirm authorization testing is complete" is a reminder. To prove it, the team may need links to test reports, application version, accounts or roles used, execution timestamp, and results. If testing involves dependent steps or approvals, a procedure can describe how to run and store that information.

### 2.1. Choosing Evidence Level by Purpose

Not every activity requires the same documentation rigor. Consider:

| Need | Typically Appropriate Evidence |
|---|---|
| Personal reminder or quick review | Checked status, brief note if issues exist |
| Collaboration among team members | Owner, status, timestamp, and link to results |
| Technical requirement verification | Logs, execution results, screenshots, reports, input data, and tested version |
| Release approval | Key test results, remaining defects, accepted exceptions, and approver |
| Incident investigation or compliance proof | Traceable records, timestamps, data sources, change history, and regulatory approvals |

Evidence types must fit the question being answered. A screenshot may show state at one moment, yet fail to prove server-side data or full operation history. Logs may show technical events, yet not independently prove a user completed a business workflow. Combine evidence sources when a single source is insufficient.

### 2.2. Evidence Must Be Traceable

Useful evidence typically links to:

- The requirement, risk, or criterion being verified.
- Environment, configuration, and version of the object under test.
- Executing person or system and execution timestamp.
- Input data, key steps, and actual outcomes.
- Passed, failed, blocked, or exception-accepted status.
- Defect IDs, report links, or follow-up disposition decisions if any.

There is no need to duplicate all information in every item if management tools already capture it. Run IDs, report links, or version identifiers can prevent duplication and reduce the risk of inconsistent information.

## 3. Choosing a Checklist or Procedure Based on Proof Needs

The decision does not rest solely on step count. A task with many independent items can still fit a checklist. Conversely, just a few steps may require a procedure if sequence or stop conditions are critical.

Evaluate the following factors:

### 3.1. Dependency and Sequence

If items can be performed independently, a checklist usually suffices. If a later step runs only when an earlier step meets a specific condition, a procedure makes the workflow explicit.

Examples:

- Reviewing multiple supported browsers can use a checklist, since browsers can be tested independently.
- Deploying a build to a test environment may need a procedure, since one must verify the build, back up config, update services, run health checks, and handle errors in order.

### 3.2. Consequences of Omission or Error

When skipping a step could cause data loss, information disclosure, environment corruption, or impact a release decision, clearer guidance is needed. The procedure should state control steps, stop conditions, and recovery actions.

For low-consequence activities, a short checklist suffices. Do not turn every minor task into a multi-page procedure without corresponding control needs.

### 3.3. Executor Expertise Level

Experienced staff can use a checklist as a reminder of points to review. New hires, shift replacements, or staff from another team may need a procedure with concrete steps, examples, outcome criteria, and anomaly handling.

If a task can only be performed by one individual holding undocumented knowledge, repeatability and handoff capability will be low. Procedures turn critical knowledge into transferable guidance.

### 3.4. Audit, Compliance, and Approval Requirements

When proving an activity followed a policy, contract, or governance requirement, define the records to retain and authorized reviewers. A checklist can log the review; a procedure describes execution and record creation. Many cases need both.

Do not assume having a checklist automatically satisfies audit requirements. Specify exactly what evidence assessors require, retention duration, edit permissions, and how traceable history is preserved.

### 3.5. Frequency and Rate of Change

Checklists are usually easier to update when check items change. Procedures can be costlier to maintain because modifying an early step may affect many downstream steps or exception branches.

However, infrequent high-risk tasks may still require detailed procedures. Low frequency does not reduce guidance needs; sometimes the less often people do a task, the more they need explicit procedures.

### 3.6. Selection Matrix

| Task Condition | Format to Consider | Rationale |
|---|---|---|
| Independent items, experienced executors | Checklist | Prevent omissions and confirm completeness |
| Sequence affects outcome | Procedure | Control order and step-transition conditions |
| Many branches or exceptions | Procedure, optionally with checklist | Guide decisions and exception handling |
| Low risk, simple evidence | Checklist | Lightweight control is sufficient |
| High risk or hard-to-reverse consequences | Procedure and execution records | Need guidance, checkpoints, and traceable evidence |
| Need to review many conditions after a complex activity | Checklist paired with procedure | Procedure guides execution; checklist confirms outputs |

The matrix is a guideline. The final choice must consider internal requirements, applicable regulations, and executor capability.

## 4. Designing a Useful Checklist

Checklists must be concise, clear, and practical in real contexts. If lists become too long, repetitive, or vague, users easily check boxes out of habit without truly verifying.

### 4.1. Define Purpose and Scope

State clearly when the checklist is used, which components or activity types it applies to, and who owns completion. Example: "Pre-regression testing checklist for release candidate builds in staging." Specific scope prevents misapplying a checklist to the wrong environment or activity.

### 4.2. Write Verifiable Check Items

Each item should express a concrete condition or question. Avoid bundling multiple independent actions onto one line. Examples:

| Unclear Item | Clearer Item |
|---|---|
| Check data | Confirm test dataset includes orders in pending, succeeded, and failed states |
| Check API | Send request to payment endpoint and confirm response code and payload structure match contract |
| Check security | Confirm read request for another account's transaction is rejected when using an unauthorized account |
| Check logs | Confirm logs include transaction correlation ID and contain no secret values per policy |

If an item requires multi-step instructions, link to the authoritative procedure or technical doc instead of stuffing everything into the checklist.

### 4.3. Allow Recording Status and Exceptions

A check item should not have only "done" and "not done" if blocking or non-applicability can occur in practice. Depending on purpose, use:

- **Pass:** condition verified and met.
- **Fail:** condition checked, outcome not met.
- **Blocked:** cannot check yet due to missing prerequisite or dependency.
- **Not Applicable:** item is outside scope; record rationale if exclusion matters.
- **Pending Review:** requires evaluation or decision by an authorized person.

Never treat "not checked" as "pass." If an item is blocked, state its scope impact and whether work is allowed to proceed.

### 4.4. Attach Evidence to Critical Items

For items influencing release decisions or risk acceptance, record how evidence is stored: run ID, report link, logs, screenshots, or verifier. Routine items may need only a status, yet the team must agree on logging rigor beforehand.

### 4.5. Example Pre-Regression Testing Checklist

| # | Check Item | Status / Evidence |
|---:|---|---|
| 1 | Confirm build version ID matches the version selected for testing | Record version ID |
| 2 | Confirm staging environment is ready and dependent services are reachable | Link health check results |
| 3 | Confirm test data is prepared and contains no unauthorized real data per policy | Record dataset ID or owner confirmation |
| 4 | Confirm regression suite matches the scope of changes | Link test suite list or version |
| 5 | Confirm blocking defects are resolved or have risk acceptance decisions | Defect IDs and approver |
| 6 | Confirm execution results are stored in a team-accessible location | Link run report |

This is a structural example, not a default release gate for every product. Projects must tailor items to their own risks and governance processes.

## 5. Designing an Executable and Traceable Procedure

A procedure must be detailed enough for qualified people to execute consistently. It should not over-explain obvious steps to the point of unreadability, yet must clarify steps where mistakes affect outcomes or evidence.

### 5.1. Common Structure

A procedure may contain the following sections:

1. **Purpose:** work to complete and expected outcome.
2. **Scope:** applicable systems, environments, change types, or situations.
3. **Roles and authority:** who executes, reviews, approves, and who can halt work.
4. **Prerequisites:** access rights, versions, data, tools, environments, and starting state.
5. **Inputs and outputs:** info needed before starting and records to create upon completion.
6. **Execution steps:** actions, sequence, tools, expected outcomes, and how to verify key steps.
7. **Decision points:** conditions to continue, repeat, branch, or stop.
8. **Exception handling:** how to respond when steps fail, dependencies break, or data is invalid.
9. **Evidence and retention:** record types to keep, storage location, access rights, and retention period if required.
10. **Change history:** version, effective date, approver, and reason for revision.

Not every procedure needs all ten sections. Detail level should match risk, complexity, and proof needs.

### 5.2. Writing Steps by Action and Outcome

A useful step typically follows the pattern:

**Actor + action + condition or data + expected outcome + evidence to retain.**

Example:

> The tester uses an account with role `customer_A` to request reading a transaction belonging to `customer_B`. Confirm the system denies access per the API contract and returns no transaction data. Save the request ID, response code, and correlation log in the authorization test report.

This description is clearer than "test authorization" because it specifies role, action, condition, and evidence.

### 5.3. Showing Decision Points and Stop Conditions

If a check step fails, the procedure must clarify what to do next. Example:

```mermaid
flowchart TD
    A[ Prepare test environment ] --> B[ Check dependent services ]
    B --> C{ All services ready? }
    C -- Yes --> D[ Run selected test suite ]
    C -- No --> E[ Log failure and notify owner ]
    E --> F{ Fixable within scope? }
    F -- Yes --> G[ Remediate and recheck ]
    G --> B
    F -- No --> H[ Halt activity and assess impact ]
    D --> I[ Save report and evaluate results ]
```

The diagram is an example. Real procedures must specify who holds authority to proceed, conditions permitting reruns, and how halted runs are logged.

### 5.4. Procedure Example: Executing Payment Integration Testing

**Purpose:** verify the storefront properly handles payment gateway responses, including success, failure, timeouts, and duplicate callbacks.

**Scope:** integration test environment with sandbox payment gateway; using approved test accounts and data.

**Roles:** tester executes and stores evidence; integration owner assists when dependent services fail; reviewer evaluates results and exceptions.

| Step | Action | Outcome to Verify / Evidence |
|---:|---|---|
| 1 | Confirm storefront version, sandbox config, and test account details | Record version ID and environment ID; do not store access secrets in reports |
| 2 | Create a test order in pending-payment state | Record order ID and data needed for reproduction |
| 3 | Submit payment request per selected scenario | Save correlation ID, response, and send timestamp |
| 4 | Trigger success or failure response from sandbox | Compare transaction state, order state, and API response against expected results |
| 5 | For timeout scenarios, drop the response and resend with the same idempotency key | Confirm no duplicate transaction is created; save logs and transaction ID |
| 6 | Resend callbacks or deliver callbacks out of order if scenario requires | Confirm state is not overwritten erroneously and repeated operations are handled safely |
| 7 | Reconcile storefront records with transaction status in sandbox | Record reconciliation outcome and any discrepancies |
| 8 | Summarize results, file defects if needed, and submit for review | Link reports, defect IDs, and exception disposition decisions |

**Stop conditions:** halt testing if the environment becomes unreliable, test data risks affecting live data, or behavior appears that could trigger unintended transactions. The tester notifies the owner and records state at the time of stopping.

This procedure is a learning example. When applying it, teams must adapt to actual API contracts, tools, data protection mechanisms, and permissions.

## 6. Combining Checklists and Procedures

In many activities, an effective approach uses procedures to guide complex parts and checklists to confirm conditions or outputs. Examples:

- A procedure describes how to deploy a test environment; a checklist confirms version, config, services, and data post-deployment.
- A procedure describes how to perform recovery testing; a checklist confirms time objectives, data integrity, and service status.
- A procedure describes how to triage security bugs; a checklist aids reviewing scope, severity, evidence, and approvers.

A checklist can stand alone for simple items, while linking to corresponding procedures whenever an item requires multiple steps. Conversely, a procedure can end with a brief checklist confirming no outputs were missed.

### 6.1. Avoiding Duplication and Conflicts

When identical information appears in multiple documents, one copy risks being updated while the other grows stale. To reduce this issue:

- Designate a single authoritative source for detailed instructions.
- Use links or reference IDs instead of copying full contents.
- Record which procedure version the checklist references if version differences could alter results.
- When modifying steps or criteria, evaluate related checklists, forms, and reports.
- Assign document owners and review cadences.

### 6.2. Do Not Turn Checklists into Mini-Procedures

If every checklist item packs paragraphs of instructions, conditional branches, and technical commands, users cannot scan quickly. Separate execution instructions into procedures and keep checklists as questions or conditions to confirm.

Similarly, a procedure should not become a list of "have you checked?" questions lacking actions, outcomes, and exception handling. Preserve the distinct role of each format.

## 7. Version Control, Edit Permissions, and Consistency

Checklists and procedures are part of the work management system. Documents are useful only when users know which version is active and can tell how changes affect activities.

For important documents, manage:

- Identifier, title, scope, and owner.
- Active version and effective date.
- Author, reviewer, and approver by role.
- Reason and content of changes.
- Affected documents, forms, test suites, or systems.
- Storage location for active versions and safeguards against using stale copies.

Not every personal checklist needs formal approval workflows. Governance rigor must match the consequences of misusing the content. A personal reminder checklist may need only an owner; a procedure for data recovery or product release may require formal review and approval.

## 8. Evaluating Effectiveness After Adoption

Checklists and procedures should be judged by real-world outcomes. A lengthy or thoroughly approved document does not automatically reduce bugs or improve traceability.

Metrics to monitor include:

- Rate of missed or late-detected items.
- Rework count caused by unclear instructions or misexecuted steps.
- Rate of activities containing sufficient required evidence.
- Number of exceptions, blocked items, and common reasons.
- Task completion time and onboarding time for new staff.
- Number of defects arising from using outdated document versions.
- Consistency across different executors or teams.

Do not optimize solely for checklist completion rate. If every item is checked off as passed yet evidence is weak or defects still escape, the checklist is not serving its purpose. Combine process metrics with quality outcomes and user feedback.

### 8.1. Reviewing When Changes Occur

Revisit documents when:

- Requirements, architecture, tools, or environments change.
- An incident or defect reveals a missing checkpoint.
- Users misinterpret an item or execute a step inconsistently.
- Regulations, policies, permissions, or evidence retention rules change.
- Metrics show checklists cause overload or procedures are hard to follow.

When an item becomes unsuitable, determine whether to revise, remove, move it into another procedure, or keep it as a mandatory control. Record the reason to avoid dropping a vital control simply because it is triggered rarely.

## 9. Common Mistakes

### 9.1. Assuming a Checklist Proves Work Was Done

A checkmark shows neither how it was done nor the outcome. For critical items, require evidence or links to traceable records.

### 9.2. Using Procedures for Everything

Overly detailed processes for simple tasks raise maintenance overhead and lead users to ignore guidance. Document only sequences and controls warranted by risk.

### 9.3. Using Checklists for Complex Branching Tasks

Flat lists cannot clearly express conditions to proceed, halt, or loop back. When sequence and branching impact results, use a procedure or flowchart.

### 9.4. Overly Vague Check Items

Words like "correct," "good," or "complete" must tie to observable criteria. Executors must understand what condition permits marking pass.

### 9.5. Not Defining Blocked and Not Applicable States

With only "pass/fail," executors may mark pass just to finish even when checking was impossible. Include states reflecting reality and require reasons for significant exceptions.

### 9.6. Saving Evidence Without Context

A log or screenshot lacking version, environment, timestamp, or run ID is hard to use during investigations. Link evidence to the object and activity that produced it.

### 9.7. Failing to Update Documents After Incidents

If a defect shows guidance missed a step or criterion, update the document and check whether related documents are affected. Otherwise, the same mistake can recur next time.

## 10. Selection and Review Checklist

Before creating or choosing a checklist/procedure, answer:

- [ ] Purpose, scope, and target users are clear.
- [ ] Are check items independent or sequence-dependent?
- [ ] Consequences of omission or misexecution have been assessed.
- [ ] Do executors have enough expertise to decide how to proceed themselves?
- [ ] Are there branching steps, stop conditions, or approvals needing guidance?
- [ ] What must stakeholders prove and which evidence must be saved?
- [ ] Pass, fail, blocked, and not-applicable states are defined appropriately.
- [ ] Reference documents have authoritative sources and clear versions.
- [ ] An owner, reviewer, and update mechanism exist when context changes.
- [ ] The document has been piloted with real users and adjusted per feedback.

## 11. Conclusion

Checklists fit reminding and confirming conditions to verify, especially when items are relatively independent and executors already know how to perform them. Procedures fit when sequence, roles, conditions, branches, and execution evidence need guidance. Complex or high-risk tasks commonly require a procedure paired with a confirmation checklist for outputs.

Start from the question needing proof, determine sufficient evidence to answer that question, then select the suitable document format. Clear, traceable design maintained alongside reality keeps testing activities consistent while preserving controls commensurate with risk.
