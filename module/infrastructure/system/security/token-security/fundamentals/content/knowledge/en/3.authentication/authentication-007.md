# Client Credential Authentication

## Learning Objectives

In the token security model of **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, client authentication is the step proving the identity of an application or service requesting tokens. After this lesson, you can:

- Distinguish **client authentication** from the OAuth 2.0 **Client Credentials grant** and from end-user authentication.
- Explain the roles of `client_id`, `client_secret`, private keys, mTLS certificates, the Authorization Server, and the Resource Server.
- Describe the machine-to-machine (M2M) flow for obtaining access tokens and calling APIs.
- Compare `client_secret_basic`, `client_secret_post`, `private_key_jwt`, `client_secret_jwt`, and mTLS authentication.
- Distinguish JWT from opaque access tokens while enforcing issuer, audience, scope, expiration, and token theft/replay defenses.
- Choose appropriate strategies for storing, rotating, and revoking credentials and access tokens in real systems.

## 1. What Is Client Authentication?

**Client authentication** is the process by which an **Authorization Server (AS)** verifies that the entity calling an OAuth endpoint is genuinely a registered client. A client may be a backend, batch job, worker, or internal service. The AS uses the authentication method registered for that client, such as a shared secret, proof of private-key possession, or a TLS certificate.

For example, the `invoice-worker` service wants an access token to call the Orders API. The service has `client_id = "invoice-worker"` and a securely managed credential. When requesting a token, the service proves its identity with that credential; the AS verifies it and decides token issuance per **the policy assigned to that client**.

> **Core distinction:** `client_id` is merely an **identifier**, not a password. Knowing a client's name does not mean that client is authenticated. Also never confuse **client authentication** with **end-user authentication**: an authenticated backend does not imply a human user is logged in.

In OAuth 2.0, there are related yet distinct concepts:

| Concept | Question answered | Where can it appear? |
| --- | --- | --- |
| **Client authentication** | "Which application is talking to the AS, and can it prove its identity?" | When a client capable of protecting credentials calls the token endpoint, including in Authorization Code or Client Credentials flows. |
| **Client Credentials grant** (`grant_type=client_credentials`) | "Can the application obtain an access token to access resources using **the application's own permissions**?" | Server-to-server tasks not representing a human login session; per RFC 6749, this grant is only for confidential clients. |
| **Resource Server authentication / token validation** | "Is the access token sent to the API valid and permitted at this API?" | API validates the token after the client obtains it; typically the API never sees the client's `client_secret`. |
| **End-user authentication** | "Which human is logging in?" | User-interactive flows, typically Authorization Code + PKCE and OIDC. |

A client may authenticate successfully yet **not be permitted to use the Client Credentials grant**, or be denied a requested scope. Authenticating identity and authorizing an action are two separate steps.

## 2. Three Roles and Trust Boundaries

Suppose `invoice-worker` needs to read orders. Each party has distinct responsibilities:

1. **OAuth Client:** stores credentials, requests tokens from the right AS, keeps access tokens secure, and uses them only with designated APIs.
2. **Authorization Server:** authenticates the client, checks allowed grant types/scopes/resources, and issues access tokens with suitable lifetimes and audiences.
3. **Resource Server:** receives access tokens, validates or introspects them per contract, and enforces API- and data-level permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as invoice-worker (Client)
    participant AS as Authorization Server
    participant API as Orders API (Resource Server)
    C->>AS: POST /token + client authentication<br/>grant_type=client_credentials
    AS->>AS: Authenticate client, check grant/scope/resource
    alt Valid
        AS-->>C: Access token + token_type + expires_in
        C->>API: GET /orders<br/>Authorization: Bearer access_token
        API->>API: Verify issuer/signature or introspection<br/>audience, expiry, scope, policy
        API-->>C: Permitted data
    else Invalid client or permissions
        AS-->>C: OAuth error, no token issued
    end
