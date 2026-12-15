# Step-Up Authentication

## Lesson Objectives

In Privileged Access Management (PAM), **step-up authentication** is requiring additional authentication evidence when the current context does not yet satisfy the conditions for a privileged action. The system may need a stronger method, a more recent authentication, or both before permitting opening an administrative session, retrieving credentials, or modifying policies.

Step-up does not grant new permissions simply because the user completes a challenge. It proves an authentication condition so the system can continue checking permissions, approvals, and work scope.

After this lesson, you can:

- Distinguish step-up, reauthentication, MFA, and access approval.
- Choose points to require step-up in the lifecycle of a PAM session.
- Verify evidence from an Identity Provider (IdP) server-side.
- Bind outcomes to the right identity, session, and action.
- Handle expiration, context changes, retries, and IdP errors without creating bypass paths.
- Build test cases and audit evidence for step-up flows.

## 1. Already Signed In — Why Authenticate Further?

A login session sufficient to view an asset catalog may not suffice to retrieve a production admin password. There are two different questions:

1. **Assurance level:** does the method used meet the requirement for the sensitive action?
2. **Freshness:** is that evidence still close enough to the time of execution?

Someone may have just signed in with a method that does not meet production requirements. Conversely, they may have used a strong method hours earlier, while policy requires fresh authentication before a special operation.

| Current Session | Operation Requirement | Action Potentially Needed |
|---|---|---|
| Recent but insufficient method | Higher-assurance method | Step-up in authentication level |
| Appropriate method but too old | Authentication close to operation time | Reauthentication per policy |
| Lacks both level and freshness | Both conditions | Step-up with appropriate method and fresh evidence |
| Sufficient level and still fresh | No additional conditions | Can be reused within policy-permitted scope |

A system may use the term "step-up" for both raising the level and refreshing authentication. In design, explicitly document which property is being requested rather than having only a generic `mfa_done=true` flag.

### End-to-End Example

Lan signs in to PAM to view assets she is permitted to manage. Lan then requests to open a production operational session with a restricted role for 15 minutes.

The illustrative policy requires:

- Lan is eligible to request the role.
- The request has been approved with the proper scope.
- The authentication method meets the group of methods accepted by the organization for production.
- Evidence satisfies freshness requirements at session launch time.
- Target permissions are strictly the approved operational role.

Completing step-up does not turn the operational role into full-system administrative privileges and does not replace JIT duration limits.

## 2. How Step-Up Differs from MFA and Approval

**MFA** concerns combining independent authentication factors by design. **Step-up** concerns when the system demands evidence meeting higher or fresher conditions.

Adding another screen does not automatically add a factor. Re-entering a password and then answering a security question can still rely solely on things the user knows. An integrated multi-factor method can satisfy requirements without two separate screens.

**Reauthentication** is authenticating again. If reauthentication uses a method that does not meet conditions, it does not satisfy a step-up requiring a higher assurance level.

**Approval** is the decision authorizing a task or privilege scope. An approver may allow Lan to restart a service; Lan still must fulfill authentication conditions. Conversely, Lan may complete MFA yet lack approval to access the asset.

**Authorization** decides whether a specific action is allowed. The step-up outcome is one input to authorization, not a blanket administrative pass.

## 3. Where to Require Step-Up in PAM

Points commonly worth considering include:

- Opening an SSH, RDP, or web console session to sensitive assets.
- Checking out or revealing a credential from the vault.
- Requesting high-impact JIT roles.
- Transitioning from routine operations to changing IAM or security configurations.
- Modifying authentication methods, enrolling new authenticators, or editing recovery mechanisms.
- Extending or expanding access scope when policy requires fresh checks.
- A significant context change within an existing session.

Do not place all step-up only at the initial login screen. A long time may elapse between sign-in and privilege usage, and requested permissions may change.

### Choosing Enforceable Boundaries

