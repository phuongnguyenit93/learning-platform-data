# Choosing flow by client type — Choosing an OAuth 2.0 flow by client type

## 1. Choose the flow from trust boundaries, not framework names

In the **OAuth2 flows** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, choosing an OAuth 2.0/OIDC flow determines **who authenticates**, **who receives credentials**, **who holds tokens**, **who may grant permissions**, and **which resource servers accept the access token**. Even a properly named flow applied to the wrong client type or deployment model can still expose access tokens or refresh tokens to theft and replay.

For example, a single product `sales-dashboard` might include:

- A web application rendering UI in the browser while the **backend holds sessions/tokens**.
- A Single-Page Application (SPA) executing all logic inside the browser.
- A native app on mobile or desktop.
- A scheduled backend job with no interactive user.
- A TV device with only a remote control, inconvenient for typing passwords.
- A service receiving Alice's token that must call another service **on Alice's behalf**.

These clients **should not share one flow or one credential storage model**. The starting question is not "JWT or opaque token?", but rather **can the client hold a secret, is there an end-user, is there a safe browser, and does the authority belong to a user or an application?**

> **Foundational rule:** User-interactive applications generally use **Authorization Code + PKCE** (plus OIDC when login is needed). Userless workloads acting under their own privileges typically use **Client Credentials** or an appropriate workload-identity profile. Input-constrained devices can use the **Device Authorization Grant**. Downstream calls acting on behalf of a user require **delegation/token exchange** if supported—never blindly forwarding tokens across audiences.

### After this lesson

You will be able to:

1. Distinguish **public clients** from **confidential clients** by credential-holding capability, not by whether they have a rich UI or run in a browser.
2. Select flows for SPAs, backend web apps, BFFs, native/mobile apps, desktop/CLI tools, TV/IoT devices, machine-to-machine jobs, and multi-service chains.
3. Explain the roles of PKCE, client authentication, redirect URIs, `state`/`nonce`, consent, scope, and audience.
4. Explain why the implicit grant, password grant, and indiscriminate token forwarding are unsafe defaults.
5. Design refresh-token rotation, revocation, token storage, and resource server access token verification.
6. Apply the decision matrix and negative/positive test cases in Java/Spring Security.

## 2. Questions to answer before choosing an OAuth flow

### 2.1. Is the client public or confidential?

Under the OAuth model, a **confidential client** can protect credentials by running inside a trusted environment, such as a backend managing secrets, private keys, certificates, or workload identities. A **public client** cannot keep credentials confidential from the device user or an attacker inspecting the code/bundle—such as SPAs, mobile apps, or user-distributed desktop apps.

| Property | Public client | Confidential client |
| --- | --- | --- |
| Where does it usually run? | Browser SPA, native mobile, widely distributed desktop/CLI | Controlled backend, BFF, server-side service, or job |
| Is a secret embedded in the app truly secret? | **No** | Potentially, if properly protected |
| Can the client authenticate using a shared secret? | Cannot rely on embedded secrets | Can use registered client authentication |
| PKCE in Authorization Code | Essential for public clients using the code flow | Recommended, adding code-interception defense |
| Token location | Must account for client-environment risks | Can be stored server-side with secret manager/token store |
| Trusting a request based solely on knowing `client_id` | No | Also no; must authenticate client when flow requires |

**Client ID is not a password.** `client_id` is usually a public identifier. An SPA containing a `client_secret` in JavaScript **is still a public client**—it never becomes confidential because a variable is named `secret`.

**Confidential does not mean invulnerable:** backend secrets can leak via logs, CI, container images, memory dumps, or misconfigurations. Client authentication still requires secret rotation, TLS, access control, auditing, and least privilege.

### 2.2. Is a human resource owner interacting?

- **Human end-user signing in or delegating access:** normally start with Authorization Code + PKCE, OIDC scope `openid` when **authentication** is needed, and API scopes when **authorization** is needed.
- **No end-user; service acting in its own name:** consider Client Credentials. **Never** create a fake user and hardcode its password to run a scheduler.
- **User already authenticated at Service A, and A must act at B on the user's behalf:** evaluate **on-behalf-of/delegation**. Token Exchange (RFC 8693) or an AS-supported profile may fit.
- **Device has a restricted browser or input:** Device Authorization Grant is an option when the user has another device to authenticate.

### 2.3. Can the client redirect a browser and receive callbacks?

The Authorization Code flow sends the end-user to the AS authorization endpoint, after which the AS returns an **authorization code** to a registered redirect URI. Native apps can use an external browser and compliant redirect URIs; SPAs typically redirect back to their own origin; BFFs receive the callback on the backend.

If a device lacks a browser or convenient input, the Device Authorization Grant lets the user open `verification_uri` on another device and enter `user_code`.

### 2.4. What permissions are granted and for which resource?

Choosing a flow does not answer every authorization question. The AS must check client registration, grant type, consent/user policy if applicable, **scope**, and **resource/audience**. Each resource server must still verify JWT signatures or opaque introspection, `iss`, `aud`, `exp`, scope, and object/tenant permissions.

An `aud=inventory-api` token must never be accepted at `orders-api` merely because both trust the same AS. Nor does `scope=orders.read` grant Alice access to orders in another tenant.

## 3. Flow selection matrix by client type

| Client type / scenario | Flow or architecture to evaluate | Client authentication | Key areas to protect |
| --- | --- | --- | --- |
| **Server-side web app** with backend holding credentials/sessions | Authorization Code + PKCE (+ OIDC when login needed) | Confidential client auth at token endpoint | Callback, CSRF/session, secret, token store |
| **BFF** (browser holds session cookie only; tokens on backend) | Authorization Code + PKCE at BFF | Confidential client auth per registration | `HttpOnly`/`Secure` cookie, CSRF, server-side RT |
| **Pure browser SPA**, no secret-holding backend | Authorization Code + PKCE | Public client; no embedded client secret | XSS, redirects, `state`, refresh policy, token exposure |
| **Native mobile** iOS/Android | Authorization Code + PKCE via **external browser** | Public client | OS redirect dispatch, PKCE, secure storage |
| **Desktop app / CLI with browser** | Authorization Code + PKCE with system browser and safe loopback/redirect | Usually public client | Local callback interception, CSRF/mix-up, credential storage |
| **TV, console, input-constrained device** | Device Authorization Grant if supported by AS | Public client per registration | User-code phishing, polling interval, device code lifetime |
| **Userless backend batch/service** | Client Credentials | Confidential client auth, workload identity per profile | Secret/key, audience/scope, token cache |
| **Service A calls B on behalf of user** | Token Exchange/OBO or AS-supported delegation profile | Service A authenticates to AS/STS | Subject/actor, bounded rights, B's audience |
| **Service A calls B using A's own rights** | Client Credentials or workload federation | Service/machine auth | Avoid using broad app-only privileges in place of user auth |
| **User already holds RT and needs fresh AT** | Refresh Token Grant (if RT issued) | Binding/auth per client type | Rotation, replay, multi-tab/pod coordination |
| **End-user authentication without calling APIs** | Authorization Code + PKCE with OIDC | Per client type | Verify ID token matches client, `nonce` when required, session |

This is an **initial decision matrix**, not a guarantee that every AS supports every flow. IAM providers may restrict grant types, mandate sender-constrained tokens, PAR, request objects, or extensions. One client application may maintain **multiple registrations** for distinct use cases, provided tokens are never mixed across users, services, and resources.

### 3.1. Decision tree

