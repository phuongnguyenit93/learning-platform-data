# Risk-Based Reauthentication in PAM

## Lesson Objectives

An administrator having signed in with MFA does not mean all of their privileged operations over the next several hours carry the same level of trust. Device state can change, a session can be hijacked, or the task can shift from reading information to revealing production administrative credentials.

**Risk-based reauthentication** is requiring fresh authentication evidence when current trust no longer satisfies the requirements of a session or action. In Privileged Access Management (PAM), this mechanism helps control when JIT privileges are activated, vaults are accessed, administrative sessions are opened, and sensitive operations are executed.

After this lesson, you can:

- Distinguish reauthentication, step-up authentication, token refresh, and authorization.
- Choose risk signals and enforcement points suited to privileged actions.
- Design freshness and assurance-level requirements for authentication evidence.
- Bind reauthentication results to the right person, session, asset, and operation.
- Handle changing risk, integration failures, active sessions, and privilege revocation.
- Verify the mechanism and retain evidence without collecting authentication secrets.

Durations, data field names, and policies in this lesson are illustrative. They are not default values of any product or universal requirements applicable to every organization.

## 1. Why Is MFA at Session Start Not Enough?

Suppose an administrator signs in to the PAM portal at 08:00 using MFA, reads reports for two hours, and then at 10:00 requests to display the password for a production database admin account.

Between those two times, any of the following may occur:

- The user stepped away while the session remained open.
- The browser or device came under unauthorized control.
- Session tokens or cookies were stolen.
- The device lost its compliant security posture.
- The user moved to an action with much greater impact.
- Permissions, approvals, or identity status changed.

A valid session at 08:00 is evidence of the state at that moment, not an unlimited guarantee for every subsequent action.

However, prompting for MFA on every click does not create good control either. It can cause disruption, condition users into routinely approving prompts, and still fail to address an already-compromised device.

The goal is to make the right decision at the point of privilege usage: proceed with existing evidence, require fresh authentication, require a stronger method, or block and handle an incident.

## 2. Concepts to Distinguish

| Concept | Question Addressed |
|---|---|
| Initial authentication | Who is creating the login session? |
| Reauthentication | Is there fresh, trustworthy evidence that the person is continuing to request the operation? |
| Step-up authentication | Does the evidence satisfy the higher assurance level required by the action? |
| Token refresh or session extension | Can the system continue representing the session under its designed lifecycle mechanism? |
| Authorization | Is this person permitted to perform this action on this asset right now? |
| Work approval | Have the need and scope been approved by an authorized party? |

Reauthentication can use the same method while generating fresh evidence. Step-up authentication can require a method meeting a higher assurance level. The two can happen together, but they are not synonymous.

Refreshing a token does not necessarily create a new interactive authentication. A new token issued from an older SSO session may still rely on an initial authentication from hours earlier.

Successful reauthentication also does not expand permissions. An administrator who proves their identity must still satisfy least privilege, approvals, JIT windows, and other access conditions.

### Brief Examples

- A user just authenticated strongly yet requests an unapproved asset: **deny permission**, do not simply prompt for MFA again.
- A user has valid permissions but authentication evidence is too old for secret checkout: **require reauthentication**, then check permissions once more before disclosure.
- A device shows clear signs of compromise: **block or isolate per policy**, do not treat a successful MFA attempt as clearing that signal.

## 3. Trust Model: User, Session, Device, and Action

Decisions should not rest solely on whether MFA is enabled for the account. Relevant dimensions must be combined:

| Dimension | Questions to Evaluate |
|---|---|
| User | Is the identity active, and are the authentication method and account state appropriate? |
| Authentication evidence | Which method was verified and when did authentication actually occur? |
| Session | Has the current session been revoked, switched subjects, or shown signs of hijacking? |
| Device | Does the device meet management, control, and security health conditions? |
| Context | Do connection source, environment changes, and behavior warrant further evaluation? |
| Action | What is the user about to do, on which asset, and how large could the impact be? |
| Permissions and approval | Are the grant, ticket, asset, and usage window still valid? |

