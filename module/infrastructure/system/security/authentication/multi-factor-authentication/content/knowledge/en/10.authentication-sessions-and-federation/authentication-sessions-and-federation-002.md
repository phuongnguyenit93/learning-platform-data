# SSO, Federated Sessions, and Cross-Application Reauthentication

**Single Sign-On (SSO)** allows users to sign in to multiple applications via a shared authentication system, typically an **Identity Provider (IdP)**. After authenticating at the IdP, a user can open a second application without re-entering a password or performing MFA immediately. That is the main benefit of SSO, as well as the source of an important security question:

**How does the second application know whether the prior authentication was strong enough and fresh enough for the current action?**

An active SSO session **does not prove** that the user just completed MFA, nor does it guarantee that all application sessions will end simultaneously when the user logs out. For secure implementation, you must distinguish **IdP sessions**, **individual application sessions**, **federated authentication results**, **authentication time/level**, and **resource authorization**.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter of the **Multi-Factor Authentication (MFA)** module. The content describes general security architecture and policies, independent of programming languages or product vendors.

After this lesson, you will be able to:

- Explain why successful login via SSO does not automatically mean fresh MFA was performed.
- Distinguish between an IdP session, sessions at application A/B, ID tokens, access tokens, and authentication results.
- Describe **reauthentication** and **step-up authentication** requirements when switching applications.
- Understand how to use fields such as `auth_time`, `acr`, `amr`, and `max_age`/`prompt` parameters in OpenID Connect (OIDC).
- Recognize risks when propagating MFA levels incorrectly, out-of-sync logouts, misbinding accounts, or reusing stale sessions.

## 1. SSO Is a Sign-In Experience; Federation Is a Trust Relationship

The following terms are related but not synonymous:

| Term | Meaning | Example |
| --- | --- | --- |
| **SSO** | The experience of accessing multiple applications without repeating all login steps in each app. | Signing in to app A, then opening B without re-entering a password. |
| **Federated identity** | A **Relying Party (RP)** service trusting authentication results issued by a trusted **IdP** per protocol. | App B receives a valid ID token/assertion from the IdP. |
| **IdP session** | Sign-in state at the IdP; can allow the IdP to perform SSO for another application. | The IdP's session cookie in the browser. |
| **RP/application session** | An application's own session created after verifying a login result; has its own lifetime and permissions. | App A's session cookie and App B's session cookie. |
| **Authentication event** | An instance where the user actually proves identity using a specific method at a specific time. | User uses a passkey with UV at 08:00. |
| **Federation assertion** | A protocol-protected result enabling an RP to verify the subject and authentication context. | An OIDC ID token or SAML assertion. |
| **Step-up** | Requiring a higher assurance level or fresher authentication before permitting a specific action. | B requires strong MFA before exporting data. |

**SSO is not itself an MFA factor.** If the IdP only authenticates with a password, reusing the IdP session at app B does not turn that session into multi-factor authentication. Conversely, the IdP can use WebAuthn/FIDO2 or an appropriate MFA method and pass the verified result so RPs can enforce policy.

### Responsibilities of Each Party

- **IdP:** verifies identity, manages factors and the IdP session, enforces authentication policies, and issues protocol-compliant results.
- **RP application:** verifies results from the IdP, establishes its **own session**, enforces authentication-level policies for resources, and performs **authorization**.
- **User/device:** uses registered clients and authenticators to prove identity when prompted.
- **MFA verifier:** verifies OTP, push, passkey, or other method evidence; may be a component of the IdP.

An RP does not necessarily need to know a user's TOTP seed or private key. The RP needs **trustworthy evidence that the authentication policy was satisfied**, rather than duplicating all MFA logic inside every application.

## 2. Each Application Can Have an Independent Session

Consider an organization with two applications, A and B, both using the same IdP.

```mermaid
flowchart TD
    U["User / browser"] --> A["Application A (RP A)"]
    U --> B["Application B (RP B)"]
    U <--> I["Identity Provider (IdP)"]
    I --> M["MFA verifier + policy"]
    I --> IS["IdP session"]
    A --> AS["RP A session"]
    B --> BS["RP B session"]
    I -. "OIDC/SAML assertion<br/>for specific app" .-> A
    I -. "OIDC/SAML assertion<br/>for specific app" .-> B
```

Once the user opens both applications, **three independent sessions** may exist: one at the IdP, one at A, and one at B.

