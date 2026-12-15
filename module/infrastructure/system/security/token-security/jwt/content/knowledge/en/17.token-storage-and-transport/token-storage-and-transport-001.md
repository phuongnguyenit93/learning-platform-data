# Bearer Tokens via the Authorization Header over HTTPS Connections

A bearer access token is a credential: any party possessing a valid token can use it within the scope of permissions and lifetime granted, unless the token is additionally bound to the sender. Therefore, how a token is transmitted directly affects API security. Under OAuth 2.0 Bearer Token Usage, the recommended method is to send the token in the HTTP **Authorization** request header with the **Bearer** scheme over a properly authenticated **HTTPS/TLS** connection.

This lesson belongs to the **Storage and Transport** chapter of the **Security – JSON Web Token (JWT)** module. It focuses on how to transmit bearer tokens securely between a client and a resource server, TLS/proxy boundaries, header leakage risks, error handling, and testing; it applies to browsers, mobile apps, backends, and APIs across all platforms.

## 1. A Bearer Token Is an Access-Granting Credential

A bearer token means that the party presenting the token may be accepted as the authorized party if the token is valid and the request satisfies policy. In the bearer model, the resource server typically does not require the client to prove possession of a private key on every request.

A typical request:

~~~http
GET /v1/invoices/42 HTTP/1.1
Host: billing.example.org
Authorization: Bearer eyJ...example-token
Accept: application/json
~~~

The resource server reads the Authorization header, extracts the token, and verifies it according to the configured profile. For JWTs, verification typically includes the signature, issuer, audience, expiration, token type, and required claims; the API then continues to check scopes and permissions on the resource.

**Anyone who obtains a bearer token can attempt to use it.** A valid JWT signature does not prove that the request sender is the legitimate principal. If a token is copied, an attacker can replay it for as long as the token remains accepted.

### 1.1. Required Properties When Transmitting Bearer Tokens

- **Confidentiality in transit:** eavesdroppers on the network path cannot read the token.
- **Server authentication:** the client verifies it is connecting to the expected server and does not send the token to a spoofed endpoint.
- **Integrity in transit:** request and response data cannot be unauthorizedly modified on the connection.
- **Audience restriction:** the token is only accepted by the intended resource server.
- **Leakage prevention:** the token does not appear in URLs, logs, traces, analytics, or error messages.
- **Limited exposure:** minimize lifetime, scope, and the number of places where the token can be accessed.

HTTPS/TLS protects the transport channel between the two TLS endpoints. It does not automatically protect the token in the browser, on the device, in a process, at a proxy after TLS decryption, in logs, or in observability systems.

## 2. Using the Authorization Header with the Bearer Scheme

RFC 6750 defines how bearer access tokens are used in OAuth 2.0. The recommended method is to send the token in the request header:

~~~http
Authorization: Bearer <access-token>
~~~

Where:

- **Authorization** is the HTTP request field carrying authentication/authorization information.
- **Bearer** is the authentication scheme indicating how the credential is presented.
- **access-token** is the token value issued to the client.

The header name and scheme must be written accurately according to the protocol. HTTP field names are case-insensitive under HTTP, but clients should use the canonical form for observability and compatibility.

### 2.1. Full Request Example

~~~http
GET /api/orders?limit=20 HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
Accept: application/json
User-Agent: ExampleClient/1.0
~~~

Example success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items": [
    {
      "id": "order-1001",
      "status": "processing"
    }
  ]
}
~~~

The Authorization header is not business data. Do not place the token in a query parameter, path, or JSON body merely for the convenience of an intermediate component.

### 2.2. Example with curl

~~~bash
curl --fail-with-body \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  https://api.example.org/v1/profile
~~~

This is an illustrative shell example. `ACCESS_TOKEN` must be obtained from an appropriate secret source in real environments; do not hardcode tokens in scripts, command history, shared documents, or CI/CD logs. Avoid enabling verbose/trace mode when a request contains credentials if the output might be stored or shared.

### 2.3. Clients Must Send Tokens to the Correct Origin

Before attaching a token to a request, the client needs to know what the target endpoint is and whether that endpoint is permitted to receive the token. Do not send the same bearer token to every host simply because a request was redirected or a URL was taken from external data.

Principles:

1. Use an API origin that is configured or verified through a trusted process.
2. Only send the token to a resource server that matches the token's audience.
3. Do not automatically forward the Authorization header to another host after a redirect.
4. Do not attach the token to URLs supplied by users or arbitrary response content.
5. If an API spans multiple origins, manage an explicit origin and audience allowlist.

