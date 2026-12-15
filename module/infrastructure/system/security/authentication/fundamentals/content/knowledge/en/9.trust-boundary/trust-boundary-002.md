# Client and Server

## 1. What Is the Client–Server Trust Boundary?

In an authentication system, a **trust boundary** is where data or requests cross from a domain that the system cannot fully control into a domain with its own verification rules and authority. The most common boundary is **client ↔ server**: a browser, mobile app, or CLI sends credentials, assertions, cookies, and business requests to an authentication server or API.

**Foundational principle:** The server must never treat client-asserted data as truth merely because it originated from an application written by the same engineering team. Users can modify JavaScript, call APIs directly, tamper with requests, run outdated app versions, use automated tools, or have their machines controlled by malware. UI-level checks are helpful for user experience, but they have no authority to replace server-side verification.

For example, the frontend may hide a “Delete Account” button for unauthorized accounts. A custom client can still send the delete request directly. The server must verify **who is calling**, **whether the session/token is valid**, **whether authentication is sufficiently strong**, and **whether that user has permission to perform the operation on the specific resource**.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the client–server boundary spans credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Understanding this boundary properly helps prevent phishing, replay, login abuse, session hijacking, and authorization flaws.

After this lesson, learners will be able to:

- Identify data sources that are **untrusted by default** at every step of login and API calls.
- Distinguish client-side UX checks from server-side **verification and security decisions**.
- Model password + MFA, WebAuthn/passkey, cookie session, and OAuth/OIDC flows across boundaries.
- Design defenses against CSRF, XSS, replay, session fixation, phishing, and header spoofing.
- Test UI bypasses, request tampering, principal manipulation, and direct endpoint calls.

## 2. Clients Operate Outside the Server's Control

“Client” encompasses many different components; technical protections vary, but **clients must never be assumed to have authority over identity or permissions**.

| Client Type | What Can It Legitimately Do? | What the Server Must Not Blindly Trust |
| --- | --- | --- |
| **Web browser** | Render UI, accept input, execute WebAuthn, and send requests | DOM, JavaScript, hidden inputs, `localStorage`, UI-computed login state |
| **Mobile app** | Call APIs, use OS keystores, trigger local biometrics | That every app instance is untampered; that submitted device/root flags are truthful |
| **Desktop/CLI app** | Initiate authorization flows, use issued tokens/credentials | That secrets hardcoded inside the binary remain confidential |
| **Third-party client** | Call endpoints per public protocol | That it obeys primary application UI constraints or business logic |
| **Bot/script** | Construct syntactically valid HTTP requests | Real human interaction; that CAPTCHA or MFA steps passed merely because a flag was sent |
| **Service client** | Call APIs using mTLS, client assertions, or issued tokens | Self-asserted service identity headers or certificate text in payload as proof of private key possession |

A browser having a *same-origin policy* and a phone having secure hardware do not make the entire request payload trustworthy. These mechanisms partially protect the environment and protocol, yet the server must still verify **authentication evidence** and **access policies**.

### 2.1. Distinguishing “Client-Controlled” from “Server-Authoritative”

| Data/Behavior | What the Client Can Propose or Send | Who Has Authority to Verify/Decide |
| --- | --- | --- |
| Login username/email | Input value | Server resolves identity without assuming account existence |
| Password/OTP | Candidate proof | Verifier checks secret, attempt limits, expiration, and flow state |
| Challenge ID, nonce | Reference in request | Server checks freshness, binding, expiration, and consumption rules |
| User ID in URL or JSON | Target object requested | Server checks session/principal and permission on that object |
| `role`, `isAdmin`, `mfaPassed` fields | Arbitrarily sendable if API accepts them | Server must ignore or compare against authoritative data |
| WebAuthn assertion | Signature and authenticator data | Server verifies registered public key, challenge, origin, RP ID, and policy |
| Session cookie | Browser automatically sends issued value | Server looks up/verifies session, TTL, rotation, revocation, and context |
| Access token | Client presents token to API | API verifies issuer, audience, signature/introspection, expiration, scope, and permissions |
| CAPTCHA/risk score | Signals from widget/SDK | Server verifies proof with the issuer and evaluates policy |
| Redirect URI/callback | Client may propose in some flows | Authorization Server accepts only values matching registration and protocol |

**A skipped server check can never be compensated by a hidden frontend button.**