| Session | Who manages it? | Lifetime/revocation | What cannot be inferred |
| --- | --- | --- | --- |
| **IdP session** | IdP | Based on cookies, IdP policy, and user status. | Does not automatically define resource permissions at A/B. |
| **A session** | App A | Based on A's policy and IdP signals if any. | Does not prove B is also signed in. |
| **B session** | App B | Based on B's policy, which may differ from A. | Does not automatically end just because A logged out. |

A user can **log out of A while keeping their IdP session**. If they reopen A, the browser may be authenticated by the IdP via SSO and create **a new session at A** without showing a password screen. This is not necessarily a logout bug; it reflects two different session scopes.

Conversely, **IdP session expiration does not automatically delete all issued A/B sessions**. Applications may continue granting access until their own sessions expire or an appropriate revocation sync mechanism runs.

### Distinguishing Sessions from Tokens

In OIDC/OAuth, the following artifacts commonly exist:

- **ID token:** asserts identity and authentication event details for a **designated client/RP**. The RP must verify the signature and claims per protocol.
- **Access token:** used to call a **resource server/API** with the right audience/scope; **not a certificate that MFA was just performed**, unless there is a trusted, dedicated contract/standard for authentication context.
- **Refresh token:** allows obtaining new tokens under the granted conditions. Exchanging a refresh token **is not itself a new user authentication event**.
- **Session cookie:** mechanism for storing/identifying an IdP or RP session. A's cookie should not be used as B's session cookie.

**Token issuance time (`iat`) differs from user authentication time (`auth_time`).** An ID token freshly issued from an old SSO session does not prove the user just completed MFA.

## 3. SSO Flow: Accessing A First, Opening B Later

Conceptual example with OIDC Authorization Code Flow:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant A as App A
    participant B as App B
    participant I as IdP
    U->>C: Open App A
    C->>A: No A session
    A-->>C: Redirect to IdP with state/nonce request
    C->>I: A's authorization request
    I->>U: Sign-in / MFA per policy
    U->>I: Complete authentication evidence
    I->>I: Create IdP session, record authentication event
    I-->>C: Callback with authorization code for A
    C->>A: Callback to A
    A->>I: Exchange code at token endpoint
    I-->>A: OIDC result intended for A
    A->>A: Verify token; create A session
    U->>C: Open App B
    C->>B: No B session
    B-->>C: Redirect to IdP with B's request
    C->>I: B's authorization request
    I->>I: Check existing IdP session and policy
    I-->>C: May complete SSO without new MFA
    C->>B: Callback specific to B
    B->>I: Exchange B's code
    I-->>B: OIDC result intended for B
    B->>B: Verify token and auth level; create B session
