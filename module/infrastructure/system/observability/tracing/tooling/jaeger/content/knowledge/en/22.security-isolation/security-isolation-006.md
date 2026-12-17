# Forwarding Bearer Tokens, Identities, and Header Trust Boundaries

## Objective

Jaeger ingests traces via OpenTelemetry/OTLP and provides the Query API/UI for investigation. In environments with multiple applications, operations teams, and tenants, requests frequently pass through an ingress, API gateway, service mesh, or reverse proxy before reaching Jaeger. These intermediary layers may validate bearer tokens, identify the caller, and inject internal headers. If tokens are forwarded improperly or headers are trusted blindly, clients can spoof identities, access traces belonging to other teams, or leak credentials into telemetry.

This lesson focuses on trust boundaries when passing bearer tokens and identity headers across hops:

- Distinguishing authentication credentials from metadata describing users/services.
- Identifying which component is permitted to validate tokens and produce trusted identities.
- Forwarding tokens only to the right audience and scope, or stripping tokens before reaching Jaeger.
- Never trusting identity headers supplied by external clients.
- Protecting OTLP ingest and the Query API under distinct policies.
- Never placing bearer tokens or authentication info into spans, baggage, logs, or trace attributes.
- Designing tenant isolation and testing against header spoofing.

Jaeger v2 is a tracing backend, not an identity provider. Do not assume every Jaeger Query endpoint validates bearer tokens or enforces per-tenant permissions natively. Auth capabilities depend on the receivers, extensions, and components present in the build; many deployments place authentication/authorization at a gateway or reverse proxy in front of Jaeger. Always verify the exact configuration and version running.

## Distinguishing Bearer Tokens, Principals, and Identity Headers

These three concepts are related but cannot substitute for one another.

| Component | Meaning | Example | Is It a Secret? |
|---|---|---|---|
| Bearer token | Credential a holder can present to prove authority | `Authorization: Bearer ...` | Yes; must be protected like a password |
| Principal | Identity authenticated by a trusted component | user `alice`, workload `checkout-api` | Not necessarily secret, yet can be sensitive |
| Identity header | Metadata set by a proxy/gateway after authentication | `X-Authenticated-User: alice` | Can be sensitive; trust only from a trusted proxy |
| Authorization decision | Conclusion on which actions a principal may perform on which resources | `traces:read` for tenant `payments` | Policy result, not a credential |

Bearer tokens are commonly JWTs or opaque tokens. For JWTs, the gateway must verify the signature using trusted keys and validate claims such as `iss`, `aud`, `exp`, `nbf`, scopes/roles, and tenant per policy. Decoding the payload and trusting claims without verification is insufficient. For opaque tokens, the gateway may require introspection against an authorization server.

A principal is the outcome of authentication. For instance, the gateway verifies a token with a valid issuer, audience for OTLP ingest, and scope `traces:write`, and determines the principal is workload `checkout-api`. The gateway can convert that principal into internal metadata. This header is trustworthy only if upstream callers cannot set it themselves and Jaeger accepts requests exclusively from the authenticated gateway.

Do not equate `X-Forwarded-User` with a token. A header is just a string supplied by the sender; it does not prove a user was authenticated.

## Trust Boundaries in a Jaeger Architecture

A deployment may involve the following hops:

```mermaid
flowchart LR
    A[Application / SDK] -->|OTLP + bearer token| B[Ingress / API Gateway]
    B -->|validate token, authorize| C[OTLP Gateway]
    C -->|OTLP + internal metadata| D[Jaeger Collector]
    D --> E[(Trace storage)]
    F[Operator] -->|HTTPS + session/token| G[Query Gateway]
    G -->|authorize traces:read| H[Jaeger Query / UI]
    H --> E
```

The gateway serves as the trust boundary:

1. Requests from untrusted networks enter the gateway over TLS.
2. The gateway validates the token, checks audience, expiration, and permissions.
3. The gateway strips identity headers supplied by the client.
4. The gateway creates internal metadata from the verified principal.
5. The gateway connects to Jaeger over a restricted network path, preferably with TLS/mTLS when appropriate.
6. Jaeger accepts no direct requests from clients capable of bypassing the gateway.