## 3. Visualizing Flows and Trust Boundaries

~~~mermaid
flowchart LR
    subgraph UNTRUSTED[Client and user-controlled environment]
        U[User or program]
        B[Browser / Mobile / CLI]
        U --> B
    end
    subgraph SERVER[Authoritative system]
        G[Gateway / Reverse Proxy]
        A[Authentication Server]
        S[Session Store / Key Store]
        R[Resource Server / API]
        P[Policy and permission data]
        G --> A
        A <--> S
        G --> R
        R <--> P
    end
    B -->|TLS: request, credential, cookie, token| G
    A -->|Session, challenge, auth result| B
    R -->|Authorization-checked response| B
~~~

This is a simplified two-domain diagram. In real systems, there are also sub-boundaries: **gateway → backend**, **backend → database**, **application → IdP**, **authorization server → API**, and **device → authenticator**. Components inside the same data center can still belong to different trust domains if operational privileges, keys, or service identities differ.

A transaction crossing a boundary should follow the rule of **verify at the point of use**:

1. Input data is validated for type, size, format, and semantics.
2. Credentials or tokens are verified per protocol by the authoritative component.
3. The principal is derived from **verified results**, never from self-asserted client fields.
4. Authentication policies (MFA, freshness, step-up) are checked per operation.
5. Authorization is enforced at the API/server where the resource is accessed.
6. Only permitted data is returned; sensitive information is protected in transit and logging.

## 4. Three Distinct Kinds of Trust

### 4.1. Trust That the Transport Channel Is Authentic

**TLS/HTTPS** protects confidentiality and integrity of data over the network and gives the client a basis to authenticate the server via properly validated certificates. HSTS can help mitigate HTTP downgrade risks in browsers when configured appropriately.

However, HTTPS **does not prove** the party on the client side is the account owner. An attacker using `cURL` can still send valid HTTPS requests. Similarly, TLS does not stop XSS-compromised JavaScript, malware on the client host, or a user modifying the payload directly.

### 4.2. Trust That Credentials/Tokens Are Valid

The server verifies passwords, TOTP, WebAuthn, certificates, or tokens according to their protocols. Results may confirm **control of a registered authenticator** or that **a trusted issuer issued an assertion** for a specific recipient.

Trust depends on verifying all required attributes, such as expiration, nonce/challenge, signature, revocation state, subject, and audience. A base64-decodable JWT string or a certificate submitted as plain text is **insufficient** to establish identity.

### 4.3. Trust That the Operation Is Permitted

After authentication, the server must verify the user has permission for the **specific resource and action**. This is authorization, which differs from authentication.

For example, user A's session can read profile A. If the client changes the path to profile B, the backend must verify permission on B and deny if unauthorized. Trusting `userId` from a request can lead to **IDOR/BOLA** (*Insecure Direct Object Reference / Broken Object Level Authorization*).

## 5. Passwords and MFA: The Client Only Supplies Candidate Proof

Consider a password + TOTP login flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth Server
    participant D as Credential/Session Store
    C->>A: 1. Username + password over HTTPS
    A->>D: 2. Verify password hash and account status
    D-->>A: Verification result
    A-->>C: 3. MFA challenge (flowId, expiry)
    C->>A: 4. flowId + TOTP
    A->>D: 5. Verify binding, TOTP, rate limit, replay
    D-->>A: MFA result
    A->>D: 6. Create/rotate session, store auth context
    A-->>C: 7. Secure session cookie
    C->>A: 8. Subsequent request with cookie
    A->>D: 9. Verify session and policy
~~~

**Decision point:** After the password succeeds but MFA is not yet complete, the server must maintain a **pending flow state** with restricted scope. Never issue a full-access session simply because the UI is displaying an OTP prompt.

A flawed design:

~~~text
Client:
    if passwordResponse.ok:
        localStorage.setItem("mfaPassed", "true")

Request:
    POST /transfer
    { "userId": "alice", "mfaPassed": true, "amount": 1000 }

Server:
    if request.body.mfaPassed:
        executeTransfer()
~~~

An attacker can call the endpoint directly with `mfaPassed = true`. That field proves nothing about whether an OTP was verified by the verifier.

Replace it with an authoritative server-side design:

