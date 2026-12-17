# Authentication for the Web UI, HTTP API, and gRPC API

Jaeger v2 can be accessed through the web UI, the HTTP API, and gRPC APIs deployed alongside the Query Service or related components. Each access path carries authentication information differently, yet all must answer two questions: who is calling and what is the caller allowed to do. A secure configuration must protect all three surfaces while keeping trace-query authentication separate from OTLP ingest authentication.

Jaeger v2 uses the OpenTelemetry Collector component model. Depending on the distribution, packaging, and server configuration, authentication mechanisms may be provided directly by components supporting authenticators or by an ingress/API gateway/reverse proxy placed in front of Jaeger. Do not assume every Jaeger UI, HTTP endpoint, or gRPC service enables OIDC, JWT, or RBAC out of the box. Identify the exact component receiving connections and verify the capabilities of the deployed version.

## 1. Distinguishing Authentication and Authorization

**Authentication** verifies the identity of a user or workload. For example, an identity provider confirms a user has signed in; an API gateway verifies the signature and expiration of a bearer token; a gRPC server verifies a client certificate.

**Authorization** determines which actions that identity is permitted to perform. For example, a person may view traces from staging but not production; a service account may query traces but not modify configuration.

These two steps must be designed separately:

| Layer | Question | Example |
|---|---|---|
| Authentication | Who is the caller? | OIDC subject, JWT claims, client certificate |
| Authorization | What is the caller allowed to do? | Role, scope, tenant, environment |
| Auditing | Who accessed which resource? | User/service identity, action, time, result |

A valid token only proves the caller has a verified identity. It does not automatically grant permission to read every trace. If a system checks only the token without enforcing policy, logged-in users can still access data beyond their privileges.

## 2. Identifying the Surfaces to Protect

In a Jaeger v2 deployment, list endpoints by function and network boundary:

~~~text
Browser / User
      |
      v
Ingress / Identity-aware proxy
      |
      +------> Jaeger UI
      |
      +------> Query HTTP API
      |
      +------> Query gRPC API

Application / OpenTelemetry SDK
      |
      v
OTLP Gateway / Collector receiver
      |
      v
Jaeger processing and storage
~~~

Common surfaces:

- **UI:** users open the Jaeger page, view traces, and search data.
- **HTTP API:** browsers, scripts, dashboards, or applications call query endpoints over HTTP/JSON.
- **gRPC API:** services or dedicated clients invoke implemented RPCs.
- **OTLP ingest:** SDKs or collectors send telemetry to receivers.
- **Internal management/health endpoints:** admin, metrics, or readiness endpoints if exposed.

This lesson focuses on the UI, HTTP API, and gRPC API. However, OTLP ingest must be recognized as a distinct boundary: protecting the query API does not imply the span-receiving listener is protected, and vice versa.

Do not expose all listeners on the same network or share one credential for every purpose. Expose only the endpoints required for each caller.

## 3. Choosing Where to Perform Authentication

Authentication can be enforced at the application, gateway, or both. In Jaeger v2, the choice depends on whether the specific component supports a server-side authenticator.

| Location | Role | When Appropriate |
|---|---|---|
| Identity provider | Sign-in and token/session issuance | UI users, OIDC/OAuth2 |
| Ingress/reverse proxy | Block unauthenticated requests, verify tokens/cookies | UI and HTTP API |
| API gateway | Authentication, policy, rate limiting, auditing | Multiple HTTP/gRPC clients |
| Jaeger/Collector component | Direct authentication if supported by component | Internal connections or deployments needing server-level protection |
| Service mesh | mTLS and workload identity between services | East-west communication inside cluster |

A gateway should never be an excuse to omit authentication on directly reachable listeners. If the Query Service has a network path bypassing the gateway, an attacker can call the endpoint directly. Restrict networks and authenticate at the proper boundary.

### Verifying Component Capabilities

Before writing configuration, determine:

1. The Jaeger release, image digest, and distribution running.
2. Which components expose the UI, HTTP API, and gRPC API.
3. Whether the component supports authentication extensions or authenticator hooks.
4. Which protocols that authenticator supports and which listeners it attaches to.
5. Where authorization is enforced.
6. Whether any direct access path bypasses the gateway.

OpenTelemetry Collector has an ecosystem of authentication extensions, but not every extension is included in every distribution or applies to every server component. An OTLP receiver's `auth` configuration does not automatically protect Jaeger Query HTTP/gRPC APIs. Check component documentation and schema for the exact build before deploying.

## 4. Authentication for the Web UI

