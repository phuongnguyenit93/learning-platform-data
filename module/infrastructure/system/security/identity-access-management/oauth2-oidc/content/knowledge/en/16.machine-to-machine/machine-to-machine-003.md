# Client Authentication and Obtaining an Access Token

In a **machine-to-machine (M2M)** model, one service needs to call another service's API without a user directly logging in. For example, an invoicing service calls an order API to retrieve data, or a background worker sends tasks to a storage service. OAuth 2.0 provides the **Client Credentials Grant** so the client can prove its own identity to the Authorization Server (AS) and request an access token representing the client's permissions.

In this flow, client authentication and authorization are two separate steps. Client authentication answers "which service is requesting a token?"; authorization policy answers "what is that service allowed to do, on which API/resource?". Successful client authentication does not mean the client is granted all permissions. The AS must check the grant type, scope, resource, client status, and policy before issuing an access token.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, Client Credentials is how OAuth 2.0 is applied to background services and workloads. The module focuses on distinguishing OAuth authorization from OIDC user authentication while examining access tokens, scopes, token verification, and defenses against attacks. This lesson applies across all platforms and languages; examples do not depend on Java, Spring, or Spring Security.

## 1. When to use the Client Credentials Grant?

The Client Credentials Grant is appropriate when a confidential client needs to access resources using its own identity and permissions, rather than a user's identity.

Examples:

- An invoicing worker calls a payment API to create a transaction under service permissions.
- A data sync service calls a data warehouse API to write allowed records.
- A scheduler calls a reporting API to generate periodic reports.
- A workload in a cloud environment calls another workload's internal API.
- A backend service calls a device management API using a registered service account identity.

Do not use Client Credentials when you need to know who the end user is or need permissions granted on behalf of a specific user. When an interactive user is involved, the Authorization Code Flow with OIDC/OAuth and an appropriate delegation mechanism are typically needed. Client Credentials does not create user sessions, authenticate users, or issue ID tokens.

### Roles in the flow

| Component | Responsibility |
|---|---|
| Client / workload | Holds client credentials, sends token requests, and uses access tokens to call APIs |
| Authorization Server (AS) | Verifies the client, checks grant/scope/resource/policy, and issues access tokens |
| Resource Server (API) | Verifies access tokens, checks audience/scope/policy, and processes requests |
| Secret manager / KMS / HSM | Protects secrets or private keys used for client authentication |
| Workload identity platform (if present) | Issues or binds workload identities to short-lived credentials |

## 2. How does client authentication differ from user authentication?

In M2M, the client authenticates using workload credentials such as a client secret, a private-key signature, or a TLS certificate. That credential proves which client is calling the token endpoint. It does not prove a specific user is operating.

| Aspect | Client authentication | User authentication |
|---|---|---|
| Principal | Application, service, or workload | End user |
| Credential | Secret, private key/JWT assertion, client certificate, or workload identity | Password, passkey, MFA, SSO, or other user methods |
| Common endpoint | Token endpoint | Authorization endpoint / OP |
| Result | Access token with client permissions | OIDC authentication result, usually with an ID token |
| Interactive consent? | Typically no; permissions are governed via client registration/policy | May involve user consent or administrator consent |
| User session? | No | May create an application session after verifying the ID token |

Do not put user passwords into the Client Credentials Grant. Do not use a shared service credential to impersonate users. If an API needs to audit which user initiated a task, the application must pass user context through a separately designed and verified mechanism; do not self-attach a `user_id` declared by the client and treat it as an authenticated identity.

## 3. Registering a confidential client

Before requesting tokens, the client must be registered at the AS. The registration defines at a minimum:

- A unique `client_id` within the AS.
- Allowed grant types, including `client_credentials` if the client needs it.
- Accepted client authentication method.
- Maximum scopes the client is allowed to request.
- Resources/audiences the client is permitted to access.
- Registered public key or certificate if using asymmetric/mTLS methods.
- Token lifetime policies, sender constraints, rate limits, and client status.
- Service owner, environment, purpose, and revocation procedure.

