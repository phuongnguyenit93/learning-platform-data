# Federated identity — Identity federation across systems

## 1. What is federated identity?

**Federated identity** is a model in which one system **relies on authentication results issued by another system** under an established trust relationship. An application does not have to manage passwords for every user directly: an **identity provider** authenticates the user and then delivers verifiable evidence to the application.

For example, an employee logs into a company admin portal using a corporate account managed by IT. The admin portal receives evidence from the corporate identity system and creates its own session. When an employee leaves the company, disabling them in the central identity system reduces the risk of continued logins across integrated applications.

This topic belongs to the **Identity** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. When studying credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery, it is essential to understand **how identity crosses trust boundaries**. The goal is not merely convenient login, but also defending against phishing, replay, login abuse, and flaws leading to account takeover.

Three closely related concepts that are not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity federation** | Two or more trust domains agree that one party accepts identity evidence from another. | A partner application accepts users from an enterprise IdP. |
| **Single Sign-On (SSO)** | Users can access multiple applications with fewer interactive logins. | After signing into the IdP, a user opens another app without re-entering a password. |
| **Account linking** | Binding an external identity to a specific internal account. | An app account is linked to an OIDC identity from an IdP. |

**SSO is a user experience** that can be implemented via federation, yet federation does not automatically give every application the same session or logout policy. **Account linking is a separate security decision**: authenticating successfully with an IdP does not inherently prove the person owns an internal account sharing the same email address.

## 2. Participating parties and trust boundaries

- **User / browser (user agent):** initiates the login flow and transports certain messages via redirects. Browsers, URL parameters, and forms are not trusted data sources merely because they display the right UI.
- **Identity Provider (IdP):** authenticates the user, potentially requiring password, MFA, passkey, or certificate authentication; issues identity info according to the configured protocol.
- **Relying Party (RP) in OpenID Connect or Service Provider (SP) in SAML:** the application consuming identity evidence from the IdP, verifying that evidence, and deciding whether to establish an internal session.
- **Internal account/session:** mapping from the externally verified identity to an internal user; the app's session has its own lifecycle and permissions.
- **API/resource:** continues checking access permissions rather than relying solely on the user having passed through the IdP.

~~~mermaid
flowchart LR
    U["User / browser"]
    I["IdP<br/>authenticates identity"]
    R["RP / SP<br/>verifies evidence"]
    M[("Account mapping<br/>and internal policy")]
    S[("Application session")]
    A["API / resource"]
    U -->|"Login request"| R
    R -->|"Redirect / auth request"| I
    U <-->|"Login interaction"| I
    I -->|"Protocol-channel evidence"| R
    R -->|"Resolve identity"| M
    R -->|"Create session after check"| S
    U -->|"Call resource with session"| A
    A -->|"Check session and authz"| S
~~~

The diagram illustrates **responsibility boundaries**; exact message paths depend on the protocol. In OIDC, authorization codes typically pass through the browser, while the RP exchanges the code for tokens via a request to the token endpoint; in SAML Web Browser SSO, the browser may forward a SAML Response to the SP. Either way, **the RP/SP must independently verify evidence and trust policy before creating a session**.

A trust relationship typically consists of pre-established configurations or data:

1. **Who may issue evidence:** issuer or entityID and registered message endpoints.
2. **How evidence is protected:** signature verification keys, metadata/trust config, allowed algorithms.
3. **Who evidence is intended for:** application client ID or audience, callback destination, and token type.
4. **When evidence is valid:** expiration windows, challenge/nonce, request IDs, or anti-replay constraints.
5. **What information the app uses:** stable subject, user attributes, and authentication assurance level; authorization rules remain decided by the application.

Putting a "Sign in with Company" button on a UI **does not** create a trust relationship. The RP must accept responses only from a configured IdP that satisfy every check required by the protocol.

## 3. Common protocols: OIDC, OAuth 2.0, and SAML

| Protocol | Primary role | Common messages | Deployment context |
| --- | --- | --- | --- |
| **OpenID Connect (OIDC)** | Identity authentication layer built on OAuth 2.0. | ID token, authorization code, UserInfo, discovery/JWKS. | Modern web/mobile apps, enterprise or social login. |
| **OAuth 2.0** | **Authorization** framework for accessing resources on behalf of a subject or app. | Access token, scopes, authorization code, refresh token. | Apps calling APIs with granted permissions. |
| **SAML 2.0** | Exchanging XML assertions about authentication and attributes between IdP/SP. | SAML AuthnRequest, Response, Assertion, metadata. | Enterprise SSO, legacy system integrations. |

