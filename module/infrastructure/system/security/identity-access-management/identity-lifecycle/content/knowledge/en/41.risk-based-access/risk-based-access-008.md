# Step-up Decisions in IAM: Context- and Risk-Based Authentication Escalation

A **step-up decision** determines **whether to require a user to prove a higher authentication assurance level or re-authenticate close to the time of performing an action**. It is a core component of **risk-based access**, where the system simultaneously evaluates **identity, account state, device, session, threat signals, resource sensitivity, action, timing, and business policy** before granting access. Step-up typically steers users toward **stronger MFA, phishing-resistant authentication, re-authentication, or transaction-bound confirmation**, depending on risk and IdP capabilities.

The **"Step-up decision"** lesson belongs to the **Risk-based access** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module covers **Joiner–Mover–Leaver (JML)** identity lifecycle management: from proofing, account creation, entitlement granting, and review to revocation upon role changes; coordinating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to eliminate **residual access**. Step-up does not replace that process: **only while a subject still holds valid permissions can step-up elevate session trust for an allowed action**.

**Scenario:** An employee signed into SSO earlier in the day using a password and standard MFA. In the afternoon, the employee requests **exporting sensitive customer data** from an unmanaged device while the system observes an unusual location shift. An appropriate decision may be **STEP_UP_REQUIRED** to authenticate with WebAuthn/a stronger method, or **DENY** if the device violates mandatory policy. If the employee just changed roles and lost export rights, **successful MFA must not re-grant export permission**.

## 1. Distinguishing step-up, MFA, reauthentication, and authorization

| Concept | Question | Example |
|---|---|---|
| **Authentication** | Who/what is being authenticated? | IdP verifies user and sign-in method. |
| **Authorization** | Is the subject allowed to perform the action on this resource? | User may read invoices belonging to VN tenant. |
| **MFA** | Are sufficient multiple authentication factors present? | Password paired with security key or authenticator per policy. |
| **Step-up authentication** | For this action, does the current session need **higher assurance or freshness**? | Require WebAuthn before changing payout bank account. |
| **Reauthentication** | Need to prompt the user to authenticate again due to session age or sensitive event? | Re-authenticate when changing security keys. |
| **Risk-based access** | Should we ALLOW, STEP_UP, DENY, or demand extra conditions by risk? | Unusual access from an unmanaged device. |
| **Continuous/session evaluation** | Have trust conditions changed mid-session? | Device flagged compromised or user became Leaver. |
| **Just-in-time access (JIT)** | Can permissions activate temporarily after proper approval? | Admin role activated for 30 minutes per change ticket. |

**Step-up can only raise assurance that the rightful subject is interacting; it never creates entitlements.** If policy **forbids** access due to Leaver, tenant mismatch, SoD, or resource classification, passing MFA **never turns DENY into ALLOW**.

### Distinct decisions

~~~text
ALLOW               : Identity, permissions, assurance, and risk all pass.
STEP_UP_REQUIRED    : Business rights exist, yet assurance/freshness is insufficient.
DENY                : Hard deny, invalid permissions, or unacceptable risk.
REQUIRE_APPROVAL    : Requires separate business/SoD approval; step-up is insufficient.
INDETERMINATE       : Mandatory signal missing or PDP/IdP cannot decide.
~~~

In APIs, **INDETERMINATE** should route to **fail-safe** handling per risk policy, never defaulting to allow simply because a risk score could not be fetched. Systems may name states differently; keep their **semantics distinct** end-to-end.

## 2. Why do step-up decisions matter for the IAM lifecycle?

Permissions are not immutable over time. Users become **Joiner**, **Mover**, **Suspended**, or **Leaver**; application sensitivity changes; SSO sessions outlive permission decisions.

- **Joiner:** accounts may be pre-provisioned before start date, yet rights must not activate before `effectiveAt`. MFA cannot bypass activation conditions.
- **Mover:** an employee moving from read-only to Approver needs approval, SoD checks, and possibly step-up for the new Approver rights, while old rights revoke.
- **Leaver:** all old sessions/tokens must be blocked within SLA; never present step-up as a recovery path for terminated rights.
- **Suspension:** accounts on security hold require DENY or authoritative restoration, never automatic "step-up and continue."
- **Service accounts:** non-interactive workloads replace interactive MFA prompts with **workload attestation, short-lived credentials, role constraints, and human approvals** where needed.
- **Access review:** REVIEW/KEEP outcomes or grant expiries determine whether permissions stay; step-up does not replace entitlement recertification.
- **SoD:** someone who created a payment cannot self-approve simply by re-proving their identity.

**Goal:** not only stopping insufficient assurance, but also **keeping entitled users productive** through targeted step-up rather than forcing full re-logins on every low-risk action.

## 3. Three control gates to separate before deciding

A consistent design treats step-up as **one branch inside an authorization pipeline**, never the sole condition.

~~~mermaid
flowchart TD
    REQ["Request: subject/client, action, resource, context"] --> AUTHN["1. Verify authentication / token / session"]
    AUTHN --> A{"Trusted identity?"}
    A -->|No| LOGIN["Authenticate / reject invalid credential"]
    A -->|Yes| ENT["2. Current entitlement + tenant + SoD + lifecycle"]
    ENT --> B{"Business rights valid and no hard-deny?"}
    B -->|No| DENY["DENY / do not offer MFA bypass"]
    B -->|Yes| RISK["3. Risk + required assurance/freshness"]
    RISK --> C{"Outcome?"}
    C -->|Risk acceptable, assurance sufficient| ALLOW["ALLOW + audit"]
    C -->|Need stronger proof| STEP["STEP_UP_REQUIRED"]
    C -->|Unacceptable risk| BLOCK["DENY / incident review"]
    C -->|Need independent approval| APPROVE["REQUIRE_APPROVAL"]
    STEP --> CHECK["IdP verifies strong authentication"]
    CHECK --> REEVAL["Re-evaluate policy, resource and risk"]
    REEVAL --> ENT
~~~

### Gate 1: Authentication

Tokens are issued by a trusted issuer, unexpired, matching audience/type, and valid in client/sender context. Invalid access tokens cannot be "fixed" by UI step-up bypassing verifiers; clients must go through valid authn/authz flows.

### Gate 2: Current permissions

Apply **RBAC/ABAC, tenant, resource owner, classification, grant validity, lifecycle status, and SoD**. Even if a token holds an old role, actions outside **current state** must DENY per SLA.

### Gate 3: Assurance and risk

If the user **already holds permission** yet assurance/freshness falls short of the sensitive action, require stronger auth. If baseline rules fail, return **DENY**, **PENDING_APPROVAL**, or **INDETERMINATE** per policy—never allowing infinite MFA retries.

## 4. Inputs to a step-up decision

There is no universal "risk score" valid for every organization. A risk engine should combine trustworthy signals, action-specific policies, and time-bounded data.

| Signal group | Examples | Trusted sources to check | Interpretation risks |
|---|---|---|---|
| **Subject** | Stable user ID, lifecycle state, roles, contractor expiry. | HRIS/IGA/IdP mappings. | Emails fluctuate; cached permissions grow stale. |
| **Authentication** | ACR/AAL, AMR, `auth_time`, MFA strength, phishing resistance. | Verified IdP/AS tokens/sessions. | One claim doesn't mean every action has enough assurance. |
| **Session** | Session age, auth freshness, token issuance/refresh, client trust. | Trusted IdP/RP session metadata. | Refreshed tokens don't prove recent user re-auth. |
| **Device** | Managed status, compliance, attestation, security health. | MDM/EDR/device trust services. | Clients can forge user-agent/`compliant=true`. |
| **Network** | IP reputation, ASN, corporate tunnels, anonymizer hints. | Edge/risk services. | NAT/VPN/geography do not confirm attacks. |
| **Behavior** | Impossible travel, unusual hours, repeated failures, odd API volume. | Provenance-tracked risk analytics. | False positives from travel, roaming, automation. |
| **Resource** | Data classification, payment amount, target environment, tenant. | Backend/resource catalogs. | Never trust classification from request bodies. |
| **Action** | Read, export, approve payment, change MFA, grant admin. | API endpoints/business operations. | A `READ` role name can mask indirect exports. |
| **Transaction** | Beneficiary changed, destination account, new payee, actor history. | Payment/ERP domain data. | Challenges must bind to real transaction data. |
| **Threat/incident** | Compromised user/device, leaked credentials, impossible behavior. | SOC/incident controls. | "High" risk doesn't specify which actions are barred. |
| **Environment** | Production vs sandbox, corporate vs unmanaged. | Deployment/tenant authority. | Staging principals cannot wield prod rights. |
| **Policy** | SoD rules, legal holds, JIT approvals, privilege elevation rules. | Policy owners and versioned PDPs. | Strong authentication never overrides hard-denies. |

### Trustworthy vs untrustworthy signals

**Client-supplied headers** such as `X-Device-Trusted`, `X-Risk-Level`, `X-User-Id`, or `X-Tenant` are not evidence merely because they appear in HTTP requests. Gateways and backends must **verify provenance, signatures/attestations, sessions, or identity contexts** before feeding policy inputs. For missing data, record **UNKNOWN** rather than silently assuming SAFE.

## 5. Risk levels and decision thresholds are supporting tools only

A simple model might compute:

\[
R = w_1 \cdot \text{accountRisk} +
    w_2 \cdot \text{deviceRisk} +
    w_3 \cdot \text{networkRisk} +
    w_4 \cdot \text{transactionRisk}
\]

Variables, weights, calibration, thresholds, and confidence must be validated against real data per **risk appetite**. This is purely illustrative; **never treat additive scoring formulas as NIST or OAuth standards**, nor use low scores to drop hard-denies.

### Hypothetical tiered decision example

| Tier | Illustrative circumstances | Potentially appropriate decision |
|---|---|---|
| **Low** | Reading public info, fresh session, trusted device. | ALLOW if permissions and assurance suffice. |
| **Moderate** | Viewing internal customer info from a new device. | STEP_UP with suitably strong MFA, or device trust policy. |
| **High** | Exporting PII or changing beneficiary with threat indicators. | Phishing-resistant step-up + transaction binding/approval, or DENY per policy. |
| **Critical** | Leaver account, hard-blocked compromised device, unauthorized cross-tenant. | DENY/containment; never let MFA "pass through." |
| **Unknown** | Mandatory device compliance or current permission state unreachable. | Fail-safe/INDETERMINATE; controlled messaging and escalation. |

**Boundaries between tiers are organizational choices, not universal standards.** An operation like funds transfer may always require strong authentication **even when risk score is low**, while a legitimate network switch need not lock all access.

### Rule-based vs ML-based

- **Rule-based:** easy to explain, test, and version; may miss novel signal combinations or trigger false positives.
- **Statistical/ML:** catches multi-feature anomalies, yet requires data quality, drift monitoring, fairness reviews, and avoiding blind reliance on unexplainable black boxes.
- **Hybrid:** hard-denies and mandatory policies run first; risk models trigger challenges/higher assurance among remaining eligible requests.

Never use a provenance-free model output to **auto-grant privileged access**.

## 6. Authentication assurance: AAL, ACR, AMR, and `auth_time`

Frequently conflated terms:

| Attribute | Correct meaning | Implementation notes |
|---|---|---|
| **Authenticator Assurance Level (AAL)** | Authentication assurance level under NIST frameworks when adopted. | Not a default claim in every OAuth token. |
| **acr** | OIDC Authentication Context Class Reference announced by IdP. | `acr` strings follow issuer/contract meaning; never compare names arbitrarily. |
| **amr** | Authentication Methods References listing methods used per issuer/profile. | `amr=mfa` does not guarantee phishing resistance or freshness. |
| **auth_time** | Time the user actually authenticated under OIDC semantics. | Access token `iat` or `refresh_at` does not replace `auth_time`. |
| **max_age** | In OIDC, max authentication age requested by RP in auth requests when supported. | AS must enforce semantics; client must verify responses per contract. |
| **prompt** | OIDC interaction hint; `prompt=login` forces re-login when requested. | Does not guarantee a stronger ACR lacking corresponding policy. |
| **Session age** | How long a session has existed at IdP or app. | A newly created session may lack required authentication assurance. |
| **Step-up proof** | Evidence from AS/IdP that new authentication passed. | Must bind to exact user/client/session/action per design. |

