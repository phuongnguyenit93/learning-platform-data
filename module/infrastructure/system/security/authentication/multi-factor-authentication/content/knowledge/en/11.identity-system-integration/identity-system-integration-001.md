# Placing MFA at the Identity Provider or at the Application

When an organization has multiple applications, the design question is often not merely **“should multi-factor authentication (MFA) be enabled?”**, but also **“where is MFA verified, who decides when it is required, and how does the application receive the result?”**.

There are three main deployment approaches:

- **Centralized MFA at the Identity Provider (IdP):** users prove their factors to a shared login system; applications trust the authentication result issued by the IdP.
- **MFA at the application (Relying Party – RP):** the application manages or invokes its own MFA verifier, such as requiring a security key before approving a transaction.
- **Hybrid:** the IdP protects the initial sign-in, while the application requires additional authentication (*step-up*) at the IdP or verifies a separate factor/transaction when risk increases.

There is no single best choice for every system. MFA at the IdP helps enforce consistent policies across multiple applications and reduces how often users must register devices; MFA at the application stays close to business actions but tends to fragment policies, credential data, and recovery workflows. A hybrid model can work well when designed intentionally—**prompting for MFA twice does not automatically make a system more secure**.

This lesson belongs to the **Identity System Integration** chapter of the **multi-factor authentication** security module. The content covers general system security knowledge, independent of any programming language or commercial product.

## 1. Defining Roles Clearly

| Role | Primary Responsibility | Example |
| --- | --- | --- |
| **User and authenticator** | Provides authentication evidence: password, key-holding device, OTP code, or an appropriate method. | A user with a passkey on a phone. |
| **Identity Provider (IdP)** | Verifies identity, manages the shared login session, can enforce MFA, and issues authentication results. | The organization's SSO login service. |
| **MFA verifier** | Checks evidence from the authenticator and enforces technical rules such as replay protection, TTL, and attempt limits. | A WebAuthn or TOTP verifier. |
| **Relying Party (RP)** | Application that consumes the IdP result to establish a session while protecting resources and enforcing authorization. | HR portal, finance application. |
| **Resource server/API** | Checks tokens and access permissions when serving data or executing operations. | Report export API. |
| **Policy engine** | Determines the required factor/authentication level based on user, resource, action, and risk. | Requiring a phishing-resistant method for administrators. |

**Where MFA is placed** is where **authentication factors are decided and verified**, not where a “Confirm” button is rendered. An application might display an MFA waiting screen while the actual evidence is verified by the IdP. Conversely, an application using SSO can still require a passkey on its own for a specific action.

### Distinguishing authentication from authorization

- **Authentication:** verifies who is requesting access and at what assurance level.
- **Authorization:** determines whether that person has permission to view data, grant roles, or approve a transaction.

Regardless of where MFA is placed, **the RP and API must still check access permissions**. A successful MFA verification does not automatically grant administrative privileges.

## 2. Three Common MFA Architectures

```mermaid
flowchart TB
    subgraph CENTRAL["A. Centralized MFA at the IdP"]
      U1["User"] --> I1["IdP + MFA verifier"]
      I1 --> A1["Application A"]
      I1 --> B1["Application B"]
    end
    subgraph LOCAL["B. MFA at the application"]
      U2["User"] --> I2["IdP or baseline login"]
      I2 --> A2["Application A + local MFA"]
      I2 --> B2["Application B + local MFA"]
    end
    subgraph HYBRID["C. Hybrid"]
      U3["User"] --> I3["IdP + baseline MFA"]
      I3 --> A3["Standard application"]
      I3 --> B3["Sensitive application"]
      B3 --> S3["Step-up at IdP<br/>or transaction verification at RP"]
    end
```

| Criterion | MFA at the IdP | MFA at the application | Hybrid |
| --- | --- | --- | --- |
| **Policy scope** | Centralized across multiple federated applications. | Specific to each application. | Shared baseline plus specialized policies. |
| **Authenticator enrollment** | Can use a single shared credential list. | May require separate enrollment. | Must distinguish IdP credentials from RP credentials. |
| **SSO experience** | Usually smoother, with fewer duplicate prompts. | May prompt again even after SSO. | Baseline MFA is reused; stronger checks apply when needed. |
| **Transaction content awareness** | Typically only knows authentication context, unless specifically integrated. | Can know the exact business operation and data. | RP decides based on action; IdP can perform step-up. |
| **Auditing and operations** | Provides a central point for monitoring. | Logs and policies are distributed. | Requires correlating events across both sides. |
| **Incident blast radius** | IdP outage or compromise can affect many applications. | An RP's MFA failure may have a narrower scope. | Depends on how layers integrate and fallback paths. |
| **Primary risks** | RP trusts wrong assurance level, stale SSO, or IdP compromise. | Bypass at the application, weak recovery, inconsistent policies. | Downgrade or confusion of responsibility between IdP and RP. |