~~~mermaid
flowchart TD
    S["Client needs token or OIDC login"] --> U{"Interactive end-user present?"}
    U -->|"No"| M{"Acting under service's own authority?"}
    M -->|"Yes"| CC["Client Credentials / workload federation"]
    M -->|"No, on behalf of authenticated user"| EX["Token Exchange / OBO per AS contract"]
    U -->|"Yes"| B{"Usable browser/system browser available?"}
    B -->|"No or constrained input"| DEVICE["Device Authorization Grant if supported"]
    B -->|"Yes"| H{"Backend holds tokens/secrets?"}
    H -->|"Yes"| BFF["Authorization Code + PKCE at backend/BFF"]
    H -->|"No"| PUBLIC["Authorization Code + PKCE for public client"]
    PUBLIC --> N{"Native app?"}
    N -->|"Yes"| SYS["External user-agent + OS redirect + secure storage"]
    N -->|"No"| SPA["Browser SPA: XSS defense, token/RT policy"]
    BFF --> OIDC["Add OIDC when user login is needed"]
    PUBLIC --> OIDC
~~~

This tree does not replace threat modeling. "Having a browser" does not establish valid redirect URIs; "having a backend" does not prove the client keeps secrets safe.

## 4. Server-side web apps and BFFs: Authorization Code + PKCE

A server-side web app with a trusted backend should let the **backend** redeem the authorization code, receive AT/RT, persist them in a token store, and maintain the application session via cookie. A **BFF (Backend for Frontend)** uses this structure to isolate the browser from API bearer tokens.

### 4.1. Typical flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant BR as Browser
    participant BFF as Web Backend / BFF
    participant AS as Authorization Server
    participant RS as orders-api
    U->>BR: Access application
    BR->>BFF: GET /orders
    BFF-->>BR: Redirect to AS with state + PKCE
    BR->>AS: Authorization request
    AS->>U: Login and consent if required by policy
    AS-->>BR: Redirect to registered callback with code + state
    BR->>BFF: GET /callback?code=...&state=...
    BFF->>BFF: Verify state, session, and PKCE verifier
    BFF->>AS: POST /token: code + code_verifier + client auth
    AS-->>BFF: AT, ID token if OIDC, RT per policy
    BFF->>BFF: Validate login, store tokens safely, create session
    BFF-->>BR: Set-Cookie: application session
    BR->>BFF: GET /orders with session cookie
    BFF->>RS: Authorization: Bearer AT for orders-api
    RS->>RS: Verify token + audience + scope + ACL
    RS-->>BFF: Permitted data
    BFF-->>BR: Rendered UI / needed JSON
~~~

**Strength:** The browser never needs to hold OAuth access/refresh tokens for APIs. Tokens stay in an encrypted backend store, reducing direct JavaScript theft and URL/analytics leaks.

**Limitation:** If the BFF suffers XSS on a page, malicious script can still **send requests carrying the session cookie** as the user; `HttpOnly` cookies do not stop XSS-triggered actions. Pair with CSRF defenses, `Secure`/`SameSite` cookies, output encoding/CSP, session expiration, and per-request authorization.

### 4.2. Confidential client authentication

The backend can authenticate using `client_secret_basic`, `private_key_jwt`, mTLS, or another AS-registered method. Secrets/private keys must be protected in a secret manager/HSM/KMS or equivalent; never expose client secrets to browsers, local storage, URLs, or logs.

PKCE remains valuable for confidential clients because it binds the authorization code to a specific transaction. Client authentication and PKCE address **different risks**; never use one to declare the other obsolete.

### 4.3. Redirect URI, `state`, and session binding

The backend must:

- Register exact redirect URIs per AS policy; never accept arbitrary caller-supplied URIs.
- Bind a high-entropy random `state` to a session/authorization transaction and match it on callback.
- Generate a high-entropy `code_verifier` with `code_challenge_method=S256`, keeping the verifier server-side per transaction.
- Defend against login CSRF and mix-up across multiple ASes/issuers by verifying response issuers or binding issuer/transaction per profile.
- Treat authorization codes as **single-use**, never retrying indefinitely after timeouts.
- When using OIDC, verify the ID token (issuer, audience/client, signature, expiry, `nonce` if requested, and profile requirements).

### 4.4. Never conflate "BFF" with "confidential SPA"

An SPA whose JavaScript calls `/token` **directly from the browser** does not become a confidential client simply because its static files are served by a backend. A true BFF keeps **OAuth token handling and token-bearing API calls on the backend**, leaving the browser with an application session. Whenever the frontend receives AT/RT to call RSes directly, treat that tier as a **public client** in the threat model.

## 5. Pure browser SPAs: Authorization Code + PKCE, never implicit

An SPA running in a browser is a public client. Users or malicious scripts can inspect JavaScript bundles, storage, and browser network traffic. Consequently, **no truly secret client secret can be embedded in an SPA**.

### 5.1. Modern SPA flow

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as Browser SPA
    participant AS as Authorization Server
    participant API as Resource Server
    SPA->>SPA: Generate state, PKCE verifier/challenge
    SPA->>AS: Browser redirect /authorize?response_type=code...
    AS-->>SPA: Redirect back to SPA with code + state
    SPA->>SPA: Verify state, callback, and code verifier
    SPA->>AS: POST /token with code + code_verifier (no client secret)
    AS-->>SPA: Access token; RT if permitted by policy
    SPA->>API: Bearer access token matching audience
    API->>API: Verify issuer, aud, exp, scope, ACL
~~~

The authorization code is exchanged at the token endpoint after the redirect; access tokens are no longer returned directly in the authorization endpoint fragment like the classic **implicit grant**.

### 5.2. Why not pick the implicit grant?

The implicit grant (`response_type=token`) was designed for older web clients and delivers the access token straight in the front-channel authorization response. Modern designs favor Authorization Code + PKCE because it enforces a verifier-bound code exchange step and reduces token exposure in authorization responses.

**OAuth 2.0 Security Best Current Practice (RFC 9700) recommends avoiding implicit.** Never argue "SPAs lack secrets so we must use implicit": PKCE was created specifically so public clients can use the code flow without embedded secrets.

### 5.3. Browser token storage and refresh tokens

No client-side storage location is "immune" to XSS. `localStorage`/`sessionStorage` are readable by same-origin scripts; in-memory variables reduce persistence yet remain accessible to malicious JS executing inside the app. `HttpOnly` cookies block direct JS reads, though cookie-based sessions still require CSRF and request-forgery protections.

When an AS issues refresh tokens to an SPA, enforce **refresh token rotation or sender constraints/replay detection**, bounded lifetimes, and logout/revocation policies per OAuth Security BCP. Never assume every AS permits refresh tokens in browsers. Consider a BFF if long-lived credentials must stay out of JavaScript.

### 5.4. CORS is not authorization

SPAs may call token endpoints/APIs via CORS when the AS/RS allows valid origins. However, **CORS does not replace OAuth token validation**: non-browser clients ignore browser CORS rules, and servers must still validate ATs. Never enable `Access-Control-Allow-Origin: *` loosely on credentialed requests, nor return secrets solely because `Origin` matches.

## 6. Native mobile and desktop: external browser + PKCE

Mobile, desktop, and CLI apps distributed to end users are typically **public clients**, even when installed from an app store or code-signed. An attacker can extract secrets from bundles, patch binaries, or inspect runtime memory. Never rely on a static embedded client secret as confidential client authentication.

### 6.1. Why use an external user-agent?

RFC 8252 (OAuth 2.0 for Native Apps) recommends native apps use an **external user-agent**, typically the system browser or OS-provided browser session, instead of rendering login forms inside an app-controlled embedded WebView.

Benefits:

- Users enter credentials into a browser/identity provider environment isolated from app code.
- The AS can leverage SSO, MFA, passkeys, and browser login policies.
- The application never directly captures the user's password.
- System browser cookies and session protections can be reused as supported by the platform.

**Never use an embedded WebView to capture passwords or login cookies** just for a "seamless experience." Even when using vendor native-auth SDKs, verify they follow external browsers, PKCE, and redirect validation.