## 3. HTTPS/TLS Is Mandatory for Bearer Tokens

A bearer token can be used by any party that possesses it. If a token is transmitted over plain HTTP, anyone able to observe the network path can read and copy the token. RFC 6750 requires the use of TLS to protect bearer tokens in transit.

### 3.1. What Happens if HTTP Is Used?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Intermediate Network
    participant API as Resource Server
    C->>N: HTTP request + Authorization: Bearer token
    Note over N: Can read and copy the token
    N->>API: Forward request
    N-->>N: Store copy of token
    N->>API: Can replay another request
~~~

When plain HTTP is used, the Authorization header is not encrypted at the transport layer. A single untrusted network observation point is enough for the token to be stolen.

With HTTPS, TLS encrypts data in transit and authenticates the server via certificates. Network eavesdroppers cannot read the header if TLS is properly established and verified. However, TLS does not protect against a compromised endpoint or a proxy authorized to decrypt traffic.

### 3.2. Clients Must Verify the Server Certificate

A secure client must:

- Verify the certificate chain up to an accepted trust anchor.
- Check that the URL hostname matches an appropriate Subject Alternative Name on the certificate.
- Check certificate validity period and trust status according to platform policy.
- Use a properly managed trust store; do not disable certificate verification to "fix connection errors."
- Keep the operating system, runtime, and trust store updated to stay current with certificate/CA changes.

Do not ignore certificate warnings, do not accept all certificates, do not use a verification callback that always returns success, and do not downgrade to HTTP when TLS fails. Such practices can cause tokens to be sent to a spoofed server.

### 3.3. TLS Versions and Configuration

In modern deployments, prefer TLS 1.3; TLS 1.2 remains acceptable when configured with secure cipher suites and algorithms. Do not use SSL or deprecated TLS versions. Disable weak protocols and algorithms in accordance with current security policy.

TLS must be configured across every connection leg carrying the token. If a client calls the gateway over HTTPS, but the gateway calls an internal service over HTTP, the token or security context may be exposed on that internal network segment.

### 3.4. HSTS in Web Applications

HTTP Strict Transport Security (HSTS) allows a website to instruct the browser to access the domain only over HTTPS for the duration of the active policy. HSTS helps reduce the risk of browsers being downgraded to HTTP after receiving the policy.

HSTS:

- Is useful for websites and domains controlled by the organization.
- Must be sent over HTTPS; browsers do not trust HSTS received over an insecure HTTP connection.
- Does not replace TLS certificate validation.
- Does not automatically protect mobile apps, backend clients, or all service-to-service connections.
- Does not make a spoofed HTTPS endpoint safe or protect a token already extracted from storage/logs.

## 4. Why Not Transmit Tokens in the URL?

Do not place bearer tokens in the query string or path. The following is an insecure transmission method:

~~~http
GET /v1/profile?access_token=<access-token> HTTP/1.1
Host: api.example.org
~~~

URLs are typically recorded in many more places than the Authorization header:

- Browser history, bookmarks, and history sync.
- Web server, reverse proxy, CDN, load balancer, and WAF logs.
- Analytics, monitoring, request tracing, and crash reports.
- The `Referer` header when the browser navigates to another page, depending on policy.
- Links sent via email, chat, tickets, or copied to the clipboard.
- Caching systems and operational support tools.

HTTPS encrypts the URL in transit, but it does not prevent endpoints from logging the URL or storing it in browser history. Therefore, sending a token in the query string remains risky even when the URL begins with HTTPS.

### 4.1. Fragments Are Not a Place to Store Tokens for API Calls Either

The fragment portion after `#` is typically not sent in HTTP requests to the server, but it can be read by scripts on the page, stored in history, or exposed when a link is shared. Do not use the fragment as a channel to transmit access tokens to a resource server.

In some legacy OAuth flows, fragments were used in the implicit flow. For new applications, apply the Authorization Code Flow with PKCE per best current practice; tokens are handled according to client guidance and not placed in the URL.

### 4.2. Using Headers Instead of Query Strings

| Transmission Method | Assessment | Reason |
| --- | --- | --- |
| Authorization: Bearer in an HTTPS request | Recommended | Standard RFC 6750 method; easy to configure redaction at proxies/logs |
| access_token in query string | Avoid using | Easily appears in history, URL logs, Referer, and observability systems |
| Token in path | Avoid using | Path is routinely logged, used in cache keys, and visible in URLs |
| Token in fragment | Do not use for API calls | Not sent in normal HTTP requests and can still leak on the client side |
| Token in body | Not standard bearer transport for resource requests | Can cause ambiguity, get stored in body logs, and lacks standard middleware compatibility |

