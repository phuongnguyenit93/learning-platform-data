# TLS for Token Transport

> **Chapter:** Bearer token  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand why **TLS/HTTPS** is a core requirement for protecting **Bearer access tokens** in transit; know how to configure and verify TLS properly across **Client → Authorization Server**, **Client → Resource Server**, and **Resource Server → introspection endpoint** flows; distinguish per-hop transport encryption from endpoint token protection; know how to prevent token leaks via URLs, logs, proxies, redirects, downgrades, and handle TLS errors safely. Combine with **scope, audience, expiration, revocation, introspection, caching, and fail closed** in OAuth 2.0.

## 1. Why Does Transmitting Bearer Tokens Require TLS?

In OAuth 2.0, a **Bearer token** is a credential with a critical property: **anyone who possesses the token can attempt to use it**, without proving possession of another secret key, unless the token is designed with an additional sender-constraining mechanism.

Example of a Client calling a Resource API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer yR8pK2vN5tL4cQ7mH9sF3dA6zW1eJ0xU
~~~

If the request is sent over **HTTP without TLS**, someone capable of observing or intercepting the network path can capture the value in the **Authorization** header and resend it. With a bearer token, credential exposure can turn into unauthorized access for as long as the token remains valid.

TLS protects three properties over an **authenticated and encrypted connection**:

1. **Confidentiality:** third parties observing the wire cannot easily read headers, bodies, and tokens in requests.
2. **Integrity:** data cannot be silently modified on the connection without detection.
3. **Server authentication:** the Client verifies it is connecting to the intended trusted server, rather than sending tokens to a spoofed endpoint.

**TLS is a necessary condition, not a sufficient one.** If a token is written to logs, stolen from a browser, leaked at a reverse proxy, sent to the wrong host, or reused directly at the intended-audience Resource Server, TLS alone cannot solve it.

### 1.1. Do Opaque Tokens Need TLS?

**Yes.** The **opaque** property only means the Resource Server must not infer contents from the token string. It **does not mean the string is encrypted or useless to a thief**.

An opaque reference token may be generated from 32 bytes of CSPRNG and encoded in Base64url. Even though the token has 256 bits of entropy, an attacker who steals the **entire string** no longer needs to guess: they just try presenting the token within its granted validity and permissions.

Comparison:

| Property | Opaque access token | JWT access token |
|---|---|---|
| Does RS read metadata directly from string? | Usually no; uses introspection | Can read claims, but must verify JWT |
| If raw token leaks, is there replay risk? | **Yes** with Bearer | **Yes** with Bearer |
| Is TLS required during transmission? | **Yes** | **Yes** |
| Can scope/audience/expiration be bounded? | Yes, via AS state and metadata | Yes, per verified claims/profile |
| Does TLS guarantee token is not revoked? | No | No |
| Does TLS prove sender owns a token-bound key? | No | No |

**Token generation strength prevents guessing**, whereas **TLS prevents eavesdropping and tampering in transit**. These two controls address two independent risks.

### 1.2. What Do OAuth Standards Say?

[**RFC 6750 — OAuth 2.0 Bearer Token Usage**](https://www.rfc-editor.org/rfc/rfc6750) describes how bearer tokens are used and threats such as token leakage, theft, and redirects. The standard requires **TLS** protection for bearer token usage and emphasizes server certificate verification.

Modern TLS guidance such as [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325) and OAuth security best practices [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) help select safer versions/configurations than historical TLS deployments. **Do not mechanically copy old cipher lists or protocol versions from an aging HTTP example**.

## 2. Three Token Transmission Flows That Must Be Protected

An opaque OAuth system typically has at least three flows:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"① HTTPS: xin token"| A["Authorization Server"]
    A -->|"② HTTPS: cấp opaque token"| C
    C -->|"③ HTTPS: Bearer token"| R["Resource Server"]
    R -->|"④ HTTPS + xác thực RS: introspection"| A
    A -->|"⑤ HTTPS: active, scope, aud, exp"| R
    A --> S[("Token state store")]
~~~

| Flow | Sensitive data | What must be protected? |
|---|---|---|
| **Client → AS token endpoint** | Authorization code, Client credentials, refresh token, request scope/resource | TLS, right AS, grant/Client authentication |
| **AS → Client token response** | **Access token**, refresh token if present, expires_in | TLS, no sensitive response caching, no logging |
| **Client → Resource Server** | **Bearer access token** in Authorization header | TLS, right API, no token-leaking redirects |
| **RS → AS introspection** | Queried opaque token and RS credentials | TLS, right issuer/endpoint, RS authentication/authorization |
| **AS → RS introspection response** | active, scope, audience, subject, expiration | TLS, minimal metadata, prevent improper caching/logging |

Do not enable HTTPS only on the **login page** while leaving the **token endpoint**, **Resource API**, or **introspection endpoint** running over HTTP.

### 2.1. Two Connections Can Carry the Same Access Token

When the Client presents the token at the RS:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The RS can call the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

At this moment, **the same access token** can appear on both the Client–RS segment and the RS–AS segment. Thus protecting the Client–RS connection **is not enough**; introspection also requires HTTPS and server authentication.

Furthermore, **Authorization: Basic** on the introspection request is the credential that **authenticates the RS to the AS**; the **token** parameter in the body is the credential **being checked**. Do not confuse the two roles.

## 3. Which Parts of HTTP Does TLS Actually Protect?

### 3.1. Headers and Bodies Sit Inside the Encrypted Channel

When an HTTP request travels over a properly protected TLS connection, HTTP contents such as:

~~~text
Authorization: Bearer <access_token>
Cookie: ...
POST form body: refresh_token=...
POST form body: client_secret=...
~~~

are encrypted across **that TLS connection hop**. An eavesdropper on the network cannot simply sniff packets and read the token as with plain HTTP.

**However**, TLS does not protect data after an endpoint **terminates TLS**: the application, WAF, reverse proxy, service mesh sidecar, or HTTP library authorized to handle the content can see the token.

### 3.2. IP Addresses, DNS, and Connection Metadata Do Not Disappear

TLS does not turn all network metadata into secrets. Depending on the TLS version and infrastructure, an observer may still see IP addresses, ports, traffic sizes, connection timing, and certain handshake metadata such as server names unless corresponding privacy protections are used.

**Tokens in HTTP headers/bodies** are protected by the TLS connection; yet **which API is being connected to** is not necessarily completely hidden. Do not rely on TLS to promise that every detail of an OAuth flow is invisible.

### 3.3. TLS Does Not Turn Bearer into Proof-of-Possession

Standard TLS allows the Client to verify the server. It **does not require the Client to prove a private key** bound to the access token. If an attacker steals a token from logs or a compromised Client machine, they can establish **a new valid TLS connection** to the RS and present the token.

Binding an access token to the sender requires a different profile, such as:

- **mTLS certificate-bound access token** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).
- **DPoP-bound access token** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449).

