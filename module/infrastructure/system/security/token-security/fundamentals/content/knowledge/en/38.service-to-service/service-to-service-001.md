# Service Tokens for Machine Identity

## 1. Why Do Services Need Their Own Identities?

In a distributed system, a process can call an API without a logged-in user. For example, `order-worker` receives an order event and then calls `invoice-api` to create an invoice. `invoice-api` needs to know **which workload is calling**, whether that workload is allowed to create invoices, and whether that permission is still valid.

**Machine identity** (machine or workload identity) is an identity assigned to a software component such as a service, job, agent, pod, or workload running in the cloud. The name “machine” does not mean the identity must be tied permanently to a physical machine: a service can run across multiple pods while sharing the same logical identity authorized by the system.

**Service token** is a token issued to a workload/client to call a protected resource. The token is typically an OAuth 2.0 **access token**. It proves that an Authorization Server (AS) has granted a limited set of permissions to the client. A token does not by itself prove that every request from the client is valid; the API receiving the token (Resource Server, RS) must still validate the token and enforce its own authorization policy.

Example of trust principles:

- `order-worker-prod` has its own identity, separate from `order-worker-staging`.
- `invoice-api` only accepts tokens issued by a trusted AS and intended specifically for `invoice-api`.
- A token for `order-worker-prod` having the `invoices.create` scope does not mean the service can view, modify, or delete all invoices.
- Each request is evaluated based on **client identity + token permissions + resource policy**.

### Distinguishing Easily Confused Concepts

| Concept | Role | Is it a secret? |
|---|---|---|
| **Machine identity / service account** | Identifies the running workload and serves as the basis for assigning permissions | Identifiers such as `client_id` are generally not secret |
| **Client credential** | Proves the workload possesses the identity: private key, certificate, client secret, or workload-bound proof | Yes; secrets/private keys and authentication proof must be protected |
| **Access token** | Carries the API calling permissions granted by the AS for a period of time | Yes; an exposed bearer token can be reused |
| **JWT** | Token format containing claims, usually signed for local verification by the RS | JWT content is Base64URL-encoded and **must not be treated as secret due to encoding** |
| **Opaque token** | Token string with no direct meaning to the RS; typically requires introspection | Yes; anyone holding the string can still use it if the token is a bearer token |
| **Refresh token** | Credential used to obtain a new access token in appropriate grants | Yes; typically **not needed and should not be issued** for client credentials |
| **ID token (OIDC)** | Provides information about an authentication event to an OIDC client | Do not use in place of an access token for API authorization |

A service can use a JWT or an opaque access token; **JWT/opaque is the representation**, whereas **access/refresh is the intended purpose**. No default token type carries “internal admin” privileges simply because it was issued to an internal service.

## 2. The Chain of Trust in Service-to-Service Calls

Each component has an independent responsibility:

1. **Workload runtime platform** verifies the origin of the workload identity—for example, a certificate, a trusted Kubernetes service account, a private key, or workload identity federation.
2. **Authorization Server** authenticates the client, applies issuance policies, restricts resource/audience, and issues an access token.
3. **Client service** receives the token over a secure channel, retains it for a short duration, and sends it when calling the API.
4. **Resource Server** validates the token, verifies the conditions bound to the token, and then decides permissions for the specific endpoint and data.

```mermaid
sequenceDiagram
    participant W as order-worker
    participant AS as Authorization Server
    participant API as invoice-api
    W->>AS: Authenticate workload + request client_credentials
    AS->>AS: Authenticate client, evaluate scope and audience
    AS-->>W: Access token (short-lived)
    W->>API: POST /invoices + access token
    API->>API: Verify signature/introspection, iss, aud, exp, scope
    API->>API: Verify business permission to create invoice
    API-->>W: 201 Created or 401/403
```

Private networks, internal DNS, API gateways, or mTLS only solve part of the problem. They do not replace authorization checks at the Resource Server. If `invoice-api` trusts every token with a valid signature, a token issued for another API could be misused in the wrong place (*token substitution*).

### OAuth 2.0 Client Credentials

