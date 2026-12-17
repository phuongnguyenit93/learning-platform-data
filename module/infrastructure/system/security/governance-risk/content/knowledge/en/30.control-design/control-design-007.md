# Segregation of duties

## Learning objectives

After this lesson, learners can:

- Explain the principle of segregation of duties (SoD) and its role in control design.
- Identify conflicting duties that can create opportunities for fraud, errors, or concealment of unauthorized actions.
- Distinguish segregation of duties from role-based access control, multi-level approval, and independent review.
- Design a conflict-of-duties matrix, provisioning rules, and SoD checking workflows.
- Select compensating controls when full segregation is unfeasible due to scale or operational needs.
- Manage exceptions, emergency privileges, and evidence to sustain control effectiveness.

## 1. What is segregation of duties?

**Segregation of duties (SoD)** is the principle of designing work and access rights so that no single individual holds all critical steps of a transaction or process that could allow them to initiate, approve, execute, and conceal misconduct. Conflicting duties are distributed across different people or roles so that a critical action requires the participation or verification of multiple parties.

In information security risk governance, SoD helps prevent one person from simultaneously creating and self-approving a change, provisioning access and self-certifying its validity, or executing a transaction and altering records to hide it. This principle applies to both business and technical operations such as identity management, change management, infrastructure operations, software development, data processing, and incident response.

For example, in a sensitive data access provisioning workflow, the person requesting access should not simultaneously approve that request. An administrator may execute the grant after receiving valid approval, but logging and checking mechanisms are needed to ensure access is granted strictly within approved scope. When one person can self-request, self-approve, self-provision, and delete logs, the organization struggles to detect or prevent abuse.

SoD is an organizational and access governance control. It reduces the likelihood of a single individual executing misconduct end-to-end, while creating opportunities to catch errors through others' involvement. SoD does not eliminate fraud or collusion entirely; effectiveness also depends on genuine independence, approval quality, logging, monitoring, and exception handling.

## 2. Why is segregation of duties needed?

A process typically consists of multiple activities with varying sensitivity: initiation, verification, approval, execution, recording, reconciliation, and review. If one person controls multiple conflicting steps, they can create an invalid transaction, self-approve, execute, and conceal it without independent inspection.

SoD supports the organization by:

- **Preventing privilege abuse:** reducing a single person's ability to initiate and complete a sensitive action alone.
- **Reducing errors:** creating extra checkpoints to catch mistakes before impact spreads.
- **Increasing accountability:** establishing who requested, approved, executed, and reviewed.
- **Protecting assets and data:** limiting one person's ability to simultaneously alter data, access rights, and related evidence.
- **Supporting detection:** creating audit trails and independent reconciliations across workflow steps.
- **Meeting governance requirements:** supporting internal policies, contractual obligations, regulations, and audit expectations.

SoD is especially critical for activities involving privileged rights, financial transactions, personal data, sensitive data, critical system changes, and processes spanning multiple units.

## 3. Concepts to distinguish

| Concept | Meaning | Relationship to SoD |
|---|---|---|
| Segregation of duties | Dividing conflicting duties across individuals or roles | Core control principle |
| Least privilege | Granting only the minimum permissions needed to do a job | Reduces unnecessary privileges, supporting SoD |
| Role-based access control (RBAC) | Granting permissions via defined roles | Technical mechanism for enforcing permission separation |
| Maker-checker | One person initiates, another checks or approves | A common SoD implementation pattern |
| Dual control | Two people jointly participate in a sensitive action per defined rules | Can serve as an additional control in an SoD workflow |
| Independent review | An independent person checks executed activities or results | Detective or compensating control when full segregation is unfeasible |
| Privileged access management | Managing privileged accounts and entitlements | Restricts, monitors, and controls use of powerful rights |

RBAC does not automatically guarantee SoD. If one person is assigned two conflicting roles simultaneously, the system may still allow them to perform both duties. Conversely, an SoD process can be implemented via staffing assignments, approvals, reconciliations, and monitoring even when the system lacks automated conflict checks.

