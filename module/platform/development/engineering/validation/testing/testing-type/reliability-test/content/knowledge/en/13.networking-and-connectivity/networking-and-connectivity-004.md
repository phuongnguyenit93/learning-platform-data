# DNS failures, stale records, and service address changes

DNS is typically the first step for a client to locate a service's address. When a domain name fails to resolve, returns a stale address, or updates slowly, requests can fail even though the target application is healthy. Conversely, DNS may return the correct new address while connections still break because NAT, firewalls, proxies, or load balancers have not yet permitted the new path. Therefore, reliability testing must trace the full chain from name resolution, address selection, and connection setup through request completion.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO targets, soak testing, fault injection, failover, and incident recovery. Within the Networking and Connectivity chapter, it dives into DNS failures, stale cache entries, service address changes, and how NAT, firewall, proxy, and load balancer tiers can disrupt connectivity. The goal is to design end-to-end measurements, pinpoint the failing layer, and prove clients converge on new endpoints without losing requests or creating duplicate side effects.

## 1. Where does DNS sit in the request path?

DNS (Domain Name System) maps names to records such as IP addresses or service metadata. Applications typically call services using a stable name, such as `orders.internal.example`, rather than hardcoding an IP address. When connecting, the OS or runtime resolves the name, after which the client selects an address and opens a connection.

A typical path may look like:

```mermaid
flowchart LR
    A[Application / client] --> B[Runtime cache]
    B --> C[Stub resolver / OS]
    C --> D[Recursive resolver]
    D --> E[Authoritative DNS]
    E --> D
    D --> C
    C --> B
    B --> F[Selected address]
    F --> G[NAT / Firewall]
    G --> H[Proxy or Load Balancer]
    H --> I[Backend service]
```

This diagram is a conceptual model. Some clients use DNS-over-HTTPS or DNS-over-TLS; some proxies resolve upstream names themselves; some service meshes have separate sidecars and control planes. Therefore, identify which component actually issues the DNS query and which component actually opens the connection to the resolved address.

### 1.1. Name resolution layers

- **Application/runtime cache:** libraries or processes may maintain their own DNS cache independently of the OS cache.
- **Stub resolver:** the client-side component receiving resolution requests and forwarding them to configured resolvers.
- **Recursive resolver:** queries on the client's behalf, either serving from cache or querying other DNS servers.
- **Authoritative DNS:** the source of truth answering for managed zones and records.
- **Service discovery/control plane:** on some platforms, this component updates records, endpoints, or routing rules based on service state.

A change at authoritative DNS does not mean every client immediately uses the new address. Stale entries may linger across multiple cache layers, or applications may keep existing connections open without re-resolving the name.

### 1.2. Separating resolution failures from connection failures

When a request fails, identify which step broke:

1. The client could not obtain a DNS answer.
2. DNS returned an incorrect name or address.
3. The client chose the right address but could not establish a TCP/QUIC connection.
4. Connecting to the proxy/load balancer succeeded, but the proxy could not reach upstream.
5. The load balancer received the request, but no backend was healthy.
6. The backend received the request, but processing errored or timed out.

Generic messages like "connection timeout" are insufficient to conclude DNS failed. If DNS returns the right IP yet a firewall blocks the port, the issue lies on the connection path. If the client still uses an old IP due to caching, the authoritative DNS change has not propagated to the point of use.

## 2. DNS record types related to service addressing

| Record | Function | Common scenario |
|---|---|---|
| A | Maps a name to IPv4 | Service has IPv4 addresses |
| AAAA | Maps a name to IPv6 | Service has IPv6 or dual-stack addresses |
| CNAME | Alias pointing to another name | Stable name pointing to a platform-managed name |
| SRV | Specifies target and port for a service | Service discovery carrying port/protocol in records |
| TXT | Holds text data per protocol needs | Verification mechanisms or metadata |
| PTR | Maps an IP address back to a name | Reverse lookups, logging, and diagnostics |

One name can have multiple A/AAAA records. Clients or resolvers may return multiple addresses, and ordering may vary. Applications must handle an unreachable address properly and try another per policy while avoiding unbounded retries.

### 2.1. CNAME chains and per-record TTLs