If PAM only brokers opening an administrative session, it can check step-up before opening the session. However, it may not understand every button click or command inside the session to require additional authentication per operation.

To require step-up on an action inside a console, integration is needed at the application or an enforcement point that actually recognizes and blocks that action. It cannot be guaranteed merely by recording the session or hiding a button in the UI.

With a command broker or administrative API having well-defined operations, checks can run before each sensitive action group. With an arbitrary shell using a broad admin account, per-operation control capability differs substantially.

## 4. Defining Authentication Requirements Before Creating a Challenge

Policies should describe verifiable attributes:

| Attribute | Question to Answer |
|---|---|
| Accepted method | Which methods satisfy the required assurance level? |
| Freshness | How long is relevant evidence accepted? |
| Identity | Which PAM user must the result belong to? |
| Scope | Used for a single action or a bounded set of operations? |
| Validity window | Until when can the step-up result be used? |
| Usage count | Single-use or reusable per policy? |
| Additional conditions | Are device posture, grants, approvals, or work windows required? |

Durations in this lesson are examples, not mandatory thresholds for all implementations.

### Stronger Methods Must Be Clearly Defined

The organization must map IdP methods to levels PAM understands. Do not treat every `MFA` field from every IdP as synonymous.

OTP increases protection over password-only, yet can still be phished on a spoofed page and relayed. Context-free push confirmations risk approval via user fatigue or confusion. Methods bound to the verifier, such as appropriate WebAuthn implementations, have stronger phishing-resistance properties than relayable code mechanisms.

Still, a technology name does not describe the entire assurance level. Examine configuration, user verification, device/authenticator management, syncing, enrollment, and recovery. Do not automatically conclude a method meets all requirements merely because "passkey" or "hardware" appears in its name.

### Recovery Must Not Weaken Privileged Flows

An account using a strong method that can swap methods via an easily compromised email link still has a significant weakness.

When an authenticator is lost, apply a recovery workflow with appropriate verification and controls. Do not automatically switch administrators to a weaker method merely to resolve a step-up error. If exceptions exist, they must be dedicated, controlled flows with scope, expiration, and evidence.

## 5. Enforcement Architecture

```mermaid
sequenceDiagram
    participant U as User
    participant P as PAM
    participant I as Identity Provider
    participant B as Provisioning Broker
    participant T as Target System

    U->>P: Request privileged operation
    P->>P: Check identity, scope, and approval
    P->>P: Determine step-up conditions
    P-->>U: Initiate additional authentication flow
    U->>I: Authenticate per requirements
    I-->>P: Outcome via configured protocol
    P->>P: Verify outcome and context bindings
    P->>P: Re-check permissions and expiration
    P->>B: Authorize scoped operation
    B->>T: Grant privilege or open bounded session
    T-->>B: Result
    B-->>P: Execution status
    P-->>U: Operation result
```

The diagram illustrates logic; specific redirects and token exchanges depend on the protocol. PAM must verify results from the IdP using the proper integration mechanism, never trusting a JavaScript message from the browser saying "MFA completed".

The broker must also verify authoritative decisions. Do not allow calling a session-open API directly to bypass steps required by the PAM UI.

## 6. Verifying Evidence from the IdP

An authentication outcome is only valid when PAM knows it was produced by a trusted party, intended for the right application, still valid, and bound to the ongoing flow.

Depending on the protocol used, the system must perform corresponding checks such as:

- Signature or message authentication mechanism and issuer.
- Audience or application permitted to use the outcome.
- Validity window and timing constraints.
- Request-response binding, anti-forgery, and replay protection.
- Accurate identity mapping to the requesting PAM user.
- Whether authentication context and method meet policy.
- Whether freshness of relevant evidence is proven.

### Do Not Trust Client-Submitted MFA Flags

Data such as `mfa=true`, `assurance=high`, or `verified_at` in browser payloads holds no inherent validity. Clients can alter them.