TLS and sender-constraining complement each other; neither replaces the other.

## 4. HTTPS, HTTP, and Terminology to Get Right

**HTTPS** is transporting HTTP over a connection protected by TLS. For an API:

~~~text
https://api.example.vn/orders
~~~

the HTTP library must:

1. Connect to the intended endpoint.
2. Perform the TLS handshake.
3. Verify the server certificate and identity.
4. Establish secure session keys.
5. Only then send the HTTP request with the Authorization header.

**HTTP without TLS**:

~~~text
http://api.example.vn/orders
~~~

provides none of the transport protections above.

### 4.1. An HTTPS URL Does Not Guarantee Verification Is Actually Correct

An application may call an HTTPS URL yet still be vulnerable if it:

- Disables **certificate verification**.
- Disables **hostname verification**.
- Unconditionally trusts self-signed certificates presented by an attacker.
- Accepts expired or invalid certificates.
- Sends tokens after automatically **following redirects** to another host.
- Allows fallback from HTTPS to HTTP on errors.
- Enables TLS only at the Gateway while downstream hops are unprotected under the threat model.

Therefore, the question to check is not only **"Does the URL start with https://?"** but also **"Does the Client actually verify the right server, and is every hop handling the token protected?"**.

### 4.2. HTTP/2 and HTTP/3

HTTP/2 is commonly used over TLS for browsers and public APIs. HTTP/3 uses QUIC, integrating security based on TLS 1.3.

Whether HTTP/1.1, HTTP/2, or HTTP/3, **Bearer credentials must still be protected and server identity must still be verified**. Moving to HTTP/2/3 does not eliminate risks of logged tokens, gateway leaks, or wrong-audience usage.

## 5. TLS Handshake and Server Identity Checks

A conceptual diagram:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant S as HTTPS Server
    C->>S: Bắt đầu TLS handshake
    S-->>C: Thông tin chứng thư và handshake
    C->>C: Kiểm tra chuỗi tin cậy, tên host, hạn, chính sách
    alt Chứng thư hoặc handshake không hợp lệ
        C--xS: Hủy kết nối; không gửi Bearer token
    else Máy chủ đã được xác minh
        C->>S: Kết thúc handshake, thiết lập khóa phiên
        C->>S: HTTP request đã mã hóa + Bearer token
        S-->>C: HTTP response đã mã hóa
    end
~~~

This is a simplified model for learning, not showing every TLS 1.2/1.3 message.

### 5.1. Certificate Chains and Trust Anchors

The Client must verify the server certificate builds a trusted chain to a configured **trust anchor**, and that the certificate is valid for TLS server authentication.

If a certificate is signed by an untrusted CA, do not accept it automatically just to get the API working quickly. For internal private PKIs, add the CA to a **managed trust store**, rather than disabling all TLS verification.

### 5.2. Hostname Verification

When the Client calls:

~~~text
https://auth.example.vn/oauth2/token
~~~

the server certificate must be valid for **auth.example.vn** according to the name-verification algorithm used by the TLS stack. Do not accept a certificate valid only for **another.example.vn**.

Today, DNS identities are typically represented via **Subject Alternative Name (SAN)**. Do not rely on checking only a Common Name string or partial hostname when the TLS library already has standard verification.

### 5.3. Expired, Revoked, and Certificate Rotation

Certificates have their own lifetimes, **distinct from OAuth access token expiration**. An expired TLS certificate must fail the connection per verification settings, never be "temporarily allowed" just because the access token is still active.

Required practices:

- Monitor approaching certificate expirations.
- Renew/rotate certificates in a controlled manner.
- Manage trust roots and intermediate certificates.
- Test new certificate chains across all Client SDKs, RSs, and Gateways.
- Certificate revocation policy matching the PKI infrastructure and TLS profile in use.

### 5.4. Do Not Disable Verification When Debugging

Python example:

~~~python
# NGUY HIỂM: KHÔNG dùng với Client secrets hoặc Bearer access tokens.
requests.post(
    "https://auth.example.vn/oauth2/token",
    data={"grant_type": "client_credentials"},
    verify=False,
)
~~~

**verify=False** disables server certificate verification. Anyone controlling the network can spoof the endpoint to steal credentials even though the URL starts with https://.

The right approach is configuring a proper trust store; if using a private CA, supply the trusted CA bundle instead of skipping TLS verification.

## 6. Choosing TLS Versions and Configurations

Modern choices typically are:

- **Prefer TLS 1.3** when components support it.
- **TLS 1.2** may be permitted with secure cipher suites and settings when real compatibility requires it.
- **Do not use SSLv2, SSLv3, TLS 1.0, TLS 1.1** for connections carrying OAuth credentials.
- Disallow deprecated algorithms, cipher suites, or key exchange mechanisms per current security policies.
- Use supported, patched TLS libraries and apply configurations from trusted guidelines.

See [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325) and [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996).

**No single TLS configuration list fits every reverse proxy, JVM, OS, or framework version.** Follow an organization-maintained security baseline and test with approved configuration tools.

### 6.1. Forward Secrecy

**Forward secrecy** helps protect recorded TLS sessions if certain long-term keys are later compromised, depending on cipher suite and handshake design. TLS 1.3 uses modern key exchange, while TLS 1.2 requires selecting appropriate settings to avoid key exchanges lacking forward secrecy.

Do not confuse forward secrecy with access token revocation policies: it protects **data on the transmission session**, not preventing stolen tokens from being used at endpoints.

### 6.2. Downgrades Must Fail Safely

An HTTPS-configured Client must never fall back to HTTP when a TLS handshake fails:

~~~text
Thử HTTPS -> chứng thư lỗi -> thử HTTP -> gửi Client secret/token
~~~

This is **failing open at the transport layer**. Correct behavior is to **stop sending sensitive data**, report a connection error, and fix certificate/trust configuration.

