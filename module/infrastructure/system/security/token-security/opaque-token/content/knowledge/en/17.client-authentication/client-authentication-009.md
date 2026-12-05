# Untrusted Clients

## Learning objectives

After the lesson **“Untrusted Clients”** in the **Client authentication** chapter, you can:

- Distinguish between a **public client unable to keep secrets**, a **confidential client capable of protecting credentials**, and a **Client that is genuinely compromised, impersonated, or unauthorized**.
- Explain why `client_id` is merely an identifier, a `client_secret` embedded in an SPA/mobile app does not prove Client identity, and **PKCE is not a client authentication method**.
- Describe how an Authorization Server (AS) handles requests from a public client using **Authorization Code + PKCE**, checking redirect URI, grant, scope, resource, and user permissions.
- Understand the relationship between Client trustworthiness and the AS issuing **opaque access tokens**, with the Resource Server (RS) receiving Bearer tokens and **introspecting** them per RFC 7662.
- Recognize the limits of Bearer tokens: having a valid token does not mean the request sender is the original Client; scope and audience do not replace credential protection.
- Choose appropriate mitigations: PKCE S256, exact redirect URIs, short token lifetimes, refresh token rotation, BFF, XSS controls, sender-constrained tokens, and revocation mechanisms.
- Distinguish Client authentication failures at the **token endpoint** from invalid or insufficiently privileged token errors at the **Resource Server**.
- Build checklists and test matrices for SPAs, mobile apps, backends, API gateways, and machine-to-machine services.

## 1. What does “Untrusted Client” mean?

In OAuth 2.0, the **Client** is the application requesting access to resources via an **Authorization Server (AS)**. The term “Untrusted Client” can describe **different situations** that should not be conflated.

| Situation | Example | Security conclusion |
|---|---|---|
| **Public client** | Browser JavaScript SPA, mobile app distributed to users. | Cannot rely on a static secret embedded in the app to reliably authenticate the Client. **Can still be a valid, registered OAuth Client.** |
| **Confidential client** | Backend keeping secrets/keys in a controlled server environment. | Capable of protecting credentials and authenticating at the AS; can still be compromised. |
| **Unregistered or disallowed Client** | Unknown app requesting prohibited grants/scopes. | The AS must reject or constrain per policy; do not treat an arbitrary `client_id` as sufficient. |
| **Impersonated Client** | Another app declares a public client's `client_id`. | `client_id` does not authenticate the app; each authorization flow needs protection and prevention of redirect/callback spoofing. |
| **Compromised Client** | XSS in SPA, malware on device, leaked backend credentials. | An attacker may steal tokens/codes/secrets and act under the Client's or user's permissions depending on the scenario. |

**A public client is not synonymous with a malicious Client.** This is a **classification by ability to keep credentials confidential** in RFC 6749. A legitimate Client can still be public and use OAuth securely when designed properly.

Conversely, **a confidential client does not mean “unconditionally trusted”**. If a secret leaks or the backend is hijacked, requests from an attacker can look just like the legitimate Client at the token endpoint.

### 1.1. Two layers of trust to separate

1. **Trust between AS and Client:** Who is requesting the token, is the Client allowed to use the registered grant, redirect URI, resource, and scope? Can the Client be authenticated or only identified by `client_id`?
2. **Trust between RS and access token:** Is the token still active, intended for which RS, carrying which scopes, and does the request have sufficient permissions on the specific data?

In the **opaque access token** module, the second layer is typically established via **token introspection**. A Client unable to keep secrets can still receive opaque access tokens under permitted grants; **the RS must never skip token verification just because the Client is registered with the AS**.

## 2. Client authentication is not user authentication

Many OAuth designs fail by confusing three different things:

| Activity | Question answered | Common proof |
|---|---|---|
| **Client identification** | Which Client does the application claim to be? | Registered `client_id`. |
| **Client authentication** | Does the AS have proof that the caller at the token endpoint controls the Client's credentials? | `client_secret_basic`, `private_key_jwt`, mTLS, or another AS-permitted mechanism. |
| **User authentication** | Who is the user and have they just authenticated as required? | Login session at AS/IdP, authentication mechanism, and identity protocol. |
| **Token validation at RS** | Is the access token valid and sufficiently privileged for the request? | Introspection or trusted verification mechanism, plus API policy. |

For example, `client_id = shopping-spa` cannot prove a request comes from an unmodified SPA installation: Client source code runs on the user's machine, so anyone can know `client_id`.

**A legitimately logged-in user does not turn an SPA into a confidential client.** Likewise, **a Client authenticated with a secret does not prove a specific user just logged in**. In the client credentials grant there is typically no interactive end user.

### 2.1. A secret that can be public is not a trustworthy secret

A classic mistake:

~~~javascript
// Không làm vậy trong SPA hoặc mobile app phân phối cho người dùng:
const CLIENT_ID = "shopping-spa";
const CLIENT_SECRET = "hard-coded-secret-in-public-bundle";
~~~

Even with minification, obfuscation, mobile packaging, or environment variables baked into the frontend bundle, the secret can ultimately be extracted. **Frontend environment variables built into JavaScript downloaded to the browser are not a secret store.**

If the AS accepts a widely distributed secret to treat the app as confidential, another party can copy that credential and make requests under the Client's name. Therefore, the design must classify Clients properly and apply authentication methods suited to the real environment.

## 3. Public and confidential client classification in OAuth 2.0