When a service name is a CNAME, resolution may traverse multiple records before reaching the final A/AAAA record. Each record carries its own TTL. Parts of the chain may stay cached longer than others, so changes to the target or final address are not necessarily visible simultaneously across all resolvers.

When investigating, record the queried name, CNAME chain, final A/AAAA records, TTL of each answer, and which resolver answered. Recording only the final IP can hide that a client is using an old alias or that the target changed.

### 2.2. Dual-stack and IPv4/IPv6 selection

If a name has both A and AAAA records, clients may try IPv6 and IPv4 according to the runtime/OS address selection algorithm. A stale AAAA record or blocked IPv6 path can cause delays if the client waits for a timeout before falling back to IPv4. Conversely, deleting AAAA in DNS does not guarantee every client immediately stops using cached IPv6 addresses.

Testing must measure resolution and connection outcomes separately per address family. Verify firewalls, NAT/IPv6 routing, proxies, and backends all support whichever paths clients may select.

## 3. Common DNS failure modes

DNS can fail in several ways. Proper classification clarifies whether to fix a record, resolver, network path, or security policy.

| Result | General meaning | Investigation direction |
|---|---|---|
| `NXDOMAIN` | Queried name does not exist per DNS response | Check spelling, zone, record, search suffixes, and negative cache |
| `NOERROR` with no matching records (NODATA) | Name exists, but lacks the queried record type | Check A/AAAA/SRV records and record type configuration |
| `SERVFAIL` | Resolver or authoritative path could not complete the query | Check upstream, DNSSEC validation, zone, resolver, and network |
| `REFUSED` | Server rejected the query per policy | Check ACLs, recursion policy, and query source |
| Timeout/no response | No answer received within wait time | Check UDP/TCP 53 or active DNS transport, firewall, routing, and resolver health |
| `FORMERR` | Query or message format was not accepted | Check client, middleboxes, and protocol compatibility |

Do not lump all outcomes into "DNS down." `NXDOMAIN` may stem from misconfiguration or an uncreated record; `SERVFAIL` may stem from DNSSEC or upstream issues; timeouts may stem from dropped packets. Each has distinct caching behavior and recovery paths.

### 3.1. Negative caching

Resolvers can cache negative answers such as NXDOMAIN or NODATA for a period of time. Consequently, after a record is created or fixed, clients may continue receiving old negative answers until negative caches expire or are purged via supported mechanisms.

Negative caching duration depends on configuration and zone data, including relevant SOA fields. Do not assume negative TTL equals the A/AAAA TTL. When testing new record rollouts, test both fresh clients and clients that previously cached NXDOMAIN.

### 3.2. DNSSEC and answer validation

If a zone uses DNSSEC, resolvers validate signatures and the chain of trust. Expired signatures, improper key rollovers, or mismatched DS/DNSKEY data can cause resolvers to return SERVFAIL even when records look valid on the authoritative server.

During testing, distinguish authoritative responses from responses via a validating recursive resolver. Record DNSSEC validation status and signature validity windows. Never disable validation as a default production workaround; fix the chain of trust or zone data through proper procedures.

### 3.3. Split-horizon DNS and search domains

One name can return different addresses depending on the resolver, source network, or DNS view. This is intentional in split-horizon DNS, yet can cause errors if a client lands on the wrong network or uses the wrong resolver.

Search suffixes can cause short names to have domains appended per client configuration. Two environments may query different FQDNs even though code uses the same short hostname. Prefer FQDNs in tests when removing ambiguity, while still checking search domain configs if the application relies on short names.

## 4. TTL, caching, and stale DNS results

TTL (Time To Live) indicates how long a DNS record may remain cached under DNS semantics. When TTL expires, resolvers should re-fetch data before reusing that answer under standard caching behavior. TTL does not guarantee all applications immediately re-resolve at expiration time.

Stale answers can come from:

- Recursive resolvers holding valid records within TTL.
- Resolvers or clients applying serve-stale policies when upstream is unreachable.
- Application/runtime caches enforcing their own TTL or caching policy.
- Proxies or service meshes independently resolving and caching upstream hostnames.
- Connection pools continuing to use already-established connections to the old address.
- Components configured with static addresses or endpoint caches outside DNS.
- Intermediate resolvers enforcing minimum/maximum TTL caps by policy.