```

**Note:** This diagram is simplified. In actual OIDC, the client must comply with requirements for redirect URIs, `state`, `nonce`, PKCE per client type and security profile, token endpoint authentication where applicable, and ID token validation. An authorization code for A **must not** be exchanged or used for B outside protocol bindings.

### What Actually Happens When B Uses SSO?

When B redirects the user to the IdP, the IdP may see that **the IdP session is still active** and complete the request without prompting the user again. B may receive a **newly issued** ID token, yet the actual authentication event might have been **the MFA used at A hours earlier**.

That may be valid for a low-risk app. However, if B is an admin system or handles sensitive transactions, B **must check the required authentication level and freshness**; "SSO succeeded" must never be automatically equated with "MFA just completed."

## 4. Timeline: A New Session Is Not a New Authentication

Suppose an example policy:

- 08:00: user authenticates at the IdP using a passkey with user verification.
- 08:05: App A creates its own session.
- 10:30: user opens B; IdP completes SSO from the old session.
- 11:00: user wants to change payout details in B; B's policy requires phishing-resistant authentication **within the last 10 minutes**.

| Time | Event | Actual authentication freshness |
| --- | --- | --- |
| **08:00** | Authenticated at IdP with passkey, MFA met. | `auth_time≈08:00`. |
| **08:05** | A issues application session cookie. | Creates no new authentication event if only issuing a session. |
| **10:30** | B receives SSO result, creates B session. | May still have `auth_time≈08:00`, even though B's token has `iat≈10:30`. |
| **11:00** | B requests payout change. | Authentication at 08:00 **is not fresh enough** under the 10-minute policy. |
| **11:01** | B requests appropriate reauthentication at IdP. | After verification, may have `auth_time≈11:01`. |
| **11:02** | B completes permission and transaction checks. | Can execute action if other conditions are also met. |

**10 minutes is purely an illustrative rule for App B**, not a universal requirement for all services or standards. In practice, thresholds must be built on risk, action sensitivity, and organizational policy.

### A Core Check

For a policy requiring authentication within `Δ` seconds:

\[
\text{fresh} =
(\text{now}_{RP}-\text{auth\_time}) \leq \Delta
\]

The RP must consider **the trustworthiness of the `auth_time` source, clock skew, claim presence, and session context**. If it is unknown exactly when the user authenticated, **never substitute `iat`** to "refresh" the result.

## 5. Distinguishing Reauthentication and Step-Up

These two requirements can appear together, but they are not synonymous:

| Requirement | Question to answer | Example |
| --- | --- | --- |
| **Reauthentication** | Has the user **just re-proved their identity** using an allowed method? | Requiring a new authentication before changing a password. |
| **Step-up** | Does the current authentication meet the **higher assurance level** required by the resource? | Moving from a password-only session to WebAuthn with UV. |
| **Fresh step-up** | Is the new authentication **both strong enough and close enough in time to the operation**? | Using a FIDO2 key right before granting admin privileges. |

**Not every reauthentication increases assurance level.** If a user reauthenticates only with a password, an app requiring phishing-resistant MFA must still deny access.

**Not every step-up requires re-entering a password.** A passkey or multi-factor authenticator can satisfy policy without returning to a traditional password screen.

### When Should Re-Verification Be Required?

Typically justified scenarios:

- Opening an **App B with a higher risk level** than App A.
- Changing password, recovery email/phone number, adding or removing authenticators.
- Transferring money, changing beneficiary info, exporting sensitive data.
- Granting/administering privileges or accessing critical environments.
- A session showing signs of compromise, a new device, or elevated risk.
- An SSO result lacking strong/fresh enough evidence per the application's policy.

Time limits and permitted methods must be defined **per resource/action group**, not based solely on whether an IdP cookie exists.

## 6. OpenID Connect: Requesting and Verifying Freshness

OIDC has standard mechanisms for an **RP to request a fresher authentication** and **read authentication results**. However, RP requests have no effect unless the IdP enforces them properly and the RP verifies the claims.

### 6.1. `max_age` and `auth_time`

Per OIDC Core:

- `max_age` in the authorization request indicates the **maximum age** of an authentication accepted by the RP, in seconds.
- `max_age=0` requests **active reauthentication**.
- When `max_age` is used, the ID token must contain `auth_time` per standard rules so the RP can check it.
- `auth_time` represents **when the user was authenticated**, not when the token was issued.

Conceptual request example:

```text
App B requests:
  response_type = code
  scope         = openid
  max_age       = 600
  state         = <anti-CSRF value for B's session>
  nonce         = <ID token binding value when used>
  PKCE          = <code_challenge per client profile>
