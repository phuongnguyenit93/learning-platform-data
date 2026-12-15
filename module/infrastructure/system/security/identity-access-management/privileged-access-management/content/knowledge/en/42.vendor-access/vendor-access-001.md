# Vendor privileged account

## 1. What is a vendor privileged account?

A **vendor privileged account** is an account or identity used by personnel of a vendor, maintenance partner, or external service provider to perform high-privilege operations on an organization's assets. Assets may include servers, network devices, databases, cloud platforms, business applications, or the privileged access management system itself.

A software vendor engineer needing to fix a production service configuration; a partner needing to upgrade network device firmware; an outsourced operations team needing to diagnose a database error: all three may use a vendor privileged account.

The deciding factor does not lie in whether the account name contains the word `vendor`. What matters is **who is using the identity, which party they represent, and how far that identity can reach**. An account named after an internal employee but handed over to an external engineer still creates vendor access risk.

In PAM, this problem must simultaneously answer four questions:

1. Which individual from the vendor is currently connecting?
2. What work has the organization authorized that individual to perform, and on which assets?
3. During what time window and through which access path are the privileges used?
4. Can the organization observe, terminate the session, and revoke all related privileges?

Being able to sign in with an account does not mean the work has been approved. Similarly, having a session recording does not mean every action taken during the session is legitimate.

## 2. Why does this account type require separate management?

External personnel typically do not go through the full internal human resources lifecycle. An organization may know about a contract with a service company, yet not know which engineer has resigned, moved to another project, handed a laptop to someone else, or subcontracted the work.

Several characteristics increase the risk:

- **Intermittent demand:** the account is only needed for a few hours per month but is often kept active year-round.
- **Broad privileges for fast support:** a vendor may request system-wide administrative privileges even when the task only involves a single service.
- **Indirect identity:** the company knows the vendor's name but has no separate identity for each individual performing the work.
- **Unmanaged devices:** the computer used to connect may fall outside the organization's management scope.
- **Multiple customers on one device:** a support workstation may store information from multiple environments.
- **Special access paths:** remote support tools, always-on connections, or local accounts may sit outside the standard IAM system.
- **Difficulty of complete revocation:** disabling the login account does not necessarily terminate an active session or delete issued keys.

A typical scenario: an account `support-admin` is created during product deployment, the password is sent to the support team, and it goes unchanged for years. During an incident, multiple engineers share the account. Logs only show that `support-admin` signed in; they cannot prove who performed the action, which work request authorized it, or who approved it.

The management objective is to transform this access from a hard-to-trace standing privilege into **a privilege with an accountable subject, a justification, a scope, and an endpoint**.

## 3. Distinguishing the accessing person, target account, and credential

A support session can traverse multiple identity layers. Lumping them together into a single "vendor account" leads to imprecise control design.

| Component | Example | Question to answer |
|---|---|---|
| External individual | Nguyen An, Vendor A engineer | Which real person is accountable for the session? |
| Access identity | `ext.an.vendor-a` | How does the individual authenticate to the access portal? |
| Approved access | Service maintenance on `app-prod-02` for two hours | Who authorized it, for what work, and until when? |
| Target privileged account | `svc-support-admin`, local admin account, or temporary role | Under which account's privileges does the target system execute actions? |
| Credential | Password, SSH key, certificate, or token | Who holds it, who sees it, how long is it valid, and how is it revoked? |
| Session | Session brokered through PAM | What activities took place and where can the session be terminated? |

**One person – one access identity** is the principle that establishes accountability at the entry point. This does not force every legacy system to immediately have a separate administrative account for each engineer.

For example, a legacy device may only support a single administrative account. PAM can hold that account's credential and allow individually authenticated engineers to pass through a broker. However, the organization must maintain the mapping:

```text
External individual
    -> login identity
    -> request and approval
    -> PAM session
    -> target account
    -> events on the target system
```

If the vendor knows the password and has a direct network path to the device, they can bypass the broker. In that case, PAM logs only reflect sessions that went through PAM; they do not cover all usage of the target account.