### 4.1. TTL is not end-to-end cutover time

Suppose authoritative DNS updates an A record from an old IP to a new IP with a 60-second TTL. A resolver that cached the old IP just before the change may continue returning it for nearly 60 seconds. Afterward, clients may hold runtime caches or reuse TCP connections to the old IP. Hence, user recovery time can exceed the TTL.

If a proxy resolves the upstream hostname and caches it independently, re-resolving the front-door name on the client does not make the proxy refresh upstream. Identify caching and refresh policies at every hop.

### 4.2. Serve-stale and availability

Some resolvers can serve expired-TTL data briefly when authoritative servers are unreachable, preserving resolution availability. This improves DNS availability but keeps returning old addresses to clients.

Serve-stale must be evaluated against service semantics. If the old endpoint stays active during transition, stale answers may be tolerable. If the old address was reclaimed or reassigned to another workload, stale answers can cause errors or misrouting.

### 4.3. Lowering TTL before an address change

Migration procedures commonly lower TTL ahead of the change to shorten stale cache lifetimes. General sequence:

1. Lower the TTL on authoritative records ahead of cutover.
2. Wait at least the previous maximum published TTL so old caches expire.
3. Verify representative resolvers observe the new TTL.
4. Provision the new address and confirm the new endpoint is ready.
5. Shift traffic per plan and monitor live connections.
6. Keep the old endpoint operational during a defined overlap window.
7. Decommission the old address only after caches, connections, and traffic drain meet criteria.

Lowering TTL right before cutover does not clear caches already holding the prior TTL. Some resolvers also enforce TTL floors or serve-stale policies. Always verify by measurement rather than relying solely on configuration values.

## 5. Changing service addresses safely

Service addresses can change due to failover, scaling, node replacement, region migration, load balancer swaps, subnet changes, or infrastructure migration. The service name should remain stable while addresses change via the control plane.

### 5.1. Overlap between old and new addresses

Whenever possible, keep both old and new endpoints operational during an overlap window. Update DNS, confirm clients gradually shift to the new address, and then drain the old endpoint. This minimizes the risk of stale-cache clients losing connectivity abruptly.

Not every architecture allows overlap—for instance, a virtual IP owned by one node at a time or a stateful primary allowing only a single writer. In those cases, implement proper failover and fencing mechanisms and clearly document the expected disruption window.

### 5.2. Connection lifetimes

DNS only affects address lookup when opening new connections. A TCP keep-alive, HTTP/2 connection, gRPC channel, or WebSocket can outlive the TTL and remain pinned to the old address.

When changing addresses, evaluate:

- Connection pool maximum lifetime.
- Keep-alive timeouts and idle connection timeouts.
- DNS refresh behavior in the client and runtime.
- Load balancer/proxy draining policies.
- Retries on connection reset and idempotency guarantees.
- Whether session state is shared between old and new endpoints.

Closing every connection immediately can drop in-flight requests. Keeping connections open indefinitely pins traffic to the old endpoint. Policies must balance graceful draining with convergence time.

### 5.3. CNAME, A/AAAA, and multiple endpoints

When moving from one IP to multiple IPs or changing a CNAME target, verify the full chain and record types. If clients support only one address family, new records may be incompatible. With multiple endpoints, a client may repeatedly hit a bad endpoint if address selection and retry logic lack diversity.

Measure connection success rates per selected address, not just DNS query success rates. A valid DNS response containing an unreachable address still fails at the TCP step.

## 6. How NAT, firewalls, proxies, and load balancers can break connectivity

After DNS returns an address, requests still traverse the network and control points. Those components can mimic DNS failure symptoms or prevent a DNS change from taking effect.

### 6.1. NAT and connection tracking

NAT rewrites source, destination, or both addresses as packets cross network boundaries. Stateful NAT maintains mapping/connection tracking tables to route return packets back to the right client.

Disruptive situations include:

- Stale NAT mappings pointing to obsolete addresses or ports.
- Full connection tracking tables preventing new connections from creating mappings.
- SNAT ephemeral port exhaustion when many clients open concurrent connections to the same destination.
- Return paths bypassing the stateful device, causing asymmetric routing.
- Post-NAT source address changes breaking firewall or target service allowlists.
- Unsupported hairpin NAT or NAT loopback expected by clients.

When service IPs change, check both forward and return paths. A client may resolve the new IP correctly yet fail because NAT or return routes clash with existing mappings.

### 6.2. Firewalls and network policies

Firewalls can block DNS queries, connections to new IPs/ports, or inter-subnet traffic. Rules might allow only old IPs, specific source ranges, or specific ports. After an endpoint moves, DNS is correct yet connections get dropped or rejected.

Distinguish:

- **DROP:** packets are silently discarded; clients typically observe timeouts.
- **REJECT:** firewall sends a refusal or reset per policy; clients typically fail faster.
- **Stateful rules:** return traffic may be permitted based on connection state.
- **Egress allowlists:** clients can connect only to pre-approved destination addresses.
- **Network policies/security groups:** connectivity permissions depend on identity, namespace, subnet, or labels.

When changing IPs, update policies in order and verify rules are applied across every relevant zone. Never widen firewalls globally just to make a test pass; scope rules to test traffic sources and environments.

### 6.3. Proxies and proxy-side DNS

In explicit proxy setups, clients may connect only to the proxy, leaving the proxy to resolve the upstream hostname. Consequently, clients and proxies can observe different DNS answers.

Common issues:

- The proxy retains stale upstream DNS caches after authoritative records changed.
- The proxy cannot resolve names due to its own resolver or network path failing.
- Proxy policies block the new hostname, port, or IP.
- HTTP CONNECT or TLS tunneling fails due to policy, certificates, or SNI.
- Proxy connection pools hold upstream connections to the old backend.
- Proxy health checks verify only the local process rather than upstream routes.

When investigating, determine whether DNS queries originate at the client or proxy. Collect resolution logs, upstream addresses, connection results, and policy decisions at the exact component performing resolution.

### 6.4. Load balancers and health checks

DNS may return a load balancer virtual IP (VIP). Clients connect to the VIP, yet the load balancer lacks healthy backends or cannot reach new backends. Conversely, DNS failover may switch the VIP while clients stay connected to the old VIP.

Check:

- Is the listener active on the right port and protocol?
- Do backend health checks accurately reflect required functionality?
- Does the backend pool contain the new endpoints and mark them ready?
- Do security rules between the load balancer and backends allow connectivity?
- Do connection draining and session affinity pin traffic to old backends?
- Are proxy protocol, TLS termination, SNI, and certificates compatible after the change?

A green health check does not prove all business flows work. Combine external probes with evidence that backends actually receive requests.

## 7. Separating DNS failures from network path failures

User-facing symptoms can look identical: requests fail to complete. To classify them, observe each tier under a shared correlation/run ID.

| Observation | Possible interpretation | Next evidence to check |
|---|---|---|
| Resolver returns NXDOMAIN | Name or DNS view lacks the record | Check zone, FQDN, search suffixes, negative cache |
| Resolver returns SERVFAIL | Recursive/authoritative validation or upstream error | Compare resolvers, check DNSSEC and authoritative responses |
| DNS query timeout | Resolver or DNS path unresponsive | Check UDP/TCP 53 or active DNS transport, firewall, and routing |
| DNS returns old IP | Stale cache, active TTL, serve-stale, or runtime cache | Compare authoritative, recursive, OS, and application caches |
| DNS returns new IP, TCP times out | Route, NAT, firewall, or unreachable endpoint | Check SYN/SYN-ACK, routes, conntrack, and policies |
| TCP to proxy succeeds, request fails | Proxy cannot reach upstream or policy blocks it | Check proxy resolution, upstream connects, and access logs |
| VIP connection succeeds, 503 returned | Load balancer lacks healthy backends or backends error | Check pool, health checks, and backend responses |
| Single address family fails | Inconsistent A/AAAA or IPv4/IPv6 paths | Test IPv4/IPv6 separately and check respective policies |

