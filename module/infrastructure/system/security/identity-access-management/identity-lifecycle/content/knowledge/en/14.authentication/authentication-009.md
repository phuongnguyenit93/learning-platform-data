# Step-Up Authentication – Strengthened Authentication in the IAM Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain what **step-up authentication** is and distinguish it from initial login, reauthentication, MFA, identity proofing, and authorization.
- Identify sensitive actions requiring higher authentication assurance, based on risk, method used, authentication recency, and session context.
- Design step-up flows across applications, the **Identity Provider (IdP)**, users, and backend authorization enforcement points.
- Understand how to use and verify **OIDC, SAML, and WebAuthn/passkey** signals, along with each signal's limitations.
- Connect step-up with **Joiner–Mover–Leaver (JML)**, SSO, SCIM, RBAC/ABAC, privileged accounts, and non-human identities.
- Control sessions, challenges, high-risk actions, authenticator recovery, residual access, and audit evidence.

## 1. What is Step-Up Authentication?

**Step-up authentication** is the process of requiring a user to **re-prove or supply additional authentication evidence at a more suitable assurance level** before an operation carrying higher risk than the current session's routine activity.

For example, an employee logged in via SSO to read documents. When they request administrative privileges, export sensitive data, or change MFA methods, the application may demand stronger or fresher authentication even if the current session has not expired.

Step-up rests on the principle that **a valid login session is not automatically trustworthy enough for every action across the entire session lifetime**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, step-up helps protect actions using already-provisioned and authenticated identities. It **does not replace** initial identity proofing, access approvals, RBAC/ABAC governance, SCIM sync, or privilege revocation on Mover/Leaver.

### 1.1. Related concepts

| Concept | Question to Answer | Key Difference |
| --- | --- | --- |
| **Identity proofing** | Is the declared subject genuinely the person/entity on record? | Establishes identity trust basis; grants no access |
| **Authentication** | Does the user control an enrolled authenticator? | A single proof of identity in an authentication context |
| **MFA** | Are required authentication factors combined? | Not automatically phishing-resistant or sufficiently recent |
| **Reauthentication** | Did the user re-authenticate? | May reuse the old method without elevating assurance |
| **Step-up** | For this action, are current assurance and recency sufficient? | May demand a stronger method or a fresh authentication event |
| **Authorization** | Is the user allowed to perform that operation? | Requires roles, attributes, resource, approvals, and policy |
| **Transaction authorization** | Did the subject approve the exact transaction details? | Requires binding the outcome to the specific transaction |

**Successful authentication does not mean permission is granted.** An employee lacking admin entitlements must still be denied even after completing step-up.

**Reauthentication does not mean elevating assurance.** Re-entering a password may satisfy freshness in some cases, yet does not automatically satisfy MFA or phishing-resistant authentication.

## 2. Why Single SSO Login is Insufficient

When logging in via an IdP, an app may receive an ID token or assertion and establish a local session. That session can outlive the context used for initial risk evaluation:

- User shifts from viewing documents to deleting data or changing production permissions.
- Device, network, or access behavior exhibits anomalies.
- Session cookie was stolen and replayed by an attacker.
- User received a privileged role via a Mover workflow.
- Department or role claims inside the session/ID token became stale.
- Policy demands authentication **close to transaction approval time**.
- User just completed MFA recovery, so sensitive rights need extra control.

**SSO helps applications trust IdP authentication, yet is not a license to run every task.** Step-up checks assurance conditions before actions; the backend still must evaluate current authorization.

### 2.1. Three essential dimensions

1. **Assurance:** do the authentication method and flow used meet the action's requirement?
2. **Freshness:** was the required-level authentication recent enough relative to the decision timestamp?
3. **Context/transaction binding:** is the evidence scoped to the right subject, session, application, action, resource, and transaction parameters?

Very strong evidence from hours ago may fail freshness. A fresh MFA event unbound to the action can be abused to authorize a different operation.

## 3. When Should Step-Up Be Required?

Organizations should maintain a **risk-based policy table by action**, rather than prompting step-up arbitrarily or only in the UI.

| Activity | Key Risk | Illustrative Requirement |
| --- | --- | --- |
| Read internal announcements | Low | Valid session, baseline permissions |
| View department payroll | High | PayrollReader role, sufficient assurance level and recency |
| Bulk export customer data | High | Export permission, step-up, scope limits, and auditing |
| Grant production admin role | Very high | Phishing-resistant step-up, approval, SoD, time-bound access |
| Delete production workload | Very high | Operator step-up, change approval, dependency checks |
| Change passkey or recovery address | High | Reauthentication/step-up per recovery policy |
| Change payment beneficiary | Very high | Step-up and explicit binding of amount/payee |
| Routine support tasks | Low/medium | Requirements depend on data, role, and session state |

