# Privileged Account Restrictions: Recovery Limits for Privileged Accounts

Recovering the account of a user with administrative privileges does more than let them sign back in. If that flow simultaneously restores the ability to create administrators, change MFA policies, or issue infrastructure access keys, a single mistaken recovery decision can impact the entire organization.

**Privileged account restrictions** are limits applied to recovering accounts capable of performing privileged actions. Policy must govern both the evidence verifying the requester, the privileges granted during recovery, and the conditions required to resume administrative rights.

This lesson belongs to the **Recovery Policy** topic, within designing secure recovery flows upon loss of a password, MFA, passkey, or authentication device. The focus is preserving the boundary between **regaining authentication capability** and **being authorized to exercise privileges**, while maintaining a path to keep operations running when a legitimate administrator encounters an issue.

## 1. Identifying Privileged Accounts by Actual Capability

Do not merely check whether a role name contains the word `admin`. An account can be highly sensitive because it controls authorization paths, recovery mechanisms, or secrets upon which other accounts depend.

| Account Capability | Why Recovery Needs Dedicated Restrictions? |
| --- | --- |
| System-wide or multi-tenant administration | Mis-granted privileges can affect many organizations |
| Owner of an organization or workspace | Can transfer ownership, invite admins, or alter trust settings |
| Identity and authorization management | Can alter permissions, reset MFA, or assist recovery for others |
| Managing keys, secrets, and integration tokens | Can create access paths surviving after sessions are revoked |
| Altering auth policies or identity federation | Can weaken sign-in requirements for many users |
| Exporting sensitive data, editing deployment configs, or approving critical tasks | Impact can extend far beyond an individual profile |
| Approving privileged recovery | Can become a pivot point to take over other accounts |
| Planned organizational emergency access | Designed for incident handling, so its usage and recovery paths need separate protection |

Privileges may come from direct roles, groups, inherited permissions, delegation, or the ability to activate a role on demand. Therefore, classification must evaluate **effective permissions and escalation capability**, not only roles currently toggled active in the UI.

Policy scope must also be defined: an account may be a regular user in organization A yet an owner of organization B. A tenant-level restriction must not be inadvertently bypassed when a user switches workspaces.

### 1.1. Human Accounts and Machine Identities Have Different Workflows

An administrator losing their phone is a human authentication factor problem. Losing a workload's key is a machine identity and secret lifecycle management problem.

A high-privilege machine identity must not have a “forgot password” path allowing anyone receiving a contact email to replace its keys. Key rotation or revocation workflows must rely on established managing principals, workload permissions, and organizational change policy.

In this lesson, the main flow targets human accounts. Machine identities managed by those accounts must still be examined during impact assessment and post-incident remediation.

## 2. Why Privileged Account Recovery Has a Different Impact

For ordinary users, account takeover may expose that user's own data. For an administrator, an adversary can use the initial account to escalate access and dismantle recovery mechanisms across the entire organization.

A possible sequence:

1. Adversary gains control of the administrator's email or contact phone number.
2. Recovery flow allows setting a new password or replacing MFA via that channel.
3. Backend opens a session with full owner privileges immediately post-recovery.
4. Adversary creates new administrators, mints API tokens, or modifies identity federation.
5. Account owner regains their email, yet the adversary's newly created access paths persist.

The danger is not merely resetting one secret. It is converting recovery evidence into administrative capability without a corresponding authorization decision.

| Threat | Restriction to Consider |
| --- | --- |
| Email or phone number compromise | Do not use code receipt alone as sole basis for all admin privileges |
| Impersonating an admin to persuade support | Enforce defined verification workflows and approval authority |
| Hijacking a browser session | Require fresh, appropriate evidence for security operations; do not rely solely on being logged in |
| Abuse of recovery approval authority | Separate roles, bind approvals, and log actors |
| Creating persistent access post-recovery | Gate token creation, admin addition, and trusted-channel edits |
| Flooding requests to lock out real admins | Do not let unverified public requests cause high-impact lockouts |

Recovery protection and availability protection must be designed together. A mechanism that always locks every admin simply because someone entered a valid email can become a disruption tool.

## 3. Separating Three Decisions in Policy