Maker-checker is usually applied per transaction: requester differs from approver. SoD is broader, examining all duties, permissions, and potential combinations across multiple process steps. Dual control typically requires two people to be concurrently present or jointly confirm exceptionally sensitive actions, such as opening a key safe or restoring encryption keys. Independent review helps detect deviations post-facto, but is not equivalent to preventing one person from executing conflicting steps.

## 4. Identifying conflicting duties

Conflicting duties are activities that, when controlled by the same individual, create opportunities to perpetrate or conceal unauthorized actions, fraud, or material errors. Identification must be grounded in real workflows, system entitlements, and potential consequences.

### 4.1. Duty groups commonly requiring segregation

| Duty group | Typical conflict scenario | Resulting risk |
|---|---|---|
| Requesting and approving | Requester self-approves | Transactions or access lack independent scrutiny |
| Approving and executing | Approver executes changes themselves without verification | Approving wrong scope or executing beyond approved content |
| Executing and reconciling | Transaction executor reconciles results themselves | Errors or anomalous transactions go undetected |
| Managing and using privileges | Provisioner grants or self-approves privileges for themselves | Access abuse and unclear accountability |
| Developing and deploying | Developer pushes source code directly to production | Untested code or unauthorized changes enter operations |
| System administration and log inspection | Administrator can edit or delete logs of their own activities | Privileged actions are hard to trace |
| Vendor creation and payment | Person creating vendor profiles also approves and executes payments | Fictitious vendors or unjustified fund transfers |
| Key management and key usage | One person controls all components needed to access sensitive keys | Abuse or loss of cryptographic key control |
| Backup management and recovery verification | Operator self-confirms backups and restore results | Failed or unrecoverable backups go unnoticed |
| Incident investigation and closure | Person under review decides conclusions and closes incidents involving themselves | Conflict of interest and root-cause concealment |

### 4.2. Analyzing by transaction chain

An effective way to spot conflicts is breaking a process into steps and asking who can perform each step. For instance, a production configuration change process may include:

1. Proposing the change and stating rationale.
2. Assessing impact, risk, and rollback plan.
3. Approving the change.
4. Executing the change.
5. Testing results and confirming service operation.
6. Reconciling logs and closing the request.

If the same person can propose, approve, deploy, and self-confirm, the likelihood of catching erroneous or unauthorized changes drops. The organization must define which steps must be independent, which can share a role, and what evidence proves segregation.

### 4.3. Examining both technical and business entitlements

Conflicts do not appear solely in application UIs. Someone may lack approval rights on screen yet hold direct database write permissions, configuration modification rights, or admin API access to bypass approval steps. Therefore, SoD analysis must examine:

- Permissions within business applications.
- Operating system, database, network, and cloud platform permissions.
- Administrative accounts, service accounts, and shared credentials.
- Ability to alter source code, configurations, approval rules, or logs.
- Access to backup environments and recovery tools.
- Identity administration rights and ability to assign roles to users.

## 5. SoD design principles

### 5.1. Focus on risks and conflicting duties

Not every duty needs to be split across separate people. Prioritize combinations of privileges capable of causing severe consequences or eliminating detection capability. Segregation must be justified by risk scenarios, legal requirements, policies, and process criticality.

### 5.2. Separate creation, approval, and execution

For major transactions or changes, the initiator should differ from the approver; the executor must be restricted to approved scope. Where appropriate, the reconciler or verifier should be independent of the executor.

### 5.3. Never let people control themselves

Individuals holding administrative privileges or performing sensitive actions should not be the sole people inspecting logs, approving exceptions, or attesting control effectiveness for those same actions. If full separation is unfeasible, enforce independent monitoring and tamper-resistant evidence.

### 5.4. Combine segregation of duties with least privilege

SoD governs duty combinations; least privilege bounds the scope of needed permissions. The two principles reinforce each other. A person holding a single overly broad role still poses high risk. Conversely, assigning two separate roles to the same person can defeat SoD.

### 5.5. Design for scale and operational viability

Small units may lack staff to separate every step. In such cases, distinguish critical conflicting duties from combinable duties, apply compensating controls, and document exceptions. Do not design unworkable separation rules that push staff into sharing accounts just to get work done.

### 5.6. Maintain substantive independence

