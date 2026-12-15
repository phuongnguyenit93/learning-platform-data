# Issuing Tokens with Service Credentials

## 1. The Service-to-Service Problem: How Does a Service Obtain Permission to Call an API?

In a multi-service system, not every request has a directly logged-in user. For example, `billing-service` runs a scheduled reconciliation job and needs to call `ledger-api` to post journal entries; `inventory-service` needs to update stock counts on `warehouse-api`; a worker consuming messages from a queue needs to send results to a reporting service.

These services must prove their **workload/service identity** and be granted permissions on the target API. OAuth 2.0 provides the **Client Credentials Grant**: a confidential client authenticates with the Authorization Server (AS), and the AS issues an **access token** to access the authorized resources.

It is important to separate two questions:

- **Authentication:** which service is requesting the token, and what evidence does the AS rely on to trust that service?
- **Authorization:** which APIs is that service allowed to request tokens for, which operations may it perform, and for how long?

Knowing `client_id` and authenticating the service does not mean the service has full system-wide privileges. Access tokens must be bounded by audience, scopes/permissions, lifetime, and resource server policies.

**Lesson objectives:** understand how to issue tokens using service credentials, distinguish client authentication methods, execute a token request flow, verify tokens at the target API, manage credential/token lifecycles, and prevent token theft or replay risks.

## 2. Core Components and Terminology

| Component / Term | Role in the System | Example |
| --- | --- | --- |
| **OAuth client** | Service requesting an access token from the AS | `billing-service` |
| **Client identifier (`client_id`)** | Public identifier registered by the AS for the client | `billing-prod` |
| **Client credential** | Proof the client uses to authenticate with the AS | Client secret, private key signing an assertion, mTLS certificate, or workload identity proof |
| **Authorization Server (AS)** | Authenticates the client, checks policies, and issues tokens | `https://login.example.test` |
| **Token endpoint** | AS endpoint receiving token requests | `/oauth2/token` |
| **Access token** | Issued credential used to access the target API | JWT access token or opaque access token |
| **Resource server** | API validating the token, audience, permissions, and executing business logic | `ledger-api` |
| **Audience (`aud`)** | Intended recipient/resource for the token | `api://ledger` |
| **Scope** | Permission scope granted by the AS | `ledger:entry:create` |
| **Principal/subject** | Identity represented by the token | Service principal; typically without an end user |

A single service can act as both a **resource server** when receiving requests and an **OAuth client** when calling other APIs. Each role has its own credentials, audience, and validation policies; never assume an inbound access token can be reused as an outbound token.

In OAuth 2.0, *client credentials* is both a **grant type** and a general term for client authentication credentials. Keep them distinct:

- `grant_type=client_credentials` describes the **authorization basis**: the client uses its own registered permissions to request an access token without per-request user consent.
- `client_secret_basic`, `private_key_jwt`, or mTLS describes **how the client authenticates with the token endpoint**. A single grant can use various client authentication methods if the AS supports them.
- **Access token** is the issuance output used at the resource server. It is not synonymous with client secret, private key, or client assertion.

## 3. Token Issuance Process with the Client Credentials Grant

### 3.1. Prerequisites Before Calling the Token Endpoint

Before a service requests a token, operations or the IAM system must configure:

1. Register the OAuth client with the AS, assign a `client_id`, and configure the allowed client authentication method.
2. Provision or bind authentication proof: secret, private key, mTLS certificate, or workload identity depending on the platform.
3. Define which **resources/audiences** the service is permitted to request tokens for.
4. Restrict maximum scopes and permissions to business responsibilities; for instance, `billing-prod` may only write to the ledger within approved boundaries.
5. Configure the resource server to trust the exact issuer, algorithms/keys or introspection endpoint, and validate the audience.
6. Ensure HTTPS, credential management, secure logging, token lifetimes, and rotation/revocation policies.

`client_id` is not a secret. **Client secrets and private keys are secrets**; losing them allows an attacker to request new access tokens under the service's identity, even after all existing access tokens have expired.

### 3.2. Issuance Flow

```mermaid
sequenceDiagram
    participant S as Billing service (OAuth client)
    participant AS as Authorization Server
    participant R as Ledger API (resource server)
    S->>AS: POST /token, grant_type=client_credentials
    Note over S,AS: Client authenticates via secret / private_key_jwt / mTLS
    AS->>AS: Verify credentials, client policy, audience, and scope
    AS-->>S: access_token, token_type, expires_in, scope
    S->>R: POST /entries, Authorization: Bearer access_token
    R->>R: Verify issuer, audience, expiry, scope, and business rules
    R-->>S: 201 Created or authorization error
```

