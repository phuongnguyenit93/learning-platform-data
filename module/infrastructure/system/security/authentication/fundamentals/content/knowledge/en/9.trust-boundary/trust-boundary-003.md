# Application and Identity Provider — Trust Boundaries in Federated Authentication

When an application offers a **“Sign in with Organization”** or **“Sign in with Identity Provider”** button, it typically does not directly verify the user's password, passkey, or MFA. Instead, it **trusts an authentication result issued by a configured Identity Provider (IdP)** under specific technical and policy conditions. The link between the application and the IdP is a critical **trust boundary**: information from another system can become a local login identity only after the application verifies the correct source, intended purpose, initiating request session, and required assurance level.

This lesson belongs to the **Trust boundary** chapter of **authentication** fundamentals. We trace the entire path from credentials (password, MFA, passkey, or certificate), federated authentication results, tokens, and sessions to account linking, account recovery, and defending against phishing, replay, or account takeover. The focus is determining exactly **what the application should trust, what it must not trust, where checks belong, and how to respond when the IdP or federation flow fails**.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain the roles of the application, IdP, browser, authorization server, and resource server in a federated login flow.
2. Draw the **trust boundary** diagram for OIDC and pinpoint where untrusted data becomes a verified identity assertion.
3. Distinguish between **the IdP authenticating the user** and **the application issuing a session and deciding access permissions**.
4. Explain the **OpenID Connect Authorization Code + PKCE** flow, the purposes of `state`, `nonce`, redirect URIs, and ID token validation checks.
5. Design mapping between the IdP's **issuer + subject** and internal account IDs, avoiding account takeover from email-based linking or IdP confusion.
6. Specify how to constrain trust using `acr`, `amr`, `auth_time`, MFA policies, and step-up authentication.
7. Enumerate and test flaws such as issuer mix-up, token substitution, replay, open redirects, wrong audience, session hijacking, recovery abuse, and overly broad trust configuration.
8. Establish operational lifecycle controls for IdP integration: signing keys, configuration changes, disabled accounts, logout, outages, logging, and monitoring.

## 2. Who Does What in the Architecture?

Let us use a hypothetical example, **LearnHub**: students sign in to the learning portal using their school account **CampusID**; LearnHub holds lesson data, while CampusID owns authentication mechanisms and credential management.

| Component | Role | Responsibilities |
| --- | --- | --- |
| **User / claimant** | Asserts identity and performs authentication actions | Uses their credentials; may be phished or lose a device. |
| **User agent (browser)** | Redirects between LearnHub and CampusID, stores per-origin cookies | Not a component the server can trust unconditionally; redirects, URLs, and client data can be tampered with. |
| **Application / Relying Party (RP)** | Relies on a configured IdP to authenticate logins | Initiates requests, verifies results, links the right account, issues internal sessions, authorizes actions, and manages app logout/recovery. |
| **Identity Provider / OpenID Provider (OP)** | Authenticates users and issues OIDC identity assertions | Manages credentials/MFA/passkeys, authentication policies, and ID token signing; maintains `sub` identifiers. |
| **Authorization server** | Issues authorization codes and tokens per OAuth 2.0/OIDC | Controls clients, redirect URIs, PKCE, token endpoints, and scopes. In OIDC, the OP performs this role. |
| **Resource server / API** | Protects server-side data and business operations | Validates tokens/sessions and permissions on every request; does not merely trust UI login state. |
| **Credential store / authenticator** | Stores or verifies authentication material | May belong to the IdP; the RP does not inherently read passwords, private keys, or MFA secrets. |

**Three boundaries to keep distinct:**

- **User ↔ IdP:** The IdP verifies authentication proof, such as password plus TOTP or passkey/WebAuthn. The outcome depends on policy, enrolled credentials, and phishing/replay resistance of the authenticator.
- **IdP ↔ application:** The IdP transmits an **assertion/authentication result** that the RP accepts only after verifying protocol compliance, signature, issuer, audience, timestamps, and request context.
- **Application ↔ resources:** The RP issues an application session or internal token per architecture; APIs authenticate requests and enforce **authorization** independently. An authenticated identity does not automatically possess all permissions.