Do not use successful ping as proof that a service port works. ICMP may be blocked while TCP is allowed, or vice versa. Test the exact protocol, port, TLS, and business journey.

## 8. Designing SLIs/SLOs for DNS and service connectivity

For users, DNS is just one piece of service availability. Separate SLIs help isolate the degraded layer alongside an end-to-end SLI reflecting user experience.

Example SLIs:

- **DNS resolution success:** ratio of valid queries returning the right record type and data within deadline.
- **DNS resolution latency:** p50/p95/p99 resolution time by resolver and client group.
- **Address freshness:** fraction of clients observing addresses within the permitted endpoint set inside the convergence target.
- **Connection establishment success:** ratio of successful TCP/TLS/QUIC connections to selected endpoints.
- **Service request success:** ratio of business requests completing properly after resolution and connect.
- **Recovery time:** elapsed time from address change or fault onset until clients complete requests steadily again.

An end-to-end SLI can be defined as:

\[
SLI_{success} = \frac{\text{Valid requests completed properly}}{\text{Total valid requests attempted}} \times 100\%
\]

The denominator must include failures due to DNS, connect timeouts, firewall rejects, proxy errors, and backend failures. Never exclude unresolved requests from the denominator merely because the application never sent an HTTP request.

### 8.1. SLOs for address changes

A migration SLO might specify: once cutover begins, at least a target percentage of client probes must connect to the new endpoint within a deadline; the old endpoint stays available during overlap; zero transactions are lost or duplicated; after draining completes, no new requests reach the old endpoint outside approved exceptions.

Numbers and deadlines must reflect TTLs, caching policies, connection lifetimes, topology, and business requirements. Never base timelines solely on DNS TTL.

## 9. Evidence and telemetry to collect

To reconstruct the path, record telemetry at each layer:

1. **Client:** hostname, qtype, resolver used, answer received, selected address, connect start/end, errors, and retries.
2. **Resolver:** query name/type, response code, latency, cache hit/miss, remaining TTL, and serve-stale/negative-cache flags if applicable.
3. **Authoritative DNS:** record version, serial, TTL, and publish timestamp.
4. **NAT/network:** post-translation source/destination, connection tracking state, port allocations, and routing results.
5. **Firewall/policy:** rule decision, source/destination, port, drop/reject reason, and policy version.
6. **Proxy:** client connection, upstream hostname/IP, resolution result, pool reuse, connect errors, and policy decisions.
7. **Load balancer:** VIP/listener, selected backend, health state, traffic share, drain state, and response codes.
8. **Backend:** request arrival, service instance, transaction ID, outcome, and latency.

Use timezone-aware timestamps, synchronized clocks, and correlation IDs to link events. DNS queries rarely carry HTTP request IDs; correlate via run ID, client instance, hostname, timestamps, and addresses. Never emit sensitive or user data into metric labels.

### 9.1. Recommended metrics

| Category | Metrics | Question answered |
|---|---|---|
| DNS | Query rate, response code, latency, timeouts, cache hits | Is the resolver answering accurately and fast? |
| DNS cache | Remaining TTL, stale answer count, negative cache hits | Are clients still using stale records? |
| Service discovery | Endpoint count, address version, update propagation | Has the address list converged? |
| Connection | Connect success, TCP resets, TLS handshake errors, connect latency | Is the new address reachable? |
| NAT | Conntrack occupancy, allocation failures, SNAT port usage | Does NAT have sufficient mappings and ports? |
| Firewall | Drop/reject counts by rule and destination | Which policy is blocking traffic? |
| Proxy | Upstream resolution errors, connect errors, pool reuse, 5xx | Is the proxy using the new upstream address? |
| Load balancer | Healthy backend count, selected backend, 5xx, drain count | Is traffic reaching the right backends? |
| User-facing | Request success, p95/p99, recovery time | Can users use the service again? |

Break metrics down by resolver, zone, subnet, address family, client runtime, and endpoint. Avoid unbounded dynamic hostnames or client IDs in high-cardinality metric labels; use controlled logs for detailed tracing.

## 10. Designing tests for DNS faults and address changes

A sound test has a baseline, controlled faults, multi-point measurements, and recovery criteria. Start in a test environment or dedicated zone without altering shared records or policies outside authorized scope.