~~~text
Server:
    session = verifyAndLoadSession(request)
    if not session.valid:
        rejectUnauthenticated()

    principal = session.principal
    authContext = session.serverVerifiedAuthenticationContext

    if operation.requiresRecentMFA
       and not policy.meetsRequirement(authContext):
        requireStepUp()

    if not authorization.canTransfer(principal, request.accountId):
        rejectForbidden()

    executeTransferWithinBusinessRules()
~~~

This is **pseudocode**. Authentication and permission decisions must use server-controlled state. Amount, account ID, and operation type parameters still require input validation and business rule checks.

### 5.1. Binding Challenges to Transactions

An MFA challenge must be bound to the **correct flow, principal, and action when needed**, with expiration and attempt limits. Do not merely verify “this OTP matches this account” and accept it for unrelated flows.

TOTP requires policies preventing brute-force guessing and code reuse within the time window per applicable standards. WebAuthn requires verifying non-reuse of challenges and relying party constraints. For critical actions, transaction details may be confirmed through appropriate mechanisms to mitigate relay risks or unintended user approvals.

## 6. Passkey/WebAuthn: Client-Submitted Proof Verified Server-Side

Passkeys use a public-key cryptography model. The authenticator holds the private key; the relying party stores the registered public key. The browser and authenticator cooperate to generate an **assertion** over a challenge; the server must verify it before acceptance.

A conceptual login flow:

1. The client requests to start a flow for an account or an appropriate credential discovery mechanism.
2. The server issues a sufficiently strong random challenge; stores flow state, expiration, and relying party context.
3. The browser calls the WebAuthn API; the authenticator creates a signature using the registered private key, along with authenticator data and client data.
4. The client sends the response to the server. The response remains **untrusted client data** until checked by the verifier.
5. The server verifies the challenge, origin, RP ID hash, credential ID/public key, signature, and **User Presence (UP)** / **User Verification (UV)** flags as required.
6. Only when policy is satisfied does the server bind the principal to the authentication event and issue the appropriate session/token.

**Why is it phishing-resistant?** WebAuthn binds the ceremony to the relying party/origin. A spoofed site on a different origin cannot produce a valid assertion for the legitimate relying party under standard rules when the server verifies properly. In contrast, passwords and TOTP can be tricked into a spoofed page and relayed.

**Why is the client–server boundary still required?** Never trust a JSON string like `webauthnSuccess: true` or treat a device biometric prompt as completion proof. The server must verify the cryptographic signature and constraints. Phishing resistance also does not establish authorization or prove a user's legal name.

## 7. Cookie Sessions: Maintaining Post-Authentication State

In web applications, the server can generate an **unpredictable session ID**, store corresponding state in the backend, and send a cookie to the browser.

~~~http
HTTP/1.1 302 Found
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /account
Cache-Control: no-store
~~~

- **Secure:** The cookie is sent only over secure connections per browser rules.
- **HttpOnly:** Reduces direct JavaScript access to reading the cookie; **does not completely stop XSS** from calling APIs on the user's behalf.
- **SameSite:** Restricts certain cases where cookies are attached to cross-site requests; choose `Lax` or `Strict` depending on usage flows.
- **`__Host-` prefix:** Supporting browsers enforce `Secure`, `Path=/`, and no `Domain` attribute, mitigating certain cookie-scoping risks.
- **Session ID:** Must have sufficient randomness and must not contain passwords or readable sensitive business data.

### 7.1. Every Request Must Verify Session and Permissions

The backend must not treat the mere presence of a cookie as sufficient. Every request protecting a resource must verify the session:

- Was it issued by the system and does it still exist?
- Has it neither exceeded idle/absolute timeouts nor been revoked?
- Who is the principal? Which tenant? Did a credential/recovery change affect the session?
- Does the operation require recent MFA or a higher authentication assurance level?
- Is the principal authorized for the specific resource?

When the user completes login or steps up authentication, **rotating/regenerating the session ID** prevents *session fixation*. Logout, suspected compromise, or credential changes may require revoking sessions per policy.

### 7.2. Why Does CSRF Still Exist with Cookies?

Browsers may automatically attach cookies to requests matching their scope. An attacker can lure a user to a page containing a form or request targeting the legitimate application. If state-changing endpoints rely solely on cookies, **Cross-Site Request Forgery (CSRF)** risk arises.

