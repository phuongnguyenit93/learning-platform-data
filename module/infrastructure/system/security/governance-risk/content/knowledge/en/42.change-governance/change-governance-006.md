# Segregation in change

## Lesson Objectives

After completing this lesson, learners will be able to:

- Explain segregation of duties (SoD) and its role in system change governance.
- Identify duty conflicts across proposing, approving, developing, testing, deploying, and verifying changes.
- Assign roles according to risk level and ensure decisions undergo independent review.
- Design a segregation of duties matrix and controls for conflicting privileges.
- Apply compensating controls when team size or emergency requirements prevent full separation.
- Identify evidence demonstrating that segregation is effectively designed and operating.

## 1. What is segregation in change?

In change governance, **segregation of duties (SoD) is the principle of dividing critical change activities and privileges among appropriate roles so that no single individual can independently initiate, approve, execute, and conceal a change carrying material risk**. The goal is to reduce the likelihood of errors, privilege abuse, unauthorized changes, and conflicts of interest.

A system change may pass through multiple steps: proposal, impact assessment, approval, development or configuration, testing, deployment, post-deployment verification, and request closure. Each step serves a distinct purpose and requires different privileges. If one person creates a change, self-approves it, self-tests it, and deploys it directly to production without independent checks, risk rises because no effective control gate exists between steps.

For example, an engineer develops a change for a payment system. The engineer may prepare the code and explain the technical objective, but an appropriately accountable person must review the change, another person or independent team must verify results, and deployment must occur through a controlled workflow. Exact role assignment depends on risk level, team size, and deployment architecture.

SoD does not mean every step must be performed by a different individual in all cases. Organizations must identify incompatible duties, assess the risk of combining them, and establish sufficiently strong compensating controls when full separation is infeasible.

## 2. Why is segregation of duties needed in changes?

System changes can affect confidentiality, integrity, availability, recoverability, and organizational obligations. Segregation of duties helps control the following risks:

- **Unauthorized changes:** an individual pushes changes into production without authorized review.
- **Undetected errors:** implementers checking their own work may overlook design, configuration, or testing flaws.
- **Abuse of privileged access:** personnel with development or operational rights misuse them to alter data, configurations, or controls for personal gain.
- **Concealing actions:** the same person creates a change, alters approval records, and deletes audit trails.
- **Conflicts of interest:** someone under schedule or revenue pressure self-decides to accept risks created by their own change.
- **Out-of-scope changes:** implementers expand content or environments beyond the approved request.
- **Unclear accountability:** inability to determine who requested, approved, executed, and confirmed outcomes.

Segregation of duties creates cross-checks and an accountability trail. It complements technical controls such as version control, access control, deployment pipelines, and logging; it does not replace them.

## 3. Distinguishing SoD, maker-checker, and dual control

These concepts are related but not identical:

| Concept | Meaning | Example in Change |
|---|---|---|
| Segregation of duties (SoD) | Dividing incompatible duties across different roles or individuals. | Developers do not self-approve and self-deploy high-risk changes. |
| Maker-checker | One person creates or prepares a transaction/change; another checks and confirms before completion. | Engineer creates a change request; an independent reviewer confirms content and test evidence. |
| Dual control | Two individuals jointly participate in or approve a sensitive action, typically to prevent a single person from executing it alone. | Two authorized individuals jointly confirm a special configuration action on a critical system. |
| Peer review | Colleagues review work content to find defects and evaluate quality. | Another engineer reviews source code prior to merge. |
| Independent approval | An authorized approver who is neither the direct implementer nor direct beneficiary of the change. | Service owner approves a change after reviewing the risk assessment. |

Peer review can be part of SoD, but it does not automatically replace change approval. Maker-checker usually controls a specific step. Dual control may require two people to execute one action together. SoD is the overarching principle for designing and monitoring duty division.

## 4. Duties requiring consideration for segregation

Not every change carries the same risk. Still, organizations should consider the following duty groupings when designing workflows.

### Proposal and approval