```

This is a **parameter illustration**, not a copy-paste production URL or request. Parameters must be generated and stored per protocol. If B requests `max_age=600` yet the ID token indicates `auth_time` was over 600 seconds ago, B must **reject that result or re-request through a valid flow**, without creating an elevated session.

### 6.2. `prompt=login` and `prompt=none`

- `prompt=login` requests the IdP to **present a reauthentication experience**; the RP must still verify the actual outcome rather than relying solely on having sent the parameter.
- `prompt=none` requests **non-interactive** completion. If authentication/consent requirements cannot be met with the existing session, the IdP must return a protocol error rather than silently lowering requirements.

For policies demanding freshness, **`max_age` combined with checking `auth_time`** generally provides clearer conditions than merely sending `prompt=login` and assuming fresh MFA occurred. If strong MFA is needed, the RP must also verify the **level and methods** verified.

### 6.3. `acr`, `amr`, and MFA Policy

| Claim | Meaning | What must not be assumed |
| --- | --- | --- |
| **`auth_time`** | Time the user authenticated according to the IdP. | Does not inherently indicate whether MFA or any phishing-resistant method was used. |
| **`acr`** (*Authentication Context Class Reference*) | Reference code to an **assurance class/context** of the authentication. | An `acr` string has no universal meaning across IdPs without an agreed definition. |
| **`amr`** (*Authentication Methods References*) | Methods involved in authentication, as emitted by the IdP. | `amr=mfa` does not inherently prove phishing-resistant or AAL3. |
| **`iat`** | Time the token was issued. | Not the reauthentication time. |
| **`exp`** | Time the token expires. | Not necessarily when the IdP or RP session must terminate. |

An RP can send `acr_values` or request claims per IdP capabilities to propose an appropriate authentication level. **`acr_values` is a protocol/configuration request/preference**; do not treat sending it as proof that the IdP fulfilled that level. The RP must **inspect `acr` in the result** per the integration contract and reject if the result fails policy.

### 6.4. The RP Must Still Fully Verify the ID Token

MFA policy does not replace basic identity verification checks:

- Verify the ID token **signature/algorithm** and trusted key source.
- Check **`iss`** (issuer), **`aud`** (audience), `exp`, `iat`, and other protocol conditions; check `nonce` when used.
- Bind the authorization response to the original request using **`state`**, PKCE/authorization code, and valid redirect URI per deployment profile.
- Identify the user by the stable **`(iss, sub)`** pair, not solely by an email that can change or be verified under a different policy.
- Check `auth_time`, `acr`, `amr` per **session/resource requirements** when those claims are needed.
- Create or elevate **Session B** only after checks pass; also check application authorization.

**Do not trust `mfa_verified=true`, `auth_level=high`, or `user_id` flags sent by the browser itself.** Authentication level must come from server-side protected and verified results.

## 7. What Equivalent Mechanisms Does SAML SSO Have?

A system using **SAML 2.0** can apply the same principles as OIDC using different protocol fields.

| Goal | Common SAML mechanism | Notes |
| --- | --- | --- |
| Request re-login at IdP | `ForceAuthn="true"` in `AuthnRequest`. | SP must verify the response and deployment policy; do not merely trust that a screen appeared. |
| Request authentication level | `RequestedAuthnContext` and `AuthnContextClassRef`. | Class reference values require agreed semantics between IdP and SP. |
| Check authentication freshness | `AuthnInstant` in `AuthnStatement`. | Distinguish authentication time from assertion issuance time. |
| Track IdP session | `SessionIndex` when present. | Useful for logout management; does not prove all SPs ended their sessions. |
| Protect response | Signature, issuer, audience, recipient, destination, validity window, `InResponseTo`, and appropriate conditions. | Do not accept an assertion meant for another SP/transaction. |

SAML `ForceAuthn` **does not automatically produce MFA** if the IdP only prompts for a single factor again. Likewise, `AuthnContextClassRef` must map clearly to the assurance level the application expects.

Never copy the meaning of an OIDC `acr` directly to a SAML class string **without a trust contract between the parties**.

## 8. Step-Up When a User Moves from A to B

Suppose A is an internal portal and B is an admin console. Both use the IdP, but B enforces a **phishing-resistant method** and **fresh enough authentication**.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant A as App A
    participant B as App B
    participant I as IdP / MFA verifier
    U->>C: Has active A and IdP sessions
    C->>B: Request access to admin page
    B->>B: Check B session and policy
    B-->>C: Request step-up via IdP
    C->>I: Authorization request with freshness/assurance
    I->>I: Evaluate existing IdP session
    alt Old session not fresh enough / not strong enough
        I->>U: Prompt WebAuthn/FIDO2 per policy
        U->>I: Complete authentication
        I->>I: Record new authentication event
    else Policy already satisfied
        I->>I: May use still-valid authentication
    end
    I-->>C: Authorization response intended for B
    C->>B: Callback matching request
    B->>I: Exchange code / verify per protocol
    I-->>B: ID token and authentication context
    B->>B: Check issuer, audience, auth_time, acr/amr
    B->>B: Check authorization and create/elevate B session
    B-->>C: Grant access to admin page
```

**B must not accept "A used MFA" via a client-controlled URL parameter or header.** If there is a mechanism passing authentication context between apps and the IdP, it must be a **trusted, verified result** bound to the exact subject and transaction.

### Switching Apps Does Not Mean Transferring Permissions

A user may be strongly authenticated at A yet still **lack admin permissions at B**. After the authentication step, B must check **authorization** from an authoritative permission source.

Conversely, a user who has admin permissions at B but has not met the current MFA policy **must be denied or prompted for step-up**. A high role is not an exemption to skip strong authentication.

## 9. Session State Model at Application B

The application should manage its own session state, rather than using a global "SSO=true" flag for every resource.

