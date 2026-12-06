# Adjusting Forwarded Headers, Context Paths, and Redirects

## 1. Objectives and Context

Sonatype Nexus Repository is typically placed behind a reverse proxy or load balancer to provide a stable HTTPS hostname, enforce TLS, control network access, and route traffic to the upstream Nexus instance. Clients access the public URL; the reverse proxy forwards requests to Nexus on an internal network.

Misconfiguration can produce subtle errors:
- The login page renders, yet post-login redirects point to an internal hostname.
- URLs in the UI, REST responses, or download links drop the context path.
- Nexus redirects to HTTP even though clients connected over HTTPS.
- The UI works, yet Maven, npm, or Docker clients hit 404/401 errors.
- Static assets/APIs lose their prefix due to proxy path rewriting.
- Clients send spoofed headers that falsify host, scheme, or IP details.
- Large artifact uploads/downloads fail due to proxy buffering or timeouts.

This lesson focuses on three elements that must work together when Nexus runs behind a reverse proxy: **forwarded headers**, **context paths**, and **redirects/base URLs**. You must verify UI URLs, REST API endpoints, and package clients.

**Scope:** Examples illustrate Nexus Repository 3 behind a reverse proxy. Trusted headers, Base URL/context path settings, and redirect behavior depend on Nexus version/edition, servlet container, and proxy. Nginx examples are conceptual samples; consult documentation for your exact version and test in staging before production.

## 2. Architecture and Request Flow

Suppose the public hostname is `repo.acme.example`; the reverse proxy listens on HTTPS and forwards to upstream Nexus on a private network.

```mermaid
flowchart LR
    C["Browser / Maven / npm / Docker client"] -->|"HTTPS repo.acme.example"| P["Reverse proxy / Load balancer"]
    P -->|"HTTP or HTTPS internal hop"| N["Nexus Repository"]
    N -->|"Response / redirect"| P
    P -->|"HTTPS public response"| C
```

Clients only know the public URL. Nexus must receive accurate original request metadata or have an exact Base URL/context path configured to emit links and redirects reachable by clients.

For example, the public URL is `https://repo.acme.example/nexus/`, while the upstream is `http://nexus-internal:8081/nexus/`. The two URLs differ in scheme, host, and port while preserving the same context path. If the proxy strips the `/nexus` prefix while Nexus still serves that path, requests may return 404. If Nexus serves at root while the proxy preserves the prefix without proper rewriting, paths will break as well.

| Component | Example | Meaning |
| --- | --- | --- |
| Public origin | https://repo.acme.example | Scheme, hostname, and port seen by clients |
| Public path prefix | /nexus | Public context path if present |
| Upstream origin | http://nexus-internal:8081 | Address the proxy connects to for Nexus |
| Upstream context path | /nexus or / | Path Nexus actually serves |

Do not assume the public path and upstream path always match. Decide explicitly whether the proxy preserves or rewrites the prefix, then configure Nexus in the way supported by your version.

## 3. What Are Forwarded Headers Used For?

When TLS terminates at a reverse proxy, proxy-to-Nexus requests may use internal HTTP. If Nexus sees only the upstream request, it may think the client connected over HTTP to an internal host and internal port. The proxy can pass original request metadata via headers.

| Header | Information typically represented | Notes |
| --- | --- | --- |
| Host | Host/port in the request to upstream | Proxy may preserve the original Host or set the upstream host |
| X-Forwarded-Host | Original public host | Trust only from trusted proxies |
| X-Forwarded-Proto | Original scheme, typically `https` | Proxy must overwrite based on the actual client connection |
| X-Forwarded-Port | Public port, typically `443` | Prevents internal ports from leaking into redirects |
| X-Forwarded-For | Chain of client/proxy addresses | Parse according to the trusted proxy list |
| X-Forwarded-Prefix | Public path prefix in some systems | Do not assume Nexus automatically supports or uses this header |

Some platforms use RFC 7239 `Forwarded`. Configure only the header format supported by your Nexus version/proxy integration. A header's presence on a request does not prove Nexus actually reads or trusts it.

### 3.1. The Proxy Must Overwrite Client Headers

External clients can pre-populate `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Forwarded-For`. If the proxy passes those values through unmodified, an attacker can manipulate redirect URLs, source logs, or host/scheme-based decisions.