In **SAML**, the application is typically the **Service Provider (SP)** and the IdP issues a SAML assertion. In **OIDC**, the application is the **Relying Party (RP)** and the IdP is the **OpenID Provider (OP)**. While packaging and validation mechanics differ, the underlying trust boundary principles are the same.

## 3. Why Is This a Trust Boundary?

Data crosses a trust boundary when it is produced or controlled by a different administrative domain. CampusID issuing an ID token does not make LearnHub implicitly trust every field in that token. LearnHub should trust the token only after confirming **CampusID is an authorized IdP for this flow**, the token **was issued for LearnHub**, **is still valid**, **came from the exact login transaction just initiated**, and **represents the right subject to sign in**.

~~~mermaid
flowchart LR
    U["User / device"] -->|"1. Verify credentials"| OP["CampusID — Identity Provider"]
    B["Browser"] <-->|"2. Redirect / callback"| RP["LearnHub — Relying Party"]
    B <-->|"Navigate to login page"| OP
    RP -->|"3. Code exchange via back channel"| OP
    OP -->|"4. ID token / token response"| RP
    RP -->|"5. Verify token, link account"| DB[("Internal identity mapping")]
    RP -->|"6. Issue LearnHub session"| B
    B -->|"7. Session or access token"| API["LearnHub API"]
    API -->|"8. Authenticate + authorize"| DATA[("Resources")]
~~~

This diagram shows a logical model of the **OIDC Authorization Code Flow**, omitting individual message details and implementation specifics. In step 2, the browser typically carries the authorization code via redirect; in steps 3–4, a backend-enabled application exchanges the code at the OP's token endpoint. That split is crucial: **the browser transports data over the front channel but must never self-verify tokens or declare itself logged in**.

### 3.1. Boundary Crossing Points

| Data / Transaction | Origin | When Can the RP Trust It? |
| --- | --- | --- |
| “Sign in with CampusID” button | UI/browser | Only a request to initiate login; not an identity assertion yet. |
| Authorization response with `code`, `state` | Browser redirect | After matching `state` with the pending transaction, confirming the expected issuer in multi-IdP designs, and performing secure code exchange. |
| ID token | Token endpoint/OP in a valid flow | Only after checking signature, `iss`, `aud`, expiration, and OIDC/context conditions. |
| `sub`, `email`, `name`, `groups` | Claims supplied by OP | Only after token verification and **applying per-claim policies**; trust levels differ across claims. |
| `acr`, `amr`, `auth_time` | OP authentication outcome/response | Only when the issuer is valid and the RP understands the value's meaning, provenance, and verification rules. |
| App session | Issued by RP | Created only after completing all login checks and account mapping; session must be protected. |
| Read/write data permissions | Backend/API | Only after enforcing authorization for subject, role, resource, and business conditions. |

**Pragmatic question:** “Who could create or alter this field?” If the answer is **the browser, callback URL, local storage, or an unauthorized IdP**, the RP must never treat that value as a source of truth.

## 4. OIDC Authorization Code + PKCE Flow

OIDC adds **identity authentication** on top of OAuth 2.0. OAuth 2.0 focuses on **resource access authorization**; holding an access token alone is insufficient to conclude who just authenticated. During OIDC login, the application processes an **ID token** and authentication protocol rules; **access tokens** are used for APIs/resource servers matching their audience and scope.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as LearnHub RP
    participant OP as CampusID OP
    U->>B: Choose sign in with school
    B->>RP: GET /login/campus
    RP->>RP: Generate state, nonce, PKCE verifier, pending transaction
    RP-->>B: Redirect to authorization endpoint
    B->>OP: Authorize request (code + PKCE + state + nonce)
    OP->>U: Verify credentials and MFA per policy
    OP-->>B: Redirect with code and state
    B->>RP: Callback with code, state
    RP->>RP: Match state, client/issuer, and pending transaction
    RP->>OP: POST token endpoint (code, redirect_uri, PKCE verifier)
    OP-->>RP: ID token and token response
    RP->>RP: Verify ID token, nonce, subject, assurance
    RP->>RP: Lookup/link account, enforce access policy
    RP-->>B: Issue secure session cookie and internal redirect
    B->>RP: Request with session
    RP->>RP: Verify session and permissions
~~~

### 4.1. Before Redirect: Initializing the Transaction Correctly

The RP selects an **issuer/OP from permitted configuration**, then generates unpredictable random values per transaction:

- **`state`:** binds the authorization response to the initiated request to defend against CSRF/login CSRF and callback mix-ups. Store server-side or use equivalent integrity protection and compare on callback.
- **`nonce`:** binds the ID token to the corresponding authentication request; when requested/issued, the RP must verify the ID token's value matches the transaction to prevent replay/substitution.
- **PKCE `code_verifier`** and `code_challenge` with **`S256`:** protects the authorization code if intercepted or used by another client lacking the verifier; `state`, issuer, and token checks are still required.
- **Redirect URI:** use a URI registered at the OP with exact matching per protocol/configuration requirements; avoid broad wildcards or open redirects.
- **Pending transaction:** record context such as initiating session, target IdP, target action, expiration time, unused state, and anti-replay metadata.

Never put login secrets, OTP codes, private keys, or client secrets in redirect URLs. For confidential clients, **client authentication** at the token endpoint must follow the registered method; PKCE does not replace corresponding client authentication requirements.

### 4.2. Callback: Verify Before Issuing a Session

After redirect, the callback is an **external input entry point**. A sound conceptual verification sequence:

1. Look up the pending login transaction via trusted server context; verify `state`, transaction age, uniqueness, and selected IdP. In multi-IdP setups, implement appropriate **authorization server mix-up** defenses, such as checking the issuer parameter in the authorization response where supported and pinning endpoints to a fixed issuer.
2. Send the authorization code to the **token endpoint of the issuer recorded in the transaction**, using the original `code_verifier` and matching redirect URI.
3. Verify the ID token: signature/algorithm using accepted keys from the issuer, **`iss`** matching the expected issuer, **`aud`** containing LearnHub's client ID, non-expired `exp`; evaluate `iat`, `azp`, `nonce`, `auth_time`, and other conditions per OIDC/deployment profile. Reject unsigned tokens or disallowed algorithms.
4. Extract **`sub`** from the verified ID token and look up the mapping by **`(issuer, sub)`**. Verify the local account is active, permitted to use this IdP, and not locked by LearnHub policy.
5. Check assurance policy: if MFA, phishing-resistant WebAuthn, or recent authentication is required, accept only when verified claim results and semantics meet requirements; otherwise trigger step-up or deny.
6. **Consume the login transaction once**, create a fresh application session, and set a secure cookie. Never let the client assign roles, account IDs, or session IDs.
7. Log required monitoring events without writing codes, access tokens, ID tokens, session secrets, or credential material to logs.

~~~text
handleOidcCallback(callback, browserSession):
    tx = requirePendingTransaction(browserSession)
    assert constantTimeEqual(callback.state, tx.state)
    assert tx.notExpired and not tx.consumed
    assert callbackIssuerMatchesExpectedIssuer(callback, tx.issuer)
    result = exchangeCodeAtPinnedTokenEndpoint(
        issuer=tx.issuer, code=callback.code,
        redirectUri=tx.redirectUri, pkceVerifier=tx.codeVerifier
    )
    identity = verifyOidcIdToken(result.idToken,
        expectedIssuer=tx.issuer,
        expectedClientId=tx.clientId,
        expectedNonce=tx.nonce)
    account = requireLinkedAndActiveAccount(tx.issuer, identity.sub)
    assert assuranceMeetsPolicy(identity, tx.action)
    consume(tx)
    return createFreshApplicationSession(account.id)
~~~

This pseudocode describes **control invariants**. Production implementations should use a maintained, well-tested OIDC library, paying close attention to profile-specific requirements, response modes, client types, and error handling. If the transaction is already consumed, the code is reused, `state` is invalid, or the issuer mismatches, the RP must **not issue a session**.

### 4.3. ID Token Is Not Access Token

| Aspect | ID Token | Access Token |
| --- | --- | --- |
| Purpose | Conveys assertions about an authentication event and subject to the RP | Authorizes a client to access a resource server within granted scope |
| Primary Recipient | OIDC client/RP, via client-targeted audience | Resource server/API with resource-targeted audience |
| Core Checks | Issuer, client audience, signature, expiration, nonce, and OIDC conditions | Issuer/authority, resource audience, signature or introspection, expiration, scope/permissions, and other bindings |
| Typical Mistake | Sending ID token to call APIs as an access pass | Using an arbitrary access token as proof a user authenticated |