## 4. Identifying the right account type before granting access

### 4.1. Account for the individual performing support

This is an identity tied to a specific engineer. It must have the person's name, employing organization, internal sponsor, and a clear lifecycle status.

Do not allow multiple engineers to rotate through the same login identity to save on account count. If one person is absent and a colleague covers the shift, the replacement must use their own identity and receive appropriate authorization.

### 4.2. Target account managed by PAM

This may be a local account on a server or device. The organization retains credential management and only provides the capability to perform approved work.

Prefer broker or credential injection mechanisms so the engineer does not receive the password. This mechanism reduces credential exposure, but it does not by itself eliminate the ability of an administrator inside the session to create additional accounts, keys, or persistence tasks. In-session privileges and post-work verification still need to be designed separately.

### 4.3. Machine identity used by a vendor service

Monitoring agents, synchronization tools, or automated support systems may use API tokens, certificates, or workload identities. These are non-interactive identities requiring machine-appropriate authentication and lifecycle mechanisms.

Do not convert a user account to "no MFA required" solely to serve automation. Separate machine identities, restrict target assets and operations, assign an owner, and manage secrets through dedicated mechanisms.

### 4.4. Emergency account for support

During a severe incident, the organization may need an emergency support path. This account still requires control: the activator is identified, the reason is recorded, privileges are time-bound, the session is monitored, and a post-use review is performed.

Do not treat a vendor's everyday account as an emergency account to bypass the approval workflow.

## 5. What does a useful inventory record contain?

An inventory is not merely a list of usernames. The record must be sufficient to determine whether the account is still needed and whether it can be revoked.

| Information group | Data that should be managed |
|---|---|
| Identity | Identity ID, full name, vendor, direct employing entity |
| Internal sponsorship | Business owner, asset owner, operational point of contact |
| Purpose | Supported service, operation types, permitted environments |
| Assets | Specific server group, device, application, or subscription |
| Authorization basis | Related contract or service agreement, ticket, or change |
| Duration | Start date, identity expiration date, per-grant duration |
| Access path | Access portal, broker, connector, and device conditions |
| Privileges | Role, target account, permitted commands or tasks |
| Credential | Credential type, management location, rotation or revocation policy |
| Revocation | Party authorized to terminate sessions and how to disable each layer |
| Evidence | Approval ID, session ID, log storage location, review results |

The example below is an illustrative record, not a specific PAM product schema:

```yaml
externalIdentity:
  id: ext-vendor-a-an
  person: Nguyen An
  vendor: Vendor A
  sponsor: owner-app-platform
  identityExpiresAt: "2030-06-30T10:00:00Z"

allowedSupport:
  environment: production
  targets:
    - app-prod-02
  role: application-service-maintainer
  accessPath: pam-session-broker
  standingPrivilege: false

sessionRequirements:
  approvedRequest: true
  personalMfa: true
  maximumGrantMinutes: 120
  observationRequired: true
  fileTransfer: approved-only

revocation:
  owner: internal-pam-operations
  terminateActiveSessions: true
  revokeTemporaryCredentials: true
  reconcileTargetChanges: true
```

The identity expiration date is a boundary on the long-term access relationship; it does not mean the engineer retains continuous administrative privileges until that date. An active identity may currently hold no privileged access whatsoever.

## 6. Account lifecycle: from request to privilege removal

### 6.1. Step 1 — Confirm the need and accountable parties

Before creating an account, the internal asset owner must confirm:

- Which product or service the vendor is supporting.
- Which specific individual needs to participate and whether subcontractors are permitted.
- Whether the work genuinely requires privileged access.
- The target environment, assets, and expected duration.
- Who approves, who monitors, and who can order termination.

The internal sponsor is responsible for confirming that the need exists. The sponsor does not automatically hold approval authority for every asset; the grant decision must still follow delegated authority within scope.

If the vendor only needs to inspect filtered logs, that data can be provided instead of opening a production administration session.

### 6.2. Step 2 — Create an individual identity and enroll authentication