```mermaid
stateDiagram-v2
    [*] --> ANONYMOUS
    ANONYMOUS --> BASE_SESSION: Valid baseline SSO result
    BASE_SESSION --> STEP_UP_PENDING: Access resource needing higher level
    STEP_UP_PENDING --> ELEVATED: Fresh / high-level auth verified
    STEP_UP_PENDING --> BASE_SESSION: Failed or cancelled
    ELEVATED --> BASE_SESSION: Freshness expired for high level
    BASE_SESSION --> REVOKED: Logout / risk / revocation
    ELEVATED --> REVOKED: Logout / risk / revocation
    REVOKED --> [*]
```

This is an **illustrative** state machine. A system may issue a new session instead of elevating the old one, provided that:

- Sensitive resources are not granted **while step-up is pending**.
- After receiving a new result, state is updated **for the right session, right user, and right request**.
- Session identifiers are rotated or protected appropriately when privileges/auth levels change to mitigate **session fixation**.
- Expired step-up results are not reused for another action.
- Mechanisms exist to revoke/downgrade when a credential is lost, a session becomes risky, or the authentication window expires.

**Authentication state and authorization state must be separated.** Elevating authentication level does not automatically add roles. A user can have their admin role revoked while their session still holds valid MFA.

## 10. Logout, SLO, and Session Revocation: Not an Absolute Sync Button

Users often expect clicking "Log out" in A to log them out of A, B, and the IdP. In federated architectures, this is **not the default**.

### Three Operations to Distinguish

1. **Local logout:** destroys the session at **one RP** (e.g., A), clearing/invalidating A's cookies.
2. **IdP logout:** ends the **IdP session** per IdP rules. Sessions already issued at A/B may still persist.
3. **Federated Single Logout (SLO):** attempts to propagate logout events to federated RPs so they terminate their respective sessions.

Mechanisms such as **OIDC Front-Channel Logout**, **OIDC Back-Channel Logout**, and **SAML Single Logout** support protocol-level signaling. However, **reliability and coverage depend on implementation**: network failures, browser cookie restrictions, offline apps, or an RP lacking logout support can prevent sessions from ending immediately.

| Action | IdP session | Session A | Session B |
| --- | --- | --- | --- |
| Logout A only | May remain. | Ends per A's logic. | May remain. |
| Logout at IdP | Ends per IdP's logic. | May remain without signaling/revocation. | May remain. |
| Request SLO | Depends on protocol scope. | May receive event. | May receive event. |
| Revoke session A on server A | Does not necessarily change. | Ends when A enforces. | Does not necessarily change. |
| Revoke MFA credential | Requires policy to evaluate IdP sessions. | May need separate revocation/downgrade. | May need separate revocation/downgrade. |

**Design assuming leftover sessions can exist.** For high-risk resources, use appropriate session lifetimes and freshness, reauthenticate on sensitive operations, check risk state, and maintain observable revocation mechanisms.

### Access Tokens, Refresh Tokens, and Logout

Logging out in the browser **does not automatically invalidate all issued access tokens immediately**. Tokens may remain valid until expiry depending on token type and resource server. To reduce impact:

- Limit token lifetimes and permission scopes based on risk.
- Revoke related refresh tokens or sessions via service-supported mechanisms.
- Apply introspection/revocation/state checks where required by architecture.
- Never put sensitive access tokens/refresh tokens in URLs or logs.
- For sensitive actions, check authentication freshness at the **resource decision point** when needed, not only when the initial cookie is created.

## 11. Federated Identity and Account Misbinding Risks

SSO introduces a critical boundary: **is the user at the IdP truly the internal account at the RP?**

### Identity Key to Use

In OIDC, the **`(iss, sub)`** pair identifies a subject within an issuer's scope. An email field can be useful for display or user invitations, but **email alone should not be used as the unique key to bind/claim accounts**, because emails can change, be reassigned, or have different verification policies.

When **account linking** (binding an IdP identity to an existing RP account) is needed, require sufficiently strong verification that the user actually owns **both identity relationships**, or use a controlled administrative process. Never auto-link accounts merely because emails match.

### Multi-IdP or Multi-Tenant Risks

- **Issuer confusion/mix-up:** the RP accepts an assertion from an IdP different from the intended one.
- **Audience confusion:** a token issued for App A is accepted at B.
- **Token substitution:** an ID token or access token is misused out of context.
- **Login CSRF/account swap:** an attacker's login response is attached to the victim's browser session.
- **Misconfigured JIT provisioning:** a new user is created with excessive roles based solely on an unverified claim.

