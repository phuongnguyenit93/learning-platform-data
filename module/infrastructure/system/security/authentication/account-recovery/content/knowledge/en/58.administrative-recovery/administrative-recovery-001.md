# Administrator recovery scope

## 1. Why must scope be defined before granting recovery tools?

In an authentication system, users may lose their password, MFA device, passkey, or access to a recovery channel. When self-service is no longer viable, the system may allow administrators to assist. From that point on, the recovery process becomes a path capable of changing who controls the account.

An administrator who has permission to manage members does not thereby have the right to replace all of their authentication factors. A support agent who can view a customer's profile is also not implicitly permitted to create a login session for that customer. Without separating these permissions, an attacker only needs to persuade or compromise the account of someone who has support tools to bypass authentication mechanisms that were carefully designed.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, administrative recovery is a bounded intervention capability to help the legitimate subject re-establish access after losing authentication credentials. It must be tied to risk assessment, proof of ownership, single-use tokens, abuse prevention, and session controls.

Recovery scope must clearly answer five questions:

1. Who is permitted to perform each action?
2. Which accounts, tenants, and identity types does that action apply to?
3. What conditions, evidence, and approvals must be present before execution?
4. After intervention, what access does the user receive and for how long?
5. What remains prohibited even when the administrator has successfully signed in?

A useful definition is:

> Recovery authority is the permission to execute a specific state transition on a specific identity, within a specific administrative scope, while the policy conditions remain valid.

This definition is much stricter than a general permission such as `admin = true`.

## 2. Distinguishing operations that are easily conflated

### 2.1. Administrator-assisted recovery

The user has lost an authentication factor and needs assistance. An administrator can open a case, collect evidence, or allow the user to enter a controlled factor re-enrollment flow.

The end goal remains that the legitimate subject re-establishes their own authentication credential. Administrators should not know the new password, retain the MFA secret, or obtain the user's passkey.

### 2.2. Recovery of an administrator account

This is recovery where the target account holds high privileges. It requires a separate policy because compromising such an account can expand impact across many users, authentication configurations, or an entire tenant.

One must not infer that someone who has permission to assist regular accounts also has permission to recover a senior administrator's account. The operator's permissions and the protection level of the target account are two independent inputs.

### 2.3. Account lifecycle management

Creating accounts, locking accounts of departed employees, transferring resource ownership, or changing roles are identity administration operations. They may be related to a recovery case, but they are not the same permission.

For example, someone taking over a project does not thereby become the subject of the former employee's account. The appropriate approach may be transferring resources through a separate administrative workflow rather than recovering the old account for the new person.

### 2.4. Incident investigation and emergency access

Recovery helps the subject regain the ability to authenticate. Incident investigation helps the organization examine and remediate a compromise. Emergency access helps maintain operations when normal administrative paths are unavailable.

These workflows may coordinate, but they should not share a single permission that bypasses all controls. An investigator permitted to read logs is not necessarily permitted to change recovery channels. An emergency access mechanism also does not automatically permit impersonating a user.

## 3. Which identities fall within management scope?

Before evaluating an action, the system must determine which authentication credentials of the target account it has authority over.

| Identity type | Intervention that may be in scope | Boundaries to preserve |
|---|---|---|
| Internal user with system-managed credentials | Initiate password reset flow, invalidate lost factor, grant bounded re-enrollment capability | Must verify the subject and apply risk-based policy |
| Federated user via an external identity provider | Help identify the sign-in source, direct to the credential-managing party's workflow | Do not reset passwords or MFA held at the external provider |
| Tenant guest | Manage tenant membership if separately authorized | Do not treat guest management permission as ownership of the origin identity |
| Privileged account | Only via authorized privileged identity protection workflows | Do not use general support permissions to lower control levels |
| Service or workload account | Route to secrets, keys, and machine identity management workflows | Do not use human identity evidence in place of machine credential management authority |