**Do not choose an architecture based solely on how many times the user has to tap their phone.** You must evaluate the impact of account takeover, ability to verify the authentication level, availability, and recovery workflows.

## 3. How Does Centralized MFA at the IdP Work?

An application using **OpenID Connect (OIDC)** or **SAML 2.0** can redirect users to the IdP to sign in. The IdP verifies the password, passkey, or other factors according to policy and then issues a federated identity result to the RP.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant RP as Application (RP)
    participant I as Identity Provider
    participant V as MFA Verifier
    U->>C: Open application
    C->>RP: Request access
    RP-->>C: Initiate federated login
    C->>I: RP authentication request
    I->>V: Enforce MFA policy
    V->>U: Request authenticator evidence
    U->>V: Complete valid evidence
    V-->>I: Result for the exact transaction
    I-->>C: Protocol federation response
    C->>RP: Return response to application
    RP->>RP: Verify result, assurance, and permissions
    RP-->>C: Create application session if policy is met
```

The diagram illustrates **roles**, not every exact network message. In OIDC, the application typically uses an authorization code and exchanges tokens via the appropriate endpoint; in WebAuthn, interaction with the authenticator occurs via the client and verifier.

### Advantages

1. **Consistent policy:** MFA can be required across the entire SSO application suite or for high-risk clients/groups.
2. **Centralized lifecycle management:** add, replace, revoke authenticators, and trigger security alerts in one place.
3. **Reduced duplication of seeds/keys and verification logic:** RPs do not need to store TOTP seeds or build their own WebAuthn verifiers.
4. **Aggregated monitoring:** detect credential stuffing, MFA fatigue, or anomalous account recovery across multiple applications.
5. **Convenient experience:** users can reuse an authentication event that is still sufficiently fresh and strong across SSO according to policy.

### Limitations

- The IdP may **not know the details of in-application actions**: is the user viewing the home page or changing a bank beneficiary?
- An RP may **receive SSO from an old IdP session**. A newly issued token does not mean the user just completed MFA.
- **An IdP outage, flawed account recovery, or IdP admin compromise** can affect many RPs.
- An application with secondary sign-in paths or APIs outside the IdP can **bypass centralized policy**.

**Principle:** placing MFA at the IdP does not mean offloading all security responsibility to the IdP. The RP must verify the federated identity result, authentication level, freshness, and session permissions **before granting access to resources**.

## 4. How Does MFA at the Application Work?

An application can verify a second factor **after the user has signed in through the IdP** or when the application operates an independent identity system.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant I as IdP
    participant RP as Sensitive application
    participant V as RP's MFA Verifier
    U->>C: Open application
    C->>I: Complete baseline SSO
    I-->>C: Baseline authentication result
    C->>RP: Verified callback
    RP->>RP: Baseline session exists, sensitive permissions not yet granted
    U->>RP: Request sensitive operation
    RP->>V: Generate challenge bound to account, session, and purpose
    V->>U: Request passkey/OTP/approval per policy
    U->>V: Authenticator evidence
    V-->>RP: Dedicated verification result for transaction
    RP->>RP: Check permissions, state, and freshness
    RP-->>C: Allow only the approved operation
```

### When is it useful?

- The application processes **sensitive transactions** and needs awareness of the exact content being confirmed.
- The IdP does not support the authentication level, freshness, or **specific method** required by the application.
- The application has dedicated compliance requirements or users outside the scope of the enterprise IdP.
- Specific privileged access paths need to be separated from the baseline SSO session.

### Costs to account for

- The application must manage **enrollment, revocation, backup keys, recovery, and auditing** for its own credentials.
- Users may need to set up multiple authenticators or respond to MFA across different places, increasing support demand and accidental approvals.
- Each local verifier needs **replay protection, rate limiting, challenge TTL, state checks, and atomic updates**.
- If multiple applications build separate implementations, one application can become the **weakest link**.
- An MFA step at the RP **does not fix** issuer/audience validation bugs, account linking flaws, or insecure baseline authentication at the IdP.

**Note:** RP-local MFA must still be bound to the **exact account verified by federation**. Never allow the client to arbitrarily specify a different account when enrolling or completing a factor.

