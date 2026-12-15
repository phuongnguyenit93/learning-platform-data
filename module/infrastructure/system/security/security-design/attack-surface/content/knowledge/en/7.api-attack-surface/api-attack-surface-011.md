# API authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of API authentication and distinguish authentication from authorization.
- Identify actors, credentials, trust boundaries, and assets requiring protection in APIs.
- Select appropriate authentication mechanisms for users, applications, and workloads.
- Design lifecycles for API keys, access tokens, refresh tokens, client certificates, and signing keys.
- Verify Bearer tokens, JWTs, OAuth 2.0, and OpenID Connect in proper context.
- Mitigate credential theft, replay, token confusion, brute force, and authentication misconfigurations.
- Test and monitor API authentication within approved scope.

## 1. What is API authentication?

**API authentication** is the process by which an API verifies the identity of the party sending a request. The caller may be an end user, mobile application, frontend, service-to-service workload, partner, or automated system.

Upon receiving a request, an API must answer: "Who or what component is calling?" After verifying identity, the system checks permissions: "Which actions on which resources is this identity allowed to perform?" These two steps are related yet serve distinct purposes.

An API may receive a request over HTTPS, validate an access token, identify the subject and client, and then enforce an authorization policy. Even with a valid token, if the subject lacks permission to read the requested record, the API must deny the operation.

Authentication is a crucial element of the API attack surface because APIs interact with diverse clients, credential types, and trust boundaries. An authentication flaw can allow unauthorized access; token management errors can expose user identities and privileges; misconfigurations across APIs can allow tokens issued for one service to be accepted by another.

### 1.1. Distinguishing authentication and authorization

| Concept | Question | Example |
|---|---|---|
| Authentication (AuthN) | Who is calling the API? | Verifying an access token signature and identifying the subject |
| Authorization (AuthZ) | What is the subject allowed to do? | Checking whether the user has permission to read profiles in their tenant |
| Accounting / audit | What happened? | Recording actor, action, resource, outcome, and timestamp |

Successful authentication does not mean the request is permitted. The API must verify authorization at each endpoint and on each object, even if a gateway already validated the token.

### 1.2. Where does API authentication sit in the attack surface?

Authentication scope includes:

- Login, token issuance, token refresh, logout, and credential revocation endpoints.
- API gateways, reverse proxies, identity providers, and authorization servers.
- API keys, client secrets, access tokens, refresh tokens, cookies, and certificates.
- Configurations for issuers, audiences, signing keys, JWKS, and trust relationships.
- Credential storage across browsers, devices, servers, CI/CD, and secret managers.
- Authentication middleware, JWT/OAuth libraries, caches, and introspection endpoints.
- Logs, audit trails, alerts, and incident playbooks for exposed credentials.

Examine the entire lifecycle from credential issuance, storage, transmission, verification, usage, and renewal through expiration or revocation.

## 2. Threat model and assets to protect

Before selecting an authentication mechanism, identify who calls the API, from where, for what purpose, and which assets the API can affect.

### 2.1. Actors and client types

| Actor / Client | Example | Authentication Needs |
|---|---|---|
| End user | Browsers, mobile apps | Verify user and login session |
| First-party frontend | Web apps built by the same organization | Use user authentication flows aligned with architecture |
| Backend workload | Service calling service | Verify workload identity and permission scope |
| Integration partner | External systems calling APIs | Dedicated partner credentials with revocation and quotas |
| Automation / CI/CD | Deployment jobs or scheduled tasks | Short-lived credentials or workload federation |
| Administrators | Operations tooling | MFA, elevated privileges, and session controls |

Never assume every request from an internal network is trustworthy. Internal workloads can be compromised; tokens can leak; service accounts can hold overly broad permissions.

### 2.2. Authentication assets

- User identities and workload identities.
- API keys, client secrets, passwords, private keys, and certificates.
- Access tokens, refresh tokens, session cookies, and signing keys.
- Identity providers, authorization servers, JWKS endpoints, and federation configs.
- Access to sensitive data, administrative functions, and sensitive APIs.
- Authentication logs, issuance/revocation history, and investigation evidence.