Defenses typically include session-bound CSRF tokens, `Origin`/`Referer` or Fetch Metadata checks per design, sensible `SameSite` rules, avoiding state changes via `GET`, and re-authentication for sensitive actions. **`SameSite` does not replace all CSRF defenses**, especially in same-site scenarios or specialized integration flows.

XSS and CSRF have distinct relationships: XSS allows malicious code to run inside the valid origin; a CSRF token can be read or leveraged by malicious code executing in that same origin. Thus XSS prevention via context-aware output encoding, CSP where appropriate, and restricting untrusted scripts is also necessary.

## 8. Access Tokens, ID Tokens, and Refresh Tokens Across Client–Server

Not every system uses session cookies. APIs or SSO applications may use tokens; each token type has its own audience and purpose.

| Artifact Type | Primary Recipient | What Can the Client Do? | What Must the Server Do? |
| --- | --- | --- | --- |
| **Authorization code** | Token endpoint | Receive from redirect and exchange per protocol | Verify redirect URI, expiration, flow state, PKCE/client auth as applicable |
| **ID token (OIDC)** | OIDC client/relying party | Verify or pass to backend per architecture | Verify issuer, audience, signature, expiration, nonce/flow; do not use as API access token |
| **Access token** | Resource server/API | Present to access API | Verify token issuer, audience, expiration, scope/permissions, and accepted token type |
| **Refresh token** | Token endpoint | Use per policy to obtain new tokens | Control lifecycle, binding/rotation/reuse detection as appropriate |
| **Session cookie** | Session-managing backend | Sent automatically by browser | Look up/verify session state, CSRF, authorization, and step-up |

**JWT is a format, not a security guarantee on its own.** Being able to base64-decode a payload or read header fields does not make claims trustworthy. APIs must accept only tokens of the expected type and intended target; verify exact trusted algorithms/keys and policy, and avoid confusing **client-bound ID tokens** with **resource-server access tokens**.

### 8.1. Bearer Tokens and Device Boundaries

With a **bearer token**, whoever holds the token can attempt to use it within its validity period and scope. Consequently, tokens are high-value targets if stolen from memory, logs, URLs, or unprotected storage. Controls may include:

- Short-lived access tokens with minimal scope and audience.
- Never placing tokens in URLs or logs; weigh risks of storing tokens in JavaScript-accessible storage.
- Using a Backend-for-Frontend (BFF) or server-side token storage where appropriate so the browser only holds a protected session cookie.
- For public clients, enforcing PKCE and required flow protections; never assuming secrets embedded in JavaScript or mobile binaries remain confidential.
- Considering sender-constrained tokens such as DPoP or mTLS where supported to reduce the replay value of stolen tokens.
- Designing revocation, refresh token rotation, and reuse detection when required by policy/protocol.

**No single token storage choice protects against every risk on its own.** `HttpOnly` cookies limit direct JavaScript theft but require CSRF controls; tokens in JavaScript avoid automatic cookie attachment in some architectures but are exposed if XSS occurs. Choose the architecture based on the threat model and application goals.

### 8.2. OIDC Authorization Code + PKCE

A standard flow typically includes:

1. Client initiates an authorization request with **`state`** to prevent transaction confusion/OAuth CSRF, **PKCE `code_challenge`**, and appropriate OIDC parameters such as **`nonce`** when needed.
2. Browser navigates to the Authorization Server/IdP over HTTPS; the IdP authenticates the user and collects consent when applicable.
3. IdP redirects with an **authorization code** to the registered redirect URI.
4. Client or backend exchanges the code at the token endpoint, presenting **`code_verifier`** and client authentication credentials if confidential.
5. ID token recipient verifies **`iss`, `aud`, `exp`, signature, and `nonce` as applicable**; APIs verify access tokens per their contract with the Authorization Server.
6. Application establishes a session or uses tokens within granted scope, ignoring browser-asserted request parameters such as `roles` or `aal`.

**PKCE** binds authorization code exchange to the party that created the code challenge, but it does not replace verifying issuer, audience, state, redirect URI, or API access permissions. **`state`** and **`nonce`** serve different purposes; avoid calling them a single generic “anti-everything token.”

## 9. API Authorization: Resource Boundaries

A common mistake is enforcing permissions on the client or checking only **is logged in**, while omitting **object-level permissions**.

Example endpoint:

~~~http
GET /api/users/user_b/invoices
Authorization: Bearer <access-token-of-user-a>
~~~

