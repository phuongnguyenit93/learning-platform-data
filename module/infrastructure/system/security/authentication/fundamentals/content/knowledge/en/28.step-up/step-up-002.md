# Step-up triggers — When to require elevated authentication?

> **Chapter:** Step-up  
> **Topic:** Step-up triggers

**Step-up authentication** is the practice of requiring a user to re-verify their identity with a stronger method or higher assurance level before continuing a specific action. An active session may be sufficient for reading ordinary content, but not for changing a recovery email, adding a passkey, exporting sensitive data, approving a payment, or performing an administrative operation. The system must recognize when an action's risk or sensitivity exceeds the current authentication level and trigger step-up.

A **step-up trigger** is a rule that decides *when* authentication needs to be elevated, based on the action, session context, most recent authentication timestamp, risk signals, and policy requirements. Good triggers are tied to a clear purpose, explainable, and testable; the step-up result must be bound to the exact user, session, action, and permitted time window.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting credentials, passwords, MFA, passkeys, certificates, tokens, sessions, SSO, and recovery. Learners will design triggers based on action sensitivity and risk changes, distinguish reauthentication from step-up, verify authentication contexts, and prevent step-up results from being reused for other transactions.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain step-up authentication and distinguish it from initial login, reauthentication, and MFA enrollment.
2. Identify triggers from sensitive actions, authentication age, device changes, anomalous signals, and organizational policy.
3. Classify actions by impact level and corresponding assurance requirements.
4. Design server-side policies combining action, session context, risk signals, and authentication methods.
5. Require fresh authentication via password, MFA, passkey, or a method commensurate with the risk.
6. Verify step-up results using `auth_time`, `acr`, `amr`, or verified internal state.
7. Bind step-up results to the exact session, purpose, resource, and expiration window.
8. Handle rejections, timeouts, backup factors, retries, and situations where step-up cannot be completed.
9. Build a test plan for triggers, bypasses, replays, and race conditions.

## 2. What problem does step-up solve?

A session should not be treated as having the same trust level throughout its entire lifecycle. A user might have logged in hours ago with a password, and now wants to change recovery methods or export data for the entire organization. The session is still valid, yet the authentication evidence may be too stale or too weak for that action.

Step-up enables the system to request additional evidence at the right time without forcing the user to log in again for every operation.

### 2.1. Examples

- User reads course materials: a normal session may suffice.
- User views personal grades: policy may require a fresh session.
- Instructor exports all grades: requires recent authentication and MFA/passkey per policy.
- Administrator adds another admin account: requires a phishing-resistant method and confirmation of current permissions.
- User changes recovery email or adds a passkey: requires reauthentication before modifying credentials.
- System detects a session from an unusual device or location: may trigger step-up or block the action depending on risk.

### 2.2. Why not require MFA on every request?

Requesting authentication too frequently causes fatigue, leading users to approve prompts mechanically, reducing their ability to spot forged requests, and increasing support load. Conversely, lacking triggers allows stale or stolen sessions to carry out sensitive actions.

The objective is to **require the right level of authentication at the right time, for the right action**. Do not use a generic risk score as a substitute for classifying business impact.

## 3. Distinguishing step-up, reauthentication, and MFA

Related concepts that are not synonymous:

| Concept | Purpose | Example |
| --- | --- | --- |
| **Authentication** | Establish identity at access start | Logging in with a passkey |
| **MFA** | Use multiple factors/methods per authentication model | Password and security key |
| **Reauthentication** | Authenticate again to prove the user still controls the credential | Re-entering password before changing email |
| **Step-up** | Elevate authentication level or evidence freshness for an action | Requiring UV passkey before granting admin permissions |
| **Credential enrollment** | Add a new authentication method to the account | Registering a second passkey |
| **Transaction confirmation** | Confirm a specific transaction and its contents | Confirming recipient and amount |

Reauthentication may simply repeat the same method, whereas step-up may require a stronger method, MFA, or a higher assurance class. A password re-entry prompt does not automatically create phishing resistance or MFA.

MFA also does not automatically equate to successful step-up. The system must know which method was used, the verified assurance level, and the requested action.

## 4. Main trigger categories

Triggers should originate from one or more of the following categories. The system should combine them with policy and context rather than forcing step-up over a single weak signal.

### 4.1. Triggers by action sensitivity

This is typically the most explainable and stable trigger category:

