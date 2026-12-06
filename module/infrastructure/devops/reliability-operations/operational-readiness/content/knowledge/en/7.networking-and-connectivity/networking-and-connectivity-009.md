# Preparing Diagnostics and Recovery for Common Connectivity Incidents

A service may run cleanly on its host yet remain unreachable to users because DNS resolves incorrectly, routes fail, firewalls block connections, TLS handshakes fail, load balancers lack healthy backends, or the app is not listening on the expected address and port. These faults often surface as identical symptoms—timeouts, connection refused, or HTTP 5xx—while their root causes and recovery steps differ sharply.

In **DevOps Reliability Operations – Operational Readiness**, teams must prepare diagnostic and recovery procedures for common connectivity incidents before promoting a service to production. The goal is quickly scoping impact, isolating the failing network layer, applying controlled recovery steps, and confirming the service works again. Runbooks must enable on-call engineers to act effectively even if they did not design the system.

## Understanding a Connection's Path

When a client calls an API, the request crosses multiple layers. A fault at any layer can block the user from completing the action.

~~~text
Client / User
    |
    v
DNS resolution
    |
    v
Client route, VPN, proxy
    |
    v
Firewall / Security group / Network ACL
    |
    v
Load balancer / Ingress / Gateway
    |
    v
Service listener and network policy
    |
    v
Application process
    |
    v
Downstream dependency
~~~

Real paths may also include CDNs, service meshes, NAT gateways, private endpoints, internal DNS resolvers, or chained proxies. Before troubleshooting, establish where the client sits, which hostname and port it calls, which protocol is used, which components sit along the path, and which dependencies are mandatory.

A practical rule is finding the **last point where connectivity still succeeds**. If DNS returns the right address yet TCP fails to connect, focus on routes, firewalls, listeners, and backend paths. If TCP succeeds yet TLS fails, check certificates, hostnames, system clocks, and protocol settings. If TLS succeeds yet HTTP returns 503, inspect gateways, health checks, backends, and the application.

## Distinguishing Connectivity Symptoms

Client error messages are initial clues, not final diagnoses.

| Symptom | Common meaning | Layer to inspect first |
|---|---|---|
| DNS name not found / NXDOMAIN | Resolver cannot find name or record | DNS zone, record, search domain, resolver |
| DNS timeout | Client gets no response from resolver | DNS server, UDP/TCP 53, routes, firewalls |
| Connection timed out | No TCP reply within wait window | Routes, firewalls, security groups, network ACLs, NAT, backends |
| Connection refused | Host reachable yet no listener or actively rejected | Process, bind address, port, service target |
| No route to host / Network unreachable | No valid route or network device reports undeliverable | Routing tables, gateways, subnets, VPN |
| TLS handshake failure | TCP established yet TLS negotiation failed | Certificates, hostname, trust chain, protocols, ciphers, SNI, mTLS |
| Certificate expired / hostname mismatch | Certificate expired or mismatched client target name | Certificate, SAN, chain, system clock |
| HTTP 502 / 503 / 504 | Proxy or gateway received invalid/no backend response | Target health, upstream routes, timeouts, backend capacity |
| Intermittent packet loss | Flaky connectivity or fluctuating latency | Congestion, Wi-Fi/VPN, NIC, routes, MTU, shared networks |
| Slow connection setup | DNS, TCP, TLS, or proxy takes excessive time | Measure each phase individually rather than total latency |

Record exact error messages, timestamps, hostnames, destination IPs, ports, protocols, client/source networks, and request IDs if available. These details enable comparing across clients and prevent diagnosing from a single sample.

## Ordered Diagnostic Procedure

### 1. Determine Blast Radius

Before altering any configuration, clarify:

- Is one user, host, subnet, region, or the entire service affected?
- Is one hostname, endpoint, port, or protocol failing, or all of them?
- When did errors start? Did they coincide with a release or a DNS, firewall, route, certificate, or infrastructure change?
- Is the failure continuous or intermittent? Does it vary by location, VPN, office network, or device?
- Are other dependencies of the service still functioning?

Test from at least two meaningful vantage points when possible—such as a client inside the same VPC and one from an external network. If only one source fails, compare routes, resolvers, proxies, and network policies for that source. If all sources fail, inspect shared components like load balancers, ingresses, authoritative DNS, or backends.

### 2. Check DNS