### Timestamp distinction example

~~~text
08:00  User logs in with standard method.
10:00  Client refreshes access token using refresh token.
10:05  User attempts changing MFA method or exporting sensitive data.
10:06  IdP prompts WebAuthn/step-up and verifies successfully.
~~~

**The token issued at 10:00 does not prove the user re-authenticated at 10:00.** Systems must evaluate **`auth_time` and trustworthy assurance evidence**. If risk policy demands auth within 5 minutes, verify the 10:06 step bound to user and action rather than checking when the refreshed token was minted.

### Never order ACR strings arbitrarily

One issuer might emit `acr=urn:example:aal2`, another a vendor-specific string. Never use lexical string sorting or assume larger digits inside `acr` mean stronger auth. **Required assurance mappings must be defined by identity owners** and compatibility verified between AS and RS.

## 7. Step-up methods and varying strengths

| Method | When usable | Limitations |
|---|---|---|
| **WebAuthn/FIDO2 security key or fitting platform passkey** | When policy requires phishing-resistant authentication. | Must verify RP ID/origin, user presence/verification, enrollment/recovery. |
| **TOTP authenticator** | Some medium-MFA tiers where allowed. | Vulnerable to phishing/real-time relay; not phishing-resistant. |
| **Push confirmation with number matching and fatigue controls** | Environments supporting it and allowed by policy. | Social engineering, push bombing, approval fatigue risks. |
| **SMS/voice OTP** | Fallback under allowed risk and policy tiers. | SIM swap, interception, phishing; never equal to WebAuthn. |
| **Hardware-backed client/device attestation** | Supplements proof of compliant device/runtime. | Never replaces user authentication or business permissions. |
| **Re-enter password** | Reauthentication when policy permits. | Adds no phishing resistance or MFA if reusing the same password. |
| **Independent human approval** | Sensitive actions requiring SoD/maker-checker. | This is approval, not authentication of the API caller. |
| **Privileged Access Management/JIT** | Time-bounded admin role activation with approval. | Distinct from step-up; needs real authorization and deactivation. |

**Saying "MFA done" is not enough** when policy demands **phishing-resistant** auth or transaction confirmation. **Changing/recovering MFA factors** is also an attack path: if authenticators can be swapped via weak channels, overall assurance collapses.


## 8. Step-up decision state machine

A step-up flow must track the **initial request**, **challenge**, **fresh authentication proof**, and **final decision**. Never keep a global "user just did MFA" flag automatically authorizing every sensitive request.

~~~mermaid
stateDiagram-v2
    [*] --> REQUEST_RECEIVED
    REQUEST_RECEIVED --> HARD_DENIED: Lifecycle/tenant/SoD/entitlement deny
    REQUEST_RECEIVED --> ALLOWED: Policy + assurance sufficient
    REQUEST_RECEIVED --> CHALLENGE_PENDING: Need stronger/fresher authentication
    REQUEST_RECEIVED --> APPROVAL_PENDING: Independent approval required
    REQUEST_RECEIVED --> INDETERMINATE: Missing mandatory signal
    CHALLENGE_PENDING --> CHALLENGE_FAILED: Fail, timeout, cancel, replay
    CHALLENGE_PENDING --> PROOF_RECEIVED: IdP step-up completes
    PROOF_RECEIVED --> REEVALUATING: Verify proof + bind request
    REEVALUATING --> ALLOWED: Current policy, risk and proof pass
    REEVALUATING --> HARD_DENIED: State changed or proof invalid
    REEVALUATING --> CHALLENGE_PENDING: Stronger assurance still required
    APPROVAL_PENDING --> REEVALUATING: Approval with authority verified
    INDETERMINATE --> HARD_DENIED: Fail safe for sensitive action
    ALLOWED --> [*]
    HARD_DENIED --> [*]
    CHALLENGE_FAILED --> [*]
~~~

### Attributes to store in challenge state

| Field | Purpose |
|---|---|
| **challengeId** | Opaque unpredictable ID with TTL and anti-replay tracking. |
| **verifiedSubjectRef** | Stable user ID with issuer/tenant; never from UI headers. |
| **clientId / sessionRef** | Binds to initiating app and session. |
| **action / resourceRef / tenantRef** | Protects the exact transaction needing step-up. |
| **operationVersion / transactionDigest** | Detects transaction edits mid-challenge. |
| **requiredAssurance / requiredMethods** | Policy-mandated ACR/phishing-resistance and freshness. |
| **policyVersion / riskSnapshotRef** | Tracks conditions under which challenge opened. |
| **createdAt / expiresAt / maxAttempts** | Prevents stale challenges, spam, and brute force. |
| **status / consumedAt** | Stops reusing proofs across multiple actions when single-use. |
| **idempotencyKey** | Prevents duplicate business execution on network retries. |

**Challenge state must be generated/checked by trusted systems**. Never accept a client-invented `challengeId` and infer successful authentication.

### Post-step-up re-evaluation is mandatory

While a user types an OTP or touches a passkey, **roles may be revoked, risk may spike, payment amounts may change, or accounts may be Suspended**. Therefore before executing, **re-read permissions, resource state, risk freshness, and proof**, rather than trusting an "entitled" snapshot taken pre-challenge.

## 9. PDP–PEP–IdP architecture for step-up

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client / Web Portal
    participant PEP as API / Policy Enforcement Point
    participant PDP as Policy Decision Point
    participant PIP as HRIS/IGA/Risk/Device context
    participant AS as IdP/Authorization Server
    U->>C: Initiate sensitive action
    C->>PEP: Request with access token/session
    PEP->>PEP: Validate token, issuer, audience
    PEP->>PDP: Subject, action, resource, current assurance
    PDP->>PIP: Entitlement, JML, risk, device, SoD
    PIP-->>PDP: Trusted attributes, version, freshness
    PDP-->>PEP: STEP_UP_REQUIRED + requirement reference
    PEP-->>C: Step-up challenge signal (no side effect)
    C->>AS: Redirect/challenge per valid flow
    AS->>U: Strong authentication / WebAuthn
    U-->>AS: User completes challenge
    AS-->>C: Verified step-up result via defined protocol
    C->>PEP: Resume same authorized action with new context
    PEP->>PDP: Re-evaluate current permissions, risk, transaction
    PDP-->>PEP: ALLOW or DENY
    PEP-->>C: Business result; audit
~~~

### Who owns each piece?

- **IdP/AS** owns user authentication, protocol assurance claims/step-up results, and authenticator management.
- **PDP** decides policy: which actions require which assurance, hard-denies, and signal reliability.
- **PIP** supplies identity lifecycles, approved entitlements, device posture, resource classifications, and risk analytics with provenance and freshness.
- **PEP** validates tokens, calls the PDP, halts actions before side effects, binds responses to resource/action, and rechecks post-step-up.
- **Client applications** only orchestrate valid flows—never setting `acr` or declaring `MFA passed` via JavaScript variables.
- **Audit** records reason/policy/proof metadata and enforcement outcomes without logging secrets/tokens.

**A successful MFA step at the IdP may not satisfy the Resource Server to ALLOW**. If the API still sees the old token lacking new assurance under contract, the PEP needs **verified step-up evidence** or an updated token/authorization context from a trusted system.

## 10. Step-up in OAuth/OIDC and assurance evidence

For OIDC clients, the AS/IdP can return auth details like **`acr`, `amr`, `auth_time`** in the **ID token** per profile. Parameters like **`max_age`, `prompt`, `acr_values`** have defined meanings per OIDC and IdP support. Resource APIs require an **access token targeted to themselves**; OIDC ID tokens must never serve as bearer access tokens.

### Condensed sequence

~~~mermaid
sequenceDiagram
    participant WEB as Web App/BFF
    participant API as Finance API
    participant AS as OIDC Authorization Server
    participant U as User
    WEB->>API: payment.approve with existing access context
    API-->>WEB: Additional authentication needed
    WEB->>AS: Authorization request with PKCE + assurance/freshness request
    AS->>U: Phishing-resistant authentication
    U-->>AS: WebAuthn proof
    AS-->>WEB: Authorization code
    WEB->>AS: Exchange code with PKCE verifier
    AS-->>WEB: Tokens + assurance evidence per issuer contract
    WEB->>API: Retry same action with valid API token/context
    API->>API: Verify token and current action/risk/SoD
    API-->>WEB: ALLOW / DENY
~~~

### When a Resource Server needs step-up

An API can signal additional requirements in responses per supported protocol. **RFC 9470** defines an OAuth Step-Up Authentication Challenge mechanism at Resource Servers; implementations must verify **AS/RS/client support, error semantics, assurance values, and max age**. Never assume every API returns one universal HTTP status or every IdP interprets `acr` identically.

**Conceptual** example:

~~~http
POST /payments/431/approve HTTP/1.1
Host: finance.example.internal
Authorization: Bearer <redacted-access-token>
Content-Type: application/json

{"approved": true}
~~~

~~~text
Resource Server decision:
  action: payment.approve
  currentAccess: ELIGIBLE
  currentAssurance: insufficient
  requiredAssurance: phishing-resistant plus recent user authentication
  outcome: STEP_UP_REQUIRED
  sideEffectsCommitted: false
~~~

### Post-IdP return checks

1. Client verifies **authorization response** matching state/PKCE/redirect and issuer per protocol.
2. RP verifies ID token **issuer, audience, nonce (when flow requires), signature, expiry, and `auth_time`** per OIDC contract.
3. **`acr`/`amr` map** per policy to an organization-accepted assurance class.
4. Resource Server trusts only **API tokens/step-up assertions** per contract, ignoring client headers claiming MFA passed.
5. **Freshness**: reauthentication falls within the action's window, not just a recently refreshed token.
6. **Exact subject/client/session**, preventing swaps across tabs/windows/accounts.
7. **Current state**: re-check JML, roles, SoD, and resource version.
8. If unsatisfied, **DENY or CHALLENGE** per policy; never fall back to weak factors outside risk acceptance.

### SAML SSO notes

A SAML Service Provider can use **`AuthnContextClassRef`** and authentication statements per profile. Never treat OIDC `acr` and SAML `AuthnContextClassRef` as identical strings. Establish **IdP/SP-agreed assurance mappings** and verify genuine reauthentication support. Likewise, SAML/SSO logout does not automatically revoke issued API tokens.

## 11. Freshness: "strong" step-up that is too old can still fall short

A crucial question is **freshness of authentication evidence**, not solely which factor was used.

### Example

~~~text
08:00  User completes WebAuthn entering SSO.
16:20  User opens sensitive payment resource.
16:21  API requires strong auth <= 5 minutes for approve.
16:22  Client uses newly refreshed token, yet auth_time remains 08:00.
16:23  IdP re-prompts WebAuthn and returns updated auth_time.
16:24  API checks fresh assurance + resource/state/risk, then decides.
~~~

Even though both tokens carry identical user and factor info, **08:00 proof fails a 5-minute freshness requirement at 16:21**. Swapping in a refreshed access token fails unless a fresh verified authentication event occurred.

### The "MFA once, privileged forever" hazard

A global session flag like `mfaPassed=true` could leave payments, payout edits, factor resets, and admin grants unlocked indefinitely. Define **scope, TTL, audience/client binding, transaction binding, and step-up assurance evidence**. For ultra-sensitive actions, require **single-operation proofs/transaction confirmation** where appropriate.

### When is re-step-up required?

- `auth_time` exceeds the action's policy window.
- User escalates from **read** to **write/delete/export/privilege elevation**.
- Device or risk state shifts materially.
- Resource/tenant, payment amount, or beneficiary changes.
- User switched identities/accounts in the same browser.
- Session revocation, password reset, or authenticator rebinding occurred.
- Previous challenge was consumed, expired TTL, or became stale under a new policy version.

**Avoid re-prompting on every single request unnecessarily**: this breeds fatigue, careless push approvals, and usability loss. Tune windows by risk and empirical evaluation.

