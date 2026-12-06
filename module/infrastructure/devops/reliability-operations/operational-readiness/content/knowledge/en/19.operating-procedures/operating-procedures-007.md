# Validating Procedures Using Someone Who Did Not Write Them

An operating procedure is only valuable when the people assigned to execute it can follow it accurately under real conditions. Authors inherently carry implicit context, know legacy system names, remember unwritten steps, and mentally fill gaps in documentation. Engineers receiving a handover or covering another on-call shift lack that tacit knowledge. Consequently, having the author proofread their own guide rarely uncovers the traps that cause others to make mistakes.

Independent operator validation means assigning the documentation to a qualified operator who was not involved in writing it, asking them to complete a representative scenario relying solely on what the document provides, and observing and recording the results. The goal is to determine whether the guide can be found, understood accurately, executed safely, verified for outcomes, and used to handle failure branches.

In Operational Readiness Review (ORR), evidence from independent validation helps evaluate true handover readiness. Documentation is assessed through the executor's observed behavior and results—not simply by checking headings or taking the author's word that it is clear.

## 1. Why Must Someone Who Did Not Write the Guide Validate It?

Authors can complete a procedure because they remember why each step exists, know default values, know where systems live, and know whom to ask when details are missing. That implicit knowledge never appears in the text. When someone else follows the guide, those gaps turn into questions, wrong actions, or wasted time.

An independent validator can uncover:

- Steps relying on undocumented knowledge.
- Menu, dashboard, service, queue, or command names that do not match the current environment.
- Unclear start and end conditions.
- Steps saying "check status" without naming signals or thresholds to inspect.
- Commands containing placeholders without instructions on how to substitute values.
- Missing required permissions, target environments, or accounts to use.
- Instructions skipping intermediate states or failing to explain what to do when a step fails.
- Executors unable to tell when to stop, roll back, or escalate.
- Outcomes described with vague terms like "healthy" or "succeeded" without evidence.
- Documents pointing to stale links, non-existent runbooks, or outdated contacts.

A procedure can be technically accurate yet still unusable when an on-call engineer reads it under heavy pressure. Accuracy, discoverability, clarity, and safe execution must all be validated.

## 2. Distinguishing Content Reviews from Execution Validation

These activities complement each other while answering different questions:

| Activity | Who Usually Performs It? | Primary Question |
|---|---|---|
| Author self-review | Author | Does the content cover all steps according to the author's understanding? |
| Technical review | SME/owner | Are steps, commands, thresholds, and decisions technically accurate? |
| Editorial review | Documentation reviewer | Are language, structure, terminology, and links clear? |
| Independent operator validation | Operator who did not write the guide | Can someone else complete the task using only the instructions? |
| Exercise/tabletop | Relevant operations group | Do role coordination and decisions work under scenario pressure? |
| Production evidence review | Owner/ORR reviewers | Do current docs, permissions, tools, and evidence meet readiness? |

A document passing technical review can still fail independent validation because technical reviewers already know the procedure. Conversely, a validator may not always possess deep domain expertise to verify whether a dangerous command is technically sound; therefore, combine technical review with usability validation.

Validators must not guess the author's intent just to make the test pass. Whenever they have to ask the author for missing information, that is a finding to record. Once the validation round finishes, SMEs can confirm the technically correct fix.

## 3. Selecting the Right Validator

Validators must be competent enough to perform the role described in the procedure, yet lack insider knowledge from authoring or designing the document.

### Selection Criteria

- Did not write or edit the content being validated.
- Received no private walkthrough of the steps from the author beforehand.
- Holds a role and experience level comparable to the handover recipients.
- Has access to the test environment and tools required by the scenario.
- Understands general organizational safety principles.
- Can articulate what they understand, what they are unsure about, and why they chose a step.
- Is not evaluated individually for speed; the objective is finding defects in the documentation.

### Matching the Real User Profile

A runbook meant for primary on-call should not be tested solely by a senior engineer holding full admin privileges across all systems. Pick someone matching the real audience: a newly onboarded on-call engineer, an operator from another shift, a support engineer, or an engineer from a dependent team.

For multi-role procedures, multiple validators may be needed. For instance, one step requires Incident Commander approval, one requires a database operator, and one requires support to update customer status. A single person cannot validate that every role boundary is clear.

### Avoiding Rubber-Stamp Validation

