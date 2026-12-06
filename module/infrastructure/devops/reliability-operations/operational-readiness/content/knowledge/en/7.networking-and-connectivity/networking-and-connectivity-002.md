# Verifying DNS Resolution and Behavior When Records Change

DNS (Domain Name System) translates domain names or service names into information clients use to connect, such as IPv4 addresses, IPv6 addresses, or another target name. A production service can have healthy application instances, ample resources, and a normally functioning load balancer yet remain unreachable to users if DNS returns wrong answers, resolvers are unreachable, caches retain stale data, or record changes were untested.

In operational readiness evaluations, teams must prove that service names resolve correctly from actual environments and networks; records have clear owners, TTLs, and purposes; changes roll out in a controlled manner; and DNS failures can be detected and resolved. In particular, teams must understand cache lifetimes and application behavior after a record changes. Updating a record at the DNS provider does not mean all clients immediately use the new address.

This lesson covers the path of a DNS query, how to inspect different record types, the roles of authoritative name servers and recursive resolvers, how TTL and caching affect changes, and verification procedures before and after updates. These practices support the Operational Readiness Review (ORR) with repeatable, traceable evidence.

## 1. DNS in the Service Access Path

### 1.1. Service Names and Target Addresses

Users typically connect via names like `api.example.com` rather than memorizing IP addresses. The application or operating system sends a DNS query to find the appropriate answer. For an A record, the answer is typically an IPv4 address; for AAAA, an IPv6 address; for CNAME, the name points to another canonical name that must be resolved further.

DNS only solves target discovery. After receiving an address, the client still must establish a network connection, complete TLS if using HTTPS, pass authentication, and receive an application response. Thus, a successful DNS query does not prove the entire service is accessible. Conversely, an application tested by IP may work while the user-facing domain name is broken.

### 1.2. Basic Query Path

A query typically passes through the following components:

1. **Application or resolver library:** requests hostname resolution. The application may have its own cache or use the OS resolver.
2. **Operating system stub resolver:** checks its local cache and forwards the query to the configured recursive resolver.
3. **Recursive resolver:** looks up the answer in cache; if missing, queries DNS servers down the hierarchy.
4. **Root name server:** directs the resolver to the name server for the top-level domain such as `.com` or `.vn`.
5. **TLD name server:** directs the resolver to the authoritative name server for the zone containing the domain.
6. **Authoritative name server:** returns authoritative data for the zone, such as the address or CNAME of the queried hostname.
7. **Recursive resolver and client:** returns the result, typically accompanied by a TTL so cache layers know how long to store the answer.

In many enterprise networks, clients do not query public resolvers directly. They may use internal DNS forwarders, VPN resolvers, VPC/VNet resolvers, or Kubernetes-provided DNS. Therefore, testing must happen from where the service runs and where users connect, not only from an engineer's laptop.

```mermaid
flowchart TD
    A[Application / stub resolver] --> B[Recursive resolver]
    B -->|Cache hit| H[Cached answer]
    B -->|Cache miss| C[Root name server]
    C --> D[TLD name server]
    D --> E[Authoritative name server]
    E --> F[Record in zone]
    F --> B
    H --> G[Application connects to target]
    B --> G
```

The diagram depicts the conceptual flow. Actual resolvers may use forwarders, intermediate caches, DNS over HTTPS, or DNS over TLS depending on configuration. What needs verification is which resolver the client actually uses and what answer is actually returned.

### 1.3. Authoritative DNS and Recursive DNS

An authoritative name server stores and serves a zone's data. This is where records such as A, AAAA, CNAME, MX, TXT, NS, SOA, and CAA are managed. A zone may have multiple authoritative servers for high availability; these servers must hold consistent data via the provider's update or zone-transfer mechanisms.

A recursive resolver finds answers on behalf of clients. Resolvers may belong to an ISP, enterprise, cloud provider, or private network deployment. They cache results to reduce latency and query load. This cache can keep returning the old address until the TTL expires, or longer if the resolver applies serve-stale policies or custom TTL bounds.

During investigations, separate two questions: what data is the authoritative server currently publishing, and what data is the client's resolver currently returning? If the authoritative server already has the new record while the recursive resolver returns the old one, the cause may be an unexpired cache or the query path reaching a different zone/resolver.

## 2. Record Types to Identify