A clear workflow should distinguish:

1. **Verifying account recovery eligibility:** what evidence connects the requester to the target account?
2. **Restoring authentication factors:** which factors are they permitted to reset or enroll?
3. **Restoring privilege usage:** which administrative actions may they perform, and when?

The three decisions may be related, yet they are not identical. Entering a valid recovery code does not prove the organization still authorizes that person as an administrator.

For example, someone whose role was revoked due to a job transfer may still retain rights to recover their personal account. That recovery must not resurrect the old role.

### 3.1. Account Recovery Is Not Restoring an Old Permission Snapshot

Pre-incident role snapshots are useful for investigation, not an absolute source of authorization post-recovery.

When considering re-enabling privileges, the system must check:

- Whether the account still belongs to the organization.
- Which permissions were revoked or expired.
- Current roles, groups, and delegation conditions.
- The scope approved within the recovery transaction itself.
- Active restrictions imposed due to incidents or organizational policy.

Do not re-add permissions merely because they appear in history. Also do not automatically unlock all privileges newly granted while recovery was pending without re-evaluating the decision.

### 3.2. Do Not Treat Every Factor Change as High-Risk Recovery

An administrator who still holds a usable registered strong factor can use normal credential management workflows with appropriate re-authentication. That differs from losing all factors and retaining only a contact channel.

Policy must classify situations based on actual evidence. Do not lower requirements just because the user selects a label like “changed phone,” nor necessarily impose an emergency workflow on every valid passkey addition.

## 4. Setting Staged Restrictions

The table below is a design example for a hypothetical service. Concrete conditions must be selected according to the service's threat model, assets, and governance structure.

| Stage | Privileges That May Be Granted | Typical Restrictions |
| --- | --- | --- |
| Request just received | Transaction ID and general instructions | No factor replacement yet; do not auto-lock the entire account |
| Collecting evidence | Continue transaction within narrow scope | Cannot read admin data or call privileged APIs |
| Eligible to replace factors | Reset only permitted factors | Cannot auto-transfer ownership, add admins, or alter org policy |
| Can sign in under recovery restriction | Access designated functions | Block privileges until restoration conditions are met |
| Approved for privilege restoration | Use still-valid, accepted privileges | Do not restore revoked roles; require appropriate auth context |
| Handled via emergency path | Temporary rights for a specific task | Scope, duration, and accountable owner defined separately |

Not every system needs to open a session at intermediate stages. One valid option is granting only factor-replacement capability, then requiring a fresh sign-in per policy.

If an intermediate session exists, do not grant read access to sensitive data by default. Read-only access can still leak secrets, backups, or organizational data.

### 4.1. Actions That Should Be Explicitly Listed in the Restricted Set

Depending on the product, the list may include:

- Adding, removing, or elevating administrators.
- Transferring organization ownership.
- Editing groups capable of granting privileges or approving recovery.
- Changing MFA, sign-in, or identity federation policies.
- Changing recovery channels or configuring emergency access.
- Resetting authentication factors for other users.
- Creating API tokens, access keys, or high-privilege integration credentials.
- Exporting data, downloading backups, or reading secrets.
- Deleting critical resources or disabling auditing mechanisms.

Indirect paths must also be covered. Blocking an “add admin” button is insufficient if the account can still edit membership of a group that automatically grants the admin role.

## 5. Selecting Evidence and Alternatives for Privileged Accounts

Evidence strength must match the granted outcome. A channel used for notifications is not necessarily sufficient to restore administrative privileges.

| Evidence or Context | Potential Value | Limits to Specify Explicitly |
| --- | --- | --- |
| Usable pre-registered strong factor | Proves control of the account's factor | Must check freshness, purpose, and revocation status |
| Pre-issued backup codes | Provides an alternative when primary factors are lost | Quality depends on generation, storage, verification, and designed scope |
| Open admin session | Indicates an existing access context | Session may be stolen; not sufficient alone to replace factors |
| Email or SMS | Proves receipt of challenge on that channel | Channel may be compromised; multiple challenges on the same channel do not become multiple independent anchors |
| Approval by authorized organizational member | Confirms an organizational decision per workflow | Does not replace all evidence regarding the requester |
| Identity verification record | Can assist matching within a designed workflow | Must have basis linking identity to account and organization |
| Familiar IP, location, or device | Supplements risk context | Does not manufacture admin rights when mandatory evidence is missing |

