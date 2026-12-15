# Authentication Flow in IAM: From Login Request to Valid Access Session

An **authentication flow** is the sequence of steps enabling a system to decide **whether an accessing subject proves their identity or control over a trusted authentication method**. In enterprise systems, this flow typically travels from a browser or application to an **Identity Provider (IdP)**, passes through password, passkey, MFA, or federated authentication (**Single Sign-On – SSO**), and returns to the application with verifiable authentication results.

For the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, authentication does not exist in isolation: login eligibility must rest on a **valid identity and account within the Joiner–Mover–Leaver (JML) lifecycle**. When new users join, IAM must verify them, create accounts, and enroll authenticators. When roles change, systems may need to re-evaluate risk, attributes, and permissions. When users leave, disabling accounts must be paired with handling **sessions, tokens, applications, and residual access**.

**Core takeaway:** **Successful login does not mean the user is allowed to perform every action.** Authentication answers "who is authenticating?", while authorization (**RBAC/ABAC**) answers "what may that subject do with which resource, under what conditions?".

## 1. Learning Objectives

After this lesson, you can:

1. Describe each step of an authentication flow from access request, IdP authentication, and step-up verification to establishing an application session.
2. Distinguish **identity proofing**, **account provisioning**, **authentication**, **federation/SSO**, **authorization**, and **session management**.
3. Understand the **OpenID Connect (OIDC) Authorization Code + PKCE** flow, and the roles of `state`, `nonce`, authorization codes, ID tokens, and access tokens.
4. Recognize fundamental differences between OIDC, SAML, and local login account flows.
5. Explain when MFA, step-up authentication, passkeys, and account recovery workflows are needed.
6. Analyze risks across redirects, token validation, session management, and authentication error handling.
7. Connect login outcomes to **IdP, SSO, SCIM, RBAC/ABAC**, service accounts, auditing, and **Joiner–Mover–Leaver** events.

## 2. Concepts to Distinguish Before Reading a Flow

| Concept | Question It Resolves | Example |
|---|---|---|
| **Identity proofing** | What basis exists to trust the registrant is the right individual? | Matching identity evidence against an onboarding participant |
| **Identity / account** | Which subject and account does the system manage? | `personId=P-2048` maps to `idpUserId=U-88` |
| **Provisioning** | Have accounts and groups been created/updated at the target? | SCIM creates user in CRM |
| **Authentication** | How did the subject prove control over login methods this time? | User completes authentication via passkey |
| **Federation / SSO** | How does the application trust authentication results from the IdP? | App uses OIDC, never directly collects passwords |
| **Authorization** | Is viewing or editing specific data permitted? | `finance.read.region_south` per RBAC/ABAC |
| **Session management** | How is login state maintained, bounded, and terminated? | App session cookie or time-limited token |
| **Deprovisioning** | When must permissions and login paths be revoked? | Account disabled; related sessions/tokens handled |

One person may **pass authentication** yet lack an application account because provisioning is incomplete. Another has an active account yet **fails authentication** due to MFA requirements or account lock. A third logs in yet **fails authorization** because their role prohibits viewing reports.

### 2.1. Who participates in an authentication flow?

In a web login flow via OIDC, participants typically include:

- **End user / subject:** the party wanting to use resources.
- **User agent (browser):** handles redirects and stores appropriate cookies; it is not a trusted place to keep server secrets.
- **Relying Party (RP) / client:** application asking the IdP to authenticate the user and validating the result.
- **Identity Provider (IdP) / OpenID Provider (OP):** system executing authentication, MFA policies, and issuing authentication results.
- **API / Resource Server:** component protecting data/functionality and checking access tokens alongside business permissions.
- **IAM / IGA:** system managing identities, account lifecycles, groups, entitlements, and JML state; not necessarily inline on every login request.

This division may vary across platforms. What matters is that **each party knows which data it can trust and what it must independently verify**.

## 3. A Typical Authentication Flow

A user opens an application without a valid session. The application detects login is required, sends a request to the IdP, and awaits results over a trusted protocol.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant A as App / RP
    participant I as IdP / OP
    participant R as API / resource

    U->>B: Open application
    B->>A: Request resource
    A-->>B: Redirect to IdP (state, nonce, PKCE)
    B->>I: Authorization request
    I->>U: Prompt authentication when needed
    U->>I: Prove identity (passkey/MFA...)
    I-->>B: Redirect to callback with code + state
    B->>A: Send code + state to callback
    A->>A: Verify state and initiated transaction
    A->>I: Exchange code for tokens via protected channel + PKCE
    I-->>A: ID token and related tokens
    A->>A: Validate tokens, link subject to account
    A-->>B: Create protected app session
    B->>A: Request functionality
    A->>R: Request with appropriate token if needed
    R->>R: Verify token and authorization
    R-->>A: Permitted data/function or denial
    A-->>B: Policy-compliant result
~~~

The diagram illustrates a **web server / backend-for-frontend** flow. Mobile apps or public clients have distinct token storage and trust boundaries; follow official platform and library guidance.

