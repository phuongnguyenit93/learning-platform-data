# New Version Works on Direct Calls Yet Users Still Encounter Errors

A new application version may respond successfully when an engineer calls a Pod or instance directly, yet users still receive errors through the production domain. These two outcomes do not contradict each other: they travel through different processing paths.

Direct calls typically bypass part or all of the components sitting in front of the workload, such as DNS, CDN, WAF, load balancers, ingress, API gateways, service meshes, edge authentication, host/path routing, session affinity, and caches. Real users must traverse that full chain, with their own headers, cookies, tokens, DNS resolvers, and network paths. Therefore, a passing direct test only proves a portion of the system works.

When encountering this situation, teams must trace the exact request path users take, pinpoint the first component behaving differently from the direct test, and inspect configuration, version, routing, and policies at that point. Neither conclude the app is healthy from a single call to a Pod, nor roll back immediately without knowing whether the fault lies in edge, gateway, service discovery, or workload.

In module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this lesson helps teams resolve post-release incidents where direct tests pass while user experience fails. The focus is comparing both paths using the exact same request context, using telemetry to isolate the failing layer, and re-verifying via external transactions after fixing.

## 1. Why a passing direct call does not prove users can reach the service

A direct call to a Pod might look like this:

~~~text
Engineer / debug container
        |
        v
Pod IP :8080
        |
        v
Application process
~~~

Meanwhile, a production request may travel through:

~~~text
Browser / Mobile client
        |
        v
DNS resolver
        |
        v
CDN / WAF / DDoS protection
        |
        v
External Load Balancer
        |
        v
Ingress / API Gateway
        |
        v
Service Mesh / Internal Load Balancer
        |
        v
Kubernetes Service / EndpointSlice
        |
        v
Application Pod
        |
        v
Downstream dependencies
~~~

A direct test may skip TLS termination, host-based routing, path rewrites, authentication, rate limiting, cookies, header forwarding, or a specific backend pool. It may also run inside the cluster and thus avoid the firewalls, DNS, or network policies external users hit.

A passing direct call only proves that:

- The process can accept requests at the called address and port.
- The tested route can process that specific request.
- Dependencies invoked during that test responded adequately.
- Connectivity exists from the test origin to the Pod.

It does not prove that the production domain resolves properly, certificates are valid, the gateway picks the right backend, tokens/cookies are accepted, every replica is healthy, or responses can return to the client.

## 2. Map the actual request path before changing configuration

The first step is documenting the path of a failing request. Do not start by editing Services, Ingresses, or DNS based on guesses.

Record:

- Client type: browser, mobile app, partner API, or batch caller.
- Domain, scheme, port, and path requested.
- DNS resolver and resolution result.
- Whether CDN/WAF or proxies sit in the path.
- Load balancer, listener, and target group.
- Ingress class, gateway route, and host/path rules.
- Service name, port, `targetPort`, and EndpointSlice.
- Service mesh sidecars, virtual services, or destination rules.
- Pod, container, application port, and version.
- Dependencies called during the request.
- Response transformations along the return path.

The actual path can differ by region, client network, tenant, cookie, or header. One user may land on edge location A, while an on-call engineer testing over VPN goes through edge location B.

If the architecture branches, map each affected client group or region separately. The goal is identifying which components the direct test bypassed.

## 3. Pinpoint the exact symptom users experience

The phrase "users still get errors" must be translated into testable observations.

Collect:

- Exact URL and user action.
- Timestamp, timezone, and region.
- HTTP status or displayed error code.
- Response body stripped of sensitive data.
- Request ID, trace ID, or correlation ID.
- Browser/app version and device type if relevant.
- Tenant, account segment, or cohort.
- Whether errors hit all users or a specific subset.
- Whether errors are continuous or intermittent.
- Any differences across GET, POST, or other routes.
- Whether pages load yet asset/API calls fail, or connections fail upfront.

Distinguish symptoms:

- DNS lookup failure.
- TCP connection timeout or reset.
- TLS handshake/certificate error.
- Wrong HTTP 301/302 redirect.
- HTTP 401/403 from authentication or authorization.
- HTTP 404 from routing/path or backend.
- HTTP 429 from rate limiting.
- HTTP 502/503/504 from gateway or upstream.
- HTTP 200 with incorrect content or business outcome.
- Page loads yet asset/API calls fail.
- Only certain requests fail due to routing to one replica.

Each error class suggests a different layer to investigate. Status codes serve as initial evidence, not definitive conclusions about root cause.