This is an **example matrix**, not prescribing a universal timeout or method. Real requirements must reflect impact, data, platform, applicable regulations, and IdP capabilities.

### 3.1. Risk-based triggers

Useful signals include stale sessions, newly approved privileges, device changes, anomalous locations, account takeover indicators, or export volumes exceeding thresholds.

However, IP, location, device fingerprint, and risk scores can be imprecise. They should act as **policy-supporting signals**, neither automatically proving a user trustworthy nor malicious. When signals are missing, apps need predefined safe fallback behavior supporting legitimate users.

## 4. Step-Up Architecture and Trust Boundaries

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant App as App / Backend
    participant PDP as Policy Engine
    participant IdP as IdP / Authentication Service
    participant Res as Sensitive Resource

    U->>App: Request sensitive action
    App->>PDP: Check permissions and assurance requirements
    PDP-->>App: Permitted but requires step-up
    App-->>U: Issue challenge and start IdP flow
    U->>IdP: Complete compliant authentication
    IdP-->>App: Return verifiable result
    App->>App: Verify session, assurance, auth_time, challenge
    App->>PDP: Re-evaluate RBAC/ABAC and JML status
    PDP-->>App: PERMIT or DENY
    App->>Res: Execute exact protected action
    Res-->>App: Result
    App-->>U: Success or denial
~~~

Key components:

- **IdP:** authenticates users, optionally supports assurance/freshness parameters, and issues evidence via OIDC/SAML.
- **App/backend:** identifies sensitive actions, issues challenges, verifies results, and enforces server-side protection.
- **Policy Decision Point (PDP):** evaluates permissions and conditions based on RBAC/ABAC, identity, resource, state, and risk.
- **Policy Enforcement Point (PEP):** blocks actions lacking evidence, placed in the backend or trusted layer before the resource.
- **Identity registry/IGA:** maintains identities, roles, approvals, JML relationships, and change history.
- **SCIM/API:** provisions/deprovisions accounts or groups; does not itself control every session.
- **Audit/SIEM:** traces who requested, step-up outcome, permission decisions, and actual execution.

**Frontend-only controls are insufficient.** If a web button prompts step-up yet the API endpoint skips verification, an attacker can call the API directly to bypass it.

## 5. Assurance Levels and Authentication Methods

**Authentication assurance** reflects confidence that the interacting party controls an enrolled authenticator. Organizations may reference AAL levels from digital identity frameworks, yet achieved levels depend on **the complete method and deployment process**, not merely product names.

| Method | Value | Limits to Understand |
| --- | --- | --- |
| **Passkey/WebAuthn** | Public key bound to relying party and origin | Must check signature, challenge, UV, origin; passkey types and device policies vary |
| **FIDO2 security key** | Can support phishing resistance and user verification | Assurance also depends on credential and actual config |
| **Push MFA** | Factor on an enrolled device | MFA fatigue/social engineering; number matching does not automatically make it phishing-resistant |
| **TOTP** | Time-varying code | Can be phished and relayed in real time |
| **SMS/voice OTP** | Accessible in some contexts | SIM swap, phishing, and telecom network risks |
| **Re-entering password** | Re-proves a known secret | Does not by itself achieve MFA or higher assurance |
| **Certificate/smart card** | Fits some enterprise environments | Requires key, subject, issuance, and revocation governance |

Never conclude **all MFA is phishing-resistant** or **every passkey meets the highest assurance level**. Requirements for sensitive access should state verifiable properties.

### 5.1. Freshness

Maximum authentication age must be set by policy. For instance, an organization may require qualifying authentication within the last few minutes before granting privileged roles, while allowing longer windows for routine actions.

Never use a global "MFA done previously" flag lacking **timestamp and scope**. Freshness must derive from trusted system records, never browser-reported timestamps.

## 6. End-to-End Step-Up Processing Flow

### Step 1 – Check baseline permissions

The backend loads the identity and current status to determine baseline permissions. If the user lacks authority to request the operation, deny rather than offering a step-up flow that might grant unauthorized access.

### Step 2 – Compute assurance requirements

Policy evaluates role, resource, action, sensitivity, session state, and risk. Outcomes may be **PERMIT**, **DENY**, or **STEP_UP_REQUIRED**.

### Step 3 – Create a secure challenge

If step-up is needed, the backend generates a challenge with sufficient entropy, short TTL, bound to identity, session, action/resource, and critical parameters. For high-value transactions, design **transaction-level challenges** instead of elevating an entire session to "admin forever."