Client Credentials is meant for **confidential clients** capable of keeping credentials secure. Do not embed client secrets in mobile apps, SPAs, JavaScript code downloaded to browsers, repositories, or artifacts distributed to users. Those components cannot protect long-term secrets against someone controlling the device or runtime.

Each workload should have its own client registration per application, environment, and permission level. Avoid sharing one client ID/secret across all services because it makes scoping permissions, tracing activity, and revoking a compromised component difficult.

## 4. Client authentication methods

OAuth 2.0 supports multiple ways for a client to prove its identity at the token endpoint. The AS and client must agree on the method in the client registration; the client cannot switch methods merely by altering the request.

| Method | Mechanism | When appropriate | Security considerations |
|---|---|---|---|
| `client_secret_basic` | Sends `client_id` and `client_secret` via HTTP Basic over TLS | Broad compatibility, simple deployment | Secret must have high entropy, be stored in a secret manager, and rotated periodically |
| `client_secret_post` | Sends `client_id` and `client_secret` in the form body | Use only when required by AS/client and better options are unsupported | Easily exposed in logs/body captures; never place credentials in URLs |
| `private_key_jwt` | Client signs a JWT assertion with a private key; AS verifies with a registered public key | Workloads needing asymmetric auth and avoiding shared symmetric secrets | Protect private key, bound assertion lifetime, use `jti` against replay |
| `client_secret_jwt` | Client signs a JWT assertion using a shared secret | Environments already using secrets where AS supports this method | Must still protect shared secret; assertion needs short lifetime and replay protection |
| `tls_client_auth` | Client proves identity using a TLS certificate issued by a trusted CA | Systems with PKI/certificate management | Manage issuance, renewal, revocation, and certificate-to-client mapping |
| `self_signed_tls_client_auth` | Client uses a self-signed certificate; public key/certificate is pre-registered | Environments able to manage public keys directly | Strictly register and rotate certificates; protect private key |

`none` is a method for public clients in suitable contexts, not a choice for authenticating a confidential workload using Client Credentials. For M2M, the AS requires an explicit way to verify the client.

### 4.1. `client_secret_basic`

The AS and client register a client ID and secret. The client sends credentials in the HTTP Basic Authorization header over HTTPS. Per OAuth rules, values are URL form-encoded before creating the Basic credential; do not concatenate raw strings if values contain special characters.

Illustrative header example:

```http
Authorization: Basic BASE64_OF_FORM_ENCODED_CLIENT_CREDENTIALS
```

Do not write this header to logs, traces, APM, or error messages. Base64 is encoding, not security encryption; TLS and secret protection remain mandatory.

### 4.2. `private_key_jwt`

With `private_key_jwt`, the client creates a JWT assertion and signs it with its private key. The AS uses the registered public key to verify the signature. The token endpoint request contains:

- `client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer`.
- `client_assertion` as the signed JWT.
- `client_id` identifying the client per AS requirements.

A JWT assertion typically includes these claims:

| Claim | Purpose |
|---|---|
| `iss` | Client ID of the client issuing the assertion |
| `sub` | Client ID represented by the assertion |
| `aud` | Token endpoint or audience specified by the AS in registration |
| `exp` | Assertion expiration time; must be very short |
| `iat` | Time the assertion was created |
| `jti` | Unique ID to detect replayed assertions |

