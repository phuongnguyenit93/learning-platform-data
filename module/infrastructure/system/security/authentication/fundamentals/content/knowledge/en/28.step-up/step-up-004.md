# Authentication freshness — Ensuring authentication timing is sufficiently recent

**Authentication freshness** is how recent the most recent user authentication event is that the system can trust for a specific action. An active login session does not mean the user just authenticated. A session cookie may live for hours, an access token may have just been reissued, and a user may continue using the application without re-proving control of an authenticator. When a user performs a sensitive action, the system needs to know when the last authentication occurred, by which method, and at what assurance level.

**Step-up authentication** requires the user to re-authenticate or provide an additional factor when the current context is not strong enough for the impending action. Freshness is part of the step-up decision: the system evaluates authentication age, factor type used, assurance level, request risk, and resource policy. For instance, a session from earlier in the day may suffice to read documentation, whereas changing a recovery email, adding a new passkey, or transferring funds may require recent authentication with a stronger method.

This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, focusing on credentials, passwords, MFA, passkeys, tokens, sessions, and trust boundaries. Learners need to distinguish authentication freshness from session lifetime, token lifetime, and activity timeout; learn how to apply per-action policies, verify evidence from identity providers, and avoid refreshing freshness merely through background activity.

## 1. Learning Objectives

After this lesson, learners can:

1. Define authentication freshness and explain why a valid session alone does not prove the user recently authenticated.
2. Distinguish session creation time, last activity, token issuance time, and user authentication time.
3. Build freshness windows based on the action's risk level.
4. Design step-up flows to request re-authentication with appropriate factors.
5. Read and verify signals such as OIDC `auth_time`, `acr`, `amr`, and `max_age` per agreed profiles.
6. Bind step-up results to the exact account, session, transaction, and action.
7. Handle clock skew, token refresh, session renewal, retries, replays, and downgrades.
8. Design safe fallbacks when authenticators are unavailable without silently lowering assurance.
9. Write tests for fresh/stale authentication, insufficient factors, untrusted issuers, and sensitive actions.

## 2. What does freshness mean?

Freshness measures the elapsed time from the user's most recent authentication to the time of policy evaluation. A simple representation:

\[
\text{authentication age} = \text{current time} - \text{auth time}
\]

If policy permits at most 10 minutes, an authentication from 3 minutes ago may be considered fresh; an authentication from 45 minutes ago is stale for that action. The numbers are illustrative only. Each service must choose timeouts based on risk, credential type, required assurance, and legal/business requirements.

Freshness is not a global binary property of an account. The same authentication event can be fresh enough for one action yet too stale for another.

| Action | Example freshness policy | Rationale |
| --- | --- | --- |
| Viewing personal profile or normal materials | Can accept valid session without requiring new authentication | Lower risk and need for continuous UX. |
| Viewing sensitive personal data | Require authentication within a recent window per policy | Reduces risk of someone using an unattended open session. |
| Changing recovery email or phone number | Require fresh authentication and possibly MFA/passkey | Modifying recovery channels can take over account control. |
| Adding/removing passkey, security key, or TOTP | Require step-up and ceremony verification | New credentials can establish long-term access paths. |
| Disabling MFA or generating recovery codes | Require high assurance and potentially extra risk checks | Weakens account protection layers. |
| Approving payment or changing admin permissions | Require authentication close to transaction time, appropriate factor, and transaction binding | Limits session hijacking and mistaken approvals. |

Do not copy these example limits as universal standards. Clearly document the policy owner, rationale, scope, duration, accepted factors, and handling when freshness cannot be verified.

## 3. Freshness differs from session age, idle timeout, and token age

The following timestamps are frequently confused:

| Timestamp | Meaning | Does it prove the user just authenticated? |
| --- | --- | --- |
| `session_created_at` | Time the server created the session | No. The session could have been created after an older login or restored via another mechanism. |
| `last_seen_at` / idle activity | Time of most recent request using the session | No. Background requests or ordinary interactions are not authentication. |
| `token_iat` | Time the token was issued | Not necessarily. Tokens can be refreshed without user authentication interaction. |
| `token_exp` | Time the token expires | No. This is a token usage limit. |
| `auth_time` | Time the identity provider recorded user authentication | Can serve as freshness evidence if the issuer is trusted and semantics are properly understood. |
| `step_up_completed_at` | Time the system recorded step-up completion | Can be used for internal policy if events are verified, bound, and audited properly. |