| Record type | Purpose | Items to verify |
|---|---|---|
| A | Maps hostname to IPv4 | Does the address match the intended environment, region, and endpoint? |
| AAAA | Maps hostname to IPv6 | Is IPv6 actually served and routed? |
| CNAME | Alias pointing to another canonical hostname | Is the CNAME chain valid, loop-free, and is the target active? |
| ALIAS/ANAME or provider equivalent | Maps a zone apex name to a dynamic target via provider-specific behavior | Behavior is provider-dependent; verify the A/AAAA answers resolvers receive |
| NS | Specifies authoritative name servers for the zone | Does delegation at the parent zone match the managing name servers? |
| SOA | Zone administrative info, serial, and timers | Is serial updated; are refresh/retry/expire and negative-cache TTL appropriate? |
| MX | Specifies mail exchanger | Are priority and target hostname correct? |
| TXT | Stores text, often for verification and email policies | Is value complete, syntactically valid, and not split/corrupted during updates? |
| CAA | Restricts which CAs may issue certificates for the domain | Does the policy allow the current CA to issue or renew certificates? |
| SRV | Publishes service hostname, port, and priority/weight | Do clients support SRV and does the record match port/target? |
| PTR | Maps IP address back to a name | Is the reverse zone managed by the rightful owner of the IP block? |

Not every application uses all record types. Inventorying should focus on records that actually affect service flows, certificates, email, ownership verification, or platform integrations.

### 2.1. Zone Apex and CNAME

The zone apex is the root name of a zone, such as `example.com`. By traditional DNS rules, a CNAME cannot coexist with other records at the same owner name, so many providers forbid placing a CNAME directly at the apex. Some providers support ALIAS, ANAME, or CNAME flattening to offer similar behavior, though those are provider-specific features.

When changing the apex, verify both the record type shown in the control plane and the actual A/AAAA answers resolvers receive. Do not assume a provider's alias record behaves identically to a standard CNAME.

### 2.2. CNAME Chains

A hostname may point through multiple CNAMEs before reaching an A/AAAA record. Each link can have its own TTL and status. Long chains increase query steps and add potential failure points. Check the final target, avoid loops, avoid pointing to decommissioned hostnames, and identify owners even for intermediate names managed by providers.

### 2.3. Split-Horizon DNS

Split-horizon DNS returns different answers depending on query source or network. For instance, `api.internal.example` might return a private address inside VPN/VPC while remaining unpublished on the public internet; a public name might return a public load balancer. This is intentional in many systems, though easily confusing when testing from the wrong network.

Service documentation must describe internal and external views, corresponding resolvers, required networks/VPNs, and expected results. Do not treat differing answers as an error if they align with split-horizon policy; at the same time, ensure internal views do not accidentally leak internal addresses or sensitive services externally.

## 3. TTL, Caching, and Change Effective Time

### 3.1. What Is TTL?

TTL (Time To Live) is the duration a DNS answer may be cached before a resolver needs to revalidate it. TTL is typically expressed in seconds. For example, a TTL of 300 allows a resolver to cache an answer for roughly 5 minutes.

TTL is not a guarantee that every client switches addresses after exactly that many seconds. Some applications, runtimes, proxies, service meshes, or operating systems maintain their own caches; some resolvers enforce minimum/maximum TTL bounds or serve stale data when upstream is unreachable. Already established TCP/TLS connections can also keep using the old address after DNS has changed.

### 3.2. Cache Layers

When modifying a record, consider the following layers:

- Caches in application libraries or runtimes.
- Operating system caches or local DNS forwarders.
- Caches in internal, ISP, or public recursive resolvers.
- Caches in proxies, service meshes, CDNs, or connection coordinators.
- Connection pools, keep-alive connections, or connections opened before the record changed.

Consequently, running `dig` on one machine does not suffice to conclude all clients received the new record. Check actual resolvers across environments and observe application connection behavior after changes.

### 3.3. Record TTL and Negative Caching

Resolvers can also cache non-existence results such as NXDOMAIN or lack of matching data for a query type. Negative caching is typically governed by SOA parameters and resolver policies. If a new hostname was just created after a client had already queried it and received NXDOMAIN, some clients may continue seeing errors until the negative cache expires.

