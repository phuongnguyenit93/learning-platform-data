# Detecting Service-Impacting Network, DNS, and Load Balancing Failures

A successful request depends on multiple infrastructure components: the client must resolve the service name, establish a network connection, complete TLS, traverse a VIP or load balancer, and reach a healthy backend. A failure at any layer can surface externally as timeouts, increased latency, or HTTP 5xx errors. If operations monitors only application status, the team can detect the impact without knowing whether to investigate DNS, the network path, the load balancer, or the backend.

In **DEVOPS_ALERTING_STRATEGY**, infrastructure alerting must pinpoint the failing layer and the scope of affected services. This lesson shows how to build signals for DNS, network connectivity, and load balancing; distinguish failure types; correlate telemetry from clients, resolvers, network paths, and backends; set actionable thresholds; and write runbooks for on-call verification, mitigation, and path testing.

## 1. Viewing the Request Along Its Full Path

When a user calls an API by hostname, the request typically traverses the following chain:

~~~mermaid
flowchart LR
    A[Client or workload] --> B[Local stub resolver]
    B --> C[Recursive DNS resolver]
    C --> D[Authoritative DNS]
    A --> E[Network path]
    E --> F[VIP or Load Balancer]
    F --> G[Healthy backend pool]
    G --> H[Application and dependencies]
~~~

Different layers can produce similar symptoms while having distinct root causes:

| Layer | Common Failures | Client-Side Symptoms |
|---|---|---|
| DNS | Unexpected NXDOMAIN, SERVFAIL, timeout, wrong or stale record | Unable to resolve IP, slow resolution, connecting to old endpoint |
| Network | Packet loss, broken route, firewall drop, NAT/conntrack exhaustion, MTU mismatch | Connect timeout, reset, fluctuating latency |
| TLS | Expired certificate, wrong SNI, handshake failure, protocol/cipher mismatch | TLS error, handshake timeout |
| Load balancer | VIP unreachable, listener error, unhealthy targets, skewed distribution | 502/503/504, connection reset, request timeout |
| Backend | Process crash, exhausted thread pool, slow dependency, queue backlog | HTTP 5xx, slow response, health check failure |

You need visibility from multiple vantage points:

- **Client-side probes:** test the actual journey used by applications or users.
- **Resolver telemetry:** shows what requests DNS servers receive, which response codes they return, and how long lookups take.
- **Network/node telemetry:** detects drops, retransmissions, RTT, and network resource limits.
- **Load balancer telemetry:** reveals listener health, connections, target health, queueing, and upstream errors.
- **Backend telemetry:** confirms whether the application receives, processes, and responds to requests.

No single telemetry source is sufficient to determine root cause. Multi-layer correlation prevents paging the wrong team.

## 2. Building Diagnosable DNS Signals

DNS must be checked for both resolution outcome and resolution duration. A critical hostname can encounter several cases:

- **NOERROR:** query succeeded; verify the record returns the expected IP and record type.
- **NXDOMAIN:** name does not exist. For an active production hostname, this may indicate zone misconfiguration, a deleted record, or querying the wrong name. For intentionally nonexistent names, NXDOMAIN is normal.
- **SERVFAIL:** the resolver could not complete the query, potentially due to upstream issues, DNSSEC validation failures, authoritative servers, or resolver configuration.
- **REFUSED:** the server rejected the query due to policy or ACL.
- **Timeout:** no response received before deadline; may result from packet loss, overloaded resolvers, firewalls, or unresponsive upstreams.
- **Wrong or stale response:** DNS succeeds, but the returned address is no longer valid, points to the wrong region, or references an old endpoint.

Do not treat every NXDOMAIN as an incident. Know which hostnames are expected to exist, what query type is being checked, and where the query originates.

### DNS Signals to Collect

| Signal | What to Observe |
|---|---|
| Query rate | Abnormal surges or drops in query traffic |
| Response code | Proportions of NOERROR, NXDOMAIN, SERVFAIL, REFUSED |
| Lookup latency | p50/p95/p99 resolver response time |
| Timeout rate | Percentage of queries receiving no response |
| Upstream health | Recursive resolver's ability to reach authoritative/upstream servers |
| Cache behavior | Cache hit/miss ratios, TTLs, and negative caching |
| Record correctness | Hostname returns expected addresses per environment/region |
| Probe success | Resolution results from multiple clients or vantage points |