### 10.1. Pre-fault baseline

Before injecting faults, record:

- Current records, TTLs, CNAME chains, and related A/AAAA/SRV records.
- Answers from authoritative DNS and representative recursive resolvers.
- Client/runtime cache states where observable.
- Connection pools, connection ages, and active serving endpoints.
- NAT/firewall/proxy/load balancer policy versions.
- Request success rates, latencies, and selected backends.
- In-flight operations and baseline business data state.

The baseline must be steady. Pre-existing DNS timeouts, unhealthy endpoints, or backlogs will obscure root causes after faults are injected.

### 10.2. Injecting resolution faults

Scenarios reproducible in a test zone/resolver:

- Return NXDOMAIN for the service name.
- Return NODATA for AAAA or A to test address family fallback.
- Return SERVFAIL or isolate the recursive resolver from upstream.
- Block the DNS transport used by clients to verify fallback/timeouts.
- Seed negative caches before publishing a new record.
- Hold one resolver serving stale answers for a defined duration.
- Configure a broken CNAME target or missing terminal record in the test zone.

Measure response codes, resolver latency, retry counts, client convergence time, and request completion rates. Distinguish clients able to continue via stale caches from clients with no answer at all.

### 10.3. Changing service addresses

In a migration test:

1. Provision old and new endpoints with identical functional contracts.
2. Verify the new endpoint's health, certificates, firewalls, and routes are ready.
3. Lower TTL in advance per plan and allow old caches time to converge.
4. Update records or targets in the test zone.
5. Monitor answers across multiple resolvers/client groups.
6. Shift traffic to the new endpoint by weight or policy.
7. Monitor new connections and old connection pools.
8. Drain the old endpoint and reconcile in-flight requests and data.
9. Decommission the old endpoint once convergence criteria pass.

Record the authoritative update timestamp, first resolver seeing the new record, first client using it, last request hitting the old endpoint, and when user-facing SLIs stabilize.

### 10.4. Injecting faults at NAT, firewall, proxy, or load balancer

To isolate the DNS layer from network layers, keep DNS answers valid while faulting individual components:

- NAT: constrain mappings/ports in a test environment or disrupt a chosen mapping.
- Firewall: block a scoped test destination/port or source range.
- Proxy: break upstream resolution, force stale caching, or reject routes under a test policy.
- Load balancer: mark a test backend unhealthy, alter the pool, or test draining.

Avoid firing simultaneous faults across every layer on the first run, as it hinders root cause attribution. Combine faults for end-to-end resilience testing only after each failure mode is understood individually.

## 11. Scenario and verification matrix

| Scenario | Expected signal | Pass evidence |
|---|---|---|
| NXDOMAIN from missing record | Clients get clear resolution errors, accurate alerts | Query logs, response codes, user-facing failure, and post-publish recovery |
| Negative cache after adding record | Some clients retain negative answers until negative TTL expires | Cache expiry time, resolvers returning new answers, and client recovery |
| Resolver returns SERVFAIL | Clients try fallback resolvers per policy or fail within deadline | Response codes, retry timelines, and no unbounded retries |
| Stale answer within TTL | Clients use old address for allowed cache duration | Answer age, TTL, old endpoint remains safe during overlap |
| Serve-stale on authoritative failure | DNS serves stale data per policy | Stale indicator, answer age, and endpoint connect outcomes |
| A/AAAA record change | Clients shift to new address per policy | Address selection, IPv4/IPv6 connect success, and request outcomes |
| CNAME target change | Full chain converges | CNAME/A/AAAA answers, per-record TTLs, and actual upstream reached |
| Proxy caches stale upstream | Proxy keeps using old endpoint until refresh | Proxy resolver logs, pool age, and upstream address |
| Firewall allows only old IP | New DNS works, yet connects are dropped/rejected | Policy logs, destination IP, and recovery after rule update |
| NAT mapping/port pressure | New connections fail or reset | Conntrack, SNAT port usage, connect errors, and recovery |
| Load balancer has no healthy backends | VIP reachable, yet requests error | Listeners, pool health, selected backend, and 5xx |
| Connection pool pins old IP | New queries return new IP, yet old connections hit old endpoint | Connection age, backend logs, and pool refresh timestamp |
| Combined DNS and network impairment | Layer-by-layer recovery is measurable | Unified timeline and user-facing SLI recovery |