### 6.2. Redirect URIs for native apps

Options under RFC 8252 and OS/AS capabilities include:

| Redirect type | Hypothetical example | Security notes |
| --- | --- | --- |
| **App-claimed HTTPS URI** | `https://app.example.test/oauth/callback` | OS verifies the app owns the domain via platform domain association |
| **Private-use URI scheme** | `com.example.sales:/oauth2redirect` | Another app can register/hijack the same scheme; PKCE is critical |
| **Loopback redirect for desktop** | `http://127.0.0.1:54321/callback` | Local listener, ephemeral port, bind loopback interface only, PKCE and `state` |

For native loopback redirects, the OAuth native-app profile permits **HTTP on the loopback interface** under dedicated rules because browser and client share the same host; this is **never** permission to use plaintext HTTP to the AS/token endpoint or APIs over the network. Authorization/token endpoints still require TLS with certificate validation.

Never alter redirect URIs arbitrarily. The AS must validate registered URIs and apply the **native-profile loopback port exception** if supported. Applications must bind loopback listeners strictly to localhost, never exposing `0.0.0.0` externally to accept codes.

### 6.3. Native callbacks and preventing code interception

A malicious app on the device may attempt to claim the same private-use URI scheme. PKCE with `S256` ensures an intercepted code alone cannot be exchanged without `code_verifier`. Still, if the device is fully compromised and the verifier is also captured, PKCE cannot stop that attacker.

Native apps must:

1. Generate a unique `state` and `code_verifier` per authorization transaction; never reuse indefinitely.
2. Send users solely to the approved AS authorization endpoint via an external browser.
3. Verify `state`, expected redirect, and issuer/transaction, rejecting cross-session callbacks.
4. Exchange the code at the right issuer's token endpoint with `code_verifier`, without sending an embedded static secret.
5. Store access/refresh tokens in appropriate OS secure storage with restricted read permissions.
6. Call APIs with TLS/certificate validation, never extracting ATs from ID tokens.

### 6.4. Desktop CLIs: prefer browser + loopback when possible

A user-run CLI can launch the system browser, listen on a loopback port, and run Authorization Code + PKCE. When a CLI runs in an SSH session lacking a browser or callback path, the Device Authorization Grant can fit **if supported by the AS and use case**. Never default to having CLIs prompt for passwords via the password grant.

CLIs persisting tokens must enforce strict file/cache permissions and keep tokens out of stdout, shell history, debug logs, and CI logs. On logout, purge local token caches and revoke refresh tokens/grants where required.

## 7. TVs, consoles, and input-constrained devices: Device Authorization Grant

OAuth 2.0 Device Authorization Grant (RFC 8628) fits networked devices where **interactive browser login is impractical**, such as TVs, consoles, or browserless CLIs. Users open the AS verification page on a separate phone or laptop to complete authentication.

### 7.1. Standard polling flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant D as TV / Device Client
    participant AS as Authorization Server
    participant B as Phone Browser
    D->>AS: POST device_authorization: client_id, scope
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display verification_uri and user_code
    U->>B: Open URI and enter user_code
    D->>AS: POST /token with device_code (polling)
    AS-->>D: authorization_pending
    B->>AS: User logs in, verifies device, and consents
    AS-->>B: Authorization complete
    D->>AS: POST /token per interval
    AS-->>D: Access token (RT if policy permits)
    D->>D: Save token in best available secure storage
~~~

Example device authorization endpoint response:

~~~json
{
  "device_code": "<opaque-device-code>",
  "user_code": "K7PD-3HFX",
  "verification_uri": "https://auth.example.test/activate",
  "expires_in": 900,
  "interval": 5
}
~~~

Values above are illustrative. `device_code` is a credential between the device and AS that must not be shown to users or logged; `user_code` is entered by the user on the verification page. The AS may return `verification_uri_complete` so the device can render a convenient QR code, yet the UI must still warn users to confirm the exact device/session.

### 7.2. Token request in the device flow

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&device_code=<device-code>&client_id=tv-client
~~~

While the user hasn't finished authenticating, the AS returns `authorization_pending`. If polling is too frequent, the AS returns `slow_down`. RFC 8628 requires polling at `interval` (defaulting to 5 seconds if omitted), adding at least 5 seconds on `slow_down`, and stopping upon `expired_token`, `access_denied`, or success.

**Repeated polling before user approval is not malicious replay**, yet never open hundreds of concurrent polling requests or keep polling past expiration.

### 7.3. Device-code phishing risk

An attacker can show their own `user_code` and trick a victim into entering it at the AS to authorize **the attacker's device**. Therefore:

- The AS confirmation page must clearly display the client/device being authorized, target resources/scopes, and clear warnings.
- Users should enter codes only when they personally initiated login on the intended device.
- The AS enforces lifetimes, `user_code` guess rate limits, and consent/risk policies.
- Clients protect `device_code`, block anomalous reuse, and protect issued AT/RTs.

Never use the device flow as a shortcut to skip MFA/consent or let an attacker's device grab tokens from a confused user.

## 8. Backends and machine identity: Client Credentials

When a service acts under its own authority with no end-user delegating access, **Client Credentials** fits better than browser redirects or Device Grants.

Example `inventory-sync` job calling `inventory-api`:

~~~mermaid
sequenceDiagram
    autonumber
    participant JOB as inventory-sync (confidential client)
    participant AS as Authorization Server
    participant API as inventory-api (RS)
    JOB->>AS: POST /token: grant=client_credentials + client auth
    AS->>AS: Verify client, scope, resource, workload policy
    AS-->>JOB: AT aud=inventory-api, scope=inventory.read
    JOB->>API: Bearer AT
    API->>API: Check issuer, aud, exp, scope, service/tenant policy
    API-->>JOB: Permitted data
~~~

Illustrative request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

`Authorization: Basic` shows `client_secret_basic` if registered that way; sensitive systems may use `private_key_jwt`, mTLS, or workload federation per AS profile. Never assume all confidential clients must use Basic, or that sharing one client secret across all microservices is safe.

### 8.1. No user in Client Credentials

Client Credentials access tokens represent the **service principal/client**, not Alice. An API requiring user-owned order permissions must verify the actual user principal/grant and never "let through" a service token merely because a scope shares the same name.

Rules:

- Issue scopes reflecting **service** privileges, separated from user-delegated scopes where appropriate.
- Issue tokens for specific audiences, e.g., `inventory-api`.
- Bound TTLs; cache valid tokens and use single-flight coordination to avoid concurrent token storms.
- Do not expect refresh tokens in Client Credentials by default (RFC 6749: **SHOULD NOT**).
- Revoke/rotate client secrets, certificates, and private keys on suspected compromise; rotating client credentials does not automatically revoke already-issued access tokens.

### 8.2. Workload identity federation and short-lived credentials

In cloud/Kubernetes environments, workloads can hold short-lived identity assertions exchanged with an AS or cloud STS per vendor profile, avoiding long-lived shared client secrets in config files. **This does not map to a single universal OAuth grant**: check whether your STS uses JWT bearer assertions, token exchange, workload federation, or a vendor-specific flow.

The AS/STS must verify **issuer, audience, subject, token expiry, signature, and workload trust policy**, issuing target ATs scoped strictly to approved resources/scopes. Never send a raw Kubernetes service account token to every API assuming it acts as a universal OAuth access token.

### 8.3. A scheduler "acting for a user" is not Client Credentials by default

Suppose Alice schedules "send my report every morning" while Alice is offline. If generating the report requires **Alice's delegated rights**, the service needs a valid grant/consent and refresh/token-exchange or AS-supported delegation mechanism. Using an app-only `reports.admin` token risks exceeding Alice's permissions. Designs must explicitly handle whether tasks continue if Alice is disabled or loses consent, TTL/refresh revocation, and subject/actor auditing.