### 2.3. Common threats

| Threat | Example | Impact |
|---|---|---|
| Credential theft | API keys or refresh tokens leaked in source code or logs | Unauthorized access |
| Brute force / credential stuffing | Testing many passwords or leaked credentials | Account takeover, resource exhaustion |
| Token replay | Copied tokens reused from another location | User or workload impersonation |
| Token confusion | API accepts tokens with the wrong issuer or audience | Tokens from another system are accepted |
| Weak validation | Skipping signature, expiration, or algorithm checks | Forged or expired tokens accepted |
| Overprivileged client | Client credentials holding broad admin privileges | Increased blast radius |
| Secret lifecycle failure | Unrotated secrets, unrevoked when staff depart | Old credentials keep working |
| Downgrade / misconfiguration | Allowing unexpectedly weak auth mechanisms | Bypassing authentication policy |
| Session fixation / theft | Session IDs hijacked or reused | User impersonation |
| Availability attack | Expensive auth requests or excessive introspection calls | API or identity service overload |

The threat model must link each threat to endpoints, credentials, actors, trust boundaries, exploitation conditions, impact, and controls.

## 3. API authentication design principles

### 3.1. Authenticate at the right boundary

Authenticate requests at the point where the API assumes responsibility for protecting resources. A gateway can centralize authentication, yet services still need to verify tokens or identity assertions passed via a trusted mechanism. Never trust client-set headers like `X-User`, `X-Role`, or `X-Tenant`.

If the gateway injects identity headers, ensure clients cannot spoof headers past the gateway and services accept headers only over authenticated, restricted, and properly protected channels.

### 3.2. Match mechanisms to client types

- Interactive users: use OpenID Connect or an appropriate identity federation mechanism.
- Server-to-server apps: use OAuth 2.0 client credentials, workload identity federation, or mTLS depending on architecture.
- Simple partner integrations: may use API keys or request-signing mechanisms with narrow scope, if requirements are met.
- Administrators: use enterprise identities, MFA, and time-bound elevated privileges.

Never share a single static API key across different users, services, and environments.

### 3.3. Protect credentials throughout their lifecycle

Credentials must have an owner, purpose, permission scope, storage location, lifetime, rotation mechanism, and revocation path. Never embed secrets in source code, container images, logs, URLs, public tickets, or overly shared environment variables.

Prefer short-lived credentials or federation where platforms support them. When long-lived secrets are unavoidable, restrict permissions, store in a secret manager, audit access, and schedule rotation.

### 3.4. Deny by default

If credentials are missing, invalid, expired, unverifiable, or mismatched for the API, reject the request. If an identity provider or introspection service is unavailable, define fallback behavior explicitly; never fail open to bypass authentication for availability.

### 3.5. Separate authentication from authorization

Tokens prove identity or client identity, yet object permissions must be checked in business context. Never infer access rights merely from holding a valid token or knowing an unguessable ID.

## 4. HTTP authentication and Bearer tokens

### 4.1. Authorization header

HTTP typically transmits credentials via the `Authorization` header. Example with a Bearer token:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

This example illustrates format only; never place real tokens in documentation, logs, or public examples.

A Bearer token means whoever holds the token can use it. If stolen, anyone can use it until it expires or is revoked under the active mechanism. Protect tokens across storage, transit, and processing.

### 4.2. Basic authentication

Basic authentication Base64-encodes a username and password in the header. Base64 is not encryption. Basic auth should only be used in controlled situations and always over TLS; it is unsuitable as a default for modern public APIs.

If required for support, restrict endpoints, defend against brute force, protect passwords, support rotation, and never log the `Authorization` header.

### 4.3. Bearer tokens

Bearer tokens may be JWTs or opaque tokens. The API must know the token type and corresponding verification method. Never attempt to parse a token as a JWT simply because it contains dots; opaque tokens typically require introspection or a trusted lookup at the authorization server.