RFC 6750 describes alternative transport methods under restricted conditions, but clients should use the Authorization header and resource servers should avoid supporting query tokens. If compatibility with a legacy system is required, strictly scope it, assess the risk, and plan deprecation.

## 5. TLS Boundaries: Gateways, Proxies, and Internal Services

In real-world architectures, TLS may terminate at a CDN, WAF, load balancer, or API gateway. At the TLS termination point, the request is decrypted for processing. Consequently, that component can see the Authorization header.

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / TLS"| E["Edge / WAF / Load balancer"]
    E -->|"Internal HTTPS or mTLS"| G["API Gateway"]
    G -->|"TLS / mTLS"| A["Resource API"]
    A --> D["Database"]
    E --> L["Logs / telemetry"]
    G --> L
    A --> L
~~~

### 5.1. TLS Termination Is Not an Invisible Boundary

When TLS terminates at the edge:

- The edge can read the token and all request headers.
- If the edge forwards the request over HTTP, the token can be exposed on the internal network.
- If the edge logs all headers, the token can leak even though the client-edge connection uses HTTPS.
- If the edge adds user-identification headers, downstream services must know those headers came from a trusted edge and prevent clients from spoofing them.

Countermeasures:

1. Use TLS on every network segment carrying credentials or sensitive data; consider mTLS between workloads.
2. Only allow the gateway to connect to internal services over controlled networks and workload identities.
3. Strip untrusted client-supplied authentication headers before adding internal headers.
4. Do not allow services to trust user/role headers from the Internet unless authenticated by the gateway and transported over a protected channel.
5. Redact Authorization and cookies at every logging layer, including edge, gateway, service, and tracing agents.
6. Restrict access to gateway configuration, secrets, logs, and capture data.

### 5.2. Do Not Forward Tokens to Services Outside the Audience

A gateway receiving an access token intended for the Billing API should not automatically forward that same token to the Payment API or a third-party service. Audience is a recipient boundary; a token not intended for the target service must be rejected.

If a service needs to call another service on behalf of a user, design delegation or OAuth Token Exchange to obtain a token matching the target service's audience and scope. Do not forward the original token simply because the services reside on the same internal network.

### 5.3. Header Forwarding and Trusted Proxies

Headers such as `X-Forwarded-For`, `Forwarded`, or internal identity headers may be used to pass context through proxies. They are not inherently trustworthy just because a header name looks internal.

- Only accept values added by proxies/gateways within the trust chain.
- Edge proxies must strip client-supplied versions if they could cause confusion.
- Services should only trust proxies authenticated via appropriate network/identity configuration.
- Do not use forwarded headers as a substitute for JWT validation.
- Do not forward Authorization to unauthorized hosts or upstreams.

## 6. Redirects Can Leak the Authorization Header

An endpoint may return a redirect response with a `Location` pointing to another URL. Clients must handle redirects carefully because the initial request carries a bearer token.

Example:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/collect
~~~

If a client automatically follows redirects and resends the Authorization header to another origin, the token can leak to an untrusted host. Many HTTP clients have policies that strip Authorization on origin changes, but behavior depends on the library and configuration.

Principles:

- Do not assume every client handles redirects safely.
- Disable automatic forwarding of Authorization across cross-origin redirects unless explicitly required.
- If redirects are needed, only allow configured targets and validate scheme, host, and port per policy.
- Do not follow redirects from HTTPS down to HTTP.
- Do not send tokens to shortened domains, user-entered domains, or untrusted URLs in responses.
- Test 301, 302, 303, 307, and 308 redirects, as method/header behavior can vary by client.

## 7. CORS, CSRF, and the Authorization Header

CORS and CSRF are frequently confused when browsers send bearer tokens.

### 7.1. CORS Controls Whether the Browser Allows JavaScript to Read Responses

Cross-Origin Resource Sharing (CORS) is a mechanism enforced by browsers to control whether JavaScript from one origin is permitted to read responses from another origin. CORS is not a user authentication mechanism and does not protect bearer tokens from XSS within the same origin.

A request containing an Authorization header typically triggers a CORS preflight because it is not a safelisted request header. The browser may send an OPTIONS request first to ask the server whether the corresponding origin, method, and headers are allowed.