A user may remain continuously active, extending idle timeout, while initial authentication grows increasingly stale. Similarly, a refresh token may issue new access tokens every hour without re-authenticating the user. If a system substitutes `iat` or `last_seen_at` for `auth_time`, an attacker holding a hijacked long-lived session could falsely appear freshly authenticated.

### 3.1. Timeline example

~~~mermaid
timeline
    title Session activity does not refresh authentication freshness
    09:00 : User authenticates with passkey
          : auth_time = 09:00
    09:05 : Access token issued
          : token_iat = 09:05
    10:00 : Access token refreshed
          : new token_iat = 10:00
          : auth_time still = 09:00
    10:20 : User opens profile page
          : last_seen_at = 10:20
          : auth_time still = 09:00
    10:25 : User requests recovery email change
          : Policy requires max auth age 5 minutes
          : Must step-up
    10:27 : User completes passkey challenge
          : New authentication event recorded
~~~

In this example, the fresh token and recent activity do not make the 09:00 authentication any newer. Only a newly verified user authentication event per policy updates freshness.

## 4. Data model for authentication events

To evaluate freshness, the system must store an authentication event with clear provenance and context. A single boolean field like `recently_authenticated=true` is insufficient.

Conceptual record:

~~~text
AuthenticationEvent:
  event_id
  account_id
  session_id
  issuer
  authenticated_at
  recorded_at
  authentication_methods
  assurance_context
  authenticator_references
  transaction_id
  result
  policy_version
  source
~~~

Meaningful fields:
- `authenticated_at`: when the authentication event actually completed according to a trusted source.
- `recorded_at`: when the application recorded the event; may differ due to network delay or queuing.
- `authentication_methods`: methods/factor classes used under agreed semantics.
- `assurance_context`: assurance level or context confirmed by the issuer.
- `authenticator_references`: internal reference to the involved credential; do not store secrets.
- `transaction_id`: links step-up to a pending action if applicable.
- `policy_version`: policy used for evaluation.

Freshness should be derived from verified events rather than trusting browser-submitted timestamps. Clients must never self-submit `auth_time=now` or claim `acr=high`. Timestamps and assurance must originate from a trusted identity provider or a verified server-side ceremony.

### 4.1. Time sources and clock skew

Systems require clock synchronization across identity providers, backends, databases, and resource servers. Clock drift can make tokens appear in the future, yield negative authentication ages, or mis-evaluate sessions.

- Use reliable system time sources and appropriate NTP synchronization.
- Store timestamps in UTC; convert time zones only for display.
- Define explicit, small, justified clock skew tolerance.
- Reject future timestamps exceeding tolerance.
- If issuer and relying party clocks drift, log the offset and handle per policy; never extend freshness indefinitely.
- Use monotonic clocks for internal elapsed measurements where suitable; use well-sourced wall-clock timestamps for audits and inter-system exchange.

## 5. Freshness policies by action and risk

A policy should specify at minimum:

| Component | Question |
| --- | --- |
| Action/resource | Which action or data is being protected? |
| Maximum authentication age | How old can the most recent authentication be? |
| Required assurance | What assurance level or context is required? |
| Allowed authenticators | Passkey, security key, MFA, password re-entry, or another method? |
| Transaction binding | Must authentication bind to a specific transaction? |
| Risk signals | Is elevation needed on anomalous device, location, IP, or behavior? |
| Fallback | How to handle when authenticators are unavailable? |
| Audit | Which events, policy versions, and results are logged? |

### 5.1. Illustrative policy matrix

| Action | Illustrative max freshness | Assurance/additional conditions |
| --- | --- | --- |
| Reading routine learning content | 8 hours or per session policy | Valid session and proper authorization. |
| Viewing sensitive personal records | 15 minutes | May require MFA depending on risk. |
| Changing recovery email | 5 minutes | Step-up with passkey/security key or policy-accepted method; verify new channel. |
| Adding new authenticator | 5 minutes | Reauthentication, transaction binding, and enrollment verification. |
| Disabling MFA | 2 minutes | Higher assurance, risk review, and potential delay/notification. |
| Granting admin permissions | Immediately within transaction | Phishing-resistant method, additional approval, and audit. |