## 5. Hybrid Model: Shared Sign-In and Action-Based Step-Up

The hybrid model can be structured in two different ways:

- **Step-up at the IdP:** the RP asks the IdP for a **fresher or stronger** authentication result; the IdP manages authenticators and performs MFA.
- **Step-up at the RP:** the RP retains the initial SSO result but verifies an additional local authenticator before a specific action.

Both require **a final decision point at the RP**: allowing the action only when both the evidence and access permissions genuinely satisfy policy.

### Example

Application A is an employee portal; Application B is a finance system. Both use the same IdP.

1. The user authenticates at the IdP to access A; the IdP session remains active.
2. The user opens B, and the IdP completes SSO **without requiring a new MFA prompt**.
3. B allows viewing low-sensitivity data if policy permits.
4. When the user requests to **change a beneficiary**, B checks the level and timestamp of the most recent authentication.
5. If requirements are not met, B requests a **fresh FIDO2/WebAuthn verification at the IdP** or a **dedicated transaction approval** at the RP.
6. After verification, B checks permissions, binds the result to that exact transaction, and applies the change only when all conditions pass.

### Do not equate two verification steps with higher assurance

Signing in at the IdP and then entering a TOTP code at the RP **does not automatically prove higher assurance** if both steps rely on the same non-independent factor, or if the RP merely trusts a code without securely managing credentials and transactions.

Similarly, asking the user to approve two push notifications can cause **MFA fatigue** rather than better protection. You must define the **additional security property** of each step: freshness, phishing resistance, device-bound keys, or approval of specific transaction details.

## 6. Trust Boundaries: What Must the RP Verify from the IdP?

An RP cannot rely on an “MFA enabled” flag in a user profile. What matters is the **actual method used for the authentication event associated with the current session**, along with its timestamp and assurance level.

### For OIDC

| Data / Mechanism | Meaning | What the RP Must Pay Attention To |
| --- | --- | --- |
| `iss` and `sub` | Issuer and user identifier within the issuer's scope. | Use the `(iss, sub)` pair to bind accounts, not just matching email addresses. |
| `aud` | Intended audience for the ID token. | Reject tokens issued for another RP. |
| `exp` / `iat` | Token expiration and issuance time. | `iat` is not the time MFA was performed. |
| `auth_time` | Time when the user was authenticated. | Used to check **freshness** when required. |
| `acr` | Authentication context class achieved. | Its meaning must be agreed upon by IdP–RP under a trust contract. |
| `amr` | Authentication methods reported by the IdP. | A generic value like `"mfa"` does not prove WebAuthn or phishing resistance. |
| `max_age` | Maximum allowable age of the authentication event. | When used, the RP must receive and validate `auth_time` per the specification. |
| `acr_values` | Authentication context classes the RP requests the IdP to apply. | Sending this parameter **does not prove** the IdP actually satisfied that class. |

Beyond authentication context, the RP must **fully validate the ID token**: signature, allowed algorithms, trusted key/issuer source, audience, expiration, `nonce` per flow, and binding the authorization response to the initiated session using `state`/PKCE and redirect URI per the deployment profile.

**Do not treat `amr=mfa` as default proof that a session achieved phishing resistance.** If the application requires that level, there must be an explicit contract with the IdP regarding `acr`/policy, and the RP must verify the corresponding result.

### For SAML 2.0

A SAML application (Service Provider – SP) may receive:

- `AuthnStatement` / `AuthnInstant` indicating the authentication context and timestamp.
- `AuthnContextClassRef` describing the authentication class asserted by the IdP.
- `RequestedAuthnContext` to request an appropriate level.
- `ForceAuthn` to request reauthentication when needed.

The SP must verify that the assertion is signed, along with issuer, audience, recipient, destination, time conditions, `InResponseTo` where applicable, and other protocol requirements. **`ForceAuthn` does not inherently mean strong MFA**, and `AuthnContext` mappings must be explicitly agreed upon.

### Problems at the integration seam

An IdP may verify MFA properly, yet the RP can still grant access improperly if it:

- Fails to request or verify `auth_time` when fresh authentication is required.
- Accepts an `acr` that does not meet the required level.
- Treats **enrolled** MFA as **used** MFA for the session.
- Confuses an ID token with an access token or accepts a token with the wrong audience.
- Relies on a client-modifiable `mfa_passed` header or cookie.
- Links the wrong account by matching only on email or skipping issuer checks.

That is why **RP-side verification** is a mandatory layer in a centralized MFA architecture.