## 12. Transaction binding and preventing transaction swaps post-step-up

For actions like **editing payout bank accounts, approving transfers, exporting customer records, or granting admin**, ask: **did step-up confirm the exact transaction contents or merely re-authenticate the user?**

### TOCTOU and transaction swapping risks

~~~text
1. User requests approving payment 431 for 2 million.
2. App opens step-up and user authenticates successfully.
3. Mid-challenge, another request alters payment to 200 million.
4. App proceeds to approve without checking version/content.
5. MFA matched the user, yet the transaction changed from what the user intended.
~~~

### Recommended bindings

- Store a **server-generated `operationId`** and approved transaction snapshot/version.
- Compute a **domain-separated digest** over critical fields—tenant, paymentId, amount, currency, beneficiary, operation version—never hashing raw untrusted payloads without canonicalization.
- Upon challenge resolution, verify subject, client/session, action/resource, and **current transaction version/digest**.
- If **amount/payee/tenant changed**, invalidate and require fresh step-up/approval per policy.
- Enforce **nonce, expiry, `consumedAt`**, and anti-replay checks on proofs.
- Before commit, apply **transactional authorization/optimistic locking**, verifying SoD against resource history.
- Record **authorization outcome** and **transaction commit outcome** separately.

**WebAuthn proves interaction with the RP per protocol; it does not automatically display or sign payment fields.** If use cases demand **transaction confirmation** (user visibly verifies amount/payee), add dedicated UX and transaction-bound evidence; never claim "WebAuthn = signed transaction" merely because a security key was used.

## 13. Step-up versus deny: hard-denies that MFA cannot bypass

| Condition | Why it is DENY / not solvable by step-up |
|---|---|
| **Leaver/Suspended user** | Account or rights are ineligible; needs lifecycle remediation/authority. |
| **Expired entitlement** | MFA cannot recreate revoked roles. |
| **Tenant/resource mismatch** | Proving user identity never opens access to another tenant. |
| **SoD self-approval** | User created the transaction; extra auth does not turn them into an independent approver. |
| **Hard-blocked compromised device** | MFA does not restore endpoint integrity. |
| **Legal hold/data residency restriction** | Legal/policy mandates cannot be waived by auth factors. |
| **Token wrong issuer/audience/type** | Must validate protocol and API contract first. |
| **Unauthorized service principal** | Workloads cannot "click MFA" to create authorization. |
| **Mandatory policy data unreachable** | Unknown current permissions never default to SAFE. |
| **Missing approval** | User authentication never replaces data/business owner approvals. |

### Mover + SoD example

Employee An shifts from **Payment Creator** to **Payment Approver**. An completes WebAuthn step-up yet tries to approve a payment An created earlier. **The decision must be DENY due to SoD**, not ALLOW. A high-assurance token/session never erases authorship history.

## 14. UX and user guidance when step-up is needed

Good step-up UX is **clear, low-noise, supports controlled recovery**, and never leaks sensitive policy/risk logic to attackers.

- Display the **protected action**: "Confirm your identity to change payout bank account," rather than contextless "MFA required."
- For critical transactions, show **server-verified key details** for user confirmation beforehand.
- Never leak internal detection rules, secret risk scores, or gameable thresholds.
- Support **accessibility** and policy-compliant hardware/methods without silently falling back to weak channels just to pass.
- Prevent **push fatigue**: cap send rates, use number matching where fitting, alert anomalies, and offer fraud-reporting buttons.
- Challenge timeouts, cancellations, or missing factors must notify users, **commit nothing**, and offer approved recovery channels.
- Never force repeated step-ups on low-risk actions if the current session already holds enough assurance.
- If the issue is **missing permission**, show denial or access-request guidance—**never prompt MFA first and then say unentitled** unless anti-enumeration policy demands it.
- If step-up fails due to IdP outage, log **unavailable/indeterminate** rather than unsubstantiated "user failed MFA" or "credential compromised."

### Recovery must not become a weaker backdoor

When a user loses a passkey/security key, recovery requires proportionate **identity proofing, factor-replacement approval, risk limits, and auditing**, especially for privileged accounts. Never let simple security questions or weak SMS quietly bypass phishing-resistant rules for admin changes.


## 15. Joiner: initializing permissions and required assurance

New hires typically have **accounts, MFA enrollment, and baseline permissions** staged around start dates. Step-up decision logic must inspect **identity proofing/enrollment status** rather than treating "MFA registered" as instant permission for every action.

### Joiner flow

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IGA as IGA / Access governance
    participant IDP as IdP
    participant APP as App / PEP
    HR->>IGA: Joiner, verified subject, start effectiveAt
    IGA->>IDP: Pre-provision account, permitted enrollment
    IDP-->>IGA: Account/enrollment state
    IGA->>APP: Approved base entitlements, activation conditions
    APP->>APP: Before effectiveAt: DENY protected action
    HR->>IGA: Effective employment activation
    APP->>APP: Current lifecycle ACTIVE + permissions
    APP-->>IDP: Step-up if sensitive action needs higher assurance
    IDP-->>APP: Verified authentication evidence per contract
    APP->>APP: Re-evaluate policy and risk before ALLOW
~~~

**Controls must distinguish:** pre-creating an account before start date **never activates business rights early**. If a user has not enrolled a policy-strong factor yet, allow controlled enrollment without using "enrolling" to unlock sensitive features.

### Scenarios

| Joiner state | Appropriate decision |
|---|---|
| Account provisioned, `effectiveAt` in the future. | DENY business actions, even with passkey. |
| Active, read-only rights, valid session assurance. | ALLOW reading approved resources. |
| Active, `payment.approve` approved yet auth assurance insufficient. | STEP_UP_REQUIRED. |
| Lacks `payment.approve` entitlement. | DENY or workflow access request; no step-up to grant permission. |
| MFA enrollment lacks strong-enough method. | Dedicated enrollment/recovery flow; no unapproved standard downgrades. |
| Same email as departed Leaver. | Verify stable subject/identity link; never reuse old sessions/grants. |

## 16. Mover: new permissions, old tokens, and SoD

When an employee Moves from Role A to B, coordinate **removing old rights, granting new rights, and verifying auth assurance**.

### Creator → Approver transition example

~~~text
08:55   Old access token carries Creator scope, exp 09:25.
09:00   HRIS Mover effectiveAt.
09:01   IGA requests removing Creator entitlement.
09:02   IdP/SCIM returns ACK, yet old token remains valid.
09:03   Current-state authorization blocks payment.create at API.
09:04   Negative probe confirms Creator action DENY.
09:05   Approver grant activated after SoD gate.
09:06   User requests payment.approve: policy requires step-up.
09:07   User completes WebAuthn; current access/risk/SoD rechecked.
09:08   Approving someone else's payment may ALLOW.
09:09   Approving self-created payment still DENYs due to SoD.
~~~

### What to record and verify

- Lifecycle event: **stable subject, revision, `effectiveAt`**.
- Desired rights: **`toRevoke/toKeep/toGrant`**, target, tenant, policy version.
- Actual rights: **IdP/SCIM/local ACLs**, unexpired access tokens/sessions, PEP effective access.
- Assurance: **trusted `acr`/`amr`/`auth_time`**, required ACR/freshness per action.
- SoD: both **static roles** and **business actor history**.
- Post-step-up: **never let old Creator rights revive** via client refresh/cached JWTs.
- Verification: **old action DENY, valid new action ALLOW, self-approval DENY**, with zero side effects.

**Step-up does not resolve role overlap**. Before granting Approver, if rules forbid coexisting with Creator, enforce **revoke-before-grant or current-state PEP blocks** per architecture and verifiability—never using MFA as an SoD exception.

## 17. Leaver, suspension, and residual tokens/sessions

For Leavers/suspensions, **current access state** must block even when the user holds a strongly authenticated SSO session.

~~~mermaid
flowchart LR
    HR["Leaver/Suspend effective"] --> IGA["IGA / policy current-state"]
    IGA --> IDP["Disable issuance / session or grant action"]
    IGA --> SCIM["SCIM account + group changes"]
    IGA --> PEP["PEP current access DENY"]
    IDP --> AUD["Audit + verification"]
    SCIM --> AUD
    PEP --> AUD
    AUD --> V{"All required targets verified?"}
    V -->|No| REM["UNVERIFIED / residual access remediation"]
    V -->|Yes| DONE["Verified deprovision"]
~~~

### What step-up cannot fix

- User is **Leaver**, yet an app-local PAT remains entitled.
- Target receives SCIM `active=false`, yet old JWTs or SP sessions stay usable.
- Resource Server lags revocation due to oversized cache TTLs.
- Account **suspended** for an incident while session keeps strong ACR.
- Service account owner is Leaver, yet automation needs **owner transfer** rather than deleting a valid job.

### When re-authentication remains valid

During **post-incident account recovery**, organizations can mandate identity proofing/step-up under governance. That is an **authorized recovery process**, not a self-service reopening of hard-denied business actions. Audits must separate `RECOVERY_APPROVED` from `USER_STEP_UP_SUCCEEDED`.

## 18. Service identities: why not "turn on MFA for cron jobs"?

Service accounts, CI/CD runners, and batch jobs lack interactive humans to accept MFA pushes. **Human** step-up decisions cannot be pasted verbatim onto non-human principals.

| Context | Corresponding safeguard |
|---|---|
| Production CI/CD deploy | Workload federation bound to approved issuer/subject/ref/environment, protected environments, independent approval when policy requires. |
| Kubernetes CronJob calling Finance API | Bound ServiceAccount token, STS/token exchange/managed identity, narrow audience & scope. |
| Service principal reading storage | Managed identity/mTLS/`private_key_jwt` and least privilege; never user passwords. |
| Automation modifying IAM policy | JIT role activation, change approval, secure workload attestation, SoD, and auditing. |
| Bot acting on behalf of a user | Verified delegation/OBO + user entitlement/current state; never substitute owner as originating user. |
| Emergency automation | Break-glass procedure with owner, TTL, approval/alert, and independent post-review. |

### Never fabricate a human initiator

A scheduled 02:00 job has an **owner**, not a recently authenticated human user. Logs must record **`technical actor=workload`**, **`business owner`**, and **`run trigger`**, rather than faking the owner as having "MFA passed." If a workflow requires human sign-off, that is a **separate approval process** that may step up the **human approver**, not the bot.

### Shifting trust/grants after Mover

If a pipeline moves from repository A to B, **revoke old federation bindings** and ensure principal B holds no broader rights. Human step-up while editing configs does not make the new workload implicitly trustworthy.

## 19. RBAC/ABAC: step-up is one condition, not the whole policy

A decision may require **RBAC role**, **ABAC conditions**, **authentication assurance**, **current lifecycle**, and **transaction separation** together.

Conceptual rule example:

~~~text
PERMIT payment.approve ONLY IF:
    verifiedHumanSubject = TRUE
    lifecycleStatus = ACTIVE
    accountHold = FALSE
    roleContains(PAYMENT_APPROVER) = TRUE
    resourceTenant = subjectTenant
    payment.state = PENDING_APPROVAL
    payment.createdBy != subjectId
    payment.lastMaterialEditor != subjectId
    authenticationAssurance >= requiredForPaymentApprove
    authenticationFreshness <= policyWindow
    devicePolicy = COMPLIANT
    transactionVersion = stepUpBoundVersion
    noApplicableHardDeny = TRUE
~~~

Some conditions above trigger **STEP_UP_REQUIRED** (insufficient assurance/freshness), whereas **missing rights/hard-denies** must return **DENY**. Execution ordering must prevent leaking sensitive info: APIs should not expose resource details to unentitled callers just because risk ran.

### Dynamic ABAC and caching

If employee status, device risk, or resource classification changes post-token issuance, relying solely on token claims creates a **stale access window**. For privileged actions, PDP/PEP needs **current-state** checks or bounded caches within SLA. "Unexpired token `exp`" does not equal "current permission allows."

## 20. Risk signal freshness and trust provenance

A risk score computed a minute ago might precede a SOC-confirmed **compromised device** event. Using an unrefreshed cached score yields decisions out of step with current policy.