These are illustrative examples of how to structure policies, not universally recommended thresholds. High-privilege accounts, sensitive data, and regulated environments require separate evaluation.

### 5.2. Freshness and assurance are two axes

A very recent authentication using a weak factor may be insufficient for an action requiring high assurance. Conversely, an authentication with a strong passkey that happened too long ago may no longer be sufficiently fresh.

<math value="\\text{Step-up required} = (\\text{auth age} > \\text{max age}) \\lor (\\text{assurance} < \\text{required assurance})"/>

Beyond these two conditions, policy may mandate device, transaction, tenant bindings, or risk signals. Never arbitrarily add points across weak methods to turn a weak factor into high assurance.

## 6. Step-up authentication flow

When a user requests a sensitive action, the backend evaluates the session, authentication event, and policy. If authentication is stale or assurance is insufficient, the system creates a time-limited step-up transaction bound to the action.

~~~mermaid
sequenceDiagram
    actor U as User
    participant APP as Application
    participant RP as Relying Party / Backend
    participant IDP as Identity Provider
    participant DB as Session + Auth Event Store
    U->>APP: Request recovery email change
    APP->>RP: POST /account/recovery-email
    RP->>DB: Read session and auth event
    DB-->>RP: auth_time older than policy
    RP->>RP: Create step-up transaction + challenge
    RP-->>APP: Request re-authentication
    APP->>IDP: Authorization request with max_age / assurance request
    IDP->>U: Re-authenticate via appropriate method
    U-->>IDP: Complete authenticator challenge
    IDP-->>APP: Authorization response / token
    APP->>RP: Send response and transaction binding
    RP->>IDP: Verify issuer, signature, auth_time, acr, nonce
    IDP-->>RP: Verified claims
    RP->>DB: Record new authentication event
    RP->>RP: Check freshness + assurance + transaction
    RP-->>APP: Allow to continue or deny
~~~

Never let the client decide step-up succeeded. The backend must verify results from the issuer or verify the ceremony directly, then verify the exact account/session and pending transaction.

### 6.1. Binding to the exact action

Step-up for one action must not automatically become a free pass for all other sensitive actions. A transaction should bind:
- Performing account and session.
- Action/resource and critical parameters.
- Random nonce/challenge, expiration, and single-use status.
- Required authenticator/assurance.
- Outcome and completion timestamp.

For example, authenticating to change a recovery email must not be reusable to grant administrative privileges. If the transaction expires, is already consumed, or action parameters change, a new transaction must be created.

## 7. OIDC: auth_time, max_age, acr, and amr

OpenID Connect provides useful signals for clients to evaluate authentication events. Understanding exact meanings and trusting claims only from verified issuers is essential.

### 7.1. auth_time

`auth_time` is an ID Token claim representing when end-user authentication occurred per OIDC. Clients can use it to calculate authentication age. This claim is distinct from `iat`:
- `auth_time` refers to when the user authenticated.
- `iat` refers to when the ID Token was issued.

When a token is issued after a refresh or a flow that did not re-authenticate the user, a newer `iat` does not prove a newer `auth_time`. Clients must verify signature, issuer, audience, expiration, nonce, and required claims before using `auth_time`.

If the ID Token lacks `auth_time` in a flow/policy requiring freshness, do not infer it from `iat`. Require the issuer to provide the claim under the appropriate profile or use another server-side verification source.

### 7.2. max_age

An OIDC Authorization Request can use `max_age` to ask the authorization server to ensure the user's most recent authentication is no older than the specified interval. If previous authentication is too old, the OP must interact to re-authenticate per OIDC Core; when `max_age` is requested, the ID Token must contain `auth_time`.

Illustrative request example:

~~~http
GET /authorize?
  response_type=code&
  client_id=studyhub-web&
  redirect_uri=https%3A%2F%2Fapp.studyhub.example%2Fcallback&
  scope=openid%20profile&
  max_age=300&
  state=<random-state>&
  nonce=<random-nonce>
~~~

`max_age=300` means the client requests a maximum authentication age of 300 seconds under OIDC semantics. This is a request to the OP; the client must still verify the ID Token and independently check `auth_time` against its own policy. Do not assume all OPs support it identically or that every configuration enforces strong factors.

### 7.3. prompt=login does not equate to high assurance

