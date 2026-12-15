# Step-Up After Risk Events

## 1. Why is a valid login session not enough?

An administrator signs in during the morning, then goes through an account recovery flow because they lost an MFA device. When changing recovery methods, the browser still holds an unexpired session or access token. If the backend checks only "is logged in," it might permit sensitive operations without evaluating the impact of the recovery event that just occurred.

**Step-up authentication** is requiring authentication evidence that meets stricter conditions than the request's current state—such as stronger, fresher, or better suited to the context. After a risk event, the system uses step-up to re-verify before allowing protected operations to continue.

For instance, a session reading internal docs might not need immediate re-authentication. Yet adding a security key, changing a recovery email, or granting an administrative role may require fresh evidence and a phishing-resistant method per policy.

In IAM, this decision connects authentication, MFA, recovery, credential lifecycle, session management, and auditing. It still must pair with RBAC, ABAC, and least privilege. Someone lacking permission to grant roles does not gain that permission merely by completing step-up.

After this lesson, learners will be able to:

- Distinguish re-authentication, raising assurance levels, and authorization decisions.
- Identify which events alter trust in a session.
- Design requirements for method, timing, and scope of evidence.
- Integrate step-up in the backend and within OAuth/OIDC systems.
- Handle session revocation, failures, and shifting risk during authentication.

## 2. Decisions that must be distinguished

| Mechanism | Question answered | What must not be automatically inferred |
| --- | --- | --- |
| Initial authentication | Who is proving identity control? | Session remains trustworthy for every later action |
| Reauthentication | Did the user just re-authenticate under required conditions? | New method is stronger than the previous method |
| Step-up | Does current evidence meet new or higher requirements? | User gained additional business permissions |
| Refresh access token | Can a next token be issued under delegated authority? | User just interactively re-authenticated |
| Authorization | Does the subject have permission for this action on this resource? | Authentication assurance is sufficient for the action |
| Transaction confirmation | Did the user approve the specific transaction contents? | All other transactions are also approved |

If a session already used a strong method whose evidence is too old, re-authentication may aim only to refresh recency. If the session currently holds only a password, step-up may require an additional factor or a suitable MFA mechanism. Not every step-up is adding another OTP screen.