The access identity must be tied to a real person verified through the organization's process. Receiving an email bearing the vendor company's name is not sufficient proof that the person is assigned to the work.

The account should be configured to:

- Use multi-factor authentication commensurate with the risk level.
- Have an expiration date and an internal sponsor.
- Not automatically inherit default administrative groups.
- Not be shared with internal administrative work.
- Have locking and authentication recovery mechanisms controlled by the organization.

If identity federation with the vendor is used, understand who can issue or modify identities on their side. Federation reduces local password management, but the organization still needs authorization control on its own side and the ability to block access when necessary.

### 6.3. Step 3 — Grant privileges per specific request

A well-formed request must describe the target asset, the work, why privilege is needed, the duration, and the expected outcome. "System support per contract" is too broad to determine privileges for a session.

Combine:

- **Least privilege:** grant only enough privilege for the task.
- **JIT:** activate privileges close to the time of use and expire them automatically.
- **JEA or equivalent task restriction:** constrain administrative actions where the platform supports it.
- **Scoped approval:** approved by the appropriate asset owner or authorized delegate.

JIT only regulates time; if full administrative privilege is granted for two hours, the engineer still holds full privilege during those two hours. Reducing the scope of actions requires designing roles, management endpoints, or permitted tools.

### 6.4. Step 4 — Execute the session through a managed path

Resource access must pass through a defined control point. Successfully establishing a VPN connection should not automatically grant access to the entire management network.

Depending on the architecture, the path may be:

```text
Identified engineer
    -> authentication and access condition checks
    -> approved request
    -> PAM broker or controlled management point
    -> exact granted asset and target account
```

The system should re-verify authorization at session start, not solely when the ticket was created. An old approval must not be used to bypass a locked account, an asset that has changed scope, or a maintenance window that has closed.

### 6.5. Step 5 — Work completion and reconciliation

When the engineer reports completion, confirm both the work outcome and the privilege state:

- The service meets handover conditions.
- Temporary privileges have expired or been revoked.
- Sessions are closed; hung sessions are handled.
- Credentials have been rotated, destroyed, or allowed to expire as designed.
- Changes to accounts, keys, groups, and configurations are reconciled.
- Logs and approvals can be correlated with one another.

Do not consider the work complete merely by closing the ticket while a privileged session remains open.

### 6.6. Step 6 — Review and offboarding

When personnel change or a contract ends, handle both the long-term identity and any access capabilities introduced during support.

Items to review include access identities, permission groups, target accounts, certificates, tokens, SSH keys, scheduled tasks, remote support connectors, and active sessions.

Accounts unused for a period of time may need to be locked for review. However, "no login logs" is only meaningful when log sources adequately cover the relevant access paths.

## 7. Design privileges by task, not by vendor label

An error-prone approach to granting access is creating a `VendorAdmins` group, adding every support engineer to it, and assigning administrative rights across all servers.

A clearer approach is to describe the task first:

| Task | Potentially appropriate privilege | Privilege requiring separate consideration |
|---|---|---|
| Read service status | View health status and restricted logs | Read all customer data |
| Restart a service | Control the specific service via a restricted task | Full server administration |
| Modify application configuration | Write the specific configuration and run approved validation steps | Create users or alter authentication policies |
| Upgrade software | Deployment privileges within a maintenance window | Retaining standing installation privileges |
| Diagnose database | Required observability permissions, appropriate account or role | Exporting all data or creating new administrators |
| Maintain legacy device | Brokered session to designated device | Direct connection from any source |

Not every task can be constrained by a simple command list. A command may invoke a shell, load plugins, or execute other scripts; an editor running with elevated privileges can become an arbitrary command execution path.

When a task genuinely requires broad privileges, state this explicitly in the request and select compensating controls: narrow asset scope, short duration, live monitoring when needed, restricted file transfer paths, and post-session change reconciliation.

## 8. Managing vendor credentials

### 8.1. Prefer keeping credentials under management

Where the platform allows, engineers should open sessions without receiving the target account password. Credentials are held in a vault and used by a broker or controlled mechanism.

