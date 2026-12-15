# Enforcing MFA Across Web, Mobile Apps, APIs, and Legacy Flows

An organization has enabled multi-factor authentication (MFA) at its centralized login portal. Employees accessing the web must use a passkey or a password plus a verification code. However, the mobile app retains old sessions, an API accepts long-lived access keys, and a legacy email system still allows sign-in with application passwords. **Having MFA at one login door does not mean every access path is protected.**

The challenge of **identity system integration** is maintaining consistent authentication requirements across environments with different protocols, sessions, and subject types: web browsers, mobile apps, user-called APIs, automated services, and legacy systems. Each place must distinguish **who was authenticated, by which method, at what time, and for which resource and action**, and then decide whether to accept that evidence or require additional authentication.

This lesson belongs to the multi-factor authentication module, aiming to understand the nature of MFA and related factors. The content covers **general information security**, independent of any specific programming language or product.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace the path of identity and authentication evidence across the **Identity Provider (IdP)**, web apps, mobile apps, APIs, and legacy systems.
2. Distinguish **logged in**, **used MFA**, **meets required assurance**, **authorized for an action**, and **holding a valid token/session**.
3. Understand the roles of **OIDC/OAuth 2.0, SAML, session cookies, ID tokens, access tokens, refresh tokens**, and the limits of each piece of evidence.
4. Design secure web and mobile flows, including **authorization code + PKCE**, callback protection, and session storage.
5. Identify where APIs must verify permissions and authentication levels; distinguish **user-delegated APIs** from **service-to-service** flows without a human present.
6. Detect **MFA bypass paths** via Basic Authentication, application passwords, legacy protocols, API keys, and direct access bypassing gateways.
7. Design consistent **step-up**, authentication lifetimes, fallback/recovery policies, refresh handling, and session revocation.
8. Build a multi-channel test matrix, defining verification evidence and safe rollout conditions.

## 2. Start from Trust Boundaries, Not the Login Screen

A typical deployment includes these components:

| Component | Role | Security Responsibility |
| --- | --- | --- |
| **User / authenticator** | Supplies password, OTP code, passkey, security key, or other evidence | Controls the authenticator and responds to legitimate prompts |
| **IdP / Authorization Server (AS)** | Authenticates identity, applies policy, and issues assertions/tokens | Verifies factors, manages auth sessions, and represents results reliably |
| **Web app / Relying Party (RP)** | Provides UI and consumes IdP authentication results | Verifies login results, maintains sessions, and requests step-up when needed |
| **Mobile app** | Native app running on the user's device | Uses proper authorization flows, protects tokens, never self-asserts MFA |
| **API / Resource Server** | Serves data and executes business operations | Verifies access tokens, permissions, auth context, and per-endpoint policy |
| **Gateway / reverse proxy / broker** | Intermediary controlling one or more access paths | Ensures direct paths or other protocols cannot bypass policy |
| **Legacy system** | Application/protocol lacking modern support | Must be upgraded, safely wrapped, or governed by explicit exceptions |

~~~text
                 User and authenticator
                              |
                +-------------+-------------+
                |                           |
             Browser                    Mobile app
                |                           |
                +--------> IdP / AS <-------+
                              |
                   Auth + MFA + policy
                              |
          +-------------------+-------------------+
          |                   |                   |
     Web RP / BFF         Access token        SAML / broker
          |                   |                   |
          v                   v                   v
      Web session         API / service       Legacy system
                              |
                     Verify permissions and
                     required auth level
~~~

**Every arrow crosses a trust boundary.** An application or API must not trust an “MFA enabled” label sent by the client, nor treat every token issued by the IdP as automatically reflecting a recent MFA event.

## 3. Five Mandatory Questions at Every Policy Enforcement Point

Before granting access to a resource, the system must have sound answers to:

1. **Who is the subject?** Human user, service account, or automated job? Does the identifier belong to the right tenant/scope?
2. **Where did the evidence come from?** Which IdP/AS issued it, which app received it, which key/signature protects it, and what result was actually verified?
3. **What is the authentication level?** Is there evidence of MFA, phishing resistance, user verification, or policy-required device posture?
4. **When did authentication occur?** Is it sufficiently *fresh* for a sensitive action, or merely an older session or refresh token?
5. **What is the subject allowed to do?** Does the token carry the right audience, scope/permissions, purpose, and business conditions?

**Authentication differs from authorization.** A user may pass MFA yet lack permission to delete someone else's account. An API may receive a valid token that still **lacks sufficient authentication assurance to rotate security keys**.

### 3.1. The phrase “has MFA” must be defined precisely

| Claim | When Might It Be True? | What Must Not Be Inferred |
| --- | --- | --- |
| “Account has MFA enabled” | Account has an MFA policy or enrolled authenticator | The current session used MFA |
| “IdP authenticated the user” | A valid login event occurred | The event meets the strong level required by the API |
| “App has a session” | RP issued session state | The session is uncompromised or sufficiently fresh |
| “Valid access token present” | Token passes validation checks | A human is present or just passed MFA |
| “Device unlocked via biometrics” | Device performed some local check | IdP/RP received trustworthy MFA evidence |
| “Passkey is registered” | RP knows a credential can be used | The current request used a passkey with UV per policy |

## 4. Set Assurance Policies by Resource and Action

Not every entry point needs the same interactive MFA prompt on every request. However, there must be an **assurance contract** between where authentication occurs and where the result is consumed.

**Illustrative** policy tiering example, not a mandatory rule:

| Action | Possible Policy Requirement | Enforcement Point |
| --- | --- | --- |
| View public info | No login required | Application/API |
| View private profile | Valid authenticated session, approved assurance tier | Web RP and API |
| View sensitive data | Stronger authentication and device posture checks when needed | IdP + RP/API |
| Change password, recovery email, add MFA | Sufficiently strong/recent reauthentication bound to exact account and action | Identity management service |
| High-value transaction | Step-up and potentially confirmation of **specific transaction content** | Business API, approval system |
| Grant admin privileges | Strong authenticator per policy, permission checks, and auditing | IdP, admin portal, API |
| Automated job with no user | Workload/service identity granted least privilege | AS and resource server |

Tiering avoids two mistakes: **putting MFA only on the login page while ignoring sensitive APIs**, or **forcing users to enter OTPs on every API request**, which causes operational failure without improving verifiable session binding.

### 4.1. Attributes to standardize into policy decisions

An integrated system typically needs to know:

- **Issuer / tenant / subject:** identity source, scope, and account.
- **Authentication context:** method/assurance level achieved, and phishing resistance if required by policy.
- **Authentication time:** when the relevant authentication event occurred.
- **Client, audience, and scope:** which app/API the token is meant for, and which permissions it carries.
- **Session state:** whether the session remains valid, was revoked, or requires reauthentication.
- **Resource/action:** the actual operation requested and its specific requirements.

Do not assume all these attributes are available in every protocol or token. **Issuers and consumers must agree on semantics, transport, and verification conditions.**

## 5. OIDC, OAuth 2.0, and SAML: Which Data Speaks About MFA?

### 5.1. OIDC: sign-in and authentication context

OpenID Connect (OIDC) adds an identity layer on top of OAuth 2.0. In the appropriate context, an **ID token** may contain:

| Claim | Typical Meaning | What to Watch Out For |
| --- | --- | --- |
| `iss` | Issuing authority | Trust only configured issuers |
| `sub` | Subject identifier within the issuer's scope | Combine with issuer/tenant to avoid account mix-ups |
| `aud` | Intended recipient of the ID token | ID tokens are primarily for the OIDC client, not API access tokens |
| `exp`, `iat` | Token expiration and issuance time | Not synonymous with when the user performed MFA |
| `auth_time` | Time of user authentication per IdP info | May be absent; semantics and freshness must be checked |
| `acr` | Authentication context class achieved | **Values and mappings depend on IdP/policy** |
| `amr` | Authentication method references | Does not auto-normalize to a standard AAL or phishing resistance |

Illustrative example data:

~~~json
{
  "iss": "https://id.example.invalid",
  "sub": "subject-example-581",
  "aud": "web-client-example",
  "auth_time": 1760000000,
  "acr": "urn:example:auth-context:strong",
  "amr": ["pwd", "otp"],
  "exp": 1760003600
}
~~~

These values are illustrative only—**not a real token or universally applicable ACR name**. Nor does the combination `["pwd", "otp"]` prove a phishing-resistant method. Consumers must rely on **the contract with the IdP and verified evidence**, rather than guessing from claim names.

### 5.2. Requesting stronger auth does not prove the IdP satisfied it

OIDC may support parameters/requests such as `acr_values`, `max_age`, or `prompt=login` in applicable scenarios. However:

- **Requesting** a high authentication level **does not mean** the IdP satisfied and reported that exact level.
- Different IdPs may interpret or support each parameter differently.
- When policy requires a specific level, the RP must **verify the trusted result** per contract; if unmet, it must deny the action or use an appropriate handling flow.
- `max_age`/`auth_time` help evaluate authentication **freshness** when properly supported; they do not prove a strong method without further checks.

### 5.3. SAML: assertions and AuthnContext

With SAML, the Service Provider (SP) must verify the assertion, signature, and required bindings such as **issuer, audience, recipient, expiration, request-response correlation, and replay protection** per the deployment profile.

**AuthnContext** can describe the authentication context performed, yet:

- Not every deployment maps AuthnContext to the same MFA definition.
- Do not trust an “MFA” string in a header or attribute supplied by an untrusted party.
- If the SP needs step-up, it must use a request and **verification mechanism** supported by the IdP; never treat an SSO redirect alone as reauthentication.

**Consequence:** both OIDC and SAML can carry authentication context, but **there is no automatic, universal translation from any arbitrary claim to “compliant MFA for all operations”**.

## 6. Web: Preserving MFA Across Browser Flows and Sessions

### 6.1. Reference web login flow

~~~text
Browser                 Web RP / BFF               IdP
   |                         |                      |
   |--- Open private page -->|                      |
   |<-- Redirect to login ---|                      |
   |----------------------------------------------->|
   |                                  Auth + MFA per policy
   |<------------------- Authorization response ----|
   |--- Callback with state/code ->|                |
   |                         |--- Securely exchange code ->|
   |                         |<-- Tokens/claims ----|
   |                         | Verify issuer, aud,
   |                         | nonce/state, expiry,
   |                         | auth context
   |<-- Create web session --|
   |                         |
   |--- Sensitive action --->| Check permissions + freshness
   |                         |--- Step-up if needed -> IdP
~~~

This diagram is a **conceptual flow** and does not replace the full OIDC/OAuth 2.0 validation suite.

### 6.2. Controls at the RP

