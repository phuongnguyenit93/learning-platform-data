# Header credential

> **Chapter:** API Authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Transmitting credentials in HTTP request headers per standards, protecting secrets in transit and at proxies, distinguishing tokens from API keys, and preventing header spoofing and interpretation mismatches across components.

## 1. What is a header credential?

A **header credential** is authentication material sent by a client in an HTTP request header so a server or gateway can verify access. The credential may be an access token in the `Authorization` header, an API key in a designated header, Basic authentication credentials, or a request signature following an agreed protocol.

For example, an application calls an orders API with an access token:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

The server reads `Authorization`, verifies the token by issuer, signature or introspection, audience, lifetime, and permissions. If the token is valid, the server proceeds to check whether the principal is allowed to view those specific orders.

A header is merely a transport location in HTTP. Putting a string into a header does not make it a trustworthy credential. The server must know which schemes are supported, who issued the credential, which principal it represents, and what the request is authorized to do.

### Learning outcomes

After this lesson, learners will be able to:

- Explain the role of HTTP `Authorization` and common credential types.
- Distinguish Bearer tokens, API keys, Basic authentication, request signatures, and mTLS.
- Choose appropriate headers according to protocol and threat model.
- Verify tokens and permissions rather than merely checking whether a header exists.
- Protect credentials from logs, proxies, browsers, caches, and misconfiguration.
- Recognize header spoofing, duplicate headers, parser disagreement, and request smuggling.
- Design rotation, revocation, testing, and safe observability for API authentication.

## 2. A header does not equal authentication

An HTTP request carries many headers describing content, context, and processing instructions. Some headers carry sensitive data, but not every header authenticates the sender.

| Header | Purpose | Is it a credential? |
|---|---|---|
| Authorization | Carries credentials under an authentication scheme | Yes, depending on scheme and server verification |
| Proxy-Authorization | Authenticates to a proxy | Yes, for the proxy hop |
| Cookie | Sends cookies, which may contain a session identifier | Can carry a bearer session credential |
| X-API-Key or documented API key header | Carries an API key per API contract | Yes, if verified by the server |
| Content-Type | Describes the body format | No |
| Accept | Describes response formats the client accepts | No |
| User-Agent | Client-supplied client description | No |
| Origin | States the request origin in certain contexts | Not proof of identity |
| Forwarded / X-Forwarded-For | Proxy metadata about routing or client IP | Does not authenticate the client |
| X-Authenticated-User | Internal identity context created by a proxy | Trustworthy only with clear boundaries and source authentication |

Servers must never infer identity from `User-Agent`, `Origin`, `Referer`, or `X-Forwarded-For`. These values can be set by the client or modified in transit.

### Authentication and authorization are two steps

Authentication answers: is the credential valid and which principal does it represent?

Authorization answers: is that principal permitted to perform the action on the specific resource?

A valid API key may identify an integrating application without proving who the end user is. A valid access token may identify a subject and scopes, yet the API must still verify access to the specific record or tenant.

## 3. The Authorization header and authentication schemes

HTTP uses the `Authorization` header to carry credentials under a scheme. General syntax:

~~~http
Authorization: <scheme> <credentials>
~~~

The scheme specifies how the credentials are interpreted. Servers should accept only configured schemes and process them according to the corresponding specification.

### Bearer

A bearer token allows whoever possesses the token to use it. In OAuth 2.0, the common format is:

~~~http
Authorization: Bearer <ACCESS_TOKEN>
~~~

Strengths:

- Widely supported across the HTTP/OAuth ecosystem.
- Can be scoped by issuer, audience, scope, and lifetime.
- Well suited for API access tokens and short-lived tokens.

Risks:

- Anyone who obtains a bearer token can use it within its scope and lifetime.
- Tokens can leak via logs, traces, crash dumps, browser extensions, or proxies.
- If a token has a broad audience/scope, a single leak can impact many APIs.

Mitigations:

- Transmit only over HTTPS.
- Never place tokens in URLs, query strings, or filenames.
- Use minimal audience and scope.
- Set appropriate lifetimes and support revocation/introspection when needed.
- Never log raw token values or emit them in telemetry.
- Where replay risk is high, consider sender-constrained tokens such as mTLS-bound access tokens or DPoP under supported profiles.

### Basic

Basic authentication sends Base64-encoded username and password:

~~~http
Authorization: Basic <BASE64_USER_COLON_PASSWORD>
~~~