Not every deployment has all signals. Policies must specify which signals are mandatory, which are supportive, and how missing data is handled.

### 3.1. Commonly Used Signals

Considerations may include:

- Elapsed time since the most recent authentication meeting requirements.
- Changes in device, browser, or device management state.
- Incident detection signals for the account, session, or endpoint.
- Changes in network source or estimated location.
- Accessing more sensitive asset classes than usual.
- Switching from proxied session use to directly retrieving credentials.
- Changes in permissions, approvals, or identity status.
- Failed authentication patterns or unusual authentication requests.

IP address and location are insufficient to confirm identity. NAT, VPNs, mobile carriers, or corporate proxies can cause multiple users to share an address or cause locations to shift.

Device signals also require a source and freshness. An old "compliant" record cannot substitute for current state if policy requires fresh evaluation.

### 3.2. Sensitivity of the Action

In PAM, actions may require different requirements:

| Illustrative Action | Considerations |
|---|---|
| Viewing permitted asset catalog | Sensitivity of displayed information and session conditions |
| Opening an approved log-reading session | Authentication freshness, asset, and restricted role |
| Activating production administrative privileges | Assurance level, JIT, approval, and device |
| Displaying or exporting credentials | Potential for secrets to be copied and used outside the session |
| Modifying PAM policy or approver identities | Impact on the control mechanism itself |
| Performing destructive or wide-impact operations | Permission boundaries, approvals, and separate operation controls |

Risk level is not determined solely by action name. Reading logs can expose sensitive data; a role named `support` can hold broad permissions. Actual permission and data mappings must be understood.

## 4. Policy Design: Continue, Reauthenticate, Step Up, or Block

A reference decision model:

```text
Privileged action request
           |
           v
Check identity, permissions, approvals, and mandatory conditions
           |
           +--> Invalid / prohibitive condition --> Deny and handle appropriately
           |
           v
Evaluate risk and authentication evidence
           |
           +--> Sufficient freshness and assurance --> Allow checked scope
           |
           +--> Lacks freshness --> Reauthenticate
           |
           +--> Lacks assurance level --> Step up with appropriate method
           |
           +--> Cannot meet conditions --> Deny / designed handling path
```

After reauthentication or step-up, conditions that may have changed must be re-checked before executing the action.

### 4.1. Do Not Let Scores Override Prohibitive Conditions

A risk model or rule set can assist decisions. However, prohibitive conditions such as a locked account, expired grant, or confirmed compromised device should not be "neutralized" by other favorable signals.

If scoring is used, understand signal sources, update frequency, and model limits. Avoid displaying a seemingly precise number if the organization cannot explain which action it drives.

### 4.2. Descriptive Policy Example

```yaml
action_policy:
  action: reveal_production_credential
  prerequisites:
    active_identity: true
    valid_approval: true
    active_jit_grant: true
    managed_device_required: true
    confirmed_compromise: deny
  authentication:
    required_assurance: phishing_resistant_mfa
    maximum_authentication_age_seconds: 120
  result_scope:
    bind_to_subject: true
    bind_to_session: true
    bind_to_credential_reference: true
    bind_to_action: true
    single_use: true
  final_check:
    revalidate_authorization: true
    revalidate_risk_conditions: true
```

This describes policy intent, not a schema loadable into a product. The 120-second threshold is an example assumption, not a universal standard.

If no method or execution path satisfies policy, explicitly treat the action as not yet permitted. Do not automatically downgrade the requirement to another method solely because an integration lacks support.

## 5. Authentication Freshness and Assurance Level

### 5.1. Measuring the Age of the Actual Authentication

Authentication age can be expressed as:

```text
authentication_age =
    server-side decision time
    - trustworthy authentication timestamp satisfying required method
```

Access token issuance time, cookie refresh time, or page reload time are not fresh authentication timestamps by themselves.

When integrating with an IdP, PAM needs a clear contract on evidence semantics: which subject authenticated, when, by what method, and for which intended recipient. PAM must verify evidence from a trusted source rather than accepting a browser-submitted value.

