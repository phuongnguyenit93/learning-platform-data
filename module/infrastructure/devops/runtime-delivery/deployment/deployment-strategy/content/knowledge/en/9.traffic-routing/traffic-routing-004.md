# Understanding the Impact of DNS TTL, Caches, and Resolvers on Cutover Time

> **Chapter:** Traffic Routing  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observability, data compatibility, and rollbacks on Kubernetes or cloud platforms.

When shifting traffic by updating DNS, authoritative records can be updated very quickly, yet users will not necessarily receive the new address immediately. Recursive resolvers, OS caches, browsers, runtimes, and applications may keep serving old answers until their caches expire. Already-open TCP, HTTP/2, or WebSocket connections can also continue hitting the old endpoint even after DNS returns the new address.

Therefore, **DNS TTL is not a countdown clock guaranteeing every client moves to the new backend**. TTL is an important input for estimating cache lifetime, but actual cutover time also depends on multiple cache layers, client behavior, record types, connection reuse, and DNS provider behavior.

After this lesson, learners can:

- Explain TTL and how recursive resolvers cache DNS answers.
- Identify cache layers from authoritative DNS down to applications and open connections.
- Estimate cutover and rollback windows when modifying records.
- Lower TTL at the right time before a release and verify actual TTL across multiple resolvers.
- Distinguish positive caching, negative caching, CNAME chains, and delegation caching.
- Design controlled DNS cutovers for Blue-Green or cloud endpoint transitions.
- Drill cache issues, clients pinning old IPs, and recovery times after rollback.

## 1. What Is DNS TTL?

TTL (Time To Live) is the duration a DNS resource record is permitted to stay in cache before a resolver must re-query the authoritative DNS system. TTL is usually expressed in seconds and published alongside the DNS answer.

For example, authoritative DNS returns:

```text
api.example.com.  300  IN  A  203.0.113.20
```

A value of `300` means a resolver can cache this A answer for up to 300 seconds from when it fetched the response. If a client queries a recursive resolver 120 seconds later, the remaining TTL returned by that resolver will typically be around 180 seconds. The TTL shown in `dig` output from a recursive resolver is usually the remaining lifetime of the cached entry, not necessarily the original TTL on the authoritative server.

### 1.1. TTL Applies per DNS Record Type

Common record types in traffic routing:

| Record | Role | Key Cutover Considerations |
| --- | --- | --- |
| A | Maps hostname to IPv4 | Resolvers may hold the old IPv4 until TTL expires |
| AAAA | Maps hostname to IPv6 | Must be checked separately; clients may prefer IPv6 and keep hitting the old endpoint |
| CNAME | Points hostname to another hostname | CNAME and target records have separate TTLs; inspect the full resolution chain |
| ALIAS/ANAME or record flattening | Provider-specific extension pointing to another service | TTL and update behavior depend on the provider; do not assume identical behavior to standard CNAME |
| NS | Specifies authoritative name servers for a zone | Delegation caching can affect provider or nameserver migrations |
| SOA | Zone administration metadata, including negative caching parameters | Resolvers use SOA data to determine negative answer cache duration per standards and config |

TTL is attached to a resource record set (RRset). In operations, check both A and AAAA, CNAME chains, provider alias records, and delegations whenever DNS zones or nameservers change.

### 1.2. TTL Is Not Authoritative Update Propagation Time

When a team switches an A record from the blue IP to the green IP, authoritative servers may return the new value shortly after the change is published. Resolvers that already cached the old value can keep returning the blue IP until their caches expire.

Two distinct operations must be separated:

- **Updating the authoritative zone:** modifying data on authoritative DNS servers and ensuring they all serve the same data.
- **Cache expiration:** recursive resolvers and clients stop using the old answer once its TTL expires or caches refresh.

If authoritative nameservers are out of sync or a provider has not finished publishing, resolvers may receive different answers depending on which server they query. That is a zone/provider deployment issue, distinct from resolvers holding stale answers per TTL.

## 2. Cache Layers That Affect Cutover Time

A lookup from an application for a hostname can traverse multiple layers. Depending on OS, runtime, browser, corporate network, and cloud provider, some layers may be skipped or added.