For federated identities, two layers must be distinguished: the account may exist in the application, while the actual password and MFA reside in another system. Allowing a new local password to be set to bypass the identity provider creates a new sign-in path. That is a trust architecture change, not a normal recovery operation.

In multi-tenant systems, boundaries must also be modeled in the data model. If a global identity can belong to multiple tenants, an administrator of one tenant typically manages only membership within that tenant. Changing a global credential can affect other tenants and must fall under the authority of the global identity manager.

## 4. Separating permissions by action instead of a single “Reset account” button

A composite recovery function may contain multiple actions with very different consequences. They should be modeled as independent permissions.

### 4.1. Intake and case viewing

An intake agent can create a recovery case, view processing status, and collect the minimum information required for the task. This permission does not automatically include viewing all sensitive evidence or modifying the account.

A case must be bound to a stable account identifier. The email entered by the requester is merely a lookup or contact datum; it should not be the sole basis for determining the target account.

### 4.2. Proposing an action

A support agent can propose invalidating a lost factor or opening a re-enrollment workflow. A proposal records the reason, examined evidence, and intended action, without yet mutating credentials.

Separating proposal from execution enables policy to require an independent approver when needed. The proposer should not be able to achieve the same result through a less-protected secondary endpoint.

### 4.3. Authorizing a bounded recovery step

The system may issue the user a single-use token to re-enroll an authentication factor. This token should not become a full-application session.

The granted capability needs to be bound to the case, target account, allowed action, expiration time, and unused state. If the purpose is MFA re-enrollment, the token must not be usable to change the primary email or view business data.

### 4.4. Invalidating an authentication factor or session

Invalidating a lost factor and revoking sessions may be necessary actions after device loss or suspected compromise. They require dedicated permissions because they can cause disruption and be abused to lock out legitimate users.

A case concerning only a lost MFA device does not implicitly permit changing the password, changing the email, and deleting all remaining passkeys. Every change must have a reason within the approved recovery objective.

### 4.5. Changing recovery channels

Changing an email, phone number, or notification channel can determine who receives future recoveries. Therefore, this permission typically needs separate protection rather than being bundled by default with sign-in support permissions.

Do not use a channel newly provided by the requester as proof that the person owns the account. “I sent a code to the new email and they read back the right code” only proves they control the new email.

## 5. Reference scope matrix

The matrix below is a design example to clarify how permissions are divided. The role names are not mandatory standards for every organization.

| Role | Can be granted | Not automatically granted |
|---|---|---|
| Intake agent | Open cases, record reasons, view status with sensitive data masked | Invalidate MFA, change recovery channels, issue sessions |
| Recovery specialist | Review evidence within assigned scope, propose actions for standard accounts | Self-approve own cases, recover privileged accounts |
| Approver | Approve a defined set of actions when policy is met | Blanket approval for any subsequent changes |
| Recovery execution service | Apply the exact approved action after re-checking conditions | Execute arbitrary actions based on UI input |
| Tenant administrator | Manage policy-assigned operations within their own tenant | Intervene in other tenants or unauthorized global credentials |
| Privileged identity protection team | Handle privileged cases under dedicated workflows | Bypass evidence and controls simply due to high title |

Effective permission is the intersection of multiple constraints:

```text
Allowed scope =
    operator's action permissions
  ∩ set of accounts they manage
  ∩ assigned tenant or administrative domain
  ∩ restrictions by identity type
  ∩ approved actions of the case
  ∩ current risk and state conditions
```

If any condition is not satisfied, the action is not executed. Holding an administrative role resolves only part of the decision.

## 6. Conditions to verify before every intervention

### 6.1. Authenticating the administrator

An administrative session that has existed for many hours is not necessarily sufficient to perform a sensitive action. Policy may require recent re-authentication close to the time of the operation, using an appropriately strong factor, and confirming the session is not restricted due to risk.

Administrator re-authentication answers “who is operating the tool.” It does not answer “is the requester the owner of the target account.” These two questions must be checked separately.

### 6.2. Authority over the target object