Base64 is encoding, not encryption. Anyone able to read the request can recover the username and password. Basic must be used only over TLS and only when clear compatibility reasons require it; never send passwords over plain HTTP.

For modern APIs, token mechanisms or stronger authentication methods should generally be preferred over sending passwords on every request.

### Custom authentication schemes

An API may define a custom scheme, but it must precisely document the format, verification rules, error handling, lifetime, rotation, and proxy compatibility. Do not invent an ad-hoc scheme if OAuth, standard HTTP authentication, or an established request-signing standard already meets the need.

## 4. API keys in headers

An API key is a credential commonly used to identify an application, integration, or API consumer. An API key may be passed in a dedicated header per the API contract:

~~~http
GET /v1/reports HTTP/1.1
Host: api.example.test
X-API-Key: <API_KEY>
Accept: application/json
~~~

Header names vary across APIs. What matters is that client and server agree on a single canonical location rather than allowing multiple credential sources that create ambiguity.

### What does an API key usually prove?

An API key usually proves the request holds a secret issued to an application or integration. It does not inherently authenticate a human user. If multiple people share one key, the server can only attribute requests to that key or integration, not determine which specific person triggered an action.

### API key vs. access token

| Characteristic | API key | OAuth access token |
|---|---|---|
| Typical principal represented | Application/integration | User, client, or workload per grant |
| Permissions | Usually bound to server-side key/config | Expresses scopes/claims or permissions via introspection |
| Lifetime | May be long-lived or non-expiring depending on design | Typically has a defined lifetime |
| Audience | Can be restricted via API configuration | Explicitly bound via `aud`/resource |
| Revocation | Typically via a key registry | Via expiry, revocation, introspection, or grant management |
| User delegation | Not inherently provided | Can carry delegated user context |

Do not choose an API key simply because it seems easy to implement. If you need to act on behalf of users, enforce resource-level scopes, or handle delegation, a proper access token is generally much clearer.

### API keys should not be browser-side secrets

If you embed a secret API key in JavaScript, a mobile bundle, or a desktop app distributed to users, attackers can extract the key. CORS does not hide API keys and does not turn a public client into a confidential environment.

For browser/mobile public clients, use a backend-for-frontend or an appropriate OAuth flow, public-client security, and tokens with restricted scopes/audiences. If an API key is merely a low-quota public identifier, design and document clearly that it is not an authentication secret.

## 5. Proxy-Authorization and HTTP hops

`Authorization` and `Proxy-Authorization` serve different purposes:

- `Authorization` sends credentials to the origin server or API.
- `Proxy-Authorization` sends credentials to authenticate to a proxy.

`Proxy-Authorization` belongs to a proxy hop and must not be forwarded as an origin server credential. The proxy can strip this header after authenticating the client to itself.

### Proxy boundary

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant P as Forward Proxy
    participant G as API Gateway
    participant A as API Service
    C->>P: Request + Proxy-Authorization
    P->>P: Authenticate client to proxy
    P->>G: Request over TLS, strip proxy credential
    G->>G: Verify API Authorization
    G->>A: Request + verified context
    A->>A: Resource authorization
~~~

Do not let proxies log sensitive headers in full. Do not assume TLS from client to proxy protects the proxy-to-gateway leg; each TLS hop and trust boundary must be explicitly defined.

## 6. HMAC request signing

Some APIs use request signatures instead of, or in addition to, bearer API keys. Client and server share a secret or use asymmetric keys to verify the signature. The signature binds request elements such as method, path, timestamp, nonce, and body digest.

### Purpose

- Detect tampering with the request after signing.
- Bind proof to the request content and context.
- Limit replay when timestamps/nonces are tracked by the server.
- Verify the caller possesses a registered key.

### Elements typically bound

- HTTP method.
- Canonical request target/path and query under normalized rules.
- Host or authority if required by the profile.
- An explicit set of signed headers.
- Body digest.
- Timestamp with bounded age.
- One-time nonce or request identifier.
- Key ID to select the corresponding public key or secret.

### Illustrative header example

~~~http
POST /v1/transfers HTTP/1.1
Host: api.example.test
X-Key-Id: client-42
X-Request-Date: 2026-11-22T06:00:00Z
X-Request-Nonce: <RANDOM_NONCE>
X-Content-Digest: <BODY_DIGEST>
Authorization: Signature <REQUEST_SIGNATURE>
Content-Type: application/json
~~~

