# Client Credentials Grant and Non-Human Principals

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, services frequently need to call another service's API without an end user directly participating. For example, an invoicing service reading order data, an inventory synchronization workload, or a background process aggregating reports. OAuth 2.0 provides the **Client Credentials Grant** for this scenario: the client authenticates its own application/workload identity with the authorization server and receives an access token representing that client.

The key point is that the token is issued based on the client's own permissions, not permissions delegated by a signed-in user. There is no browser redirect step, no user entering a password, and no ID token issued merely because the client received an access token. If a service needs to act on behalf of a specific user, the Client Credentials Grant alone does not carry that delegation; an appropriate delegated authorization model is required.

OAuth 2.0 is an authorization framework; OpenID Connect adds the user authentication layer. The Client Credentials Grant belongs to OAuth 2.0 and serves machine-to-machine communication. This lesson applies to backends, APIs, cloud workloads, containers, batch jobs, and services in general; it does not depend on Java or Spring Security.

## 1. What is machine-to-machine?

Machine-to-machine (M2M) is communication between software components without an end user directly involved in each call. Each component may run on servers, containers, virtual machines, cloud platforms, or automation environments.

Some typical scenarios:

- An order service calls an inventory service to check stock levels.
- An invoicing service fetches order data to generate invoices.
- A background process sends periodic reports to an analytics API.
- A software deployment workload calls an infrastructure management API.
- A data synchronization service syncs data between two systems within the same organization.

In these scenarios, the system needs to know **which workload** is calling, which resources the workload is allowed to access, and within what scope those permissions are valid. There is not necessarily a user to authenticate at the time of the API call.

Each workload should have its own distinct client identity. If all services share a single credential, the system struggles to limit permissions, trace activities, and revoke a compromised component without impacting others.

## 2. What problem does the Client Credentials Grant solve?

The Client Credentials Grant allows a confidential client to exchange its own credentials for an access token. The authorization server authenticates the client, evaluates the permissions granted to that client, and issues a token matching the resource, scope, and policy.

This flow is appropriate when:

- The client is an application or workload capable of protecting its credentials.
- Access permissions belong to the client or workload itself.
- Direct end-user consent is not required for each token issuance.
- The authorization server can clearly determine which APIs the client is allowed to call.

This flow is not appropriate when a service needs to represent a specific user, requires user consent, or needs to prove a user has authenticated via OIDC. In those cases, a grant or token exchange with user context is needed.

## 3. The subject of the access token is the client/workload

In user-facing flows, a token is typically bound to an authenticated user or permissions delegated by a user. In the Client Credentials Grant, the token represents the authenticated client.

For example, a reporting service may receive a token with the `report.read` permission. The resource server understands that the request comes from the reporting workload granted permission to read reports. That token does not prove any employee has signed in, nor does it prove a specific user consented to that action.

Distinguish the following:

| Concept | Meaning in Client Credentials |
|---|---|
| Client | Application/workload registered with the authorization server |
| Client ID | Identifier of the client registration |
| Client credential | Secret, private key, certificate, or workload identity proof |
| Token subject | Principal represented by the token; under an appropriate profile and policy, usually the client/workload |
| Resource server | API that receives and validates the access token |
| Scope | Permissions granted by the authorization server to the client |
| End user | Does not participate directly in this grant |

With a JWT access token following an agreed profile, the `sub` claim may represent the client principal in this grant. Some systems also include a `client_id` claim or a custom claim to represent the application. With an opaque access token, the resource server cannot read the subject itself and needs introspection or a verification mechanism provided by the authorization server. Do not assume claim names or token structures on your own; follow the issuer's contract.

## 4. Client Credentials Grant flow

The client sends a token request to the token endpoint using `grant_type=client_credentials` and authenticates using the registered method. The authorization server validates the client, grant, scope, resource, and policy before issuing the access token.

~~~mermaid
sequenceDiagram
    participant S as Service Client
    participant V as Secret/Key Store
    participant AS as Authorization Server
    participant API as Resource Server
    S->>V: Retrieve credential or signing request
    V-->>S: Usable credential/proof
    S->>AS: POST /token, grant_type=client_credentials
    Note over S,AS: Client authentication per registration
    AS->>AS: Verify client and policy
    AS->>AS: Check scope, resource, and grant
    AS-->>S: Access token and expires_in
    S->>API: Request with Bearer access token
    API->>API: Verify token and permissions
    API-->>S: API response