The server must check whether the target account belongs to the operator's current management scope. Do not trust `tenantId`, account type, or role sent by the browser without cross-checking authoritative data.

Do not merely hide buttons in the UI. Permissions must be enforced in the service executing the change, even when the request originates from an internal tool or an automation API.

### 6.3. Case evidence and risk

A requester knowing an employee name, company email, or date of birth does not mean they have proven account control. Evidence selection must be based on policy and identity context, avoiding reliance solely on information that may be public or easily leaked.

Signals such as a recent contact channel change, multiple consecutive cases, requests from an unusual environment, or demands to bypass the process due to urgency may increase control requirements. Urgency does not substitute for evidence.

Not every case needs the same number of approvers or a fixed waiting period. Policy should specify conditions corresponding to impact and risk levels, while providing an escalation path when evidence is insufficient.

### 6.4. Avoiding self-approval and conflicts of interest

Recovery of an operator's own account is a case requiring a separate flow. That person must not use existing privileges to fabricate evidence, self-approve, and self-execute a chain of changes for themselves.

For cases requiring independent approval, the proposer and the approver must be different human subjects under policy. Creating two administrative accounts operated by the same person does not satisfy separation of duties.

## 7. Approval must bind to specific content

An overly broad “approve recovery” decision allows scope changes after approval has been granted. Approval should be bound to an immutable or versioned description of the execution plan.

An example plan includes:

```text
caseId: REC-2041
caseRevision: 7
targetIdentityId: user-482
tenantId: tenant-A
allowedActions:
  - INVALIDATE_FACTOR: factor-19
  - ISSUE_MFA_ENROLLMENT_GRANT
evidenceRevision: 3
policyVersion: recovery-policy-12
expiresAt: approval expiration timestamp
```

This approval does not permit changing the primary email, setting a password known to support staff, or deleting other passkeys. If the plan changes, the system must re-evaluate and require new approval when policy dictates.

Before execution, the service still needs to verify that the account has not been moved into a privileged group, the operator's permissions have not been revoked, evidence and approval have not expired, and the case has not been cancelled or already completed.

This is a control against changes occurring between approval time and execution time. A valid permission snapshot from yesterday is not enough to prove an action remains valid today.

## 8. Workflow with clear boundaries

```mermaid
flowchart TD
    A[Intake case with stable target account] --> B[Check management scope and identity type]
    B --> C[Collect evidence and assess risk]
    C --> D[Create specific action plan]
    D --> E{Independent approval required?}
    E -->|Yes| F[Approve exact plan revision]
    E -->|No| G[Re-verify conditions before execution]
    F --> G
    G --> H[Issue bounded recovery capability]
    H --> I[Subject re-establishes authentication credential]
    I --> J[Apply session policy and send notifications]
    J --> K[Close case and record audit trail]
    B -->|Out of authority| L[Deny or route to proper unit]
    C -->|Insufficient evidence| L
    G -->|Conditions no longer valid| L
```

The “approved” state is not synonymous with “recovered successfully.” The user may not yet have received the recovery capability, the token may expire, or new factor enrollment may fail.

Approval outcome, change execution outcome, and user completion outcome must be tracked separately. If execution partially fails, the case must accurately reflect the changes that already occurred so a retry does not widen the impact.

A repeated request carrying the same execution identifier should not generate multiple independent tokens or invalidate additional factors outside the plan. Idempotency must control actual side effects, not merely prevent double-clicking a button.

## 9. Illustrating server-side scope decisions

The Java snippet below illustrates the scope check for a standard account support operation. This is policy description code, not a complete recovery service.