Responsibilities are clearly separated across steps:

- **AS authenticates the client**: verifies credentials and client status, and constrains permissions according to AS configuration.
- **AS issues the token**: generates an access token with the appropriate audience/scope/lifetime, or returns an error if the client is not authorized.
- **Client uses the token**: places the access token in the HTTP header sent to the target API, typically `Authorization: Bearer <access-token>`.
- **Target API validates the token and authorizes**: never trust a client's self-assertion that a token came from the AS; the API must validate according to its own trust contract.

If a token was issued only to call the Ledger API, another service such as the Payments API must not accept it unless the audience and policy explicitly permit it.

### 3.3. HTTP Request Example with Client Secret

```http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64-of-url-encoded-client-id-and-secret>

grant_type=client_credentials&scope=ledger%3Aentry%3Acreate&resource=https%3A%2F%2Fapi.example.test%2Fledger
```

In this example:

- `Authorization: Basic ...` is **client authentication**. RFC 6749 Section 2.3.1 requires encoding `client_id` and `client_secret` per `application/x-www-form-urlencoded` before concatenating them into HTTP Basic as specified; Base64 is merely a representation encoding, **not security encryption**. HTTPS is mandatory.
- `grant_type=client_credentials` asks the AS to issue a token based on the client's own permissions.
- `scope=ledger:entry:create` requests a permission scope. The AS may narrow or reject it based on policy.
- `resource=https://api.example.test/ledger` is an example of **Resource Indicators** per RFC 8707, meaningful only when supported by the AS. Many AS implementations use other audience configuration parameters; do not assume a vendor parameter is a universal standard.

Illustrative success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "ledger:entry:create"
}
```

`expires_in=600` means 600 seconds from the time of response, not a guarantee that the token will remain valid for the full 600 seconds in every scenario: the AS may still invalidate it, and parties must account for clock skew, network latency, and processing time. Specific response fields depend on the AS/profile. Per RFC 6749, **the AS SHOULD NOT issue a refresh token for the Client Credentials Grant**; services normally request a new access token using their own credentials when needed.

### 3.4. Example Call to the Resource Server

```http
POST /ledger/entries HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-issued-for-ledger>
Content-Type: application/json
Idempotency-Key: example-operation-42

{
  "externalReference": "invoice-42",
  "amount": 125000,
  "currency": "VND"
}
```

`Idempotency-Key` is an example of a **business-level** mechanism to prevent duplicate processing on retries; it is not a mandatory OAuth 2.0 field. The token only proves permission to request the operation, not that the journal entry is valid or permitted under all financial rules.

## 4. Choosing a Service Authentication Method at the Token Endpoint

Client authentication methods have different operational characteristics. They can all be paired with the same `grant_type=client_credentials`.

| Client Auth Method | Proof Sent to AS | Advantages | Security Considerations |
| --- | --- | --- | --- |
| **Shared secret (`client_secret_basic`)** | Client ID + secret via HTTP Basic over TLS | Easy to implement, widely supported by ASs | Symmetric secret easily leaks if committed to repos, configs, logs, command history; requires secret manager and rotation |
| **Client secret in form body (`client_secret_post`)** | `client_id`/`client_secret` in form body | Compatible with ASs that support it | Generally less preferred than HTTP Basic; body can also be logged, must use TLS |
| **Signed client assertion (`private_key_jwt`)** | JWT signed by the service with its private key, verified by AS with public key | No shared symmetric secret; fits asymmetric key management | Protect private key, limit assertion TTL, verify audience and prevent `jti` replay |
| **Mutual TLS client authentication** | Client certificate during TLS handshake | Identity bound to key and certificate; can combine with mTLS token binding | Requires PKI, chain validation, certificate policy, expiry/revocation, and rotation |
| **Workload identity federation** | Proof from the runtime platform, e.g., environment-issued token | Reduces long-lived secrets; leverages machine/pod/workload identity | AS must trust exact issuer/audience/subject and exchange under a specific contract |
| **Managed identity** | Workload recognition mechanism provided by the platform | No static credentials distributed by application | Integration and resource scope are provider-dependent; requires workload binding |

**No method automatically grants permissions to a service.** After authentication, the AS must still evaluate whether the client is allowed to request a token for that audience/scope. Conversely, a workload with a service account recognized by Kubernetes or a cloud provider does not mean any arbitrary resource server trusts it by default.

### 4.1. Client Secret: Simple but Requires Strict Management

With a secret, both sides (the service and the AS) share the same secret. Practices should include: generating from a sufficiently strong random source, storing in a secret manager, granting least-privilege read access to the workload, transmitting over TLS, and supporting safe rotation. Avoid sharing secrets across multiple services or across `dev/staging/prod` environments: if a secret leaks, isolation and revocation become difficult.

A common misconfiguration is storing:

```yaml
# INSECURE example, never store real secrets in Git configuration files.
oauth:
  client-id: billing-prod
  client-secret: hardcoded-production-secret