### 6.3. TLS 1.3 0-RTT and Replay

TLS 1.3 has **early data (0-RTT)** in some implementations. 0-RTT data has **replay** characteristics; sensitive, non-idempotent OAuth operations such as **token issuance, refresh token rotation, or token revocation** should not be processed in early data without proper replay protection and explicit policy.

A conservative option is **disallowing 0-RTT for the token endpoint and sensitive POSTs**, or having the Gateway/AS reject early data and reprocess after the full handshake.

This is **transport request replay risk**, separate from replay of a stolen Bearer access token; both must be understood separately.

## 7. Where in HTTP Should Bearer Tokens Be Sent?

Per [RFC 6750, section 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1), the recommended method for Resource APIs is the **Authorization header**:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
~~~

When using TLS, HTTP headers are protected over that connection. Yet where the token is placed still matters because **URLs are logged in many more places**.

### 7.1. Do Not Transmit Bearer Tokens via Query Strings

Dangerous example:

~~~http
GET /orders/123?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

Even when using HTTPS, the URL can still be recorded in:

- Reverse proxy or Gateway access logs.
- Browser history and bookmarks.
- Referer/Referrer in certain redirect contexts.
- Tracing, analytics, error reports.
- Copied links, screenshots, or chat messages.
- Monitoring and HTTP request analysis tools.

RFC 6750 describes URI query parameters for limited cases while **discouraging** them due to leakage risks. Modern API systems should **prefer the Authorization header** and reject URL-passed tokens unless a specific evaluated compatibility need exists.

**TLS does not erase URL history or application logs.**

### 7.2. Access Tokens in Form Bodies

RFC 6750 also describes placing Bearer tokens in a **form body** under specific conditions. Do not switch all APIs to body tokens because:

- It does not apply to methods like GET.
- Bodies are easily logged by middleware/tracing.
- It causes ambiguity when an Authorization header is also present.
- It may cause an endpoint to process tokens unintentionally.

For standard Resource APIs, choosing **`Authorization: Bearer`** is the simplest rule to implement safely.

### 7.3. Do Not Mix Multiple Token Transmission Methods

A single request might contain both:

~~~text
Authorization: Bearer token-A
?access_token=token-B
~~~

Do not let the Gateway pick token-A while the backend picks token-B. Frameworks should enforce **a single consistent credential source** and reject ambiguous requests per API contract.

### 7.4. Do Not Use Raw Tokens as Log Keys

Even with the Authorization header, some systems log entire requests for debugging. That causes TLS to stop protecting token secrecy after termination.

If a technical identifier is needed for incident correlation, consider an **HMAC digest** of the token with a logging/observability-only secret, under proper retention and access permissions; avoid storing raw tokens or long fixed prefixes.

## 8. TLS Termination at Reverse Proxies/API Gateways

Real systems rarely have a direct Client–API connection. Example:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS #1"| W["CDN / WAF / Ingress"]
    W -->|"TLS #2 hoặc kết nối nội bộ"| G["API Gateway"]
    G -->|"TLS #3 hoặc kết nối nội bộ"| R["Resource API"]
    R -->|"TLS #4"| A["AS introspection"]
~~~

**TLS protects each connection/hop it covers.** Once WAF/Ingress terminates TLS #1, it can read the Authorization header. If the WAF–Gateway hop uses HTTP, the token travels in plaintext on that hop.

### 8.1. Edge Encryption Alone Is Insufficient in All Threat Models

An architecture like:

~~~text
Internet --HTTPS--> Ingress --HTTP--> Backend
~~~

may be accepted by some organizations within a **fully trusted and controlled environment**, yet internal connections **must not be assumed** always safe. Assess internal sniffing, lateral movement, shared networks, multi-tenant clusters, node compromise, and compliance.

When token protection is required across untrusted network segments, use **re-verified TLS between hops** or **service-to-service mTLS**.

### 8.2. TLS Re-Encryption

One approach:

~~~text
Client --HTTPS/TLS--> Gateway --HTTPS/TLS--> Resource API
~~~

The Gateway decrypts the incoming request for routing, then establishes a **new TLS connection** to the backend. Verify:

- The Gateway trusts the right backend CA/certificate.
- Backend name/SNI/hostname verification is correct.
- Edge HTTPS is not paired with accidentally disabled backend TLS due to misconfiguration.
- Secrets and tokens are not written to Gateway logs.
- Timeout, retry, and redirect policies do not send Authorization headers to other destinations.

**Re-encryption does not mean a single end-to-end TLS tunnel**; the Gateway can still see the token. It is **per-hop protection** paired with clear trust boundaries.

### 8.3. Service Mesh and Internal mTLS

A service mesh can use sidecars to perform mTLS between services. This authenticates workloads and encrypts traffic on internal networks.

However:

- Sidecars, nodes, and applications can still read data before/after TLS.
- Gateways and outbound traffic must be checked separately.
- Workload identity does not automatically prove an access token has the right audience/scope.
- A policy **allowing service-to-service communication** differs from **user authorization on the Resource API**.

**Service-to-service mTLS supplements transport protection**, never replacing introspection, OAuth token checks, or resource permissions.

### 8.4. Header `X-Forwarded-Proto` Is Not Proof of TLS

Some frameworks read **X-Forwarded-Proto: https** to tell whether the original request reached the Gateway via HTTPS. If a Client can send this header itself and the backend trusts it blindly, an attacker can pretend the request was secure.

Configure **trusted proxies**, have the Gateway strip/overwrite forwarded headers from untrusted sources, and protect the Gateway–backend channel.

Backend middleware must not conclude a request used TLS solely from a self-asserted header without an appropriate authentication boundary.

## 9. Token Endpoint: Protecting Client Secrets, Authorization Codes, and Refresh Tokens

The token endpoint typically receives credentials more sensitive than a single access token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
~~~

TLS protection must include:

1. **Verifying AS identity** so Clients never send Client secrets/refresh tokens to fake servers.
2. **Encrypting bodies and Authorization headers** in transit.
3. **Preventing redirects to unknown hosts**, avoiding sending credentials to endpoints outside the trust boundary.
4. **Restricting request-body/header logs** in proxies, libraries, and the AS.
5. **Protecting token responses** containing access_token/refresh_token using suitable Cache-Control.
6. **Independent Client/grant authentication**: secure TLS does not prove a Client is allowed to request any scope/audience.

