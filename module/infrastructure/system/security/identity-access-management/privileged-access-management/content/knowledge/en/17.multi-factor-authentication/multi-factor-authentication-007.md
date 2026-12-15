# MFA for Break-Glass

## 1. Break-Glass Must Solve Two Requirements Simultaneously

**Break-glass** is a pre-established emergency access mechanism enabling authorized personnel to handle situations where normal access paths cannot meet operational needs. Examples include an IdP outage, a PAM control plane failure, or an approval system being unavailable when a critical service must be restored.

In privileged access management (PAM), break-glass should not be understood as a switch that turns off all controls. It is a dedicated access route with activation conditions, identity, scope, time limits, and usage evidence.

The MFA problem for break-glass has two sides:

- Reduce the risk that obtaining an emergency password immediately grants unrestricted full privileges.
- Preserve authentication and recovery capability when parts of the normal access path have failed.

If an emergency account depends entirely on the very IdP that needs fixing, it may fail to help during an IdP outage. If that account relies solely on an administrative password standing for years without monitoring, it can become the weakest access path.

The goal is designing an authentication level appropriate to risk **and** to specific outage scenarios. A design cannot be evaluated merely by asking "is MFA enabled on the break-glass account?".

After this lesson, you can:

- Distinguish emergency access from authenticator recovery.
- Identify dependencies that render MFA unusable during an outage.
- Design independent MFA routes sufficient for each scenario.
- Bound permissions, duration, and impact of emergency accounts.
- Verify usage, revocation, and restoration of a secure state.

## 2. Distinguishing Scenarios Frequently Lumped Together

### 2.1. Need to Bypass Approval Path, Not MFA

An incident requiring immediate response while a system owner is unresponsive does not mean the MFA service is broken. If the IdP and authenticators still work, the emergency route can preserve the MFA requirement while changing how authorization is approved per organization-issued policy.

For example, permitting an eligible on-call responder to activate short-term privileges under an emergency procedure while notifying the system owner and conducting post-audit. That is a change in the provisioning route, not a reason to drop authentication factors.

### 2.2. Normal Authentication System Unavailable

When the IdP or MFA service is down, an authentication route that does not depend on the failed component is needed. This route must be prepared and tested beforehand.

Do not handle an outage by hastily creating an unrestricted admin account and forgetting to revoke it. Nor should all regular accounts automatically fall back to single passwords when the MFA service returns errors.

### 2.3. User Lost Authenticator

Losing a phone or security key is an authenticator lifecycle issue. First, follow a controlled identity recovery workflow.

If an emergency incident occurs simultaneously, the organization may permit an alternate route, yet must still verify the operator and bound permissions per policy. Saying "I am handling an incident" cannot serve as sufficient evidence to enroll a new factor on a privileged account.

### 2.4. Target System Does Not Support MFA in Current Architecture

Some legacy systems may only support passwords or a mechanism that does not satisfy MFA. In such cases, document the limitation clearly and place a front-end control layer if possible, such as an independent administrative gateway that genuinely enforces MFA.

If direct access bypassing the gateway is required, the assurance level may be lower. Compensating controls must be evaluated and accepted by authorized owners, never described as though the target system has MFA.

| Scenario | Primary Design Direction |
|---|---|
| Rapid response needed, IdP and MFA still working | Keep MFA; use a pre-defined emergency provisioning route |
| Central IdP or MFA service failure | Use an appropriate emergency authentication route independent of the failed component |
| Personal authenticator lost | Verified recovery; do not automatically convert to MFA-exempt |
| PAM unavailable while target systems remain operational | Use a controlled and tested fallback administrative path |
| Target system does not support MFA | Use an appropriate enforcement layer or controlled exception, explicitly documenting limits |

## 3. MFA Differs from Two-Person Control

### 3.1. Multiple Secrets of the Same Type Do Not Create MFA

Factor categories typically include something the user knows, something the user has, and something the user is.

For instance, a security key using cryptographic keys paired with a PIN user verification step can provide multiple factors when the solution genuinely supports and verifies that mechanism. One password plus another password still relies primarily on knowledge.

Similarly, splitting a password into two halves held by two people does not turn that password into MFA. Split custody can create two-person control during secret retrieval, yet the target system may still authenticate using only a single password once reassembled.