## 7. Who Decides Policy and When to Re-Prompt?

There are two types of decisions:

1. **Global identity policy:** the IdP requires MFA at sign-in, for admin groups, new devices, or anomalous login signals.
2. **Resource/business policy:** the RP knows that operations such as **data export, role assignment, or changing bank accounts** require high assurance and recent reauthentication.

In practice, the RP understands **actions and data** better than the IdP. The IdP typically understands **enrolled authenticators, authentication history, and identity risk** better than the RP. An effective architecture assigns responsibilities to each side based on its strengths.

### Example decision matrix

| Scenario | Preferred MFA Enforcement Point | Non-Negotiable Responsibility |
| --- | --- | --- |
| Normal login across multiple SSO apps | **IdP** | RP verifies token/assertion and permissions. |
| Enforcing WebAuthn for all admins | **IdP**, combined with RP policy | RP rejects sessions that do not meet required assurance. |
| Reauthentication before entering a high-risk app | **IdP step-up** if supported | RP requests and verifies the fresh timestamp/level. |
| Approving specific transaction content | **RP** orchestrates content; may use IdP or local verifier | Approved data must be cryptographically/logically bound to the real transaction. |
| Application not integrated with IdP | **Dedicated verifier at RP** or re-integrate | Must include full enrollment/recovery/rate limit/session security. |
| IdP outage in a sensitive environment | Per **approved contingency plan** | Never disable MFA or issue sessions solely because the IdP is down. |

### The reauthentication problem

If an IdP session was created at 08:00 and the user opens Application B at 11:00, the IdP issuing a **new token at 11:00 does not change `auth_time` to 11:00** unless a new authentication event occurs.

For an operation requiring authentication within the last 10 minutes (**illustrative threshold only**), B must ask the IdP to reauthenticate and **verify the resulting `auth_time`**. In OIDC, `max_age` can be used; `max_age=0` actively requests reauthentication. If a stronger method is required, the authentication context must also be verified, not just freshness.

## 8. IdP Session, Application Session, and Tokens Are Three Separate Scopes

```mermaid
flowchart TB
    U["User"] --> IDP["IdP session<br/>shared sign-in"]
    IDP --> RA["Application A<br/>RP session A"]
    IDP --> RB["Application B<br/>RP session B"]
    RB --> API["API / Resource Server<br/>checks token and permissions"]
    RB -. "Needs step-up<br/>or fresh auth" .-> IDP
```

A user can simultaneously hold an **IdP session, Session A, and Session B**, each with an independent lifetime.

- Logging out of A **does not automatically** log out of the IdP or B.
- Logging out of the IdP **does not guarantee** already-issued sessions A/B vanish immediately; federated logout/revocation mechanisms are needed.
- A fresh ID token does not prove fresh MFA.
- Access tokens / API tokens must be checked for the proper audience/scope/permissions and lifecycle; never use an ID token in place of an access token.
- Refresh tokens can renew tokens **without requiring the user to repeat MFA**.
- When B steps up authentication, B must manage session fixation, freshness, and when the result is no longer sufficient for sensitive operations.

**MFA at the IdP does not automatically protect a session cookie or token stolen after authentication.** The RP and API still need session security, TLS, authorization, revocation, timeouts, and reauthentication for sensitive actions.

## 9. How to Choose an Architecture Based on the Threat Model?

| Threat | MFA at the IdP | MFA at the RP | General Rule |
| --- | --- | --- | --- |
| **Password/OTP phishing** | Can be centrally protected with WebAuthn/FIDO2. | Can protect individual apps with WebAuthn. | Distinguish true phishing-resistant methods from standard TOTP/push. |
| **IdP or IdP recovery compromise** | Impact can spread to many RPs. | An independent RP layer **may** reduce some attack paths if non-bypassable. | Protect IdP/admin/recovery and verify RP policies. |
| **RP MFA bypass bug** | RP might accept a session/token lacking assurance. | RP might skip the local MFA check. | Test every session-creation path and resource decision point. |
| **Post-MFA session hijacking** | MFA at the IdP does not automatically revoke RP sessions. | MFA at the RP also does not protect sessions post-step-up. | Session security, reauth, token lifecycle, and risk detection. |
| **Lost authenticator** | Centralized recovery; one mistake can impact many apps. | Each RP may have separate, inconsistent recovery. | Recovery must match assurance level, with audit logs and alerts. |
| **Application misunderstands assurance** | Can over-trust SSO. | Knows local results directly but still needs proper baseline auth. | Accurate IdP–RP mapping; fail closed when required evidence is missing. |
| **Transaction-related attacks** | IdP usually lacks full business details. | RP can bind evidence to the exact data. | Transaction binding and authorization at the execution point. |
| **IdP outage** | Login/step-up across many RPs may be impacted. | May continue some local flows depending on architecture. | Design for resilience; do not default to weaker fallbacks. |