With CoreDNS, common metrics include `coredns_dns_requests_total`, `coredns_dns_responses_total`, and the histogram `coredns_dns_request_duration_seconds_bucket`. Exact metric names, labels, and availability depend on version, plugins, and configuration; verify them against actual metrics endpoints before using in rules.

Example 5-minute DNS error response ratio:

~~~promql
sum by (instance) (
  rate(coredns_dns_responses_total{
    rcode=~"SERVFAIL|REFUSED|FORMERR"
  }[5m])
)
/
sum by (instance) (
  rate(coredns_dns_requests_total[5m])
)
~~~

This ratio reflects error responses at the resolver. Do not lump NXDOMAIN into generic errors without filtering by hostname or workload, since many NXDOMAIN queries can be legitimate. To monitor specific critical hostnames, use dedicated synthetic DNS probes instead of adding high-cardinality query names to every metric.

Example p95 DNS processing duration from a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, instance) (
    rate(coredns_dns_request_duration_seconds_bucket[5m])
  )
)
~~~

The unit of the result depends on the histogram unit exposed by the exporter. Verify units and buckets before setting thresholds.

## 3. Checking DNS from the Client Perspective

Resolvers may be healthy while workloads still fail to resolve due to search domain settings, `ndots`, local stubs, NetworkPolicies, or runtime DNS caches. Conversely, a probe running on a node might succeed while pods or clients in another region fail.

Place probes at representative locations:

- Inside each critical cluster or network segment.
- Within the same namespace or runtime context as the protected workload.
- From an external vantage point to verify public DNS and public endpoints.
- From each region if the service uses active-active or regional failover.

With Prometheus Blackbox Exporter, the DNS module tests hostname resolution and exports signals such as `probe_success`, `probe_duration_seconds`, and `probe_dns_lookup_time_seconds` depending on version and module. A passing probe proves only that the specific query from that vantage point succeeded at check time.

Example alert for persistent DNS probe failures:

~~~yaml
groups:
  - name: infrastructure-dns-alerts
    rules:
      - alert: CriticalServiceDnsProbeFailed
        expr: probe_success{job="critical-dns-probe"} == 0
        for: 2m
        labels:
          severity: page
          team: platform-network
        annotations:
          summary: "Failed to resolve critical service hostname"
          description: "Check resolver, DNS response code, and probe vantage point."
          runbook_url: "https://runbooks.example/network/dns"
~~~

If only a single probe fails, determine the scope before paging. You can require multiple vantage points to fail together, or correlate with real client error rates. For an essential hostname, a single probe failure may warrant a ticket or page depending on service policy; base the decision on impact and probe reliability.

### TTL and Negative Caching

TTL governs how long resolvers can cache a record. During IP changes or failovers, clients may continue using old addresses until cached TTLs expire. Negative caching can retain NXDOMAIN responses for a period, preventing newly created records from being seen immediately by some clients.

When investigating incidents after DNS changes, check:

- Record TTL before and after the change.
- Zone/SOA negative TTL configuration.
- Caches at recursive resolvers, node-local caches, and runtimes.
- Differences in answers between internal and public resolvers.
- When the record was updated relative to when clients started re-resolving.

Never assume authoritative DNS updates take effect immediately across all clients. Runbooks must account for cache lifetimes and how to query the exact resolver used by the workload.

## 4. Detecting TCP and TLS Connection Failures

If DNS returns the right address but clients cannot connect, distinguish TCP failures from TLS failures and HTTP errors.

A connection check typically progresses through phases:

1. Resolve hostname to IP.
2. Establish a TCP connection to the address and port.
3. Perform the TLS handshake if using HTTPS.
4. Send the HTTP request.
5. Receive the response and measure processing time.

Blackbox Exporter HTTP probe metrics can break timing down by phase: resolve, connect, tls, processing, and transfer. Verify exact names and labels against the deployed version.