### 3.2. Two Participants Answer a Different Question

**Dual control** (two-person control) helps limit any single individual from unilaterally retrieving and using emergency privileges. **MFA** helps the system verify identity based on multiple factors.

The two mechanisms complement each other:

~~~text
Two-person control:
    Are enough authorized people participating in the decision or retrieval?

MFA:
    Did the person authenticating provide the required factors?

Authorization:
    What is the authenticated identity allowed to do, where, and until when?
~~~

One person may complete MFA successfully yet lack authority to activate break-glass. Two people may agree to grant access, yet the connecting operator must still authenticate along the defined route.

### 3.3. User Presence Does Not Automatically Equal User Verification

Touching a security key can prove user presence, but does not necessarily indicate the authenticator verified a PIN or biometric.

If policy relies on user verification to meet an assurance level, the verifier must request and verify the corresponding result. Do not merely look at a "hardware key" label and conclude every case satisfies MFA.

For passkeys, evaluate key storage, verification methods, sync behavior if any, and recovery paths. Do not infer independence from the IdP or cloud services solely from the method name.

## 4. Analyzing Dependencies Before Choosing Methods

### 4.1. Mapping the Normal Authentication Path

A normal access path might look like:

~~~text
Admin workstation
  -> network and DNS
  -> IdP
  -> MFA service
  -> PAM portal
  -> vault or provisioning service
  -> gateway
  -> target system
~~~

Every component can be a point that prevents access. A strong MFA method on paper still cannot help recovery if operators cannot reach the verifier or retrieve necessary tools.

### 4.2. Building a Scenario-Based Dependency Matrix

| Component | Question to Check | Design Consequence |
|---|---|---|
| IdP | Does the emergency account need the failed IdP to sign in? | A local or independent verification route may be needed |
| Vault | Does the backup password reside solely inside the broken vault? | A governed backup secret retrieval mechanism is needed |
| Management network | Is there a path to the gateway or console when normal networks fail? | Out-of-band management path needed if required by scenarios |
| DNS and certificates | Does access depend on the failing service? | Prepare pre-verified recovery or access methods |
| Clocks | Do methods and expirations rely on accurate time? | Monitor time and test clock-skew scenarios |
| Authentication devices | Are keys, PINs, and devices usable when needed? | Prepare spares and procedures for custody and retrieval |
| Power or physical location | Could backup media fail alongside primary infrastructure? | Distribute media per availability requirements |
| Notification channels | Do alerts depend on the same identity service? | Prepare an alternate channel for necessary scenarios |
| Logs and SIEM | Can evidence be captured when central logging fails? | Protected local buffering and forwarding after recovery |
| On-call team | Are authorized personnel and custodians available? | Practical assignment and backup custodian design |

Not every dependency must be eliminated. It is necessary to know which outages the design covers and which it does not.

### 4.3. Independence Must Be Verified at the Implementation Level

A security key registered to the normal IdP will not automatically log into a different target system when the IdP is down. The fallback system must be able to verify credentials registered for it under an appropriate architecture.

Likewise:

- Two accounts both depending on one IdP do not create an IdP-independent route.
- Two MFA apps on the same phone can both be lost when the phone breaks.
- Two keys stored in the same location can both become inaccessible in one physical incident.
- A copy of a password sitting inside the very vault needing rescue does not solve a vault outage.
- A recovery path requiring email on a failing system may be unusable.

Independence is a relationship between components in a specific scenario, not an absolute property of a product name.

## 5. Reference Architecture Models

### 5.1. Emergency Route Through Still-Operational PAM

If PAM and the IdP remain usable, leverage existing controls:

- Pre-staged individual identities.
- MFA matching the assurance level of the emergency privilege.
- Scoped emergency roles or tasks.
- Short-lived JIT privileges.
- Session recording and activation alerts.
- Policy-based emergency decision path.

This route fits when the bottleneck is routine approval or a business system needing recovery. There is no need to drop MFA merely to shorten the workflow.

### 5.2. Independent Fallback Authentication Route

If a central IdP or MFA outage must be handled, an independent account or verifier can be prepared on a fallback administrative path.