## 4. Compare the same request across both paths

Comparison yields the highest value when direct and user-path tests share the same route, method, valid payload, identity, headers, and close timestamps.

If the direct test hits `GET /health` while users call `POST /checkout`, the two tests are not equivalent. If the direct test omits an `Authorization` header while production requires an OAuth token, results cannot be compared directly either.

Keep a comparison matrix:

| Attribute | Direct test | User-path test |
|---|---|---|
| Host | Pod IP or service DNS | Production domain |
| Scheme | Internal HTTP or HTTPS | HTTPS via edge |
| Path/method | Tested route | Route users actually call |
| Identity | Debug identity or none | Real user/service identity |
| Headers | Often minimal | Forwarded/auth/cookie headers |
| Network origin | Inside cluster/VPN | Internet, mobile, or partner network |
| Backend | Often pins a single Pod | Chosen by gateway/load balancer |
| Version | Designated Pod | Actual replicas receiving traffic |
| Cache | Usually bypassed | CDN, gateway, or app caches |
| Routing | Skips certain rules | Full host/path/weight/session rules |

Do not copy tokens, cookies, or personal data into public tickets or logs. If reproducing with real identities is required, use test accounts and approved secret handling.

## 5. Investigate from the outside in

A systematic approach checks components in the order users traverse them:

1. DNS and public endpoints.
2. CDN, WAF, and edge protection layers.
3. Load balancers and listeners.
4. Ingress or API gateway.
5. TLS, authentication, authorization, and request transformations.
6. Service mesh or internal proxies.
7. Services, EndpointSlices, and backend selection.
8. Pod readiness, application routes, and replica consistency.
9. Dependencies and business data.
10. Response return path to the client.

At each layer, determine whether the request arrived, which rules applied, which upstream was picked, and where the response originated. If an outer layer lacks logs, use access logs, traces, or metrics to narrow scope before digging deeper.

~~~mermaid
flowchart TD
    A["Users report errors"] --> B["Reproduce via production domain"]
    B --> C["Check DNS / CDN / WAF"]
    C --> D["Check Load Balancer"]
    D --> E["Check Ingress / Gateway / TLS / Auth"]
    E --> F["Check Mesh / Service / Endpoints"]
    F --> G["Check Pod / Version / Readiness"]
    G --> H["Check Dependencies and business logic"]
    H --> I["Correlate traces, request IDs, and responses"]
    I --> J["Identify first diverging layer"]
    J --> K["Apply scoped fix and verify outside-in"]
~~~

Do not skip layers simply because they "did not change in this release." An older config can become incompatible with routes or headers introduced by the new version.

## 6. DNS and public endpoints

Direct calls to Pods bypass public DNS. If users cannot reach the system at all, check the domain first.

Questions to answer:

- What IP or CNAME does the domain resolve to?
- Do results differ across user resolvers, public resolvers, and internal resolvers?
- Do A/AAAA records point to the expected endpoint?
- Is the CNAME chain valid without loops?
- Are TTLs and resolver caches holding stale values?
- Which regions or edge locations are affected?
- Were any DNS changes made near deploy time?
- Did health-based DNS routing drop an endpoint unexpectedly?

Run commands from an appropriate environment:

~~~bash
dig +short app.example.com
dig app.example.com
nslookup app.example.com
~~~

Results from an on-call laptop do not represent all resolvers. When errors hit only one ISP, country, or region, test from matching vantage points or probes.

If DNS recently changed, some clients may still cache old records during TTL expiry. Avoid flipping DNS records repeatedly, which makes behavior harder to predict. Record before/after values and expected propagation windows.

## 7. CDN and WAF may process requests differently from Pods

CDNs may cache responses, serve edge assets, or forward requests to origins. WAFs may block requests based on rules, headers, bodies, IP reputation, or rate.

Possible failures:

- CDN still serves cached HTML or JavaScript from an older release.
- New assets load alongside old HTML or vice versa.
- Origin hostname or port is misconfigured.
- Cache key omits a required header or query parameter.
- WAF blocks new payloads due to body-inspection rules.
- Large request bodies exceed edge limits.
- WAF blocks only certain IPs, user agents, or regions.
- CDN sends a different `Host` header than the origin expects.
- Cache was not purged after release.
- Edge rule rollouts are out of sync across locations.

Inspect response headers such as `Age`, `Via`, `X-Cache`, or provider-specific diagnostic headers where available. Do not rely on a single header since names and semantics vary by platform.