Jaeger UI runs in the browser. A common deployment pattern places the UI behind an ingress or identity-aware proxy integrated with an OIDC provider. Users sign in through the provider; the proxy verifies identity and either creates a session or forwards identity via a trusted mechanism.

Conceptual flow:

~~~text
Browser
   |
   | HTTPS
   v
Ingress / Auth proxy
   |
   +---- redirect ----> OIDC Identity Provider
   |                         |
   |<---- callback/session --+
   |
   | authenticated request
   v
Jaeger UI / Query Service
~~~

Implementation options:

- OIDC Authorization Code flow, typically using PKCE for browser-based public clients.
- Session cookies managed by the proxy/backend.
- Organizational SSO integrated at the ingress.
- Additional mTLS or VPN for operations teams, though not a replacement for identity and authorization.

Do not assume Jaeger UI implements its own login page or session management. If using an auth proxy, explicitly configure both the UI routes and the APIs called by the UI; protecting the HTML page while leaving backend APIs publicly accessible remains an incomplete configuration.

### Cookies and Sessions

If the proxy uses session cookies:

- Enable `Secure` so cookies travel only over HTTPS.
- Use `HttpOnly` so JavaScript cannot read session cookies.
- Choose `SameSite` appropriate to the login flow and domain architecture.
- Set idle/max session timeouts and logout behavior.
- Rotate session IDs after login or privilege changes.
- Provide session revocation when a user is locked or leaves the organization.

`SameSite` does not replace CSRF protection. For state-changing operations, use CSRF tokens or equivalent controls. A trace-reading UI typically has few write operations, yet sessions must still be protected and unauthorized admin endpoints avoided.

### Headers Forwarded by Proxies

Some proxies pass user identity to upstream using headers like `X-Forwarded-User` or an organization-defined internal header. Trust these headers only when:

- Upstream cannot be reached directly by external callers.
- The proxy strips any client-supplied headers before writing the verified value.
- The proxy → upstream connection is protected.
- Upstream trusts only identified proxies.
- Identity headers have a stable format and mapping.

If an attacker can supply `X-Forwarded-User` themselves, they can spoof identity. Do not use forwarded identity headers as authentication proof without locking down the network and header trust boundary.

### CORS and Same-Origin

CORS controls whether browsers may read responses from another origin. CORS does not authenticate users, authorize traces, or block non-browser clients. Prefer same-origin routing for UI and API where possible; if CORS is required, allowlist only specific origins and necessary methods/headers.

Do not use wildcard origins together with credentialed cookies. Never treat browser CORS errors as a security measure replacing authentication.

## 5. Authentication for the HTTP API

The HTTP API is commonly called by the UI, scripts, dashboards, or other services. For client-to-service calls, bearer tokens are a common choice when the API gateway or server can verify tokens. The header typically looks like:

~~~http
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Tokens must be verified using a trusted mechanism, not merely by decoding the payload. For JWTs, the server/gateway must check:

- Signature using trusted keys.
- Issuer (`iss`) matching the identity provider.
- Audience (`aud`) matching the API.
- Expiration (`exp`) and not-before (`nbf`) if present.
- Permitted signing algorithms; never accept arbitrary algorithms chosen by the attacker.
- Scope/role/tenant claims per policy.
- Key rotation and JWKS refresh.

If using opaque tokens, the gateway can introspect with the authorization server. Consider caching, timeouts, and behavior when the identity provider is unreachable.

### Do Not Pass Tokens in URLs

Do not place access tokens in query strings or paths. URLs can appear in access logs, proxy logs, browser history, referrers, or analytics systems. Use the `Authorization` header over TLS.

Do not log full request headers. When debugging, record only the credential type, normalized principal, and verification outcome; redact tokens, cookies, and secrets.

### API Keys and Basic Authentication

API keys can suit simple integrations if the gateway supports rotation, quotas, and distinct per-key permissions. Do not share a single key across everyone or all applications. API keys must be sent over TLS and stored in a secret store.

Basic authentication only Base64-encodes the username/password; it does not encrypt transport by itself. Consider it only when wrapped in TLS, with dedicated credentials, rotation, and rate limits. For organizational users, OIDC/SSO generally makes identity lifecycle management easier.

## 6. Authorization for the HTTP API

After authentication, apply policies based on identity and data scope. Permissions can be partitioned by:

- Environment: development, staging, production.
- Tenant, project, or namespace.
- Service groups.
- User roles: viewer, operator, administrator.
- Action types: query traces, download/export data, view config, or administer.