### 4.4. Never transmit credentials in URLs

Never place API keys, passwords, or access tokens in query strings or URL paths. URLs frequently appear in browser history, reverse proxy logs, analytics, referrers, and monitoring systems. Use headers or protocol-supported secure transport mechanisms.

## 5. API keys and client secrets

An API key typically identifies an application or consumer for quotas, attribution, and basic access control. It does not necessarily authenticate a human user and does not replace object-level authorization.

### 5.1. When to use API keys?

API keys can fit low-sensitivity APIs or narrowly scoped server-to-server integrations when the organization maintains issuance, scoping, monitoring, and revocation workflows. For sensitive data or privileged actions, use stronger mechanisms or combine additional controls.

Never embed secret API keys in frontend code or mobile binaries where users can extract them. If a public client requires an identifier, use a public identifier paired with rate limits and appropriate controls; do not treat that identifier as a secret.

### 5.2. API key lifecycle

A secure workflow should include:

1. Generate keys with a cryptographic random number generator of sufficient entropy.
2. Bind each key to a single consumer, owner, environment, and use case.
3. Display the secret only once upon issuance if the model supports it.
4. Store salted hashes properly or use a secret manager; avoid unnecessary plaintext storage.
5. Restrict scopes, quotas, lifetimes, and allowed APIs.
6. Record usage counts, last-used timestamps, and access sources per policy.
7. Rotate with controlled transition windows.
8. Revoke immediately upon exposure, end of need, or loss of accountable owner.

Never reuse the same key across development and production. Never share one key across multiple partners because it obscures abuse attribution and prevents individual revocation.

### 5.3. Client secrets

A client secret is an OAuth client credential. Keep secrets inside backends or secret managers; never embed them in browser JavaScript or native applications. Native and browser apps are public clients that cannot protect static secrets like server-side confidential clients.

For public clients, use Authorization Code Flow with PKCE per OAuth/OIDC design rather than embedding client secrets in apps.

## 6. OAuth 2.0 and OpenID Connect

### 6.1. What problem does OAuth 2.0 solve?

OAuth 2.0 is an authorization framework enabling clients to obtain limited access to resource servers via an authorization server. OAuth access tokens represent permissions or scopes granted by configuration.

OAuth 2.0 does not itself define a complete user sign-in standard. To authenticate users and obtain standardized identity claims, OpenID Connect (OIDC) is typically built atop OAuth 2.0.

### 6.2. Core roles

| Role | Meaning |
|---|---|
| Resource Owner | Entity owning rights to resources, usually an end user |
| Client | Application requesting access |
| Authorization Server | Authenticates or handles consent and issues tokens |
| Resource Server | API receiving and validating access tokens to protect resources |

### 6.3. Authorization Code Flow with PKCE

For applications with interactive users, Authorization Code Flow with PKCE is standard practice. PKCE binds the authorization code to a client-generated verifier, reducing interception and misuse risks.

High-level flow:

~~~text
User / Client
     |
     | 1. Authorization request + code challenge
     v
Authorization Server
     |
     | 2. Authenticate user / obtain consent
     v
User
     |
     | 3. Redirect with authorization code
     v
Client
     |
     | 4. Token request + code verifier
     v
Authorization Server
     |
     | 5. Access token (and optional refresh token)
     v
Client
     |
     | 6. API request with access token
     v
Resource Server
~~~

In practice, strictly validate exact redirect URIs, `state` for authorization-response CSRF protection, `nonce` in OIDC where applicable, PKCE verifiers, and protocol parameters. Never allow arbitrary redirect URIs or broad wildcards.

### 6.4. Client Credentials Flow

Client Credentials Flow fits confidential clients calling APIs under their own identity rather than representing an interactive user. The client authenticates with the authorization server to receive a scoped access token.

Example use case: an internal worker calling a reporting API. The token should be bound to the workload identity, the target API's audience, and least-privilege scopes. Never use client credentials to impersonate users or bypass business authorization.