Per [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), Client classification is based on the application's **ability to protect credentials**. An application may have multiple components with different trust boundaries.

| Architecture | Typical classification | Reasonable handling |
|---|---|---|
| **SPA using OAuth directly** | Public client. | Authorization Code + PKCE; no embedded secret; control browser security and tokens. |
| **Mobile app installed on user devices** | Public client. | Authorization Code + PKCE, system browser, controlled redirects, protect tokens per OS capabilities. |
| **Widely distributed Desktop/CLI** | Usually public client. | PKCE or suitable grant; do not embed secrets as exclusive proof. |
| **Web backend with its own session and secret store** | Can be confidential client. | Client authentication at AS, keep access tokens server-side, protect sessions/cookies. |
| **Backend-for-Frontend (BFF)** | Backend component can be confidential; browser holds no Client secret. | BFF requests/holds tokens, browser interacts via protected session. |
| **Machine-to-machine worker/service** | Can be confidential if credentials are protected. | Client credentials grant, narrow audience/scope, rotate credentials, short-lived tokens. |
| **Hard-to-protect device/kiosk** | Requires evaluation; often public. | Choose device-appropriate grant, restrict scopes, design against token leakage. |

**Do not classify Clients solely by programming language.** A JavaScript app on a backend can hold secrets; a Java/Kotlin mobile app distributed to users typically cannot protect static secrets like a backend.

### 3.1. Does backend mean absolute safety?

No. A confidential backend can be exposed via:

- Secrets hardcoded in repositories or unauthorized reads of CI/CD variables.
- Logged HTTP headers or crash dumps containing credentials.
- SSRF or server-side compromise.
- Unsegregated access permissions across services, tenants, and environments.
- Compromised application code making unauthorized token endpoint calls.

Hence, Client authentication is one layer of defense; **credential management, least privilege, expiration, monitoring, and revocation capability** are also required.

## 4. How does PKCE protect public clients?

A widely recommended flow for SPAs/mobile is **Authorization Code Grant combined with PKCE**. [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) introduces **Proof Key for Code Exchange** to mitigate the risk of an attacker intercepting an authorization code and exchanging it for an access token.

PKCE relies on a pair:

- **`code_verifier`**: an unpredictable random string created by the Client for **each authorization transaction** and protected throughout the transaction.
- **`code_challenge`**: a value derived from `code_verifier`, typically via SHA-256 and Base64URL, with **`code_challenge_method=S256`**.

The AS stores the challenge binding with the authorization code; when exchanging the code for a token, the Client must present the exact verifier.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Public Client (SPA)
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo code_verifier và code_challenge S256
    C->>B: Điều hướng authorize với client_id, redirect_uri, state, challenge
    B->>AS: Yêu cầu ủy quyền
    AS->>U: Xác thực / xin consent khi cần
    U-->>AS: Hoàn tất theo chính sách
    AS-->>B: Redirect về URI đã đăng ký với authorization code + state
    B-->>C: Authorization response
    C->>C: Kiểm tra state và issuer theo luồng đã cấu hình
    C->>AS: POST /token với code + code_verifier
    AS->>AS: Kiểm tra code ràng buộc verifier, redirect và Client
    AS-->>C: Opaque access token, thời hạn, scope...
    C->>RS: Authorization: Bearer opaque token
    RS->>AS: Introspection với credential của RS
    AS-->>RS: active, scope, aud, exp...
    RS->>RS: Kiểm tra token + quyền nghiệp vụ
~~~

### 4.1. PKCE does not replace Client authentication

**PKCE proves that the party exchanging the authorization code holds the verifier tied to the initial transaction**. It **does not prove** that the party is an untampered application build or capable of keeping long-term secrets.

Therefore:

- A public client is still **not treated as confidential** merely for using PKCE.
- `client_id` remains a public identifier.
- PKCE does not inherently stop all forms of **XSS**, malware, or hijacked JavaScript execution in the browser.
- PKCE does not protect a **Bearer access token stolen after issuance**.
- Confidential clients may also need PKCE for authorization code flows; client authentication and PKCE protect **two different points**.

### 4.2. Generating verifier and challenge with Web Crypto

The TypeScript snippet below illustrates **PKCE S256** in a secure browser environment supporting Web Crypto:

~~~typescript
function base64url(bytes: Uint8Array): string {
  const binary = Array.from(bytes, b => String.fromCharCode(b)).join("");
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

async function createPkcePair() {
  const verifierBytes = new Uint8Array(32);
  crypto.getRandomValues(verifierBytes); // 256 bit từ CSPRNG

  const codeVerifier = base64url(verifierBytes); // khoảng 43 ký tự
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(codeVerifier)
  );

  const codeChallenge = base64url(new Uint8Array(digest));
  return { codeVerifier, codeChallenge, codeChallengeMethod: "S256" };
}
~~~

This is a **PKCE data generation sample**, not a production OAuth library. The Client must protect `codeVerifier` per transaction, bind callbacks with the right `state`/issuer, and delete the verifier after the transaction ends. **Do not log code verifiers, authorization codes, or access tokens.**

Random generation must use a **CSPRNG**, never `Math.random()`. Use `S256` when supported by the AS; do not downgrade to weaker methods or drop PKCE to work around configuration errors.

## 5. Redirect URI, state, and boundaries of public clients

A public Client can be validly registered, yet **its installation is not authenticated by the AS with a secret**. Hence, the authorization code flow needs constraints to prevent code hijacking and transaction mix-ups.