This matters when creating new hostnames, changing delegation, or moving a record from non-existent to populated. Include both positive and negative checks in the change plan, especially if applications already queried the new name before record creation.

### 3.4. TTL Does Not Replace a Rollout Plan

Lowering TTL before switching endpoints can shorten how long caches hold the old address, but it must be done far enough in advance for resolvers holding the previous TTL to expire. If lowered right before the switchover, resolvers that cached the earlier value may retain it until the old TTL runs out.

Additionally, know whether the provider enforces a minimum TTL, whether resolvers override TTLs, and whether applications cache longer than DNS. If all cache layers cannot be controlled, design a transition period where both old and new endpoints operate simultaneously.

## 4. Testing DNS Resolution

### 4.1. Testing from the Right Environment

First determine which resolver the client uses. Test from:

- Hosts or containers running the service.
- Pods or workloads inside Kubernetes, if running in a cluster.
- Office networks, VPNs, or VPCs/VNets used by internal users.
- The external internet if the public hostname serves customers.
- Backup regions or sites if a multi-region/DR strategy exists.

Results can vary across locations due to split-horizon, forwarding rules, private zones, caches, or network policies. Record the resolver, timestamp, environment, and hostname when gathering evidence.

### 4.2. Using Tools on Linux and macOS

`dig` lets you specify record types, resolvers, and query authoritative servers directly.

```bash
# Query default resolver for IPv4
dig api.example.com A

# Check IPv6
dig api.example.com AAAA

# Check aliases and resolution chain
dig api.example.com CNAME
dig +trace api.example.com

# Query a specific recursive resolver
dig @1.1.1.1 api.example.com A

# Query a specific authoritative server
dig @ns1.example-dns.net api.example.com A

# Display only answers and TTL
dig +noall +answer api.example.com A

# Check zone NS and SOA
dig example.com NS
dig example.com SOA
```

`+trace` helps observe the hierarchy from root down to authoritative servers. Querying an authoritative server directly verifies zone data, whereas querying a recursive resolver shows what answer clients receive from that resolver. Not every environment allows querying root or authoritative servers directly; firewalls may restrict DNS UDP/TCP port 53.

### 4.3. Using PowerShell on Windows

`Resolve-DnsName` supports querying records and specifying DNS servers:

```powershell
# A and AAAA via default resolver
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA

# Specify DNS resolver
Resolve-DnsName api.example.com -Type A -Server 10.0.0.53

# Check zone records
Resolve-DnsName example.com -Type NS
Resolve-DnsName example.com -Type SOA
Resolve-DnsName example.com -Type CAA

# Inspect local client cache (permissions and availability depend on OS)
Get-DnsClientCache

# Clear client cache for controlled testing
Clear-DnsClientCache
```

Clear caches only for explicit testing purposes. Clearing the local cache can alter investigation evidence and does not clear recursive resolver caches or application-level caches. Save outputs before clearing if investigating an incident.

### 4.4. Using nslookup When Other Tools Are Unavailable

```text
nslookup api.example.com
nslookup -type=A api.example.com 10.0.0.53
nslookup -type=NS example.com
nslookup -type=SOA example.com
```

`nslookup` is useful for quick checks, though `dig` typically provides richer detail when analyzing TTLs, flags, authority sections, DNSSEC, or traces.

### 4.5. Reading DNS Results

When examining outputs, pay attention to:

- **Status:** `NOERROR`, `NXDOMAIN`, `SERVFAIL`, `REFUSED`, or timeout. These indicate different conditions.
- **Answer:** returned record, target hostname, address, and TTL.
- **Authority:** authoritative or SOA info useful when no answer is returned.
- **Additional:** supplementary data such as name server addresses.
- **Flags:** `AA` indicates an authoritative answer; `RD` and `RA` relate to recursion; `AD` may indicate DNSSEC-validated data from the resolver.
- **Server:** the resolver that answered the query.
- **Query time:** query duration, compared under identical conditions across multiple runs.

Do not assume `NOERROR` always means the hostname has an address. A query can succeed yet contain no record of the requested type (NODATA). Distinguish NODATA from NXDOMAIN: a non-existent name versus an existing name with no data for that record type are two distinct cases.

### 4.6. Verifying DNSSEC When Used