Example permission matrix:

| Role | Dev | Staging | Production | Admin |
|---|---:|---:|---:|---:|
| Developer | Read | Read by group | No by default | No |
| On-call engineer | Read | Read | Read per incident/role | Limited |
| Platform operator | Read | Read | Read/operate per duty | Yes per permission |
| Auditor | By scope | By scope | Controlled read | No by default |

This is a policy example, not built-in Jaeger roles. Jaeger UI/API does not create this permission matrix automatically unless the deployment configures an authorization layer.

### Tenant Isolation

If multiple tenants share a Query Service or storage, checking tokens at the gateway alone is insufficient. Every query must be scoped to the tenant at a reliably enforced layer:

- The gateway adds tenant context from the verified identity.
- The query layer enforces mandatory filters.
- Storage/backend provides corresponding isolation if supported by the architecture.
- Never trust a tenant ID supplied by the client without verifying against identity.
- Test cross-tenant queries using a principal from another tenant.

If the backend or Query Service does not support tenant-aware authorization, do not advertise a shared endpoint as a secure multi-tenant system merely because the UI hides certain options. Separate deployments, gateways, or storage per tenant may be needed.

## 7. Authentication for the gRPC API

gRPC typically runs over HTTP/2 and exchanges metadata alongside RPCs. Clients can send a bearer token in the `authorization` metadata key, similar to the HTTP header:

~~~text
authorization: Bearer <ACCESS_TOKEN>
~~~

The gRPC server or gateway must verify credentials before executing the RPC. Do not assume all gRPC services in Jaeger v2 share the same auth interceptor or automatically inherit HTTP endpoint auth.

Common mechanisms:

- TLS to encrypt connections.
- mTLS to verify client identity via certificates.
- Bearer/JWT metadata to authenticate users or workloads.
- gRPC interceptors or gateway plugins to validate tokens and policies.
- Workload identities from a service mesh or cloud platform.

### Client Credentials and Metadata

Conceptual example:

~~~go
// Illustrates attaching a bearer token to outgoing gRPC metadata.
token := loadAccessTokenFromSecretStore()
md := metadata.Pairs("authorization", "Bearer "+token)
ctx := metadata.NewOutgoingContext(context.Background(), md)

response, err := queryClient.GetTrace(ctx, request)
if err != nil {
    return err
}
_ = response
~~~

This is a client-side metadata example, not Jaeger server configuration. RPC names, request types, and client stubs must come from the protobuf/API contract published with the deployed version. Never hardcode tokens into source code.

### Server-Side Verification

Server-side interceptors or gateways must:

1. Read `authorization` metadata.
2. Reject if credentials are missing when the endpoint requires auth.
3. Verify signature/issuer/audience/expiry or mTLS identity.
4. Map the principal to roles, scopes, and tenants.
5. Check permissions for the requested RPC and data.
6. Emit an audit event without logging the token.
7. Return the appropriate gRPC status when authentication or authorization fails.

If gRPC is proxied through a gateway, verify the gateway supports end-to-end HTTP/2, metadata forwarding, and status/trailer propagation. A proxy supporting only HTTP/1.1 to upstream can break native gRPC.

## 8. TLS and mTLS

TLS encrypts data in transit and verifies server certificates. mTLS adds client certificate verification, enabling the server to identify workloads without relying solely on tokens.

| Mechanism | Verification | Primary Protection |
|---|---|---|
| TLS | Client verifies server | Prevents eavesdropping and server spoofing |
| mTLS | Both sides verify certificates | Mutual workload authentication |
| Bearer token | Server verifies caller token | Application-layer identity and claims |
| OIDC session | Proxy/backend verifies session from IdP | User login and SSO |

TLS/mTLS does not automatically decide which traces a user may view. After verifying the certificate, workload identity must still be mapped to an authorization policy.

### Certificate Management

- Use trusted CAs and controlled certificate issuance processes.
- Verify SAN/hostname and chain validation.
- Set appropriate certificate lifetimes and automate renewal where possible.
- Rotate certificates before expiration.
- Revoke certificates when workloads are compromised or decommissioned.
- Never disable certificate verification to work around connection errors.
- Do not share private keys across workloads when distinct identities can be issued.

If an ingress terminates TLS, the ingress → Query Service leg must still be protected with network policies, mTLS, or a trusted transport mechanism. Edge TLS does not automatically encrypt internal hops.

## 9. Integrating Authentication with Jaeger v2 and OpenTelemetry Collector