OTLP ingest and Query access are two distinct security flows. Ingest requires trace-write permissions; Query requires read permissions and may require restrictions by tenant, service, or environment. Do not use a single broad-privilege bearer token for both when separate credentials can be issued.

### Hop-by-Hop Trust Boundaries

| Hop | How Much Is the Sender Trusted? | Required Controls |
|---|---|---|
| Application → ingress | Untrusted prior to authentication | TLS, token validation, rate limiting |
| Ingress → internal gateway | Trusted only if connection and workload identity are verified | Network policy, mTLS, or service identity |
| Gateway → Jaeger Collector | Trusts authenticated gateway; still restrict endpoints and permissions | Private Service, mTLS when needed, ingest policy |
| User → Query gateway | Untrusted prior to authentication | SSO/OIDC, MFA per policy, authorization |
| Query gateway → Jaeger Query | Trusts gateway if Jaeger cannot be reached directly around it | Private endpoint, allowlist/network policy |

A header can be trusted only within the defined hop scope. If requests traverse another proxy, determine which proxy is permitted to add, remove, or overwrite that header.

## Bearer Token Forwarding Rules

### Forward Tokens Only to the Intended Audience

Tokens are issued for a specific resource server or audience. A token issued for a business API is not automatically suitable to send to Jaeger; nor should a token meant for OTLP ingest be used to read the Query API.

Before forwarding a token, verify:

- `iss`: issuer is on the trusted list.
- `aud`: contains the exact service/resource receiving the token.
- `exp` and `nbf`: token is currently valid in time.
- `scope`, `roles`, or permission claims: allow the specific operation being performed.
- Tenant/environment claims: match the permitted data scope.
- Signature and algorithm: valid per trust configuration; never accept token-chosen algorithms outside policy.

If the gateway only needs to authenticate the client and Jaeger does not need the original token, the gateway should consume the token at the boundary and use a separate service identity when calling Jaeger. Do not forward user tokens across multiple services merely out of convenience.

### Do Not Blindly Forward Authorization

A proxy should not forward every `Authorization` header to every upstream by default. Determine whether upstream actually needs that token, whether the token has the right audience, and whether there is a risk of it being logged.

Two common patterns:

**Pattern A — Gateway authenticates, Jaeger trusts the gateway:** The gateway validates the bearer token, authorizes the request, strips the original `Authorization`, and sends an internal request carrying gateway-generated identity metadata. The Jaeger endpoint allows access only from the gateway. This is appropriate when Jaeger does not need the user's token.

**Pattern B — Upstream validates the token itself:** The gateway forwards the token intact only when the Jaeger receiver or an auth middleware in front of Jaeger is configured to validate that token, the token targets the right audience, and a clear policy exists. Never use this pattern if Jaeger simply ignores the `Authorization` header; in that case the token is forwarded without being checked.

If a user token must be exchanged for a Jaeger-scoped token, use token exchange or issue a service token with a narrow audience/scope. Never forge JWTs by copying claims from headers.

### Do Not Pass Tokens Through Trace Context

`traceparent`, `tracestate`, and `baggage` belong to W3C Trace Context/Baggage. They exist for trace correlation and controlled context propagation; they are not authentication mechanisms.

Never place bearer tokens, session cookies, API keys, passwords, or raw `Authorization` headers into:

- Baggage.
- Span attributes or resource attributes.
- Span event/log fields.
- Trace names or operation names.
- Error messages, exception stacks, or status descriptions.
- Query strings recorded onto spans.

Traces may be sent to multiple collectors, backends, archives, or users with Query permissions. Putting tokens into spans turns short-lived credentials into telemetry data that can be stored, indexed, exported, and viewed long-term.

## Identity Headers and Spoofing Risks

Proxy systems commonly use headers such as:

- `X-Forwarded-User`
- `X-Authenticated-User`
- `X-Forwarded-Email`
- `X-Forwarded-Groups`
- `X-Forwarded-For`
- `X-Forwarded-Proto`
- `X-Request-ID`

A header name does not confer trust. Clients can send those exact header names from the Internet. If a proxy preserves incoming client values and Jaeger/backend trusts them, callers can impersonate other users or pollute audit logs with false trails.

