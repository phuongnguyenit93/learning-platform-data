# Verifying Through the Real Access Path Instead of Calling the Process Directly

An endpoint returning HTTP `200` when called directly from inside a server does not prove users can reach the application. Real requests must pass through DNS, TLS, CDN or WAF, load balancers, ingress or API gateways, service discovery, and routing policies. A single layer can be misconfigured while the underlying process remains healthy—for instance, a Pod responds cleanly on its internal IP while the production domain still points to an old load balancer, or a gateway returns `503` for lack of ready endpoints even though containers are Running.

Consequently, post-deployment verification must test **the exact access path used by real users or clients**. Direct process checks remain helpful for isolating a specific layer, yet they must be paired with end-to-end verification across real domains, protocols, proxies, and routing rules.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this practice confirms a release is not merely running as a process, but is properly resolved, secured, routed, and served along the production access path. Verification results must tie back to the release ID, artifact version, and deployment timestamp to support decisions to continue, pause, or roll back a rollout.

## 1. Direct Checks vs. Real User-Path Checks

Both approaches answer different questions.

**Direct process checks** call an endpoint or port close to the app, such as `localhost`, Pod IP, or a port-forwarded port. They confirm the process responds and aid application-level debugging.

**Real access-path checks** start from the hostname, protocol, and entry point used by clients, exercising intermediate layers and how they connect to the application version.

| Aspect | Direct process call | Through real access path |
| --- | --- | --- |
| Starting point | `localhost`, Pod IP, or internal port | Actual domain or URL used by clients |
| DNS | May be bypassed | Tested via real resolvers and records |
| TLS and certificates | May skip TLS or use different config | Verifies certificate, hostname, SNI, and trust chain on real path |
| CDN/WAF | Typically bypassed | Exercises caching, security rules, and edge policies |
| Load balancer/gateway | May be bypassed | Exercises listeners, routes, upstreams, and timeouts |
| Service discovery | May hit one Pod directly | Tests endpoint selection clients actually receive |
| Version receiving request | Usually knows exact Pod called | Verifies version selected by live routing |
| Scope of conclusion | Health of one process or layer | Serving capability across the tested access path |

Both checks complement each other. If direct calls succeed while the domain fails, the fault likely sits in DNS, TLS, edge, gateway, or service routing. If both fail, inspect the application, config, dependencies, or resources. Never rely on a single test to declare the entire system healthy or broken.

## 2. Defining the Access Path to Verify

Before writing smoke tests or synthetic checks, document the exact path clients use. A URL involves more than a hostname; it encompasses protocol, port, path, method, headers, authentication, and session behavior.

An access-path specification should capture:

- **Hostname:** public or internal domain used by clients.
- **Protocol:** HTTPS, HTTP/2, HTTP/3, gRPC, or WebSocket depending on the application.
- **Port:** typically `443` for HTTPS, though custom ports may exist.
- **Path and method:** specific endpoint along with `GET`, `POST`, `PUT`, or corresponding method.
- **Headers and auth:** `Host`, `Content-Type`, test token, tenant, or routing headers.
- **Access origin:** public Internet, VPN, corporate network, VPC, or a specific geographic region.
- **Expectations:** status code, response body, response time, release ID, and business conditions.
- **Target version:** expected version or configured canary share.

For example, checking the public status endpoint of an orders API might target:

~~~text
https://api.example.com/health/ready
~~~

Yet a health endpoint does not represent all user flows. Include at least one critical business flow—such as looking up a catalog or creating a safe test order—depending on system capabilities.

## 3. Verifying DNS from the Client's Perspective

DNS can resolve differently across resolvers, geographic regions, internal networks, and cache states. Thus, testing from a server inside the cluster does not always match what external users see.

Verify:

- The domain exists and returns matching `A` or `AAAA` records.
- `CNAME` or alias chains lead to the expected edge/load balancer hostname.
- Resolvers in the client's network return accurate results.
- Both IPv4 and IPv6 work if the domain publishes both.
- TTLs and caches do not retain stale addresses unexpectedly.
- Staging and production domains are not cross-mapped by mistake.

Useful commands:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
nslookup api.example.com
~~~

Run these from at least one vantage point resembling real clients. For multi-region services, check across required regions or ISPs. If DNS uses geo-routing or weighted records, results across locations may intentionally differ; compare against expected policy.