DNSSEC lets resolvers verify authenticity and integrity of DNS data via signatures and a chain of trust. When a zone uses DNSSEC, record or key changes must follow signing and rollover procedures. A wrong DS record at the parent, expired signatures, or mismatched DNSKEY/RRSIG records can cause validating resolvers to return SERVFAIL even when record data looks right on the authoritative server.

If a DNSSEC error is suspected, compare results from validating and non-validating resolvers per approved investigation procedures, checking DS/DNSKEY/RRSIG and zone signing status. Never disable validation as a default fix; restore the proper chain of trust.

## 5. Verifying Application Behavior After Resolution

### 5.1. Checking Connectivity to the Returned Address

After resolution, check whether the application can connect to the right endpoint and port. For HTTPS, verify TLS certificate, hostname/SAN, SNI, certificate chain, and application response. `curl` can observe the HTTP flow:

```bash
# Test connection using current DNS
curl -v https://api.example.com/health

# Force hostname to use a specific IP while preserving Host/SNI
curl --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
```

`--resolve` is helpful for testing a new endpoint before changing public DNS. It does not prove resolvers have updated; it only forces `curl` to use the specified IP for that hostname and port. Do not use example addresses in production; substitute approved IPs.

On Windows, `Test-NetConnection api.example.com -Port 443` checks TCP connectivity. This command does not fully verify TLS or business logic, so pair it with HTTP health checks or test transactions.

### 5.2. Connection Pooling and Existing Connections

DNS is typically queried when an application establishes a new connection. Existing HTTP keep-alive connections, connection pools, or TCP sessions may keep using the old address after a record changes. When testing an endpoint migration, observe both new and open connections, connection reuse policies, and how long old connections remain open.

For JVM applications, the runtime may cache resolution results per security/network address cache settings. Other runtimes may behave similarly. Do not assume DNS TTL automatically governs every application cache; inspect runtime documentation, resolver configs, and behavior in real environments.

### 5.3. Checking in Kubernetes

Pods typically use DNS resolvers configured via `/etc/resolv.conf` and CoreDNS or an equivalent cluster component. Internal services can be resolved via names such as `orders.default.svc.cluster.local`. Test from a representative pod to verify search domains, nameservers, `ndots`, network policies, and DNS reachability.

Example check commands inside a container with DNS tools:

```bash
cat /etc/resolv.conf
nslookup orders.default.svc.cluster.local
dig kubernetes.default.svc.cluster.local A
dig api.example.com A
```

When cluster DNS fails, check CoreDNS pods, service IP, endpoints, logs, CPU/memory, upstream resolvers, and network policies. Check both internal names and external hostnames because they may traverse different processing paths.

### 5.4. Verifying from Multiple Resolvers and Locations

For public hostnames, test at least the authoritative name servers and several independent recursive resolvers relevant to target users. For private DNS, test resolvers in each key VPC/VNet, VPN, or site. Record which resolver was used to avoid comparing two different views.

If answers differ, determine whether the discrepancy stems from TTL/cache, split-horizon, delegation, forwarding rules, geo/weighted routing, or zone synchronization issues. Never conclude "DNS hasn't propagated yet" without knowing exactly which layer is holding the stale answer.

## 6. Safe DNS Change Procedure

### 6.1. Preparing the Change

A DNS change request should state:

- Zone, hostname, record type, and current value.
- New value, target TTL, and change objective.
- Affected environments, user groups, regions, or services.
- Related CNAME, alias, A/AAAA, load balancer, CDN, and certificate dependencies.
- Zone owner and approver.
- Test plan before, during, and after the change.
- Success criteria, stop thresholds, and rollback plan.

Save a snapshot or export zone configuration before the change per governance processes. For high-impact changes, check zone files, related records, delegation, and DNSSEC. Avoid updating unrelated records simultaneously, as it makes root-cause isolation harder if errors occur.

### 6.2. Lowering TTL Before Endpoint Cutover

If migrating from an old IP to a new IP and wanting shorter caching windows, lower the TTL ahead of cutover. Reference procedure:

1. Confirm current TTL and provider/resolver minimum TTL policies.
2. Lower TTL to an agreed value, such as 300 seconds.
3. Wait at least the duration of the old TTL after the TTL change is published by authoritative servers; verify target resolvers see the new TTL.
4. Prepare the new endpoint, certificates, health checks, capacity, firewalls, and logging.
5. Switch the record per plan while keeping the old endpoint active during the transition period.
6. Check authoritative and recursive resolvers, then verify application connectivity and transactions.
7. Once stable and past the transition window, consider raising TTL back to normal operational levels.

