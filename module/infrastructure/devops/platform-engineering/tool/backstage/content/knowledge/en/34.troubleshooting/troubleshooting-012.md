# Isolating Portal, Intermediary Connectivity, and External System Errors Before Recovery

Backstage is a portal comprising a frontend, backend, and multiple plugins that can depend on diverse systems: identity providers, Git providers, CI/CD, Kubernetes APIs, documentation storage, databases, and internal services. When users report "the portal is broken," the fault can lie at any hop of the request. Restarting the entire portal before isolating the failing hop destroys evidence, prolongs outages, or lets external dependency failures recur immediately.

This lesson belongs to the **Troubleshooting** chapter of the **DEVOPS_BACKSTAGE** module. The module guides building a developer portal with the Software Catalog, ownership metadata, Software Templates, TechDocs, plugins, and DevOps tool integrations, alongside identity management and secure portal deployment. The focus here is tracing request paths, separating frontend, ingress/proxy, Backstage backend, plugin, identity, and external system errors; preserving evidence before mutating state; and then recovering the exact faulty component and verifying portal restoration.

## 1. Objectives and Isolation Principles

After this lesson, learners will be able to:

1. Describe the primary hops of a request from the browser to the Backstage backend, plugins, and external systems.
2. Distinguish browser/frontend, DNS/TLS, load balancer/Ingress, service routing, backend, plugin, identity, and dependency failures.
3. Use HTTP status codes, response latencies, request IDs, logs, metrics, traces, and Kubernetes events to narrow down scope.
4. Test individual hops via controlled requests and compare ingress paths against internal paths.
5. Diagnose core Backstage areas including Software Catalog, TechDocs, Software Templates, and integration proxies.
6. Sequence controlled recovery, verify end-to-end restoration, and preserve evidence for post-incident review.

**Key principle:** before recovering, establish symptoms, impact scope, and the first hop showing anomalous evidence. A blank page may stem from a frontend bundle or CDN; a loading page with a broken plugin may stem from a backend route or specific dependency; a missing entity may stem from catalog ingestion rather than portal unreachability.

Do not assume every Backstage deployment shares identical plugins, routes, Kubernetes Service names, or TechDocs storage layouts. Substitute actual configuration, Backstage version, and environment topology for the illustrative names in this lesson.

## 2. Viewing Requests as a Dependency Chain

A portal action typically traverses multiple components. The diagram below is a reference model; real deployments may insert CDNs, API gateways, service meshes, or split backends.

~~~mermaid
flowchart TD
    U[Developer browser] --> DNS[DNS / CDN / WAF]
    DNS --> LB[Load balancer / Ingress]
    LB --> FE[Backstage frontend assets]
    FE -->|API request| SVC[Backstage backend Service]
    SVC --> BE[Backend process]
    BE --> AUTH[Identity provider / auth]
    BE --> CAT[Catalog plugin + database]
    BE --> DOC[TechDocs plugin + document storage]
    BE --> SCAF[Scaffolder plugin]
    BE --> PROXY[Proxy / integration plugin]
    PROXY --> EXT[Git / CI / Kubernetes / internal APIs]
    SCAF --> SCM[SCM provider / repository]
    SCAF --> CI[CI pipeline]
~~~

Map each symptom to its hop before editing anything:

| Hop | Components to Inspect | Common Indicators |
|---|---|---|
| Browser | JavaScript bundle, cache, extensions, console | Blank page, render errors, fails for one browser or user subset |
| DNS/CDN/WAF | DNS records, edge certs, cache, WAF rules | Name resolution failure, cert errors, edge 403/429, stale assets |
| Load balancer/Ingress | Listeners, host/path rules, TLS termination, rewrites | 404/502/503, redirects to wrong host or scheme |
| Kubernetes Service/network | Service selectors, EndpointSlices, NetworkPolicies, internal DNS | Backend has no endpoints, connection refused, timeouts |
| Backstage backend | Process, config, database connectivity, auth middleware | Multiple APIs fail together, startup failures, 5xx |
| Plugin | Routes, plugin init, permissions, plugin database | Only Catalog, TechDocs, Scaffolder, or one plugin page fails |
| Identity | OIDC/SAML provider, callbacks, tokens, sign-in resolvers | Login loops, 401, 403, user/group mismatches |
| External system | Git, CI, Kubernetes API, object storage, internal services | One integration action fails while portal and backend stay healthy |

Use this matrix to separate widespread vs. localized faults:

- **All users, all plugins:** prioritize checking DNS, TLS, Ingress, backend process, shared config, and shared database.
- **All users, one plugin:** check route/plugin initialization, permissions, plugin config, and plugin-specific dependencies.
- **One group of users:** check identity, groups/roles, permission policy, tenant, or that group's network path.
- **One specific action:** check the API endpoint, inputs, permissions, and external system invoked by that action.
- **Production only:** diff config, secret references, egress, certificates, identity app registrations, and versions across environments; never copy production secrets into staging to test.

## 3. Triage: Establish Scope Before Making Changes

Upon receiving an alert or ticket, record at minimum:

- Start time, detection time, and timezone.
- Failing URL, page/plugin, action, and HTTP method.
- Affected users or groups; determine whether it impacts one user, one team, or the whole portal.
- Environment, cluster, namespace, region, and release version if known.
- Status code, displayed error message, latency, and request/correlation ID.
- Recent events: deploys, config changes, credential rotations, DNS/certificate updates, policy edits, or dependency upgrades.
- Operational impact: Catalog viewing only, or blocked from creating services, reading docs, signing in, or accessing DevOps tools.

### 3.1. Determine Incident Severity

| Impact Level | Example | Response Direction |
|---|---|---|
| Entire portal unreachable | DNS/TLS/Ingress or shared backend down | Coordinate incident, prioritize restoring access path and preserving logs |
| Multiple core APIs failing | Sign-in, Catalog, and multiple plugins all 5xx | Check backend, database, identity, and recent shared changes |
| Single critical capability broken | Scaffolder cannot create repos, Catalog fails to ingest entities | Isolate the specific plugin and operation dependencies |
| User-scoped failure | One group cannot see entities or gets denied | Check identity, group membership, ownership, and permissions |
| Intermittent failure | Timeouts varying by time or region | Compare latency, connection pools, rate limits, DNS, and dependency health |

### 3.2. Preserve Evidence Before Recovering

Before restarting, scaling, rolling back, or changing config, save:

1. Screenshots or HAR files stripped of cookies, tokens, and sensitive data.
2. Timestamps, request IDs, URL/method/status, and latencies.
3. Backend/Ingress logs within the exact time window.
4. Pod, Deployment, Service, EndpointSlice statuses, and Kubernetes events.
5. Image digest, ConfigMap revision, and most recent change.
6. Dependency health: DNS, TLS, database, identity provider, SCM, object storage, or external APIs.

Never attach bearer tokens, cookies, OAuth authorization codes, private keys, secrets, or full request bodies with personal data to tickets. Redact HAR files or traces before sharing.

## 4. Collecting Signals from Browser, Ingress, and Backend

### 4.1. Browser DevTools

In the Network tab, select the failing request and capture:

- Request URL, method, status code, and redirect chain.
- Useful response headers such as `content-type`, `server`, `via`, `x-request-id`, or system-provided trace headers.
- Timing breakdown: DNS, connect, TLS, waiting/TTFB, and download.
- Request initiator to see which page or plugin triggered the call.
- Sanitized response body.

In the Console, look for JavaScript errors, chunk load failures, CSP, CORS, or plugin initialization errors. If a JavaScript asset returns HTML for a login page or Ingress error page, inspect rewrites/caching before blaming frontend code.

Testing in a private window or another browser only separates client-side cache/extensions/sessions. Never treat "works in another browser" as proof the backend is healthy.

### 4.2. Kubernetes: Read State First

The commands below are read-only inspection examples. Substitute namespace, Deployment, and Service names for your environment.

~~~bash
# Status of workloads, Services, Ingresses, and EndpointSlices
kubectl -n backstage get pods,deployments,services,ingresses -o wide
kubectl -n backstage get endpointslices
kubectl -n backstage get events --sort-by=.lastTimestamp

# Details of a workload and rollout history
kubectl -n backstage describe deployment backstage
kubectl -n backstage rollout history deployment/backstage

# Logs near the error window
kubectl -n backstage logs deployment/backstage --all-containers=true --since=15m --prefix
~~~

Check:

- Are Pods Ready? Any `CrashLoopBackOff`, `ImagePullBackOff`, `OOMKilled`, or abnormal restart spikes?
- Does the Deployment have enough available replicas running the right image digest?
- Do Service selectors match Pod labels?
- Do EndpointSlices list ready endpoints?
- Does Ingress specify the right host, path, TLS secret, and backend Service/port?
- Do events show scheduling, secret mount, probe, image pull, or `NetworkPolicy` errors?

A `Running` Pod is not necessarily serving requests. Cross-check `Ready`, `EndpointSlice`, and live requests. Conversely, one broken plugin does not automatically turn the entire backend Pod `NotReady`.

### 4.3. Test Internal Path to Isolate Ingress from Backend

With appropriate operational permissions, port-forward the Service or Pod to test the backend directly. The example below assumes port 7007; substitute your actual port.

~~~bash
kubectl -n backstage port-forward service/backstage 7007:7007
~~~

In another terminal:

~~~bash
curl -sS -D - -o /dev/null http://127.0.0.1:7007/api/catalog/entities?limit=1
~~~

The endpoint may require authentication or return permission errors without a valid token; that differs fundamentally from TCP connection failures. If direct backend calls succeed while the public URL fails, focus on DNS, TLS, Ingress, path rewrites, forwarded headers, and gateways. If both fail, continue inspecting backend, plugins, and dependencies.

Use only tokens fetched from secret managers or approved auth procedures. Never place tokens inside commands saved to shell history or pasted into tickets.

### 4.4. Correlate Logs via Request ID

If both ingress and backend log request IDs/correlation IDs, join events by ID. When shared IDs are absent, correlate timestamps, methods, normalized paths, statuses, and upstream latencies; never use personal data as search keys.