Do not select someone who already rehearsed the exact scenario with the author, memorized the document, or helped build the procedure. If a completely independent person is unavailable, explicitly record familiarity level and result limitations.

## 4. Defining Scope and Validation Objectives

Before starting, identify the exact document, version, and task under test.

A validation record should capture:

- Procedure name and document ID.
- Version/revision or commit being tested.
- Owner and author.
- Validator, role, and prior system familiarity.
- Test environment and execution date.
- Scenario, initial state, and expected outcomes.
- Operations explicitly out of scope.
- Stop conditions and who may intervene.
- Pre-defined pass/fail criteria.

### Selecting Representative Scenarios

Scenarios should reflect tasks operators actually perform. Examples:

- Recovering a stalled consumer.
- Determining why queue age is rising.
- Disabling a feature flag via runbook.
- Verifying backups and running a restore drill in an isolated environment.
- Handling a message routed to a DLQ.
- Identifying affected services after a dependency outage.
- Gathering evidence before escalating an incident to specialists.

Choose an observable goal. "Understand the procedure" is too vague; "return the test consumer to healthy status, confirm lag decreases, and avoid duplicate side effects" is testable.

### Checking Document Scope

If the task combines a primary runbook with supporting docs, the validator should rely only on links inside the document. Do not hand them hidden link lists or verbally explain details the documentation ought to provide.

## 5. Preparing a Safe Environment

Validation requires an environment allowing step execution without unintended impact on production or real data.

Before running, verify:

- The environment is designated and clearly displayed across all tools.
- Data is synthetic or sanitized per policy.
- Accounts hold the exact permissions of the simulated role.
- Commands with side effects target approved test resources.
- Snapshots, resets, or environment restoration plans exist post-test.
- Connections, secrets, and endpoints belong strictly to the test environment.
- Alerts or automation triggered during testing are bounded as planned.
- Facilitators know how to halt immediately if system impact threatens.

Never use production merely to prove a document is executable, unless a dedicated production exercise is separately approved with appropriate controls. The fact that a validator happens to hold production access is not a reason to use production.

### Do Not Distort the Scenario

The test environment should reasonably mirror key conditions: service names, dashboards, permissions, tool versions, data types, and failure states. If a mock environment skips an important dependency or permission check, note the limitation and do not claim the procedure is fully verified.

## 6. Designing Validation Scenarios

A good scenario supplies the goal and initial state, not step-by-step answers. The documentation itself must guide the executor to completion.

A scenario should contain:

1. **Context:** signal or request prompting the operator to open the guide.
2. **Role:** which role the executor plays and what permissions are granted.
3. **Initial state:** service, environment, and relevant conditions.
4. **Task:** goal to achieve, phrased in observable behavior.
5. **Constraints:** actions forbidden or data not to alter.
6. **Decision points:** conditions that may lead to different branches.
7. **Completion criteria:** specific signals proving final state.
8. **Stop conditions:** situations requiring halt and escalation.

### Covering Normal and Failure Branches

Testing only the happy path does not prove the guide handles incidents. Include meaningful failure branches such as:

- Dashboard shows no data.
- Command returns an unexpected state.
- Permission denied.
- Dependency has not recovered.
- Step runs longer than timeout.
- Outcome cannot be verified.
- Operator detects safety conditions no longer hold.
- Approver is unavailable.

Not every rare edge case fits into one session. Prioritize high-impact, probable, and error-prone branches.

## 7. Cold-Read Execution Process

A cold-read means the validator reads the document as if encountering it for the first time, with zero advance explanation. Observers do not hint at next steps or complete actions for the tester.

A suitable sequence:

1. Provide the correct version/link of the document and state the task.
2. Let the tester locate the document from wherever real operators search.
3. Ask them to read and begin executing according to the document.
4. Observe actions, timings, queries, decisions, and pauses.
5. Whenever the tester hesitates, ask them to explain what they understand and look for backing in the text.
6. Do not answer on behalf of the document; log every question the guide failed to resolve.
7. If safety intervention is required, stop the test and record the stop point.
8. When the tester declares completion, ask them to prove it using the stated signals.
9. Hold a brief post-test debrief on ambiguities and places where they had to guess.
10. Evaluate notes against agreed pass/fail criteria.

### What Should Observers Do?

Observers record relevant actions and remarks without grading personality or personal speed. Neutral prompts are fine:

- "What are you trying to verify in this step?"
- "What information in the document led you to choose that action?"
- "What would you do if this output differed from the example?"
- "Which signals tell you the task is complete?"

Avoid leading questions like "Don't you see you should run command X?" because that gives away the answer and invalidates the test.

### When Is Assistance Allowed?

If the tester is about to execute a dangerous action, intervene to protect the environment. If missing permissions or out-of-scope environment failures occur, record an environment blocker rather than blaming the documentation. Record every piece of help provided; once guided, that portion no longer counts as independent cold-read evidence.

## 8. Assessing Findability and Comprehension

A useful runbook must be quick to locate and structured so operators can recognize the right situation.

### Findability

Check:

- Document title reflects the task.
- Location in the doc tree matches how operators search.
- Links from alerts, dashboards, service catalogs, or incident templates work.
- Document shows owner, version, review date, and current status.
- Old documents or duplicates do not cause confusion.

Measure time from receiving the task to opening the right document. If the tester opens an obsolete copy, log a discoverability defect to fix.

### Comprehension

Observe whether the tester can identify:

- When the procedure applies and when it does not.
- Required roles, permissions, and environments.
- Preconditions before starting.
- Required inputs and placeholders to replace.
- Step ordering and dependencies between steps.
- Expected results after each critical step.
- How to recognize success and failure.
- Stop conditions, escalation, and rollback.

A line like "verify service is healthy" must name verification sources and criteria. For example, a health endpoint returning 200 may only prove the process is running; queue lag, synthetic transactions, or SLIs are needed to prove functional recovery.

## 9. Checking Completeness of Each Operational Step

Every step with operational impact must provide enough detail to execute and verify.

| Component | Question to Answer |
|---|---|
| Purpose | What problem does this step resolve or verify? |
| Preconditions | Which state, permissions, tickets, or approvals are required? |
| Target | Which service, cluster, namespace, account, or resource? |
| Action | What is the exact command, screen, or action? |
| Parameters | Which placeholders must be replaced and where do values come from? |
| Expected result | What output or state counts as correct? |
| Error branch | If different from expected, stop, retry, or escalate? |
| Evidence | Which logs, outputs, timestamps, or ticket references must be saved? |

### Commands and Placeholders

If the document contains commands, executors must know:

- Which shell or tool is used.
- Where the command runs and under which account.
- Which placeholders need replacing, their format, and where to retrieve values.
- Whether the command is read-only or has side effects.
- Critical outputs to inspect.
- How to recognize command failure.
- How to avoid running against production or the wrong cluster by mistake.

An example containing `NAMESPACE` and `POD_NAME` without explaining how to retrieve values invites operators to guess the wrong resource. Guides must show how to look up values and verify targets prior to acting.

### Screenshots and Visuals

Images need context, labels, and UI version notes if interfaces change frequently. Never rely on screenshots as the sole substitute for field names or conditions. If a button moves, the text description must still guide the executor to the right action.

## 10. Validating Decision Points and Stop Conditions

Runbooks often feature decision branches. Validators must demonstrate they understand which signals lead to which branch.

Example:

~~~text
If the database connection pool is exhausted:
  - Check connection waits and active connections.
  - If the database is healthy yet pool leaks are growing:
      halt rollout and switch to the leak-handling procedure.
  - If the database is unhealthy:
      do not restart all application instances simultaneously.
      trigger dependency incident and escalate.
If state cannot be determined:
  stop before side-effecting steps and call the owner.
~~~

Decision points must state testable conditions, not just "if abnormal." Stop conditions must clearly state:

- Which signal triggers stopping.
- Which actions must halt immediately.
- Which state to preserve for investigation.
- Who has authority to approve continuing.
- Escalation channel and handoff information.
- Conditions for resuming or switching to a recovery plan.

If the tester cannot tell whether they are allowed to proceed, the document lacks sufficient guardrails.

## 11. Checking Safety, Permissions, and Blast Radius

An easy-to-follow procedure can still be unsafe. Independent validation must verify whether executors recognize operational impact and scope boundaries.

Evaluate:

- Document clearly identifies target environment/account/cluster.
- Required permissions and identity verification methods are indicated.
- Destructive, restart, failover, or data-modifying commands include warnings and pre-confirmation.
- Scope is bounded by service, namespace, tenant, or partition.
- Pre-checks and post-checks wrap actions.
- Backups/snapshots or recovery plans exist where appropriate.
- Approvals or separation of duties are enforced.
- No instructions require sharing secrets or putting sensitive data into tickets.
- Stop conditions catch mismatched scope or state.