For example, if the old TTL was 3600 seconds and is lowered to 300 seconds, a resolver that cached the 3600 TTL before the change may retain the old answer for nearly an hour. Only after the old TTL expires will the resolver fetch the new value with the shorter TTL. Actual duration also depends on caches and resolver policies.

### 6.3. Switching Records and Maintaining Compatibility

When switching endpoints, keep both old and new endpoints active concurrently for a sufficient window whenever possible. The new endpoint must be verified independently before publication. For A/AAAA changes, check both IPv4 and IPv6; some clients prefer IPv6 and will fail if AAAA points to an address not properly served.

For CNAMEs, verify the final target and every link in the chain. For weighted or geo-routing, verify answer ratios from multiple resolvers and regions. For health-check-based DNS failover, verify health checks reflect real business health and measure actual failover time.

### 6.4. Monitoring During the Transition Period

Monitor:

- Successful query rate, NXDOMAIN, SERVFAIL, and timeouts.
- Address distribution returned from key resolvers/regions.
- TCP connections, TLS handshakes, HTTP statuses, latency, and application errors.
- Traffic arriving at both old and new endpoints.
- Health checks, error rates, and capacity on both endpoints.
- User feedback or regional synthetic checks.

Close the change only when agreed criteria are met and no critical clients still rely on the old endpoint. If traffic to the old endpoint cannot be observed directly, observe a waiting period and verify via destination system logs or metrics.

### 6.5. Rollback

DNS rollback usually means restoring the old record, though caching prevents rollback from taking effect instantaneously. Resolvers that cached the new address may keep using it until TTL expires. Therefore, the new endpoint must remain capable during the transition or another tested fallback must exist.

The rollback plan must state the exact records and values to restore, who has authority to execute, how to verify authoritative/recursive servers, waiting periods, client checks, and exit conditions. Editing a record in the control plane must not be treated as proof that rollback is complete.

## 7. DNS Failure Scenarios to Practice

| Scenario | Common symptoms | Initial check direction |
|---|---|---|
| NXDOMAIN | Resolver reports name does not exist | Check hostname, zone, record, delegation, and negative cache |
| NODATA | Name exists but lacks requested record type | Check record type, A/AAAA/CNAME, and application config |
| SERVFAIL | Resolver cannot complete query | Check authoritative reachability, DNSSEC, delegation, and upstream errors |
| Timeout | No DNS response received | Check resolver, UDP/TCP 53, firewall, route, and resolver load |
| Stale record | Client still receives pre-change IP | Check remaining TTL, resolver cache, app cache, and connection pools |
| Wrong split-horizon | Internal or external clients get unexpected IP | Check resolver, view, forwarding rules, and private zone associations |
| Broken CNAME | Misdirected chain, loop, or unresolvable target | Trace each link and check the final target |
| DNSSEC validation error | Some resolvers return SERVFAIL while others return data | Check DS, DNSKEY, RRSIG, and zone signing status |
| Wrong delegation | Authoritative servers answer differently or lack data | Check parent NS, SOA serial, and zone synchronization |
| Broken IPv6 | Client prefers AAAA yet IPv6 connection fails | Check AAAA, routes, firewalls, listeners, and TLS on IPv6 |

When an incident occurs, collect hostname, query type, resolver, timestamp, network location, full response, and application connection result. A screenshot of `nslookup` output without resolver or timestamp is usually insufficient for cross-team comparison.

## 8. DNS in Common Architectures

### 8.1. Internal DNS and Private Zones

Private zones resolve only within associated networks or through authorized resolvers. Check VPC/VNet associations, conditional forwarding, DNS peering, and query permissions. When a workload moves to another subnet or account, a private zone may no longer be visible even though the record still exists.

Do not publish internal records to public zones without approved justification. Verify split-horizon so internal and external answers match their intended purpose.

### 8.2. DNS in Kubernetes

CoreDNS or an equivalent DNS service typically resolves internal service names and forwards external queries outside the cluster. Manage replicas, resource limits, autoscaling, disruption budgets, upstreams, caching, plugins, and stub domain configs. Monitor query errors, latency, cache hits, forward failures, and pod health.