### 5.1. Redirect URIs must be registered and strictly verified

For instance, Client `shopping-spa` is allowed to use:

~~~text
https://app.example.test/oauth/callback
~~~

A request supplying `redirect_uri=https://attacker.example.test/capture` must not be accepted by the AS just because it shares `client_id`. For web flows, the AS should/must per security BCP apply **exact redirect URI matching**, except for standardized rules for certain native-app loopback redirects.

Avoid:

- Broad wildcard redirect URIs like `https://*.example.test/callback`.
- Open redirects at redirect endpoints.
- Redirect URIs constructed from arbitrary `next` parameters supplied by Client/user.
- Accepting redirects to domains susceptible to takeover.
- Passing authorization codes or tokens to third-party pages via query/logs.

**Redirect URI registration does not authenticate the identity of each public client installation**. It is a control limiting where the AS is allowed to send authorization responses.

### 5.2. `state` protects transaction binding

The Client should generate a random `state`, bind it to the ongoing OAuth transaction, and verify it accurately on callback. The goal is preventing **CSRF/authorization-response injection** or transaction confusion, per the mechanism used by the app/AS.

In systems using OpenID Connect, `nonce` has a different role: binding an **ID token** to an OIDC authentication session when the profile requires. **Do not confuse `nonce` with `code_verifier`** and do not treat ID tokens as API access tokens.

To prevent **authorization-server mix-up** when a Client interacts with multiple issuers, bind the authorization response to the exact AS; issuer identification mechanisms per [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) or equivalent supported mechanisms may be used. Never send codes or verifiers to another AS's token endpoint due to a spoofed callback.

### 5.3. Native apps must account for the operating system

Per [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252):

- Use the **system browser/external user agent** for authorization instead of embedding a login view that collects user passwords directly.
- Use PKCE for authorization code flows.
- Choose platform-appropriate redirects, considering **claimed HTTPS redirects/app links** or loopback interfaces on desktop; custom URI schemes risk being registered or contested by other apps.
- Do not use static secrets embedded in mobile binaries as confidential client proof.
- Protect tokens using OS storage mechanisms where appropriate, while still evaluating risks from rooted/jailbroken devices, malware, and backups.

**Secure storage does not make a mobile app a confidential client.** It lowers device token exposure risk in some scenarios, without guaranteeing extraction is impossible across all attack models.

## 6. How should the AS handle Clients unable to authenticate with secrets?

A valid public client may register with:

~~~text
client_id: shopping-spa
client_type: public
allowed_grants: authorization_code
pkce_required: true
redirect_uris:
  - https://app.example.test/oauth/callback
allowed_resources:
  - https://api.example.test/orders
allowed_scopes:
  - orders:read
token_endpoint_authentication: none
~~~

This is an **illustrative configuration**, not a mandatory AS file format. The key point is that **the AS identifies the Client via client_id and enforces registered attributes**, rather than demanding an unprotectable secret.

### Verification layers on token issuance

| Layer | What AS checks | Risk if skipped |
|---|---|---|
| **Client registration** | `client_id` recognized, enabled, valid redirect/grant. | Arbitrary Clients or disallowed grants can request tokens. |
| **Authorization request** | Redirect URI matches registration, response type, resource, scope, transaction binding. | Authorization codes can be redirected or bound to the wrong Client. |
| **User authentication/consent** | Correct principal and authorization policy when grant involves a user. | Permissions granted outside user or org intent. |
| **PKCE** | `code_verifier` matches the code's challenge. | Intercepted codes can be exchanged for tokens by another party. |
| **Code binding** | Code unused, unexpired, bound to exact Client/redirect and AS. | Code reuse, cross-Client code transfer. |
| **Scope/resource** | Requested permissions do not exceed Client/principal policy, valid audience. | Over-scoped tokens or tokens for wrong APIs issued. |
| **Token policy** | Lifetime, token type, rotation, sender constraint if any. | Exposed tokens usable for long periods, hard to revoke. |

**A Client being considered public does not mean the AS rejects all of its requests by default.** The AS can still issue tokens under grants meant for public clients, grounded in appropriate proof and boundaries.

### Why shouldn't public clients use client credentials?

The **Client Credentials Grant** in RFC 6749 is designed for **confidential clients** capable of authenticating to the AS. An SPA or mobile app unable to protect a static secret **must not directly use client_credentials with an embedded secret** to request workload permissions.

If a frontend app needs backend work unattached to a user, let a **controlled backend** execute client credentials, then expose an appropriate interface to the frontend under separate policy. Never hand long-lived Client credentials to the browser just to avoid building a backend.

## 7. Do opaque access tokens make a Client trustworthy?

**No.** “Opaque” describes token representation/content visibility, **not a certification that the Client is safe**.

The AS may issue an opaque access token such as:

~~~text
opq_2kP8sM4vN9xQ7rT6
~~~

The Resource Server does not deduce `sub`, `scope`, `aud`, or `exp` from this string itself. The RS typically verifies via introspection.

~~~mermaid
flowchart LR
    C["Public Client hoặc confidential Client"] -->|"Authorization: Bearer opaque token"| RS["Resource Server"]
    RS -->|"Token introspection + xác thực RS"| AS["Authorization Server"]
    AS -->|"active, scope, aud, exp..."| RS
    RS -->|"Kiểm tra tài nguyên và quyền"| API["API endpoint"]
