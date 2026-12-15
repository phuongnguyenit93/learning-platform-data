# Risk-Based Assurance — Determining Assurance Levels Based on Risk

> **Chapter:** Assurance Levels  
> **Topic:** Risk-based assurance  
> **Scope:** Module SECURITY_AUTHENTICATION_FUNDAMENTALS explores authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on selecting and maintaining **authentication assurance levels commensurate with risk**, while protecting trust boundaries and mitigating phishing, replay, and login abuse.

## 1. What Is Risk-Based Assurance?

**Risk-based assurance** is determining **how strong and how fresh authentication evidence must be** based on the assets to protect, consequences of mis-authentication, user and operation characteristics, and risk signals of the current session. The system sets minimum assurance requirements for each access category, and can raise requirements or restrict actions when the context becomes dangerous.

For example: reading public lessons requires no login; viewing personal grades requires an authenticated session; changing recovery emails or adding passkeys may require reauthentication with a strong method; approving large payments may additionally require confirming transaction details. Those requirements stem from the **consequences of misgranting access**, not solely from geolocation or automated risk scores.

The core is distinguishing two concepts:

- **Risk:** the likelihood and impact of an incident, such as an attacker hijacking a session to alter payout details.
- **Assurance:** the reasonable confidence that verification, authentication, and/or identity federation were executed properly per technical and policy requirements.

A login from a familiar device may **look low risk**, yet that does not turn a weak password into a phishing-resistant passkey. Conversely, a new IP is merely a **risk signal**, not proof that the user is attacking.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **identity assurance, authentication assurance, and federation assurance** from a request's risk score.
2. Define minimum requirements by user type, asset, and action; avoid lowering mandatory requirements just because a risk score is low.
3. Model flows for risk checking, credential verification, step-up, session creation, and authorization across trust boundaries.
4. Evaluate the impact of phishing, replay, credential stuffing, stolen tokens, federated logins, and account recovery.
5. Write decision tables, session states, test criteria, and monitoring metrics for adaptive authentication mechanisms.

## 2. Risk-Based Authentication and Assurance Are Related, Not Synonymous

**Risk-based authentication (RBA)** typically analyzes login context signals such as device, behavior, history, IP, or automation indicators to adjust responses: allow, require an extra authentication step, restrict operations, or block. **Risk-based assurance** is broader: it asks whether authentication evidence and controls throughout the account lifecycle **meet the level required for the task's risk**.

One can imagine a conceptual decision function:

~~~text
Required assurance = policy(asset, task, role, impact, mandatory requirements)

Contextual risk = evaluate(trusted signals, signal quality, timing)

Current confidence = evidence(methods, credential, auth_time,
                              session, federation, recovery history)

Decision = enforce(required assurance, current confidence,
                   contextual risk, access permissions)
~~~

**Required assurance** is the threshold to meet; **current confidence** is what has been verified; **contextual risk** may prompt policy to require extra measures. These three parameters are not interchangeable.

For instance, administrative accounts are mandated to use a phishing-resistant method. A familiar IP is not a reason to waive that requirement. A session that passed MFA can still be blocked if evidence shows the session was revoked or the principal lacks permission on the resource. **Authentication** results do not replace **authorization** results.

| Question | Expected Result | Example |
| --- | --- | --- |
| How sensitive are the asset and task? | Minimum assurance policy | Changing a beneficiary requires stronger reauthentication than reading a profile. |
| What identity/evidence was checked? | Actually achieved assurance | Methods, how credentials were enrolled, most recent authentication timestamp. |
| Does the current request show anomalies? | Contextual risk assessment | Multiple failed attempts, consecutive push prompts, session just switched devices. |
| Does the principal have permission to act? | Authorization decision | Do not let account A edit B's data even if A passed MFA. |
| What action comes next? | Allow, step-up, delay, restrict, deny | Require fresh WebAuthn to add an authenticator. |

## 3. Understanding IAL, AAL, and FAL Properly

Frameworks such as the **NIST SP 800-63** document suite separate distinct assurance dimensions. This provides useful vocabulary when describing systems, yet claiming conformance to a specific level requires checking the full standard version and all relevant requirements.

| Assurance Dimension | Main Question | Example Evaluation Scope |
| --- | --- | --- |
| **IAL — Identity Assurance Level** | How was the enrolled person's identity verified? | Collection, validation, and verification of real-world identity attributes/records if business requires it. |
| **AAL — Authentication Assurance Level** | How strong are the authenticator and protocol in the current authentication event? | Factor count/types, authenticator protection, required phishing/replay resistance, session protection, lifecycle. |
| **FAL — Federation Assurance Level** | With what protections is identity/authentication info conveyed from IdP to RP? | Assertion mechanisms, recipient binding, protocol protections, verification requirements, and trust management. |