The benefit is reducing password copying into emails, tickets, personal password managers, or support laptops. However, verify the actual product and protocol behavior: a "no password exposure" label does not guarantee that someone with administrative privileges on the target system cannot create another access path.

### 8.2. When credential handoff is unavoidable

Some devices or maintenance procedures may require providing credentials directly. In that case, a clear checkout workflow is required:

1. Authenticate the individual receiving the credential.
2. Confirm the request and asset scope.
3. Record the issuance timestamp and usage limits.
4. Control the corresponding access path.
5. Change or revoke the credential after use as designed.
6. Verify that the old credential can no longer be used within the protected scope.

Do not record passwords in ticket description fields or session notes. If a password is exposed outside an approved channel, marking the ticket private does not substitute for revocation or rotation.

### 8.3. Distinguishing rotation, expiration, and revocation

- **Password rotation:** replacing the secret value used for the next authentication.
- **Credential expiration:** the credential ceases to be valid after a configured time and is enforced by the system.
- **Credential revocation:** actively invalidating a credential before expiration, if supported by the mechanism.
- **Session termination:** ending an established connection or security context.

These actions are not equivalent. Changing a password may not terminate an already authenticated session. Revoking an identity at the access portal may not immediately invalidate an already issued token. A short-lived certificate still retains a window of usability until expiration if the target does not check an appropriate revocation mechanism.

Therefore, the revocation workflow must define actions for each credential type and each session layer, and verify actual outcomes.

### 8.4. Do not blindly rotate accounts with dependencies

A support account is sometimes also used by services or scheduled tasks. Changing the password without knowing dependencies can disrupt the system.

Separate human operator accounts from service accounts. For existing dependencies, inventory them, migrate in a planned manner, and verify operations before considering rotation stable.

## 9. Session monitoring and evidence

A useful evidence package must connect **person – approved privilege – actual activity – revocation outcome**.

Data that typically needs to be correlated includes:

- Individual identity ID and vendor identifier.
- Request, change, or incident ID.
- Approver and approval timestamp.
- Asset, target account, and granted privileges.
- Start, end, termination, or expiration timestamps.
- Logs at the access portal, PAM, and target system.
- File transfer, privilege escalation, or credential creation actions if captured.
- Revocation, rotation, and work handover outcomes.

Use a session ID or correlation ID to reconcile across sources. Time synchronization helps reconstruct sequence, but do not rely solely on timestamps when multiple sessions occur closely together.

### 9.1. Recording has limitations

Screen video does not necessarily show every command running in the background. Command logs do not necessarily reflect all interactions performed through a graphical interface. Encrypted connections or protocols unsupported by the proxy can reduce visibility.

Therefore, clearly understand what is being captured, what is unobservable, and when target-side logs must be added. Rules to terminate or block sessions when recording fails must also be defined per work type; do not assume every PAM system behaves identically.

### 9.2. Protect both the evidence and data appearing in the evidence

Session recordings may contain sensitive data. Permissions to view, download, and delete recordings must be restricted; recordings need integrity protection and retention periods aligned with approved policy.

The session operator should not be able to delete their own audit trail. PAM administrators also require appropriate oversight, as they can affect the control point itself.

## 10. Revocation must traverse multiple layers

Suppose an engineer needs to be blocked immediately after being detected misusing privileges. Locking only the external account is insufficient to conclude that access has ended.

| Layer | Action that may be required | Evidence to verify |
|---|---|---|
| Entry identity | Lock identity, remove groups, or block corresponding federation | New login attempts are rejected |
| Granted privileges | Cancel active grants and unused requests | Unable to open a new session using old approval |
| Portal or PAM session | Terminate sessions and related connections | Session is no longer active |
| Target system session | Terminate remaining contexts if needed | Privileged activity has genuinely stopped |
| Issued credentials | Change password, revoke tokens, revoke keys or certificates per mechanism | Old credentials are no longer accepted or expiration is verified |
| Access path | Block unauthorized access routes | No unmanaged direct path remains |
| Persistence changes | Review new accounts, keys, groups, scheduled tasks, and agents | No access capability remains outside approved scope |