PAM uses only verified evidence from the IdP or state created and protected by the server itself after verification. Frontend code can drive the user experience, but it must never decide eligibility to grant privileges.

### Distinguishing Token Issuance Time from Authentication Time

Integrations contain claims such as `iat`, `auth_time`, `acr`, and `amr`, which must not be used interchangeably at will:

| Data | Meaning to Examine | What Cannot Be Automatically Inferred |
|---|---|---|
| Token issuance time, e.g., `iat` | When the token was issued | The user just completed fresh authentication |
| Authentication time, e.g., `auth_time` | Authentication timestamp per IdP/protocol semantics | Every factor needed for the operation was just performed |
| Authentication context, e.g., `acr` | Context class or level defined by the integration | An arbitrary label always equals the level PAM requires |
| Method, e.g., `amr` | Methods the IdP reports were used | Sufficient alone to conclude assurance level, factor independence, or per-factor freshness |

Not every response includes all fields. Integrations require agreement and semantic testing, especially when intermediary IdPs or multi-hop federation are involved.

A recently refreshed token may still rely on an older authentication. If policy demands fresh evidence of a specific method, ensure the IdP provides and enforces that exact requirement rather than relying solely on when the new PAM session was created.

### Sending a Request Does Not Prove It Was Satisfied

Requesting reauthentication or authentication context in a protocol is an input to the IdP. PAM must still verify the returned outcome.

For example, a setting forcing a login prompt to appear does not necessarily enforce the required method. A parameter requesting freshness is only useful when the IdP supports it and the outcome carries evidence PAM can verify.

If the outcome is insufficient, refuse to proceed with the operation and record the appropriate reason. Do not mark it successful simply because the user returned from the IdP page.

## 7. Binding to the Right Person, Session, and Action

### Same Identity

The step-up outcome must belong to the exact subject requesting privileges in PAM. If Lan initiates the flow while the browser holds an IdP session for another administrator, that other person's authentication must not elevate Lan's session.

Use authoritative identifier mapping per integration rather than comparing only display names or emails. With multiple issuers or federation, distinguish namespaces and subject mapping rules.

If an account switch occurs, the system must stop or require an explicit sign-in flow per design. Do not silently switch subjects while keeping the previous user's request and approval.

### Same Session Context

A challenge should bind to the initiating PAM session, identity, expiration, and pending state. A callback from another tab or an old flow must not elevate all sessions of the user.

Single-use results must be consumed server-side. A `used=true` parameter in the browser does not prevent replay.

Request and callback anti-forgery must follow the implemented protocol. Mechanisms such as `state`, `nonce`, or PKCE serve distinct roles in appropriate integrations; do not treat any single parameter as a solution for every attack type.

### Same Action Scope

For sensitive operations, verified evidence can be bound to:

- Action ID.
- Locked-in asset or asset set.
- Role and permissions to be granted.
- Request or approval version.
- Allowed execution window.
- A reference to immutable operation contents.

For example, step-up for `open-session` on `billing-prod-01` must not be usable to check out passwords for all assets.

If the payload changes after authentication completes, scope must be re-verified. Changes that increase privilege, alter targets, or extend duration must not inherit evidence bound to older contents.

### Authentication Does Not Equal Transaction Signing

Seeing an asset name on a PAM page and completing a phishing-resistant method does not prove the authenticator displayed and signed the exact business details.

PAM can bind a challenge to server-side operation state to prevent context misuse. If transaction confirmation with proof that the user verified those exact contents over a trusted channel is needed, that capability must be specifically designed. Do not attribute transaction confirmation properties to ordinary MFA attempts.

## 8. State Model for Step-Up