**Example 1:** A user self-creates an account via email, then logs in with a passkey. They may hold **strong cryptographic authentication proof**, yet the service still **has not verified their legal identity**. Do not infer high IAL from high AAL.

**Example 2:** An IdP performs MFA and the RP receives an ID token following protocol. The RP still needs to evaluate federation requirements, verify issuer/audience/signature, and map the right subject. "IdP has MFA" must not be treated as proof that all identity federation is secure.

**Example 3:** Rules state "administrators must achieve strong phishing-resistant authentication." Never label a method "high AAL" just because the UI has two screens; one must check the exact authenticator, enrollment/recovery procedures, technical requirements, and session policy.

Assurance is an **evaluation outcome across the entire system**, not merely a property of an "MFA enabled" toggle.

## 4. Building a Risk Model Before Setting Policy

To apply risk-based assurance consistently, first identify what can be compromised and its consequences.

### 4.1. Enumerate Assets and Actions

For example, a learning platform might classify:

- Public course content: low impact if mis-accessed.
- Learner profiles, submissions, and contact info: impact on privacy and integrity.
- Changing recovery email, enrolling MFA, linking IdP: impact on **future account control**.
- Approving refunds, changing payout accounts, granting admin roles: high financial and privilege impact.
- Issuing API tokens or rotating service authentication keys: can amplify impact across many accounts.

Assess **confidentiality**, **integrity**, **availability**, and impact on users/organizations. Read and write operations on the same resource can carry different risk levels.

### 4.2. Identify Threat Actors and Attack Scenarios

| Scenario | What the Attacker Might Hold | Consequence if Policy Is Wrong |
| --- | --- | --- |
| Credential stuffing | Leaked username/password pairs | Mass takeover of password-only accounts. |
| Real-time phishing | Password and OTP just entered on fake site | Bypassing code-based MFA and seizing session. |
| Token/cookie theft | Pre-authenticated session | Performing operations without possessing the authenticator. |
| Account recovery takeover | Access to email or weak support channel | Replacing credentials and locking out the true owner. |
| Insider or confused deputy | Account with partial privileges | Crossing tenants, altering data, or mis-granting roles. |
| Transaction replay | Captured OTP, challenge response, or request | Re-completing auth/transaction steps if unbound. |
| Locking out legitimate users | Ability to send endless MFA attempts | Causing denial of service and forcing users onto weak recovery paths. |

**The threat model must account for exception paths**, especially when users lose devices, change phone numbers, get locked out, or need support.

### 4.3. Establish Baseline Requirements and Exemptions

Policies have two condition groups:

1. **Mandatory:** minimum authenticator type, phishing resistance for sensitive roles, TLS, permission checks, business or regulatory requirements. Do not use a low contextual score to bypass these conditions.
2. **Adaptive:** when anomalies appear, require reauthentication, additional evidence, restrict actions, manually review, or block.

For auditability, policies must clearly document **who approves, applicable scope, version, effective date**, exception handling, and decision rationale. Avoid letting each endpoint invent inconsistent assurance logic.

## 5. Risk Signals: Useful, Yet Not Proof of Identity

Adaptive mechanisms may weigh multiple signals; each has limitations and specific reliability.

| Signal | What Can It Suggest? | Limitations and Cautious Usage |
| --- | --- | --- |
| IP, ASN, proxy network, IP-inferred location | Connection from new or previously abused infrastructure | VPNs, NAT, mobile networks, inaccurate geolocation; do not use to precisely identify a person. |
| Known device/browser | Familiarity of access environment | Cookies can be stolen; fingerprints can change, be spoofed, and affect privacy. |
| Login history and session changes | Sudden jumps between contexts, multiple strange sessions | History may be sparse; once an account is hijacked, "familiar behavior" can be mimicked. |
| Failed password/OTP counts, push frequency | Credential stuffing, brute force, MFA fatigue | Easily abused to trigger lockouts; combine with rate limiting and recovery mechanisms. |
| Authenticator status | Newly enrolled device, recently revoked credential, recovery event | Data must come from a trusted audited system; do not trust client-sent flags. |
| Transaction behavior | High value, new recipient, velocity anomaly | Can be legitimate behavior; consider transaction content confirmation. |
| Attestation / managed device signals | Compliance with hardware/device policy | Trustworthy only when source and signature are verified; not equivalent to proving user identity. |
| Results from IdP | Authenticated methods, timestamp, and context | Use only after verifying assertion/token and agreeing on interpretation. |