### 9.1. Both Use HTTPS Yet One Is the Wrong Endpoint

Example:

~~~text
Đúng: https://auth.example.vn/oauth2/token
Sai:  https://fake-auth.example.vn/collect
~~~

Both URLs can support HTTPS with valid certificates **for their own hostnames**. TLS only proves the Client connected to the host named in the URL, **not that the host is the system's authorized Authorization Server**.

Therefore, **the token endpoint must come from trusted configuration/issuer metadata**, never from API responses, arbitrary redirects, or externally controlled Client parameters.

### 9.2. HTTPS for the Authorization Code Flow

In Authorization Code + PKCE, authorization codes and code_verifiers carry security value. HTTPS protects requests to the token endpoint; PKCE binds the code to the Client that initiated the flow.

TLS **does not replace PKCE**, nor does it replace redirect URI checks, single-use codes, or Client authentication for confidential Clients.

### 9.3. Refresh Token Rotation

With refresh token rotation, a replayed request can affect refresh token state. TLS prevents wire eavesdropping but does not eliminate all replay possibilities from a compromised endpoint or 0-RTT.

The AS needs atomic rotation, reuse detection per policy, binding refresh tokens to Clients, scoping/audience limits, and anomaly monitoring.

## 10. Resource Server: HTTPS Must Still Accompany Permission Checks

An opaque token transmitted securely to a Resource API is not automatically issued for that API. The RS must verify via the AS or a trusted source:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "client_id": "order-web",
  "sub": "user-42",
  "exp": 1893489300
}
~~~

Conditions at the Resource API:

| Check | Why still required even with proper TLS? |
|---|---|
| **Token class** | Refresh tokens/ID tokens must not be used in place of access tokens |
| **active** | Token may have been revoked or disabled |
| **exp** | TLS does not prevent using expired tokens |
| **audience** | Tokens for payments-api must not be used at orders-api |
| **scope** | Token might not have orders:write permission |
| **Sender constraint** | If mTLS/DPoP is used, keys/certificates must be verified |
| **Tenant/ownership** | Having a scope does not mean reading someone else's orders |

### 10.1. TLS Does Not Replace Application Authentication

A Client connecting over TLS without a valid token → RS must reject. TLS with a valid server certificate only authenticates the **server to the Client** in standard HTTPS; it does not authenticate the user/API caller.

### 10.2. Distinguishing Audience from Hostname

A Gateway may share hostname **api.example.vn** for both:

~~~text
/orders/...
/payments/...
~~~

If the Resource Server only compares token aud with the hostname and allows every route, an orders-api token could be misused at payments-api. Audience must be determined by **trusted Resource Server/route policy**, not by a Client-influenced Host header.

### 10.3. TLS Does Not Restrict Scope

Even when the Client passed TLS and the token is active, the RS must still check operation permissions. For example, scope **orders:read** does not allow **POST /orders** if the route requires **orders:write**.

## 11. Introspection: TLS Connection and Caller Authentication

Opaque tokens are typically verified by the RS via introspection per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The RS–AS channel must use trusted HTTPS/TLS:

- The RS verifies the certificate and hostname of the **AS introspection endpoint**.
- The AS requires **authorization to access the introspection endpoint** to prevent token probing; Client/RS authentication may be used per policy.
- Never allow a Client to steer the RS into sending tokens and credentials to a Client-specified introspection URL.
- Never log body tokens or the RS's Authorization header.
- The AS returns only metadata **necessary and permitted** for the caller, optionally filtered by audience/tenant.
- The RS processes successful responses per **active**, **scope**, **aud**, and **exp**, never granting access solely on HTTP status 200.

### 11.1. Should mTLS Be Used for Introspection?

Possibly. With mTLS, the RS uses its own Client certificate to **authenticate to the AS**; the AS verifies the chain, registered RS identity, and endpoint permissions.

Alternatives include **client_secret_basic** or **private_key_jwt**. Choose based on security requirements and product capabilities.

**TLS server authentication is foundational; mTLS/Client authentication adds caller authentication.** An HTTPS connection does not automatically allow every caller to query metadata for every token.

### 11.2. Introspection Errors Are Not Token Expiration

| Situation | How should RS interpret it? |
|---|---|
| **200 + active=true** | Data available to continue permission checks |
| **200 + active=false** | Token not confirmed active by AS |
| **401/403 from introspection** | Problem with RS's credentials/permissions calling AS |
| **TLS handshake failure** | **Cannot verify**, no conclusion that token is wrong |
| **AS timeout or 5xx** | No fresh verification result |
| **Metadata wrong issuer/audience** | Reject token per policy |

If TLS fails and the RS lacks an unexpired verified cache, it must **fail closed**. Do not convert every TLS error into **invalid_token**, causing Clients to refresh tokens endlessly without fixing connectivity.

### 11.3. Do Not Bypass TLS When the AS Fails

Flawed design:

~~~text
Introspection HTTPS timeout hoặc certificate error
    -> thử HTTP
    -> gửi opaque token + RS credentials
    -> cho phép nếu nhận active=true
~~~

This degrades credential protection. Systems must halt sensitive requests when the verification channel is untrusted and alert operations.

## 12. Redirects, Downgrades, and Authorization Header Leaks

### 12.1. Redirecting to Another Host

Suppose a Client calls:

~~~text
https://api.example.vn/orders
~~~

The server returns HTTP 302 to:

~~~text
https://another.example/collect
~~~

If the HTTP library automatically carries **Authorization: Bearer** across redirects to a new host, the token can be leaked. Even if the destination URL uses HTTPS, **it is still an endpoint not authorized to receive the token**.

**Do not send tokens across cross-origin/cross-host redirects** without explicit controls and allowlisting. Inspect the redirect behavior of each HTTP client; the safe default is usually not forwarding Authorization headers to other hosts.

### 12.2. Redirecting from HTTPS Down to HTTP

A redirect:

~~~text
https://api.example.vn/orders
    -> http://api.example.vn/orders
~~~

loses transport protection if the Client keeps sending the Bearer token. Clients must reject downgrades and never send tokens over unprotected connections.

### 12.3. HTTP 301/302/307/308

Redirect codes differ in how Clients handle methods/bodies. At the token endpoint, auto-following redirects carrying **Client secrets, refresh tokens, or authorization codes** is even riskier than regular GET requests.

Configure OAuth Clients to:

- **Never auto-follow redirects** on token/introspection endpoints unless tightly designed and controlled.
- **Never carry credentials to new hosts**.
- **Never downgrade HTTPS to HTTP**.
- **Never pick token/introspection URLs from unverified data**.

### 12.4. HSTS and HTTPS-First

**HTTP Strict Transport Security (HSTS)** helps browsers remember that an origin must be accessed over HTTPS while the policy is active. HSTS is useful for browser-accessible pages and origins, yet:

- HSTS does not replace TLS certificate verification.
- Not every HTTP library/server-to-server Client enforces HSTS like a browser.
- HSTS does not automatically protect internal hops after TLS termination.
- Configuring **includeSubDomains** or preloading requires reviewing domain scope and real HTTPS deployment readiness.

A server-to-server API Client must still configure HTTPS endpoints explicitly and block downgrades.

## 13. CORS, CSP, and Browser Storage Are Not TLS

For web apps, tokens can leak **right inside the browser** even when HTTPS is configured properly.

Examples:

- **XSS** stealing tokens from JavaScript-accessible storage.
- Malicious extensions or compromised dependencies reading tokens.
- Console logs, error telemetry, or network debugging storing tokens.
- Storing tokens in URL fragments/queries and accidentally forwarding/logging them.
- Misconfigured CORS expanding cross-origin interaction surfaces, even though CORS itself does not protect tokens completely.

**TLS protects the wire, not the JavaScript runtime against same-origin malicious code.**

For frontend/browser Clients:

- Avoid placing tokens in URLs and logs.
- Reduce token storage duration and script access scope to credentials.
- Apply **CSP**, XSS prevention, dependency management, and architecture-appropriate cookie/session policies.
- Use Authorization Code + PKCE for public Clients.
- Consider a backend-for-frontend (BFF) architecture when security needs are high and suitable; handle session cookies and CSRF properly.

**HTTPS, CORS, CSP, SameSite cookies, and OAuth token validation** solve different problems; no single mechanism should replace the others.

## 14. mTLS-Bound and DPoP-Bound Tokens: Protection Layers When TLS Is Not Enough

Bearer access tokens can be reused by anyone holding them. When the threat model requires reducing replay if a token leaks, the AS can issue **sender-constrained access tokens**.

### 14.1. mTLS Certificate-Bound Access Tokens

Per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), the AS can bind an access token to a Client certificate. Introspection can provide binding metadata, e.g.:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
~~~

The Resource Server must verify the Client certificate presented on the appropriate connection and match its thumbprint against trusted bindings. **Standard server-authenticated TLS alone does not perform this step**.

### 14.2. DPoP-Bound Access Tokens

[**RFC 9449**](https://www.rfc-editor.org/rfc/rfc9449) describes DPoP, using a proof JWT signed by a Client key bound to the request and access token.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The RS must verify the proof signature, htm/htu, timestamp, jti/nonce when applicable, **ath** binding the access token, and **cnf.jkt** key binding per profile.

**DPoP proofs are JWTs, yet the access token can still be opaque.** Never drop the proof and let the token run as Bearer just because introspection returns active=true.

### 14.3. TLS Remains Mandatory

Sender constraints **do not replace TLS**: tokens, proofs, metadata, and API data still need confidentiality/integrity in transit. Sender-constrained tokens reduce part of the replay risk on token leaks, but do not guarantee all data or accounts are safe if the Client is compromised.

## 15. Interaction Between TLS, Scope, Audience, Expiration, and Revocation

A defense-in-depth model:

~~~mermaid
flowchart TD
    T["TLS/HTTPS tin cậy"] --> C["Nhận credential an toàn"]
    C --> A["Introspection hoặc validation từ nguồn tin cậy"]
    A --> S{"active và token class đúng?"}
    S -->|"Không"| X["Từ chối"]
    S -->|"Có"| E{"Chưa hết hạn?"}
    E -->|"Không"| X
    E -->|"Có"| U{"Audience khớp Resource API?"}
    U -->|"Không"| X
    U -->|"Có"| P{"Scope đủ?"}
    P -->|"Không"| Y["403 insufficient_scope"]
    P -->|"Có"| B{"Sender binding nếu có?"}
    B -->|"Không"| X
    B -->|"Có"| D{"Quyền trên tài nguyên/tenant?"}
    D -->|"Không"| X
    D -->|"Có"| OK["Cho phép"]
~~~

Each layer answers one question:

| Layer | Primary risk |
|---|---|
| **TLS** | Wire eavesdropping/tampering, server spoofing if checks are wrong |
| **CSPRNG token** | Brute-force token guessing |
| **Client authentication** | Spoofed Clients requesting tokens |
| **Introspection / token validation** | Using nonexistent, inactive, or wrong-type tokens |
| **Audience** | Token used at an API other than the one it was issued for |
| **Scope** | Token used for operations beyond OAuth permissions |
| **Expiration** | Token used past its lifetime |
| **Revocation** | Token invalidated before expiration |
| **Caching policy** | RS using stale active metadata for too long |
| **Sender constraint** | Stolen token replayed by party lacking the key |
| **Domain authorization** | Subject reading/writing resources they do not own |

**A good TLS connection cannot compensate for the wrong audience**, and a narrow-scope token cannot compensate for a Client disabling certificate validation.

## 16. Introspection Cache When TLS or the AS Fails

For opaque tokens, the RS typically needs introspection. Verified caching reduces AS load, yet can reduce freshness of token state.

### 16.1. Maximum TTL

When metadata contains exp:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_ttl_by_resource_policy,
        remaining - clock_safety_margin
    )
)
~~~

A cache hit must still check **active, exp, audience, scope**, and current request policy.

Example:

~~~text
14:00:00  AS trả active=true, exp=14:01:00
14:00:00  RS lưu cache tối đa 20 giây
14:00:05  AS revoke token
14:00:12  RS có thể còn cache active=true
14:00:20  RS introspect lại, nhận active=false
~~~

TLS protects requests to the AS but **does not make revocation instantaneous across all caches**.

### 16.2. Using Cache When TLS Handshake Fails?

Previously verified **metadata** can only be considered if:

- The entry is still within **valid policy TTL**.
- It has not passed **exp**.
- It is bound to the right **token, issuer, audience, tenant, and policy version**.
- It does not violate revocation policies or security state changes.
- The decision still passes resource permission checks.