| Phase | Signals | Causes to Inspect |
|---|---|---|
| Resolve | DNS lookup time, probe success | Resolver, record, cache, upstream |
| Connect | TCP connect time, timeout, reset | Route, firewall, security group, listener, SYN backlog |
| TLS | TLS handshake duration, certificate validity, handshake error | Certificate, SNI, protocol, cipher, trust chain |
| Processing | Time to first byte, response latency | Load balancer, backend, dependency |
| Transfer | Response transfer time, bytes, reset | Network throughput, connection close, large payload |

If the DNS probe succeeds but TCP connect fails, do not open a DNS incident. If TCP connect succeeds but the TLS handshake fails, check certificates, SNI, and listener config. If TLS completes but HTTP returns 502/503/504, dig into the load balancer and backend.

An aggregate alert can watch for failed probes:

~~~promql
probe_success{job="critical-service-https"} == 0
~~~

Do not rely on this expression alone to determine root cause. Display phase timings and detailed probe results in dashboards or runbooks.

## 5. Monitoring Packet Loss, Retransmissions, and Network Latency

Network faults do not always break connectivity completely. Packet loss and retransmissions typically raise latency, reduce throughput, and cause intermittent timeouts.

Key signals:

- **RTT/latency:** round-trip time between test points.
- **Packet loss:** percentage of packets failing to reach the destination or elicit a response.
- **TCP retransmission:** segments that must be resent.
- **Connection resets:** connections closed abnormally.
- **Interface drops/errors:** packets dropped or errored at the NIC/interface.
- **Route changes:** changes in next hop, BGP path, or routing tables.
- **MTU/fragmentation:** large packets failing to traverse due to path MTU or blocked ICMP.
- **NAT/conntrack pressure:** exhaustion of connection tracking tables or source ports.
- **Firewall/ACL drops:** policies blocking traffic or health checks.

Node Exporter on Linux commonly exposes metrics such as `node_network_receive_drop_total`, `node_network_transmit_drop_total`, `node_netstat_Tcp_RetransSegs`, and `node_netstat_Tcp_OutSegs` if the corresponding collectors are enabled. Verify active collectors and metrics before use.

Example approximate TCP retransmission ratio:

~~~promql
sum by (instance) (
  rate(node_netstat_Tcp_RetransSegs[5m])
)
/
clamp_min(
  sum by (instance) (
    rate(node_netstat_Tcp_OutSegs[5m])
  ),
  1
)
~~~

This is a host-level indicator, not an exact packet loss measurement for a specific service or path. It can be affected by traffic mix and retransmission behavior. Correlate with point-to-point probes, interface drops, and client latency.

Example interface drop monitoring:

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total[5m])
  +
  rate(node_network_transmit_drop_total[5m])
)
~~~

Increasing values can point to an interface issue, though they do not by themselves prove user impact. Check traffic levels, error counters, NIC saturation, and service probes on the same node.

### Distinguishing Single-Node vs. Path-Wide Failures

If multiple workloads on the same node experience increased retransmissions, drops, or timeouts, suspect the node, NIC, kernel, or node network path. If only one service fails while other workloads remain normal, check policies, ports, destinations, security groups, or that specific backend.

If multiple nodes in one region fail while other regions stay healthy, inspect routes, firewalls, NAT gateways, peering, or regional network fabric. If only one client network has trouble, inspect DNS resolvers, proxies, or the client-side ISP path.

## 6. Detecting Network Resource Exhaustion

Some failures stem not from routing or packet loss, but from depleted connection resources:

- Conntrack table nearly full, causing new connections to be dropped.
- NAT gateway running out of ports or showing rising allocation failure rates.
- Client ephemeral ports exhausted due to too many short-lived connections or `TIME_WAIT`.
- SYN backlog or accept queue full.
- File descriptor or socket limits reached.
- Proxy/load balancer connection pool exhausted.
- High TLS handshake CPU or a sudden spike in new connections.

Signals to monitor include current entries vs. limit, allocation errors, connection states, active/idle connections, accept queue overflows, socket errors, and connection creation rates. Exact metric names depend on kernel, exporter, cloud provider, or network appliance; standardize them into service- and node-level dashboards.