```java
enum RecoveryAction {
    OPEN_CASE,
    INVALIDATE_LOST_FACTOR,
    ISSUE_MFA_ENROLLMENT_GRANT
}

enum Decision {
    ALLOW,
    DENY_OUT_OF_SCOPE,
    REQUIRE_PRIVILEGED_RECOVERY,
    REQUIRE_REAUTHENTICATION,
    REQUIRE_EVIDENCE,
    REQUIRE_APPROVAL
}

record OperatorContext(
        String identityId,
        java.util.Set<String> managedTenantIds,
        java.util.Set<RecoveryAction> allowedActions,
        boolean recentStrongAuthentication) {
}

record TargetIdentity(
        String identityId,
        String credentialAuthorityTenantId,
        boolean locallyManagedCredentials,
        boolean privileged) {
}

record RecoveryPlan(
        String targetIdentityId,
        String tenantId,
        java.util.Set<RecoveryAction> actions,
        boolean evidenceAccepted,
        boolean independentApprovalRequired,
        boolean matchingApprovalValid) {
}

final class AdministrativeRecoveryPolicy {
    Decision evaluate(
            OperatorContext operator,
            TargetIdentity target,
            RecoveryPlan plan,
            RecoveryAction requestedAction) {

        boolean scopeMatches =
                operator.managedTenantIds().contains(plan.tenantId())
                && plan.tenantId().equals(
                        target.credentialAuthorityTenantId())
                && plan.targetIdentityId().equals(target.identityId())
                && operator.allowedActions().contains(requestedAction)
                && plan.actions().contains(requestedAction);

        if (!scopeMatches
                || !target.locallyManagedCredentials()
                || operator.identityId().equals(target.identityId())) {
            return Decision.DENY_OUT_OF_SCOPE;
        }
        if (target.privileged()) {
            return Decision.REQUIRE_PRIVILEGED_RECOVERY;
        }
        if (!operator.recentStrongAuthentication()) {
            return Decision.REQUIRE_REAUTHENTICATION;
        }
        if (!plan.evidenceAccepted()) {
            return Decision.REQUIRE_EVIDENCE;
        }
        if (plan.independentApprovalRequired()
                && !plan.matchingApprovalValid()) {
            return Decision.REQUIRE_APPROVAL;
        }
        return Decision.ALLOW;
    }
}
```

The objects in the example must be constructed from authoritative server-side sources. In particular, `evidenceAccepted` and `matchingApprovalValid` are not flags that the browser is allowed to set itself. They represent the outcome of verifying evidence and approval for the exact target, action, revision, expiration, approver, and policy.

The example also assumes a single tenant holds authority over the account's local credentials. For global or federated identities, a handling path matching that authority model is required; do not alter tenant values to force a request through.

After an `ALLOW` decision, the execution service must still enforce case state checks, expiration, plan revision, single-use semantics, and duplicate-processing protection. Checks subject to concurrent changes must be bound to the state update using appropriate transactions or version control. An `ALLOW` value is a point-in-time evaluation result, not an unlimited license.

## 10. Restricting permissions after opening a recovery path

Allowing a user to begin MFA re-enrollment should not mean granting immediate access to the entire account. A bounded recovery state or session may only invoke endpoints needed for the approved step.

Limits that must be clearly specified include:

- The sole account and case to which the recovery capability applies.
- Permitted functions, such as enrolling a new MFA factor.
- Validity window and single-use condition.
- Blocked operations such as exporting data, changing permissions, adding administrators, or changing contact channels.
- Conditions for transitioning to a normal sign-in session after completing authentication.

Recovery tokens must be protected as secrets. Support staff should not read and store tokens in case notes. Logs should record appropriate identifiers or traces for investigation, avoiding logging raw values that could be used to hijack access.

For existing sessions, there must be a clear policy per scenario. A lost device without signs of compromise may lead to different handling than a confirmed stolen device with an active abused session. Session revocation scope needs to include related access-persistence mechanisms of the system, not just the open browser cookie.

Do not claim “logged out everywhere” if the infrastructure cannot actually block all session or token types within the promised scope. Post-recovery control levels must reflect the system's actual capabilities.

## 11. Actions that should not belong to general recovery support permissions

Scope should be described in terms of both granted permissions and hard boundaries. Some examples:

| Request | Why it exceeds standard scope | Appropriate handling |
|---|---|---|
| “Set a new password and send it to me over chat” | Exposes the login secret to support staff and creates exposure risk over chat | Guide the subject into a self-service setup step via a protected recovery capability |
| “Disable all MFA so the account can sign in permanently” | Turns temporary assistance into a permanent downgrade of authentication policy | Issue a bounded re-enrollment capability per policy |
| “Change the email first and then send the verification code to the new email” | Uses an unverified change as the basis for verification | Verify the subject using appropriate evidence sources before approving a channel change |
| “Sign in on my behalf to download data for me” | Shifts from recovery to using data under someone else's identity | Use a dedicated data access or support process if permitted by the organization |
| “I manage tenant A so recover an account in tenant B” | Crosses administrative domain | Route to the unit with authority over tenant B |
| “Recover a departed employee's account for their replacement” | Conflates rights to resources with another person's identity | Use resource handover and lifecycle administration workflows |

If the product has a similar special business operation, that operation needs its own permissions and policy. It should not be quietly hidden inside recovery permissions to bypass controls of the relevant business domain.

## 12. Audit trails and notifications are also scoped

A recovery operation must have a sufficient trail to answer who requested it, who processed it, why it was allowed, and what changed on the account. Logs should link the case, plan, policy decision, approval, and execution outcome.

Useful fields include the operator identifier, target account, tenant, action, affected factor identifier, policy version, timestamp, reason code, and outcome. Sensitive evidence should be managed separately with appropriate access controls and retention periods rather than copying everything into operational logs.

Notifications should use previously established and policy-evaluated channels. A newly changed channel should not be the sole recipient of alerts about that change itself. When an old channel is suspected of compromise, notification methods must factor in risk to avoid leaking recovery secrets or unnecessary information.

Staff permitted to handle cases should not have permission to delete trails of their own operations. Evidence-viewing permissions, execution permissions, and audit archive management permissions should be appropriately separated.

## 13. End-to-end example: lost MFA phone

Lan has an internal account in tenant A. Lan still remembers her password but lost the phone containing her MFA app. The intake agent opens a case bound to Lan's account identifier, records the lost factor, and verifies that the credentials belong to tenant A's authority.

A recovery specialist checks evidence per policy, assesses risk, and proposes two actions: invalidate the exact factor on the lost phone, and grant capability to enroll a new MFA factor. The plan does not include changing the password, changing the email, or modifying roles.

If the case requires independent approval, an authorized approver approves that exact plan revision. At execution time, the service re-checks that the operator still holds permissions in tenant A, the administrative session is eligible, Lan's account has not become a privileged account, and the approval remains valid.

Lan receives the recovery capability via a policy-accepted mechanism, uses it to enroll a new factor, and completes the required verification steps. Session policy is applied according to the risk of device loss; the case records the performed changes and outcome.

Within the same case, Lan additionally requests “change email to a new personal address.” The specialist does not unilaterally add that action to the already-approved execution. The new request must be evaluated under recovery channel change scope and obtain corresponding approval if required by policy.

If Lan's account actually signs in using another organization's identity provider, tenant A support staff cannot perform MFA replacement steps in that system using local permissions. The case must be routed to the proper authoritative party or follow an explicitly authorized integration.

## 14. Principles to preserve when designing scope

Good recovery scope helps legitimate users regain access without turning support tools into an alternative login method with weaker controls.

Design must start from identity management authority, then separate permissions by each action and target object. Evidence about the requester, operator authentication, and plan approval are distinct conditions; one condition does not automatically substitute for another.

At execution time, the system applies only the approved set of changes, re-checks current state, and grants the minimum necessary recovery capability. After execution, access rights, sessions, notifications, and audit trails must accurately reflect what happened.

A useful design question for any support button is: “If the operator's account is compromised, what could this action help an attacker do to the target account?” The answer indicates how strict permission boundaries, evidence, approvals, and post-recovery limits need to be.