### Distinguishing two levels of protection

**Phishing-resistant authentication** protects the **authentication flow** via cryptographic binding to the verifier/RP ID (for example, properly implemented WebAuthn). **Transaction authorization** confirms the user approves a **specific action**, such as an amount or recipient. A WebAuthn login at the IdP does not prove the user approved a transaction at the RP. Depending on risk, the RP may require separate transaction approval.

## 10. Enrollment and Recovery: Whose Factors Are They?

When MFA is placed at the **IdP**, credentials are typically enrolled in the IdP system. When MFA is placed at the **RP**, credentials are managed by the RP or a verifier the RP trusts.

| Lifecycle Stage | MFA at the IdP | MFA at the Application |
| --- | --- | --- |
| **Enrollment** | One workflow at the IdP can serve many RPs. | Each RP defines permission to add its own credentials. |
| **Policy configuration** | Groups/accounts/SSO clients via IdP mechanisms. | Application actions/resources. |
| **Device replacement** | Replacing at the IdP can affect login across many apps. | Typically impacts only that specific app. |
| **Revocation** | IdP blocks the credential; remaining RP sessions must be considered. | RP blocks the local credential; IdP session does not automatically change. |
| **Recovery** | One path can restore login access across many RPs. | Multiple support workflows, prone to inconsistency. |
| **Auditing** | Centralized authentication logs. | Per-application action and verification logs. |

### Safety rules

1. **Adding an authenticator is a sensitive operation.** Do not let someone who only knows a leaked password easily enroll a new device.
2. **Recovery must not become a bypass.** If the IdP requires WebAuthn but allows resets via weak email verification, all RPs are exposed.
3. **Credentials must bind to the exact account and purpose**, with a challenge, expiration, proof of possession, replay protection, and active/revoked status.
4. **Device changes require trusted notifications and auditing**, especially for privileged accounts.
5. **If the RP has its own MFA**, it needs an equivalent-strength recovery process; do not let the RP skip MFA just because the IdP authenticated with a weak factor.
6. **Revoking an authenticator does not mean all sessions vanish**; evaluate and revoke suspicious sessions/tokens per policy.

### An easily overlooked detail

If a passkey is used to sign in **to the IdP** via WebAuthn, the RP **does not directly receive a WebAuthn assertion bound to the application's RP ID**. The RP receives a **federated authentication result** from the IdP. This can still be a phishing-resistant architecture when the IdP implements WebAuthn properly and the RP trusts/verifies the result; however, you must never claim that the same signature “was verified by the RP itself for the RP's origin”.

## 11. Common Bypass Paths

A good MFA policy must be enforced across **every path capable of granting access**.

- **Legacy login:** the system still exposes a password login endpoint that bypasses the IdP or new MFA policy.
- **Separate API/mobile path:** the web app requires MFA, but an API issues sessions/tokens from a password or another weak gate.
- **Multi-IdP/multi-tenant SSO:** the RP trusts an unauthorized issuer or maps the subject to the wrong account.
- **Fallback:** when the IdP is unavailable, the app automatically falls back to email OTP or “temporarily skips MFA”.
- **Remembered device:** a trusted-device cookie is used to bypass policy for sensitive resources.
- **Recovery:** helpdesk or device-reset workflows allow attaching a new credential with too few checks.
- **Pre-policy sessions:** the RP keeps old sessions active without enforcing the new MFA requirement at sensitive access points.
- **Exception accounts and service accounts:** exempted from MFA while still accessing privileged resources.
- **Long-lived tokens:** API tokens or refresh tokens continue working after new MFA requirements take effect.

**Mandatory MFA at the IdP does not protect paths that do not go through the IdP.** Conversely, a local MFA screen at the RP does not stop API bypasses if the API does not enforce the same state.

## 12. Illustrative Policy for a Multi-Application Organization

Assume an organization has an employee portal A, a finance system B, and an administration system C.

