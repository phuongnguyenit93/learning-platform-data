# Sharing Stable Trace Links Through Proxies or Ingress

During incident investigation, operations teams frequently need to send a specific trace to colleagues, attach it to an incident, or record it in a ticket. A good link must open the exact trace in Jaeger UI from a network the recipient is allowed to access, without relying on internal Pod hostnames and without exposing credentials. With Jaeger v2, the UI and Query service typically sit behind a reverse proxy, ingress, or API gateway; therefore, shareable links must be designed around the public hostname, UI routes, base path, and access policies.

Jaeger UI typically opens a trace detail page via the `/trace/<trace-id>` route. For example, a canonical URL might be `https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736`. The proxy must forward this route intact to Jaeger Query/UI while also serving the APIs and frontend assets the UI calls. If deployed under a subpath such as `/observability/`, ensure the frontend, APIs, and proxy rewrites all agree on that prefix; rewriting a single URL alone is insufficient for a SPA to operate properly.

## 1. Components of a Trace Link

A shareable URL typically consists of:

```text
https://tracing.example.com/trace/<trace-id>
|------ public origin ------| |--- UI route ---|
```

- **Scheme:** should be `https` to protect trace data and sessions.
- **Host:** canonical hostname reachable by recipients, e.g., `tracing.example.com`.
- **Base path (if any):** prefix published by the ingress/proxy, e.g., `/observability`.
- **UI route:** typically `/trace/` in Jaeger UI.
- **Trace ID:** identifier of the trace to open; preserve the exact value from Jaeger or telemetry.

Example when the UI runs at the root path:

```text
https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

Example when the deployment has a supported and consistently configured base path:

```text
https://observability.example.com/jaeger/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

The second URL works only if your deployed Jaeger UI version supports that base path and the proxy properly handles UI routes, API routes, and static assets. Do not assume prepending `/jaeger` to a URL is enough.

## 2. Why Use a Canonical Hostname?

Do not share internal URLs like `http://jaeger-query.observability.svc:16686/trace/...` or Pod/NodePort addresses. Those addresses may only work inside the cluster, change across redeployments, or fail DNS resolution from the recipient's machine.

Choose a stable hostname managed via DNS and TLS, and route it to the Query service through an ingress or gateway. For example:

| Component | Example Value | Role |
|---|---|---|
| Public DNS | `tracing.example.com` | Address shared with users |
| Ingress/Gateway | HTTPS listener on 443 | TLS, auth, policy, and routing |
| Kubernetes Service | `jaeger-query.observability.svc` | Internal endpoint of Jaeger Query |
| Jaeger Query | Configured HTTP port, commonly 16686 in typical deployments | Serves UI and Query API |

DNS can point to the ingress load balancer; users do not need to know which Pod serves the request. When clusters or replica counts change, keeping the public hostname and routes stable preserves links.

If you have multiple environments, use distinct hostnames such as `tracing-staging.example.com` and `tracing.example.com`. Do not build a single shared URL relying on arbitrary query parameters to switch between production and staging; separating origins prevents accidentally sharing the wrong environment's data.

## 3. Which Routes Must a Reverse Proxy Forward?

Jaeger UI loads more than `/trace/<trace-id>`. The UI also calls the Query API, commonly under `/api/*`, and fetches frontend assets such as JavaScript, CSS, fonts, and icons. A proxy forwarding only `/trace/*` may open the initial shell page, yet the UI will fail to load trace data or assets.

In a simple root-host setup, forward all request paths to Jaeger Query:

```text
Browser
  |
  | https://tracing.example.com/trace/<trace-id>
  | https://tracing.example.com/api/...
  | https://tracing.example.com/static/...
  v
Ingress / Reverse proxy
  |
  | preserve path and query string
  v
Jaeger Query Service
```

If other routes share the same host, configure specific location/path rules for Jaeger and prevent catch-all routes from another app from intercepting `/trace`, `/api`, or static assets. Inspect HTML, API, and asset requests in browser developer tools or gateway access logs.

## 4. Nginx Reverse Proxy Example at Root Path

This is usually the simplest deployment model to operate: dedicate a hostname to Jaeger and proxy paths unchanged to the Query service.

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.com;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        # Omit trailing URI on upstream to preserve the original request path.
        proxy_pass http://jaeger-query.observability.svc:16686;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

In this example, `/trace/<id>` reaches upstream under the exact same path; `/api/...` and static assets are also forwarded. `X-Forwarded-*` headers supply external origin details to upstream or logs. Trust these headers only when overwritten by a trusted proxy; never let clients inject spoofed values used to construct links or audit logs.