### Signal metadata should include

~~~yaml
signal:
  name: device_compliance
  value: COMPLIANT
  source: managed-device-attestation
  authorityRef: corporate-device-trust
  observedAt: "2026-11-23T02:03:00Z"
  validUntil: "2026-11-23T02:08:00Z"
  confidenceCategory: VERIFIED
  signatureOrProvenanceRef: attestation-ref-114
  schemaVersion: device-risk-v2
~~~

This is an **envelope** example, not a mandatory standard. Fields must be verified by the enforcer; even a **signed** risk signal requires checking issuer, audience/purpose, freshness, and policy trust. Never trust `confidenceCategory: VERIFIED` self-asserted by a client.

### Missing data rules

| Missing signal | Illustrative handling |
|---|---|
| User's current lifecycle state. | Fail-safe on sensitive actions; never guess ACTIVE. |
| Mandatory device attestation. | DENY/INDETERMINATE or route to a managed environment per policy. |
| Suspicious geolocation, non-mandatory. | Risk challenge/review; never assume missing GPS equals attacker. |
| Transaction snapshot/version. | Never commit sensitive action; re-fetch trusted server data. |
| IdP step-up result pending. | PENDING/timeout; never ALLOW. |
| Risk analytics service down during low-risk request. | Policy may define bounded-availability behavior, requiring auditing and review. |
| Risk analytics service down during privileged change. | Never default ALLOW when mandatory conditions are missing. |

**Never treat missing signals as "risk = zero"**. Equally avoid treating optional missing data identically for every user, which causes unfair denials, support spikes, and pressure to downgrade controls.

## 21. Risk model calibration, explainability, and fairness

Risk-based step-up can add friction for travelers, mobile users, accessibility tools, or legitimate VPNs. Models need **calibration**, not blindly optimizing fraud reduction over biased historical logs.

### Governance requirements

- **Define risk outcomes explicitly**: unauthorized payment, credential misuse, account takeover, or data exfiltration; avoid lumping everything under one label.
- **Select purpose-fit signals**: avoid personal sensitive data or protected traits as unfounded risk proxies.
- **Evaluate false positives and false negatives** across actions, device cohorts, user journeys, and accessibility compatibility.
- **Monitor drift** after swapping IdPs, VPNs, devices, or MFA policies.
- **Auditor explainability**: `policyVersion`, `reasonCode`, signal provenance/timestamps, and challenge outcomes—never raw feature payloads.
- **Limit feedback loops**: heavily challenged groups generate extra logs that skew future scores.
- **Canary/shadow mode** for new models: log prospective decisions without changing enforcement until approved.
- **Human overrides** strictly via authority, expiries, and audits; never let helpdesks disable hard-denies arbitrarily.

### Fallbacks when risk systems fail

Predefine **fail-closed/fail-safe rules for critical rights** and incident handling for low-sensitivity rights. Never let a silent timeout edit flip policy to ALLOW everything for latency. If using cached risk, verify **cache max age and stale-data exclusions**.

## 22. Adjusting risk policy and SoD in access requests

An admin access request may pass through:

1. **Verified human identity** via IdP/SSO.
2. **Current entitlement eligibility** and verified beneficiary.
3. **Risk assessment** by action, tenant, device/session.
4. **Step-up for requester/approver** if mandated by policy.
5. **Independent approval** by an authorized person per SoD.
6. **JIT grant** with TTL and exact action/resource scope.
7. **Resource Server/Cloud IAM effective authorization** checked at execution.
8. **Expiry/revocation verification** once the task completes.

**Requester MFA and approver sign-off are two distinct controls**. An admin requester can prove their own identity yet still lack authority to approve their own grant. Also check **who can impersonate/bind service principals**, not nominal roles alone.

### SoD example

A manager creates an access request for themselves and uses an Admin group to approve it. WebAuthn step-up does not cure **requester = beneficiary = approver** when self-approval is barred. PDP must return **DENY/REQUIRE_INDEPENDENT_APPROVAL** before any connector executes the grant.


## 23. Policy-as-data template for step-up decisions

An auditable policy explicitly defines **actions, mandatory permission checks, required assurance, freshness, risk, hard-denies, and outcomes**. Below is **pseudo-YAML**, not syntax for any specific IdP, OPA, Spring Security, or cloud vendor:

~~~yaml
policyId: finance-transaction-step-up
version: "7"
status: ACTIVE
subjectType: HUMAN
resourceServer: finance-api
operation: payment.approve
applicableTenant: tenant-vn
preconditions:
  lifecycleState: ACTIVE
  requiredRole: PAYMENT_APPROVER
  disallowSelfApproval: true
  requireCurrentSubjectEntitlements: true
  requirePaymentState: PENDING_APPROVAL
  disallowCrossTenant: true
  denyIfSecurityHold: true
riskSignals:
  deviceTrust:
    required: true
    sourceRef: managed-device-service
    maxAgeSeconds: 300
  transactionRisk:
    sourceRef: finance-risk-engine
    maxAgeSeconds: 60
  accountRisk:
    sourceRef: identity-risk-service
    maxAgeSeconds: 60
assurance:
  requiredClassRef: corporate-phishing-resistant
  maxAuthenticationAgeSeconds: 300
  transactionBindingRequired: true
outcomes:
  onUnauthorisedEntitlement: DENY
  onSoDViolation: DENY
  onCompromisedDevice: DENY
  onMissingMandatorySignal: INDETERMINATE_FAIL_SAFE
  onAssuranceInsufficient: STEP_UP_REQUIRED
  onFreshVerifiedAssuranceAndPolicyPass: ALLOW
challenge:
  maxAttempts: 3
  ttlSeconds: 180
  singleUse: true
  bindToSubjectClientSessionActionResourceVersion: true
audit:
  requirePolicyVersion: true
  requireReasonCode: true
  logRawCredentials: false
~~~

### Reading the example accurately

- Values like **60, 180, 300 seconds are purely illustrative**, not mandatory standard defaults.
- **`requiredClassRef`** must map to actual IdP capabilities with assurance tests.
- **`transactionBindingRequired`** only works when the server genuinely **binds transaction content** to challenges/proofs.
- **`onMissingMandatorySignal`** halts sensitive actions; align error/fail-safe semantics with clients.
- **Never trust client-supplied YAML** as policy.
- Real policies have **owners, versions, environments, change approvals, test evidence, and rollback plans** beyond these fields.

## 24. Java pseudocode: DENY, STEP_UP, ALLOW decision function

Designs should separate **token verification**, **current authorization**, **risk/assurance decisions**, and **business commits**. The example below assumes `VerifiedPrincipal` was constructed **after valid token-verification middleware**; never build principals from HTTP headers.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Set;

enum AccessDecision {
    ALLOW, STEP_UP_REQUIRED, DENY, REQUIRE_APPROVAL, INDETERMINATE
}

record VerifiedPrincipal(
    String subjectId,
    String issuer,
    String clientId,
    String tenantId,
    boolean tokenVerified,
    boolean humanUser
) {}

record CurrentRights(
    boolean active,
    boolean securityHold,
    Set<String> roles,
    long entitlementRevision
) {}

record PaymentView(
    String id,
    String tenantId,
    String state,
    String createdBySubjectId,
    String lastMaterialEditorSubjectId,
    long version
) {}

record TrustedAssurance(
    boolean verifiedByIssuer,
    String assuranceClassRef,
    Instant userAuthenticatedAt,
    String subjectId,
    String clientId,
    String sessionRef
) {}

record RiskSnapshot(
    boolean mandatorySignalsPresent,
    boolean mandatorySignalsFresh,
    boolean compromisedDevice,
    boolean riskAcceptable,
    boolean independentApprovalRequired
) {}

final class PaymentStepUpPolicy {
    AccessDecision decide(
        VerifiedPrincipal p,
        CurrentRights rights,
        PaymentView payment,
        TrustedAssurance assurance,
        RiskSnapshot risk,
        Instant now) {

        if (p == null || !p.tokenVerified() || !p.humanUser()
                || rights == null || payment == null) {
            return AccessDecision.DENY;
        }

        if (!rights.active() || rights.securityHold()
                || !p.tenantId().equals(payment.tenantId())
                || !"PENDING_APPROVAL".equals(payment.state())
                || !rights.roles().contains("PAYMENT_APPROVER")
                || p.subjectId().equals(payment.createdBySubjectId())
                || p.subjectId().equals(payment.lastMaterialEditorSubjectId())) {
            return AccessDecision.DENY; // Hard-deny cannot be overridden by MFA.
        }

        if (risk == null || !risk.mandatorySignalsPresent()
                || !risk.mandatorySignalsFresh()) {
            return AccessDecision.INDETERMINATE;
        }

        if (risk.compromisedDevice()) {
            return AccessDecision.DENY;
        }

        if (risk.independentApprovalRequired()) {
            return AccessDecision.REQUIRE_APPROVAL;
        }

        if (!risk.riskAcceptable()) {
            return AccessDecision.DENY;
        }

        if (assurance == null
                || !assurance.verifiedByIssuer()
                || !p.subjectId().equals(assurance.subjectId())
                || !p.clientId().equals(assurance.clientId())
                || !"corporate-phishing-resistant".equals(
                        assurance.assuranceClassRef())
                || assurance.userAuthenticatedAt() == null
                || assurance.userAuthenticatedAt().isAfter(now)
                || Duration.between(
                        assurance.userAuthenticatedAt(), now).toMinutes() >= 5) {
            return AccessDecision.STEP_UP_REQUIRED;
        }

        return AccessDecision.ALLOW;
    }
}
~~~

### Intentional omissions in this pseudocode

1. **`VerifiedPrincipal`** and **`TrustedAssurance`** represent objects populated by **cryptographic assertion verifiers or trusted policy adapters**. `verifiedByIssuer` must never come from client JSON.
2. **Issuer, audience, token type, client binding, expiry, and token revocation** must be validated in framework layers before calling policy.
3. **`CurrentRights`** must come from authoritative IGA/RS state or PDP/PIP meeting consistency/freshness SLAs.
4. **`RiskSnapshot`** needs source provenance and expiry; simplified here to booleans for clarity.
5. **Transaction digest/version logic** is absent here; PEPs/business services must verify challenge binding and optimistic locking pre-commit.
6. When mandatory signals lack, callers must map `INDETERMINATE` to **fail-safe** for this action, never to `ALLOW`.
7. **Step-up success is not ALLOW**: re-invoke `decide` with current resource/rights and verified challenge proofs.
8. Assurance tiers, timeouts, and risk tiers must be tailored to enterprise reality rather than copying sample constants to production.
9. One stateless expression does not solve **cross-request concurrency, deep historical self-approval, or policy inheritance**; backend state and tests are required.

### Protecting asynchronous flows

If an approve request enqueues a **message queue job**, policy cannot run only at the HTTP gateway while workers commit payments unchecked. For critical operations, workers must receive bounded, signed/bound **authorized transaction contexts** or recheck policy, never trusting queue messages self-claiming step-up finished.

## 25. Java pseudocode: challenge verification and safe commit

Step-up decisions pause requests **before commit**, resuming upon verified proof. Guard against replay, account swapping, and transaction swapping.

~~~java
record StepUpChallenge(
    String challengeId,
    String subjectId,
    String clientId,
    String sessionRef,
    String operationId,
    String resourceId,
    String action,
    long resourceVersion,
    String approvedTransactionDigest,
    Instant expiresAt,
    boolean consumed
) {}

record VerifiedStepUpProof(
    String subjectId,
    String clientId,
    String sessionRef,
    String assuranceClassRef,
    Instant authenticatedAt,
    String issuerProofRef
) {}