`prompt=login` instructs the OP to display login interaction per OIDC semantics. It does not inherently prove the user used MFA, a passkey, or a phishing-resistant factor. The user could simply re-enter the same weak password.

If an action requires a specific assurance, the client must request and verify the appropriate authentication context rather than just adding `prompt=login`.

### 7.4. acr and amr

- `acr` (Authentication Context Class Reference) indicates the authentication class/context asserted by the OP per an agreed profile.
- `amr` (Authentication Methods References) can describe the authentication methods used.

Do not assume strings like `mfa`, `pwd`, or `hwk` mean the same thing across every issuer. Client and OP must agree on profiles, values, semantics, and mapping into internal policies. A high `acr` only carries meaning when the relying party knows what the issuer defined and guaranteed.

Requesting `acr_values` can hint the desired context to the OP, yet the request does not guarantee the OP will satisfy it. The client must inspect returned values and deny/continue step-up if unmet.

## 8. SAML and non-OIDC systems

Not all systems use OIDC. In SAML, assertions can include authentication timing and context, such as `AuthnInstant` and `AuthnContextClassRef`. The relying party must check issuer, signature, audience, recipient, time conditions, subject confirmation, and context semantics per trusted metadata/profiles.

In internal systems, the backend can record authentication events upon verifying passkey/password/MFA. When doing so, ensure:
- Events are created only after the ceremony succeeds.
- Timestamps are generated by the server or taken from a trusted source.
- Events are bound to the right account/session.
- Methods and assurance are described per policy, never self-asserted by the client.
- Events cannot be modified by unauthorized services or users.

If an identity provider does not supply reliable freshness signals, the application must not guess from token issuance times. Request reauthentication via a supported flow or transition to a session/authentication service capable of event recording.

## 9. Choosing factors for step-up

Freshness answers "how recent was authentication"; assurance answers "how strong was authentication". Choose factors according to threat model and action.

| Method | Strengths | Considerations for step-up |
| --- | --- | --- |
| Password | Easy to deploy, familiar to users | Vulnerable to phishing/reuse; re-entering password does not create phishing resistance. |
| TOTP | Possession factor based on shared secret | Vulnerable to real-time phishing; verify codes, replay windows, and rate limits. |
| Push approval | Convenient UX | Push fatigue and accidental approval; requires transaction context, number matching, or equivalent binding. |
| Passkey/WebAuthn | Public-key signature bound to RP ID/origin, can resist phishing | Verify user verification, credential policy, and ceremony results; lost devices require secure recovery. |
| Security key | Possession of hardware authenticator; typically phishing-resistant | Key loss management, backups, and authenticator policies. |
| Client certificate/mTLS | Binds workload/client to private key | Usually better suited to machine identity than user step-up; distinguish principals. |

Not all actions need the same factor. For high-risk actions, prefer phishing-resistant methods and verify user verification per policy. Do not downgrade to SMS or email merely because strong methods are inconvenient if policy forbids it.

### 9.1. Step-up must not induce MFA fatigue

Never continuously send push prompts until the user accepts. Limit challenge counts, enforce rate limits, clearly display the action being requested, and allow rejection. For financial or administrative actions, bind challenges to transaction details to prevent approving a different request than what the user sees.

## 10. Protecting freshness from replay and downgrade

Freshness can be abused if a system only checks a timestamp without binding source, transaction, and assurance.

Scenarios:
- Attacker replays an old ID Token or assertion carrying a valid signature.
- Client alters `auth_time` in a self-submitted request.
- Backend uses a new access token's `iat` instead of authentication time.
- OP fails to satisfy `max_age` yet the client proceeds anyway.
- A weak method is accepted in place of a required strong factor.
- Step-up succeeds for transaction A but is reused for transaction B.
- A hijacked session reuses a still-valid step-up result.
- Clock skew causes an old assertion to look fresh.

Controls:
1. Verify signature, issuer, audience, nonce, expiration, and token/assertion conditions.
2. Use single-use transaction nonces/states with expiration and server-side binding.
3. Check `auth_time` instead of `iat` or activity time.
4. Check `acr`/`amr` against agreed mappings; reject silent downgrades.
5. Bind step-up events to session/account/action and restrict usage window.
6. Consume challenges once; detect replays and audit.
7. Bound clock skew and reject unreasonable timestamps.
8. If the issuer fails requirements, fail closed for sensitive actions or route to an approved fallback.