1. Use modern login protocols supported by the IdP; manage **redirect URI, state, nonce, and PKCE** where appropriate.
2. Verify the **ID token** for client login; never just decode and read claims while skipping signature, issuer, audience, expiration, and protocol checks.
3. Bind the login result to the **RP session**, enforcing freshness and authentication level policies when creating or elevating sessions.
4. Protect session cookies for web context—e.g., `Secure`, `HttpOnly`, `SameSite`, CSRF defenses, and XSS protections.
5. Never infer “MFA used” just because the IdP has an MFA policy on an admin portal; require evidence that **this session** meets the required tier.
6. Reauthenticate/step-up when users change authenticators, grant privileges, or perform sensitive tasks.

### 6.3. Cookies, SPAs, and BFFs are architectural choices

- **Server-side app / BFF:** can usually keep sensitive tokens server-side while the browser only receives a session cookie; still requires cookie and CSRF protection.
- **Single-Page Application (SPA):** may receive tokens in the browser depending on design; requires attention to XSS, token scope, and storage mechanisms, avoiding hard-to-protect long-lived tokens.
- **RP session:** has a separate lifecycle from the IdP session. IdP session expiration or policy changes **do not automatically delete every RP cookie and token**.

**MFA protection does not stop at a successful redirect**; the RP itself must decide which operations need higher assurance and handle sessions when identity or account state changes.

## 7. Mobile Apps: Do Not Turn Device Unlock into “MFA Completed”

Mobile apps have two distinct protection layers:

1. **Authentication to the service/IdP:** the server requires login evidence, MFA context, and valid tokens.
2. **Local access protection to the app:** screen lock, PIN, or biometrics can help deter someone holding the device from using stored sessions.

**Biometrics used to unlock the app or decrypt local tokens do not prove the IdP just verified MFA.** If the design requires a cryptographic authenticator performing user verification and the server verifying the corresponding assertion, that is a different case.

### 7.1. Conceptual recommended flow

~~~text
Native mobile app
      |
      | Initiate OAuth/OIDC authorization code + PKCE
      v
System browser / protected authorization surface
      |
      v
IdP: authenticate user + MFA when required by policy
      |
      v
Redirect to registered and securely verified callback
      |
      v
App exchanges code + code verifier for tokens
      |
      v
Call API with access token having right audience/scope
      |
      v
API verifies token and resource policy
~~~

For **public clients** like many mobile apps, **PKCE** protects the authorization code exchange; the app cannot treat a client secret embedded inside its binary as a trustworthy secret.

### 7.2. Key considerations

- Prefer the **system browser or appropriate external authorization surface**, avoiding embedded webviews that collect passwords in a way that blurs IdP boundaries.
- Use **authorization code with PKCE**, managing `state`, redirect URI/callback, and verifying the request before accepting tokens.
- Control the risk of **deep link/custom scheme hijacking by other apps**; use verified app/universal links where supported by the platform along with related safeguards.
- Store tokens using appropriate platform protection mechanisms; limit scope, lifetime, and access; support revocation.
- When an app is unlocked via biometrics, distinguish **“app unlocked”** from **“reauthenticated at the IdP”**.
- Assess lost, rooted/jailbroken, or malware-infected devices under the **risk model**; device signals alone are not an MFA factor.

### 7.3. Mobile refresh tokens and silent login

An app may hold a refresh token to obtain new access tokens **without the user re-entering MFA**. This may be acceptable under session policy, provided you understand:

- **When a new token is issued is not when fresh MFA occurred.**
- A new token minted via refresh **does not refresh `auth_time`** from the original authentication session.
- If an API requires very recent authentication, the app must run a **reauthentication/step-up** flow per policy rather than relying on a freshly refreshed token.
- When MFA changes, an account is locked, or a device is reported lost, have a plan to **revoke related refresh tokens and sessions**.

### 7.4. Passkeys on mobile

Passkeys/WebAuthn can provide cryptographic evidence bound to **challenge, RP/origin, and UV properties per policy**. However, **device-bound vs. syncable** characteristics, local activation, and recovery paths must be reviewed separately. “Face ID/fingerprint” appearing on screen does not replace server-side assertion verification.

## 8. APIs: Verifying a Token Does Not Mean MFA Was Enforced

An API may never see a login page or interact with an authenticator. It typically receives an **access token** issued by the AS.

**Resource servers must verify tokens and permissions for that API itself**, rather than assuming “the preceding web/mobile app surely checked MFA”.

### 8.1. What APIs must verify

| Verification Group | Details |
| --- | --- |
| **Source and integrity** | Trusted issuer; valid signature or introspection depending on token type |
| **Correct target** | `aud` or resource binding appropriate for the API |
| **Valid timeframe** | `exp`, `nbf`, and relevant usage conditions |
| **Correct subject** | Appropriate user/tenant or client/workload |
| **Permissions** | Scope, role, business policy, permission on the specific resource |
| **Authentication level** | Trusted evidence or policy outcome showing the user session meets required assurance |
| **Freshness** | Whether the relevant authentication timestamp satisfies the action |
| **State** | Whether the token/session/credential has been revoked or permissions changed per policy |

**Never use an ID token instead of an access token** to call an API just because the ID token contains `amr` or `acr`. ID tokens are for OIDC clients; APIs need access tokens with the right audience and AS verification model.

### 8.2. Access tokens are not guaranteed to contain MFA evidence

There is no universal guarantee that a JWT access token always carries `acr`, `amr`, or `auth_time`. Tokens may also be **opaque tokens**, requiring the API to use introspection or another trusted mechanism.

You need an **AS/IdP-to-resource-server contract**:

1. For user-delegated tokens, **what assurance level** was verified?
2. How is that information conveyed to the API—via **claims, introspection, token exchange**, or a trusted policy decision?
3. How does the API verify **issuer, audience, and assurance level**?
4. If information is missing, unrecognized, or stale, does it **deny/step-up** per policy rather than assuming MFA?

### 8.3. A gateway does not absolve the API of responsibility

A gateway can verify tokens and forward **authenticated context** to backend services, but secure boundaries are required:

- Internal services must only trust identity/assurance headers from an **authenticated gateway**; never accept `X-User-MFA: true` sent by an Internet client.
- **Direct access paths to origin/backend** must be blocked or equally protected.
- Maintain consistent policies when an API is accessed from web, mobile, automated jobs, or other services.
- APIs performing sensitive actions must still verify **business authorization and step-up requirements**.

## 9. User APIs and Machine-to-Machine APIs Do Not Share the Same MFA Model

An API can be invoked under two very different models:

| Model | Subject | Appropriate Assurance Approach |
| --- | --- | --- |
| **Delegated user access** | Application acting on behalf of a user | Access token, scope, and user authentication level / step-up when needed |
| **Machine-to-machine (M2M)** | Automated process/application is the subject | Workload identity, strong client auth, keys/certs, least privilege, short-lived tokens |
| **On-behalf-of / token exchange** | Intermediary service calls another API for a user | Preserve subject, audience, delegation, and assurance bindings per contract |
| **Static API key** | Typically represents an app or integration | Does not prove a human passed MFA; requires key management and scoping |

**Do not force an automated job to “enter an employee's OTP” on every run.** MFA describes a control for **human subject authentication** in appropriate flows; for unattended workloads, use **workload identity** and commensurate machine-to-machine protections.

### 9.1. M2M protection options

- Distinct application identity; **never share human user accounts**.
- Strong client authentication appropriate to the architecture, such as **mTLS certificates** or private-key signing mechanisms.
- Tokens with **narrow scope, exact audience, reasonable lifetime**, and revocation/rotation capability.
- Separation of environments, privileges, and operating principals; anomaly monitoring.
- **Administrator approval** policies when creating or rotating workload credentials, with admin reauth in management workflows.

An API called by a service account without per-request MFA **is not inherently an MFA flaw**; the mistake is using **human accounts or long-lived API keys** as an ungoverned bypass.

### 9.2. Sender-constrained tokens are not themselves MFA

Mechanisms like **mTLS-bound access tokens** or **DPoP** cryptographically bind token usage to an appropriate client key, helping mitigate certain bearer-token replay attacks. However, they **do not prove the user passed MFA**; user context checks are still needed wherever policy requires them.

## 10. Step-Up: From a Valid Session to Permission for a Sensitive Action

**Step-up** elevates authentication assurance when a user attempts an operation with higher risk than already satisfied.

~~~text
User holds normal session
            |
            v
Calls API: "Add new security key"
            |
            v
API checks permissions and current assurance
            |
        Meets policy?
          /      \
        Yes       No
        |          |
        v          v
   Process per   Return status requiring
   policy        step-up authentication
                     |
                     v
                Client redirects
                to appropriate IdP flow
                     |
                     v
              IdP reauthenticates
                     |
                     v
          Client/API checks result:
          new level, freshness, action binding
                     |
                     v
           Retry authorized action
~~~

### 10.1. What must be protected

1. **The target action** must be determined server-side; never trust a client claiming “this is just viewing a profile” when the API actually deletes an authenticator.
2. Step-up evidence must bind to the **exact account, tenant, request, and action** within the required scope.
3. The IdP must supply and the RP/API must verify the **achieved authentication level**, not just “SSO successful”.
4. **Authentication timestamp** must satisfy freshness requirements; a refreshed token does not replace true reauthentication.
5. Handle user **cancellation, failure, or unsupported IdPs** by denying the action in a controlled way.
6. Step-up for action A **does not automatically authorize** action B if B has different requirements.

### 10.2. Authentication differs from transaction approval

For fund transfers, ownership changes, or granting admin roles, strong reauthentication alone may **not prove the user agreed to the exact transaction data**. If the threat model requires **transaction binding**, the evidence/approval must tie directly to the critical parameters the system will execute.

An “Approve login” notification does not prove the user approved the **exact amount, recipient, or granted role**.

## 11. Tokens, Sessions, and MFA Freshness Across Channels

A single user can simultaneously hold:

- A browser IdP session.
- A web RP session cookie.
- A mobile access token.
- A mobile refresh token.
- A BFF application access token calling APIs.
- A legacy system session created after SSO.

**These sessions/tokens do not share the same lifetime, state, or assurance level.**

| Event | What to Examine |
| --- | --- |
| IdP requires MFA at login | Do the RP and API receive and verify the achieved context? |
| Web session remains active after many hours | Do sensitive actions require reauthentication? |
| Mobile silently refreshes access token | Is the original `auth_time` still acceptable? |
| User deletes an MFA key | Must already-issued sessions/tokens be revoked or downgraded? |
| Account locked or privileges revoked | Is there a propagation/revocation path across IdP, RP, and API? |
| User logs out of one application | Should other applications/sessions terminate too? |

### 11.1. Do not confuse token issuance with fresh authentication

Issuing a new access token from a refresh token reflects **authority to use an existing session**, not a user having just used an MFA factor. If an API requires “authentication within a recent short window”, it must rely on a **trusted authentication timestamp** and policy, never using `iat` as an arbitrary stand-in for `auth_time`.

### 11.2. Logout does not always propagate system-wide