Jaeger v2 uses OpenTelemetry Collector component configuration. Some receivers support an `auth` field to select an authenticator extension; however, that configuration applies to that specific receiver. For instance, securing an OTLP gRPC receiver does not automatically secure the Jaeger Query HTTP or gRPC server.

Conceptual example for a receiver supporting an authenticator:

~~~yaml
extensions:
  oidc/ingest:
    issuer_url: https://identity.example.internal/
    audience: otel-ingest

receivers:
  otlp:
    protocols:
      grpc:
        auth:
          authenticator: oidc/ingest

service:
  extensions: [oidc/ingest]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

This example illustrates the authenticator extension pattern on a receiver, not a generic configuration for the Query Service. Verify extension names, fields, packages, OIDC capabilities, and schema for the distribution in use. Do not copy this configuration onto query listeners if the component lacks the corresponding hook.

For UI and Query APIs, if the Query Service lacks an appropriate authentication mechanism, place an ingress/API gateway with identity validation in front of the listener and block direct access paths. If the component provides a server authenticator, still verify authorization and behavior when the auth service is unavailable.

## 10. Do Not Confuse Ingest Authentication with Query Authentication

This is a common design mistake:

| Flow | Caller | Required Permissions |
|---|---|---|
| OTLP ingest | SDK, application, upstream collector | Send telemetry to the right receiver/tenant |
| UI | User | Sign in and view traces within scope |
| HTTP query | Dashboard, script, application | Query traces per permissions |
| gRPC query | Service/gRPC client | Call RPCs and read data per permissions |
| Storage access | Jaeger component | Read/write backend per service identity |

An API key used to send OTLP should not automatically allow reading traces via the Query API. A UI user session should not be reused as a collector credential. Use distinct audiences, scopes, and service identities for each flow.

## 11. Protecting HTTP and gRPC with a Gateway

A gateway is a practical choice when the Query Service does not provide suitable direct authentication or when unified policies across multiple APIs are needed. The gateway can verify OIDC/JWTs, enforce rate limits, record audit logs, and forward requests to the Query Service.

For HTTP:

- Route only required paths.
- Enforce HTTPS.
- Verify tokens and audiences.
- Strip client-supplied identity headers.
- Forward verified identity over a trusted channel.
- Enforce request size limits, timeouts, and rate limits.

For gRPC:

- Enable HTTP/2 and native gRPC support.
- Verify metadata or client certificates.
- Preserve gRPC statuses/trailers.
- Do not convert auth failures into HTTP 200 or empty responses.
- Apply policies by service/method if supported by the gateway.

The gateway requires high availability and health monitoring. If the gateway is the sole auth enforcement point and can be bypassed, the entire security model is invalidated.

## 12. Kubernetes: Network and Workload Identity

In Kubernetes, separate services by role and allow only necessary network paths:

~~~text
Namespace observability

Browser/User
    |
    v
Ingress / Auth proxy
    |
    +------> Jaeger UI / Query

Dashboard / Internal client
    |
    v
API Gateway / gRPC Gateway
    |
    v
Jaeger Query Service

Application Pods
    |
    v
OTLP Gateway / Collector
    |
    v
Jaeger processing / storage
~~~

Measures:

- Do not expose the Query Service on public networks if the gateway is the protection layer.
- Use an internal Service and NetworkPolicy so only the gateway can connect to query listeners.
- Use dedicated Kubernetes ServiceAccounts per workload.
- Use workload identity or mTLS for service-to-service communication when supported by the platform.
- Store tokens/private keys in Secrets or secret managers; do not put them in ConfigMaps.
- Restrict Secret read permissions by namespace and ServiceAccount.
- Disable automounting service account tokens if a workload does not need them.
- Use read-only filesystems and minimal file permissions for certificates.
- Separate namespaces/environments when distinct failure and trust boundaries are needed.

NetworkPolicy reduces the attack surface; it does not replace authentication. Pods can be compromised or network rules changed; services should still verify identity when security requirements are high.

### Readiness and Health Endpoints

If exposing unauthenticated health endpoints for internal probes, restrict them with network policies or bind them to an appropriate interface. Do not allow health endpoints to leak configs, detailed versions, environment variables, or sensitive state onto public networks.

## 13. Credential Management and Identity Lifecycle

Credentials must have an owner, scope, expiration, and revocation procedure:

- Create separate user/service identities per application.
- Do not share administrative accounts across teams.
- Prefer short-lived tokens or workload identities.
- Grant only necessary scopes.
- Set expiration and rotation schedules.
- Revoke credentials when users/workloads leave the system.
- Monitor expiring tokens/certificates.
- Maintain runbooks for when the identity provider or JWKS endpoint is unavailable.

