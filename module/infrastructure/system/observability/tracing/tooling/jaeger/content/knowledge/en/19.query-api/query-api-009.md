# Authentication, TLS, Timeouts, and Error Handling When Calling APIs

Jaeger v2 provides the Query service to search traces, retrieve trace details, and query metadata such as services, operations, or dependencies. These APIs are typically called by the Jaeger UI, operational tools, or internal applications. When deploying the Query API into shared or production environments, you must secure endpoints, encrypt connections, bound wait times, and handle errors layer by layer.

An architectural point to remember: Jaeger Query focuses on querying traces and metadata; do not assume enabling the Query service automatically provides user authentication and per-service/per-tenant authorization. Many deployments place a reverse proxy, API gateway, or authenticated ingress in front of Jaeger while restricting direct network access to Query. Verify available security features in your exact Jaeger release and storage/tenancy setup before deciding where authentication and authorization are enforced.

## 1. APIs Commonly Protected

The Jaeger Query HTTP API exposes these common endpoints (exact paths and capabilities must be checked against the running version):

| Endpoint | Purpose | Sensitive Data Potentially Exposed |
|---|---|---|
| `GET /api/services` | List services with traces | Service names and system topology |
| `GET /api/operations` | List operations by service | Routes, task names, and internal functions |
| `GET /api/traces` | Search traces by service, operation, tag, time, and duration | Spans, attributes, errors, and request metadata |
| `GET /api/traces/{traceID}` | Retrieve trace details by ID | All spans and attributes stored for the trace |
| `GET /api/dependencies` | Query dependencies between services over a time window | Topology and internal connections |

Traces can contain URLs, query parameters, SQL statements, user IDs, emails, exception messages, tenant identifiers, or business data. Even an endpoint that only lists services reveals internal system names. Consequently, protect the entire Query API rather than protecting only the trace-detail endpoint.

## 2. Distinguishing Authentication, Authorization, and Network Access

These three control layers answer different questions:

- **Authentication:** who is the client? E.g., users logging in via OIDC, services presenting bearer tokens, or clients proving identity via mTLS certificates.
- **Authorization:** what is that identity allowed to do? E.g., only on-call engineers may query production traces, while other groups access only staging.
- **Network access:** can the client reach the Query endpoint? E.g., only the gateway in the observability namespace may connect to the Query port.

TLS encrypts traffic in transit and can authenticate clients if mTLS is used, yet standard server TLS alone does not decide which traces a user can view. Similarly, a NetworkPolicy restricts network connections; it does not replace HTTP-layer identity authentication.

A common architecture:

```text
Users / service clients
          |
          | HTTPS + OIDC/Bearer token
          v
Ingress / API Gateway / Reverse Proxy
  - authenticate identity
  - enforce authorization
  - rate limit / request size / timeouts
          |
          | Internal TLS or mTLS
          v
       Jaeger Query
          |
          v
       Trace storage
```

The gateway acts as the external access control point. Query should accept traffic only from the gateway or permitted internal clients. Never expose the Query port directly to the Internet without appropriate authentication and access controls.

## 3. Choosing an Authentication Model

Depending on infrastructure, pick one or combine the following mechanisms:

| Mechanism | How It Works | Best Suited When |
|---|---|---|
| OIDC/OAuth2 at gateway | Users sign in via identity provider; gateway validates session/token | Jaeger UI for many internal users |
| Bearer token | Clients send access tokens in the `Authorization` header | Service-to-service or automated scripts |
| Basic authentication | Clients send username/password over HTTPS | Simple internal tools or constrained environments; requires strict password hygiene |
| mTLS | Clients present certificates; gateway or Query verifies CA and identity | Workload-to-workload in PKI-backed environments |
| Network allowlist | Allow only designated CIDRs, namespaces, or workloads | Defense-in-depth layer for internal gateways/services |

Do not embed long-lived credentials in source code, URLs, or query strings. Tokens must carry proper audience, issuer, lifetime, and scopes. If the gateway validates OIDC and forwards requests, define clearly which identity headers are trusted and strip matching client-supplied headers to prevent identity spoofing.

### Does Jaeger Query Provide Built-in User Authorization?