The API must verify the token, establish principal `user_a`, and check whether `user_a` is allowed to view `user_b`'s invoices. If not, return a denial response per policy. Never use `user_b` from the path to construct the principal.

Update endpoints must also validate client-submitted fields. If JSON contains `role`, `tenantId`, `ownerId`, or `isVerified`, the server needs explicit rules on which fields are mutable; avoid **mass assignment** copying untrusted input into authoritative attributes.

~~~text
function getInvoices(request):
    auth = authenticateRequest(request)
    if not auth.valid:
        return 401

    principal = auth.principal
    targetUser = request.path.userId

    if not authorization.mayReadInvoices(principal, targetUser):
        return 403

    return invoices.fetchFor(targetUser)
~~~

If resource existence must be concealed, the application may return a different error status per policy. What matters is **never leaking data** and ensuring decisions are made server-side.

### 9.1. Tenant and Linked Object Controls

In multi-tenant systems, the trust boundary also involves `tenantId`. Selecting a tenant in the UI does not prove the account belongs to that tenant. The backend must verify the current tenant is permitted for the principal and apply authorization filters to every query.

Similarly, linking accounts across OIDC/SAML must rely on **verified issuer and subject**, combined with a properly authenticated account linking flow. Two IdPs asserting the same email address does not mean the two subjects can be merged automatically.

## 10. How Do CORS, CSP, Same-Origin Policy, and CSRF Differ?

These mechanisms are often mistaken for authentication or authorization:

| Mechanism | Purpose | Key Limitation to Remember |
| --- | --- | --- |
| **Same-Origin Policy (SOP)** | Restricts scripts from one origin reading/interacting with resources from another origin under browser rules | Does not stop non-browser tools from calling APIs; does not check business permissions |
| **CORS** | Lets servers specify which origins' browser scripts may read cross-origin responses | Not authentication/authorization; `cURL`/bots are not blocked by CORS |
| **CSRF defense** | Prevents unwanted requests executed using browser-auto-attached credentials | Needed whenever auth method and endpoint carry CSRF risk |
| **CSP** | Restricts script/resource sources to reduce XSS exploitation and untrusted code loading | Must be configured properly; does not replace sanitization/output encoding or authorization |
| **TLS/HTTPS** | Protects transport connection and identifies server via certificate checks | Does not prove the request comes from a legitimate user or untampered client |
| **Input validation** | Reduces malformed requests and parser/data exploits | Does not replace principal and access permission checks |

### 10.1. Misusing CORS

Suppose an API configures CORS to allow only origin `https://app.example.test`. That is a policy for how browser scripts access responses. An attacker can still run a server-side script or CLI tool to send HTTPS requests directly to the API. If the API lacks authentication or authorization, CORS **does not stop unauthorized access**.

A “allow only my domain” CORS policy therefore fails to protect an endpoint that forgot to check tokens. Conversely, overly permissive CORS with credentials increases the risk of exposing data to unintended origins. Both accurate CORS and API-level authentication/authorization are required.

## 11. Reverse Proxies, Gateways, and Spoofed Headers

In many architectures, clients do not connect directly to the application. TLS may terminate at a load balancer, reverse proxy, or API gateway. The backend may receive headers representing user ID, tenant, or authentication results sent by the gateway.

**New boundary:** When a proxy forwards identity to the backend, the backend must be able to distinguish **trusted proxy-issued headers** from **client-injected headers**.

Dangerous example:

~~~http
GET /admin
X-Authenticated-User: admin
X-User-Role: administrator
~~~

If the backend blindly trusts these headers on Internet-facing requests, anyone can self-assert administrator status.

A sound design applies a combination of controls:

1. Allow the backend to accept connections only from managed gateways over controlled networks and appropriate authentication (mTLS/service identity where needed).
2. Have the gateway **strip or overwrite** any client-supplied identity headers before adding official ones.
3. Have the backend verify the trusted source; in appropriate architectures, use signed internal assertions with clear audience, TTL, and constraints.
4. Map service and user identities to principals and policies; headers must never unilaterally grant out-of-bounds roles.
5. Ensure the backend cannot be reached directly bypassing the gateway over alternate paths.