### 3.1. Minimal logical sequence

1. **Authentication need arises:** application detects no valid session exists.
2. **Initiate transaction:** application generates request/response correlation data and flow-protection mechanisms.
3. **Redirect to IdP:** browser navigates to the configured trusted authentication endpoint.
4. **Authenticate user:** IdP checks authenticators, account status, and policy.
5. **MFA / step-up if needed:** IdP applies strengthened controls based on risk and action.
6. **Return verifiable result:** application receives an authorization code or protocol response.
7. **Verify protocol and identity:** application validates issuer, audience, expiration, and request binding.
8. **Establish app session:** application binds session to the confirmed subject.
9. **Authorize every action:** API/data protection systems verify still-valid permissions.
10. **Maintain and terminate:** sessions, tokens, logout, timeouts, and JML events are handled per policy.

Never skip step 7 and directly trust URL parameters or unverified token payloads.

## 4. OIDC Authorization Code Flow with PKCE

**OpenID Connect (OIDC)** is an identity layer built on OAuth 2.0. In federated web logins, the **Authorization Code flow with PKCE** is an essential pattern: the browser receives a **short-lived, single-use authorization code**, while code-to-token exchange occurs per client requirements and appropriate protections.

**OAuth 2.0 by itself is a client authorization framework, not automatically a user login protocol.** For the problem of "an application verifying who the user is," OIDC adds the **ID token** and identity verification rules.

### 4.1. Initiating the authorization request

The application creates transaction values:

| Value | Role |
|---|---|
| `client_id` | Client identifier registered with the IdP |
| `redirect_uri` | Registered and controlled callback endpoint |
| `response_type=code` | Requests an authorization code |
| `scope=openid` | Indicates an OIDC request; may include permitted scopes |
| `state` | Binds response to initiated transaction, helping defend against CSRF/mix-up by design |
| `nonce` | Value binding the ID token to the OIDC authentication transaction when used |
| `code_challenge` | Value derived from the transaction's secret verifier to protect code exchange |
| `code_challenge_method=S256` | Specifies SHA-256 PKCE transformation |

An illustrative request; strings are shortened and **are not secure values for literal reuse**:

~~~http
GET /authorize?response_type=code
    &client_id=portal-app
    &redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback
    &scope=openid%20profile
    &state=RANDOM_STATE_PER_LOGIN
    &nonce=RANDOM_NONCE_PER_LOGIN
    &code_challenge=DERIVED_S256_CHALLENGE
    &code_challenge_method=S256
~~~

In real HTTP, GET parameters are encoded on a **single valid URL**; line breaks are used here for readability.

Applications must generate **sufficiently random, per-transaction** `state`, `nonce`, and `code_verifier`, storing them in an appropriately protected context rather than using fixed strings as in this document. `redirect_uri` must be controlled via exact registration; never accept an arbitrary return URL from user input.

### 4.2. Authentication at the IdP

The IdP may already hold a valid session, so it **does not necessarily prompt the user to re-enter credentials**. If no session exists or policy requires, the IdP authenticates using an allowed method:

- Password combined with MFA in environments still using passwords.
- Passkey/FIDO2/WebAuthn with public-key cryptography.
- Hardware security keys or other strong authentication methods.
- Additional authentication when resources/actions demand higher assurance.

The IdP must also inspect account state and active policy signals: disabled, locked, risk, device, network, enrolled authenticators, and timing conditions. **An account created during Joiner before its effective date** should not open work resource access merely because the record exists.

### 4.3. Returning the authorization code to the application

After processing, the IdP redirects the browser to the registered callback, typically with **`code` and `state`**. The application must verify `state` against the pending transaction, check for errors, and proceed only when all conditions are met.

An authorization code:

- Is a short-lived intermediate result.
- Is bound to client/redirect and transaction per protocol rules.
- Is neither an access token nor an ID token.
- Must be exchanged through a suitably protected workflow, never stored as a long-lived session token.

### 4.4. Exchanging the code for tokens

The application calls the token endpoint over a protected connection, supplying the `code_verifier` matching the sent `code_challenge`. Confidential clients must also perform client authentication per configuration and applicable specs; public clients cannot keep client secrets secure like a server.

~~~http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=RECEIVED_ONE_TIME_CODE
&redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback
&client_id=portal-app
&code_verifier=ORIGINAL_PRIVATE_VERIFIER
~~~

This is an **illustrative request shape**, omitting client authentication, transport security, and full implementation details. Applications should use **vetted OIDC/OAuth libraries** rather than hand-rolling cryptography and token handling.

### 4.5. Validating the ID token before creating a session

The ID token is protocol evidence of the authentication event and associated claims. The application must validate per OIDC and IdP configuration:

- Signature/token validation using allowed keys and algorithms; never blindly trust the algorithm header asserted by the token.
- `iss` – issuer must match the configured trusted issuer.
- `aud` – audience must contain the appropriate client; inspect `azp` when the spec requires.
- `exp`, `iat`, and related time bounds per policy.
- `nonce` – matches the transaction value if required and used.
- Authentication strength/recency claims such as `auth_time`, `acr`, `amr` **when policy genuinely requires them and the IdP supports them with agreed semantics**.

A decoded payload might look like this:

~~~json
{
  "iss": "https://idp.example.test",
  "sub": "user-8fd2",
  "aud": "portal-app",
  "exp": 1790003600,
  "iat": 1790000000,
  "nonce": "RANDOM_NONCE_PER_LOGIN",
  "amr": ["fido"]
}
~~~

This is **an illustrative payload only**, unsigned and **cannot be used to log in**. JSON resembling a valid token proves nothing without protocol verification.

**Subject identification:** Typically use the **`(iss, sub)` pair** to map users in OIDC. Never treat email, full name, or avatar as immutable identifier keys; such attributes can change, lack uniqueness, or remain unverified in ways the application expects.

### 4.6. Access tokens are for APIs, not a replacement for ID tokens

| Type | Used For | Should Not Be Defaulted For |
|---|---|---|
| **Authorization code** | Exchanging for tokens in a protected transaction | Calling APIs directly |
| **ID token** | RP validating authentication event details and subject | Acting as a bearer token calling APIs merely because it contains `sub` |
| **Access token** | Accessing resource servers per audience/scope/rules | Fully proving user identity to every application |
| **Refresh token** | Requesting fresh tokens when client is authorized and policy permits | Maintaining indefinite sessions or sharing across multiple apps |
| **Session cookie** | Maintaining one application's session | Bypassing current authorization checks |

APIs must validate access tokens for **correct type, correct issuer, correct audience, and active validity**, and enforce authorization policies at the endpoint/resource. Access tokens may be JWTs or opaque tokens depending on architecture; do not assume every token is client-decodable.

## 5. Authentication, SSO, and Application Permissions Are Separate Layers

Suppose Minh successfully logs in at the IdP. The CRM application may encounter three scenarios:

1. **Account exists and has sufficient permissions:** CRM maps subject to account, confirms role/scope, and allows action.
2. **No CRM account yet:** IdP authenticated successfully, yet SCIM/API has not created the user, or JIT provisioning is disallowed/failed. This is a **provisioning or account mapping** error, not a password error.
3. **Account exists but lacks permissions:** CRM identifies Minh properly yet denies opening data from another region. This is an **authorization** decision under RBAC/ABAC.

Therefore:

~~~text
Identity proofing -> Identity / account
                           |
                           v
                    Authentication
                           |
                           v
                   Federation / SSO
                           |
                           v
                    App session
                           |
                           v
              Authorization at API
               RBAC + ABAC + policy
                           |
                           v
                  Authorized action
~~~

Maintain **distinct status messages** for different failures. If a user passed SSO yet lacks a CRM account, do not prompt them to change their password as a default remedy.

## 6. Authentication Methods and the Role of MFA

An **authenticator** is the factor/method enabling a user to prove control over the identity bound to an account. **Multi-Factor Authentication (MFA)** uses multiple factors from independent groups per applied assurance criteria; entering the same password twice is not MFA.

| Factor Group | Example | Risks/Limits |
|---|---|---|
| **Something you know** | Password, PIN in appropriate context | Vulnerable to phishing, reuse, or leaks |
| **Something you have** | Security key, cryptographic key device, authenticator app | Device can be lost or hijacked; phishing resistance varies |
| **Something you are** | Biometrics used to unlock appropriate authenticator | Error rates, privacy; usually not a credential sent directly to server |

A passkey using **WebAuthn/FIDO2** can combine a device-held private key with on-device user verification (PIN/biometric per authenticator mechanism), supporting phishing-resistant authentication through **origin** binding. Evaluate passkey type, device protection, and sync/recovery policies; do not assume every market method shares identical assurance.

### 6.1. MFA and phishing resistance

Not all forms of MFA resist phishing equally:

- **Passkey/FIDO2/WebAuthn** carries origin-binding and cryptographic challenge properties, typically reducing risks of entering codes on fake pages.
- **TOTP** is a time-based one-time code that users can still be tricked into typing on spoofed pages or relayed.
- **SMS OTP** carries risks around number porting, SIM-swap, channel hijacking, and phishing; suitability depends on requirements.
- **Push notifications** can be attacked via repeated flooding or tricking users into confirming; context-binding/confirmation mechanisms reduce risk depending on implementation.

**Choose methods by assurance level and risk**, not merely by how many times users must interact. Consider accessibility, hardware, lost-authenticator workflows, and support responsibilities.

### 6.2. When to require step-up?

**Step-up authentication** demands extra or fresher authentication evidence before performing sensitive actions. Examples:

- Logging in from an unmanaged device or high-risk context.
- Accessing particularly sensitive financial data.
- Changing authenticators, recovery details, or passwords.
- Granting/revoking privileges, creating long-lived credentials.
- Executing production operations or approving high-risk business workflows.