At the trust boundary:
- The edge proxy must strip or overwrite client-supplied forwarded headers.
- If multiple proxies exist, explicitly define which proxies are trusted and which headers are appended.
- Never allow clients to connect directly to upstream Nexus and inject headers themselves.
- Firewall/network policies must permit only managed proxies to call upstream.
- Test redirects and access logs with spoofed headers in staging.

Do not blindly trust every value in `X-Forwarded-For`. The header may contain multiple hops; derive the client IP using a trusted proxy list and well-defined append/overwrite rules.

## 4. Context Paths in Nexus

The context path is the path segment between the origin and application endpoints. Example:

```text
https://repo.acme.example/nexus/
                          ^^^^^^
                          context path
```

Nexus Repository can be configured to serve at root or under a context path depending on version/deployment method. Exact property names, config files, and when changes take effect must follow documentation for that Nexus version; do not copy property names from legacy guides if versions differ.

### 4.1. Two Common Models

**Model A — Nexus serves the same prefix**

Public: `https://repo.acme.example/nexus/`

Upstream: `http://nexus-internal:8081/nexus/`

The proxy passes `/nexus/...` paths through intact. Nexus is configured to serve at context path `/nexus`.

**Model B — Proxy rewrites the prefix**

Public: `https://repo.acme.example/nexus/`

Upstream: `http://nexus-internal:8081/`

The proxy strips `/nexus` before forwarding requests to Nexus's root. Response redirects and links inside bodies must still be adjusted, or Nexus must be configured with a Base URL/equivalent mechanism to emit valid public URLs. Do not assume one-way request path rewriting is enough.

Preserving the prefix is usually easier to reason about, though the final choice depends on your topology and Nexus version documentation.

### 4.2. Avoiding Double Prefixes or Missing Prefixes

Common mistakes:
- Proxy adds `/nexus` when the client URL already contains the prefix, doubling it.
- Proxy strips `/nexus` while Nexus still expects context path `/nexus`.
- Nexus redirects to `/`, dropping the prefix.
- Static assets load from `/static/...` instead of `/nexus/static/...`.
- UI API endpoints succeed while pipelines use a different base URL.

Test paths both with and without a trailing slash. The reverse proxy should handle `/nexus` to `/nexus/` redirects consistently without creating redirect loops.

## 5. How Base URL and Forwarded Headers Affect Redirects

When Nexus generates redirects, absolute URLs, or links in UI/response metadata, it needs to know the URL reachable by clients. This information comes from request/forwarded headers and Base URL settings depending on the version.

If Nexus sees an internal request `http://nexus-internal:8081` while the client used `https://repo.acme.example`, redirects may point to the wrong scheme, hostname, port, or context path.

### 5.1. Standard URL Table

| Attribute | Expected public value |
| --- | --- |
| Scheme | https |
| Host | repo.acme.example |
| Port | 443 or omitted per standard URLs |
| Context path | /nexus or / |
| Canonical URL | https://repo.acme.example/nexus/ |

If your Nexus version includes Base URL/Force Base URL or equivalent settings, use them per documentation to pin the canonical public URL when appropriate. Never enter an internal hostname/port. Whenever DNS/domain/context paths change, update and test integration links.

### 5.2. Inspecting Redirect Responses

HTTP responses may include a `Location` header. When testing, inspect:
- Status code (`301`/`302`/`303`/`307`/`308` depending on flow).
- Whether `Location` is relative or absolute.
- Whether scheme/host/port match the public origin.
- Whether the context path is accurate.
- Whether redirects form a loop.
- Whether clients forward credentials properly to the next host/path.

Do not blindly rewrite every `Location` header at the proxy with generic regexes. Redirects can carry specific path/API semantics; use documented proxy/Nexus mechanisms and test every flow.

## 6. TLS Termination and Internal Connections

| Model | Flow | Controls required |
| --- | --- | --- |
| TLS termination at proxy | Client HTTPS → proxy; proxy HTTP → Nexus | Trusted internal network, accurate forwarded proto, non-public upstream |
| TLS end-to-end/re-encryption | Client HTTPS → proxy; proxy HTTPS → Nexus | Upstream certificate, hostname/SNI, trust chain, and renewal |

TLS termination at the proxy reduces TLS overhead on upstream, though internal traffic travels in cleartext. Use it only when the internal segment is adequately protected and policy allows it. In environments requiring end-to-end encryption, enable TLS to upstream per Nexus and proxy support.