| Resource / Action | MFA Decision | Where Enforced and Verified |
| --- | --- | --- |
| Sign in to A | MFA per org policy; passkey preferred. | **IdP** authenticates; A verifies result and permissions. |
| View low-sensitivity info page in B | Can use SSO session if still strong/fresh enough. | IdP issues result; B checks `auth_time`/assurance as needed. |
| Approve payment in B | Fresh, strong authentication; may require transaction content approval. | B decides based on operation, requests IdP step-up **and/or** dedicated transaction verification. |
| Access C with admin privileges | Requires verified **phishing-resistant** method. | IdP enforces; C rejects non-compliant results. |
| C adds another administrator | Strong reauthentication and permission check; may require two-person approval. | C decides business rules; IdP/verifier supplies evidence. |
| Any app changing MFA factors | Step-up or sufficiently strong recovery workflow. | Credential-managing entity (IdP/RP) must check permissions, audit, and notify. |

**This is a policy example**, not a default threshold or rule for every organization. Freshness, AAL, method, and session lifetime requirements must be chosen based on actual risk.

### Technology-agnostic decision logic

```text
authorize_sensitive_request(user, rp, action, session):
    policy = resolve_policy(user.roles, rp, action)

    if not session.valid or session.revoked:
        return REQUIRE_AUTHENTICATION

    auth = session.verified_authentication_context

    if auth is missing or auth.subject != user:
        return REQUIRE_AUTHENTICATION

    if auth.issuer_not_trusted or auth.assurance_below(policy.minimum):
        return REQUIRE_STEP_UP_OR_DENY

    if policy.requires_phishing_resistant and not auth.proven_phishing_resistant:
        return REQUIRE_APPROVED_AUTHENTICATOR

    if auth.age_exceeds(policy.maximum_auth_age):
        return REQUIRE_REAUTHENTICATION

    if policy.requires_transaction_approval:
        if not approved_exact_transaction(user, session, action):
            return REQUIRE_TRANSACTION_APPROVAL

    if not authorization_allows(user, rp, action):
        return DENY

    return ALLOW_WITH_AUDIT
```

This is **illustrative pseudocode**, not production code. `verified_authentication_context` must be constructed from **server-side verified** data, never accepted verbatim from the browser; policy changes, credential revocation, and stale tokens must be controlled in operations.

## 13. Six-Question Architecture Selection Process

A design team can make decisions sequentially as follows.

### Question 1: Does the application support reliable SSO integration?

If an IdP supports OIDC/SAML, appropriate MFA management, and communicating assurance information, **centralized MFA** is usually a sensible starting point. If the application does not yet support it, evaluate **re-integrating** it before building a custom verifier.

### Question 2: Does the RP need to know action details for approval?

If it is just sign-in, the IdP usually has enough context. If it involves **fund transfers, granting privileges, or changing beneficiary accounts**, the RP must orchestrate transaction binding; the IdP can be asked for strong authentication, but the RP must verify the business data.

### Question 3: Can the IdP provide proof of authentication level?

For high-assurance policies, the RP needs to know the **method used and authentication timestamp** via verified claims and a federation contract. If the IdP only reports a vague MFA flag, improve the integration, choose an appropriate profile, or add RP-side verification. **Never upgrade assurance by guessing.**

### Question 4: What is the impact if the IdP fails or is compromised?

You need redundancy, monitoring, planned emergency accounts, and protection for IdP administration and recovery. **Never automatically downgrade MFA policy** during an IdP outage. An RP-side verifier only adds value when it is **truly independent and has no bypass path**.

### Question 5: Who operates credentials and recovery?

If multiple applications independently manage the same users, the organization pays the operational cost of provisioning, revocation, auditing, and supporting multiple authenticator lifecycles. For general users, unifying lifecycles at the IdP typically reduces inconsistencies. Sensitive applications may require targeted additional controls.

### Question 6: Have all session- and token-issuing paths been audited?

Before concluding “MFA is secure”, inspect **web, mobile, APIs, legacy logins, old sessions, SSO, recovery, and special accounts**. That conclusion only holds if every path capable of reaching sensitive resources actually enforces the same policy.

```mermaid
flowchart TD
    A["Application needs MFA"] --> B{"Suitable IdP/SSO available?"}
    B -->|Yes| C["Prefer baseline MFA at the IdP"]
    B -->|No| D["Evaluate IdP integration<br/>or dedicated verifier at RP"]
    C --> E{"Does RP have very sensitive actions<br/>or a policy differing from IdP?"}
    E -->|No| F["RP checks assertion + assurance<br/>and authorization"]
    E -->|Yes| G["Require IdP step-up<br/>or verify at RP"]
    G --> H["Bind result to the exact<br/>session/transaction"]
    D --> H
    F --> I["Audit all access paths,<br/>recovery, sessions, and logout"]
    H --> I
```