- Changing password, email, phone number, or recovery channel;
- Adding, removing, or modifying a passkey, MFA authenticator, security key, or certificate;
- Creating an API key, personal access token, or integration credential;
- Linking/unlinking an IdP or external account;
- Viewing, exporting, or downloading personal/sensitive data;
- Approving payments, issuing refunds, or changing payout details;
- Changing roles, admin permissions, tenant owner, or security policies;
- Performing irreversible actions or actions affecting many users.

High-impact actions should have explicit triggers in policy. Do not rely solely on the UI: APIs must independently identify sensitive actions and require step-up even when called directly.

### 4.2. Triggers by authentication freshness

A session may still be valid, yet the most recent authentication may be too old for the action being performed.

Examples:

- Administrators must authenticate within the last 5 minutes before changing a policy;
- Users must reauthenticate before changing recovery email;
- High-value transactions require step-up within a tight window;
- Customer support sessions require reauthentication before viewing identity data.

Time thresholds must be based on risk assessment and internal standards. No single timeout fits every product. Distinguish:

- **Session age:** time since the session was created;
- **Authentication age:** time since the user actually authenticated;
- **Step-up age:** time since step-up completed for a specific purpose.

Refreshing an access token or updating `last_seen` does not make authentication fresher. Do not replace `auth_time` with the `iat` of a newly issued access token or ID token.

### 4.3. Triggers by context change

Signals that may indicate a session is being used under unusual conditions:

- New or unregistered device;
- Significant change in browser profile, OS, or client context;
- Unusual IP/network change given the context;
- Login from a geographic location inconsistent with recent activity;
- Session moving from a trusted network to a high-risk network;
- Device no longer meeting organizational compliance requirements;
- Session showing signs of sharing or unusual concurrent use.

These are risk signals, not definitive proof of identity. IPs can change due to mobile networks, VPNs, NAT, or roaming; user-agents can be spoofed. Do not lock accounts or force constant step-up solely because an IP address changed.

### 4.4. Triggers by anomalous behavior

Examples:

- Downloading data at a speed or volume far outside normal behavior;
- Performing multiple sensitive operations in a short window;
- Changing multiple credential/recovery settings consecutively;
- Creating many API keys or invitations;
- Attempting to access multiple unrelated tenants/resources;
- Activity following a compromise alert or password reset.

Anomalous behavior must be evaluated relative to account type, job function, and relevant history. An instructor downloading many grade sheets at the end of a term may be legitimate; a student account downloading the same volume of data may be suspicious.

### 4.5. Triggers by identity state change

Step-up or action denial may be required when:

- Password was recently reset;
- MFA/passkey was recently added or removed;
- Recovery channel recently changed;
- Account was recently restored after suspension;
- User recently linked a new IdP;
- Tenant membership or role recently changed;
- There is a credential compromise alert.

In some cases, step-up is insufficient. If an account is suspended or shows evidence of compromise, block it and route to recovery/incident response rather than just asking for more MFA.

### 4.6. Triggers by organizational or regulatory policy

Organizations may require:

- MFA for all administrative accounts;
- Phishing-resistant methods for critical administrative operations;
- Reauthentication when accessing protected data categories;
- Step-up when working outside managed devices/networks;
- Specific authentication contexts per IdP contract or applicable regulations.

Policies must have an owner, scope, rationale, and change process. Do not let each application interpret assurance levels differently.

## 5. Classifying actions and assurance requirements

An action-to-assurance matrix helps development teams apply policies consistently.

| Action category | Impact if abused | Suggested trigger |
| --- | --- | --- |
| Reading normal content | Low | Valid session |
| Updating non-sensitive profile | Medium | Valid session; step-up on high-risk context |
| Viewing sensitive personal data | High | Recent authentication or MFA per policy |
| Bulk data export | High | Step-up, export limits, and audit |
| Changing password/recovery channel | Very high | Strong reauthentication; notification and cooldown if appropriate |
| Adding/removing passkey or MFA | Very high | Step-up with existing credential; do not trust session alone |
| Creating API key or certificate | High/very high | MFA/passkey, scope limits, one-time secret display |
| Granting admin role | Very high | Phishing-resistant method, approval, and audit |
| Approving high-value transaction | Very high | Step-up and transaction content confirmation |
| Account recovery | Very high | Recovery proofing and separate controls; never bypass via normal step-up |

Low/medium/high labels are examples for policy design, not legal classifications. Each organization must evaluate consequences, reversibility, data scope, and its threat model.