In both models:
- The public endpoint uses HTTPS with a valid certificate.
- Upstream Nexus is never exposed directly to the Internet.
- The proxy validates the upstream certificate if HTTPS is used; never disable verification.
- Synchronize system clocks for accurate logs and certificate validation.
- Certificate renewal workflows cover both public and upstream certificates.

`X-Forwarded-Proto: https` only describes the client's scheme; it does not encrypt the internal hop.

## 7. Nginx Reverse Proxy Example

Illustrative example where public `/nexus/` is preserved to an upstream Nexus also serving `/nexus/`. This is not a universal default config for every instance; adapt host/port/context path and verify instructions for your exact Nexus version.

```nginx
server {
    listen 443 ssl;
    server_name repo.acme.example;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private-key.pem;

    location = /nexus {
        return 301 https://repo.acme.example/nexus/;
    }

    location /nexus/ {
        proxy_pass http://nexus-internal:8081;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_http_version 1.1;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

In this example, `proxy_pass` has no URI suffix so the request URI is preserved according to Nginx semantics for this configuration. You must confirm the context path served by upstream Nexus. If stripping the prefix is needed, `proxy_pass` syntax and rewrites will differ; do not copy this block verbatim.

### 7.1. Points to Review

- `server_name` is the canonical public hostname.
- The TLS certificate matches the hostname and has a complete chain.
- The proxy overwrites forwarded headers.
- Do not set `X-Forwarded-Prefix` unless you have verified your Nexus version uses it.
- `proxy_read_timeout`/`proxy_send_timeout` fit large artifacts and policies.
- Upload buffering, request body sizes, and streaming are evaluated per format/client.
- The upstream port is not public.
- Access/error logs do not record credentials.

If the reverse proxy sits behind another load balancer, `$scheme`, `$host`, and `$server_port` in Nginx may reflect the prior hop rather than the original client. Establish the trust chain and configure proto/host propagation from trusted load balancers; never accept arbitrary headers unconditionally.

## 8. Configuring Context Path on Nexus

Nexus must know which context path it serves. Exact properties/files depend on version and packaging; verify installation/networking docs for your exact release. Some Nexus 3 deployments configure context paths in `nexus.properties`, but do not apply property names or restart steps from older docs if the target version differs.

Safe procedure:
1. Record the Nexus version and installation method (archive, container, orchestration).
2. Check the current context path from documentation/configs for that exact version.
3. Decide between root vs. prefix and whether the proxy preserves or rewrites the prefix.
4. Back up configs per administrative procedures.
5. Apply changes in staging.
6. Restart/redeploy as required by documentation.
7. Test UI, REST API, artifact URLs, and client protocols.
8. Roll out to production only through a change window.

Never modify runtime files or environment variables based on guessed property names. In containers, inspect mounts/config injection to avoid editing ephemeral files that vanish on redeploy.

## 9. Docker/OCI and Package Clients Have Specific Requirements

A working UI URL does not prove all clients work. Maven, npm, NuGet, PyPI, Docker/OCI, and Raw have distinct endpoints/protocols.

| Client | What to verify |
| --- | --- |
| Browser/UI | Login, static assets, navigation, and redirects |
| REST API | Base path, authentication, pagination, and absolute links |
| Maven | Repository URL, metadata/POM/JAR downloads, and redirects |
| npm | Registry URL, scope mapping, tarball URLs in metadata |
| NuGet | Service index and resource URLs in responses |
| PyPI/pip | Simple index path and artifact links |
| Docker/OCI | Registry host/port, Bearer challenge, token realm, and upload paths |
| Raw/curl | Repository path, redirects, GET/PUT, and checksums |

For Docker Registry, endpoints/ports and Bearer token realms may have separate configurations. Having the UI under a context path does not mean a Docker connector automatically operates under that same path. Verify Docker connectors/reverse proxies per Nexus Docker format guides; never force all protocols onto one URL path if the product does not support it.

### 9.1. Redirects in Package Metadata

npm, NuGet, and PyPI metadata can embed resource/tarball/package download URLs. If Nexus/the proxy advertises an internal hostname or HTTP scheme, clients can fail even after fetching the initial index/service index. Inspect URLs inside metadata and redacted logs.

## 10. Protecting the Proxy Trust Boundary

Forwarded headers influence links, redirects, and sometimes security audits/logic. Ensure:
- Only proxies on a network allowlist can connect upstream.
- Edge proxies overwrite client-sent forwarded headers.
- Nexus does not trust forwarded headers from arbitrary sources.
- The upstream port is not public.
- `Host` is validated; never allow an arbitrary `Host` to generate bogus absolute links.
- `Authorization`, `Cookie`, and tokens are never logged.
- Proxy and Nexus configuration changes are audited.

If a multi-tier CDN/WAF/load balancer exists, diagram the hops and append/overwrite policies. Never extract client IPs by guessing the first or last entry in a header chain.

## 11. Testing Redirects and Paths

### 11.1. Inspecting Response Headers

```bash
curl --head --include \
  https://repo.acme.example/nexus/