Step-up **does not self-grant permissions**. The user must both meet strengthened authentication requirements **and hold valid entitlements** for that action.

## 7. Session Management After Login

After completing authentication, applications typically create a **local session** bound to the subject, authentication state, and relevant context. That session may exist independently of the IdP's login cookie.

### 7.1. Session cookies for web applications

For web apps, a common approach is server-managed session cookies. Protective attributes to consider:

- `Secure`: cookie transmitted only over suitably protected connections.
- `HttpOnly`: restricts JavaScript access to cookies; does not replace XSS defenses.
- `SameSite`: helps mitigate certain cross-site request risks; CSRF protections are still needed where applicable.
- Reasonable `Path`/`Domain`, expiration, and cookie scope bounds.
- Regenerate/rotate session identifiers when transitioning from unauthenticated to authenticated to reduce **session fixation** risk.
- Invalidate server-side sessions upon logout/revocation, if architecture supports.

Avoid `localStorage` as a default choice for storing sensitive web app tokens if architecture offers safer mechanisms. Token storage design must evaluate XSS, CSRF, OS, and client models.

### 7.2. Timeouts and authentication recency

Policies may specify:

- **Idle timeout:** session expires after sufficient inactivity.
- **Absolute timeout:** session expires after a maximum duration regardless of activity.
- **Reauthentication:** requires re-authenticating if too stale or before sensitive actions.
- **Session concurrency and device policy:** govern concurrent sessions or devices by risk.

No single timeout threshold fits every organization. Balance resource sensitivity, shared-device risk, recoverability, and user experience.

### 7.3. Logout does not always revoke everything

A user clicking logout in one app may only clear **that application's session**, while sessions at the IdP and other apps persist. Some protocols support federated logout flows, though capability, scope, and immediacy vary by platform.

At Leaver, **"single logout" cannot substitute for privilege revocation**. Address accounts, sessions, refresh tokens, live access tokens, personal tokens, and related API keys.

## 8. SAML Authentication Flow: Differences from OIDC

Not every enterprise app supports OIDC. **SAML 2.0** is common in some SSO ecosystems and uses XML messages/assertions per configured profiles.

Conceptual **SP-initiated SAML** flow:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant SP as Service Provider (app)
    participant IDP as SAML IdP

    U->>B: Open application
    B->>SP: Request resource
    SP-->>B: Redirect with AuthnRequest
    B->>IDP: Send authentication request
    IDP->>U: Authenticate / MFA if needed
    IDP-->>B: SAML Response
    B->>SP: Submit Response to ACS
    SP->>SP: Verify signature, issuer, conditions,\nrecipient, audience, request correlation
    SP-->>B: Establish local session if valid
~~~

In SAML, the **Service Provider (SP)** must never trust an assertion solely because XML contains a plausible username. It must verify signatures and signed element placement via safe libraries, issuer, audience, recipient/destination, `NotBefore`/`NotOnOrAfter` timestamps, `InResponseTo` where applicable, replay protection, and proper subject mapping.

Brief comparison:

| Aspect | OIDC | SAML |
|---|---|---|
| Typical focus | Modern web protocol login; paired with OAuth 2.0 | Enterprise SSO via assertions |
| Identity message | ID token and claims per OIDC rules | SAML assertion inside Response |
| Callback endpoint | Client Redirect URI | SP Assertion Consumer Service (ACS) |
| Key validations | `iss`, `aud`, signature, timestamps, `nonce` where applicable, transaction state | Signature, issuer, audience, recipient, timestamps, correlation, and replay |
| Application session | Managed by application | Managed by SP |
| App account creation | SCIM/API or JIT if supported | SCIM/API or JIT if supported |

**Neither OIDC nor SAML alone solves all provisioning, deprovisioning, or authorization.** Protocol selection must align with integrated systems and policy, using vetted libraries.

## 9. Conditional Access and Contextual Authentication Decisions

An IdP can require extra MFA or block login based on:

- Account status from IAM/HR sources.
- Managed device status or device trust level.
- Available authentication methods and required assurance level.
- Anomalous activity signals: login velocity, session changes, credential risk.
- IP address, network, and inferred geolocation info.
- Sensitivity of the application and action.
- Time policies or role privilege levels.

**Official work location** (confirmed by HR or work processes) differs from **location inferred from session IP**. VPNs, proxies, and geolocation inaccuracies can generate false signals. Never auto-modify `workLocation` or regional data permissions merely because a user connects from another network.

Simplified flow:

~~~mermaid
flowchart TD
    A["Authentication request"] --> B{"Account/engagement<br/>still valid?"}
    B -->|No| X["Deny and audit"]
    B -->|Yes| C["Evaluate method and<br/>contextual policy"]
    C --> D{"Authentication requirements<br/>satisfied?"}
    D -->|Not yet| E["Prompt MFA / step-up<br/>or compliant option"]
    E --> F{"Succeeded?"}
    F -->|No| X
    F -->|Yes| G["Valid authentication outcome"]
    D -->|Yes| G
    G --> H["Application validates outcome"]
    H --> I["Check RBAC/ABAC authorization<br/>at resource"]
    I --> J{"Permitted?"}
    J -->|Yes| K["Allow within scope"]
    J -->|No| Y["Deny action"]