If the IdP returns an old SSO session without sufficiently fresh evidence, the reauthentication requirement has not been met even if the user returned to the PAM UI successfully.

### 5.2. Assurance Level Must Match the Method

Do not merely check an "MFA enabled" label. It is necessary to know whether the relevant authentication used an accepted method.

Phishing-resistant methods can reduce the risk of authentication evidence being used at a spoofed service. However:

- Not every form of MFA has the same phishing resistance.
- A strong method does not make a compromised device safe.
- Authentication evidence for a service is not implicitly approval for a specific business operation.
- Binding between user, device, and session depends on the method and integration design.

Measures such as number confirmation in notifications can reduce certain approval mistakes, but should not automatically be viewed as equivalent to all phishing-resistant methods.

The organization must map IdP-verified methods to PAM policy requirements. Do not infer assurance levels from arbitrary display names or client-supplied flags.

### 5.3. Recent Authentication Does Not Have Global Effect

A user who just authenticated to open a log-reading session does not necessarily meet the policy for revealing an administrative password or modifying vault configuration.

Authentication evidence may be reused within a defined scope and timeframe to avoid unnecessary disruption. The decision to allow an action must still be evaluated separately.

Do not store a blanket `mfa_ok=true` flag indefinitely and apply it across all assets, sessions, and actions.

## 6. Binding Reauthentication to the Exact Action

If reauthentication is decoupled from the pending operation, a situation can arise where the user authenticates for one action while the system executes another.

A reference flow:

1. The user requests a specific action.
2. The server evaluates permissions and risk, determining reauthentication is needed.
3. The server creates a time-bounded pending context with user, session, asset, and action.
4. The user is directed to a trusted authentication mechanism.
5. The server verifies the authentication result and links it back to the exact pending context.
6. The server re-evaluates current permissions, approvals, and risk.
7. Execute only the bound action, within the permitted scope and window.
8. Record the outcome and consume single-use permission if required by policy.

Pending context should be managed server-side or protected by an equivalent mechanism. Do not trust the asset, role, or action merely because they appear in parameters returned from the browser.

### 6.1. Required Bindings

| Binding | Purpose |
|---|---|
| Right subject | User A's result cannot be used for User B |
| Right session | Reduces transferring results to another unauthorized session |
| Right asset and action | Prevents using log-reading authentication to reveal another secret |
| Right request scope and version | Does not apply to modified contents |
| Short lifetime per policy | Limits using a stale result |
| Unique correlation ID or challenge | Ties response back to the pending request |
| Replay prevention when needed | Prevents re-executing a single-use action |
| Right issuer and audience | Rejects evidence intended for another service |

The bindings above must be enforced using the system's appropriate protocols and libraries. Do not invent custom cryptographic algorithms merely to implement a reauthentication flow.

If transaction-content approval is required, corresponding display and content-binding design is necessary. A single touch on an authenticator does not prove the user saw and agreed to the full underlying administrative command.

### 6.2. Final Check Before Execution

While the user authenticates, a ticket may be canceled, a grant may expire, or a device alert may fire. Therefore, a successful authentication result is only one input to the final decision.

For example:

```text
Valid authentication result?
  -> Pending context matches person, session, and action?
  -> Result still fresh and meets assurance level?
  -> Request, grant, approval, and device conditions still valid?
  -> No new prohibitive conditions?
  -> Execute exact action and record outcome.
```

If conditions have changed, deny or re-prompt per policy. Do not "complete it for the user" by skipping the final check just because they went through an MFA step.

### 6.3. Asynchronous Actions and Partial Failures

A provisioning task may be queued after reauthentication and run minutes later. The task must verify conditions remain valid when privileges are actually granted.

Do not let a queue become a way to extend short-lived authentication evidence indefinitely. If a specific task must be allowed to run later, execution scope and time limits must be clearly defined.