## 9. Service A calling B on behalf of a user: Token Exchange and On-Behalf-Of

A different case from Client Credentials: Alice calls `orders-api`, and orders must call `payments-api` to execute an action **under Alice's authority**. The token arriving at orders has `aud=orders-api`; it **must not be automatically forwarded** to payments.

### 9.1. Controlled flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant O as orders-api / downstream client
    participant AS as AS / STS
    participant P as payments-api
    U->>O: AT1: aud=orders-api, scope=orders.read
    O->>O: Verify AT1 + caller business permissions
    O->>AS: Request exchange: AT1, audience=payments-api, needed scope
    AS->>AS: Check client, subject/actor, grant, and policy
    AS-->>O: AT2: aud=payments-api, granted scope
    O->>P: POST /payments with AT2
    P->>P: Verify AT2 + subject/actor + domain policy
    P-->>O: Permitted result or denial
~~~

OAuth 2.0 Token Exchange (RFC 8693) provides a framework, **if supported by the AS**. Submitting `subject_token` never lets a client mint arbitrary admin tokens. The AS must bind actor/client, subject, grant, resource, and permissions; the downstream RS must verify both the token and business policies.

### 9.2. Illustrative token exchange request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<incoming-access-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fpayments.example.test%2F&scope=payments.create
~~~

The response may carry an `aud=payments-api` access token if permitted by the AS, though **not every AS structures subject/actor claims identically**. RFC 8693 defines `act`, `subject_token`, and `actor_token`; document the exact token profile, audit format, and authorization contract.

### 9.3. Preventing confused deputy

If `orders-api` holds a separate maintenance `payments.admin` service token and merely checks whether Alice is logged in before using it to refund orders, orders becomes a **confused deputy**. Defenses:

1. Verify Alice is authorized to perform **that exact action on that specific object**.
2. When downstream decisions depend on user identity, use a delegation/OBO profile with explicit actor/subject and target audience.
3. Separate **app-only** endpoints/tasks from **user-delegated** ones, narrowing service scopes and auditing actions.
4. Never fall back from a denied token exchange to a higher-privilege app-only credential.

### 9.4. Never confuse Token Exchange with Refresh Grant

**Refresh Grant** uses an RT bound to an initial grant to fetch a new AT under policy. **Token Exchange** takes a token from one context and requests a token for a different context/resource under AS/STS policy. Both call the token endpoint in many setups, yet differ in **goal, input credential, subject/actor semantics, and authorization controls**.

## 10. Grants you should not choose by default

### 10.1. Implicit grant

**Never pick `response_type=token` simply because an app is an SPA or native public client.** Use Authorization Code + PKCE, with the AS supporting code flow for public clients and strict redirect validation.

### 10.2. Resource Owner Password Credentials (ROPC)

The password grant lets clients directly collect the resource owner's username/password to exchange for tokens. It is incompatible with modern authentication: it breaks the user's trust boundary with the IdP, blocks MFA/passkeys/federation, and increases the risk of clients storing or logging passwords. **OAuth Security BCP RFC 9700 states the resource owner password credentials grant MUST NOT be used.**

Never use `grant_type=password` to "avoid redirects" in SPAs, mobile apps, CLIs, or service accounts. Proper alternatives by client type are Code + PKCE, Device Flow, and Client Credentials/workload identity.

### 10.3. Client Credentials to impersonate a human user

Never stuff a user ID into a Client Credentials request expecting the AS to issue a **delegated access token**. If a service needs user rights, use a real grant/delegation policy; if using app-only credentials, the RS must allow only **service-level operations**.

### 10.4. End-to-end token forwarding

Never pass one single bearer access token across gateway → orders → payments → shipping while skipping `aud` checks at each RS. Every resource needs tokens bearing its own audience and scoped permissions. Token Exchange or dedicated per-resource access tokens reduce token-substitution risks.

### 10.5. Homegrown grants instead of hardened profiles

An API defining `POST /login {username,password}` that returns a JWT is not automatically OAuth 2.0/OIDC. Without standard grants, client registration, AS policies, issuer/JWKS, audience, token lifecycles, revocation, and flow protections, systems suffer token confusion and replay. Custom protocols require dedicated threat modeling and review—never call one an "Authorization Code flow" just because it emits a JWT.

## 11. Defense layers shared across flow types

**Picking the right grant type is only step one.** Even Authorization Code + PKCE can be compromised by bad redirects, skipped issuer checks, or storing RTs publicly.

### 11.1. PKCE, `state`, `nonce`, and client authentication solve different problems

| Mechanism | Where applied | Threat mitigated | Does NOT replace |
| --- | --- | --- | --- |
| **PKCE** `code_challenge` / `code_verifier` | Authorization Code flow | Stops intercepted/stolen codes from being exchanged without verifier | Client authentication, issuer/redirect/consent policies |
| **`state`** | Authorization request/callback | Binds authorization response to transaction; prevents CSRF/mix-up by design | PKCE, ID-token `nonce`, access-token validation |
| **OIDC `nonce`** | Authentication request and ID-token validation when used | Binds ID token to authentication transaction; mitigates replay/substitution | OAuth `state`, AT scope/audience |
| **Client authentication** | Token endpoint/STS for confidential clients | Proves registered client identity during code exchange/refresh/client credentials | User login, API authorization, PKCE |
| **Redirect URI validation** | Authorization endpoint/token endpoint per flow | Prevents returning codes to unregistered URIs | PKCE, `state` |
| **Issuer identification** | Client processing and token validation | Prevents confusing ASes/tokens from another issuer | Audience, client ID |
| **Audience restriction** | AS issuance and RS verification | Prevents using Resource A's token at Resource B | Scope, tenant/object ACLs |
| **Sender constraint** | DPoP/mTLS access tokens, when enabled | Reduces usability of copied tokens alone | TTL, issuer/audience/scope, domain authorization |

**PKCE does not turn a public client into a confidential client.** Anyone can craft an authorization request with a challenge; PKCE binds **the code to the verifier**, rather than proving a public app is genuine software merely via `client_id`.

### 11.2. Secure authorization requests

Example URL-encoded request:

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=openid%20orders.read&state=<random-state>&nonce=<random-nonce>&code_challenge=<s256-pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Placeholders must be freshly generated per authorization transaction and protected appropriately for the client type. `nonce` fits OIDC authentication requests; pure OAuth requests seeking only API access tokens **do not need `nonce` by default**. Where the AS supports Resource Indicators (RFC 8707), clients may include `resource=https://orders.example.test/`, while the AS still enforces an allowlist.

### 11.3. Redirect URIs and multi-AS mix-up

Apps supporting multiple IdPs risk **authorization server mix-up** if they receive a code from AS-A and send it to AS-B's token endpoint, or accept responses outside the initiated transaction. Bind each transaction to its **expected issuer**, client registration, redirect URI, and `state`/PKCE; use authorization response issuer identification when the AS supports RFC 9207 and verify metadata/tokens per profile.

AS/clients must validate redirect URIs against registration, avoiding arbitrary wildcards and open redirects. Native loopback redirects have a port exception under RFC 8252, which **never** permits arbitrary lookalike redirects.

### 11.4. PAR/JAR for sensitive authorization requests

Some ASes support **Pushed Authorization Requests (PAR, RFC 9126)** or **JWT-Secured Authorization Requests (JAR, RFC 9101)** to strengthen parameter integrity and confidentiality when needed. These are **supplementary mechanisms** that do not alter how browsers, native apps, or backends pick flows based on credential capability and user interaction.

Never assume all ASes support PAR/JAR, nor treat a signed request object as proof of user consent or authority for scopes beyond registration.

### 11.5. Preventing downgrades and token exfiltration