~~~

There is no authorization endpoint, redirect URI, authorization code, or consent screen in this standard flow. The client calls the token endpoint directly from a trusted server or workload environment.

## 5. Token request example

The example below uses `client_secret_basic` for illustration. Client ID and secret must be managed separately; values in the example are placeholders only.

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

The authorization server authenticates the client via the registered method, then checks whether the client is authorized to request `inventory.read`. If the system supports the `resource` parameter per RFC 8707, the client can specify the target resource so the token is restricted to the appropriate audience.

Do not send `client_secret` in the URL or query string. Do not log the `Authorization` header or body containing credentials in access logs, traces, or monitoring tools.

## 6. Token response example

If the request is valid, the authorization server may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

The illustrative response indicates the token is a Bearer token with a 300-second lifetime and the granted scope is `inventory.read`. The actual token may be an opaque string or a JWT depending on the authorization server's design.

Normally, the Client Credentials Grant does not return a refresh token. According to OAuth 2.0, the authorization server should not issue a refresh token for this grant in the standard flow; the client typically re-authenticates at the token endpoint when a new access token is needed. If a provider has a custom renewal mechanism, understand its contract and lifecycle thoroughly—do not assume a refresh token is always present.

## 7. Client authentication is the foundation of the grant

The Client Credentials Grant is intended for confidential clients. The client must prove its identity using a registered method, for example:

- `client_secret_basic`: the client sends the client ID and secret via HTTP Basic over TLS.
- `private_key_jwt`: the client signs a JWT assertion with a private key; the authorization server verifies it using the registered public key.
- `tls_client_auth`: the client proves possession of a certificate via mutual TLS.
- `self_signed_tls_client_auth`: the client uses a self-signed certificate registered according to policy.

Not every authorization server supports all methods. Configure client registration explicitly and choose a method suited to the operating environment.

The Client ID is a public identifier, not a secret. A secret packaged into an application distributed to users can be extracted. Therefore, do not use the Client Credentials Grant directly from an SPA or mobile application as a way of hiding a secret. If a frontend needs to call an API, use a flow suitable for public clients or a trusted backend acting as a confidential client.

## 8. Choosing credentials for workloads

Credentials must match how the workload is deployed and the trust level of its environment.

| Credential | How it works | Operational notes |
|---|---|---|
| Client secret | Symmetric secret issued by the authorization server | Store in a secret manager; rotate and revoke periodically |
| Private key | Client signs an assertion or proof with a private key | Prefer HSM/KMS or workload key store; make non-exportable if possible |
| mTLS certificate | Client proves possession of the private key matching the certificate | Manage PKI, expiration, trust chain, and revocation |
| Workload identity federation | Workload proves identity to a trusted platform to exchange for a credential/token | Bind issuer, subject, audience, and environment policies |

For workloads on cloud or container platforms, identity federation or short-lived credentials can be used instead of long-lived static secrets. Specific mechanisms vary by platform, but the principle is that the authorization server only trusts a configured issuer and workload identity—never trusting self-asserted values in a request.

### Web backend

A web backend has a server-side environment to hold credentials and can usually act as a confidential client. The backend can use Client Credentials to call internal APIs on behalf of the service itself. If a request originates from a signed-in user, the backend must maintain the user/delegation context separately; do not replace a user token with a client-only token and treat the two permission types as equivalent.

### SPA and mobile

SPAs running in a browser and mobile apps distributed to users are public clients in most cases. Do not embed a shared client secret or private key into the bundle or binary to invoke Client Credentials. If M2M is needed, place the confidential client in a backend/BFF or trusted workload; the frontend uses an appropriate public-client flow to represent the user.

### Service-to-service and workloads

This is the typical environment for Client Credentials: each service or workload has its own registration and credential, a clear audience, minimal scope, and a rotation/revocation policy. Containers, batch jobs, and cloud workloads should prefer short-lived workload identities or federation when supported by the platform.

## 9. Scope and audience limit permissions

Scope describes the type of operation or permission the client requests. For example:

~~~text
inventory.read
inventory.reserve
invoice.create
report.read
~~~

The authorization server decides which scopes are granted based on client registration, policy, resource, and other constraints. A client cannot expand its permissions simply by sending additional scopes in the request.