## 14. Three Case Studies

### Scenario A — IdP has MFA enabled, yet Application B is still compromised

B uses SSO, but still has an API endpoint that accepts single-factor password logins and issues tokens for the same resources.

**Analysis:** MFA at the IdP protected the SSO path, **not the API bypass path**. Responsibility lies with both the integration architecture and B's authorization enforcement point.

**Required actions:** shut down or enforce controls on the separate login path, enforce policy at the API/resource server, revoke exposed tokens, and test all session-issuing mechanisms.

### Scenario B — Both IdP and RP MFA require TOTP

The user signs into A with password + TOTP at the IdP. When opening B, the RP asks for another TOTP code. The product team assumes “two MFAs are twice as strong”.

**Analysis:** if both prompts verify the same type of evidence—or even the same seed—repeating the prompt does not raise assurance or add phishing resistance. Instead, users become conditioned to entering codes repeatedly.

**Required actions:** define the **purpose of the extra layer**. If B needs a fresh authentication, use IdP reauthentication; if it needs phishing resistance, require WebAuthn/FIDO2; if it needs transaction confirmation, bind evidence to the exact business data. Do not deploy two prompts just to “have two layers”.

### Scenario C — Application C requires FIDO2, IdP returns generic MFA

C is an admin console requiring a phishing-resistant method. The IdP authenticates via standard push approval and issues a result generically labeled “MFA succeeded”.

**Analysis:** C **cannot conclude** phishing resistance was met from a generic label. Having “SSO + MFA” does not prove this specific authentication met the required level.

**Required actions:** align policies at the IdP, convey assurance via a trusted mechanism, verify `acr`/`amr` per the integration contract, and **fail closed** if the result is insufficient.

## 15. MFA Integration Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| IdP verifies valid MFA and RP receives proper assertion | RP may create a session if identity, assurance, and permissions all pass. |
| RP receives a fresh token with an old `auth_time` | Do not treat as freshly performed MFA; re-prompt if policy requires freshness. |
| RP requires WebAuthn, but IdP only performs OTP | RP rejects or requests step-up; does not silently lower requirements. |
| RP only receives `amr=mfa`, while policy requires phishing resistance | Do not treat as sufficient without other evidence/contract. |
| ID token has wrong issuer/audience | RP rejects. |
| OIDC callback has invalid `state` or `nonce` | RP rejects and does not create a session. |
| SAML assertion has wrong recipient/audience or is expired | SP rejects. |
| SAML `ForceAuthn` sent, but `AuthnInstant` is not fresh enough | SP does not treat reauthentication as satisfied when policy requires freshness. |
| IdP session exists, but B has no session | B must still run federation and verify the result before creating its own session. |
| User logs out of A, but IdP session remains | SSO may re-authenticate silently; UI/tests must reflect exact logout scope. |
| RP verifies TOTP locally, but for the wrong federated account | Do not complete MFA for a different account. |
| RP verifies push locally, but gateway only reports delivered | Do not treat as authentication evidence. |
| IdP MFA succeeds, but user lacks required role | RP/API denies per authorization. |
| Web app enforces MFA, but API issues tokens with password only | Flagged as a bypass path and must be blocked. |
| RP credential revoked, while session remains alive | Enforce session/revocation policy; do not assume all sessions terminated. |
| User adds new authenticator using only a compromised password | Enrollment/recovery policy must block when assurance is insufficient. |
| IdP experiences an outage | Do not automatically open a weak fallback; follow approved procedures. |
| Old B session accesses a new action requiring step-up | B requests and verifies fresh result before the operation. |
| Transaction approval for amount A reused for amount B | Rejected due to transaction binding. |
| IdP/tenant changes while email stays the same | Do not auto-link accounts when `(iss, sub)` differs. |
| OAuth access token submitted as a login ID token | RP rejects wrong token type usage. |
| IdP logout occurs, while access token is still unexpired | Check lifecycle/revocation at resource server; do not assume tokens auto-invalidate. |
| Two verifiers process the same code/challenge | Only one valid outcome is consumed; no replay/race condition. |
| New MFA policy enabled while old sessions still exist | Sensitive resources re-check assurance/freshness at access time. |
| User lacks a smartphone but has a suitable FIDO2 key/PIN | Policy supports equivalent methods that meet security requirements. |
| Credential recovery grants immediate admin access to B | Blocked if recovery conditions / required assurance level are not satisfied. |

**Run tests only in authorized environments with authorized accounts.** You do not need to attack real users to validate logic conditions and trust boundaries.