Terminating the session at the broker does not guarantee that every child process on the target ends. An already launched task may continue running. Determine whether that is a legitimate part of the work or needs handling in the incident response workflow.

During an incident, evidence preservation and service recovery must be coordinated by internal points of contact. The vendor should not be the sole party capable of revoking an account they themselves are using.

## 11. End-to-end example: production service fault support

### 11.1. Initial request

A payment application encounters a connection error. Vendor A proposes that an engineer sign in with a domain administrator account to inspect the entire server cluster.

The service owner confirms support is needed, but the initial request does not justify why domain admin privileges are required. The internal team provides initial diagnostics, then narrows the task to inspecting and adjusting the configuration of one service on `app-prod-02`.

### 11.2. Session design

- Engineer Nguyen An uses the individual identity `ext-vendor-a-an`.
- The sponsor confirms the engineer is assigned to this request.
- The asset owner approves a two-hour support window.
- Privileges are granted for the exact machine and required tasks.
- The engineer opens a session through PAM; the target credential is managed by the organization.
- File transfer is enabled only for the approved diagnostic package.
- Internal personnel observe when high-impact operations occur.

If changes outside scope are found to be needed, the engineer stops at the control checkpoint to request an amendment. Already having an open session does not grant authority to expand the scope of work.

### 11.3. Closure and verification

After fixing the fault:

1. The internal team checks the service and confirms the configuration change.
2. The session ends and the grant is revoked.
3. Credentials are handled according to the account type's policy.
4. Verify no new support accounts or keys exist outside approved changes.
5. Link logs, approval, verification results, and session ID to the work record.

While the contract remains active, the individual identity may be retained in an appropriate state for future support engagements. However, the next engagement must receive a new privilege grant for the new work, rather than inheriting the grant from the session that just ended.

## 12. Sample session authorization decision logic

The logic below is pseudocode to clarify independent conditions; it is not a deployment configuration for a specific product:

```text
function authorizeVendorSession(identity, request, target, now):
    require identity.isActive
    require identity.isNamedPerson
    require identity.vendorRelationshipIsActive
    require identity.sponsorIsValid
    require identity.authenticationMeetsPolicy
    require identity.deviceAndConnectionMeetPolicy

    require request.isApproved
    require request.approverCanApprove(target)
    require request.personId == identity.id
    require target in request.allowedTargets
    require now within request.approvedWindow
    require request.actions fit request.approvedRole
    require request.isNotRevoked

    require managedAccessPathIsAvailable(target)
    require observationRequirementsAreSatisfied(request, target)

    sessionDeadline = minimum(
        request.windowEnd,
        identity.expiration,
        vendorRelationship.expiration,
        now + policy.maximumSessionDuration
    )

    issueScopedGrant(identity, request, target, sessionDeadline)
    startManagedSession()
```

Calculating the deadline when opening the session is only part of the picture. When an identity is locked or a grant is revoked mid-session, the system needs a mechanism to enforce that change as designed. If the platform only checks at login time, the organization must be aware of this gap and have an appropriate way to terminate the session.

Access condition failures and emergency situations must also be handled differently. If mandatory observation is unavailable, do not silently open the session as normal; transition to a defined emergency procedure and log thoroughly if the organization permits it.

## 13. Exceptions and how to manage them

### 13.1. Device with only a single administrative account

Keep the credential in PAM, identify each person at the entry point, control the access path, and bind the session to the target account. Restrict concurrent use if it undermines correlation. Explicitly document accountability limitations at the target system.

### 13.2. Vendor requires a proprietary support tool

Check whether the tool creates always-on connections, dedicated accounts, file transfer capabilities, or remote execution outside PAM. Identify the owner, enable/disable controls, logs, and revocation mechanisms.

Do not treat main screen recording as sufficient if the tool maintains another unmanaged control channel.

### 13.3. After-hours support required