Audience or resource identifies the API/resource for which the token is issued to access. Having the `inventory.read` scope does not mean the token can be used across every API. The resource server must verify that the token was issued for itself or the appropriate resource.

A well-designed token should simultaneously constrain:

- The represented client/workload.
- The target audience/resource.
- The required scopes.
- The lifetime.
- Sender constraint, if supported by the system and required.

Do not use a single broad-privilege token across every microservice. Separating scopes and audiences limits damage if a token is leaked.

## 10. Distinguishing client authentication and API authorization

Client authentication proves the workload at the token endpoint. API authorization is the resource server's decision on whether a specific request is permitted to access a resource.

For example, an inventory sync service authenticates successfully with the authorization server. That does not mean the service is allowed to read invoices, edit employee information, or delete orders. The authorization server only issues scopes and audiences allowed by policy; the resource server continues checking permissions on the specific endpoint, object, and tenant.

| Layer | Question |
|---|---|
| Client authentication | Which workload is requesting a token? |
| Token issuance policy | Which scopes/resources is the workload granted? |
| Token validation | Is the token valid and intended for this API? |
| API authorization | Is the workload allowed to perform the action on the specific resource? |

Do not skip permission checks on the resource server simply because the client authenticated at the token endpoint.

## 11. Verifying access tokens at the resource server

The resource server must verify the access token according to its format and the issuer contract.

If the token is a JWT, checks typically include:

- Valid signature using a trusted key from the issuer.
- Exact match of the issuer with configuration.
- Audience contains the resource server or appropriate resource identifier.
- `exp` has not expired; handle `nbf`/`iat` per profile.
- Algorithm is in the allow-list; do not accept algorithms self-selected by the token outside policy.
- Sufficient scopes for the endpoint.
- Client/workload identity matches policy.
- Tenant, actor, or additional claims are checked if used by the application.

If the token is opaque, the resource server can use an introspection endpoint or another verification mechanism supported by the authorization server. Do not decode an opaque string or guess claims. Introspection must be called over a secure channel and cached according to policy to balance performance against revocation latency.

Do not accept an ID token as an access token. An ID token proves an authentication event for an OIDC client; an API requires an access token with an audience and permissions intended for the resource server.

## 12. Token subject is not an end user

In the Client Credentials Grant, the token represents the client/workload. The resource server must not infer an end user from the client ID or token subject.

If an API needs to know which user requested an action, a separate delegated identity context is required—such as an access token issued via a user flow or token exchange following a system-supported profile. A service can have both a workload identity and propagate a user identity, but the two principals must be kept distinct.

For example:

- Workload principal: `billing-worker`.
- User principal: `employee-482`.
- Actor: `billing-worker` performing the operation on behalf of `employee-482`.

The actor/subject model must be expressed using a trusted token or context—never add a client-sent `X-User-ID` header and treat it as an authenticated identity.

## 13. When is Client Credentials not appropriate?

Do not use the Client Credentials Grant if business requirements need:

- A signed-in and identified user.
- User consent for accessing personal data.
- Permissions on behalf of a specific user.
- User MFA, `auth_time`, or assurance as a condition.
- Authorization based on the role of the operating user.

Those cases require a user-facing flow, such as Authorization Code Flow with OIDC for sign-in, OAuth delegated authorization for access on behalf of a user, or token exchange/on-behalf-of if supported by the system and authorization server.

Client Credentials can be used for a background service running scheduled jobs or processing system tasks, but it does not prove that a user consented to or initiated each operation. If work originates from a user request, the system must preserve and verify the delegated context according to policy.

## 14. Issuing and caching access tokens safely

There is no need to call the token endpoint for every API request. A client can cache an access token for the exact client, audience/resource, and scope set until close to expiration. The cache must be partitioned so tokens from one workload or environment are not used by another workload.

Principles:

- Cache tokens in memory or an appropriately protected store.
- Reuse a token only when its audience/resource and scopes satisfy the request.
- Do not use a nearly expired token if the API call duration might exceed the remaining lifetime.
- Refresh the token slightly before expiration, accounting for clock skew and network latency.
- Use single-flight or synchronization locks so multiple threads do not concurrently request multiple identical tokens.
- Do not cache indefinitely and do not ignore revocation policies.
- Do not log tokens or include tokens in metrics labels.