Changing DNS does not switch every client immediately. Resolvers, operating systems, browsers, and apps cache independently. When deployments swap edges or load balancers, account for TTLs and overlap windows where both addresses coexist.

## 4. Verifying TLS and Hostnames

Over HTTPS, clients verify certificate chains, hostnames, and validity dates. Calling a Pod directly over HTTP never validates edge TLS.

Verify:

- Certificate is valid and its SAN matches the accessed hostname.
- Certificate chain terminates at a client-trusted CA.
- SNI is handled properly when one IP serves multiple hostnames.
- Load balancer or gateway presents the right certificate for the domain.
- When TLS terminates at the edge, the edge-to-origin leg has appropriate protection.
- If using mTLS, client/service identities and trust policies are valid.
- HTTP-to-HTTPS redirects do not loop or point to the wrong hostname.

Example:

~~~bash
curl -v https://api.example.com/health/ready
~~~

Do not pass flags that skip certificate checks just to mark a check green. To inspect a specific IP while preserving hostname and SNI, use:

~~~bash
curl --resolve api.example.com:443:203.0.113.20 https://api.example.com/health/ready
~~~

This forces the connection to the specified IP while keeping the URL's hostname, so `curl` still sends SNI and verifies the certificate against `api.example.com`. Because it bypasses standard DNS resolution, treat it as a test isolating a specific edge/IP—not a replacement for live resolver checks.

The address `203.0.113.20` is from a documentation-reserved range. In real tests, use only authorized IPs designated for your environment.

## 5. Verifying CDN, WAF, and Load Balancers

Beyond DNS and TLS, requests may traverse a CDN, WAF, or load balancer. A clean response at the origin does not prove the edge forwards traffic properly.

### CDN and Caching

Verify:

- Cache hits/misses align with content types.
- Updated HTML references the right asset versions.
- Cache invalidation or content-hashed assets are in effect.
- Personalized or sensitive responses are never publicly cached.
- Headers such as `Cache-Control`, `Age`, and `ETag` match policy.
- Origins point accurately and no longer target legacy environments.

A classic frontend release bug serves new HTML paired with cached old JavaScript, or vice versa—causing runtime errors despite healthy APIs and containers. Checks must validate both the root document and its referenced assets.

### WAF and Protection Policies

A WAF can block valid requests due to overly broad rules, new payload formats, or unallowlisted headers. Check WAF events/logs, rule IDs, and allow/block/challenge actions.

Never disable a WAF or bypass security policies merely to make smoke tests pass. When testing rule changes, test within approved scope using safe cases and clearly identified test sources.

### Load Balancers

Verify:

- Listeners and ports are active.
- Certificates and TLS policies are accurate.
- Target groups/backend pools contain healthy endpoints.
- Health checks probe the right path, port, and protocol.
- Timeouts, idle timeouts, and connection draining match requirements.
- Routing rules select the right gateway or backend.
- No unexpected stale targets remain post-rollout.

Load balancer health checks may run from a different network or source than clients. A backend can show healthy to health checkers yet remain unreachable to users due to DNS, firewalls, or edge policies. Validate both health status and live domain requests.

## 6. Verifying Ingress, Gateways, and Service Routing

Once requests reach the gateway, verify routing rules by hostname, path, method, header, or tenant.

Common bugs:

- Host rule fails to match the domain sent by clients.
- Path rewrites alter the path seen by backends unexpectedly.
- Gateway points to an old Service or wrong namespace.
- Upstream port mismatches `containerPort` or Service `targetPort`.
- Auth headers or forwarded headers are stripped or overwritten improperly.
- Gateway timeouts are shorter than legitimate processing durations.
- Gateway holds new routes that haven't synced or been reconciled by the controller.

In Kubernetes, cross-check Ingress/Gateway, Service, EndpointSlice, and Pod states. A Running Pod does not guarantee traffic reaches it: the Pod must match a Service or route, publish valid endpoints, and pass readiness.

Helpful commands:

~~~bash
kubectl get ingress,service,endpointslice -A
kubectl describe ingress orders-api
kubectl get pods -n orders -l app=orders-api -o wide
kubectl get endpointslice -n orders -l kubernetes.io/service-name=orders-api
~~~