```

**The AS trusts client authentication evidence against registration records. The API trusts access tokens against the issuer and API policy.** A bearer token is not a client secret, and a client secret is not an access token to send to a Resource Server.

## 3. Confidential Clients, Public Clients, and Workload Identities

Not every application is capable of keeping secrets:

| Client type | Ability to protect credentials | Common usage |
| --- | --- | --- |
| **Confidential client** | Backend running in a controlled environment; can protect secrets or private keys appropriately. | M2M, backend servers, workers, server-backed web apps. |
| **Public client** | Code and data in browsers/mobile devices can be inspected by users or attackers. Secrets embedded in builds do not count as confidential. | SPAs, native mobile, desktop apps; typically use Authorization Code + PKCE when human users are involved. |
| **Workload with platform identity** | A trusted platform can issue short-lived identity proofs instead of static secrets. | Workload identity federated with the AS via federation/token exchange if supported by the system. |

`client_credentials` fits **confidential clients** executing their own business tasks. Placing `client_secret` in browser JavaScript, publicly distributed mobile apps, or repositories and calling it a confidential client is an architectural mistake. In systems supporting workload identity/federation, reliance on long-lived secrets can be reduced; exact mechanisms depend on the platform and AS.

## 4. Credentials and Authentication Methods at the Token Endpoint

During client registration, the AS typically binds `client_id` to one or more allowed authentication methods. Authorization Server Metadata (RFC 8414) may advertise `token_endpoint_auth_methods_supported`, yet the final constraint resides in **each client's** registration config.

| Method | Evidence the client sends | Advantages / notes |
| --- | --- | --- |
| `client_secret_basic` | `client_id` and `client_secret` in the HTTP Basic Authorization header when calling the token endpoint. | Simple, widespread; Basic is only Base64 encoding, **must use HTTPS**. |
| `client_secret_post` | `client_id` and `client_secret` in the form-encoded body. | Use only for compatibility; secrets enter request body logs, proxies, or telemetry more easily, so generally not preferred. |
| `client_secret_jwt` | JWT assertion signed with HMAC using the registered secret. | Can constrain audience/expiration; still depends on shared secret security and AS support. |
| `private_key_jwt` | JWT assertion **signed with a private key**; AS verifies using the registered public key. | Avoids transmitting shared secrets to the token endpoint; manage private keys, algorithms, and JWKS lifecycle. |
| `tls_client_auth` or `self_signed_tls_client_auth` | Proof of possession of the client certificate's private key during the mutual TLS handshake. | Useful for managed services; requires cert, private key, and trust/registration management. |
| `none` | No client authentication evidence at the token endpoint. | Used for public clients or permitted cases; **unsuitable** for pretending to authenticate a confidential client via `client_id`. |

Methods must not be mixed arbitrarily. Clients must use **the registered method**, and the AS must reject unauthorized methods and never accept a token requested by a client solely because it declared a `client_id`.

### 4.1. Example `client_secret_basic`

Suppose client `invoice-worker` is registered with a protected secret, `orders:read` permission, and token endpoint `https://identity.example.com/oauth2/token`:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread
```

In this example, the Basic value represents the `client_id:client_secret` pair encoded per OAuth 2.0 HTTP Basic rules: before concatenating, each component is form-encoded per RFC 6749 section 2.3.1 and then Base64-encoded. Base64 **does not cryptographically protect** secrets; HTTPS and secure credential management are mandatory. Never write real Authorization header values into logs, source code, shared docs, or shell commands saved in history.

A successful response may look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

The token may be a **JWT** or an **opaque string**. `expires_in` communicates lifetime in seconds; when the token approaches expiry, the client typically **requests a new access token** by re-authenticating with the AS. In the Client Credentials grant, per RFC 6749, a refresh token **SHOULD NOT** be issued. Do not assume a refresh token or ID Token appears in M2M responses.

### 4.2. Example `private_key_jwt`

The client creates a **client assertion** signed with its private key and sends it to the token endpoint. Illustrative payload:

```json
{
  "iss": "invoice-worker",
  "sub": "invoice-worker",
  "aud": "https://identity.example.com/oauth2/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "unique-assertion-id-123"
}
```

This payload is **not a complete JWT**. In practice, the client constructs a compact JWS with a header specifying an AS-permitted algorithm and `kid` if needed, then signs with the registered private key. `aud` must match the exact assertion audience required by the AS (often the token endpoint, depending on profile/configuration); `exp` should be very short, and the AS should check `jti` or another mechanism to limit replay per policy.

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-client-assertion>
```