### 6.5. Flows to avoid or scrutinize carefully

Resource Owner Password Credentials Grant (password grant) should not be used in new systems because the client directly handles user passwords and weakens modern delegation models. Implicit flow is likewise no longer recommended for new applications; Authorization Code with PKCE is preferred.

### 6.6. OpenID Connect ID tokens and access tokens

OIDC adds an ID token to deliver user authentication assertions to the client. Access tokens are sent to resource servers to invoke APIs. The two token types serve different purposes:

| Token | Intended Recipient | Purpose |
|---|---|---|
| ID token | OIDC client | Authentication assertion about login session and subject |
| Access token | Resource server / API | Grants API access by audience and scopes |
| Refresh token | OAuth client | Requests fresh access tokens per policy |

Never send ID tokens to APIs in place of access tokens. APIs must validate access tokens against their own audience and policies.

## 7. JWTs and token verification

JWT is a format for representing claims that may be signed or encrypted. In API authentication, signed JWTs often serve as access tokens, though not every JWT is an access token.

A signed JWT (JWS) typically has three Base64URL parts: header, payload, and signature. Header and payload are readable; the signature verifies integrity and issuer when validated correctly. Never put secrets or sensitive data in the payload merely because the token is signed.

### 7.1. Key claims

| Claim | Meaning | Verification |
|---|---|---|
| `iss` | Issuer | Must match trusted configured issuer |
| `sub` | Subject | Principal identifier; interpret relative to issuer |
| `aud` | Audience | Must include the API/resource server receiving the token |
| `exp` | Expiration time | Token must not be expired |
| `nbf` | Not before | Must not be accepted before this time |
| `iat` | Issued at | Supports issuance-time checks per policy |
| `jti` | JWT ID | Supports tracing or replay prevention if implemented |
| `scope` / `roles` | Permissions or roles | Interpreted under API policy; does not replace object checks |

Claim names and structures vary across issuers. APIs need an explicit token contract rather than assuming all providers share one schema.

### 7.2. JWT verification steps

APIs should enforce these checks:

1. Accept only token formats and signing algorithms configured for that issuer.
2. Verify signature using trusted keys from configuration or a JWKS endpoint pinned per issuer.
3. Validate `iss` strictly.
4. Validate `aud` includes the target API.
5. Validate `exp`, `nbf`, and a small, defined clock skew.
6. Validate token type or `typ` when required by the token contract.
7. Validate required scopes, roles, or claims per policy.
8. Enforce business authorization after authentication succeeds.

Never trust `alg`, `jku`, `x5u`, or key URLs declared by an untrusted token to decide key sources or algorithms. Never accept unconfigured algorithms. Key retrieval must be tied to a trusted issuer and controlled JWKS mechanism.

### 7.3. JWKS and key rotation

JWKS is the public key set exposed by an issuer so resource servers can verify token signatures. APIs typically select keys by `kid`, fetching keys from a configured trusted JWKS endpoint, validating algorithms, and caching sensibly.

During signing-key rotation, multiple keys may be valid concurrently for a window. Resource servers must refresh JWKS securely, cache with bounds, handle new `kid` values, and avoid unbounded fetching per request to mitigate DoS risk.

Never automatically trust a new key merely because a token contains a `kid` or key URL. Keys must come from the trusted issuer's key set.

### 7.4. JWTs do not automatically solve revocation

JWT access tokens are typically validated locally and remain valid until `exp` unless the API implements additional controls such as denylists, introspection, version checks, or short lifetimes. Balance token lifetime, revocation requirements, and state-lookup overhead.

For sensitive permissions, consider short-lived access tokens, introspection, or session/client-bound revocation depending on architecture. Never assume client-side logout immediately invalidates issued tokens at every resource server.

## 8. Opaque tokens, introspection, and sessions

### 8.1. Opaque access tokens