~~~

Do not treat risk checks or MFA as substitutes for checking **roles, attributes, separation of duties, and JML status** in the application.

## 10. Authentication Flow in Joiner–Mover–Leaver

### 10.1. Joiner: creating accounts and enrolling authentication methods

A new hire's flow may include:

1. HR or authoritative source emits an approved Joiner event.
2. IAM confirms identity proofing per policy, binding a stable identity.
3. Account is created in the IdP with proper status and effective milestone.
4. User activates account via a protected channel, enrolling a passkey/security key or suitable MFA.
5. Applications receive account/groups via SCIM/API or other integration mechanisms.
6. At the effective milestone, the user runs the authentication flow.
7. Applications validate tokens/assertions and enforce authorization per approved entitlements.

If pre-creating accounts before start date, systems may permit limited onboarding tasks per policy, yet **must never inadvertently open work resource access before the valid timestamp**.

### 10.2. Mover: roles change even though subject stays the same

For example, someone moves from Sales to Finance. `sub` at the IdP may stay unchanged, so the user **continues authenticating successfully** with the same authenticator. That does not mean old Sales permissions should remain usable.

IAM must update groups/attributes and effective permissions; applications check permissions on subsequent requests. Evaluate **tokens/sessions with stale claims, role caches, direct grants, and update latency**, especially when removing sensitive permissions.

If the new role carries special privileges, the organization may require step-up or enrolling stronger methods, yet permissions must still be granted/checked separately per policy.

### 10.3. Leaver: stopping both new logins and residual access

When someone leaves or a contract expires, typically one must:

- Mark no longer eligible at the source and IAM system.
- Disable or restrict the account at the IdP per policy.
- Revoke entitlements at target apps via SCIM/APIs and fallback processes.
- Handle IdP sessions, app sessions, refresh tokens, personal tokens, API keys, and related credentials within technical capabilities.
- Reconcile **actual access capability** at mandatory targets, rather than only looking at `disabled` status.
- Record timestamped evidence and outcomes, tracking sync failures or residual access.

**Specifically:** If self-contained access tokens have been issued and APIs accept them until expiry without checking fresh status, disabling the IdP or revoking refresh tokens **may not immediately invalidate those tokens**. Policy must define time limits and suitable blocking measures.

### 10.4. Rejoiner and account restoration

A returning individual may still have an old identity and account. IAM must confirm **the right subject, new relationship, authenticator status, recovery, and entitlements** before re-enabling. Never unconditionally restore all roles, sessions, or tokens held prior to Leaver.

## 11. Authentication for Service Accounts and Workloads

**Service accounts and workload identities** are not humans logging in via browsers. Therefore, never force non-interactive jobs to use push MFA or share employee passwords.

Common models include:

| Model | Example | IAM Notes |
|---|---|---|
| **Workload identity / federation** | Cloud job obtains identity from runtime environment and trust relationship | Authenticate workload, verify issuer/audience and scope |
| **OAuth 2.0 Client Credentials** | Backend service gets access token to call an API | Client authorization, not user login |
| **Mutual TLS / certificate** | Service proves possession of private key | Manage cert lifecycle, ownership, and revocation |
| **Platform managed identity** | Workload uses cloud-managed identity | Avoid static secrets where platform allows |
| **Static API key/secret** | Legacy integration uses a key to call API | Track owner, scope permissions, rotate, and monitor |

Conceptual **client credentials** illustration:

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload / service
    participant T as Authorization Server
    participant A as API

    W->>T: Authenticate client, request token per allowed grant
    T->>T: Verify client identity, policy, and scope
    T-->>W: Access token for matching audience/scope
    W->>A: Call API with access token
    A->>A: Validate token and workload policy
    A-->>W: Permitted response or denial
~~~

Never use this result to assert a **specific human logged in**. Every service account needs a **workload ID, service owner, permission scope, credential lifetime, and revocation workflow**. When an operator leaves, assess whether they accessed secrets, transfer administration rights, and rotate/revoke credentials per risk, without **recklessly deleting machine accounts serving production**.

## 12. Common Failures in Authentication Flows