Adapt commands and namespaces to your cluster. Never infer health from a single object; check inbound rules, Service selectors, published endpoints, and network policies together.

## 7. Verifying the Intended Application Version Receives Requests

During rollouts, multiple versions may run simultaneously. A request through the domain could hit `v1` or `v2` depending on routing policy. Smoke tests must confirm which version actually served the request.

Applications can expose safe metadata such as:

- Release ID.
- Build ID or product version.
- Shortened artifact digest or internal lookup identifier.
- Serving region or cell if permitted publicly.

Metadata can appear in logs, traces, or diagnostic response headers. Never expose internal commit hashes, infrastructure hostnames, secrets, internal file paths, or unnecessary security details in public responses.

Example internal diagnostic headers:

~~~text
X-Release-Id: orders-api-prod-2026-12-02-021
X-App-Version: 2.8.1
~~~

If headers cannot be added, use a protected metadata endpoint or correlate trace IDs with application logs. What matters is linking the edge request directly to the workload that processed it.

### Canaries and Traffic Splitting

If the gateway splits traffic 95% to `v1` and 5% to `v2`, a single call can hit either version. One smoke test does not prove both backends work. Ensure you:

- Send enough controlled requests to observe both pools where policy allows.
- Use dedicated canary header/cookie routing when targeted verification is needed.
- Inspect error rates and latency segmented by release ID.
- Monitor both new requests and long-lived connections pinned to old backends.
- Confirm actual routing weights match configuration.

Do not treat a handful of successful requests as sole justification to expand a canary. Observe over sufficient time, volume, and core business paths.

## 8. Smoke Tests and Synthetic Transactions

Smoke tests are brief checks confirming critical capabilities work after deployment. Synthetic transactions simulate user behavior over the real access path, running on a schedule or after each release.

A layered test suite covers:

| Check level | Example | What it verifies |
| --- | --- | --- |
| Availability | `GET` health endpoint via domain | DNS, TLS, and access path to endpoint work |
| API contract | Call read endpoint checking response schema | Gateway routes and API contract match |
| Authentication | Obtain test-identity token and call API | Auth flow and baseline permissions work |
| Business flow | Look up catalog or create safe test transaction | Core components integrate properly |
| Frontend | Load page, assets, and run core action | CDN/cache and web app are consistent |
| Multi-region | Run identical checks from selected locations | Regional reachability and geo-routing |

### Choosing Safe Test Transactions

When verifying write operations like creating orders, payments, or profile updates, establish strict test safeguards:

- Use approved test tenants or test accounts.
- Tag test-generated data with unique markers.
- Never use real payment methods or trigger real external notifications unintentionally.
- Rely on sandbox APIs, dry-run modes, or automated cleanup procedures.
- Make operations safely repeatable or supply idempotency keys.
- Record correlation IDs and outcomes without logging payment details or secrets.

Never execute destructive or financially impactful transactions in production merely to verify a release. Without safe synthetic mechanisms, stick to read checks or production-equivalent test environments.

## 9. Verifying Frontend and Static Assets

For web applications, checking that the domain returns HTML is insufficient. HTML can reference mismatched JavaScript bundles, CSS, fonts, or API endpoints.

Verify:

- HTML returns the expected build/release.
- Referenced assets load cleanly with matching content hashes.
- No critical JavaScript errors occur during app initialization.
- API base URLs and endpoints point to the right environment.
- Cookie domains, `SameSite`, `Secure`, and CORS policies match.
- Login redirects and OAuth callbacks do not point to staging or legacy domains.
- Caching never mixes new HTML with old assets or vice versa.

For SPAs, a `200` status on any path may simply be a fallback returning `index.html`. Check actual content and runtime behavior, not status codes alone. For SSR apps, inspect both initial server responses and subsequent client API calls.

## 10. Checking from Multiple Locations and Client Types

Access paths vary across locations and clients:

- Internet users traverse public DNS and public edges.
- Employees connect through corporate VPNs or proxies.
- Internal workloads use private DNS and internal load balancers.
- Mobile clients run separate DNS resolvers, TLS stacks, and caches.
- Partners call APIs via IP allowlists, private links, or dedicated interconnects.

Do not assume a check from one cluster Pod represents all clients. Pick vantage points matching key user segments, testing both public and private paths when both exist.