An opaque token is a string carrying no self-verifiable claims for the resource server. The API sends the token to the authorization server's introspection endpoint—or performs a trusted internal lookup—to verify active status, subject, client, scopes, and metadata.

The benefit is centralized state verification and faster revocation. The trade-off is dependency on the availability, latency, credentials, and capacity limits of the introspection service.

### 8.2. Introspection

When using introspection:

- Allow only authenticated resource servers to call the endpoint.
- Protect TLS and credentials between resource server and authorization server.
- Cache results for durations aligned with revocation requirements.
- Handle timeouts or errors fail-closed for sensitive resources.
- Never log raw tokens or responses containing sensitive data.
- Validate audience, scopes, and active status per contract.

Caching too long delays revocation effect; not caching increases load on the authorization server. Base cache TTL on risk.

### 8.3. Sessions and cookies

Some APIs use session cookies instead of Bearer tokens. Cookies should carry appropriate attributes:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: inaccessible to client-side JavaScript.
- `SameSite`: mitigates certain CSRF scenarios per architecture.
- `Path` and `Domain` scoped as needed.

Cookie authentication requires CSRF protection because browsers automatically attach cookies per browser rules. Rotate session IDs after login or privilege changes to reduce session fixation. Enforce idle and absolute session timeouts, logout/revocation, and secure storage.

## 9. Machine-to-machine authentication

APIs between workloads must verify workload identities, not merely IP addresses or network location.

### 9.1. Client credentials and workload identity

Client Credentials Flow issues tokens to confidential clients. Where platforms support it, workload identity federation or managed identities avoid storing long-lived secrets in applications.

Workload tokens should restrict:

- Specific subject/client.
- Target API audience.
- Necessary scopes or roles.
- Short lifetimes.
- Permitted environments or workload identities.

### 9.2. Mutual TLS (mTLS)

mTLS requires both client and server to authenticate certificates during the TLS handshake. It works well for service-to-service or partner links requiring certificate-based identity.

Manage:

- Accepted CAs or trust bundles.
- SAN/identity mapping and certificate policies.
- Certificate lifetime, rotation, and revocation.
- Private key protection.
- Mapping certificate identities to principals and API permissions.
- Proxy/load balancer controls so client identity cannot be spoofed via headers.

mTLS authenticates the peer at the TLS layer; it does not decide endpoint or object permissions. APIs still require authorization.

### 9.3. Request signing and HMAC

Some integration APIs use request signatures backed by shared secrets or private keys. Signatures can bind method, path, body hash, timestamp, and nonce to detect tampering or replay.

Designs must specify consistent canonicalization, timestamp windows, nonce stores or anti-replay mechanisms, key IDs, rotation, and clock skew handling. If server and client canonicalize requests differently, valid signatures may be rejected or verified unexpectedly.

Avoid inventing custom signing protocols when proven standards or mechanisms exist. Keep HMAC secrets confidential and never share them across consumers.

## 10. Token storage and client-side protection

Tokens are safe only when the entire storage and usage path is controlled.

### 10.1. Browser applications

No single token-storage option fits every architecture. Evaluate XSS risk, CSRF risk, JavaScript access, and deployment model.

In a Backend for Frontend (BFF) architecture, the browser holds a protected session cookie; the BFF stores tokens server-side and calls APIs on the client's behalf. This keeps access tokens out of browser JavaScript, though the BFF must handle sessions, CSRF, authorization, and cookie security.

If an SPA holds tokens client-side, limit token lifetime, mitigate XSS, avoid storing long-lived secrets, and pick storage per threat model. Local storage can be read by JavaScript under XSS. `HttpOnly` cookies block JavaScript access but require CSRF defenses.

### 10.2. Mobile and native apps

Native apps are public clients. Never embed static client secrets and treat them as confidential. Use Authorization Code with PKCE via the system browser or appropriate user agent; store refresh tokens in platform-provided secure storage and apply device-binding policies where appropriate.

Do not log tokens, place tokens in insecure deep links, or send tokens to unintended domains.