Headers such as `X-Forwarded-For`, `Forwarded`, and `X-Forwarded-Proto` must also be processed against a trusted proxy list. Trusting client-supplied IP or protocol headers can corrupt redirect URLs, rate limits, security logs, or policy decisions.

## 12. Mobile Apps and Public Clients

Mobile applications can use secure enclaves, keychains/keystores, and device attestation. These raise assurance for certain device properties, yet the server must still evaluate **what evidence has actually been verified**.

- **Do not embed a client secret and assume lasting confidentiality:** binaries can be reverse-engineered, cloned, and modified.
- **Use Authorization Code + PKCE** for public OAuth flows per protocol guidance, with proper redirect URIs and `state`.
- **Store tokens in OS-protected storage** when needed; minimize token scope, support expiration and revocation.
- **Do not treat non-root device flags as absolute decisions:** data can be spoofed or environments altered; attestation must be verified server-side and depends on issuer guarantees.
- **Local biometrics do not replace server-side credentials:** a fingerprint prompt may unlock a private key in an authenticator, yet the server still needs valid cryptographic proof to rely on it.
- **Avoid coupling security to UI versions:** old clients, emulators, or custom apps can still call APIs; policies must be enforced server-side.

Mobile and browser environments have different storage characteristics, yet share the core rule: **never substitute the presence of an official app for authentication and authorization**.

## 13. Account Recovery and Changing Authentication Factors

The client–server boundary is frequently bypassed through “secondary” flows such as password resets, enrolling a new passkey, linking an IdP, or changing recovery email.

For instance, clicking a reset email sent to an account proves **control of the email channel at that time**. It does not prove the user recently completed previously enrolled strong MFA. The server needs an explicit policy governing what permissions a recovery state grants.

| Step | Client Supplies | Server Decides |
| --- | --- | --- |
| Reset request | Email or claimed identifier | Anti-enumeration response, rate limiting, generating appropriate challenge |
| Open reset link | Token/challenge from URL | Check entropy, TTL, binding, single-use, and target account |
| Set new password | New password | Secret policy, hashing, credential update, and risk-based session revocation |
| Add passkey | Public key/attestation and WebAuthn data | Verify registration, account binding, step-up, policy |
| Link IdP | Authorization response/assertion | Verify issuer, subject, token, consent/binding, and account linking |
| Change recovery email | New email and related confirmation | Verify session, reauthentication, new email, notify old channel when appropriate |

Never let the client submit `verified = true`, `mfaCompleted = true`, or `recoveryApproved = true` to skip checks. What a recovery flow is permitted to do must be defined with **explicit, short-lived privileges**, followed by re-establishing sessions/credentials per policy.

The weakest path often dictates account takeover risk: strong security-key authentication helps little if an attacker can swap the key via an unguarded endpoint.

## 14. Phishing, Replay, and Abuse: Risks Across the Boundary

| Threat | How the Boundary Is Crossed | Core Defense |
| --- | --- | --- |
| **Phishing** | Spoofed site captures password/OTP and relays to real server | Origin/RP-ID-verified WebAuthn/passkeys; MFA governance and alerts |
| **Replay** | Resubmitting OTP, challenge response, authorization code, or recovery token | Nonces, TTL, session/transaction binding, single-use consumption as needed |
| **Credential stuffing** | Bots call login API directly with leaked passwords | Multi-signal rate limiting, MFA, password protection, monitoring and response |
| **CSRF** | External site triggers requests using victim's cookies | CSRF tokens, `Origin`/Fetch Metadata, `SameSite`, safe HTTP method design |
| **XSS** | Untrusted script runs in real origin, sends requests or reads accessible tokens | Output encoding, CSP when appropriate, script restrictions, token and API protection |
| **Session fixation** | Adversary forces victim to use a known session ID | Regenerate session ID on login/assurance step-up |
| **Session hijacking** | Token/cookie stolen post-authentication | TLS, storage protection, TTL, rotation/revocation, step-up for sensitive actions |
| **IDOR/BOLA** | Tampering with object ID or tenant in request | Object-level authorization in API and data layers |
| **Forged identity header** | Client sends spoofed principal headers to proxy/backend | Strip/overwrite at gateway, internal auth, restrict backend routes |
| **Token confusion** | Sending ID token to API or access token with wrong audience | Check token type, issuer, audience, scope, and policy |
| **MFA bypass** | Client submits verified flag or calls secondary endpoint before MFA | Server-side state machine and auth context checked at every endpoint |
| **Reset flow abuse** | Guessing codes or reusing tokens, email enumeration | High-entropy tokens, TTL, single-use, rate limiting, neutral messages |