```

Inspect `Location`, `Server`, `Content-Length`, and relevant headers; omit `Cookie` and `Authorization` from reports. `HEAD` can behave differently from `GET` depending on the endpoint.

To inspect the first redirect without following it automatically:

```bash
curl --silent --show-error --dump-header - --output /dev/null \
  https://repo.acme.example/nexus
```

Use `--location` explicitly when tracing a redirect chain; record each hop to spot loops or unexpected host changes.

### 11.2. Testing Prefixes

Verify:
- `/nexus` and `/nexus/`
- UI pages and static assets
- Published REST API endpoints for your version
- Test repository artifact download URLs
- Resource/tarball URLs returned in package metadata

If the context path is root, test `/` and unprefixed endpoints accordingly. A `200` status on the login page is insufficient; verify static assets, authenticated APIs, and artifact bytes.

### 11.3. Testing Forwarded Header Spoofing

In staging, send requests with spoofed forwarded headers from a client. The reverse proxy must overwrite them so Nexus still emits redirects with the public hostname/scheme rather than reflecting the spoofed host. Confirm access logs also do not misidentify client IPs from untrusted headers.

## 12. Common Troubleshooting Scenarios

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Post-login redirects to HTTP | Wrong forwarded proto/Base URL | Proxy proto, canonical Base URL, and `Location` |
| Redirects to internal hostname | Wrong `Host`/`X-Forwarded-Host` or Base URL | Proxy headers, host validation, app config |
| Redirect drops `/nexus` | Out-of-sync context paths | Nexus context path, proxy rewrite, Base URL |
| URL becomes `/nexus/nexus/...` | Prefix added twice | `proxy_pass` URI, rewrites, and context path |
| Trailing slash/no-slash redirect loop | Conflicting proxy/app rules | `/nexus` vs `/nexus/`, `Location` per hop |
| UI missing CSS/JS | Static asset path stripped/rewritten | Browser network tab, prefix, and base URL |
| REST API 404 behind proxy | API path rewritten/wrong prefix | API context path, proxy logs, and version |
| Maven/npm metadata works, artifact 404 | Wrong resource URL | URLs in POM/packument/service index |
| Docker login 401 despite UI login working | Different Bearer challenge/connector | Registry endpoint, realm, service/scope |
| Large upload timeout/413 | Proxy body limit/buffering/timeout | Request size, buffering, timeouts, storage |
| TLS hostname mismatch | Certificate does not match public host | SAN, chain, SNI, and DNS |
| Wrong client IP in audit logs | Broken `X-Forwarded-For` chain | Trusted proxy list, append/overwrite rules |
| Spoofed host appears in `Location` | Proxy failed to overwrite header | Spoof test, host allowlist, proxy config |
| Only one node redirects incorrectly | Inconsistent proxy/backend config | Load balancer targets, config drift, node logs |

Runbook:
1. Record the redacted public URL, method, status, and `Location`.
2. Record Nexus version, context path, and proxy/load balancer chain.
3. Confirm requests reach the intended upstream.
4. Compare public origin/path with upstream origin/path.
5. Check `Host`, `X-Forwarded-Host`, `Proto`, `Port`, and `For` at the trust boundary.
6. Confirm the proxy overwrites client-sent headers.
7. Verify Base URL/context path for the Nexus version.
8. Check every redirect hop, static asset, API, and package URL.
9. Test individual protocols with Maven/npm/NuGet/Docker/Raw clients.
10. Apply changes in staging, run the test matrix, then roll out.
11. Retain redacted request IDs/logs and update the runbook.

Never fix issues by trusting arbitrary hosts, trusting all forwarded headers, or disabling TLS validation.

## 13. Safe Configuration Changes and Deployment

Before changing proxy/context path configs:
- Identify owners for Nexus, DNS, load balancer, WAF, and certificates.
- Document current URLs/paths and all client integrations.
- Save redacted proxy/Nexus configs and back them up per procedure.
- Prepare test identities and test artifacts.
- Schedule a maintenance window if restarts or DNS updates are required.
- Prepare a tested rollback config and designate who authorizes rollback.

After changes, test the UI, login/logout, REST API, package managers, Docker/OCI if used, Raw download/upload, redirects, TLS, and logs. With multiple proxy nodes, verify identical config/versions across nodes and reload in sequence.

When changing a domain/context path, update pipeline configs, webhook callback URLs, client settings, firewall allowlists, certificate SANs, monitoring probes, and operational docs. Avoid keeping two canonical URLs active longer than necessary if they cause divergent caches or token scopes.

## 14. Practice Scenarios

**Scenario A.** A user visits `https://repo.acme.example/nexus/`, logs in successfully, and gets redirected to `http://nexus-internal:8081`.