~~~

With a public client, **the AS can issue a valid token** after Authorization Code + PKCE; the RS must still verify the token just like any other request.

### 7.1. `client_id` in introspection does not prove the current sender

For example, the AS returns:

~~~json
{
  "active": true,
  "client_id": "shopping-spa",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

The `client_id` field typically indicates **the Client recorded by the AS when the token was issued**, not proving **the current HTTP request came from that exact installation**.

With **Bearer tokens**, anyone obtaining a valid token can attempt to present it within its granted scope, even if not the original Client. **Introspection `active: true` does not automatically detect whether the token holder is an attacker.**

### 7.2. Scope and audience checks remain mandatory

| Token/context | RS check | Conclusion |
|---|---|---|
| `active: true`, `aud=["orders-api"]`, `scope="orders:read"`. | Matching audience/scope, check specific order permission. | May allow if all policies pass. |
| `active: true`, `aud=["payments-api"]`, `scope="orders:read"`. | Wrong audience for orders-api. | Reject even if scope looks right. |
| `active: true`, `aud=["orders-api"]`, `scope="orders:read"`, API needs `orders:cancel`. | Missing endpoint scope. | Typically **403 insufficient_scope**. |
| `active: false`. | Token inactive per AS. | Typically **401 invalid_token**. |
| AS timeout, no valid unexpired cache. | No proof token is valid. | Deny access, possibly **503**. |

**Requested Client scope is not actual AS-granted scope.** The RS trusts metadata only from a trusted verification source or verified token profile, never from a Client-supplied `X-Scope` header.

## 8. Introspection is a mechanism between authorized parties, not a public API for SPAs

Per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), the introspection endpoint must be **protected by appropriate authentication and/or authorization**. The AS can restrict returned data per specific Resource Server or caller.

Example RS call:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_2kP8sM4vN9xQ7rT6&token_type_hint=access_token
~~~

- `token` is a required parameter; its actual value must be **form URL-encoded**.
- `token_type_hint` is an optional hint.
- `Authorization: Basic` merely illustrates how an RS authenticates with the AS; the AS may support other methods.
- AS/RS must protect transport with **TLS**, and the RS uses only the AS URL from trusted config.
- Introspection credentials must stay in a controlled environment, **never placed in SPAs/mobile apps**.

**Never grant RS introspection credentials to a public client just so the frontend can check `active` or read scope/audience itself.** That creates risks of exposing credentials and system token details.

### 8.1. What if a public client calls introspection directly?

An AS may have an introspection model for specifically authorized callers, yet **by default** arbitrary public Clients do not have permission to query the status of any token. Without proper authentication/authorization, the AS must reject or avoid disclosing sensitive data.

For normal flows:

1. Client receives token from AS.
2. Client presents token to RS.
3. RS uses its own verification channel to check the token.
4. RS decides permissions per endpoint and resource.
5. Client handles 401/403/503 responses from RS without needing to read full token introspection metadata.

### 8.2. Active token status and request authorization are two separate things

Introspection may return:

~~~json
{"active": false}
~~~

for nonexistent, expired, revoked tokens, or tokens not disclosable to the caller. **HTTP 200 from introspection does not mean the token is active**.

If `active: true` is returned, the RS also needs:

- **Audience** matching the protected Resource Server.
- **Scope** matching the endpoint, compared accurately per scope-token.
- **Lifetime** `exp`, `nbf` if present, and any other token constraints.
- **Object-level authorization** by subject, Client, tenant, and actual data.
- **Sender binding proof** if the token is not pure bearer.

Opaque tokens do not guarantee instantaneous permission updates: introspection caching and AS replication can introduce lag after revocation or scope changes.

## 9. Exposed Bearer tokens: what PKCE does not solve

A Client can use PKCE properly, yet a **Bearer access token can still be stolen after issuance**.

Example scenario:

~~~text
1. shopping-spa hoàn tất Authorization Code + PKCE.
2. AS phát opaque Bearer token, scope=orders:read, aud=orders-api.
3. Một đoạn JavaScript độc hại do XSS đọc token từ bộ nhớ ứng dụng.
4. Attacker gửi token tới orders-api từ môi trường khác.
5. Nếu token chưa hết hạn/thu hồi và RS không có sender constraint,
   RS có thể chấp nhận token trong phạm vi đã cấp.
~~~

**PKCE lowers the risk of an authorization code being intercepted and exchanged illegally. It does not inherently prevent replay of an exposed Bearer access token.**

### 9.1. Common sources of token exposure

| Source | Risk | Defense |
|---|---|---|
| **XSS in SPA** | Malicious script reads token, sends requests on user's behalf. | XSS prevention, output encoding, CSP, dependency review, reduce browser token exposure. |
| **localStorage/sessionStorage** | Same-origin scripts can access tokens; persists beyond page lifecycle depending on store. | Consider keeping access tokens in memory or BFF architecture; assess threat model. |
| **URL query/fragment and redirects** | Tokens can leak via history, logs, links, scripts, or observability tools. | Use authorization code flow; send access tokens to RS via Authorization header. |
| **Logs/debug/analytics** | Tokens exposed to people or systems with log read access. | Redact Authorization headers and token responses; never log secrets in traces. |
| **Mobile malware / compromised device** | App or OS tampered with; tokens extracted. | OS secure storage, least privilege, policy-based risk detection, short token TTLs. |
| **Misconfigured proxy/gateway** | Tokens forwarded to untrusted targets or logged. | TLS, trusted routing, restrict token target destinations. |
| **Stolen refresh token** | Attacker can keep obtaining new access tokens if undetected by AS. | Rotation, reuse detection, sender binding, or session policy. |