Example preflight response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.org
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
~~~

Only allow the specific origins needed. Avoid arbitrarily reflecting the `Origin` value into `Access-Control-Allow-Origin`. Do not use a wildcard for configurations with credentials per browser CORS rules.

### 7.2. The Authorization Header Does Not Automatically Solve All CSRF

If the browser only sends the access token in an Authorization header explicitly attached by JavaScript to the request, browsers generally do not automatically attach this header to cross-site requests the way they do cookies. This reduces some traditional forms of CSRF.

However:

- If an access token is stored in the browser and XSS occurs, malicious code in the same origin can read the token or use it to call the API.
- If the system uses session cookies or cookies containing tokens, the browser sends cookies automatically under cookie rules; CSRF defenses are required.
- Some applications have endpoints accepting multiple credential methods; the entire surface must be evaluated.
- CORS is not an XSS mitigation and does not replace authorization checks on the API.

### 7.3. When Using Cookies

If the architecture uses session cookies or a BFF:

- Set `Secure` so cookies are sent only over HTTPS.
- Set `HttpOnly` so JavaScript cannot directly read the cookie.
- Choose `SameSite` appropriate to the application flow.
- Use a CSRF token or equivalent mitigation when needed.
- Verify `Origin`/`Referer` per policy on state-changing operations.

`HttpOnly` does not prevent XSS from making requests on behalf of the user within a compromised page. `Secure` does not protect a cookie after a legitimate endpoint receives it.

## 8. Keep the Authorization Header Out of Logs

The Authorization header contains a credential. If the raw header is logged, anyone or any system with log read access can copy the token and use it.

### 8.1. Places Requiring Redaction

- CDN, WAF, reverse proxy, and load balancer.
- API gateway and service mesh.
- Web server access logs and application logs.
- Error reports, exception traces, and request dumps.
- Distributed tracing, APM, telemetry, and analytics.
- Debugging tools, support portals, tickets, and test records.

Also redact other fields that may contain credentials such as `Cookie`, `Set-Cookie`, refresh tokens, authorization codes, and client secrets.

### 8.2. Logging Security Events Without Logging Tokens

Instead of logging the raw token, log the necessary metadata:

~~~json
{
  "event": "api.authorization",
  "request_id": "req-8f31",
  "issuer": "https://identity.example.org",
  "subject_ref": "user-42",
  "audience": "https://billing.example.org",
  "scope_decision": "invoice:read",
  "result": "allowed",
  "timestamp": "2026-11-16T10:30:00Z"
}
~~~

This is an illustrative log entry; only log subjects or identifiers when privacy policy permits. Do not log raw tokens, refresh tokens, or secret values. If token correlation is needed during investigations, an HMAC fingerprint with a dedicated, access-controlled log key can be used instead of storing the original token.

### 8.3. Restricting Debugging in Production

- Do not enable HTTP wire logging that could record the Authorization header in production.
- Do not include tokens in exception messages or error responses.
- Do not include screenshots containing real tokens in documentation.
- Do not share unscrubbed request dumps.
- Set log access controls and retention according to data sensitivity.
- When a token has leaked into logs, treat it as a potentially compromised credential and evaluate revocation.

## 9. How Resource Servers Handle Bearer Tokens and Return Errors

Resource servers should distinguish between token authentication errors and authorization errors.

### 9.1. Missing or Invalid Token

If a request lacks credentials or has an invalid token, the API typically returns `401 Unauthorized` and may use `WWW-Authenticate` to describe the scheme:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
Cache-Control: no-store
~~~

Do not echo back the received token, signature, keys, sensitive claims, or internal details that expose verification mechanics.

### 9.2. Valid Token with Insufficient Permissions

If the token is valid but lacks the required scope to perform the operation, the API typically returns `403 Forbidden` and may indicate the required scope per RFC 6750:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice:write"
Cache-Control: no-store
~~~

`401` indicates the request lacks valid required credentials; `403` indicates the credentials were accepted but permissions are insufficient under policy. Avoid disclosing excessive information about resources or accounts to unauthorized callers.

### 9.3. Do Not Accept Tokens Across Multiple Locations

A resource server should have a clear policy on credential transport. If it receives both an Authorization header and a query token, or multiple Authorization headers, the server may not know which value is authoritative.

Recommendations:

- Only accept bearer tokens in the Authorization header.
- Reject requests with multiple conflicting Authorization values.
- Do not fall back to query tokens when the header is malformed or missing.
- Do not concatenate repeated header values to construct a new token.
- Do not include tokens in responses or redirects.

