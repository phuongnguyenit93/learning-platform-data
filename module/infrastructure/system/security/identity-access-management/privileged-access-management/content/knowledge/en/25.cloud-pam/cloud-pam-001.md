# Cloud root account

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish a cloud account's root identity from regular administrative accounts and OS-level root privileges inside a virtual machine.
- Inventory all sign-in, recovery, and usage paths for root privileges.
- Design appropriate credential storage, MFA, approval, and emergency access controls.
- Explain the difference between protecting standing root credentials and centrally managing root access on member accounts.
- Identify the evidence required before, during, and after a use of root privilege.

## 1. What Is a Cloud Root Account?

Within the scope of this lesson, a **cloud root account** refers to the very high-privilege root identity attached to a cloud account. Naming conventions and permission models differ across providers. You should not assume every platform has an account named root with identical behavior.

A concrete example is the **AWS account root user**: the initial sign-in identity of an AWS account, which holds very broad permissions within that account. AWS recommends using this identity only for tasks that genuinely require root privileges, rather than for day-to-day work. [AWS documentation on the account root user](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user.html).

In PAM, root privilege must be treated as a critical privileged asset. What needs protection is not only the password, but also the ability to:

- Sign in or obtain credentials with root privileges.
- Recover access when the password or MFA is lost.
- Change who controls the recovery channels.
- Trigger a privileged workflow from a centralized management system.
- Retain access after a session is considered to have ended.

### 1.1. Three Easily Confused Concepts

| Concept | Scope | Example Consequence |
|---|---|---|
| Cloud account root identity | Account-level and service management privileges | Altering account controls or cloud resources |
| Delegated administrative identity | Permissions allowed by policies and scope | Managing a group of services or an environment |
| Root inside a virtual machine OS | Privileges inside that operating system | Modifying files, processes, or VM configuration |

Compromising root inside a virtual machine does not automatically mean compromising the cloud account root. However, if the VM holds cloud credentials or has a powerful workload identity, an attacker can use them to pivot to the cloud management plane.

Conversely, cloud-layer privileges may allow changing infrastructure or components associated with a VM, though the specific impact path depends on the service, policy, and configuration. Do not equate the two privilege layers and end up missing one during inventory.

### 1.2. Root Management Differs from Day-to-Day Admin Accounts

An administrator can perform routine tasks using an individual identity with scoped permissions. The root identity requires a different workflow because its blast radius is broad, its usage frequency is low, and direct accountability is often harder when multiple people share the ability to access it.

Good design reduces the number of tasks that ever touch root privilege. Frequently using root because it is "more convenient" usually reflects missing permission delegation, missing runbooks, or inadequate operational tooling.

## 2. Why Is Root Privilege a Special Risk Point?

### 2.1. The Blast Radius Can Be Very Broad

An account-level privileged credential can affect many services at once. Consequences to evaluate include:

- Escalating permissions for other identities.
- Modifying security controls or log sources.
- Creating new credentials or access paths.
- Disrupting critical resources.
- Affecting billing, data, or recovery capabilities.
- Changing account details and contact channels.

These are categories of consequences to investigate, not a claim that every provider allows root to perform every action. Effective permissions and exceptions must be verified per platform.

### 2.2. Recovery Can Become Another Sign-In Path

Suppose the password is protected in a vault and MFA is held by someone else. If the same person can still read the recovery email, control the phone number, and change who manages the mailbox, separating the password and MFA does not fully mitigate the risk.

The recovery chain must be treated as part of the privileged system:

~~~text
Contact channel administrator
        ↓
Mailbox / phone / verification mechanism
        ↓
Recovery of sign-in capability
        ↓
Cloud account root identity
        ↓
Account-level resources and controls
~~~

The diagram illustrates dependencies that must be assessed. It does not imply that every provider uses the exact same recovery chain.

### 2.3. Shared Identities Reduce Accountability

Logs may show that root privilege was used, without automatically explaining who was approved, who retrieved the credential, and who executed each step.