### 11.1. Experiment stop conditions

Define guardrails before execution:

- User-facing error rates breach agreed thresholds.
- New endpoints lack capacity or fail health checks.
- Mutating requests risk loss/duplication or cannot be reconciled.
- Faults spill over outside the test tenant/zone.
- DNS or network policies change beyond defined scope.
- Faults cannot be cleared or old endpoints restored per runbook.

Every fault needs an automatic expiration or kill switch. After stopping, verify records, routes, firewalls, proxies, and backend pools return to expected states.

## 12. Example: migrating a service address when the old endpoint retires

Suppose `orders.internal.example` points to an old load balancer VIP. The team must migrate to a new VIP due to a network zone change. Clients include Kubernetes apps, worker VMs, and an egress proxy serving a workload group. Some clients maintain long-lived connection pools.

### 12.1. Preparation

- Provision the new VIP and backends; verify listeners, TLS certificates, health checks, and capacity.
- Update firewalls/security groups for required traffic sources targeting the new VIP.
- Verify bidirectional NAT/routing and SNAT capacity.
- Configure the proxy to resolve and connect to the new upstream.
- Record current TTL, lower TTL on schedule, and wait for stale caches to refresh.
- Enable probes from each client group and log backend/zone IDs in test results.

### 12.2. Cutover

Authoritative DNS updates the record to the new VIP. Some resolvers immediately return the new IP; some clients retain the old IP via caches or connection pools. During overlap, the old VIP keeps serving and logging requests. Probes check both DNS answers and actual connected destination IPs.

If clients resolve the new IP yet time out, the team compares packet/connection evidence: is a firewall dropping the new port, is NAT failing to allocate mappings, is the proxy still hitting the old upstream, and does the new load balancer have healthy backends? Separating these checkpoints prevents falsely blaming DNS propagation.

### 12.3. Drain and conclusion

Once most clients use the new VIP, wait for old connection pools to drain within the configured window. Reconcile operation IDs to confirm zero lost or duplicated transactions. Decommission the old VIP only when zero new out-of-drain requests arrive, SLIs stabilize, and all client groups pass convergence criteria.

If a worker still hits the old IP past the deadline, inspect runtime DNS caches, custom resolvers, or static endpoint configs. Never blindly raise TTLs or restart all clients without identifying which layer held the stale record.

## 13. Diagnostic tools and interpreting output

The tools below illustrate common checks; exact syntax and capabilities vary by OS.

```bash
# Query A/AAAA and TTL from the default resolver
dig orders.internal.example A
dig orders.internal.example AAAA

# Query a specific recursive resolver
dig @192.0.2.53 orders.internal.example A

# Inspect resolution path and involved servers (if supported)
dig +trace orders.internal.example

# Check resolution on Windows
Resolve-DnsName orders.internal.example -Type A

# Test TCP connectivity to service port
nc -vz 192.0.2.80 443

# Test HTTP/TLS via hostname targeting a specific IP
curl --resolve orders.internal.example:443:192.0.2.80 https://orders.internal.example/health
```

Addresses in these examples are documentation placeholders. Use the resolvers, hostnames, and endpoints provided in your test environment. `dig +trace` may not mirror the path taken by clients using internal recursive resolvers; `curl --resolve` bypasses DNS for that call and is useful for isolating DNS failures from connectivity failures to a specific IP.

During analysis, save command output alongside timestamps and execution source. A result from an admin laptop does not prove pods, VMs, or proxies in another subnet share the same DNS view and network path.

## 14. Common mistakes