### 5.1. Required methods

Not all methods carry the same level of assurance:

- **Password:** proves the user knows a secret; vulnerable to phishing or reuse.
- **SMS/email OTP:** easy to deploy but carries risks of phishing, SIM swap, forwarding, or mailbox takeover.
- **TOTP:** reduces SMS dependency, though codes remain vulnerable to real-time phishing/relay.
- **Push approval:** requires push fatigue protections and prefers number matching/context display.
- **Passkey/WebAuthn:** can resist phishing via RP ID/origin binding; verify user verification per policy.
- **Security key:** suitable for privileged operations when properly enrolled and verified.
- **Client certificate:** proves control of a private key in TLS context; verify chain, purpose, and principal.

Step-up requirements must specify acceptable method types or assurance levels. Do not vaguely state "MFA required" if SMS OTP and a security key are treated as equivalent under your system's policy.

## 6. Risk assessment: combining action and context

A step-up policy typically has two axes:

1. **Inherent risk:** the intrinsic risk of the action, regardless of who performs it;
2. **Contextual risk:** signals about the session, device, location, behavior, and account state at that moment.

Granting admin privileges has high inherent risk and therefore always requires step-up. Reading routine information may only require step-up when contextual risk rises significantly.

~~~mermaid
flowchart TD
    A["Request to action/resource"] --> B["Authenticate session and account state"]
    B --> C["Classify inherent action risk"]
    C --> D["Evaluate context: auth age, device, behavior, network"]
    D --> E{"Current assurance sufficient?"}
    E -->|"Yes"| F["Check authorization"]
    E -->|"No"| G["Create step-up challenge for purpose"]
    G --> H{"Step-up meets policy?"}
    H -->|"No / expired"| I["Deny or require recovery/support"]
    H -->|"Yes"| J["Bind proof to session + action + TTL"]
    J --> F
    F --> K{"Permitted?"}
    K -->|"Yes"| L["Execute action and audit"]
    K -->|"No"| M["Deny"]
~~~

### 6.1. Do not use a risk score as the sole decision

A risk engine may return a score or low/medium/high level, but the decision must be bound to concrete policy. For example:

- Admin actions always require a passkey/security key even when the risk score is low;
- Downloading personal data requires recent `auth_time`;
- Login from an unfamiliar device may require step-up, whereas a suspended account must be blocked;
- An anomalous IP does not automatically prove compromise.

Do not let a low risk score override an action's mandatory assurance requirement. Nor should a single weak signal trigger infinite step-ups or account lockouts.

### 6.2. Risk signals must have source and confidence

Each signal should carry source, timestamp, confidence, and TTL. Device posture from MDM may be more trustworthy than a user-agent; IP-derived location may be inaccurate. Stale data should not continue influencing decisions as if it just occurred.

### 6.3. Failure modes

When the risk service or device posture provider is unavailable, policy must define:

- High-assurance mandatory actions: fail closed or route to an approved alternative verification method;
- Low-risk actions: may proceed under baseline policy;
- Never automatically downgrade assurance simply because the risk evaluation service failed;
- Log degraded mode and alert operations.

## 7. Triggers by authentication freshness

Freshness must be based on the actual authentication timestamp, not when a token was refreshed.

### 7.1. Three timestamps

| Timestamp | Meaning | Must not be confused with |
| --- | --- | --- |
| **auth_time** | When the user authenticated at the OP/IdP | Token `iat` |
| **session_created_at** | When the RP created the session | Most recent step-up |
| **step_up_at** | When step-up completed for a purpose | `last_seen` or access-token refresh |

If a user logs in at 09:00, refreshes the access token at 14:00, and performs a sensitive action at 15:00, `auth_time` may still be 09:00. Do not treat the new token issued at 14:00 as proof the user just authenticated.

### 7.2. Max authentication age

Policy may specify that authentication cannot be older than a given duration:

~~~text
if now - session.auth_time > policy.max_auth_age:
    require_step_up(reason = "AUTHENTICATION_TOO_OLD")
~~~

`max_auth_age` values must be tied to the action and assurance. For administrative operations, it may be a few minutes; for less sensitive data, no separate limit may be needed. Numbers must be decided based on risk and user experience.

### 7.3. Re-authenticating at the IdP

With OIDC, an RP can request recent authentication using `max_age` or request an authentication context per contract with the OP. After the callback, the RP must still check `auth_time`, `acr`/`amr`, and related claims. Merely sending request parameters does not prove the IdP performed step-up.