## 11. Fallback and UX when authenticators are unavailable

Users may lose a security key, switch phones, lack network connectivity, or be unable to use biometrics. Fallbacks must be pre-designed with appropriate assurance.

- Allow using a pre-enrolled backup authenticator that satisfies policy.
- If using recovery codes, check single-use, store verifiers securely, and revoke codes upon use.
- Recovery flows may require extra checks and waiting periods for high-risk changes.
- Manual support must enforce verification procedures, separation of duties, and auditing.
- Do not auto-downgrade to password or SMS if policy mandates phishing-resistant MFA.
- Do not let support agents bypass freshness simply because a user is insistent.
- Notify when recovery occurs or a new authenticator is added; send to previously verified channels if available.

If no policy-compliant method is available, deny or defer the sensitive action. Good UX explains how to restore access and when to retry, without pretending weak authentication equals strong authentication.

## 12. Freshness evaluation pseudocode

Example server-side logic:

~~~text
evaluateStepUp(account, session, action, now):
    policy = policyFor(action)

    event = latestVerifiedAuthenticationEvent(
        accountId=account.id,
        sessionId=session.id
    )

    if event is missing:
        return REQUIRE_STEP_UP

    if event.issuer not in trustedIssuers:
        return DENY_AND_AUDIT

    if event.authenticatedAt > now + allowedClockSkew:
        return DENY_AND_AUDIT

    age = now - event.authenticatedAt

    if age > policy.maxAuthenticationAge:
        return REQUIRE_STEP_UP

    if not policy.accepts(event.assuranceContext, event.methods):
        return REQUIRE_STEP_UP

    if policy.requiresTransactionBinding:
        if event.transactionId != action.pendingTransactionId:
            return REQUIRE_STEP_UP

    if event.sessionId != session.id:
        return REQUIRE_STEP_UP

    return ALLOW
~~~

This is illustrative pseudocode. Real implementations must verify event authenticity, session state, account lock, revocation, risk signals, and business authorization. If one authentication event applies across multiple requests, policy must explicitly define the reuse window and scope.

### 12.1. Completing step-up and updating events

~~~text
completeStepUp(transaction, verifiedResult):
    require transaction.status == pending
    require transaction.expiresAt > serverNow
    require verifiedResult.accountId == transaction.accountId
    require verifiedResult.sessionId == transaction.sessionId
    require verifiedResult.actionHash == transaction.actionHash
    require verifiedResult.authenticator satisfies transaction.policy

    atomically:
        mark transaction completed
        consume transaction.challenge
        append verified AuthenticationEvent
        mark transaction result as single-use or scoped

    return success
~~~

Never update events simply because a client called a "step-up complete" endpoint. Results must be verified from the authenticator/issuer and linked to the transaction before recording.

## 13. Lab exercise: Authentication freshness for StudyHub

**Context:** StudyHub has a web app, mobile app, and Course API. Users log in with a passkey or password + TOTP. They can read materials, view profiles, change recovery email, add passkeys, and edit grades if they are instructors. Access tokens are short-lived and refresh tokens are rotated.

### 13.1. Policy design

Create a policy for each action:
1. Define maximum auth age.
2. Define required assurance/ACR.
3. List accepted methods and insufficient methods.
4. Determine whether transaction binding is needed.
5. Choose how to request step-up via OIDC or direct WebAuthn.
6. Define fallback if a passkey or TOTP is lost.
7. Specify auditing, notifications, and challenge expiration.

Analyze these scenarios:
- User logs in with passkey at 08:00, refreshes access token at 11:00, and requests email change at 11:02.
- User logs in with password + TOTP at 10:00, but the action requires a phishing-resistant passkey.
- New ID Token has a current `iat` but `auth_time` from the previous day.
- OP returns an `acr` lower than the requested context.
- Two tabs simultaneously submit step-up for two different transactions.
- A step-up response is replayed after the transaction already completed.
- Backend clock is several minutes ahead of the OP.
- User loses their device and only has recovery codes.

### 13.2. Acceptance test suite