### 10.3. Backends and workloads

Backends should retrieve credentials from secret managers or workload identity. Restrict secret read access, log retrievals, rotate upon suspected exposure, and never include secrets in logs or exception messages.

CI/CD should use short-lived credentials separated by environment. Never expose production tokens to jobs running on untrusted pull requests.

## 11. Token lifecycle: issuance, refresh, rotation, and revocation

### 11.1. Access tokens

Access tokens should have lifetimes matched to sensitivity and revocation capabilities. Overly long tokens extend exposure windows if leaked; overly short tokens increase authorization server load and degrade UX.

Base lifetimes on risk, client type, refresh flow, and state-checking ability.

### 11.2. Refresh tokens

Refresh tokens are high-value because they mint new access tokens. Protect them more strictly than access tokens:

- Store in locations appropriate to the client type.
- Use rotation if supported by the authorization server.
- Detect reuse of superseded refresh tokens.
- Bind tokens to the client/session and appropriate scope.
- Revoke on logout, password change, compromise detection, or client deactivation per policy.
- Never log tokens in logs or analytics.

For public clients, refresh token rotation and sender-constrained tokens mitigate certain risks when implemented in line with authorization server capabilities.

### 11.3. Rotation and key rollover

Rotation needs a transition workflow: issue new credentials, update consumers, verify operation, and revoke old credentials. Record owners, timestamps, and outcomes so legacy secrets do not linger unexplained.

Signing-key rotation requires coordination between issuers and resource servers—publishing new keys, allowing validation of in-flight tokens during transition, and retiring old keys on schedule or during incidents.

### 11.4. Revocation

API keys, client credentials, refresh tokens, sessions, or certificates can each be revoked via their respective mechanisms. For self-contained JWT access tokens, immediate revocation generally requires supplemental checks or short lifetimes. Incident response playbooks must know exact credential types and where status is verified.

## 12. API gateways and multi-layer authentication

API gateways can perform TLS termination, token checks, rate limiting, routing, and metadata logging. However, the gateway must not become an excuse for backends to trust every request coming from an internal network.

Principles:

- Gateways must strip or overwrite client-supplied identity headers.
- Backends accept traffic only from the gateway or controlled paths.
- Forwarded identities must have integrity protection.
- Sensitive services can independently verify tokens or gateway assertions.
- Object and business authorization remains enforced at the responsible service.
- Eliminate direct access paths bypassing the gateway if the design relies on gateway controls.

Where gateways and backends enforce different policies, clearly document which layer checks issuer, audience, scopes, rate limits, and authorization.

## 13. Secure authentication error handling

HTTP statuses and responses must be consistent so clients handle errors without exposing internal details.

| Scenario | Common Response | Notes |
|---|---|---|
| Missing or invalid credentials | 401 Unauthorized | May include appropriate `WWW-Authenticate` |
| Authenticated but insufficient rights | 403 Forbidden | Do not leak data caller is unauthorized to view |
| Expired token | 401 Unauthorized | Client may refresh via valid flow |
| Auth rate limit hit | 429 Too Many Requests | May include `Retry-After` |
| Temporary identity provider failure | 5xx or appropriate service error | Do not bypass authentication |
| Revoked credential | 401 Unauthorized | Log event per policy |

Never return messages like "user exists but password wrong" if that facilitates account enumeration. Never put stack traces, tokens, secrets, signing keys, or internal configs into responses.

## 14. Logging, monitoring, and incident response

### 14.1. Events to record

- Timestamp and authenticated endpoint.
- Verified client ID or principal.
- Issuer, audience, and key ID at an appropriate level.
- Authentication outcome and safely categorized reason.
- Scopes or permissions used.
- Protected/anonymized token ID or session ID if needed for tracing.
- IP, device, or workload metadata per privacy policy.
- Issuance, refresh, rotation, revocation, and policy-change events.
- Correlation ID linking requests across gateway and service.