Two different names on paper do not guarantee independent checking. If one manager can direct both executor and approver, or the approver lacks sufficient information and time to review, the control may become a formality. Assess authority, reporting lines, competence, and the reviewer's ability to challenge.

## 6. Conflict-of-duties matrix

An SoD matrix documents duties, permissions, or roles that must not be combined in a single individual. The matrix turns general principles into concrete rules for role design, provisioning, checking, and exception handling.

### 6.1. Simple matrix example

Suppose a production change management process has four duties:

- A: Create change request.
- B: Approve change.
- C: Deploy change.
- D: Verify and close change.

Illustrative conflict matrix:

| Duty combination | Conflict? | Rationale |
|---|---|---|
| A + B | Yes | Proposer must not self-approve their own need |
| B + C | Conditional | Approver should not deploy sensitive changes themselves without independent checking |
| C + D | Yes | Deployer must not be the sole person verifying results and closing the request |
| A + C | Conditional | Proposer and deployer may participate together on minor standard changes, but require independent approval and checking |
| A + D | Yes | Proposer must not self-confirm the final outcome of their request |
| B + D | Conditional | Approver may check overall status, but should not be the sole person verifying quality of a change they approved |

Combinations in the table are examples only. Organizations must define conflicts based on actual permissions, risk levels, change types, and control requirements. A combination can be strictly prohibited, conditionally restricted, or permitted with compensating controls.

### 6.2. Conflict classification rules

Three rule types can be used:

| Type | Meaning | Handling |
|---|---|---|
| Prohibited conflict | Privilege combination creates unacceptable risk or violates mandatory rules | Do not grant simultaneously; must alter assignments or privileges |
| Conditional conflict | May combine in specific cases if supplemental controls are met | Require exception approval, scope limits, and monitoring |
| No material conflict | Combination does not pose critical risk per defined criteria | May grant via standard process; still review when context changes |

Rules must state which roles or permissions conflict, applicability scope, severity, acceptable compensating controls, and who holds exception approval authority.

### 6.3. From duties to system roles and permissions

The matrix must map to role and technical permission catalogs. Processes may use different role names across systems, so map business duties to actual entitlements. For instance, a “Data Manager” role may include access approval rights in the IAM portal; a “Platform Admin” role may allow direct entitlement assignment. Without analyzing underlying privileges, the matrix can miss real conflicts.

## 7. Applying SoD in common processes

### 7.1. Provisioning and revoking access

The process should separate requester, manager confirming business need, data owner approving, and administrator executing the grant. Users must not self-approve their own access. Privileged rights require tighter controls, appropriate durations, and usage monitoring.

Upon revocation, managers or HR confirm role change/offboarding events; IAM systems or admins execute revocation; a monitoring mechanism verifies access is removed across connected systems. Identity admins must not decide on their own that their own accounts are exempt from review.

### 7.2. Software development and deployment

Developers may write and test code in development environments, but promoting changes to production requires control. Depending on risk level, release approvers, deployers, and post-deployment verifiers should be separated.

Deployment pipelines can automatically check approvals, test results, and release signatures. However, control permissions to edit pipelines, deployment secrets, and accounts capable of bypassing checks. Developers should not be able to unilaterally alter control rules and self-deploy code to production.

### 7.3. Infrastructure change management

Change requesters must describe purpose, scope, and rollback plan. Authorized personnel assess impact and approve. Operations teams execute within approved scope; another party or monitoring mechanism confirms results. Emergency changes may use an expedited flow, but still require logging justification, emergency approver, and post-change review.

### 7.4. Backup and recovery

Backup operators may monitor jobs, yet verifying recoverability requires independent checks or documented testing procedures. Privileges to delete backups, alter retention policies, and manage keys should be segregated when risk requires. If one person can delete production data, delete backups, and delete logs, the organization risks losing both data and forensic capability.

### 7.5. Vendors and payments

The person proposing a vendor should not simultaneously create the vendor profile, approve contracts, confirm goods/services receipt, and execute payments. These steps must be split to reduce risks of fictitious vendors, altered payee bank details, or unsubstantiated payouts.

### 7.6. Incident management and investigation

Incident detectors, response coordinators, evidence analysts, and incident closure approvers can be distinct roles. If an incident involves an administrator's account or actions, investigation and evidence review must be assigned to an independent party. Logs must be protected from modification by anyone under investigation.