- **Treating TTL as failover time:** runtime caches, serve-stale, and existing connections can outlast TTL.
- **Checking only authoritative DNS:** clients may use different recursive resolvers, caches, or proxies.
- **Checking only DNS query success:** the returned IP may be unreachable through NAT/firewalls.
- **Assuming connection timeouts mean DNS failure:** verify response codes and selected addresses before opening sockets.
- **Shutting down old endpoints right after changing IPs:** client caches or pools may still target old endpoints.
- **Forgetting negative caching:** old NXDOMAIN entries can persist after records are created.
- **Checking only A records:** clients may prefer AAAA or rely on CNAME/SRV records.
- **Ignoring proxy-side DNS:** proxies may independently resolve upstream and keep private caches.
- **Forgetting firewall/allowlist updates:** new DNS is right, yet the new address is blocked.
- **Ignoring NAT state and return paths:** SYNs arrive, yet responses fail to route back to the client.
- **Watching only the load balancer VIP:** backend pools or health checks may not be ready.
- **Ignoring long-lived connections:** DNS updates do not automatically migrate open connections.
- **Combining multiple faults on the first run:** obscures root causes and fix validation.
- **Not reconciling mutating requests:** retries during address transitions can create duplicate transactions.

## 15. Procedure for testing DNS and service address changes

1. **Identify user journeys:** choose target functions, hostnames, client groups, resolvers, and endpoints.
2. **Map the path:** locate where names resolve and every NAT, firewall, proxy, and load balancer layer before backends.
3. **Define SLIs/SLOs:** cover resolution, address freshness, connection setup, and end-to-end request success.
4. **Measure baseline:** record DNS entries, TTLs, caches, connection pools, policies, backend health, and success rates.
5. **Pick a single fault:** NXDOMAIN, SERVFAIL, stale answers, A/AAAA/CNAME changes, or network path impairment.
6. **Set guardrails:** scope, fault duration, kill switches, standby endpoints, and abort thresholds.
7. **Inject fault/change records:** capture run ID, timestamps, record versions, resolvers, and selected addresses.
8. **Observe every tier:** DNS responses, connects, NAT/firewalls, proxies, load balancers, and backends.
9. **Measure convergence:** when clients adopt the new IP, last request to the old IP, connection drain, and user recovery.
10. **Reconcile and clean up:** check operation IDs, remove faults, restore policies/records, and confirm environment stability.
11. **Report:** document gaps between TTL and recovery time, stale client groups, per-tier errors, and measurement limits.

Overall flow:

```mermaid
flowchart TD
    A[Select hostname and journey] --> B[Measure DNS, connection, and backend baseline]
    B --> C[Define SLIs/SLOs and guardrails]
    C --> D[Inject DNS fault or change address]
    D --> E[Monitor resolvers and caches]
    E --> F[Check NAT/firewall/proxy/load balancer]
    F --> G[Measure selected endpoints and user recovery]
    G --> H[Drain old endpoint and reconcile requests]
    H --> I[Clean up and report evidence]
```

## 16. Completion criteria and reporting

A reliable test run must record:

- Hostname, record type, CNAME chain, authoritative zone, and record version.
- Positive/negative TTLs, resolvers, cache layers, response codes, and observation timestamps.
- Client/runtime, subnet, region, address family, and DNS transport.
- Addresses actually selected by clients and endpoints actually receiving requests.
- Connection pool ages, connect latency, TCP/TLS outcomes, and retry timelines.
- NAT mapping/port states, firewall decisions, proxy upstream resolutions, and load balancer backend health.
- Resolution, connection, and user-facing SLIs/SLOs; convergence and recovery times.
- Request/operation IDs, business outcomes, duplicate/missing operations, and pending states.
- Fault profiles, scope, duration, kill switches, and cleanup verification.
- Telemetry gaps, unobservable clients, unverified cache policies, and remaining assumptions.

Before concluding, verify DNS answers are correct at representative resolvers/clients, clients actually use expected addresses, NAT/firewall/proxy/load balancer paths allow connections, backends receive requests, and business operations finish accurately. Evidence that authoritative records changed alone does not prove clients converged. If DNS is right yet TCP/TLS fails, continue investigating the network path rather than logging a generic DNS error.

DNS failures, stale records, and service address changes affect reliability across multiple layers. By measuring from resolvers down to connections and backends, checking caches/TTLs alongside connection lifetimes, and bringing NAT, firewalls, proxies, and load balancers into observability, teams can separate resolution errors from transport errors, control cutovers, and prove services have recovered from the user's perspective.