PAM must correlate the individual identity, the access request, the grant, the session, and the cloud actions. Do not share a single vault account across an entire team and expect cloud logs to reconstruct the individual operator's identity.

## 3. Inventorying Root Access Before Selecting Controls

An inventory should focus on metadata without collecting secret values.

| Information Group | What Needs to Be Known |
|---|---|
| Account identifier | Provider, account ID, environment, and owning unit |
| Role in the organization | Standalone, central management, or member |
| Accountability | Business owner, security owner, and on-call operator |
| Root access model | Whether direct credentials still exist or are centrally managed |
| Credentials | Whether password, access keys, certificates, or other types exist |
| MFA | Factor type, custodian, storage location, and backup plan |
| Recovery | Contact channels, who controls them, and external dependencies |
| Usage | Last used timestamp, purpose, and related evidence |
| Monitoring | Audit source, storage location, alert recipients, and latest test |
| Emergency | Runbook, alternate approval, and target time to access |
| Exceptions | Scope, justification, accountable owner, and remediation deadline |

### 3.1. Recording Clear Statuses

"No information" is different from "verified that no credential exists." Similarly, "root usage not observed" is different from "no ability to sign in as root."

You should distinguish statuses such as:

- Not yet inspected.
- Active credential exists.
- Credential exists but status is unverified.
- Credential removed via a supported mechanism.
- Direct recovery capability exists.
- Recovery can only be enabled via central management.

Status names may vary in real implementations; what matters is never turning missing data into a conclusion of safety.

### 3.2. Legacy, Sandbox, and Acquired Accounts Are All in Scope

A sandbox account may still hold data, connectivity, or a payment method. An account created by a former employee may be tied to a personal email. An account from an acquisition may lack a unified owner or recovery process.

Do not inventory only production accounts. Coverage must span the lifecycle from creation through decommissioning.

## 4. Two Protection Models to Distinguish

### 4.1. Model A: Direct Root Credentials Still Exist

The organization still maintains direct sign-in capability via the platform's native mechanism. In this case, credentials, additional factors, and recovery channels must be protected, while usage is constrained through PAM workflows.

This model may apply when the platform or account type does not yet support another management approach. Do not delete sign-in components arbitrarily just to chase a "no standing root" goal before a verified recovery path exists.

### 4.2. Model B: Centralized Root Access Management for Member Accounts

AWS supports centralizing root access management for member accounts in AWS Organizations. In an appropriately configured model, root credentials of member accounts can be removed and certain privileged tasks can be performed through centralized management. The mechanism to re-enable recovery must also be controlled. [AWS documentation on centralized root access management](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-enable-root-access.html).

The PAM design takeaway here is a shift in control focus: from safeguarding many sets of root credentials to protecting the identities, permissions, and workflows at the centralized management layer.

Do not interpret "member account credentials removed" as "no privileged path remains." The centralized management path, who can modify it, and the ability to re-enable recovery are all privileged assets that must be inventoried.

### 4.3. Do Not Misapply Across Account Types

Before making changes, clearly determine:

1. Is this a standalone account, a management account, or a member account?
2. Does the centralized management mechanism apply to this account type?
3. Are the required tasks supported by that mechanism?
4. If the central management layer fails, what fallback path is permitted?
5. Who can change the feature or management permissions?

A configuration that makes sense for a member account is not automatically appropriate for a management account.

## 5. Protecting Direct Credentials When Still Required

For an AWS root user that still has direct credentials, official documentation recommends protecting the password, MFA, and recovery channels, and avoiding long-term root access keys. It also emphasizes resilience and multi-person approval where appropriate. [Root user best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html).

The items below describe how to implement PAM controls to operationalize those goals, not automatic built-in features of every cloud.

### 5.1. Passwords: Protect Both the Value and the Retrieval Path

Passwords must be sufficiently strong, unique, and stored in an approved secrets store. Equally important are:

- Who is allowed to request access.
- Who is allowed to approve.
- Who can modify vault policies.
- Who can export or restore vault data.
- Which systems depend on that credential to function.
- Whether there is evidence for every retrieval or use.