**An access token is not automatically an "ID card" for an application.** Access tokens are issued to call a specific resource with that resource's audience, scopes, and policies. In OIDC, the **ID token** is the token carrying information about the authentication event to the RP; the RP must validate the ID token per protocol before using it.

SAML and OIDC can coexist in one architecture via an **identity broker**: the broker trusts one or more upstream IdPs while acting as an IdP to downstream applications. This centralizes integration yet introduces another trust boundary: downstream apps must understand how the broker verifies identity sources, maps subjects, and forwards assurance levels.

## 4. OIDC Authorization Code flow with PKCE

A common OIDC approach for modern apps is the **Authorization Code Flow** combined with **PKCE** to mitigate authorization codes being intercepted and exchanged for tokens by another party. For web apps with backends, token exchange typically occurs between backend and IdP; public clients such as mobile apps or SPAs must protect tokens using models suited to their environment.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant R as RP / Application
    participant I as OIDC IdP
    B->>R: Open app, choose login
    R->>R: Generate state, nonce, and PKCE verifier/challenge
    R-->>B: Redirect to authorization endpoint
    B->>I: Send auth request with state, nonce, challenge
    I->>B: Authenticate (may require MFA/passkey)
    I-->>B: Redirect to callback with code and state
    B->>R: Forward code and state
    R->>R: Verify state and login transaction
    R->>I: Exchange code with PKCE verifier at token endpoint
    I-->>R: Return tokens per protocol
    R->>R: Verify ID token, issuer, audience, nonce, expiration
    R->>R: Map issuer + sub to local account
    R-->>B: Create app session and redirect to destination
~~~

**Steps to understand deeply:**

1. **Start transaction:** RP creates login state bound to the browser session. An unpredictable **state** value binds the response to the transaction, helping prevent login CSRF and unexpected responses. RP generates a secret PKCE **code_verifier** and sends the corresponding **code_challenge**. When using **nonce**, RP stores and matches the nonce in the ID token.
2. **Redirect to trusted IdP:** RP sends client ID, registered redirect URI, response type, appropriate scopes, state, code challenge, and required OIDC parameters. Redirect URIs must match registered policy; avoid open redirects and generic callbacks accepting arbitrary redirect targets.
3. **IdP authenticates user:** IdP may use password, MFA, passkey, or an existing IdP session. RP must not guess the authentication method simply because no password screen was seen.
4. **Callback receives code:** RP matches `state` against an active transaction, binds to the selected issuer/IdP, and prevents transaction reuse. **Code is a temporary value**, not an ID token, and must not be treated as identity proof prior to token exchange and validation.
5. **Exchange token:** RP sends code, redirect URI, and `code_verifier` to the exact token endpoint over TLS; confidential clients also use registered client authentication. PKCE binds the code to the party that created the challenge; **PKCE does not replace `state`** for transaction binding.
6. **Verify ID token:** verify signature using trusted keys of the issuer; match issuer, audience/client ID, expiration, expected nonce, and context checks such as `azp` if needed. Never trust a JWT just because its payload base64-decodes.
7. **Map and create session:** use the **`issuer + sub`** pair as the federated identity key (with appropriate broker rules), look up the internal record, and only then create a session. The application still enforces authorization on its own resources.

### Example of verified payload data

An OIDC ID token may carry claims similar to the following conceptual example:

~~~json
{
  "iss": "https://idp.example.org",
  "sub": "user-4f8c2",
  "aud": "portal-web",
  "exp": 1900000000,
  "iat": 1899999700,
  "nonce": "nonce-cua-giao-dich",
  "email": "lan@example.org",
  "email_verified": true,
  "amr": ["pwd", "otp"]
}
~~~

**This is an illustrative payload only, not a validly signed ID token.** An application must never take these fields from a browser-sent JSON string and treat them as authenticated. Verify the intact token, algorithm/signature, and all protocol constraints. **`sub`** identifies a subject within the issuer's scope; an identical `sub` value issued by **two different issuers** does not guarantee the same person.

**JWKS** is a set of public keys an IdP may publish for RPs to verify signatures. Fetching/updating keys must be bound to a **trusted issuer**, never arbitrarily fetched from a URL specified inside an untrusted token. Handle key rotation via trusted configuration and reject unexpected algorithms, invalid signatures, or keys unrelated to the issuer.

## 5. SAML Web Browser SSO flow

SAML 2.0 uses **XML assertions** to describe subjects, authentication events, and/or attributes. A typical **SP-initiated** flow:

1. User visits SP and initiates login. SP generates an **AuthnRequest**, saves the pending request ID, and redirects the browser to the configured IdP.
2. IdP authenticates the user. Depending on binding, IdP sends a **SAML Response** back to the SP's **Assertion Consumer Service (ACS)** via the browser.
3. SP verifies the signature on the exact trusted element per integration profile, configured issuer, and IdP key; validates **Destination**, **InResponseTo** (when required), **AudienceRestriction**, **SubjectConfirmationData** with recipient and time bounds, and other assertion conditions.
4. SP prevents replay via processed assertion/response IDs, short time windows, and binding to the initial transaction, then maps the subject to an internal user.
5. SP creates its own application session; the assertion does not replace subsequent authorization checks.

**Common SAML pitfalls:**

- **Trusting XML outside signature scope:** XML Signature is structurally complex; *signature wrapping* flaws arise if the element read by the application differs from the element whose signature was verified. Use a maintained, strictly configured SAML library—never roll your own XML/signature parser.
- **Accepting assertions meant for the wrong target:** an assertion intended for another SP or ACS must not log into this SP.
- **Skipping replay and time checks:** replayed old assertions can trigger re-login if IDs, timestamps, and response context are unchecked.
- **Blindly trusting unverified metadata:** metadata and signing certificates must come from established trusted sources; certificate updates require rotation, testing, and monitoring workflows.
- **Conflating SP-initiated and IdP-initiated SSO:** in IdP-initiated SSO, there may be no `AuthnRequest`/`InResponseTo` to match; evaluate login CSRF, replay, and compensating controls separately instead of disabling checks across the board.

OIDC and SAML differ in format, yet both require the **RP/SP to verify evidence in the context of the exact transaction and trusted partner**.

## 6. Identity mapping and safe account linking

An application account typically has an immutable internal ID, such as a user profile ID. Federation adds a **mapping table** from IdP-verified identity to that account:

~~~text
ExternalIdentity
---------------
provider_issuer      https://idp.example.org
provider_subject     user-4f8c2
local_user_id        u-00815
linked_at            <link timestamp>
~~~

With direct OIDC, the proper lookup key is usually **`(iss, sub)`**. With SAML, use a subject identifier whose semantics, scope, and durability align with the IdP/SP agreement; do not assume every `NameID` is immutable over time. IdPs may use *pairwise subject identifiers*, meaning the same user receives different `sub` values across different applications.

### Why shouldn't accounts be linked solely by email?

Emails can change, be reassigned, or follow different verification rules across IdPs. Even **`email_verified=true`** only reflects the issuer's verification statement under its own policy—**it does not prove ownership of another internal account**. Automatically merging accounts on matching email strings allows a new email holder or a weakly configured IdP to take over an existing user's data.

A safe linking workflow typically requires:

1. The user holds a **sufficiently authenticated internal session** or completes proof of ownership of the internal account.
2. The user explicitly chooses the IdP to link; the app initiates a fresh federation transaction with state/nonce and anti-replay protections.
3. After verifying the IdP response, the app checks that the external identity is not already linked to another account and confirms the linking action per risk level.
4. Store the external identifier pair and internal ID atomically, preventing concurrent requests from creating overlapping links.
5. Audit the event, notify the account owner when appropriate, and provide controlled unlinking. Prevent removing the sole login method if no other safe recovery path exists.

On **first-time login** via a trusted IdP, an application may create a new user through **Just-in-Time (JIT) provisioning** per policy. That differs from silently **attaching** a newly authenticated user to an existing account. Explicitly design handling for duplicate accounts, email changes, IdP migrations, and provider switches.

## 7. Federation does not automatically solve authorization

An IdP provides information about **who authenticated** and may emit attributes, groups, roles, or login assurance levels. The application must still decide **what that person is allowed to do**, based on its own policies and authoritative data sources.

Example: partner A and partner B both log into an order portal. Even if both authenticate through the same IdP, the API must enforce permissions on **each order belonging to the right organization**. A `"logged in"` claim or client-sent `"role=admin"` string is never sufficient to unlock all resources.

Ways to manage permissions and lifecycles:

- **Mapping IdP groups/roles:** trust only verified claims from configured sources; scope to tenant, default to least privilege, and account for propagation delays when groups change.
- **JIT provisioning:** creates profiles on first login, yet may not propagate deactivations between logins.
- **SCIM or lifecycle provisioning integrations:** syncs account creation, updates, and deactivation; it is a **provisioning workflow**, not login evidence.
- **API-level permission checks:** evaluate user, tenant, resource, and action at the point of use; never grant permissions simply because an identity passed federation.