final class PaymentStepUpCommit {
    void approvePayment(
        StepUpChallenge challenge,
        VerifiedStepUpProof proof,
        VerifiedPrincipal caller) {

        // Pseudocode: must run under appropriate transaction/locking.
        challengeStore.lockSingleUseChallenge(challenge.challengeId());

        if (challenge.consumed()
                || !clock.now().isBefore(challenge.expiresAt())
                || !challenge.subjectId().equals(caller.subjectId())
                || !challenge.clientId().equals(caller.clientId())
                || !challenge.subjectId().equals(proof.subjectId())
                || !challenge.clientId().equals(proof.clientId())
                || !challenge.sessionRef().equals(proof.sessionRef())
                || !proofVerifier.validateIssuerAndFreshness(proof)) {
            throw new SecurityException("Step-up proof invalid");
        }

        Payment current = repository.getForUpdate(challenge.resourceId());

        if (current.version() != challenge.resourceVersion()
                || !digestService.computeBoundDigest(current).equals(
                    challenge.approvedTransactionDigest())) {
            throw new SecurityException("Transaction changed");
        }

        // Recheck current permissions, SoD, risk, status, and assurance
        // immediately before business commit.
        if (policyEngine.evaluateCurrent(caller, proof, current)
                != AccessDecision.ALLOW) {
            throw new SecurityException("Current policy denied");
        }

        repository.approveOnceWithIdempotency(
            current, challenge.operationId());

        challengeStore.markConsumedAtomically(challenge.challengeId());
        audit.emitSafeResult(challenge.operationId(), "APPROVED");
    }
}
~~~

### Atomicity considerations

This example conveys intent and **does not guarantee cross-store atomicity across the payment DB, challenge store, and audit store**. Real systems require:
- DB transactions/locking or optimistic concurrency control.
- An **idempotency key** on business operations so retries never double-approve payments.
- Outbox or reliable event mechanisms so audits are never lost post-commit.
- Recovery policies for **commit succeeded yet response timed out**.
- Protection against reusing challenges and proofs across tabs/accounts/target resources.
- Digest computation over **canonical server-side transaction snapshots**, never hashing uncanonicalized JSON strings.
- Minimizing time-of-check/time-of-use windows if data, roles, or transactions shift.
- Never logging raw proofs/tokens, assertions/cookies, or sensitive security key material.

## 26. Unit- and integration-level policy testing

A baseline test table verifies **hard deny first, step-up when eligible, and allow after proof**:

| Case | Current permissions | Assurance/risk | Outcome |
|---|---|---|---|
| Valid role, compliant device, fresh WebAuthn. | Sufficient. | Fresh and valid class. | ALLOW. |
| Valid role, 8-hour-old session. | Sufficient. | Insufficient freshness. | STEP_UP_REQUIRED. |
| Missing Approver role. | Missing. | Brand-new WebAuthn. | DENY. |
| Leaver user. | Disabled. | Brand-new WebAuthn. | DENY. |
| User is payment creator. | SoD conflict. | Fresh WebAuthn. | DENY. |
| Compromised device under hard policy. | Sufficient. | Critical risk. | DENY. |
| Missing required device state. | Sufficient. | Unknown mandatory signal. | INDETERMINATE/fail-safe. |
| Payment version mutated during step-up. | Possibly sufficient. | Old proof mismatches transaction. | DENY/NEW_CHALLENGE. |
| Needs independent approval, none yet. | Eligible. | Strong auth sufficient. | REQUIRE_APPROVAL. |
| Active session, right role, read-only action. | Sufficient. | Baseline assurance sufficient. | ALLOW per read policy. |

### Independent test oracle

Expectations must derive from **approved policy**, current IAM state, and synthetic test data—never reusing the production algorithm itself as the "answer key." Test **idempotency, no side effects**, and audit reason codes rather than merely checking HTTP 200/401/403.


## 27. Case study 1: exporting PII from an unfamiliar device

### Context

Employee **Linh** works in customer support, holding entitlement to export **aggregated statistics** for the VN tenant, yet barred from exporting **raw personally identifiable data**. Linh signed into SSO via an accepted method at 08:00. At 15:00, the app receives a download request for the summary report from an unmanaged device.

### Analysis

~~~text
Subject: person-linh (verified through corporate IdP)
Lifecycle: ACTIVE
Approved role: CUSTOMER_REPORT_READER
Action: report.summary.export
Resource: tenant-vn, classification INTERNAL
Session: authenticated at 08:00
Device: unmanaged, compliance policy UNKNOWN
Network: unfamiliar ASN, risk signals moderate
Required assurance: strong recent authentication
Result: STEP_UP_REQUIRED only if device policy permits remediation
~~~

If the organization **mandates managed devices** for all exports, output must be **DENY/REQUIRE_MANAGED_DEVICE**, not step-up. If policy permits unmanaged devices post-WebAuthn with added export limits, the system can return `STEP_UP_REQUIRED` with conditions.

### Decision branches

| Branch | Situation | Outcome |
|---|---|---|
| **A** | Linh exports approved summary from valid device with fresh assurance. | ALLOW. |
| **B** | Linh exports summary from new device; policy permits after step-up. | STEP_UP, then re-evaluate. |
| **C** | Linh selects raw-PII export lacking entitlement. | DENY even if WebAuthn completes. |
| **D** | Device compromised and policy hard-blocks. | DENY; open incident if needed. |
| **E** | Mandatory device attestation missing. | INDETERMINATE/fail-safe per policy. |
| **F** | During step-up, tenant/report classification changes. | Re-evaluate; void old proof if mismatched. |

### Evidence to record

- Verified subject/client/session, action/report/resource classification.
- Policy version, trusted device/risk signal refs, and timestamps.
- Step-up challenge status, required assurance class, and proof metadata (no raw tokens).
- Final decision, downloaded object ID, data egress event, and business outcome.
- Current entitlement revision and reason if DENY.

**A successful MFA step does not prove a report was exported**, and a successful download does not guarantee every row inside the file matches classification. Verify **object-level authorization** and downstream storage audits.

## 28. Case study 2: changing beneficiary bank account

### Context

A user holds permission to edit beneficiary details, a high-sensitivity action: if an attacker hijacks an active session, they can divert payouts to an account they control.

### Desired workflow

1. User requests changing the beneficiary on an invoice payment plan.
2. PEP checks session/token, current entitlements, and resource ownership.
3. Backend fetches **masked bank account display**, owner, and resource version from trusted sources.
4. Risk engine inspects **new payee, device, velocity, transaction amount, recent account changes**.
5. PDP returns **STEP_UP_REQUIRED** mandating **phishing-resistant recent authentication** and, where policy requires, **independent approval**.
6. User views key change details and completes the IdP challenge.
7. Backend verifies **proof bound to subject/client/session + request version/digest**, unexpired and unconsumed.
8. Backend **re-evaluates current rights/risk/SoD**.
9. Only after all checks pass, update the beneficiary using optimistic locking/idempotency.
10. Audit records decision and business commit separately; if payee changes mid-challenge, invalidate proof and re-confirm.

### Mandatory negative tests

| Test | Expected outcome |
|---|---|
| Challenge opened for beneficiary A, yet beneficiary B submitted. | DENY; do not save B. |
| User switches tenants across tabs/mid-challenge. | Proof rejected cross-tenant. |
| User Mover loses edit permission before auth completes. | DENY. |
| Challenge reused to edit a second beneficiary. | DENY/replay detected. |
| Device risk turns critical post-step-up. | Re-evaluation DENYs. |
| Approver is the original requester where forbidden by policy. | REQUIRE_INDEPENDENT_APPROVAL or DENY. |
| Payment record version changed. | Void/refresh transaction challenge; never commit stale version. |
| API timeout after commit triggers client retry. | Idempotency prevents unintended duplicate writes. |

**Security success is not merely "user tapped a passkey"**—it is executing the exact approved transaction content, for the right entitled subject and session, with zero out-of-scope side effects.

## 29. Case study 3: Mover transitioning to Finance Approver

### Timeline and correlation

| Illustrative time | Event | What to check |
|---|---|---|
| 09:00 | HRIS Mover `effectiveAt`: Creator → Approver. | Canonical subject + revision. |
| 09:01 | IGA revokes Creator at IdP/SCIM and policy PEP. | Target ACK differs from verified DENY. |
| 09:02 | Old Creator access token still within `exp`. | Current-state/API must block Creator within SLA. |
| 09:03 | Negative probe `payment.create` returns DENY. | No side effects, API healthy. |
| 09:04 | Approver role granted after SoD gate. | No forbidden overlap. |
| 09:05 | User requests approving payment. | Eligibility + current state. |
| 09:06 | Session assurance old; step-up required. | Challenge bound to payment/version. |
| 09:07 | WebAuthn step-up completes. | Verified `auth_time`, ACR, identity binding. |
| 09:08 | Someone else's payment ALLOWs if approved. | Final policy check. |
| 09:09 | Payment previously created by self still DENYs. | Transaction SoD remains enforced. |

### Two design bugs

**Bug 1 — MFA overriding permissions:** API sees WebAuthn success and ALLOWs `payment.create` using the old token despite IGA revocation. This is a **current authorization** bug, not missing MFA.

**Bug 2 — SoD overridden by new role:** user finishes step-up and holds Approver role, yet self-approves a payment they created earlier. This is a **transaction history policy** bug, not authentication assurance.

### Required evidence

Minimum: HRIS event, IGA desired delta, target revocation readback, API old-action deny, Approver grant approval, step-up proof metadata, API approval ALLOW/DENY, and transaction actor history. If any required target still ALLOWs Creator actions, Mover status must stay **PARTIAL/REMEDIATION**, even if Approver step-up worked.

## 30. Case study 4: privileged access via PAM/JIT and approval

### Context

An engineer needs to alter production firewall policy for 20 minutes. The engineer's account currently holds only Observer. The organization requires privileged access via **PAM/JIT**, WebAuthn step-up, independent approval, and auditing.

### Gates to separate

~~~mermaid
flowchart TD
    R["Engineer requests time-bound prod change"] --> E{"Eligible for JIT role?"}
    E -->|No| DENY["DENY / require entitlement request"]
    E -->|Yes| A{"Independent approval present?"}
    A -->|Not yet| PENDING["REQUIRE_APPROVAL"]
    A -->|Yes| X{"Current assurance/risk sufficient?"}
    X -->|No| STEP["STEP_UP_REQUIRED"]
    X -->|Yes| J["Activate narrow JIT role, TTL & scope"]
    STEP --> C["Verified WebAuthn / re-evaluate"]
    C --> X
    J --> ACTION["PEP checks actual config action"]
    ACTION --> END["Revoke JIT + verify effective DENY"]
~~~

### Controls to watch

- Engineer's WebAuthn step-up **never replaces the change owner's approval**.
- JIT role must specify **action/resource/env scope**, TTL, and owner.
- If privileged access lacks approval, tokens carrying strong `acr` must never **infer admin rights**.
- Workload principals executing automation authenticate separately; human approvers step up, never fabricating MFA for service accounts.
- Post-TTL/deactivation, run **readbacks and negative probes** on targets; never treat a "role expired" UI notification as proof all sessions ended.

## 31. Auditing, log correlation, and explaining step-up decisions

Step-up spans two event chains to correlate: **initial decision** and **challenge/final-action proof**. Audits must record who owns the policy, which app and resource were impacted, without turning logs into credential stores.

### Proposed event taxonomy

| Event | Key metadata | Do not confuse with |
|---|---|---|
| ACCESS_EVALUATED | Subject/client/resource/action, policy version, current decision, signal refs. | ALLOW decision is not business commit. |
| STEP_UP_REQUIRED | ChallengeRef, required assurance/freshness, reason category. | Not yet successful authentication. |
| STEP_UP_STARTED | Session/client/subject, challengeRef, timestamp. | Only challenge UI; no proof yet. |
| STEP_UP_COMPLETED | Verified IdP proof reference, method class, `auth_time`. | Does not carry permission by itself. |
| STEP_UP_FAILED/CANCELLED/EXPIRED | Outcome, attempts, reason class, rate limiting. | Does not prove user is an attacker. |
| STEP_UP_REJECTED | Subject/session mismatch, replay, transaction changed, policy deny. | Do not conflate with MFA factor malfunction. |
| APPROVAL_REQUIRED/GRANTED | Approver, beneficiary, requestRef, policy/SoD result. | Requester step-up never replaces approval. |
| FINAL_AUTHZ_DECISION | ALLOW/DENY/INDETERMINATE, policyVersion, entitlement revision. | Does not prove downstream commit. |
| TRANSACTION_COMMITTED | Business operationId, resourceRef, idempotency/commit status. | Not an authentication event. |
| JML_RIGHTS_CHANGED | HRIS eventId, effectiveAt, target grants, state revision. | SCIM ACK is not PEP DENY. |
| REVOKE_VERIFIED | Target/PEP, denied action, verifiedAt, evidenceRef. | 503/timeout is not policy DENY. |