### Zero-Downtime Rotation

A token/certificate rotation workflow can follow:

1. Create a new credential with equal or narrower permissions.
2. Update the secret store.
3. Deploy clients using the new credential.
4. Confirm requests succeed with the new identity.
5. Monitor auth errors and traffic.
6. Revoke the old credential after a controlled overlap period.

Do not revoke old credentials before confirming clients have switched, except during emergency credential compromise containment. Avoid letting two overly broad credentials coexist for extended periods.

## 14. Auditing and Authentication Logging

Audit logs help answer who queried traces, when, through which API, and with what outcome. A useful event can include:

- Normalized principal/user or workload ID.
- Client/application ID.
- Endpoint or gRPC service/method.
- Tenant/environment scope.
- Timestamp and request/correlation ID.
- Authentication and authorization outcomes.
- HTTP/gRPC status.
- Result count or trace ID if policy permits.

Do not write access tokens, refresh tokens, session cookies, passwords, private keys, or full trace payloads into audit logs. Trace IDs can also be sensitive metadata; apply appropriate log retention and read permissions.

Distinguish auth failures from authorization denials. Many 401 errors may indicate expired tokens or client clock skew; many 403 errors may indicate wrong role mappings or clients accessing the wrong tenant.

## 15. Handling Identity Provider or Gateway Outages

No single fallback fits every deployment. If the identity provider is unreachable, a common choice is to fail closed for new access; already-verified sessions may continue within their valid lifetime if policy allows.

Decisions to make:

- How long can JWTs be verified offline using cached public keys?
- If JWKS refresh fails, until when are cached keys used?
- If opaque token introspection fails, are requests rejected or served from cache?
- How long do active sessions remain valid?
- Are there break-glass accounts, and who approves them?
- Does the gateway have HA and circuit breakers?
- Are alerts configured when auth dependencies are unavailable?

Never automatically bypass authentication when an IdP or gateway fails. Break-glass access must be time-bound, accountable, audited, and revoked after the incident.

## 16. Troubleshooting HTTP Authentication

| Symptom | Probable Cause | How to Check |
|---|---|---|
| 401 right after login | Expired token, wrong issuer/audience, or cookie not sent | Inspect redacted claims and cookie attributes |
| 403 on certain traces | Role/scope/tenant policy disallows access | Check principal mapping and policy decision |
| UI opens but API returns 401 | UI route is proxy-protected, API route missed or token not forwarded | Inspect browser network requests and gateway routes |
| 404 from gateway | Path rewrite issue or API route unpublished | Compare public path with upstream path |
| CORS error | Origin/header/method missing from allowlist | Inspect preflight and CORS policy |
| Valid JWT rejected | JWKS cache, clock skew, algorithm, or claim mapping | Check issuer, aud, exp, nbf, and key ID |
| Basic/API key fails | Wrong secret, unsynced rotation, or header stripped | Check secret version and proxy header rules |

Do not paste real tokens into tickets or logs for debugging. Use short-lived test tokens and redacted claims.

## 17. Troubleshooting gRPC Authentication

| Symptom | Probable Cause | How to Check |
|---|---|---|
| `UNAUTHENTICATED` | Missing/invalid metadata or expired token | Inspect client interceptor and token claims |
| `PERMISSION_DENIED` | Valid principal but insufficient permissions | Check role/scope/tenant |
| TLS handshake failure | Wrong CA, SAN, expiry, or trust chain | Check certificate chain and hostname |
| gRPC over gateway protocol error | HTTP/2 or trailers not proxied properly | Verify upstream protocol and gRPC support |
| HTTP works but gRPC fails | Only HTTP routes protected/configured | Inspect gRPC listener and gateway separately |
| Metadata lost | Proxy/interceptor does not forward metadata | Inspect header allowlist and interceptor chain |
| Token refresh causes intermittent errors | Caching or concurrency bug in client interceptor | Check refresh synchronization and expiry |

Record gRPC status codes and methods, but do not log sensitive metadata. When using mTLS, verify client certificates are sent to the right listener and the server trusts the right CA.

## 18. Testing Authentication and Authorization

Before production, test both allowed and denied cases:

1. Valid user signs into UI and views authorized traces.
2. Unauthenticated user is blocked at UI and all APIs called by UI.
3. Expired token is rejected.
4. Token with wrong issuer or audience is rejected.
5. Valid token missing required scope is rejected.
6. User in tenant A cannot query tenant B traces.
7. HTTP client with valid credentials performs allowed operations.
8. HTTP client with missing/invalid credentials receives errors per contract.
9. gRPC client with valid metadata invokes granted RPCs.
10. gRPC client missing token or with invalid certificate is rejected.
11. Unauthorized caller receives `PERMISSION_DENIED` or HTTP 403 per gateway contract.
12. Direct access paths to Query Service cannot bypass the gateway.
13. Credential rotation does not disrupt updated clients.
14. Audit logs contain no tokens/cookies/secrets.

Tests should use synthetic trace fixtures and dedicated test identities. Never attempt unauthorized production data access using real user accounts.

## 19. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Protecting only the UI page | APIs can still be called directly | Protect every route used by the UI |
| Treating CORS as authentication | Non-browser clients can still call APIs | Authenticate at the gateway/server |
| Using one token for ingest and query | Telemetry-sending credentials can read traces | Separate audiences/scopes/service identities |
| Decoding JWT without verifying signature | Forged tokens accepted | Verify keys, issuer, audience, and expiration |
| Trusting forwarded user headers from any source | Callers can spoof identity | Trust only the proxy and strip incoming headers |
| Exposing Query Service outside the gateway | Bypasses authentication layer | NetworkPolicy and separate bind/listeners |
| Using mTLS alone without authorization | Workloads authenticate but may read beyond permissions | Map identity to policy |
| Sharing API keys across multiple clients | Hard to audit and revoke individually | Separate keys/service identities |
| Logging all request headers | Leaks tokens and sessions | Redact credentials |
| Ignoring gRPC because HTTP is protected | RPC endpoint remains open | Inventory and test every protocol |
| Bypassing auth when IdP fails | Loses trust boundary during outage | Fail closed with controlled break-glass |

## 20. Deployment Checklist

Before bringing Jaeger v2 to production, confirm:

- UI, HTTP API, gRPC API, OTLP ingest, and management endpoints are inventoried.
- Which component receives each protocol is clearly documented.
- Authentication and authorization are separated.
- UI has proper SSO/session flows and logout.
- HTTP API verifies tokens/credentials at the gateway or server.
- gRPC API verifies metadata or client certificates.
- TLS is enabled for all connections over untrusted networks.
- mTLS/workload identity is used on internal legs requiring mutual authentication.
- Tokens have clear issuer, audience, expiry, scope, and key rotation.
- Authorization policies enforce role/tenant/environment boundaries.
- Client-supplied tenant or forwarded identities are never trusted.
- Query listeners cannot bypass the gateway if the gateway is the auth boundary.
- OTLP ingest credentials are separated from query credentials.
- Kubernetes ServiceAccounts, Secrets, and NetworkPolicies follow least privilege.
- Audit logs record principal/action/result without containing secrets.
- Tests exist for 401/403/UNAUTHENTICATED/PERMISSION_DENIED.
- Runbooks exist for credential rotation, IdP outages, and break-glass access.
- Jaeger distribution/component versions have been verified for actual auth capabilities.

## 21. Key Principles to Remember

- UI, HTTP API, and gRPC API are distinct surfaces; authenticate each access path.
- Authentication establishes who the caller is; authorization determines what the caller can view or do.
- Do not assume every Jaeger v2 Query Service or UI natively provides OIDC/JWT/RBAC.
- An OTLP receiver's authenticator extension protects only that receiver, not query endpoints.
- The UI can be protected by an OIDC-aware ingress/proxy; APIs called by the UI must also be protected.
- HTTP APIs typically carry bearer tokens in the `Authorization` header over TLS.
- JWTs must be verified for signature, issuer, audience, expiry, and claims; decoding the payload is not enough.
- gRPC can use bearer tokens in metadata or mTLS; gateways must support HTTP/2 and gRPC trailers.
- TLS/mTLS protects transport and identity, but does not replace authorization.
- Separate ingest, query, and storage credentials; grant least privilege to each workload.
- Lock down direct access paths if the gateway is the auth enforcement point.
- Manage sessions, tokens, certificates, rotation, auditing, and outages as part of operations.

A secure Jaeger v2 deployment must simultaneously protect the web UI, HTTP API, and gRPC API. Identify the actual listeners and components, choose where to authenticate based on distribution capabilities, and apply authorization by user, workload, tenant, and environment. When each protocol is tested independently, credentials are separated by purpose, and bypass paths are locked down, operations teams can enable trace querying while controlling who sees what data.