This example does not yet add authentication. If Jaeger UI/API requires login, place an OIDC/auth gateway or appropriate mechanism in front before exposing it. Also restrict network access so users cannot reach the Query service directly and bypass the proxy.

## 5. Kubernetes Ingress Configuration at Root Path

With a dedicated hostname, Ingress can route `/` directly to the Jaeger Query Service without path rewriting:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - tracing.example.com
      secretName: tracing-tls
  rules:
    - host: tracing.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
```

Service name, port, ingress class, and TLS Secret must match your deployment. If Jaeger Query listens on another port, update both the Service and Ingress. This Ingress illustrates routing and TLS only; authentication, authorization, rate limiting, and network policies must be configured per your controller or gateway.

With a root-path Ingress, shared trace links follow the form:

```text
https://tracing.example.com/trace/<trace-id>
```

This option relies least on frontend base path support. If your organization must host multiple apps on one hostname, weigh using a dedicated subdomain or verify subpath support in your exact Jaeger UI release before applying rewrites.

## 6. Subpath Deployment Requires Frontend and Proxy Alignment

Some organizations want Jaeger hosted at a URL like `https://tools.example.com/observability/jaeger/`. This is more complex than a dedicated host because the frontend may emit absolute URLs such as `/api/...` or `/static/...`. If the proxy strips the prefix only on HTML requests without handling APIs/assets, the page may render an empty shell without loading traces.

Before choosing a subpath, verify in your exact Jaeger v2 release:

1. Whether the UI offers a base path or public path setting.
2. Whether the frontend calls the Query API under the prefix or still at root `/api`.
3. Whether static asset URLs are generated relatively or absolutely.
4. Whether redirects, `/trace/<id>` deep links, and SPA fallback routes preserve the prefix.
5. Whether the proxy can rewrite requests and response `Location`/headers without breaking other routes.

If the UI lacks full base path support, a dedicated hostname is safer. Do not declare subpath routing working merely because `curl` to `/observability/trace/<id>` returns HTML 200; open the actual UI, load a trace, and inspect every network request.

### Path Rewrite Example with Nginx Ingress

A regex rewrite configuration can strip the `/jaeger` prefix before sending requests upstream:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-subpath
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/use-regex: "true"
    nginx.ingress.kubernetes.io/rewrite-target: /$2