**Browser memory is also not completely immune to XSS.** Using memory instead of localStorage reduces persistence and certain leaks, yet malicious scripts running on the same origin can still access/hijack application operations.

### 9.2. CORS is not OAuth authentication

**CORS** is a browser mechanism controlling cross-origin response read rights. It **does not authenticate the Client to the AS**, does not prove a token came from the genuine app, and does not stop adversaries from calling APIs from cURL or their own servers.

Do not design Resource Server protection relying solely on:

~~~text
Origin: https://app.example.test
Referer: https://app.example.test/
User-Agent: ShoppingApp/1.0
~~~

These headers and attributes do not replace **token validation, audience, scope, and data permissions**. Properly configured CORS remains necessary for web apps, yet it is **a different protection layer**.

## 10. Backend-for-Frontend: moving secrets out of the browser

For web apps with high security requirements, the **Backend-for-Frontend (BFF)** pattern reduces how many sensitive OAuth credentials/tokens JavaScript must handle directly.

~~~mermaid
flowchart LR
    Browser["Browser / UI"] -->|"Session cookie được bảo vệ"| BFF["Backend-for-Frontend"]
    BFF -->|"Authorization Code, Client authentication"| AS["Authorization Server"]
    AS -->|"Opaque access token"| BFF
    BFF -->|"Bearer token qua TLS"| RS["Resource Server"]
    RS -->|"Introspection tin cậy"| AS
~~~

In a common model:

1. Browser initiates login through the BFF.
2. BFF is a server-side Client, able to use confidential client authentication if infrastructure protects credentials.
3. BFF receives and **keeps access tokens server-side**, tied to the application session.
4. Browser sends a **session cookie** to the BFF; BFF calls the RS using the appropriate access token.
5. RS still verifies active/audience/scope/permissions, even though requests arrive from the BFF.

### 10.1. Cookies are not automatically safe

The BFF needs to protect sessions with:

- Cookies configured with `Secure`, `HttpOnly`, and appropriate `SameSite`.
- **CSRF** protection for state-changing actions; `SameSite` is not the sole defense across all models.
- Random session IDs, post-login rotation, and session expiration.
- Server-side authorization, anti-session-fixation, and anti-session-hijacking.
- XSS defense: even though HttpOnly hides cookies from scripts, XSS can still trigger actions under the active session.
- Binding user, tenant, and target API permissions, never forwarding tokens arbitrarily.

**BFF does not automatically make every request safe**, yet it places Client credentials and access tokens in a server environment that can be controlled better than an SPA holding tokens directly.

## 11. Refresh tokens for public clients: solutions and risks

Short-lived access tokens limit replay windows if exposed, yet Clients need a mechanism to acquire new access tokens without forcing users to log in too frequently.

For public clients, **refresh tokens are especially sensitive assets** because they can be used to request many new access tokens. Options and requirements per [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) include replay defenses such as:

- **Refresh token rotation:** the AS issues a new refresh token upon use and invalidates the previous one; detects anomalous reuse per policy.
- **Sender-constrained refresh tokens:** binding the refresh token to a sender key/proof when supported.
- **Lifetime and non-issuance:** limit lifecycles; do not issue broad-scoped or indefinite refresh tokens to high-risk Clients.
- **Session/grant revocation:** mechanisms to act when a device is lost, a user logs out, or intrusion is detected.

Rotation cycle example:

~~~text
Client có RT1
    |
    +-- dùng RT1 hợp lệ --> AS cấp AT2 + RT2
    |                       RT1 không còn hợp lệ
    |
    +-- RT1 bị tái sử dụng sau đó --> dấu hiệu replay
                                   AS áp dụng policy phát hiện/sự cố
~~~

Do not assume every AS uses the same rotation algorithm or always returns refresh tokens to SPAs/mobile apps. Refresh token issuance policy depends on the AS, Client type, grant, risk level, and security profile.

**Do not confuse access token rotation with refresh token rotation.** A new access token does not automatically prove the old access token was revoked; the AS must enforce explicit state policies.

### 11.1. Token responses are not long-term security proof

A Client may read `expires_in=600` at issuance. Yet the AS can still **revoke the token before 600 seconds**, or the RS can reject for wrong audience, scope, or business permissions.

With opaque tokens, the RS relies on fresh introspection results (or unexpired cache per policy) to decide currently. **A Client merely holding a locally unexpired token does not guarantee the token is active at the RS**.

## 12. Sender-constrained tokens: reducing Bearer credential replay

If the risk model requires stronger assurance than “whoever holds the token may use it”, consider **sender-constrained access tokens**.

| Mechanism | Idea | Implementation notes |
|---|---|---|
| **Standard Bearer token** | Client sends `Authorization: Bearer <token>`. | Whoever steals the token value can attempt replay within token scope. |
| **mTLS certificate-bound access token** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) | Token bound to Client certificate; RS checks matching mTLS proof. | Suits many backend/service-to-service models; requires cert infrastructure and proper connections. |
| **DPoP** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) | Client creates proof signed by private key; token bound to key; RS verifies proof alongside token and HTTP context. | Can suit public clients when supported; must protect keys, prevent replay, check `htu`, `htm`, `jti`/time, and `cnf` binding per profile. |