The design must answer:

- Where is the emergency identity stored and verified?
- Does that system remain usable when the primary IdP fails?
- Which component enforces MFA?
- Are credentials and authenticators properly enrolled on the fallback route?
- Who may use it, who holds the media, and who monitors it?
- How are target privileges bounded and terminated?

Cryptographic authenticators with local user verification can be used if the components genuinely support them. Using a hardware key does not remove the need for a working, properly configured verifier.

If OTP is used with a fallback verifier, manage verification secrets, enforce replay prevention per design, rate-limit failed attempts, and handle corresponding time or counter dependencies. Do not store passwords and OTP-generating secrets together in a script for users to run.

### 5.3. Direct Access to Target Systems

When PAM is unavailable, some scenarios require direct access to a console or target system. This route can sacrifice session recording, lease issuance, or termination from PAM.

Therefore, enforce controls where they still operate:

- Pre-staged emergency identities or accounts.
- MFA on the target or fallback management path, if architecturally supported.
- Restrictions on connection sources, management networks, and operator devices.
- Target-side activity tracking mechanisms.
- Procedures to limit duration and terminate access.
- Evidence of who actually used it if a shared technical account is unavoidable.

An MFA layer on a gateway does not protect direct paths if users can bypass the gateway. All routes permitted in emergency scenarios must be checked.

### 5.4. Exceptions When MFA Cannot Be Enforced

If neither the target system nor the fallback path can satisfy MFA, record that fact accurately.

Compensating controls may include retrieving secrets under two-person control, access from a protected console, network restrictions, allowing only designated admin devices, independent monitoring, and revoking or rotating secrets immediately after use.

These measures reduce risk differently; do not call them MFA if genuine multi-factor authentication is absent. Exceptions require scope, expiration, authorized owners, and a long-term remediation plan if risk demands it.

## 6. Preparing Accounts and Media Before an Incident

### 6.1. Identity and Privilege Scope

Prioritize attributing actions to individuals. When a shared technical account is unavoidable due to system limits, link each use to the person retrieving access, the operator, timestamps, and the incident record.

Do not create an `emergency-admin` account shared for daily routine tasks. Frequent use dulls anomaly signals and increases the chance of credential copying.

Emergency privileges must suffice for defined scenarios without implicitly covering all resources. Separate identity, infrastructure, vault, and application recovery routes instead of using one organization-wide superuser account.

If a platform forces permanent admin rights to remain on a fallback account, explicitly document that standing privilege and govern its activation, usage, and monitoring. Do not describe it as JIT if permissions are not actually provisioned and revoked on demand.

### 6.2. Custody of Factors

Depending on the method, manage:

- Who owns or holds the authenticator.
- Where backup keys are stored and retrieval conditions.
- How PINs or related secrets are protected.
- How media health is checked.
- Procedures when lost, damaged, or suspected of copying.
- How assigned custodians are rotated.

Do not place a key and a written PIN right next to each other so anyone taking one physical pouch gets all factors. Even if the authentication mechanism technically uses multiple factors, weak custody increases the chance of simultaneous compromise.

If keys are individual, do not share them casually. If an authenticator serves a shared emergency account per policy, clearly document accountability limits and apply appropriate check-out/check-in controls.

### 6.3. Test Usability, Not Just Inventory Counts

Having two keys on a spreadsheet does not prove sign-in works. Verify:

- Keys match the fallback account and verifier.
- On-call staff know how to use them and have compatible connection interfaces.
- PINs or verification mechanisms still work.
- Accounts have not been disabled or unexpectedly altered.
- Network paths, consoles, and admin workstations function in the required scenario.
- Usage emits events received by the monitoring team.

If mechanisms expire or key policies change, fallback media must be updated per procedure. A successful test from years ago does not reflect current state.

## 7. Controlled Activation Procedure

### 7.1. Recording Reason and Route Used

Before or at emergency activation per policy, record:

- Incident ID or temporary case identifier.
- Incident description and unavailable components.
- Why normal access paths cannot meet the need.
- Coordinating owner and executing operator.
- Systems, privileges, and duration needed.
- Selected break-glass route.
- Authorizing party if required by the route.