This is only a structural illustration, not a complete signature standard. Production implementations should use a standardized profile or agreed protocol specification; never sign an ad-hoc string assuming every proxy and server will produce the same canonical representation.

### Canonicalization is the hard part

Two components may interpret the following differently:

- Header ordering or casing.
- Duplicate headers and comma folding in values.
- Percent-encoding of path/query.
- Slashes, dot segments, and path normalization.
- Whitespace and line endings.
- Whether the body is decompressed or in wire form.
- Host/authority behind proxies.

If the client signs one representation and the server verifies another, valid requests may fail. Worse, if the gateway and backend canonicalize differently, attackers can exploit parser differentials.

### Replay protection

A valid signature does not inherently prevent replay. A signed request can be re-sent unless the server checks freshness and uniqueness.

- Timestamps must fall within the allowed window.
- Nonces/request IDs must be recorded for an appropriate retention window.
- Sensitive requests require an idempotency key or transaction identifier.
- The server must handle race conditions when identical nonces arrive concurrently.
- Clocks between parties must stay synchronized within bounds.

Do not design custom cryptographic algorithms or string concatenation schemes when suitable standards exist. Secret/key management, rotation, and compromise response are just as critical as computing the signature.

## 7. mTLS and connection-layer credentials

Mutual TLS (mTLS) authenticates both server and client during the TLS handshake using certificates. Client identity is derived from the certificate and the server's trust policy.

mTLS differs from the `Authorization` header:

- The client certificate is presented at the TLS layer before the HTTP request is processed.
- The `Authorization` header belongs to the HTTP request.
- mTLS can authenticate workloads/services or certificate-issued clients.
- Access tokens may still be needed to represent users, scopes, or delegation.

An internal API may use mTLS to authenticate service identity and an access token to convey user context. The two layers complement each other.

### TLS termination at the gateway

If TLS terminates at the gateway, the backend does not directly see the original TLS client certificate unless the gateway forwards verified information over a trusted, protected channel. The backend must never trust headers containing certificate subjects if Internet clients can send those headers directly.

The design requires:

- Only the gateway is permitted to connect to the backend via network policy/mTLS.
- The gateway strips client-sent certificate identity headers.
- The gateway verifies the certificate chain, validity, EKU, and identity mapping.
- The backend trusts only context emitted by the gateway under an agreed mechanism.
- Certificate rotation and revocation exist at both gateway and backend.

## 8. Credential verification at the API server

Verification workflows must separate format parsing from validity checks and authorization.

### For Bearer access tokens

1. Read the proper `Authorization` scheme; reject unsupported schemes.
2. Verify the signature against allowed issuers, keys, and algorithms, or call introspection for opaque tokens.
3. Check issuer and audience.
4. Check expiration and time-based claims used by the profile.
5. Check scopes/permissions and client/actor context if present.
6. Resolve the principal by stable issuer and subject.
7. Check authorization on the specific resource, tenant, and action.
8. Record minimal audit data without logging the token.

Do not merely decode a JWT and trust its contents. Decoding is not verification. Never accept arbitrary algorithms declared by the token; allowed algorithms must come from trusted configuration.

### For API keys

1. Check the exact header name and enforce a single value per contract.
2. Look up the key ID or verifier in the registry.
3. Compare secrets safely, avoiding timing leaks when verifying directly.
4. Check active status, expiry, and revocation.
5. Identify owner, application, and scope.
6. Enforce quotas, rate limits, and resource authorization.
7. Log a suitably masked or one-way hashed key ID, never the raw key.

If a key is a long random value, the server can store a verifier/HMAC instead of the raw secret. Protect the pepper/HMAC key in a secret manager and maintain a rotation plan.

### Returning meaningful errors

| Scenario | Typical response |
|---|---|
| Missing or invalid credential | 401 Unauthorized, with appropriate challenge when needed |
| Valid credential but insufficient permissions | 403 Forbidden |
| Malformed syntax/missing required contract header | 400 Bad Request or profile-specific validation error |
| Request limit exceeded | 429 Too Many Requests |

Do not return details that help attackers tell which key IDs exist, which claim failed, or which principal holds privileges. Internal logs can retain safer reason codes for operations.

## 9. Header spoofing and trust boundaries

Headers are sender-controlled input. A client can inject headers such as:

~~~http
X-Authenticated-User: admin
X-User-Role: superuser
X-Tenant-ID: tenant-other
X-Forwarded-For: 10.0.0.5
~~~