If a password must be disclosed to an operator, treat it as a controlled disclosure. A checkout timeout in the vault does not make the person who saw the password forget its value. When reuse capability must be terminated, the credential must be rotated or handled per policy and verified on the target system.

Do not record passwords in tickets or session evidence.

### 5.2. MFA: An Authentication Factor Does Not Replace Approval

MFA helps prevent sign-in using only a compromised password. It does not prove the action is authorized by the business, does not restrict target resources, and does not establish who approved the plan.

Where supported by the platform, evaluate phishing-resistant factors and proper protection of the authenticator key. Also examine how factors are registered, replaced, and recovered, because those operations can change who controls the account.

A single person with administrative rights over all MFA factors and all recovery paths can wield more control than a superficial "two people holding two parts" model suggests.

### 5.3. Redundancy Without Creating Uncontrolled Copies

Backup plans need an owner, storage location, access controls, and testing schedule. If multiple devices or backup factors supported by the platform are used, you must know exactly which devices remain valid and who can use them.

Avoid letting backups turn into unrecorded copies sitting in a personal desk drawer. When custodians change, review both backup factors and permissions over recovery channels.

### 5.4. Programmatic Credentials Must Be Evaluated Separately

Console passwords, access keys, and temporary credentials are distinct access paths. Enabling MFA for sign-in does not automatically prove that every API request requires interactive MFA confirmation.

Never place root credentials in pipelines, source code, container images, or application configurations. If an automated workflow is using root privilege, identify the actual actions required and migrate to a scoped workload identity whenever possible.

If historical root access keys exist, inventory dependencies, plan removal, verify revocation, and clean up copies. Do not simply delete the value from the vault and conclude the key is invalidated in the cloud.

## 6. Protecting Email, Phone, and Ownership

Account contact information is not minor administrative metadata. It can participate in receiving alerts, verifying ownership, or performing recovery.

### 6.1. Use Organizationally Managed Ownership

Contact channels must be managed by the organization and maintained across personnel changes. If multiple people need to handle notifications, use individually accountable access rather than sharing a single mailbox password.

The owner record must specify who is responsible for ensuring the channel remains operational. An email address that exists with no one monitoring it does not guarantee response capability.

### 6.2. Audit Channel Modification Permissions

Investigate:

- Who can read incoming email?
- Who can change forwarding rules?
- Who can recover the mailbox?
- Who can grant delegate access to the mailbox?
- Who controls the phone number or related service?
- Who can update account details at the cloud provider?

If the same group can alter all channels and self-approve root usage, re-evaluate separation of duties.

### 6.3. Avoid Circular Dependencies in Emergencies

For example, root credentials are stored in a vault that can only be unlocked via the very cloud account that is locked out. When an incident occurs, the credential exists but cannot be reached.

Map dependencies across the cloud, vault, identity system, email, and authentication devices. The emergency path must remain accessible in the chosen failure scenarios while still protecting secrets and evidence.

Do not solve circular dependencies by emailing a copy of the password to multiple people. Design a controlled and tested fallback path.

## 7. Least Privilege, JIT, and Practical Limits

### 7.1. Routine Work Should Have Separate Delegated Paths

Operations teams need individual or workload identities matched to their tasks. Administrative permissions can be granted temporarily as needed, scoped by environment and action.

A deployment error should not automatically lead to using root. First determine which permission is missing, which policy is denying it, and whether the task genuinely requires root privilege.

### 7.2. A Short Access Window Does Not Make Root Narrow

If someone retrieves the root password for ten minutes, the access window is shorter, but the permissions of that sign-in do not automatically become "modify only one configuration."

You must distinguish:

- **Procedural limits:** only requested and used during a time window.
- **Technical limits:** the target system permits only a specific set of actions or resources.
- **Detection and response:** observation, alerting, and reaction upon deviation.

A workflow with only approval and session recording can still allow the operator to cause damage before being detected. Reduce technical scope wherever the platform supports it.