### Illustrative structured JSON event

~~~json
{
  "eventType": "STEP_UP_DECISION",
  "schemaVersion": "risk-access-v1",
  "eventId": "evt-risk-882",
  "correlationId": "corr-payment-431",
  "operationRef": "payment-431-approval",
  "subjectRef": "person-4821",
  "issuerRef": "corporate-idp",
  "clientRef": "finance-portal",
  "sessionRef": "session-protected-ref",
  "tenantRef": "tenant-vn",
  "action": "payment.approve",
  "resourceRef": "payment-431",
  "policyId": "finance-transaction-step-up",
  "policyVersion": "7",
  "entitlementRevision": 29,
  "riskCategory": "ELEVATED",
  "riskSignalRefs": ["device-risk-114", "transaction-risk-76"],
  "currentAssuranceRef": "corporate-password-mfa",
  "requiredAssuranceRef": "corporate-phishing-resistant",
  "decision": "STEP_UP_REQUIRED",
  "reasonCode": "RECENT_STRONG_AUTH_REQUIRED",
  "occurredAt": "2026-11-23T02:06:00Z",
  "rawTokenLogged": false
}
~~~

Never record **raw access/refresh tokens, session cookies, passkey secrets/key material, OTPs, MFA seeds, or full payment payloads**. Correlation IDs may permit personal linkage and require retention, access controls, data minimization, and auditing when analysts query them.


## 32. Threat model: how attackers find ways around step-up

A step-up system has multiple attack surfaces: **identity mapping errors, method downgrades, PEP bypasses, challenge replay, MFA phishing, forged trust signals, fail-open error handling, and race conditions**.

| Threat | Common exploit | Defenses |
|---|---|---|
| **Step-up bypass** | Call API directly skipping UI MFA prompts. | Resource Server PEPs across all async/legacy paths. |
| **Client-side boolean spoofing** | Flip `mfaPassed` flag in UI/local state. | Accept only server-verified IdP/AS proofs. |
| **ACR confusion** | AS A and AS B share an `acr` string with different strength. | IdP-owner-approved issuer-bound mappings, token validation. |
| **Stale `auth_time`** | Refresh access token to fake "fresh login." | Check verified authentication time, never `iat`/refresh time. |
| **MFA fatigue/social engineering** | Blast hundreds of pushes awaiting one tap. | Rate limits, phishing-resistant options, anti-fatigue UX and alerts. |
| **Phishing OTP** | Trick user out of TOTP/SMS to finish step-up. | Phishing-resistant methods where risk/policy demands. |
| **Factor reset abuse** | Hijack recovery flow to enroll weak factor. | Proofing/approval, delays, alerts, recovery assurance rules. |
| **Challenge replay** | Reuse completed proof for another operation. | One-time challenges, TTL, nonce, subject/session/action binding. |
| **Transaction swapping** | Alter amount/payee mid-authentication. | Transaction digests, resource versions, final rechecks/locking. |
| **Cross-session swap** | Use User/tab A's step-up for User/tab B. | Verified subject, issuer, client, and session bindings. |
| **Risk header spoofing** | Send `X-Device-Compliant=true` or `X-Risk=LOW`. | Trusted PIP/MDM/EDR with verified provenance. |
| **Stale risk cache** | Compromised device missed due to unrefreshed cache. | Freshness policy, event-driven invalidation, fail-safe. |
| **Stale entitlement** | Old token retains revoked roles. | Current-state/PEP authorization and revocation SLAs. |
| **SoD bypass** | User self-creates and approves post-step-up. | Transaction-level SoD, actor history, independent approval. |
| **Async bypass** | Gateway finishes challenge; worker runs out-of-policy job. | Validated authorized context and worker policy checks. |
| **JIT standing rights** | Admin role lives forever after step-up. | TTLs, JIT scopes, verified revocations/PEP DENYs. |
| **Fail-open outage** | IdP/risk service drops so app ALLOWs. | Defined INDETERMINATE/fail-safe for critical actions. |
| **Challenge enumeration** | Probe error codes/step-up prompts to discover users/roles/resources. | Minimal error/challenge disclosure, rate limiting. |
| **Audit/log tampering** | Alter audit config post-privilege step-up. | SoD, protected logging, independent evidence. |

### Separating attacks from configuration errors

A failed challenge does not prove account takeover. It could stem from **broken passkeys, browser incompatibility, user cancellation, or IdP timeout**. Threat models need **reason codes, provenance, signal sources, and recoverability** so SOC avoids severe false alarms.

## 33. KPIs and monitoring step-up decision effectiveness

Measure **security, availability, and interaction cost** together. Pushing challenge rates to 100% degrades UX without fixing SoD or hard-deny gaps.

| Metric | Meaning | Pitfalls |
|---|---|---|
| **Step-up challenge rate** | Share of eligible sensitive requests requiring step-up. | Never pick arbitrary total traffic or unauthorized traffic as denominator. |
| **Challenge completion rate** | Completed challenges vs issued challenges. | Completing a challenge does not guarantee authorization ALLOW. |
| **Final unauthorized action rate** | Out-of-scope actions causing actual side effects. | Needs business commit evidence, not HTTP status alone. |
| **False step-up rate** | Eligible/sufficient-assurance requests needlessly challenged. | Requires test oracles and policy owner reviews. |
| **Risk false-negative detections** | Genuinely risky actions missed by policy. | Never estimate by counting undiscovered incidents. |
| **Time-to-complete challenge** | User wait from `STEP_UP_REQUIRED` to verified proof. | Separate user think-time from network/IdP latency. |
| **Authentication assurance compliance** | Share of critical actions meeting required assurance/freshness. | ACR claims must map accurately per issuer. |
| **Phishing-resistant adoption** | Share of accounts/flows strong enough per policy. | Enrollment does not guarantee the factor was used on action. |
| **Challenge replay blocked** | Attempts reusing expired/consumed proofs. | May reflect buggy client retries; triage carefully. |
| **Device risk signal freshness** | Share of requests holding trusted signals within TTL. | Reject self-asserted booleans. |
| **Unknown-signal fail-safe rate** | Actions held/blocked due to missing mandatory risk data. | Often reflects PIP outages rather than rising threats. |
| **JML residual access** | Actions still ALLOWed post-Mover/Leaver `effectiveAt`. | Step-up success never offsets unrevoked old rights. |
| **Revocation verified latency** | `effectiveAt` to DENY at required PEPs. | Never use SCIM ACKs or IdP logouts as `verifiedAt`. |
| **Policy version drift** | API nodes running mismatched policy/ACR mappings. | One stale node can still ALLOW. |
| **Privileged grant linger** | JIT grants remaining effective past TTL/deactivation. | "Role expired" in UI does not prove resource denial. |
| **Helpdesk recovery escalations** | Valid challenges stalled by lost factors. | Never downgrade security just to clear tickets. |

### Illustrative formulas

\[
\text{ChallengeRate} =
\frac{\text{Eligible requests receiving STEP\_UP\_REQUIRED}}
{\text{Total eligible requests evaluated}}
\times 100\%
\]

\[
\text{VerifiedRevocationLatency} =
t_{\text{last required PEP verified DENY}} -
t_{\text{lifecycle effectiveAt}}
\]

If a critical PEP goes unchecked, **there is no end-to-end latency for full scope**, only partial coverage and outstanding targets. Likewise, "0 unauthorized successes" when batch export logs were lost **proves no safety**.

### Minimum dashboard

A sound policy-owner dashboard surfaces:
- Policy/action/resource tiers and assurance requirements.
- Shares of ALLOW, STEP_UP, DENY, APPROVAL_REQUIRED, INDETERMINATE.
- IdP challenge success/fail, timeouts, and factor classes (no raw proofs).
- Gap between **step-up proof success** and **final authorization outcomes**.
- Risk signal provenance/freshness, missing-data rates, and false-positive reviews.
- JML `effectiveAt`, rights revisions, actual PEP decisions, and residual grants.
- Target coverage, exception TTLs, owners/escalations, and SLAs.
- Incidents of **challenge replay, transaction mismatch, self-approval, and token confusion**.


## 34. Test matrix for Step-up decisions in IAM

Each test must use **test subjects, test tokens/IdPs, simulated devices, and synthetic resources** in authorized environments; never copy production sessions, FIDO private keys, or real payment data into test fixtures.