With SAML, an SP may request `AuthnContext` or `ForceAuthn` per profile/IdP capability; then verify `AuthnContext` and authentication timestamp in the assertion. Do not assume all IdPs interpret the same context URI identically.

## 8. Triggers when adding or changing credentials

Credential modification operations carry special risk: if an attacker hijacked a session, they could add a method they control and retain access even after the victim changes their password.

### 8.1. Adding a passkey

Require step-up using an existing credential before generating a WebAuthn registration challenge. The challenge must be bound to the account, session, and purpose "add passkey". After verifying the registration response, notify registered channels. Do not allow the newly created passkey to verify the very operation adding it.

### 8.2. Replacing an MFA authenticator

Removing an old authenticator or changing a phone number must require an existing method or sufficiently strong recovery proofing. If the user lost their device, route into a controlled recovery flow; do not allow helpdesk bypass based solely on public information.

### 8.3. Changing password and recovery channel

Before changing password/email/phone, require reauthentication or step-up. After the change, revoke or re-evaluate sessions, refresh tokens, and authenticators per policy. Notify the old channel if still trusted and apply a cooldown when the action risks takeover.

### 8.4. Linking an IdP or account

Require reauthentication of the current account before linking a new IdP. The result from the new IdP only proves the subject at that issuer; the RP must check that the subject is not attached to another account and require confirmation. Do not link merely on matching email.

## 9. Triggers by session and device

Session context provides signals about authentication events, clients, and device state. Determine which signals are trustworthy enough to trigger step-up.

### 9.1. New or altered sessions

Step-up may be required when:

- Session was just created from recovery;
- Session was resumed after a long period;
- Session credential shows signs of cloning;
- A new device performs a high-impact action;
- Session was created with a weaker method than the action requires;
- Session has inconsistent state or version.

### 9.2. Device posture

Managed devices can report encryption state, lock screen, OS patch level, or compliance. If policy requires a compliant device, step-up on a non-compliant device may be insufficient; block the action or require switching to a managed device.

### 9.3. IP and location

Do not hard-bind sessions to IP addresses. Use IP/location changes as signals alongside other evidence, with reasonable thresholds and timeframes. For example, "impossible travel" is only an indicator, since VPNs, proxies, and inaccurate geolocation can cause false positives.

## 10. Triggers by behavior and transaction

For actions with significant financial or data impact, triggers should be bound to the exact transaction being executed.

### 10.1. Transaction confirmation

Step-up confirms the user is present and controls a credential, but does not necessarily protect transaction contents from being modified after confirmation. If content confirmation is needed, the challenge must bind to critical attributes:

- Recipient or destination account;
- Amount and currency;
- Action type;
- Resource or data scope;
- Unique transaction identifier;
- Timestamp and expiration.

If contents change after user confirmation, the old challenge must be invalidated and re-confirmation required. For payments or critical approvals, consider appropriate transaction signing/confirmation instead of just asking for a generic OTP.

### 10.2. Data export

When exporting data, step-up may be necessary but not sufficient. Combine:

- Authorization by tenant, course/class, and data type;
- Record count, rate, and format limits;
- Auditing requester, timestamp, and scope;
- Watermarking or download controls where appropriate;
- Re-checking session and `auth_time` right before creating the export job;
- Revoking/canceling the job if the account is suspended during processing.

### 10.3. Multi-step actions

If a workflow consists of request creation followed by approval, step-up may be needed at the approval step or right before commit. Do not check only at the start of the workflow and allow a long-lived session to carry out every subsequent step without evaluating changes.

## 11. Policy engine and step-up decision

Triggers should be expressed as explicit policies that can be versioned, audited, and tested.

### 11.1. Policy inputs

- Principal and account state;
- Tenant, client/application, and resource;
- Action or transaction type;
- Session ID/reference and status;
- `auth_time`, `auth_method`, `acr`/`amr`, or internal assurance;
- `step_up_at`, `step_up_purpose`, and expiry;
- Device posture, network/context, and risk signals;
- Minimum assurance requirement of the action;
- Allowed backup methods.

### 11.2. Policy outputs

Policy may return:

- **ALLOW:** current evidence is sufficient and authorization proceeds;
- **STEP_UP:** requires a specific assurance/method;
- **DENY:** account/action is not permitted or risk cannot be mitigated via step-up;
- **RECOVERY_REQUIRED:** credential/account needs recovery or investigation;
- **REVIEW_REQUIRED:** requires approval/human review.