Handle duplicate responses, dropped connections, and retries so they do not create extra grants or unintentionally re-expose secrets. Consuming a single-use result and operating on another system may not sit inside one atomic transaction; appropriate state and reconciliation mechanisms are needed.

## 7. Enforcement Points in PAM Architecture

Reauthentication must be checked where actual actions are controlled, not only where prompts are displayed.

| Enforcement Point | Example Control |
|---|---|
| Vault API or service | Check before revealing or issuing a credential |
| JIT provisioning mechanism | Check before creating a grant or adding a temporary role |
| Session broker/gateway | Check before opening or elevating a session |
| PAM admin portal | Check before modifying configurations, roles, or policies |
| Restricted admin endpoint | Check before special actions if supported by architecture |

If the UI prompts for MFA yet an API can be called directly without equivalent checks, the control can be bypassed.

An unintegrated target system does not automatically know a PAM session needs reauthentication. An enforcement bridge such as a gateway, agent, grant mechanism, or target-side policy is required.

### 7.1. Active Sessions and Shifting Risk

Re-evaluation can run on events or at checkpoints rather than solely on a fixed schedule. However, "continuous monitoring" does not mean every protocol supports pausing individual commands to prompt for MFA.

For active sessions, policy should specify:

- Can subsequent sensitive actions be blocked?
- Can the session be paused or disconnected via the broker?
- Do processes or connections on the target machine continue after disconnection?
- Which grants, tokens, or credentials need additional revocation?
- Who handles it if an in-progress operation could impact the service?

Disconnecting does not automatically roll back changes or stop all background tasks. A way to check and handle target impact is needed.

### 7.2. Service Accounts and Unattended Jobs

Do not attach an administrator's interactive MFA flow to every machine task only to end up sharing OTPs or keeping user sessions alive indefinitely.

Workload identities need their own appropriate authentication, authorization, credentials, and lifecycle mechanisms. When a human requests or modifies a privileged task, reauthentication can be checked for that human's action; the task's permissions must still be narrowly bounded and separately controlled.

## 8. Outages, Recovery, and Emergency Paths

### 8.1. IdP or Risk Service Unavailable

Behavior must be designed by action type. For an action requiring fresh authentication evidence, an authentication service failure cannot be treated as a reason to automatically allow it.

If a mandatory risk signal is missing, the system must reflect an ineligible state or apply an approved handling path. Delayed supporting signals can be handled differently, provided rules on freshness and limits exist.

Do not assume that when a supporting service disconnects, all administrative activity must always halt or always continue. Decide in advance by privilege type, risk level, and safe operational capability.

For active sessions, behavior when a dependency fails must also be defined and tested: blocking elevation, restricting actions, alerting operators, or terminating under designed conditions.

### 8.2. Lost Authentication Factors

Recovery workflows must verify users with an appropriate method and accountable owners. If a single helpdesk call can disable MFA without adequate controls, attackers will target that path.

Enrolled and properly governed backup methods can be prepared. When a factor is lost or suspected of exposure, handle related credentials, sessions, or devices per policy.

Do not put OTPs, recovery codes, or private keys into tickets. Do not share another administrator's factor to get work done.

### 8.3. Emergency Access

Emergency paths must be designed and tested beforehand, with activation conditions, accountable owners, scope, time limits, and evidence protection.

An emergency path may apply different conditions when authentication infrastructure suffers an outage, yet it must accurately record that it was used. Do not mark it as a standard policy authentication if corresponding evidence does not exist.

After use, review activity, revoke temporary privileges, handle necessary credentials, and inspect remaining sessions or access traces.

### 8.4. Limiting Prompts and Preventing Habitual Approvals

Authentication prompt frequency needs limits and proper explanations. Users should see which action needs authentication, the related asset, and how to handle prompts they did not initiate.

Unexpected repeated prompts can be a signal warranting investigation. Do not keep sending notifications endlessly until the user approves.

Disruption can be reduced by reusing sufficiently fresh evidence within permitted scopes, grouping logical steps, and avoiding duplicate challenges. This must preserve action bindings and policy conditions rather than turning into one authentication for all privileges.