When testing the origin directly, use authorized mechanisms to target the origin while keeping matching `Host`/SNI. Do not alter production DNS merely to test.

## 8. Load balancers and target health

A load balancer may accept requests yet pick unhealthy targets or hold a target pool mixing old and new versions.

Check:

- Are listeners and ports accurate?
- Do host/path rules select the right target group?
- Does target health reflect true readiness?
- Are health check paths and expected status codes accurate?
- Are timeouts and connection draining appropriate?
- Do old targets remain in the pool?
- Are new targets unregistered or failing health checks?
- Do security groups/firewalls permit health checkers to reach targets?
- Is cross-zone routing or zone capacity skewed?
- Do TLS termination and backend protocols align?

A target may return 200 on `/health` while failing business routes. Health checks should measure minimal serving conditions, while smoke tests validate critical behaviors.

If the load balancer marks targets healthy too early, real traffic can hit Pods before caches, connection pools, or dependency initializations finish. Review the startup/readiness contract.

## 9. Ingress and API gateway: host, path, method, and rewrite

Ingress or API gateways are often where direct calls and user paths diverge most sharply. Gateways select routes by host, path, method, headers, or query parameters.

Check:

- Does the host rule match the domain users call?
- Is the path prefix accurate?
- Does path rewriting strip or prepend segments unexpectedly?
- Does a trailing slash affect route matching?
- Is the HTTP method permitted?
- Is header forwarding complete?
- Are request body size limits appropriate?
- Are timeout and retry policies suitable?
- Do upstream service/port references point to the right target?
- Does route precedence let a broader rule catch requests first?
- Do multiple ingress controllers or gateway classes coexist?

For example, a gateway routes `/api/orders/*` to `orders-api` while rewriting the path to `/orders/*`, whereas the new app version only registers `/api/orders/*`. Direct Pod calls to `/api/orders` succeed; through the gateway, requests get 404 because the path was altered.

Inspect both rendered route configs and actual routes loaded by the controller. A valid manifest does not prove the gateway converged to that configuration.

## 10. TLS, SNI, and certificates

Internal direct calls may use plain HTTP or TLS with hostnames differing from the public domain. HTTPS users must complete TLS handshakes at the CDN, load balancer, gateway, or Pod.

Check:

- Does the certificate cover the domain/SAN?
- Is the certificate valid and the chain complete?
- Does SNI match the hostname sent by the client?
- Does the gateway select the right certificate per host?
- Are TLS versions and ciphers compatible with clients?
- Where does TLS terminate and what is the backend protocol?
- If re-encrypting, is the upstream certificate trusted/verified?
- Does mTLS require a client certificate?
- Has the trust bundle updated across all replicas/gateways?

You can inspect via:

~~~bash
openssl s_client -connect app.example.com:443 -servername app.example.com -showcerts
~~~

This command shows the certificate chain and TLS negotiation. It does not replace testing from real browsers or clients when proxies, certificate pinning, or custom trust stores exist.

If only a subset of clients fails, examine OS/browser trust stores, certificate pinning, corporate proxies, or TLS inspection.

## 11. Authentication, authorization, and header forwarding

Direct tests may run from a debug container with elevated internal privileges, while users traverse OAuth, sessions, or API keys.

Check:

- Does the token have the expected issuer, audience, scopes, and validity window?
- Does the gateway forward the `Authorization` header to the backend?
- Are headers stripped or overwritten by a proxy?
- Do cookies set proper `Domain`, `Path`, `Secure`, and `SameSite` attributes?
- Do redirect URIs match the production domain?
- Does clock skew cause tokens to look not-yet-valid or expired?
- Do authorization policies differ between public and internal routes?
- Are gateway-forwarded principals trusted and verified?
- Does the new version require new scopes or claims?
- Are CORS preflight requests blocked?

401 usually suggests failed authentication; 403 usually suggests an identified caller lacking permission. However, gateways or WAFs can also emit these statuses. Pinpoint which component issued the response via access logs and traces.

Never trust client-supplied identity headers. When a gateway forwards identity headers, ensure it strips identically named headers from incoming client requests before injecting verified values.

## 12. Cookies, session affinity, and cross-replica state

Some failures occur only after login or across multi-request flows. Direct tests often carry no cookies or hit a single Pod.

Check:

- Are session cookies issued for the right domain/path?
- Do cookies carry `Secure`/`SameSite` aligned with redirect flows?
- Does the gateway preserve cookies across redirects?
- Does sticky session routing pin users to a faulty replica?
- Is the session store shared across replicas?
- Did the new version change session serialization format?
- Can both versions read sessions written by the other?
- Are session keys or encryption keys uniform?
- Do WebSockets or long-lived connections stay connected to old backends?

If sessions reside solely in Pod memory, load balancing can send the next request to a different Pod that lacks the session. Repeated direct calls to one Pod never reveal this issue.

During rolling deployments, old and new versions must keep session formats compatible or adopt planned session versioning. Avoid abrupt format changes while active user sessions exist.

## 13. Caching can serve stale versions or bad data to users

Caching exists across multiple layers:

- Browser cache.
- CDN/edge cache.
- API gateway cache.
- Reverse proxy cache.
- Application cache.
- Redis or distributed cache.
- DNS cache.
- Service discovery cache.

A direct call to a Pod typically skips multiple caches. Users may receive stale HTML pointing to new assets, new JavaScript calling old APIs, or cached responses lacking fields expected by new code.

Check:

- Does the cache key include host, path, query, and required headers?
- Are `Cache-Control`, `ETag`, `Last-Modified`, and `Vary` accurate?
- Is there a purge or content-hashed asset strategy?
- Do TTLs fit the pace of changes?
- Does caching bleed data across tenants or users?
- Are cache schemas compatible across old and new versions?
- Has cache invalidation finished across all edge locations?

Prefer content-hashed asset filenames with long-lived caching for immutable content. For rapidly changing HTML or API responses, enforce suitable cache policies. Avoid reflexively purging the entire production cache, which can trigger thundering herds and spike backend load.

## 14. Service, EndpointSlice, and backend selection

If requests reach the cluster yet miss the intended Pods, inspect Services and endpoints.

In Kubernetes, inspect:

~~~bash
kubectl get svc -n commerce orders-api -o yaml
kubectl get endpointslice -n commerce -l kubernetes.io/service-name=orders-api
kubectl get pods -n commerce -l app=orders-api -o wide
~~~

Verify:

- Service selector matches the new Pod labels.
- `targetPort` maps to the correct container port.
- EndpointSlice lists the expected Pods.
- Pods hold the `Ready` condition.
- Terminating Pods are not still receiving traffic.
- Readiness gates or service mesh policies do not exclude endpoints.
- No duplicate Services exist under different namespaces.
- Service DNS resolves to the intended Service.

A label mismatch can leave a Service pointing to old endpoints or none at all. Direct calls to the new Pod still succeed because they bypass the Service selector.

## 15. Readiness and health checks must reflect serving capability

Liveness, readiness, and startup probes serve distinct roles:

- Startup probe gives the application time to boot.
- Readiness determines whether a Pod should receive traffic.
- Liveness determines whether a process needs restarting.

If readiness only checks that the process is alive, Pods enter endpoints before loading config, connecting to mandatory dependencies, or becoming truly ready for real requests.

Conversely, tying readiness to an optional dependency can yank all Pods from the Service even when most requests could still succeed.

Identify mandatory dependencies per flow. Probes should be fast, bounded by timeouts, side-effect free, and low overhead. Load balancer, gateway, and Kubernetes health checks may hit different paths or use different semantics; ensure they do not conflict.

## 16. Certain new replicas may fail even when direct tests succeed

Direct tests typically target one specific Pod. Production load balancers distribute requests across replicas that may differ in state or config.

Common causes:

- Rollout is incomplete; some Pods still run the old version.
- New Pods spun up with different configs or secrets.
- One node failed to pull the exact image digest.
- One replica is missing an environment variable.
- ConfigMap/Secret volumes have not propagated everywhere.
- One Pod hits DNS or network path errors.
- One node has clock skew.
- One replica holds an expired certificate.
- Two ReplicaSets unexpectedly receive traffic concurrently.

Inspect all replicas for version, image digest, config revision, and readiness—not just a single representative Pod.

Filter logs by Pod name and version to spot replica-specific bugs. If the gateway logs upstream selection, correlate failing requests with the chosen backend.

## 17. Version skew and mixed-version routing

During rolling deployments, old and new versions coexist. If gateway or service routing updates out of sync, requests can cross incompatible versions.

Examples:

- New gateway injects headers old backends do not understand.
- New backends require headers old gateways do not forward.
- New API responses break frontends cached on the CDN.
- New producers emit events old consumers cannot process.
- Service mesh subsets point to wrong labels or destinations.
- Sticky sessions pin users to old backends after new frontends load.