These controls work together. A passkey system can resist phishing well yet still suffer from IDOR; an API with proper authorization can still face replay if it accepts out-of-context tokens or challenges.

## 15. Designing Secure API Contracts

An authentication API can distinguish **incomplete**, **completed**, and **rejected** states. Below is a reference contract:

~~~ts
type LoginOutcome =
  | {
      kind: "challenge";
      flowId: string;
      nextStep: "totp" | "passkey";
      expiresAt: string;
    }
  | {
      kind: "authenticated";
      principal: { id: string; tenantId?: string };
      authenticatedAt: string;
      completedMethods: string[];
    }
  | {
      kind: "rejected";
      code: "INVALID_CREDENTIALS" | "EXPIRED" | "RATE_LIMITED";
    };
~~~

Fields such as `principal`, `authenticatedAt`, and `completedMethods` in the response are display information for the client. **The server must store or derive authentication state from trusted verifier outcomes**; subsequent requests must never trust the client to echo back this JSON response as proof.

With web session cookies, session-maintaining credentials are typically delivered via `Set-Cookie`, while non-sensitive metadata may be returned in JSON. For API tokens, consider audience, lifetime, storage, and browser risks before deciding token placement. Never include passwords, OTPs, recovery codes, private keys, or raw tokens in response payloads simply for debugging convenience.

### 15.1. Error Handling Principles

- For login/forgot-password, limit information that reveals account existence or which exact security step succeeded.
- Distinguish syntax errors, authentication errors, and authorization errors in the API contract when safe; **401** usually indicates missing/invalid authentication, while **403** indicates an authenticated identity lacking permission.
- Throttle attempts and return appropriate retry delays without exposing anti-fraud strategy internals.
- Log correlation IDs and audit events server-side, without logging credentials, OTPs, session IDs, or raw tokens.

### 15.2. Response Data Must Also Be Scoped

If the backend identifies the right principal yet returns full profiles, secrets, or cross-tenant records, it still violates the trust boundary. Authorization and field filtering must occur before serializing responses. Administrative-only fields (e.g., password hashes, reset token contents, MFA seeds) must never appear in standard responses.

## 16. Designing from a User Story

Suppose the business requirement is: **“Logged-in users may view their registered devices; deleting a passkey requires reauthentication using a permitted method.”**

Boundary-driven design:

1. **Identify actor and resource:** Authenticated principal, passkey list owned by internal account, high-sensitivity deletion action.
2. **Enumerate client-sent data:** Target credential ID to delete, session/cookie, reauthentication responses. Never trust client-supplied `principalId` or `isReauthenticated`.
3. **Define required evidence:** Valid session; recent reauthentication via an approved method; target credential belongs to principal.
4. **Define state machine:** Unauthenticated → base session → reauthentication challenge → policy-compliant session → delete credential; each step has TTL and state checks.
5. **Separate authorization from authentication:** Reauthentication verifies the subject; authorization determines whether the subject may delete that credential.
6. **Protect side effects:** Prevent race/double-submit logically; write audit logs, send notifications, and guard recovery if deleting the last credential.
7. **Test bypasses:** Call `DELETE` directly, swap `credentialId`, replay challenges, reuse old sessions, send forged `reauthenticated` flags.

~~~mermaid
flowchart TD
    A[DELETE passkey request from client] --> B{Session valid?}
    B -- No --> X[401 / require login]
    B -- Yes --> C{Credential belongs to principal?}
    C -- No --> Y[403/404 per policy]
    C -- Yes --> D{Reauthentication strong and fresh enough?}
    D -- No --> E[Step-up challenge via verifier]
    E --> F{Verified result?}
    F -- No --> Z[Deny or rate limit]
    F -- Yes --> G[Backend updates auth context]
    G --> D
    D -- Yes --> H[Delete credential inside transaction]
    H --> I[Audit + notify + protect recovery]
~~~

In this example, the client decides **which credential it wants to delete**, but never decides **whether it has permission to delete it or whether reauthentication succeeded**.

## 17. Client–Server Boundary Testing Checklist

