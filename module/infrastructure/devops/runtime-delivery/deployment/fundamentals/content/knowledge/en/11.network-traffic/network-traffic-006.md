# DNS Update Latency, Caching, and Route Changes

When migrating an application to a new server or load balancer, updating a DNS record does not mean every user immediately reaches the new destination. Some recursive resolvers still hold the old answer in cache; operating systems, libraries, or applications may cache further; and open TCP and HTTP connections continue using the already-established path. Consequently, for a period of time, users may be routed to both old and new destinations.

Within the deployment lifecycle of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, DNS and network route changes must be treated as a process with latency and intermediate states. Teams must understand TTLs, caching layers, routing update mechanisms, how to verify results from multiple vantage points, and how to preserve availability throughout the transition.

## 1. Why Don't DNS Changes Take Effect Simultaneously?

DNS resolves a domain name into routing information such as an IP address or another target name. When a record is updated in authoritative DNS, the change is stored where the DNS zone is managed. However, users usually query through a recursive resolver. The resolver can reply from cache rather than querying the authoritative server on every visit.

A simplified resolution path:

~~~text
Application / Browser
        |
        v
Local stub resolver / OS cache
        |
        v
Recursive DNS resolver
        |
        v
Authoritative DNS server
        |
        v
DNS record: name -> destination
~~~

Different layers can hold answers for different durations. Thus, after a record changes, some clients already receive the new IP while others still receive the old one. This is commonly called DNS propagation, though in many situations the delay comes primarily from cache expiration and resolver behavior rather than a record needing to be sequentially copied to every machine on the Internet.

Beyond DNS, the actual path also depends on application caches, proxies, CDNs, service discovery, and existing connections. Checking a single DNS query from the deployer's workstation is not enough to prove all users have moved to the new destination.

## 2. How Does TTL Govern DNS Cache Duration?

TTL (Time To Live) is the duration a DNS answer may be cached before a resolver needs to re-verify it. TTL is typically configured in seconds per record.

Example:

~~~dns
api.example.com.  300  IN  A  203.0.113.20
~~~

In this example, the TTL is 300 seconds, or 5 minutes. A resolver receiving this answer can serve the cached record while it remains valid. Once TTL expires, the resolver must query again for fresh data if a client requests resolution.

TTL is not a guarantee that every client updates in exactly that many seconds. Some resolvers or libraries enforce minimum or maximum TTL caps; clients may maintain separate caches; and DNS negative caching has its own rules. Already-established connections do not re-query DNS for every request.

A low TTL lets DNS changes be observed sooner, at the cost of higher query volume to DNS servers. A high TTL reduces queries and improves cache utilization, but extends how long stale answers may be served. Choose TTL based on service characteristics, change frequency, and recovery requirements.

## 3. Caching Layers That Can Hold the Old Destination

Not every cache is controlled by authoritative DNS. When investigating why a group of users still hits the old target, inspect each layer:

| Layer | Data that may be held | What to check |
|---|---|---|
| Recursive resolver | `A`, `AAAA`, `CNAME`, and related records | Remaining TTL, which resolver is answering |
| OS or local DNS cache | Recent resolution results | OS cache and local resolver service |
| Runtime or library | DNS cache in JVM, runtime, or HTTP client | Cache policy and app-configured lifetime |
| Browser or client | Resolution results or open connections | Custom cache behavior and connection pools |
| Proxy or CDN | Origin, route, or upstream config | Cache duration and edge config state |
| Service discovery | Instance addresses or endpoints | Sync interval and client cache |

An application might use a 60-second DNS TTL while its runtime pins addresses longer under its own settings. In that case, lowering the TTL in authoritative DNS will not automatically force the application to re-resolve after 60 seconds.

Connection pools add another stateful layer. An HTTP client may keep reusing an already-open TCP connection to the old IP without performing a new DNS lookup. To shift its path, understand when connections close, expire, or get recreated.

## 4. Distinguishing DNS Cache from Open Network Connections

DNS only locates an address when a client needs to establish a connection. Once a TCP or QUIC connection is established, subsequent requests can keep traveling over that connection without re-resolving the domain name.

This matters during traffic cutovers:

- HTTP keep-alive can maintain a connection to the old target after the DNS record changes.
- HTTP/2 can multiplex many requests over a single long-lived connection.
- WebSockets and streaming connections can stay open for extended periods.
- Connection pools can reuse connections to previously resolved addresses.
- Mobile clients or IoT devices can keep connections open across DNS changes.

Consequently, real migration times can exceed the TTL. To retire the old destination, coordinate DNS with connection draining, connection timeouts, reconnect policies, and keeping both destinations live during the transition window.

Never shut down the old server right after seeing one DNS lookup return the new IP. Verify traffic to the old destination has dropped to an acceptable level, long-lived connections have finished or shifted per plan, and no critical clients depend on the old target.

## 5. Low vs. High TTL: Choosing by Operational Goal

Low TTLs fit services needing fast destination swaps or DNS-based failover. High TTLs fit stable, infrequently changing endpoints where reducing DNS query load matters.

| Characteristic | Low TTL | High TTL |
|---|---|---|
| Cache duration | Short | Long |
| Resolver query rate | Typically higher | Typically lower |
| Visibility of DNS changes | Potentially faster | Potentially slower |
| Impact if authoritative DNS fails | Resolvers cache for less time | Resolvers can keep serving cached data longer |
| Best suited for | Frequently changing targets, planned cutovers | Stable, rarely changing domains |

A very low TTL does not guarantee instant cutover. Nor does it replace health checks, routing policies, or load-balancer-level failover. For systems requiring precise traffic percentages or sub-second/few-second shifts, controlling traffic at the load balancer, service mesh, or gateway works better than changing DNS.

## 6. Lowering TTL Before a Cutover

When planning an IP or hostname change, lower the TTL ahead of cutover. Do this early enough so resolvers holding the old TTL have a chance to expire before you edit the record.

Example:

1. The current record has a TTL of 3600 seconds (1 hour).
2. At least one old-TTL window before cutover, reduce the TTL to 300 seconds.
3. Wait at least the old TTL duration so most caches pick up the lower TTL.
4. When the release window arrives, change the destination address.
5. Check resolution across multiple resolvers and monitor traffic to both old and new targets.
6. Keep the old destination running for the defined transition window.
7. Once stable and free of dependencies on the old target, consider restoring a longer TTL.

This example assumes resolvers honor the published TTL. In practice, resolvers may clamp TTLs or clients may hold custom caches, so post-change monitoring remains essential.

If you lower the TTL right before editing the record, resolvers still holding answers under the old TTL can continue serving the old IP until their cache expires. Lowering a TTL does not flush existing cached entries.

## 7. DNS `A`, `AAAA`, `CNAME`, and Related Records

When updating a destination, review all record types tied to the service name:

- **`A`:** maps a name to an IPv4 address.
- **`AAAA`:** maps a name to an IPv6 address.
- **`CNAME`:** creates an alias pointing to another domain name; resolvers continue resolving the target name.
- **`SRV`:** provides host and port info for certain protocols or service discovery systems.
- **`TXT`:** may hold verification or service config data; not used in place of regular routing records.

A hostname may carry both `A` and `AAAA` records. If you update only `A` while `AAAA` still points to the old target, IPv6-preferring clients continue hitting the old system. Check both address families if the service supports IPv6.

With `CNAME`, changes can involve both the `CNAME` record's TTL and the TTLs of downstream records in the resolution chain. Inspect both the alias name and the final target name. Long `CNAME` chains add resolution steps and complicate troubleshooting.

Do not check with only an `A` query. Verify the actual record types clients use and the full resolution chain.

## 8. DNS Negative Caching and Non-Existent Domain Errors

Resolvers can also cache negative answers, such as `NXDOMAIN` (name does not exist) or `NODATA` (name exists without the requested record type). This reduces repeated queries for non-existent names, but can delay visibility of a newly created record.

Negative caching duration depends on the zone's `SOA` record and resolver rules. Consequently, if a new hostname is created right before deployment, clients that queried it earlier may keep receiving negative answers for a while.

To reduce risk:

- Create and verify new hostnames well before the cutover window.
- Confirm both authoritative and recursive answers.
- Check for both `NXDOMAIN` and `NODATA` when troubleshooting.
- Do not assume adding a record makes it instantly resolvable for every client.
- If a new hostname is needed, add and test it prior to cutover.

## 9. Route Changes at the Load Balancer and Gateway Layer

DNS usually chooses a target at the hostname level. Once requests arrive at a load balancer or gateway, that component distributes requests across multiple internal targets.

A common model:

~~~text
Client
  |
  v
api.example.com
  |
  v
DNS -> Load balancer
          |
          +---- Target group A (stable)
          |
          +---- Target group B (new version)
~~~

In this model, DNS stays unchanged while traffic shifting happens inside the load balancer. This generally offers tighter ratio control, health checks, connection draining, and faster rollbacks than changing DNS for every release.

Route-changing mechanisms may include:

- Adding or removing targets from a pool.
- Shifting a percentage of requests to a new target group.
- Routing by header, cookie, path, or user group.
- Shifting traffic by region or availability zone.
- Using a service mesh or gateway to control routes across versions.

Each mechanism has trade-offs. Request-percentage routing does not necessarily split evenly per user; cookie routing keeps a user on the same version; regional shifts can create uneven regional impact.

When changing routes, verify new target health checks, protocol compatibility, capacity, and open-connection handling. Targets added to a pool must not take traffic before passing readiness.

## 10. DNS Weighted Routing Is Not an Exact Load Splitter

Some DNS providers support weighted records or weighted routing, returning different targets according to weights—for example, steering a fraction of queries to the new IP and the rest to the old IP.

However, DNS weights typically operate on DNS answers, not individual HTTP requests. Recursive resolvers cache answers and serve many clients behind one resolver; one DNS answer can drive huge request volume throughout its cache lifetime. Thus, a 10% weight does not guarantee exactly 10% of requests or 10% of users reach the new target.

Weighted DNS works for coarse-grained transitions, but should not be treated as an exact request-ratio splitter. For per-request, per-user, or per-session canaries, use a load balancer, gateway, service mesh, or application-level cohorting.

## 11. Controlled Sequencing for DNS and Route Changes

A destination migration plan can follow these steps:

1. **Prepare the new target:** deploy artifacts, config, certificates, and dependencies; check readiness and capacity.
2. **Verify the access path:** test the new address via temporary hostname, controlled host override, or test endpoint.
3. **Prepare DNS:** lower TTL early enough if editing records; verify `A`, `AAAA`, `CNAME`, and related records.
4. **Update routes:** update target groups, gateways, or DNS records per plan.
5. **Monitor both sides:** measure requests, errors, and connections to old and new destinations; segment by version, region, and client where possible.
6. **Preserve rollback capability:** keep the old destination live long enough and maintain data compatibility across versions during transition.
7. **Complete cutover:** decommission the old target only after traffic, long-lived connections, and critical clients meet exit criteria.
8. **Stabilize configuration:** restore standard TTLs or clean up temporary routes once the release is stable.

Never change DNS and immediately power off the old target in one step without a transition window. While caches still hold old data, clients will continue reaching the old address.

## 12. Verifying DNS from Multiple Vantage Points

After updating records, check both authoritative servers and recursive resolvers. Querying an authoritative server confirms source data updated; querying public or internal resolvers reveals what answers clients actually see.

Linux examples:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
dig @1.1.1.1 api.example.com A
dig @8.8.8.8 api.example.com A
~~~

On Windows, you can use:

~~~powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
~~~

These commands are examples. Public resolvers represent only some viewpoints; enterprise users may use internal resolvers, VPNs, ISPs, or custom DNS proxies. Test from networks and regions relevant to real users.

When reading outputs, inspect:

- Returned record data.
- Remaining TTL in cached answers.
- Which resolver answered.
- Any `CNAME` chain.
- Whether `A` and `AAAA` align with the plan.
- Whether `NXDOMAIN` or `NODATA` appears on certain resolvers.

Do not flush cache on a single deployment workstation and conclude DNS has updated system-wide. Flushing affects only the local cache within that host or service.

## 13. Observing Live Traffic to Confirm Actual Routing