Maintain a compatibility matrix across clients, edge configs, gateways, frontends, backends, and dependencies. When frontend and backend deploy independently, API contracts must support coexisting version combinations.

Never assume every user request hits a single uniform version.

## 18. Service mesh, sidecars, and proxies

A service mesh inserts routing and security layers between Services and Pods. Direct calls to the application container bypass sidecars, while production traffic traverses the proxy.

Check:

- Has the sidecar been injected into new Pods?
- Is the proxy ready before the application receives traffic?
- Do `DestinationRule`s or subsets select the right version labels?
- Do `VirtualService` route weights or header matches behave properly?
- Are mTLS modes compatible between source and destination?
- Do `AuthorizationPolicy` rules allow the new principal?
- Do retries, timeouts, or circuit breakers alter behavior?
- Does the proxy hold updated cluster/endpoint tables?
- Are sidecar and control plane versions compatible?

Calling `localhost` on the app port does not exercise the proxy path. Test through the Service or sidecar path per architecture and inspect proxy access logs/metrics.

## 19. Network policies and firewalls by actual source

A Pod may reach dependencies directly within its namespace while requests coming from a gateway or ingress controller are blocked.

Identify the actual source identity of the connection. After NAT, proxies, or a service mesh, the source IP may differ from the original client or Pod IP.

Check:

- Which `NetworkPolicy` ingress/egress rules apply to the Pods?
- Firewalls/security groups between subnets or nodes.
- Gateway egress to the Service.
- DNS resolver reachability.
- Service mesh mTLS and authorization.
- Mandatory egress gateways or proxies.
- Network ACLs and route tables.
- IP allowlists on external dependencies.

Do not open the entire network just to test. Identify exact source, destination, protocol, and port, then craft minimal rules. If policies changed alongside the release, correlate policy revisions with error onset.

## 20. Request transformations, forwarded headers, and client behavior

Proxies can add, strip, or rewrite headers. Applications rely on those values to construct redirect URLs, detect schemes, or authenticate requests.

Frequently involved headers:

- `Host`.
- `X-Forwarded-For`.
- `X-Forwarded-Host`.
- `X-Forwarded-Proto`.
- `Forwarded`.
- `Authorization`.
- `Cookie`.
- `Content-Type`.
- `Content-Length`.
- `Traceparent` or correlation IDs.

If `X-Forwarded-Proto` is wrong, apps may redirect HTTPS users back to HTTP. If `Host` changes, callback URLs or cookie domains break. If `X-Forwarded-For` is trusted from untrusted sources, audit IPs become spoofable.

Configure an explicit trusted proxy list. Never trust arbitrary forwarded headers from the Internet. Gateways must normalize and overwrite sensitive client-supplied headers before forwarding.

Additionally, browsers enforce CORS, CSP, mixed content, and cookie policies. Running `curl` skips browser enforcement, so a passing `curl` call does not ensure the web page works.

## 21. Rate limiting, timeouts, and retries across multiple layers

A request may be rate-limited or timed out at the CDN, gateway, mesh, load balancer, or application. Each layer maintains its own timeouts and retries.

Check:

- Is the rate-limit key scoped by IP, token, user, or tenant?
- Do retries trigger duplicate requests or amplify load?
- Is the gateway timeout shorter than valid processing durations?
- Upstream connect timeouts vs. response timeouts.
- Is the client timeout lower than the gateway timeout?
- Retry budgets and backoff behavior.
- Are circuit breakers tripping only on specific upstreams?
- Request body/response size limits.
- Concurrent connection limits.

A new version may run slightly slower, hitting gateway timeouts before finishing. Direct calls inside the cluster have looser timeouts and still pass.

Avoid blindly bumping timeouts across every layer. Pinpoint which layer cuts off the request, measure actual dependency latency, and check whether retries duplicate side effects.

## 22. Dependencies and business flows present only on the user path

A health endpoint rarely executes full business workflows. Users call APIs touching databases, caches, payment providers, object storage, or event brokers, whereas direct health checks simply return 200.

Check:

- Which dependencies each route calls.
- Whether dependency endpoints differ by environment.
- Credentials/identities on real requests.
- Connection pools and quotas.
- Retries, timeouts, and circuit breakers.
- Schema/data compatibility.
- Queue publishing and consumer lag.
- Whether side effects commit properly.
- Whether failures affect only specific tenants or payloads.