| Test Case | Expected Result |
| --- | --- |
| Hide UI button then call endpoint directly | API still enforces authentication and permissions independently |
| Modify `userId`, `tenantId`, or `objectId` in request | Server verifies object-level permissions, leaks no other data |
| Add `role=admin` or `mfaPassed=true` to JSON/header | Server does not escalate privileges or mark MFA complete |
| Submit OTP before password step or with another `flowId` | State machine rejects out-of-state operation |
| Reuse consumed code/challenge | Verifier rejects per anti-replay rules |
| Submit WebAuthn assertion with wrong origin/RP ID | Server rejects even if other fields appear valid |
| Submit access token with wrong issuer/audience/expired | API rejects before accessing resources |
| Submit ID token to API instead of access token | API rejects wrong token purpose |
| Send cross-site `POST` with cookie but missing CSRF defense | Side effect is blocked |
| Send `cURL` request without CORS-allowed `Origin` | Endpoint still enforces authentication/authorization |
| Set `X-Authenticated-User` on Internet request | Gateway/backend ignores client-asserted header |
| Re-login with prior session ID | Server rotates ID and prevents session fixation |
| Use logged-out or revoked session/token | Server/API enforces revocation policy, never unconditionally allows |
| Change recovery email from an old session | Requires step-up/freshness per policy |
| Add authenticator via insufficient recovery flow | Rejected, creating no bypass around security policy |
| Run old client or tamper with browser JavaScript | Cannot bypass server-side checks |
| Misconfigure IdP/issuer or confuse tenant | Assertion rejected or requires trusted flow |
| Log repeated login failures | Safe audit/correlation recorded; no passwords/OTPs/tokens logged |

### 17.1. Mandatory Review Questions

- **Who is asserting this information?** Client, authenticator, IdP, gateway, or server?
- **What proof allows the recipient to trust it?** Signature, challenge, session lookup, trusted source, authenticated channel, or just a header?
- **Have target recipient and scope been checked?** Audience, origin, RP ID, tenant, resource, action, expiration, and revocation status.
- **Where is the security decision point?** Is there a single authoritative place invoked on every path?
- **If the entire UI is bypassed, is the API still secure?** This is the pragmatic test of the client–server boundary.

## 18. Self-Assessment Scenarios

**Scenario 1:** The frontend stores `localStorage.isAdmin=true` after the user enters an admin code. The backend relies solely on this field in the request. What is wrong?

**Answer:** `localStorage` and client payloads are client-controlled, not proof of authentication or authorization. The backend must verify roles/permissions from a verified session or token and authoritative policy data, while also protecting privilege elevation flows.

**Scenario 2:** An API sets CORS to accept only the application domain, but does not verify access tokens. Is the API secure?

**Answer:** No. CORS governs whether browser scripts can read cross-origin responses; it is not an authentication mechanism. Non-browser clients can still call the API; the server needs independent authentication and authorization.

**Scenario 3:** The server verifies the WebAuthn assertion signature but ignores the previously issued challenge. What is the risk?

**Answer:** It lacks binding to the current transaction, enabling replay or cross-flow assertion reuse. The server must verify the challenge, expiration, origin, RP ID, and related authentication policies.

**Scenario 4:** A browser holds an `HttpOnly` session cookie. Does that guarantee immunity to CSRF or XSS?

**Answer:** No. `HttpOnly` limits JavaScript from reading the cookie, yet the browser can still send it automatically; CSRF needs dedicated controls. XSS within the legitimate origin can still issue authenticated requests with attached credentials.

**Scenario 5:** The API gateway has authenticated the user and added an identity header. Can the backend trust all headers of that name arriving in requests?

**Answer:** No. Client-sent headers must be stripped/overwritten, the gateway-to-backend connection must be authenticated, and the backend must accept identity only from trusted sources.

## 19. Takeaways

**The client collects user actions and presents proof, whereas the server/verifier validates proof and makes security decisions.** A request arriving over HTTPS, from an official app, or from a same-origin browser still does not prove on its own that the sender is logged in or authorized.

To uphold trust boundaries in authentication systems, protect every stage: **credential collection → challenge/MFA/passkey verification → session/token issuance → per-request verification → resource authorization → risk-based reauthentication/recovery**. Whenever data crosses a browser, IdP, gateway, or API, ask: **“Who is asserting this, what proof has been verified, and how far is the recipient permitted to trust it?”**