### 7.3. Centralized Privileged Sessions Have Their Own Scope

In AWS, certain tasks on member accounts can use short-term, task-scoped privileged sessions. Documentation states that calling **sts:AssumeRoot** requires an authorized IAM identity in the management account or a delegated administrator; it is not called with root credentials. This is not a general replacement for arbitrary root tasks. [Perform privileged tasks on member accounts](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user-privileged-task.html).

From a PAM design perspective, approvers still need to know the target account, task type, target object, and constraints. "Short-lived session" does not automatically solve approval, accountability, or outcome verification.

## 8. Do Not Treat Root as Bypassing All Controls

Two extreme statements both easily lead to flawed designs:

- "Root can do everything, so no restrictions exist."
- "We have organization policies, so root is restricted the same way everywhere."

In AWS Organizations, SCPs do not grant permissions; they limit the scope of permissions in member accounts, including the member account's root user, subject to documented exceptions. SCPs do not affect the management account in the same way. [AWS documentation on SCPs](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html).

The design consequence is that you must verify the exact account type and exact mechanism. Do not take test results from a member account and assert that the management account has the same guardrails.

Nor should you expect root privilege to automatically recover everything. Destroyed data without backups, unavailable cryptographic keys, or consequences that already occurred externally may be irreversible even with a root sign-in.

## 9. Runbook for a Root Privilege Use

### Step 1: Justify the Need

The request must specify the action, account, environment, resource, and why normal delegated permissions cannot be used.

If citing "root-only," verify against the provider's documentation and current account type. Do not keep an unchanging task list for years while ignoring newer delegation capabilities.

### Step 2: Choose the Execution Path

Determine whether a task-scoped centralized privileged session can be used or if direct sign-in is required. Choose the path that accomplishes the task with fewer permissions and fewer standing credentials whenever conditions permit.

Do not restore long-term credentials merely because an operator is used to console sign-in.

### Step 3: Approve a Concrete Plan

The plan should specify:

- Target account ID and resources.
- Planned operations.
- Executor and verifier.
- Usage window.
- Stop conditions.
- Impact and rollback plan.
- Evidence to be collected.
- Credentials or access capabilities to be remediated afterward.

Approvers must have appropriate authority and independence. Permissions to modify the approval workflow itself must also be controlled.

### Step 4: Prepare the Environment and Evidence

Use organization-approved devices, access paths, and tools. Verify audit sources, evidence storage, and alert recipients.

If session recording is used, avoid exposing passwords, MFA codes, tokens, or sensitive data. Recording does not guarantee that all API calls or background tasks are observed.

### Step 5: Grant and Use Access

Tie the grant to an individual identity. Reconfirm the target account before acting. Execute strictly within the approved scope and stop if conditions change.

Do not use this access window to perform extra "while I'm here" tasks, even if they seem helpful.

### Step 6: Verify Results and Close Access

Check outcomes on the target system, permission changes, new credentials, and background task status. Close sessions, revoke, or rotate/remediate credentials via the appropriate mechanism.

Expiration of a PAM request does not prove that the cloud session or any generated credentials have been invalidated. You must know actual revocation behavior and handle whatever remains.

### Step 7: Close the Record Only After Sufficient Evidence

The verifier compares actual actions against the plan. If anything remains unclear, keep the record open with an assigned owner and resolution deadline.

## 10. Monitoring and Evidence

### 10.1. Events to Monitor

Monitoring design should cover:

- Root sign-ins and root privilege usage.
- Privileged session issuance from centralized management.
- Creation, modification, or deletion of root credentials.
- Changes to authentication factors and recovery channels.
- Re-enabling recovery capabilities that had been disabled.
- Modifications to policies, approvers, or centralized management permissions.
- Changes to audit sources and log protection settings.
- Privileged actions that do not match an approved request.

AWS provides a pattern for monitoring root activity using CloudTrail combined with centralized event processing and notification. This is an implementation example; configuration and coverage must be verified in the real environment. [AWS pattern for monitoring root user activity](https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/monitor-iam-root-user-activity.html).

