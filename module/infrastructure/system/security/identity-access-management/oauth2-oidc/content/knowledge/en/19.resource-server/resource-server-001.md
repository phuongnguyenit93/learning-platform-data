# Receiving an Access Token via the Authorization Header

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, a resource server receives an access token from a client to identify which credential a request carries. With a Bearer access token, the standard common approach is to send the token in an HTTP request header:

~~~http
Authorization: Bearer ACCESS_TOKEN_VALUE
~~~

Under the Bearer model, whoever possesses a valid token can use it within the scope that the token permits. Therefore, the token must be protected as an authentication secret: transmit it only over HTTPS, do not put it in URLs, do not write it to logs, and do not forward it to untrusted hosts.

Receiving the token is only the transport and credential extraction step. The resource server still has to verify the token and check the audience, expiration, scope, and resource policy before processing the request. Having an Authorization header does not mean the request is authenticated or authorized for access.

OAuth 2.0 is an authorization framework; OpenID Connect adds user identity authentication. An access token is sent to a resource server to access an API; an ID token is intended for an OIDC client to verify a login event. This lesson applies to APIs, web backends, SPAs, mobile apps, CLIs, and service-to-service communication in general, independent of Java or Spring Security.

## 1. Role of the Authorization Header

The HTTP Authorization header carries the request's authentication information. The header has a structure consisting of an authentication scheme and the corresponding credential:

~~~http
Authorization: Bearer ACCESS_TOKEN_VALUE
~~~

In this example:

- Authorization is the header name.
- Bearer is the authentication scheme.
- ACCESS_TOKEN_VALUE is the access token issued by the authorization server.

The resource server receives the header on every request that requires protection. It extracts the token, verifies the token according to the issuer configuration, and decides whether to allow the operation.

The Authorization header belongs to each individual HTTP request. It does not create an automatic login session and does not make all subsequent requests authenticated. The client must send the credential on requests that access a protected resource; the resource server must evaluate each request according to policy.

HTTP header names are case-insensitive, but the token value must be preserved verbatim. Do not automatically convert the token to lowercase, truncate characters, or normalize the token content.

## 2. What Does Bearer Token Mean?

A Bearer token is a credential whose right of use is tied to possessing the token. The resource server does not necessarily require the client to sign each request with a private key. If an attacker obtains a Bearer token, they can replay it while it remains valid and within the granted permissions.

This characteristic makes Bearer tokens easy to integrate, but they require strict protection:

- Send only over TLS/HTTPS.
- Send only to the resource server matching the intended audience.
- Limit scope and lifetime.
- Do not store or display the token in unnecessary places.
- Do not include the token in URLs, browser history, or referrers.
- Have a process for revoking and handling exposed tokens.
- Use sender-constrained tokens when the risk level requires it and the system supports it.

A JWT-formatted access token can still be a Bearer token. Whether the token is a JWT or opaque does not change the principles for protecting the credential when sent via the Authorization header.

## 3. How Does a Client Send the Token in a Request?

Example API call request:

~~~http
GET /v1/orders/482 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

Example using curl:

~~~bash
curl https://api.example.com/v1/orders/482 \
  -H "Authorization: Bearer ACCESS_TOKEN_VALUE"
~~~

Example using Fetch API in the browser:

~~~javascript
const response = await fetch("https://api.example.com/v1/orders/482", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  }
});
~~~

The client must only send the token to origins/APIs configured as trusted. Do not automatically attach the same Authorization header to every request or every user-supplied URL. A redirect to another host can expose the credential if the client or HTTP library forwards headers unsafely.

Do not place the token in a query string, such as access_token=ACCESS_TOKEN_VALUE. URLs often appear in browser history, reverse-proxy access logs, analytics, monitoring, crash reports, and the Referer header. The Authorization header reduces many common leakage paths, though the header itself can still be logged if the system is misconfigured.

## 4. Resource Server Extracting the Authorization Header

The resource server needs a uniform rule for receiving Bearer credentials:

1. Read the Authorization header from the HTTP request.
2. Check whether the header uses a supported scheme.
3. Extract exactly one token value according to Bearer syntax.
4. Reject malformed headers, multiple ambiguous credentials, or an empty token.
5. Pass the token to the verification step.
6. Proceed with API processing only after verification and authorization succeed.

Do not create multiple token acceptance paths such as Authorization header, query parameter, cookie, and request body and then pick whichever value is present. Multiple credential sources can create ambiguous behavior, causing proxies and the application to interpret requests differently or allowing an attacker to exploit a lower-precedence source.

If the system must support another mechanism for legacy clients, clearly define the endpoints, precedence order, and rejection rules when a request sends multiple credentials simultaneously. For standard Bearer APIs, require a single Authorization header.