A signal should carry **source, timestamp, confidence, expiration, and intended use**. Never treat a header like **X-Device-Trusted: true** or a self-reported JavaScript browser property as a trusted signal without a verification mechanism.

**Unknown risk** differs from **low risk**. If monitoring is down, device info is missing, or the IdP omits agreed context, policy must fall back to a predefined safe state. For sensitive operations, never auto-allow because risk scores are missing.

### Privacy and Fairness Limits

Continuous tracking can push products to over-collect location, device, and behavioral data. Collect only signals genuinely needed for decisions, limit retention and access, provide transparent notice, and avoid turning protected personal characteristics into suspicion criteria.

Users who travel frequently, use VPNs, rely on assistive devices, or switch networks often may get flagged more. Test for **false positives** and provide accessible alternative authentication options rather than indefinite lockouts.

## 6. From Signals to Decisions: Building Explainable Policies

Systems typically split evaluation into three steps: **determine minimum requirements**, **evaluate contextual risk**, **enforce controls**.

~~~mermaid
flowchart TD
    A["Login or operation request"] --> B["Identify account, tenant, task"]
    B --> C["Load minimum policy by role and task"]
    C --> D["Verify current evidence / session state"]
    D --> E["Collect risk signals from trusted sources"]
    E --> F{"Meets minimum assurance?"}
    F -- "No" --> G["Step-up / block / support workflow"]
    F -- "Yes" --> H{"Current risk acceptable?"}
    H -- "No" --> I["Increase checks, restrict, or deny"]
    H -- "Yes" --> J["Check permissions for resource"]
    J --> K{"Allowed?"}
    K -- "No" --> L["Deny"]
    K -- "Yes" --> M["Execute and audit appropriately"]
~~~

Ordering may differ between login and business operations, yet **every successful path** must satisfy both assurance requirements and access permissions.

### 6.1. Illustrative Decision Table

Suppose an application classifies tasks into three internal tiers: **BASIC**, **SENSITIVE**, **PRIVILEGED**. These are product-defined names, **not standard AAL labels**.

| Task | Minimum Requirement | If Anomalous Signals Appear | When Evidence Is Insufficient |
| --- | --- | --- | --- |
| View personal lessons | Valid session at account baseline | May require reauthentication or restrict operations | Redirect to login. |
| Change display name | Valid session and CSRF/permission checks | Require fresher authentication if session takeover suspected | Do not write data. |
| Change recovery email | Sufficiently strong reauthentication, verify new channel | Delay/additional checks, notify old channel | Do not activate new email. |
| Add or remove passkey | Fresh evidence from authenticator meeting required level | Increase checks, audit-log, and notify | Keep current credentials, route to controlled recovery. |
| Grant admin privileges | Phishing-resistant method, approval permission, org policy | Can block and require independent verification workflow | Do not grant privileges. |
| Change payout details | Sufficiently fresh strong authentication; may bind recipient/amount | Risk-appropriate step-up or manual review | Do not execute transaction. |

Time thresholds, attempt limits, and "high risk" definitions must be approved based on real impact. Do not copy threshold values from another product as if they were standard requirements.

### 6.2. Illustrative Scoring Example

A team might use a **0–100** score operationally, yet this is **only an example model**, not an attacker probability or a standard-prescribed number:

~~~text
Signals:
  +25  Multiple credential failures in a short window
  +20  Authenticator recently enrolled via risky flow
  +20  New device or session lacking trusted history
  +30  Credible signs of phishing/replay
  +15  Unusual financial action request

Scores are used to escalate review within policy bounds.
Never subtract points to waive mandatory MFA/phishing resistance.
Never treat score 0 as proof an account is guaranteed safe.
~~~

Drawbacks of additive scoring include signals being **correlated** (new IP and new location stemming from one cause), manipulated by attackers, and drifting over time. Real deployments need versioning, calibration on proper data, accuracy testing, and impact monitoring. Signs of revoked sessions or locked accounts usually demand **direct deny rules**, not neutralization by "good" points.

## 7. Achieved Assurance Must Rely on Verified Evidence

After the verifier accepts a credential, the system can create an **authentication context** bound to the principal and session:

~~~json
{
  "accountId": "acc-1742",
  "tenantId": "tenant-A",
  "authTime": "2026-11-22T04:00:00Z",
  "methods": ["password", "webauthn"],
  "phishingResistantVerified": true,
  "assurancePolicy": "privileged-v3",
  "sessionId": "<opaque-session-reference>"
}
~~~