Deleting an application's own cookie does not necessarily revoke refresh tokens at the AS or sessions in other apps. Conversely, closing an IdP session does not make every API instantly reject already-issued access tokens if those tokens remain valid without additional state checks.

Therefore, you need a strategy for **token lifetimes, revocation, risk checks, logout, and back-channel/event notifications** aligned with what the system actually supports. Never promise “logout everywhere” without testing all access paths.

## 12. Legacy Flows: Where MFA Is Most Easily Bypassed

Legacy systems may not support browser redirects, passkeys, or modern SSO. These access paths require a dedicated inventory.

| Legacy / Integration Path | Common MFA Problem | Mitigation Direction |
| --- | --- | --- |
| **HTTP Basic Authentication** | Resends username/password without proper interactive MFA | Replace with modern mechanisms or block for sensitive users |
| **Password-based POP/IMAP/SMTP AUTH** | Legacy clients log in directly outside web MFA flows | Migrate to modern auth if supported; restrict/disable legacy paths |
| **Application password** | Long-lived secret usable in place of interactive MFA | Eliminate or govern as time-bound, narrowly scoped, monitored exceptions |
| **OAuth password grant / direct password collection** | Incompatible with many modern MFA policies and exposes passwords to clients | Migrate to authorization code / platform-appropriate flows |
| **Legacy SSO/reverse-proxy portal** | MFA sits only at the front door while backend accepts direct traffic | Block direct origin access; protect trusted channels and protocols |
| **User static API keys** | Can call APIs indefinitely after web login enables MFA | Migrate to scoped/short-lived tokens and workload or delegated access policies |
| **Batch apps/agents using human passwords** | No human present to satisfy MFA | Create dedicated service identities; update auth mechanism and permissions |
| **Legacy admin/recovery paths** | Can reset accounts or remove MFA via old APIs | Enforce equivalent reauth/recovery policies and authorization controls |

**Important:** placing MFA in front of a web portal does not protect protocols **connecting directly to backend services**. Effective enforcement covers **every path that can grant access or modify accounts**.

### 12.1. An app password is not “MFA succeeded on every request”

A system may issue an *app password* after the user passes MFA once. Afterward, legacy clients reuse that app password repeatedly with no user presence or fresh MFA evidence. This is a **long-lived access secret** that must be governed by scope, expiration, privileges, and risk; never treat it as proof that “MFA is always enforced”.

### 12.2. A gateway only helps when there are no backdoors

Suppose a legacy system sits behind a reverse proxy enforcing MFA. If users or external apps can still reach **the direct origin address, an admin port, or an API bypassing the proxy**, policy can be circumvented.

You must inspect **network routes, DNS/endpoints, secondary protocols, internal/external access, trusted headers, and action permissions**, not just test one login URL.

## 13. Legacy Remediation Roadmap: Inventory, Block, Migrate, Govern Exceptions

A multi-channel MFA integration program should proceed in order:

1. **Inventory entry points:** web, mobile, APIs, CLI, email protocols, admin endpoints, VPN, automated jobs, and recovery.
2. **Identify subjects:** real humans, shared accounts, service accounts, or workloads.
3. **Identify authentication methods:** passwords, app passwords, API keys, OAuth tokens, SAML, cookies, or certificates.
4. **Label risk:** readable/writable resources, ability to change MFA, impact, and phishability.
5. **Disable unnecessary bypass paths** and migrate clients to policy-compliant methods.
6. **Replace long-lived credentials** with managed credentials/tokens carrying scope, expiration, and rotation.
7. **Test direct access** and all secondary protocols before declaring MFA enforced.
8. **Govern exceptions:** assign owner, justification, scope, compensating controls, expiration date, and retirement plan.

### 13.1. Exceptions must be transparent

Not every legacy system can be replaced overnight. During transition, compensating controls may include:

- Allowing only appropriately managed networks/devices; never treat an IP allowlist as MFA.
- Separating least-privilege integration accounts instead of using personal admin accounts.
- Restricting endpoints, functions, and active windows.
- Monitoring anomalies, rotating credentials, and logging audit trails.
- Setting a **mandatory review/retirement date for the exception**.

**Compensating controls reduce risk; they do not turn a legacy protocol into MFA.** Assurance reporting must clearly separate compliant scope from remaining exceptions.

## 14. Unified Policy Control with Distributed Enforcement

For multi-application organizations, a viable architecture uses the **IdP for centralized authentication**, shared **policy mapping** across RPs/APIs, and appropriate enforcement at each point.

~~~text
                  Identity assurance policy
                  account + resource + action
                              |
                              v
                 IdP / AS / Policy service
                   |       |        |
                   v       v        v
                  Web    Mobile    Broker/SSO
                   |       |        |
                   +---+---+        |
                       |            |
                       v            v
                   API Gateway   Legacy adapter
                       |            |
                       v            v
                 Resource servers   Legacy backend
                       |
                Permissions + assurance +
                freshness + state
~~~

**Centralizing identity does not mean centralizing every authorization decision into one place.** Each resource server must still protect business operations, identify target resources, and reject insufficient evidence.

### 14.1. The “contract” between parties

At a minimum, align on:

| Topic | Questions to Resolve |
| --- | --- |
| **Trusted issuers** | Which IdPs/ASes are authorized to issue results for this app? |
| **Identity** | How is `sub` mapped to internal accounts/tenants? |
| **Assurance levels** | What do specific `acr`/`amr` values or policy outcomes mean? |
| **Freshness** | Where is authentication time recorded/checked and what are acceptable limits? |
| **Token usage** | ID tokens for clients; access tokens for which APIs and scopes? |
| **Step-up** | Who requests it, who verifies completion, and how to resume the original action? |
| **Revocation** | When MFA changes or an account is locked, which tokens and sessions are affected? |
| **Legacy** | Which paths remain permitted, who owns exceptions, and when do they retire? |

