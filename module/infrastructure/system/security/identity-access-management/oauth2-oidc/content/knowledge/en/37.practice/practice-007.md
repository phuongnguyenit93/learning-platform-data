# Implementing Client Credentials for Machine-to-Machine Tasks

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, services frequently need to call each other's APIs without a user directly participating. For example, a report-aggregation service calls a storage API to fetch data, or a background job sends information to an invoicing service. When a workload acts under its own identity, OAuth 2.0 provides the **Client Credentials Grant**.

The Client Credentials Grant is defined in RFC 6749, Section 4.4. The client authenticates with the authorization server (AS) using its own credentials and requests an access token. The AS evaluates policy for the client, scope, and resource, then issues a token representing the client/workload. The client uses that token to call the resource server (RS).

This flow is intended for **confidential clients** capable of protecting credentials, such as backend services, daemons, or jobs running in managed environments. It is not a user login flow: there is no browser redirect, authorization code, interactive consent screen, or ID token. If a service needs to act on behalf of a user, an appropriate delegation model must be used—never pretend a client identity is a user identity.

This lesson situates Client Credentials within the broader picture of OAuth 2.0 for authorization and OpenID Connect for authentication, connecting with authorization code, PKCE, scope, access token, ID token, token verification, session, consent, refresh, and revocation. Examples focus on workloads, web apps, mobile apps, and services at the protocol level; Java, Spring, or Spring Security are not required.

## 1. When to Use Client Credentials

Use Client Credentials when a service calls an API using the workload's own permissions:

- A background job synchronizing data between two systems.
- A backend service calling an internal API to process a task.
- A scheduling service requesting an API to generate a report.
- A workload sending metrics or events to a collector.
- A service account calling an administrative API within a narrowly approved scope.

Do not use this flow to log users in, obtain permissions of a user currently using the application, or replace the Authorization Code Flow with PKCE. Tokens are issued per client policy and represent the workload/client principal; they do not prove that a user authenticated or consented to an action.

## 2. Components and Overall Flow

| Component | Role |
|---|---|
| Workload / OAuth client | Initiates token requests and calls APIs |
| Client registration | Configures `client_id`, authentication method, allowed grants, and scopes |
| Authorization server | Authenticates clients, evaluates policies, and issues access tokens |
| JWKS or introspection endpoint | Provides token verification depending on format |
| Resource server | Verifies tokens and checks permissions before executing operations |
| Secret manager / KMS | Protects client secrets, private keys, or certificates |

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant S as Secret Manager
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>S: Retrieve credential or signing permission
    S-->>W: Controlled credential issued
    W->>AS: POST token endpoint, grant_type=client_credentials
    AS->>AS: Authenticate client and apply policy
    AS-->>W: Access token + expires_in + scope
    W->>RS: API request with access token
    RS->>RS: Verify token and authorization
    RS-->>W: API result
~~~

Credentials must only be used to authenticate the client at the token endpoint. Access tokens are used at the resource server. Do not send the client secret to the target API, and do not use an access token to authenticate the client at the token endpoint.

## 3. Prerequisite: Confidential Client

Client Credentials is appropriate only when the client can protect its credentials. A backend service in a managed environment can use a secret manager, HSM/KMS, or workload identity to hold credentials.

Client types that generally cannot keep a shared secret:

- SPAs running in a browser.
- Mobile apps distributed to end users.
- Desktop apps from which users can extract binaries/configuration.
- JavaScript or source code downloaded to client machines.

Do not embed a client secret in source code, public images, app bundles, distributed configuration files, or frontend variables. If an application is a public client, choose an appropriate flow such as Authorization Code with PKCE for user interactions.

## 4. What Must Be Configured in Client Registration?

Before calling the token endpoint, the AS must have a registration for the client. A registration should define:

- A `client_id` unique within the issuer scope.
- Allowed grant types, here `client_credentials`.
- Client authentication method.
- Scopes allowed to be requested.
- Resources or audiences the client is permitted to access.
- Client status and credential expiration.
- Policies for token lifetime, sender constraint, rate limits, and auditing.
- Business owner and operational contact.

Each workload should have its own client registration or distinct identity mechanism per architecture. Do not share the same `client_id`/secret across multiple unrelated services, as that destroys the ability to revoke and trace per workload.