```

Instead, the application loads the secret through environment injection or a secret manager with valid access policies; in some architectures, you can migrate to private keys, mTLS, or workload federation to reduce the need for long-lived credentials.

Do not place client secrets in query strings, token endpoint URLs, tracing headers, debug logs, or error messages. If using an HTTP library, check its logging settings because some libraries log the `Authorization` header when debug mode is enabled.

### 4.2. Private Key JWT: The Service Signs an Assertion to Prove Key Possession

In the `private_key_jwt` model, the AS stores or retrieves a trusted public key bound to the client; the service uses its private key to sign a short-lived **client assertion JWT**. That JWT is used to **authenticate the service with the token endpoint**, not as the access token sent to the Ledger API.

Illustrative assertion payload:

```json
{
  "iss": "billing-prod",
  "sub": "billing-prod",
  "aud": "https://login.example.test/oauth2/token",
  "iat": 1795000000,
  "exp": 1795000060,
  "jti": "assertion-unique-4f2b"
}
```

In the common pattern, `iss` and `sub` both represent `client_id`, `aud` is the token endpoint or a value specified by the AS, `exp` must be short, and `jti` helps the AS detect replayed assertions. The AS must verify the signature, allowed algorithms, key matching the client, audience, expiration, ID, and anti-replay policy. Exact fields follow RFC 7523 and the AS contract.

Illustrative request (abbreviated form body):

```text
grant_type=client_credentials
client_id=billing-prod
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=<signed-short-lived-jwt>
scope=ledger:entry:create
```

`client_id` in the example may be required to locate the client, depending on the profile/AS. The `client_assertion` value is only client authentication proof; the token endpoint must still **issue a new access token** if the grant and scope are valid. Never forward the raw assertion to the Ledger API and treat it as an access token.

The private key must be protected in a KMS/HSM or appropriate keystore; keys have a lifecycle, key ID, secure public key distribution, rotation, and revocation mechanisms. A valid signature is not enough if the assertion is used at the wrong token endpoint or has expired.

### 4.3. Mutual TLS: Authenticating Workloads with Certificates

In **mTLS client authentication** (RFC 8705), the AS requires the client to present a certificate during the TLS handshake. The AS authenticates the client's identity based on the certificate and trust configuration, then evaluates authorization policy as usual. The certificate is part of client authentication at the *token endpoint*.

RFC 8705 also defines **certificate-bound access tokens**: the token contains information binding it to a client certificate; the resource server must verify that the API caller possesses the corresponding key/certificate. These are **two related but distinct capabilities**: using mTLS to authenticate at the token endpoint does not automatically ensure subsequent access tokens are certificate-bound if the AS does not issue tokens under the appropriate profile/token-binding.

You must account for certificate rotation, expiration, revocation, TLS-terminating proxies, and forwarding of certificate details. If a proxy terminates mTLS and forwards requests to a backend, verify the client identification model on the downstream hop and never blindly trust a certificate header sent directly by an Internet request.

### 4.4. Workload Identity Federation: Avoiding Static Secrets

In cloud or Kubernetes environments, a workload can obtain a short-lived platform-issued assertion (e.g., an OIDC token with its own issuer, audience, and subject), and use that assertion through a federation/exchange mechanism supported by the AS to obtain a token for the target API. This reduces the need to embed long-lived client secrets in container images or environment variables.

Only allow federation when the AS verifies the **exact issuer, audience, subject/workload, signature, expiration, and trust policy**. Do not trust “any valid OIDC token” or any service account in the cluster. Verification must bind to the identity of the exact authorized workload.

Some systems use RFC 8693 Token Exchange, others use client assertions or vendor-specific APIs. **Do not equate all federation with the `client_credentials` grant type**; the actual grant and exchange standard must follow the AS. Even when token acquisition mechanisms differ, the target API still requires an access token with the audience and permissions meant for it.

## 5. How Does the Client Credentials Grant Differ from User Login?

| Characteristic | Client Credentials Grant | Authorization Code + PKCE (Common User Flow) |
| --- | --- | --- |
| Initiating entity | Workload/service with its own identity | Application acting on behalf of an interactive user |
| Proof at the AS | Client authentication or workload credential | Authorization code bound to the authorization request; may include client authentication depending on client type |
| User session at token request time | Not required | Typically originates from user login/consent |
| `sub` in access token | Typically the client/service principal per AS profile | Typically the user subject |
| How permissions are determined | Service policy, scope, resource, tenant | Permissions by user + client + resource |
| Refresh token | RFC 6749 recommends the AS not issue one for client credentials | May be issued depending on policy and application type |
| Suitable use cases | Batch workers, cron jobs, backend-to-backend, service jobs | UI calling APIs on behalf of a user |

If the business requirement is “Orders calls Inventory **on behalf of Alice**”, using Orders' client credentials only proves Orders; it **does not automatically carry Alice's permissions or identity**. To preserve the delegation relationship, an approved delegated access/token exchange model is needed. Conversely, placing Alice's ID token into a cron job and calling it a service token uses the wrong token type.

OAuth 2.0 does not automatically imply OIDC: OIDC adds sign-in and ID tokens for clients, whereas **service-to-service authorization** usually only needs OAuth access tokens. Never use an ID token as a Bearer token on a business API.

## 6. Which Policies Does the AS Use to Decide Token Issuance?

A properly designed Authorization Server does not just validate credentials and issue a token. The AS must enforce **client policy**:

```text
Registered client: billing-prod
Authentication method: private_key_jwt
Trusted issuer: login.example.test
Allowed audience: api://ledger
Allowed scopes: ledger:entry:create, ledger:entry:read
Access token lifetime limit: 10 minutes
Environment/tenant: prod / tenant-01
```

When a service sends `scope=admin:*` or `resource=https://api.example.test/customers`, the AS must restrict to approved permissions or reject the request. Issuing a token with broad scopes/audiences simply because the client authenticated successfully is an **over-privileged issuance** bug.