## 8. SoD implementation process

### Step 1: Define scope and critical processes

Select processes, systems, data, or entitlement groups requiring SoD. Prioritize activities involving high-value transactions, sensitive data, privileged rights, production modification capability, or multi-service impact.

### Step 2: Map duties and permissions

List business steps, roles, executors, application permissions, and technical permissions. Identify who can create, approve, execute, edit data, alter configurations, reconcile, and close records.

### Step 3: Analyze risks and conflicting combinations

For each duty pair or group, examine the ability to initiate, execute, and conceal unauthorized actions. Assess impact, likelihood, mandatory requirements, and detectability. Classify conflicts as prohibited, conditional, or non-material per approved methodology.

### Step 4: Design roles and the SoD matrix

Map duties to roles and system entitlements. Define combinations disallowed for one individual, pre-grant check rules, and exception conditions. Avoid creating too many granular roles that complicate governance or incentivize direct out-of-band grants.

### Step 5: Define compensating controls

Where duties cannot be fully separated, define supplemental measures that reduce risk to acceptable levels. Compensating controls need independence, clear frequency, scope, criteria, and evidence.

### Step 6: Technical and procedural implementation

Configure roles, provisioning rules, approval flows, logs, alerts, and operating procedures. Test valid, conflicting, exception, and emergency-privilege scenarios before go-live.

### Step 7: Review entitlements and test effectiveness

Compare actual entitlements against the SoD matrix, check users holding conflicting combinations, review privileged accounts, and verify compensating controls. Execute periodically and upon role, organizational, system, or vendor changes.

### Step 8: Manage exceptions and improve

Record exceptions, rationale, scope, approver, expiration, and monitoring measures. Re-assess when conditions change. Revoke rights or close exceptions when no longer needed.

## 9. Compensating controls when full segregation is unfeasible

In small organizations or continuous operations, one person may need to cover multiple duties due to staffing limits or rapid-response needs. Do not ignore conflicts simply because assigning someone else is hard. Assess risk and apply appropriate compensating controls.

Examples of compensating controls:

- Independent reviewer checks transactions or changes post-execution.
- Logs are forwarded to a storage system the executor cannot edit or delete.
- Privileged rights are activated briefly via just-in-time provisioning.
- Privileged sessions are video-recorded or command-logged and supervised.
- Transactions exceeding thresholds are automatically reported to an independent manager.
- Data reconciliation against independent sources or third-party confirmations.
- Dual confirmation required for high-consequence actions.

A compensating control adds value only when it genuinely reduces the conflict's risk. For example, if the executor generates a report and reviews it themselves, signing off creates no independence. If logs can be deleted by the same administrator, storing logs on the same system is unlikely to be a strong enough compensating control.

### 9.1. Criteria for evaluating compensating controls

| Criterion | Question to answer |
|---|---|
| Independence | Is the checker independent of the executor and empowered to challenge? |
| Scope | Does the control cover all conflicting transactions or actions? |
| Frequency | Are checks timely enough to limit impact rather than detecting long after? |
| Information quality | Does the checker have complete, accurate data free from executor manipulation? |
| Competence | Does the checker have enough knowledge to spot deviations? |
| Exception handling | How are deviations investigated, remediated, and escalated? |
| Evidence | Can execution and outcomes of the control be proven? |

If a compensating control fails to meet key criteria, reduce privilege scope, redesign the process, or escalate residual risk to authorized leadership. Do not let long-running exceptions become the default solution.

## 10. Managing SoD exceptions and emergency privileges

### 10.1. SoD exceptions

An SoD exception occurs when an individual is permitted to hold or use a conflicting duty combination within defined scope and timeframe. Exceptions may be needed during transitions, technical support, incident handling, or staffing shortages. An exception is not automatically valid merely because a manager knows about it.

Exception records should state:

- User, roles, systems, and conflicting entitlement combination.
- Business rationale and duration needed.
- Specific risk and potential consequences.
- Compensating controls, monitor, and review frequency.
- Authorized approver.
- Start date, expiration date, and revocation conditions.
- Tracking evidence and review outcomes.