A token with a valid signature can still be **invalid for the intended purpose** if the audience is wrong or it was minted for a different client/API. Tokens must never cross trust boundaries arbitrarily.

## 5. Claims and Identifiers: Which Data Suffices to Link Accounts?

Trusting an OP **does not mean** every user attribute returned by the OP is stable, unique, or suitable for granting access.

### 5.1. Why Must Linking Use `issuer + subject`?

In OIDC, `sub` is a subject identifier scoped to the **issuer**. Two different OPs can emit the exact same `sub` string while representing two completely different subjects. An OP may also issue different **pairwise subject identifiers** per client/sector depending on configuration. Thus, local mapping should use the **`(iss, sub)` pair** and maintain a distinct internal account ID.

~~~text
Local account: account-314
Linked identities:
  - issuer: https://idp.campus.example
    subject: 00u-campus-user-7
    accountId: account-314
  - issuer: https://login.partner.example
    subject: 99b-partner-user-8
    accountId: account-314
~~~

The domain names above are **hypothetical examples**. Never rely on partner internal IDs without pairing them with the issuer, and never assume OP A's `sub` means the same entity at OP B.

**Dangerous flaw:** Automatically merging two accounts solely because their emails match. Email addresses can be unverified, change over time, be reassigned to another person, or be controlled by a different domain. Even `email_verified=true` only reflects how that OP verified the email under its own policy; it does not prove the user owns an existing LearnHub account.

### 5.2. Rules for Linking, Provisioning, and Unlinking

- **Logging in with a known link:** look up the exact `(issuer, sub)` mapping, check account status and policy.
- **First-time login:** create a new account only per registration/provisioning policy; if an existing account has a matching email, require an explicit, secure linking workflow rather than auto-merging.
- **Linking an additional IdP:** the user must have a strongly authenticated current session and complete a fresh linking transaction with the target IdP; bind the result to the right account/session and notify the account owner.
- **Unlinking:** require reauthentication when needed, block removing the last credential if it would cause unintended lockout, and consider revoking sessions/tokens.
- **Email or name changes:** never alter account mappings based solely on profile attributes; update profile fields under separate policies.
- **Account disabled at IdP:** LearnHub needs a **deprovisioning** or risk-appropriate status-check strategy; existing sessions do not automatically vanish when the IdP disables a user.
- **Group/role synchronization:** `groups`/`roles` claims may be used only after aligning source, semantics, and lifecycle; always enforce LearnHub authorization at the API.

### 5.3. Do Not Let the IdP Grant Privileges Beyond Application Design

CampusID may report that a person belongs to the `"lecturer"` group, yet LearnHub must define which groups map to which roles, under what conditions, and whether internal approval is required. Every mapping from **external role** to **internal permission** is a trust-boundary decision.

Example check:

~~~text
verifiedExternalIdentity = (iss, sub)
localAccount = identityLinkStore.lookup(verifiedExternalIdentity)
assert localAccount.active
assert externalIssuerAllowedForTenant(localAccount.tenant, iss)

roleEvidence = verifiedAndApprovedGroupMapping(iss, claims.groups)
permissions = internalPolicy.evaluate(
    account=localAccount,
    roleEvidence=roleEvidence,
    resource=requestedResource
)
assert permissions.allow(requestedAction)
~~~

Never read a browser-submitted `role=admin` field and apply it to the session. If an OP changes how it emits groups, the application must detect and re-verify the mapping rather than implicitly granting new privileges.

## 6. Selecting and Trusting the Right Identity Provider

An application may support **a single OP** or **multiple OPs** for different schools/customers. Multi-IdP designs increase the risk of confusing authorities, issuers, client configurations, and subject mappings.

### 6.1. Explicit Trust Allowlist

For each permitted IdP, the RP manages:

| Configuration Element | Requirement |
| --- | --- |
| **Issuer** | Exact, canonical, stable identity of the OP; must match token `iss`. |
| **Client ID and redirect URIs** | Dedicated client per corresponding OP; never mix audiences across IdPs. |
| **Authorization/token/JWKS endpoints** | Sourced from configuration or trusted metadata pinned to the issuer; never accept arbitrary endpoints from the client. |
| **Allowed signing algorithms and keys** | Verify signatures with keys belonging to the right issuer; reject disallowed algorithms and keys from unknown sources. |
| **Claim definitions and assurance levels** | Map `acr`, `amr`, `auth_time`, groups, email, and provisioning rules per OP agreement. |
| **Operational procedures** | Key rotation, client secrets, permission revocation, outages, tenant changes, logging, and ownership. |