### Strip Then Reset

Fundamental rule at the authentication boundary:

1. Remove all client-supplied identity headers belonging to the protected namespace.
2. Authenticate the token or session using a trusted issuer/key/service.
3. Derive the principal from the authentication result, never from unverified header values.
4. Overwrite with canonical headers managed by the gateway.
5. Allow upstream to receive those headers only from the authenticated gateway.

Reverse proxy pseudoconfiguration example:

```nginx
location / {
    # Pseudocode: auth_request represents an authentication subrequest
    auth_request /_auth;

    # Never preserve identity headers supplied by the external client.
    proxy_set_header X-Forwarded-User $auth_user;
    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Forwarded-Groups $auth_groups;

    # The gateway consumes the original credential in this pattern.
    proxy_set_header Authorization "";

    proxy_pass http://jaeger-query;
}
```

This is pseudoconfiguration illustrating trust ordering; `$auth_user` and `$auth_groups` must be produced by a trusted auth subrequest/module and declared according to real NGINX syntax. Do not copy this snippet verbatim as a complete configuration without implementing the authentication endpoint.

If using `X-Forwarded-For`, parse the proxy chain against a list of trusted proxies. Never arbitrarily pick the first/last value from a client-supplied header. An IP address in a header does not replace an authenticated identity.

### Prevent Clients from Calling Upstream Directly

Even if the gateway strips/sets headers properly, the design remains insecure if clients can call the Jaeger Query Service directly. You must:

- Place Jaeger Collector and Query on a private network.
- Never expose public `NodePort`/`LoadBalancer` unless an equivalent auth layer exists.
- Use NetworkPolicy or firewalls so only authorized gateways/agents can connect.
- Use mTLS/workload identity between proxy and Jaeger when the threat model demands it.
- Restrict Kubernetes RBAC on Services, Endpoints, and ConfigMaps containing internal endpoints.

Identity headers are trustworthy only when combined with sender authentication and network isolation.

## Protecting OTLP Ingest

OTLP can use gRPC or HTTP. Bearer tokens are typically sent via the HTTP `Authorization` header or corresponding gRPC metadata. The receiver must authenticate before accepting data from untrusted sources.

### Authentication at the Gateway

A common pattern has an ingress/gateway validate tokens and forward OTLP to Jaeger Collector over a private network. The gateway must check:

- Client holds `traces:write` or equivalent ingest permission.
- Token is scoped to the ingest endpoint, not Query.
- Service/tenant is permitted to send to that namespace or tenant.
- Request size, span count, send rate, and concurrency remain within limits.
- Incoming identity headers are stripped and replaced with trusted metadata if needed.

The gateway should reject missing or expired tokens with appropriate authentication error codes. Never return internal details about issuer keys, policies, or backend topology to clients.

### Authentication in the OpenTelemetry Collector Receiver

OpenTelemetry Collector can use auth extensions such as the Bearer Token Authenticator if the build includes that component. Conceptual configuration example:

```yaml
extensions:
  bearertokenauth:
    scheme: "Bearer"
    token: "${env:OTLP_INGEST_TOKEN}"

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth
      http:
        endpoint: 0.0.0.0:4318
        auth:
          authenticator: bearertokenauth

service:
  extensions: [bearertokenauth]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

This is an example following the OpenTelemetry Collector model. Before using in Jaeger v2, verify the running Jaeger binary bundles the `bearertokenauth` extension and that the component version supports this configuration structure. If unavailable, place auth at a gateway or standalone Collector in front of Jaeger. Do not assume every Contrib component is bundled in every Jaeger distribution.

Never hardcode production tokens in ConfigMaps or committed configuration files. Use Secrets/secret managers and the platform's mount/rotation mechanisms. Environment variables can appear in process metadata or diagnostic output; consider mounting secret files if the component supports it.

### TLS Is Mandatory for Bearer Tokens Over the Network

A bearer token can be used by anyone who intercepts it. Sending tokens over unencrypted HTTP exposes credentials to eavesdropping. Use HTTPS/TLS for OTLP HTTP and TLS for OTLP gRPC. In service-to-service environments, consider mTLS to authenticate workloads on both ends.

TLS protects the transport channel, but it does not replace checking issuer, audience, expiry, and scope. A valid token with wrong permissions must still be rejected.

## Protecting the Query API and UI

The Query API can read stored traces, including service names, operations, attributes, events, and potentially sensitive business data. Read permissions typically carry a different risk profile than ingest permissions.

Query access design should separate:

- **User authentication:** authenticate operators via organizational SSO/OIDC or an identity provider.
- **Authorization:** check whether the user/group/role has permission to view Jaeger, the tenant, service, or environment.
- **Gateway enforcement:** check every request to `/api/*` and UI routes, not just the home page.
- **Network restriction:** Query Service receives traffic only from the gateway and permitted admin workloads.
- **Audit:** record principal, action, resource scope, timestamp, and policy outcome; never log tokens.

Hiding buttons or menus in the UI is not authorization. Users can call the Query API directly if endpoints are unprotected. Similarly, restricting Search in the UI does not prevent clients from calling the API with modified query parameters.

If the Query API lacks suitable auth middleware, the reverse proxy must protect both UI and API routes. Inspect endpoints such as `/api/services`, `/api/traces`, `/api/operations`, and auxiliary endpoints. Never protect only `/` while leaving `/api` public.

## Tenant Identity and Data Isolation

An `X-Tenant-ID` header or a tenant claim in a JWT is merely routing/authorization input. It does not automatically create isolation in Jaeger storage. If a single Jaeger Query can read the entire index, an unchecked tenant header at the gateway cannot stop users from querying another tenant's data.

Isolation patterns:

| Pattern | Implementation | Isolation Level and Limits |
|---|---|---|
| Single Jaeger, gateway filtering | Gateway authenticates tenant and restricts queries by tenant/service | Must ensure every API/query path is filtered; prevent bypass |
| Per-tenant storage/index | Each tenant has its own index or backend; Query routes by tenant | Reduces exposure scope; requires managing mappings, retention, and capacity |
| Dedicated Jaeger deployment | Each trust domain/tenant has its own Query, Collector, and storage | Stronger boundary, but increases operational cost |
| Multi-tenant backend with native authorization | Storage/API enforces tenant context at the data layer | Use only if backend genuinely enforces it, not merely accepts headers |

With gateway filtering, you must parse queries and enforce tenant scope on every endpoint, including Trace ID lookups and dependency APIs. Simply appending `X-Tenant-ID` and forwarding raw queries lets users change the Trace ID or service filter to access other data.

Never use client-reported `service.name` as proof of identity. Clients can emit spans with arbitrary service names. The gateway can attach identity derived from workload certificates/tokens into separate metadata and enforce policy permitting only service names owned by that workload.

## Distinguishing Security Headers from W3C Trace Context

| Header/context | Role | Does It Prove Identity? |
|---|---|---|
| `Authorization: Bearer ...` | Authentication credential | Possibly, after the token is validated |
| `traceparent` | Trace ID, parent span ID, and sampling flags | No |
| `tracestate` | Vendor-specific tracing state | No |
| `baggage` | Controlled context metadata propagation | No |
| `X-Forwarded-User` | Proxy-asserted identity metadata | Trust only if proxy authenticated and upstream restricts source |
| `X-Forwarded-For` | Proxy IP address chain | No; network metadata only |
| `X-Request-ID` | Request correlation ID | No |

`traceparent` can be crafted arbitrarily by clients. Never use Trace ID, sampling flags, baggage, or service names to make access decisions. If attaching a principal to a trace for auditability, record only an approved, data-minimized identifier; never record full tokens or sensitive claims.

## Header Forwarding and Common Proxy Pitfalls

### Overwritten or Repeated Headers

HTTP header names are case-insensitive. Proxies may merge duplicate headers or pick one value depending on implementation. For `Authorization`, multiple simultaneous values must be rejected rather than guessing which is valid. For identity headers, the gateway should remove all incoming values and set exactly one canonical value.

### HTTP and gRPC Metadata

OTLP/gRPC runs over HTTP/2. Metadata such as `authorization` is carried in the HTTP/2 header block; metadata names are typically lowercased. Proxies must support gRPC pass-through or terminate/re-originate gRPC properly. A proxy configured only for HTTP/1.1 can break OTLP/gRPC or drop metadata.

### Do Not Confuse Hop-by-Hop Headers

Hop-by-hop headers like `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade`, and `Proxy-Authorization` are handled per connection and should not be forwarded as end-to-end metadata. `Authorization` is not a default hop-by-hop header; decisions to forward or strip it must be based on credential policy, not hop-by-hop lists.

### Header Forwarding Does Not Replace CORS or Auth

CORS controls whether browsers may read cross-origin responses; it does not authenticate clients and does not protect the Query API from `curl` or other services. Authentication/authorization must be enforced at the gateway or service independently of CORS.

## Token and Secret Lifecycle Management

Bearer tokens must be managed as secrets:

- Prefer short-lived tokens with narrow audiences and minimal scopes.
- Automatically refresh/rotate before token expiration.
- Use secret managers or Kubernetes Secrets with appropriate RBAC and encryption at rest.
- Never place tokens in Git, image layers, command lines, ConfigMaps, or trace attributes.
- Never print request headers in access logs/debug logs.
- Redact `Authorization`, `Cookie`, `Set-Cookie`, and other credential headers in proxy/collector logs.
- Have revocation procedures for leaked tokens and check cache/JWKS rotation.
- Use service accounts/workload identities instead of sharing one static token across many applications.

If a token must be forwarded, keep it in memory only as long as required and never copy it into baggage/spans. When exchanging tokens, the new token must target the downstream audience with permissions narrower than or equal to the required policy.

## Design Example: Separating Ingest and Query Permissions

```mermaid
flowchart TB
    subgraph WritePath[Ingest path]
      A[Workload] --> B[OTLP Ingress]
      B --> C[Validate aud=jaeger-ingest, scope=traces:write]
      C --> D[Jaeger Collector]
    end
    subgraph ReadPath[Query path]
      E[Operator] --> F[SSO / Query Gateway]
      F --> G[Authorize traces:read + tenant scope]
      G --> H[Jaeger Query]
    end
    D --> I[(Trace storage)]
    H --> I
```

The ingest path allows only workloads with trace-write permission. The query path allows only operators or service accounts with read permission. If everyone shares a single Jaeger Query backend, the gateway must enforce tenant scope before requests reach Query, or storage must enforce isolation itself.

The gateway should never pass user bearer tokens from the Query path to the Collector or vice versa. Separate audiences/scopes limit impact if a credential is compromised.

## Testing Trust Boundaries

Perform these tests in staging:

1. Send a request without a token to OTLP ingress; confirm it is rejected.
2. Send an expired token or wrong issuer; confirm the gateway rejects it.
3. Send a token with the Query audience to the OTLP endpoint; confirm wrong audience is rejected.
4. Send a token with only `traces:read` to ingest; confirm writes fail.
5. Send a forged `X-Forwarded-User: admin` header from the client; confirm the gateway strips and replaces it with the authenticated principal.
6. Call the Jaeger Service directly from an unauthorized network; confirm the connection is blocked.
7. Call the Query API without a session/token; confirm both the UI and `/api/*` are protected.
8. Attempt to query a Trace ID from another tenant; confirm authorization/filtering denies it.
9. Verify access logs, Collector logs, and trace data contain no bearer tokens.
10. Rotate/revoke a token and confirm the old credential is no longer accepted.

Test both HTTP OTLP and gRPC OTLP if both protocols are open. For gRPC, confirm the proxy preserves metadata and status codes properly. Test via public ingress and private service paths to catch bypasses.

## Incident Troubleshooting

| Symptom | Probable Cause | How to Check |
|---|---|---|
| OTLP returns 401 | Missing, expired, invalid signature, or wrong issuer token | Inspect auth gateway logs and issuer/JWKS |
| OTLP returns 403 | Valid token lacking scope/audience/tenant permission | Check authorization decision and validated claims |
| Gateway accepts token yet Jaeger sees no auth context | Gateway stripped token without setting identity metadata, or middleware ignores it | Check upstream headers and trusted proxy config |
| `X-Forwarded-User` header is spoofed | Gateway preserves client header instead of stripping/setting | Send spoof test and inspect upstream request |
| Query UI works yet `/api/traces` is public | Only UI route protected, API path missed | Inspect all route matchers and call API directly |
| Users view another tenant's traces | Tenant header not enforced at query/storage | Check policies for Search, Trace ID lookup, and dependencies |
| OTLP/gRPC fails while OTLP/HTTP works | Proxy does not forward HTTP/2 or metadata properly | Check gRPC mode, ALPN, TLS, and authorization metadata |
| Tokens appear in logs | Header logging unredacted or debug middleware dumps requests | Disable header dumps, configure redaction, and remediate stored logs |
| Traces contain sensitive tokens/baggage | Instrumentation copies Authorization into spans/baggage | Fix instrumentation/collector transforms and apply redaction |
| Valid token rejected after rotation | JWKS cache or clock skew | Check key rotation, cache TTL, and time synchronization |
| Duplicated headers | Multiple proxies append the same identity header | Normalize at one trust boundary and reject duplicate values |
| Direct Jaeger endpoint bypasses gateway | Public Service/NodePort/LoadBalancer or missing NetworkPolicy | Check Service type, ingress, firewalls, and network policies |

Isolation workflow:

1. Identify which proxy/gateway the request traverses and whether the final endpoint is OTLP or Query.
2. Check TLS, token issuer, audience, expiry, and scope at the authenticating component.
3. Inspect headers after the gateway strips/sets them, not just what the client sent.
4. Inspect gRPC metadata if the request uses OTLP/gRPC.
5. Confirm the Jaeger endpoint cannot be called directly around the gateway.
6. Check tenant authorization on every API path.
7. Search for tokens in logs/traces per security procedures; redact or remediate exposed data per policy.

## Deployment Checklist

- [ ] Identified which component validates bearer tokens and which enforces authorization.
- [ ] Tokens are validated for signature/issuer, audience, expiry, scope, and tenant claims.
- [ ] Ingest and Query use separate audiences/scopes.
- [ ] Gateway forwards tokens only when downstream genuinely needs them and the token has the right audience.
- [ ] If the gateway consumes tokens, original `Authorization` is stripped before calling Jaeger.
- [ ] Incoming identity headers are stripped and reset from the verified principal.
- [ ] Jaeger accepts identity headers only from trusted proxies/workloads over a protected network path.
- [ ] No direct path calls Jaeger bypassing the gateway.
- [ ] OTLP HTTP/gRPC is protected by TLS; mTLS is used when required by the threat model.
- [ ] Query UI and all `/api/*` routes are authenticated/authorized.
- [ ] Tenant scope is enforced at the gateway or storage, not merely passed via header.
- [ ] `traceparent`, `tracestate`, and `baggage` are never used for identity/auth.
- [ ] Bearer tokens, cookies, or credentials are never recorded in spans, baggage, or logs.
- [ ] Tokens are stored in secret managers/Secrets with rotation and revocation.
- [ ] Tests exist for spoofed headers, wrong audience, expired tokens, and direct endpoint bypasses.
- [ ] Audit logs record principal/action/scope without containing credentials.

## Principles to Remember

A bearer token is a credential; a principal is the post-authentication identity; an identity header is only metadata and is trustworthy solely when produced by an authenticated proxy. At the trust boundary, strip client-sent identity headers, validate the token, and reset canonical headers. Forward tokens only to the exact audience when downstream actually requires them. Protect OTLP ingest and the Query API with separate permissions; never treat `traceparent`, baggage, or `X-Forwarded-User` as proof of authentication. Jaeger must sit behind a gateway/private network when auth is enforced externally, and every API path must be subject to the same access policy.

## References

- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — deployment models and placement of gateways/auth in the architecture.
- [OpenTelemetry Collector Authentication](https://opentelemetry.io/docs/collector/configuration/#authentication) — auth extensions and attaching authenticators to receivers/exporters.
- [OpenTelemetry Collector Bearer Token Authenticator](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/bearertokenauthextension) — bearer token authentication extension and configuration.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent` and `tracestate` are not authentication identities.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — propagating context metadata and sensitive data considerations.
- [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — bearer tokens, TLS, and credential exposure risks.
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — JWT verification, issuer/audience, and validation risks.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — header fields, forwarding, and HTTP semantics.