## 5. Client Authentication Methods

OAuth allows multiple client authentication methods. Choose one suited to your credential management capability and the AS profile.

| Method | How It Works | When to Consider |
|---|---|---|
| `client_secret_basic` | Client sends `client_id` and secret via HTTP Basic over TLS | Simple integration, well-managed secrets |
| `client_secret_post` | Client sends secret in form body | Use only when required by provider; easier to leak via logs/body capture |
| `private_key_jwt` | Client signs a client assertion with a private key; AS verifies against registered public key | Suitable when PKI/key management is available |
| mTLS | Client proves certificate ownership during TLS handshake | Suitable for workloads with managed certificate lifecycles and TLS infrastructure |

Do not treat `client_id` as a secret. Do not send a client secret in the URL/query string. With `client_secret_basic`, adhere to OAuth credential encoding rules rather than ad-hoc string concatenation when special characters are present.

Do not enable every method simultaneously just as a "fallback". The registration and token endpoint must agree on the allowed method; the verifier must not downgrade to a weaker method when a stronger one fails.

## 6. Protecting Client Secrets, Private Keys, and Certificates

Credentials grant access to the token endpoint, so they must be managed like production secrets:

- Store in a secret manager, KMS/HSM, or workload identity platform.
- Restrict read/use permissions by service identity.
- Never put into repositories, container layers, public images, or logs.
- Rotate on schedule and upon any sign of compromise.
- Track owner, creation date, expiration, and revocation status.
- Separate credentials across development, staging, and production.
- Never use production credentials on personal laptops or test environments.
- Monitor failed authentication attempts and anomalous usage locations.

If using `private_key_jwt`, the private key never leaves the protected boundary if the architecture supports signing via KMS/HSM. If using mTLS, certificates and private keys require their own lifecycle: issuance, renewal, revocation, trust chain, and mapping to client registration.

## 7. Token Request via Client Credentials

The client sends a POST to the token endpoint over HTTPS with content type `application/x-www-form-urlencoded`. Example using HTTP Basic client authentication:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports.read
~~~

Where:

- `grant_type` must have the value `client_credentials` (note: in OAuth 2.0 RFC 6749 form parameter it is `client_credentials`, whereas `urn:ietf:params:oauth:grant-type:client-credentials` is sometimes seen in other contexts—wait, keep the text exact to VI!). Wait: let's translate VI line 126 accurately without altering VI's literal content, or wait: VI line 126 says `urn:ietf:params:oauth:grant-type:client-credentials` (or in line 121 `grant_type=client_credentials`). Let's translate faithfully what VI wrote!
Let's check VI line 126: `- grant_type bắt buộc có giá trị urn:ietf:params:oauth:grant-type:client-credentials.` Let's translate that literally as `- grant_type must have the value urn:ietf:params:oauth:grant-type:client-credentials.` (preserving exact identifier from VI).

Let's continue faithfully:
- `scope` is the set of permissions the client requests, if needed.
- Client authentication is sent according to the registered method.
- The client does not send a user's username/password.
- Do not send `redirect_uri` or an authorization code in this flow.

Example request with a resource indicator per RFC 8707 when supported by the AS:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=reports.read&
resource=https%3A%2F%2Freports-api.example.com
~~~

The `resource` parameter lets the client specify the target resource per RFC 8707. Some providers also support a custom `audience` parameter; that is a provider-specific extension, not a universal Client Credentials parameter in RFC 6749. Clients should use only parameters published and configured by the issuer.

## 8. Token Response

If client authentication and policy checks succeed, the AS returns an access token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "reports.read"
}
~~~

Common fields:

- `access_token`: credential used to call the resource server.
- `token_type`: token type, e.g., `Bearer` or a sender-constrained type per supported profile.
- `expires_in`: remaining lifetime in seconds.
- `scope`: actual granted scopes; may differ from requested scopes if the AS applies downscoping.

The client must rely on the actual scope in the response and agreed policy. Do not assume the AS granted every requested permission. Do not write the access token into logs, traces, or metric labels.