## 9. Practice Scenario: From Reading Logs to Checking Out a Credential

### 9.1. Context

Ha signs in to PAM from a managed admin workstation. The illustrative policy states:

- Opening a log-reading session requires appropriate authentication evidence no older than 15 minutes.
- Revealing a production admin credential requires an accepted phishing-resistant MFA method and a qualifying authentication no older than two minutes.
- Checkout still requires valid approval and an active JIT grant.
- A confirmed device compromise signal blocks privileged actions per policy.
- All authentication results for single-use actions must bind to the exact context.

These thresholds serve the scenario only, not general recommendations.

### 9.2. Timeline

| Time | Event | Appropriate Decision |
|---|---|---|
| 09:00 | Ha authenticates using a policy-compliant method | Create session and store trustworthy authentication evidence |
| 09:04 | Opens an approved log-reading session | Evidence still fresh; check permissions and remaining conditions |
| 09:25 | Requests to display a production credential | Require reauthentication because action freshness is not met |
| 09:26 | Reauthentication succeeds | Do not reveal immediately; check current context and conditions |
| 09:26 | Discovers approval was just canceled | Deny checkout despite authentication just succeeding |
| 09:35 | New valid request is processed | Re-evaluate per new state and deadlines |
| 09:36 | Confirmed device compromise signal arrives | Block action; handle sessions and grants per incident procedure |

At 09:26, Ha proved her identity with fresh evidence yet was no longer authorized to check out the credential. Authentication and authorization answer two different questions.

### 9.3. Variant: Swapping Credentials After Challenge Creation

Ha initiates reauthentication for credential A, but before returning the result, the browser sends a request changing the target to credential B.

The server must reconcile against the bound context. The result for A must not unlock checkout of B unless evaluated and handled appropriately.

Use secret or asset reference IDs; never pass actual credential values in parameters, messages, or logs.

### 9.4. Variant: Second Tab and Duplicate Results

Ha opens two tabs both requesting checkout. If policy is single-use, each action must have a deterministic state; duplicate responses or page reloads must not cause unintended extra disclosures.

If policy permits one authentication to satisfy multiple actions within a brief window, each action must still pass permission, target, and risk checks. Reusing evidence must be a bounded rule, not an accidental side effect of caching.

### 9.5. Variant: Device No Longer Meets Conditions

After successful MFA, the workstation loses compliant status. Prompting for MFA again does not make the machine compliant.

Require using a permitted path or device, or apply an emergency path if eligible. If incident indicators exist, handle them per severity rather than instructing the user to repeatedly sign in again.

## 10. Evidence to Retain

A decision record should correlate:

```text
Action request
  -> Permission state, approvals, and risk signals
  -> Policy and reason reauthentication was required
  -> Challenge context
  -> Authentication outcome from trusted source
  -> Final check
  -> Allow or deny
  -> Grant/session/operation and revocation results when applicable
```

Useful fields include:

- User, session, request, asset, and action identifiers.
- Decision timestamp, policy, and applied reason.
- Actual authentication timestamp, verified method class, and evidence source.
- Required risk signals along with timestamps or freshness.
- Context and result correlation IDs, expiration, consumption state.
- Final authorization check result and denial reason if any.
- Grant ID, PAM session ID, or actual operation ID for reconciliation.

Do not log OTPs, session cookies, access tokens, recovery codes, or secret contents. If a reference to sensitive evidence must be stored, protect it and restrict access appropriately.

Location, device, and behavioral signals may involve personal data. Collect only necessary data with clear purpose and retention lifecycles.

Evidence of "reauthentication succeeded" does not prove a command ran. Logs at the enforcement point are needed to know whether the action was allowed and actually executed.

### Operational Metrics

Track the percentage of sensitive actions evaluated, authentication prompt counts by action type, integration errors, signal latency, cancellation rates, duplicate responses, and blocks occurring after successful authentication.

Evaluate both user disruption and accurate blocking capability. Do not reduce challenge counts by extending timeouts or lowering assurance without reviewing impact.