For calls that do not act on behalf of a user, the OAuth 2.0 **Client Credentials Grant** is the common model. The client authenticates with the token endpoint and requests an access token for the permissions it is allowed to use:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoices.create
```

```json
{
  "access_token": "<redacted>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoices.create"
}
```

This is an example of client authentication using a secret over **HTTPS**. In production deployments, prefer methods appropriate to the system's trust level—such as `private_key_jwt`, mTLS client authentication, or **workload identity federation**—to reduce reliance on long-lived shared secrets. `client_id` is merely an identifier; knowing the `client_id` does not mean the client has been authenticated. The AS must verify which scopes and audiences the client is allowed to receive; never trust all scopes self-declared by the request.

Some AS implementations support the `resource` parameter per RFC 8707 to specify the target API. If the AS does not support it, the audience must be assigned through configuration or another token-issuance policy. Client Credentials typically does not need a refresh token: the workload re-authenticates with the AS to obtain a new access token when it is close to expiration.

## 3. Service Token Claims and Security Meaning

For a JWT access token, the payload can have the following illustrative structure:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "order-worker-prod",
  "aud": ["https://invoice-api.example.internal"],
  "client_id": "order-worker-prod",
  "scope": "invoices.create",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400300,
  "jti": "token-unique-id-123"
}
```

The values and paths above are illustrative only. In practice, the AS determines the claim names, data types, and meaning of `sub` according to the token profile used by the system; do not assume `sub` always equals `client_id`.

| Claim | Question the Resource Server Must Answer |
|---|---|
| `iss` (issuer) | Did the token come from the **exact** trusted AS for this environment? |
| `aud` (audience) | Was the token issued for **this current API**? |
| `sub` / `client_id` | Who is the subject/client, and which workload or service account does it map to? |
| `scope` / `scp` | Which capabilities did the AS grant? Which scopes does each API require? |
| `exp`, `nbf`, `iat` | Is the token currently within its validity window? Are the values reasonable? |
| `jti` | Does the token have a unique identifier for logging/revocation control when needed? |
| `cnf` (if present) | Is the token bound to the sender's certificate or key? |

For example, if `invoice-api` receives a token with a valid signature and `scope=invoices.create`, but `aud=https://inventory-api.example.internal`: **it must reject it**. Similarly, an expired access token or one from a staging issuer must not be accepted in production even if the JWT structure is valid.

**Signing is not encryption.** Anyone holding a standard JWT can read its header and payload. Do not put passwords, private keys, sensitive customer data, or unnecessary internal information into claims; do not write raw tokens into logs, traces, message queues, or URLs.

### JWT vs. Opaque Tokens: Choosing by Verification Approach

| Criterion | Signed JWT Access Token | Opaque Access Token |
|---|---|---|
| Verification | RS typically verifies signature and claims using trusted public keys/JWKS | RS typically queries the AS introspection endpoint |
| Per-request cost | Usually low; can be verified locally | Depends on network calls or introspection state caching |
| Early revocation | Complex if RS only verifies JWTs offline; requires denylist, status check, or short TTL | AS can return `active=false`; RS must still manage cache TTL |
| Token data exposure | Claims are readable | Token string does not self-disclose claims |
| Best suited for | High-traffic APIs needing offline verification with an appropriate revocation strategy | Systems requiring centralized token state or rapid permission changes |

Only use opaque tokens if the RS has a token-verification mechanism supported by the AS; do not infer permissions from string prefixes or length. For JWTs, identify the token as an **access token** to avoid confusing it with an ID token or a token intended for another purpose.

## 4. Validation and Authorization Rules at the Resource Server

An API should perform the steps in the logical order below:

1. **Validate transport channel and token:** use HTTPS, extract the token from `Authorization: Bearer ...` when the Bearer scheme applies; reject malformed or missing tokens.
2. **Verify origin:** only accept a pre-configured AS. For JWTs, verify the signature with a trusted public key/JWKS and restrict allowed algorithms; never follow a `jku` URL or a key specified by the token itself. For opaque tokens, call introspection over an authenticated channel and require `active=true`.
3. **Verify claims:** `iss` matches exactly, `aud` contains the current API, `exp` has not passed, `nbf` has been reached; allow only a small, bounded clock skew. If using a JWT access token profile, also check the token type (`typ`) and mandatory claims required by the profile.
4. **Verify the sender if the token is bound:** for mTLS-bound/DPoP-bound tokens, verify proof of key possession for the **current request itself**, not merely the presence of `cnf`.
5. **Authorize:** check scope, workload identity, data access permissions, and business rules. Scope is necessary, but not necessarily sufficient.

Policy examples:

| Endpoint | Minimum Conditions |
|---|---|
| `POST /invoices` | Audience for `invoice-api`, scope `invoices.create`, client in the allowed list |
| `GET /invoices/{id}` | Scope `invoices.read` **and** permission to read the specific invoice |
| `DELETE /invoices/{id}` | Scope `invoices.delete` **and** deletion/reconciliation policy for the specific object |

`401 Unauthorized` is appropriate when the token is missing or token validation fails; `403 Forbidden` is appropriate when authenticated but lacking sufficient permissions (e.g., missing scope). Do not use HTTP 200 with an error body as a substitute for access control.