You must validate issuer, audience, client binding, token type, `state`/`nonce`, and role/tenant mappings from trusted sources. **Strong MFA cannot fix identity-mapping bugs or broken authorization.**

## 12. Threat Model for SSO and Reauthentication

| Threat | Scenario | Core defense |
| --- | --- | --- |
| **Silent SSO treated as fresh MFA** | B receives a new token from an old IdP session, bypassing step-up. | Check `auth_time` and authentication level per policy. |
| **IdP downgrade** | B requests FIDO2, yet IdP performs weak OTP and RP still accepts it. | `acr`/`amr` contract, verifier policy, reject non-compliant results. |
| **Session fixation** | Pre-existing session ID is kept upon privilege elevation. | Protect/rotate session identifiers by design. |
| **Post-MFA session theft** | Attacker uses authenticated cookie/token. | Session security, device/risk signals, reauthentication, and revocation. |
| **Incomplete SLO** | Logout A yet B still has an active session. | Clear logout scope, session limits, event propagation, and monitoring. |
| **Incorrect account linking** | Matching email binds an IdP identity to another RP account. | Use `(iss, sub)` and verified linking. |
| **Token/audience confusion** | ID token for A used at B, or access token treated as ID token. | Proper audience, issuer, token type, and client binding. |
| **IdP phishing** | Fake website steals shared account password/OTP. | Prefer phishing-resistant MFA like WebAuthn/FIDO2, protect sessions. |
| **Recovery bypass** | Helpdesk resets IdP MFA too easily, impacting multiple RPs. | Strong recovery, auditing, notifications, and revocation of related sessions. |
| **Shared account across many apps** | One IdP compromise opens access to numerous resources. | Least privilege, app tiering, step-up, and anomaly detection. |
| **Refresh token abuse** | Using a refresh token to keep calling APIs even after UI logout. | Refresh token management, rotation/revocation, and permission scoping. |
| **Expired auth level while session stays active** | B keeps performing high-privilege actions after step-up expires. | Time-based downgrade, check freshness on sensitive resources. |

### A Common Misunderstanding

Requiring MFA every time a user opens a page does not by itself stop **session hijacking**. Conversely, not requiring MFA on every step is not inherently insecure if **the session is fresh/strong enough**, properly protected, and actions match policy. The goal is **ensuring authentication evidence is valid at the right time, right place, and right purpose**.

## 13. Cross-Application Policy Example

This is an **illustrative** policy model, not a specific IdP configuration:

| Application/action | Minimum method | Freshness requirement | Behavior when unmet |
| --- | --- | --- | --- |
| **A – view routine work info** | Baseline SSO/MFA per org policy. | Can use currently valid IdP session. | Redirect to IdP if no valid session exists. |
| **B – access admin UI** | Phishing-resistant MFA. | Auth session within organization-defined threshold. | Require step-up; disallow OTP-only if prohibited. |
| **B – grant admin rights to others** | Phishing-resistant MFA + proper admin role. | Fresher auth than entering B if risk requires. | Reauthentication/step-up and authorization check. |
| **C – export sensitive data** | MFA meeting corresponding assurance level. | Check fresh auth right before operation. | Block export until re-verified. |
| **Any app – change recovery method** | Strong reauthentication or verified recovery. | Dedicated policy for account security changes. | Do not allow a "password-only" path to add new factors. |

### Language-Agnostic Pseudocode

```text
evaluate_sensitive_action(subject, application, action, rp_session):
    policy = resolve_policy(subject.roles, application, action)

    if not rp_session.valid or rp_session.revoked:
        return REQUIRE_AUTHENTICATION

    auth = rp_session.verified_federated_authentication_context

    if auth is missing or auth.subject != subject:
        return REQUIRE_AUTHENTICATION

    if auth.issuer_not_trusted_for(application):
        return DENY

    if auth.assurance_does_not_meet(policy.required_assurance):
        return REQUIRE_STEP_UP_OR_DENY

    if auth.method_does_not_meet(policy.allowed_methods):
        return REQUIRE_APPROVED_AUTHENTICATOR

    if auth.age_at_trusted_server_time() > policy.maximum_auth_age:
        return REQUIRE_REAUTHENTICATION

    if policy.requires_transaction_binding:
        if not transaction_approval_matches_exact_action(action):
            return REQUIRE_TRANSACTION_APPROVAL

    if not authorization_allows(subject, application, action):
        return DENY

    return ALLOW
```