### Step 4 – User authenticates

The IdP executes a policy-compliant method; the app uses the appropriate integration protocol. Some IdPs require dedicated step-up configurations and do not support all assurance levels out of the box.

### Step 5 – Backend verification

Verify protocol evidence, achieved assurance level, authentication time, identity, session, and challenge. If the IdP omits required details or fails assurance, never mark step-up successful.

### Step 6 – Re-check authorization

Between issuing a challenge and receiving the result, HRIS/IGA may emit Mover or Leaver updates; permissions, sessions, or policies may shift. The backend must check **current conditions right before execution**.

### Step 7 – Execute and audit

Execute the operation strictly per bound parameters, preventing replays and ensuring idempotency. Log **step-up result**, **authorization result**, and **business execution result** separately.

### 6.1. Illustrative state machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: No baseline permission
    REQUESTED --> EVALUATING: Has baseline permission
    EVALUATING --> AUTHORIZED: Meets assurance & freshness
    EVALUATING --> CHALLENGE: Lacks auth conditions
    CHALLENGE --> EXPIRED: Timed out
    CHALLENGE --> FAILED: Auth unsuccessful
    CHALLENGE --> VERIFIED: IdP returns valid proof
    VERIFIED --> RECHECKING: Re-check perms, status, & transaction
    RECHECKING --> DENIED: Conditions changed
    RECHECKING --> AUTHORIZED: Still eligible
    AUTHORIZED --> EXECUTED: Idempotent execution
    EXECUTED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
    DENIED --> [*]
~~~

## 7. Step-Up in OIDC

**OpenID Connect (OIDC)** enables relying parties to receive authentication outcomes from an OpenID Provider (IdP). Several signals can request or verify assurance and recency.

| OIDC Signal | Role | Pitfalls to Avoid |
| --- | --- | --- |
| **acr** | Authentication Context Class Reference asserted by IdP | Never infer levels from arbitrary string names; need IdP contract/mapping |
| **amr** | Authentication Methods References describing methods | An MFA label alone does not prove phishing resistance |
| **auth_time** | Timestamp when user authenticated | Must be present, trusted, and fresh per policy |
| **acr_values** | ACR values requested by application | Request parameter is not proof of actual outcome |
| **max_age** | Maximum acceptable authentication age | Does not guarantee a stronger method was used |
| **prompt=login** | Prompts IdP to re-authenticate | Reauthentication is not guaranteed to meet higher assurance |
| **state, nonce, PKCE** | Protects request–response binding across flow | Never skip checks even when step-up succeeds |

### 7.1. Example step-up request

~~~text
GET /authorize?
  response_type=code
  &client_id=work-app
  &redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback
  &scope=openid
  &state=SERVER_GENERATED_RANDOM_STATE
  &nonce=SERVER_GENERATED_RANDOM_NONCE
  &code_challenge=SERVER_GENERATED_PKCE_CHALLENGE
  &code_challenge_method=S256
  &max_age=0
  &acr_values=urn%3Aexample%3Aassurance%3Aphishing-resistant
~~~

This is an **illustrative URL**, not directly runnable. Example ACR values are not universal defaults across all IdPs. OIDC **max_age=0** can request fresh authentication, yet does not itself guarantee MFA/phishing resistance; the application still must validate returned outcomes.

### 7.2. Verifying IdP results

The backend must execute OIDC checks matching the flow: validate **issuer, audience, signature or valid verification method, token expiry, nonce/state, and authorization code exchange**. Then:

1. Bind the right subject via **issuer + subject identifier**, never email alone.
2. Verify **auth_time** and recency against policy thresholds.
3. Verify **acr/amr** where relevant, based on meanings agreed with the IdP.
4. If details are missing, non-compliant, or untrusted, refuse step-up.
5. Bind outcome to the backend-managed challenge and session.
6. Re-evaluate permissions, identity status, and transaction content before execution.

**ID tokens authenticate to relying parties, and are not default access tokens for APIs.** If an API needs step-up proof, use trusted server-side session context or tokens/mechanisms with proper audience and claims rather than trusting frontend flags.

### 7.3. Illustrative outcome example

~~~json
{
  "iss": "https://idp.example",
  "sub": "idp-user-1042",
  "aud": "work-app",
  "auth_time": 1795405500,
  "acr": "urn:example:assurance:phishing-resistant",
  "amr": ["hwk", "user"]
}
~~~

This illustrates claim structure only; **it does not assert any specific IdP meets an AAL level**. Outcomes must be validated against policy, the issuer's ACR/AMR definitions, and full protocol verification.