Do not page solely because connection counts are high. Assess utilization relative to limits, growth rate, allocation failures, and impact on new requests. A conntrack table steady at 90% may merit a ticket; if it is climbing rapidly and new connections fail, page.

## 7. Observing Load Balancers and Target Pools

The load balancer sits between clients and backends. Monitor both the listener/front-end and the target/backend pool.

Essential signals:

| Signal | Meaning |
|---|---|
| Healthy target count | Number of backends eligible to receive traffic |
| Unhealthy target count | Backends removed from the pool or failing health checks |
| Request rate | Traffic entering the listener |
| 4xx/5xx response rate | Error response ratio; distinguish client, LB, and backend errors |
| Target response time | Time taken by backends to process requests |
| LB processing/queue time | Time spent in the LB or waiting for connections |
| Active/new connections | Connection load and connection creation rate |
| Connection errors/resets | Failures establishing or maintaining upstream connections |
| TLS handshake errors | TLS errors on listener or target side |
| Backend distribution | Request balance across targets |
| Health check latency/failure | LB ability to probe backends |

Specific metrics vary across NGINX, Envoy, HAProxy, cloud load balancers, or appliances. Standardize these concepts into internal dashboards or recording rules while keeping raw metrics available for deep investigation.

### Health Checks Must Reflect Serving Capability

A health check that only verifies a process is running can return success even when the backend cannot process real requests. Conversely, an overly deep health check tied to every downstream dependency can mark the entire backend pool unhealthy if one minor dependency fails.

Distinguish between:

- **Liveness:** Is the process alive or does it need restarting?
- **Readiness:** Is the instance ready to receive traffic?
- **Dependency health:** Are databases, caches, or upstreams healthy?
- **Synthetic user journey:** Does the real path through DNS, LB, and backend succeed?

Health checks should be fast, stable, have sensible timeouts, and verify the exact capability the LB needs to route traffic. Never let a non-essential dependency eject the entire target pool.

## 8. Distinguishing Load Balancer Errors from Backend Errors

An HTTP 5xx does not automatically mean the load balancer is broken. Inspect the response origin and related metrics.

| Symptom | Likely at LB | Likely at Backend |
|---|---|---|
| Rising 502 | Cannot connect upstream, invalid upstream response, reset | Process closed connection, crashed, or protocol mismatch |
| Rising 503 | No healthy targets left, listener/pool out of capacity | All backends rejecting or unready |
| Rising 504 | LB timed out waiting for upstream | Backend or dependency processing too slowly |
| Connection reset | LB closed connection, idle timeout, or config mismatch | Backend reset socket or restarted |
| Rising latency with low 5xx | Queue/connection saturation at LB | Slow CPU, thread pool, database, or dependency |
| Only one target failing | Health check or routing to that specific target | Bad instance, config drift, or resource exhaustion |

Correlate LB access logs, target health, upstream connect time, response time, and application logs using a shared request ID or trace ID. Never put request IDs in alert labels; use them in logs and traces to trace individual requests.

If the LB reports 503 with zero healthy targets, check health checks, listeners, target registration, and LB-to-backend connectivity first. If targets remain healthy while application 5xx errors climb, investigate the application and dependencies.

## 9. Detecting Skewed Traffic Distribution Across Backends

A pool with multiple healthy targets where a few targets receive most of the traffic can create hot spots. Causes include load-balancing algorithms, sticky sessions, connection reuse, misconfigured weights, newly registered targets not yet receiving traffic, or inconsistent health checks.

Compare per target:

- Request rate or active connections.
- Response latency and 5xx rate.
- CPU/memory and queue depth.
- Health check status and target registration time.
- Session persistence/stickiness.
- Target weights or priorities.

A simple indicator compares the highest target request rate to the median or total request rate across targets. Do not enforce one absolute threshold across all pools because traffic patterns and balancing algorithms differ. View distribution alongside latency, saturation, and error rates to avoid alerting on intentional imbalance.

If one target is hot while others sit idle, inspect sticky sessions, connection draining, weights, and load-balancing algorithms. If all targets are hot together, the issue is likely pool-wide capacity or a traffic surge.