```text
ACTION_REQUESTED
    -> AUTHORIZATION_PRECHECK
    -> STEP_UP_PENDING
    -> STEP_UP_VERIFIED
    -> FINAL_AUTHORIZATION_CHECK
    -> EXECUTING
    -> COMPLETED

STEP_UP_PENDING -> FAILED / EXPIRED / CANCELLED
STEP_UP_VERIFIED -> EXPIRED / INVALIDATED
EXECUTING -> FAILED / OUTCOME_UNKNOWN
```

This is an illustrative model. A real system may split states further, yet must maintain these principles:

- While awaiting authentication, the sensitive operation is not yet executed.
- Failure or expiration never falls through to an allow flow.
- Authorization and scope conditions are re-checked after authentication.
- Expired evidence is not extended simply because the user refreshes the page.
- When the outcome on the target is unknown, an unsafe change is not automatically retried.

### How Can Verified Evidence Be Stored?

A server-side record might look like:

```yaml
# Illustrative data model, not product configuration.
step_up_id: stepup-example-72
actor_reference: principal-example-lan
pam_session_reference: session-example-18
action_reference: action-example-901
action_version: 2
scope_reference: scope-example-901-v2
verified_assurance: production-accepted-method
evidence_reference: evidence-example-72
verified_at: "2026-01-01T08:00:00Z"
usable_until: "2026-01-01T08:02:00Z"
usage: single_use
state: VERIFIED
```

Two minutes here is only an example of how long the result may be used to initiate the action. It does not mean the production session must be two minutes long or that every operation is allowed during those two minutes.

If passed via token rather than kept strictly server-side, integrity, audience, purpose, lifetime, and replay protection must be safeguarded as required. A signed token is not automatically encrypted; do not stuff secrets or sensitive data into payloads merely because users cannot forge the signature.

## 9. Three Time Limits That Must Be Separated

| Time Limit | What Does It Bound? | Illustrative Example |
|---|---|---|
| Maximum age of authentication evidence | How old relevant authentication may be | Must meet freshness conditions at activation time |
| Step-up result validity | Until when verified result can execute | Two minutes, single use |
| Grant or privileged session duration | How long granted access lasts | Operational session up to 15 minutes within approved window |

Do not use one number for all three. Being permitted to open a session after step-up does not allow the session to outlive JIT or approval limits.

An unexpired step-up result also does not override a newly suspended account, a canceled request, or an expired approval. The final decision must combine current conditions.

At grant time, the final deadline may need to be the earliest among the work window, policy grant limit, and approved scope. Authentication evidence does not automatically extend any deadline.

## 10. Server-Side Enforcement Pseudocode

```text
function request_privileged_action(actor, session, action_input):
    action = normalize_and_store_action(action_input)

    require actor_can_request(actor, action)
    require approval_is_valid_for(action)

    requirement = policy_authentication_requirement(action, current_context)

    if not current_evidence_satisfies(session, requirement):
        challenge = create_bound_challenge(
            actor, session, action.version, action.scope, requirement
        )
        return STEP_UP_REQUIRED(challenge.reference)

    return execute_after_final_check(actor, session, action)

function complete_step_up(callback):
    evidence = verify_identity_provider_result(callback)
    challenge = load_and_validate_pending_challenge(callback)

    require evidence.maps_to(challenge.actor)
    require evidence.satisfies(challenge.requirement)
    require challenge.belongs_to_current_session
    require challenge.not_expired

    record_verified_result(challenge, evidence)
    return READY_FOR_FINAL_CHECK

function execute_after_final_check(actor, session, action):
    require current_request_version_matches(action)
    require current_authorization_and_approval_pass(actor, action)

    proof = load_bound_authentication_result(actor, session, action)
    require proof.satisfies_current_requirement
    require proof.not_expired
    require proof.not_used_when_single_use

    reserve_execution_once_and_consume_proof(proof, action)
    return broker_execute_with_reconciliation(action)
```

The pseudocode omits protocol and transaction details. An actual implementation must define how state checking, evidence consumption, and task initiation occur consistently.