**DPoP is not simply attaching an arbitrary extra header to a Bearer token.** It has its own token type, proof, and verification rules per RFC 9449; the RS must implement them properly and never skip checking proof when a token requires binding.

Sender-constrained tokens **reduce the ability to use an exposed token without the matching key**, yet cannot eliminate every risk when the Client environment is compromised. If malware/XSS can use keys inside the app to sign proofs or call APIs, additional defenses are still required.

## 13. Impersonated Clients, compromised Clients, and damage scope

Let us analyze three distinct scenarios.

### Scenario A — An outsider knows the public client's client_id

An attacker inspects JavaScript code and discovers `client_id=shopping-spa`. That **is not enough on its own** to obtain another user's access token if the AS properly controls redirects, grants, user sessions, authorization codes, and PKCE.

However, **the AS cannot rely on client_id to tell an attacker apart from the genuine app installation**. Authorization flows must be bound to valid transactions, users, and endpoints, alongside rate limits/abuse controls.

### Scenario B — Public client suffers XSS

An attacker controls JavaScript running on the exact SPA origin. Even with PKCE, the attacker can:

- Read or use access tokens held by the application.
- Perform requests on the user's behalf via sessions or the BFF within vulnerability bounds.
- Steal authorization codes/verifiers if executing at the right moment.
- Manipulate UI to trick users into unwanted actions.

Mitigate through XSS prevention, CSP, dependency hygiene, tight scopes and token TTLs, BFF, sender constraints, and monitoring; **never rely on “just turning on PKCE”**.

### Scenario C — Confidential client leaks secret

If `billing-worker` leaks its secret or private key used for client authentication, an attacker can request new access tokens under workload permissions until the AS disables the credential or applies other protections.

Incident response must address **both existing permission paths**:

1. **Ability to request new tokens** with the exposed credential: rotate/revoke the credential and update the Client.
2. **Access tokens already issued** before the credential was disabled: revoke or wait for expiration per policy and RS cache limits.

**Changing a client secret does not automatically mark all old access tokens inactive.** If the RS caches active introspection results, even AS-revoked tokens may remain accepted within the approved TTL window.

## 14. How do AS and RS handle errors differently?

A valid public client rejected by the AS at the token endpoint **differs** from an RS rejecting an access token.

### 14.1. Errors at the Authorization Server

| Scenario | Common OAuth error | Meaning |
|---|---|---|
| Unrecognized Client or Client auth failed when required | `invalid_client` | AS could not verify Client per required method. |
| Registered Client yet disallowed from using grant | `unauthorized_client` | Grant not approved for that Client. |
| Grant type unsupported by AS | `unsupported_grant_type` | Must use an appropriately configured grant. |
| Wrong, expired, or reused authorization code, or PKCE verifier mismatch | Typically `invalid_grant` | Cannot exchange code for access token. |
| Requested scope invalid/not granted | `invalid_scope` | Fix request or seek permissions via proper process. |
| Unacceptable resource indicator when using RFC 8707 | `invalid_target` | Invalid resource or violates AS policy. |

Example of a public client exchanging a code while providing an incorrect verifier:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

Do not disclose sensitive details in responses about codes, tokens, secrets, or user states that would help an attacker probe valid values.

**Do not make a public client “fix” `invalid_grant` by embedding a client secret.** Fix the authorization code flow, redirect, PKCE, or Client configuration.

### 14.2. Errors at the Resource Server

| Condition | Typically appropriate RS response | What the Client should understand |
|---|---|---|
| Missing Bearer access token | **401** with appropriate Bearer challenge. | Must present a token issued via a valid grant. |
| Opaque token inactive, expired, or unaccepted at this RS | **401 invalid_token** where appropriate. | Stop using that token; request a new token if permitted. |
| Token active, right audience, yet missing endpoint scope | **403 insufficient_scope**. | Cannot self-escalate by refreshing with the same scope. |
| Token active and sufficient scope yet missing data permissions | **403/404** per policy. | Not permitted to act on this object. |
| Introspection timeout, 5xx, bad schema, or wrong RS credential | Often **503** or appropriate dependency error. | Do not infer the token was revoked; bounded/backoff retry if safe. |

Insufficient scope example:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Example where authoritative introspection returns `active: false`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**HTTP 401 from the introspection endpoint** because the RS authenticated wrongly to the AS **does not prove the access token just presented by the Client was revoked**. The RS must classify this as a verification/dependency error, not convert it to `active: false`.

## 15. Caching, scope, audience, and revocation for high-risk Clients

An RS can cache introspection results to reduce latency, yet for Clients at risk of compromise, **remaining usable token time after an incident** must be evaluated.

Example:

| Time | AS | RS |
|---|---|---|
| 10:00:00 | Token active, `aud=orders-api`, `scope=orders:read`. | Introspects, caches result for 30 seconds. |
| 10:00:05 | Client compromise detected; AS revokes token. | RS unaware because cache is still fresh. |
| 10:00:10 | AS already considers token inactive. | RS may still accept requests with old Bearer token if other checks pass. |
| 10:00:30 | AS continues returning inactive. | RS cache expires, re-introspects, and rejects. |

Revocation visibility lag can approach **25 seconds** in this example, excluding multi-replica AS sync. **Opaque tokens do not inherently revoke instantaneously** across all RSs.

### 15.1. Cache TTL and context limits