### 6.2. Discovery/JWKS Is an Attack Surface

OIDC Discovery helps RPs locate OP metadata, and **JWKS** provides public keys for signature validation. However, if an RP lets users submit an arbitrary issuer or JWKS URL without allowlist/tenant validation, an attacker can steer the system to a **rogue IdP** or internal endpoints (**SSRF** risk).

In products supporting multi-organization login, IdP onboarding must be controlled: verify domain/tenant administration ownership as required, apply allowlists/policies, enforce TLS verification, manage trusted metadata, and prevent unsafe redirects. New signing keys can appear due to **rotation**; the application should support key updates through a trusted process without accepting `jku`, `x5u`, or arbitrary key URLs inside tokens unless backed by proper source controls.

### 6.3. Issuer Mix-Up and Confusion

If LearnHub sends a request to CampusID but handles the callback using PartnerID's configuration, the authorization code or response could be exchanged with the wrong endpoint. **Mix-up** is a dangerous vulnerability class in multi-authorization-server systems. The RP must record the **expected OP per transaction** and bind the callback/code exchange to that issuer; where supported, enforce issuer identification in the authorization response per standards alongside CSRF/PKCE defenses.

**Rule of thumb:** The issuer must be selected **before redirecting** from trusted configuration; **never** let a callback URL or unverified claim decide “which issuer to trust.”

## 7. Assurance Information from the IdP: How Far Can You Rely on It?

An OP may support several methods: passwords, TOTP, push notifications, security keys, passkeys with user verification, or certificate-based authentication. An RP sometimes needs higher assurance for sensitive actions—namely **step-up authentication**.

| Claim / Parameter | Purpose | Limitation |
| --- | --- | --- |
| `auth_time` | Timestamp when the user authenticated at the OP | Reflects recency, does not prove MFA strength on its own. |
| `acr` | Authentication Context Class Reference asserted by the OP | Semantics must be agreed between RP and OP; never assign arbitrary levels. |
| `amr` | Authentication methods used | Requires understanding OP's actual meaning and policy; labels do not replace technical proof. |
| `max_age` | RP requests maximum authentication age in OIDC | Checks freshness, does not ensure phishing resistance. |
| `prompt=login` | Requests interactive reauthentication at the OP | Does not upgrade a weak method to a strong one. |
| `acr_values` | RP specifies desired authentication class | OP might not satisfy the requested value; RP must check the **actual result**. |

**Scenario:** A LearnHub instructor logged in via CampusID using a password. Before exporting sensitive grades, LearnHub asks the OP to perform step-up using a compliant WebAuthn/passkey method. LearnHub must request step-up per agreed configuration, then verify that `auth_time` and `acr`/`amr` are trustworthy, sufficiently strong, and sufficiently fresh. If required claims are missing or fail policy, the export API **must not execute**.

An ID token signature proves the OP signed that token; **it does not prove** the OP enforced the exact MFA policy the RP intended. Technical agreements, configuration validation, testing, and IdP quality monitoring proportional to risk are essential.

## 8. Application Sessions and IdP Sessions Are Two Distinct Scopes

A user can simultaneously hold:

1. **IdP session:** cookie/session on CampusID's domain enabling Single Sign-On (SSO).
2. **Application session:** cookie/session on LearnHub's domain created after the RP verifies login.
3. **Access token/refresh token:** issued to client/resource within scope, with its own lifecycle.

**Logging out of LearnHub** revokes the application session without ending the CampusID session. Conversely, **logging out of CampusID** does not automatically invalidate every application's session unless appropriate logout notification/coordination is implemented.

### 8.1. Creating and Protecting the Application Session

After federated authentication succeeds, LearnHub must issue a **fresh session ID** with high entropy to prevent session fixation. For HTTPS web applications using reference cookies, an illustrative configuration:

~~~http
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In this example, `Secure` restricts transport to HTTPS, `HttpOnly` prevents JavaScript from reading the cookie, and `SameSite` mitigates certain cross-site cookie attachments. The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain`. Cookies still require **idle timeout**, **absolute timeout**, revocation, multi-device management, and **CSRF** / **XSS** defenses. `SameSite` alone does not replace CSRF controls for every request pattern.

If the application uses self-contained tokens, it must validate issuer/audience/expiry/scope per resource and maintain appropriate revocation strategies and TTLs. Never put access tokens or refresh tokens in URLs; protect token storage according to client type and threat model.

### 8.2. Logout, Session Expiry, and Deprovisioning

- **Local logout:** invalidate the LearnHub session and clear relevant cookies; do not claim the user is logged out everywhere if no federated mechanism exists.
- **Federated logout:** use supported protocol/OP logout mechanisms, such as OIDC RP-Initiated Logout or Back-Channel Logout when properly implemented. Verify logout messages before revoking sessions.
- **IdP account disabled:** the RP does not automatically know immediately in all models. For high-risk systems, design lifecycle notifications, status synchronization, bounded session TTL/revalidation, and internal revocation.
- **Network loss or IdP outage:** existing application sessions may continue per risk policy, whereas new logins/step-ups requiring the OP should fail safely. Never downgrade MFA or skip issuer checks just because the IdP is temporarily unavailable.
- **Tenant/issuer changes:** require explicit migration and mapping verification procedures; never blindly merge a new issuer's tokens with an old issuer's `sub`.

## 9. Recovery and Credential Lifecycle Span Multiple Boundaries

The IdP may manage passwords, MFA, passkeys, certificates, and its own recovery workflows. LearnHub may additionally manage **account mappings, sessions, permissions, contact details, and local recovery methods**. It must be clear **which system has authority to re-issue which kind of proof**.

For example, suppose an instructor loses their CampusID passkey:

- **CampusID** handles credential recovery under IdP policy and issues new login assertions when permitted.
- **LearnHub** accepts login assertions only after protocol verification; if the LearnHub account enforces an independent assurance level for grade editing, it must verify that level rather than bypassing it because a fresh token arrived.
- If a user wants to **link a different IdP**, LearnHub must require strong authentication on both the existing account and the new IdP, avoiding takeover via matching email or help desk social engineering.
- If the OP disables an identity, LearnHub needs a **deprovisioning** plan so access and sessions do not outlive policy limits.
- If support staff intervene manually, they must follow verification and audit procedures commensurate with risk; a **weak recovery path** can negate the protection of phishing-resistant MFA or passkeys.

**Lifecycle mindset:** Ask not only “can the user log in?”, but also “who is allowed to enroll, change, revoke, switch IdPs, and recover an identity—and do old sessions remain valid afterward?”

## 10. Threat Model: Cross-Boundary Attacks

| Threat | Attack Point | Consequence | Necessary Control |
| --- | --- | --- | --- |
| **Phishing at fake IdP** | User ↔ login page | Password/OTP theft, credential compromise | Proper IdP config, phishing-resistant methods like WebAuthn, monitoring and recovery protection. |
| **Login CSRF / session swapping** | Browser ↔ callback | Victim logged into attacker's account | Transaction/session-bound `state`, `nonce`, and identity verification. |
| **Authorization code replay** | Redirect/code exchange | Reusing or stealing codes | Single-use codes, short lifetime, PKCE, proper token endpoint and client binding. |
| **Issuer mix-up** | Multi-IdP RP ↔ callback | Exchanging code/token with wrong authority | Pin issuer per transaction, check issuer response where applicable, fixed configured endpoints. |
| **ID token substitution** | Token from another client/OP | Wrong account or wrong app accepted | Signature, `iss`, `aud`, `azp` if applicable, `nonce`, expiration, and mapping. |
| **Disallowed algorithm/signing key** | Token parser/JWKS | Forged tokens accepted | Algorithm allowlist, issuer-scoped key verification, secure rotation workflow. |
| **Open redirect / overly broad redirect URI** | Authorization response | Code/token leakage, redirecting user to malicious site | Exact redirect URI matching, no arbitrary post-callback redirects, return URL allowlist. |
| **SSRF via dynamic discovery/JWKS** | IdP onboarding/configuration | Reaching internal endpoints, accepting keys from rogue source | Use approved issuers/metadata only, block arbitrary URLs, verify TLS and key provenance. |
| **Account takeover via email matching** | External claims → local account | Wrong accounts linked | `(issuer, sub)` mapping, reauthentication during linking, no auto-merge by email. |
| **Privilege escalation via role claim** | IdP groups → app authorization | Unauthorized elevated privileges | Approved per-tenant/issuer mapping, server-side authorization, least privilege. |
| **Assurance downgrade** | IdP step-up ↔ RP | Sensitive action executed with weak factor | Verify `acr`/`amr`/`auth_time` against contract and real policy. |
| **Session hijacking** | Browser ↔ LearnHub | Bypassing initial authentication | Secure cookies, XSS/CSRF protection, TTL, session revocation, step-up on sensitive actions. |
| **Logout/deprovisioning gap** | IdP ↔ RP session lifecycle | Revoked user retains active session | Lifecycle sync, verified logout notifications, revalidation, and bounded TTLs. |
| **Weak recovery** | Help desk/IdP recovery → app | Bypassing MFA/passkeys and re-linking accounts | Proportionate recovery evidence, alerts, and controls on adding/removing credentials. |

A **trust boundary can fail even when HTTPS is intact**: for instance, an RP verifying token signatures from any OP, using email instead of `sub`, or ignoring `aud`. TLS protects the transport channel between endpoints; it does not replace deciding **which source is trusted for what purpose**.

## 11. Observability, Testing, and Incident Response

### 11.1. Events Worth Observing

Useful events include: federated login start; callback success/failure with reason codes; issuer mismatch; invalid `state`/`nonce`; invalid token signature or audience; unlinked account; step-up requests and results; IdP link addition/removal; deprovisioning; logout and session revocation. Log timestamps, correlation IDs, normalized issuer IDs, internal account IDs when resolved, event types, and outcomes. Avoid logging credentials, authorization codes, ID/access/refresh tokens, or excessive personal data.

Watch for spikes in invalid `state`, issuer mismatches, elevated failure rates at a given IdP, unusual JWKS changes, surges in account linking requests, and increased recovery volume. Alerting should avoid false positives during IdP outages or mass device migrations.

### 11.2. Acceptance Test Suite

| Case | Expected Result |
| --- | --- |
| Callback missing or invalid `state` | RP rejects, issues no session. |
| Used or expired authorization code | Code exchange fails; no session created. |
| Callback tied to IdP A, token returned from IdP B | RP rejects due to issuer/mapping mismatch. |
| Validly signed ID token with another client's `aud` | RP rejects. |
| ID token with `iss` not matching selected IdP | RP rejects. |
| Expired `exp` or mismatched `nonce` in ID token | RP rejects. |
| ID token using disallowed algorithm or unapproved key source | RP rejects. |
| Two different IdPs both returning `sub=123` | Mapped to two distinct identities unless explicitly linked. |
| Email from new IdP matches an existing account | No auto-merge; explicit secure linking required. |
| Claim `role=admin` from unapproved OP role mapping | Does not grant LearnHub admin privileges. |
| Step-up requires phishing-resistant MFA, OP returns weak level | Sensitive API rejects or demands compliant method. |
| User changes email at IdP while `sub` remains unchanged | Account mapping does not switch to someone else. |
| IdP disables user while RP session remains active | App enforces tested session/deprovisioning policy, does not assume instant logout. |
| Successful RP logout | RP session invalidated; IdP logout scope accurately reflected. |
| Request to admin API with valid student session | Denied by authorization despite valid authentication. |
| Client self-sends `userId` or `authenticated=true` | Backend ignores and relies solely on verified session/token data. |
| Client-specified JWKS/discovery URL pointing to internal host | RP refuses to fetch unapproved source. |
| Two concurrent requests consume the same login transaction | At most one transaction completes; replay is rejected. |

During testing, use authorized environments and test accounts. Intentionally simulate forged tokens or mismatched issuers via fixtures/test providers; never submit real credentials to logs or public testing tools.

## 12. Capstone Exercise: Integrating CampusID into LearnHub

**Hypothetical requirements:** LearnHub accepts logins from two providers: CampusID for instructors/students and PartnerID for partners. Only instructors whose role is confirmed by policy may edit grades. Administrators granting permissions to others must step up using an approved phishing-resistant method. LearnHub maintains its own sessions and internal authorization data.

### 12.1. Deliverables

1. **Architecture diagram:** identify browser, LearnHub RP/API, both OPs, account mapping store, session store, and trust boundaries.
2. **Login sequence diagram:** annotate where `state`, `nonce`, and PKCE are created/verified, where codes are exchanged, where ID tokens are verified, and when sessions are created.
3. **Mapping table:** `(issuer, sub) → localAccountId`, email policy, provisioning, and intentional account linking.
4. **Authorization and assurance policy:** who can edit grades, when step-up is required, which claims must be checked, and what happens if the OP does not return the expected `acr`.
5. **Lifecycle design:** LearnHub logout, OP logout, disabling at OP, IdP link/unlink, recovery, and session revocation.
6. **Threat model and test cases:** at least eight scenarios with verifiable backend outcomes.

### 12.2. Boundary Verification Template

| Boundary | Data Crossing Boundary | Trust Condition | On Failure |
| --- | --- | --- | --- |
| Browser → LearnHub login start | IdP/tenant selection | Selection belongs to allowlist and matches tenant | Do not redirect to arbitrary issuer. |
| Browser → callback | `code`, `state` | Valid pending transaction, expected OP, CSRF/replay protected | Do not exchange code, do not create session. |
| LearnHub → token endpoint | Authorization code + PKCE | Endpoint belongs to pinned issuer, TLS and client auth per profile | Reject untrusted response. |
| OP → LearnHub | ID token | Signature, issuer, audience, expiry, nonce, and policy | Reject login/step-up. |
| Claims → account mapping | `iss`, `sub`, email, groups | Approved mapping, vetted claim semantics | Do not auto-merge email or grant roles. |
| LearnHub → resource API | App session/token | Valid session, sufficient permissions and assurance for action | HTTP 401/403 or step-up per contract. |
| IdP → LearnHub lifecycle | Logout/deprovisioning events | Verified source/method and accurate mapping | Do not arbitrarily revoke or ignore critical alerts. |

### 12.3. Self-Check Questions

1. Why should an application not treat any arbitrary access token as proof of login?
2. What is the difference between **trusting an IdP** and **trusting every claim supplied by that IdP**?
3. Why is `(issuer, sub)` safer than email as an account linking key?
4. Which distinct parts of the flow do `state`, `nonce`, and PKCE protect?
5. How must an ID token with a valid signature yet wrong audience be handled?
6. When supporting multiple IdPs, how do you prevent **issuer mix-up**?
7. If an instructor has a session without MFA, should a grade-editing request succeed?
8. Does logging out of the IdP automatically invalidate the RP's session? Under what conditions can it happen?
9. Why does updating JWKS or issuers from arbitrary client input introduce risk?
10. When a passkey is lost and recovery is required, what are the OP's responsibilities vs. the RP's responsibilities?

**Completion criteria:** Learners can identify at each trust-boundary crossing **who issues the data, who is permitted to trust it, mandatory validation checks, which account/permissions map to it, and which actions must be denied when proof is lacking**. Being able to test every critical condition on the backend indicates the design is on the right track.

## 13. Further Reading

- **OpenID Connect Core 1.0**: ID token, `iss`, `sub`, `aud`, `nonce`, `auth_time`, `acr`, `amr`, and validation procedures.
- **OAuth 2.0 Security Best Current Practice** and related standards: securing authorization requests/responses, redirect URIs, PKCE, issuer mix-up, and tokens.
- **OpenID Connect Discovery, Session/Logout specifications**: metadata, JWKS, and session lifecycle coordination patterns where supported by the OP.
- **OWASP Authentication Cheat Sheet, Session Management Cheat Sheet, OAuth2 Cheat Sheet, and ASVS**: translating trust boundaries into implementation and testing requirements.
- **NIST SP 800-63**: evaluating authentication assurance, identity federation, and requirements when relying on external identity systems.
- **W3C WebAuthn/FIDO2**: understanding the guarantees of phishing-resistant methods used by IdPs.

When applying to production products, verify against **current standard versions**, each IdP's exact configuration and guarantees, client architecture, and resource sensitivity. **A trust boundary is protected only when checks are enforced accurately where data is accepted and where access is executed.**