If ticketing tools are down, use a pre-defined temporary logging mechanism and reconcile afterward. Do not fabricate history or backdate approvals simply because tooling failed.

Authority to act can derive from a pre-issued emergency policy. Post-audit does not turn an unauthorized use into a pre-existing decision.

### 7.2. Authenticating on the Appropriate Route

The operator completes MFA using the method prepared for that route. If the factor cannot be used, do not skip authentication on their own; transition to an appropriately authorized backup route or exception.

Avoid enrolling a new factor for an unverified person merely because they can share some incident details. An emergency does not eliminate the need to know who is receiving privileges.

### 7.3. Granting Access and Operating

After authentication:

1. Check activation conditions and scope.
2. Provision privileges or enable usage per that route's mechanism.
3. Record start time and deadline.
4. Notify usage via an appropriate channel.
5. Perform defined tasks.
6. Monitor activity and restrict out-of-scope changes.

If broader privileges become needed during recovery, evaluate and record the corresponding decision. A successful MFA check is not a license to expand permissions arbitrarily.

~~~mermaid
flowchart TD
    A[Identify incident and normal path unavailable] --> B[Select prepared emergency route]
    B --> C[Verify operator, authority, and scope]
    C --> D{Eligible for activation?}
    D -- No --> E[Escalate to authorized owner or deny]
    D -- Yes --> F[Perform authentication for selected route]
    F --> G{Meets required authentication level?}
    G -- No --> E
    G -- Yes --> H[Enable bounded access and emit alert]
    H --> I[Operate, monitor, and record evidence]
    I --> J[Terminate, revoke, and verify]
    J --> K[Restore fallback media and post-audit]
~~~

## 8. Time Limits and Privilege Termination

### 8.1. An Expiration Field Does Not Enforce Expiration by Itself

In normal PAM flows, the system can issue short-lived entitlements or leases. On a fallback path, local accounts may lack that same capability.

The design must specify:

- Which component enforces the deadline.
- Whether new sessions can be blocked and existing sessions closed.
- How tokens or target-side grants are handled.
- When the control plane fails, which local mechanisms still operate.
- Who checks outcomes if automatic revocation fails.

Do not write "30-minute access" in documentation while leaving the admin account usable indefinitely. If relying on manual actions, acknowledge that limit and establish tracking until completion.

### 8.2. Sign-Out, Password Change, and Privilege Revocation Are Distinct

Signing out of a portal does not necessarily close sessions on targets. Changing a password does not necessarily invalidate already-issued sessions or tokens. Removing group membership may not immediately expire all older tokens.

At closure, handle related objects per architecture:

| Object | Action to Consider |
|---|---|
| Emergency session | Close or restrict per policy; verify operations do not continue |
| Temporary entitlement | Revoke and verify on target |
| Disclosed password or secret | Rotate or revoke as needed; update backups via procedure |
| Short-lived token or certificate | Expire, revoke, or block per enforcement capability |
| Lost or suspected compromised authenticator | Disable related bindings and replace |
| Emergency account | Return to ready yet controlled state per design |
| Target-side tasks and changes | Inspect created permissions, accounts, scheduled tasks, or configurations |

It is unnecessary to replace an authenticator after every legitimate use if the design does not require it and there is no sign of exposure. Distinguish disclosed credentials, protected keys, and factors suspected of compromise.

### 8.3. Background Tasks Require Separate Policy

Closing a session does not prove all background tasks stopped. During recovery, long-running jobs may need to continue after the operator's access ends.

If permitted, that task needs its own execution identity, scope, monitoring owner, and termination conditions. Do not keep an interactive admin session open indefinitely simply because a job is running.

### 8.4. Disconnection and Untrusted Time

An emergency route may operate when connectivity to central state sources is lost. Define local limits, acceptable information age, and realistic revocation capability.

One cannot both allow a route to operate offline long-term and assert that all central revocation commands take immediate effect. Commitments must match architecture and be tested.

If clocks are untrustworthy, do not silently extend windows. Define handling rules or alternate routes while recording limits of timestamp evidence.

## 9. Illustrative Policy

The model below is for design discussion, not product-specific configuration. Durations are examples, not standard values:

~~~yaml
emergency_access:
  profile: "identity-recovery"
  eligible_operators: "designated-identity-responders"
  target_scope: "identity-recovery-components"

  activation:
    incident_reference_required: true
    authority_basis: "preauthorized-emergency-policy"
    independent_custodian_if_required: true
    notify_on_every_use: true

  authentication:
    route: "independently-verified-emergency-route"
    required_assurance: "approved-multi-factor-method"
    user_verification_if_required: true
    ordinary_password_fallback: false

  access:
    maximum_minutes: 30
    new_scope_requires_new_decision: true
    renewal_is_automatic: false

  evidence:
    record_operator_and_account: true
    record_authentication_result_without_secrets: true
    protected_local_capture_when_central_logging_unavailable: true

  closure:
    verify_session_and_entitlement_revocation: true
    rotate_disclosed_secrets_when_required: true
    validate_emergency_readiness: true
    post_incident_review_required: true
~~~

A profile needs not only the fields above, but also mapping to actual enforcement points. For example, `maximum_minutes` must be enforced by an active mechanism on the emergency path; a number in a document does not create an expiration.

Conceptual logic:

~~~text
activate_emergency_access(operator, incident, profile):
    require(profile.is_current)
    require(operator.is_eligible_for(profile))
    require(incident.matches_allowed_emergency_conditions)
    require(required_authority_is_present_or_preestablished)

    authentication = authenticate_on_selected_route(operator)
    require(authentication.satisfies(profile.required_assurance))

    scope = resolve_and_validate_emergency_scope(incident, profile)
    expiry = determine_enforceable_expiry(profile)

    record_activation_and_notify(
        operator,
        incident,
        profile.version,
        scope,
        expiry
    )

    grant_or_enable_access_with_defined_controls(scope, expiry)
    track_until_revocation_and_verification_are_complete()
~~~

In implementation, handle errors at every step. If access was granted yet notification failed, do not report that the entire process never happened; record actual state, alert via an operational path, and handle per policy. If a mandatory condition cannot be guaranteed, escalate to an authorized party rather than silently dropping the condition.

## 10. Evidence and Alerting When Monitoring Infrastructure Fails

### 10.1. What Needs to Be Proven

A break-glass event should correlate:

- Emergency reason and why normal access paths were unusable.
- Policy or decision serving as the basis for access.
- Operator identity and technical account used.
- Media custodian or handover details if any.
- Authentication route, outcome, and timestamp.
- Resources, permissions, and duration.
- Key activities and modifications performed.
- End time, revocation outcomes, and restoration of backup media.

If logs show only `emergency-admin login`, individual attribution is limited. Custody records and session evidence supplement it, yet should not be described as directly authenticated personal identity if that was not actually the case.

### 10.2. Do Not Log Authentication Factors

Do not store:

- Emergency passwords.
- PINs.
- OTPs or OTP-generating secrets.
- Usable recovery codes.
- Private keys.
- Reusable tokens or cookies.

Media identifiers, method types, and authentication outcomes can be stored as needed. Data must suffice for verification without creating a secondary secret store.

### 10.3. Local Buffering and Post-Incident Forwarding

If SIEM or log collectors are unavailable, use a protected local collection mechanism restricting who can modify or delete logs, and forward upon recovery.

A self-generated hash does not prove logs were never altered if the same person can edit logs and update the hash. Integrity relies on trust boundaries and proper protections, such as independent storage or governed tamper-detection mechanisms.

If central alerts cannot be sent, a fallback route may use another prepared communication channel. Missing confirmations or missing logs must be recorded as a limitation to address, never assumed to mean "no alerts seen" equals "no usage occurred".

## 11. Scenario: IdP Outage During Identity Infrastructure Recovery

An organization uses an IdP to sign in to PAM. A configuration outage prevents the IdP from authenticating users, while components needing repair sit behind PAM-granted admin rights.

### 11.1. Unusable Design

A break-glass account was created, yet:

- It still signs in via the broken IdP.
- MFA sends push notifications only through the same affected service.
- The backup password sits solely inside an unreachable vault.
- Nobody tested the account after the latest configuration change.

Although documents state "emergency account with MFA exists", this path cannot resolve the required recovery scenario.

### 11.2. Scenario-Prepared Design