Do not conflate DENY with STEP_UP. If the user does not belong to the tenant or the account is suspended, asking for extra MFA does not make the action valid.

### 11.3. Policy example

~~~text
policy: publish_grades
  action_risk: HIGH
  required_assurance: PHISHING_RESISTANT
  max_auth_age: 5 minutes
  allowed_methods:
    - passkey_with_user_verification
    - managed_security_key
  require_current_tenant_membership: true
  require_account_active: true
  on_step_up_failure: DENY

policy: view_course_material
  action_risk: LOW
  required_assurance: BASELINE_SESSION
  max_auth_age: none
  on_contextual_risk: STEP_UP_OR_DENY_BY_SIGNAL
~~~

These are illustrative examples, not standard defaults for every system. Actual policies must specify exact methods, assurance sources, timeouts, and error handling.

## 12. Binding step-up results to the exact action

A successful step-up must not become a blanket pass for all actions over an extended period. Results should be bound to:

- Principal/subject;
- Session or authentication transaction;
- Tenant/client;
- Purpose/action;
- Resource or transaction reference when needed;
- Achieved assurance/method;
- `auth_time`/`step_up_at`;
- Validity period;
- Consumed/revoked status.

### 12.1. Purpose binding

For example, stepping up to add a passkey must not automatically allow exporting grades or changing recovery email. If the user switches actions while a challenge is pending, the server must re-evaluate policy and potentially issue a new challenge.

### 12.2. One-time action grant

For highly sensitive operations, the step-up result may issue a single-use grant bound to a transaction ID. The server atomically consumes the grant when executing the action. This reduces the risk of a user completing a challenge and an attacker reusing the result for another request.

### 12.3. Do not trust client claims of completed step-up

The client may display a "verified" screen, yet the server must verify the evidence issued by the IdP/authenticator and update server-side state. Never accept a boolean like `step_up=true` from a browser/app as proof.

## 13. Step-up in OIDC and SAML

When using federation, an RP can ask the IdP to perform recent authentication or satisfy a specific assurance level. The RP must still verify the returned results.

### 13.1. OIDC

Commonly involved parameters:

- **max_age:** requires most recent authentication to be no older than the specified interval;
- **prompt=login:** asks the OP for interactive login per OIDC semantics;
- **acr_values:** requests an authentication context class;
- **auth_time:** claim used to check freshness when requested;
- **acr/amr:** authentication context and methods reported by the OP.

RPs must understand mappings per OP. An OP might not support a specific context or might return a lower context; the RP must deny the action if policy is not satisfied. Do not treat `prompt=login` as proof of MFA or phishing resistance.

### 13.2. SAML

SAML can use `AuthnRequest` with `ForceAuthn` or `RequestedAuthnContext` per profile. The SP checks `AuthnInstant` and `AuthnContextClassRef` in the assertion. Context URIs must be mutually agreed upon; do not infer assurance levels solely from string names.

### 13.3. Local authentication

If the application manages passwords/MFA/passkeys itself, the verifier must record authentication results and timestamps in server-side context. Step-up must not rely on client-asserted claims or a `last_login` field updated on token refresh.

## 14. UX and handling step-up failures

Step-up prompts should clearly state why additional authentication is requested and which action the user is confirming. Do not leak detection details that could help attackers evade controls.

### 14.1. Clear prompts

Example messages:

- "To change your recovery email, please re-authenticate with your passkey."
- "You need to re-verify your identity before exporting school grades."
- "This session was logged in a while ago. Please re-authenticate before changing admin permissions."

Avoid vague prompts like "Security check required" without action context.

### 14.2. Lacking the required method

If the user lacks an appropriate security key/passkey:

- Offer a policy-approved alternative method;
- If no sufficiently strong method is available, route to recovery/support;
- Never silently lower assurance requirements just to complete the operation;
- Explain how to enroll an appropriate method once the user recovers the account.

### 14.3. Timeouts and cancellation

Challenges require TTLs and transaction state. On timeout or user cancellation, the action must not execute. If the user retries, create a new transaction per policy; do not reuse expired challenges.

### 14.4. Reducing prompt fatigue

- Do not re-trigger multiple times for the same action while valid evidence remains active;
- Use single-flight handling for an ongoing challenge within the same session/purpose;
- Do not send repeated pushes; enforce attempt limits and cooldowns;
- Display context/number matching for push approvals;
- Prevent attackers from easily generating unlimited step-up prompts to annoy or coerce users into clicking approve.