Service or endpoint changes in Kubernetes can update internal records faster than public TTLs, yet clients may still cache or keep old connections. Do not assume deleting a pod immediately causes all clients to connect to the new endpoint.

### 8.3. Load Balancers, CDNs, and Geo/Weighted Routing

DNS may return one or more load balancer/CDN addresses, or select answers by region, weight, or health check. Test actual records from multiple locations, health checks, TTLs, and provider failover behavior. Returned addresses may differ by resolver or query location.

If using weighted routing for canary deployments, returned record ratios do not necessarily equal exact request ratios to backends because caching, resolvers, and connection reuse skew distribution. Measure actual backend traffic to verify.

### 8.4. External Provider DNS

For hostnames managed by SaaS or partners, know who has permission to update, TTLs, and support SLAs. Some services require specific CNAME, TXT, or CAA records for domain verification, routing, or certificate issuance. Store instructions and support reference IDs, but never store secret tokens in operational documentation.

## 9. ORR Evidence and Criteria for DNS

### 9.1. Evidence to Prepare

| Item | Evidence | Verification method |
|---|---|---|
| Zone ownership | Owner, registrar/provider, admin access, and escalation path | Confirm on-call can reach the right owner and knows the change process |
| Record inventory | List of hostnames, record types, values, TTLs, and purposes | Reconcile against endpoints, service profile, and environments |
| Delegation | Parent NS, SOA, serial, and authoritative servers | Query each authoritative server and compare answers |
| Resolver path | Resolvers per environment, forwarding, and private zones | Test from workloads, VPN/VPC, and user networks |
| Cache behavior | TTL, negative cache, app/runtime cache, and connection reuse | Perform test change and observe clients over time |
| Change procedure | Plan for TTL reduction, cutover, monitoring, and rollback | Run a drill or review controlled changes |
| Application behavior | Health checks, TLS, HTTP, and representative transactions | Test new endpoint via hostname/SNI and synthetic transactions |
| Monitoring | DNS error rate, resolver health, latency, and alert routing | Trigger error queries in test env or verify configured alerts |

Evidence must tie to hostname, zone, environment, resolver, timestamp, and configuration version. If using screenshots, include the query command and host details. Prefer saving reproducible outputs or reports.

### 9.2. Readiness Criteria

DNS can be considered ready for the service when:

- Critical hostnames and records are inventoried with owners and purposes.
- Authoritative zones, delegation, and name servers respond consistently.
- Resolver paths in required environments are verified.
- A/AAAA/CNAME and related records point to the correct endpoints.
- TTL, negative caching, and application caches are accounted for in change plans.
- The application connects and passes health checks/transactions by domain name, not just by IP.
- Change, monitoring, and rollback procedures exist with authorized executors.
- Alerts and runbooks enable detecting, diagnosing, and escalating DNS failures.

If a critical hostname lacks an owner, production resolvers are untested, or rollback lacks a plan for clients holding stale caches, record the finding and assess impact before deciding Go.

## 10. Example: Migrating an API to a New Load Balancer

Suppose `api.shop.example` currently points to old load balancer `203.0.113.20` with a 3600-second TTL. The team needs to migrate to new load balancer `198.51.100.40` for an infrastructure upgrade.

**Preparation:** The team confirms the new load balancer has an HTTPS listener, a valid certificate for `api.shop.example`, healthy backends, firewall permissions for traffic, and monitoring dashboards. The old endpoint stays active. The DNS owner prepares the record change and backs up the current configuration.

**Lowering TTL:** The team lowers TTL to 300 seconds and waits at least the duration of the old TTL after authoritative servers publish the new value. They query authoritative and target recursive resolvers to confirm the new TTL is observed. If resolvers still return the old TTL, cutover does not proceed.

**Testing the new target:** Use `curl --resolve` to send requests to the new IP while keeping hostname and TLS SNI intact. Verify the health endpoint, test transactions, logs, and metrics. Run checks from critical networks and confirm both IPv4/IPv6 if published.

**Cutover:** Update the A record to the new address. Query authoritative servers, then internal resolvers and representative public resolvers. Monitor requests arriving at both old and new load balancers, plus DNS, TLS, HTTP errors, and latency. Keep the old endpoint serving throughout the transition window.