The organization prepares a fallback management route with a suitable verifier that does not require the primary IdP for the defined sign-in step. Eligible on-call responders hold authenticators enrolled for that route; backup media is managed and tested.

When the outage happens:

1. The coordinator confirms the outage falls within emergency policy scope.
2. The operator and required control participants are recorded.
3. The operator uses the fallback MFA route from a designated admin workstation.
4. Scope covers only components needed to restore identity services.
5. Systems or procedures enforce time limits per verified capability.
6. Activity is logged at operational points and notified over still-working channels.
7. Once the IdP recovers, operations closes sessions, revokes related privileges, and checks actual access.
8. Disclosed secrets are handled, logs are reconciled, and fallback readiness is re-verified.

If the fallback path lacks full session recording like normal PAM, records must clearly note that gap and what alternative evidence exists. Do not assume all primary PAM controls remain present.

### 11.3. What Must Post-Audit Answer?

- Was the normal path genuinely unusable?
- Was the activating operator in the eligible group?
- Where was MFA enforced and by what method?
- Was there out-of-scope or overtime access?
- Do unexpected privileges or credentials remain?
- Are backup media still usable for the next incident?
- Do dependencies or detection speeds need improvement?

Post-audit must record true decision and usage timestamps. Do not create a backdated approval to make the record look like routine workflow.

## 12. Drills and Acceptance Criteria

A rarely used emergency route can silently break due to network, certificate, account, device, or on-call roster changes. Therefore, test periodically and after relevant changes.

Drills should have clear scope, accountable owners, and rollback plans. Use test environments or authorized exercises, avoiding production disruption just to test an assumption.

| Drill Test | What to Prove |
|---|---|
| Primary IdP unavailable in test scenario | The fallback route designed for this outage still authenticates |
| PAM portal unavailable | Controlled fallback path actually reaches resources needing recovery |
| Unauthorized person obtains password | Cannot bypass remaining mechanisms to gain unauthorized access |
| Missing mandatory PIN or user verification | Not treated as eligible solely for having a key |
| Primary key lost or damaged | Appropriate fallback path exists without arbitrarily dropping controls |
| Revoked media or authorization | Unusable per state and enforcement capability of the route |
| Central alerting fails | Limitation detected and fallback channel used per policy |
| Expiration reached while session active | Privileges and sessions handled per published mechanism |
| Privilege revocation fails | Incomplete state, alert, and assigned owner exist |
| Central logging unavailable | Protected local evidence captured and reconciled after recovery |
| On-call or key custodian changes | Departed person loses authority; new person has valid media |
| System restored from backup | Does not silently restore previously revoked credentials or privileges |
| Drill closure | Media returned, privileges revoked, and fallback route ready again |

One successful login does not suffice for acceptance. Verify ability to operate within scope, observe usage, and terminate privileges.

## 13. Mistakes to Avoid

**Exempting all emergency accounts from MFA:** creates a high-privilege yet weaker group without evaluating each scenario. Appropriate authentication routes and authorized exceptions when genuinely needed are required.

**Using two people as another name for MFA:** confuses procedural controls with authentication mechanisms. Record evidence for each control type separately.

**Placing all media under a single dependency:** risks simultaneous loss when that exact location, device, or service fails. Distribution must match outage scenarios.

**Automatically falling back to passwords when MFA fails:** turns service errors into a protection bypass. Dedicated emergency routes with clear identity, scope, and evidence are needed.

**Using emergency accounts daily:** increases credential exposure and masks anomaly signals. Routine work should go through regular PAM flows.

**Forgetting revocation after fixes finish:** leaves usable sessions, memberships, tokens, or credentials behind. Termination must be verified at enforcement points.

**Changing only the password and calling it done:** fails to address all spawned sessions or permissions. Examine the full access lifecycle.

**Backdating approvals:** falsifies evidence. Distinguish pre-existing emergency authority from post-use review.

**Skipping re-testing after infrastructure changes:** leaves fallback routes broken unnoticed. Tie drills to major changes, not only calendar schedules.

MFA for break-glass must protect identity while still functioning in the outages it is designed to cover. A trustworthy route must prove the user is eligible, permissions are bounded, usage is observable, and resulting access has genuinely ended.