Do not consume evidence and then let the client arbitrarily choose a new action. Do not accept a self-asserted header claiming another backend completed step-up without inter-service authentication and binding mechanisms.

### Retries and Unknown Outcomes

If the provisioning command reached the target but the response was lost, the user may retry. An execution ID or equivalent mechanism is needed for reconciliation to avoid creating two grants.

Single-use evidence already consumed must not automatically reopen. The system can let the user view the status of the existing task; if a new action must be created, apply appropriate authentication and authorization checks.

## 11. Scenarios in PAM

### Opening a Production Session

Lan has an approval, but her authentication evidence is too old. PAM requires step-up, verifies the outcome, confirms the approval is still valid, and opens a session with a restricted role.

If Lan abandons the challenge, the production session is not opened. The normal PAM session may continue with lower privileges if design permits, but it must not be treated as meeting production conditions.

### Revealing a Password from the Vault

Viewing a password is an action where a secret leaves the vault boundary. Step-up before display can reduce risk from an unattended web session, yet it cannot un-reveal information the user has already seen.

Combine authentication conditions with narrow checkout permissions, business justification, lease durations, auditing, and appropriate credential rotation workflows. Where possible, brokering sessions without exposing secrets serves needs differently from revealing passwords.

### Modifying Recovery Methods

This operation can affect all future authentications. Do not require reauthentication using only the very weak recovery mechanism being changed and assume that suffices.

Apply policies protecting enrollment and replacement of methods, change notifications, support accountability, and verification conditions suited to privileged accounts.

### Automated Tasks and Service Accounts

Do not force a background job to approve a push notification on behalf of a human. Workloads need machine identities, narrow permissions, and lifecycle-controlled credentials.

If a human initiates a privileged job, step-up may be required at approval or job submission. When the job later runs, the execution system must verify valid authorization and use the workload identity as designed, rather than storing a human interactive token for indefinite replay.

## 12. Errors, Limits, and Recovery Paths

### IdP Unavailable

Do not grant new privileges simply because step-up could not be completed. Display actionable errors and keep operation states clear.

For already-open sessions, establish separate policies on continuation, re-evaluation, and revocation. Do not automatically extend existing grants because the IdP failed.

A break-glass path, if needed, must be pre-designed with permissions, time limits, accountable owners, and post-audit. It is not a silent fallback to password-only.

### Users Prompted Repeatedly

This may stem from misconfigured method mappings, evidence lacking appropriate timestamps, federation flows dropping context, or results not binding to the right session.

Limit retry loops and provide support error codes. Do not resolve it by turning off conditions for all production assets. Avoid displaying internal error messages containing tokens or full IdP responses.

### Multiple Challenges and Push Confirmations

Rate-limit requests, tie them to user-initiated actions, and provide understandable context. Do not loop endlessly without confirmation.

Teach users to deny challenges they did not initiate and report them through support channels. Measures such as context display or number matching can reduce some mistakes, yet must not be treated as equivalent to all phishing-resistant properties.

### Browser or Application Session Hijacked

Step-up does not fix every endpoint risk. Malware on the machine or stolen session cookies remain issues to address.

Combine session cookie protection, XSS/CSRF defenses, device controls, session durations, and revocation. Do not let a single step-up open a broad privileged session that persists too long, as that creates opportunity for post-authentication session reuse.

## 13. Audit and Data to Protect

Events to record include:

- Which action triggered the step-up requirement.
- Level and freshness requirements per policy version.
- Challenges created, expired, canceled, or failed.
- Outcomes verified for which subject and scope.
- Reasons conditions were not met using appropriate codes.
- Actions or grants that consumed the evidence.
- Evidence invalidation when context changed.
- Related grant, session, and revocation outcomes.

```json
{
  "event_type": "pam.step_up.verified",
  "actor_reference": "principal-example-lan",
  "session_reference": "session-example-18",
  "step_up_reference": "stepup-example-72",
  "action_reference": "action-example-901",
  "action_version": 2,
  "scope_reference": "scope-example-901-v2",
  "policy_version": "pam-auth-example-v3",
  "verified_context": "production-accepted-method",
  "result": "accepted"
}
```