**Pseudocode illustrates principles only.** In practice, `verified_federated_authentication_context` must be constructed from **server-verified** assertions/tokens, never from untrusted browser requests. Role changes, credential revocations, or elevated risk occurring after session creation must also be handled.

## 14. Three Real-World Scenarios

### Scenario A – Logged Out of A, Reopened Without Entering Password

A user logs out of App A. Seconds later they reopen A and are signed right back in.

**Possible cause:** A cleared its local session, but **the IdP session remained active**; the IdP authenticated via SSO and A created a new session.

**Handling:** the UI should clearly state that "Log out of application" and "Log out of SSO account/across applications" have different scopes. If organization-wide logout is required, supported SLO mechanisms and awareness of their limitations are needed.

**What not to do:** treat the IdP returning a new token as a fresh reauthentication without `auth_time` evidence.

### Scenario B – A Passed MFA, Yet B Still Prompts for a Passkey

A user used TOTP to enter A, then opened admin tool B and was prompted for a passkey.

**This may be expected behavior.** A requires baseline MFA; B requires **phishing-resistant MFA** and a higher assurance level. Valid MFA for A **does not necessarily satisfy B's policy**.

**Handling:** IdP and RP must share the same understanding of `acr`/`amr` and authentication time. B must inspect the result rather than accepting a generic "MFA completed" label lacking proof of the required method.

### Scenario C – Refresh Token Exchange Succeeds After Logout

A user logged out of browser B, yet another app or background process can still call APIs using valid tokens.

**Possible cause:** logging out in B did not revoke tokens, or the resource server still accepts access tokens until expiry.

**Handling:** review access/refresh token lifetimes, storage locations, revocation/introspection mechanisms where applicable, and logout scope. **Do not assume clearing browser cookies automatically invalidates issued tokens.**

## 15. SSO and Reauthentication Testing Matrix

During testing, observe **the IdP session, each RP session, authentication claims/assertions, and post-operation permissions**.

| Scenario | Expected result |
| --- | --- |
| Sign in to A with MFA, then open low-risk B | B can SSO if B's policy is satisfied and federated result is valid. |
| B requires fresher auth than current IdP session | B prompts again and **checks `auth_time`**, not merely trusting a new token. |
| B requires phishing-resistant, IdP returns TOTP-only | B rejects/continues step-up until policy is satisfied. |
| B sends `max_age=0` but token contains old `auth_time` | B does not treat this as compliant reauthentication. |
| B only uses `prompt=login` without checking context | Test must detect improper reliance on request rather than result. |
| IdP does not emit `acr` when B needs level confirmation | B must not guess; handle per integration contract or deny. |
| ID token has `amr=mfa` while B's policy requires FIDO2 | Do not automatically treat as sufficient without knowing actual method. |
| Newly issued token has fresh `iat`, old `auth_time` | Do not treat `iat` as fresh MFA evidence. |
| A's authorization code sent to B's callback | B rejects per client/redirect binding. |
| ID token for A with `aud=A` sent to B | B rejects. |
| Token from untrusted issuer/tenant | B rejects; no account misbinding. |
| OIDC callback has wrong `state` or `nonce` | B rejects; no session creation/elevation. |
| SAML assertion has wrong `InResponseTo`/audience | SP rejects. |
| SAML `ForceAuthn` sent but `AuthnInstant` not fresh enough | SP enforces policy; rejects if freshness requirement unmet. |
| Logout A while keeping IdP session | Reopening A may SSO; UI accurately reflects logout scope. |
| Logout at IdP while A/B still have sessions | Verify SLO/revocation mechanism; do not assume instant A/B invalidation. |
| Logout B while access token remains unexpired | API handles token per real lifecycle; test assesses leftover-token risk. |
| Session B stepped up, then admin role revoked | B must deny admin operations per current permissions. |
| Step-up result from session B1 used for B2 | Rejected due to session/transaction binding mismatch. |
| User switches accounts at IdP mid-flow | RP does not unintentionally bind the new account's assertion to the old session. |
| IdP email matches RP account email, `(iss, sub)` differs | No automatic account linking or takeover. |
| Network failure during back-channel logout | Policy exists for leftover sessions and monitoring of failed deliveries. |
| Refresh token exchanged for new ID/access token | Does not imply a new authentication event. |
| IdP session expired while session B remains valid | B follows B's policy, prompting reauth when needed; does not claim logout propagated. |
| User only has weak MFA method when accessing sensitive action | Do not automatically lower policy; provide secure enrollment/recovery. |