## 5. Handling Missing, Wrong-Scheme, or Malformed Headers

The resource server needs to distinguish between these cases:

| Situation | Appropriate Handling |
|---|---|
| Missing Authorization header on an endpoint requiring authentication | Deny access and send a Bearer challenge |
| Unsupported scheme | Do not interpret that credential as a Bearer token |
| Header contains only the word Bearer with no token | Reject the request as an invalid credential |
| Token contains whitespace or syntactically invalid characters | Reject; do not attempt to fix the token |
| Multiple Authorization headers or multiple tokens present | Reject the ambiguous request |
| Header exceeds size limit | Reject according to the configured HTTP/server limits |
| Token sent via query or body when the endpoint only supports the header | Reject the out-of-contract credential source |

The authentication scheme in HTTP is case-insensitive. Even so, the resource server should use a standard HTTP parser rather than overly permissive string logic or accepting approximate formats. The token value must be passed intact to the verifier.

Do not concatenate two Authorization headers into a single token. Some proxies or servers may fold duplicate headers; configure the gateway and application consistently to detect or reject this case before processing.

## 6. Receiving the Header Does Not Mean the Token Is Valid

Receiving a string after the word Bearer only proves that the request carried a credential with a plausible shape. The resource server cannot trust the token until the verification step completes.

Questions that must be answered:

- Which trusted issuer issued the token?
- Was the token issued for this resource server or a different API?
- Is the token still within its validity period?
- Is the token signature or token status valid?
- Does the token have the required scope for the endpoint?
- Is the client or subject permitted to access the specific object?
- Has the token been revoked, or is it bound to another proof of possession?

Parsing a JWT or reading its payload does not verify the signature. With an opaque token, validity cannot be inferred merely by inspecting the string. The proper verification mechanism published by the issuer must be executed.

## 7. Distinguishing Access Tokens and ID Tokens

The resource server receives an access token. An ID token is an authentication message intended for the OIDC client, not a default credential for calling APIs.

| Token | Purpose | Where Used |
|---|---|---|
| Access token | Grants permission to access a protected resource | Resource server/API |
| ID token | Provides authentication claims to an OIDC client | Client handling login |
| Refresh token | Requests a new access token at the token endpoint | Client sends to the authorization server |

Do not accept an ID token in the Authorization header merely because it is a JWT with a valid signature. The audience of an ID token is typically the application's client_id, not the API. The resource server needs an access token issued for its own audience/resource that conforms to the agreed token profile.

Similarly, do not send a refresh token to an API. A refresh token must only be sent to the token endpoint according to the corresponding grant and client policy.

## 8. Protecting Transport with HTTPS

A Bearer token can be used by anyone who obtains it. If a request travels over unencrypted HTTP, an observer on the network path can read and copy the Authorization header.

Protection requirements:

- Serve APIs exclusively over HTTPS.
- Do not allow downgrades from HTTPS to HTTP for requests carrying credentials.
- Use modern TLS and verify server certificates.
- Configure reverse proxies/load balancers to maintain TLS at the proper trust boundaries.
- Do not forward the Authorization header to backends or hosts outside the allowlist.
- Protect internal connections between the gateway and resource server according to the threat model; internal networks are not inherently trusted.
- Use HSTS for web origins where appropriate to reduce the risk of accidental HTTP access.

Do not put Bearer tokens in URLs to "avoid header errors." If a client or proxy does not support the Authorization header, fix the configuration or use an explicitly designed communication mechanism instead of moving the token to a leak-prone location.

## 9. Preventing Tokens from Appearing in Logs, Traces, and Telemetry

The Authorization header is sensitive data. Many components can automatically log request headers:

- Web servers and reverse proxies.
- API gateways and load balancers.
- APM agents, distributed tracing, and error trackers.
- HTTP client debug logs.
- WAFs, service meshes, and monitoring systems.
- Terminal session recorders or on-device crash reports.

Configure redaction for the Authorization header across every layer. Do not mask tokens only in application logs while overlooking gateway access logs.

Non-sensitive metadata may be logged for investigation, such as request ID, endpoint, status code, issuer alias, a protected client reference, and a high-level rejection reason. Do not log raw tokens, long token prefixes, refresh tokens, or full JWT payloads if they contain sensitive claims.

If an event needs to be correlated with a specific token, use an internal identifier or a fingerprint generated via an appropriate protective mechanism rather than using the token itself as a correlation ID.

## 10. Reverse Proxies and API Gateways Must Maintain Trust Boundaries