For opaque tokens with introspection, the resource server can cache introspection results for an appropriate duration. Caching too long delays revocation enforcement; caching too briefly increases load on the authorization server. Cache duration should be based on risk and SLA.

## 15. Token lifetime, rotation, and revocation

M2M access tokens should have a lifetime suited to the risk, API sensitivity, and ability to obtain new tokens. Overly long tokens increase the exploitation window if leaked; overly short tokens can increase token endpoint load and cause disruptions when the authorization server is unavailable.

When a client credential is rotated or revoked:

- The new credential should be deployed and verified before the old credential is removed during planned rotation.
- Upon signs of compromise, revoke the old credential via emergency procedures.
- Assess grants and tokens already issued from that client.
- Revoke refresh tokens/grants if issued by the system under a custom policy.
- Understand that self-contained JWT access tokens may still be accepted until `exp` if the resource server does not check revocation status.
- Use introspection, a denylist, short token lifetimes, or sender-constrained tokens as needed.

Changing a client secret does not automatically invalidate all already-issued access tokens. Coordination between the authorization server and resource server is needed to enforce the revocation strategy.

## 16. Sender-constrained tokens for sensitive workloads

A Bearer token can be used by any party in possession of it. If a token is stolen, an attacker can use it during its remaining validity period unless additional measures are in place.

For sensitive workloads, consider:

- **mTLS certificate-bound access token:** the token is bound to a certificate; the resource server requires the client to present the matching certificate.
- **DPoP:** the client creates a proof with a private key under the DPoP mechanism, and the resource server verifies the proof along with token binding.
- **Network policy:** restricts API call paths by network zone or workload identity; this is an additional layer, not a replacement for token validation.
- **Short-lived token:** reduces the exploitation window if a token is exposed.

Sender constraint must be supported end-to-end across the authorization server, client, and resource server. Do not claim a token is bound solely because the client used mTLS to authenticate at the token endpoint; verify that the token contains the binding claim or corresponding mechanism per profile.

## 17. Protecting workload credentials and runtime environments

M2M credentials typically live longer than a single request, so they need protection at storage, distribution, and usage.

- Use a secret manager, KMS, HSM, or workload identity platform.
- Issue separate credentials per workload, tenant, and environment.
- Restrict read permissions on secrets and usage permissions on private keys.
- Do not commit credentials to repositories or container images.
- Avoid placing secrets in environment variables that can be exposed via process inspection when safer alternatives exist.
- Rotate credentials periodically and maintain an emergency revocation process.
- Restrict network egress to only the required token endpoint and APIs.
- Monitor which clients request tokens, which scopes/resources are requested, and abnormal request frequencies.
- Do not share credentials across development, test, and production environments.

Workload identity federation can reduce the need to store long-lived secrets. However, the trust policy must restrict the exact issuer, subject, audience, namespace, service account, repository, or corresponding environment attributes. Do not grant permissions based solely on a workload name self-declared in the request.

## 18. Multi-tenant and workload authorization

In multi-tenant systems, client identity and tenant context must be explicitly verified. A client may be authorized to operate for one tenant, multiple tenants, or only a subset of resources. Do not trust a tenant ID sent by the caller in a header unless it is bound to verified credentials and policies.

A model may include:

- Client registration identifying the workload.
- Tenant authorization mapping defining which tenants the workload is permitted to serve.
- Audience identifying the target API.
- Scope defining permitted operations.
- Resource server checking tenant ownership of the resource before returning data.

A token may contain a tenant claim if issued by the authorization server under a trusted contract; the resource server must still verify that the actual resource belongs to that tenant. Do not treat a broad scope as permission to access every tenant.

## 19. Error handling and resilience

The token endpoint may be temporarily unavailable, client authentication may fail, or the client may request an unauthorized scope.

| Error | Common meaning | Handling approach |
|---|---|---|
| `invalid_client` | Incorrect client authentication or invalid client registration | Check credentials, auth method, certificate, assertion, and registration |
| `invalid_scope` | Requested scope is invalid or not permitted | Check scope policy and request proper permissions |
| `invalid_target` | Resource/audience rejected if provider uses the `resource` parameter | Check registered resource identifiers |
| `temporarily_unavailable` | Authorization server temporarily unable to handle requests | Retry with bounded backoff and jitter |
| `server_error` | Internal authorization server error | Log correlation ID, monitor, and perform bounded retries |
| `401` at API | Token missing, invalid, or expired | Verify token; request a new token if appropriate |
| `403` at API | Token valid but insufficient permissions | Do not retry indefinitely; request permissions or fix policy |