This is an **illustrative structure**, not a standard token format. Fields enter the trusted context only after the server **actually verifies** evidence per protocol. Never accept these values from a client body to self-elevate assurance.

- **accountId/tenantId** identify the internal principal and scope.
- **authTime** is when meaningful credential verification occurred per policy, not auto-updated merely by refreshing an access token.
- **methods** represent completed methods, though interpreting assurance still depends on configuration and lifecycle details.
- **phishingResistantVerified** is set only when the verifier checks protocol qualifications, such as WebAuthn with valid challenge, origin, and RP ID.
- **assurancePolicy** or policy version helps explain why a decision was made; does not by default equal a standard AAL.
- **sessionId** must be protected; do not log live bearer tokens or return them in structures meant for untrusted parties.

**Assurance should not increase merely from a token refresh.** A new token may carry the exact same old authentication result; reauthentication requires a verifier event checking fresh authenticator proof.

## 8. Step-Up: Increasing Evidence When Risk or Impact Increases

**Step-up authentication** requires the user to perform an additional authentication step or reauthenticate with a stronger method to meet new requirements before acting.

Example:

~~~text
09:00  User logs in; server verifies password + TOTP.
       Session S1 is created with authTime=09:00.
10:15  User views course progress: S1 remains suitable.
10:20  User wants to change recovery email:
       Policy requires recent, sufficiently strong reauthentication.
       Server creates STEP_UP transaction only for CHANGE_RECOVERY_EMAIL.
10:21  User authenticates with passkey at right RP ID/origin.
       Server verifies challenge, signature, UP/UV per policy.
10:22  Server re-checks transaction, account state, permissions, and new email.
       Completes email change, audit-logs, and sends appropriate alerts.
~~~

Good step-up must bind to the **exact account, exact session, exact purpose, exact transaction, and expiration**. Never accept an OTP/challenge from login flow A to bypass step-up on account B. For sensitive actions, bind approval to **transaction contents**: recipient, amount, resource, or privileges being changed.

### Step-Up Differs from Arbitrary Re-Login Prompts

Showing another password box does not automatically ensure higher strength, especially when the attacker already has the password or can phish again. Identify the **missing factor**, the strength of the new method, and its phishing resistance.

A user who already authenticated via a policy-compliant UV passkey may not need to type an extra password just to have "two steps." Conversely, when an action requires tighter transaction binding, even an MFA session may require fresh confirmation.

### Transaction States

~~~text
AUTHENTICATED_BASELINE
        |
        | request high-impact action
        v
STEP_UP_REQUIRED
        |
        | server issues one-time challenge bound to account/session/action
        v
STEP_UP_PENDING
        |
        | verifier checks credential, expiry, binding, replay protection
        v
STEP_UP_VERIFIED
        |
        | server checks authorization and action data again
        v
ACTION_COMMITTED
~~~

States **EXPIRED**, **FAILED**, **CANCELLED**, or **REVOKED** must never transition directly to `ACTION_COMMITTED`. A consumed transaction must not complete a second time; protect state data with atomic operations or equivalents under concurrent requests.

## 9. Trust Boundaries in Adaptive Assurance Systems

An architecture may include: client app, authentication service/verifier, risk engine, credential store, session/token service, federated IdP, and resource APIs.

~~~mermaid
flowchart LR
    U["User and authenticator"] --> C["Untrusted client"]
    C --> V["Verifier / Authentication service"]
    V <--> CR[("Credential store")]
    V --> R["Risk engine and policy"]
    R --> V
    V --> S["Session / token service"]
    S --> C
    C --> API["Resource API"]
    API --> P["Authorization policy"]
    API --> D[("Data")]
    IDP["Configured trusted IdP"] --> V
~~~

At least five questions must be answered:

1. **Who supplies signals?** Client signals are only raw inputs. If device attestation or managed machine signals are used, verify source, timestamp, signature, and purpose.
2. **Who computes risk?** The risk engine can advise raising requirements; it cannot create principals or grant permissions. Risk engine outputs need anti-tampering protection and reasonable lifetimes.
3. **Who verifies credentials?** The verifier checks passwords, TOTP, passkey signatures, certificates, or IdP messages via established trust mechanisms.
4. **Who records assurance results?** The server creates sessions/tokens from checks performed. Do not let clients edit `authTime`, `acr`, `mfaPassed`, or `userId` to escalate privileges.
5. **Who decides resource usage?** The API checks session/token, required assurance, tenant, and authorization at execution time; an upstream auth gateway does not replace resource-level authorization.