Only test with authorized accounts and environments. Never impersonate other users' logins or attempt to steal real tokens for exercises.

## 16. Monitoring and Operations

### Events to Log at Both IdP and RP

- IdP: authentication time/method, assurance level, reauthentication requests, MFA errors, credential changes, and session revocations.
- RP: assertion validation events, issuer/subject, protected session ID reference, step-up requests, denial reasons, logout events, and permission changes.
- Correlate via **transaction/correlation ID**, without logging plaintext assertions/tokens.
- Watch for **policy drift**: an RP granting elevated sessions even when MFA claims are missing or stale.
- Monitor callback failures, redirect errors, refresh tokens, SLO/back-channel logout errors, and unusually long-lived sessions.

**Do not log:** passwords, OTP codes, TOTP seeds, private keys, session cookies, ID/access/refresh tokens, or raw biometric data. Enforce access restrictions, retention, and privacy controls.

### Useful Metrics

| Metric | Purpose |
| --- | --- |
| SSO success rate per RP | Assess user experience and integration errors. |
| Number of B reauthentication/step-up prompts | Identify usage volume of high-assurance policies. |
| Fresh authentication success/failure rate | Distinguish device, IdP, and policy issues. |
| RP rejection rate due to unmet `auth_time`/`acr` | Detect assurance mismatches. |
| Sessions remaining active after logout | Measure effectiveness of SLO and revocation mechanisms. |
| Account/issuer/subject binding errors | Detect misconfigurations and account takeover risks. |
| Credential revocations triggering new step-up prompts | Evaluate incident response behavior. |

## 17. Design and Assessment Checklist

- [ ] Distinguished **IdP session**, **RP-specific session**, and **authentication event**.
- [ ] Understood that successful SSO does not automatically mean the user just completed fresh MFA.
- [ ] Distinguished token `iat`/`exp` from `auth_time` and authentication freshness.
- [ ] Defined reauthentication and step-up rules by **account, application, resource, and action**.
- [ ] Knows how to request `max_age`/`prompt` and **verify `auth_time` results** per OIDC.
- [ ] Where `acr`/`amr` are used, IdP–RP share a clear agreement on meaning and assurance levels.
- [ ] Never treats a generic `mfa` string as phishing-resistant evidence.
- [ ] RP verifies ID token, issuer, audience, state/nonce, expiration, and client binding.
- [ ] Uses stable `(iss, sub)` identifiers; never auto-links accounts purely by matching email.
- [ ] For SAML, understands `ForceAuthn`, `RequestedAuthnContext`, `AuthnInstant`, and assertion checks.
- [ ] RP sessions are only elevated after **trusted results** matching the right session/transaction.
- [ ] Authentication and authorization are verified **separately**.
- [ ] Policies exist against session fixation, session theft, and token replay.
- [ ] Clearly communicates that local logout, IdP logout, and federated SLO are not identical operations.
- [ ] Mechanisms exist to revoke sessions/tokens and handle incomplete logout propagation.
- [ ] IdP MFA enrollment and recovery are strong enough since one IdP compromise can impact many RPs.
- [ ] Tested scenarios moving from A to B, new tokens with old MFA, account switching, and out-of-sync logout.
- [ ] Correlated logs exist between IdP/RP without storing plaintext secrets or tokens.
- [ ] Users are given clear guidance on **logging out of an app** vs. **logging out of the identity system**.
- [ ] Design supports authentication methods suitable for user accessibility.

**Conclusion:** SSO makes accessing multiple applications more convenient, yet **an SSO session is not fresh authentication evidence**. The IdP and each application manage distinct sessions, permissions, and lifetimes. When App B requires high assurance or sensitive actions, B must **request and verify reauthentication/step-up** using trustworthy results like `auth_time` and authentication context—never relying on token issuance time or client-asserted flags. Simultaneously, systems must treat logout, revocation, account linking, and session security as dedicated problems. That clear separation ensures MFA takes effect **at the right app, for the right user, and at the right time**.

### Standards and References

- [OpenID Connect Core 1.0 – Authentication Request, ID Token, max_age, auth_time, acr/amr](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html)
- [OASIS – SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