Without this contract, two apps may both display **“MFA successful”**, while one trusts an old SMS code and the other expects a passkey with UV and origin binding—their actual protection levels are not equivalent.

## 15. Example Policy Check for a Sensitive API

Suppose an API allows reading a profile or replacing an authenticator. Below is **pseudocode illustrating policy logic**, not a security library or production code:

~~~text
function authorize_api_call(request):
    token = validate_access_token_or_introspect(request)
    if not token.valid:
        deny("invalid token")

    if not trusted_issuer(token.issuer):
        deny("untrusted issuer")
    if not intended_for_this_api(token.audience):
        deny("wrong audience")
    if not authorized_for_resource(token.subject, request.resource, request.action):
        deny("insufficient permission")

    if request.action == "read_profile":
        allow_if_baseline_policy_satisfied(token)

    if request.action == "replace_authenticator":
        context = resolve_trusted_authentication_context(token)
        if context.missing_or_ambiguous:
            require_step_up_or_deny()
        if not context.meets_required_strength:
            require_step_up_or_deny()
        if not context.authentication_recent_enough:
            require_reauthentication()
        if not change_request_bound_to_account_and_action(request, context):
            deny("wrong binding")
        allow_only_after_change_policy_and_new_factor_proof()

    deny("unrecognized action")
~~~

Functions like `resolve_trusted_authentication_context` represent a **trusted contract with the AS/IdP**—not reading a browser header or blindly assuming access tokens contain `amr`.

**For workload tokens**, the API needs a separate policy branch based on **service identity and permissions**, rather than forcing every client-credentials token to carry a human `auth_time`.

### 15.1. Output when step-up is needed

When a client lacks assurance, the API must return a structured response per the **implementation contract** so the client knows to perform step-up. Never:

- Send passwords or OTPs directly to the business API to “patch” an access token lacking MFA.
- Let the client set `mfa=true` and retry.
- Silently drop assurance requirements when the IdP is unavailable.
- Assume the original request was approved just because a generic login happened afterward without binding to the exact action.

## 16. Protecting the Full Chain: Web → API and Mobile → API Examples

### 16.1. Web enforces MFA, but the API skips checks

A user enters an admin portal via SSO, requiring MFA. The web page calls an API to delete login keys. The API only checks **token expiration** and a **broad scope**, without checking permissions on the target account or recent authentication level.

**Weakness:** policy was applied on the **web screen**, while the impactful endpoint never verified assurance for the operation. Any client holding a token with sufficient scope can invoke the API without going through that UI.

**Remediation:** protect **directly at the API/trusted gateway**, check permissions, assurance, and freshness, and require appropriate step-up before modifying credentials.

### 16.2. Mobile unlocks with biometrics, but the API sees no MFA

The app requires Face ID/fingerprint to open the UI, yet the API receives an access token issued after an earlier password-only login. The dev team marks “biometrics present, so API has MFA”.

**Weakness:** local biometric unlock was never proven at the **AS/API authentication boundary**.

**Remediation:** if actions require high assurance, use a login or step-up mechanism with **evidence trusted and verified by the IdP/RP/API**; biometric app lock remains a useful local safeguard, but must not be mislabeled.

### 16.3. Modern web app, but legacy protocol still active

The web app uses passkeys with UV, while an older sync client uses an application password to pull the same data.

**Weakness:** web-door policy does not control **legacy authentication paths**.

**Remediation:** inventory data access paths, disable or migrate legacy clients to modern auth; if not immediately possible, govern narrow-scope exceptions with a retirement plan.

## 17. Recovery, Fallbacks, and MFA Consistency

A system may require passkeys on the web yet allow **full account recovery via email alone**. An attacker can then bypass the strong flow by triggering a reset.

Controls needed across every channel:

- **First-factor enrollment:** verify the right person has authority to bind an authenticator.
- **Adding/replacing/removing factors:** strong reauth/step-up bound to the exact operation.
- **Lost-device recovery:** independent workflow with risk-appropriate verification and audit trails.
- **Fallback methods:** must not strip assurance requirements from sensitive accounts outside policy.
- **Change notifications:** users are notified which credential/channel was just added or modified.
- **Session/token revocation:** do not confuse deleting an authenticator with terminating all active access.

**The weakest method still allowed to reach the same privilege** often drives much of the overall risk. Not all backup options must look identical: you can design a **dedicated recovery flow with stricter evidence and approval controls** instead of standard interactive MFA.

## 18. Cross-Channel Observability and Auditing

To assert MFA is applied consistently, organizations must correlate **authentication events, token issuance, resource access, and factor changes**.

| Event | Recommended Data | Purpose |
| --- | --- | --- |
| IdP authentication | Subject, method/level achieved, timestamp, policy | Basis for assurance |
| RP session creation | Application, account/tenant, link to auth event | Web session traceability |
| Mobile token issuance/refresh | Client, grant type, issuer, permissions, timestamp | Distinguish login from refresh |
| Sensitive API request | API/action, account, client, policy outcome | Verify actual assurance at enforcement point |
| Step-up | Reason, request/action, outcome, and auth timestamp | Prove elevation prior to operation |
| Legacy protocol access | Protocol, account/service, exception ID | Identify paths lacking MFA |
| Enrollment/recovery | Authenticator added/removed, verification source | Investigate login privilege changes |
| Revocation/logout | Scope of tokens/sessions processed | Avoid overclaiming revocation coverage |