| Symptom | Likely Cause | What to Inspect |
|---|---|---|
| User loops endlessly between IdP and app | Misconfigured callback/cookie, session, clock, issuer, or policy | Redirect transaction, cookies, IdP/RP logs without exposing tokens |
| `invalid_state` at callback | Lost transaction, inconsistent session cookie, or CSRF indicator | Request–response binding, cookie scope, multi-tab handling |
| `invalid_grant` on code exchange | Code expired/used, wrong verifier, mismatched redirect/client | Check PKCE config, transaction, and token request |
| IdP login succeeds yet app reports missing user | Provisioning/SCIM or account mapping failure | Inspect target user, `(iss,sub)`, and sync state |
| ID token rejected | Wrong issuer/audience, signature, timestamps, or nonce | Check trust/config; never disable validation |
| User prompted for MFA repeatedly | Session policy, browser cookies, shifting context | Analyze root cause; never blindly remove MFA |
| User lacks MFA device | Lost authenticator | Re-verified recovery flow, replace old credential |
| Login succeeds yet API returns 403 | Missing entitlement or ABAC condition | Check role, scope, resource, and API policy |
| Transferred user still sees old data | Token/claim cache, old groups, or direct grants | Reconcile effective permissions and sessions/tokens |
| Departed user still uses API token | Independent token or unchecked status | Revocation/status check, token expiry, API verification |
| Service account fails after secret change | Workload lacks new credential | Rotation plan, config, health check |
| SAML assertion rejected | Audience, recipient, signature, clock, or correlation | Verify profile, metadata, and safe logs |

**Distinguishing 401 and 403 by application design:** 401 typically indicates the request lacks valid authentication/credentials; 403 typically indicates the request was understood yet forbidden. Not every system uses identical messages, so inspect protocol states and corresponding logs.

### 12.1. Error messages that avoid leaking unnecessary data

On public surfaces, avoid returning messages that reveal **whether an email exists in the organization** or expose internal policy structures. For authenticated users permitted to see context, apps can indicate **pending approval, unprovisioned account, or contacting support** at an appropriate detail level.

Never log passwords, raw tokens, OTP codes, or client secrets. For technical errors, use a **correlation ID**, error category, processing step, and non-sensitive context for tracing.

## 13. Threats and Controls by Step

| Step/Object | Threat | Design Controls |
|---|---|---|
| Login page | Phishing, fake IdP, credential stuffing | Trusted IdP, passkey/FIDO2 where suitable, login defense/rate limiting |
| Transaction initiation | CSRF, login mix-up, open redirect | `state`, request binding, registered redirect URIs, issuer validation |
| Authorization code | Stolen or injected code | PKCE, short-lived/single-use code, client/redirect checks |
| ID token | Forged token, wrong issuer/audience, replay | Verify signature, `iss`/`aud`/`exp`/`nonce`, and protocol checks |
| API access token | Wrong-audience or expired token usage | Verify token type, audience, validity, scope, and authorization |
| Session cookie | Session fixation, XSS, CSRF, session theft | Secure/HttpOnly/SameSite, session rotation, CSRF defense, CSP/XSS controls |
| MFA | OTP phishing, push fatigue, SIM swap | Strong authenticators, confirmation context, protected recovery |
| Account recovery | Attacker hijacks reset flow | Verify requester, audit logs, and inspect sensitive events |
| Provisioning | Login works yet target user gets wrong role | SCIM/API readback, mapping, and least privilege |
| Leaver | Live sessions/tokens or unrevoked local accounts | Multi-system deprovisioning, revocation, effective-access reconciliation |
| Workload | Long-lived secrets stolen from code/logs | Workload identity, secrets manager, narrow scopes, rotation, and auditing |

No single control stops every risk. For instance, **PKCE protects authorization code exchange**, yet **does not replace ID token validation or XSS protection** inside the application.

### 13.1. Preventing replay and token misuse

Authorization codes are single-transaction and short-lived. ID tokens and access tokens must be handled according to type, audience, and channel. For stealable tokens, extra controls such as reasonable lifetimes, revocation/status checks, or proof-of-possession where platform-supported help reduce risk.

Never put tokens in URLs, logs, or analytics tools without controlled justification. Never display full tokens to end users on authentication errors.

### 13.2. Do not skip permissions at the resource server

An API receiving a valid access token **still must decide whether the specific request is allowed**. For example, a `reports.read` scope may be one condition yet insufficient to view **another region's reports**. The API must use RBAC/ABAC and trusted data sources to verify effective scope.

## 14. Illustrating Safe Callback Handling in Pseudocode

The example below **is not a complete authentication library**. Placeholder functions represent vetted components; the goal is showing **control ordering**, not encouraging custom cryptography.

~~~python
def oidc_callback(request, transaction_store, oidc_client, iam):
    # Transaction must have been initiated and securely stored beforehand.
    tx = transaction_store.get_for_current_browser_session()

    if tx is None or tx.is_expired:
        return deny("LOGIN_TRANSACTION_NOT_FOUND")

    if not constant_time_equals(request.query.state, tx.state):
        return deny("INVALID_STATE")

    if request.query.error:
        return handle_authentication_error_safely(request.query.error)

    if not request.query.code:
        return deny("MISSING_AUTHORIZATION_CODE")

    tokens = oidc_client.exchange_code(
        code=request.query.code,
        redirect_uri=tx.registered_redirect_uri,
        code_verifier=tx.code_verifier
    )

    # validate_id_token performs full OIDC validation:
    # signature, issuer, audience, timestamps, nonce, and related conditions.
    claims = oidc_client.validate_id_token(
        tokens.id_token,
        expected_nonce=tx.nonce
    )

    # Never map accounts solely by email or display name.
    user = iam.find_identity_by_issuer_and_subject(
        issuer=claims.iss,
        subject=claims.sub
    )

    if user is None or not iam.is_login_allowed_now(user):
        return deny("ACCOUNT_NOT_ELIGIBLE")

    transaction_store.consume(tx)
    session = create_new_protected_application_session(user.id)

    return redirect_to_internal_allowed_destination(session)