spec:
  ingressClassName: nginx
  rules:
    - host: tools.example.com
      http:
        paths:
          - path: /jaeger(/|$)(.*)
            pathType: ImplementationSpecific
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
```

This is only an `ingress-nginx` request path rewrite example. It does not fix absolute URLs emitted by UI HTML/JavaScript, nor does it configure base path inside Jaeger. Check Jaeger UI and ingress controller version docs; if the frontend cannot run under a prefix, do not use this configuration in production.

## 7. Forwarded Headers and External URLs

When TLS terminates at the ingress, traffic from ingress to Query may be internal HTTP. Upstream therefore sees the `http` scheme even though the user visited `https`. Forwarded headers inform components of the external origin:

| Header | Meaning | Notes |
|---|---|---|
| `Host` | Host requested by client | Proxy may preserve public host or set upstream host depending on app |
| `X-Forwarded-Host` | External host before proxy | Trust only from authenticated/trusted proxies |
| `X-Forwarded-Proto` | External scheme, typically `https` | Proxy must overwrite client-sent values |
| `X-Forwarded-Port` | Public port | Helpful when the origin uses a non-default port |
| `X-Forwarded-For` | Chain of client/proxy IPs | Configure trusted proxy hops to prevent spoofing |
| `X-Real-IP` | Client IP seen by proxy | Depends on proxy and load balancer config |

Not every Jaeger Query release uses these headers to synthesize trace URLs. Even so, configuring them consistently helps redirects, logging, and components behind the proxy understand the request origin where supported. Shareable URLs should be constructed from a defined public origin, never from arbitrary untrusted headers.

## 8. Creating and Verifying Deep Links by Trace ID

Trace IDs can be obtained from Jaeger UI, application logs, or OpenTelemetry context. When building a link:

1. Obtain the exact Trace ID from a trusted source.
2. Use the public scheme and canonical hostname.
3. Append the UI route of your running version, typically `/trace/<trace-id>`.
4. If using a base path, include the configured and verified prefix.
5. Never append access tokens, session cookies, or credentials to the URL.
6. Open the link in a fresh browser window or recipient's environment to verify.

Example:

```bash
TRACE_ID="4bf92f3577b34da6a3ce929d0e0e4736"
TRACE_URL="https://tracing.example.com/trace/${TRACE_ID}"
printf '%s\n' "$TRACE_URL"
```

Trace IDs are normally represented as hex strings; length depends on the ID format used by instrumentation. Do not truncate or insert separators yourself. If a log source outputs Trace IDs with prefixes, brackets, or whitespace, normalize them to the format expected by Jaeger UI/API before building the URL.

UI paths and API endpoints serve different purposes:

- UI deep link: `/trace/<trace-id>` opens the interactive page with waterfall and metadata.
- Query API: `/api/traces/<trace-id>` returns trace data for programmatic clients.

When sending to humans for investigation, prefer UI deep links. When writing integrations or scripts, use the versioned API contract and parse JSON responses.

## 9. A Stable Link Does Not Mean Data Lives Forever

A URL with a stable hostname and route can still fail to open a trace after some time. Common causes include:

- The trace exceeded retention and was purged from storage.
- The trace was not fully ingested or some spans were dropped by sampling.
- The recipient lacks permission for the environment or tenant holding the trace.
- The Trace ID was copied incorrectly or belongs to another environment.
- Storage backends, indexes, or tenant routing changed.
- Jaeger UI was upgraded and public routes changed.

Therefore, accompany trace links with the incident timestamp, service/operation, and environment. If an incident requires long-term evidence, follow retention/archival policies and store additional event context in the incident management system. Never assume a URL replaces trace retention.

## 10. Protecting Links and Trace Data When Sharing

A trace URL need not contain secrets for someone opening it to view sensitive data once authenticated. A link posted in a public ticket, external chat, or misdirected email can disclose internal topology and metadata.

Safe practices:

- Share only through systems with access controls.
- Require recipients to sign in via identity provider or VPN per policy.
- Never embed bearer tokens, API keys, cookies, or username/password in URLs.
- Never use query parameters to carry tenant identity if clients can tamper with them.
- Redact PII, tokens, and sensitive business data at instrumentation/Collector stages.
- Enforce authorization policies at the gateway/backend; never treat hard-to-guess URLs as security.
- Review ingress access logs; trace IDs can correlate to sensitive incidents.

With multi-tenancy, the gateway must determine the tenant from authenticated identity or trusted policy. A browser-sent `X-Tenant-ID` header is insufficient to isolate data. Ensure tenant context is enforced consistently across the UI, Query API, and storage.

## 11. Multiple Query Replicas and Link Consistency

You can run multiple Jaeger Query replicas behind a load balancer to serve UI/API traffic, provided replicas share compatible configuration and access the same trace storage/tenant scope. A trace link must never depend on a specific Pod's session.

Verify:

- All Query replicas point to the same backend and required indexes/prefixes.
- Replicas share identical UI config, base paths, and compatible versions.
- The load balancer routes `/trace/<id>`, `/api/*`, and assets to the same Query service.
- No replica points to staging storage while another points to production.
- Authentication/authorization policies are identical across all entry points.
- Sticky sessions are not used to mask inconsistent storage configurations.

If each tenant or environment has its own backend, enforce explicit routing at the gateway. A Trace ID alone does not identify a tenant or environment; links should carry the designated origin or route for that scope.

## 12. Caching, Redirects, and URL Normalization

Proxies can cache static assets, but should not broadly cache trace responses or Search API results without evaluating freshness, authorization, and tenant isolation. Shared caches can leak data across tenants if cache keys omit identity/tenant context.

Consistent routing rules:

- Normalize trailing slashes on host/base paths without altering the Trace ID.
- Never redirect from HTTPS to HTTP.
- When redirecting to a canonical hostname, preserve the path and valid query string.
- Avoid rewriting `/trace/<id>` into another application's route.
- Ensure query strings pass intact when proxying Search API requests.
- Never place tokens or session identifiers in query strings to keep them out of history and logs.

If using a CDN or cache layer, configure `no-store` or per-identity/endpoint isolation for sensitive trace data; cache only versioned/hashed static assets. Inspect actual response headers rather than relying on defaults.

## 13. Testing Links Through Proxies or Ingress

A trace link works only when recipients can open the page, load the trace, and reach required APIs. Verify in order:

1. Public DNS resolves to the right load balancer/ingress.
2. TLS certificate is valid for the canonical hostname.
3. Request to `/` returns UI HTML or expected redirect.
4. Request to `/trace/<trace-id>` returns the UI page without being captured by another route.
5. Static asset requests succeed with no 404s or invalid redirects.
6. `/api/*` requests return responses from Jaeger Query.
7. The test Trace ID exists in storage and displays all expected spans.
8. Unauthenticated users are blocked per policy; authorized users open the trace.
9. No requests bypass the gateway directly to the Query service.
10. The link works from the networks and devices expected for recipients.

Quick response header checks:

```bash
curl -I https://tracing.example.com/
curl -I https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
curl -I https://tracing.example.com/api/services
```

These commands only inspect connectivity and HTTP headers. APIs may require authentication and return 401/403 as expected behavior. To confirm traces actually load, authenticate with valid credentials and open the UI in a browser to inspect `/api/traces/...` requests and assets.

## 14. Troubleshooting Deep Links

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Link opens internal hostname | URL copied from Pod/Service or proxy lacks canonical host | Build links from the designated public origin |
| Home page loads but `/trace/<id>` returns 404 | Proxy route fails to forward trace path or mis-rewrites | Check ingress path rules and upstream path |
| HTML loads but UI is blank | Wrong static asset/base path or 404 on assets | Check browser network tab, frontend base path, and proxy rewrite |
| UI opens but trace fails to load | `/api/*` not proxied, auth header/cookie dropped, or Query error | Check API requests, gateway logs, and Query logs |
| Redirects to HTTP or internal hostname | Misconfigured forwarded headers/origin | Overwrite `Host`/`X-Forwarded-Proto` at proxy and check redirects |
| Link works in cluster but not from laptop | DNS/VPN/firewall or ingress allowlist | Check public DNS and network policies for recipients |
| Valid Trace ID returns not found | Past retention, wrong tenant/environment, or trace not ingested | Check storage, time window, and tenant context |
| Some replicas return trace, others do not | Query replicas point to different backends/indexes | Synchronize configuration and storage references |
| Subpath loads UI but API calls root `/api` | Frontend lacks base path support or proxy misses API root | Use a dedicated host or configure supported base path |
| Recipient has link but gets 401/403 | Not signed in or lacks permissions | Grant access via identity/access workflow; never embed tokens in URLs |

## 15. Hands-on Lab: Sharing a Trace Link Through Ingress

Perform in a staging environment:

1. Deploy Jaeger v2 with an internal Query Service and a test trace recorded in storage.
2. Record the Trace ID from Jaeger UI or application logs.
3. Create DNS hostname `tracing-staging.example.com` pointing to the ingress load balancer.
4. Configure a TLS Secret and dedicated host Ingress routing `/` to the `jaeger-query` Service.
5. Enable authentication at the ingress/gateway and restrict direct network access to Query.
6. Open `https://tracing-staging.example.com/trace/<trace-id>` from a test user's browser.
7. Inspect UI, static assets, and `/api/*` calls in the browser network panel.
8. Test the link with an unauthorized user and confirm access is denied.
9. Test access from outside the allowed network perimeter and confirm network policy enforcement.
10. Save the link in a staging ticket along with timestamp, service, and environment; confirm teammates can open it after signing in.
11. If testing a subpath, verify the UI's base path and every API/asset route separately before publishing.

Success is achieved when the link uses a stable public hostname, the trace route loads real data, the UI loads APIs and assets, TLS and authentication function properly, and unauthorized users cannot access traces. Document clearly that links depend on retention and environment permissions.

## 16. Production Checklist

- [ ] Canonical hostname managed via DNS and TLS.
- [ ] Trace links use public origin, never Pod IP, ClusterIP, or internal hostnames.
- [ ] Proxy/Ingress forwards `/trace/<trace-id>` routes intact.
- [ ] UI static assets and `/api/*` are routed properly together.
- [ ] If using a subpath, Jaeger UI release supports base path and all routes are tested.
- [ ] `Host` and `X-Forwarded-*` headers are overwritten by trusted proxies.
- [ ] TLS certificate is valid; no HTTPS-to-HTTP redirects.
- [ ] Authentication/authorization protect both UI and API.
- [ ] Query service cannot be reached bypassing the gateway.
- [ ] Multi-tenant routing derives tenant from trusted identity/policy.
- [ ] Multiple Query replicas use the same storage and compatible configurations.
- [ ] Caching does not leak traces across users/tenants.
- [ ] URLs contain no bearer tokens, passwords, or session secrets.
- [ ] Links tested from recipients' expected networks and devices.
- [ ] Shared links include environment, timestamp, and related service context.
- [ ] Users understand links remain useful only while traces are within retention and access is granted.

Stable trace links require a managed public hostname, UI routes preserved by the proxy, and APIs/static assets working on the same origin. Using a dedicated host at the root path is generally simpler than a subpath; when using a prefix, verify Jaeger UI base path support and test every frontend request. A link is only a pointer to data: authentication, authorization, tenant routing, and retention still decide who can open a trace and for how long. Never embed credentials in URLs; let the gateway enforce access control and share canonical deep links alongside incident context.

## References

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [NGINX - Reverse proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)
- [Kubernetes - Services and networking](https://kubernetes.io/docs/concepts/services-networking/)