If the AS returns a trusted `exp`:

~~~text
remainingLifetime = max(0, exp - nowSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

- Do not use an `active: true` cache past the token's lifetime.
- If the AS does not return `exp`, apply a finite TTL per contract; never cache indefinitely.
- Caches must partition by **AS/issuer, Resource Server, tenant, and introspection caller context** whenever metadata may be affected.
- When scopes/permissions change, old metadata may persist during TTL; define revocation SLOs and invalidation mechanisms if needed.
- Do not reuse `allow=true` decisions under old policy when RS routes/policies change.
- Do not store raw Bearer tokens in logs/metrics or exposed cache keys.

If **the AS is unavailable** and cache is still within policy TTL, the RS may continue evaluating against that data. If the cache is expired or no trusted data exists, default to **fail closed**. Using expired cache is an exceptional risk decision, not a way to guarantee safety on sensitive endpoints.

### 15.2. Narrow scopes and audiences help limit damage

If a token is stolen:

- A token with only `orders:read` is insufficient for `orders:cancel` or `payments:refund`.
- A token with audience `orders-api` is rejected at `payments-api`.
- Short-lived tokens reduce natural usable time before renewal is needed.
- The RS must still verify objects, tenants, and user permissions; a valid scope does not allow reading all orders.
- Sender constraints can reduce replay risk if the attacker lacks the matching key.

This is how **least privilege** limits harm even when a Client cannot be protected completely.

## 16. Secure architectures for practical scenarios

### 16.1. SPA displaying user orders

**Direct approach:** SPA is a public client using Authorization Code + PKCE. Tokens are issued for orders-api with `orders:read`, suitable lifetime, potentially omitting refresh tokens per policy. RS introspects opaque tokens and checks order permissions.

**BFF approach:** SPA uses only a session cookie with BFF, while BFF is a confidential client keeping access tokens server-side. Suitable when minimizing browser token exposure and able to operate a backend.

**Do not do:** embed client secrets in JavaScript; use client credentials instead of users; trust `client_id`/Origin as API access proof.

### 16.2. Native mobile app

Register as a public client; use external browser + PKCE, OS/app-link redirects appropriately, store tokens carefully, protect against deep-link and log exposure. Never embed a shared secret and call that Client confidential.

If a device is lost, the AS/app needs token/session revocation mechanisms; the RS needs cache TTL policies compatible with revocation requirements.

### 16.3. Backend worker syncing inventory

This can be a confidential client: uses client credentials grant with credentials protected in a secret store, requesting scope `inventory:read`, audience `inventory-api`. AS authenticates the Client and issues an opaque token. RS still introspects and checks scope/audience and tenant.

When credentials leak, disable new issuance capability **and** handle still-active access tokens.

### 16.4. API A calling API B

If shopping-web holds a token with audience `orders-api`, orders-api must not arbitrarily forward that token to `payments-api`. Consider:

- Requesting a dedicated token for payments-api via client credentials if the action belongs to workload permissions.
- Using **OAuth 2.0 Token Exchange** per [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) if principal context must be propagated through an authorized AS.
- Never creating one shared token valid for every API's audience merely for integration simplicity.

## 17. Test matrix for Untrusted Clients

| Test | Security expectation |
|---|---|
| SPA has valid `client_id` yet sends hardcoded secret in bundle. | Do not treat public secret as confidential client proof. |
| Public client uses authorization code + valid PKCE S256. | AS verifies code, verifier, redirect, grant, user permissions, and resource. |
| Authorization code intercepted, attacker lacks verifier. | Cannot exchange code for token with wrong verifier. |
| Client resends already-used authorization code. | AS rejects; never issues token twice. |
| Redirect URI differs from registered address. | AS rejects per redirect rules. |
| Callback contains `state` mismatching transaction. | Client rejects callback; refuses code. |
| Client works with multiple ASs yet callback points to wrong issuer. | Reject via anti-mix-up mechanism; never send code/verifier to another AS. |
| SPA sends `grant_type=client_credentials` as public client. | AS disallows unapproved grant; never relies on embedded secret. |
| Attacker knows `client_id` and scope names. | Insufficient to obtain another user's token or escalate permissions. |
| Client requests `orders:read orders:cancel` yet is granted only `orders:read`. | Issued token lacks cancel rights; RS rejects cancel endpoint. |
| Opaque token revoked, AS returns `active:false`. | RS rejects, typically 401 invalid_token. |
| Active token, right scope, yet audience payments-api sent to orders-api. | RS rejects due to wrong audience. |
| Active token, right audience, yet missing scope. | RS returns 403 insufficient_scope when appropriate. |
| Active token, sufficient scope, yet wrong tenant/owner. | RS rejects per business authorization. |
| RS introspection returns HTTP 401 due to broken RS credentials. | Do not conclude token inactive; deny access, report dependency error. |
| AS timeout and cache expired. | Fail closed; never bypass validation, may return 503. |
| AS revokes token after RS caches active. | Late-detection risk stays within approved TTL/SLO. |
| XSS reads SPA's token. | Threat model recognizes Bearer replay; test XSS defense, token exposure, BFF/sender constraint. |
| Frontend calls introspection with RS credentials in bundle. | Forbidden to deploy; introspection credentials never leave trusted backend. |
| Caller sets `X-Client-Id`/`X-Scope` in request. | RS does not treat self-declared headers as auth/permission proof. |
| Gateway verified token and forwards internal metadata. | RS trusts context only from authenticated gateway, stripping forged Client headers. |
| DPoP-bound token lacks valid proof. | RS rejects despite introspection `active:true`. |
| CORS allows expected origin yet token invalid. | RS still rejects; CORS does not replace OAuth validation. |

### Operational checklist

1. **Register exact Client type:** public vs. confidential, allowed grants and redirects/resources.
2. **PKCE S256 and flow-confusion defense:** code, state, redirect, issuer per architecture.
3. **Credentials/secrets:** never embedded in frontend; stored server-side, rotated, and revoked upon exposure.
4. **Scope/audience:** least privilege, avoiding tokens valid at unrelated APIs.
5. **Token lifecycle:** lifetime, refresh rotation/sender constraints where suitable, revocation, and cache TTL.
6. **RS validation:** active, audience, scope, exp/nbf, tenant/object, and sender binding if present.
7. **Browser/mobile:** XSS, CSRF, token leakage, deep link, and dependency compromise defenses.
8. **Introspection:** authorized callers only, TLS, timeouts, bounded retries, fail closed.
9. **Telemetry:** track token issuance failures, PKCE mismatches, invalid_grant, 401/403/503, introspection latency, and revocation lag **without logging raw tokens**.
10. **Incident response:** distinguish Client credential exposure from access/refresh token exposure; revoke proper scope and verify RS updates.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Public client means an unregistered or always malicious Client.” | Public clients can be valid, simply **unable to protect secrets like confidential clients**. |
| “Having client_id means client-authenticated.” | `client_id` is an identifier, not proof of credential control. |
| “A secret in a mobile binary is safe because it's obfuscated.” | Widely distributed static secrets can be extracted. |
| “PKCE is a Client password.” | PKCE binds an authorization code to a verifier; it does not authenticate the installation identity. |
| “PKCE stops all token theft.” | PKCE does not stop replay of a Bearer token after the token leaks. |
| “Opaque tokens make public clients confidential.” | Opaque refers only to token representation/metadata, not Client protection capability. |
| “Clients can introspect tokens themselves using RS credentials.” | Introspection requires an AS-authorized caller; never ship RS credentials to frontends. |
| “Token has client_id=shopping-spa so the request must be from the original SPA.” | Bearer tokens can be held and replayed by others. |
| “CORS checking Client origin is enough to protect APIs.” | CORS does not replace token and permission verification. |
| “Confidential clients are never compromised.” | Backend credentials can still leak, requiring rotation and incident response. |
| “Using refresh tokens makes tokens impossible to steal.” | Refresh tokens are also sensitive credentials; require rotation/binding/lifetimes. |
| “Changing the client secret invalidates all old access tokens.” | Separate access token/session revocation mechanisms are needed per policy. |
| “If AS times out, let the Client through to preserve uptime.” | Without trusted verification results, default to fail closed. |
| “Having the right scope is enough for any order.” | Still must check audience, subject, tenant, and object permissions. |

## 19. Self-check questions

1. In what capability do **public clients** and **confidential clients** differ? Is a public client necessarily malicious?
2. Why is `client_id` insufficient as Client authentication proof?
3. Why cannot a secret embedded in an SPA, mobile app, or desktop binary be considered a durable secret?
4. How does PKCE protect the **authorization code**? Which risk regarding Bearer tokens does it **not** protect against?
5. Which grant should a public client use when user authorization is needed in the browser, and what must be checked at the redirect callback?
6. How do `state`, `code_verifier`, and `nonce` differ functionally?
7. When a Client supports multiple ASs, why must mix-ups be prevented and callbacks bound to the issuer?
8. Why should an SPA not use client credentials with a hardcoded secret?
9. In a BFF architecture, where should OAuth secrets and access tokens reside? What else must protect the session?
10. Why does an introspection result containing `client_id=shopping-spa` not prove the caller to the RS is the original SPA?
11. An access token has `active:true`, `scope="orders:read"`, `aud=["payments-api"]`. What must orders-api do?
12. A public client holds a token within `expires_in`, yet the AS revoked the token. Which state must the RS prioritize?
13. Distinguish `invalid_client` at the token endpoint from `invalid_token` at the RS.
14. AS fails to respond to introspection and RS cache is expired. Why is this not proof the token was revoked, yet the RS still must deny access?
15. Which situation does refresh token rotation help detect, and what limits remain when a device is already compromised by malware?
16. How do mTLS-bound tokens and DPoP reduce Bearer credential replay?
17. When a backend Client leaks its secret, why must **both new-token-requesting credentials and already-issued access tokens** be handled?
18. A gateway verified a token and forwarded `X-Scopes` to the backend. Which trust boundary must the backend enforce before trusting that header?
19. Propose an OAuth architecture for an SPA and a backend worker both using orders-api; choose Client type, grant, audience, scope, and RS verification method for each side.

**Key takeaway:** “**Untrusted Client**” is not a token type: a legitimate public client simply **cannot protect static secrets**, whereas impersonated/compromised Clients are distinct risk scenarios. With OAuth 2.0, use **Authorization Code + PKCE** and redirect/transaction binding for public clients, **strong Client authentication** when a backend genuinely protects credentials, and **least-privilege scope/audience** for all Client types. **Opaque access tokens** do not authenticate the token holder; Resource Servers must verify status via **trusted introspection**, check permissions, and safely handle caching, revocation, and AS failures.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