Never log raw access tokens, refresh tokens, API keys, passwords, client secrets, or private keys. Never log full `Authorization` headers. When linking events, use non-sensitive identifiers or approved hashes.

### 14.2. Signals warranting alerts

- Repeated authentication failures from one source or across many accounts.
- An API key used from an unusual environment or source.
- Tokens presented with wrong audience or issuer.
- Refresh token reuse or activity after revocation.
- Client credentials used outside expected hours or environments.
- Unapproved changes to signing keys, JWKS, or trust configurations.
- A service account invoking sensitive APIs beyond baseline.
- Spikes in introspection errors or authorization server latency.
- Tokens or secrets appearing in logs, repositories, or artifacts.

### 14.3. Responding to exposed credentials

1. Identify credential type, owner, issuer, client, and potentially impacted APIs.
2. Preserve relevant logs and evidence; never paste secrets into insecure tickets or chats.
3. Revoke or disable the credential via its mechanism.
4. Rotate secrets, signing keys, or certificates if compromise is indicated.
5. Audit usage history, attained privileges, and accessed data.
6. Identify the leak source such as repository, CI/CD, logs, endpoints, or devices.
7. Narrow privileges, fix configs, and re-verify consumers.
8. Confirm legacy credentials are no longer accepted and update inventory.

When credentials serve multiple consumers, map dependencies prior to rotation if circumstances allow. During active incidents, prioritize blocking unauthorized access per incident response procedures.

## 15. Scoped API authentication testing

Testing must explicitly define APIs, environments, clients, principals, token types, and limits. Never use real out-of-scope credentials or attempt accessing other users' data.

| Category | Cases to Verify | Expected Outcome |
|---|---|---|
| Missing credential | Call API with no credential | Rejected |
| Invalid credential | Token with wrong signature, key, or format | Rejected |
| Expiration | Expired token or before `nbf` | Rejected |
| Issuer / audience | Token from another issuer or for another API | Rejected |
| Algorithm | Algorithm outside allowlist | Rejected |
| Key rotation | Valid token with new key during rollover | Verified per policy; untrusted keys rejected |
| Scope | Token lacking required scope | Rejected |
| Object authorization | Principal accesses out-of-scope object | Rejected |
| Refresh | Expired, revoked, or reused refresh token | Does not issue new token |
| API key | Expired, revoked, or mismatched client key | Rejected |
| mTLS | Untrusted, expired, or mis-mapped certificate | TLS/client auth rejected |
| Replay | Signed request or sender-constrained token reused against policy | Detected or rejected per design |
| Rate limit | Auth attempts exceeding threshold | Throttled with telemetry |
| Error handling | Identity provider timeout or introspection error | Does not fall back to allow |
| Logging | Auth success/failure and rotation | Audited without leaking credentials |

### 15.1. Testing after changes

Re-evaluate when:

- Adding new issuers, clients, or API audiences.
- Changing OAuth/OIDC flows, redirect URIs, or PKCE.
- Changing signing algorithms, JWKS, or key rotation.
- Changing gateways, proxies, or identity headers.
- Adding scopes, roles, service accounts, or trust relationships.
- Changing token lifetimes, refresh policies, or revocation.
- Changing token storage in browser, mobile, or backend.
- Adding mTLS, request signing, or partner integrations.

Link every finding to endpoints, clients, principals, configurations, evidence, owners, and re-verification outcomes.

## 16. Design example: customer profile API

Suppose a platform has a web application for end users and an internal worker calling a profile API.

### 16.1. Interactive users

- Users sign in via OIDC Authorization Code Flow with PKCE.
- Clients obtain sessions per chosen architecture; with BFF, tokens stay server-side and browsers hold protected cookies.
- The API receives access tokens scoped to the correct audience.
- The API verifies issuer, signature, expiration, and scopes.
- The service checks the user has permission on profiles within their tenant.

### 16.2. Internal workloads