A **client assertion** is used solely for the AS to authenticate the client. It is not the **access token** that the API will receive. Assertion signature, audience, and lifetime claims must be verified by the AS independently of access token issuance.

### 4.3. mTLS and sender-constrained tokens

With mTLS (RFC 8705), the client presents a certificate during the TLS connection to the AS and proves possession of the corresponding private key. The AS maps the certificate to the client per registered config. Beyond client authentication, the system can issue **certificate-bound access tokens**: the token embeds or links to the certificate thumbprint, and the Resource Server demands the same proof of key possession when using the token.

Similarly, DPoP (RFC 9449) can bind an access token to a sender-held key using per-request proofs. **DPoP alone is not inherently a confidential client authentication method at the token endpoint**; it is a proof-of-possession/replay-reduction mechanism that can be combined with appropriate client authentication policies. With a pure bearer token, anyone holding an unexpired token can attempt to use it, so theft risk must be controlled.

## 5. Client Credentials Grant Flow: What Must the AS Verify?

Suppose `invoice-worker` registers:

```yaml
clientId: invoice-worker
tokenEndpointAuthMethod: private_key_jwt
allowedGrantTypes: [client_credentials]
allowedScopes: [orders:read]
allowedResources: [api://orders]
accessTokenLifetimeSeconds: 900
```

This is an **illustrative** configuration, not a schema to copy verbatim into a specific IAM product. Upon receiving a token request, the AS must:

1. **Identify the client** via `client_id` or authentication method and look up its trusted registration.
2. **Authenticate the credential** per the registered method: secret, JWT assertion, or mTLS; validate algorithms, keys, expiration, and replay protection where present.
3. **Check grant type:** is this client allowed to obtain tokens using `client_credentials`?
4. **Check requested permissions:** are `scope` and resource/audience within the client's policy? Requests must never elevate privileges merely because the client asked for extra scopes.
5. **Issue a constrained token:** attach issuer, audience, scope, lifetime, and client identity matching the token profile; include only necessary claims.
6. **Audit safely:** client, grant, decision, scope/audience, outcome, and correlation ID; never log raw secrets, assertions, or access tokens.

In systems supporting OAuth Resource Indicators (RFC 8707), clients may send the `resource` parameter to specify the target API; the AS must still **validate and constrain** that resource per client configuration. Depending on the AS, audience may be derived from resource, application registration, or policy—never let clients invent arbitrary audiences.

Error outcomes to distinguish:

| Status | Typical meaning | Handling guidance |
| --- | --- | --- |
| `invalid_client` | Client failed authentication: wrong secret/signature/certificate or disallowed method. | Check client registration, credential, and method; do not blindly try alternative credentials. |
| `unauthorized_client` | Client identified, yet not permitted to use this grant type. | Fix token issuance policy or choose the appropriate OAuth flow. |
| `invalid_scope` | Scope does not exist or exceeds permitted bounds. | Request valid scopes following least privilege. |
| `unsupported_grant_type` | AS does not support the submitted `grant_type`. | Select an advertised/supported grant type. |
| HTTP `503` or `5xx` | AS or token endpoint infrastructure is experiencing temporary outage. | Bounded retries, exponential backoff, error observability; never infinitely spam the token endpoint. |

For `invalid_client` when using the HTTP Authorization header, RFC 6749 specifies returning HTTP 401 and an appropriate `WWW-Authenticate`. Never use detailed error messages to leak client existence, secrets, or key details.

## 6. Access Tokens Do Not Represent Human Users

The Client Credentials grant usually issues **application permissions**, with no human user directly granting consent at request time:

```text
Task principal: invoice-worker (service principal)
Granted permissions: orders:read
Audience: api://orders
Expiration: 15 minutes
```

A JWT access token under a specific profile might have claims:

```json
{
  "iss": "https://identity.example.com",
  "sub": "invoice-worker",
  "client_id": "invoice-worker",
  "aud": "api://orders",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900
}
```

