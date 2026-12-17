# Bearer Tokens and the Risk of Token Reuse by Holders

In OAuth 2.0, an access token allows a client to access a resource server within the scope of permissions issued by the authorization server. A common type is the **bearer token**: any party in possession of the token can present it for use without proving that it is the client that originally received the token. Therefore, if a bearer token is copied from a device, log, URL, proxy, or memory, an attacker can replay the token while it remains valid.

Bearer tokens offer simple implementation and broad compatibility, but the token itself does not bind usage to a specific device, application, or key. TLS protects the token in transit over the connection, but it does not prevent the token from being extracted from an endpoint that has already decrypted the data, from logs, or from storage. It is necessary to combine transport protection, storage protection, permission scoping, expiration, and revocation capabilities; for high-risk systems, sender-constrained tokens such as mTLS-bound access tokens or DPoP-bound access tokens can be used.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, properly understanding bearer token risks is foundational for designing access token protection across web, mobile, and service applications. This content applies at the general OAuth/OIDC level and does not depend on Java, Spring, or Spring Security.

## 1. What Is a Bearer Token?

A bearer token is a credential whose usage rights are based solely on possession of the token. When a client sends the token to a resource server in the manner defined by the protocol, the resource server validates the token and decides whether the request is permitted. The resource server does not necessarily know who is holding the token at the time the request is sent; it trusts that the token is valid and properly presented.

Example of an API request:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

If the token is valid, unexpired, intended for this API, and carries sufficient permissions, the API may return the data. If an attacker copies that exact token, they can send a similar request from another device or process. The resource server may not be able to distinguish between a legitimate client's request and a replayed request based solely on the bearer token.

This property is often summarized as: **whoever holds the token can use the token**. This is an inherent property of a bearer credential, not a flaw in JWT encoding or a provider-specific bug.

## 2. How Are Bearer Tokens Used?

OAuth 2.0 Bearer Token Usage (RFC 6750) specifies how to send a bearer access token to a protected resource. The common approach is using the HTTP `Authorization` header with the `Bearer` scheme.

```http
Authorization: Bearer <access-token>
```

The resource server must verify the token according to the agreed token type and profile. For JWT access tokens, verification typically includes signature, issuer, audience, expiration, and permissions. For opaque tokens, the resource server can use introspection or a stateful mechanism supported by the AS.

A token does not automatically grant permission for every action. After verifying the token, the API must still check:

- Does the audience include the current resource server?
- Are the scope or permissions sufficient for the endpoint/action?
- Is the subject permitted to access the specific object and corresponding tenant?
- Has the token been revoked, or is it bound to a different key/certificate?

A bearer token is only a method of presenting a credential. It does not replace authorization logic on the resource server.

## 3. Why Can a Token Holder Replay Requests?

A bearer token carries no cryptographic proof tied to each individual request. If an attacker obtains the token string, they can craft a new request and attach the token to the header. The token can be reused for multiple requests within its granted permissions and remaining validity lifetime.

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant API as Resource Server
    participant A as Attacker
    C->>API: Request + Bearer token T
    API-->>C: Permitted response
    Note over C: Token T is leaked from logs or device
    A->>API: Forged request + same token T
    API->>API: Verify T as a bearer credential
    API-->>A: May return data if T is still valid