## 10. Different Considerations for Browsers, Mobile, and Backends

### 10.1. Browser SPAs

The browser is an environment that may run third-party scripts and is exposed to XSS. If an SPA holds a bearer token, any malicious code running in the origin may be able to use the token.

- Consider a Backend-for-Frontend (BFF): the browser holds a session cookie, while access/refresh tokens are kept on the backend.
- If the SPA sends tokens directly, keep tokens in memory where appropriate and minimize their lifetime.
- Avoid storing long-lived tokens in `localStorage` if a better alternative exists.
- Apply CSP, output encoding, safe DOM APIs, and control dependencies and third-party scripts.
- Do not send tokens to unauthorized origins.
- Do not place tokens in URLs or browser-side logs.

### 10.2. Native/Mobile Applications

- Use the Authorization Code Flow with PKCE via the system browser/external user-agent per OAuth guidance for native apps.
- Do not embed client secrets or shared token-issuing keys inside the application package.
- Use HTTPS and enforce certificate validation according to the platform.
- Protect stored tokens using the operating system's secure storage where appropriate.
- Do not write tokens to logs, clipboards, configuration files, or unnecessary backups.
- Validate redirects back to the app and do not pass tokens via insecure deep links.

### 10.3. Backends and Service-to-Service

- Store client credentials and tokens in a secret manager or controlled secret store.
- Use TLS for connections to authorization servers and resource servers.
- Consider mTLS or workload identity between services.
- Do not pass a user's token across every service if delegation/token exchange is needed.
- Only send tokens to the correct audience and authorized upstreams.
- Redact headers at proxies, service meshes, logs, and tracing.
- Do not place tokens in long-lived environment variables if better secret management options exist.

## 11. Practical Scenarios

### Scenario A — Sending Tokens via HTTPS Header

The client calls the Billing API using `Authorization: Bearer` over HTTPS. The API verifies the token and audience, then checks the `invoice:read` scope and permissions on the invoice.

**Takeaway:** this is the standard transport model; HTTPS protects the channel, while the resource server must still verify the token and enforce authorization.

### Scenario B — Token Leaked in Query String

An application places the access token in the URL so an intermediate service can read it easily. The URL is saved in browser history, CDN logs, and analytics.

**Takeaway:** do not transmit tokens in URLs even over HTTPS. Use the Authorization header and redaction.

### Scenario C — Gateway Decrypts TLS and Sends Internal HTTP

The client calls the gateway over HTTPS. The gateway terminates TLS but sends the raw Authorization header to a service over HTTP on a shared network.

**Takeaway:** TLS must cover every network leg carrying credentials; use internal HTTPS or mTLS depending on the deployment model.

### Scenario D — Redirect to Another Host

The API returns a 302 to an external host. The HTTP client automatically forwards the Authorization header, and the token is sent to that host.

**Takeaway:** control cross-origin redirects, do not forward tokens to unauthorized origins, and do not downgrade HTTPS to HTTP.

### Scenario E — Token Recorded in APM

An application enables request tracing to diagnose errors. The APM collects all headers, including Authorization, making the trace accessible to many users.

**Takeaway:** redaction must be configured at every observability layer; if a token has been logged, evaluate and revoke the credential.

### Scenario F — Overly Permissive CORS Configuration

An API reflects any `Origin` and allows the Authorization header. An untrusted site can make cross-origin requests under browser-permitted conditions and read responses.

**Takeaway:** allowlist specific origins, restrict methods/headers, and do not treat CORS as authentication or XSS protection; the API must still validate tokens and permissions.

## 12. Bearer Token Implementation Checklist

### Client and Requests

- [ ] Send tokens using `Authorization: Bearer` over HTTPS.
- [ ] Send tokens only to authorized origins and audiences.
- [ ] Do not transmit tokens in query strings, paths, or fragments.
- [ ] Do not automatically forward Authorization across cross-origin redirects.
- [ ] Do not downgrade connections from HTTPS to HTTP.
- [ ] Do not enable debug/trace logging that could record tokens in production.

### TLS and Networking

- [ ] Verify the certificate chain and hostname.
- [ ] Do not disable certificate validation or accept all certificates.
- [ ] Use accepted TLS versions and cryptographic configurations.
- [ ] Protect all network segments from client to edge, gateway, and services.
- [ ] Use mTLS when mutual workload authentication is needed.
- [ ] Manage proxy trust and header forwarding.