This is just an example; **actual `sub` definitions and claims depend on the AS and token profile**. In the Client Credentials grant, `sub` may reference the client/service principal, so it must never be interpreted as an end-user ID. If business logic needs to know *which human user* approved an invoice, an application access token **does not supply that user's authorization context**.

An access token also does not automatically carry every scope, role, or email. Resource Servers must adhere to the AS's token contract and allow actions only after validating the token and checking permissions for the target API/resource.

### How do APIs process JWT vs. opaque access tokens?

| Step | JWT access token | Opaque access token |
| --- | --- | --- |
| Identify trusted AS | Rely on preconfigured issuer; unverified `iss` claim is used only to pick among an allowlisted set if needed. | Use configured introspection endpoint / trusted routing for the AS; never decode opaque tokens to guess issuer. |
| Validate token | Verify signature and algorithm using keys from the trusted issuer, validate claims. | Call trusted introspection endpoint (RFC 7662), check `active` and attributes per contract. |
| Expiry / purpose | Check `exp`, `nbf`, `aud`, `iss`, token type, scope; check policy. | Check status, audience/scope/client metadata, and equivalent conditions supplied by the AS. |
| Revocation | Self-contained JWTs may remain valid until `exp` if the API has no extra revocation state. | Introspection can reflect revocation near real time, depending on caching and AS. |

For JWT access tokens per RFC 9068, distinguishing token types via `typ` (e.g., `at+jwt`) and audience helps avoid **token confusion**. APIs must never accept an OIDC ID Token in place of an access token simply because the ID Token also carries a valid signature from the same issuer.

## 7. Client Calling APIs: Least Privilege and Data Controls

A valid token does not automatically permit every task. The Resource Server must enforce:

- **Exact issuer and audience:** Orders API accepts only tokens from the trusted AS with `aud` for Orders API; tokens issued for Billing API must be rejected.
- **Scope/action:** `GET /orders` may require `orders:read`; `POST /orders` needs separate write permission.
- **Client/tenant context:** in multi-tenant systems, check that the client is authorized for the specific tenant or order set; avoid assuming `orders:read` means "read every tenant."
- **Token type:** accept only access tokens matching the profile; reject client assertions, ID Tokens, refresh tokens, or raw secrets.
- **Status and expiration:** verify validity, revocation policies, and additional conditions when required.

Illustrative pseudocode:

```java
// Token already checked by OAuth/JWT validator or introspection middleware.
AuthenticatedAccessToken auth = oauthResourceServer.authenticate(request);

requireIssuer(auth, configuredTrustedIssuer);
requireAudience(auth, "api://orders");
requireTokenPurpose(auth, "access_token");
requireScope(auth, "orders:read");
requireTenantAccess(auth.clientPrincipal(), requestedTenantId);

return ordersRepository.findVisibleOrders(requestedTenantId);
```

This shows conditions to enforce, not an actual library API. In particular, **tenant/data authorization checks** must be tied to the requested resource; successful client authentication does not replace API authorization checks.

With Spring Security Resource Server, you can configure `issuer-uri` and add an appropriate audience validator for JWTs, or configure introspection for opaque tokens. Scope requirements can be expressed via appropriate authorization rules/authorities. Verify how claims map for your specific issuer rather than assuming every token shares the same format.

## 8. Protecting Credentials and Tokens Across Their Usage Lifecycle

### 8.1. Credential issuance and storage

- Each service, environment, and privilege tier should have a separate client identity/credential per governance model; avoid sharing one secret across unrelated workloads.
- Store `client_secret`/private keys in a secret manager, vault, KMS/HSM, or approved key-management solution. Inject only into processes that truly need them, with least-privilege access.
- Never hard-code secrets in source code, container images, frontend apps, config files committed to Git, error reports, or HTTP logs. Environment variables may serve as a transport mechanism yet still require protection from exposure via runtime, crash dumps, and observability tools.
- Use proper TLS for the token endpoint and APIs; verify server identity and never disable certificate verification to "fix" connection errors.
- Prefer short-lived credentials or workload identity when infrastructure and AS support them; limit the lifespan of long-lived shared secrets.

### 8.2. Caching and refreshing access tokens