| ID | Scenario | Expected outcome |
|---|---|---|
| SU01 | ACTIVE user, matching role, fresh assurance, low risk. | ALLOW approved action. |
| SU02 | ACTIVE user, valid role, insufficient session assurance. | STEP_UP_REQUIRED. |
| SU03 | ACTIVE user lacking role for action. | DENY; do not prompt MFA to create rights. |
| SU04 | Leaver user holding strong ACR and unexpired access token. | DENY per lifecycle/current access. |
| SU05 | User Suspended due to incident. | DENY or authoritative recovery path; no self step-up unlock. |
| SU06 | Joiner pre-provisioned before `effectiveAt`. | DENY protected actions before activation. |
| SU07 | ACTIVE Joiner, read-only role, baseline assurance sufficient for read. | ALLOW low-risk read. |
| SU08 | Mover lost Creator rights yet old token keeps Creator claim. | PEP blocks Creator post-`effectiveAt` within SLA. |
| SU09 | Mover granted Approver while Creator unrevoked, SoD bars overlap. | Block activation/action until policy gates pass. |
| SU10 | Approver user attempts approving self-created payment. | DENY transaction-level SoD despite MFA success. |
| SU11 | Client sends unverified JWT claiming strong `acr`. | Token/authentication rejected. |
| SU12 | API receives OIDC ID token as an access token. | DENY wrong token purpose/audience. |
| SU13 | Token issued for API B presented to API A. | DENY audience mismatch. |
| SU14 | Client sends header `X-User-Id` differing from verified subject. | Does not alter identity/authorization. |
| SU15 | Client sends `X-Device-Trusted=true` unverified by MDM. | Device not treated as trusted. |
| SU16 | Trusted device attestation past max age. | Stale data excluded from sensitive decisions. |
| SU17 | Device compromised under hard-block policy. | DENY; WebAuthn cannot bypass hard block. |
| SU18 | Risk analytics service down during high-risk action. | INDETERMINATE/fail-safe; never default ALLOW. |
| SU19 | Optional risk signal absent during low-risk action. | Follows approved fallback, audited. |
| SU20 | Low risk score yet action always mandates recent strong MFA. | STEP_UP if assurance lacking. |
| SU21 | High risk exceeds acceptable threshold despite strong MFA. | DENY or incident workflow, not step-up alone. |
| SU22 | WebAuthn succeeded for user A, request retried for user B. | DENY subject mismatch. |
| SU23 | Challenge created for client A, used with client B. | DENY client binding mismatch. |
| SU24 | Challenge session logged out, old proof submitted. | DENY session invalidation. |
| SU25 | Already-consumed challenge submitted a second time. | DENY replay/duplicate execution. |
| SU26 | Challenge expired TTL; proof arrives late. | DENY/NEW_CHALLENGE. |
| SU27 | Proof `auth_time` older than freshness window. | STEP_UP_REQUIRED or DENY per policy. |
| SU28 | Access token just refreshed without user reauthentication. | Token `iat` not treated as fresh `auth_time`. |
| SU29 | IdP returns `acr` outside required assurance class. | Do not ALLOW privileged action. |
| SU30 | `amr=mfa` yet factor fails phishing-resistant policy. | STEP_UP via fitting method or DENY. |
| SU31 | OIDC response wrong state/issuer/nonce per flow. | Client rejects; no trusted step-up proof created. |
| SU32 | Authorization code exchange uses wrong PKCE verifier. | AS rejects. |
| SU33 | WebAuthn proof has wrong origin/RP ID or invalid signature. | IdP rejects. |
| SU34 | User taps push approval after 20 spam prompts. | Anti-fatigue/rate limit/incident controls per policy. |
| SU35 | User loses passkey and helpdesk proposes SMS bypass for admin. | Reject downgrade lacking approved secure recovery. |
| SU36 | Transaction edit: payment amount 2M → 200M mid-challenge. | DENY digest/version mismatch. |
| SU37 | Beneficiary swapped A → B after user finished step-up. | Void old proof; force confirmation of new content. |
| SU38 | User switches tenant/tab while challenge is open. | Proof unusable across tenants/sessions. |
| SU39 | Client invents Challenge ID/nonce. | Server rejects. |
| SU40 | Challenge retried after commit already completed. | Idempotency prevents duplicate side effects. |
| SU41 | Initial decision STEP_UP, yet entitlement revoked mid-auth. | Re-evaluation DENYs. |
| SU42 | Payment flips PENDING → CANCELLED mid-challenge. | DENY/NEW_ACTION per current resource state. |
| SU43 | Risk profile shifts moderate → compromised mid-step-up. | Final decision DENYs. |
| SU44 | API blocks only in web UI; direct POST bypasses. | Integration test catches API bypass. |
| SU45 | Gateway returns STEP_UP yet async worker still exports. | FAIL no-side-effect; fix worker PEP. |
| SU46 | Client passes `mfaPassed=true` in JSON. | Backend ignores; requires valid IdP proof. |
| SU47 | App-only service principal routed to human step-up redirect. | Never force interactive MFA on bots; use workload/JIT policies. |
| SU48 | CI/CD staging identity requests assuming production role. | DENY trust/environment mismatch. |
| SU49 | Human owner Leaver while batch service must stay up. | Transfer owner and revoke human controls; keep valid job running. |
| SU50 | Requester self-approves admin grant with strong WebAuthn. | REQUIRE_INDEPENDENT_APPROVAL/DENY SoD. |
| SU51 | JIT admin role past TTL yet one resource still ALLOWs. | Residual access finding; revocation not VERIFIED. |
| SU52 | SCIM PATCH `active=false` returns 204 yet old session still API-ALLOWs. | Do not mark Leaver verified. |
| SU53 | API returns 503 for negative step-up/authz probe. | UNVERIFIED; never count as DENY. |
| SU54 | Device risk score from source lacking provenance. | Flag untrusted; exclude as mandatory input. |
| SU55 | IdP/AS assurance mapping differs across two tenants. | Issuer/tenant-aware mapping; never compare `acr` strings blindly. |
| SU56 | User swaps accounts across tabs while local cached challenge lingers. | DENY subject/client/session mismatch. |
| SU57 | IdP sign-out while RP session stays active at API. | Policy checks current session/token; audit gap if any. |
| SU58 | Bug prompts challenge on every low-risk request. | Catch false step-up/usability regression. |
| SU59 | User passes step-up, payment commit fails and rolls back. | Audit separates proof success from business failure. |
| SU60 | Policy returns DENY yet API still commits payment. | Critical security failure; no-side-effect test FAILs. |
| SU61 | Low device risk yet trusted security-hold signal active. | Hard-deny outranks risk score. |
| SU62 | Risk engine returns score lacking timestamp or schema version. | Missing mandatory signal/INDETERMINATE per policy. |
| SU63 | Policy changes between challenge and final submit. | Re-evaluate under current policy version. |
| SU64 | IdP token issued yet API sees stale token assurance. | API must not auto-allow; update and verify proof/token contract. |
| SU65 | OAuth OBO token requests broader action than user/client rights. | AS/RS block privilege amplification. |
| SU66 | Unmanaged browser uses strong passkey yet data export mandates managed device. | DENY device restriction; MFA cannot override. |
| SU67 | Full correlation events yet raw bearer token sits in SIEM logs. | Security regression FAIL and exposure handling. |
| SU68 | Same session receives challenges for payment A and B concurrently. | Proof bound per operation; no cross-use. |
| SU69 | Verified challenge reused on new resource sharing identical name. | DENY because stable resource ID/version differs. |
| SU70 | Approval step-up succeeds, then approver becomes Leaver pre-commit. | Re-evaluate approver authority; do not grant rights. |

### Testing priority order

1. **Positive path:** entitled user, sufficient assurance, legitimate action ALLOWs.
2. **Hard-deny:** Leaver/SoD/tenant/compromised device must DENY even post-step-up.
3. **Step-up eligibility:** only valid role lacking assurance or freshness prompts CHALLENGE.
4. **Protocol security:** OAuth/OIDC issuer, state/PKCE, audience, WebAuthn origin/RP ID, proof trust.
5. **Context binding:** user/client/session/resource/transaction digest/version must match.
6. **Re-evaluation:** roles, risk, and resource state shifting between challenge and commit.
7. **No-side-effect:** API/worker never writes, pays, or exports on DENY.
8. **Failure/fault:** IdP/risk PIP timeouts, stale caches, token refresh races, retries.
9. **JML/revocation:** Mover old rights, Leaver sessions, JIT expiry, service identity offboarding.
10. **Audit/privacy:** challenge events, policy versions, zero secrets, target verification.

**Test oracles must be independent of the PDP under test.** Suites cannot check response statuses alone: verify backend business state, logs, audits, and required PEP coverage. When a negative probe returns HTTP 503, run a positive control confirming endpoint health before concluding authn/authz denied it.


## 35. Common mistakes when making step-up decisions

| Mistake | Consequence | Fix |
|---|---|---|
| Slapping MFA on every request and calling the system secure. | Annoying friction while still lacking RBAC/SoD. | Challenge only when policy requires; hard-deny first. |
| Letting unentitled users "MFA to get permissions." | Authentication misused as provisioning. | Separate entitlement approval from assurance. |
| Allowing Leavers via unexpired tokens and old MFA. | Residual access post-offboarding. | Current-state PEP/revocation and target verification. |
| "Rescuing" compromised devices with OTP. | Endpoint risk remains active. | Hard-deny per device policy; incident/recovery. |
| Checking assurance only in UI/browser. | Attackers call API directly. | Mandatory Resource Server PEP. |
| Client sending `mfa=true`, `trustedDevice=true`. | Clients self-assert assurance. | Trusted IdP/provenance, authenticated attributes. |
| Treating ID tokens as API access tokens. | Token purpose/audience confusion. | API uses access token with matching issuer/audience/type. |
| Seeing fresh token `iat` and assuming recent user auth. | Refresh tokens fake "freshness." | Check verified `auth_time` of authentication event. |
| Comparing `acr` strings arbitrarily. | Mis-mapped assurance across tenants/providers. | Issuer-bound ACR mappings and tests. |
| Assuming `amr=mfa` means phishing-resistant. | OTP/push vulnerable to phishing. | Inspect actual factor/assurance per policy. |
| Using SMS OTP as default admin fallback. | Recovery/downgrade becomes attack path. | Strong recovery, approvals, and risk controls. |
| Assuming WebAuthn success means user signed payment. | No binding to beneficiary/amount. | Dedicated transaction confirmation/binding. |
| Not binding challenges to subject/client/session. | Proofs usable across tabs/users. | Verified bindings + one-time/TTL. |
| Not binding challenges to resource version. | TOCTOU/transaction swapping. | Version/digest + final consistency check. |
| Reusing challenges multiple times. | Replay unlocks extra sensitive operations. | `consumedAt`, idempotency, one-time proofs. |
| Skipping re-evaluation after challenge completes. | Permissions/risk shifted mid-auth. | Current entitlement, risk, resource, and SoD check pre-commit. |
| Correct permissions at gateway yet bypassed by worker. | Async export/payment commits despite DENY. | PEPs on every path; no-side-effect tests. |
| Setting `risk=0` when risk service errors. | Fail-open for sensitive actions. | Missing-signal semantics and fail-safes. |
| Relying solely on geolocation or IP. | VPN/roaming false positives and spoofing. | Multi-dimensional signals, trusted provenance, calibration. |
| Letting low risk scores override SoD rules. | Self-approval or cross-tenant breaches. | Hard-deny policies outrank risk tiers. |
| Forcing all users through constant step-ups. | Push fatigue and unnecessary friction. | Risk-tiered assurance, freshness windows, and clean UX. |
| Redirecting app-only bots to MFA forms. | Automation breaks or staff share credentials. | Workload identity, JIT, and separate human approval. |
| Logging service account owner as initiator. | Wrong attribution/SoD. | Separate technical actor, business sponsor, human requester. |
| PAM JIT expires yet resource role still ALLOWs. | Lingering standing privileged access. | Verified revocations/PEP negative probes. |
| Closing ticket right on IdP step-up success. | Unclear whether business action executed/blocked. | Audit final authorization and transaction outcomes. |
| Counting HTTP 503 as DENY. | Outages mistaken for enforcement. | Positive controls, reason-coded evidence, and retries. |
| Unprotected factor enrollment/recovery. | Attackers reset weak factors to escalate. | Risk-based recovery proofing/approvals. |
| Logging raw tokens/OTPs to debug. | Logs turn into credential stores. | Protected references and redaction. |
| Unversioned policies. | Cannot explain why nodes disagreed. | Versioning/owners/change reviews and canaries. |
| Measuring "challenge completion" as sufficient security KPI. | MFA-verified users can still export wrong tenants. | Measure final actions, side effects, and residual access. |

## 36. Implementation checklist for Step-up decisions from design to acceptance

1. **Clear purpose:** which actions need step-up, which hard-DENY, and business rationale.
2. **Policy owners:** clear accountability across IAM, Security, Data/Resource owners, and Application owners.
3. **Stable identity:** issuer/tenant + immutable subject, never merging by email or client headers.
4. **Authentication verifier:** token type, signature/introspection, audience, issuer, expiry, and sender constraints where used.
5. **JML lifecycle:** Joiner `effectiveAt`, Mover revoke-before-grant/SoD, Leaver/session revocation, and contractor expiry.
6. **Current authorization:** RBAC/ABAC entitlements, object/tenant/classification, status, and policy version checked at PEP.
7. **Hard-deny first:** Leaver, security hold, cross-tenant, SoD, and unlawful actions never bypassed by MFA.
8. **Risk model definition:** signal names, sources, quality, version, thresholds, owners, and unknown handling.
9. **Risk provenance:** device/EDR/MDM, network, and account risk carry trusted issuers and freshness.
10. **Action tiering:** low/medium/high/critical by business impact, not IP/device alone.
11. **Assurance classes:** AAL/ACR/AMR mapped per IdP contract, never naive string comparisons.
12. **Authentication freshness:** `auth_time` and window per action; token `iat` does not substitute.
13. **Phishing-resistant MFA:** mandated when risk/policy fits, supporting safe enrollment/recovery.
14. **OIDC/OAuth integration:** code+PKCE, secure redirects/state, issuer validation, right-audience API tokens.
15. **SAML integration:** AuthnContext and SP session bindings if applications use SAML.
16. **Challenge state:** `challengeId` TTL, nonce, max attempts, `consumedAt`, required method/assurance.
17. **Challenge binding:** subject, client, session, action, resource, tenant, transaction version/digest.
18. **Transaction confirmation:** display and verify amount/payee/classification when policy requires; never mistake WebAuthn for payload signing.
19. **Re-evaluation:** current risk/role/SoD/resource checked post-proof and right before commit.
20. **No unauthorized effects:** deny/challenge never writes payments, exports files, or queues impactful jobs.
21. **Concurrency/idempotency:** handles two tabs, double submits, post-commit timeouts, and replays.
22. **JIT/approval:** independent human approval separate from MFA; role activation has TTL and scope.
23. **Workload identity:** dedicated trust/attestation for app-only/batch/CI/CD; never force human step-up on bots.
24. **Session management:** clear logout, token refresh, session binding, and short-lived proof designs.
25. **PDP/PIP outages:** explicit INDETERMINATE and fail-safe for critical ops; bounded caches with risk acceptance.
26. **Monitoring:** risk signal lag, challenge failures, factor downgrades, abuse patterns, and policy drift.
27. **Privacy:** never log OTPs, session cookies, raw tokens, passkey secrets, or excess PII.
28. **Structured auditing:** request/correlation, subject, action, resource, policy/version, reasonCode, assurance proofRef, final outcome.
29. **Security testing:** positive + negative probes across APIs, async workers, exports, JIT, and SSO/IdP paths.
30. **Threat model:** phishing, push fatigue, challenge replay, transaction swap, factor recovery, header spoofing, SSRF/token leaks where applicable.
31. **False positive review:** assess impact on VPN/remote users, accessibility, and helpdesk pathways.
32. **Canary/shadow rollout:** inspect risk outcomes, catch unexpected hard-denies, ensure no fail-open.
33. **Recovery governance:** identity proofing/approval/audit for factor resets; no self-service privileged downgrades.
34. **Revocation verification:** permissions after Mover/Leaver or JIT expiry must DENY at required PEPs.
35. **Incident readiness:** playbooks for compromised authenticators/devices, leaked tokens, IdP outages, and account takeovers.
36. **Evidence coverage:** report `PARTIAL/UNVERIFIED` lacking critical target evidence; never claim `VERIFIED`.
37. **Change governance:** edits to thresholds, signal versions, required ACR, or evaluation order undergo review/testing.
38. **Ultimate yardstick:** entitled users complete permitted actions per policy, while unauthorized users/transactions are genuinely blocked.