- All AS, token, introspection, JWKS, revocation, and resource API endpoints require TLS with certificate/hostname verification.
- Never forward bearer/refresh tokens across cross-origin redirects or plaintext HTTP.
- Keep `code`, `code_verifier`, `client_secret`, `access_token`, and `refresh_token` out of logs, traces, and analytics.
- Never fetch JWKS URLs from an unverified token's `jku` claim; issuer/trust config must be independent of untrusted token payloads.
- Browser logout needs CSRF/cookie protections; native logout must wipe secure storage and revoke RTs/grants per policy.

### 11.6. OIDC login differs from OAuth API authorization

OAuth 2.0 focuses on **authorization delegation**. OIDC adds an **authentication** layer with ID tokens and user claims. An ID token with `aud=sales-dashboard` never becomes an `aud=orders-api` access token simply because both are JWTs signed by the same AS/OP.

When using OIDC:

1. Client verifies the ID token's issuer, audience/client, signature, timestamps, `nonce` when applicable, and session semantics.
2. Client uses an access token issued **for the target API** to call the RS.
3. RS validates AT profile, issuer, `aud`, `exp`, scope, and domain permissions—never accepting ID tokens in place of ATs.
4. `auth_time`/`max_age` govern authentication freshness, never replacing AT TTL or refresh policy.

## 12. Access token format does not dictate the OAuth flow

**JWT vs. opaque** is a **token representation and validation** choice, not a grant type. Authorization Code, Client Credentials, or Device Grant can each return JWT or opaque access tokens depending on the AS.

| Characteristic | JWT access token | Opaque access token |
| --- | --- | --- |
| Format | Usually a signed JWT (JWS) carrying profile claims | Opaque string unreadable by clients/RS directly |
| Verification at RS | Public keys/JWKS, signature, claims | Introspection or trusted AS state lookup |
| Audience | RS verifies `aud` in verified token | RS relies on trusted metadata/resource binding from AS |
| Expiration | `exp` and policy/clock skew | `active`/`exp`/TTL per introspection contract |
| Early revocation | May require denylist/state checks if verified offline | AS can return `active=false`, subject to cache lag |
| During AS outage | Can verify with cached keys per policy | Introspection may fail; must fail closed when unverifiable |

**Never choose Client Credentials just to get opaque tokens**, nor implicit just to get JWTs. These are two orthogonal axes: **authorization grant flow** vs. **token validation strategy**.

### 12.1. Access token TTL and refresh-token policy

Access token TTLs should balance risk, revocation lag, and AS load. A leaked bearer AT can be replayed until expiry. Refresh tokens allow acquiring fresh ATs yet extend session reach; the AS may mandate **rotation or sender-constrained refresh tokens**, capped lifetimes, and revocation per client type/risk.

Example:

~~~text
AT1: aud=orders-api, scope=orders.read, TTL=5 minutes
RT1: grant=user-A + client=sales-dashboard, per AS refresh policy

RT1 --valid refresh--> AT2 + RT2 (if rotation enabled)
RT1 --reused after rotation--> may trigger replay detection and revoke token family
Logout --> revoke RT/grant, clear local session/tokens
~~~

With `client_credentials`, the client normally re-authenticates to get a fresh AT; **no RT is issued by default**. SPAs and native apps must coordinate concurrent refreshes across tabs/threads/pods to avoid RT rotation races.

### 12.2. Multi-resource setups and cache keys

Token caches should differentiate at minimum **issuer, client registration, subject/actor or machine principal, tenant, audience/resource, granted scopes, token binding identity**, and session/grant per architecture. Never cache a single token by `client_id` and share it across Alice/Bob or orders/payments.

A token with valid issuer/signature/scope yet wrong `aud` must still be rejected by the RS. For sender-constrained ATs, the cache must also key by the bound key/certificate—never pairing a DPoP-bound AT with a different DPoP key or an mTLS-bound token with a different certificate.

### 12.3. Never switch flows arbitrarily on 401 or 403

When an RS returns `401 invalid_token` for an expired AT, the client may use its refresh grant or client credentials per **registered grant** to get a new AT. Never fall back from code flow to password grant. When an RS returns `403 insufficient_scope`, refreshing the same grant/scope usually cannot help; valid AS authorization is needed to obtain broader permissions.

If an RS returns 403 due to object-level authorization, the client cannot ask for `admin` to bypass domain checks; it must respect subject permissions and organizational policy.

## 13. Java/Spring Security: examples by client type

The snippets below illustrate Spring Boot/Spring Security 6.x and common abstractions. Exact class names, imports, and properties vary by version—consult your target version's documentation. **Never copy sample client secrets or private keys into production.**

### 13.1. Web backend / BFF — `authorization_code`

Server-side OAuth client registration:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            issuer-uri: https://auth.example.test
        registration:
          sales-dashboard:
            provider: company-as
            client-id: sales-dashboard
            client-secret: EXTERNAL_SECRET_REFERENCE
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read
~~~

`EXTERNAL_SECRET_REFERENCE` must be replaced with a secret securely injected from a secret manager or equivalent, never a literal usable credential. Spring Security OAuth2 Login supports OIDC login and authorized-client management:

~~~java
@Configuration
@EnableWebSecurity
class BffSecurity {

    @Bean
    SecurityFilterChain bffChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        http.logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

**Important:** This configuration shows **login and local session cleanup**, and does not automatically prove every version enables `S256` PKCE for confidential clients. Configure PKCE via an authorization request resolver if needed and verify your exact provider/client behavior. `logout()` clears the local session **without automatically revoking the RT at the AS**; coordinate revocation/logout when required by policy. Maintain proper CSRF protection on browser cookies.

### 13.2. Public SPA — AS registration without embedded secrets

Client-side pseudocode:

~~~text
onLogin():
    state = secureRandom()
    verifier = secureRandomCodeVerifier()
    challenge = BASE64URL(SHA256(ASCII(verifier)))
    persistPerTransaction(state, verifier, expectedIssuer)
    redirectExternalBrowserToAuthorize(
        response_type="code",
        client_id="spa-client",
        redirect_uri=registeredSpaRedirect,
        code_challenge=challenge,
        code_challenge_method="S256",
        state=state,
        scope="openid orders.read")

onCallback(code, state):
    validateAndConsumeTransaction(state)
    postTokenEndpointWith(code, code_verifier, client_id)
    validateTokenResponseAndOidcIdTokenWhenApplicable()
    useAccessTokenOnlyForItsAudience()
~~~

There is no `client_secret` in the SPA. `persistPerTransaction` must avoid cross-tab/session collisions or leaking the verifier to analytics. The AS must whitelist the registered redirect origin, configure CORS properly for the browser token endpoint when supported, and enforce XSS-aware token storage/RT policies.

### 13.3. Backend machine client — `client_credentials`

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            token-uri: https://auth.example.test/oauth2/token
        registration:
          inventory-worker:
            provider: company-as
            client-id: inventory-worker
            client-secret: EXTERNAL_SECRET_REFERENCE
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - inventory.read
~~~

Java manager:

~~~java
@Bean
OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService authorizedClients) {

    var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                    registrations, authorizedClients);

    manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                    .clientCredentials()
                    .build());

    return manager;
}
~~~

Acquiring the AT:

~~~java
OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
        .withClientRegistrationId("inventory-worker")
        .principal("inventory-worker-prod")
        .build();

OAuth2AuthorizedClient authorized = manager.authorize(request);
if (authorized == null) {
    throw new IllegalStateException("Client authorization failed");
}

String accessToken = authorized.getAccessToken().getTokenValue();
// Send solely over HTTPS to the resource the AS issued the token for;
// never log or send to an API with a mismatched audience.
~~~

`OAuth2AuthorizedClientManager` handles client token acquisition/reuse per configured provider and store, yet **does not guarantee** the token has the right audience unless the AS enforces resource issuance policies. Nor is it automatically a distributed single-flight coordinator across pods; implement appropriate cache keys and coordination. Never use Client Credentials examples to represent human user rights.