Clients may cache access tokens keyed by **client identity + issuer + audience/resource + scope + relevant policy** until shortly before expiry to avoid calling the token endpoint repeatedly. Leave a safety margin for clock skew and network latency. When the cache entry expires:

1. The client re-authenticates at the token endpoint with a valid credential.
2. The AS issues a new access token if the client remains permitted.
3. The client replaces the cached token safely, avoiding stampeding concurrent requests from multiple workers.

Never retain tokens indefinitely and never reuse a token from another audience. If receiving `401` due to an invalid token, determine the cause and refresh in a controlled way; if receiving `403` due to missing scope/permissions, re-requesting **the same permissions** usually will not solve the error—fix policy or request valid permissions via governance processes.

### 8.3. Credential rotation, revocation, and leak response

**Rotating secrets/signing keys** requires a sequence: generate new credential → register at AS → switch client to use it → monitor token requests → disable old credential. If the AS allows only one active secret, plan the cutover window carefully; never assume every AS supports two concurrent active credentials.

When credential compromise is suspected, disable or rotate that credential and **assess already-issued access tokens**. Changing `client_secret` does not necessarily invalidate old JWT access tokens immediately; you may need revocation mechanisms, status checks, shorter TTLs, client isolation, or API-side permission blocks depending on infrastructure.

**Refresh tokens** (if issued exceptionally in another context) are high-risk credentials requiring dedicated protection and rotation/revocation policies. For standard Client Credentials grants, never build designs assuming a refresh token will always exist.

### 8.4. Reducing token theft and replay risks

With a bearer access token, anyone holding it can send it to the API until it expires or is rejected. Therefore:

- Send tokens only to allowlisted HTTPS endpoints; avoid leaks via URL query strings, referer headers, logs, and monitoring systems.
- Restrict `aud`, scope, lifetime, and client privileges; separate credentials per purpose.
- When supported end-to-end, consider **mTLS certificate-bound tokens** or **DPoP-bound tokens** to require proof of key possession at the Resource Server.
- Use auditing, rate limiting, anomaly alerting, and the ability to disable clients/tokens. Simply "token not expired" is insufficient to guarantee every request is safe.
- Never automatically forward API A's token to API B; when chained delegation is needed, use a properly designed token exchange/delegation mechanism instead of forwarding an invalid-audience token.

## 9. Choosing the Right Flow for the Business Scenario

| Scenario | Appropriate approach | Reason |
| --- | --- | --- |
| Periodic worker syncing data from a partner API, no user session. | Client Credentials grant with confidential client and least privilege. | Application permissions; no human login required. |
| Browser SPA needing to call APIs on behalf of a user. | Authorization Code + PKCE; manage tokens/sessions per chosen architecture. | Browsers cannot protect a client secret like a backend, and business logic needs user context. |
| Web backend exchanging an authorization code after user login. | Authorization Code flow with client authentication if confidential client. | Client authentication still applies even when grant type is **not** client_credentials. |
| System needing to act under an approved user's permissions. | Use appropriate user-authorized flow or designed delegation/token exchange. | Client Credentials grant does not automatically carry a specific user's rights. |
| Service running on infrastructure with trusted workload identity. | Consider federation/short-lived credentials or asymmetric keys if AS supports them. | Reduces risk from long-lived shared secrets. |

### A counter-example scenario

Suppose `report-generator` has a valid `client_secret` and requests:

```text
grant_type=client_credentials
scope=orders:read orders:delete
resource=https://api.example.com/orders
```

The client is only registered for `orders:read`. The AS **must not grant** `orders:delete` merely because the client authenticated. If the token only carries `orders:read` yet the client sends `DELETE /orders/42`, the API must reject per policy (typically `403 Forbidden` or appropriate OAuth Bearer error). If the token is sent to Billing API while `aud` targets Orders API, Billing API must reject it as well.

### Reviewing common errors