For example, if a service requires an owner recovery option registered independently of email, receiving two consecutive codes via email fails that requirement.

Do not impose a fixed evidence count across every product either. What matters is a condition set that genuinely resists the modeled adversary and carries explicit privilege bounds.

### 5.1. A New Factor Does Not Prove Ownership of the Old Account

A requester can generate a new passkey and prove they can use that key. That outcome does not prove they have authority to bind the key to the target admin account.

Similarly, verifying a newly entered email only proves control of the new email. It establishes no relationship to the account needing recovery.

Enrollment authority must come from a sufficiently grounded transaction. Never use the new factor as the sole basis to legitimize the very decision to enroll it.

### 5.2. When No Eligible Option Remains

If an administrator loses every accepted factor, the system may transition only to a pre-designed alternative path with proper authority.

That path may be an organizational governance workflow or vetting against pre-established contacts. Public website info, matching domain emails, or claiming “I am the director” must not be treated as sufficient conditions.

If no basis satisfies policy, the outcome may be inability to recover yet. Urgency does not upgrade evidence quality.

## 6. Independent Approval and Separation of Duties

For certain privileges, policy may require another person's approval before re-enabling rights. The number and type of approvers are risk-driven choices; no single number fits every organization.

The goal is preventing one person or one compromise from controlling the entire chain:

```text
recovery request
    -> verify evidence
    -> authorize factor replacement
    -> approve privilege restoration
    -> perform high-impact change
```

One person submitting a request and approving it themselves creates no independent control. Two accounts controlled by the same person also do not create two distinct approvers.

### 6.1. Conditions for Approvers

Policy should answer:

- Was the approver pre-authorized by the organization for this decision type?
- Are they using an account and authentication factor meeting requirements?
- Is their own account currently in recovery or part of the same suspected incident?
- Do they hold authority over the exact tenant and scope requiring approval?
- Did their approval authority change after they rendered a decision?
- Does the approval conflict with requester-approver separation rules?

Do not let a restricted recovery session add someone to the approvers group and then use that person to unlock its own privileges.

Also check cycles: A can recover B, B can recover A, and both rely solely on evidence newly minted from the same incident. More steps do not fix the lack of an independent trust anchor.

### 6.2. Approvals Must Bind to Concrete Content

A generic sign-off like “okay to help user” easily gets used beyond scope. Approval records should bind to:

| Component | Purpose |
| --- | --- |
| Immutable identifier of target account | Avoid confusion with display names or lookalike emails |
| Organization or tenant | Prevent cross-scope reuse of approvals |
| Recovery transaction and decision version | Prevent reuse for a modified request |
| Reviewed operation and privilege set | Distinguish MFA replacement from restoring owner rights |
| Approver, timestamp, and authority basis | Explain who made the decision |
| Expiration and invalidation conditions | Reject stale or no-longer-valid approvals |

If the requester switches goals from “replace passkey” to “transfer ownership,” the new content requires evaluation and approval.

Approval is one component of authorization. It does not make expired or wrong-account evidence valid.

## 7. Enforcing Restrictions on the Backend and at Access Decision Points

Hiding admin buttons changes only the UI. Restrictions must hold at APIs and action-executing components.

A model can separate:

- **Recovery transaction state:** pending, evidence sufficient, expired, or completed.
- **Account restrictions:** which privileges remain withheld after a verified recovery decision.
- **Session context:** how the session was issued, most recent authentication time, and scope.
- **Current organizational permissions:** active roles and delegations.

These states must not be collapsed into a single `authenticated = true` flag.

### 7.1. Example Privileged Action Check

```text
authorizePrivilegedAction(subject, tenantId, action):
    account = loadCurrentAccountSecurityState(subject.accountId)
    session = validateCurrentSession(subject.sessionId)
    permissions = resolveCurrentPermissions(account.id, tenantId)

    require session is active and not revoked
    require session is valid for this tenant and action

    if action is privileged:
        require recoveryRestrictionsAllow(account, session, tenantId, action)
        require authenticationContextMeetsPolicy(session, action)
        require currentOrganizationApprovalIsValidIfRequired(account, action)

    require permissions allow action
    return ALLOW
```