Do not assume Jaeger Query ships out of the box with a user directory, login flows, full RBAC, or per-service policies. In many deployments, authentication/authorization happens at the ingress, reverse proxy, or API gateway. If your Jaeger version or tenancy setup supports additional mechanisms, verify their configuration and limits in documentation for that exact release.

Specifically, if all users pass through a single gateway identity into one Query/storage backend, authenticating users at the gateway alone does not enforce per-tenant data isolation. You need policies binding identities to tenants/backends/indexes or the query layer—not merely trusting a client-supplied `X-Tenant-ID` header.

## 4. Protecting Both the Jaeger UI and API Under One Policy

The Jaeger UI typically calls the Query API from browsers. Protecting only selected endpoints while leaving others directly reachable still allows callers to harvest metadata or traces from unprotected APIs.

When placing the UI behind a gateway:

1. Protect UI pages and all API paths with the same authentication mechanism.
2. Ensure UI XHR/fetch requests carry credentials in the manner supported by the gateway.
3. Route `/api/*` paths through the same host/gateway policy.
4. If the UI runs under a subpath, configure consistent base paths and proxy rewrites for both UI and API.
5. Do not leave internal Query paths reachable bypassing the gateway.
6. Check health/metrics endpoints as well; expose only what is genuinely required.

If an OIDC gateway uses session cookies, configure `SameSite`, `Secure`, CSRF protection, and logout appropriately. When using bearer tokens for APIs, never put tokens in URLs because URLs show up in access logs, browser histories, and telemetry.

## 5. TLS for Client-to-Query Connections

TLS protects data in transit and authenticates servers via certificates. Clients must validate the certificate chain and hostname/SAN; disabling certificate verification just to "make it work" defeats a critical part of TLS protection.

Two common deployment patterns exist:

- **TLS termination at ingress/gateway:** browsers or clients connect over HTTPS to the gateway; the gateway forwards requests to Query over an internal network. Internal TLS or mTLS can also secure the internal hop.
- **Direct TLS on the Query server:** use only when your Jaeger v2 release's HTTP server and extension configuration support TLS under the corresponding schema. Inspect docs and sample configs for that exact version; never blindly copy OTLP receiver TLS keys to Query.

In production, use HTTPS for external clients as well as internal hops crossing network boundaries. When gateway and Query share a cluster, internal TLS or mTLS mitigates sniffing or service spoofing by other workloads in the cluster.

### Nginx Reverse Proxy Example

Minimal example illustrating TLS termination in Nginx proxying to internal Jaeger Query:

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.internal;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://jaeger-query.observability.svc:16686;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

This configuration demonstrates only TLS and proxy timeouts. It **does not configure authentication yet**; add OIDC/`auth_request`, mTLS, or a suitable auth mechanism before use. Never expose Nginx routes publicly without access policies. Backend service name, port, certificates, and timeouts must be tuned to your actual deployment.

## 6. mTLS for Service-to-Service Calls

With mTLS, the gateway or client and Query authenticate each other using certificates. This pattern fits automation, internal portals, or in-cluster workloads calling the API.

Design steps:

1. Select a trusted CA to issue certificates for the gateway and Query service.
2. Server certificates must carry SANs matching DNS names used by clients.
3. Client certificates must bind to identifiable workload identities.
4. Configure the server to require and verify client certificates if enforcing mTLS.
5. Enforce authorization by identity at the gateway or authorization layer.
6. Rotate certificates ahead of expiration and monitor handshake failures.

If TLS terminates at the gateway, Query cannot inspect the original client certificate unless the gateway forwards verified identity over a trusted channel. Never trust client-supplied headers claiming certificate identity. The gateway must strip spoofed external headers and inject verified headers while locking down Query access to the gateway alone.

## 7. Bearer Tokens and Credential Management

For API clients, bearer tokens are typically sent in HTTP headers:

```http
GET /api/services HTTP/1.1
Host: tracing.example.internal
Authorization: Bearer <access-token>
Accept: application/json
```

Example call using `curl`:

```bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 15 \
  --header "Authorization: Bearer ${JAEGER_QUERY_TOKEN}" \
  --header "Accept: application/json" \
  "https://tracing.example.internal/api/services"
```