### 10.2. Test Both Direct and Centralized Paths

A filter that only recognizes direct root sign-in may not cover centralized privileged session issuance. Use real events in a test environment to confirm identity types, source accounts, target accounts, and how sessions correlate with actions.

Do not assume a single field name or event pattern remains permanently valid across all access paths. Rule definitions must be accompanied by deployment versions and test results.

### 10.3. Minimum Record for a Root Usage Event

| Phase | Evidence to Correlate |
|---|---|
| Request | Requester, justification, account, and scope |
| Approval | Approver, authority, timestamp, and plan version |
| Access grant | Individual identity, access path, duration, and correlation ID |
| Execution | Session, actions, resources, and outcomes |
| Verification | Verifier, final outcome, and deviations |
| Closure | Status of credentials, sessions, and open exceptions |

Audit records do not need to contain secret values. Use identifiers, metadata, and protected evidence references.

### 10.4. Protect Monitoring Paths Against a Single Point of Failure

If the root operator can modify both source data and all copies of evidence, accountability is weakened. Log destination permissions, retention, and alerting must be designed with appropriate independence.

Do not claim logs are "immutable" solely because they were shipped elsewhere. Verify who administers the destination, who can change retention, and what happens if log delivery stops.

## 11. Scenario: Member Account and Centralized Privileged Path

An organization has many member accounts. One account has a misconfigured resource policy that prevents the operations team from fixing it through normal administrative paths.

### 11.1. A Reaction That Easily Expands Privilege

The operations team proposes resetting the root password, sending it to the on-call engineer, and keeping it for future incidents.

This approach can create additional long-term credentials, reopen recovery paths, and weaken accountability. It may also be unnecessary if the task already has an appropriate centralized privileged path.

### 11.2. Appropriate Evaluation Process

1. Confirm the target account is a member account and check which management mechanisms are enabled.
2. Identify the cause of the denial; do not assume every permission error requires root.
3. Check whether the task is within the set supported by the platform via a centralized privileged session.
4. Plan for the exact resource and the consequences of removing the misconfiguration.
5. Approve and issue the session through an authorized individual identity.
6. Perform only the required task, then restore the desired configuration via the appropriate administrative path.
7. Verify access permissions and public exposure of the resource after the change.
8. Reconcile audit logs and close access capabilities as designed.

This is a decision process, not a claim that every policy error can be fixed with the same task. Limits of the specific mechanism and resource must be checked.

### 11.3. If Credentials Must Be Re-enabled

When the task genuinely requires direct sign-in, recovery must be an owned change with approval and a closure plan.

Afterward, verify whether the desired end state is to maintain protected credentials or return to a model without direct credentials. Do not merely close the ticket and leave an uninventoried sign-in path behind.

## 12. Loss of Access and Incident Response

### 12.1. Losing One Authentication Factor

Use the supported and tested backup plan. Record the lost factor, assess potential unauthorized use, and remediate the factor per the runbook.

Do not disable MFA indefinitely due to a single lost device. Nor should you delete all active factors before verifying the replacement path.

### 12.2. Losing the Mailbox or Contact Channel

Verify ownership, recent changes, and the cloud provider's official support process. Responders must go through verified channels; information about account lockouts is an attractive target for social engineering.

A runbook that only says "call support" without naming an accountable owner, contact channel, and verification prerequisites is insufficient for emergency operations.

### 12.3. Suspected Root Credential Compromise

Do not limit response to changing the password. Assess:

- Which path was exposed: password, keys, tokens, MFA, or recovery channel?
- Are there active sessions or other credentials already created?
- Are there new identities, new permissions, or trust changes?
- Were audit, data protection, or account settings altered?
- Which resources and data were affected?
- Were related accounts or systems compromised?

Perform revocation, containment, and recovery according to platform capabilities and the response plan. If residual access cannot yet be ruled out, the report must state that clearly.

### 12.4. Rotating Credentials Does Not Erase Prior Impact