DNS maps hostnames to IP addresses and may provide records like CNAME, SRV, or TXT. A wrong record, stale cache, or unreachable resolver sends clients to the wrong target or stops connections from starting.

On Linux:

~~~bash
# Check configured resolvers
cat /etc/resolv.conf

# Check resolution via system resolver
getent hosts api.example.internal

# Query A/AAAA and DNS details
dig api.example.internal A
dig api.example.internal AAAA
dig api.example.internal CNAME

# Query a specific resolver for comparison
dig @10.0.0.53 api.example.internal A
~~~

On Windows PowerShell:

~~~powershell
# View adapter DNS configuration
Get-DnsClientServerAddress

# Resolve name and records
Resolve-DnsName api.example.internal
Resolve-DnsName api.example.internal -Type A
Resolve-DnsName api.example.internal -Type AAAA

# Inspect local DNS cache
Get-DnsClientCache
~~~

When answers look wrong, check:

- Do record types, addresses, zones, and environments match expectations?
- Do TTLs and change timestamps explain stale caches?
- Is the client using the right resolver over VPN or internal networks?
- Is there an A record missing AAAA—or an AAAA record causing clients to prefer a broken IPv6 path?
- Do CNAMEs point to active, resolvable targets?
- Does split-horizon DNS return different answers by source network?
- Are DNS forwarding, delegation, and zone query permissions working?

Never flush DNS caches broadly as a knee-jerk reaction. First verify authoritative records and prior TTLs. Cache flushing affects only local caches; it cannot fix wrong records or unreachable resolvers. Production DNS changes must follow change control with before/after values recorded.

### 3. Check IP Addresses and Routing

Once the target IP is known, verify the client holds a route to that network through the expected gateway. Wrong routes, missing subnet routes, unadvertised VPN prefixes, or overlapping routes send packets astray.

On Linux:

~~~bash
# View interface addresses and link status
ip addr
ip link

# View routing tables
ip route
ip -6 route

# View selected route to a destination
ip route get 10.20.30.40

# Trace hops if tools are installed
traceroute 10.20.30.40
tracepath 10.20.30.40
~~~

On Windows:

~~~powershell
# View addresses, gateways, and adapter settings
ipconfig /all

# View IPv4/IPv6 routing tables
route print

# Trace path
tracert 10.20.30.40
~~~

Inspect routes in both directions whenever possible. A valid forward route does not guarantee a valid return route; asymmetric routing causes stateful firewalls or middleboxes to drop return packets. Traceroute is also not absolute proof: routers may suppress or rate-limit probe replies while normal app traffic flows fine.

Across VPNs or cloud networks, verify:

- Are tunnels up and required prefixes/routes advertised?
- Do subnet route tables hold both forward and return routes?
- Are there overlapping CIDRs across connected networks?
- Does NAT translate source addresses as expected?
- Are peering, transit gateways, virtual network gateways, or private endpoints configured properly?
- Did a recent deploy alter network policies or route propagation?

### 4. Check TCP Ports and Listeners

If DNS and routes look valid, test whether TCP connects to the target IP and port. Never use a successful ping to conclude an application port is open; ICMP and TCP are distinct protocols and may be filtered independently.

On Linux:

~~~bash
# Test TCP port from client
nc -vz api.example.internal 443

# View listening sockets and owning processes
sudo ss -lntup

# View TCP connections and socket states
ss -ant
~~~

On Windows PowerShell:

~~~powershell
# Test TCP connectivity to host and port
Test-NetConnection api.example.internal -Port 443 -InformationLevel Detailed

# View listening sockets
Get-NetTCPConnection -State Listen
~~~

If refused, check whether the process is running, bound to the right address and port, and listening on the interface clients reach. An app bound only to `127.0.0.1` will reject connections to the host's network IP. If timed out, inspect firewalls, security groups, network ACLs, routes, NAT, and intermediaries.

Never open firewalls to `0.0.0.0/0` just to "test quickly." Identify exact sources, destinations, ports, and protocols; inspect both outbound and return rules, rule precedence, and default policies. Keep changes tightly scoped with rollback steps.

### 5. Check Firewalls, Security Groups, and Network Policies

A TCP connection can be blocked at the source host, destination host, subnet, cloud security group, network ACL, Kubernetes NetworkPolicy, or provider firewall. Trace the path and identify where policies enforce.

Review points:

- Are source and destination CIDRs accurate?
- Do ports and protocols match listeners?
- Are rules attached to the right instances, interfaces, subnets, or workloads?
- Do network ACLs permit both requests and responses per the platform's stateful/stateless model?
- Does a host firewall contain new or higher-precedence deny rules?
- Does Kubernetes NetworkPolicy select the right pods and permit required ingress/egress?
- Do load balancer and backend security groups permit traffic between both tiers?

On Linux, depending on OS and tooling, inspect firewall state with read-only commands:

~~~bash
sudo nft list ruleset
sudo iptables -S
sudo firewall-cmd --list-all
~~~

Not every host runs all three tools. Use your OS's official management tool and avoid modifying multiple firewall systems simultaneously, which leaves rules hard to trace.

### 6. Check TLS and Certificates

When the TCP port opens yet clients report TLS failures, check hostnames, certificates, trust chains, and negotiation settings. Failures stem from expired certificates, missing SANs, missing intermediates, untrusted CAs, wrong SNI, incompatible protocols/ciphers, or missing mTLS client certificates.

~~~bash
# Inspect certificates and handshake
openssl s_client -connect api.example.internal:443 -servername api.example.internal -showcerts

# Inspect response and per-phase timings
curl -v --connect-timeout 5 https://api.example.internal/health
~~~

Points to verify:

- Is the certificate valid and does its SAN match the hostname clients use?
- Does the server send all required intermediate certificates?
- Does the client trust the corresponding root CA?
- Are system clocks skewed so certificates look premature or expired?
- Do both sides support matching TLS versions and cipher suites?
- Does SNI send the right hostname to virtual-hosted endpoints?
- For mTLS, are client certificates, private keys, and trust bundles correct?
- Was the new certificate reloaded by load balancers, ingresses, or processes?

Never disable certificate validation in production as a fix. Flags skipping TLS checks may only be used in isolated tests for scoping and must never remain in production configs or operational scripts. Fix the certificate, trust chain, hostname, or TLS config instead.

### 7. Check Load Balancers, Ingresses, and Gateways

If clients reach the load balancer yet receive 502, 503, or 504, inspect both frontend and upstream:

- Do listeners use the right port, protocol, and certificate?
- Do routing rules match hostname/path/headers?
- Do target groups or backend pools have healthy targets?
- Do health checks target the right path, port, protocol, and expected status codes?
- Do security groups or firewalls allow load balancers to reach backends?
- Do timeouts, keep-alive, and connection pools between gateway and upstream align?
- Do backends have sufficient capacity, threads/workers, and connections?
- Were there recent changes to ingress, service selectors, or endpoints?

A health check probing only `/` can return 200 even while core business flows fail. Conversely, a health check coupled to every downstream marks all instances unhealthy during minor dependency blips. Health checks should reflect core serving capability and separate liveness from readiness.

### 8. Check Application and Dependencies

Once DNS, TCP, TLS, and gateways look sound, inspect the application:

- Is the process running and bound to the right interface/port?
- Do logs show bind errors, timeouts, connection resets, or pool exhaustion?
- Do service discovery or endpoint lists contain the right backends?
- Does the app call dependencies via the proper hostname, port, and protocol?
- Are timeouts, retries, and circuit breakers causing retry storms or holding connections too long?
- Are connection pools, thread pools, or file descriptors exhausted?
- Are there configuration differences between staging and production?

Separate client-to-service failures from service-to-dependency failures. An API may accept requests cleanly yet return 504 because it cannot reach its database. Check both segments and isolate where timeouts arise.

## Measuring Individual Phases with curl and Network Tools

Total HTTP request duration spans DNS, TCP, TLS, server processing, and data transfer. `curl` prints phase timings to narrow the scope:

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s starttransfer=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://api.example.internal/health
~~~

Interpretation:

- `time_namelookup`: name resolution duration.
- `time_connect`: TCP connection setup duration.
- `time_appconnect`: TLS handshake completion duration.
- `time_starttransfer`: time to first response byte, including server processing wait.
- `time_total`: total request completion time.

These timestamps guide investigation without directly proving root cause. High `time_starttransfer` could mean a slow app or slow dependency; correlate with server-side traces, logs, and metrics.

When packet-level observation is needed, `tcpdump` confirms whether `SYN` leaves, `SYN-ACK` returns, or retransmissions/resets occur:

~~~bash
# Capture a bounded packet count for a specific host and port
sudo tcpdump -ni any host 10.20.30.40 and port 443 -c 200
~~~