If a domain publishes `A` and `AAAA`, verify both IPv4 and IPv6. Across multiple regions or edge POPs, monitor per location to catch region-specific faults. Keep test rates and load low to avoid stressing production.

## 11. Linking Results to Releases and Observability

A smoke test result is useful only when tied to which release was checked, along which path, and at what time.

Release verification records should capture:

- Release ID and artifact digest.
- Config revision and target environment.
- Tested URL, method, and access path.
- Source location or network of the check.
- Timestamp, correlation/trace ID, and serving version.
- Status code, content assertions, and latency.
- DNS/TLS/edge/gateway check outcomes where applicable.
- Synthetic transaction outcomes and test-data status.
- Decision: proceed with rollout, hold, stop, or roll back.

Never store tokens, session cookies, passwords, private keys, or sensitive request bodies in verification records. Apply redaction in test runners, log collectors, and tracing pipelines.

### Metrics to Monitor

- Request success and error rates per endpoint.
- p50, p95, and p99 latency.
- `4xx`/`5xx` counts broken down by edge, gateway, and backend.
- DNS resolution failures and TLS handshake errors.
- Cache hit ratios and origin errors.
- Healthy backend counts, ready endpoints, and per-version replicas.
- Canary traffic share by release ID.
- Synthetic transaction success rate.
- Timeouts, retries, and connection resets.

Distinguish invalid client requests from service failures. For instance, `401` is expected if a test omits a token; `404` suggests a wrong path; `503` points to gateways and endpoints; `504` points to timeouts or slow dependencies. Evaluate status codes alongside response bodies, headers, and API contracts.

## 12. Post-Deployment Verification Workflow

A practical sequence:

1. **Lock target release:** record release ID, artifact digest, config revision, and target.
2. **Confirm entry path:** identify domain, DNS resolver, protocol, edge, gateway, and expected route.
3. **Check DNS and TLS:** resolve from client vantage points; validate certificate and hostname.
4. **Send requests through the real domain:** do not bypass CDN, WAF, load balancer, or gateway.
5. **Inspect responses:** status, schema, headers, redirects, caching, and content must match contracts.
6. **Identify serving backend:** correlate trace/correlation IDs to the release ID or version that processed the call.
7. **Run business smoke tests:** use safe, identifiable, cleanable transactions.
8. **Compare telemetry:** review errors, latency, backend health, readiness, and canary ratios.
9. **Check required vantage points:** public/private, IPv4/IPv6, or regions matching service scope.
10. **Make release decision:** expand rollout only when mandatory gates pass; otherwise stop, investigate, and execute recovery plans.

~~~mermaid
flowchart TD
    A["Release ID and digest identified"] --> B["Select real URL and vantage point"]
    B --> C["Check DNS"]
    C --> D["Check TLS and hostname"]
    D --> E["Send request via edge and gateway"]
    E --> F["Verify response and cache"]
    F --> G["Correlate trace with backend/version"]
    G --> H["Run safe business smoke test"]
    H --> I["Evaluate errors, latency, and routing"]
    I --> J{"Release gates met?"}
    J -- "Yes" --> K["Continue rollout"]
    J -- "No" --> L["Stop rollout and investigate/recover"]
~~~

## 13. Isolating Failures When Direct Calls Succeed Yet Domain Fails

This pattern shows the process answers locally while an upstream layer misbehaves. Isolate systematically:

| Observation | Next check |
| --- | --- |
| DNS returns wrong IP | Resolver, records, TTL, split-horizon DNS, geo-routing |
| DNS right, TLS fails | Certificate, SAN, SNI, trust chain, TLS termination |
| TLS passes, returns `403` | WAF, auth, allowlists, edge policies |
| Returns `404` | Host/path rules, rewrites, routes, backend mapping |
| Returns `502` | Gateway unable to reach upstream, wrong port or protocol |
| Returns `503` | No healthy/ready backends, empty target group or endpoints |
| Returns `504` | Proxy, backend, or dependency timeout |
| Response succeeds with stale content | CDN cache, browser cache, asset version, or old origin |
| Valid response from wrong version | Traffic weights, sticky sessions, connection reuse, endpoint selection |
| Fails in one region only | DNS geo-routing, edge POP, regional origin, network path |

Compare three probes:

1. Call the app directly inside the Pod or host.
2. Call through the internal Service or internal gateway.
3. Call through the client-facing domain.

If 1 passes and 2 fails, inspect the Service, selector, endpoints, network policies, and internal gateway. If 1 and 2 pass while 3 fails, focus on DNS, TLS, edge, WAF, public load balancer, and external routes. This narrows the search without replacing per-layer logs and traces.

## 14. Example: Verifying an `orders` API Canary

A new release of the `orders` API deploys as a canary. The gateway shifts a small slice of traffic to `v2`, keeping the rest on `v1`. `v2` Pods pass readiness probes and respond accurately when called directly inside the cluster.

The deployment team verifies via the real domain:

1. DNS for `api.example.com` returns the expected edge IP.
2. TLS certificate validates for `api.example.com`.
3. WAF permits test requests without new rules blocking paths.
4. Gateway receives requests and routes to the `orders` API.
5. Internal response headers or trace metadata distinguish `v1`- vs. `v2`-served requests.
6. Read smoke tests for orders succeed on both versions.
7. Synthetic transactions create a test order in a test tenant and verify stored data.
8. Dashboards show `v2` error rates and p95/p99 latency within thresholds.

During checks, one request returns `503`. `v2` Pods remain Ready and answer direct calls. Traces reveal the gateway picked an old upstream that had been removed from the Pod group yet lingered in temporary backend config. The team pauses canary weight expansion, updates routes/endpoints, and reruns domain checks. Only after new requests hit valid endpoints and telemetry stabilizes does the rollout proceed.

This demonstrates that Pod readiness is necessary yet insufficient; the real access path depends equally on gateway config, backend states, and live routing updates.

## 15. Common Mistakes

**Calling only `localhost` or Pod IPs:** skips DNS, TLS, CDN, WAF, and gateways. Use direct calls for app debugging, then validate through the real client URL.

**Using `port-forward` to declare production reachable:** `port-forward` opens a bypass tunnel skipping network and routing layers; it never mirrors the user path.

**Checking only HTTP `200`:** a `200` can wrap an error page, stale cache, or wrong version. Validate schema, content, headers, release ID, and latency.

**Skipping TLS verification:** strips away server identity checks. Keep certificate validation active during official verification.

**Sending a single canary request:** that call can land on the old version by chance. Verify serving version and observe enough requests per routing policy.

**Relying solely on health endpoints:** health endpoints do not validate business flows, frontend assets, auth, or end-to-end dependencies.

**Running impactful live transactions on production:** synthetic checks must use safe test data, test accounts, idempotency, and cleanup.

**Testing only from one internal network:** Internet, VPN, mobile, or remote-region users cross different DNS, edges, and policies.

**Failing to link results to release IDs:** during rapid consecutive releases, unlabelled logs obscure which version passed verification.

## 16. Real Access-Path Verification Checklist

- [ ] Real URL, hostname, method, path, protocol, and client vantage points are defined.
- [ ] DNS resolves to accurate addresses from target resolvers and vantage points.
- [ ] IPv4/IPv6 and required regions have been verified.
- [ ] TLS certificate, hostname, SNI, and trust chain are valid.
- [ ] CDN caching, asset versions, and origin mappings are accurate.
- [ ] WAF permits valid requests while keeping security rules active.
- [ ] Load balancer and gateway show healthy backends and routes.
- [ ] Service discovery and endpoints include only eligible instances.
- [ ] Responses match expected status, schema, content, redirects, and cache policy.
- [ ] Serving version is confirmed via release ID or trace correlation.
- [ ] Smoke tests cover core capabilities without unintended business impact.
- [ ] Latency, error rate, backend health, and canary shares stay within thresholds.
- [ ] Results are linked to artifact digest, config revision, and release record.
- [ ] Rollout stop criteria and recovery plans are ready if checks fail.

## Conclusion

Direct process checks validate only one slice of the system. Reliable verification exercises real hostnames, DNS, TLS, edge layers, load balancers, gateways, and live routing to confirm users reach the right application version. Combining end-to-end checks with per-layer diagnostics, safe business smoke tests, traces, and release metadata separates app faults from access-path faults. Measuring results along the real user path and binding them to concrete releases gives deployment teams clear grounds to advance rollouts—or halt and recover.