New credentials can block certain subsequent authentications, but do not automatically restore exfiltrated data, remove permissions granted to other identities, or undo completed operations.

Recovery must be based on actual state and evidence, not merely on a password change step succeeding.

## 13. Lifecycle and Handover

### 13.1. At Account Creation

Assign owner, contact channels, root access model, and monitoring from the start. Bootstrap work must have a defined end: complete normal administrative access paths and then close temporary capabilities that are no longer needed.

### 13.2. On Personnel Changes

Review vault permissions, mailbox read or admin rights, device custodians, approval rights, and centralized management permissions.

If a departing person knew a secret, evaluate rotating that secret. If they only lost vault access while still knowing the password and another sign-in path remains, the control is incomplete.

### 13.3. When Changing Account Type or Management Organization

Re-evaluate guardrails, delegated administration, recovery, and auditing. A change in organizational relationship can invalidate old assumptions about centralized management paths.

### 13.4. At Decommissioning

Verify data, retention obligations, billing, and the provider's closure process. Retain required evidence; do not leave credentials for forgotten accounts sitting in a secrets store without an owner.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using root for routine deployments | Expands blast radius of errors and credential leaks | Use task-scoped identities |
| Putting only the password in a vault | Misses MFA, recovery, and vault admin permissions | Inventory all control paths |
| Tying root to a personal email | Loss of ownership when staff depart | Use organizationally managed channels |
| One person controls all factors and approvals | Separation of duties becomes purely nominal | Evaluate effective permissions and recovery paths |
| Placing root keys in pipelines | Powerful credentials are widely copied | Migrate to appropriate workload identities |
| Deleting credentials from vault without revoking in cloud | Old secrets may remain usable | Verify state on the target system |
| Treating checkout expiration as cloud session closure | Residual access may persist | Inspect and handle per session mechanisms |
| Applying member account model to management account | Misses privilege and guardrail differences | Classify account before designing |
| Removing standalone MFA under a "centralize" rationale | May weaken a sign-in path that still exists | Change only across the full supported workflow |
| Alerting only on direct sign-in | Misses other privileged paths | Test every access model |
| Recovering root and leaving it active outside plan | Creates new standing privilege | Define end state and verify |
| Never testing emergency access | Credentials exist but cannot be retrieved in time | Rehearse dependencies and fallback paths |

## 15. Practice

### Exercise 1: Draw the Recovery Graph

An account has its password in a vault, MFA held by the security team, and email in the corporate mail system. The infrastructure team can administer both the vault and the mail system.

Map who controls each component, who can re-grant access, and which paths a single person could take to obtain root privilege. Identify at least two changes that improve separation of duties while still meeting emergency needs.

### Exercise 2: Classify Accounts

You have one standalone account, one organization management account, and ten member accounts.

Create a table showing the desired root access model for each type. Specify the prerequisites that must be verified before removing credentials and the evidence proving that the centralized privileged path works.

### Exercise 3: Analyze Access-Closure Evidence

A report states:

> The request expired in PAM. The user signed out of the vault page. Root access has been closed.

Identify the unproven conclusions. What must be checked regarding cloud sessions, credentials exposed to the user, tokens, and permission changes created during the usage?

### Exercise 4: Rehearse Identity System Outage

Suppose the corporate identity system fails at the same time a task genuinely requiring elevated privilege must be executed.

Identify the approved fallback access path, verifier, evidence collection location, and stop conditions. The plan must not depend on the same failing component without a fallback.

### Exercise 5: Evaluate Alerting

Design one test case for direct access and one for a centralized privileged session. Specify the evidence needed to confirm events reach the destination, correlate to the right account, and receive a human response.

## 16. Key Takeaways

A cloud root account must be managed as a chain of ownership, authentication, recovery, and execution. Protecting the password addresses only one link in that chain.

The PAM goal is to reduce the need to use root privilege, protect every remaining path, grant purposeful access, and verify outcomes until access is closed. Direct-credential and centrally managed models require different controls; both must be attributable to humans and backed by reliable evidence.