### Classifying Operations by Risk

Operations can be categorized as:

- **Read-only:** viewing metrics, logs, status, or configuration.
- **Low-impact change:** reversible change with small blast radius.
- **High-impact change:** broad restarts, failover, network/IAM, or schema changes.
- **Destructive/irreversible:** deleting data, rotating keys without simple rollback, overwriting restores, or irreversible changes.

Risk level determines approval requirements, witnesses, target confirmations, and evidence. Validators must know upfront whether a step is read-only or carries side effects.

## 12. Assessing Outcome Verification Capability

Never mark a procedure complete solely because all commands returned exit code 0. Guides must explain how to prove desired state was achieved.

For example, after restarting a worker, verify:

- New worker instances are Ready.
- Consumer group rejoined and received expected partitions.
- Processing rate recovered.
- Oldest message age/lag is decreasing.
- Error and retry rates returned within thresholds.
- A representative test transaction completed.
- Zero duplicate side effects occurred.
- No new alerts or secondary failures appeared.

Depending on the procedure, evidence may include queries, dashboards, event IDs, health checks, transaction results, or owner confirmation. Guides should distinguish "operation ran" from "operational objective met."

### Evidence to Preserve

Explicitly state which evidence attaches to tickets/changes/incidents:

- Timestamp and timezone.
- Environment and resource scope.
- Commands/outputs or dashboard links.
- Before/after states.
- Operator and approver.
- Test results and pass criteria.
- Unexecuted steps or exceptions.

Never store secrets, raw customer payloads, or unnecessary sensitive data in evidence records.

## 13. Measuring Usability Without Turning It Into a Speed Contest

Completion time is one signal, not the sole metric. A fast operator who skips safety checks is not a good outcome.

Measure:

- **Findability time:** time to locate the right guide.
- **Task completion:** whether the objective succeeded accurately.
- **Critical-step accuracy:** accurate execution of critical steps.
- **Unassisted completion:** number of times the tester had to ask the author or others.
- **Ambiguity count:** places where the tester had to guess.
- **Recovery from wrong path:** ability to detect and recover after taking a wrong branch.
- **Verification quality:** proving outcomes with appropriate signals.
- **Safety adherence:** honoring scope, approvals, and stop conditions.
- **Handoff quality:** leaving clear status, evidence, and next actions.

### Logging Questions and Delays

Every time the tester pauses to hunt for info or asks a question, record:

- Which heading/step in the document.
- Exact question asked.
- Missing info or unclear terminology.
- Where the tester looked.
- Impact on progress or safety.
- Proposed fix post-session.

Do not treat questions as validator failure. Questions are data about documentation quality.

## 14. Classifying Findings and Pass/Fail Decisions

A consistent severity scale helps teams tell which issues block go-live and which belong in the backlog.

| Level | Description | Example | Handling |
|---|---|---|---|
| Critical | Could cause data loss, wrong environment, secret exposure, or broad impact | Delete command lacks scope; dangerous rollback skipped | Halt test, fix, and re-test before use |
| High | Likely causes task failure or prolongs severe incidents | Missing stop condition; wrong escalation; no verification method | Fix pre-go-live or obtain authorized risk decision |
| Medium | Causes confusion, wasted steps, or requires help | Unexplained placeholder; hard-to-find link | Fix within agreed deadline and re-verify relevant section |
| Low | Formatting issues without significant execution impact | Inconsistent labels, wordy sentences | Backlog for documentation improvement |

### Pass Conditions

Mark a procedure `pass` only when:

- Tester located the right version.
- Completed objective within granted scope and permissions.
- Needed zero tacit knowledge from the author for mandatory steps.
- Executed risky steps within guardrails.
- Verified outcomes with defined signals.
- Understood and properly handled key failure branches.
- Saved evidence as required.

You may record **pass with actions** if minor findings remain that do not affect safety or outcomes. Critical/High findings must be resolved or formally accepted before the procedure is used for that task. Never downgrade severity merely to achieve a pass.

### Environment Blockers

If the test environment is unready, permissions were not provisioned, or an out-of-scope dependency failed, record an environment blocker. Do not mark untested portions as pass or fail. Once the blocker clears, resume validation on the remaining parts.

## 15. Fixing Documentation and Re-Validating