A conceptual issuance algorithm:

```text
1. Receive token request over HTTPS and verify grant_type is permitted for the client.
2. Authenticate the client using the exact registered method; prevent assertion replay.
3. Verify client registration status, environment/tenant, and policy.
4. Determine requested resource/audience and check against the client's allowlist.
5. Check/narrow scopes to least privilege.
6. Select token format, issuer, audience, subject/client, scope, TTL, and binding.
7. Issue access token with trustworthy signing/introspection; log metadata safely.
8. Return token or corresponding error; never return secrets/private keys.
```

In multi-tenant systems, `client_id` is not proof of access to all tenants. The AS can restrict tenants when issuing tokens; the resource server still must verify object permissions per tenant or appropriate bindings. Do not accept an arbitrary `tenantId` from the client and treat the token as authorized for that tenant.

### 6.1. Illustrative JWT Access Token

If the AS selects the JWT Access Token Profile (RFC 9068), the payload can look like this illustration:

```json
{
  "iss": "https://login.example.test",
  "sub": "billing-prod",
  "aud": "api://ledger",
  "client_id": "billing-prod",
  "scope": "ledger:entry:create",
  "iat": 1795000000,
  "exp": 1795000600,
  "jti": "example-access-token-8d9c"
}
```

This is an **example payload** of an access token, not a signed JWT. In client credentials, `sub` typically represents the service/client; its exact meaning is defined by the AS/profile. Do not use it to assert that an end user is logged in.

With JWTs, the AS must sign the token with the right key; the API verifies the signature, issuer, audience, expiration, token type, and profile conditions. Per RFC 9068, JWT access tokens can be distinguished via the header `typ=at+jwt` (or equivalent profile representation) to reduce JWT type confusion.

With an **opaque access token**, token contents cannot be decoded by clients/backends into claims in a public format. The API uses introspection (RFC 7662) or an equivalent trusted mechanism to retrieve `active`, scope, audience, and necessary details. Never infer permissions from token length or leading characters.

## 7. How Must the Resource Server Verify the Token?