**Completion criteria:** a solid Step-up decision yields an **appropriate verification experience** and a **final authorization decision grounded in accurate current identity, permissions, and data**, not merely popping up an MFA screen.


## 37. Self-check questions

**Question 1. What is a step-up decision, and how does it differ from authorization?**

**Answer:** Step-up decides **whether to strengthen or refresh authentication proof** for an action based on risk/context. Authorization decides **whether the user/client holds permission** for the action on the resource. Successful MFA never grants roles.

**Question 2. When should policy return DENY rather than STEP_UP_REQUIRED?**

**Answer:** When hard-denies apply—Leaver, Suspended, missing entitlement, cross-tenant, SoD self-approval, or barred compromised devices. Step-up fits when the user **already holds permission** yet lacks sufficient assurance/freshness and a challenge can satisfy the requirement.

**Question 3. Why does a newly issued access token not necessarily prove the user just completed MFA?**

**Answer:** Tokens can be **refreshed** from a refresh token without a fresh authentication event. Verify trustworthy **`auth_time`/assurance evidence** per IdP/AS contract rather than substituting access token `iat`.

**Question 4. What do `acr`, `amr`, and `auth_time` represent?**

**Answer:** `acr` indicates the issuer-announced authentication context class; `amr` describes methods used; `auth_time` is when the user authenticated per protocol. Values must be **cryptographically verified and mapped per issuer**, never assuming `amr=mfa` means phishing-resistant.

**Question 5. Why avoid comparing `acr` strings from IdP A directly against IdP B?**

**Answer:** Two IdPs can use distinct vocabularies and assurance semantics. Identity owners need **approved, tested mappings**, not string comparisons or guessed numeric ordering.

**Question 6. Does WebAuthn automatically guarantee the user confirmed the exact payment amount?**

**Answer:** No. WebAuthn provides authentication/proof to the RP per protocol. Confirming **amount, beneficiary, and transaction version** requires dedicated UX and challenge/confirmation bindings.

**Question 7. Why must hard-denies evaluate before challenges?**

**Answer:** Prompting MFA to unentitled users creates unnecessary friction and risks post-MFA logic accidentally granting permissions. Hard-denies must never use step-up as a bypass.

**Question 8. An ACTIVE user has `payment.approve` and uses a passkey—why could they still get DENY?**

**Answer:** The payment may belong to another tenant, be canceled, exceed limits, have been created by that user, or the device may be hard-blocked. High assurance **never replaces business rules, RBAC/ABAC, or SoD**.

**Question 9. During a risk service outage, can we ALLOW by default to avoid disruption?**

**Answer:** Not for sensitive actions mandating risk checks. Use **INDETERMINATE/fail-safe**, or risk-owner-approved bounded fallbacks for specific cases, with logging and monitoring.

**Question 10. Why can repeated step-ups in a day lower security?**

**Answer:** Constant challenges cause fatigue, encouraging habitual push approvals or demands for weak fallbacks. Policies must specify **when current assurance remains sufficient**, avoiding pointless friction.

**Question 11. What should a `challengeId` bind to?**

**Answer:** Verified subject, client, session, action, resource/tenant, transaction version or digest, required assurance, TTL, `consumedAt`, and policy/risk context. These bindings stop replay, account switching, and transaction swapping.

**Question 12. Why re-evaluate policy after completing MFA?**

**Answer:** During the challenge, the user may undergo Mover/Leaver, risk/device posture may shift, or the transaction may be modified. Final authorization must check **current rights, SoD, resource state, risk, and proof** right before commit.

**Question 13. An employee transitioned to Approver and completed step-up. Can they approve a payment created while they were Creator?**

**Answer:** No, if policy forbids self-approval. Transaction-level SoD inspects **historical `createdBy`/`lastMaterialEditor`** on the payment, which is never erased by new roles or fresh MFA.

**Question 14. Is SCIM `active=false` enough to state old app sessions are unusable?**

**Answer:** No. JWTs/SSO sessions/PATs/local ACLs have separate lifecycles. Require **effective access verification** at Resource Servers and required targets, not SCIM ACKs alone.

**Question 15. Should batch job client credentials redirect to WebAuthn for step-up?**

**Answer:** Not like an interactive human. Workloads use **managed/federated identities, mTLS, short-lived credentials, tight trust, and least privilege**. If human approval is needed, approvers step up through a separate workflow.

**Question 16. Can a very low risk score waive a policy mandating phishing-resistant MFA for admin grants?**

**Answer:** No. **Action sensitivity and mandatory assurance** are policy conditions independent of risk scores. Scores support decisions and must never override mandatory requirements.

**Question 17. When a user changes the beneficiary post-step-up yet pre-commit, what should the system do?**

**Answer:** Check **transaction snapshot/version/digest**; upon material changes, reject the old proof and mandate fresh confirmation per policy. Apply locking/idempotency before writing.

**Question 18. An API returns 503 on a negative step-up test. Does that count as a successful DENY?**

**Answer:** No. 503 indicates an availability error; verify via positive controls and evidence of policy/PEP DENY with zero side effects while the API is healthy. Mark **UNVERIFIED**.

**Question 19. Why does a successful MFA step not prove the payment operation completed?**

**Answer:** Authentication events are separate from **authorization decisions and business commits**. Payments can still be DENIED by SoD, lost rights, wrong tenant, or rolled back. Audits must record proof/result/transaction separately.

**Question 20. What needs checking when an employee loses a security key/passkey?**

**Answer:** Ensure **identity proofing/recovery, factor enrollment, device/session revocation, helpdesk approval, and auditing** are strong enough, especially for privileged accounts; avoid weak SMS/password downgrades.

**Question 21. A JIT role was granted for 20 minutes and the user completed step-up. Once expired, is everything safe?**

**Answer:** Verify **remaining roles/credentials/sessions/tokens at targets** and run negative probes at required PEPs. An expired UI flag alone does not prove actual access is denied.

**Question 22. Why avoid trusting `X-Device-Compliant=true` from clients?**

**Answer:** Headers can be spoofed. Device posture must come from **trusted attestation/MDM/EDR sources** with issuer, freshness, and policy mapping metadata.

**Question 23. When is independent approval required alongside step-up?**

**Answer:** When business/SoD/risk policy requires a decision by **another authorized person**, such as admin grants, large payments, or production rule edits. Stronger auth never replaces approval.

**Question 24. Can a valid step-up challenge for tenant VN be used for tenant SG?**

**Answer:** No, when challenges bind to tenant/resource and the user lacks tenant SG rights. Final PEPs must enforce **tenant/resource authorization** independently of assurance.

**Question 25. Which KPIs distinguish a genuinely working step-up system from one merely popping up lots of MFA?**

**Answer:** Beyond challenge rates/completion, measure **final unauthorized actions, no-side-effect compliance, false step-ups, assurance compliance, risk signal freshness, JML residual access, verified revocation latency, and required-target coverage**.

## 38. Standards references and verifying against real systems

The following references serve as **starting points to check against your active platform**, not claims that every product supports all features natively:

| Topic | Documents/ecosystems to consult | What to verify |
|---|---|---|
| **Digital identity assurance** | NIST SP 800-63 series (especially current Authentication and AAL guidance). | Assurance, reauthentication, authenticator lifecycles, and recovery. |
| **OIDC authentication context** | OpenID Connect Core. | `acr`, `amr`, `auth_time`, `max_age`, `prompt`, issuer/client response verification. |
| **OAuth step-up challenge** | RFC 9470 (OAuth 2.0 Step Up Authentication Challenge). | Resource Server challenge semantics, required auth context/age, AS/client support. |
| **OAuth access tokens** | RFC 6749, RFC 6750, and OAuth Security BCP updates. | AS/RS token types, issuers, audiences, grants, expired/revoked access. |
| **PKCE** | RFC 7636. | Authorization code flow, state/redirect protections, public clients. |
| **JWT security** | RFC 7519, RFC 8725, and JWT access token profile RFC 9068 where applicable. | Signatures, allowed algorithms, issuer/audience/time, token types. |
| **WebAuthn/FIDO** | W3C Web Authentication specification and FIDO Alliance guidance. | RP ID/origin binding, UV/UP, attestation policies, phishing resistance, registration/recovery. |
| **SCIM** | RFC 7643, RFC 7644. | User/group provisioning, target readback; never treat SCIM as global token revocation. |
| **ABAC policy** | NIST SP 800-162 and policy engine documentation. | Trusted attributes, PIP/PDP/PEP, action/resource attributes, and current state. |
| **Access control, audit, and response** | Relevant NIST SP 800-53 controls and organizational governance policies. | Risk ownership, SoD, audit evidence, change approvals, exceptions. |
| **Privileged access** | Vendor IAM/PAM/JIT docs and internal procedures. | Privileged session assurance, activation TTL, approvals, and verified revocation. |

### Essential vendor verification checks

- Whether the IdP supports **phishing-resistant step-up**, `auth_time`, ACR mapping, and reauthentication policies for the specific client.
- Which **assurance evidence in access tokens or token exchange/step-up proofs** the Resource Server can inspect per contract.
- Whether browser/native/legacy clients follow **Authorization Code + PKCE**, redirects/state/nonce, and secure token storage.
- Whether step-up challenges bind to **specific operations/resources/transaction versions** or only re-authenticate the whole session.
- What trusted sources and TTLs back device/risk signals, and how policy handles unknowns.
- Whether JML events from HRIS/IGA/IdP/SCIM to APIs have SLAs and **effective DENY evidence**.
- Whether async workers, batch exports, local PATs, and legacy apps bypass PEPs or challenges.
- Whether **factor recovery/locked-out user** flows align with risk without introducing downgrades.

Never assume any **risk tier, AAL, TTL, `max_age`, transaction digest, or status code** applies universally to every app. Examples here are for study; real deployments require alignment across **policy owners, resource owners, IdP/AS/RS contracts, and actual test results**.

---

**Key takeaway:** **A step-up decision is a gate escalating authentication assurance for an eligible action—never a tool to create permissions or override hard-denies.** Sound designs evaluate **authentication validity → current authorization/JML/SoD → risk signals and assurance/freshness**, returning **ALLOW, STEP_UP_REQUIRED, DENY, REQUIRE_APPROVAL, or INDETERMINATE** per policy. Even after users complete WebAuthn/MFA, APIs must **verify proofs, bind the exact user/client/session/transaction, re-evaluate entitlements/resources/risk, and block unauthorized side effects**. Combine **IdP/SSO/OIDC, SCIM, RBAC/ABAC, PAM/JIT, service identities, auditing, and verified deprovisioning** so entitled users work smoothly while **Mover/Leaver residual access and prohibited actions are genuinely denied at the PEP**.