## 10. Combining Synthetic Probes and Real Traffic Telemetry

Synthetic probes test controlled journeys from a vantage point. Real user monitoring or application telemetry reflects actual requests. Both have strengths and limits:

| Source | Strengths | Limitations |
|---|---|---|
| Synthetic DNS/TCP/HTTP probes | Proactive checks even with zero traffic | Represents only the probe origin and scripted scenario |
| Client-side telemetry | Captures actual workload/user experience | May lack data if clients fail to send telemetry |
| Resolver metrics | Distinguishes response codes, latency, and resolver saturation | Does not show the journey beyond DNS |
| Network/node metrics | Detects interface errors, retransmissions, resource pressure | May not pinpoint which specific requests were impacted |
| Load balancer metrics | Shows target health, connections, and upstream errors | Depends on vendor-specific metrics/labels |
| Application metrics | Shows handled requests, status codes, and latency | Cannot see requests that never reached the app |

Run probes through the exact hostname, port, TLS SNI, and path real clients use. Internal probes hitting backend IPs cannot replace probes hitting the public hostname and load balancer. Conversely, public probes alone cannot isolate failures inside an internal cluster.

When probes fail while real traffic succeeds, check probe location, firewalls, DNS views, credentials, or probe config. When real traffic fails while probes succeed, the issue may affect only a subset of clients, routes, or network regions.

## 11. Correlating Signals to Pinpoint the Failing Layer

An investigation dashboard should align signals on the same timeline and breakdown dimensions:

- Service, environment, region, and cluster.
- DNS response codes, lookup latency, and probe results.
- TCP connect time, retransmissions, packet drops, and RTT.
- TLS handshake results and certificate status.
- LB healthy/unhealthy targets, 5xx, queue, active connections, and upstream latency.
- Backend request rate, error ratio, latency, and saturation.
- Deployments, DNS changes, route/firewall changes, and LB configuration changes.

Quick inference table:

| DNS Probe | TCP Connect | TLS | LB/Backend | Investigation Focus |
|---|---|---|---|---|
| Fail | Not reached | Not reached | No requests | DNS, resolver, records, cache |
| Pass | Fail | Not reached | No requests at LB | Routing, firewall, NAT, listener/VIP |
| Pass | Pass | Fail | TLS errors at listener/client | Certificate, SNI, protocol, trust |
| Pass | Pass | Pass | LB has no healthy targets | Target registration, health checks, backend reachability |
| Pass | Pass | Pass | LB receives requests, upstream timeouts | Backend, dependencies, pool saturation |
| Pass | Pass | Pass | LB and backend healthy, clients still fail | Client-specific path, proxy, DNS view, or region |

This table guides initial triage; it does not replace checking logs and direct evidence. An incident can impact multiple layers simultaneously—for instance, a routing fault breaking health checks and causing the LB to eject all targets.

## 12. Designing Alerts by Impact and Scope

Infrastructure alerts should clearly state:

- Which layer has a problem: DNS, network, TLS, load balancer, or backend.
- Which service, environment, region, or cluster is affected.
- Which signal breached its threshold and for how long.
- How many vantage points or targets are impacted.
- Whether real traffic is impacted or only probes are failing.
- Which owner receives it and which runbook guides remediation.

Example alert for high CoreDNS SERVFAIL ratio:

~~~yaml
groups:
  - name: dns-alerts
    rules:
      - alert: CoreDnsServfailRatioHigh
        expr: |
          (
            (
              sum by (instance) (
                rate(coredns_dns_responses_total{rcode="SERVFAIL"}[5m])
              )
              /
              sum by (instance) (
                rate(coredns_dns_requests_total[5m])
              )
            ) > 0.05
          )
          and on (instance)
          (
            sum by (instance) (
              increase(coredns_dns_requests_total[5m])
            ) > 100
          )
        for: 5m
        labels:
          severity: ticket
          team: platform-network
        annotations:
          summary: "High DNS SERVFAIL ratio on resolver"
          description: "Check upstream resolvers, authoritative DNS, and DNSSEC."
          runbook_url: "https://runbooks.example/network/dns"
~~~