When an IdP locks an account, **existing RP sessions may still remain valid**. If near-instant revocation is required, design short session lifetimes, state syncing, revocation hooks, or risk-based re-verification. Never assume "disabled in IdP" immediately logs the user out of all apps.

## 8. MFA, passkeys, assurance levels, and sessions

Federation delegates **authentication decisions** to the IdP, yet assurance levels across login events can differ:

- **Password alone** is vulnerable to phishing, reuse, or leaks from other services.
- **MFA with OTP** defends against leaked passwords alone, yet OTPs can still be proxied through phishing pages.
- **Passkey/WebAuthn** with origin and RP ID checks provides stronger phishing resistance when implemented and verified properly.
- **Certificates/mTLS** can assist device or service authentication; a device certificate does not prove the current user on that device is the authorized account owner.

In OIDC, claims like **`amr`** (Authentication Methods References), **`acr`** (Authentication Context Class Reference), and **`auth_time`** can help RPs evaluate step-up login requirements. Do not treat an `amr`/`acr` value as "high security" without an agreed semantic contract with the IdP and full ID token validation. In SAML, interpret **`AuthnContext`** per integration profile.

For sensitive actions such as changing login methods, updating email, linking a new IdP, withdrawing funds, or exporting data, an application can require **recent re-authentication** and appropriate assurance. An old RP session alone does not prove the account owner is still at the keyboard.

**Two separate session types:**

1. **IdP session:** lets the IdP remember the authenticated user and provide SSO across other applications.
2. **RP/SP session:** created independently by the app after verifying federation results; has its own cookie/token, TTL, CSRF protection, revocation policy, and logout behavior.

Logging out of an RP usually ends the RP session; **it does not guarantee** the IdP session or other applications' sessions also end. If single logout / front-channel / back-channel logout is used, test it thoroughly—especially under network drops, closed tabs, or receivers failing to process logout notifications.

## 9. Typical attacks and control layers

| Risk | What can happen? | Appropriate controls |
| --- | --- | --- |
| **Login CSRF / transaction confusion** | Attacker forces victim's browser to complete login into an attacker-chosen account. | Check state, transaction, session context, issuer; protect callback. |
| **Multi-IdP mix-up** | RP sends code/token to wrong endpoint or accepts an issuer other than the one selected. | Bind transaction to issuer, verify issuer/response; use static, trusted IdP config. |
| **Token substitution / audience confusion** | Using a token meant for another app or API to log into this RP. | Verify token type, issuer, audience, client, signature, and required claims. |
| **Code/assertion replay** | Replaying a previously used code or assertion. | Single-use codes, PKCE, nonce, state, cache processed SAML IDs, and check expiration. |
| **Open redirect / code leakage** | Unchecked redirect parameters leak codes/tokens to attacker sites. | Exact redirect URI registration, avoid arbitrary redirects, keep tokens out of URLs/logs. |
| **Wrongful email linking** | Matching email claim used to hijack an internal account. | Stable identity keys; verify both old and new accounts during linking. |
| **Trusting unverified roles** | Arbitrary claims or unverified input turned into admin rights. | Verify signature/source, map roles safely, and enforce API-level authorization. |
| **Compromised IdP or signing key** | Forged evidence can pass checks if the issuer itself is compromised. | IdP governance, key protection and rotation, admin RBAC, monitoring, and incident response. |
| **RP session surviving IdP deactivation** | Departed employee keeps using unexpired session. | State sync, RP revocation, reasonable TTL, re-check for sensitive actions. |
| **Weak IdP account recovery** | Attacker hijacks IdP via weak email/SMS or support workflow. | Assess IdP recovery policies, anomaly detection, and step-up verification where needed. |

**Federation security is dependency-chain security.** An RP that validates signatures correctly can still be compromised if the IdP allows weak recovery or if the RP auto-links users by email. Conversely, an IdP enforcing strong MFA will not protect data if the RP ignores `audience` or the API grants overly broad permissions.

## 10. Pseudocode: handling an OIDC callback safely

This pseudocode expresses mandatory security decisions; **it is not production-ready code**. In production, use a tested, actively maintained OIDC library.