For example, the Ledger API receives `Authorization: Bearer ...`. A valid token must satisfy **both token validation and operation authorization**:

1. The token is passed via an accepted location/header, is syntactically valid, and has not leaked via URLs/logs.
2. For JWTs: valid signature by a trusted issuer key, allowed algorithm and JWT type; reject `alg=none` or arbitrary self-declared keys/JWKS URLs.
3. For opaque tokens: valid introspection or backend session check, `active=true`; handle caching and revocation status per policy.
4. `iss` matches the configured issuer; `aud` contains the Ledger API specifically, using **exact audience element matching**, not approximate substring checks.
5. `exp`, `nbf`, `iat`, or required time conditions are valid, with small controlled clock skew; token type is an access token.
6. Scope/permission covers the corresponding action, e.g., `ledger:entry:create`; the calling service is an authorized principal for the specific data/tenant.
7. If the token is sender-constrained, verify certificate binding or DPoP proof as designed—do not skip it just because the JWT has a valid signature.
8. Business logic may additionally require idempotency, rate limiting, validation, transaction boundaries, and auditing.

A Java **pseudocode** snippet illustrating the validation boundary:

```java
// Assume middleware validated the token against trusted issuer and audience.
VerifiedServicePrincipal principal = tokenVerifier.verify(
    request.bearerToken(),
    "https://login.example.test",
    "api://ledger"
);

if (!principal.hasScope("ledger:entry:create")) {
    throw new ForbiddenException("Insufficient scope");
}
if (!ledgerPolicy.mayCreateEntry(principal.clientId(), request.tenantId())) {
    throw new ForbiddenException("Service is not allowed for this tenant");
}

// Execute business logic, preventing duplicates via operation/idempotency key.
ledger.createEntry(request);
```

`VerifiedServicePrincipal`, `tokenVerifier`, and `ledgerPolicy` here are hypothetical components used to explain processing order. Validation must never be merely `JWT.decode(...)` or reading Base64URL; signature/introspection must be verified before using claims. If using Spring Security, configure the resource server validator and policies for issuer/audience/scope matching your system's AS.

### 7.1. Why Must Audience Be Checked?

Billing is issued a token with `aud=api://ledger`. If the Customer API also accepts this token merely because it shares the same issuer and has a valid signature, a token intended only for the ledger can be used at another API. This is **token substitution / cross-service audience confusion**.

A token having `scope=ledger:entry:create` is not enough for the Customer API to treat it as its own token; scope answers “which type of operation is allowed”, while audience answers “which resource is this token intended for”. Even if a resource server only receives tokens from a Gateway, it must still protect its call path and verify the exact identity context issued by the Gateway.

## 8. Lifecycle of Credentials and Access Tokens in a Service

There are **two distinct security assets**: client credentials used to **request new tokens**, and issued access tokens used to **call APIs**. They have different lifecycles, TTLs, and leak-response measures.

| Asset | Typical Lifetime | Action When Expired/Compromised |
| --- | --- | --- |
| Client secret | Determined by IAM policy, usually longer than access tokens | Rotate/revoke secret at the AS and update the workload; review tokens issued during the suspected window |
| Private key for client assertion | Follows key lifecycle and rotation mechanism | Revoke/remove trusted public key, issue new key, check impact on client assertions |
| mTLS client certificate | Follows certificate expiry and PKI policy | Renew/revoke cert, update trust store and workload |
| Short-lived workload assertion | Usually very short per platform | Request a new assertion from the trusted environment; never hardcode in images |
| Access token | Usually short-lived and announced by AS via `expires_in`/`exp` | Request a new token before expiry, handle 401/revocation, never use expired tokens |
| Refresh token | Should not be the default tool for client credentials | If not issued by AS, client re-authenticates to get a new access token |

### 8.1. Sensible Token Caching and Renewal

A service does not need to request a token before **every** API request if the access token is still valid. Cache under an exact key comprising AS/issuer, client, audience/resource, scope, tenant, and binding/certificate if applicable; never use a cached token from one API for another API.

Practical procedure:

```text
cacheKey = (issuer, clientId, audience, scopes, tenant, binding)
token = cache[cacheKey]

if token exists and token.remainingLifetime > safetyMargin:
    use token
else:
    synchronize refresh for cacheKey
    request new access token from AS
    validate token response and token type
    cache with effective expiry and safetyMargin
    use new token
```