This is illustrative data. Do not log OTPs, private keys, recovery codes, intact tokens, or session cookies. Technical records should use references and reason codes rather than copying full authentication payloads.

Restrict viewing permissions on method and device details, as they can be sensitive data. Protect log integrity and preserve correlation from challenge -> outcome -> action -> target privilege.

Having a successful authentication event does not prove the operation was executed. Having a session-open event does not prove every internal modification had separate step-up. Reports must stay strictly within the scope of the evidence.

## 14. Practice Exercise and Verification Criteria

Use a lab environment with a test IdP, individual identities, and simulated assets. Prepare a regular read action, a privileged session-open action, and a simulated secret-checkout action.

### Exercise Policy

Clearly define:

- Which methods or contexts are accepted for each action.
- What evidence proves freshness.
- Challenge expiration and result validity.
- Single-use scope or reuse conditions.
- Rules when the action changes or approval expires.
- Behavior when the IdP fails or responses lack mandatory data.

### Cases to Verify

| Case | Operation | Expected Result |
|---|---|---|
| Eligible session | Appropriate evidence still fresh within permitted scope | No unnecessary re-prompting; authorization still checked |
| Insufficient method | Fresh authentication not meeting requirements | Privileged session cannot be opened |
| Stale evidence | Appropriate method from earlier | Refresh required per policy |
| New token from old session | Refresh token without required fresh authentication | Freshness not inferred solely from token issuance time |
| Wrong identity | Challenge completed with another account | Does not elevate initial requester's session |
| Spoofed response | Client sends `mfa=true` or modifies claims | Not treated as authoritative evidence |
| Replay | Reuse a single-use result | Denied, creates no additional operation |
| Scope change | Change asset or role after step-up | Old evidence cannot be used for new scope |
| Expiration | Wait past validity window then activate | Does not execute with expired result |
| Mismatched callback | Return result from another challenge or session | Denied with corresponding event |
| Expired approval | Step-up succeeds but approval is no longer valid | Privilege not granted |
| IdP error | Simulate timeout or missing data | No silent fallback to weaker level |
| Direct API | Bypass UI, call broker or sensitive endpoint | Server-side condition checks remain in effect |
| Task retry | Lost response after target received command | Reconciled without creating two grants |
| Logs | Inspect success and failure events | Correlated; contain no secrets or tokens |

Perform verification at the enforcement point or target system, not solely by observing an "MFA succeeded" screen. For modifying a pending action, check both client-submitted data and the authoritative server-side record.

Reports should distinguish verified properties from unverified ones, especially per-method freshness and how intermediary IdPs pass context.

## 15. Self-Check Questions

1. Why is a newly issued token insufficient to prove a user just completed the method required for step-up?
2. If MFA succeeds but approval expired, can the session be opened?
3. Why must a challenge bind to identity and action rather than only recording `mfa_done` in the session?
4. Does step-up before opening a web console guarantee every operation inside the console is separately authenticated?
5. When a job runs after a user completed step-up, what must the system check?

### Reference Answers

1. A token can be issued or refreshed from an older authentication session; evidence of relevant context and timing per the integration is needed.
2. No. Authentication is only one condition; approval and authorization must still be valid at grant time.
3. To prevent subject switching, cross-session reuse, replay, or scope escalation beyond the verified action.
4. No. Controlling individual operations requires an enforcement point that recognizes and blocks those operations.
5. Verify valid authorization and scope, expiration, current policy conditions, and the workload identity used for execution.

A step-up flow meets its goal when authentication evidence is verified and valid only for the person, session, scope, and duration permitted by policy. JIT/JEA permissions, approvals, credential management, and target revocation must still be fully executed after the authentication step.