This is pseudocode for decision boundaries. Service architecture and enforcement mechanisms depend on the actual system.

Crucially, a role still sitting in the database does not bypass recovery restrictions. Likewise, a new session authenticated via the newly recovered factor does not automatically clear the pending privilege-restoration state.

### 7.2. Restrictions Must Cover Indirect Execution Paths

Commonly missed points include:

- APIs different from the one called by the admin UI.
- CLI tools, mobile apps, or internal admin endpoints.
- Batch requests and queued background jobs.
- User impersonation or action-delegation features.
- Token-minting paths usable against another service.
- Services relying on cached roles or roles embedded in old tokens.

A privileged job could be enqueued before restrictions took effect yet execute afterward. Architecture must decide when to re-check and how to block unexecuted jobs per policy.

For high-impact actions, permission checking and change execution must be tightly coupled. Avoid gaps where privileges were revoked yet a stale authorization decision completes the change.

### 7.3. Do Not Auto-Escalate Privileges Simply Because Time Elapsed

Transaction expiration, waiting periods, and restriction durations are distinct concepts.

- An expired transaction may require restarting or closing the request.
- A waiting period can aid detection and response.
- Privileged restrictions must only be lifted when removal conditions are satisfied.

Do not design “wait long enough to become owner again” when evidence or approvals remain lacking. At the same time, provide clear handling so legitimate users know why they are restricted and what to do next.

Lifting restrictions must be an authorized change, checking current conditions and leaving an audit trail. Never let an old session bypass this change because it still carries the pre-incident role.

## 8. Restoring Privileges Based on Current State

Before permitting administrative rights again, re-evaluate both transaction and account. Conditions may have changed during the wait.

```mermaid
flowchart TD
    A["Recovery request"] --> B["Verify evidence per privileged policy"]
    B --> C{"Eligible to replace factor?"}
    C -- "No" --> D["Supplement accepted option or terminate"]
    C -- "Yes" --> E["Recover factor within narrow scope"]
    E --> F["Evaluate privilege-restoration conditions"]
    F --> G{"Sufficient approvals and current rights?"}
    G -- "Not yet" --> H["Keep restrictions, privileges withheld"]
    G -- "Sufficient" --> I["Lift exact scope restrictions and require matching access context"]
    I --> J["Monitor and complete post-recovery actions"]
```

There is no automatic branch from “new factor enrolled” to “full administrative privileges.”

### 8.1. Re-Check Upon Concurrent Changes

For example, while an owner is in recovery:

- The organization revoked that person's owner role.
- Membership of the approvers group changed.
- The approver's account was discovered compromised.
- A policy requiring different evidence was published.
- A new incident caused related tokens or factors to be revoked.

The transaction must be re-evaluated against relevant changes. Checking only that the expiration time has not passed is insufficient.

Security state versions, decision versions, and transaction bindings are ways to detect changes. They must come with clear handling rules, not merely be stored for show.

### 8.2. Prevent Reuse of Restoration Grants

Grants permitting factor replacement or lifting a restriction should have appropriate scope, duration, and consumption mechanisms.

The backend must prevent two competing requests from reusing one single-use grant to enroll multiple factors or restore different privilege sets. Checking, consuming the grant, and updating state must be synchronized or performed within an appropriate transaction.

Legitimate retries must produce consistent results. If a subsequent step fails, the system must know what completed so it neither reports premature success nor repeats a sensitive change.

## 9. Handling Sessions and Existing Access Paths

Regaining the account does not automatically terminate every privilege an adversary created. Privileged policy must include reviewing related sessions and access capabilities.