Conceptual payload example:

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://id.example.org/oauth2/token",
  "iat": 1796374800,
  "exp": 1796374860,
  "jti": "one-time-random-assertion-id"
}
```

This is an illustrative payload only, not a usable assertion. The assertion must be signed with an algorithm and key accepted by the AS. `aud` must match the AS rules exactly; do not guess the audience or share one audience across multiple authorization servers. The AS should store/check `jti` during the assertion's acceptance window to prevent replay.

Private keys must not be stored in source code, container images, or broadly readable configuration variables. Use KMS/HSM or a workload identity capable of signing without exporting the private key from the protected boundary. If a key is compromised, revoke the key registration and issue a new key via emergency procedures.

### 4.3. Mutual TLS client authentication

With mTLS, the client presents a certificate during the TLS handshake. The AS validates the certificate and maps it to a registered client. Certificates must undergo lifecycle management: issuance, renewal, rotation, revocation, and distribution to the right workload.

Authenticating a client with mTLS at the token endpoint alone does not automatically bind the access token to the certificate. If protection against stolen bearer tokens being replayed is needed, the AS can issue **certificate-bound access tokens** under the mTLS profile. The resource server must check certificate proof on the API connection and match its thumbprint against the `cnf` claim in the token. If the token is not bound this way, anyone holding the bearer token can still use it within its bearer scope.

## 5. How does the Client Credentials Grant work?

Basic flow:

1. The workload retrieves credentials from a secret manager, KMS/HSM, or workload identity platform.
2. The client establishes a TLS connection to the AS token endpoint.
3. The client authenticates using its registered method.
4. The client sends `grant_type=client_credentials` along with scope and resource/audience if required.
5. The AS verifies the client, grant type, scope, resource, and policy.
6. The AS issues an access token with granted permissions and an appropriate lifetime.
7. The client calls the API using the access token.
8. The resource server verifies the token and checks permissions before executing the operation.
9. When the token is about to expire, the client requests a new access token at the token endpoint via the Client Credentials Grant.

```mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>W: Retrieve credential from secure store
    W->>AS: POST /token + client authentication + grant_type=client_credentials
    AS->>AS: Verify client and apply scope/resource policy
    AS-->>W: access_token, token_type, expires_in, scope (if needed)
    W->>API: API request with access token
    API->>API: Verify token, audience, scope, and policy
    API-->>W: API result
    Note over W,AS: When a new token is needed, the client performs a new token request
```

This flow has no redirect URI, authorization code, `state`, `nonce`, ID token, or user session. If a system requires any of those components to authenticate a user, re-evaluate the grant type selection.

## 6. Sending the token request

The example below uses `client_secret_basic`. The client authenticates via HTTP Basic and sends the grant and scopes in the form body:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic BASE64_OF_FORM_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read%20inventory.read
```

If the AS supports it and the client needs to specify a resource, the `resource` parameter per RFC 8707 can be sent:

```text
grant_type=client_credentials
scope=orders.read
resource=https://api.example.org/orders
```

`resource` identifies the resource server the client wants a token for; the AS must still check whether the resource is within the client's allowed scope. Do not supply arbitrary URLs to make the AS issue tokens for unregistered APIs.

### Request with `private_key_jwt`

Condensed form body example:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
scope=invoices.write&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=SIGNED_CLIENT_ASSERTION
```

Do not put assertions in URLs or logs. Assertions must be freshly generated per request or per AS policy, with a unique `jti`, short expiration, and exact token endpoint audience.

## 7. Token response and usage

If the client is authenticated and policy permits, the AS returns a token response. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "REDACTED_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read inventory.read"
}
```

Key fields:

| Field | Meaning |
|---|---|
| `access_token` | Credential the client sends to the resource server |
| `token_type` | How to present the token when calling the API; e.g., `Bearer` |
| `expires_in` | Remaining lifetime in seconds per the response |
| `scope` | Actual granted scopes if required to be returned per OAuth rules |

Clients must not assume the access token is a JWT. A token may be an opaque string; the client typically just passes the token to the API and does not decode it to make authorization decisions. If the token is a JWT, the resource server is the party that verifies it against its audience and policy.

### Client Credentials does not return an ID token

Client Credentials is an OAuth 2.0 grant for client permissions, not an OIDC user authentication flow. The token response does not need an ID token and the client should not request the `openid` scope to turn this grant into a user login. If user identity is required, use an appropriate user authentication flow and keep user/service contexts distinct.

### Refresh tokens are usually not issued

Per OAuth 2.0, the AS **should not** issue a refresh token for the Client Credentials Grant. When an access token is about to expire, the client typically sends a new token request using its client authentication and the `client_credentials` grant. Do not build a refresh token loop as if it were mandatory for M2M. If a provider exhibits extended behavior, understand its specific policies and risks.