In common architectures, requests pass through a CDN, WAF, load balancer, and API gateway before reaching the resource server. Each layer may read, strip, or forward the Authorization header.

Principles:

- Only a trusted gateway may forward the Authorization header to backends.
- Strip spoofed authentication headers self-declared by the client if the gateway uses separate internal headers.
- Do not trust X-Authenticated-User, X-User-ID, or X-Client-ID from the Internet unless the gateway has authenticated the request, stripped client-sent values, and overwritten them itself.
- Do not forward the token to arbitrary upstreams or client-controlled redirect URLs.
- Restrict routes and audiences; a token meant for API A must not be sent to API B simply because both sit behind the same gateway.
- Protect the gateway-to-backend connection and clearly define which component is responsible for token verification.
- Avoid verifying at the gateway and then letting the backend trust any identity header without a protective boundary.

If the gateway verifies the token and passes an internal identity context, the backend must trust that context only when the request is guaranteed to come from the trusted gateway over a secure channel. The backend must not accept the same internal headers directly from external clients.

## 11. Verifying a JWT Access Token After Receiving the Header

If the access token is a JWT, the resource server typically checks:

1. Signature using a trusted public key of the issuer, retrieved from configured metadata/JWKS.
2. Issuer claim matching the trusted issuer exactly.
3. Audience containing the API/resource server identifier.
4. exp is not expired, and nbf/iat are handled according to the profile.
5. Signing algorithm is in the configured allow-list; do not trust the algorithm self-selected by the token.
6. Scope/authorization claims have a structure matching the contract.
7. Token type or profile matches an access token if specified by the issuer.
8. Revocation status or security events are checked if required by the architecture.

The resource server needs to support issuer key rotation by fetching metadata/JWKS from the trusted endpoint, caching reasonably, and handling unrecognized key IDs according to policy. Do not fetch keys from a URL supplied by the token itself.

A JWT with a valid signature can still be rejected if it has the wrong audience, is expired, has the wrong issuer, or lacks sufficient scope. Signature verification is only part of token validation.

## 12. Verifying an Opaque Access Token via Introspection

An opaque access token does not contain directly readable claims. The resource server can call the authorization server's introspection endpoint using the resource server's credentials according to the supported configuration.

The introspection response can indicate whether the token is active, along with subject/client, scope, audience, expiry, and other attributes per the profile. The resource server needs to verify that the response comes from the trusted endpoint and apply the proper policy.

Introspection results may be cached briefly to reduce load. However, the longer the cache, the slower revocation status changes take effect. Choose a TTL based on API sensitivity and operational requirements.

Do not send an opaque token to an arbitrary introspection service. Call only the trusted authorization server's endpoint over HTTPS; protect the credentials used for introspection and redact tokens from logs.

## 13. Checking Scopes and Resource Permissions After Token Verification

A valid token does not guarantee sufficient permissions for the endpoint. After verifying the token, the resource server must check the scope and policy for the action.

Example:

~~~text
GET /v1/orders/482
Required scope: orders.read

POST /v1/orders/482/cancel
Required scope: orders.cancel
~~~

If the token only has orders.read, the resource server can allow reading the order but reject canceling it. Beyond scope, the API still needs to check object-level permissions: whether the order belongs to the caller's tenant, whether the workload is allowed to access this record, and whether the user has a relationship with the resource.

Scopes usually represent permission groups and do not replace per-record authorization policies. Do not use a single broad scope like admin for every endpoint when finer-grained permissions can be separated.

## 14. Error Responses and WWW-Authenticate

The resource server needs to respond consistently when Bearer credentials are missing or invalid. HTTP authentication challenges use WWW-Authenticate to tell the client which scheme is supported and can provide error codes per RFC 6750.

Example when credentials are missing:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Example when the token is invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Example when the token is valid but lacks scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.cancel"
~~~

Common meanings:

| Case | Common HTTP Status | Meaning |
|---|---:|---|
| Missing credentials on an endpoint requiring authentication | 401 | Client needs to send a valid credential |
| invalid_token | 401 | Token is expired, malformed, revoked, or cannot be verified |
| insufficient_scope | 403 | Token is valid but lacks sufficient permissions |
| invalid_request | 400 | Request uses malformed Bearer credential syntax or multiple invalid methods |

Do not return stack traces, token signatures, key details, or sensitive claims in the error body. Internal diagnostic information should be logged via a request ID and redacted logs.

## 15. CORS and the Authorization Header in Browsers

When an SPA calls an API on a different origin, the Authorization header typically causes the browser to send a CORS preflight request because it is not a safelisted header allowed unconditionally in cross-origin requests.

The API needs intentional CORS configuration:

- Allow only trusted origins.
- Allow the Authorization header in Access-Control-Allow-Headers.
- Allow only required HTTP methods.
- Return preflight responses matching the requested origin/method/headers.
- Do not reflect arbitrary Origin headers.
- Do not use wildcard origins with credentialed cookie requests.
- Do not confuse CORS with authentication or authorization.

CORS only controls whether the browser allows JavaScript to read responses in certain cross-origin contexts. It does not replace token validation. Non-browser requests can still call the API; the resource server must authenticate and authorize independently.

If using a BFF and session cookies instead of Bearer tokens directly from the SPA, configure CSRF protection for cookie-based requests. Moving to a BFF changes where the token is held; it does not eliminate the responsibility to protect the API.

## 16. Clients Sending the Authorization Header Safely Across Platforms

### Web backend

The backend holds the access token in appropriate server-side storage and adds the Authorization header when calling the resource server. Do not expose the token to HTML, URLs, or JavaScript unless necessary. If the backend receives a token from the browser to proxy an API call, verify the audience and scope and avoid becoming a confused deputy.

### SPA

An SPA can send an Authorization header using an access token obtained via Authorization Code + PKCE. Tokens can be stolen if JavaScript suffers from XSS or malicious dependencies. Consider a BFF to keep tokens on the server; if the SPA holds the token, minimize storage lifetime, avoid localStorage when unacceptable under the threat model, and enforce strict XSS defenses.

### Mobile

Mobile apps send the header via the platform's HTTP client and call only configured origins. Tokens must be kept in memory or appropriate secure storage; do not write them to crash logs, the clipboard, or URLs. When a device is lost, there must be a capability to revoke grants/tokens server-side.

### CLI and service-to-service

A CLI should obtain tokens via an appropriate flow such as Device Authorization Grant or a workload identity mechanism; avoid asking users to paste tokens onto the command line if safer options exist. Service-to-service calls can use Client Credentials and cache tokens per client/audience/scope. Each request sends the Authorization header to the target API; do not share tokens between unrelated services.

## 17. Token Forwarding and the Confused Deputy Risk

A backend may receive a request from client A and then call API B. If the backend automatically forwards every Authorization header without checking the audience, it can send a token to an API for which the token was never intended.

This risk can lead to:

- Token exposure to unrelated upstreams or hosts.
- One API accepting a token issued for another API.
- The backend inadvertently using its own privileges on behalf of a user without proper delegated context.
- Caller-spoofed headers entering internal trust boundaries.
- Token replay across environments or tenants.

Forward a token only when the architecture and audience permit it. If API B needs its own token, the backend may need token exchange or to acquire a new token via a mechanism supported by the authorization server. Do not alter audience or scope by modifying a JWT payload at the gateway.

## 18. Bearer Headers and Sender-Constrained Tokens

With a Bearer token, having the token is sufficient to present it. Some architectures use sender-constrained tokens to require additional proof of possession of a key or certificate.

- **mTLS-bound access token:** the client sends the access token in the Authorization header while simultaneously proving possession of the corresponding certificate on the TLS connection. The resource server checks the binding per the profile.
- **DPoP-bound access token:** the client uses the DPoP scheme in the Authorization header and sends a DPoP proof in a separate header. The resource server verifies the proof, method, URI, timestamp, nonce if present, and token binding per the DPoP profile.

Do not send a DPoP-bound token as a Bearer token and skip the proof. Do not assume that using mTLS at the token endpoint automatically creates certificate-bound tokens; the authorization server must issue a bound token and the resource server must enforce that binding.

Sender constraints reduce the replayability of stolen tokens, but they do not replace HTTPS, token validation, scope checks, log redaction, and device protection.

## 19. Caching, Retries, and Expired Token Handling

A client can cache access tokens keyed strictly by client, audience/resource, and scope set. When sending a request, the client checks that the token has enough remaining lifetime for the API call. Do not reuse a token with a different audience simply because it has not expired.

If the API returns 401 invalid_token, the client can obtain a new token via the appropriate grant and retry once if the operation can be retried safely. Do not loop infinitely or retry every 401, as the error may be due to a wrong audience, invalid signature, or revoked token.

For state-mutating requests, consider idempotency before retrying. The resource server should not process a request twice simply because the client missed the first response.

Cache-Control on protected responses must align with data sensitivity and the caching model. Do not let shared caches mistakenly serve responses containing personal or per-tenant data to another caller.

## 20. Common Mistakes and Attacks