Do not retry continuously on `invalid_client` or `invalid_scope`, as those errors usually do not resolve on their own. For transient errors, use exponential backoff, jitter, circuit breakers, and total timeout limits. Clients should have sufficient token caching to avoid every request depending simultaneously on the token endpoint.

## 20. Comprehensive example: invoicing service reading order data

A system has two workloads: `order-service`, which manages orders, and `invoice-worker`, which generates invoices on a schedule. `invoice-worker` needs to read orders but does not need permission to modify or delete them.

The organization registers `invoice-worker` as a confidential client. The authorization server allows the client to use `private_key_jwt` and grants the `orders.read` scope for the `order-api` audience. The private key is held in KMS; the workload is only permitted to sign assertions for its own client registration.

At runtime, `invoice-worker` generates a short-lived JWT assertion with `client_id` in `iss`/`sub`, the token endpoint as `aud` per contract, a unique `jti`, `iat`, and short `exp`. The workload sends a Client Credentials token request with scope `orders.read`. The authorization server verifies the assertion, client registration, and policy, then returns a short-lived access token.

`invoice-worker` calls `order-api` using the access token. The resource server verifies signature/issuer/audience/expiration and the `orders.read` scope, then checks tenant and permissions on each order. The token does not represent any employee; it represents `invoice-worker`. If the system needs to record who requested invoice generation, it must pass a verified user/delegation context via a separate mechanism.

If `invoice-worker` is compromised, the organization revokes the credential, blocks the workload identity, evaluates issued tokens, and applies the revocation policy. Other services have their own credentials and do not need to be disabled en masse.

## 21. Client Credentials Grant implementation checklist

Before taking an M2M integration to production, confirm:

- [ ] The client represents a workload and does not assume an end user.
- [ ] The client is registered as a confidential client and uses an appropriate authentication method.
- [ ] Separate credentials exist per workload, environment, and required scope.
- [ ] Secrets/private keys/certificates are stored in a suitably protected vault.
- [ ] Token requests only use `grant_type=client_credentials` and are sent over HTTPS.
- [ ] Scopes are granted under least privilege; audience/resource is restricted.
- [ ] The resource server verifies tokens and enforces permissions on each API/resource.
- [ ] ID tokens are not used in place of access tokens.
- [ ] Client Credentials is not used to simulate delegated user authorization.
- [ ] Token caching, expiry handling, retries, backoff, and circuit breakers are in place.
- [ ] Refresh token issuance behavior is clearly understood; it is not assumed this grant always provides a refresh token.
- [ ] Credential rotation, emergency revocation, and handling of already-issued tokens exist.
- [ ] mTLS/DPoP sender constraint is considered for sensitive APIs and workloads.
- [ ] Clear tenant, resource, and workload identity boundaries exist.
- [ ] Audit logs do not contain secrets, full assertions, or access tokens.
- [ ] Tests cover `invalid_client`, `invalid_scope`, expired tokens, wrong audience, revoked credentials, and authorization server outages.

## 22. Key takeaways

- The Client Credentials Grant enables a confidential client to request an access token using the application/workload's own identity.
- No end user participates directly; the token represents the client principal per the authorization server's contract.
- Client authentication proves the workload at the token endpoint; the resource server must still verify the token and authorization policy.
- Scopes limit operations; audience/resource limits target APIs. Apply least privilege to both.
- Do not use the Client Credentials Grant to log in users or replace delegated authorization.
- The Client Credentials Grant normally does not issue refresh tokens; the client re-authenticates to request a new access token per policy.
- Public clients like SPAs/mobile apps cannot safely store static secrets; do not embed shared credentials into distributed applications.
- Credentials must be stored, rotated, revoked, and monitored throughout the workload lifecycle.
- Bearer tokens can be used if stolen; consider short lifetimes and sender constraint where appropriate.
- Token revocation and credential revocation do not automatically invalidate all existing JWT access tokens if the resource server does not check status.

When designing machine-to-machine communication, identify which workload is calling, which principal it represents, which API is the audience, what minimal scopes apply, and how credentials will be protected and revoked. Separating workload identity from user identity gives automated systems clear, auditable permissions and limits damage if a service is compromised.