Smoke tests should exercise a representative business flow using controlled test accounts and test data. Never trigger real orders, payments, or notifications without sandboxes or cleanup mechanisms.

## 23. Using correlation IDs and distributed tracing

To pinpoint where an error first occurs, follow the exact same request across every layer.

A well-instrumented trace may include spans for:

- Client/gateway ingress.
- WAF/CDN or load balancer.
- API gateway routing.
- Service mesh proxy.
- Service handler.
- Database/cache/dependency calls.
- Response serialization and gateway egress.

Use trace IDs or correlation IDs to stitch logs across components. If the gateway mints a new request ID, preserve its link to client IDs or propagate standard trace context.

Key fields to inspect:

- Request ID, trace ID.
- Host, route, method.
- Release version and artifact digest.
- Selected backend/Pod/instance.
- Status code at each hop.
- Upstream latency and total latency.
- Retry count.
- Normalized auth principal ID (never raw tokens).
- Region/edge location.
- Policy decisions if applicable.

If traces stop at the gateway, requests may never reach the backend or instrumentation is missing. If the backend span succeeds yet the gateway returns 502, inspect the response path, timeouts, resets, and proxy protocols.

## 24. Comparing edge and application access logs

Edge logs show where user requests arrived and how the gateway handled them. Application logs show what the backend received and returned.

Correlate by request ID:

| Edge/Gateway | Application | Investigation direction |
|---|---|---|
| No request log | No log | DNS, CDN, WAF, network, or client |
| Request logged, no upstream | No log | Gateway route, auth, rate limit, WAF |
| Upstream 503 logged | No log | Service endpoints, connectivity, or network |
| Upstream request logged, app 404 | 404 logged | Path rewrite, host, or application route |
| App 200, gateway 502 | Success logged | Response reset, timeout, protocol, or connection |
| Edge 200, browser still fails | App likely 200 | CORS, CSP, assets, JavaScript, cache, or response body |
| Single backend failing | Errors logged per Pod | Replica/config/version skew |

Some gateways do not log requests dropped at the WAF or DNS. When logs are absent, rely on metrics, firewall logs, or external probes to identify the furthest layer reached.

## 25. Distinguishing routing bugs from version bugs

To determine whether the new version introduces the error, test requests against each backend using identical host/path/headers and dependency context.

You can:

- Call the production domain and record which backend was chosen.
- Use gateway routing or test headers to target a cohort if safely supported.
- Call the Service DNS to test the service path.
- Call a specific Pod via an approved debug mechanism.
- Compare response headers/versions across multiple replicas.
- Inspect rollout status and endpoint membership.

Do not add secret query parameters or headers to bypass policies in production unless explicitly designed. Use formal canary routing or an equivalent staging environment.

If only one version/replica fails, focus on rollout, config, and application behavior. If all versions fail over the domain yet direct service calls succeed, focus on edge/gateway/routing/auth/cache.

## 26. Example: direct Pod returns 200 while production domain returns 404

Suppose `catalog-api` version 3.4 runs healthily. An engineer calls the Pod directly:

~~~bash
curl -i http://10.20.4.17:8080/api/catalog/items
~~~

It returns HTTP 200. Users calling the production domain receive HTTP 404.

Investigation shows:

1. DNS points to the right load balancer.
2. Load balancer marks the gateway healthy.
3. Gateway receives host `app.example.com` and path `/api/catalog/items`.
4. The route configures a path rewrite to `/catalog/items`.
5. Version 3.4 removed the old route and registered only `/api/catalog/items`.
6. Direct calls skip the gateway, so no rewrite occurs.

The proper fix is aligning the path rewrite or route contract per reviewed design. Then confirm the gateway loaded the updated route, run smoke tests via the domain, and verify clients calling old/new paths remain compatible.

There is no reason to alter Service selectors or scale replicas, since those layers did not cause this 404.

## 27. Example: direct Pod returns 200 while users receive 403

Suppose an internal API returns 200 when called from a debug Pod, while production requests via the gateway receive 403.

Possible causes:

- The debug Pod uses a service account with higher privileges than users.
- The gateway fails to forward the `Authorization` header.
- The token has an audience mismatch with the target API.
- The new policy requires a scope clients lack.
- Gateway authorization policy was not updated alongside the release.
- A gateway-injected identity header is missing or overwritten.
- The user belongs to a tenant or role lacking access to the resource.

Ordered investigation:

1. Identify which component emits the 403 via response headers and access logs.
2. Inspect the actual principal at both gateway and application.
3. Verify issuer, audience, scopes, expiry, and claims.
4. Cross-check policy revision and route.
5. Run positive/negative tests with test accounts.
6. Grant only required permissions or restore a compatible policy.

Do not resolve by disabling authorization or granting broad admin roles.

## 28. Example: only certain users fail due to sticky sessions

Version 6.1 rolls out across a subset of Pods. Most users work smoothly, yet a group errors out after login.

Investigation shows:

- The gateway uses cookies for session affinity.
- Older cookies pin some users to Pods still running version 6.0.
- The new frontend writes a session format backend 6.0 cannot parse.
- Direct calls to Pod 6.1 succeed because no legacy session is present.

Remediation options include pausing rollout, restoring session compatibility across versions, migrating sessions as planned, or clearing sessions only if business rules permit. Assess user impact and avoid logging out all users as a reflex.

The lesson: a request depends not only on the Pod, but also on state held in cookies, caches, or session stores.

## 29. Errors occurring only in browsers even when curl passes

An API may return 200 via `curl` while the web UI still fails due to browser-enforced policies.

Check:

- CORS preflight `OPTIONS` and `Access-Control-Allow-Origin`.
- Credentials mode and `Access-Control-Allow-Credentials`.
- Whether CSP blocks scripts, frames, or `connect-src`.
- Mixed content when an HTTPS page fetches HTTP resources.
- Cookie `SameSite`/`Secure`/`Domain`.
- JavaScript bundle caching and asset hashes.
- Login redirects and callback URLs.
- Service worker caches.
- Browser certificate trust and client-side validation.

Use browser Developer Tools to inspect failed requests, console errors, response headers, and initiators. `curl` does not emulate CORS, CSP, cookie policies, or the JavaScript runtime.

Do not open CORS to all origins or disable CSP just to silence errors. Configure exact origins, methods, headers, and credentials.

## 30. Outside-in verification after fixing

After applying configuration changes or deploying a fix, re-verify along the exact user path.

Verification sequence:

1. DNS resolves to expected endpoints from relevant resolvers.
2. TLS handshake and certificate validation pass.
3. CDN/WAF does not block legitimate requests.
4. Load balancer picks healthy targets.
5. Gateway selects the intended host/path/method route.
6. Authentication and authorization process the right principal.
7. Network path to Service and Pods flows cleanly.
8. Service picks the right EndpointSlice/replicas.
9. Pods report expected readiness, version, and config.
10. Dependencies and business flows complete.
11. Response returns to the client with accurate status/headers/body.
12. Browser/mobile clients complete real user operations.

Verify with synthetic transactions or test accounts. Execute from regions/networks representing affected users if the incident is geographically scoped.

Continue watching error rates, latency, retries, saturation, and business outcomes across a stability window. One passing request right after a fix does not prove the incident is over.

## 31. Runbook when direct tests pass yet the user path fails

On-call engineers can follow this sequence:

1. Capture URL, method, timestamp, client, region, and request ID of the failure.
2. Reproduce the request via the production domain using appropriate test data and identity.
3. Record DNS, TLS, response status, and response headers.
4. Confirm whether edge/CDN/WAF and load balancer received the request.
5. Check edge/gateway access logs for route, upstream, and backend.
6. Correlate request ID with application logs and traces.
7. Compare host, path, method, headers, cookies, and auth context against the direct test.
8. Inspect endpoint membership, Pod versions, config revisions, and readiness across all replicas.
9. Check caches, sessions, network policies, mesh, and route dependencies.
10. Pinpoint the first diverging layer and its blast radius.
11. Fix route/policy/config, halt rollout, or roll back based on evidence.
12. Re-verify via the production domain and real client path.
13. Monitor SLIs/SLOs and business transactions.
14. Record timeline, diffs, release revisions, and root cause.

If requests never reach the gateway, do not edit application code. If the application returns 200 yet the client errors, examine the response path and browser behavior before modifying the backend.

## 32. Changes requiring caution during incident handling

Certain actions can worsen the outage if performed before identifying the failing layer:

- Repeatedly modifying DNS lengthens propagation windows and complicates correlation.
- Purging the entire CDN cache can trigger traffic spikes onto the origin.
- Opening all egress/ingress widens exposure.
- Disabling authentication or WAF creates security vulnerabilities.
- Raising timeouts at every layer holds connections open longer and exhausts resources.
- Infinite retries amplify load or duplicate side effects.
- Wiping cookies/sessions globally disrupts active users.
- Changing Service selectors mid-rollout can drop healthy Pods.
- Rolling back code without checking API/schema/config can spawn new failures.
- Editing multiple layers simultaneously prevents knowing which change fixed the incident.