- Workers use workload identity or Client Credentials Flow.
- The authorization server issues tokens carrying the profile API audience and minimal scopes.
- The API validates client identity and permissions on invoked functions.
- Tokens are short-lived; credentials rotate or federate per policy.
- Audit logs link client, action, and resource without storing raw tokens.

### 16.3. Overall controls

| Layer | Control |
|---|---|
| User authentication | OIDC, Authorization Code with PKCE |
| Workload authentication | Workload identity or client credentials |
| Token validation | Signature, issuer, audience, expiry, token type |
| Authorization | Scopes/roles and object-, tenant-level checks |
| Credential storage | Secure storage, secret manager, short-lived tokens |
| Gateway | TLS, header hygiene, rate limits, and telemetry |
| Monitoring | Failed auth, token misuse, refresh reuse, and secret exposure |
| Incident response | Revoke, rotate, investigate, and verify |

This example shows one API can serve multiple client types. Each client needs fitting identities and credentials, while the API applies consistent verification and resource-level authorization.

## 17. Common mistakes

- **Equating authentication with authorization:** a valid token does not grant access to every object.
- **Using API keys as user identity:** keys generally identify clients or consumers, not end users.
- **Embedding client secrets in SPAs or mobile apps:** secrets can be extracted.
- **Accepting JWTs merely because they parse:** readable payloads do not prove signatures or claims are valid.
- **Skipping audience checks:** tokens meant for another API get accepted.
- **Trusting issuer or key URLs from tokens:** lets tokens influence key sources or trust config.
- **Omitting credential rotation or revocation:** old secrets keep working after losing owners.
- **Using overly long access tokens:** extends abuse windows if credentials leak.
- **Sending ID tokens to APIs:** confuses ID token and access token roles.
- **Trusting client-sent identity headers:** clients can assert arbitrary users or roles.
- **Failing open when identity services fail:** weakens authentication boundaries during outages.
- **Logging raw tokens:** creates extra credential stores exposed to misuse.
- **Relying on the gateway and skipping service authorization:** alternative paths may bypass the gateway or leave object permissions unchecked.

## 18. API authentication review checklist

- [ ] Each API has a defined owner, client types, and authentication mechanism.
- [ ] Authentication and authorization are clearly separated.
- [ ] Each client has distinct credentials, appropriate scopes, and lifetimes.
- [ ] No secrets appear in URLs, source code, frontend bundles, or logs.
- [ ] API keys have owners, sufficient entropy, secure storage, rotation, and revocation.
- [ ] Public clients use proper flows without relying on embedded client secrets.
- [ ] OAuth/OIDC redirect URIs, `state`, `nonce`, and PKCE are verified per flow.
- [ ] The API distinguishes ID tokens, access tokens, and refresh tokens.
- [ ] JWTs verify signature, issuer, audience, expiration, algorithms, and token type.
- [ ] JWKS are fetched only from trusted issuers with a key-rotation process.
- [ ] Opaque token introspection defines timeouts, caching, and failure policies.
- [ ] Refresh tokens are protected, with rotation and reuse detection evaluated.
- [ ] Workload identity, mTLS, or request signing is configured with least privilege where needed.
- [ ] Gateways do not trust client-supplied identity headers.
- [ ] Backends enforce endpoint, object, and tenant authorization.
- [ ] Rate limits and anti-brute-force controls match client types.
- [ ] Auth failures never leak internal details and never fall back to allow.
- [ ] Logs support tracing without capturing raw credentials.
- [ ] Alerts, revoke/rotate playbooks, and leaked-credential response exist.
- [ ] Testing stays within approved scope and is re-verified after changes.

## Conclusion

API authentication verifies the identity of users, applications, or workloads calling an API. Secure design pairs mechanisms with client types, protects credentials across their entire lifecycle, and validates tokens against issuer, audience, signature, expiration, and policy. Authentication must accompany endpoint- and object-level authorization, secret-free logging, revocation capability, and scoped testing. When maintained alongside an inventory and change tracking, these controls reduce impersonation, token abuse, and unauthorized API access.