## 15. Error handling, retries, and race conditions

Step-up often spans multiple requests: initiating the challenge, verifying credentials, then executing the action. Consistency across steps must be protected.

### 15.1. Challenge state

Every challenge needs:

- Random challenge ID;
- Subject, session, tenant, and client;
- Purpose/action and resource/transaction binding;
- Required method/assurance;
- Creation time, expiration, and status;
- Authenticator nonce/challenge or IdP transaction;
- Attempt count and consumed status.

### 15.2. Atomic consumption

If two requests concurrently verify the same challenge, only one request may consume it successfully. If the challenge approves a transaction, transaction commit must ensure the grant cannot be used twice.

### 15.3. Session changes mid-challenge

If the session is revoked, account suspended, tenant membership removed, or credential changed while step-up is underway, stale results must not automatically authorize the action. Before committing the action, re-verify principal/session state and authorization.

### 15.4. Idempotency

If the action response is lost after commit, the client may retry. Business idempotency keys and stored execution outcomes are required. Do not reuse a step-up challenge as a way to infinitely retry an action.

## 16. Threat model for step-up triggers

| Threat | Attacker goal | Control |
| --- | --- | --- |
| Session hijacking | Use stolen session for sensitive action | Step-up, session risk, sender constraints, and revocation |
| Stale authentication | Use old login to change credentials | Max auth age and reauthentication |
| MFA fatigue | Trick user into approving forged prompt | Context display, number matching, rate limit |
| Step-up bypass | Call API directly bypassing UI | Server-side enforcement at action |
| Challenge replay | Reuse step-up result | Nonce, purpose binding, TTL, and one-time consumption |
| Cross-action reuse | Use proof for a different action | Purpose/resource binding |
| Cross-tenant reuse | Use tenant A proof at tenant B | Tenant binding and current membership check |
| Risk signal spoofing | Spoof device/IP/context to lower requirements | Trusted signal sources and baseline policy |
| Prompt DoS | Trigger repeatedly to harass user | Rate limit, single-flight, cooldown |
| Recovery bypass | Use weak recovery to bypass strong step-up | Separate recovery assurance, review, and audit |
| TOCTOU | Session/role changes after step-up before commit | Re-check state and authorization at commit time |

## 17. End-to-end example: instructor exporting grades

An instructor is logged into a learning platform with a password and MFA. The session is valid, but authentication occurred hours ago. The instructor wants to export grades for the entire class.

### 17.1. Trigger

The API receives the export request and evaluates:

1. Account is active;
2. Instructor's membership in the tenant/class is valid;
3. Export action carries high inherent risk;
4. `auth_time` exceeds the policy's `max_auth_age`;
5. Session lacks a valid step-up grant for the export purpose.

Policy returns `STEP_UP`, requiring a passkey with user verification or security key per organizational configuration.

### 17.2. Verification

1. Server generates a challenge bound to subject, session, tenant, class, and export request.
2. User authenticates with the required method.
3. Verifier checks challenge, origin/RP ID, or authentication context from the IdP.
4. Server saves the step-up result with purpose export, short TTL, and transaction reference.
5. Before creating the export job, server re-checks session, account, membership, and export permission.
6. Server consumes the grant per transaction, creates the job, and audits data scope.

### 17.3. What happens if the request changes?

If the user switches class, tenant, or data scope after step-up, the old grant no longer matches. The server must re-evaluate authorization and require a new challenge if transaction binding changed.

### 17.4. What happens if the account is locked midway?

If the account is suspended after verification but before the export job commits, the server checks account state at commit time and denies. Step-up does not override account state or membership.

## 18. Policy and step-up flow pseudocode

### 18.1. Trigger decision

~~~text
evaluate_action(request, session):
    require session_is_valid(session)
    require account_is_active(session.subject)

    policy = load_policy(
        tenant = request.tenant,
        action = request.action,
        resource = request.resource
    )
    require current_membership_and_authorization(session.subject, request)

    context = load_trusted_risk_context(session, request)
    current_assurance = verified_assurance(session)

    if policy.requires_phishing_resistant_method
       and not current_assurance.is_phishing_resistant:
        return STEP_UP(required_method = policy.allowed_methods)

    if policy.max_auth_age exists
       and now - current_assurance.auth_time > policy.max_auth_age:
        return STEP_UP(required_method = policy.allowed_methods)

    if context.risk_requires_step_up:
        return STEP_UP(required_method = policy.risk_methods)

    return ALLOW_TO_AUTHORIZATION