**Completion:** Once key resolvers and clients use the new endpoint, negligible traffic remains on the old endpoint, and metrics are stable, the team closes the change and may raise TTL per policy. If errors spike, restore the old record while keeping both endpoints active because some clients may already have cached the new address.

**ORR evidence:** Save the change request, before/after TTLs, authoritative and recursive query outputs, `curl --resolve` results, dashboards, cutover timestamp, duration the old endpoint continued receiving requests, and rollback drill results. This evidence demonstrates the team understands both DNS and real client behavior.

## 11. Pre-Production DNS Verification Checklist

### Zones and Records

- [ ] List of critical hostnames, record types, values, TTLs, and purposes exists.
- [ ] Zones have owners, providers, administrative permissions, and escalation paths.
- [ ] NS delegation, SOA, and authoritative servers are verified.
- [ ] A, AAAA, CNAME, or aliases return the correct endpoints per environment.
- [ ] CNAME chains are free of loops or defunct targets.
- [ ] Split-horizon and private zones are documented and tested on the proper networks.
- [ ] DNSSEC and CAA are verified when used by the service.

### Resolvers and Caching

- [ ] Resolvers used by workloads, pods, VPNs, and target users are known.
- [ ] Answers from both authoritative and recursive resolvers are verified.
- [ ] Positive TTL, negative caching, and serve-stale policies are understood.
- [ ] Caches in runtimes, OS, proxies, and connection pools are accounted for.
- [ ] Both IPv4 and IPv6 are tested if the hostname publishes both A and AAAA.

### Changes and Incident Response

- [ ] Procedures exist for lowering TTL, cutover, monitoring, and raising TTL after stabilization.
- [ ] New endpoints are verified for network, TLS, health, and business logic.
- [ ] Plans exist to keep old endpoints running during the cache transition period.
- [ ] Rollback plans account for resolvers/clients retaining the new address.
- [ ] Alerts and runbooks exist for NXDOMAIN, SERVFAIL, timeouts, and wrong records.
- [ ] Change evidence is tied to hostname, resolver, timestamp, and environment.

## 12. Common Pitfalls

**Testing only one resolver.** One resolver's cache may have expired while another retains the old record. Check resolvers actually used by users and workloads.

**Confusing authoritative update with complete propagation.** Authoritative servers may serve the new data while recursive resolvers still cache the old data. Identify the remaining TTL and specific cache layer.

**Lowering TTL right before cutover.** Resolvers already holding the old TTL are not retroactively affected. Lower TTL beforehand and wait for the old TTL to expire.

**Shutting down the old endpoint too early during transition.** Clients may keep using the old address due to caching or connection reuse. Maintain the old endpoint long enough based on risk and observed evidence.

**Testing DNS without testing the application.** Records may be right while TLS, firewalls, listeners, or backends fail. Test connections and transactions via the hostname.

**Ignoring AAAA.** Some clients prefer IPv6 and fail to connect even though the A record is correct. Verify IPv6 routes, firewalls, and listeners.

**Ignoring negative caching.** Newly created names may still receive cached NXDOMAIN from resolvers. Factor negative TTL into hostname creation plans.

**Not checking DNSSEC.** Wrong DS or signature records can cause validating resolvers to return SERVFAIL. Check the chain of trust instead of disabling validation arbitrarily.

**Treating record rollback as complete rollback.** Caches may continue returning the new address after the record is reverted. Keep endpoints compatible and verify from resolvers/clients.

## 13. Maintaining DNS as an Operational Capability

DNS must be managed as a production dependency with an owner, inventory, monitoring, and change process. Service profiles should link to zones, critical records, resolver paths, dashboards, alerts, and runbooks. Every hostname needs a purpose, environment, owner, and target endpoint; unused records must be verified before deletion.

After architectural changes, region migrations, load balancer swaps, new private networks, or provider changes, review records and resolvers again. Periodically audit delegation, certificates, CAA, DNSSEC if applicable, TTLs, orphaned records, and resolver reachability. Practicing a change with rollback helps the team validate both procedures and cache timings.

In ORR, DNS evidence must connect hostname to resolver, resolver to endpoint, and endpoint to application behavior. When the operations team understands which records are served, who owns them, how clients cache them, and how to handle changes, the service has a solid basis for maintaining stable connectivity and safe handoff.