~~~

Checks omitted in this simplified example may include **client authentication, flow verification and anti-mix-up, endpoint discovery/redirect safety, transaction storage, timeouts, exception handling, cookies/CSRF, multi-tab logins, and authentication assurance policies**. Vetted standard libraries should handle complex protocol rules.

**Notable point:** `find_identity_by_issuer_and_subject` links the right subject, while `is_login_allowed_now` reflects IAM/JML state. Both differ from **checking entitlements for each operation at the API** after the session is created.

## 15. Practice Scenario: Employee Transfers Departments While Keeping an Old Session

**Context:** Thu works in Sales, permitted to view Northern region customer data. On Oct 01, Thu transfers to Finance. HR updated her role and the IdP updated her groups. Thu still has a report tab open from last week and holds an unexpired access token.

### If the system only checks at login

Thu can continue viewing old Sales data until the session/token expires if the app trusts only claims issued at the earlier login. This creates **post-Mover residual access**, even though HR events and IdP groups are accurate.

### Sound design

1. IAM recalculates permissions for the Finance role and revokes now-invalid Sales access.
2. IdP/SCIM/APIs sync groups and accounts to applications; errors are tracked.
3. Applications/APIs enforce current authorization policy on every protected action; include mechanisms to refresh or invalidate entitlement caches within risk bounds.
4. For sensitive permissions, the organization may require session refresh/revocation or account status checks rather than waiting for tokens to expire if beyond policy limits.
5. Thu can view Finance data per her role, without retaining Sales access via stale sessions.
6. Systems log the Mover event, granted/revoked permissions, and reconciliation evidence at the application.

**Lesson:** The authentication flow may remain valid for a subject while **authorization has changed**. Never bind all permissions to one authentication event and treat them as permanent.

## 16. Practice Scenario: Leaver with Residual Sessions and Tokens

**Context:** Binh, a contractor on Project A, finishes his contract at 18:00. IAM disables the IdP on schedule. However, Binh retains an active session in the source-code app and a personal access token accessing APIs.

A sound remediation plan requires:

1. Confirm the Leaver event originates from the authoritative contract/sponsor source, with right identity and effective timestamp.
2. Identify all target accounts, groups/roles, and direct grants tied to engagement A.
3. Disable accounts/revoke entitlements via IdP, SCIM/APIs, and non-directly-integrated systems.
4. Handle local sessions and personal access tokens per system capability; determine **remaining token lifetimes** and risk limits.
5. Check permissions at repositories and APIs, rather than inspecting only `active=false` in the IdP.
6. Perform readback reconciliation, record results/exceptions, and close Leaver only once mandatory criteria pass.

If Binh retains another valid engagement B, IAM must determine **which permissions belong to A and which to B**. Never blindly delete B's access just because Project A ended; nor keep A's access because the overall account stays active.

## 17. Observability and Auditing of Authentication Flows

A login event should support investigations, operations, and proof of policy enforcement, yet **never expose secrets**.

| Data Category | Examples to Retain | Avoid Storing |
|---|---|---|
| **Transaction** | Correlation ID, timestamp, client ID, outcome | Raw authorization codes, access tokens |
| **Subject** | Internal ID, properly managed issuer/subject | Raw identity documents if unneeded |
| **Method** | Authentication type or assurance level per policy | OTPs, PINs, passwords, secret keys |
| **Policy** | MFA/step-up decision, reason at appropriate granularity | Sensitive details exposing defense logic |
| **Session** | Protected/hashed reference session ID and state | Usable session cookies |
| **Application** | Success/failure, mapping and provisioning errors | Client secrets, raw refresh tokens |
| **JML** | Account active/disabled, related events, effective date | Copies of full HR records |
| **Authorization** | Resource/action, allow/deny decision, policy version | Sensitive business data unneeded in logs |

### 17.1. Suggested metrics

- **Authentication success rate:** percentage of valid requests completed; segmented by method, app, and failure reason.
- **MFA/step-up completion rate:** percentage of users completing policy controls without bypassing mandatory factors.
- **Time to authenticate:** measures experience latency, separating IdP, app, network, and user delays.
- **Account-provisioning mismatch:** IdP login succeeded yet application lacks account or mapping.
- **Session/revocation lag:** time from revocation event until sessions/tokens cease allowing access within scope.
- **Failed or risky authentication:** analyze suspicious signals and false alarms rather than evaluating raw event counts.
- **JML authentication exceptions:** ineligible Joiners logging in, Movers holding old roles, Leavers retaining residual paths.