Never log passwords, active OTPs, TOTP seeds, private keys, recovery codes, or raw access/refresh tokens. Manage **correlation IDs, log access controls, retention, and privacy** per policy.

### 18.1. Measuring policy gaps

Instead of tracking only “percentage of accounts with MFA enabled”, monitor:

- Percentage of **access paths enforcing MFA/assurance** for sensitive users.
- Number of **sensitive API endpoints** properly checking permissions and freshness.
- Number of **legacy clients/protocols** still using passwords or app passwords.
- Percentage of **mobile sessions** able to keep accessing resources after high-risk credential changes.
- Number of **active exceptions** and remaining time until expiration.
- Frequency of **failed step-ups** or fallbacks to weaker paths.

## 19. Multi-Channel Integration Test Matrix

Execute with **authorized test accounts, apps, APIs, and environments**. The goal is confirming **policy holds across every access path**, not probing unauthorized systems.

| ID | Test Case | Expected Outcome |
| --- | --- | --- |
| **T1** | Web login using a method meeting policy tier | RP creates a valid session storing verified context |
| **T2** | IdP returns missing/insufficient `acr` | RP does not treat MFA as satisfied |
| **T3** | OIDC token has wrong issuer, audience, or is expired | Rejected |
| **T4** | SAML assertion has invalid signature/audience or is replayed | Rejected |
| **T5** | Old web session invokes MFA modification action | Requires step-up/reauth per policy |
| **T6** | User cancels step-up | Sensitive operation is not executed |
| **T7** | SPA/mobile sends client flag `mfa=true` | No effect on server decision |
| **T8** | Mobile uses authorization code + PKCE | Code/callback/state validated; token matches client and permissions |
| **T9** | Mobile only unlocks locally via biometrics | Server-side assurance is not elevated |
| **T10** | Mobile refreshes token when `auth_time` is too old | Endpoints requiring freshness still demand reauth |
| **T11** | API called with ID token instead of access token | API rejects wrong token type |
| **T12** | API called with validly signed access token having wrong audience | Rejected |
| **T13** | API has valid token lacking assurance to modify credentials | Denied or step-up required |
| **T14** | Client-credentials token calls user-only API | Rejected unless policy allows workloads |
| **T15** | Valid workload calls machine-to-machine API | Evaluated under service identity policy without demanding human OTP |
| **T16** | Client injects `X-User-MFA: true` header to backend | Untrusted without an authenticated proxy source |
| **T17** | Direct backend access bypassing reverse proxy | Blocked or equivalent controls enforced |
| **T18** | Basic auth/app password/legacy protocol hits sensitive resource | Disabled or governed under managed exception |
| **T19** | Passkey rotated; related sessions revoked | Verify exact scope of tokens/sessions actually invalidated |
| **T20** | Same user across two tenants | No cross-tenant mix-up of `sub`, permissions, or assurance |
| **T21** | Recovery via path weaker than policy | Does not grant authority to swap MFA |
| **T22** | Request action A after completing step-up for action B | Do not blindly reuse out-of-context approval |
| **T23** | IdP/AS or assurance state store unavailable | Sensitive APIs do not default to allow without evidence |
| **T24** | Mobile/web and legacy access the same resource | Minimum policy consistently enforced at the resource |

### 19.1. Evidence to retain during testing

- Map of **web/mobile/API/legacy** access paths and tested endpoints.
- Policy version, **issuer/tenant**, token or assertion type.
- **Assurance pass/fail**, freshness, permission, and action outcomes.
- **Session/token** state before and after revocation or step-up.
- Paths blocked due to legacy protocols, forged headers, or direct access.
- Approved exceptions and termination conditions.

Never store reusable tokens in test reports. Use **redacted references, event logs, and verification outcomes**.

## 20. Common Design Mistakes

1. **“Web has MFA, so the API has MFA.”** APIs must verify tokens, permissions, and action-level assurance/freshness; web UIs do not protect endpoints accessed directly.
2. **“A valid access token means MFA just happened.”** Tokens may stem from old sessions or non-human grants.
3. **“The ID token has `amr`, so pass it straight to the API.”** ID tokens do not replace access tokens with the proper audience.
4. **“Sending `acr_values` means the required ACR was achieved.”** You must verify the IdP-assured outcome.
5. **“A fresh `iat` means a fresh `auth_time`.”** Refreshing can mint new tokens without reauthentication.
6. **“Unlocking the mobile app with fingerprint is server MFA.”** That may only be a local control.
7. **“An embedded client secret in a mobile app is unreachable.”** Public clients cannot rely on embedded secrets like confidential clients.
8. **“The gateway checked MFA, so the backend can trust any header.”** Trust context only over authenticated channels; block direct origin access.
9. **“Service accounts must enter OTPs for automated jobs.”** Use workload identities and proper permission governance.
10. **“App passwords are MFA for legacy clients.”** They are usually long-lived access secrets, not per-request MFA proof.
11. **“Strong MFA at login suffices to swap factors.”** Replacing authenticators typically requires reauth/step-up and dedicated permissions.
12. **“Web logout revokes all access tokens.”** Inspect lifetimes and revocation mechanisms at each layer.
13. **“SAML/SSO success equals MFA used.”** AuthnContext and policies must be mapped and verified.
14. **“Legacy exceptions are fine because they sit on the internal network.”** Internal paths still need authentication, authorization, monitoring, and scope limits.