## 11. Verifying the Mechanism Before Production

Test within authorized environments, accounts, and assets.

| Test | Expected Outcome |
|---|---|
| New token issued from old authentication session | Not treated as fresh authentication without qualifying evidence |
| Browser submits self-asserted timestamp or MFA flag | Not used as trusted grounds |
| User has permissions but evidence is too old | Reauthentication required per policy |
| Fresh evidence with insufficient method | Not allowed based on freshness alone |
| Strong authentication yet missing approval | Action denied |
| Grant expires during authentication | Final check blocks operation |
| Asset or action modified after context creation | Old result cannot be used for new scope |
| Result meant for another person, session, or audience | Rejected |
| Single-use result replayed | Creates no additional impact beyond policy |
| API called directly bypassing UI | Equivalent checks still enforced |
| Compromise signal arrives after MFA but before operation | Prohibitive condition applied at final check |
| Authentication service or mandatory signal fails | Requirement is not silently skipped |
| Challenge canceled or allowed to expire | Action remains unpermitted |
| Session disconnected due to risk | Inspect related grants, tokens, and target state |
| Legacy protocol session does not support per-action blocking | Apply designed feasible control path rather than assuming nonexistent capability |

Also test valid flows to avoid making procedures unusable. When a control is not yet supported by a protocol or product, document the limitation and address it architecturally before claiming the goal is met.

## 12. Common Mistakes

**Checking only whether MFA is enabled on the account.** Enrollment status does not prove the current request has sufficiently fresh and strong evidence.

**Treating token age as authentication age.** Tokens can be refreshed from an old session. A meaningful authentication timestamp confirmed by a trusted source is required.

**Prompting for MFA on every anomaly signal.** Strong compromise indicators or prohibitive conditions require blocking and appropriate incident handling.

**Controlling only the UI.** Actual actions via APIs or other administrative channels must face equivalent conditions.

**Using reauthentication in place of approval or JIT.** A user who authenticates successfully still needs the right permissions, right asset, and right work window.

**Keeping a generic authentication result for all actions.** Scope and expiration are needed, along with authorization checks for each operation.

**Assuming disconnecting a session completes revocation.** Tokens, grants, or target-side tasks may require separate handling.

**Disabling MFA when helpdesk faces difficulties.** Recovery and emergency access must be designed paths with clear accountability and evidence.

## 13. Self-Check

1. How does reauthentication differ from refreshing an access token?
2. If evidence is fresh yet the method is weaker than required, can a credential be checked out?
3. Why does successful reauthentication not replace privilege approval?
4. What bindings are needed so a result for asset A cannot be used for asset B?
5. Can a confirmed compromised device become trustworthy again through MFA alone?
6. Why must permissions be re-checked after the user completes a challenge?
7. Does disconnecting a PAM session guarantee all tasks on the target machine stop?
8. Which authentication data should not be written into logs?

### Reference Answers

1. Reauthentication produces fresh evidence satisfying requirements; a new token may simply result from extending an old session.
2. No. Both freshness and the appropriate assurance level are required.
3. Authentication proves identity; approval and authorization decide the scope of work permitted.
4. Subject, session, asset, action, scope, expiration, and consumption state of the context.
5. No. Device posture and incident handling must be addressed per policy.
6. Grants, tickets, identity, or risk may have changed during authentication.
7. No. Connections, processes, tokens, and permissions remaining on the target must be checked.
8. OTPs, tokens, cookies, passwords, private keys, recovery codes, and similar secrets.

## Conclusion

Risk-based reauthentication enables PAM to demand appropriate authentication evidence at the moment special privileges are used. The value of the mechanism lies in accurately assessing the action, understanding freshness and assurance levels, binding outcomes to context, and re-checking conditions before execution.

When combined with least privilege, JIT/JEA, vaults, session controls, and verifiable revocation, reauthentication becomes part of a verifiable privilege lifecycle. It supports trust decisions when needed while keeping permissions, approvals, and system state conditions in force.