If the cache expired, **do not use stale cache entries to sustain access indefinitely**. An introspection TLS failure is not a reason to "temporarily allow" an unverified token.

### 16.3. Do Not Cache Results Solely by Token Prefix

A cache key should use a value safely derived from the entire token, combined with context:

~~~text
cache_key = HMAC(cache_secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

Components must be combined unambiguously. Avoid raw tokens in loggable keys, and never use just the first few characters of a token as the key due to collision and disclosure risks.

### 16.4. Fail Closed When No Valid Evidence Exists

If introspection encounters a TLS error, credential error, timeout, or 5xx without an unexpired cache:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

This is an illustrative infrastructure response. Do not grant access, do not fall back to HTTP, do not skip audience/scope checks, and do not conflate with **401 invalid_token** when the AS confirmed the access token is invalid.

## 17. Python Client Example Calling a Resource API Over TLS

Below is illustrative code using an HTTP library configured to verify certificates:

~~~python
import requests

def fetch_order(access_token: str, order_id: str):
    url = f"https://api.example.vn/orders/{order_id}"

    response = requests.get(
        url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=5,
        allow_redirects=False,
    )

    if response.status_code == 401:
        raise RuntimeError("access token not accepted")
    if response.status_code == 403:
        raise RuntimeError("insufficient API permission")
    if response.status_code >= 500:
        raise RuntimeError("API temporarily unavailable")

    response.raise_for_status()
    return response.json()
~~~

**Points to note:**

- The URL is built from a **trusted API base URL**, not from an untrusted Client.
- **requests** verifies server certificates by default; never use verify=False.
- **allow_redirects=False** helps prevent the library from automatically following redirects for token-bearing requests the app has not evaluated.
- **order_id** must be validated/encoded as a path segment per contract; do not let arbitrary values turn the URL into another endpoint.
- Never log access_token, request Authorization headers, or full HTTP dumps.
- This code only illustrates TLS and Bearer usage; token verification layers are still executed by the Resource Server.

### 17.1. Handling TLS Errors Separately from invalid_token

An OAuth Client should distinguish:

~~~text
TLSHandshakeError / CertificateVerificationError
    -> Không gửi lại token qua HTTP
    -> Kiểm tra chứng thư, trust store, server name, endpoint
    -> Báo lỗi kết nối và bảo vệ token

HTTP 401 invalid_token từ Resource API tin cậy
    -> Token bị từ chối theo API policy
    -> Có thể xin token mới theo grant hợp lệ, retry có giới hạn

HTTP 403 insufficient_scope
    -> Thiếu quyền, xin scope phù hợp nếu được phép
    -> Không lặp refresh vô hạn
~~~

Do not automatically treat every network exception as "token expired", as that causes the Client to continuously request new tokens when the real issue is TLS.

## 18. Resource Server Pseudocode Ensuring Transport and Validation

The following example assumes TLS terminates at a controlled Gateway and the backend only receives requests across a trusted boundary. If the backend can be called directly, it must enforce its own transport authentication or eliminate bypass paths.

~~~python
def handle_orders_api_request(request, now_epoch_seconds):
    # Transport context đến từ kết nối hoặc Gateway đã xác thực.
    # Không chỉ tin X-Forwarded-Proto do Client tự khai.
    if not trusted_https_transport_context(request):
        return reject(400, "secure_transport_required")

    auth = parse_one_authorization_header(request)
    if auth is None or auth.scheme.lower() != "bearer":
        return reject(401, "invalid_token")

    token = auth.value
    if not bounded_bearer_token(token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3",
    }
    key = protected_cache_key(token, context)
    metadata = verified_cache.get_valid(key, now_epoch_seconds)

    if metadata is None:
        try:
            # HTTPS được xác minh, endpoint AS từ cấu hình tin cậy.
            metadata = trusted_as.introspect(
                token=token,
                caller_authentication=True,
                tls_certificate_verification=True,
                timeout_ms=300,
            )
        except (TlsHandshakeError, NetworkError, UpstreamError):
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(metadata):
            return reject(503, "invalid_introspection_response")

        cache_miss = True
    else:
        cache_miss = False

    if metadata.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(metadata):
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(metadata.get("aud")):
        return reject(401, "invalid_token")

    exp = metadata.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    scopes = set(metadata.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    if not sender_constraint_valid_if_required(request, metadata):
        return reject(401, "invalid_token")

    if cache_miss:
        cache_ttl = max(0, min(20, exp - now_epoch_seconds - 2))
        if cache_ttl > 0:
            verified_cache.put(key, metadata, ttl_seconds=cache_ttl)

    return authorize_order_resource(
        principal=trusted_principal(metadata),
        order_id=request.path_params["order_id"],
    )
~~~

**Note:** this is pseudocode, not a complete framework. **trusted_https_transport_context**, certificate verification, introspection caller auth, cache keys, and policies must be genuinely implemented, not merely caller-supplied Boolean flags.

Timeout **300 ms**, TTL **20 seconds**, and safety margin **2 seconds** are illustrative values, not mandatory OAuth numbers. The sample policy requires exp/aud to be present; RFC 7662 allows these metadata fields to be optional, so AS–RS must establish a clear contract or equivalent guarantee.

### 18.1. Do Not Introspect via a Client-Specified URL

Design-flawed code:

~~~python
# NGUY HIỂM: Client có thể khiến RS gửi access token và secret tới attacker.
url = request.headers["X-Introspection-URL"]
response = requests.post(url, data={"token": token}, auth=rs_credentials)
~~~

Correct approach: the AS endpoint must come from trusted configuration bound to issuer/RS, with TLS verification. Never let a Client's token, header, or query parameter alter the introspection target uncontrolled.

## 19. Observability, Logging, and Detecting Token Leakage

### 19.1. What Must Never Be Logged

- Raw **Authorization: Bearer** headers.
- Raw opaque access tokens in request bodies/queries.
- Refresh tokens, authorization codes, and Client secrets.
- Introspection requests containing both the queried token and RS credentials.
- Sensitive DPoP proofs/JWTs or mTLS metadata if unneeded.
- Full HTTP dumps or tracing payloads carrying credentials.

TLS **does not protect tokens from logging systems that already received plaintext**; logs need redaction, access controls, retention limits, and access monitoring.

### 19.2. Observability Data to Collect

Collect under least-privilege principles:

| Signal | Purpose |
|---|---|
| TLS handshake error rate | Detect certificate/trust/cipher incompatibilities |
| Certificate days-to-expire | Renew before certificates expire |
| TLS protocol version distribution | Check whether Clients still use old versions |
| HTTP→HTTPS redirect/downgrade attempts | Detect misconfigurations or attack attempts |
| Requests rejected for insecure transport | Measure Clients using plain HTTP |
| Introspection 200 active=false rate | Track tokens no longer active |
| Introspection 401/403 caller errors | Detect RS credential/permission issues |
| Introspection timeout/5xx rate | Detect AS outages or overload |
| Cache hit/miss and revocation lag | Track AS load and revocation delay |
| API invalid_token / insufficient_scope | Diagnose exact error types |
| Token appearing in URL/log detection | Detect leaks through observability pipelines |

**Never use raw tokens as metric labels.** If correlating multiple events related to a token is necessary, use a safely derived identifier, enforce permissions, and purge data per policy.

### 19.3. When a Token Is Found in Logs

A response procedure:

1. **Stop logging credentials**, fix redaction settings across all relevant layers.
2. **Restrict access** to existing logs and identify the leak window.
3. **Evaluate revoking affected tokens/grants** based on sensitivity and log accessibility.
4. If **refresh tokens or Client secrets** leaked, perform rotation/revocation of the appropriate credentials.
5. Review signs of anomalous usage by audience, Client, IP/context, and time.
6. Re-verify the logging pipeline using tests without real tokens.

**Enabling HTTPS while still logging raw bearer tokens** leaves a major unaddressed vulnerability.

## 20. Dangerous Configurations and Behaviors

| Mistake | Why dangerous? | Remediation |
|---|---|---|
| Sending access tokens over **http://** | Token readable on the wire | Mandatory HTTPS/TLS |
| HTTPS with **verify=False** | Can send tokens to spoofed servers | Check certificates and hostnames |
| Auto-downgrading HTTPS → HTTP | Leaks credentials on TLS errors | Fail closed, no fallback |
| Following cross-host redirects with Authorization | Credentials go to wrong destination | Block cross-host credential forwarding |
| Putting access_token in URL query | Token enters logs/history | Prefer Authorization header |
| TLS only to Gateway, untrusted internal hops | Plaintext tokens on internal network | Re-encrypt TLS or mTLS per threat model |
| Trusting Client-sent X-Forwarded-Proto | Spoofed HTTPS status | Trusted proxies, strip/overwrite headers |
| Logging full Authorization headers | Token leaked right at endpoint | Redaction and limit payload logging |
| Disabling TLS validation when AS introspection fails | RS leaks tokens and Client credentials | Fix PKI/endpoint, fail closed |
| Treating service-to-service mTLS as OAuth audience | Wrong-API tokens accepted | Check aud/scope/active separately |
| Assuming TLS stops all replay | Tokens leaked at endpoints remain usable | TTL, revocation, sender constraints |
| Checking only active=true | Token may have wrong scope/audience | Check metadata and permissions |
| Caching active=true past exp | Expired tokens still accepted | TTL <= remaining, recheck exp |
| Using orders-api cache for payments-api | Cross-audience confusion | Partition cache by issuer/audience/policy |
| Using Client secret on Resource API | Leaks Client credentials, wrong flow | Send only access tokens |
| Not authenticating introspection callers | Token probing and metadata leaks | AuthN/AuthZ RS on introspection |
| Not controlling TLS 1.3 early data | Replay of token issuance/exchange requests | Do not process 0-RTT on sensitive POSTs |
| "Fixing" certs with allow-all trust manager | Bypasses server authentication | Manage CA trust store properly |
| Accepting tokens on public diagnostic endpoints | Bearer leaks via tooling | Block capturing/collecting tokens |
| Treating HTTPS as proving user identity | Skips access token validation | Verify caller and resources |

## 21. TLS Test Matrix for Token Transport

| Scenario | Expected result |
|---|---|
| Client calls Resource API over HTTPS, valid cert | Connection has TLS before sending Authorization header |
| Client calls over HTTP | Does not send Bearer token; API/proxy rejects or redirects safely without carrying credentials |
| Expired API certificate | Client refuses to send token |
| API certificate wrong hostname | Client rejects |
| API certificate signed by untrusted CA | Client rejects |
| Using properly registered private CA trust | Connection succeeds if chain/hostname valid |
| Client configured with verify=False | Test/policy detects; forbidden in production |
| TLS handshake fails | No HTTP fallback |
| Server supports only TLS 1.0/1.1 | Rejected per baseline |
| Securely configured TLS 1.2 for compatibility | Works when policy permits |
| TLS 1.3 | Works with identity verification and standard config |
| HTTPS token endpoint redirects to unknown host | Does not send Client secret/refresh token to new host |
| HTTPS API redirects to HTTP | Does not send token over HTTP |
| HTTPS API redirects cross-host | Does not forward Authorization header |
| Token in URL query | Checked/detected; never used as standard |
| Gateway logs Authorization header | Test config must prevent raw token from appearing |
| Gateway terminates TLS, backend uses HTTP outside trust boundary | Detected, protect internal hop |
| Gateway re-encrypts TLS, wrong backend cert | Gateway rejects connection |
| Client sends X-Forwarded-Proto=https itself | Backend does not trust unless via authenticated proxy |
| Backend called bypassing Gateway | Does not bypass transport/authentication checks |
| Service mesh mTLS valid, wrong-audience token | API still rejects |
| High-entropy token written to logs | Still treated as credential exposure requiring response |
| HTTPS works but access token expired | API rejects |
| HTTPS works but access token revoked | Fresh introspection inactive, RS rejects |
| HTTPS works but missing scope | 403 insufficient_scope when appropriate |
| HTTPS works but wrong audience | Token rejected at that API |
| HTTPS works but wrong tenant/ownership | API rejects per domain policy |
| RS→AS introspection over valid TLS | RS authenticates AS and sends credentials safely |
| RS→AS introspection cert mismatch | Does not send token to fake AS, fails closed |
| Introspection 401 due to wrong RS credential | RS classifies caller error, does not infer token expired |
| Introspection active=false | RS rejects |
| Introspection timeout with no valid cache | Fails closed, infrastructure error |
| Introspection timeout with unexpired cache, right aud/exp | Can use per policy, not past expiry |
| Cached active=true when now >= exp | RS rejects despite cache entry existing |
| Revoked before exp while cache active | Detection lag within risk budget |
| DPoP token missing proof over valid TLS | Still rejected |
| mTLS-bound token missing matching Client certificate | Still rejected |
| Token endpoint receives TLS 1.3 0-RTT on POST refresh | Does not process early data lacking anti-replay |
| AS TLS certificate rotation | Client/RS trust new chain without disabling verification |
| Logs/traces contain raw token | Redaction test fails and flags |
| Token endpoint URL taken from user input | Blocked, no credential exfiltration |

### 21.1. Testing Across Three Boundaries

**Client–AS:** verify hostname/certificate, never send Client secrets/refresh tokens over HTTP, never follow dangerous redirects, handle token responses confidentially.

**Client–RS:** send Bearer only over HTTPS, verify API host, protect headers, reject tokens with wrong audience/scope/exp.

**RS–AS:** verify introspection endpoint, RS credentials, active/metadata response, cache TTL, and fail closed.

Testing only an HTTPS port at Ingress **does not prove the entire path of an opaque token is protected**.

### 21.2. Chaos Testing and Certificate Rotation

Simulate:

- Nearly expired certificates, expired certificates, and incomplete chains.
- Rolling out a new CA while some Clients do not trust it yet.
- Gateway losing TLS connectivity to backend.
- AS introspection timing out while RS caches near expiration.
- Misconfigured redirects between HTTP and HTTPS.
- Tracing logs unexpectedly capturing full Authorization headers.

General expectation: **no credential leakage, no HTTP fallback, no fail-open**; incidents must be classified with clear observability signals.

## 22. TLS Implementation Checklist for Bearer Tokens

- [ ] All endpoints carrying OAuth credentials use appropriate HTTPS/TLS.
- [ ] Clients and RSs verify certificates, hostnames, and CA trust of target endpoints.
- [ ] Never disable TLS/certificate verification in production or environments with real tokens.
- [ ] Prefer TLS 1.3; TLS 1.2 if needed and securely configured.
- [ ] Do not use SSLv2/v3, TLS 1.0/1.1, or deprecated crypto configurations.
- [ ] Never downgrade HTTPS to HTTP on handshake failure.
- [ ] Never carry Authorization headers/Client secrets across redirects to other hosts.
- [ ] Token endpoint/introspection URLs come from trusted issuer/config, never attacker input.
- [ ] Clients send Bearer access tokens in the **Authorization header**, avoiding URL query strings.
- [ ] Never use multiple ambiguous credential locations simultaneously in one request.
- [ ] Never log raw access tokens, refresh tokens, Client secrets, authorization codes, or introspection bodies.
- [ ] Assess TLS termination at CDN/WAF/Gateway and protect every hop per trust boundary.
- [ ] Over untrusted internal segments, apply TLS re-encryption or service-to-service mTLS.
- [ ] Forwarded headers are trusted only from authenticated proxies; block Gateway bypasses.
- [ ] If using a service mesh, do not treat workload mTLS as replacing OAuth authorization.
- [ ] Monitor certificate expiry, trust stores, TLS errors, and protocol versions.
- [ ] Do not process sensitive OAuth POSTs over 0-RTT without proper anti-replay.
- [ ] RS verifies tokens via AS/trusted source and checks **active, exp, aud, scope, token class**.
- [ ] For DPoP/mTLS-bound tokens, verify required proofs/certificates; ordinary TLS is no substitute.
- [ ] Introspection cache bounds TTL per expiration and revocation budget.
- [ ] TLS or AS failures never cause the RS to allow unverified tokens.
- [ ] Distinguish TLS/introspection 401/5xx errors from RS-confirmed **invalid_token**.
- [ ] Review incident response procedures for tokens leaked in logs/tracing.
- [ ] Test Client–AS, Client–RS, RS–AS, and every segment after TLS termination.

## 23. Review Questions

1. Why must an opaque token with full 256-bit entropy still be transmitted over TLS?
2. How do Bearer tokens differ from sender-constrained tokens?
3. Which three protection properties does TLS provide on a connection?
4. Why is a URL starting with https:// insufficient to guarantee the Client is connecting to a **trusted AS**?
5. How do certificate verification and hostname verification differ?
6. Why is **verify=False** dangerous even though the request still uses HTTPS?
7. Does HSTS automatically protect a server-to-server REST Client and internal hops?
8. When a Gateway terminates TLS, is the bearer token still protected on the Gateway–backend hop?
9. Does service mesh mTLS replace audience/scope checks at the Resource API?
10. Why should access tokens not be sent in URL queries even when TLS is enabled?
11. How can an HTTPS 302 redirect to another host leak a token?
12. Why do the token endpoint and introspection endpoint also need TLS, not just the Resource API?
13. How does the RS's credential during introspection differ from the token being queried?
14. Does a TLS handshake error during RS introspection prove the user's access token expired?
15. Why must systems never fail open when the AS certificate is invalid?
16. Does TLS prevent a token leaked in logs from being replayed at the right-audience API?
17. What protection does a DPoP proof provide that ordinary server-authenticated TLS does not?
18. What risk does TLS 1.3 0-RTT pose for token issuance/refresh POST requests?
19. Can a positive introspection cache TTL exceed the token's exp?
20. Why is testing HTTPS at Ingress insufficient to prove the token is protected end-to-end?
21. If the AS revokes a token early while the RS still caches active=true, does TLS update the RS immediately?
22. When an access token appears in traces, what response actions must be taken?

**Takeaway:** **TLS/HTTPS protects Bearer tokens in transit, yet does not make tokens unstealable or unreusable.** With **opaque access tokens**, protect **every connection carrying tokens or credentials**: Client–AS, Client–RS, and RS–AS introspection, while verifying server identity and managing every hop behind proxies/Gateways. **Never send tokens over HTTP, URL queries, untrusted redirects, or plaintext logging**. Resource Servers must still verify **active, token class, audience, scope, expiration, revocation, sender constraints when present, and resource permissions**. When TLS/AS fails without valid unexpired verification data, systems must **fail closed**.

## Standard Reference Documents

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport, TLS, and leak/replay protections.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, Client authentication, grants, TLS requirements when carrying credentials.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token verification and introspection endpoint access control.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): secure TLS configurations and versions.
- [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996): discontinuing deprecated TLS versions.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 and early data characteristics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS authentication and certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession for access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding at token issuance.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