## 21. Practical Exercises

### Exercise 1 — Draw an access path matrix

An organization has an HR web portal, mobile app, profile-management API, and legacy email client. Complete the table:

| Path | Subject | Protocol/Token | Where MFA/Assurance Is Enforced | Potential Bypass Path |
| --- | --- | --- | --- | --- |
| Web | ? | ? | ? | ? |
| Mobile | ? | ? | ? | ? |
| User API | ? | ? | ? | ? |
| Machine-to-machine API | ? | ? | ? | ? |
| Legacy | ? | ? | ? | ? |

Propose ways to **eliminate or control** each bypass path.

### Exercise 2 — Evaluate authentication context

The IdP returns an ID token with `acr` for a web login session; the API access token **does not contain `acr` or `auth_time`**. The API needs assurance of recent authentication before allowing MFA changes.

Describe the **trust contract** needed among the AS, RP, and API, how the API obtains assurance, and denial conditions when data is missing.

### Exercise 3 — Mobile and refresh tokens

A mobile app logged in with MFA two days ago. Today it uses a refresh token to fetch a new access token, then requests an admin role change.

Explain why **a new token does not replace reauthentication**, and sketch an appropriate step-up flow.

### Exercise 4 — Gateway with legacy backend

A portal enforces MFA, yet the legacy backend still accepts Basic Authentication from the internal network. List the **network routes, protocols, permissions, and endpoints** to verify before declaring the portal protects the entire backend.

### Exercise 5 — Service accounts

A batch job uses a human account and an app password to call an API. Propose a migration to a **service identity**, scoped tokens, workload authentication, least privilege, monitoring, and key-compromise response procedures.

### Exercise 6 — Test design

Pick eight cases from Section 19 and document **preconditions, request/scenario, IdP output, API checks, session state, and evidence**. Include at least one wrong-audience case, one missing step-up case, and one legacy bypass case.

## 22. Self-Check Questions

**Q:** If everyone must use MFA to open the web app, can the API just check whether the access token is unexpired?

**A:** Not in every case. The API also needs the right issuer, audience, permissions, and operation-specific **authentication level/freshness**; tokens can originate from other sources or older sessions.

**Q:** Why cannot `acr` or `amr` be interpreted identically across all IdPs?

**A:** Values and mapping policies can differ. Consumers must align on a **semantic contract with the IdP**, verifying trust and policy compliance rather than guessing from a string.

**Q:** Can an ID token be sent to an API because it contains MFA info?

**A:** No. APIs should use **access tokens targeted at the exact resource server**, obtaining or verifying assurance through an agreed trusted mechanism.

**Q:** If a user unlocks a mobile app with biometrics, did the API just verify MFA?

**A:** No. That may only be local verification. You need authentication evidence actually trusted and verified by the AS/RP/API.

**Q:** Does OAuth authorization code + PKCE replace MFA?

**A:** No. That is an authorization flow and code-exchange protection; **MFA is a user authentication policy** enforced by the IdP when required.

**Q:** Why does a fresh token from a refresh token not prove MFA just occurred?

**A:** Refreshing can mint a new access token based on an earlier session/grant without user interaction. You must check the **actual authentication timestamp** and trigger step-up when needed.

**Q:** How should an unattended job handle MFA?

**A:** Never force manual OTPs into every run. Use **workload/service identity**, strong client auth, narrow-scoped tokens, managed credential lifecycles, and admin controls when granting privileges.

**Q:** Why can a legacy client's app password become a bypass path?

**A:** It can grant long-term access via a single secret without per-session interactive MFA, even when the web requires MFA. It must be eliminated/migrated or governed as an explicit exception.

**Q:** Is MFA at a reverse proxy enough to protect a backend?

**A:** Only if all relevant access paths are actually forced through that control or equivalently protected. Direct origin access, alternate ports, APIs, and spoofed headers can expose gaps.

**Q:** Does deleting a passkey at the IdP automatically revoke all active API sessions?

**A:** Not necessarily. Credentials, IdP sessions, RP cookies, access/refresh tokens, and legacy sessions have separate lifecycles; you need scoped revocation workflows that are tested and verified.

## 23. Summary

To **guarantee MFA across web, mobile, APIs, and legacy flows**, protect the entire **authentication-to-resource path**, not just the login screen:

1. **Establish an IdP–app–API contract:** identity sources, auth methods/levels, timestamps, and trust scope.
2. **Web:** validate OIDC/SAML properly, protect sessions, and reauthenticate for sensitive operations.
3. **Mobile:** use proper authorization flows and PKCE, protect callbacks/tokens, and separate biometric app unlock from server-verified MFA.
4. **APIs:** verify access tokens for audience, permissions, and assurance/freshness; never trust client headers or rely solely on web UI enforcement.
5. **M2M:** use service/workload identities and least privilege; never simulate human MFA with scripted OTPs.
6. **Legacy:** inventory and close Basic Auth, app password, API key, or direct-backend bypasses; govern time-bound exceptions.
7. **Lifecycle:** step-up, recovery, token/session revocation, auditing, and cross-channel testing must align with risk.

**Remember:** **MFA is a property of verified authentication evidence and policy enforced on a specific access path, not a label attached to an account or login page.** A web portal with MFA does not protect an unguarded API, a fresh token does not prove fresh authentication, and a fingerprint-unlocked mobile app does not create server-side MFA. Only when **every path to sensitive resources** is inventoried, properly bound to identity, verified at the right assurance level, and backed by consistent recovery/revocation policies can a system credibly claim MFA protection.