DNS lookups provide one piece of evidence, but live traffic shows where clients actually arrive. After changes, observe the load balancer, ingress, gateway, and application.

Signals to monitor:

- Request counts by target, version, region, and status code.
- New connections and existing open connections on the old target.
- Rates of reset requests, timeouts, or routing errors.
- Connection draining and deregistration states.
- TLS handshake errors and DNS resolution errors.
- p50, p95, and p99 latency at each target.
- Business request success rates.

If the load balancer produces access logs, inspect which target served each request. In application logs, include version or release ID to verify which build handled traffic. Avoid logging personal data or tokens solely to trace routing.

Some clients may stick to the old target even after DNS changes because connections remain open. Comparing app logs and load balancer logs distinguishes DNS caching from persistent connections. If old connections must close, follow drain and reconnect policies mindful of user impact.

## 14. Rollback When DNS or Route Changes Cause Failures

Route rollbacks require pre-change config records, a still-running old destination, and post-revert verification. However, a DNS rollback is no faster than the original shift: resolvers may cache the new answer while other clients still hold the old one.

Key principles:

- Keep the old destination live throughout the defined rollback window.
- Record pre-change DNS and route values, including TTLs and target groups.
- Maintain permissions and rapid procedures to revert configurations.
- Do not delete old certificates, data, or resources before the recovery window closes.
- After rollback, verify authoritative DNS, recursive answers, and live traffic.
- Inspect data written while both destinations were active.

If the new version wrote data in a schema incompatible with the old version, shifting traffic back may be unsafe. Coordinate route rollbacks with data compatibility, forward fixes, or reconciliation procedures.

For errors isolated to one target group, shifting traffic at the load balancer is faster and more precise than editing DNS. DNS rollback fits situations where the hostname target or load balancer itself must be reverted.

## 15. Example: Migrating an API to a New Load Balancer

A team needs to move **api.example.com** from an old load balancer to a new one. The new load balancer already has a target group running the new application version.

**Before cutover:** the team deploys the new app and verifies TLS certificates, health checks, database connectivity, and key APIs. They lower the DNS TTL from 3600 to 300 seconds well ahead of time and wait out the old TTL.

**During cutover:** the team updates the `A` or `CNAME` record per design so the hostname points to the new load balancer, while checking answers across authoritative DNS, internal resolvers, and selected external resolvers.

**During transition:** some clients still hit the old load balancer. Both old and new load balancers continue serving; logs are segmented by target and version. The team monitors errors, latency, open connections, and business success rates.

**Once stable:** traffic to the old load balancer drops to negligible levels, long-lived connections have drained per policy, and key clients confirm normal operation. Only then does the team decommission old resources and consider restoring a longer TTL.

If the new load balancer develops faults, the team reverts the record to the old target and continues serving while resolvers update. Because DNS rollback also lags, the old load balancer must stay operational until traffic stabilizes back on it.

## 16. DNS and Network Route Change Checklist

Before making changes, review:

- [ ] New target is ready, passes health checks, and has adequate capacity.
- [ ] All related records are identified, including `A`, `AAAA`, `CNAME`, and `SRV` if applicable.
- [ ] TTL was lowered early enough relative to the old TTL if faster cutover is required.
- [ ] Negative caching and OS, runtime, browser, or proxy caches have been considered.
- [ ] Long-lived connections and connection pools that may stick to the old target are accounted for.
- [ ] Load balancer or gateway has clear drain and route-update policies.
- [ ] Both authoritative and recursive answers are verified across multiple resolvers.
- [ ] Telemetry segments traffic by target, version, and region.
- [ ] Old target remains operational during the transition and rollback windows.
- [ ] Explicit criteria exist for decommissioning the old target and restoring TTL once stable.
- [ ] Rollback plan accounts for DNS caching, open connections, and data compatibility.

DNS and route changes are state transitions, not instantaneous switches. TTL controls only part of cache lifetimes; resolvers, runtimes, and clients keep their own state; and open connections stay on old paths until closed or replaced. By lowering TTLs early, running both targets during overlap, controlling traffic at the right layer, and verifying against live traffic telemetry, teams can shift routes cleanly while preserving recovery paths if the new target fails.