Requesters describe needs, scope, rationale, and desired outcomes. Approvers evaluate suitability, impact, risk level, resources, and deployment conditions. For changes carrying material risk, requesters must not self-approve their own changes.

### Development/configuration and review

Developers or configurators implement technical content. Reviewers verify that the change meets requirements, follows standards, and avoids unnecessary risk. Reviews should yield evidence such as code review comments, configuration check outputs, or technical approvals.

### Testing and deployment

Testers evaluate outcomes against defined criteria. Deployers promote approved versions into target environments. For critical changes, keeping testers independent from developers and deployers reduces collusion or missed-defect risk.

### Managing deployment privileges and using privileged access

Administrators managing pipelines, servers, or production environments can create major impact. Restrict who can edit pipelines, approve releases, use privileged accounts, and modify logs. No single individual should be able to alter source code, modify pipeline controls, and erase deployment evidence.

### Post-deployment verification and closure

Verifiers must inspect live outcomes, service status, acceptance criteria, and emerging issues. Closers ensure records are complete, exceptions addressed, and completion backed by evidence. For high-risk changes, implementers should not be the sole parties confirming success.

## 5. Role model in the change process

Depending on scale, one person may wear multiple compatible hats. What matters is defining clear responsibilities and prohibited privilege combinations.

| Role | Core Responsibilities | Boundaries to Note |
|---|---|---|
| Requester | States need, objective, scope, and change benefit. | Does not self-approve self-proposed changes with material risk. |
| Service/system owner | Evaluates business impact, outage tolerance, and required outcomes. | Must hold proper authority and weigh technical/InfoSec input. |
| Change manager | Coordinates process, verifies records, deployment schedules, and approval state. | Does not replace risk owners or technical authorities. |
| Approver (approver/CAB) | Reviews risks, conditions, plans, and decides authorization. | Does not self-approve own actions when policy mandates independence. |
| Developer/configurator | Creates or modifies code, configurations, and change components. | Does not control the entire approval and deployment chain alone. |
| Tester | Executes testing against criteria, logs results and defects. | Needs adequate independence from creators commensurate with risk. |
| Deployer/release operator | Deploys approved versions per plan. | Deploys strictly the permitted version and scope. |
| InfoSec/risk management | Evaluates security risks, controls, and exceptions. | Advisory/oversight role must stay distinct from service ownership. |
| Post-deployment verifier | Checks service and outcomes after the change. | Does not rely solely on deployer claims. |

For a minor change, the requester might also be the technical owner or implementer. For changes affecting sensitive data, critical systems, or privileged access, increase independence across approval, testing, and deployment points.

## 6. Segregation of duties matrix

An SoD matrix identifies duties that should not be combined within the same individual or account. The matrix must reflect actual workflows and risk levels, not merely job titles.

Reference matrix example:

| Duty A | Duty B | Risk if Same Person | Recommended Control |
|---|---|---|---|
| Propose change | Approve change | Self-validating own need and self-created risk. | Independent approval per authority tier. |
| Develop code | Approve merge to release branch | Introducing unreviewed code into the main release. | Mandatory peer review and branch protection. |
| Develop | Independent testing | Defects or unsuitable test criteria may be overlooked. | Separate tester executes or validates results. |
| Develop | Production deployment | Creator can push unauthorized code directly into live environment. | Controlled pipeline, release approval, and separate deployment rights. |
| Approve | Deploy | Approver could execute changes outside approved conditions. | Deployer verifies approval status and scope. |
| Deploy | Post-deployment verification | Deployer self-confirms results and overlooks issues. | Service owner or independent verifier checks. |
| Pipeline administration | Pipeline log review | Can alter workflows and degrade traceability. | Immutable/off-limits logs outside pipeline admin control and independent monitoring. |
| Execute change | Close high-risk change record | Record may be closed before checks complete. | Evidence check and closure confirmation by an independent role. |

The matrix must specify prohibited combinations, conditionally allowed combinations, and combinations requiring compensating controls. Do not apply identical rules mechanically to every change; consider effective privileges, blast radius, and risk level.