| Component | Question to Answer |
| --- | --- |
| Browser sessions and trusted devices | Keep, require re-auth, or revoke? When does the decision take effect? |
| Refresh tokens | Can they keep minting new tokens post-recovery? |
| Access tokens | Do verifiers recognize restrictions or revocations before token expiry? |
| Passkeys and MFA | Which factors remain valid, which were lost, or which were added without authorization? |
| Recovery tokens and backup codes | Which grants were consumed, remain pending, or must be invalidated? |
| API tokens and integration keys | Could the adversary have created access paths independent of login sessions? |
| Admins, groups, and delegations | Were unauthorized edits made to retain persistence? |
| Identity federation and recovery channels | Were any trust anchors replaced? |

Not every lost-device event requires revoking everything. However, when compromise indicators exist, changing the password alone is usually insufficient to remediate adversary-created changes.

### 9.1. Revocation Must Reach Enforcement Points

If a service checks only signatures and roles inside an access token, setting a restriction flag in the account service may not stop that service from accepting old tokens.

Architecture may require online state checks, permission versions, revocation lists, or other suitable mechanisms. If a window remains where old tokens stay accepted, explicitly bound that window in policy and incident response decisions.

Do not report “all access revoked” when in practice only issuing new refresh tokens was blocked.

### 9.2. Restricting a Human Account Does Not Automatically Revoke Machine Identities

An API token created by an admin may run under a separate identity. Restricting the creator's session may not invalidate that token.

Track who created each key, key scope, and linked resources for investigation. Rotating or revoking workload secrets must coordinate with authorized owners and corresponding operational plans.

During compromise response, also check where secrets were injected, such as deployment systems or config stores. Never assume deleting a token in the UI removes all related secrets.

## 10. Maintaining Operations and Emergency Access

An organization with a single owner and no backup plan easily deadlocks when that person loses their device. The best solution is prepared pre-incident: backup administrators and proper recovery anchors.

Design options include:

- Designated backup administrators with defined responsibilities and scope.
- Enrolling backup factors or codes stored separately and securely.
- Defining who holds authority when the primary privilege holder loses access.
- Designing emergency access with monitoring and concrete scope.
- Periodically testing backup usability per operational procedures.
- Updating plans when administrators change roles or leave the organization.

Do not create numerous unmanaged admin accounts just to increase backup count. Every extra account is another surface to protect.

### 10.1. Emergency Access Is Not a Shortcut for the Recovery Requester

**Break-glass access** is an emergency path prepared for unusual situations. It requires separate delegation grounding rather than treating someone claiming to be the owner as authorized to use it.

One design grants temporary rights to an organization-designated responder via their own credentials. Those rights serve a bounded task and do not by default transfer ownership to the person in recovery.

| Property | Design Decision Required |
| --- | --- |
| Activation trigger | Which situations justify using the emergency path? |
| Authorized principal | Who is delegated and how are they verified? |
| Scope | Which resources and actions are permitted? |
| Duration | When do rights expire and where is validity checked? |
| Restrictions | May new admins, tokens, or recovery channels be created? |
| Monitoring | Who receives alerts and tracks actions? |
| Closure | How are rights revoked, changes reviewed, and secrets rotated? |

Do not send shared admin passwords through an ad-hoc support channel. If pre-stored emergency access credentials exist, govern storage, retrieval, usage, and rotation under dedicated procedures.

### 10.2. Separating Service Recovery from Ownership Recovery

A service may need immediate operational intervention while account ownership verification is still unfinished. Those two goals do not have to be resolved by the same decision.

Temporary privileges may mitigate an incident without permitting identity-policy changes, long-lived credential creation, or ownership transfer.

Time pressure does not make weak evidence stronger. If an organization accepts exceptional risk in a situation, that requires a decision by the right principal with explicit scope and audit trail rather than a policy-bypass button.

## 11. Example: Owner Loses Phone Containing Authentication Factors

Suppose Lan is the owner of a workspace. The hypothetical service policy distinguishes replacing factors from reusing owner rights.

Lan has registered a backup recovery method. The workspace also has an authorized approver for privileged recovery. Both were set up before the incident occurred.

### 11.1. Valid Recovery Path