If assurance state is carried in a JWT, the API must verify signature, issuer, audience, expiry, allowed algorithms, and related conditions. If policy/account status changes while a token is valid, apply **short-lived tokens, introspection, or revocation** strategies per risk. A token with valid assurance claims still grants no permissions beyond current policy.

## 10. Phishing, Replay, and Login Abuse

Risk scores do not fix cryptographic weaknesses in an authenticator.

### 10.1. Real-Time Phishing

An attacker sets up a fake site, collects the password, then prompts for TOTP/SMS OTP. The code is relayed immediately to the real site; sometimes the attacker also captures the session cookie. A risk engine may notice anomalies, yet if signals are insufficient, the attacker still bypasses code-based MFA.

**Control:** prefer phishing-resistant methods like WebAuthn/passkeys when policy requires, checking challenge, RP ID, origin, signature, and appropriate flags. For client certificates/smart cards, evaluate protocol, server bindings, and key protection. **An OTP does not become phishing-resistant just by having a time limit.**

### 10.2. Replay and Misuse of Context

An expired OTP will be rejected, yet an **unexpired** code must also be rejected if already used, wrong account, or wrong purpose. TOTP verifiers must prevent re-accepting previously used codes/time steps per policy and handle concurrent requests. WebAuthn needs random, valid challenges bound to the exact transaction and never reused.

Bearer tokens can be used multiple times across valid requests; counter stolen-token risks through storage protection, lifetimes, scope/audience limits, revocation, and sender-constrained tokens where appropriate. **Do not equate challenge replay resistance with access token operation.**

### 10.3. Credential Stuffing and MFA Fatigue

Mass testing of leaked passwords can prompt the risk engine to raise requirements or rate-limit. Throttle across multiple dimensions (account, IP, device, transaction), monitor failure rates, and guard against abusive lockouts. For push MFA, displaying login info, number matching, push limits, and "not me" reporting reduce fatigue approvals.

### 10.4. Post-Authentication Session Hijacking

A session created after strong MFA can still leak via XSS, device malware, or mishandled tokens. Use appropriate `Secure`/`HttpOnly`/`SameSite` cookies, CSRF protection when needed, XSS prevention, session ID rotation post-login, timeouts, revocation, and step-up for sensitive tasks. Assurance **does not mean an invulnerable session**.

## 11. Federation: IdP Assurance Does Not Automatically Become RP Assurance

In OpenID Connect, a **Relying Party (RP)** may rely on an **Identity Provider (IdP)** to authenticate users. Before trusting the result, the RP must perform proper protocol verification: issuer, audience, signature, expiration, `nonce` when applicable, `state`/PKCE in applicable flows, and map identity by **issuer + subject** within required scope.

Claims that can assist evaluation:

- **auth_time:** authentication timestamp; useful for evaluating freshness when returned per protocol and verified.
- **amr:** authentication methods used, per vocabulary agreed between IdP and RP.
- **acr:** authentication context/class per inter-party agreement.

**There is no universal rule that an `amr` string containing `"mfa"` satisfies all RP requirements.** The RP must know which methods the IdP used, their phishing resistance, recency, and authenticator recovery/enrollment practices per the trust contract.

For example: the RP requires phishing-resistant authentication for admin privileges. The IdP reports only `"password+SMS"`, which despite two factors **does not prove** phishing resistance. The RP must demand an appropriate authentication step or deny per policy.

When requesting elevated authentication from an IdP, do not rely merely on the redirect returning: **inspect the actual response and assurance info** before allowing the action. If the IdP omits agreed context, apply a predefined fallback policy.

### Identity Linking and Risk

Never auto-merge two accounts just because emails from two IdPs match. Emails can change or be reassigned; `sub` is meaningful within the scope of `iss`. Linking a new credential or new IdP to an existing account may require step-up, proof from both the existing account and new identity, conflict checks, notifications, and auditing. If linking is wrong, high login assurance will not save data belonging to a wrongly merged account.

## 12. Recovery: The Weakest Path Can Decide Whole-Account Risk

When users lose a passkey or MFA device, systems need a recovery flow. Yet recovery is **a path that changes account control**, not merely a customer support task.

### 12.1. Modeling Recovery as a Security Event

A flow might include:

1. Locate the account by identifier while avoiding leaking too much info on account existence.
2. Collect recovery evidence per risk policy; do not treat knowing an email, name, or birthdate as sufficient proof.
3. Verify pre-issued recovery codes, backup authenticators, contact channels, or controlled support workflows depending on impact.
4. Limit attempts, set expirations, prevent code reuse, defend against social engineering, and record appropriate evidence/decisions.
5. Revoke or disable lost authenticators; consider revoking old sessions/tokens and alerting via remaining trusted channels.
6. Issue new credentials via a strict enrollment workflow, requiring extra checks before immediately unlocking ultra-sensitive actions if policy requires.

A **recovery code** or email link may be a valid path to restore access in a specific system, yet it does not give a newly recovered session the same assurance as a session authenticated via a phishing-resistant method. Policy may set a **RECENTLY_RECOVERED** state, restricting adding credentials, changing payout details, or granting special roles until additional requirements are met.

### 12.2. Rules That Risk Scores Cannot Bypass

If an administrative account mandates a phishing-resistant authenticator, one cannot conclude "familiar device, so skip MFA this time." If support staff can waive the condition, support itself becomes the attack target. Exceptions must be controlled, authorized, and audited while still meeting organizationally mandated assurance levels.

### 12.3. Impact of Contact Information Changes

Emails and phone numbers can change ownership. A **verified_at** field only says it was verified at a point in time, not that the same person still controls it forever. Changing a recovery email should require a sufficiently strong session check, verifying the new channel, and notifying the old channel when appropriate. Never let the new recipient of an old phone number inherit an account's history simply by receiving SMS.

## 13. Designing a Practical Policy Engine

A policy engine can take **request context**, **principal/session**, **account status**, **risk signals**, and **action assurance requirements**, returning a reasoned decision.

### 13.1. Input/Output Contract

~~~text
Input:
  actorAccountId, tenantId, action, targetResource
  authenticatedMethods, authTime, assuranceEvidence
  sessionStatus, credentialStatus, recoveryEvents
  verifiedRiskSignals, policyVersion

Output:
  decision: ALLOW | STEP_UP | DENY | REVIEW
  reasonCodes: [ ... ]
  requiredEvidence: [ ... ] (when STEP_UP)
  stepUpTransaction: <server-generated reference> (if needed)
  policyVersion: ...
~~~

**ALLOW** applies only after permission checks. **STEP_UP** indicates insufficient evidence where a valid method exists to satisfy requirements. **DENY** is for forbidden actions, revoked sessions, locked accounts, or constraint violations. **REVIEW** is for actions designated as needing manual workflow, not a path auto-granting access while waiting.

Avoid letting the risk engine sign tokens directly or grant roles. Its role is **supplying policy-driven signals/decisions**; the authentication service and authorization layer remain responsible for verifying evidence and permissions.

### 13.2. Pseudocode for Checking a Sensitive Task

~~~java
Decision authorizeSensitiveAction(Request request, Session session) {
    Principal actor = sessionVerifier.requireValidPrincipal(session);
    Account account = accountStore.requireActive(actor.accountId());
    Resource target = resourceStore.loadForTenant(
        actor.tenantId(), request.targetId());

    // Is the actor allowed to operate on this resource?
    if (!authorizationService.canPerform(actor, request.action(), target)) {
        return Decision.deny("NOT_AUTHORIZED");
    }

    AssurancePolicy policy = policyStore.forAction(
        account.tenantId(), actor.roles(), request.action());

    RiskSignals signals = signalCollector.collectVerified(
        actor, session, request, target);

    if (session.isRevoked() || account.isLocked()) {
        return Decision.deny("REVOKED_OR_LOCKED");
    }

    if (!assuranceService.meetsRequiredEvidence(
            session.authContext(), policy.minimumEvidence())) {
        return Decision.stepUp(policy.requiredAuthenticator());
    }

    RiskDecision risk = riskEngine.evaluate(signals, policy);
    if (risk.mustDeny()) {
        return Decision.deny("RISK_POLICY_DENY");
    }
    if (risk.needsFreshAuthentication()
            || assuranceService.isTooOld(session.authContext(), policy)) {
        return Decision.stepUp(policy.requiredFreshEvidence());
    }

    return Decision.allow(policy.version());
}
~~~

This is **pseudocode illustrating responsibility boundaries**, not a runnable library. In real systems, permissions/status must be verified **again at commit time**, guarding against TOCTOU if permissions or transaction data change between step-up and execution, managing race conditions, and using verified authentication/protocol components.

### 13.3. Separating Decisions from Risk Scores

Avoid a single comparison like "score < 50 allows login, score ≥ 50 blocks." Hard constraints are enforced **before or independently of** risk scores:

- Revoked session or invalid token signature → **DENY**, no scoring needed.
- User lacks permission on resource → **DENY**.
- Method fails minimum requirements → **STEP_UP/DENY** per policy.
- Signals indicate suspected session hijacking → **STEP_UP/REVIEW/DENY** by confidence and impact.
- All checks complete → **ALLOW** scoped to the specific action.

If the scoring model fails, fallback outcomes must be defined per task group. Never **fail open** on high-risk actions merely because the risk engine did not respond.

## 14. Sessions, Tokens, and Authentication Freshness

After login, applications usually maintain usability via session cookies or access tokens. Risk-based assurance evaluation must also inspect **authentication freshness** and session hijack potential.

| Carrier/State | Role | Key Requirements |
| --- | --- | --- |
| Session ID in cookie | References server-side session state | Random, unpredictable, appropriate `Secure`/`HttpOnly`/`SameSite`, lifetime, revocation, ID rotation after login. |
| Access token | Grants API access scope for a set duration | Check issuer, audience, signature/introspection, expiry, scope/permissions, and token protection. |
| Refresh token | Obtains new access tokens without re-entering credentials each time | Secure storage, rotation or appropriate sender binding, reuse detection, revocation. |
| Authentication context | Evidence and timestamp of authentication | Not client-editable; never advance `authTime` merely from token refresh. |
| Step-up transaction | Binds an elevation request to a session/task | Random challenge, purpose, expiration, replay prevention, single-use. |

A session may be valid for reading documents yet too old to permit changing credentials. That is the difference between an **active session** and a **sufficiently fresh authentication event**. With JWTs, old tokens carrying assurance claims do not automatically reflect policy changes or credential revocation; choose lifetimes, state-checking mechanisms, and reauthentication steps accordingly.

When demanding reauthentication, the UI must clearly present **what operation the user is about to authorize**, especially permission changes or transactions. Never extend all special privileges indefinitely after one step-up.

## 15. Operating, Measuring, and Testing Policies

Risk-based assurance must be evaluated by both **attack prevention** and legitimate user experience.

### 15.1. Metrics to Track

- Login success/failure rates by method and risk group, after separating automated traffic.
- Counts of step-ups requested, completed, and cancelled; rate of legitimate users wrongly blocked (**false positives**).
- Events of OTP/challenge replay, reported phishing, MFA fatigue, credential stuffing, revoked sessions.
- Recovery counts, authenticator changes, recovery completion times, suspected support abuse incidents.
- Share of phishing-resistant methods used for sensitive account groups.
- Decision latency, missing-signal incidents, impact of model/policy changes by version.
- Unauthorized-access incidents, because **MFA does not replace authorization**.

Do not store OTPs, recovery codes, private keys, session cookies, or bearer tokens in logs. For behavioral and device info, collect only what suffices to detect risk and evaluate effectiveness, with proper retention/deletion policies.

### 15.2. Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| New IP yet valid passkey, ordinary task | Apply risk policy; do not assume attack solely from IP. |
| Admin task from familiar IP with password only | Fails minimum method requirement. |
| Already-used TOTP submitted again within time window | Rejected per replay policy. |
| Account switched mid-MFA/step-up | Old transaction does not apply to new account. |
| Token with wrong audience or issuer | Rejected before computing assurance. |
| Client sends `"risk=low"` or `"mfa=true"` | Has no effect on elevating assurance. |
| Session revoked while token is unexpired | Rejected at checkpoints with revocation checks. |
| Refresh token reissued | Does not auto-update `authTime` to current time. |
| IdP returns `amr` insufficient for phishing-resistance requirement | Do not elevate assurance; require appropriate flow. |
| Newly changed and unverified email | Not used as trusted recovery channel. |
| Recently weak-recovered account attempts to grant admin role | Apply restriction policy and strong reauthentication. |
| Two requests use the same step-up challenge | At most one transaction completes; verify atomicity. |
| Risk engine unresponsive | System executes fallback policy, does not auto-open sensitive actions. |
| Strongly authenticated user A calls resource B | Denied if missing resource or tenant permission. |
| Amount altered after transaction confirmation | Reject or require re-approval over new data. |

### 15.3. Evaluating Impact When Changing Policies

Before rolling out new rules broadly, use **shadow evaluation** (computing trial decisions without enforcing) on properly governed data to measure false-block rates. Then deploy to small cohorts, compare risks and impacts, with policy rollback capability if incidents arise. Never use trial rollouts to drop mandatory protections on sensitive accounts.