Conceptual log query example:

~~~text
timestamp within incident window
AND request_id = "<request-id>"
AND service in ("ingress", "backstage-backend")
~~~

A request may appear in Ingress logs yet be absent from backend logs if routes miss the Service, connections are dropped before reaching the app, or log sampling drops events. Check intermediary access logs and metrics as well.

## 5. Interpreting HTTP Status Codes and Latency in Context

Status codes provide directional signals, not standalone proof. Ingress, WAF, backend, or plugins can return identical codes.

| Signal | Causes to Check | Next Evidence |
|---|---|---|
| DNS NXDOMAIN / unresolvable | Records, resolvers, split-horizon DNS, DNS cache | Lookups from both client and cluster networks |
| TLS/certificate error | Expired cert, SAN/hostname mismatch, chain, SNI, clock | Edge certificate and TLS path to upstream |
| Repeated 301/302 or wrong redirect | Scheme/host mismatch, callback URL, forwarded headers | Redirect chain and base URL config |
| 400 | Malformed request, path rewrite, bad headers or body | Redacted request and parser logs |
| 401 | Unauthenticated, expired/wrong-audience token, callback/session error | Auth flow, token metadata (without raw token), backend auth logs |
| 403 | Authenticated, lacking permissions, permission policy, or group mapping | Principal, permission decision, and group membership |
| 404 | Wrong route, unmounted plugin, rewrite/path prefix, missing entity/document | Compare public URL vs. backend URL |
| 408 / timeout | Client or gateway waited too long, hung upstream | DNS/connect/TLS/TTFB and per-hop timeouts |
| 429 | Rate limits at WAF, gateway, plugin, or external API | Retry headers, quotas, and rate-limit metrics |
| 500 | Unhandled exception in backend/plugin or processing failure | Stack trace by request ID and plugin logs |
| 502 | Gateway cannot reach upstream or upstream closed connection | Service endpoints, ports, readiness, upstream TLS |
| 503 | No available upstreams, overloaded backend, or maintenance | EndpointSlice, replicas, queues/pools, overload signals |
| 504 | Gateway timed out waiting on upstream | Upstream latency, dependency timeouts, and deadlines |
| 200 with wrong content | Stale cache, error wrapped in HTML/JSON, wrong identity or data | Content type, redacted payload, semantic checks |

### 5.1. Distinguish Timeouts Across Hops

A single action can be bounded by multiple timeouts: browser, CDN/WAF, Ingress, service mesh, backend HTTP client, and external API. If all timeouts share similar durations, outer layers may time out before inner layers log completely.

Record explicitly:

- Total elapsed time from browser send to response.
- Ingress wait time on upstream.
- Backend processing time.
- Backend wait time on database or external systems.
- Plugin client timeouts/retries.

Do not raise timeouts across every layer simultaneously as a "fix." If an external API hangs, longer timeouts hold connections open longer, draining pools and breaking unrelated requests.

## 6. Isolating DNS, TLS, Ingress, and Reverse Proxy Configuration

### 6.1. DNS and TLS

Check which records users actually resolve, TTLs, DNS resolvers, and differences across corporate/VPN/public networks. If only one network fails, suspect split DNS, corporate proxies, or local resolvers.

For TLS, check:

- Certificate is unexpired, matches hostname/SANs, and includes full chain.
- Ingress references the right TLS Secret.
- Whether TLS terminates at the edge or re-encrypts to the backend.
- Whether SNI and upstream hostnames match when using internal TLS.
- Node/container clocks have no significant drift.

Never disable TLS verification as a temporary workaround. When inspecting certificates, use tools showing metadata without exporting private keys.

### 6.2. Hosts, Paths, and Forwarded Headers

A portal may run at the root path or behind a prefix. Bad Ingress rewrites can turn `/api/catalog/...` into paths the backend does not mount; wrong host/scheme configs generate mismatched redirects or callback URLs.

Cross-check:

- Public URL visited by users.
- `app.baseUrl` and `backend.baseUrl` in Backstage config.
- Backend route prefixes and Ingress/gateway path rewrites.
- `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and forwarded headers trusted by the backend.
- Actual frontend CORS origin.
- Redirect/callback URLs registered at the identity provider.

Illustrative config when frontend and backend share an origin:

~~~yaml
app:
  baseUrl: https://portal.example.internal

backend:
  baseUrl: https://portal.example.internal
  cors:
    origin: https://portal.example.internal
    credentials: true
~~~

This is not a complete config for every architecture. If the backend uses a dedicated hostname or runs behind a prefix, set URLs, CORS, and proxy routes per exact topology. Never open CORS to a wildcard to bypass credential errors; identify valid origins and allowlist only what is required.

### 6.3. Backend Has No Available Endpoints

If Ingress returns 502/503:

1. Check Ingress backend Service and port.
2. Check whether Service selectors match Pod labels.
3. Check whether `EndpointSlice` lists ready endpoint addresses.
4. Check whether `targetPort` points to the exact port the process binds.
5. Check whether `NetworkPolicy`/service mesh blocks traffic.
6. Check whether the backend binds an appropriate interface inside the container rather than loopback only.

Do not loosen selectors or open broad `NetworkPolicy` rules before verifying legitimate endpoints and traffic sources. Overly broad rules can restore portal access while exposing unintended paths.

## 7. Diagnosing Backstage Backend and Plugins

The Backstage frontend typically calls backend APIs by plugin namespace, such as `/api/catalog`, `/api/techdocs`, or `/api/scaffolder`. Exact route names and versions vary by plugin and deployment; inspect actual requests in the Network tab and cross-check against the running backend.

### 7.1. Backend Process and Shared Configuration

If multiple plugins fail together, inspect shared components:

- Backend startup logs and plugin initialization failures.
- Environment-appropriate configuration loaded.
- Secret references and secret read permissions.
- Database connectivity, migrations, and connection pools.
- Authentication middleware and token handling.
- CPU, memory, event loop, connection counts, and restarts.
- Image versions and compatibility between frontend bundle and backend APIs.

A single bad config key can stop plugins from initializing or registering routes. Compare rendered config in the deployed environment against expected config without printing secrets. Change only identified keys and record before/after revisions.

### 7.2. Isolated Plugin Failure

If core APIs work while a single plugin fails, check:

1. Is the plugin installed and registered in compatible backend/frontend versions?
2. Do backend logs show errors during plugin init or request handling?
3. Are routes mounted at the expected prefix?
4. Does the permission policy block the operation?
5. Does the plugin rely on its own database, credentials, or external API?
6. Did recent changes alter plugin configuration or contracts?

Do not restart the entire backend merely because one plugin task failed. If the active version supports isolating or disabling the plugin, assess impact on dependent pages and APIs before doing so.

## 8. Common Backstage Functional Areas

### 8.1. Software Catalog: Missing Entities or Stale Data

The Catalog is more than a display page. Entities enter through locations, providers, or ingestion mechanisms; then they are processed, validated, and stored in the catalog backend/database.

When an entity is missing:

- Check the URL/source of `catalog-info.yaml` or registered location.
- Check whether the repository is reachable with current credentials.
- Check catalog provider/refresh schedules and processor logs.
- Check entity YAML validity, `kind`, `metadata.name`, `namespace`, and required `spec`.
- Check entity processing/error status and owner/system/component relations.
- Check UI permissions or filters if the API returns the entity while the UI hides it.
- Check catalog database health and last refresh time.

**Distinguish two cases:** an unresponsive Catalog API points to backend/route/database issues; a healthy API missing a single entity points to location, provider, processor, validation, or permission issues. Never re-register the same location repeatedly just to force a refresh; doing so creates duplicate records or jobs and obscures tracing.

When Git sources become unreachable, previously ingested entities may remain in the database without updating. Clearly distinguish stale snapshots from failed ingestion.

### 8.2. TechDocs: Docs Page Fails or Not Found

TechDocs can span documentation generation, backend metadata/URL serving, and publisher storage writes. Errors can happen at any step:

- Docs build fails due to docs layout, generator, or dependencies.
- Backend cannot reach publisher/storage.
- Object paths or entity metadata mismatch.
- Object storage read permissions or credentials expired.
- Proxy/Ingress rewrites corrupt URLs.
- Caches/CDNs serve stale content or mismatched assets.

Isolation steps:

1. Verify the entity has TechDocs annotations/config matching portal conventions.
2. Inspect build logs to confirm docs built cleanly.
3. If build passed, verify output published and objects exist at the right path.
4. Confirm the backend can read objects and return proper content types.
5. Compare direct URLs vs. ingress URLs to spot path rewrites/caching.
6. If only one doc fails, inspect that entity's source/docs build before touching shared storage.

Never wipe a bucket or the entire cache to fix a single document error. When purging cache, target exact paths and reversible invalidation steps.

### 8.3. Software Templates / Scaffolder: Tasks Fail to Complete

Scaffolder coordinates templates, inputs, actions, SCM credentials, and CI/CD systems. When tasks fail:

- Capture task ID and final state.
- Read logs of every task step, not just the top-level summary.
- Verify the template resolved inputs, parameters, and actions properly.
- Verify actions are installed/registered in the running backend.
- Verify SCM credentials, OAuth scopes, repository permissions, and rate limits.
- Verify CI APIs/runners received requests and returned statuses.
- Verify network egress, DNS, and TLS from backend to external systems.

Never retry a task with side effects until you know which steps already succeeded. A repository may already exist, a pipeline may already be running, or secrets may already be written even if the UI reports task failure on the final step. Reconcile external resource state before retrying, using idempotency/deduplication where supported.

### 8.4. Proxies and DevOps Tool Integration Plugins

Backstage proxies or integration plugins call external APIs on behalf of the browser. Common faults involve:

- Wrong target or base URLs.
- Cluster DNS/egress failing to reach target hosts.
- Untrusted internal CA certificates.
- Missing, expired, or under-scoped credentials.
- External API rate limits or contract changes.
- Incorrect header/path rewrites.
- Unconfigured or unmounted proxy endpoints in the backend.

Testing from a browser differs from testing from the backend: browsers may reach a host while Pods lack egress; or backends reach it while browsers hit CORS. Test from the exact network namespace and identity of the caller per granted operational permissions.

## 9. Identity, Sign-In, and Permissions

When users cannot sign in or receive access denials:

| Symptom | Check |
|---|---|
| Login redirect loop | Callback URL, host/scheme, cookie domain, `SameSite`/`Secure`, forwarded headers |
| Provider reports redirect URI mismatch | Actual redirect URI vs. URI registered in IdP |
| 401 after login | Expired token, audience/issuer, session, backend auth middleware |
| 403 on one plugin | Permission policy, role/group membership, resource permissions |
| User logs in, sees no owner/group | Identity resolver and user/group mapping with Catalog |
| Failures restricted to specific environments | Per-environment Client ID, callbacks, allowed origins, and secret references |

Distinguish **authentication** (verifying who you are) from **authorization** (deciding what you may do). Users can sign in successfully yet lack permissions to run templates, read entities, or call plugin APIs.

Never resolve 403s by granting admin permissions to everyone or disabling permission policies. Verify principal, policy decision, group membership, and permissions on the exact resource. When updating mappings, test with representative accounts per role before widening rollout.

Never log raw access tokens, refresh tokens, authorization codes, session cookies, or client secrets. When verifying tokens, record only non-sensitive redacted metadata such as issuer, audience, expiry, and scopes.

## 10. Testing External Systems from the Exact Caller Location

An external API may appear healthy from an operator's laptop while remaining unreachable from the Backstage backend. Always test from the exact network, DNS, service account, and credentials used by the plugin.

| Dependency | Failure Signal | Check |
|---|---|---|
| Git provider | Repo fetch/clone fails, webhook or catalog refresh fails | DNS/TLS, token scopes, repo permissions, rate limits |
| CI/CD | Scaffolder pipeline creation fails or no status returned | API endpoint, service account, project permissions, quotas |
| Kubernetes API | Plugin lists no clusters/resources | Cluster URL, CA, token, RBAC, network egress |
| Object storage | TechDocs publish/read fails | Bucket/container, IAM, paths, region, endpoint, and TLS |
| Database | Broad API slowness/errors, exhausted pools, query timeouts | DNS, connectivity, credentials, pools, locks, and migrations |
| Identity provider | Login/token exchange fails | Discovery URL, issuer, client config, callbacks, clocks, and scopes |
| Internal API | One integration plugin fails | Service discovery, mTLS/CA, egress policies, auth, and API contract |

### 10.1. Testing DNS and TLS from a Pod

If approved diagnostic tools exist in the image or a debug container, test hostnames and TLS from the actual calling environment. Never install ad-hoc tools into production containers solely for convenience without proper procedures.

~~~bash
# Example: check DNS resolution inside an approved pod
kubectl -n backstage exec deploy/backstage -- getent hosts git.example.internal

# Check HTTPS connectivity and response timing; never pass tokens in URLs
kubectl -n backstage exec deploy/backstage -- \
  curl -sS -o /dev/null -w 'status=%{http_code} connect=%{time_connect} ttfb=%{time_starttransfer}\\n' \
  https://git.example.internal/api/status
~~~

Tools like `getent` or `curl` may be absent from hardened images. In that case, use ephemeral debug containers per cluster procedures or diagnostic pods sharing the exact `NetworkPolicy`/DNS path. Ensure debug pods never receive broader privileges than the target workload.

### 10.2. Separate Authentication Errors from Network Errors

- DNS resolution failure: check resolvers, records, CoreDNS, and DNS policies.
- TCP connect timeout/refused: check routing, egress, firewalls, `NetworkPolicy`, and listeners.
- TLS handshake failure: check CA, hostname, SNI, certificate chains, and system clocks.
- HTTP 401/403: connectivity succeeded; inspect credentials, scopes, and permissions.
- HTTP 429: check quotas/rate limits and retry policies.
- HTTP 5xx: check external service status and upstream request IDs if available.

Never hammer a failing external API returning 429/5xx with tight retries. Apply exponential backoff with jitter, bounded retries, and circuit breakers to avoid amplifying incidents.

## 11. Separating Single-Hop Failures from Cascading Failures

Dependency degradation can cascade into portal outages:

~~~mermaid
flowchart TD
    A[External API slows down] --> B[Backend requests wait]
    B --> C[HTTP connection pool fills]
    C --> D[Plugin requests queue]
    D --> E[Ingress upstream latency rises]
    E --> F[Portal users see 504 / 5xx]
    F --> G[Retries increase load]
    G --> B
~~~

Indicators of cascading failures:

- Latency climbs steadily before error rates spike.
- Active connections grow until pools saturate.
- Requests to unrelated plugins slow down due to shared backend/process resources.
- Retries climb without improving success rates.
- CPU remains low while requests stall on I/O or exhausted pools.
- One specific dependency shows latency/error spikes prior to all other services.

Response steps:

1. Identify the first dependency exhibiting anomalies.
2. Stop unbounded retries and cap concurrency toward that dependency.
3. Align timeouts with overall request deadlines.
4. If supported, disable or degrade the dependent feature without hurting independent flows.
5. Monitor connection pools, queue depth, and waiting request counts.
6. Restore traffic gradually only after the dependency stabilizes and retry backlogs drain.

Plugins may define their own circuit breakers or timeouts; never assume Backstage supplies them uniformly across every plugin. Verify specific implementations.

## 12. Controlled Recovery Workflow

Recovery should progress from narrowest scope to broadest while preserving rollback options:

### Step 1 — Contain Escalating Impact

- Halt ongoing promotions/releases if implicated.
- Pause side-effect-producing Scaffolder tasks or load-inducing integrations.
- Reduce concurrency/retries toward failing dependencies via safe configuration mechanisms.
- Preserve data and logs for investigation.

### Step 2 — Target the Right Recovery Layer

- DNS/TLS/Ingress fault: fix identified records, certificate references, or routes.
- Backend/plugin config fault: restore the last known-good config revision.
- Identity fault: fix identified callbacks/issuers/scopes or mappings.
- External API fault: coordinate with dependency owners, activate degraded mode if supported.
- Code/release fault: roll back the exact workload to a known-good artifact after verifying migration and data compatibility.

### Step 3 — Small, Observable Changes

Before modifying anything, record old values and revisions. Make one change at a time wherever possible, log timestamps, and verify signals afterward. Avoid changing Ingress, auth, plugin config, and backend images together, as doing so hides which edit helped or worsened the outage.

### Step 4 — Verify the Full Path

- Public URL requests return right status codes and latencies.
- Sign-in and callbacks complete.
- Catalog API returns valid data and expected entities update.
- TechDocs reads a representative document.
- Scaffolder runs a test task without creating unintended resources.
- Integration plugins call the recovered dependency cleanly.
- Logs show no related exceptions and metrics return to acceptable thresholds.

### Step 5 — Scoped Reopening

Where possible, reopen first to operators/testers, then small user groups, then everyone. Monitor error rates, latency, queues/pools, dependency quotas, and business outcomes. Never delete error logs or useful diagnostic caches prior to confirming recovery.

## 13. When to Restart, Roll Back, or Wait for Dependencies?

| Action | Consider Only When | Risks to Assess |
|---|---|---|
| Restart Pod | Evidence shows hung/leaked processes, or config loads strictly at startup with a verified revision | Loses transient state, restart storms, drops in-flight requests |
| Scale backend | Confirmed capacity shortage and downstream dependencies have headroom | Multiplies DB/API load, exhausts pools or quotas faster |
| Roll back image | Fault ties to release and prior artifact remains config/schema/data-compatible | Code rollback does not undo database changes, events, or side effects |
| Roll back config | New revision breaks behavior and old revision stays valid for running image | Old config may be incompatible with new image |
| Disable plugin/feature | Supported disable/degraded mode exists and dependencies are understood | Users lose features; dependent routes/APIs may continue failing |
| Wait on dependency | External service is in active outage with no safe fallback | Communicate impact and throttle retries to avoid overload |
| Purge cache | Specific corrupted cache keys/paths identified with safe regeneration | Cache miss storms, external system load spikes |

**Never use restarts as a default diagnostic step.** Restarts erase process clues, temporarily reset pools, and often trigger recurring spikes. If a restart is warranted, preserve logs/events first, roll one Pod at a time, and observe each step.

Rollbacks also require data scrutiny. For instance, if a new plugin version wrote entity annotations or Scaffolder created external resources, reverting the image does not undo those changes. For database migrations, favor backward-compatible schemas and explicit roll-forward/restore plans instead of assuming image swaps suffice.

## 14. Practice Scenarios for Isolation

### Scenario A — Portal Opens, Plugin API Returns 502

**Symptom:** Frontend loads normally, Catalog page shows errors; Network tab shows `/api/catalog/...` returning 502.

**Approach:**

1. Record URL, method, request ID, and error time.
2. Check Ingress access logs: which upstream Service/port was selected?
3. Check Service, selectors, EndpointSlice, and Pod readiness.
4. Port-forward the Service to test internal requests.
5. If internal calls pass, focus on Ingress rewrites, upstream protocols, and forwarded headers.
6. If internal calls also fail, check backend logs, processes, and catalog/database dependencies.
7. After fixing, verify both API and Catalog UI.

**Expected result:** identify the first failing hop causing 502 and prove requests recover.

### Scenario B — Login Succeeds, User Gets 403 Creating a Component

**Symptom:** User views portal and reads several pages, yet creating a component is denied.

**Approach:**

1. Confirm sign-in completed; record redacted principal/identity.
2. Pinpoint exact API returning 403 and involved plugin/action.
3. Inspect permission decisions, role/group memberships, and identity-to-Catalog mapping.
4. Check user permissions on the action/resource, not just page visibility.
5. Compare against an authorized role account in an equivalent environment.
6. Fix the exact group/policy after verifying data sources and approvals.
7. Retest with a representative user and confirm unauthorized users stay denied.

**Expected result:** separate authentication from authorization and prove least-privilege scoping.

### Scenario C — Entity Fails to Update After Repository Change

**Symptom:** Catalog displays stale metadata after `catalog-info.yaml` updated in the repository.

**Approach:**

1. Verify location/provider points to the right repository, branch, and path.
2. Verify backend reaches the Git provider with current credentials.
3. Inspect refresh/processing logs and parse/validation errors.
4. Verify entity ref and identity metadata did not shift unexpectedly.
5. Confirm refresh passes and entity reprocesses.
6. If Git provider rate-limits or is down, preserve the current snapshot and coordinate with dependency owners.

**Expected result:** pinpoint source, access, refresh, or validation error; confirm updated entity ingests cleanly.

### Scenario D — Scaffolder Reports Failure, Yet Repository Exists

**Symptom:** Task fails at the final step, yet the repository already appears in SCM.

**Approach:**

1. Capture task ID and step-by-step logs.
2. Verify whether the repository-creation step completed.
3. Check CI pipelines, webhooks, and created external resources.
4. Never rerun the entire task until confirming step idempotency.
5. Use task recovery or run remaining steps per approved runbook.
6. Verify repository, branches, permissions, and pipeline in SCM/CI.

**Expected result:** zero duplicate repositories/pipelines; task state reconciled with external resources.

### Scenario E — TechDocs Returns 404 After Successful Build

**Symptom:** Build logs report success, yet the portal fails to display docs.

**Approach:**

1. Verify entity and TechDocs metadata/annotations.
2. Check whether the publisher wrote outputs to the right storage path.
3. Check whether the backend can read objects using its active identity.
4. Check public URLs, path prefixes, proxy rewrites, and caches.
5. Compare a known-working doc against the failing doc.
6. Invalidate only specific paths/caches when cache staleness is proven.

**Expected result:** pinpoint fault in publish, storage permissions, backend read, or routing/caching.

## 15. Designing Dashboards and Alerts to Shorten Diagnosis

Useful dashboards break down signals by layer rather than plotting only backend CPU/memory.

| Layer | Signals to Monitor |
|---|---|
| Edge/Ingress | Request rate, status by upstream, upstream latency, TLS expiry, 4xx/5xx |
| Backend | Request rate, error rate, p50/p95/p99 latency, restarts, saturation |
| Plugin | Errors/latency per route or plugin, task failures, catalog processing errors |
| Identity | Sign-in success/failure, token exchange errors, callback mismatches |
| Catalog | Entity processing statuses, refresh age, provider errors, entity count trends |
| TechDocs | Build success/failure, publish success, storage read errors, document fetch latency |
| Scaffolder | Task queue age, step failures, task duration, external action errors |
| Dependency | DNS/TLS/connectivity, API latency, 429/5xx, quotas, database pools/locks |

Choose dimensions with controlled cardinality: environment, service, plugin, route template, status class, release, and dependency. Never put user IDs, tokens, repository secrets, or sensitive URLs into metric labels.

### 15.1. Correlation and Distributed Tracing

If OpenTelemetry or equivalent tracing is deployed, propagate trace context across Ingress, backend, and dependency clients. Traces answer:

- How long did the request spend in each span?
- Which spans called external systems?
- Did errors originate inside Backstage or return from dependencies?
- Did retries fire one request multiple times?

Even if dependencies drop trace context, log request IDs and backend call/receive timestamps. Never assume external systems share end-to-end traces automatically.

### 15.2. SLOs and Alerting

Pick user-centric SLIs, such as Catalog API success rate, TechDocs page load latency, or Scaffolder task completion rate. Derive thresholds from organizational SLOs and measured baselines rather than copying one arbitrary threshold across every plugin.

Alerts should distinguish:

- Portal completely unreachable.
- Backend reachable while one plugin degrades.
- Dependency slow while backend serves degraded mode.
- Failure isolated to one identity group or region.
- Tasks with committed side effects stuck incomplete.

## 16. Incident Handoff Record Template

Use this template for handoffs between on-call engineers and owning teams:

~~~text
Incident ID:
Environment / cluster / namespace:
Start time / detected time:
Affected URL / plugin / operation:
Affected users / teams:
Release ID / image digest / config revision:
HTTP method / status / latency:
Request ID / trace ID:
First failing hop:
Evidence:
  - Browser Network / Console:
  - Ingress access/error log:
  - Backstage backend/plugin log:
  - Kubernetes Pod / Service / EndpointSlice / Events:
  - Dependency health:
Recent changes:
Hypothesis and confidence:
Containment action:
Recovery action and revision:
Post-recovery verification:
Data / side effects to reconcile:
Remaining risk / owner / next update:
~~~

Separate **facts**, **hypotheses**, and **actions**. For example: "EndpointSlice has zero Ready endpoints" is a fact; "readiness probe path is wrong" remains a hypothesis until verified by logs/probes; "rolled back to prior config revision" is an executed action. Clear separation helps incoming responders continue without confusing guesses for proven conclusions.

## 17. Common Troubleshooting Mistakes

| Poor Practice | Why It Is Risky | Better Practice |
|---|---|---|
| Restarting all Pods right away | Erases evidence, risks restart storms | Gather logs/events, isolate faulty process or config, then act narrowly |
| Checking only the homepage | Healthy homepage does not prove plugin APIs work | Test APIs and representative workflows per plugin |
| Testing external APIs from a laptop | Network and identity differ from backend Pods | Test from exact runtime/network/identity |
| Opening CORS wildcards or disabling TLS checks | Expands attack surface | Fix origins, certificate chains, and trust properly |
| Granting admin to fix 403 | Masks mapping bugs, breaks least privilege | Inspect principal, groups, policies, and resources |
| Retrying Scaffolder tasks blindly | Creates duplicate repositories or pipelines | Verify side effects and step statuses first |
| Wiping shared caches/buckets | Triggers cache-miss storms or data loss | Target specific paths/entries with recovery plans |
| Raising timeouts at every layer | Holds connections longer and drains pools | Measure per-hop latency, set bounded deadlines and retries |
| Disabling permissions/plugins ad hoc | Breaks dependent features or widens access | Assess dependencies and supported degraded modes |
| Closing incidents once homepage loads | Critical workflows may still be broken | Run end-to-end checks on all affected capabilities |

## 18. Comprehensive Practice Exercise

**Context:** A Backstage portal runs on Kubernetes. Users report Catalog occasionally returns 502; TechDocs loads slowly; some Scaffolder tasks fail during repository creation. The portal frontend still loads and some users sign in normally.

### Part A — Map the Request Path

1. Diagram paths from browser to Ingress, backend Service, backend process, plugins, and dependencies.
2. List URLs/APIs for Catalog, TechDocs, and Scaffolder in the lab environment.
3. Record involved namespaces, Deployments, Services, Ingresses, and EndpointSlices.
4. Identify the identity provider, Git provider, and storage used by plugins.

### Part B — Collect Evidence

1. Use Browser Network to record statuses, timings, and request IDs for each failing operation.
2. Gather Ingress and backend access/error logs within the same time window.
3. Check Pod readiness, restarts, Service selectors, EndpointSlices, and events.
4. Check dependency latencies, DNS/TLS, credential scopes, and rate limits.
5. Separate facts from hypotheses in incident notes.

### Part C — Isolate Each Failure

1. Compare Catalog requests via public URL vs. internal backend.
2. Determine whether 502s occur before the backend or inside backend/plugins.
3. For TechDocs, inspect build, publish, storage reads, and routing separately.
4. For Scaffolder, identify which side effects completed prior to task failure.
5. Pinpoint any shared dependency triggering cascading failures.

### Part D — Recover and Verify

1. Apply one small, evidence-backed fix.
2. Record before/after revisions and timestamps.
3. Re-test APIs, pages, and representative workflows.
4. Verify zero duplicate repositories/tasks and zero lost entities/docs.
5. Monitor error rates, latency, and dependency quotas post-recovery.
6. Record residual risks, owners, and follow-up actions.

### Deliverable Sheet

| Item | Evidence to Submit |
|---|---|
| Request path | Diagram of hops and actual component names |
| Scope | Affected users/teams/plugins/regions |
| First failing hop | First hop showing anomalous evidence |
| HTTP/network | Status, timing, DNS/TLS/connectivity |
| Kubernetes | Pod, Service, EndpointSlice, Ingress, and events |
| Backstage | Backend/plugin logs and request correlation |
| External dependency | Git/CI/storage/identity/API status and credential scope |
| Root cause | Facts supporting conclusion and ruling out alternatives |
| Recovery | Action, revision, operator, and timestamp |
| Verification | End-to-end API + workflow checks post-recovery |
| Residual risk | Side effects/data to reconcile, owner, and due date |

## 19. Completion Criteria

Learners complete the lesson when they demonstrate:

- Distinguishing frontend, edge, Ingress, Service, backend, plugin, identity, and external system failures.
- Using request IDs, HTTP status codes, timings, logs, metrics, and events to isolate requests.
- Comparing public vs. internal paths to isolate proxy vs. backend faults.
- Diagnosing Catalog ingestion, TechDocs storage/publish, and Scaffolder side-effect scenarios.
- Separating authentication from authorization without fixing 403s via overly broad privileges.
- Testing dependencies from the workload's exact network and identity.
- Executing scoped recovery actions, preserving evidence, and verifying post-change behavior.
- Handing off incident notes with facts, hypotheses, recovery revisions, and residual risks.

## 20. Key Takeaways

Effective Backstage troubleshooting begins with the request path and per-hop evidence. A loading frontend does not mean backend/plugins are healthy; a healthy backend does not mean Git, CI, Kubernetes API, identity providers, or object storage are reachable. Isolate faults by user and plugin scope, reconcile browser–Ingress–backend–dependency signals, and recover the exact failing component.

Above all, preserve evidence before restarting/rolling back, verify side effects before retrying Scaffolder tasks, protect tokens and sensitive data, and run end-to-end workflow checks after recovery. The portal is truly restored only when developer workflows function reliably, permissions hold accurately, and data remains intact.