Post-session, the author and owner categorize each finding, find root causes, and fix the relevant documentation or underlying system.

Improvement workflow:

1. Group findings by step, root cause, and severity.
2. Determine whether the root issue lies in content, tooling, permissions, environment, or procedure design.
3. Assign owners and due dates to every action.
4. Update documentation, links, scripts, or automation via the review process.
5. Bump revision/version and log change history.
6. Technical reviewer confirms edits are accurate.
7. Independent validator re-runs affected steps.
8. For major changes or altered decision branches, re-run the full scenario.
9. Save new results and close findings once evidence exists.

Do not merely tweak wording when the real issue is a changed tool or missing permission. For example, a command failing because the service account lacks access must be fixed in the access model or documented in required permissions.

### Do Not Edit Mid-Test

Except when needed to contain risk and protect the environment, avoid editing the document while continuing the same validation run. Doing so obscures which version enabled the tester to succeed. Record the tested version, end the run, fix in a new revision, and re-test.

## 16. Version Control and Result Validity

Validation results apply only to the tested document version, environment, role, and scenario. Minor punctuation edits may not require full re-testing; changes to commands, permissions, thresholds, or decision branches invalidate prior verification.

Records must contain:

- Document ID, revision/version, and checksum or commit reference if applicable.
- Validation date and time.
- Author, owner, and validator.
- Validator role and experience level.
- Environment, service version, and tool version.
- Scenario, inputs, and initial state.
- Step-by-step results, timing, and findings.
- Severity, owner, due date, and corrective action status.
- Conclusion (`pass`/`fail`/`blocked`) and validated scope.
- Links to protected evidence.

If the runbook changes post-validation, assess impact. Never keep labeling an updated, untested version as verified.

## 17. Example: Validating a Queue Backlog Runbook

A queue backlog runbook was written by the Service Owner. The validator is a platform on-call engineer who has never executed this procedure. The scenario puts a test queue into a state with rising oldest message age, active consumers, and low processing rate.

### First Run

The validator locates the runbook via an alert link and begins inspecting dashboards. The document instructs "identify stalled consumer," without naming the dashboard, query, or comparison metrics. The tester finds an old dashboard on their own and picks the wrong consumer group.

At the step to increase concurrency, the guide omits checking dependency capacity. The tester stops because they are unsure whether changing concurrency is permitted in the test environment. The observer logs two findings: missing diagnostic links/signals and missing guardrails before a mutating action.

### Updating Documentation

The owner updates the runbook:

- Adds the exact dashboard link and filters by environment/topic/consumer group.
- Explains how to compare arrival rate, processing rate, oldest age, and consumer lag.
- Adds checks for dependency latency, connection pools, and error rates before increasing concurrency.
- States permissions, concurrency limits, and stop conditions.
- Adds post-change verification: oldest age drops, processing rate rises, error rate stays flat, and test transactions complete.
- Adds an escalation branch if the dependency is overloaded.

### Re-Test Run

Another operator receives the same task with only the new revision. They open the right dashboard, identify the consumer group, spot throttling in the test dependency, and pick the branch to throttle producers/wait for dependency recovery instead of boosting concurrency. Once the dependency recovers, they execute within bounds, confirm queue age drops, and attach evidence to the ticket.

This confirms the runbook guides operators toward signal-driven decisions while preventing actions that would overload dependencies further. Records capture initial findings, the updated revision, and re-test results.

## 18. Independent Validation Record Template

Use the template below for each run:

~~~yaml
document:
  id: RUNBOOK-QUEUE-001
  version: "1.4"
  owner: service-operations
  tested_environment: staging
scenario:
  id: queue-backlog-recovery
  objective: "Restore test queue processing and verify backlog decreases"
  initial_state: "Consumers active, oldest message age increasing"
  constraints:
    - "Do not modify production"
    - "Do not delete messages"
tester:
  role: secondary-on-call
  author_of_document: false
  prior_familiarity: low
result:
  status: pass_with_actions
  task_completed: true
  unassisted: true
  safety_violation: false
findings:
  - severity: medium
    step: "Check consumer health"
    observation: "Missing dashboard link filtered by consumer group"
    owner: service-operations
    state: resolved
evidence:
  - "ticket://OPS-1234"
  - "dashboard://queue-test"
~~~

This is an illustrative structure. Organizations may use existing ticketing, forms, test reports, or runbook management systems. Never enter sensitive data or credentials into records.