~~~text
handleOidcCallback(request):
    transaction = findPendingLoginTransaction(request.browserSession)
    require transaction != null
    require constantTimeEqual(request.state, transaction.state)
    require transaction.notExpired
    require transaction.notConsumed

    idp = configuredTrustedIssuer(transaction.selectedIssuer)
    require responseBelongsToIssuer(request, idp, transaction)

    tokens = oidcClient.exchangeAuthorizationCode(
        tokenEndpoint = idp.tokenEndpoint,
        code = request.code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.pkceVerifier,
        clientAuthentication = configuredClientAuthentication()
    )

    claims = oidcClient.verifyIdToken(
        idToken = tokens.idToken,
        trustedIssuer = idp.issuer,
        expectedAudience = configuredClientId(),
        trustedSigningKeys = idp.trustedKeys,
        expectedNonce = transaction.nonce,
        requiredTimeAndContextChecks = true
    )

    markTransactionConsumedAtomically(transaction)

    identityKey = (claims.iss, claims.sub)
    localAccount = lookupLinkedAccount(identityKey)

    if localAccount == null:
        localAccount = applyExplicitProvisioningOrLinkPolicy(claims)
        // Never auto-claim an account solely because claims.email matches.

    require localAccount.active
    require policy.allowsLogin(localAccount, claims.authenticationContext)

    session = createFreshLocalSession(localAccount.id)
    auditWithoutTokens("federated_login_succeeded", localAccount.id, claims.iss)
    return secureSessionResponse(session)
~~~

In practice, handle failures and replay atomically to avoid accepting stale callbacks; handle IdP unavailability gracefully; configure sensible timeouts and retries; store nonces/verifiers server-side or via equivalent protection; and avoid logging authorization codes, secret states, tokens, or unnecessary PII. **`responseBelongsToIssuer`** is a security requirement enforced per protocol specifics—not an arbitrary call to a client-chosen URL or parameter.

## 11. Real-world scenario: three enterprises sharing a partner portal

A company builds an order portal for three partners A, B, and C. Each partner has its own IdP; some employees sign in via OIDC, others via SAML. The portal maintains an internal account service and an order-management API.

**Error-prone design:**

- Callback accepts tokens from any issuer whose JWKS URL resolves.
- If an email claim matches an existing account, the system attaches it immediately.
- Role `"admin"` is granted verbatim from a claim sent by any IdP.
- When an account is locked at an IdP, the RP keeps sessions alive for 60 days with no revocation path.

**Trust-boundary-aligned design:**

1. Administrators configure and approve **each issuer/entityID**, endpoint, key/certificate, and verification method per partner. The system never trusts arbitrary client-supplied issuers.
2. Every login transaction binds to the chosen IdP; OIDC or SAML callbacks undergo full protocol and anti-replay checks before mapping users.
3. The external identity table binds to internal accounts via IdP-scoped stable keys; JIT account creation and linking to existing accounts are handled as separate workflows.
4. The portal maps roles under **per-tenant** policy, applies least-privilege defaults, and enforces tenant/resource/action checks on every API call.
5. The portal manages session lifecycles independently, consumes deactivation events or lifecycle sync where available, and requires re-authentication for sensitive actions.

**Analysis question:** If two employees from two partners both have `sales@example.org` from different IdPs, should their accounts be merged? **No.** Matching email strings do not replace proof of account ownership; if merging is genuinely needed, it must go through a linking flow confirmed by the account owner.

## 12. Pre-deployment checklist for federation

- [ ] Explicit allowlist of IdPs and clear trust onboarding process; keys/metadata managed, rotated, and monitored.
- [ ] RP/SP validates protocol checks: issuer, signature, audience/recipient, expiration, transaction binding, and anti-replay.
- [ ] OIDC uses the appropriate flow, `state`, and PKCE; verifies ID token before deriving identity, protecting redirect URIs and tokens.
- [ ] For SAML, use a trusted XML Signature library and validate assertion and ACS/Response conditions.
- [ ] Identity mapping table uses stable external identifiers; never auto-merges accounts by email.
- [ ] Adding, removing, or changing linked IdPs requires proof of account ownership commensurate with risk.
- [ ] Role, tenant, and resource permissions are enforced by the application/API even after IdP authentication.
- [ ] Login assurance levels and sensitive-action re-authentication requirements have agreed semantics.
- [ ] RP sessions have TTLs, secure cookies/tokens, CSRF defense, logout/revocation, and handling for deactivated accounts.
- [ ] Tested wrong issuer, wrong audience, expired tokens, replayed code/assertion, login CSRF, key rotation/loss, and IdP downtime.
- [ ] Logs suffice for investigation without recording authorization codes, access tokens, ID tokens, passwords, or recovery codes.

## 13. Key takeaways

**Federated identity is the transfer of authentication evidence across governed trust boundaries**, not merely a login button or matching email strings. The IdP authenticates and issues evidence; the RP/SP verifies the exact issuer, recipient, transaction, and expiration; the application maps identity, issues a session, and makes its own access-control decisions. With these boundaries clearly designed, federation enables convenient SSO while reducing risks of phishing, replay, wrongful account linking, and lingering unauthorized access.