```mermaid
flowchart TD
    A[Application / Browser] --> B[Runtime or DNS library cache]
    B --> C[OS stub resolver]
    C --> D[Internal network DNS forwarder or cache]
    D --> E[ISP / Public DNS recursive resolver]
    E --> F[Authoritative DNS]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

### 2.1. Authoritative DNS

Authoritative servers answer with authoritative data for the zone, such as A/AAAA/CNAME records. TTL is published here. When updating records, verify all authoritative nameservers return the same new answer.

Commands to inspect NS records and query an authoritative server directly:

```bash
dig NS example.com
dig @ns1.example-dns.net api.example.com A +noall +answer
dig @ns1.example-dns.net api.example.com AAAA +noall +answer
```

The name `ns1.example-dns.net` is an example; replace it with the actual nameservers returned by the NS query.

### 2.2. Recursive Resolver

Recursive resolvers query DNS on behalf of clients and cache answers. These can be ISP resolvers, corporate DNS servers, public resolvers, or cloud/VPC resolvers.

Two clients on different networks can see different IPs at the same moment because they query resolvers with different cache states. Some resolvers enforce minimum/maximum TTL caps or serve expired entries during outages via serve-stale mechanisms. Thus, an authoritative TTL does not always create a uniform switchover moment across the entire Internet.

### 2.3. Stub Resolver and OS Cache

Applications normally call OS name-resolution APIs. The stub resolver may rely on a local cache, a background DNS service, or an organization-configured forwarder.

Windows examples:

```powershell
Resolve-DnsName api.example.com -Type A
Get-DnsClientCache
ipconfig /displaydns
```

`ipconfig /flushdns` can clear the local DNS cache for testing on a machine your team manages. It does not clear ISP caches, public resolvers, proxies, CDNs, or other users' machines; never use flushing cache on an operator's machine as proof that all clients have switched.

### 2.4. Browser, Runtime, and Application Caches

Browsers, the JVM, Node.js, .NET, HTTP libraries, and applications can have their own caching behavior. Some runtimes use internal configured lifetimes; some applications resolve a hostname once at startup and keep the IP in a connection pool; some HTTP clients tie DNS caching to a handler or connection lifetime.

When investigating clients still hitting the old endpoint, check:

- Does the application store IPs or resolution results in memory?
- Does the runtime have its own cache TTL or refresh policy?
- Does the HTTP client keep connection pools alive longer than the DNS TTL?
- Do sidecar proxies, service meshes, or outbound proxies cache DNS?
- Is the application configured with a hardcoded IP or `/etc/hosts` entry?

Never assume lowering TTL at the DNS provider forces every runtime to re-resolve hostnames immediately.

### 2.5. Connection Pools and Open Connections

DNS is only consulted when a client needs to resolve a hostname to establish a connection. Once a TCP, HTTP keep-alive, HTTP/2, gRPC, or WebSocket connection is open, changing DNS does not move that connection to the new IP.

Therefore, complete transition time also depends on:

- Connection pool and keep-alive lifetimes.
- Load balancer connection draining mechanisms.
- Request, stream, or WebSocket lifetimes.
- Client reconnect/resume capabilities.
- Runtime retry and DNS refresh policies.

If connections live for hours, lowering TTL to 30 seconds will not close those connections after 30 seconds. Applications and load balancers must enforce their own drain policies.

## 3. TTL, Positive Caching, and Negative Caching

### 3.1. Positive Caching

Positive caching stores answers that contain records, such as an A record for a hostname. The record's TTL determines how long a resolver can serve that data without re-querying the authoritative server.

When replacing the blue IP with the green IP, resolvers with blue still cached can keep returning blue for their remaining TTL. Once expired, the resolver re-queries and gets green if authoritative servers have published consistently.

### 3.2. Negative Caching

Negative caching stores results such as `NXDOMAIN` (the name does not exist) or `NODATA` (the name exists, but not the requested record type). Negative caching reduces repeated queries when names or records do not exist.

Negative cache duration is derived from SOA data and resolver rules, and may be subject to resolver-specific caps. If a team creates the green hostname after clients have already queried it while it did not exist, some resolvers may continue returning `NXDOMAIN` until the negative cache expires.

Therefore, when creating a new hostname for a release:

1. Create the record and verify authoritative servers answer properly before announcing the hostname to clients.
2. Verify resolvers are no longer serving negative responses from earlier queries.
3. Do not create a record right at cutover time and assume every client immediately knows the new name.

### 3.3. CNAME Chains and Multiple TTLs

Example:

```text
api.example.com.        60  IN CNAME api-green.provider.net.
api-green.provider.net. 300 IN A     203.0.113.80
```

Resolvers can cache the CNAME and the target A record according to their separate TTLs. If you only lower the CNAME TTL while the target A record still has a long cached TTL, the target IP change may not appear as quickly as intended. Inspect every link in the resolution chain and the actual A/AAAA records.

### 3.4. Delegation Caching and Changing Nameservers

If changing NS delegation or migrating DNS providers, resolvers can hold old nameserver information according to the NS/glue TTL in the parent zone. This is a separate DNS migration process that can take longer than updating an A record for a single hostname. Prepare the zone in parallel on both old and new systems, verify consistency before switching delegation, and keep the old system running while delegation caches remain active.

## 4. Estimating Cutover Time from TTL

### 4.1. Basic Timing Model

Suppose before cutover, a resolver cached the blue IP with an initial TTL \(T_{old}\). After authoritative DNS switches to green, that resolver can keep returning blue until the remaining old TTL expires.

A conservative estimate for waiting out old caches:

\[
T_{cache} \leq T_{old}
\]

Actual transition time must also include additional components:

\[
T_{switch} \approx T_{publish} + T_{cache} + T_{client} + T_{connection}
\]

Where:

- \(T_{publish}\): time for authoritative/provider updates to publish and sync.
- \(T_{cache}\): time recursive resolvers and intermediate DNS caches keep using old results.
- \(T_{client}\): runtime/application-specific caching or hostname refresh schedules.
- \(T_{connection}\): time existing connections remain in use or drain.

This is a planning model, not a strict upper bound. Serve-stale behavior, resolver TTL floors, applications ignoring TTL, or indefinitely lived connections can make actual duration longer.

### 4.2. Example with a 3600-Second TTL

Suppose `api.example.com` has a TTL of 3600 seconds (1 hour). The team switches the A record from the blue IP to the green IP at 10:00.

- A resolver that cached blue at 09:59 can hold blue for nearly 59 more minutes.
- A resolver that cached blue at 09:00 may have expired and will receive green on its next query.
- Clients holding open connections to blue can keep sending requests over those connections even after DNS returns green.

Therefore, after 10:00, clients hitting blue and clients hitting green can coexist simultaneously. Do not shut down blue immediately after updating the authoritative record.

### 4.3. Lowering TTL Before the Release

Suppose the current TTL is 3600 seconds and the team wants a 60-second TTL for cutover:

1. At least one old TTL cycle before cutover, lower the TTL from 3600 to 60 seconds.
2. Wait at least the full old TTL so resolvers holding records with the 3600 TTL expire.
3. Query multiple recursive resolvers and authoritative servers to verify remaining TTLs have dropped to the target level.
4. Only then update the A/AAAA value or corresponding route.
5. Keep the old backend running across an observation window long enough for stale caches and connections to clear.

If you lower TTL from 3600 to 60 seconds and change the IP at the same time, resolvers that already cached the old record can still hold it for the 3600-second TTL they previously received. Lowering TTL does not retroactively shorten existing cached entries.

### 4.4. Restoring TTL After Release

Once traffic stabilizes on the new endpoint and the rollback window permits, the team can raise TTL back to normal levels to reduce DNS query load. Raising TTL does not affect earlier answers cached with the low TTL; resolvers pick up the new TTL when they re-query.

Do not raise TTL too early if you might still need to reroute or roll back. A high TTL slows down the next switch because resolvers will cache the record longer.

## 5. Designing Cutover and Rollback with DNS

### 5.1. Pre-Cutover Preparation

Before the release:

- Identify the hostname, record types, authoritative provider, common recursive resolvers, and TTLs of all involved records.
- Check both A and AAAA, CNAME chains, alias records, NS delegations, and negative caches if a new hostname was created.
- Lower TTL well in advance based on the old TTL; verify actual TTL across multiple resolvers.
- Launch the green endpoint and verify health, capacity, TLS certificates, routing, and dependencies.
- Keep blue active and capable of serving requests while stale caches remain.
- Set up metrics split by hostname, IP, backend, version, and release.
- Define cutover thresholds, rollback triggers, and decision owners.

### 5.2. Cutover Sequence

1. **Preflight:** confirm green is Ready/healthy, has enough capacity, compatible data, and valid TLS for the hostname.
2. **Lower TTL beforehand:** drop TTL per plan and wait for the old TTL to expire.
3. **Update authoritative records:** change A/AAAA/CNAME or DNS routing config to point to green.
4. **Verify authoritative servers:** query each authoritative nameserver and confirm consistent answers.
5. **Monitor recursive resolvers:** query representative public, ISP, or corporate resolvers; observe remaining TTL and returned IPs.
6. **Monitor real traffic:** use logs/load balancer metrics to check whether requests still hit blue and watch for errors on green.
7. **Drain blue:** begin reducing capacity only after new traffic shifts, old connections drain, and metrics meet criteria.
8. **Maintain rollback window:** keep blue or the ability to restore blue available for the agreed duration.

### 5.3. DNS Rollback

If green fails, you can switch authoritative records back to blue. However, resolvers that already cached the green IP can keep returning green until the green answer's TTL expires. If green's TTL was 60 seconds, most TTL-compliant resolvers refresh around that window; custom caches, serve-stale, and open connections can still extend the tail.

Rollback procedure:

1. Revert authoritative records back to the blue IP/hostname.
2. Verify all authoritative servers return blue.
3. Monitor resolvers and logs to identify clients still receiving green.
4. Keep green serving or returning controlled errors while stale caches persist, if safe to do so.
5. Confirm blue has capacity to absorb the traffic again and dependencies are not overloaded.
6. Reconcile data, requests, and side effects generated on green.
7. Stop green only after valid traffic has ended and existing connections are handled.

**Key point:** changing TTL during rollback does not evict existing cached green entries. A resolver that cached green with a 300-second TTL can hold it for all 300 seconds, even after authoritative DNS reverts to blue with a 30-second TTL.

### 5.4. Do Not Use DNS for Exact Percentage Traffic Splitting

Some DNS providers support weighted records or geo/latency routing. However, weights typically govern DNS query responses, not exact HTTP request shares across all users.

For example, a 90/10 configuration does not guarantee 90% of requests hit blue and 10% hit green because:

- One recursive resolver can cache a single answer and serve many clients behind it.
- Resolvers serve vastly different numbers of users; client density per resolver is uneven.
- Clients may cache separately or keep long-lived connections open.
- A vs. AAAA queries, geography, ECS, and provider algorithms can skew results.

If you need Canary by request percentage or user cohort, use a gateway, load balancer, ingress, or service mesh with request-level weighted routing. DNS is better suited for switching hostnames/endpoints at name-resolution granularity while accepting a convergence window.

## 6. Example DNS Verification Commands

### 6.1. Query Multiple Recursive Resolvers

```bash
dig @1.1.1.1 api.example.com A +noall +answer
dig @8.8.8.8 api.example.com A +noall +answer
dig @9.9.9.9 api.example.com A +noall +answer
dig @1.1.1.1 api.example.com AAAA +noall +answer
```

The resolver addresses above are public DNS examples. In real environments, also query internal resolvers, VPNs, VPC/VNet DNS, and corporate DNS forwarders actually used by your applications.

### 6.2. Check Authoritative Servers and CNAME Chains

```bash
dig NS example.com
dig +trace api.example.com A
dig api.example.com A +noall +answer
dig api.example.com AAAA +noall +answer
dig api.example.com CNAME +noall +answer
```

`+trace` shows the resolution path from root/delegation down to authoritative servers. It does not replace querying each authoritative nameserver directly or inspecting recursive resolver caches.

### 6.3. Checking on Windows

```powershell
Resolve-DnsName api.example.com -Type A -Server 1.1.1.1
Resolve-DnsName api.example.com -Type A -Server 8.8.8.8
Resolve-DnsName api.example.com -Type AAAA
Get-DnsClientCache
```

If you need to test connectivity to a specific IP without relying on DNS caches, `curl` supports pinning a hostname to an address for that test request only:

```bash
curl --resolve api.example.com:443:203.0.113.80 https://api.example.com/health
```

This command still sends the proper hostname in the URL to verify the Host header and TLS SNI; it does not alter system-wide DNS. Replace the example IP with a reachable address in your lab.

### 6.4. Observing Transition Time from Logs

DNS queries alone do not show which IPs every client is actively using. Correlate with logs and load balancers:

- Add `backend_ip`, `target_group`, `version`, or `pod` fields to access logs.
- Track requests by backend IP and hostname.
- Compare blue/green request rates minute by minute.
- Record TLS errors, timeouts, connection resets, and retries.
- Track open connection counts on the old backend.

When blue traffic drops to zero, verify no valid clients or background jobs still rely on the old endpoint before tearing it down. Health checks, monitors, or static-IP clients may continue hitting blue; distinguish operational traffic from user traffic.

## 7. DNS Effects in Kubernetes and Cloud Environments

### 7.1. DNS in Kubernetes

Inside a cluster, Pods typically use the cluster DNS service (such as CoreDNS) to resolve Service names and external hostnames. CoreDNS can cache answers if the cache plugin is enabled; effective cache lifetime depends on upstream TTL, `cache` configuration, min/max bounds, and negative caching.

Items to verify:

- Internal Service names like `api.prod.svc.cluster.local` usually point to a stable ClusterIP; replacing backing Pods behind the Service does not require updating client DNS records.
- Headless Services return Pod IPs directly; clients may cache Pod IPs and must handle Pod replacement and TTLs properly.
- `ExternalName` returns a CNAME; clients and resolvers must resolve the target hostname as well.
- CoreDNS caching can retain positive/negative answers per configuration; check the Corefile and cache metrics if stale answers are suspected.
- JVMs or applications with built-in DNS caches may retain addresses longer than CoreDNS.

When shifting traffic between two Deployments in the same cluster, Service selectors or a service mesh are usually better suited than changing DNS per version. DNS primarily locates the Service; granular traffic shifting should live at a request-aware routing layer.

### 7.2. DNS in Cloud Environments

Cloud DNS services can combine alias records, health checks, failover, geo routing, or latency routing. TTL behavior can differ by record type and provider. Some alias records pointing to load balancers use provider-managed TTLs; some systems dynamically vary returned IPs based on health or resolver location.

During planning, check:

- Configured TTL vs. actual returned TTL.
- Whether health checks alter DNS responses or only backend target states.
- Whether VPC/VNet resolvers maintain separate caches or forward to corporate resolvers.
- Whether weighted routing applies per query or has a request-level mechanism.
- Whether DNS failover exhibits serve-stale, fail-open, or fail-closed behavior.
- Propagation times, API quotas, and record change audit history.

### 7.3. CDNs, Proxies, and Service Meshes

CDNs can cache HTTP responses independently of DNS TTL. Reverse proxies or service meshes can cache upstream DNS per their own TTLs or configured refresh intervals. Thus, updating a DNS record does not guarantee HTTP caches purge or proxies switch upstreams immediately.

Distinguish clearly:

- DNS cache: maps names to addresses.
- HTTP/CDN cache: stores responses by cache key and HTTP cache headers.
- Upstream discovery cache: proxy-maintained list of service endpoints.
- Connection pool: reuses connections to an already-selected endpoint.

If failures stem from stale responses, inspect `Cache-Control`, `Age`, CDN invalidation, and cache keys. If failures stem from proxies calling old backends, inspect proxy resolver/upstream refresh behavior. Do not rely on DNS TTL tweaks to solve every kind of caching issue.

## 8. Planning Measurable Cutovers and Rollbacks

### 8.1. Sample Schedule Table

| Milestone | Action | Required Evidence |
| --- | --- | --- |
| T-24 hours (example) | Lower TTL from 3600 to 60 seconds | Authoritative and recursive resolvers reflect target TTL; old TTL elapsed |
| T-30 minutes | Verify green, TLS, health, capacity, and metrics | Smoke tests pass; no drift or critical errors |
| T0 | Switch A/AAAA or routing record to green | All authoritative nameservers return new data |
| T+1 to T+5 minutes | Monitor resolvers and live traffic | Green request share climbs; blue continues serving stale caches |
| During rollback window | Keep blue ready | Capacity, data, and connections permit returning |
| On failure | Revert record to blue, verify, and reconcile | Resolvers shift back to blue; blue safely absorbs traffic |
| Completion | Raise TTL and decommission blue upon approval | Stale traffic gone, connections drained, release accepted |

Timelines are illustrative. If the old TTL is 24 hours, lower it 24 hours ahead; if a provider enforces a 300-second TTL floor, configuring 60 seconds will not yield a 60-second lifetime across resolvers. Base decisions on observed measurements.

### 8.2. Sizing the Old-Backend Retention Window

How long you keep blue running should cover:

1. The largest remaining TTL clients or resolvers might still hold.
2. Confirmed custom cache durations inside runtimes or proxies.
3. The longest allowed connection lifetime or drain duration.
4. Client retry and reconnect windows.
5. A buffer for non-compliant resolvers, serve-stale behavior, or static-IP clients.

You cannot always determine the exact upper bound for every client. For critical services, retain blue across an agreed conservative window while monitoring traffic and maintaining the ability to spin up capacity if keeping it warm long-term is infeasible.

### 8.3. Choosing TTL Based on Operational Goals

Short TTLs allow DNS changes to take effect faster when resolvers obey TTL, but increase DNS query volume to your provider and heighten sensitivity to authoritative outages. Long TTLs reduce queries and improve cache efficiency, at the cost of slower cutovers and rollbacks.

| Context | TTL Choice |
| --- | --- |
| Rarely changing hostnames, stable endpoints | Higher TTL to leverage caching and reduce queries |
| Planned releases with scheduled cutovers | Lower TTL far enough ahead; keep low across cutover and rollback window |
| Failover requiring fast reaction | Low TTL can help, but must be paired with health checks, load balancers, and connection handling |
| Uncontrollable resolvers/clients | Do not rely on TTL alone; keep old endpoints active and use a faster routing layer |
| DNS provider enforces a minimum TTL | Plan around effective observed TTL measured on resolvers, not just configured numbers |

## 9. Lab: Measuring DNS Caching and Cutover Time

Run this in a lab or staging environment with a test hostname. Never modify production DNS without an approved release window.

1. **Stand up two endpoints.** Create blue and green backends returning identifiable responses; enable access logs showing backend/version.
2. **Create a test hostname.** Configure an A/AAAA or CNAME record with a 300-second TTL; check authoritative and recursive resolvers.
3. **Collect cache baseline.** Query multiple resolvers, record IPs and remaining TTLs, and repeat at intervals.
4. **Lower TTL.** Change TTL from 300 to 30 seconds before cutover; wait at least one old TTL cycle and confirm resolvers receive the low TTL.
5. **Switch the record.** Point the authoritative record from blue to green; record publish timestamps and results from each resolver.
6. **Observe clients.** Run a client using OS DNS, a client with runtime caching, and a client holding long-lived connections; compare when each hits green.
7. **Measure traffic.** Inspect blue/green access logs, open connections, errors, and retries. Distinguish a resolver returning the new IP from actual requests reaching green.
8. **Drill rollback.** Revert the record to blue; time how long resolvers and clients take to return to blue while keeping green alive during stale caches.
9. **Test negative caching.** Query a non-existent hostname, then create the record; measure how long resolvers keep returning `NXDOMAIN` per negative TTL.
10. **Report.** Compute publish time, cache convergence, client refresh, connection drain, and total cutover/rollback duration.

Results table:

| Metric | Result |
| --- | --- |
| Initial TTL / lowered TTL | … |
| Time TTL lowered / cutover time | … |
| Largest remaining TTL observed before cutover | … |
| Authoritative sync time | … |
| First resolver to receive new IP | … |
| Last observed resolver to receive new IP | … |
| Runtime/app cache refresh time | … |
| Time old connections closed | … |
| Blue/green request ratio per minute | … |
| Errors, timeouts, and retries during cutover | … |
| Rollback time (authoritative / resolver / client) | … |
| Observed negative cache TTL | … |
| Safe time to decommission old backend | … |

**Completion criteria:** learners can explain TTL and cache layers; prove TTL reduction must precede cutover by at least one old TTL cycle; distinguish resolvers returning a new IP from clients moving connections; measure cutover and rollback times; and determine the old-backend retention window from observed evidence.

## 10. Pre-DNS-Cutover Checklist

- [ ] Listed the hostname and all related A, AAAA, CNAME, and alias records.
- [ ] Checked TTLs of target records in CNAME chains and delegations if applicable.
- [ ] Verified authoritative nameservers return consistent answers.
- [ ] Identified key recursive resolvers, forwarders, and client caches.
- [ ] Lowered TTL ahead of cutover by a full old TTL cycle and verified actual TTLs.
- [ ] Checked negative caching if creating a new hostname or record.
- [ ] Green is Ready with sufficient capacity, TLS certificates, and dependencies.
- [ ] Blue remains able to serve requests while stale caches persist.
- [ ] Metrics/logs identify backends and versions; live traffic is observable.
- [ ] Accounted for connection pools, HTTP/2, WebSockets, and drain times.
- [ ] Rollback records, operators, and trigger conditions are defined.
- [ ] Have a plan to reconcile data and side effects after changing routes.
- [ ] Decommission blue only after stale caches, connections, and traffic clear within the rollback window.
- [ ] TTL will be restored after the release stabilizes and rapid switching is no longer required.

**Operational principle:** TTL helps estimate DNS cache lifetimes, while actual traffic transition times are determined by resolvers, clients, runtimes, proxies, and open connections combined. Lower TTL before the release, measure responses across layers, keep the old endpoint alive long enough, and conclude the cutover only when logs and metrics confirm traffic has shifted safely.