Prefer small, scoped, observable, reversible changes. Log before/after values and actors.

## 33. Required observability to detect direct vs. user-path divergence

An investigable system needs:

- External synthetic checks across multiple regions or networks.
- DNS resolution and TLS certificate monitoring.
- CDN/WAF request and deny metrics.
- Load balancer target health and upstream latency.
- Gateway access logs capturing route and upstream.
- Service mesh proxy metrics and authorization decisions.
- Kubernetes Service/EndpointSlice and Pod readiness.
- Application logs containing request ID, version, and config revision.
- Distributed tracing across hops.
- Error rate and latency segmented by route, version, region, and cohort.
- Business transaction success rates.
- Cache hit/miss and stale response indicators.
- Browser real-user monitoring where appropriate.

Never emit raw tokens, cookies, secrets, or personal data in logs/traces. Use normalized principal identifiers and redaction. Control metric label cardinality; keep request IDs and user IDs in logs/traces rather than metric labels.

Dashboards must allow aligning timestamps across edge, gateway, service, and application. Synchronize clocks and use explicit timestamps if layers span timezones.

## 34. Common misconceptions

**"Pod returns 200 so production is healthy."** Direct calls skip edge, gateway, auth, routing, and caching. Inspect from domain through final client response.

**"Gateway returning 404 proves the app lacks the route."** Gateways can rewrite paths, match the wrong route, or return 404 before ever calling the backend.

**"403 always means missing app permissions."** WAF, gateways, or service meshes also emit 403. Identify which component generated the response.

**"Passing curl means the browser must succeed."** Browsers also enforce CORS, CSP, cookies, mixed-content rules, and JavaScript behavior.

**"A passing direct test on one Pod suffices."** Load balancers may pick another replica with broken version or config.

**"Health check 200 proves business flows work."** Health endpoints often skip databases, payments, queues, or business dependencies.

**"Increasing timeout fixes 504s."** Timeouts can stem from hung upstreams, wrong routes, or overloaded dependencies. Longer timeouts can prolong incidents.

**"Purging cache always fixes stale versions."** Purging raises origin load and cannot fix broken API routes or configs.

**"Every production request travels the same path."** Regions, ISPs, edges, tenants, cookies, and sessions create distinct paths.

## 35. Investigation and verification checklist

When direct tests pass yet users encounter errors, teams should verify:

- [ ] Captured specific URL, method, timestamp, client, region, and request ID?
- [ ] Reproduced via the production domain?
- [ ] Mapped request path from client to backend and return path?
- [ ] Verified public DNS and endpoints?
- [ ] Checked whether CDN/WAF caches or blocks requests?
- [ ] Confirmed load balancer has healthy targets and proper listeners?
- [ ] Verified ingress/gateway host/path/method rewrites?
- [ ] Verified TLS, SNI, and certificate chains?
- [ ] Confirmed auth headers, tokens, cookies, and forwarded headers pass accurately?
- [ ] Checked CORS/CSP/browser policies?
- [ ] Confirmed Service selectors and EndpointSlices list the expected Pods?
- [ ] Checked all replicas share matching image digest, config revision, and readiness?
- [ ] Evaluated sticky sessions, caching, and mixed-version compatibility?
- [ ] Checked service mesh, network policies, and firewalls allow intended flows?
- [ ] Used traces to isolate the first failing hop?
- [ ] Checked business dependencies and data?
- [ ] Re-verified outside-in after applying the fix?
- [ ] Confirmed SLIs/SLOs and business outcomes hold steady over an observation window?
- [ ] Recorded timeline, diffs, and root cause?

## 36. Connecting direct tests with post-release verification

Direct tests are valuable diagnostics for inspecting a process or specific Pod. User-path tests confirm experience across name resolution, edge, gateway, security, routing, services, and application. Both tests answer different questions and belong together.

When a new version works directly yet users face errors, reproduce with realistic requests, trace hop by hop, and correlate request IDs, versions, backends, policies, and responses. Fix the first diverging layer, then re-verify through the domain and representative client path. Monitor both technical quality and business outcomes before closing the incident.

A release is truly verified only when real user requests travel the intended path, reach the right version, authenticate and authorize cleanly, complete dependencies, and deliver accurate responses back to the client. That constitutes stronger evidence than a 200 status from a Pod IP.