## 8. Scopes and the principle of least privilege

Scopes describe the group of permissions the client requests. The AS may grant all, a subset, or reject the request based on client registration and policy. Scopes should be specific to the API and action.

Examples:

| Scope | Intended meaning |
|---|---|
| `orders.read` | Read authorized orders |
| `orders.create` | Create orders |
| `orders.cancel` | Cancel orders per policy |
| `inventory.read` | Read inventory |
| `inventory.adjust` | Adjust inventory |
| `invoices.write` | Create or update invoices per API contract |

Do not grant `admin`, `full_access`, or broad administrative privileges to a worker merely for configuration convenience. Separate clients by workload and required permissions. If a service only reads orders, do not grant permissions to cancel orders or adjust inventory.

Scopes are not necessarily sufficient to decide every operation. A resource server may also need to check tenant, data region, resource state, time, inter-service relationships, and business policies. A client-authenticating token does not make the client the owner of all resources.

## 9. Verifying access tokens at the Resource Server

A client receiving a token does not decide whether the token is valid for an API. The resource server must verify it based on token type and AS configuration.

### If the access token is a JWT

The resource server must check at a minimum:

- Signature using a trusted key of the right issuer, with an algorithm on the allowlist.
- `iss` matches the configured authorization server.
- `aud` contains the identifier of the API/resource server receiving the token.
- `exp` has not expired, along with other time claims if required by the profile.
- Scopes/permissions are sufficient for the endpoint and action.
- Client identity claims such as `client_id` or `azp` per the token profile in use.
- Sender constraint if the token is mTLS-bound or DPoP-bound.

### If the access token is opaque

The resource server can use OAuth Token Introspection to ask the AS about token status, client, scope, audience, and expiration. The resource server must authenticate to the introspection endpoint per configuration. Introspection results can be cached within policy limits, though caching delays when revocations take effect.

Do not accept tokens merely because the request comes from an internal network or a familiar IP address. An internal network does not replace token verification and authorization.

## 10. Protecting workload credentials

Client credentials are high value because they can be used to request new access tokens. Protecting credentials is just as critical as protecting access tokens.

### For client secrets

- Generate random secrets with sufficient entropy, separate per client/environment.
- Store in a secret manager or dedicated credential management system.
- Only workloads that need them may read them; apply least privilege and auditing.
- Do not hard-code, commit to Git, write to logs, or bake into container images.
- Do not send via query strings or URLs.
- Rotate periodically and immediately on suspected exposure; provide a transition overlap if the AS supports two concurrent credentials.
- Revoke the old secret after confirming the workload is using the new secret.

### For private keys

- Prefer signing inside KMS/HSM when appropriate so private keys never leave the protected boundary.
- Restrict which principals can invoke signing operations and key scopes.
- Register public keys with the correct client and track `kid`/certificates.
- Rotate keys on a schedule, supporting overlap and emergency revocation.
- Do not share the same private key across unrelated workloads.

### For mTLS certificates

- Issue certificates to the exact workload and client identifier.
- Automate renewal prior to expiration.
- Track certificate revocation, replacement, and distribution.
- Protect certificate private keys from unauthorized access.
- Verify whether proxies/load balancers forward client certificate proof securely; never trust headers arbitrarily set by external clients.

## 11. Workload identity and short-lived credentials

In cloud or container orchestration platforms, workloads can receive an identity from the runtime environment instead of holding a long-lived static secret. An identity provider can issue short-lived assertions, or the platform can federate workload identity with the AS to obtain access tokens.

Common benefits:

- Reduces static secrets sitting in configs and pipelines.
- Ties credentials to workloads, service accounts, namespaces, or cloud roles.
- Enables automated issuance, renewal, and revocation of identities.
- Simplifies auditing which workload requested a token.

However, workload identity is not inherently safe if metadata endpoints, service account tokens, node credentials, or workload permissions are compromised. Bind audience, subject, issuer, lifetime, and runtime environment; never accept an assertion solely because it was issued by an internal system.