If the gateway forwards these headers untouched to the backend and the backend trusts them, an attacker can spoof identities, roles, tenants, or source IP addresses.

### Handling rules

1. At the edge, strip client-supplied identity/trust headers.
2. Generate internal headers only after authenticating the request.
3. Block direct Internet access to the backend if the backend trusts only the gateway.
4. Authenticate the gateway using mTLS, network policy, or workload identity.
5. Backend verifies tokens/assertions or context provenance per contract.
6. Never treat `X-Forwarded-For` as a credential or proof of user identity.
7. Explicitly define which proxies are permitted to append `Forwarded`/`X-Forwarded-*`.

### Header forwarding must use an allowlist

Do not forward all headers indiscriminately. Forward only headers needed downstream, removing hop-specific credentials and untrusted headers. Document which headers originate from the client, gateway, or services.

## 10. Duplicate headers and parser disagreement

HTTP may allow certain headers to appear multiple times or fold values under specific rules. For credential headers, multiple values can produce differing interpretations across CDNs, load balancers, proxies, frameworks, and applications.

Example:

~~~http
Authorization: Bearer <TOKEN_A>
Authorization: Bearer <TOKEN_B>
~~~

One component may pick the first value, another may pick the last, or a third may concatenate them. If layers disagree, a request can pass validation at one layer and be interpreted differently downstream.

### Mitigations

- Mandate a single `Authorization` header.
- Reject requests with duplicate or ambiguous credential headers.
- Normalize and validate at the edge before forwarding.
- Ensure proxies and backends share identical parsing rules.
- Test header casing, whitespace, comma folding, and HTTP/2-to-HTTP/1 translation.
- Keep parsers/proxies updated to comply with current HTTP standards.

### Connection to request smuggling

Request smuggling typically stems from components disagreeing on framing or headers such as `Content-Length` and `Transfer-Encoding`. Credential headers are not the sole cause, yet parser disagreement can allow a request to be authenticated by one component and interpreted differently by the next. Keep parsers consistent, keep proxies patched, and test HTTP version boundaries.

## 11. Protecting credentials in transit and across the system

### Mandatory TLS

- Send credentials only over HTTPS/TLS.
- Use modern TLS configurations and valid server certificates.
- Never allow downgrade to HTTP for authentication endpoints.
- For service-to-service traffic, verify hostnames/certificates and consider mTLS.
- Explicitly define TLS termination and protect every downstream hop.

### Never put credentials in URLs

Query strings can appear in browser history, proxy logs, analytics, `Referer` headers, monitoring, and screenshots. Avoid forms such as:

~~~http
GET /v1/orders?api_key=<SECRET>
~~~

Place credentials in headers per the agreed protocol. For login forms, transmit passwords in the request body over HTTPS and handle them as secrets; never place passwords in URLs.

### Redaction in logs and tracing

Headers that must be masked or stripped from default logs:

- `Authorization`.
- `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- `X-API-Key` or equivalent secret headers.
- Signatures, nonces, or sensitive authentication metadata per profile.

Log only key IDs, schemes, outcomes, and safe reason codes as needed. Never log raw tokens for debugging convenience.

### Caching and responses

Ensure responses containing sensitive data are never unintentionally cached in shared caches. Use appropriate `Cache-Control`, partition caches by principal when justified, and never put credentials into cache keys or logs. CDNs and gateways must explicitly specify which headers are forwarded, cached, or stripped.

## 12. CORS and browser clients

CORS controls which JavaScript origins a browser allows to read cross-origin responses. CORS is not authentication and does not protect secret API keys embedded in JavaScript.

### Authorization header and preflight

When a browser sends `Authorization` or custom non-simple headers, it typically triggers a CORS preflight `OPTIONS` request. The server must configure:

- `Allow-Origin` restricted to permitted origins.
- `Allow-Methods` restricted to required methods.
- `Allow-Headers` including `Authorization` or required custom headers.
- `Allow-Credentials` enabled only when cookie credentials are truly needed.
- Never combine wildcard origin with credentialed requests.

### Do not confuse CORS with access control

Non-browser clients can call APIs without being blocked by CORS. CORS does not stop `curl`, server-side scripts, or malware. APIs must still enforce credential verification and authorization on every request.

### Avoid storing secrets in frontends

Do not embed shared API keys in JavaScript bundles, source maps, mobile packages, or publicly downloaded configs. Any client-side secret can be extracted. Keep secrets on a backend or use properly designed public-client flows.

## 13. Rotation and revocation of header credentials

Headers are only the transport mechanism. The credentials inside still require their own lifecycle.

### API key rotation

1. Identify the key ID, owner, consumer, and current permissions.
2. Create a new key with minimal scope.
3. Register the new key on the server and distribute it via a secret manager.
4. Roll out updates across consumers in stages.
5. Monitor traffic by key ID to confirm migration.
6. Revoke the old key after a bounded overlap window.
7. Verify the old key is rejected.

If an old key is compromised, prioritize emergency revocation; do not wait through a normal overlap window just to avoid downtime.

### Access tokens

Access tokens are usually rotated through the authorization server. When a token is leaked, assess its lifetime, refresh token/grant, introspection, denylist, and associated sessions. Revoking a refresh token does not necessarily invalidate an already issued JWT access token immediately if the resource server performs no state checks.

### Request-signing keys

For HMAC or asymmetric signing keys:

- Maintain clear key IDs/versions.
- Support the new key before retiring the old key during overlap.
- Bound the acceptance window for the old key.
- Rotate verification and signing keys via tested procedures.
- Perform emergency revocation and investigate signed requests if compromise is suspected.

## 14. Examples of secure API calls

Example client using an access token obtained through a proper OAuth flow:

~~~bash
curl --fail-with-body \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  https://api.example.test/v1/orders
~~~

`ACCESS_TOKEN` here is a placeholder obtained from a protected token-issuance mechanism; never hardcode tokens in source code or shell history. In CI/CD, retrieve secrets from a secret manager or workload identity.

Example API key per API contract:

~~~bash
curl --fail-with-body \
  --header "X-API-Key: $API_KEY" \
  --header "Accept: application/json" \
  https://api.example.test/v1/reports
~~~

Do not use API keys in public frontends. When running commands on shared machines, shell history or process inspection can expose values depending on the environment; use appropriate secret injection mechanisms.

## 15. Common design mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| API key in query string | Leaked via URLs, history, logs, and Referer | Use headers per API contract |
| Basic auth over HTTP | Username/password exposed | TLS only; prefer token-based mechanisms |
| Trusting client X-User headers | Principal spoofing | Strip headers at edge and verify provenance |
| Checking only that Authorization exists | Forged or expired credentials pass | Verify scheme, issuer, signature, audience, expiry |
| Using ID token to call API | Token purpose confusion | Use access token with matching audience |
| Shared API key for users | No accountability, hard to revoke individually | Per-app/workload keys; delegated tokens for users |
| API key embedded in JavaScript | Users/attackers extract the key | Backend-held secrets or public-client flows |
| Logging all headers | Bearer tokens, cookies, and keys leaked | Redaction and allowlisting |
| Trusting X-Forwarded-For | Source spoofing or policy bypass | Trust only configured proxies |
| Accepting duplicate Authorization | Parser disagreement | Reject duplicate headers |
| Signatures without nonce/timestamp | Request replay | Freshness, nonce store, and idempotency |
| Ad-hoc HMAC canonicalization | Proxy/client/server interpret differently | Standard profile and interoperability tests |
| Treating CORS as authentication | Non-browser clients still call API | Server-side authentication/authorization |
| Key revoked but caches still accept | Old credentials keep working | Verify propagation, caches, and all consumers |

## 16. Practical scenario: API gateway and backend

**Context:** A partner application calls a Public API through an API Gateway. The gateway verifies the partner's API key and forwards requests to the Report Service. The Report Service needs to know which application is calling, which tenant is authorized, and whether the end user is permitted to view the report.

### Design

1. The gateway accepts exactly one API key header per contract.
2. The gateway looks up the key registry, checking status, owner, expiry, scope, and quota.
3. The gateway strips partner-supplied identity/tenant headers.
4. The gateway authenticates to the Report Service using its own service identity.
5. The gateway constructs trusted context with the partner principal and tenant retrieved from the registry.
6. The Report Service verifies gateway/context provenance and checks resource permissions.
7. If user context is required, the partner must use a supported delegated-identity flow; an API key must never impersonate a user.
8. Audit logs record partner/client, service actor, tenant, report resource, and outcome.

### What if the partner sends `X-Tenant-ID` for another tenant?

The gateway ignores that value. The tenant is resolved from the verified mapping of the key or grant; if a partner spans multiple tenants, requests must use a tenant-selection mechanism validated against membership and policy.

### What if the API key is leaked?

- Revoke the key in the registry.
- Inspect requests by key ID and compromise window.
- Issue a new key to the partner via a protected channel.
- Verify caches and every gateway/region have received the revocation state.
- Assess accessed data and notify per incident policy.

## 17. Testing header credentials

Test in authorized environments using synthetic keys/tokens:

| Case | Expected result |
|---|---|
| Request missing Authorization | 401 or challenge per API contract |
| Bearer token with invalid signature | Rejected |
| Token from untrusted issuer | Rejected |
| Token audience for another API | Rejected |
| Expired token | Rejected |
| Valid token missing scope | 403 or corresponding policy error |
| ID token sent to resource API | Rejected per profile |
| Nonexistent API key | Rejected without revealing which keys are valid |
| Revoked/expired API key | Rejected across all gateways/regions |
| API key sent in query string | Not accepted |
| Duplicate Authorization header | Consistently rejected at every hop |
| Unusual header casing/whitespace | Handled consistently by parser or rejected |
| Client sends `X-Authenticated-User: admin` | Stripped/overwritten by gateway; backend does not elevate privilege |
| Client sends another `X-Tenant-ID` | Cannot access other tenant |
| Spoofed `X-Forwarded-For` | Not accepted as identity proof |
| `Proxy-Authorization` sent toward origin | Not forwarded as API credential |
| Credential over HTTP | Redirected/blocked per policy; secrets not processed in plaintext |
| Token appearing in access logs | Redaction prevents value storage |
| HMAC request with modified body/path | Invalid signature |
| HMAC request replayed with same nonce | Duplicate rejected or idempotent per policy |
| Clock skew outside window | Signature rejected with safe reason code |
| Disallowed CORS preflight | Browser blocked from reading response; server still authenticates independently |
| Secret in frontend bundle | Caught by secret scanning/build review |
| Old credential after rotation | Rejected after revocation deadline |

### Operational metrics

- Request distribution by authentication scheme.
- 401/403 rates by safe reason code.
- Count of active API keys without clear owner or scope.
- Time from revocation until all regions reject the credential.
- Count of blocked header spoofing/duplicate header attempts.
- Count of secrets detected in logs, traces, or frontend artifacts.
- Token exchange/introspection error rates and latency.
- Count of signed requests rejected due to replay or canonicalization mismatches.

## 18. Header credential design checklist

- [ ] Select a documented authentication scheme for the API.
- [ ] Use `Authorization` for Bearer tokens per standard.
- [ ] Distinguish application API keys from access tokens representing users/delegation.
- [ ] Avoid Basic unless justified; enforce TLS if used.
- [ ] Never send credentials in URLs/query strings.
- [ ] Verify issuer, audience, signature/introspection, expiry, and scope.
- [ ] Give API keys an owner, key ID, scope, expiry/rotation policy, and revocation.
- [ ] Never embed secrets in JavaScript or public client bundles.
- [ ] Use HMAC/request signing per standard profile with nonce, timestamp, and body/path binding.
- [ ] Scope `Proxy-Authorization` strictly to the proxy hop.
- [ ] Protect all hops with TLS and document trust boundaries.
- [ ] Strip client-sent identity headers at the gateway.
- [ ] Trust `Forwarded`/`X-Forwarded-*` only from authenticated proxies.
- [ ] Reject duplicate or ambiguous credential headers.
- [ ] Align parsing/canonicalization across proxy, gateway, and backend.
- [ ] Redact `Authorization`, `Cookie`, API keys, and signatures from logs/traces.
- [ ] Do not treat CORS as authentication or client-side secret protection.
- [ ] Enforce bounded overlap during rotation and verify old keys are rejected.
- [ ] Test spoofing, replay, parser disagreement, expiry, and revocation.
- [ ] Always enforce authorization on action, resource, and tenant.

## Key takeaways

Header credentials are HTTP transport mechanisms for credentials, not self-proving trust. `Authorization: Bearer` typically carries an access token; an API key typically identifies an application/integration; `Basic` carries Base64-encoded username/password; HMAC signing binds request elements; mTLS authenticates clients at the TLS layer. Each mechanism has distinct semantics and limitations.

Accept only documented schemes, verify credentials and authorization server-side, protect every hop with TLS, strip self-asserted client identity headers, reject duplicate/ambiguous headers, and redact secrets from logs. Credentials must have owners, scopes, lifetimes, rotation, and revocation; never let gateways or CORS replace API-level authorization checks.