### 13.4. Resource server — verify AT independently of client flow

An `orders-api` may receive user-delegated ATs and/or app-only ATs depending on endpoint policy, yet **must always verify tokens addressed to it**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

~~~java
@Configuration
@EnableWebSecurity
class OrdersResourceSecurity {

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withIssuerLocation("https://auth.example.test")
                .build();

        OAuth2TokenValidator<Jwt> defaultValidator =
                JwtValidators.createDefaultWithIssuer(
                        "https://auth.example.test");

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
                jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                                "invalid_token", "Wrong audience", null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaultValidator, audienceValidator));
        return decoder;
    }

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Decoder APIs may differ depending on Spring Security version; trust metadata/JWKS only from **configured issuers**, never following issuer/JWKS URLs inside unverified tokens. Add token `typ`/profile checks, issuer/audience/time checks, allowed algorithms, distinction between user vs. app-only principals, and object-level authorization. `SCOPE_orders.read` **never** grants access to every order by itself.

### 13.5. Object-level authorization check

~~~java
@Service
class OrderService {
    private final OrderRepository repository;
    private final OrderPolicy policy;

    OrderService(OrderRepository repository, OrderPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    public OrderView get(String id, Authentication caller) {
        Order order = repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        if (!policy.canRead(caller, order)) {
            throw new AccessDeniedException("Access denied");
        }
        return OrderView.from(order);
    }
}
~~~

`OrderRepository`, `OrderPolicy`, `OrderView`, and `OrderNotFoundException` are illustrative domain abstractions. `OrderPolicy` must rely on the verified principal and trusted tenant/ownership/order-state data—never trusting raw `orderId`/`tenantId` from the request. User-delegated and app-only tokens may require **separate authorization policy branches**.

## 14. Common flow-selection mistakes and how to spot them

### 14.1. "SPA has a secret, so use Client Credentials"

An SPA embeds a client secret in its JavaScript bundle and calls `grant_type=client_credentials` to get a broad AT, then reads user data.

**What's wrong:** The secret can be extracted, the client is public, and app-only tokens can exceed user permissions. Fix with Authorization Code + PKCE for user-delegated access, or a BFF if long-lived credentials must stay protected using confidential client auth on the backend.

### 14.2. "Mobile app needs passwords because there's no backend"

A native app renders an internal form collecting Alice's password and calls the password grant. This hands passwords to the client, blocks MFA/SSO, and violates OAuth Security BCP guidance. Use an external browser + Authorization Code + PKCE, compliant native redirect URIs, secure storage, and AS consent/policy.

### 14.3. "TV lacks a keyboard, so use `device_code` and poll non-stop"

The device client polls the token endpoint every 100 ms hoping to get the AT instantly. The AS responds with `slow_down`, rate limits, or flags abuse. Honor the issued `interval`, back off when receiving `slow_down`, stop on `expired_token`/`access_denied`, and design clear UI helping users verify the exact device to stop device-code phishing.

### 14.4. "Backend has client credentials, so it can act for Alice"

`orders-api` receives a refund request from Alice and uses its `payments.admin` service AT to issue the refund because the service has permission. If Alice lacks refund authority, the service becomes a **confused deputy**. Enforce caller/domain authorization; when downstream needs user context, use policy-governed Token Exchange/OBO rather than silently escalating rights.

### 14.5. "Same issuer means access tokens can be forwarded"

An `aud=orders-api` token is sent to `payments-api` because both trust `https://auth.example.test`. If payments skips audience checks, clients misuse tokens across boundaries. Each RS must enforce its expected audience, or clients must obtain a fresh AT targeted to that resource.

### 14.6. "OIDC ID token is a JWT, so it can call APIs"

The frontend sends an ID token with `aud=spa-client` as a bearer AT to `orders-api`. Its signature may be valid, yet it was issued for **client user authentication**, not API authorization. The RS must reject ID tokens; frontends must send an `aud=orders-api` access token.

### 14.7. "If the AT TTL is short, long-lived RTs are always fine"

The AT has a 5-minute TTL, while an RT stored in browser storage is stolen via XSS without rotation/revocation. The attacker keeps minting new ATs. Harden storage, enforce refresh rotation/sender constraints, cap lifetimes, support revocation and incident response, and evaluate a BFF.

### 14.8. "On 401, switch to another grant until one works"

A client gets `invalid_grant` from a reused authorization code and retries with `grant_type=password`, or gets `insufficient_scope` and requests a client-credentials admin token. That is a dangerous **authorization bypass/fallback**. Recovery must remain inside the registered grant rather than pivoting to weaker flows or higher privileges when the primary flow fails.

### 14.9. "CORS locks down origins, so the API needs no token checks"

A browser-facing API enables a CORS allowlist and treats requests from allowed origins as authenticated. Non-browser clients bypass browser CORS enforcement completely and call the API directly. The RS must still verify bearer tokens and object permissions; CORS only restricts cross-origin browser reads within its scope.

### 14.10. "Logout just clears the cookie"

The browser deletes the session cookie while the backend RT stays active, or a native app deletes the AT while leaving the RT intact. Anyone holding the RT can still obtain fresh ATs. Close local sessions, revoke RTs/grants per policy, coordinate active refreshes, and account for unexpired ATs.

## 15. Flow test matrix by client type

A test environment should include a test AS, test JWKS/introspection, public/confidential client registrations, browser/native/device simulators, and two RSes (`orders-api`, `payments-api`). Never use production credentials in tests or captures. **Every negative test needs a matching positive test** so passes aren't illusions caused by a broken AS or network rejecting everything.

| ID | Client type / scenario | Expected result |
| --- | --- | --- |
| F01 | Confidential web client Code + PKCE, valid redirect/`state`/client auth | Code exchanges cleanly within approved scope/audience |
| F02 | Web client wrong client secret/private-key assertion | AS rejects client authentication |
| F03 | Web callback has wrong or non-matching `state` | Client rejects without exchanging code |
| F04 | Valid authorization code yet wrong `code_verifier` | AS rejects token request |
| F05 | Same authorization code exchanged a second time | AS rejects single-use replay |
| F06 | Unregistered redirect URI | AS refuses to issue code to that URI |
| F07 | Browser BFF receives AT/RT from AS | Tokens stay server-side; RT never returned to frontend |
| F08 | BFF session cookie lacks CSRF defense on state-changing endpoint | Tests flag/block unauthorized cross-site requests |
| F09 | SPA Code + PKCE without client secret | AS accepts valid public client registration and PKCE |
| F10 | SPA embeds `client_secret` in JavaScript claiming to be confidential | Review/test flags secret exposure; no unauthorized app-only rights |
| F11 | SPA omits PKCE or uses a policy-disallowed method | AS rejects or refuses grant per policy |
| F12 | SPA tries `response_type=token` implicit when disabled on AS | AS rejects legacy implicit flow |
| F13 | SPA with refresh-token rotation and two tabs refreshing same RT | Client coordinates; AS triggers reuse detection per policy |
| F14 | Native external browser + PKCE + valid redirect | Authorization succeeds; callback matches transaction |
| F15 | Native callback intercepted by another app without PKCE verifier | Cannot exchange code at AS |
| F16 | Native app uses loopback redirect with random port per profile | AS accepts registered loopback URI per rules |
| F17 | Native app binds loopback listener to external interface | Tests/checks detect and prevent exposure |
| F18 | Native app hardcodes secret in binary | Never treated as confidential client via embedded secret |
| F19 | Native app uses embedded WebView to collect user password | Architectural failure; replace with external browser |
| F20 | Device grant receives `authorization_pending` | Polls per interval without treating as token issuance |
| F21 | Device grant receives `slow_down` | Increases interval per RFC 8628 |
| F22 | Device code `expired_token` or `access_denied` | Stops polling and shows appropriate status |
| F23 | Device phishing: attacker tricks user into confirming another session | AS/UI clarifies client/device and restricts grants; defenses active |
| F24 | Registered service Client Credentials for inventory | AS issues AT with inventory audience/scope |
| F25 | Service lacks valid client authentication | AS rejects grant |
| F26 | Client Credentials token sent to user-only endpoint | RS rejects when policy requires user-delegated principal |
| F27 | Service requests scope/resource outside allowlist | AS rejects or narrows per policy |
| F28 | `aud=orders-api` AT forwarded to payments | Payments rejects wrong audience |
| F29 | AS-supported Token Exchange with valid subject/actor/resource | Issues downstream AT with right rights and audience |
| F30 | Token Exchange requests `payments.admin` without caller permission | AS rejects privilege escalation |
| F31 | Token Exchange unsupported by AS | Never falls back to unauthorized service admin token |
| F32 | OIDC ID token used as AT to call API | RS rejects token type/audience confusion |
| F33 | JWT AT with valid signature/issuer yet missing required `aud` | RS rejects |
| F34 | Expired JWT AT sent by client | RS returns invalid token; client recovers within grant |
| F35 | Opaque AT introspection returns `active=false` | RS rejects |
| F36 | Introspection or JWKS TLS fails | Fail closed; never grant access without proof |
| F37 | Token scope matches yet object belongs to another tenant | RS rejects per domain authorization |
| F38 | Refresh token revoked/logged out yet client tries refreshing | AS rejects; client does not loop infinitely |
| F39 | DPoP/mTLS-bound AT used with mismatched key/certificate | RS rejects sender binding |
| F40 | Token cache keyed only by `client_id` mixes Alice/Bob or orders/payments | Test catches bug; must partition by principal/audience |
| F41 | Multi-AS callback has issuer differing from transaction | Client rejects mix-up |
| F42 | Redirect after token endpoint to unfamiliar host | Client refuses to forward credentials across redirects |
| F43 | Browserless CLI runs where AS supports device grant | Completes device authorization via user on another device |
| F44 | Client Credentials job assumes RT even when AS omits RT | Client never assumes RT exists; re-authenticates with client credentials |
| F45 | Authorization Code flow returns narrower `scope` than requested | Client uses **granted scope**, never assuming requested scope passed |
| F46 | User consented to scope yet lacks record permissions | RS still denies per object/tenant policy |
| F47 | AS issues multi-audience token outside client policy | Test flags issuance flaw and enforces resource scoping |
| F48 | API Gateway validates generally while downstream skips `aud` | Route/backend test catches cross-resource token substitution |

### 15.1. Separating flow bugs from token-verification bugs

Suppose test F28 gets 401 due to a broken JWKS fetch. That **does not prove** payments checks audience. Prepare:

~~~json
{
  "access_token_for_orders": {
    "iss": "https://auth.example.test",
    "aud": ["orders-api"],
    "scope": "orders.read"
  },
  "access_token_for_payments": {
    "iss": "https://auth.example.test",
    "aud": ["payments-api"],
    "scope": "payments.read"
  }
}
~~~

These JSON objects are **test claim descriptions**, not JWTs. Sign valid test ATs with proper `exp` and profile so the `aud=payments-api` token passes payments validation while `aud=orders-api` is rejected by payments. Then verify the API still enforces domain ACLs.

### 15.2. Testing concurrency and uncertain outcomes

**Authorization codes** must be single-use: two concurrent code exchanges at the AS yield at most one winner; a client losing the response must not expect the AS to resend the old token. **Refresh token rotation** must coordinate concurrent tabs/pods via single-flight/token-store versioning/CAS while the AS keeps enforcing reuse detection. **Device polling** across multiple polls before approval is normal, provided it obeys interval/rate limits.

If the token endpoint times out after the AS committed, the client must treat the outcome as **unknown** and handle per grant—never blindly retrying single-use credentials or falling back to broader grants.

### 15.3. Checking logs and network

Across every flow, verify:

- Zero access tokens, refresh tokens, authorization codes, PKCE verifiers, or client secrets/private keys in logs, metric labels, URLs, or analytics.
- Browsers, native apps, and services verify TLS certificates/hostnames for AS and RS; never use `trust-all`.
- `device_code` is never logged; `user_code` displays cleanly with bounded lifetime.
- Never forward `Authorization` headers to unapproved hosts/resources.
- 401/403 responses never leak raw tokens or private details about signing keys.

## 16. Four flow-selection problems with solutions

### Problem A: Admin portal with a backend needing user sessions

An admin app has a Java backend and React frontend, needing SSO login and `orders-api` calls on Alice's behalf. The team wants the SPA to fetch AT/RT itself because "React OAuth SDKs are convenient."

**Analysis:** The app has a backend capable of protecting credentials, sensitive workflows, and user sessions. **A BFF with Authorization Code + PKCE and OIDC** is a strong choice so the browser never directly holds RTs. The backend keeps AT/RT in a protected store while the browser uses an `HttpOnly`/`Secure` session cookie with CSRF defenses and backend permission checks before calling APIs. Using a direct SPA is still viable with Code + PKCE, provided the XSS threat model and refresh policies are accepted.

**Do not choose:** Client Credentials for browser calls on Alice's behalf; password grant to collect user passwords; implicit merely because the frontend uses React.

### Problem B: Offline-capable mobile app without a dedicated backend

A mobile app needs users to log in at the IdP and sync data once online. A developer suggests bundling a `client_secret` inside the app and using Client Credentials.

**Analysis:** Native apps are **public clients**; bundled secrets cannot stay secret from users or attackers inspecting the app. Choose **Authorization Code + PKCE via an external browser**, using profile-compliant native redirect URIs, OS secure storage, narrow-audience access tokens, and AS-enforced RT rotation/expiry if long-term sync is required. On logout, delete local credentials and revoke RT/grants per policy. Offline access is appropriate only when permitted by threat model and AS—never retain infinite tokens just to "support offline."

**Do not choose:** Embedded shared client secrets, password grants, or ID tokens as API access tokens.

### Problem C: TV needs account login and API calls

A TV is awkward for typing usernames/passwords; the user has a smartphone. A developer wants to show a QR code pointing to an arbitrary TV-hosted website.

**Analysis:** Choose **Device Authorization Grant** when supported by the AS. The TV obtains `device_code` and `user_code`, displays the **AS-issued verification URI**, and the user confirms on the real IdP site while the TV polls at the right interval. The AS must mitigate device-code phishing by showing client/device/scopes and requiring the user to confirm a session they actively started.

**Do not choose:** Collecting passwords directly on the TV, polling every 100 ms, or trusting an unapproved third-party verification URL.

### Problem D: Order service calling Payment service

Alice calls orders to cancel an order; orders must ask payments to refund it. The service already holds an app-only `payments.admin` token used for maintenance.

**Analysis:** Because the refund is **Alice's action**, verify Alice has permission to refund that exact order and choose an appropriate delegation model. When payments needs user/actor context, use policy-governed **Token Exchange/OBO** through the AS/STS to obtain an `aud=payments-api` AT with narrow scope. App-only service credentials belong strictly to separately authorized system jobs, never as a fallback when user token exchange fails.

**Do not choose:** Forwarding an `aud=orders-api` AT to payments, or exercising `payments.admin` while bypassing Alice's permissions.

## 17. Pre-production flow selection checklist

### 17.1. Classify the client accurately

1. **Execution location:** Does token handling run in a browser, native app, server/BFF, or automated workload?
2. **Secret-holding capability:** Can the client genuinely protect secrets/private keys from users and untrusted scripts? If not, classify as **public**.
3. **End-user presence:** Should access tokens represent delegated user authority or an app-only service identity?
4. **Browser capability:** Can it use an external/system browser and safe redirect URIs? If not, does the AS support Device Grant?
5. **Multi-hop:** Must RS B be called on behalf of a user authenticated at RS A? Are token exchange/OBO and actor/subject policies in place?

### 17.2. Configure the right grant and client authentication

6. **Code + PKCE:** Do interactive public clients use Authorization Code + `S256` PKCE plus `state` and OIDC `nonce` when applicable?
7. **Confidential clients:** Do backends enforce registered client authentication with protected secret/key storage, rotation, and audit?
8. **Native redirects:** External browser, profile-compliant URI dispatch/loopback, and zero embedded password WebViews?
9. **Device polling:** Are `interval`, `slow_down`, `expires_in`, anti-phishing UI, and stopping conditions handled?
10. **Machine access:** Do Client Credentials/workload identities avoid impersonating users, use narrow scopes/audiences, and cache ATs safely?
11. **Deprecated/insecure flows:** Are implicit and ROPC disabled as defaults, with zero fallback to stronger grants after errors?

### 17.3. Authorization, tokens, and lifecycle

12. **Issuer and metadata:** Do AS/token/JWKS endpoints come from trusted config rather than unverified `iss`/`jku` URLs?
13. **Client registration:** Are redirect URIs, grants, scopes, client auth methods, and audience allowlists strictly governed?
14. **Scope/consent:** Does the AS grant only client/user/admin-approved permissions and reflect granted scopes in token responses?
15. **Audience:** Does each RS accept only ATs meant for it, even when sharing an issuer with other services?
16. **Token purpose:** Do APIs reject ID tokens, refresh tokens, and JWT client assertions presented as access tokens?
17. **RS authorization:** Are signature/introspection, `iss`, `aud`, `exp`, scope, tenant, object ACLs, and actor/service policies verified?
18. **Refresh/revocation:** Are rotation or sender constraints enforced by client type, with single-flight handling and logout/RT/grant revocation?
19. **Unexpired ATs:** How fast must logout or demotion take effect, and do offline JWTs or introspection caches meet that SLA?
20. **Token storage:** Have browser, native secure storage, backend secret stores, and cache keys been threat-modeled?

### 17.4. Network, logs, and testing

21. **TLS:** Is certificate/hostname validation active across AS, token endpoint, JWKS/introspection/revocation, and all API hops?
22. **Redirect security:** Are credentials blocked from leaking across cross-origin redirects or HTTPS-to-HTTP downgrades?
23. **Sender constraints:** If using DPoP/mTLS, do RSes verify key/cert bindings and per-request proofs?
24. **Logging:** Are raw AT/RT, codes, `code_verifier`, client assertions, and client secrets/private keys excluded from logs/traces?
25. **Tests:** Do negative/positive tests cover every flow, code replay, issuer mix-up, wrong audience, domain policies, logout races, device polling, and token exchange?

## 18. Self-check questions

**Question 1.** An SPA includes `client_id` and a `client_secret` string inside its JavaScript bundle. Is it a public or confidential client?

**Answer:** **Public client**. Embedded secrets can be extracted and do not prove confidential client identity. Interactive SPAs normally use Authorization Code + PKCE, or move token handling to a BFF if architecture allows.

**Question 2.** A website has a backend and a React frontend. Does simply having a backend make tokens automatically safe?

**Answer:** No. Check **where token endpoint calls, AT/RT storage, and API calls actually run**. If the browser still holds RTs, that tier carries public-client risks; a true BFF keeps tokens on the backend behind a session cookie with CSRF/XSS controls.

**Question 3.** Can a mobile app use Client Credentials with an embedded client secret to read Alice's data?

**Answer:** No. Mobile apps are public clients, and Client Credentials represents **service** privileges rather than user delegation. Use an external browser + Authorization Code + PKCE with Alice's permissions at AS/RS.

**Question 4.** Must a CLI on a browserless server always use the password grant?

**Answer:** No. When user delegation is needed and supported by the AS, Device Authorization Grant can fit; for standalone machine jobs, Client Credentials/workload identity is right. Never collect user passwords as a shortcut.

**Question 5.** What does Authorization Code + PKCE protect, and does it turn an SPA into a confidential client?

**Answer:** PKCE binds the authorization code to the transaction's verifier, mitigating code interception. It **does not** turn a public client into a confidential one, nor replace redirect/`state`/client policies or token storage protections.

**Question 6.** Device Grant polls every 5 seconds and the AS returns `slow_down`. What must the client do?

**Answer:** Increase the polling interval per RFC 8628 (by at least 5 seconds), avoid parallel polling, and stop when denied, expired, or tokens are issued.

**Question 7.** An access token is a JWT; does that prove it was issued via the Authorization Code flow?

**Answer:** No. **JWT/opaque** describes token format, not **grant type**. JWTs can be issued via Client Credentials, Code flow, Device Grant, or other profiles depending on the AS.

**Question 8.** Service A holds an app-only `payments.admin` token. May it use that token to process any payment request from Alice?

**Answer:** No. When the action exercises Alice's authority, verify user/domain authorization; broad app-only tokens must not bypass caller permissions. Token Exchange/OBO may fit when supported by AS/RS.

**Question 9.** Can an `aud=orders-api` access token be used at `payments-api` when both share an issuer and identically named scopes?

**Answer:** No. Payments must enforce its own expected audience; the AS can issue a new token for the right resource via an appropriate flow/grant.

**Question 10.** When an SPA receives `401 invalid_token`, should it automatically try `grant_type=password` or Client Credentials?

**Answer:** No. Clients must recover strictly within their **registered grant and session policy**, such as valid refresh or fresh authorization. Never switch to weaker flows or broader privileges to paper over errors.

**Question 11.** If the AS granted `orders.read` when the client asked for `orders.read orders.write`, may the RS rely on the requested scopes?

**Answer:** No. Only **granted scopes** in verified tokens/metadata are valid, alongside RS ownership/tenant/ACL checks.

**Question 12.** May an OIDC ID token with `aud=sales-dashboard` and `sub=alice` be sent as a bearer token to the Orders API?

**Answer:** No. ID tokens are for OIDC clients authenticating end-users; RSes require an access-token profile with `aud=orders-api` plus scope and domain permissions.

## 19. Authoritative references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): four OAuth roles, client types, authorization grants, scopes, and token endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance, avoiding ROPC/implicit, anti-theft and replay controls.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the authorization code flow with code challenge/verifier.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external browsers and native redirect URIs.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): device codes, user codes, polling, and `slow_down`.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): handling issuer/mix-up in authorization responses.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): AS metadata and endpoints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resources/audiences in authorization and token issuance.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject/actor tokens and downstream resource delegation.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR)](https://www.rfc-editor.org/rfc/rfc9126), [RFC 9101 — JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101): hardening authorization requests where supported by the AS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending bearer ATs to RSes, handling `invalid_token` and `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims, issuer, audience, and JWT AT profile.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque token validation and token revocation.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, OIDC login, `nonce`, `auth_time`, and authentication vs. authorization.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html), [OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html), [Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): integrations for web/BFF, outbound tokens, and inbound tokens.

**Key takeaway:** **Choose OAuth 2.0 flows based on credential-holding capability, browser/native/device environment, and user vs. service authority**—not on whether tokens are JWTs or which frontend framework is used. **Authorization Code + PKCE** fits user-interactive web/SPA/native apps with client-appropriate token storage; **Client Credentials** fits services acting under their own privileges; **Device Authorization Grant** fits input-constrained devices; **Token Exchange/OBO** fits AS-authorized downstream delegation. Across every flow, access tokens must carry the **right issuer, audience, scope, lifetime, and purpose**, be transported and stored safely, and undergo **object-level authorization** at the resource server before granting access.