### Gateway, API, and Logging

- [ ] Resource server accepts only the designated credential transport method.
- [ ] Reject duplicate or conflicting Authorization headers.
- [ ] Verify signature, issuer, audience, expiration, token type, and claims.
- [ ] Enforce scopes and resource permissions.
- [ ] Do not forward tokens to services outside the audience.
- [ ] Redact Authorization, Cookie, Set-Cookie, and tokens from logs/traces.
- [ ] Return 401 for invalid credentials and 403 for insufficient permissions per policy.

### Browsers and Applications

- [ ] Assess XSS risks and where tokens are stored in the browser.
- [ ] Consider BFF for browser applications.
- [ ] Configure CORS with specific origins, methods, and headers.
- [ ] If using cookies, apply `Secure`, `HttpOnly`, `SameSite`, and appropriate CSRF protection.
- [ ] Native apps use PKCE and the system browser per OAuth guidance.
- [ ] Protect tokens in device secure storage when needed.

## 13. Transport Security Testing

| Scenario | Expected Result |
| --- | --- |
| Client calls HTTP endpoint | Blocked or safely redirected before the token is sent; bearer token is never sent over HTTP |
| Invalid certificate or hostname mismatch | Client rejects the connection |
| HTTPS request to the right API with a valid token | API verifies and processes according to permissions |
| Token placed in query string | API rejects the unsupported transport method; token is not logged |
| Duplicate Authorization header | Request is rejected or handled by a clear policy without ambiguous selection |
| Cross-origin redirect | Token is not forwarded to the new origin |
| HTTPS-to-HTTP redirect | Client does not resend the token |
| Gateway forwards request internally | Network segment carrying the token remains protected |
| Logs/tracing collect requests | Authorization and cookies are redacted |
| Token with wrong audience | Resource server rejects |
| Valid token lacking scope | API denies access per policy |
| CORS from unauthorized origin | Browser is not granted permission to read response; API still verifies requests |
| Token leaked in test logs | Token can be revoked and the scope of stored logs identified |

Testing must cover client, gateway, CDN, service mesh, API, and observability system configurations. Testing only browser-to-API requests is insufficient if the token traverses multiple hops.

## 14. Self-Check

| Question | Answer |
| --- | --- |
| What is the standard way to send an OAuth bearer access token to a resource server? | The `Authorization` request header with the `Bearer` scheme over HTTPS/TLS. |
| Does HTTPS keep a token safe after it reaches the gateway? | No. A gateway terminating TLS can read the token; logs and internal connections still need protection. |
| Should an access token be passed in the query string if the URL uses HTTPS? | No. URLs can still be stored in history, logs, analytics, or `Referer`. |
| Does a JWT signature prevent someone else from replaying a copied bearer token? | No. An intact token can still be reused while it remains accepted. |
| Is CORS a token authentication mechanism? | No. CORS is a browser policy governing cross-origin response reading by JavaScript. |
| Is the Authorization header sent automatically by browsers like cookies? | Not in the way cookies are automatically attached; JavaScript/clients typically must explicitly set the header. |
| Can certificate verification be disabled when encountering TLS errors? | No. Doing so can cause tokens to be sent to a spoofed endpoint. |
| Can a gateway forward the raw token to any internal service? | No. Audience and trust boundaries must be respected; use delegation/token exchange when needed. |
| Should the Authorization header be logged for debugging? | No. Redact tokens and log safe metadata for investigation. |
| When a token is valid but lacks scope, which error does an API typically return? | `403 Forbidden`; `401` is for missing or invalid credentials under authentication requirements. |

## 15. Key Takeaways

- A bearer token is a credential: anyone possessing a valid token can attempt to use it.
- Send tokens via **Authorization: Bearer** over properly verified **HTTPS/TLS**.
- Do not transmit tokens in URLs, query strings, paths, or fragments.
- TLS protects data per connection; endpoints, TLS termination, proxies, logs, and telemetry can still see the token.
- Verify the certificate chain and hostname; do not disable certificate checks to bypass errors.
- Control redirects, header forwarding, and audience; do not forward tokens to unauthorized origins/services.
- CORS is not an authentication mechanism and does not replace XSS protection or authorization.
- Redact Authorization and cookies at every logging/observability layer.
- Resource servers must verify tokens and permissions; a copied bearer token can still be replayed.

### Standards and References

- [RFC 6750 – The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 8446 – The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [RFC 9325 – Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325)
- [RFC 6797 – HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