```

An attacker does not need to know the user's password or re-run the authorization flow if the token is still usable. Nor do they need to modify the token; simply copying the token verbatim and resending it is enough.

Some APIs may detect anomalous behavior via IP address, device, frequency, or access patterns. However, these signals are a risk-detection layer, not cryptographic proof that the token is only being used by the original client.

## 4. Vectors Through Which a Bearer Token Can Be Exposed

A token can be captured at multiple layers in a system:

| Leak Location | Example | Consequence |
| --- | --- | --- |
| URL query string | Putting the token in `?access_token=...`. | The token can appear in browser history, proxy logs, analytics, and the `Referer` header. |
| Application logs | Logging entire request headers or bodies. | Anyone with read access to logs can extract the token. |
| Reverse proxy/API gateway | Access logs or tracing capturing the `Authorization` header. | The token propagates into observability systems and centralized storage. |
| Browser/app storage | Storing the token in local storage, config files, or unprotected databases. | Malware, XSS, or other users/processes can read the token. |
| Crash dumps/debuggers | Memory dumps or debug output containing the token. | The credential persists beyond its intended lifecycle. |
| CI/CD and support tickets | Pasting tokens into build variables, terminals, or tickets for troubleshooting. | Many unnecessary people and systems gain access. |
| SSRF or arbitrary proxying | A server is tricked into sending the `Authorization` header to an attacker-controlled host. | The token is exfiltrated to a third party. |
| Compromised device | Malware reads memory or secure storage after the application unlocks. | The token is used from a different environment. |

A token can be exposed even when all connections use HTTPS. TLS protects data in transit between two TLS termination endpoints; it does not protect the token from the application itself, proxies, devices, or logs once the data has been decrypted.

## 5. Do Not Send Bearer Tokens in URLs

RFC 6750 recommends using the `Authorization` header. Placing an access token in a URI query parameter risks leakage across multiple systems and should not be used when headers are available.

Avoid:

```http
GET /api/profile?access_token=<access-token> HTTP/1.1
Host: api.example.com
```

Recommended:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

If a legacy platform is forced to use a different mechanism, evaluate it separately against the relevant RFC/profile, limit its scope, and prevent the token from appearing in logs, history, and referrers. Do not invent query parameter tokens for new APIs.

## 6. TLS Is Mandatory but Not Sufficient

Bearer tokens must be protected in transit with TLS. If a token travels over unencrypted HTTP, an eavesdropper on the network can capture and replay it. Clients must verify the server certificate; never ignore TLS errors in production environments.

However, TLS does not address the following cases:

- The client logs the `Authorization` header prior to encryption.
- A proxy terminates TLS and then writes request headers to its access log.
- The token is stored in plaintext in a file or browser storage.
- Malware reads application memory after the token is decrypted.
- A server suffers from SSRF and sends the token to an unintended host.
- Operations personnel read secrets or debug dumps.

Therefore, protecting bearer tokens requires defense in depth: TLS, minimizing where tokens appear, restricting access permissions, short lifetimes, narrow scopes/audiences, and revocation capabilities.

## 7. Distinguishing Access Tokens, ID Tokens, and Refresh Tokens

Not all tokens in OAuth/OIDC serve the same purpose:

| Type | Purpose | Used as a bearer credential to call APIs? |
| --- | --- | --- |
| Access token | Grants access to a resource server. | Yes, if permitted by the token type/profile and resource server. |
| ID Token | Conveys user authentication information to the OIDC client. | No; never use in place of an access token to call APIs. |
| Refresh token | Requests new access tokens from the token endpoint. | Do not send to resource servers; use only at the AS/token endpoint per policy. |

Refresh tokens typically carry higher value because they can be used to obtain new access tokens. They must be protected at the client, bound to the client/grant, and subjected to rotation/revocation per AS policy. Never send refresh tokens to business APIs.

## 8. Limiting Damage If a Bearer Token Is Stolen

Because it is impossible to guarantee that every endpoint and device is vulnerability-free, token design must assume that tokens can be compromised. The following measures reduce the abuse window and blast radius:

### Short-Lived Access Tokens

Set a TTL appropriate to data sensitivity and refresh capabilities. Short TTLs shrink the window for using a stolen token, at the cost of higher refresh frequency and AS dependency. Do not choose TTLs based solely on client convenience; consider revocation goals and availability requirements.

### Least-Privilege Scopes

Grant only the permissions needed for the task. A token with `orders.read` should not also include `payments.refund` if the client does not need that permission. Scopes restrict the actions an attacker can perform with a leaked token.

### Narrow Audience

Issue tokens only for the intended resource server. The Orders API must reject tokens whose audience is meant solely for the Inventory API. Do not use a single broad, multi-audience bearer token just to reduce token acquisition calls.

### Subject, Tenant, and Object Boundaries

The resource server must enforce object-level and tenant-level authorization on every request. Having the `documents.read` scope does not mean a user is allowed to read every document across every tenant.

### Revocation and Anomaly Detection

Establish revocation, introspection, or denylist/session-version processes if requirements demand early invalidation. Monitor anomalous access patterns and impossible travel or concurrent usage across implausible locations. Never write raw tokens to logs for monitoring purposes.

## 9. Storing Tokens on the Client

Clients must retain tokens for as short a period as possible and restrict where other processes can read them.

- Native/desktop apps: prefer the OS credential vault for refresh tokens; keep access tokens in memory whenever possible.
- Mobile: use OS secure storage; do not hard-code secrets or tokens in the binary.
- Web apps with a backend: prefer a protected BFF/session-cookie pattern, keeping access/refresh tokens server-side when architecture permits.
- SPA: minimize token lifetime in the JavaScript runtime; mitigate XSS risks, avoid logging tokens or placing them in URLs; consider a BFF if the threat model requires it.
- CLI: never pass tokens in command-line arguments, shell history, or output; use secure storage or workload identity for automation.

Do not encrypt a token yourself using a hard-coded key inside the same application and treat that as sufficient protection. If the application can access both the ciphertext and the key, an attacker can decrypt it too. Use OS credential protection APIs or an appropriate KMS/HSM.

## 10. Token Forwarding and Confused Deputy

A service that receives a token intended for itself and forwards the exact same token to a downstream service can leak privileges. If the downstream service does not validate the audience, the token can be used outside its intended scope. If an intermediary service uses a user's token to call another API without a delegation policy, it can become a confused deputy.

Example:

```text
Client -- token aud=Orders API --> Orders API
Orders API -- forwards raw token --> Inventory API
```

The Inventory API must check the audience and reject tokens not intended for it. If the Orders API needs to call Inventory on behalf of the user, use AS-supported token exchange/delegation to obtain a new token with the Inventory audience and minimal scope. If calling with the Orders API's own workload permissions, use a dedicated service identity.

Do not attach a blanket `Authorization` header to every outbound HTTP request. The HTTP client must verify trusted destinations, avoid forwarding tokens across redirects to different origins, and never send tokens to user-supplied URLs.

## 11. Bearer Tokens vs. Sender-Constrained Tokens

Bearer tokens rely solely on possession of the token. Sender-constrained tokens add a cryptographic binding: the caller must prove possession of the key or certificate associated with the token.

| Property | Bearer Token | Sender-Constrained Token |
| --- | --- | --- |
| Usage Requirement | Possession of the token is sufficient. | Possession of the token plus proof of possession of the bound key/certificate. |
| Copied Token | An attacker can use the token if it is still valid and accepted by the API. | The token alone is generally insufficient if the attacker lacks the corresponding private key. |
| Complexity | Simple, broadly compatible. | Requires key management, proofs or mTLS, and support from both AS and resource server. |
| Examples | `Authorization: Bearer ...` | mTLS-bound access token, DPoP-bound access token. |

Two common sender-constrained mechanisms:

- **Mutual TLS (mTLS):** the access token is bound to a client certificate; the resource server verifies that the client proves possession of the corresponding private key.
- **DPoP (Demonstrating Proof of Possession):** the client signs a proof JWT for the request using its private key; the resource server verifies the proof, request binding, and token binding.

Sender constraints reduce the value of a stolen token in isolation, but they do not protect if an attacker compromises the private key as well, controls the legitimate process, or coerces the application into signing proofs on their behalf. Endpoints, keys, and sessions still require protection.

## 12. Example: Bearer Token Exposed in Logs

A mobile application calls the Orders API. An intermediate proxy is configured to log all request headers for debugging. The logs contain:

```text
Authorization: Bearer eyJ...<redacted>...Qss
```

An employee or system with log read access copies the token and sends a request to the Orders API. If the token is still valid, has the right audience, and has sufficient scope, the API may accept the request even though the original device is no longer involved.

Appropriate incident response:

1. Identify the affected token/grant using request ID, client, subject, and timestamp; do not circulate the full token in tickets.
2. Delete or restrict access to the exposed logs and handle replicas according to retention policies.
3. Revoke the refresh token/grant if possible; evaluate whether issued access tokens require introspection/denylist or waiting out the TTL.
4. Determine why the proxy logged the `Authorization` header and configure redaction at every layer.
5. Inspect API audit logs for anomalous requests during the window in which the token could have been abused.
6. Issue new tokens after securing the login/refresh flow; do not continue using credentials suspected of compromise.

This example demonstrates that TLS cannot prevent token exposure after a proxy has decrypted the request. Logging controls and limiting which systems can observe credentials are essential.

## 13. Example: Token Stolen from URL

A legacy client sends:

```text
https://api.example.com/orders?access_token=<token>
```

The URL may be recorded in browser history, reverse proxy logs, or telemetry. A subsequent page loaded afterward may also receive a referrer containing the URL if browser policies and `Referrer-Policy` allow it. Anyone with read access to these systems can extract the token.

Remediation:

- Move the token to the `Authorization` header over TLS.
- Configure proxies and telemetry to strip sensitive tokens/headers.
- Set an appropriate `Referrer-Policy` for web pages.
- Revoke the exposed token and audit access logs.
- Disallow passing bearer tokens via query parameters on any new APIs.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| A signed JWT cannot be stolen. | The signature protects integrity; it does not prevent someone else from copying the token. |
| HTTPS means a token cannot be exposed. | Tokens can still appear in logs, memory, storage, or after TLS termination. |
| Unpredictable tokens do not need protection. | High token entropy makes guessing hard, but it does not help if the token is copied. |
| A token with scope `read` can read every object. | The API must still enforce object-level authorization and tenant boundaries. |
| Local logout invalidates the access token. | The token may remain valid until `exp` or until the AS/resource server recognizes revocation. |
| Using a refresh token to call APIs is fine. | Refresh tokens are strictly for the AS/token endpoint per policy; never send them to resource servers. |
| Sender-constrained tokens cannot be abused. | If an attacker steals the key or controls the legitimate client, they can still generate proofs. |

## 15. Bearer Token Protection Checklist

- [ ] Send bearer access tokens only in the `Authorization` header over TLS.
- [ ] Never place tokens in URLs, query strings, fragments, shell arguments, or logs.
- [ ] Redact `Authorization` headers and token bodies at proxies, gateways, tracing, crash reports, and analytics.
- [ ] Restrict read access to logs, debug dumps, and secret stores.
- [ ] Use appropriate access token TTLs, least-privilege scopes, and narrow audiences.
- [ ] Have the resource server validate issuer, audience, expiration, scope, and object-level authorization.
- [ ] Protect refresh tokens separately; never send refresh tokens to business APIs.
- [ ] Store tokens in memory or platform-appropriate OS secure storage.
- [ ] Do not forward bearer tokens to downstream services outside the intended audience.
- [ ] Maintain revocation/introspection/denylist procedures when early invalidation is needed.
- [ ] Implement auditing and anomaly detection without logging raw tokens.
- [ ] Consider mTLS or DPoP when token theft/replay risk is high and infrastructure supports it.
- [ ] Maintain a token-leak incident response process: scope impact, revoke, audit logs, fix the leak source, and reissue credentials.

Bearer tokens are easy to implement because any party holding the token can use it directly within its granted scope. That very simplicity makes them high-value targets when copied. Systems must minimize where tokens appear, protect them in transit and at rest, restrict audience/scope/lifetime, and add sender constraints when usage needs to be bound to a client's key or certificate.