This command assumes the token was issued by an identity provider and stored safely in an environment variable. Never enable `set -x`, print tokens to logs, or type literal token values into shell history. In environments with a private CA, configure the trust store or `--cacert /path/to/ca.crt`; never use `-k`/`--insecure` as a production solution.

Tokens should be short-lived, audience-scoped to the gateway/API, and least-privilege. When a token expires, the client must obtain a fresh token via an approved flow; never infinitely retry with a rejected token.

## 8. CORS When UI and API Use Different Origins

If the Jaeger UI and Query API sit on different hosts, browsers enforce the Same-Origin Policy. The gateway/API may need a CORS policy permitting the UI origin. CORS is not authentication: it is solely a browser policy dictating whether JavaScript may read responses; `curl` and server-to-server clients are unaffected by CORS.

When configuring CORS:

- Allow only the exact Jaeger UI origin; never use `*` when credentials are allowed.
- Permit only required methods, typically `GET` and `OPTIONS` for read APIs.
- Permit only required headers such as `Authorization` and `Content-Type`.
- If cookies are used, configure `Access-Control-Allow-Credentials` with an exact origin and CSRF controls.
- Respond to preflight `OPTIONS` requests at the gateway without bypassing authentication policies on actual requests.

Whenever architecture permits, hosting the UI and API under the same origin avoids CORS and cross-site cookie complexity.

## 9. Timeouts Span Multiple Layers

A Query request can pass through browser/client, DNS, load balancer, ingress, gateway, Jaeger Query, storage plugin, and database. Every layer has its own timeout. The shortest timeout along the path can abort the request before downstream layers finish.

| Layer | Timeout to Watch | Consequence When Exceeded |
|---|---|---|
| DNS/connect | Name resolution and TCP/TLS handshake time | Client fails to connect to gateway |
| Client total timeout | Total time waiting for response | Client gives up, even if Query is still running |
| Gateway upstream connect | Time for gateway to reach Query | Gateway returns connection/upstream error |
| Gateway read/response | Time waiting for Query to return data | Often returns 504 or closes connection |
| Jaeger Query/server | Request processing time if configured limits exist | Query cancels or stops work at deadline |
| Storage/backend | Search timeout, query timeout, or request timeout | Query may return backend error or deadline exceeded |

Never set client timeouts shorter than gateway timeouts arbitrarily. If a client aborts after 5 seconds while the gateway and Query allow 30 seconds, the client sees timeouts while the server keeps working; immediate retries then spawn duplicate queries and add load.

A good design rule is ordering timeouts clearly: short connect timeout; client total timeout long enough for expected requests; gateway upstream timeout comfortably above Query's processing budget; backend timeouts bounded so requests stay within overall budget. Exact values depend on live latencies, query types, and SLOs.

## 10. Sizing Timeouts by Query Type

Not all endpoints carry the same cost:

| Query | Characteristics | Timeout Strategy |
|---|---|---|
| List services/operations | Usually returns small metadata, cacheable | Shorter timeout; alert if unexpectedly slow |
| Fetch trace by ID | Size depends on span and attribute counts | Allow larger budget than metadata, but cap response size |
| Search over wide time range | May scan many indexes and documents | Bound time range, filters, and result limit; align timeout with backend |
| Dependencies | May aggregate data across broad windows | Cap time range and refresh frequency |
| Monitor/SPM | May run aggregations on storage or metrics backends | Isolate timeouts and rate limits per aggregation cost |

If queries time out frequently, do not merely raise timeouts. Check time ranges, result limits, indexes/retention, storage health, concurrency, and query cardinality. Overly broad queries may keep burning CPU/heap even after clients disconnect, depending on how the server and backend handle cancellation.

## 11. Timeout Examples for curl and HTTP Clients

With `curl`:

```bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 20 \
  --header "Authorization: Bearer ${JAEGER_QUERY_TOKEN}" \
  "https://tracing.example.internal/api/traces?service=checkout&lookback=15m&limit=20"
```

- `--connect-timeout` bounds connection establishment.
- `--max-time` bounds total duration for the entire transfer.
- `--fail-with-body` preserves the response body so HTTP errors can be inspected while returning a non-zero exit code on error statuses.

In applications, set both connect timeouts and per-request deadlines/total timeouts. When using pooled HTTP clients, also watch pool checkout wait times. Set per-request deadlines instead of relying on library defaults.