~~~

### 18.2. Challenge creation

~~~text
begin_step_up(subject, session, request, policy):
    challenge = secure_random_value()
    create_server_side_transaction(
        challenge_hash = hash(challenge),
        subject = subject,
        session_ref = session.id,
        tenant = request.tenant,
        purpose = request.action,
        resource_ref = request.resource,
        transaction_ref = request.transaction_id,
        required_assurance = policy.assurance,
        allowed_methods = policy.allowed_methods,
        expires_at = now + policy.challenge_ttl,
        status = PENDING
    )
    return challenge_options_for_allowed_method()
~~~

### 18.3. Completion and action execution

~~~text
complete_step_up_and_execute(challenge_id, proof, request):
    tx = load_challenge_for_update(challenge_id)
    require tx.status == PENDING
    require now < tx.expires_at
    require tx.subject == current_subject()
    require tx.session_ref == current_session()
    require tx.purpose == request.action
    require tx.resource_ref == request.resource
    verify_authenticator_or_idp_proof(proof, tx)
    require verified_assurance(proof) >= tx.required_assurance

    begin transaction
    recheck_account_session_membership_and_authorization(request)
    consume_challenge_once(tx)
    consume_step_up_grant_for_transaction(tx, request)
    execute_idempotent_action(request)
    write_audit_event_without_credentials()
    commit
~~~

This is conceptual pseudocode. Actual implementation requires vetted authentication libraries, transaction boundary handling, distributed session stores, concurrency locks, rollbacks, and external side-effect handling. If the action calls external systems, an outbox/idempotency or corresponding commit mechanism is required.

## 19. Testing step-up triggers

Test in an authorized environment with simulated users, tenants, sessions, and authenticators.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Baseline | Reading materials with valid session | No step-up required outside policy |
| Sensitive action | Changing recovery email | Step-up enforced per policy |
| Auth age | `auth_time` exceeds max age | Trigger step-up |
| Token refresh | Access token just refreshed but `auth_time` is old | Still triggers if exceeding max age |
| Assurance | Password-only session calls action requiring phishing resistance | Require appropriate method |
| Wrong method | User uses method outside allowlist | Do not issue step-up grant |
| Wrong purpose | Challenge for add-passkey used to export data | Reject |
| Wrong resource | Challenge for class A used for class B | Reject |
| Wrong tenant | Grant from tenant A used in tenant B | Reject |
| Expired challenge | Challenge expired | Reject and require new transaction |
| Replay | Reuse consumed challenge/grant | Reject |
| Concurrent consume | Two requests consume same challenge | Only one request succeeds |
| Session revoke | Session revoked during step-up | Action not executed |
| Account suspend | Account suspended before commit | DENY |
| Membership change | Role/tenant membership revoked mid-flow | DENY at commit time |
| Risk signal | New device with relevant risk signals | Trigger per policy |
| Weak signal | Only IP changed due to mobile network | Do not auto-lock account |
| Risk service outage | Risk engine unavailable | Apply defined fail mode; do not auto-downgrade baseline |
| Prompt fatigue | Multiple requests for same purpose in one session | Single-flight/cooldown/rate limit |
| Transaction change | Amount/resource changed after confirmation | Old grant no longer valid |
| API bypass | Direct API call bypassing UI | Server still enforces step-up |
| Logging | Audit/trace enabled | Do not log OTP, challenge secret, token, or private key |

### 19.1. Security invariants

- Actions requiring step-up cannot be performed by bypassing the UI;
- Step-up results apply only to the exact subject, session, purpose, and resource;
- Token refresh does not make `auth_time` fresher;
- Challenges and grants are consumed only once per policy;
- Session/account/membership are re-checked before commit;
- Step-up does not bypass authorization or account suspension;
- Mandatory assurance is not lowered when the risk service fails;
- Sensitive credentials or proofs are never written to logs.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Triggering step-up only in UI | Direct API calls bypass control | Server/API enforcement |
| Treating all MFA equally | Weak method mistakenly satisfies strong action | Explicit method allowlists and assurance |
| Using `iat` instead of `auth_time` | Token refresh makes old proof look fresh | Use actual authentication timestamp |
| One-time step-up for all actions | Proof reused outside intended purpose | Purpose/resource binding |
| Missing TTL or one-time use | Challenge/grant replayed | TTL, nonce, and atomic consumption |
| Not re-checking authorization | Role revoked yet action still runs | Recheck at commit time |
| Using IP as sole condition | False positives and easy evasion | Combine signals with source and confidence |
| Downgrading policy when IdP/risk service fails | Fail-open on sensitive actions | Clear fail mode and alternative methods |
| Continuous prompting | MFA fatigue and poor UX | Single-flight, cooldown, risk policy |
| Recovery weaker than step-up | Attacker uses recovery route to bypass | Separate recovery assurance and review |
| Not binding transaction | Contents changed after confirmation | Transaction binding/confirmation |
| Trusting client claim of step-up success | Forged boolean | Server-side verification and state |