Re-evaluate over time because attackers learn to evade signals while user devices and contexts shift. Retain **policy version, reason code, and outcome** trails to investigate decisions without logging secret data.

## 16. Case Study Exercise: Tuition Payment and Training Administration System

A platform has three roles: **student**, **accountant**, and **administrator**.

- Students view class schedules using a routine login session.
- Accountants change the bank account receiving tuition refunds.
- Administrators add a new SSO method for the entire organization.

The system receives these scenarios:

1. A student logs in with password + TOTP from a new mobile network, with no other anomalies.
2. An accountant passed TOTP this morning, and in the afternoon changes a beneficiary account from a never-before-seen browser.
3. An administrator logs in using a registered passkey, yet the account just underwent manual recovery.
4. A new IdP sends an ID token whose email matches an admin account, including an `"mfa"` claim but without an assurance-level agreement.

**Design questions:**

- Which actions need baseline assurance, and which need reauthentication or transaction confirmation?
- Which factors are mandatory constraints never waived even when risk scores are low?
- For the accountant case, how should the new-device signal escalate checks while still allowing legitimate users to proceed?
- What prevents a newly recovered account from immediately granting new privileges?
- Why cannot matching email and an unverified `"mfa"` claim be used to link a new IdP?
- If the accountant's session was stolen after MFA, what mechanisms still mitigate damage?

### Analysis Guide

**Case 1:** a new network is a low-confidence signal; if baseline is met, the student can proceed per policy with monitoring. Do not automatically infer high risk just from a different IP.

**Case 2:** changing a beneficiary has financial impact, so require sufficiently fresh, strong authentication matching transaction baseline, and potentially confirmation bound to **recipient/amount**. The new device raises risk; the server may step up and send an independent notification while re-verifying all data at commit time.

**Case 3:** recent recovery may have altered evidence of account control. Policy can temporarily restrict administrative tasks, require a sufficiently strong authenticator verified under a trusted process, and require necessary checks/co-approvals.

**Case 4:** the RP must verify the ID token and IdP relationship, process `issuer + subject` per policy, and require controlled identity linking; email and an `"mfa"` claim are insufficient to identify the account or assurance level.

**General defenses:** per-task policy; session and token protection; short-lived, replay-resistant step-up transactions; per-resource authorization; commensurate recovery assurance; auditing sufficient to explain decisions.

## 17. Self-Assessment Questions

1. Why does "low contextual risk" not prove a weak credential has become a strong credential?
2. Which three aspects of identity assurance do IAL, AAL, and FAL focus on?
3. Why must **required assurance** be distinguished from **achieved assurance**?
4. Does a newly issued token after refresh mean the user just reauthenticated?
5. Why might an unexpired OTP still be rejected during step-up?
6. Through which key protocol checks does WebAuthn resist phishing?
7. Why can removing a passkey via a support call negate a phishing-resistance requirement?
8. When an IdP returns `"mfa"` in `amr`, what must the RP know before accepting it for a sensitive operation?
9. Why should a risk engine not directly sign tokens or assign access permissions?
10. If a user has strong assurance yet lacks permission to edit another account, what must the API do?
11. Why test the case of two concurrent requests completing the same challenge?
12. What metrics must be measured so policy reduces attacks without causing mass false lockouts?

**Answer hints:** (1) Familiar IP/device does not alter evidence type or properties; (2) identity proofing, authentication, federation; (3) requirements must be compared against what the verifier actually checked; (4) no, `authTime` must reflect actual authentication events; (5) wrong account/purpose, already used, or expired challenge; (6) challenge, signature, RP ID/origin, and UP/UV flags per policy; (7) weak recovery is a replacement path for strong credentials; (8) agreed meaning, freshness, methods, and IdP evidence; (9) separate risk signals from principal verification and authorization; (10) deny; (11) to detect replay/race conditions; (12) false-block rate, step-up metrics, incidents, and segmented real-world outcomes.

## 18. Key Takeaways

**Risk-based assurance is designing and enforcing assurance levels commensurate with action consequences, grounded in real authentication evidence and trustworthy contextual risk.** Risk evaluation helps select additional measures, yet does not turn a behavioral signal into a credential and does not allow lowering mandatory requirements. A complete design must cover authenticator enrollment, phishing/replay resistance, IdPs, sessions/tokens, step-up, authorization, recovery, monitoring, and legitimate user experience.

When reviewing a decision, ask: **Which asset is at stake? What is the minimum assurance requirement? What did the verifier actually prove, and when? Which signals can be spoofed? If a credential or session is compromised, what layers remain? Who is responsible for authorizing the final action?**