## 8. Step-Up in SAML

In **SAML 2.0**, Service Providers can use **RequestedAuthnContext** to request an authentication context and **ForceAuthn** to ask the IdP for fresh authentication where supported.

An abbreviated XML snippet illustrating the concept:

~~~xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    ID="_request-42"
    Version="2.0"
    IssueInstant="2026-11-23T09:00:00Z"
    ForceAuthn="true">
  <samlp:RequestedAuthnContext Comparison="exact">
    <saml:AuthnContextClassRef
      xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
      urn:example:authn:strong
    </saml:AuthnContextClassRef>
  </samlp:RequestedAuthnContext>
</samlp:AuthnRequest>
~~~

The XML above **is not a complete AuthnRequest**. During integration, apps must validate signatures, issuer, audience, recipient, InResponseTo, Conditions, SubjectConfirmation, and validity windows per applicable profile.

**ForceAuthn only requests reauthentication; it does not prove a stronger method.** The SP must read the returned AuthnContext, check policy mappings, and bind to real requirements. If an IdP cannot support the needed step-up, never bypass security controls merely because federation login succeeded.

## 9. WebAuthn/Passkeys in Step-Up

**WebAuthn** uses public-key authentication bound to **origin and relying party**, resisting many phishing forms when implemented correctly. The authenticator generates a signed assertion over an RP challenge instead of transmitting reusable secrets.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as RP Backend
    participant A as Authenticator

    U->>RP: Perform sensitive action
    RP->>RP: Generate dedicated challenge with TTL
    RP-->>B: WebAuthn request options
    B->>A: Request auth for exact RP
    A->>U: User presence / user verification
    U-->>A: Confirm
    A-->>B: Signed assertion
    B->>RP: Return assertion
    RP->>RP: Verify signature, challenge, origin, RP ID, flags
    RP->>RP: Re-check action, entitlement, and session
    RP-->>U: Execute or deny
~~~

### 9.1. Mandatory backend checks

- Challenge matches issued challenge and is neither expired nor reused.
- Origin and RP ID match; verify rpIdHash.
- Signature is valid against the enrolled credential's public key.
- Credential belongs to the right identity/account and has not been revoked.
- **User Presence (UP)** and **User Verification (UV)** flags satisfy policy.
- Requirements on authenticator type, backup/sync, device, or attestation per risk if validly required.
- Outcome matches the protected session and task.

**UV alone does not prove every highest-assurance requirement is met.** Also evaluate credential lifecycle, binding method, and system policies.

### 9.2. Phishing resistance is not transaction approval

WebAuthn binds authentication to RP/origin. Yet a standard authentication assertion **does not automatically prove the user read and approved the exact amount, beneficiary, or role being granted**.

Where transaction authorization is needed, apps must protect transaction content, present critical info to the user through a trustworthy channel, and bind the server-side step-up outcome to **the exact action executed**.

## 10. Combining RBAC/ABAC and Step-Up

**RBAC** defines which roles carry which permissions; **ABAC** evaluates conditions on subject, resource, action, and context. Step-up is an additional condition, never turning unauthorized rights into valid ones.

Pseudocode example:

~~~text
PERMIT sensitive_report.export IF
    subject.lifecycleStatus == ACTIVE
    AND subject.hasApprovedEntitlement("REPORT_EXPORT")
    AND subject.department == resource.ownerDepartment
    AND resource.classification <= subject.clearance
    AND session.assuranceSatisfies(policy.requiredAssurance)
    AND session.strongAuthAgeSeconds <= policy.maxStrongAuthAgeSeconds
    AND transaction.isBoundToValidStepUp
ELSE DENY
~~~

Pseudocode does not match any specific policy engine syntax. Assurance levels must be **mapped with clear ordering and criteria**, rather than comparing arbitrary ACR strings.

### 10.1. Permissions still must be re-checked after step-up

A user might begin step-up while holding FinanceReader, yet during the flow the HRIS emits a Mover or Leaver revoking the role. The backend must check **current status and permissions** right before execution.

Never treat a token containing an old role as permanent proof of access. A fresh session, fresh token, or direct policy lookup may be needed depending on architecture and risk.

## 11. Session-Level vs. Transaction-Level Step-Up

**Session-level:** the session is marked as meeting an assurance tier for a brief period within a defined app/feature scope. Useful when a user performs related operations; needs TTL, narrow scope, and downgrade capability.

**Transaction-level:** one challenge is valid solely for one specific request, such as granting Admin role to a specific account/project. Suited when parameter-tampering risk is high.