Exceptions must be time-bound and reviewed prior to expiration. Renewals require fresh justification and re-approval. Once the need ends, access must be revoked promptly per procedure.

### 10.2. Emergency privileges (break-glass access)

Emergency privileges allow someone special permissions during situations requiring service restoration or preventing severe impact. These rights must be specially designed, tightly scoped, and reviewed post-use.

Reference controls include:

- Activate only when defined emergency conditions are met.
- Require pre-approval if time and situation allow; otherwise record rationale and obtain post-event approval per emergency procedures.
- Grant for the shortest necessary duration and expire automatically where possible.
- Log comprehensively and protect logs from the emergency-privilege user.
- Alert an independent point of contact and review immediately after use.
- Revoke access, rotate credentials if needed, and retain post-review outcomes.

Emergency access must not become a routine bypass around SoD workflows. Unusual usage frequency must be investigated and may indicate flaws in standard procedures or operational capacity.

## 11. Automating SoD checks

In organizations with many users, roles, and systems, manual conflict checking can be slow and miss entitlement combinations. Identity or access governance tools can support SoD checking at provisioning and during periodic reviews.

Capabilities may include:

- Checking conflicts before assigning new roles or permissions.
- Detecting users currently holding conflicting combinations.
- Assessing impact during role changes or job transfers.
- Alerting when conflicting rights emerge via group changes or privilege inheritance.
- Managing exceptions, expiration dates, and approvers.
- Generating reports and evidence for review activities.

Automation is reliable only when the conflict matrix is current, entitlement catalogs reflect real systems, and user data is accurate. If the matrix is wrong or role mappings are incomplete, tools can trigger false positives or miss real conflicts. Test rules, review exceptions, and inspect actual entitlements in underlying systems.

### 11.1. Pre-grant checks and post-grant reviews

Preventive checks before granting block conflicting combinations as requests are submitted. Detective reviews after granting find conflicts arising from organizational changes, direct assignments, service accounts, or out-of-band configurations.

Both mechanisms must work together. Pre-grant checks alone miss permissions granted directly in unintegrated systems; periodic reviews alone allow conflicts to linger too long before detection.

## 12. Testing SoD effectiveness and evidence

To evaluate SoD, examine both design and operation.

**Design testing** checks whether the matrix identifies true conflicting duties, rules cover actual entitlements, approvers are independent, and exceptions are bounded.

**Operating effectiveness testing** checks whether the organization actually prevents conflicting combinations, completes access reviews on time, handles exceptions, and revokes unneeded rights.

Evidence may include:

- Process diagrams and approved conflict-of-duties matrix.
- Catalogs of roles, application permissions, platform privileges, and user mappings.
- Pre-grant conflict check results.
- Records of requests, approvals, executions, and transaction verifications.
- Periodic access review reports and deviation-handling evidence.
- Exception records, approvals, compensating controls, and expiration dates.
- Privileged and emergency access usage logs.
- Revocation evidence upon role change or offboarding.
- Testing and independent review results.

When sampling, include sensitive privileges, privileged accounts, multi-role users, active exceptions, and in-period changes. A report showing zero conflicts does not prove SoD effectiveness if entitlement data is incomplete or the matrix omits systems.

## 13. Metrics for monitoring SoD

Metrics help track compliance and separation quality. Reference indicators include:

| Metric | Meaning | Notes |
|---|---|---|
| Number of users holding conflicting combinations | Scale of existing conflicts | Categorize by severity and system; do not inspect totals alone |
| Percentage of access requests blocked due to conflicts | Pre-grant detection effectiveness | Monitor false positives and out-of-band requests as well |
| Percentage of access reviews completed on schedule | Periodic review discipline | Inspect quality and post-review actions |
| Number of overdue SoD exceptions | Unclosed or unrenewed exceptions | Assign accountable owners and remediation dates |
| Mean time to remediate conflicts | Speed of eliminating or reducing risk | Analyze separately by severity |
| Break-glass privilege usage count | Frequency of emergency access usage | Unusual spikes may indicate broken standard workflows |
| Percentage of rights revoked on time | Effectiveness upon role transfer or offboarding | Reconcile against actual systems and secondary accounts |
| Number of repeat SoD audit findings | Root-cause remediation effectiveness | Analyze by unit, process, and control owner |