### RACI responsibility matrix

RACI can complement an SoD matrix by showing who executes (Responsible), holds final accountability (Accountable), is Consulted, and is Informed. Each activity should have one clear Accountable role. However, RACI alone does not prove effective SoD; organizations must still inspect whether one individual holds conflicting permissions in practice.

Abbreviated example:

| Activity | Requester | Service Owner | Development | Testing | Change Approver | Deployment |
|---|---|---|---|---|---|---|
| Create request | R | A | I | I | I | I |
| Impact assessment | C | A | C | C | I | C |
| Development | I | C | R/A | I | I | I |
| Testing | I | C | C | R/A | I | I |
| Approval | I | C | I | C | R/A | I |
| Deployment | I | C | C | I | I | R/A* |
| Verify outcome | I | A | C | R | I | C |

`*` The deployer is responsible for executing per approval; the service owner remains ultimately accountable for business outcomes within assigned scope. Actual matrices must align with organizational structure and governance charters.

## 7. Designing SoD by risk level

Segregation of duties must be proportionate to change likelihood and consequence. Overly rigid rules for minor changes slow workflows and incentivize workarounds. Overly loose rules for critical changes leave the organization without needed independent checks.

Factors to consider:

- Criticality of systems and services.
- Types of data and access permissions affected.
- Scope of users, transactions, and business units impacted.
- Privilege level of the change and ability to alter control mechanisms.
- Potential for outage, data loss, or obligation breach.
- Rollback feasibility and recovery difficulty.
- History of defects, incidents, and audit findings.
- Dependency on vendors or shared components.

Illustrative segregation tiers:

| Change Category | Reference Segregation Level |
|---|---|
| Standard, low-risk, predefined changes | May use pre-approval, automated checks, and periodic monitoring; still logs requester and execution trail. |
| Normal changes with moderate impact | Requester and approver must differ; testing and deployment follow assigned roles; retain evidence. |
| Critical systems or sensitive data changes | Independent approval, appropriate testing, separate deployment privileges, post-deployment verification, and enhanced monitoring. |
| Changes affecting security, privileged access, or core controls | InfoSec review, tiered authority approval, independent checks, and tight edit/deploy privilege controls. |

These are design guidelines, not mandatory classifications. Organizations must use approved change risk criteria to set concrete segregation levels.

## 8. Segregating privileges in tools and deployment pipelines

A process may segregate roles on paper yet fail if tools permit one person to bypass steps. SoD must be enforced across source code management, change tooling, CI/CD, identity management, and production environments.

Common technical controls include:

- Branch protection requiring reviews prior to merge and blocking self-approval by pull-request authors where needed.
- Separating administrative privileges across repositories, pipelines, secrets vaults, and production environments.
- Using individually identifiable accounts; avoiding shared accounts that obscure personal accountability.
- Scoping deployment rights by role, environment, and required timeframe.
- Requiring authorized release approval before pipelines deploy.
- Storing approval logs, configuration changes, deployment sessions, and test results where implementers cannot alter or delete them.
- Using narrowly scoped, lifecycle-managed, monitored service credentials.
- Separating development, test, and production environments; controlling data copying between them.
- Automatically verifying that the deployed version matches the tested artifact.
- Alerting on out-of-process deployments or anomalous privileged changes.

For example, the pipeline allows deploying only versions with valid approval and passing test outcomes. Developers lack direct write access to production. Pipeline administrators cannot alter or erase release logs. These mechanisms reduce the chance of one person altering code, skipping checks, and erasing tracks.

Automation does not remove the need for SoD. Control who can edit automation rules, modify approval gates, grant service account permissions, and swap artifacts post-testing.

## 9. Segregation of duties across change types

Change workflows typically distinguish standard, normal, and emergency categories. Segregation depth may vary, yet accountability and traceability principles must remain intact.

### Standard change

A standard change is repetitive, low-risk, follows a predefined procedure and criteria, and is pre-approved under organizational governance. Because standard controls already exist, per-instance approval like normal changes is not always required. However, ensure:

- An owner and applicability conditions exist for the standard model.
- Scope, environments, and deployment conditions are bounded.
- Appropriate automated or manual checks run.
- Each execution, executor, and outcome is logged.
- Periodic reviews confirm the change type remains low risk.

If a change exceeds approved conditions, route it to an appropriate workflow rather than keeping the standard label.

### Normal change

Normal changes require risk-scaled assessment and approval. Segregation should be defined in the plan: requester, assessor, approver, implementer, tester, and deployer. Some roles may overlap if risk allows and approved compensating controls exist.

### Emergency change

Emergency changes require fast handling to restore service or reduce active threats. Speed does not justify abandoning all controls. Organizations should define:

- Who can declare and approve an emergency change.
- Conditions qualifying as emergency and required evidence.
- Minimum consultation with service owners/InfoSec when feasible.
- Who executes and who confirms outcomes.
- How rationale, scope, commands executed, and timestamps are logged.
- Retrospective review within a defined deadline.
- Handling if the emergency change fails or causes side effects.

During thin on-call staffing, one engineer may have to execute urgent technical actions. In that case, apply compensating controls such as remote approval by an authorized person, session recording/logging, live oversight, immediate post-deployment independent checks, and retrospective emergency record review. Explicitly define who is authorized and when the exception ends.

## 10. Compensating controls when full segregation is impossible

Small organizations or shift-based operations teams may lack staffing to assign separate individuals to every task. Some emergency changes also demand rapid action. When full segregation cannot be achieved, assess the conflict, document rationale, and establish suitable compensating controls.

Applicable measures include:

- **Independent pre-approval:** an authorized person reviews scope and conditions before deployment, including via controlled emergency channels.
- **Post-deployment review:** someone who did not execute inspects logs, configurations, versions, and outcomes within a short window.
- **Privileged session monitoring:** recording activities, user, timestamp, commands, or changes made.
- **Temporary privileges:** granting just-in-time, time-bound access that auto-revokes upon completion.
- **Dual control:** requiring two individuals to jointly confirm high-impact actions.
- **Independent testing:** another person verifies results or runs controlled test suites.
- **Logs outside implementer control:** stored centrally and protected against unauthorized modification/deletion.
- **Automated notifications:** sending change details to service owners, InfoSec, and monitors.
- **Scope restriction:** minimizing privileges, duration, targets, and environments of the change.

Compensating controls must address the actual conflict. For instance, if the same person develops and deploys, merely asking them to fill out an extra form provides no independent check. Post-deployment review by someone else, immutable logs, and privilege restrictions provide stronger control.

Compensating controls must not be treated as automatically equivalent to full segregation. Evaluate effectiveness, residual risk, applicability period, and authorized acceptance.

## 11. Managing duty conflicts and SoD exceptions

SoD conflicts can emerge when an individual accumulates incompatible privileges, covers temporarily for another role, or receives emergency rights. Manage conflicts across their lifecycle.

Reference workflow:

1. Identify conflicting duty/privilege pairs in the SoD matrix.
2. Reconcile actual roles and tool permissions, not just job titles.
3. Assess risk level based on systems, data, and abuse potential.
4. Remove conflicting privileges whenever possible.
5. If an exception must remain, document rationale, scope, compensating controls, and expiration date.
6. Submit to the proper authority for approval.
7. Monitor privilege usage and review periodically.
8. Revoke the exception when the need ends or upon expiration.

Exception records should capture ID, grantee, conflicting privileges, systems, rationale, approver, expiration, compensating controls, monitoring evidence, and review date. Conflicting privileges must not remain indefinitely simply because users are accustomed to having them.

If an individual is found to hold rights to create, approve, and deploy changes without an approved exception, evaluate whether those privileges were used, inspect related changes, and handle per incident/control processes. Revoking rights without reviewing prior activity risks missing actions already taken.

## 12. Evidence demonstrating SoD operation

To prove segregation of duties is effective, organizations need evidence of both design and operation.