The 5% threshold and minimum 100 queries in 5 minutes are examples. The volume guard prevents drawing conclusions from tiny sample sizes; numerator and denominator use the same window and instance set. Tune thresholds to baseline traffic and client impact scope. When an essential hostname fails to resolve from multiple clusters or regions, paging may be appropriate per SLO and user impact.

Example alert when no healthy backends remain:

~~~yaml
groups:
  - name: load-balancer-alerts
    rules:
      - alert: LoadBalancerNoHealthyTargets
        expr: lb_healthy_targets{service="checkout", environment="production"} == 0
        for: 1m
        labels:
          severity: page
          team: commerce-platform
        annotations:
          summary: "Load balancer has no healthy backends for checkout"
          description: "Check target registration, health checks, and LB-to-backend connectivity."
          runbook_url: "https://runbooks.example/network/load-balancer"
~~~

The `lb_healthy_targets` metric is a standardized illustrative name, not a default metric across all load balancers. Replace it with your actual metric and verify labels, units, and semantics before deploying.

Do not page merely because one target is unhealthy if the pool has ample capacity and SLIs are steady. Conversely, when an entire pool loses healthy targets or real requests suffer widespread 503/504 errors, page immediately per policy.

## 13. Avoiding Noisy Probe Alerts and Missing Telemetry

Probes can fail because of the probe runner itself, a different DNS view, firewalls blocking the probe source, or endpoints requiring authentication. Separate probe failures from real user impact.

Safeguards:

- Run multiple vantage points covering critical network paths.
- Ensure probes use the exact hostname, SNI, port, and protocol as clients.
- Choose timeouts aligned with SLOs, not so short they cause false positives.
- Monitor scrape success and probe freshness separately.
- Enforce minimum request volume guards on ratios.
- Distinguish `no data` from `0`.
- Never rely on a single probe to declare an entire service down without an explicit policy.
- Audit changes to probe config, credentials, and firewalls.

If a probe has no data, never interpret that as a passing probe. Create separate alerts for missing telemetry or scrape failures whenever probes are critical to incident detection.

## 14. DNS Investigation Runbook

When a DNS alert fires, the on-call engineer can follow this sequence:

1. Identify the hostname, record type, resolver, client vantage point, and start time.
2. Check probe success and DNS response code: NXDOMAIN, SERVFAIL, REFUSED, or timeout.
3. Query the hostname using the exact resolver the workload uses; compare against other resolvers if helpful.
4. Inspect authoritative records, zone, delegation, DNSSEC, and TTL.
5. Check CoreDNS/recursive resolver logs, upstream health, CPU, memory, and request rate.
6. Inspect node-local caches, negative caches, and workload search domains.
7. Identify recent changes: records, zones, resolver config, NetworkPolicies, or deployments.
8. If a record is wrong, roll back or fix DNS following approved procedures.
9. Re-verify from multiple vantage points and wait for cached TTLs to expire.
10. Monitor real requests and SLIs after recovery.

Do not flush caches broadly without understanding the impact; doing so can trigger a query spike and overload resolvers.

## 15. Network Path and Load Balancer Investigation Runbook

When DNS is correct yet requests still fail:

1. Test TCP connect to the VIP/port from a client or probe in the same network segment.
2. Compare RTT, packet loss, retransmissions, and interface drops across involved nodes.
3. Check routing tables, next hops, firewalls/ACLs, security groups, NAT, and conntrack.
4. Check MTU/path MTU if only large payloads or specific flows hang.
5. Inspect TLS certificates, SNI, handshakes, and listener configuration.
6. Examine LB access logs, connection errors, active connections, queues, and healthy target counts.
7. Verify health check path, timeout, expected status, and target registration.
8. Compare response codes generated by the LB against those returned by backends.
9. Check backend saturation, application logs, dependency latency, and connection pools.
10. Correlate deployments or route/LB/firewall changes around the start time.
11. Execute rollback or failover following approved runbooks.
12. Verify using probes and real traffic from affected vantage points.

When isolating faults, change one variable at a time and record the result. Avoid changing DNS, firewall, and LB policies simultaneously, as it obscures which change restored service.

## 16. Testing Alert Paths and Failure Scenarios