| Mistake/Attack | Consequence | Control |
|---|---|---|
| Sending token over HTTP | Token interception | Mandate HTTPS and TLS protection |
| Putting token in URL | Leakage via history, logs, referrer | Use Authorization header only per contract |
| Logging full Authorization header | Credential exposure in observability systems | Redact header across all layers |
| Accepting multiple ambiguous headers | Proxy and app interpret differently | Reject duplicate/malformed credentials |
| Trusting client-sent identity headers | Principal spoofing | Trust only gateway-authenticated and overwritten context |
| Forwarding token to another host | Credential leak | Upstream allowlist and audience verification |
| Accepting ID token as access token | Confused purpose and audience | Require an access token intended for the API |
| Parsing JWT without verification | Accepting forged tokens | Verify signature, issuer, audience, and expiration |
| Skipping scope/object policy checks | Unauthorized access | Endpoint- and resource-level authorization |
| Overly permissive CORS configuration | Expanded browser attack surface | Allowlist origins/headers/methods |

## 21. End-to-End Example: Orders API Receiving a Bearer Token

A web application calls the orders API to read order 482. The client obtains an access token from the authorization server via the configured login flow and sends:

~~~http
GET /v1/orders/482 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

The API gateway receives the request over HTTPS, redacts Authorization from access logs, and forwards the request only to the configured orders-api. The resource server extracts exactly one Bearer token, verifies signature/issuer/audience/exp against the trusted issuer, and then checks the orders.read scope.

After the scope is valid, the API proceeds to verify that order 482 belongs to a tenant the principal is permitted to access. If the token is valid but lacks orders.read, the server returns 403. If the token is expired or has the wrong audience, the server returns 401 with an appropriate Bearer challenge. Do not return token contents or sensitive claims in errors.

If the API gateway must call another API, it does not blindly forward the current token if the audience does not match. It uses a mechanism to obtain a token for the target API according to policy, or rejects the request if no appropriate delegated authorization exists.

## 22. Checklist for Receiving Access Tokens via the Authorization Header

Before taking a resource server to production, verify:

- [ ] The API accepts Bearer access tokens via the Authorization header under a single consistent rule.
- [ ] The parser handles the scheme case-insensitively while preserving the token value verbatim.
- [ ] Missing-token, malformed, duplicate, or ambiguous multi-credential headers are rejected.
- [ ] Tokens are not accepted via URL/query string; there is no implicit fallback across header, cookie, and body.
- [ ] HTTPS is enforced for client-to-gateway traffic and any trust boundaries requiring protection.
- [ ] The Authorization header is redacted from proxy, gateway, and app logs, traces, and telemetry.
- [ ] The gateway forwards the header only to allowed upstreams.
- [ ] The backend does not trust identity headers sent by the client.
- [ ] Access tokens, ID tokens, and refresh tokens are distinguished.
- [ ] JWTs are verified or opaque tokens are introspected against a trusted issuer.
- [ ] Audience, expiry, issuer, scope, and per-resource authorization are checked.
- [ ] Appropriate 401/403 and WWW-Authenticate responses are returned without disclosing sensitive data.
- [ ] CORS allows only required origins, methods, and the Authorization header.
- [ ] Clients do not send tokens to arbitrary hosts or forward them across unsafe redirects.
- [ ] Expired tokens, bounded retries, idempotency, and revocation are handled.
- [ ] If DPoP/mTLS sender constraints are used, the resource server enforces proofs/bindings completely.
- [ ] Tests cover wrong-audience tokens, expired tokens, missing scopes, duplicate headers, oversized headers, log redaction, and proxy forwarding.

## 23. Key Takeaways

- Bearer access tokens are normally sent via the Authorization header with the Bearer scheme.
- A token is a credential: anyone holding it can use it within its allowed scope unless sender constraints apply.
- Receiving and extracting the header is not token verification; the resource server must still check issuer, signature/status, audience, lifetime, and permissions.
- Access tokens are for APIs; ID tokens are for OIDC clients; refresh tokens are for the token endpoint.
- Never place tokens in URLs, query strings, logs, traces, analytics, or error reports.
- HTTPS, redaction, proxy trust boundaries, and audience checks help contain token leakage.
- Scopes do not replace per-object and per-tenant authorization checks.
- 401 is typically for missing/invalid credentials; 403 is for valid tokens with insufficient permissions.
- CORS is not an authentication mechanism; APIs must still validate tokens independently.
- DPoP and mTLS can bind tokens to proof of possession; enforce the proper profile rather than treating them as ordinary Bearer tokens.

When receiving an access token, maintain a clear path from client through HTTPS and gateway to resource server: the header is extracted consistently, credentials are neither logged nor forwarded to the wrong host, tokens are verified against issuer/audience, and permissions are checked on specific resources. The Authorization header is the credential transport; the trust decision remains with the resource server.