| Evidence Type | What It Demonstrates |
|---|---|
| Change policy/procedure | Segregation requirements, incompatible duties, and approval rules. |
| SoD/RACI matrix | Roles, responsibilities, and prohibited or controlled privilege combinations. |
| Tool permission matrix | Who holds rights to request, approve, merge code, edit pipelines, and deploy. |
| Sample change records | Requester, approver, implementer, tester, and verifier identities. |
| Source code history | Author, reviewer, comments, approvals, and merged commits. |
| CI/CD logs | Test outcomes, approval gates, artifacts, and deployer. |
| Privileged access logs | Access sessions, temporary privileges, commands/actions, and admin activity. |
| Emergency change records | Emergency rationale, approval, executor, retrospective review, and open actions. |
| SoD exception register | Conflicts, rationale, approvals, expirations, and compensating controls. |
| Access review results | Evidence of inspecting actual permissions, findings, and revoking improper rights. |

A policy statement saying "creators must not self-approve" proves only design. To prove operation, sample executed changes and cross-check identities of creator, approver, test outcomes, deployer, and verification records. Also inspect service accounts and shared accounts, as they can obscure individual accountability.

## 13. Monitoring and detecting SoD violations

SoD must be checked periodically and upon triggering events. Monitoring activities may include:

- Reviewing user lists with approval and deployment privileges.
- Reconciling identities across source control, pipelines, ticketing, and production systems.
- Detecting instances where the same person both created and approved a change when independence is required.
- Detecting production deployments lacking a change ID or valid approval.
- Auditing admin rights capable of altering pipelines, disabling tests, or deleting logs.
- Tracking temporary privileges and overdue exceptions.
- Sampling emergency changes to verify retrospective reviews.
- Analyzing after-hours changes, repetitive changes, or changes with unusual executors.

Reference metrics:

| Metric | Meaning |
|---|---|
| Rate of changes with independent approval | Measures compliance with approval rules. |
| Rate of changes with test evidence | Measures completion of pre-deployment checks. |
| Unresolved SoD conflicts | Indicates privilege/duty combinations requiring review. |
| Overdue SoD exception rate | Measures control over temporary conflicting privileges. |
| On-time emergency change review rate | Measures retrospective check effectiveness. |
| Deployments unlinked to valid requests | Alerts on out-of-process changes. |
| Rate of deployment privileges reviewed periodically | Measures alignment of privileges with roles. |

Each metric needs a definition, data source, frequency, owner, and escalation threshold. Do not report only overall compliance percentages when specific violations involving critical systems or privileged rights require immediate action.

## 14. Integrated example: payment system change

An enterprise prepares to release a change to its online payment service. The change updates transaction processing rules and connection settings to a payment provider. If flawed, transactions could be declined, duplicated, or recorded with wrong statuses.

### Division of duties

| Step | Illustrative Role | Activity and Evidence |
|---|---|---|
| Proposal | Payment product owner | Creates request stating objective, scope, and target release timing. |
| Impact assessment | Service owner, operations, InfoSec | Assesses impact on transactions, data, connectivity, monitoring, and rollback. |
| Development | Application engineer | Implements changes on a dedicated branch, linking commits to request ID. |
| Review | Peer engineer | Reviews code, configs, error handling, and security requirements. |
| Testing | Independent QA/testing | Runs functional, regression, transaction error, and failure scenario tests. |
| Approval | Service owner/change approver | Reviews evidence, risks, deployment plan, and rollback conditions. |
| Deployment | Release operator | Deploys the exact tested artifact through a controlled pipeline. |
| Verification | Operations and service owner | Monitors transaction metrics, errors, reconciliations, and service health. |
| Closure | Change manager | Verifies records, outcomes, open issues, and confirmation evidence. |

### Conflicts prevented

The developer cannot self-approve their own pull request. Deployment accounts lack rights to modify source code. Approvers cannot alter test results directly. Pipeline logs stream to a monitoring system that release operators cannot delete. The service owner confirms outcomes using metrics and transaction reconciliations.

### If an emergency change is needed