Identities and on-call procedures can be prepared in advance, but privileged access is only activated when work arises. The procedure must specify who has after-hours approval authority and who can intervene in a session.

### 13.4. Subcontractor substituting personnel

Do not transfer the previous engineer's account. Verify the new person, their relationship with the vendor, permitted scope, and sponsor; issue a separate identity and grant. A company holding a contract does not automatically verify that every individual that company introduces is authorized to access systems.

### 13.5. Maintenance disrupting PAM control points

Plan administrative and recovery paths before starting. If an emergency exception is needed, pre-define the assets, activator, duration, evidence preservation method, and revocation steps. Do not allow the maintenance work itself to turn into an open-ended exception.

## 14. Common design flaws and warning signs

| Design flaw | Symptom | Corrective action |
|---|---|---|
| Shared entry identity | Logs only show vendor or support team name | Individual identification and per-session mapping |
| Granting privileges for contract duration | Admin account stays active for months | Separate identity lifetime from grant lifetime |
| Controlling only at VPN | Network connection succeeds and exposes many hosts | Add per-asset and per-task authorization |
| PAM present alongside direct paths | Credentials usable from hosts outside the broker | Control access paths and credentials |
| Believing recording prevents all misconduct | No ability to terminate or review at target | Combine privilege restriction, monitoring, and revocation |
| Only locking the account on closure | Sessions, tokens, or keys remain valid | Revoke across each layer and verify |
| Allowing self-creation of support accounts | Ownerless credentials appear | Reconcile changes and manage emergent identities |
| No internal sponsor | No one confirms whether the account is still needed | Assign accountable owner and schedule reviews |
| Mixing human and service accounts | Rotation breaks agents or scheduled jobs | Separate identities and manage dependencies |
| Routine automatic renewals | No specific task tied to the renewal | Require re-verification of need and scope |

## 15. Evaluating control effectiveness

Several metrics help detect operational gaps:

- Percentage of vendor identities with a valid internal sponsor and expiration date.
- Number of standing privileged accounts still existing for external personnel.
- Percentage of sessions linked to an approved request and a specific individual.
- Number of grants exceeding approved duration or asset scope.
- Time from revocation request to blocking access across relevant layers.
- Number of credentials or support paths discovered outside inventory.
- Percentage of post-session checks detecting unapproved accounts, keys, or changes.
- Number of overdue exceptions not yet resolved.

Define the denominator and observation scope clearly. "100% of sessions through PAM have recordings" does not indicate how many sessions are bypassing PAM. "100% of accounts in the vault have rotated" does not prove every vendor privileged account has been onboarded to the vault.

Operational test scenarios can include: mid-session expiration; vendor staff changing assignments; access portal locked while target token has not expired; direct access path accidentally opened; or recording service unavailable. Results must reflect actual access behavior, not just configuration state.

## 16. Post-lesson self-check

1. **Are MFA and VPN sufficient to consider a vendor account well-controlled?**  
   Not yet. Controls are also needed for privileges at the target asset, duration, approval, access path, in-session activity, and revocation. MFA primarily strengthens the authentication step; VPN primarily provides a configured network path.

2. **Can a device using a shared administrative account be managed in PAM?**  
   Yes, if the organization controls the credential and access path, identifies each individual before the broker, and maintains linkage to the session. Accountability still has limitations if direct paths remain or target logs do not distinguish sessions.

3. **Does changing the password after a session guarantee the vendor has lost all access?**  
   No. Active sessions, tokens, keys, certificates, newly created accounts, and other persistence mechanisms must also be examined.

4. **Should an identity with an expiration date six months away keep administrative privileges for six months?**  
   Do not draw that conclusion. The identity represents the access relationship; privileged grants must be tied to a specific need and time window.

5. **Who is responsible for confirming work completion and revocation?**  
   Responsibilities must be assigned to internal roles: sponsor, asset owner, PAM operations, and incident response leads when needed. The vendor provides information and performs work within granted privileges.

A well-managed vendor privileged account must be able to answer: **who used it, for what purpose, on which assets, for how long, what they did, and how the privileges ended**.