### 11.1. Example server-held challenge

~~~json
{
  "challengeId": "stepup-req-5821",
  "identityId": "person-1042",
  "sessionRef": "session-94",
  "action": "GRANT_ROLE",
  "targetIdentityId": "person-2918",
  "resourceId": "prod-project-7",
  "role": "ProductionReader",
  "requestDigest": "sha256:illustrative-only",
  "requiredPolicy": "grant-role-v3",
  "createdAt": "2026-11-23T09:00:00+07:00",
  "expiresAt": "2026-11-23T09:05:00+07:00",
  "singleUse": true,
  "status": "PENDING"
}
~~~

This is **illustrative JSON**, not a standard schema. Digests must be computed from canonical content trusted by the backend; never accept an arbitrary frontend-supplied string as integrity proof.

### 11.2. Preventing replay and parameter swapping

1. Generate random server-side challenges.
2. Bind to subject, session, action, target identity, role, resource, and critical parameters.
3. Enforce short lifetimes and single-use state.
4. Verify IdP/authenticator results belong to the exact challenge.
5. If client changes parameters post-step-up, require a fresh decision/challenge.
6. **Consume atomically** so concurrent requests cannot reuse one challenge.
7. Re-check current authorization right before commit.
8. Log audit and never reuse evidence for another action.

In particular, when granting permissions, authentication for granting a Reader role **must never** apply to granting Admin simply because the same person requested it.

## 12. Pseudocode for a Java Backend

The snippet below illustrates logical steps only, **is not runnable code**, and does not replace real Java/Spring Security or IdP APIs.

~~~java
// PSEUDOCODE - do not use verbatim as a production implementation.
Decision authorizeSensitiveAction(
        Actor actor,
        SessionContext session,
        SensitiveAction action) {

    Identity current = identityService.loadCurrent(actor.identityId());

    if (!current.isActive()
            || !policy.mayRequest(actor, action, current)) {
        return Decision.deny("NOT_AUTHORIZED");
    }

    AssuranceRequirement required =
            policy.requiredAssurance(actor, action, current);

    boolean assuranceOk =
            assuranceService.satisfiesTrustedSession(session, required);
    boolean transactionProofOk = !required.mustBindTransaction() ||
            challengeStore.hasVerifiedProofFor(actor, session, action);

    if (!assuranceOk || !transactionProofOk) {
        Challenge challenge = challengeStore.create(
            actor.identityId(),
            session.reference(),
            action.type(),
            action.resourceId(),
            canonicalDigest(action.parameters()),
            required,
            shortExpiry(),
            true
        );
        return Decision.stepUpRequired(challenge.id());
    }

    if (required.mustBindTransaction() &&
            !challengeStore.matchesCurrentRequest(
                    actor.identityId(), session.reference(), action)) {
        return Decision.deny("STEP_UP_CONTEXT_MISMATCH");
    }

    // Mover/Leaver/policy may change while authentication is in flight.
    Identity latest = identityService.loadCurrent(actor.identityId());
    if (!latest.isActive() ||
            !policy.mayExecute(actor, action, latest)) {
        return Decision.deny("ACCESS_CHANGED");
    }

    if (required.mustBindTransaction() &&
            !challengeStore.consumeAtomically(actor, session, action)) {
        return Decision.deny("EXPIRED_OR_REPLAYED_CHALLENGE");
    }

    return actionService.executeIdempotently(actor, action);
}
~~~

This example simplifies transaction boundaries, session stores, and concurrency. Real deployments must ensure challenge consumption and transaction execution do not open race conditions. If an action fails after consuming the challenge, retries require explicit **policy and idempotency**.

An **unsafe** example:

~~~text
if (request.header("X-MFA-Completed") == "true") {
    grantAdminRole();
}
~~~

Client-asserted headers are not authentication evidence. Backends must check signals from trusted sources and configured policies.

## 13. Step-Up in Joiner–Mover–Leaver

### 13.1. Joiner: establishing the right identity and authenticator

Joiner starts from HRIS/contract sources and identity proofing. The IdP binds authenticators to the right identity; SCIM/APIs can create app accounts, and RBAC/ABAC grants duties per role. Step-up may be required when a new hire performs **initial sensitive tasks** or manages authentication factors.

Initial identity verification and authenticator binding must match the right subject. **Completing MFA cannot fix a wrong account link**, and step-up must never bypass role approvals.

### 13.2. Mover: new privileges may require higher assurance

An employee transfers from Development to Production Operations:

- IAM recalculates roles, removes old access, and checks SoD conflicts.
- Resource owners approve time-bound administrative access.
- Applications may require phishing-resistant step-up when activating privileges.
- Orchestration handles sessions/tokens/claims holding stale rights per system capabilities.
- Reconciliation verifies granted and revoked permissions accurately.

**Step-up does not replace removing old privileges post-Mover.**

### 13.3. Leaver: must revoke, not prompt for extra authentication

When a user has left:

- HRIS/contract sources emit a Leaver event with effectiveAt.
- IdP and apps disable accounts, remove permissions, and revoke sessions/tokens within supported scope.
- Backends check identity status even when a valid step-up result is presented.
- A lingering old session or still-usable authenticator does not make that person authorized.

**Mistake:** Leaver retains a SaaS session; app prompts MFA and then allows data actions because MFA passed. Their lack of eligibility must take precedence over assurance level.

### 13.4. Reconciliation remains necessary

IdP group updates do not automatically strip every SaaS entitlement, especially tokens, local accounts, or non-SCIM roles. Reconciliation reads back desired/observed entitlements after JML. Step-up is merely an additional barrier when **access is already legitimately held**.

## 14. Service Accounts and Non-Interactive APIs

Not every principal is human. **Workload identities, service accounts, bots, CI/CD pipelines** cannot validly tap push MFA or type human OTPs.

Better controls for non-human identities:

- Managed identities or workload federation with short-lived credentials in trusted environments.
- mTLS, sender-constrained tokens, or proof-of-possession where supported.
- Narrow scopes and audiences, specific tenants and resources.
- Just-In-Time privileges and controlled approvals if a workload needs sensitive access.
- Secret management, rotation, revocation, and usage monitoring.
- Owner, end dates/conditions, and ownership transfer when operators go through Mover/Leaver.

If a human approves a production deploy, that **human approver** may face step-up; the workload then uses its own short-lived, narrowly scoped credentials. Never embed personal OTPs in pipelines or let service principals impersonate an operator's admin session.

## 15. Common Risks

| Risk | Mechanism | Mitigation |
| --- | --- | --- |
| **Frontend-only step-up** | Secondary APIs skip MFA checks | PEP at backend/domain services and bypass testing |
| **Trusting client MFA flags** | Spoofed headers or local state | Validate IdP/assertions/server sessions |
| **Assuming all OTPs resist phishing** | Codes relayed in real time | Choose authenticators matching risk |
| **MFA fatigue** | Users accidentally approve push prompts | Stronger methods, rate limits, anomaly detection |
| **Indefinite result reuse** | One step-up covers all actions | TTL, narrow scope, single-use where appropriate |
| **Parameter swapping** | Reader challenge used to grant Admin | Transaction binding and re-checks |
| **Ignoring auth_time** | Strong yet overly stale assurance | Clear freshness policies |
| **Wrong issuer/audience/subject** | Evidence from another app/user accepted | Protocol checks and identity binding |
| **Revoked role** | Mover/Leaver during in-flight challenge | Revalidate authorization prior to commit |
| **Weak recovery** | Attacker swaps MFA then steps up | Recovery proofing, alerts, policy delays |
| **Stolen tokens/sessions** | Post-login session abuse | Session hardening, step-up for sensitive actions |
| **IdP outage leading to bypass** | Skipping auth to keep work moving | Fail-safe defaults, owned break-glass exceptions |

### 15.1. Do not leave secondary API paths open to bypass

If the UI prompts step-up before an export, yet a background job API or download URL skips the same check, attackers can bypass the protection.

Enforce policy at the **business-executing service layer** and test all equivalent execution paths, including batch APIs, queues, webhooks, and asynchronous operations.

## 16. Authenticator Recovery and Exception Handling

**Recovery** is often the weak spot if an organization lets MFA methods change via easily spoofed support requests.

Sound workflow:

1. Verify subject via risk-appropriate methods, potentially including re-proofing.
2. Confirm account is not blocked by an incident or Leaver.
3. Revoke lost or untrusted authenticators.
4. Enroll new method onto the right identity/account via controlled workflow.
5. Notify change via independent channels when needed.
6. Temporarily restrict privileged actions or enforce policy waiting periods if risk is high.
7. Retain full approvals and audit records.

If users need accessibility accommodations, offer alternative methods **meeting equivalent assurance**, rather than opening impersonation-prone shortcuts.

### 16.1. When the IdP is unavailable

For sensitive actions, never flip a system-wide **skip-step-up** flag. Options include temporarily deferring the task, using pre-approved fallback methods, or an authorized emergency break-glass flow with bounded scope/expiry and post-incident review.

## 17. Auditing, Privacy, and Evidence