## 19. Integrating Results into Operational Readiness Review

ORR needs to know which guides were validated, by whom, under what conditions, and what risks remain. Do not attach only a one-liner saying "runbook tested."

| Evidence Group | Content | Review Question |
|---|---|---|
| Document control | ID, owner, version, review date, and official link | Can on-call find the current version? |
| Tester independence | Role, relationship to author, and familiarity | Does the tester genuinely represent handover operators? |
| Scenario definition | Objective, initial state, constraints, and pass criteria | Does the scenario represent real tasks? |
| Execution record | Steps, timestamps, questions, decisions, and outcomes | Can we reconstruct how the tester executed? |
| Safety evidence | Scope, permissions, approvals, and stop conditions | Are wrong-environment or privilege mistakes prevented? |
| Outcome verification | Metrics, queries, health/business checks, and artifacts | Did it prove the end goal was met? |
| Findings | Severity, owner, due date, and corrective actions | Were readiness-impacting issues resolved? |
| Retest | New revision, tester, re-run scope, and results | Were edits independently re-validated? |
| Handoff | Recipients, review schedule, and update triggers | Will accuracy hold after go-live? |

### Pre-Go-Live Review Questions

- Do critical runbooks have owners and current versions?
- Was the validator someone who did not write or edit the document?
- Did they execute a cold-read without prior walkthroughs from the author?
- Did the scenario reflect real roles, permissions, and environments?
- Did the tester locate the right document via standard operator paths?
- Were steps, placeholders, commands, and expected outputs sufficiently clear?
- Were decision branches, stop conditions, escalation, and rollbacks understood?
- Did all side-effecting operations have proper guardrails, scope, and approvals?
- Were final outcomes verified using concrete signals?
- Are Critical/High findings closed or covered by formal risk acceptance?
- Were post-validation edits versioned and re-tested?
- Is evidence sufficient for an independent reviewer to assess scope and limits?

## 20. Common Mistakes

- **Author self-validating and calling it independent:** authors know implicit context and fill gaps mentally.
- **Reading docs in a meeting and asking if they look clear:** attendees never actually execute the task.
- **Sending answers ahead of time:** invalidates the cold-read.
- **Author immediately answering tester questions:** documentation gaps go unlogged.
- **Testing only the happy path:** misses broken failure branches, stop conditions, and escalation.
- **Picking the senior engineer with widest access:** results fail to represent real on-call staff.
- **Using an environment far removed from production:** misses differences in permissions, tools, and dependencies.
- **Judging purely by speed:** fast execution does not mean accurate or safe.
- **Accepting "command succeeded" as proof:** service or business state may remain unrecovered.
- **Omitting version numbers:** impossible to tell which document revision was tested.
- **Editing mid-session and continuing:** obscures which revision actually passed.
- **Closing findings on promises:** requires re-testing or equivalent evidence.
- **Leaving findings ownerless:** defects survive across multiple handovers.
- **Using one tester for every role:** misses coordination and permission boundaries.
- **Putting real customer data into evidence:** creates sensitive-data copies in validation records.

## 21. Checklist for Validating Guides with Non-Authors

1. Does the document have an ID, owner, version, and official location findable by operators?
2. Is the validator independent of the author and uncoached beforehand?
3. Do the tester's role, experience, and permissions represent handover recipients?
4. Does the scenario state observable objectives, initial state, constraints, and pass criteria?
5. Are the test environment and data safe, representative, and recoverable?
6. Did the tester locate the document themselves and perform a cold-read?
7. Do steps specify preconditions, targets, commands, placeholders, and expected outputs?
8. Are decision branches, stop conditions, rollbacks, and escalations clear?
9. Do side-effecting steps include proper scope, permissions, approvals, and guardrails?
10. Did the tester verify final state with metrics, health checks, or business evidence?
11. Were questions, ambiguities, delays, and assistance recorded?
12. Do findings include severity, owner, due date, and corrective actions?
13. Was the revised version re-validated independently?
14. Do results state environmental, role, and untested-branch limitations?
15. Can ORR access records, evidence, and finding statuses?

Validating procedures using someone who did not write them exposes the gap between what authors assume is clear and what operators can actually do. When a validator locates the right document, completes the task safely, verifies outcomes, and leaves traceable evidence, the organization gains solid grounds to decide a runbook is ready for production handover and operations.