## 16. Post-Deployment Operations and Monitoring

### What to monitor?

- Percentage of users enrolled with **policy-compliant** factors at the IdP and RP (if applicable).
- Percentage of RP sessions meeting required assurance/freshness levels.
- Login rejection rate due to non-compliant `acr`, `auth_time`, issuer, or audience.
- Number of step-up requests for sensitive resources and their success rate.
- Frequency of authenticator additions/revocations, recovery requests, and fallback events.
- Login events via legacy/API paths that bypass expected policy.
- Federated logout failure rates and refresh tokens remaining valid after revocation events.
- False lockouts, IdP-induced disruptions, and device replacement support volume.

**IdP–RP auditing must support event correlation**, such as via appropriate correlation/transaction IDs and minimized metadata. Never log passwords, OTPs, TOTP seeds, WebAuthn private keys, cookies, or plaintext access/refresh tokens.

### Practical rollout plan

1. **Inventory applications, IdPs, and sign-in paths:** identify high-risk resources, APIs/legacy auth, permissions, and credential-managing parties.
2. **Align on policy:** choose allowed methods, assurance levels, reauthentication rules, recovery, and split of duties between IdP and RP.
3. **Protocol testing:** ID tokens/assertions, `acr`/`amr`/`auth_time`, account linking, sessions, and cases where the IdP returns a weaker result than requested.
4. **Pilot with real users within approved scope:** test enrollment, device replacement, step-up, lost keys, and accessibility.
5. **Enforce by cohort:** start with high-risk, ready applications/groups; do not leave indefinite exemptions.
6. **Monitor and review:** measure bypasses, recovery usage, lingering sessions, and policy accuracy after role/resource changes.

A single change at the IdP can simultaneously affect many applications. You need **change management, controlled rollback, and communication with operations teams** before tightening policies broadly.

## 17. Decision Checklist

- [ ] Clearly separated **IdP, MFA verifier, RP, API/resource server**, and each party's responsibilities.
- [ ] Compared centralized MFA, RP MFA, and hybrid models based on actual risk.
- [ ] Did not treat **SSO success** as proof the user just completed fresh MFA.
- [ ] RP verifies identity, issuer/audience, signature, and federation protocol requirements.
- [ ] RP verifies authentication level and **`auth_time`** when resources require specific assurance/freshness.
- [ ] `acr`/`amr` have **agreed-upon semantics**; vague `mfa` labels are not trusted.
- [ ] IdP and RP align on user groups, applications, methods, and phishing-resistance requirements.
- [ ] Evaluated **step-up at the IdP** before building a separate RP verifier.
- [ ] If the RP requires transaction approval, evidence binds to the **exact action and data**.
- [ ] Avoided prompting for MFA twice merely to increase prompt count without a clear security goal.
- [ ] Enrollment and recovery at the credential-managing entity are protected commensurate with risk.
- [ ] Authenticators, sessions, and tokens can be revoked within the appropriate scope.
- [ ] Local logout, IdP logout, and federated logout are specified and tested separately.
- [ ] Every access-granting path—web, mobile, API, legacy login, exception accounts—is subject to policy.
- [ ] When the IdP/validator fails, the system does not automatically **fail open** or skip MFA.
- [ ] RP sessions enforce freshness checks, anti-fixation, and independent authorization.
- [ ] Backup options and accessibility support exist for users without smartphones.
- [ ] IdP–RP logs allow correlation for investigation without exposing credentials or tokens.
- [ ] Tested wrong token/issuer, stale sessions, API bypasses, weak recovery, and transaction mismatches.
- [ ] Policies are reviewed whenever permissions, applications, methods, or identity architecture change.

**Conclusion:** **MFA at the IdP is typically well suited for general login protection across SSO applications** because it centralizes policies, credentials, and monitoring. **MFA at the application fits when specialized authentication levels or transaction approvals are needed** that the IdP cannot yet provide. **A hybrid model** can leverage both, provided who requests, who verifies, and who authorizes access are clearly defined. Architectural quality lies not in the number of confirmation screens, but in ensuring **the RP receives reliable results, enforces proper assurance/freshness, leaves no bypass paths, and tightly protects enrollment, recovery, sessions, and transactions**.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OpenID Connect Core 1.0 – ID Tokens, Authentication Context, max_age](https://openid.net/specs/openid-connect-core-1_0.html)
- [OASIS SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)
- [W3C WebAuthn Level 3 – Public Key Authentication](https://www.w3.org/TR/webauthn-3/)
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