A step-up record needs enough data to identify **who requested what task, why they were challenged, whether evidence qualified, what permissions currently apply, and whether the action actually ran**.

| Illustrative Field | Meaning |
| --- | --- |
| eventId / correlationId | Links request, challenge, authentication, and execution |
| identityId / actorId | Requesting subject |
| sessionRef / clientId | Session and app context, without storing usable cookies |
| action / resourceId | Protected task and resource |
| policyId / policyVersion | Applied assurance requirement |
| requiredAssurance / observedAssurance | Needed level and verified level |
| authTime / verifiedAt | Authentication timestamp and verification timestamp |
| methodCategory | Compliant authenticator category, containing no secrets |
| challengeRef / transactionRef | Action-binding evidence |
| stepUpResult | SUCCEEDED, FAILED, CANCELLED, EXPIRED |
| authorizationResult | PERMIT or DENY after permission check |
| businessExecutionResult | EXECUTED, NOT_EXECUTED, FAILED |

**Never log OTPs, access tokens, refresh tokens, private keys, full session cookies, or secret recovery details.**

Three outcomes to keep distinct:

~~~text
Step-up authentication: SUCCEEDED
Authorization re-check: DENIED (role was just revoked)
Business action: NOT_EXECUTED
~~~

This is a **safe outcome**, not a step-up bug.

~~~text
Step-up authentication: SUCCEEDED
Authorization re-check: PERMITTED
Business action: FAILED (service timeout)
~~~

This case requires transaction idempotency/retry strategies; never blindly reuse a consumed challenge or run the action twice.

## 18. Operational Metrics and Testing

| Metric | Purpose |
| --- | --- |
| Challenge rate by action | See which tasks trigger the most step-ups |
| Completion / failure / abandonment rate | Evaluate UX and authentication errors |
| Time to step-up | Latency from challenge to verification |
| Assurance downgrade attempts | Track non-compliant fallback attempts |
| Replay/context mismatch count | Detect misused challenges |
| Stale authentication denials | Track requests exceeding freshness limits |
| Denied-after-step-up | Detect shifting permissions or policy mismatches |
| Recovery-sensitive actions | Review sensitive actions near recovery events |
| IdP outage impact | Prepare safe operations during IdP downtime |
| Privileged action without verified step-up | Check for PEP bypasses, if any |

Tests should include:

- Calling APIs directly while bypassing the frontend.
- Reusing expired, consumed, or cross-session challenges.
- Altering role/resource/target identity after step-up.
- Concurrent requests racing on the same challenge.
- IdP returning insufficient ACR, missing auth_time, or wrong issuer/audience.
- User undergoing Mover/Leaver mid-authentication.
- Credential revocation, recent recovery, and weak fallbacks.
- IdP unavailability; app must behave per policy.
- Batch APIs, background jobs, and webhooks performing equivalent business actions.

Never optimize completion rate by lowering requirements across all actions. Break metrics down by **risk tier, resource, method, user type, and failure reason**.

## 19. Comprehensive Scenarios

### 19.1. Granting production access post-Mover

Employee **Lan** transfers from Development to Production Operations. HRIS updates her role; IGA revokes old access and approves a time-bound production admin privilege.

Lan logged into SSO in the morning. That afternoon, Lan requests activating ProductionAdmin. The backend checks the approved role, yet her current session lacks **assurance and freshness**. The IdP executes policy-compliant step-up; the backend validates the result, re-checks SoD, account state, and target role, then grants time/scope-bounded access.

If Lan became a Leaver while the challenge was open, the backend must deny even if strong authentication succeeded. After the privilege expires, IAM revokes it and reconciliation verifies no entitlement remains.

### 19.2. Data export and parameter tampering

An employee has permission to export 100 records for Department A. The backend issues a challenge bound to **department=A, maxRows=100**. Mid-authentication, the client alters the request to export all company data.

If the backend only stored an MFA-passed flag, the swap might succeed. Sound design re-verifies parameters against protected digests; the old challenge no longer matches, so the request must be denied or require a fresh decision.

### 19.3. Recovering MFA after losing a phone

An employee loses their push MFA device. An old web session is insufficient to self-enroll a new MFA factor. Support must verify identity per recovery workflow, revoke the old factor, bind the new factor to the right account, and audit. Sensitive actions immediately post-recovery must follow extra protective policies.

### 19.4. Leaver retaining a SaaS session

The IdP locked a departed employee's account yet a SaaS app has not invalidated local sessions. The user calls a data-deletion endpoint and the app prompts step-up.

The system **must not** allow it through merely because a factor succeeded; Leaver status has already invalidated permissions. The backend must block, while deprovisioning and reconciliation must clean up residual sessions/tokens, accounts, and entitlements.