Metrics need definitions, data sources, measurement cycles, owners, and action thresholds. Do not set a zero-exception target if valid operational emergencies exist; what matters is that exceptions are properly approved, bounded, and monitored.

## 14. Practical example: segregation of duties in access governance

An organization manages a centralized customer data warehouse. Business teams can request read or export rights; the platform team administers systems; information security monitors access. The organization notices some admins can both assign roles and approve their own access requests.

**Risk:** administrators can self-grant broad permissions, access data beyond business need, and delete or alter access evidence if log admin rights also fall within their scope.

**Proposed SoD design:**

1. Users or unit managers submit access requests stating purpose, data scope, and duration.
2. Data owners evaluate business need and approve or deny.
3. IAM administrators provision access according to approved roles.
4. Systems log provisioning and access activities to an independently protected log store.
5. Information security or an independent monitoring function reviews privileged entitlements and anomalous alerts.
6. Data owners periodically review user access within their managed scope.

**Combinations to prevent:** one person both requesting and approving their own access; admins both provisioning rights and editing/deleting independent logs; users both accessing data and self-confirming ongoing need.

**Exceptions:** when emergency access is needed to restore service, access is activated time-bound, alerts go to an independent contact, and actions undergo post-event review immediately afterward.

**Evidence:** access requests, data owner approvals, provisioning logs, usage logs, review reports, and exception records. The organization must check both platform admin rights and direct data warehouse permissions to ensure no out-of-process grant paths exist.

## 15. Common mistakes

- **Separating titles without separating permissions:** two people hold different titles yet both can execute and approve the same action.
- **Checking only inside applications:** overlooking database, OS, cloud, service account, and underlying admin permissions.
- **Treating maker-checker as sufficient for all processes:** neglecting rights to edit data, logs, reconciliations, and record closure.
- **Letting someone check themselves:** executors generating their own reports or self-approving review outcomes.
- **Using shared accounts:** obscuring who performed each step and weakening individual accountability.
- **Outdated SoD matrix:** failing to update when processes, systems, roles, or entitlements change.
- **Open-ended exceptions:** conflicting rights persisting indefinitely without re-review.
- **Paper compensating controls:** signatures or reports lacking independence, scope, and evidence.
- **Checking only before provisioning:** missing direct assignments, inherited rights, or out-of-band changes.
- **Automating a flawed matrix:** tools miss conflicts because role and entitlement catalogs are incomplete.
- **Failing to post-audit emergency access:** break-glass rights used yet never revoked or reviewed afterward.
- **Ignoring recurring root causes:** conflicts keep arising due to flawed role or workflow design.

## 16. Self-check exercise

**Scenario:** A company lets its development team manage source code and create releases. Operations holds rights to deploy to production. However, several developers also hold emergency deployment rights for after-hours bug fixes. Deployment logs are stored on the same platform where developers hold admin rights. Release approvals occur through a separate channel.

Complete the following tasks:

1. Identify the duties across development, approval, deployment, and verification.
2. Point out privilege combinations that create conflicts and explain the risks.
3. Propose an SoD matrix for developers, approvers, and operations.
4. Propose compensating controls for after-hours emergency deployment privileges.
5. Specify how to protect logs so deployers cannot alter or delete evidence.
6. List evidence and metrics needed to review SoD effectiveness.

A sound approach should separate development, approval, and deployment rights; bound emergency rights by time and condition; record activator, rationale, and deployment content; forward logs to independent storage; and require post-event review by someone uninvolved in the deployment. If emergency privileges cannot be eliminated entirely, exceptions require an approver, compensating controls, and a review date.

## Conclusion

Segregation of duties is the principle of dividing conflicting duties so no single individual can unilaterally execute and conceal sensitive actions. Organizations must analyze workflows and real entitlements, build a conflict matrix, combine least privilege with independent checks, and manage exceptions and emergency access with strict time limits. SoD effectiveness must be verified via entitlement data, approval records, logs, and review evidence. When properly designed and maintained, SoD reduces privilege abuse opportunities, strengthens deviation detection, and reinforces accountability in risk governance.