Never set a single **SLA or MFA bar** across all applications without evaluating risk and policy. Experience metrics must be read alongside **effective-permission, audit, and revocation** metrics.

## 18. Self-Check Exercises

### Question 1 — OIDC authentication succeeds yet API returns 403

A user completes passkey login and the app validates a valid ID token, yet the reports API returns 403.

**Why?** Login proves the session belongs to a subject, yet the API must check an **API-scoped access token and business permissions** per RBAC/ABAC. The user may lack the role/data scope; do not automatically assume 403 is a passkey failure.

### Question 2 — Receiving code without checking `state`

An app receives a callback with an authorization code and immediately exchanges it for tokens without checking the initiated transaction.

**What is the risk?** It breaks request–response binding, introducing CSRF/login injection or mix-up risks depending on configuration. Must handle `state` and transaction/protocol binding measures via vetted libraries.

### Question 3 — Making `aud` pass "by disabling validation"

An ID token issued by an IdP for `client-A` is rejected by `client-B` due to wrong audience. An operator proposes turning off validation.

**Should you?** No. Audience identifies the intended token recipient; disabling checks enables token substitution. Fix client/protocol configuration and retest rather than downgrading security.

### Question 4 — User changes role yet keeps old permissions

HR and IdP updated the role, yet the user refreshes an old tab and still sees previous data.

**What to check?** Effective app permissions, group/claim caches, access tokens and sessions, direct grants, how the API enforces RBAC/ABAC, and defined revocation limits.

### Question 5 — Is disabling the IdP enough on Leaver?

An employee is disabled at the IdP, yet an app retains an unexpired local session and personal token.

**Conclusion?** Insufficient. Must check accessibility and address sessions/tokens/credentials in Leaver scope, performing readback at the application.

### Question 6 — Should backend jobs log in using human user accounts?

A nightly job needs to call an API, so the ops team wants to put an employee password into configuration.

**Better choice?** Use a workload identity/service account with a clear owner and machine-to-machine mechanisms such as client credentials, managed/workload identity, or platform primitives; protect and restrict access rather than sharing human passwords.

### Question 7 — Do passkeys replace authorization completely?

A user logs in with a strong-authentication passkey. May they view every data table?

**Conclusion?** No. Strong authentication builds trust in who logged in; **data access permissions remain governed by RBAC/ABAC, conditions, and JML state**.

## 19. Authentication Flow Design and Review Checklist

- [ ] **Identity source:** Has the identity been sufficiently verified and bound to the right account?
- [ ] **JML status:** Is the account/engagement active; are early Joiners or Leavers blocked from unauthorized access?
- [ ] **Protocol:** Are OIDC/SAML configured with accurate trust boundaries, issuers, clients, redirects/ACS, algorithms, and vetted libraries?
- [ ] **Transaction flow:** Are `state`, `nonce`, PKCE, and correlation handled where applicable; are codes never misused as session tokens?
- [ ] **Result verification:** Are signature, issuer, audience, timestamps, request correlation, and token/assertion rules validated?
- [ ] **Subject mapping:** Are stable identifiers used (e.g., `iss` + `sub`), rather than binding solely by email?
- [ ] **MFA:** Do policies match methods to risk; are step-up and secure recovery supported?
- [ ] **Sessions:** Are cookies/sessions protected; are timeouts, logout, reauthentication, session fixation, and CSRF addressed?
- [ ] **APIs:** Do resource servers validate audience-appropriate access tokens and enforce RBAC/ABAC per action?
- [ ] **Provisioning:** When IdP login works yet app accounts/groups are missing, are accurate errors reported; do SCIM/APIs perform readback?
- [ ] **Mover:** Are stale permissions/claims, caches, and sessions handled when roles, projects, or sites change?
- [ ] **Leaver:** Are login paths, sessions, tokens, and related credentials blocked/revoked within scope and time bounds?
- [ ] **Service accounts:** Do workloads avoid human passwords; do they have owners, dedicated identities, least privilege, and credential lifecycles?
- [ ] **Auditing:** Are correlation IDs, decisions, timestamps, methods, and safe logs captured without secrets?
- [ ] **Experience:** Do users know next steps when MFA fails, accounts are unprovisioned, or app access is denied?
- [ ] **Final evidence:** Have actual login outcomes and effective access been verified at required systems?

**Remember:** An **authentication flow** is the process of proving control over an identity during a login event and establishing a trusted basis for an application session. A reliable IAM flow must **validate OIDC/SAML messages, enforce appropriate authentication policies, protect sessions/tokens, and bind the right identity–account pair**. Simultaneously, systems must continue checking **RBAC/ABAC authorization** and responding to **Joiner–Mover–Leaver** events, so valid accounts access only authorized duties and stale privileges do not persist after roles or employment relationships end.