Suppose a defect is found causing incorrect transaction statuses and requiring an immediate fix. The organization activates emergency change: an emergency authority approves minimum scope; the on-call engineer implements; the session is logged; a second person observes or confirms when feasible; retrospective review completes within the prescribed deadline. If a second person is unavailable at deployment time, predefined compensating controls and immediate independent post-review must apply.

Once service stabilizes, the team inspects affected transactions, reconciles data, reviews the change, and defines preventive actions. Marking it emergency does not remove recording or verification requirements.

## 15. Common pitfalls in applying segregation in change

- **Paper segregation while tool rights still conflict:** role matrices do not match actual repository, pipeline, and production permissions.
- **Creators self-approving:** workflows allow requesters or developers to self-confirm high-risk changes.
- **Rubber-stamp peer reviews:** reviewers click approve without examining content, criteria, or evidence.
- **Shared accounts:** inability to tell who executed or approved an action.
- **One person controlling both pipeline and logs:** can alter rules and erase trails.
- **Skipping tests under time pressure:** changes deploy without suitable evidence.
- **Abusing emergency changes:** normal changes get labeled emergency to dodge approvals.
- **Non-independent compensating controls:** implementers self-reviewing their own work or merely adding extra forms.
- **Open-ended exceptions:** conflicting privileges persist after the need ends.
- **Skipping post-deployment review:** out-of-scope changes or unintended impacts go undetected.
- **Checking titles only:** ignoring effective rights, inherited permissions, service accounts, and emergency access.
- **Overlooking small changes:** many minor changes can accumulate into material impact or form control bypasses.

## 16. Application exercise

A five-member technology team operates a customer profile management application using source control and a CI/CD pipeline. Currently, three engineers can write and merge code; two can deploy to production; one administrator can edit pipelines and view logs. During some on-call rotations, developers receive temporary deployment privileges. The process requires change approval, yet does not specify whether the approver can be the creator. Pipeline logs are stored in the same system managed by the pipeline administrator.

**Requirements:**

1. Identify duty and privilege combinations that may conflict.
2. Propose an SoD matrix covering proposal, development, review, testing, approval, deployment, and verification.
3. Specify which permissions must be separated across source control, pipeline, and production.
4. Propose how to handle temporary developer deployment privileges.
5. Design log protection controls so the pipeline administrator cannot alter or erase evidence.
6. Design an emergency change workflow with approval, logging, and retrospective review.
7. Identify evidence and metrics to inspect to verify SoD operates effectively.

**Analysis hints:**

- Change creators must not self-approve their own changes when policy requires independence; designate authorized approvers.
- Anyone able to modify pipelines should not be the sole controller of that pipeline's logs.
- Temporary deployment privileges must be time-bound, environment-restricted, justified, approved, and automatically revoked.
- Store logs in a central or append-only repository with separate admin rights and alerts on logging configuration changes.
- With small teams, use service owner approval, independent post-deployment review, session monitoring, and audit sampling to compensate.
- Inspect real change samples to reconcile identities across tickets, repositories, pipelines, production, and approval records.

## Key takeaways

- Segregation in change divides critical duties and privileges to reduce errors, abuse, and unauthorized changes.
- Consider separation across proposal, approval, development, testing, deployment, verification, and closure.
- The SoD matrix identifies incompatible duties; RACI clarifies accountability but does not replace checking actual privilege conflicts.
- SoD must be enforced in both process and tools such as repositories, CI/CD, IAM, and production environments.
- Standard, normal, and emergency changes may have varying segregation depths; emergency changes still require appropriate approval, logging, and retrospective review.
- Where full separation is infeasible, apply independent, evidenced, time-bound, and approved compensating controls.
- Evidence includes role matrices, tool permissions, change records, source history, deployment logs, and exception records.
- Periodic monitoring detects conflicting rights, out-of-process deployments, and overdue exceptions.

Segregation of duties brings cross-checks and clear accountability to change governance. When designed according to risk, enforced in tooling, and verified through operational evidence, it reduces the risk of flawed or unauthorized changes and helps maintain system security and stability.