Packet captures can expose addresses, metadata, or sensitive payloads. Run only when authorized, scoping host/port, duration, file location, and access rights; avoid decrypting or storing payloads unnecessarily. Never run prolonged captures on busy nodes without assessing performance impact.

## Common Connectivity Incidents and Controlled Recovery

| Incident | Common causes | Controlled recovery direction |
|---|---|---|
| DNS returns old IP | Record changed while caches hold unexpired TTL, or slow resolver sync | Verify authoritative record, TTL, and resolvers; fix source record; flush cache only in scoped targets once verified |
| DNS NXDOMAIN | Typo, missing record, wrong zone, or broken delegation | Check hostname, zone, and record; restore valid record via change process |
| TCP timeout | Firewalls, routes, security groups, NAT, or unresponsive backends | Pinpoint block via flow logs/routes/packets; open exact source-destination-port flow or restore routes |
| TCP connection refused | Stopped process, wrong bind address, or wrong port | Restore process/config; confirm listener and health checks |
| TLS certificate error | Expired certificate, wrong SAN, or incomplete chain | Issue/load valid certificate; verify chain and hostname |
| HTTP 502/503 | Unhealthy backends, wrong selectors, or gateway cannot reach upstreams | Check target health, service endpoints, ingress routes, and readiness; restore backends or roll back config |
| HTTP 504 | Slow backends/dependencies, mismatched timeouts, or pool bottlenecks | Measure per-hop times; restore dependency/capacity; adjust timeouts only with justification |
| High packet loss/latency | Congestion, NIC errors, routing loops, MTU, or unstable links | Compare vantage points, check NIC/routes/MTU, and shift paths or shed load per runbook |
| Drops under high load | NAT/conntrack/ephemeral port/pool exhaustion or LB limits | Check connections, ports, conntrack, and quotas; cut churn, cap concurrency, or scale capacity per design |
| Single subnet unreachable | Differing route tables, ACLs, peering, or policies | Diff routes/policies between broken and healthy subnets; fix the exact boundary |

Do not immediately raise timeouts or retries on seeing timeouts. Unbounded retries amplify load and spread outages. Determine whether faults are transient, operations are safe to retry, idempotency exists, and backoff is applied.

## Checking Connectivity in Kubernetes

In Kubernetes, traffic crosses clients, cluster DNS, Services, EndpointSlices, kube-proxy or equivalent dataplanes, NetworkPolicies, Ingresses/Gateways, and pods. Layer-by-layer checks separate endpointless services from non-listening pods or blocking policies.

~~~bash
# Inspect services and endpoint slices
kubectl get svc -n <namespace>
kubectl get endpointslice -n <namespace>

# Inspect pods and labels matched by service selectors
kubectl get pods -n <namespace> --show-labels -o wide
kubectl describe svc <service-name> -n <namespace>

# Inspect ingresses and network policies
kubectl get ingress -n <namespace>
kubectl get networkpolicy -n <namespace>

# Inspect cluster DNS pods if permitted
kubectl get pods -n kube-system -l k8s-app=kube-dns
~~~

Common questions:

- Do Service selectors match pod labels?
- Do EndpointSlices list valid backend IPs and ports?
- Are Pods `Ready`, or are readiness probes failing?
- Is CoreDNS running and answering internal queries?
- Do NetworkPolicies permit ingress/egress between namespaces and pods?
- Do Ingresses/Gateways reference the right service name and service port?
- Do containers listen on `0.0.0.0` or an appropriate interface rather than only `127.0.0.1`?
- Is there any mismatch among container port, `targetPort`, and Service `port`?

When testing from inside the cluster, use an approved diagnostic pod or container with pre-installed tools:

~~~bash
kubectl exec -n <namespace> <pod-name> -- getent hosts <service-name>
kubectl exec -n <namespace> <pod-name> -- curl -v --connect-timeout 5 http://<service-name>:<port>/health
~~~

Never install arbitrary packages into production containers or launch privileged debug pods casually. When temporary debug pods are needed, follow approved images, namespaces, permissions, network policies, TTLs, and teardown procedures.

## MTU, Fragmentation, and Hard-to-Reproduce Failures

A connection may open cleanly yet hang or crawl on large requests if path MTU mismatches. This surfaces over VPNs, overlay networks, tunnels, or encapsulated links.

Symptoms:

- Pings or small requests succeed while large payloads hang.
- TLS handshakes or bulk transfers fail sporadically.
- Specific subnets or VPN paths break while others work.
- Packet captures show retransmissions or missing `ICMP fragmentation-needed` messages.

On Linux, check path MTU using suitable tools:

~~~bash
# Test packet size with DF bit on Linux systems
ping -M do -s 1472 10.20.30.40

# Trace path MTU if installed
tracepath 10.20.30.40
~~~

Ping payload sizing must account for IP/ICMP headers and IPv4 vs. IPv6 differences. Never apply one fixed MTU blindly to all links. When discovering an MTU mismatch, inspect MTU across the whole path, including tunnels and overlays. Production MTU changes require coordinating both ends with a rollback plan; changing only one side can worsen failures.

## NAT, Connection Tracking, and Source Port Exhaustion

Services fail intermittently when opening excessive short-lived connections to one target. Bottlenecks arise in ephemeral ports, NAT gateways, connection tracking tables, load balancers, or backend connection caps.

Common symptoms:

- New connections fail in waves while existing open connections keep working.
- High `TIME_WAIT` socket counts or high concurrent connections.
- NAT gateways report port-allocation failures or near-full connection tracking.
- Failures spike with traffic surges or simultaneous deploys/restarts across instances.

Inspect:

- Connections per destination and TCP state.
- Client connection pooling and keep-alive settings.
- New connection creation rates, retries, and socket lifetimes.
- OS ephemeral port ranges and conntrack limits.
- NAT port allocations, quotas, and cloud provider metrics.
- Load balancer and backend connection limits.

Standard mitigations include connection pooling, tuned keep-alive, concurrency caps, jittered backoff, and scaling NAT capacity per architecture. Never raise conntrack or port ranges blindly without verifying actual limits and memory impact.

## Connectivity Incident Response Runbook

Runbooks must specify concrete, verifiable steps for on-call engineers. Sample workflow:

### Step 1: Intake and Triage

1. Record start time, service, hostname, port, protocol, client/source network, and error message.
2. Scope affected users, regions, and business journeys.
3. Check recent changes to DNS, routes, firewalls, certificates, ingresses, deployments, or providers.
4. Assign incident severity per impact and incident management policy.
5. Notify the service owner and network/platform on-call along the escalation path.

### Step 2: Gather Non-Mutating Evidence

1. Query DNS from a failing client and a healthy source for comparison.
2. Check routes, gateways, and paths to the target IP.
3. Test TCP ports and listeners.
4. Inspect firewalls/security groups/network policies and flow logs.
5. Verify TLS certificates, hostnames, and handshakes.
6. Check load balancers, endpoint health, and application logs.
7. Log timestamps, executed commands, outputs, and collection points.

Prioritize read-only checks first. If packet captures or sensitive configs are needed, verify permissions, scope, and evidence retention rules.

### Step 3: Isolate Failing Layer and Choose Remediation

Correlate symptoms with evidence to isolate the fault. Modify only the layer proven broken. Examples:

- Wrong DNS record: fix at authoritative source and verify TTL.
- Missing route: restore approved route/prefix.
- Blocking firewall rule: add or restore minimal rule for exact source, destination, and port.
- Bad certificate: load valid certificate and verify chain/hostname.
- Unhealthy backend: restore targets, readiness, or service config.
- NAT/connection exhaustion: reduce churn, restore pools, or scale capacity per procedure.

### Step 4: Execute Controlled Change

Before modifying anything, back up current config and log executor, timestamp, scope, justification, and rollback plan. If severity demands an emergency change, follow organizational emergency procedures and obtain post-change approval per policy. Make one small scoped change at a time wherever possible to confirm effect.

### Step 5: Verify Recovery

- DNS returns valid answers from required resolvers.
- TCP handshakes succeed from representative source networks.
- TLS validates hostname, chain, and validity dates.
- Health checks and backend targets return healthy.
- Business requests succeed with acceptable latency and error rates.
- No ongoing packet loss, retry storms, or growing backlogs.
- Previously impacted clients can connect again, not just the responder's machine.

### Step 6: Close Incident and Prevent Recurrence

Document root cause, contributing factors, impact scope, detection/recovery times, applied changes, and verification evidence. Create follow-up actions for telemetry, alerts, automation, baseline configs, capacity, or documentation. If design gaps surfaced, update ADRs, risk registers, and relevant ORR records.

## Rollback and Network Change Control