## 12. Handling HTTP Errors by Category

Common status codes when calling the API through a gateway:

| HTTP Status | Common Meaning | Action |
|---|---|---|
| `200` | Request succeeded | Inspect payload; empty lists can still return 200 |
| `400` | Invalid query parameter, trace ID, or request | Fix input; do not retry the exact unchanged request |
| `401` | Missing or invalid/expired credentials | Obtain fresh token/credentials; check headers and client clock |
| `403` | Authenticated but unauthorized | Check policy, scope, role, or tenant; do not retry continuously |
| `404` | Route does not exist or trace not found depending on endpoint | Verify path, base path, trace ID, and retention |
| `408` | Request timed out at an HTTP hop | Check client/gateway deadlines and processing time |
| `429` | Rate limit or quota exceeded | Reduce concurrency, honor `Retry-After` if present |
| `500` | Internal Query/gateway error | Check server logs and correlation/request ID; bounded retry if safe |
| `502` | Gateway received invalid upstream response or upstream error | Check Query endpoint, network, and proxy |
| `503` | Service temporarily unavailable | Check readiness, overload, backend, and retry with backoff |
| `504` | Gateway timed out waiting on upstream | Compare gateway timeout against Query/storage latency |

Exact meaning depends on which layer generated the response. For example, `401` may come from the gateway rather than Jaeger; `404` on `/api/traces/{traceID}` may mean the trace is absent from storage, whereas `404` across `/api/*` may indicate a broken proxy rewrite. Always inspect response bodies, response headers, and logs at the layer emitting the error.

A `200` response containing an empty trace list is usually not an HTTP error. No traces may match the service, operation, tag, or time range, or data may have passed retention or never been ingested. Distinguish "no data found" from "API broken".

## 13. Safe Retries and Backoff

The Query API mainly uses `GET` to read data, making retries safer than state-mutating calls. Even so, retries consume resources and can overload storage if many clients retry simultaneously.

Principles:

- Do not retry `400`, `401`, or `403` unless inputs, credentials, or policies have changed.
- On `429`, honor `Retry-After` and throttle speed/concurrency.
- On `502`, `503`, `504`, or transient network errors, retry within strict bounds using exponential backoff with jitter.
- Keep total retry budget inside the client deadline.
- Never retry indefinitely or trigger synchronized retry storms right after an outage.
- For very broad queries, shrink time range/limit before retrying.

Example backoff schedule with jitter:

```text
Attempt 1: wait randomly between 0.5–1 second
Attempt 2: wait randomly between 1–2 seconds
Attempt 3: wait randomly between 2–4 seconds
After retry limit: return error to caller and log request ID
```

Never use retries to mask authentication bugs or storage/mapping issues. If the gateway returns `504` because the backend is persistently slow, adding retries increases concurrent queries and makes matters worse.

## 14. Capturing Response Bodies and Request IDs on Errors

When the API returns an error, capture:

- HTTP status and sanitized response body.
- `Content-Type`, `Retry-After`, and request/correlation ID if present.
- Endpoint and query parameters stripped of tokens/secrets.
- Start time, completion time, and client timeout.
- Trace ID or service/operation used in the query if non-sensitive.

The gateway should generate or forward a unique request ID to correlate access logs with Jaeger Query logs. Never write `Authorization` headers, cookies, access tokens, or sensitive trace attributes into error logs. When payload debugging is needed, use non-production environments and redacted data.

## 15. Diagnosing Errors Layer by Layer

| Symptom | Layer to Check First | How to Verify |
|---|---|---|
| DNS fails or connection refused | DNS, Service, network policy | Check hostname, port, endpoints, and Query readiness |
| TLS handshake failure | Certificate, CA, hostname, protocol | Inspect chain, SANs, expiration, and trust store |
| `401` | Gateway authentication | Check token issuer/audience/expiry, session cookies, and headers |
| `403` | Authorization policy | Check role/scope/tenant mapping and gateway policies |
| UI loads but API returns 404 | Proxy route/base path | Check rewrites and `/api/*` paths |
| CORS error in browser | CORS/preflight | Check origin, allowed headers/methods, and credentials |
| `502` or `503` | Gateway upstream and Query readiness | Check internal DNS, port, Pod restarts, and health |
| `504` or client timeout | Query/storage latency and timeout chain | Compare timings at gateway, Query, and backend |
| `200` with empty results | Query filters, sampling, retention, and ingestion | Widen time range, drop filters stepwise, and check trace ID |
| API works but data leaks across groups | Authorization/tenancy | Inspect how gateway binds identity to tenant/storage rather than trusting client headers |