## 12. Caching access tokens and obtaining new tokens

Client Credentials typically acquires new tokens via a token request rather than a refresh token. To reduce load on the AS, the client can cache access tokens in memory under a context key containing:

- Client identity and issuer.
- Target resource/audience.
- Actual granted scope set.
- Sender constraint type or bound certificate/key, if any.
- Other policy factors affecting the token.

Clients only reuse tokens for requests matching the audience and scopes. Do not use a token issued for an orders API to call a payments API. Do not share workload A's token with workload B merely because both can read the same API.

Stop using a token slightly before `expires_in` by a small buffer to account for clock skew and network latency. When multiple concurrent requests need a new token, use single-flight/locking to avoid a burst of requests fetching tokens simultaneously. When the AS experiences transient errors, apply timeouts, retries with backoff and jitter; never retry indefinitely or log credentials.

Do not cache tokens beyond `exp`, and do not use expired tokens just because an internal API "seems to still accept them." If a token is revoked or the client is disabled, local caches might not know immediately; use short TTLs and status refresh mechanisms aligned with risk.

## 13. Sender-constrained tokens for M2M

A Bearer access token can be used by any party in possession of it. If stolen, an attacker can replay it while it remains valid. For high-risk workloads, consider sender-constrained tokens:

- **mTLS-bound access token:** the token is bound to the client certificate; the resource server checks the connection's certificate and the corresponding `cnf` claim.
- **DPoP-bound access token:** the token is bound to the client's public key; the client creates a proof for each request and the resource server verifies the proof per the DPoP profile.

Sender constraint reduces the value of a standalone stolen token, but does not prevent an attacker who compromises the private key, certificate, or workload runtime itself. Both tokens and keys/proof material must be protected.

## 14. Service-to-service authorization and auditing

The resource server should clearly identify which service principal is calling the API and record actions with the client identity. If the API needs to distinguish the user who initiated a job from the service executing it, keep two separate contexts:

- **Actor/workload:** the service directly sending the request and authenticated via the M2M access token.
- **Initiating user (if any):** the user who initiated the task, authenticated via a separate trusted mechanism and passed only under a verified contract.

Do not let clients attach `X-User-Id` or `X-Role` and have the API trust them immediately. If actor context must be propagated, use token exchange, delegated authorization, or a verified assertion mechanism with clear audience, issuer, lifetime, and policy. A Client Credentials access token defaults to representing the client, not a user.

Audit logs should record client identity, audience/resource, scope, endpoint, outcome, correlation ID, and timestamp. Never log secrets, private keys, full assertions, or access tokens. Logs must be sufficient for traceability without becoming a credential store.

## 15. Common mistakes and fixes

| Mistake | Cause/consequence | Fix |
|---|---|---|
| Using Client Credentials for user login | Missing user identity/ID token; wrong permission context | Use an appropriate interactive OIDC flow when a user is needed |
| Sharing one client secret across multiple services | One credential leak impacts multiple workloads | Separate client identities and credentials by workload/environment |
| Placing secrets in source or images | Credentials can be copied from repositories/artifacts | Secret manager, KMS/HSM, and least privilege |
| Sending secrets in URLs | URLs commonly appear in logs, history, and telemetry | Use client authentication at the token endpoint over TLS |
| Treating successful client auth as full authorization | Client may receive excessive permissions | AS checks scope/resource/policy; API checks every request |
| Requesting overly broad scopes | Increases impact when credentials/tokens leak | Least privilege and action-based scope separation |
| Skipping audience validation at the API | Tokens meant for another API are accepted | Verify `aud` matches the resource server |
| Decoding a JWT and trusting the payload | Payload may be tampered or token unverified | Verify signature/issuer/audience/expiration before trusting claims |
| Assuming every token is a JWT | Client/API mishandles opaque tokens | Follow the AS's token format and introspection policy |
| Defaulting to refresh tokens for Client Credentials | Increases persistent credentials and mismatches grant expectations | Request a new access token via client authentication when needed |
| Failing to rotate secrets/keys/certificates | Exposed credentials can persist long-term | Scheduled rotation, auditing, and emergency revocation |
| Missing replay protection for client assertions | Intercepted assertions can be reused | Unique `jti`, short `exp`, and replay detection |
| Using bearer tokens for every workload | Stolen tokens can be replayed | Consider mTLS/DPoP sender constraints |
| Unbounded retries to the token endpoint | AS outages trigger cascading load | Timeouts, backoff, jitter, circuit breaker, and rate limits |
| Trusting self-sent user headers from services | Spoofing of users or permissions | Verify actor context via a separate trusted mechanism |