## 20. Step-Up Implementation Checklist

| Question | Expected Evidence |
| --- | --- |
| Are high-risk actions fully identified? | Policy per action/resource |
| Are business permissions separate from assurance? | RBAC/ABAC + step-up conditions |
| Are method and freshness requirements explicit? | IdP contract and policy version |
| Are OIDC/SAML validations complete? | Issuer, audience, signature, nonce/state, conditions per protocol |
| Are assurance results checked, not just requested? | ACR/AMR mapping, auth_time, and bounds |
| Can the backend block every execution path? | PEP and negative tests |
| Are challenges bound to the right identity/session/action? | Server-side context, TTL, and single-use |
| Are replay and parameter swapping blocked? | Atomic consume, digest/context, and idempotency |
| Are permissions and JML status re-read post-step-up? | Current-state guard |
| Are residual sessions/tokens handled? | Session controls and deprovisioning workflows |
| Is authenticator recovery secured? | Recovery proofing, rebinding, audit |
| Are non-human identities handled separately? | Workload credentials and owner governance |
| Do IdP outages avoid bypasses? | Fail-safe defaults or approved break-glass |
| Are accessible alternative methods provided? | Equivalent assurance, governed |
| Does auditing separate auth, permission, and action? | Three outcomes and correlation IDs |
| Are risk/UX metrics and concurrency tests in place? | KPIs, replay tests, and bypass tests |

## 21. Common Misconceptions

1. **"MFA is enabled so step-up is never needed."** Assurance and recency may still fall short for the task.
2. **"Re-entering password always raises assurance."** It may just be same-level reauthentication.
3. **"Setting high OIDC acr_values means the IdP enforced it."** Must verify actual returned results and ACR contract.
4. **"prompt=login means phishing-resistant MFA."** It requests reauthentication, not a specific method.
5. **"Push with number matching is always phishing-resistant."** Not equivalent to WebAuthn's origin-bound authentication.
6. **"WebAuthn signed so the user confirmed the amount."** Authentication assertions do not automatically sign arbitrary business payloads.
7. **"Frontend knowing step-up passed is enough."** Backend must validate trusted evidence.
8. **"No need to check permissions after step-up."** Mover/Leaver or policy can change mid-flow.
9. **"Step-up fixes wrongly granted permissions."** Entitlement governance and reconciliation are still needed.
10. **"Leavers just need stronger MFA."** Ineligible subjects must be blocked, not prompted to re-auth and proceed.
11. **"Service accounts use employee OTPs."** Workloads require non-interactive authentication and governance.
12. **"If the IdP errors, skip step-up."** Fail-safe behavior and controlled exceptions are required.

## 22. Self-Assessment Questions

1. How does step-up differ from initial authentication, MFA, and reauthentication?
2. Why might a valid SSO session still be insufficient when granting a production role?
3. What distinct risks do assurance, freshness, and transaction binding address?
4. In OIDC, what roles do acr, amr, auth_time, acr_values, max_age, and prompt=login play?
5. Why must the backend verify issuer, audience, nonce/state, and the exact subject?
6. How does WebAuthn provide phishing resistance and what are its limits for transaction authorization?
7. Why must RBAC/ABAC and JML status be re-checked after step-up?
8. What happens if a Reader challenge can be reused to grant Admin?
9. Why shouldn't service principals use employees' interactive OTPs?
10. What does a recovery workflow need so it doesn't become weaker than step-up?
11. Do IdP/SCIM automatically revoke every Leaver session?
12. How should audit logs reflect when strong authentication succeeds yet authorization denies?
13. Which tests uncover secondary endpoints bypassing step-up?
14. During an IdP outage, how should fail-safe behavior and break-glass differ?

## 23. Remember

**Step-up authentication** elevates authentication requirements according to **action risk, current assurance, recency, and session/transaction context**. To be effective, it must be **backend-verified**, bound to the right subject and action, TTL-bounded, replay-resistant, and paired with current authorization checks.

Within **Joiner–Mover–Leaver**, step-up protects enrolling/changing authenticators and sensitive operations after new privileges are granted; it **does not replace** identity proofing, approvals, Mover privilege revocation, or Leaver access blocking. **IdP/SSO** supplies authentication, **SCIM/APIs** manage accounts, **RBAC/ABAC** govern permissions, and **reconciliation and auditing** uncover residual entitlements, sessions, and tokens. Sensitive actions should execute only when **valid identity, current permissions, appropriate assurance, fresh authentication, and exact transaction binding** are all satisfied simultaneously.