OWASP lists account recovery, password resets, and suspicious activity as contexts requiring re-authentication consideration. See [OWASP — Re-authentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

## 3. Identifying events and their impact

### 3.1. Risk events are more than IP address changes

| Event or signal | What to evaluate | Example policy response |
| --- | --- | --- |
| Recovery completed | With what evidence was account control restored? | Restrict sensitive actions until required evidence is provided |
| Password reset | Are old credentials and sessions still trustworthy? | Invalidate related sessions and require appropriate authentication |
| MFA added, replaced, or removed | Could an attacker have attached their own authenticator? | Re-authenticate prior to change; notify via established channels |
| Email or recovery info changed | Did the channel proving control change? | Verify independent evidence and constrain subsequent actions |
| Unusual device or location | Is the signal reliable and legitimately explainable? | Combine signals; potentially require stronger or fresher auth |
| Multiple failures or automation | Is someone attempting takeover or disruption? | Rate-limit and assess request risk |
| Confirmed stolen session token | Might an attacker hold session authority? | Revoke affected sessions and handle incident |

The reactions in the table are design examples. Not every IP change is an intrusion, nor can every incident be solved by prompting for another OTP.

If a session is known compromised, adding a "needs MFA" flag while leaving all session permissions intact is inadequate. Revocation, forcing a fresh session via authorized paths, and handling related credentials may be required.

### 3.2. Evaluating signals in context

IP addresses can change on mobile networks, VPNs, or while traveling. Client-reported browser info can be spoofed. A familiar device name is not cryptographic proof that it is still the same device.

Systems should distinguish decision-supporting signals from authentication evidence. A risk engine can consume many signals, yet must never let a client send `risk=LOW` and bypass backend requirements.

Furthermore, a new signal does not necessarily affect only one session. A credential leak can impact multiple sessions of an account; a permission change can affect operations across multiple apps. Determine event scope: request, session, account, tenant, or system.

## 4. What must a step-up policy specify?

### 4.1. Method, freshness, and ongoing validity

A policy may require all of the following simultaneously:

1. Session and account remain valid, neither revoked nor disabled.
2. Subject currently holds permission for the action under RBAC or ABAC.
3. Evidence originates from a trusted authentication source.
4. Method meets required assurance, such as phishing-resistant MFA.
5. Authentication is fresh enough within the operation's limit.
6. Evidence does not predate a security change that invalidated it.
7. Evidence or approval grant is bound to the right account and usage context.
8. Current risk state still permits the action.

These conditions are a conjunction, not a choice of any one item. Very fresh evidence that fails method requirements can still be rejected.

### 4.2. Do not check only token age

Suppose a user authenticates at 08:00, a token refreshes at 09:00, and a sensitive operation occurs at 09:01. The token may have been issued one minute ago, yet the user did not necessarily just re-authenticate.

Separate user authentication time from token issuance time and token expiration time. An unexpired token shows only that it has not exceeded that time check; it does not prove freshness after a recovery event.

### 4.3. Evidence must remain valid post-event

In one design, an account carries a `security_epoch` incremented whenever an event requires re-evaluating prior evidence. A step-up grant records the epoch at which it was issued. The backend verifies the current epoch before execution.

This is an illustrative application technique, not a standard OIDC claim. It avoids relying solely on timestamp comparisons, especially when two events happen close together or across multiple nodes.

Matching epoch alone also does not prove an authenticator is trustworthy. An authenticator registered by an attacker during unauthorized recovery does not become good evidence simply because it is new. Check both binding provenance and recovery workflow outcomes.

## 5. Post-recovery policy example

Suppose an operations portal allows a recovery session to perform only defined recovery steps. After recovery completes, the user must still authenticate in compliance with policy before modifying recovery methods or managing permissions.

The configuration below is a lesson-defined model, not configuration for a specific product:

```yaml
riskStepUpPolicy:
  version: operator-risk-v1

  triggers:
    - ACCOUNT_RECOVERY_COMPLETED
    - AUTHENTICATOR_REPLACED
    - RECOVERY_CONTACT_CHANGED

  protectedActions:
    - CHANGE_RECOVERY_CONTACT
    - BIND_AUTHENTICATOR
    - GRANT_PRIVILEGED_ROLE

  requiredEvidence:
    authenticationClass: phishing-resistant-mfa
    maximumAgeSeconds: 300
    currentSecurityEpochRequired: true

  actionGrant:
    lifetimeSeconds: 120
    singleUse: true
    bindToSubjectTenantAndAction: true

  failure:
    allowProtectedActionWithoutEvidence: false
```

The 300- and 120-second limits are illustrative choices. `authenticationClass` is an internal name; implementation must map it to genuinely accepted mechanisms and evidence.

This policy does not claim every recovery case can immediately meet the requirement. If the user lacks a compliant authenticator or has not finished recovery proof, the system continues the permitted recovery flow or denies the sensitive operation.

A case to distinguish is newly revoked administrative authority. Even with strong, fresh authentication, `GRANT_PRIVILEGED_ROLE` is still denied if business permissions are missing.

## 6. Backend processing flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant API as Business Backend
    participant P as Policy & Risk State
    participant IDP as Auth Service
    U->>C: Request sensitive action
    C->>API: Send request with existing session
    API->>P: Check permissions, risk, and evidence
    P-->>API: Newer or stronger evidence required
    API-->>C: Challenge bound to appropriate request
    C->>IDP: Start required authentication flow
    IDP->>U: Request interactive authentication
    U->>IDP: Provide evidence
    IDP-->>C: Protected authentication result
    C->>API: Resend request per protocol
    API->>P: Recheck all current conditions
    P-->>API: Permit or deny
    API-->>C: Operation outcome
```

### 6.1. A challenge is not yet execution authority

The backend has not performed the sensitive action before sending a challenge. A client asserting `step_up_complete=true` is insufficient to proceed. Outcomes must be verified via server state or protocol-trusted evidence.

Challenges need purpose, expiration, and binding to the right context. When returning from the auth service, the backend must avoid confusing accounts or tenants, especially if the user holds multiple accounts in one browser.

### 6.2. Recheck right before execution

The time taken to complete step-up can be long enough for permissions to be revoked, the account locked, or new risk events to appear. Therefore, pre-challenge checks do not replace execution-time checks.

An illustrative sequence:

```text
receive protected request
validate session or access token
load current account, authorization and risk state
deny if account or request is not permitted
evaluate authentication evidence against current policy
return challenge if required evidence is missing
validate action-specific grant if the action requires one
recheck mutable conditions at commit boundary
consume single-use grant and apply protected change consistently
record result without authentication secrets
```

Verification functions in this model are backend responsibilities. Never treat client-submitted risk scores, method lists, or timestamps as verified data.

## 7. OAuth/OIDC: requiring authentication level and freshness

### 7.1. Challenges for protected APIs

RFC 9470 defines how a resource server signals that the authentication event associated with an access token fails requirements. The example below uses an authentication class name defined by a hypothetical system:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:auth:phishing-resistant-mfa",
  max_age="300"
Cache-Control: no-store
```

`acr_values` expresses required authentication classes; `max_age` specifies the age limit on active authentication. The client can initiate an appropriate authorization request. See [RFC 9470 — Authentication Challenge](https://www.rfc-editor.org/rfc/rfc9470.html#section-3).

Do not arbitrarily map those ACR names to a NIST AAL level. Concrete ACR values and semantics must be agreed among authorization server, client, and resource server.

### 7.2. OIDC fields with distinct roles

| Component | Role to understand |
| --- | --- |
| `max_age` | Requests a time limit since active authentication |
| `auth_time` | Timestamp of user authentication |
| `acr` | Reference to the satisfied authentication context class |
| `amr` | Information on methods, per applicable profile |
| `iat` | Token issuance timestamp |
| `prompt=login` | Requests re-authentication; does not automatically require a specific MFA method |

OIDC requires `auth_time` in the ID Token when `max_age` is used. Outgoing request parameters do not replace verifying the returned outcome. See [OpenID Connect Core — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Do not compare ACR values as an arbitrary ordinal scale, such as assuming strings with higher numbers are always stronger. Map accepted classes per trust agreement. Similarly, seeing a value in `amr` does not suffice to infer all operation policies were met.

### 7.3. Where does the resource server get evidence?

Under RFC 9470, authentication information can be conveyed inside the access token or via introspection per applicable profile. A refresh token does not create a fresh active authentication merely by issuing a new access token. See [RFC 9470 — Authentication Information Conveyed via Access Token](https://www.rfc-editor.org/rfc/rfc9470.html#section-6).

In concrete integrations, the resource server needs a verified data source to evaluate authentication class and timestamp. Never accept client-decoded JSON sent back as evidence, and never assume every provider's access token contains all necessary info.

ID Tokens are used by the client in an OIDC context; do not forward them to APIs as substitute access tokens. If an API lacks needed verification evidence, fix the integration contract or use a supported verification source. Do not assume "strong enough" from a valid token missing required data.

If the authentication service cannot meet requirements, the client should end the flow with an appropriate response. Avoid infinite loops receiving non-compliant tokens and automatically re-challenging forever.

## 8. Binding evidence to sensitive actions

### 8.1. Strong authentication is not approval of arbitrary content

Re-authenticating to change a recovery email does not automatically authorize changing a payment recipient or granting another role. For actions with critical payloads, determine what the user is approving.

For instance, the backend prepares a role-grant request for a target account in a specific tenant. If the client swaps the target account after the user authenticates, the old evidence should not approve the new payload.

OWASP distinguishes authentication from transaction authorization and emphasizes protecting critical transaction data. See [OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 8.2. Short-lived action grants

A design may issue an action grant after successful step-up:

```text
action_grant_id
subject_id
tenant_id
session_reference
action_type
target_reference
action_payload_reference
authentication_event_reference
security_epoch
policy_version
expires_at
used_at
```

This is illustrative internal state. The backend must bind the grant to reliably identified content; if using digests, enforce canonicalization and compute digests on a trusted side. A client-supplied arbitrary hash does not protect contents.

Single-use grants must be consumed conditionally alongside the business update to prevent two requests from both succeeding. Retry behavior must also be explicit: resending a request after a network error must not accidentally apply two changes or reuse the grant for different content.

### 8.3. New events can invalidate just-obtained results

Suppose a challenge was created at epoch 12. While the user authenticates, a new recovery occurs on the account and advances it to epoch 13. The backend should not complete the action merely because the evidence signature is valid; it must also evaluate the changed state.

If using elevated permissions for a group of operations over a time period, define scope explicitly. Do not turn a one-action step-up into an unrestricted account-wide flag.

## 9. Session management post-event and post-step-up

### 9.1. Session rotation and revocation handling

When transitioning from an untrusted state to one authenticated under new conditions, protect session transition to avoid continuing to use a session identifier fixed or hijacked by an attacker.

The design must specify which sessions stay valid, which are replaced, and which tokens must be revoked. Do not assume changing a password, removing MFA, or completing step-up automatically updates all previously issued access tokens.

With locally verified JWTs, changing a database flag takes immediate effect only if resource servers check or receive corresponding updates. Token lifetimes, introspection, session state, and revocation distribution mechanisms must fit the actual architecture.

### 9.2. Separate recovery sessions from business sessions

A recovery session may hold enough authority only to bind a new authenticator or finish recovery steps. Do not elevate it to a full business session merely because one setup operation succeeded.

The account may still need appropriate authentication, approvals, or risk-control waiting periods. Once required evidence exists, granted permissions remain the subject's current permissions.

### 9.3. Human user vs. workload scope

Interactive step-up flows in this lesson apply to human identities. A workload cannot respond to a human MFA screen. When a workload request encounters risk conditions, apply credential, authorization, and recovery policies tailored to machine identities.

Do not use stronger client credentials to pretend a human user re-authenticated. Evidence about the calling application and evidence about the human user are distinct inputs.

## 10. Handling failures and minimizing unnecessary disruption

| Situation | Behavior to define |
| --- | --- |
| User cancels authentication | Keep sensitive action unexecuted |
| Required method unavailable | Route to policy-accepted backup or recovery option |
| IdP or auth service disrupted | Do not silently waive requirements of protected actions |
| Evidence is fresh yet wrong class | Require compliant method or deny |
| Evidence is strong enough yet too old | Require fresh active authentication |
| Account permissions revoked during step-up | Deny action despite successful authentication |
| Evidence of session compromise exists | Revoke and handle incident within required scope |
| Unusual location signal may be valid | Evaluate additional context; avoid locking out on one weak signal |

Retry limits, challenge expirations, and notification caps prevent abuse. If using push, never let attackers spam approval prompts until users approve out of fatigue.

Messages should help users understand which action is protected, such as: "Re-authentication required to change recovery email." Never reveal full risk-engine rules or expose secrets in error messages.

Less sensitive functions may continue if policy allows and the session remains valid. One action requiring step-up does not always demand locking every feature. Conversely, once clear compromise evidence exists, never retain access merely to avoid disruption.

## 11. Auditing and scenarios to verify

### 11.1. Correlatable events

An illustrative internal event:

```text
event_type: STEP_UP_DECISION
subject_id: internal-account-id
tenant_id: target-tenant-id
action_type: CHANGE_RECOVERY_CONTACT
trigger: ACCOUNT_RECOVERY_COMPLETED
policy_version: operator-risk-v1
required_authentication_class: phishing-resistant-mfa
decision: CHALLENGE_REQUIRED
reason: EVIDENCE_NOT_CURRENT
correlation_id: opaque-request-reference
```

Successful authentication outcomes and business operation outcomes are two distinct events. Track when a user passed the challenge yet the action was denied due to lost permissions, rather than logging a generic "step-up failed."

Never record OTPs, cookies, access tokens, recovery codes, or credential contents in audit events. Store only identifiers and metadata required under appropriate access, purpose, and retention rules.

### 11.2. Implementation scenarios

These are integration testing criteria, not an application test report:

| Scenario | Condition to verify |
| --- | --- |
| Unexpired token authenticated prior to risk event | Not treated as sufficient merely because token is valid |
| Refresh token issues new access token | Does not fake user authentication freshness |
| Evidence has right class and is fresh | Still passes current authorization and state checks |
| Evidence from another account or tenant | Cannot be used to complete the action |
| Client sends step-up completed flag | Backend accepts only verified evidence sources |
| Token lacks authentication class or timestamp data | Does not infer policy satisfaction |
| Expired or cancelled challenge | Cannot grant execution authority |
| New risk event arises during authentication | Re-evaluated against new state |
| Action payload altered after challenge | Old evidence does not approve new payload |
| Two requests use the same action grant | Two successful consumptions disallowed |
| User loses permission before data write | Successful authentication does not override authorization decision |
| IdP returns non-compliant outcome | Does not trigger infinite challenge loop or downgrade requirements |
| Session revoked at IdP while app holds local session | Verify actual enforcement of revocation mechanism |
| Logging and tracing enabled | No authentication secrets appear |

Concurrency and revocation cases must verify final persisted state, not just UI messages. A screen showing "MFA succeeded" does not prove the operation executed for the right user, permissions, and context.

## 12. Design exercise

An administrator recently recovered their account and replaced their MFA device. The browser retains an old application session while a new access token was issued via refresh token. The user requests changing their recovery email and granting an administrative role to another account. During step-up, their role-granting permission is revoked.

Design the system's behavior and explain:

1. Which events require prior evidence to be re-evaluated?
2. Why does a new access token fail to prove the user just actively authenticated?
3. Which operations require corresponding method, freshness, and business permissions?
4. Where does the backend obtain trustworthy evidence in an OAuth/OIDC deployment?
5. How can step-up outcomes be prevented from being reused for another target account or payload?
6. If a new risk event occurs or permissions are revoked before writing data, which action must be denied?
7. Which sessions need handling and which audit events aid investigation?

A sound design must specify when the system requires fresh evidence, how that evidence is verified, and backend enforcement conditions. Step-up is effective only when tied to current risk state, session management, and real access permissions.