1. Lan reports device loss and initiates a factor-replacement transaction.
2. System identifies the account holds owner rights and applies the corresponding policy.
3. Lan satisfies the defined backup recovery evidence set.
4. Backend permits enrolling a new factor within a scoped transaction.
5. Lan proves usability of the new factor; this action does not clear owner restrictions.
6. The approver uses an account and auth context meeting policy to review the transaction.
7. Backend checks Lan's current permissions, approver authority, evidence validity, and decision scope.
8. If eligible, the system allows reusing still-valid owner privileges through an appropriate access context.
9. System handles old sessions and factors per incident decision, sends notifications, and logs the outcome.

The number of approvers in this example merely illustrates the mechanism. A service may need a different workflow depending on risk level and governance structure.

### 11.2. Adversary Controls Only Lan's Email

The adversary receives a code sent to email, yet lacks the backup recovery anchor policy requires. They lack privilege to replace factors.

If a support path waives that anchor simply because email verified successfully, adversaries will target support. Hence, all channels must enforce the same authorization boundary for the same outcome.

Even if another policy accepts email for narrow access, that privilege still does not suffice to invoke administrative APIs.

### 11.3. Lan's Owner Role Was Revoked While Transaction Was Open

Lan can complete account factor recovery if corresponding conditions remain met. However, the system must not restore owner privileges revoked by the organization.

The permission snapshot from transaction start must not override newer authorization decisions. Prior approvals must also be re-evaluated if that change affects approved content.

### 11.4. No Approver Remains Reachable

The system must not fall back to letting Lan self-approve. It must use pre-designed backup or emergency paths, if any exist.

If no option satisfies policy, the transaction may stay restricted or remain unable to complete yet. This reflects a gap in the organization's contingency planning, not a reason to invent a weak fallback mid-incident.

## 12. Logging, Notifications, and Operational Specification

A privileged recovery decision must be explainable: who requested, what evidence was verified, who approved, which privileges were granted, and which remain blocked.

Useful logs may include:

- Account, tenant, and transaction identifiers.
- Privilege classification and applied policy version.
- Evidence type, verification timestamp, and outcome, excluding secrets.
- Restrictions placed or lifted, scope, and decision basis.
- Approvers, authority at decision time, and approved content.
- Factors added, replaced, or revoked.
- Sessions, tokens, group rights, and trust settings processed.
- Notification delivery and remaining pending steps.
- Every use of emergency paths and post-expiry outcomes.

Do not log passwords, OTPs, raw recovery tokens, or backup code secrets. Access to logs and vetting records must also be controlled.

Notifications should reach appropriate pre-trusted principals and channels, avoiding notifying only the suspected compromised channel. Content must distinguish “factor replaced” from “administrative privileges restored.”

### 12.1. Scenarios That Must Be Specified

| Scenario | Policy Behavior to Specify |
| --- | --- |
| Account holds indirect rights via group | Still apply restrictions based on effective permissions |
| Unverified public request | Do not auto-delete factors or lock all legitimate sessions |
| Recovery session calls add-admin API | Backend rejects if outside granted scope |
| Old token still carries owner role | Enforcement points apply restrictions and revocations per designed guarantee |
| Admin job already queued | Define re-check conditions before execution |
| Requester is also the approver | Do not count as independent approval when policy requires separation |
| Approver's authority revoked | Re-evaluate validity of related approvals |
| Target account's role revoked | Recovery does not resurrect old roles |
| Account granted new rights while waiting | Re-evaluate scope; do not automatically unlock all new privileges |
| New factor enrolled yet privilege restoration unmet | Continue maintaining administrative privilege boundary |
| Waiting period elapses while evidence missing | Do not auto-escalate privileges |
| Single-use recovery grant submitted concurrently | Do not allow multiple independent changes to succeed |
| No approvable admin remains available | Use only pre-designed fallbacks or report unable to complete yet |
| Human account restricted while another API token stays active | Investigate and handle separate access path per authority |
| Emergency path finishes its task | Revoke temporary rights, review changes, and close per workflow |

These scenarios are inputs for specification and implementation testing; they do not replace inspecting specific architecture.

Policy for privileged accounts must maintain a clear boundary: **evidence sufficient to regain authentication factors is not necessarily sufficient to resume administrative privileges**. Restored privileges must still be valid, within approved scope, and effectively controlled where actions execute. Contingency planning keeps operations running when admins lose access while preserving that boundary.