An efficient investigation order verifies network/TLS first, authentication second, authorization third, and Query/storage last. This avoids debugging trace backends when requests never even reached Jaeger.

## 16. Rate Limiting, Request Sizing, and Protecting Query

The Query API is a read service that can burn heavy resources on wide time ranges or traces with thousands of spans. The gateway should enforce:

- Per-user/per-service-identity rate limits.
- Concurrency and connection limits.
- Reasonable request/response size caps.
- Time range and result limit caps per operational policy.
- Separate timeouts for Search, trace detail, and aggregations.
- Access logs containing request IDs without credentials.
- Circuit breaking or load shedding when Query/storage is overloaded.

Rate limits must accommodate legitimate investigations. Use distinct quotas for interactive UI users, automation, and batch jobs. Prevent a single polling dashboard or scanning script from exhausting Query resources.

## 17. Lab Exercise: Securing Query API over HTTPS and Testing Errors

Execute in a staging environment with Jaeger v2 and a gateway:

1. Place Jaeger Query on an internal network, allowing only the gateway to reach the Query service/port.
2. Configure a valid HTTPS certificate on the gateway and verify hostname validation from a client.
3. Enable OIDC or bearer token validation at the gateway; create a read-authorized user/service identity.
4. Call `GET /api/services` with a valid token and verify success.
5. Call the same endpoint without a token; confirm the gateway returns `401`.
6. Use a valid token lacking permission; confirm policy returns `403` if authorization is configured.
7. Call the API with an invalid query parameter and confirm a clear `400` error.
8. Run a wide time-range query in a test setup with short client/gateway timeouts to observe timeouts and request IDs.
9. Inspect gateway logs and Jaeger Query logs to verify whether requests reached Query.
10. Test an expired certificate or untrusted CA in a dedicated lab; verify the client rejects TLS.
11. Test rate limiting and `Retry-After` if supported by the gateway.

Criteria are met when clients connect solely over HTTPS, unauthenticated requests fail, identities are authorized properly, timeouts trace via request IDs, and errors are cleanly attributed across gateway, Query, and storage.

## 18. Production Checklist

- [ ] Jaeger Query is never exposed directly to the Internet without a protective layer.
- [ ] Authentication and authorization live at the gateway or a release-verified mechanism.
- [ ] UI and all Query APIs share the same access policy.
- [ ] TLS is enabled with certificate chain and hostname verification.
- [ ] mTLS is used when workload-to-workload authentication is required.
- [ ] Tokens/cookies/secrets never appear in URLs, source code, or access logs.
- [ ] Gateway-injected identity headers are protected against client spoofing.
- [ ] Real per-user/per-team/per-tenant authorization exists if data isolation is required.
- [ ] Timeouts are configured across all layers aligned with latency/SLOs.
- [ ] Retries are bounded with backoff and jitter, honoring `Retry-After`.
- [ ] Infinite retries on 400/401/403 are forbidden.
- [ ] Rate limits, concurrency limits, and time-range/result-size bounds exist.
- [ ] Request IDs/correlation IDs link gateway logs and Query logs.
- [ ] Logs exclude bearer tokens, cookies, and sensitive trace attributes.
- [ ] 401, 403, 404, 429, 502, 503, and 504 scenarios are tested in staging.
- [ ] CORS/base paths are verified when UI and API use separate origins or subpaths.
- [ ] Procedures exist to rotate certificates, tokens, and credentials.

Securing the Jaeger Query API requires combining authentication, authorization, TLS, and network policies. Gateways are usually the right place to authenticate users/services while Jaeger Query focuses on serving trace queries; verify your exact version's capabilities instead of assuming built-in RBAC. Timeouts must align end-to-end across client, gateway, Query, and storage, and errors should be classified by origin. With clear retries, rate limits, and request IDs, operations teams can investigate incidents without creating extra load or leaking trace data.

## References

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Query service deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [OWASP - REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)