## 21. Production checklist

1. **Action inventory:** Are sensitive actions and consequences of abuse listed?
2. **Baseline assurance:** Does each action specify required authentication level, rationale, and owner?
3. **Trigger:** Based on action, auth age, session/device, behavior, or account state?
4. **Time semantics:** Are `auth_time`, session age, and `step_up_at` distinguished?
5. **Method policy:** Do allowed methods satisfy phishing resistance/user verification when needed?
6. **Server enforcement:** Do all API paths check step-up, including requests bypassing UI?
7. **Context:** Do risk signals carry source, timestamp, confidence, and TTL?
8. **Fail mode:** Do risk/IdP outages avoid auto-lowering assurance on sensitive actions?
9. **Purpose binding:** Does step-up bind subject, session, tenant, action, resource, and transaction?
10. **Freshness:** Do challenges/grants have appropriate TTLs and reuse limits?
11. **Atomicity:** Are challenges/grants consumed once; are race conditions handled?
12. **Commit check:** Are account, session, membership, and authorization re-checked before execution?
13. **UX:** Do prompts explain the action, offer approved alternatives, and mitigate prompt fatigue?
14. **Recovery:** Do users who lose authenticators have a separate recovery flow with sufficient assurance and audit?
15. **Monitoring:** Are metrics collected for trigger rate, completion, failure, false positives, abuse, and latency?
16. **Privacy:** Are logs free of proofs, OTPs, tokens, or unnecessary device info?
17. **Testing:** Have replay, cross-purpose, cross-tenant, bypass, race, stale session, and transaction tampering been tested?

## 22. Case study exercise

A learning platform requires MFA at login. After logging in, every session holds `mfa_verified=true` for 30 days. Users can change recovery email, add passkeys, export all grades, and grant admin roles without re-authenticating. The application only checks step-up in the frontend. When an access token is refreshed, the backend updates `last_authenticated_at` to the current time.

**Requirements:**

1. Identify at least **eight risks** across triggers, freshness, authorization, and session handling.
2. Classify the four sensitive actions by inherent risk and assurance requirements.
3. Design triggers based on action and `auth_time` rather than token refresh time.
4. Select appropriate step-up methods for adding passkeys and granting admin roles.
5. Design purpose/resource binding for exporting grades.
6. Propose server-side enforcement and permission re-checks at commit time.
7. Write tests for challenge replay, cross-action reuse, API bypass, and mid-flow session revocation.

**Reference hints:** MFA at login does not grant indefinite MFA clearance; token refresh does not update `auth_time`; each action requires distinct assurance; step-up grants bind purpose/resource/TTL; APIs must enforce and recheck account/session/membership before commit.

## 23. Key takeaways

- **Step-up triggers** decide when current authentication evidence is insufficient for the ongoing action or context.
- The most stable triggers usually come from action sensitivity; auth age, device, behavior, and account state add risk context.
- Distinguish session age, `auth_time`, and `step_up_at`. Token refreshes or background activity do not make authentication fresher.
- Not all MFA carries the same assurance; sensitive actions may require phishing-resistant passkeys/security keys or specific contexts.
- Step-up must be enforced server-side and bound to the exact subject, session, purpose, resource, transaction, and TTL.
- Challenges/grants need one-time consumption, anti-replay, and race handling; account/session/membership/authorization must be re-checked before commit.
- Step-up does not replace authorization, recovery proofing, or compromise handling; some cases require DENY or routing to recovery.

Step-up triggers are secure when the system can explain **which action needs additional evidence, why the current session is insufficient, which method satisfies policy, and within what scope the result may be used**. This reduces unnecessary prompts while protecting high-impact operations.