`safetyMargin` is a small buffer tuned to TTL and clock skew; there is no single fixed value right for every system. In multi-replica environments, control concurrent token refreshes across instances (*thundering herd*) with caching/locking suited to your design; do not share sensitive tokens more broadly than necessary.

When an API returns `401 invalid_token`, the client can evict the cached token and request a new one **once in a controlled manner**, then handle the error if it remains invalid. For `403 insufficient_scope`, re-requesting a token with the same scope usually will not fix it; inspect policies and granted permissions. Avoid infinite retries that overload the AS and resource server.

### 8.2. Credential Rotation and Incident Response

When rotating a client secret or private key, organizations need a zero-downtime transition mechanism: issue the new credential, deploy workloads using the new credential, verify successful token issuance, and then revoke the old credential after checking which instances still use it. Never log either old or new secrets for “debugging”.

When compromise is suspected, **rotate the secret/key immediately per incident procedures** and assess revoking already-issued tokens. Revoking issuance credentials does not necessarily invalidate existing JWT access tokens verified offline by resource servers. Consider short TTLs, introspection/blocklists, AS signing key lifecycles, and system revocation policies.

### 8.3. Protecting Tokens in Transit and Storage

- Use TLS for the token endpoint and APIs; verify server certificates and prevent configurations that skip TLS checks.
- Store credentials in a secret manager/KMS/HSM or workload identity mechanism; enforce least-privilege IAM/ACLs, never embed in source code, build artifacts, container images, or committed sample configs.
- Scope access tokens to memory/credential stores as needed; never put them in URLs, trace baggage, query strings, metric labels, request/response logs, or public crash dumps.
- Never forward tokens to caller-chosen upstreams; prevent SSRF and `Authorization` header leaks via redirects or out-of-scope proxies.
- Configure telemetry to redact the `Authorization` header and token request/response bodies; log only audit metadata such as client ID, audience, scope, trace ID, issuance result, and error code.
- For key-bound tokens using mTLS/DPoP, protect the private key and enforce proof bindings at every hop.

## 9. Defending Service-to-Service Communication Against Attacks

### 9.1. Client Credential Theft

If a client secret or private key is exposed, an attacker can impersonate the client to **request many new access tokens** until the credential is revoked. Shortening access token lifetimes alone is insufficient if the long-lived issuance credential remains exposed.

**Mitigations:** strong passwords/secrets, no reuse across environments, secret scanning, least-privilege IAM, rotation, short-lived workload credentials where possible, token endpoint monitoring, and strict client/audience/scope policies.

### 9.2. Bearer Access Token Theft and Replay

If the access token is a **bearer** token, anyone holding it can replay it against the APIs it is authorized for until it expires or is revoked. Scope and audience limit the blast radius, but do not stop replay against the **intended resource**.

**Mitigations:** TLS, no token logging, short TTLs, tight audience/scope limits, business authorization checks, rate limiting, and sender-constrained access tokens where appropriate. DPoP (RFC 9449) and mTLS-bound access tokens can require proof/key possession; the backend must actually enforce that verification.

### 9.3. Cross-Service Token Substitution

A token issued by the AS for Ledger is used at the Admin API because Admin only checks the signature. This is an audience validation failure. **Mitigations:** every resource server enforces issuer, audience, token type, and scope; never assume “any JWT from a common issuer is trusted”.

### 9.4. Over-Privileged Service Becoming a Confused Deputy

Billing is issued a token with ledger-writing permissions by the AS. An external API or a lower-privileged service asks Billing to create an invalid journal entry; if Billing relies solely on its service token permissions and ignores context/business authorization, Billing may execute the operation on behalf of the attacker.

**Mitigations:** validate inputs, authenticate callers before accepting work, restrict actions, enforce per-object/tenant policies, audit actors, and apply the principle of least privilege at both the AS and the API.

### 9.5. Confusing User Identity with Service Identity

A `grant_type=client_credentials` token proves service permissions, not that Alice logged in. If a system sets `X-User-Id=Alice` and the backend grants user permissions from that header, an attacker can exploit it to escalate privileges.

**Mitigations:** use service tokens for workload permissions; operations requiring user permissions must use delegation/token exchange/identity assertions with a dedicated trust contract. When auditing both user and actor is needed, store both identities separately and verify their origin.

## 10. Handling Token Endpoint and Target API Errors

At the **token endpoint**, errors can occur before an access token is issued:

| Common Error | Meaning | Handling Guidance |
| --- | --- | --- |
| `invalid_client` | Client authentication failed; secret/key/cert is wrong, expired, or rejected | Check secret/key/certificate, auth method, and client registration; do not retry infinitely |
| `unauthorized_client` | Client is not authorized to use the grant or make this request | Check client registration and AS policy |
| `unsupported_grant_type` | Token endpoint does not support the requested grant | Check AS configuration and `grant_type` |
| `invalid_scope` | Scope is malformed, unauthorized, or invalid | Check scopes authorized for the client |
| `invalid_request` | Request missing/invalid parameters or malformed authentication | Check `Content-Type`, form encoding, and parameters |
| Network/5xx error | AS unavailable or request outcome indeterminate | Bounded retry with backoff, do not leak credentials; monitor |

The exact HTTP status code depends on the error type and AS/profile. Per RFC 6749, client authentication failures using HTTP Basic may return `401` with a `WWW-Authenticate` header. Systems must distinguish token-issuance errors (AS) from API errors (resource server) in logs/monitoring.

At the **resource server**, `401 Unauthorized` typically indicates a missing, invalid, or expired token and may include `WWW-Authenticate: Bearer error="invalid_token"` per RFC 6750. `403 Forbidden` is typically used when the caller is authenticated but lacks sufficient permissions; for insufficient scope, it may respond with `insufficient_scope`. Avoid including raw tokens or credential details in responses.

### 10.1. Practical Incident Investigation Example

A Billing job starts failing after a secret rotation. Check in order:

1. Is the token endpoint returning `invalid_client`? If so, check whether the new credential was deployed to the workload and accepted by the AS.
2. If token acquisition succeeds but Ledger returns `401`, check token type, issuer, `aud=api://ledger`, `exp`, and signing keys/introspection.
3. If Ledger returns `403`, check the actual scopes in the access token and Ledger's policy; do not blindly escalate requested scopes assuming the AS will grant them.
4. If errors occur on only one replica, check that replica's secret version, cache key, and certificate.
5. If job retries create duplicate entries, check idempotency and business transactions; rotating or replacing tokens will not resolve duplicate writes.

## 11. Practical Deployment Design: Billing -> Ledger

Assume the components:

- `billing-service`: confidential OAuth client with `client_id=billing-prod`.
- `login.example.test`: trusted AS issuing tokens for registered scopes and audiences.
- `ledger-api`: resource server allowing journal entry creation only when the token has `aud=api://ledger`, scope `ledger:entry:create`, and passes business policies.
- Credential: initially a client secret in a secret manager, with a plan to migrate to `private_key_jwt` or workload identity once infrastructure supports it.

### 11.1. Illustrative Configuration

```yaml
# Pseudoconfig; field names depend on framework and Authorization Server.
oauthClient:
  clientId: billing-prod
  tokenEndpoint: https://login.example.test/oauth2/token
  authenticationMethod: client_secret_basic
  credentialReference: secret-manager://prod/billing/oauth-client
  grantType: client_credentials
  resource: https://api.example.test/ledger
  requestedScopes:
    - ledger:entry:create

resourceServer:
  expectedIssuer: https://login.example.test
  expectedAudience: api://ledger
  requiredScopeForCreate: ledger:entry:create
```

`resource` in the token request example is a Resource Indicator URI, whereas `expectedAudience` represents the audience agreed between the AS and the API. **Do not assume the requested resource URI and the `aud` value are always identical** if the issuer uses internal mapping. This is a policy illustration, not a copy-paste configuration for a specific framework.

### 11.2. Billing Algorithm

```text
function postLedgerEntry(entry):
    validateBusinessInput(entry)
    token = oauthClient.getAccessToken(
        resource="https://api.example.test/ledger",
        scopes=["ledger:entry:create"]
    )
    response = ledgerHttpClient.post(
        path="/ledger/entries",
        bearer=token,
        body=entry,
        idempotencyKey=entry.operationId
    )
    if response indicates invalid_token:
        oauthClient.invalidateMatchingCachedToken()
        retry only when safe and bounded
    return response
```

`oauthClient` must implement caching, secret protection, and HTTP/TLS; the target API must independently validate tokens and authorize requests. Do not handle `403` by retrying continuously or swapping in a token from a superuser account. Retrying a `POST` must consider idempotency and transaction state, including when a prior request was processed by Ledger but the response was lost.

### 11.3. Non-Negotiable Rules