| Mistake | Why is it dangerous/wrong? | Solution |
| --- | --- | --- |
| Treating `client_id` as login proof. | A public ID does not prove client ownership. | Mandate a valid authentication method for confidential clients. |
| Putting secrets into SPAs or mobile apps. | Users or attackers can extract the secret. | Use appropriate public-client flows or keep credentials on a backend. |
| Accepting tokens solely because signature is valid. | Token may have wrong issuer, audience, type, or scope. | Validate all claims and policies at the Resource Server. |
| Sending a client assertion as an API access token. | Assertions authenticate the client to the AS; they carry no API access contract. | Use access tokens issued by the AS for the Resource Server. |
| Using M2M tokens to identify "current human user." | Application tokens do not prove a human login session. | Use proper user delegation context. |
| Sharing credentials across all environments and services. | One leaked secret has wide impact and complicates auditing and revocation. | Separate clients/credentials by environment, responsibility, and permissions. |
| Letting token endpoint accept secrets over HTTP. | Secrets and access tokens can be eavesdropped. | Use HTTPS and verify TLS. |
| Rotating secrets after an incident and assuming all tokens died. | Already-issued tokens may stay valid until expiry. | Plan handling of active tokens, revocation/introspection, and TTLs. |

## 10. Self-Check Exercises

**Exercise 1.** `analytics-job` has a valid `client_id` but no secret, certificate, or assertion. The job requests `grant_type=client_credentials`. Should the AS issue a token?

**Exercise 2.** `billing-service` authenticated with `private_key_jwt` and requests a token with `scope=orders:read` even though it is only granted `billing:write`. Does successful authentication mean the requested scope should be granted?

**Exercise 3.** Orders API receives a JWT with a valid signature, right `iss`, unexpired, yet `aud = api://inventory`. Should the API return data?

**Exercise 4.** A JWT access token leaks. Operations rotates the client secret, yet the JWT remains valid for 10 minutes. What else needs checking?

**Exercise 5.** Why does DPoP not automatically replace confidential client authentication, and why is deploying it at the AS without checks at the Resource Server insufficient to block bearer token replay?

**Suggested answers:**

1. **No.** Client Credentials grant requires a confidential client authenticated per registration and permitted to use the grant.
2. **No.** Scopes and resources must be authorized by the AS independently of authentication.
3. **No.** The JWT's audience is not intended for Orders API.
4. Determine whether the token is still trusted by the API, revocation/introspection mechanisms, TTL, usage logs, and ability to block the credential/client/token. Rotating secrets does not automatically revoke old JWTs.
5. DPoP proves key possession for requests/tokens, yet confidential client identity and proof-token binding must be configured and validated in the right places; AS and Resource Server must coordinate verification.

## 11. Implementation Checklist

- [ ] Choose the right flow: Client Credentials for application permissions; Authorization Code + PKCE for appropriate user-interactive scenarios.
- [ ] Register `client_id`, client authentication method, grant types, scopes, and resources/audiences explicitly at the AS.
- [ ] Use a secret manager or protected private keys/certificates; keep secrets out of frontends, Git, logs, or shared shell commands.
- [ ] Use HTTPS, verify TLS, and never pass client credentials or tokens in URLs/query strings.
- [ ] Token endpoint authenticates clients and **checks granted permissions**, never issuing permissions beyond registration.
- [ ] Resource Server validates issuer, audience, expiration, token type, scope, and resource permissions.
- [ ] Cache tokens with bounds, renew before expiry; never assume Client Credentials grant returns a refresh token.
- [ ] Maintain plans for credential rotation, handling active tokens, leak/replay alerts, and permission revocation.
- [ ] Test clients with wrong secrets/keys/certificates, disallowed grants, excessive scopes, wrong-audience tokens, and expired tokens.

## Foundational Documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `2.3` (client authentication), `4.4` (Client Credentials grant), `5` (token responses/errors).
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** metadata endpoints and supported token endpoint authentication methods.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** how to use JWT assertions.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspecting opaque access tokens and status fields.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and sender-constrained tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting access tokens for specific resources.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** structure and validation of JWT access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** tokens bound to proof of key possession.

**Remember:** Client credential authentication lets the Authorization Server know **which application is requesting a token**. The Client Credentials grant allows that application to request **its own application permissions** when authorized by the AS. Issued access tokens must still be verified by the Resource Server for **issuer, audience, expiration, scope, token type, and data permissions**. Protecting credentials and designing token lifecycles are indispensable to preventing unauthorized access when credentials or bearer tokens are stolen.