| Case | Expected outcome |
| --- | --- |
| Authentication event within freshness window and sufficient assurance | Allow continuation if authorization and transaction checks also pass. |
| Event too old | Require step-up; session may still remain active. |
| Access token freshly refreshed but `auth_time` old | Do not treat new token as fresh authentication. |
| `last_seen_at` just updated by background request | Do not refresh authentication freshness. |
| ID Token missing `auth_time` when required by policy | Do not infer from `iat`; require re-auth or deny per policy. |
| `auth_time` in the future beyond clock skew | Deny and audit. |
| Issuer not in trust configuration | Deny. |
| ID Token wrong issuer/audience/nonce/signature | Deny. |
| `max_age` requested but `auth_time` exceeds threshold | Step-up again or deny; never ignore. |
| `acr` lower than required assurance | Disallow action; require appropriate method. |
| `amr` not in agreed mapping | Do not guess; handle per policy. |
| Step-up event bound to another session | Deny. |
| Step-up event bound to another transaction | Deny. |
| Expired or already used challenge | Reject replay. |
| Two tabs performing step-up concurrently | Each transaction maintains separate binding; never mix results. |
| User denies push or fails to respond | Do not treat silence as approval; rate limit and keep pending/failed state. |
| Passkey unavailable | Allow only policy-approved fallback; never silently downgrade. |
| Clock skew within tolerance | Handle per published rule, log drift if needed. |
| Session revoked after step-up | Action blocked when backend checks state. |
| Account locked after authentication event | Disallow action based solely on old event. |
| Token/claim logged | Test fails; pipeline must redact. |

### 13.3. Self-assessment questions

1. How does authentication freshness differ from session age?
2. Why does a recent `token_iat` not prove the user just authenticated?
3. How do OIDC `auth_time` and `max_age` assist step-up?
4. Does `prompt=login` guarantee MFA or phishing resistance?
5. How should `acr` and `amr` be understood before mapping to policies?
6. Why must freshness and assurance be evaluated separately?
7. How do you prevent step-up for one transaction from being reused for another?
8. How does clock skew affect freshness checks?
9. When a strong authenticator is unavailable, what conditions must a fallback meet?
10. Why should background activity not automatically refresh authentication freshness?

**Completion criteria:** Learners can design per-action freshness policies, verify `auth_time` and assurance contexts from trusted issuers, bind step-up to sessions/transactions, handle clock skew/replay/downgrades, and prove via tests that token refreshes or activity cannot simulate a fresh authentication.

## 14. Operations and monitoring

Metrics to monitor:
- Rate of actions requiring step-up by action type and risk band.
- Step-up success, failure, timeout, and user cancellation rates.
- Distribution of authentication age at action time.
- Rate of issuers omitting `auth_time` or returning insufficient assurance.
- Fallback and recovery rates.
- Rates of replay, nonce/state mismatch, and transaction binding failures.
- Clock skew between issuers and relying parties.
- Rate of step-ups rejected due to revoked/locked sessions or accounts.
- Experience discrepancies across platforms and authenticator types.

Audits should record account/session reference, issuer, verified `auth_time`, assurance context, action, transaction ID, policy version, outcome, and rationale. Never log passwords, OTPs, private keys, cookies, refresh tokens, or full token responses. Restrict log access and establish appropriate retention.

When changing freshness windows, ACR mappings, or fallbacks, review security and accessibility impacts. Track both false acceptance and excessive step-up. If step-up rates spike suddenly, investigate issuer clocks, token refresh behavior, session policies, and application changes before loosening thresholds.

## 15. Further reading

- **OpenID Connect Core 1.0**: ID Token, `auth_time`, `max_age`, `prompt`, and authentication context.
- **RFC 9470 — OAuth 2.0 Step-Up Authentication Challenge Protocol**: how resource servers ask clients to perform step-up in certain OAuth architectures.
- **NIST SP 800-63B — Authentication and Authenticator Management**: reauthentication, session management, and authenticator assurance; consult the appropriate current edition.
- **W3C WebAuthn**: assertion verification when using passkeys/security keys for step-up.
- **SAML 2.0 Core / Profiles**: `AuthnInstant` and `AuthnContext` in assertions.
- **OWASP Authentication Cheat Sheet**: reauthentication for sensitive actions, sessions, and credential lifecycles.
- **OWASP ASVS**: verification criteria for sessions, authentication, and authorization.

In real deployments, identify which issuers can provide authentication evidence, claim semantics, freshness windows per action, and accepted step-up methods. **A valid session only proves the session has not been terminated by the system; authentication freshness is refreshed only when a new authentication event has been verified and satisfies both assurance and transaction policies.**