**Token-issuance credentials** are used only between Billing and the AS; **access tokens** are used only with their issued audience. Billing's secret must never be sent to the Ledger API. Ledger's token must never be attached to requests to the Customer API or a third-party service. If Ledger needs to call another API downstream, Ledger must determine its own service identity/authorization and request a token for that next resource.

## 12. Security and Operational Testing

| Scenario | Input / State | Expected Result |
| --- | --- | --- |
| T1 — Successful token issuance | Valid client, `grant_type=client_credentials`, allowed scope/resource | AS returns an access token with bounded permissions and valid TTL |
| T2 — Wrong secret | Correct `client_id`, wrong secret | AS rejects with `invalid_client`; no token issued |
| T3 — Disabled client | Correct credential but client registration disabled | AS does not issue token |
| T4 — Over-privileged scope | Billing requests `admin:*` | AS rejects or narrows; never issues permissions beyond policy |
| T5 — Wrong audience | Token intended for Ledger sent to Customer API | Customer API rejects even though signature is valid |
| T6 — Expired/revoked token | `exp` elapsed or introspection `active=false` | API rejects and client refreshes token per policy |
| T7 — Replayed assertion | Client assertion has reused/expired `jti` | AS rejects per anti-replay policy |
| T8 — Wrong certificate binding | Token bound to certificate A but request uses B | API rejects if token/cert binding is enforced |
| T9 — Missing user identity | Client credentials token used to spoof `sub=Alice` | No permissions granted as user Alice |
| T10 — Credential exposure | Old secret revoked after rotation | Cannot obtain new tokens using old secret |
| T11 — Multi-tenant | Billing has valid token but accesses out-of-scope tenant | API rejects per resource/tenant policy |
| T12 — Network retry | Ledger write POST loses response and resends same operation ID | No duplicate record created when idempotency mechanism is supported |
| T13 — Permission failure | Token has right audience but lacks `ledger:entry:create` | API rejects due to missing scope/permission |
| T14 — Log leakage | HTTP debug enabled at token endpoint and client | Secret, access token, assertion are redacted; audit metadata remains traceable |

During testing, monitor token request counts, `invalid_client` rates, `401/403` errors at target APIs, AS latency, cache hit/miss ratios, rotation frequency, and abnormal token issuance patterns in a controlled manner. Never use access tokens/secrets as metric labels or log keys.

## 13. System Implementation Checklist

1. **Identify workloads:** each service/environment has its own client/service principal with clear permissions and responsibilities.
2. **Choose client authentication:** managed secrets, `private_key_jwt`, mTLS, or federation depending on AS/platform capabilities.
3. **Register least privilege:** define allowed grants, audience/resource, scopes, tenants, and appropriate TTLs.
4. **Standardize token issuance:** token endpoint over TLS, accurate grant handling, credential verification, and safe error responses.
5. **Verify at target API:** signature/introspection, issuer, audience, expiry, token type, scope, resource permissions, and sender constraints.
6. **Protect credentials:** secret manager or KMS/HSM, least-privilege read access, rotation, revocation, never put secrets in source code or logs.
7. **Manage tokens:** cache by audience/scope, refresh before expiry, prevent stampedes, handle invalid-token in a bounded way.
8. **Never confuse token types:** client assertions authenticate with the AS; access tokens call APIs; ID tokens serve OIDC clients; refresh tokens are never API credentials.
9. **Test negative cases:** wrong audience, broad scope, expiry, revoked credentials, replay, wrong tenant, header spoofing, and business authorization.
10. **Security monitoring:** audit actor/client, expected issuer/audience, authorization decisions, and failures without exposing credentials.

## 14. Key Takeaways and References

**Issuing tokens with service credentials** is a two-layer trust process: first, the AS authenticates the service using registered credentials; second, the AS decides **which API and permissions the token is issued for**. Resource servers validate tokens and business permissions at usage time. Client secrets, private keys, or certificates serve authentication with the AS; access tokens serve API access, each with its own lifecycle and trust boundaries.

Standards to consult when designing and verifying systems:

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), especially Section 4.4 (Client Credentials Grant) and Section 2.3.1 (Client Password): grant type and client authentication.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): signed JWT client assertions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for a specific resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange/delegation when a different resource or actor is needed.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token structure and rules for receiving APIs.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status/metadata of opaque access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access tokens, HTTP headers, `invalid_token` and `insufficient_scope` errors.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding access tokens to proof of key possession.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs against token confusion and untrusted algorithms.