Changes to DNS, routes, firewalls, certificates, NAT, or load balancers can affect multiple services. Runbooks must specify:

- Current configuration and source of truth.
- Change scope, approver, and executor.
- Success criteria and abort criteria.
- How to roll back to a known-good configuration.
- Impact of caches, TTLs, open connections, and propagation delays.
- Post-rollback checks from multiple network vantage points.

Not every change rolls back instantaneously. DNS caches retain old records until TTL expires; open connections hold old routes or sessions; certificates may reload on some nodes before others. Budget convergence time and never judge recovery from a single client.

## Example: Internal API Unreachable After Network Change

Suppose after a subnet change, office users cannot reach `api.internal.example`, yet workloads inside the same VPC call the API cleanly.

The on-call team records:

1. DNS from office clients returns the right IP; VPN and VPC resolvers agree.
2. `Test-NetConnection` from the office to port 443 times out, whereas TCP succeeds from a VPC VM.
3. Routes from the office network to the new subnet CIDR lack a valid path after a VPN route update.
4. Firewalls and security groups did not change; flow logs show requests never arrive at the target subnet.
5. Network engineering confirms the new prefix was not advertised over the VPN gateway.

Remediation adds the route/prefix via change control, checks return routes, and verifies connectivity from both source networks. Post-update, the team verifies TCP, TLS, and business transactions while monitoring error rates. The incident record documents the missing route, change timestamp, flow log evidence, and a new check added to subnet deployment checklists.

This example shows DNS verification alone is insufficient. Comparing a healthy source with a failing source, paired with flow logs and route tables, pinpoints the disrupted layer accurately.

## Evidence Required in Operational Readiness Review

Before handoff, reviewers should verify:

- Connectivity flow diagrams from clients to services and critical dependencies.
- DNS records, resolvers, TTLs, split-horizon behavior, and zone owners.
- Route tables, VPN/peering/transit paths, and bidirectional routing.
- Least-privilege firewalls, security groups, network ACLs, and NetworkPolicies.
- Listening ports, load balancers, ingresses/gateways, target health, and readiness.
- Certificate inventories, expiry dates, renewal/reload workflows, and TLS checks.
- Dashboards for DNS errors, connection failures, latency, packet loss, target health, and network saturation if applicable.
- Runbooks for common failures, diagnostic tool access, and escalation contacts.
- Exercise or test results from representative source networks.
- Change, rollback, and post-change evidence processes.

A service lacking verified paths from user networks, missing DNS/firewall owners, or lacking expired-certificate handling may not be operationally ready. Serious connectivity gaps require assigned owners, mitigations, and an explicit Go/Conditional Go/No-Go decision.

## Common Mistakes

- **Using only ping:** ICMP success proves neither open TCP ports nor working applications.
- **Changing DNS before verifying:** adds cache and propagation issues when the real fault sits in routes or firewalls.
- **Opening firewalls broadly:** increases security risk and obscures root causes.
- **Raising timeouts/retries endlessly:** masks faults and amplifies load when dependencies degrade.
- **Ignoring return paths:** asymmetric routes or stateful/stateless rules drop responses.
- **Disabling TLS checks:** weakens security instead of fixing certificates or trust chains.
- **Testing from one vantage point:** misses faults isolated to VPNs, subnets, resolvers, or regions.
- **Blaming load balancers when backends are unhealthy:** overlooks listeners, readiness, selectors, and network policies.
- **Changing multiple configs at once:** obscures which change actually restored service.
- **Skipping post-rollback checks:** configs reverted while caches, sessions, or route propagation have not yet converged.

## Maintaining Diagnostic Readiness Post-Launch

Service owners must establish clear ownership for DNS, network paths, firewalls, certificates, load balancers, and dependencies. Platform/network teams maintain connectivity diagrams, routes, policies, and diagnostic tooling; engineering teams maintain listeners, timeouts, connection pools, and app telemetry; SRE/operations maintain alerts, runbooks, escalations, and drills.

Re-review records when adding subnets, changing VPNs, migrating DNS zones, swapping certificate authorities, introducing new ingresses/gateways, switching providers, or expanding to new regions. After every incident, update symptoms, check commands, evidence, and recovery steps so future triage moves faster.

The ability to diagnose and recover connectivity is a core component of operational readiness. When teams understand the request path, isolate DNS, routing, TCP, TLS, gateway, and application failures, and maintain verified runbooks and evidence, services can be supported safely in production.