With Client Credentials, a refresh token is normally unnecessary. When the access token expires, the client re-authenticates with the AS and requests a new access token. If a provider behaves differently, understand the profile and credential lifecycle clearly; do not assume refresh tokens are issued for this flow.

## 9. Example API Call Using the Access Token

After receiving the token, the client sends it to the resource server in the `Authorization` header:

~~~http
GET /v1/reports/daily HTTP/1.1
Host: reports-api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

The client does not send its client secret to `reports-api`. The API accepts only access tokens intended for its own resource.

Do not place access tokens in query strings, URLs, unnecessary cookies, or logs. Use HTTPS to protect tokens in transit and configure redirect policies not to forward the `Authorization` header to untrusted hosts.

## 10. Scope and Least Privilege

Scopes represent groups of permissions a client may request. For example:

| Scope | Example Meaning |
|---|---|
| `reports.read` | Read reports |
| `reports.generate` | Initiate a report generation job |
| `invoices.read` | Read invoices |
| `events.publish` | Publish events to a permitted channel |

Scopes must tie to specific actions and resources. Avoid granting admin, wildcard, or write/delete permissions if the workload only needs read access.

The AS can restrict scopes by client registration, resource, environment, tenant, or other policy. The client should request the minimum scope set for the task; the RS must check both scopes and per-resource authorization. A valid scope does not automatically let a client read every object or cross tenant boundaries.

## 11. Audience and Resource Restriction

An access token intended for the reports API should not be accepted by the billing API. The AS and RS must bind the token to its target resource:

- Use resource indicators per RFC 8707 if supported.
- Or use the provider's audience mechanism per the configured contract.
- The RS verifies the `aud` claim or equivalent token metadata.
- Tokens with the wrong audience must be rejected.
- Do not forward a token to another API merely because both APIs trust the same issuer.

Audience restriction reduces blast radius when a token leaks. A token with scope `reports.read` but audience `billing-api` must still be rejected by `reports-api` if it does not match resource policy.

## 12. Token Represents the Workload, Not a User

In Client Credentials, the AS authenticates the client and issues a token based on the client's permissions. If the access token contains a `sub` claim, its meaning depends on the token profile/issuer; do not automatically treat it as a user ID.

The resource server should identify the workload/client principal according to the agreed token profile. Do not infer that a specific user has logged in or approved an action solely from a `client_credentials` token.

If the task requires both user context and service identity, design explicit delegation, such as using Token Exchange per AS policy. Do not add a caller-supplied `X-User-Id` header and trust it as a verified identity.

## 13. Resource Server Verifies the Access Token

The RS must verify the token before processing requests. For JWT access tokens, verify according to the issuer profile and trust configuration:

1. Valid signature using a public key from the trusted issuer's JWKS.
2. Algorithm is in the allowlist; do not follow arbitrary `alg` from the token.
3. Issuer matches the configured issuer.
4. Audience/resource matches the current API.
5. `exp` has not expired and `nbf` is effective if present.
6. Token type/profile matches an API access token.
7. Scope is sufficient for the endpoint/action.
8. Client/workload principal is authorized to access the specific resource and tenant.

For opaque tokens, the RS can use introspection per RFC 7662 if supported by the AS. Whether the token is JWT or opaque, token verification does not replace authorization on objects, tenants, or business actions.

## 14. Distinguishing Token Errors from Permission Errors

| Case | Typical Response | Meaning |
|---|---|---|
| Missing or invalid token | `401` | Client needs a valid token |
| Expired token | `401` | Obtain a new access token |
| Invalid issuer/audience/signature | `401` | Do not accept the token |
| Valid token but missing scope | `403` | Client was not granted required permission |
| Client not authorized for object/tenant | `403` or `404` per policy | Business authorization denied |
| Resource temporarily unavailable | Appropriate `5xx` | Handle service error, do not arbitrarily swap credentials |

The client should not request broader scopes or create new credentials when the RS returns `403` due to object-level policy. Adjust scopes only when the use case genuinely requires additional permissions and AS policy allows it.

## 15. Caching Access Tokens in the Workload

There is no need to request a token for every API call. The client can cache access tokens in memory according to lifetime and usage scope:

- Cache keyed by issuer, client identity, resource/audience, scope, and sender constraint.
- Reuse the token until near expiration; fetch a new token ahead of a suitable buffer.
- Synchronize refreshes with a single-flight/mutex to prevent multiple requests from requesting tokens simultaneously.
- Do not share tokens across unrelated workloads or tenants.
- Evict tokens from memory/cache when a client is disabled or credentials are compromised.
- Do not persist tokens to plaintext files without corresponding requirements and protections.

The refresh buffer must account for clock skew and network latency. Do not request new tokens too early on every request, as that loads the AS and increases the number of active credentials.

## 16. Retries and Token Endpoint Error Handling

Common errors:

| Error | Meaning | Handling |
|---|---|---|
| `invalid_client` | Invalid client authentication | Check secret/key/certificate and registration |
| `unauthorized_client` | Client is not allowed to use the grant | Check grant type policy |
| `unsupported_grant_type` | AS does not support the grant | Check endpoint/profile |
| `invalid_scope` | Invalid or unauthorized scope | Request scopes matching registration |
| `invalid_request` | Missing or malformed parameter | Fix request, do not retry verbatim |
| `temporarily_unavailable` / `server_error` | AS temporarily failing | Backoff, jitter, and bounded retries |

Do not continuously retry `invalid_client` or `invalid_scope`; those usually indicate configuration errors. For timeouts or `5xx`, bounded retries with backoff can be used. Token requests may create extra tokens if a previous response was processed and lost, so cache tokens and avoid retry storms.

Do not log request bodies containing client secrets or token responses. Log correlation ID, client reference, grant type, error code, and latency.

## 17. Credential Rotation

Client secrets, private keys, and certificates all have lifecycles. A safe rotation procedure requires:

1. Generate the new credential.
2. Register the new public key/certificate or secret version with the AS.
3. Deploy the new credential to the workload via secret manager/KMS.
4. Verify token requests succeed using the new credential.
5. Roll all instances over to the new credential.
6. Monitor authentication failures and instances still using the old credential.
7. Revoke the old credential after the defined transition window.
8. Record an audit entry and update inventory.

Do not replace the credential at the AS before the workload can use the new credential, unless responding to an active compromise. When a secret/key leaks, disable it immediately per incident plan, issue a new credential, revoke related tokens/grants if feasible, and investigate API usage.

## 18. mTLS and `private_key_jwt`

These two methods reduce reliance on shared secrets:

**`private_key_jwt`**

- The client creates a JWT assertion and signs it with its private key.
- The assertion has issuer/subject bound to the client, audience set to the token endpoint or profile-defined identifier, short lifetime, and a unique `jti`.
- The AS verifies the signature using the registered public key.
- Assertions must not be reused; the AS must enforce replay prevention per profile.

**Mutual TLS**

- The client presents a certificate during TLS handshake.
- The AS verifies the certificate chain and maps the certificate to the client registration.
- With certificate-bound access tokens, the RS also verifies the corresponding binding so stolen tokens are harder to use elsewhere.
- Renewal, revocation, trust store, and hostname/peer verification must be managed.

Do not merely enable mTLS at the load balancer and assume tokens are certificate-bound. The AS must issue tokens per the binding profile and the RS must enforce the corresponding verification.

## 19. Workload Identity and Short-Lived Credentials

In cloud or container orchestration platforms, workload identity federation allows a workload to prove its identity to the AS without storing a long-lived static client secret. For instance, the workload obtains an identity assertion from its runtime environment, then uses a configured federation mechanism to obtain an OAuth token.

Principles:

- Trust only configured issuers/workload identities.
- Bind the assertion's audience to the AS or exchange endpoint.
- Restrict allowed subjects/namespaces/service accounts.
- Keep assertion lifetimes short and enforce replay prevention.
- Do not trust metadata or tokens sent by other workloads.
- Issue minimum scopes/resources for the target token.

Federation names and protocols differ by platform. Use the published profile and check issuer/audience/subject; never treat arbitrary cluster/cloud JWTs as valid credentials.

## 20. Tenants and Authorization for Workloads

A workload may operate in one or multiple tenants. Determine the tenant context from trusted sources and server-side policy:

- If a client registration is bound to one tenant, the AS/RS can bind tokens to that tenant per profile.
- If a workload serves multiple tenants, the RS must check the tenant on every request and object.
- Do not trust an arbitrary caller-supplied `tenant_id`.
- Do not grant a global scope that accesses all tenants unless required.
- Audits must log workload identity, tenant context, resource, and decision.
- When a tenant offboards, revoke or disable corresponding permissions without affecting other tenants.

Client Credentials only authenticates the workload. It does not automatically confer tenant membership or data access rights. Tenant authorization must be defined separately.

## 21. End-to-End Example: Background Report Generation Job

Suppose `report-worker` runs hourly and needs to call `reports-api`:

1. Operator registers `report-worker` with the AS, enabling only `client_credentials`.
2. Registration grants scope `reports.generate` and resource `reports-api`.
3. Credentials are stored in the secret manager.
4. Worker retrieves credentials or signing permission from the secret manager.
5. Worker POSTs to the token endpoint with `grant_type=client_credentials`, `scope=reports.generate`, and target resource if supported.
6. AS authenticates the client, applies policy, and issues a short-lived access token.
7. Worker caches the token in memory.
8. Worker calls `reports-api` using `Authorization: Bearer`.
9. RS verifies issuer, audience, expiry, token profile, and scope.
10. RS verifies the worker is authorized to generate reports for the specific tenant/job.
11. RS returns the result; worker logs audit/correlation ID without logging the token.
12. Near expiration, worker acquires a new token per cache policy.

If the worker needs to generate a report on behalf of a user, this flow is insufficient. An approved delegation design is needed to keep user subject and workload actor distinct.

## 22. Client Credentials Implementation Checklist

- [ ] Use case is genuinely workload-to-workload and requires no user interaction.
- [ ] Client is a confidential client capable of protecting credentials.
- [ ] Each workload has its own identity/registration and clear owner.
- [ ] Enable `client_credentials` grant only for clients that need it.
- [ ] Client authentication method is registered and consistently configured.
- [ ] Secrets/private keys/certificates reside in a secret manager or protected boundary.
- [ ] No credentials embedded in source code, images, browser, or mobile bundles.
- [ ] Token requests use HTTPS and proper form encoding.
- [ ] Scopes and resources/audiences are restricted to least privilege.
- [ ] Token responses are cached by client/resource/scope and `expires_in`.
- [ ] Client does not rely on a default refresh token in this flow.
- [ ] Access tokens are sent only to resource servers with matching audience via the `Authorization` header.
- [ ] RS verifies issuer, signature/introspection, audience, expiry, token profile, and scope.
- [ ] RS checks tenant, object, and action separately.
- [ ] Retries/backoff exist for transient errors; no blind retries on credential/policy errors.
- [ ] Credential rotation/revocation and incident response exist.
- [ ] Auditing, correlation IDs, and token/secret redaction exist.
- [ ] Negative tests exist for `invalid_client`, `invalid_scope`, wrong audience, expired token, and tenant mismatch.
- [ ] If user context is needed, use proper delegation/token exchange instead of spoofing users with client identity.

## 23. Points to Remember

- The Client Credentials Grant is an OAuth 2.0 grant for confidential clients calling APIs under a workload identity.
- The client authenticates with the AS using its own credentials; `client_id` is not a secret.
- The token represents the client/workload, not inherently an end user.
- The flow does not use authorization codes, redirect URIs, interactive consent screens, or ID tokens.
- Scopes and audiences/resources must be constrained per API and task.
- Access tokens are sent to the RS; client secrets are used only at the token endpoint.
- The RS verifies tokens and enforces permissions on tenants/objects/actions.
- Usually request a new access token upon expiration; do not assume refresh tokens exist.
- Cache tokens, synchronize token requests, and avoid retry storms.
- Protect credentials, rotate, and revoke systematically.
- `private_key_jwt`, mTLS, and workload identity can reduce shared-secret risk when configured properly.
- When acting on behalf of a user is required, explicit delegation must be used.

Client Credentials is simple in step count yet remains a critical security boundary: credentials identify which workload is calling, tokens restrict permitted APIs and actions, and the resource server is responsible for enforcing permissions on real data. When these three parts are managed separately and remain revocable, machine-to-machine tasks can run automatically while preserving traceability and bounded access scope.