## 16. Complete example: worker reading order data

A reporting worker needs to read orders from an API. The worker has client registration `report-worker`, is allowed only Client Credentials and scope `orders.read`. The AS issues tokens for audience `https://api.example.org/orders`.

```text
Client registration:
  client_id: report-worker
  grant_types: client_credentials
  token_endpoint_auth_method: private_key_jwt
  allowed_scopes: orders.read
  allowed_resources: https://api.example.org/orders

Token request:
  grant_type=client_credentials
  scope=orders.read
  resource=https://api.example.org/orders
  client_assertion_type=...
  client_assertion=SIGNED_ASSERTION

API request:
  Authorization: Bearer ACCESS_TOKEN

Resource Server checks:
  signature / introspection result
  issuer = trusted AS
  audience = https://api.example.org/orders
  scope contains orders.read
  client identity = report-worker (according to token profile)
  token is not expired or revoked under the configured policy
```

If the worker tries to call the payment API, the audience does not match and the API must reject it. If the worker tries `orders.cancel`, the scope is insufficient and the API must reject it. If the private key is compromised, the operations team revokes the key registration, stops issuing tokens for the client, and evaluates generated tokens/activity.

## 17. M2M implementation checklist

- Does the client genuinely need a service identity rather than a user identity?
- Is the client a confidential client able to keep credentials secure?
- Does each workload/environment have its own client registration?
- Is the grant type strictly restricted to `client_credentials`?
- Is the client authentication method explicitly registered and used over TLS?
- Are secrets/private keys/certificates kept in a secure vault with restricted access and auditing?
- Are credential rotation schedules and emergency revocation procedures in place?
- Are scopes minimal and separated by action?
- Are resources/audiences restricted to the target API?
- Does the AS issue the exact scope set and token lifetime?
- Do clients handle opaque/JWT tokens per contract without wrong format assumptions?
- Does the resource server verify issuer, audience, signature/status, expiration, scopes, and sender constraints?
- Are tokens cached by client/resource/scope with safety buffers and stampede protection?
- Does the client request a new token instead of assuming refresh tokens in Client Credentials?
- Are timeouts, backoff, rate limits, and AS error handling implemented?
- Do audit logs identify the workload without recording credentials/tokens?
- If user context exists, is it passed and verified separately rather than spoofed via headers?
- Have wrong secrets, disabled clients, excess scopes, wrong audiences, expired tokens, assertion replays, and key rotations been tested?

## 18. Standard references

- **OAuth 2.0 – RFC 6749:** Client Credentials Grant, client authentication, and token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting clients, tokens, and grants in modern deployments.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** client authentication using mTLS and certificate-bound tokens.
- **OAuth 2.0 JWT Profile for Client Authentication – RFC 7523:** JWT bearer assertions and JWT client authentication.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** `resource` parameter to explicitly specify the resource server.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking the status of opaque access tokens.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking tokens at the authorization server.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** binding tokens to client keys with per-request proofs.

The Client Credentials Grant enables a workload to prove its own identity and obtain an access token with bounded permissions. Secure design requires separate client registrations, choosing a suitable authentication method, protecting credentials, requesting minimal scopes/resources, and having the resource server verify tokens before executing operations. When user identity is needed, use an authorization/authentication mechanism with explicit user context rather than misattributing service permissions as user permissions.