**Answer:** Nexus is seeing the upstream origin or has a wrong Base URL. Check forwarded host/proto/port, proxy overwrites, and supported Base URL settings. Verify `Location` after fixing.

**Scenario B.** The UI HTML loads, yet CSS/JS return 404.

**Answer:** Public prefix and upstream context path are out of sync. Check browser network traces, proxy path rewrites, Nexus context path, and asset links. Test `/nexus` and `/nexus/`.

**Scenario C.** Redirects become `/nexus/nexus/`.

**Answer:** The prefix is being added at both the proxy and the application. Pick a single clear path model, confirm the upstream path, and adjust rewrites/Base URL in staging.

**Scenario D.** A client sends `X-Forwarded-Proto=https` even though the connection to the proxy is actually HTTP.

**Answer:** The edge proxy must overwrite the header based on the real incoming connection. Never trust client-supplied values; run spoofing tests and inspect post-proxy logs.

**Scenario E.** Maven downloads a POM from Nexus, yet the JAR URL in the response uses an internal hostname.

**Answer:** Check resource URLs and redirect responses; inspect public Base URL, forwarded host/scheme, and proxy rewrites. Verify hashes/sources before blaming storage.

**Scenario F.** Docker login breaks after placing Nexus under `/nexus`.

**Answer:** Docker connectors/registry challenges use distinct routing. Check endpoint/port, realm/service/scope, and Docker reverse proxy guidance for your Nexus version; do not assume the UI context path applies to the registry.

**Scenario G.** Access logs record an IP injected by an attacker in a header.

**Answer:** The proxy has not enforced a trust boundary. Strip/overwrite client-supplied forwarded chains, restrict upstream access, and trust only managed proxies.

## 15. Acceptance Checklist

- [ ] Nexus version/edition and proxy topology are documented.
- [ ] Public origin, path prefix, and upstream path are clearly defined.
- [ ] Nexus context path matches how the proxy preserves or rewrites paths.
- [ ] Base URL/canonical URL matches the public HTTPS host if used by the version.
- [ ] `Host`, `X-Forwarded-Host`, `Proto`, `Port`, and `For` are handled per trust policy.
- [ ] Edge proxy overwrites spoofed client headers.
- [ ] Upstream Nexus is reachable only via authorized networks/proxies.
- [ ] TLS certificate, SAN, chain, and renewal are managed.
- [ ] Redirect `Location` uses the right scheme/host/port/path without loops or double prefixes.
- [ ] UI/static assets and REST API work under the context path.
- [ ] Maven/npm/NuGet/PyPI/Docker/Raw are tested for used protocols.
- [ ] Docker connectors/Bearer challenges are tested separately if applicable.
- [ ] Large uploads/downloads, timeouts, and body-size limits are tested.
- [ ] Logs exclude credentials and record client IPs per proxy trust rules.
- [ ] Staging tests, rollback plan, owner, and post-deploy monitoring are in place.

## 16. Conclusion

When Nexus runs behind a reverse proxy, the URL clients see can differ from the request Nexus receives upstream. Forwarded headers carry host, scheme, port, and client IP metadata; the context path defines the application prefix; Base URL and redirects determine the links/`Location` headers Nexus returns. All three layers must align with how the proxy preserves or rewrites paths.

Trust forwarded headers only from controlled proxies, overwrite client-supplied values, maintain valid TLS and hostnames, and test every repository protocol. A `200` on a UI page is not enough to prove the configuration is right: verify redirects, static assets, REST APIs, package downloads/uploads, and Docker challenges if applicable. With version-accurate configs, a staging test matrix, and a rollback plan, Nexus can be exposed reliably behind a reverse proxy without leaking internal hostnames or breaking artifact URLs.