An infrastructure alerting strategy must be drilled, not merely verified by glancing at dashboards.

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Critical hostname returns SERVFAIL | DNS alert fires per threshold and volume | Resolver, upstream, and receiver |
| Intentionally nonexistent hostname returns NXDOMAIN | No false page | Policy distinguishing expected NXDOMAIN |
| DNS record changes while old TTL stays cached | Different answers observed during cache lifetime | TTL and cache behavior |
| DNS probe fails at one vantage point | Alert scoped appropriately per policy | Avoid declaring system-wide outage |
| DNS passes but TCP connect times out | Network/connectivity alert | DNS team not misassigned as owner |
| TCP passes but TLS handshake fails | TLS/certificate alert | SNI, chain, expiry, and listener |
| LB has zero healthy targets | Pages service owner | Target health and health checks |
| One target unhealthy while pool has capacity | Ticket or tracking alert | No unnecessary paging |
| LB returns 504, backend response time rises | Upstream/backend latency alert | Correlated LB logs and app traces |
| Interface drops/retransmissions rise on one node | Node/network-scoped alert | Check if real traffic is affected |
| Conntrack/NAT near exhaustion and connect errors rise | Page if new requests fail | Utilization, allocation errors, fallback |
| Probe scrape drops out | Separate telemetry missing alert | `no data` not treated as healthy |
| Route or LB config rollback | Probes and traffic recover | Recovery time and SLIs |

Use staging, test endpoints, or controlled fault injection. Never inject packet loss, DNS outages, or eject all targets in production just to test alerts without explicit approval and a bounded drill plan.

## 17. Dashboards and Required Notification Context

Infrastructure dashboards should let on-call engineers trace from symptom to suspected layer without hunting across scattered panels.

A useful layout:

- **Service impact:** request rate, error ratio, latency, SLO burn.
- **DNS:** query rate, response codes, lookup latency, probe results by resolver/vantage point.
- **Network:** RTT, loss, retransmissions, interface drops, connection failures.
- **TLS:** handshake errors, certificate expiry, negotiated protocol.
- **Load balancer:** listener health, healthy targets, 4xx/5xx, active connections, queueing, and upstream latency.
- **Backend:** target-level request rate, latency, errors, CPU, memory, and connection pools.
- **Change timeline:** deployments, DNS records, routes, firewalls, and LB config changes.

Notifications should include alert name, service, environment, region, severity, primary symptom, start time, affected probe/target scope, and links to dashboards/runbooks. Never dump full logs or hundreds of targets into a page; keep messages concise and link out to details.

## 18. Pre-Production Checklist for Infrastructure Alerts

- [ ] Mapped request paths from client through DNS, network, TLS, load balancer, to backend.
- [ ] DNS probes running from critical vantage points.
- [ ] Distinguished NOERROR, NXDOMAIN, SERVFAIL, REFUSED, and timeouts.
- [ ] Monitoring DNS latency, TTL/caching, and upstream resolver health.
- [ ] Signals for TCP connect, TLS handshake, and HTTP phase timings in place.
- [ ] Tracking packet loss, RTT, retransmissions, and interface drops.
- [ ] Monitoring NAT/conntrack, ephemeral ports, and connection saturation.
- [ ] Metrics for healthy/unhealthy targets, LB 5xx, upstream latency, and connection errors configured.
- [ ] Health checks reflect true readiness without over-depending on non-essential downstreams.
- [ ] Probes correlated with real traffic and backend telemetry.
- [ ] Alerts include thresholds, volume guards, owners, severities, and runbooks.
- [ ] `no data` and scrape failures handled separately from `0`.
- [ ] Grouping/inhibition rules do not hide independent faults or merge unrelated scopes.
- [ ] Tested DNS, TCP, TLS, network path, LB target, and backend scenarios.
- [ ] Dashboards and change timelines available for rapid isolation.

Effective detection of network, DNS, and load balancing failures requires end-to-end visibility across the request path. When you separate resolve, connect, TLS, listener, target health, and backend processing errors; correlate probes with real telemetry; and tie alerts to the right owners and runbooks, operations teams isolate faults faster, reduce misrouted pages, and protect service SLOs.