### Example with Spring Security Resource Server

For a Java service using Spring Security, you can configure a Resource Server that validates JWTs:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.internal
```

```java
@Configuration
@EnableMethodSecurity
class ApiSecurity {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class InvoiceController {
    @PreAuthorize("hasAuthority('SCOPE_invoices.create')")
    @PostMapping("/invoices")
    ResponseEntity<Void> createInvoice(@RequestBody CreateInvoiceRequest input) {
        // Continue checking client identity and business permissions.
        return ResponseEntity.status(201).build();
    }
}
```

This example intentionally omits application-layer classes and imports. Spring Security typically maps the `scope` claim to authorities prefixed with `SCOPE_`. **Configuring `issuer-uri` and checking scope is not enough:** you must add an `audience` validator for `invoice-api`, restrict valid clients, and verify permissions on the specific object. Do not treat this example as a complete production configuration.

A custom audience validator can be described as follows:

```text
EXPECTED_AUDIENCE = "https://invoice-api.example.internal"
validate(jwt):
    require(jwt.signature_is_valid_for_configured_issuer)
    require(jwt.issuer == CONFIGURED_ISSUER)
    require(now < jwt.expires_at && now >= jwt.not_before_if_present)
    require(EXPECTED_AUDIENCE in jwt.audiences)
    require("invoices.create" in jwt.scopes_for_create_endpoint)
    require(jwt.client_id in ALLOWED_SERVICE_CLIENTS)
    require(business_policy_allows(jwt.client_id, invoice))
```

The pseudocode expresses **the conditions that must be verified**, not a specific programming API. Never trust `client_id` or `scope` claims before validating the token and confirming the contract with the AS.

## 5. Token Lifecycle: Issuance, Storage, Renewal, and Revocation

### Provisioning and Issuance

Each workload receives a distinct identity per service and environment. There should be a clear provisioning process: `order-worker-prod` can only request the scopes needed for its tasks, and the AS only issues tokens with allowed audiences. Do not share the same client secret, certificate, or service account across all microservices.

Prefer **short-lived, rotatable credentials** or use workload attestation from the infrastructure. If using a long-lived client secret, store it in a secret manager with access controls, automated rotation, and an exposure-response procedure. Private keys used to sign `private_key_jwt` must be protected separately and never baked into container images or repositories.

### Storing and Reusing Tokens

Clients should only keep tokens in memory or a storage mechanism appropriate for the threat model; restrict process access. Cache by **issuer + client identity + audience/resource + scope** so a token for another API is not used by mistake. Refresh ahead of `exp` with a reasonable safety margin; synchronize token requests under high traffic so multiple processes do not simultaneously re-request tokens (*token stampede*).

Never put bearer tokens in URLs/query strings, HTTP logs, error messages, analytics, or distributed traces. Configure observability systems to redact `Authorization` and token-bearing fields, including at gateways, proxies, and retry middleware.

### Expiration and Revocation

Keep access token lifetimes short according to API sensitivity and operational capability (e.g., a few minutes for sensitive services). If a client credential is compromised, the AS must disable or replace the credential to block **subsequent token issuance**. Already-issued access tokens may remain valid until `exp` if the RS only verifies JWTs offline.

For early revocation, you can use introspection, a TTL-based denylist for `jti`, token versioning, or coordinated mechanisms with the RS. Each approach carries cost and latency trade-offs; introspection status cache TTLs must be short enough for security requirements. Rotating the AS signing key is a broad-scope operation and not a routine revocation mechanism for a single client.

## 6. Preventing Token Theft and Replay

A **bearer token** has the property that “whoever holds it can use it” while the token remains valid. HTTPS encrypts the transport channel, but does not solve tokens leaked from logs, compromised memory, or misconfiguration. `jti` is a token identifier; having `jti` alone **does not block replay** without a suitable tracking and duplicate-use rejection mechanism.

Additional controls:

| Risk | Primary Control |
|---|---|
| Token copied from logs/tracing | Redact `Authorization`, limit logging, issue short-lived tokens |
| Using API A's token to call API B | Verify `aud` at **every** Resource Server |
| Compromised service requesting excessive scopes | Strong client authentication, least-privilege scopes, per-client + resource authorization |
| Stolen bearer token replayed by attacker | Short-lived tokens, **sender-constrained tokens** via mTLS or DPoP where appropriate |
| Credential exposure | Rotate/disable credential, revoke tokens or wait out appropriate TTL, investigate access |
| JWT signing key substitution or algorithm confusion | Fixed allowlist of issuers/algorithms, verify trusted JWKS, key rotation procedure |
| Staging workload accessing production | Separate issuers/clients/credentials/audiences or enforce explicit environment policies |

**mTLS-bound access tokens** (RFC 8705) can bind a token to a client certificate; the API must match the request's mTLS proof against the corresponding `cnf` information. **DPoP** (RFC 9449) binds a token to a key and individual HTTP requests via a signed proof; the Resource Server must verify the HTTP method, URI, timestamp, `jti`, key, and related DPoP constraints. Merely adding a `cnf` field to a JWT without validating the corresponding proof provides no sender-constrained protection.

Sender-constrained tokens reduce the ability to use a stolen token without possessing the key, but do not eliminate all risk: an attacker controlling the legitimate workload itself can use its key to send unauthorized requests. Least privilege, monitoring, and workload controls are therefore still required.

## 7. Multiple Services, Gateways, and User Context

Suppose `frontend-api` receives a request from a user and calls `order-api`, and `order-api` then calls `invoice-api`. There are two distinct cases:

- **Independent service action:** `order-api` uses its own identity and client credentials to request a token for `invoice-api`. In this case, the token expresses the permissions of `order-api`, and does not prove that the end user authorized the specific action.
- **Action on behalf of a user:** the system must preserve the user's authorization context. OAuth 2.0 Token Exchange (RFC 8693) or an equivalent delegation mechanism supported by the AS can be used to issue a **new** token with a new audience and scoped-down permissions. Do not simply copy `user_id` into a header and treat it as authentication proof.

Do not forward the same access token across all downstream services when `aud` does not match. A gateway may validate tokens at the edge, but the Resource Server must still protect direct call paths and verify required information according to the designed architecture. If the gateway replaces the token with an internal assertion, that assertion needs an explicit issuer, audience, expiration, signature/channel verification, and clear trust contract.

In Kubernetes or multi-cloud environments, **workload identity federation** can use platform-provided identity proof so the AS issues target tokens, reducing the need to distribute static client secrets. However, you must still restrict the source proof's audience, bind namespace/service account or workload identity, and prevent proof reuse across different environments.

## 8. Practical Scenario: Compromised Service Credentials

`invoice-api` detects that `order-worker-prod` is sending an abnormal volume of `POST /invoices` requests. The operations team needs to:

1. Identify `client_id`, `iss`, `aud`, scope, `jti`, and timestamps from controlled metadata logs; avoid collecting raw bearer tokens.
2. Block new token issuance for the client or disable the suspected compromised credential; rotate keys/secrets as necessary.
3. Check whether already-issued tokens can be revoked immediately (introspection/denylist) or must wait out their TTL; enforce permission limits at `invoice-api` to stop further actions.
4. Trace tasks, request sources, and affected resources; consider rolling back business operations where appropriate.
5. Recover with new credentials and least-privilege permissions, then monitor both token requests and API calls.

A common mistake is merely rotating the client secret and concluding that all old access tokens are invalidated. That is **false** for JWTs verified offline by the RS if old tokens have not yet expired and no other revocation mechanism is in place.

## 9. Deployment Checklist

- Each workload and environment has a distinct, explicitly authorized machine identity.
- Tokens are issued by a trusted AS; clients use an appropriate authentication method, and credentials are protected and rotated.
- Each token has a specific audience/resource and least-privilege scopes.
- Resource Servers verify signature or introspection, issuer, audience, expiration, and token type.
- Endpoint permissions, client identity, and data-level permissions are checked separately; 401/403 errors have consistent semantics.
- Access tokens are short-lived and never placed in logs, URLs, images, or source code; caches distinguish audience/scope.
- An incident response procedure exists for compromised credentials/tokens, accounting for JWT revocation limits.
- Sensitive systems evaluate mTLS-bound/DPoP-bound tokens and verify proofs on the Resource Server side.
- When acting on behalf of a user is required, design delegation/token exchange rather than assuming client credentials carry user permissions.
- Automated tests reject tokens with wrong `iss`, wrong `aud`, expired timestamps, missing scopes, wrong clients, invalid signatures, and revoked tokens.

## Standard References

- [RFC 6749, Section 4.4 — OAuth 2.0 Client Credentials Grant](https://www.rfc-editor.org/rfc/rfc6749#section-4.4)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)

**Key takeaway:** Service tokens for machine identity are one link in the trust model. Workloads must be authenticated when requesting tokens; the AS must issue the right audience/scope; APIs must validate tokens and enforce business permissions; and token protection, lifetime limits, and revocation must be designed across the entire lifecycle.
