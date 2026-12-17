# Re-Validating from the Failing Source and Related Paths

An API call from Pod `checkout-7` in zone B repeatedly times out. Operations finds a missing route to the backend and updates the route table. From a bastion in zone A, `curl https://api.example.com/health` returns HTTP 200, and the network dashboard turns green. The incident is declared "resolved." Yet Pod `checkout-7` still times out because it uses a secondary interface and DNS resolves a private endpoint, whereas the bastion used a public VIP. Worse, the newly edited route diverted another service's return traffic through a firewall lacking connection state.

The problem goes beyond the edit itself. A configuration change can be valid while **post-fix validation tests the wrong source, wrong path, wrong protocol, or wrong criteria**. True validation must answer simultaneously: **is the previously failing user/workload working, do packets travel forward and back along the right path, does the app complete business logic, and did the change break related flows or open unauthorized access?**

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains diagnostic discipline from symptoms and blast radius through DNS, IP/routing, TCP, TLS, HTTP, packet captures, and logs—isolating causes rather than guessing configs. This lesson focuses on **post-remediation validation** using evidence from the original failing source and all related paths, never accepting "change applied" as sufficient proof.

Names like `api.example.com`, `db.example.com`, IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`, and resource IDs are documentation placeholders—never send live traffic to them. Run read-only probes, captures, configs, and canaries strictly within authorized scope; never reproduce incidents using side-effecting requests or unscheduled production load.

## 1. Learning Objectives

Upon completion, you will be able to:

1. State "fixed" criteria across three layers: **network path**, **transport/TLS**, and **business outcome**, with explicit timestamps, sources, destinations, and SLOs.
2. Distinguish the **actual failing source** from bastions, monitoring agents, load balancers, node hosts, and debug Pods carrying different identities or network policies.
3. Match the exact source process/Pod/VM/NIC/IP family, DNS resolver, egress gateway, proxy/mesh, request identity, and connection pool to run equivalent validation.
4. Trace **forward path and return path** as linked yet potentially asymmetric paths; inspect NAT/conntrack/firewall state and pre/post-translation tuples.
5. Separate **client→LB/proxy, proxy→backend, backend→database/third party**, and health-check paths when apps return 502/503/504 or gRPC errors.
6. Build a validation matrix covering **positive controls**, **negative controls**, cohorts/regions/zones/IPv4/IPv6, and incident-equivalent load.
7. Use Linux/Windows/Kubernetes commands, cURL/openssl, flow logs, packet captures, LB/backend logs, and tracing to verify the exact layer.
8. Verify network security edits never turn a timeout bug into **overly broad access**.
9. Design canaries, stop conditions, rollbacks, observation windows, before/after comparisons, and ways to separate change impact from coincidental recovery.
10. Write evidence-backed reports stating certainty levels, unverified gaps, validation owners, and incident closure standards.

## 2. "Applied" Differs from "Validated"

### 2.1. Four Distinct States

| State | Minimum Proof | Insufficient to Claim |
| --- | --- | --- |
| **Change applied** | Route/ACL/DNS/SG/NVA config saved on the target resource | Real packets traverse it; business logic recovered |
| **Control plane converged** | Effective route/next-hop/policy/endpoint state reflects new config | Dataplane stops dropping; return path is valid |
| **End-to-end communication passes** | Flow from **exact source** to destination passes TCP/TLS/HTTP or real protocol | All users/paths, sustained load, and security remain intact |
| **Service restored and safe** | User/business SLO recovers, affected cohorts pass, negative controls stay denied, regression/rollback checked | Unobserved risks have vanished entirely |

A VM pinging its gateway only proves **one ICMP flow**. `Test-NetConnection` to TCP/443 only checks one TCP connect from one source. HTTPS GET/health 200 only proves that URL/Host/identity/endpoint. Every check is useful yet must state its **scope**, never inflated into a system-wide claim.

### 2.2. Defining Hypothesis and Acceptance Criteria Pre-Change

Example:

> Hypothesis: Pod `checkout-7`'s subnet lacks a return route from the private backend, so SYN-ACK never reaches the Pod. Fixing the return route should restore TCP/443 from that exact Pod without opening inbound Internet access. Validation must prove bidirectional packets, valid TLS hostname, passing GET `/api/readiness` and read-only business RPC, 5xx returning to baseline, and direct public→backend access staying blocked.

Acceptance criteria must specify **primary validation probes**, **related paths**, **sample size and observation window**, **pass thresholds**, **rollback conditions**, and **approvers**. Setting criteria after seeing results invites bias: picking whichever test happened to pass and calling it fixed.

### 2.3. Three Independent Outcome Types

- **Functional:** expected HTTP/gRPC/SQL status, body/schema, authentication, and valid business action.
- **Performance/reliability:** success rate, p95/p99, timeout rate, retransmissions, connection establishment, and capacity under relevant load.
- **Security:** segmentation, least privilege, deny rules, unauthorized sources still rejected; audit/change consistency.

An "allow any/any" workaround can yield HTTPS 200 while **failing security**. Aggressive circuit-breaker retries can mask user errors while overloading downstream—hardly durable remediation.

## 3. Identifying the Exact **Failing Source**

### 3.1. "Same VPC/VNet" Does Not Mean "Same Source"

A bastion and an application in the same cloud region can differ in:
- Subnet ID/CIDR, route table association, availability zone, and next-hop gateway.
- Security group/NSG/NetworkPolicy, IAM role/serviceAccount, and host firewall.
- Primary/secondary NIC or source IP, IPv4/IPv6, and policy routing.
- Proxy/PAC, service mesh sidecar, egress gateway, and NAT public IP.
- DNS resolver, search suffix, private DNS zone links, and runtime caches.
- Connection pools, old keepalive sockets, mTLS certificates, or TLS trust stores.
- Container namespace/CNI overlay and exposed service ports.

A passing test from a bastion only proves: **the bastion reached that destination via that flow**. It proves nothing reliably about traffic from workload `checkout-7`.

### 3.2. Identity Matrix to Lock Down

| Category | Fields to Record | Why It Matters |
| --- | --- | --- |
| Process | App instance, PID, container/Pod, image/deploy version | Exact caller and connection pool |
| Identity | Service account, IAM principal, mTLS cert, user auth scope | Identity-based network/app policies |
| L3/L4 | Source IP:port, selected remote IP:port, protocol, IPv4/v6 | Exact 5-tuple, route/ACL/NAT rules |
| Interface | NIC/ENI, subnet, zone, namespace, host/Pod path | Avoid confusing guest routes with cloud fabric |
| Name service | FQDN, resolver, A/AAAA/CNAME, cached selected IP | Avoid testing a different endpoint |
| L7 | URL/Host/SNI/ALPN, HTTP method/path, gRPC service/method | Virtual hosts, auth, backend selection |
| Time | UTC, event time, config version, connection age | Avoid comparing old traffic with new config |
| Network middleboxes | Proxy, LB, NVA, NAT, VPN, peering/transit | Multiple legs and translated tuples |

### 3.3. From Application Process to Network Namespace

In Kubernetes, PodIP can differ from NodeIP; capturing on host `eth0` may show tunnels/SNAT rather than clear PodIPs. A debug Pod may carry a different `serviceAccount` or NetworkPolicy than the failing Pod. If you cannot run tests inside the production Pod, use an **authorized ephemeral debug container** attached to the exact Pod/namespace or rely on app/request logs, noting any non-equivalences (UID, capabilities, sidecar interception, DNS identity, certificates).

On Windows, a service running under a service identity may use different proxy settings and NIC route choices than an admin PowerShell session. In Java, JVM DNS caches and HTTP connection pools may keep picking an old IP even while a fresh cURL resolves the new IP.

### 3.4. Is the Source a User or a Backend?

An incident may start at a user browser, traverse CDN/LB to an API Pod, and continue from API to DB. "The failing source" depends on **the failing leg**:
- User report: browser→edge.
- LB 503 error: LB/proxy→backend.
- Application JDBC timeout: application Pod/VM→database.
- Webhook failure: third-party provider→ingress or app→partner.

Never treat a backend→Internet probe as proof of inbound client→API health, or API Pod→DB as proof of client→LB health.

## 4. Mapping Connection Hops Before Validation

~~~mermaid
flowchart LR
  USER["User/browser"] --> EDGE["CDN / LB VIP"]
  EDGE --> API["Proxy / API Pod"]
  API --> DB["Private database"]
  API --> PARTNER["External partner API"]
  API -. "DNS / service discovery" .-> DNS["Resolvers"]
  API -. "NAT / Firewall / egress" .-> NAT["Middleboxes"]
~~~

**Every arrow can be a separate TCP connection** with its own source IP, firewall rule, DNS target, and retry policy. Fixing one leg may not fix the next. When TLS terminates at a proxy, client→edge TLS certs and edge→backend TLS/mTLS are two independent trust domains.

### 4.1. Building a Per-Leg Flow Table

~~~text
Leg A — User -> public edge:
  source=user_public_IP:ephemeral
  dest=203.0.113.80:443
  TLS SNI=api.example.com
  result=HTTPS status, request-id

Leg B — Edge -> API:
  source=edge_private_IP:ephemeral
  dest=10.42.20.40:8080
  Host/path/health checker may differ
  result=upstream connect, HTTP status

Leg C — API -> database:
  source=10.42.10.25:ephemeral
  dest=10.42.30.15:5432
  result=TCP + JDBC auth/query

Leg D — API -> partner:
  source=10.42.10.25:ephemeral
  translated post-NAT source=PUBLIC_EGRESS_IP:port
  dest=198.51.100.40:443
  result=TLS + partner API
~~~

Addresses are documentation placeholders; never send real queries to them outside test environments. Mapping hops and pre/post-NAT tuples lowers the risk of fixing routing or failing over the wrong leg.

## 5. Forward Path and Return Path: Both Directions Must Be Valid

### 5.1. SYN Reaching Destination Is Not a Complete TCP Connect

~~~mermaid
sequenceDiagram
  participant C as Client workload
  participant FW as Stateful firewall/NAT
  participant S as Server
  C->>FW: SYN src 10.42.10.25:51834 dst 10.42.30.15:443
  FW->>S: SYN forwarded
  S-->>FW: SYN-ACK src 10.42.30.15:443
  Note over FW: Return rule/route/state determines delivery
  FW-->>C: SYN-ACK only when return path valid
  C->>S: ACK and application protocol
~~~

If the return route is missing or replies route through **a different stateful NVA**, clients see only SYN retransmissions even though the server received SYN and sent SYN-ACK. Verify both the source's forward table **and** the destination's return route back to the source/post-NAT address. Never call "route fixed" from client-side `ip route get` alone.

### 5.2. Stateless ACLs and Ephemeral Return Ports

A client using source TCP/51834 calls server TCP/443; replies from server TCP/443 carry **destination port 51834**. Stateful SGs/NSGs track return flows automatically, whereas stateless ACLs/NACLs/packet filters require bidirectional rules per model. After permitting outbound TCP/443, confirm replies are not blocked on ephemeral ports along the return path; never open the entire TCP range/any-any unconditionally.

### 5.3. NAT State and Asymmetry

Outbound SNAT transforms tuples:

~~~text
Before NAT:
  10.42.10.25:51834 -> 198.51.100.40:443

After NAT:
  203.0.113.80:42019 -> 198.51.100.40:443

Return observed by remote:
  198.51.100.40:443 -> 203.0.113.80:42019

NAT state restores return packet to:
  198.51.100.40:443 -> 10.42.10.25:51834
~~~

A remote server may allowlist the NAT public IP. After an egress gateway change, **TCP routing may be valid** yet the remote ACL blocks the new public IP; validating from a bastion with a different egress IP does not represent the app. If NAT port/state expires or asymmetric returns bypass NAT, initial SYNs arrive while replies fail to reach the original source.

### 5.4. Checking Route Models per Cloud Provider

AWS subnet route tables/main associations, Azure UDR/system/BGP effective routes, and GCP VPC routes differ in semantics. A screenshot showing a route object exists does not prove it applies to the **exact source NIC/subnet**. With NVAs/Transit/VPNs, cloud-side reachability does not prove the appliance/firewall/on-prem route forwards traffic or delivers replies back. Use provider tooling strictly within supported versions/scopes; never equate control-plane analyzer results with real packet traversal.

## 6. Establishing Before/After Baselines

### 6.1. Variables to Hold Constant for Fair Comparison

- **Source:** exact workload/instance/Pod/zone, or a canary with matching network identity and documented differences.
- **Destination:** same DNS-selected remote IP, or split old/new IPs if DNS changed.
- **Protocol:** TCP/UDP, HTTP/1.1 vs. HTTP/2/gRPC, TLS/mTLS, auth.
- **Request:** same hostname/SNI, method/path, payload class, and timeout.
- **Conditions:** load, time window, retry counts, connection reuse vs. new connections, and backend version.
- **Metrics:** success/error rate, p95/p99 latency, timeouts, retransmissions, TLS errors, backend health, and network verdicts.

Never compare a pre-change business HTTP POST against a post-change GET `/health` and declare SLO recovered. If original sources/payloads cannot be replayed safely, document limitations and supplement with passive production telemetry.

### 6.2. "Before—After—Sufficient Proof?" Table

| Metric | Pre-Change | Post-Change | Valid Conclusion |
| --- | --- | --- | --- |
| Source Pod → DB TCP SYN-ACK | Timeout | Handshake pass | Specific TCP path restored |
| TLS hostname verified | Fail | Pass | TLS identity matches tested URL |
| `GET /api/items` | 503 | 200 + valid body | Read-only request restored |
| p95 business latency | 2.5s | 180ms | Improved within comparable window |
| Failed attempts / total | 800/1000 | 1/1000 | Strong improvement; check cohort/load |
| Disallowed source → DB | Deny | Deny | Security negative control intact |
| Backends in zone B | 0/3 healthy | 3/3 healthy | Backend health restored; traffic test still needed |
| NAT drop counters | Rising | Flat during peak | Improved if traffic rate/flow matched |

Never copy these hypothetical figures into real reports; every checkmark needs a log/metric/test run ID and timestamp. "0 errors in 3 requests" **cannot** prove low error rates when the prior fault occurred at 1%.

### 6.3. Separating Natural Recovery from Change Impact

An upstream may self-heal right as you edit a route, or LB health flapping may stop when load dips. Therefore:
- Compare **matched clients/cohorts** before and after; monitor safe holdouts/controls in parallel if available.
- Record config version, apply time, convergence, and telemetry event times.
- Confirm the matched drop rule/faulty packet path cleared post-change, not merely that user errors fell.
- State the causal mechanism: "Return route X updated from deny/unreachable to Y; server SYN-ACKs now reach app NIC" beats "dashboard green after restart."

### 6.4. Verifying Behavior the Change Must **Not** Alter

Editing shared routes, NATs, or firewalls can touch multiple subnets, service accounts, AZs, and ports. Passing tests from the original failing source is **necessary**, yet insufficient if shared blast radius exists. List directly affected flows alongside flows that must **remain blocked** by design.

## 7. Multi-Dimensional Validation Matrix

You do not need every Cartesian combination when huge; pick dimensions based on blast radius and incident data, explicitly recording coverage.

| Dimension | Representative Sample Needed | Rationale |
| --- | --- | --- |
| Affected source | Exact VM/Pod/user cohort, NIC/identity | Proves failing group recovered |
| Unaffected control | Always-healthy source | Detects breakage on existing healthy paths |
| Source subnet/zone | Zone A, zone B, secondary NIC, private/public | Routing/NAT/ACLs differ |
| IP family | A IPv4, AAAA IPv6 | `0.0.0.0/0` does not cover `::/0` |
| Destination selection | DNS IP A/B, private endpoint, LB VIP | Avoids testing only one healthy backend |
| Protocol/port | TCP/443, UDP/DNS, gRPC/h2, DB TCP/5432 | Policies apply per protocol/port |
| Request path | /health, /api/read, authorized RPC | Health endpoints may bypass business paths |
| Connection state | New TCP/TLS vs. pooled long-lived | Stale reuse, DNS TTL, draining |
| Direction | Client→server and server→client reply | Return routing/NAT/session state |
| Policy | Authorized allow + unauthorized deny | Security regression |
| Time/load | Immediate, post-convergence, post-idle TTL, peak-like | Load/idle/time-triggered faults |
| Backend/cohort | Canary, old/new version, LB target, remote region | Partial or intermittent failures |

**Coverage choices must be justified.** If a change only edits one subnet route for TCP/443 inside a private VPC, you do not need to probe every Internet user; you definitely must check **that source subnet, return path, and shared resources**. For security rules, negative controls are mandatory and must never be skipped because positive checks passed.

## 8. Verifying DNS and Selected Endpoints Post-Fix

### 8.1. DNS Answers at the Real Source

If the incident hit a Pod with a local caching resolver, do not merely run `dig` on a laptop or jumpbox. Trace the DNS path of the **failing process/namespace**: FQDN, A/AAAA/CNAME, recursive resolver, OS/JVM/browser custom caches, private/public DNS zones, and effective selected remote IP.

~~~bash
# Linux source, strictly against hostnames in authorized environments.
getent ahosts api.example.com
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid
cat /etc/resolv.conf

# When systemd-resolved is present, inspect state (do not flush):
resolvectl status
resolvectl query api.example.com
~~~

`getent` may use NSS/`hosts`; `dig` queries DNS directly its own way and skips Java/browser caches. Discrepancies between them do not automatically prove DNS is broken. Record the **actual selected IP** from verbose cURL, app socket logs, or packet captures, not merely DNS record lists.

### 8.2. Updating DNS Does Not Instantly Move Existing Sockets

After rolling back from endpoint B to A, authoritative DNS may return A-only, yet HTTP/1.1 keepalives, HTTP/2/gRPC channels, and proxy pools keep established connections open to B. Validation must distinguish:
1. Do resolvers return A yet?
2. Do **new** connections from the failing source choose A?
3. Are requests still flowing over **old** connections to B, and do they drain safely?
4. Did business functionality recover and did B stop receiving traffic past the drain window?

If B caused errors, "DNS is now A" does not prove the incident ended. Conversely, traffic reaching B during a drain window may be by design; weigh endpoint severity against stop criteria.

### 8.3. When Multiple Addresses Exist

A hostname may return multiple A/AAAA addresses, weighted/canary DNS, anycast/CDNs, or private endpoints. IP A being healthy does not prove IP B is healthy. When validating a 5–10% intermittent fault, break down **request denominators per remote IP/backend** instead of relying on aggregate error rates. For HTTPS, preserve Host/SNI via `--resolve` when pinning an IP to avoid artificial certificate errors.

### 8.4. Negative DNS Caching and Differing Resolvers

A newly created name may hit cached NXDOMAIN/NODATA in resolvers or JVMs; do not label name-resolution failures as TCP timeouts when no SYN was ever sent. When verifying "DNS fixed," separate NXDOMAIN, SERVFAIL, REFUSED, timeouts, remaining TTLs, and selected resolvers. Never flush caches fleet-wide without approval; it risks DNS query surges and hides evidence. Passive logs and controlled canaries suffice for verification.

## 9. Verifying Routing and Policy from the **Exact NIC/Namespace**

### 9.1. Guest Route Lookups Are Not Cloud Effective Routes

~~~bash
# On the exact Linux host/network namespace and authorized destination.
ip -br addr
ip -4 route
ip -6 route
ip rule show

ip -4 route get 198.51.100.40
ip -4 route get 198.51.100.40 from 10.42.10.25
~~~

`ip route get` identifies source IP, interface, and next hop **from the guest OS**. With policy routing or multiple NICs, supply the actual source IP bound by the app. Cloud VPC/VNet routing, NAT gateways, peering/transit, and NVAs sit outside guest tables; verify effective cloud routes for the exact subnet/NIC/flow and attachment state. Never alter guest default routes just because a cloud next hop higher up failed.

### 9.2. Routes Must Be Specific to Both Source and Destination

Hypothetical example:

~~~text
Source Pod 10.42.10.25 -> DB 10.99.20.30:5432
Source subnet route:
  10.99.0.0/16 -> Transit Hub
  10.99.20.0/24 -> Inspection NVA

Return subnet route from DB:
  10.42.0.0/16 -> Transit Hub
  10.42.10.0/24 -> Wrong appliance

App symptom:
  SYN reaches DB, SYN-ACK fails return
~~~

Under longest-prefix match, `/24` picks a different path than `/16`. Checking only that "both VPCs have routes for the broad CIDR" proves nothing; check **specific prefixes**, priorities, propagation/state/associations per provider, and return routes.

### 9.3. Policy Allow Differs from Route Reachable

Security groups, NSGs, NACLs, NetworkPolicies, cloud firewalls, and host firewalls differ in stateful/stateless semantics and identity rules. If routing is right yet a firewall denies, fix only the approved source/dest/port/protocol rule; validation must prove the authorized flow passes and **an unauthorized source remains denied**. A route-analyzer "reachable" result or Flow Log `ACCEPT` covers only that tool/log scope, not full transport/app probing.

### 9.4. Return Routing Is Critical Across Cloud Transit and NVAs

Peering, hubs, transit gateways, and VPNs do not automatically enforce symmetric paths. A stateful appliance may see SYN yet miss SYN-ACK if the return route bypasses via another appliance. After fixing a route, test a reverse-direction flow within permitted bounds **or** inspect captures/flow logs for the return tuple. Never open new unsolicited inbound rules just to test if security forbids unsolicited inbound traffic; return packets of an established flow differ from unsolicited inbound connections.

## 10. Verifying TCP and Return Paths with Packet Evidence

### 10.1. Three Distinct TCP Outcomes

~~~text
Successful TCP connect:
  Client -> Server SYN
  Server -> Client SYN-ACK
  Client -> Server ACK

Active refusal:
  Client -> Server SYN
  Server/middlebox -> Client RST/ACK

Timeout/no handshake:
  Client -> Server SYN
  SYN retransmissions
  No SYN-ACK/RST observed before deadline
~~~

- SYN/SYN-ACK/ACK at source proves the handshake for that flow, **not TLS/HTTP success**.
- RST indicates no listener, active rejection, or peer reset—not a "silent packet drop."
- Timeout shows the source received no timely reply, **not that SYN never arrived**; return paths can drop replies.

### 10.2. TCP Checks from the Exact Source

~~~bash
# Linux: use curl to check HTTPS from the real client.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health

# If TCP sockets and OS permissions allow observation:
ss -tn
ss -s
~~~

In `curl`, `time_connect` is cumulative from start, not isolated proof of return paths or middleboxes. If the app uses `HTTPS_PROXY`, cURL may connect to the proxy instead of the origin. Record the actual remote IP and proxy/mesh settings to validate the intended hop.

### 10.3. Narrow Packet Captures

~~~bash
# Strictly for authorized endpoints/flows and bounded duration.
sudo tcpdump -ni any 'host 198.51.100.40 and tcp port 443'
~~~

Addresses are documentation examples. Source captures verify SYN departure or data/retransmissions; destination captures verify SYN arrival and SYN-ACK departure; NAT/NVA logs bridge the middle. Never capture full production traffic or collect cleartext HTTP/secrets unnecessarily. PCAPs can miss packets due to filters, interfaces, tunnels, offloading, or drops; always document coverage.

### 10.4. Correlating Pre/Post-NAT Tuples

If the app opens TCP from `10.42.10.25:51834` and the remote server sees `203.0.113.80:42019`, searching remote logs for `10.42.10.25` finds nothing due to SNAT. Validating egress NAT requires checking the remote allowlist for the public IP, NAT session/port state, return mappings, and load capacity. Never claim "the app never sent packets" from a mismatched private IP or missing direct public route.

### 10.5. New vs. Reused TCP Connections

A route fix can let **new TCP connects** pass while old connections reset or stick to pre-change NAT paths. With HTTP/2/gRPC multiplexing requests over one socket, a fresh cURL misrepresents app pools. Test first-after-idle, connection reuse, streaming, cancellation, and connection draining whenever incident symptoms point there.

## 11. Verifying TLS Without Weakening Security

### 11.1. TCP Passing Is Not TLS Passing

When TCP connects yet `SSLHandshakeException` or cURL cert verification fails, do not tweak routes without network evidence. Check TLS server name, cert trust/hostname/SAN, expiry, SNI routing, ALPN, protocols/ciphers, mTLS client certs, and proxy TLS interception per design.

### 11.2. Keeping Host/SNI with cURL When Pinning an IP

~~~bash
# IP is documentation placeholder; substitute approved test endpoint.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.40 \
  -v https://api.example.com/health
~~~

`--resolve` binds the hostname to a chosen IP for that cURL run while preserving the URL hostname for SNI/Host/cert checks. Calling `https://198.51.100.40` directly causes artificial hostname mismatches unrelated to routing. **Never use `-k`/`--insecure` to declare TLS fixed**; if temporarily used for isolation, log it as verification-bypassed and failing security criteria.

### 11.3. OpenSSL s_client

~~~bash
# Only against authorized endpoints, combining SNI and hostname verification.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com -verify_return_error \
  -brief < /dev/null

# Verify ALPN if the app requires HTTP/2:
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -alpn h2,http/1.1 -brief < /dev/null
~~~

Output and flags vary by OpenSSL version; `s_client` tests TLS without sending HTTP/business requests by default. Established TCP/TLS does not prove real HTTP/2 app compatibility, gRPC service health, or valid auth tokens.

### 11.4. mTLS and Multi-Leg TLS

If a mesh or ingress terminates TLS, verify the exact leg: browser→ingress certs and ingress→backend mTLS can use different SNIs, CAs, SPIFFE identities, and ALPNs. A laptop cURL passing with a public CA does not validate internal mTLS client identities. Use application calls/traces carrying the real service identity, never exposing private keys on command lines or in logs.

## 12. Verifying HTTP/gRPC and Business Outcomes

### 12.1. Reading HTTP Status in Context

| Result | What Is Proven | What Remains Uncertain |
| --- | --- | --- |
| TCP connected | A TCP endpoint/proxy answered | TLS/HTTP service health |
| TLS verified | Trust/hostname valid for tested endpoint/hostname | Backend readiness, auth, API |
| HTTP 200 /health | Health route responded | Business route depending on a separate DB |
| HTTP 401/403 | L7 responder/auth denial exists | Authorized caller, business success |
| HTTP 404 | Route/resource not found | DNS/route failure; may simply be wrong path |
| HTTP 429 | Rate limit active | Downstream capacity or policy aligned with SLO |
| HTTP 502/503/504 | Proxy/backend/app issue on response path | Client→VIP route being the sole fault |
| gRPC HTTP/2 status 200, grpc-status != 0 | RPC error semantics present | Business success merely from HTTP 200 |

Define exact validation parameters: **method, path, Host, auth, request body class, and expected response/content** from the original incident, not just basic healthchecks. For gRPC, inspect `grpc-status`/trailers and response semantics rather than treating TCP/443 or HTTP/2 `:status 200` as business success.

### 12.2. Request IDs Stitching Hops Together

~~~text
Client log:
  request_id=req-42
  source=checkout-pod-7
  remote=203.0.113.80:443
  status=503

Edge proxy log:
  request_id=req-42
  frontend TLS verified
  upstream=10.42.20.40:8080
  upstream_connect_timeout=true

Backend log:
  request_id=req-42 NOT FOUND
  listener port=8080, app healthy on different node
~~~

If the proxy fails to forward the request, the backend will lack the request ID; this absence is meaningful only once backend log coverage is confirmed. Inspect the **selected upstream IP** and proxy→backend security/routing. If downstream DB/partner calls fail, trace from the backend app to that dependency.

### 12.3. Do Not Mutate Business State in Tests

To validate a payment system, avoid sending POST requests creating real charges and "rolling back manually." Prefer representative dependency-backed health/GET endpoints, test tenants/sandboxes, idempotency keys, or contractually safe read-only calls. If write validation is truly required, secure test data, approvals, cleanup/compensation, strict attempt caps, and side-effect reconciliation.

## 13. Negative Controls and Least-Privilege Validation

### 13.1. Green Positive Tests Are Insufficient

Suppose an SG rule changes from deny to allow for TCP/5432. App source `10.42.10.25` connects to DB, yet the operator added `0.0.0.0/0:5432`. Network functionality returned, **with a severe security regression**. Verify rule source ranges, identities, return behavior, and actual **denial of unauthorized sources**.

### 13.2. Representative Negative Test Suite

- Sources outside allowed subnets/serviceAccounts targeting private DB must be denied.
- Unserved ports (e.g., TCP/22 from Internet) stay blocked per policy.
- Unauthorized cross-tenant/cross-namespace traffic stays denied.
- IPv6 paths are not accidentally opened when fixing IPv4 rules.
- Inbound Internet does not automatically open when fixing outbound NAT/SNAT.
- Egress to non-allowlisted destinations stays blocked if required by design.

**Never run broad scans or probe unauthorized systems.** Negative controls must use security-approved flows, proven via effective policy inspection and log verdicts when active probing is unauthorized. Never run "unauthorized tests" with another person's real credentials.

### 13.3. Stateless ACLs, Stateful SGs, and Return Flows

An inbound deny rule can be valid policy while replies of established flows pass through a stateful SG. Negative tests for **unsolicited inbound** differ from return traffic; never demand "all inbound denied" in a way that blocks return SYN-ACKs on stateless ACLs. Match direction, ephemeral return ports, connection state, source identity, and NAT translations to the firewall/ACL model.

### 13.4. Security Results Are Required to Close Incidents

If positive checks pass while a negative control fails, status is not `COMPLETED/RESOLVED` under security standards. Roll back or narrow the rule—prioritizing exposure reduction—then re-validate. If a control cannot be tested, log `NOT VERIFIED` with an owner and risk note rather than marking `PASS`.

## 14. Checking Shared-Resource Blast Radius

### 14.1. Blast Radius Across Shared Components

An edit can affect workloads outside the original incident:
- Shared DNS resolvers/zones, CNAMEs/public VIPs, or private endpoint zone links.
- Default routes, NAT Gateways, Transit Hubs/VPNs, service mesh egress gateways.
- Shared firewall/NVA policies spanning multiple subnets, reused security groups.
- L7 load balancer backend sets, target groups, and weighted/canary routes.
- TLS certificates/CA trust stores, mTLS mesh identities, OAuth/auth gateways.
- Node-level CNI rules, Kubernetes NetworkPolicies, and DNS service discovery.

For every shared component, list **critical dependent apps/paths** and monitor read-only probes or passive telemetry for them post-change.

### 14.2. Affected / Unaffected Control Matrix

| Flow | Pre-Change | Expected Post-Change | Purpose |
| --- | --- | --- | --- |
| Zone B Pod → private API TCP/443 | Timeout | TCP/TLS/HTTP pass | Failing source |
| Zone A Pod → private API | Pass | Still pass | Ensure healthy flow unbroken |
| LB → backend B TCP/8080 | Pass | Still pass | Shared backend leg |
| API → DB TCP/5432 | Pass | Still pass | Dependency route |
| API → partner via NAT TCP/443 | Pass | Still pass | Shared egress/NAT |
| Internet → private DB TCP/5432 | Deny | Still deny | Negative security control |
| Unauthorized Pod → backend B | Deny | Still deny | NetworkPolicy isolation |
| IPv6 source → API | Per design | No regression | Separate family |

Do not convert every row into active production probes without authorization. Where active testing is restricted, inspect app/flow/firewall metrics and note the lower level of proof.

### 14.3. Diff Effective Policy and Routing, Not Just Config Files

A saved config change may not bind to the right resource. Compare before/after **effective routes, policy associations, target health, backend weights, and zones** plus propagation state per provider/CNI. Never inspect an unattached route table and assume the change took effect.

### 14.4. What If a Fix Causes Regressions Elsewhere?

If a canary fixes the failing source while breaking previously healthy flows, stop criteria must trigger: halt rollout and roll back or iterate via approved fix. Never mask regressions with retries or longer health timeouts to force green dashboards. Account for propagation delays when comparing expected vs. observed behavior, but never excuse security deny/allow violations that way.

## 15. Canaries, Stop Conditions, and Rollback

### 15.1. Why Canaries Matter

Route/SG/NAT/DNS edits can span subnets, AZs, regions, or shared workloads. Changing all of production at once obscures attribution and complicates rollback if access breaks. **Canaries** must mirror **the failing source's network identity**, not simply an easy-to-reach test machine.

When fixing outbound firewalling for zone B Pods, pick a Pod sharing the same NetworkPolicy/serviceAccount/egress gateway, test a read-only endpoint with exact Host/SNI/auth, check TCP/TLS/HTTP, NAT public IP, firewall verdict, p95, and negative controls—then expand coverage to other Pods/zones with approval. A zone A canary **cannot represent** zone B when route tables/NAT/ACLs differ.

### 15.2. Concrete Stop Conditions

~~~text
Stop rollout if:
- Any expected-deny security control becomes allowed.
- Affected-cohort error rate gets worse than agreed stop threshold.
- Originally healthy clients now show 5xx / TCP timeout spikes.
- NAT port allocation failures, firewall denies or packet loss spike.
- Backend health, latency or available rollback path regresses.

Proceed only if:
- Effective route/policy matches intended configuration.
- An actual affected source passes its required application flow.
- No verified security negative-control regression.
- Metrics remain stable during the agreed canary window.
~~~

Set thresholds using baselines/SLOs and business risk. For **security bypasses**, immediate halt may apply even when functional checks are green. Document owners, approvals, blast radius, stop criteria, and rollback steps pre-change.

### 15.3. Rollback Also Requires Full Validation

Rolling back is more than reverting a line of route/ACL config:
- Control plane propagation/attachments may lag.
- DNS TTLs, JVM caches, and long-lived HTTP/2/gRPC sockets may stick to old endpoints.
- Stateful firewall/NAT connection state may not automatically switch back.
- LB backends/draining/health and retry queues may retain prior state.

Therefore, **re-validate from the failing source and negative controls post-rollback** instead of declaring rollback done on an empty IaC diff.

### 15.4. Roll-Forward Is Not Chaining Unverified Edits

If a canary fails because a backend remains unhealthy, any additional change needs its own hypothesis and approval. If a change lets unauthorized sources reach a DB, roll back/narrow the policy per security incident procedures before optimizing performance. Never mask regressions by bumping timeouts or retries until dashboards turn green.

## 16. Validation Timing: Immediate, Post-Convergence, Post-Idle, and Under Load

### 16.1. Why One `curl 200` Is Insufficient

Faults triggered only after 60s idle, at DNS TTL refresh, during scheduled jobs, or under peak load vanish during quiet manual tests. Define windows covering:
1. **Immediately post-apply:** route/ACL/target effective, source/target flow.
2. **Post-convergence:** DNS, cloud routes, LB readiness, and existing socket draining.
3. **Past idle threshold:** first-after-idle request through the exact client pool.
4. **Under representative load:** QPS/concurrency matching the incident where permitted.
5. **Across recurring triggers:** batch/cron/zone failover if that triggered the original fault.

### 16.2. Sample Size and Failure Rates

If independent requests each fail with probability \(p\), the probability of zero errors across \(n\) trials is:

\[
P(0\text{ failures})=(1-p)^n.
\]

At \(p=0.01\) and \(n=100\), \(0.99^{100}\approx 36.6\%\). Thus **100 passing requests** remain quite plausible even at a 1% true error rate. Real failures also cluster by zone, connection, or endpoint, invalidating independence assumptions. Use large-sample passive telemetry on exact cohorts alongside bounded active probes rather than generating massive artificial load.

### 16.3. Never Subject Production to Unbounded Load Tests

If a bug only surfaces at 20,000 simultaneous connections, do not generate 20,000 extra connections just to sign off. Observe natural peak traffic, NAT/conntrack/DB session metrics, controlled canaries, or approved staging load tests with stop/rollback gates. Where matching load cannot yet be observed, report `PARTIALLY VERIFIED` with the monitoring gap rather than `FULL PASS`.

### 16.4. Mitigation and Resolution Are Distinct Levels

User-facing error rates may meet SLO after rerouting while negative controls or long-term behavior stay untested. Report `MITIGATED / MONITORING / VALIDATION PENDING` per company workflow, naming owners, evidence gaps, and closure conditions. Avoid treating one passing connect as durable remediation.

## 17. Linux Validation Commands from the Exact Source

### 17.1. Source, NIC, and Routing

~~~bash
hostname
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Replace documentation IP with actual selected destination.
ip -4 route get 198.51.100.40
ip -4 route get 198.51.100.40 from 10.42.10.25
~~~

`ip route get` is a guest OS lookup and hides cloud VPC/VNet effective routes and NAT/LB fabrics. With multiple NICs, specify the app's real source IP; in containers/Pods, run inside the right network namespace. When apps use a proxy, the remote TCP peer may be the **proxy**, not the origin.

### 17.2. DNS and TCP/TLS/HTTP from the Right Namespace

~~~bash
getent ahosts api.example.com
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'ip=%{remote_ip} port=%{remote_port} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

`curl` timings are **cumulative timestamps**, not independent durations to sum together. HTTP code `000` means no HTTP response arrived; read exit status and stderr to separate DNS/connect/TLS/read errors. Never substitute an admin machine for a Pod when source subnets/NAT/proxies differ.

### 17.3. Testing Two IPs with Identical Host/SNI

~~~bash
# Documentation IPs; substitute approved test endpoints only.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.40 \
  -v https://api.example.com/health

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.41 \
  -v https://api.example.com/health
~~~

`--resolve` keeps the URL hostname for certificate/SNI/HTTP Host on direct connections. When `HTTPS_PROXY` or a mesh is active, check the real leg via `-v` and proxy logs; cURL may not force the upstream origin chosen by the proxy. **Never** use `-k`/`--insecure` to mask TLS failures during sign-off.

### 17.4. Sockets and File Descriptors

~~~bash
ss -s
ss -tn
ss -tanp
# If lsof and permissions exist, substitute actual PID.
lsof -Pan -iTCP -p PID
~~~

High `ESTABLISHED` counts do not prove app requests succeed; `CLOSE_WAIT` can mean local processes failed to close after FIN; `TIME_WAIT` can reflect normal TCP lifecycles. Inspect by exact PID/namespace; never bump FD/ephemeral limits blindly when the root cause is connection churn or NAT exhaustion.

### 17.5. Narrow, Authorized PCAPs

~~~bash
sudo tcpdump -ni any 'host 198.51.100.40 and tcp port 443'
~~~

Keep filters, durations, and retention strict, and note interfaces, namespaces, tunnels, and offloading. A client PCAP showing SYN without SYN-ACK only proves the client received no reply in that window, not which middlebox dropped it. Pair with destination/NVA/NAT logs or two-sided captures, avoiding unnecessary payloads/secrets.

## 18. Windows Validation Commands

### 18.1. Inspecting NIC, IP, DNS, and Routing

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress
~~~

With multiple NICs and source bindings, an admin PowerShell session may pick a different interface than a service process. Record actual `SourceAddress`, `InterfaceAlias`, and proxy settings instead of treating admin shells as equivalent to distinct service-account identities.

### 18.2. Name Resolution and TCP Connect

~~~powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
ipconfig /displaydns

Test-NetConnection -ComputerName api.example.com -Port 443 -InformationLevel Detailed
curl.exe --verbose --max-time 15 https://api.example.com/health
~~~

`Test-NetConnection -Port` validates only TCP handshakes, not TLS certificates or HTTP bodies. `curl.exe` invokes the real cURL binary rather than the Windows PowerShell 5.1 `curl` alias. Never run `ipconfig /flushdns` in production just to force a green check; flushing alters cache state and hides socket/resolver issues.

### 18.3. Read-Only HTTP GET in PowerShell

~~~powershell
# Single-line example for Windows PowerShell; URL must be an authorized endpoint.
try { $r = Invoke-WebRequest -Uri "https://api.example.com/health" -TimeoutSec 15 -UseBasicParsing; Write-Output ("status=" + $r.StatusCode) } catch { Write-Output ("error=" + $_.Exception.Message) }
~~~

`-UseBasicParsing` is helpful in Windows PowerShell 5.1; behavior varies by PowerShell version. Never treat status 200 on a health endpoint as enough if the main app uses mTLS, auth, or separate business paths. Match source and service identity when testing app incidents.

## 19. Kubernetes: Validating from the Real Pod, Not Only Debug Pods

### 19.1. Originating Network Identity

~~~bash
# Resource names are placeholders; use strictly in authorized namespaces.
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o wide
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o jsonpath='{.spec.serviceAccountName}'
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o jsonpath='{.spec.dnsPolicy}'

# Only when exec permissions exist and container includes these binaries.
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- cat /etc/resolv.conf
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- getent ahosts api.example.com
~~~

Check PodIP, node, zone, namespace, service account, labels, NetworkPolicies, mesh sidecars, and DNS policy. A fresh debug Pod in the same namespace **may not share** labels, identity, network policies, or sidecars with the failing Pod; document any equivalence gaps when using debug Pods.

### 19.2. Checking Services, EndpointSlices, and Readiness

~~~bash
kubectl -n LAB_NAMESPACE get svc SERVICE_NAME -o wide
kubectl -n LAB_NAMESPACE get endpointslice -l kubernetes.io/service-name=SERVICE_NAME
kubectl -n LAB_NAMESPACE get pod -l app=SERVICE_NAME -o wide
kubectl -n LAB_NAMESPACE describe pod BACKEND_POD
~~~

A ClusterIP Service keeps a stable IP while Pods and EndpointSlices churn. Passing client→Service DNS/routing **does not prove** all backend Pods are healthy. With Ingress/Gateway/Service Mesh, separate frontend and backend legs; check target readiness, draining, and selected upstream logs.

### 19.3. NetworkPolicies and Bidirectional Rules

Both source egress and destination ingress policies can apply simultaneously. When adjusting a policy to allow TCP/5432, verify DNS egress, source/destination labels, ports, and that **unauthorized Pods** remain denied. CNI, overlay routing, and node SNAT can make cloud flow logs show NodeIPs instead of PodIPs; do not misdiagnose policies from untranslated IPs.

### 19.4. When the App Container Lacks curl/tcpdump

Never install tools into production images or grant `NET_ADMIN` just to test. Use an approved ephemeral debug container in the same Pod (noting PID/filesystem/credentials/sidecar differences), or rely on app telemetry/request IDs and a matching canary. "Tools unavailable" is an **evidence gap**, never an excuse to mark paths PASS.

## 20. Flow Logs, Proxy Logs, and Tracing: Proving Each Leg

### 20.1. Each Source Covers Only Its Own Scope

~~~text
Application trace req-1001:
  From checkout-pod-7 at 09:05:10 UTC
  selected DNS/remote IP, method/path, outcome

Source Pod packet capture:
  SYN/HTTP data on actual NIC/namespace

Cloud flow logs:
  allow/deny/metadata for configured logging resource

NAT/NVA/firewall:
  translated pre/post-NAT tuples, session state, rule verdict

LB/proxy:
  frontend response status, selected upstream, connect time

Backend:
  request ID, health, dependency call, business response

Client:
  observed HTTP/gRPC status, response body and latency
~~~

A Flow Log `ACCEPT` does not mean HTTP 200; sampled/aggregated logs miss individual packets and lag in time. Missing log entries do not prove absent traffic if logging wasn't enabled on that interface/resource, filters/sampling/ingestion excluded it, or proxies/NAT changed tuples.

### 20.2. Request IDs May Be Missing Because of the Failing Hop

A proxy reporting upstream connect timeout explains why the backend lacks a matching request ID, yet you must check log coverage, ID propagation, and selected targets before concluding the backend received nothing. In gRPC/HTTP/2, multiple RPCs share one TCP socket, so a TCP stream does not map to a single request ID.

### 20.3. What Packets Prove When TLS/HTTP Fails

- SYN/SYN-ACK/ACK reaching the client: transport handshake reached connected state.
- TLS Certificate alert: TCP path works; failure is TLS trust/SNI/mTLS.
- HTTP 503 from LB: frontend L7 responder works; upstream/backend leg fails.
- Server sent TCP data that client never received: check return routes, NAT/firewall state, retransmissions/PMTU, and capture coverage.
- TCP data reached server without HTTP handler running: inspect TLS termination, proxy, app listener, or thread pools—not just routing.

### 20.4. Comparing Timestamps Properly

A post-fix control-plane analyzer run does not refute a pre-fix outage PCAP; correlate audit/config revisions with event UTC. Flow log **ingestion time** often lags **event time**. If client/server clocks are skewed, never compute one-way latency by subtracting unsynchronized PCAP timestamps.

## 21. Intermittent Faults, Peak Load, and Idle: Validate the Exact Trigger

### 21.1. Matching Observation Windows to Failure Modes

| Original Trigger | Additional Validation Needed | If You Only Run One GET |
| --- | --- | --- |
| Continuous failure | Exact source/dest/identity and request type | Bastion in another subnet can hide fault |
| Post-DNS TTL / rollout | By resolver-selected IP, new vs. reused socket, draining | Old channel keeps hitting old endpoint |
| Post-LB/NAT idle timeout | First-after-idle via pooled client | Fresh cURL TCP always passes |
| Load-dependent only | NAT/conntrack/pool capacity, retries, p95/error rate at peak-like load | Light traffic never reproduces it |
| Zone/region shift only | Test route associations and backend replicas | Healthy zone hides broken zone |
| Large payloads only | PMTUD/ICMPv6 PTB, TLS records, HTTP bodies | Small `/health` passes |
| Streaming/gRPC only | Long-lived channels, GOAWAY, flow control | TCP port probe passes |
| Retry/failover only | Actual attempts, idempotency, downstream routes | Final success hides failed attempts |

### 21.2. HTTP/2 and gRPC Connection Pinning

A DNS update may return endpoint B while an existing gRPC channel keeps an HTTP/2 TCP socket open to A. To validate rollbacks or canaries, measure requests per selected subchannel/backend, connection age, and GOAWAY/draining. Killing all channels abruptly drops in-flight streams; use controlled draining and safe retries.

### 21.3. NAT State Expiring After Idle

When a managed firewall/NAT silently drops an idle mapping without FIN/RST, the OS socket can stay `ESTABLISHED`. New TCP connects succeed while reused sockets time out. Validation needs pooled client probes past the idle threshold, PCAP retransmissions, and NAT timeout/port telemetry—not blaming DNS when the first reused call fails.

### 21.4. Load Validation Must Stay Safe

A fault triggered by NAT port or DB pool exhaustion at 20,000 concurrent requests cannot be fully validated with one cURL. Use passive production peak metrics, bounded approved canary/load tests, and backend capacity budgets. Never send unapproved traffic spikes outside the incident plan.

## 22. Causal Analysis via Controls (Before/After and Cohorts)

### 22.1. What Makes a Conclusion Compelling

Pre-fix `SYN reaches server, SYN-ACK missing at client`; after updating the return route, **the exact client/server** observe SYN-ACK/ACK, TLS/HTTP 200, and matching firewall route logs update consistently. This is far stronger than 5xx dropping randomly after a restart because it proves both **mechanism** and **same-flow control**.

### 22.2. Comparing Cohorts

~~~text
Before:
  Zone A already healthy: 3/3 targets healthy, 0.1% failures
  Zone B affected:        0/3 healthy, 35% failures

Change:
  Fix return route for Zone B subnet only

After:
  Zone A healthy:          3/3, 0.1% failures
  Zone B affected:         3/3, 0.2% failures
  Security negative control: still denied
~~~

Figures are illustrative. If zone B happened to spin up healthy autoscaled backends concurrently, improvements could be confounded; check config history, canaries, and packet evidence to avoid misattribution.

### 22.3. When No Control Cohort Exists

Not every outage leaves an unaffected holdout; global outages hit all sources. Rely on **before/after on the exact source/path** combined with mechanism-level evidence, config versions, and longer monitoring windows. Document causal certainty limits; never invent a "passing control group."

### 22.4. Baselines and SLOs Are Not Arbitrary Numbers

"HTTP 200 on 1 request" does not replace a 99.9% SLO. Anchor thresholds to operational SLOs, error budgets, load, and criticality. Inspect per-cohort p95/p99 and sample sizes; falling average latency can hide a failing zone's tail.

### 22.5. Retries Hide Failures

If clients retry 3 times and report only final status, user-facing success can look 99.9% while attempt-level errors remain 20%, multiplying backend load. Validation tracks original requests, attempts, selected endpoints, and business outcomes; never treat endless retries as remediation.

## 23. Standard 12-Step Post-Remediation Validation Workflow

1. **Lock hypotheses and acceptance criteria:** record failing source, URL/protocol, expected response, stop conditions, and related paths pre-change.
2. **Confirm apply/config revision:** change ID, owner, UTC timestamp, exact route/policy/NAT/LB/DNS object.
3. **Inspect effective topology:** source NIC/subnet, destination/selected IP, forward route, next hop, return route, security policies, and NAT state.
4. **Run positive tests from exact source:** right process/Pod/VM, identity, resolver, mesh/proxy, socket reuse, and IP family.
5. **Verify transport and L7:** TCP/UDP semantics, TLS SNI/cert/ALPN/mTLS, real HTTP/gRPC/DB request and body/result.
6. **Check middlebox/backend legs:** LB target selection, proxy→backend, backend→DB/partner, health/readiness, and request IDs.
7. **Inspect packet/flow logs when inconclusive:** SYN/SYN-ACK/RST, translated tuples, firewall verdicts, return path, capture coverage.
8. **Check unaffected controls:** previously healthy subnets/zones/replicas/routes remain healthy; no shared NAT/firewall regression.
9. **Check security negative controls:** denied sources/ports/families stay denied; no unintended inbound or egress exposure.
10. **Verify time/load triggers:** past TTL/idle/drain, peak-like intervals, long-lived HTTP/2/gRPC, retries, and latency.
11. **Compare against baseline:** real error rate, p95/p99, packet drops, connection pool/NAT metrics, and per-cohort business success.
12. **Document verdict, rollback, and monitoring:** PASS/PARTIAL/FAIL, evidence links, gaps, owner, and explicit rollback/stop criteria.

### 23.1. Decision Flowchart

~~~mermaid
flowchart TD
  A["Change applied in right scope?"] -->|No| B["Stop, check config revision/association"]
  A -->|Yes| C["Test from actual affected source"]
  C -->|Fail| D["Check DNS/route/TCP/TLS/L7 by phase"]
  C -->|Pass| E["Related legs/return path pass?"]
  E -->|No| F["Trace LB/NAT/NVA/backend; do not close incident"]
  E -->|Yes| G["Negative controls & unaffected flows OK?"]
  G -->|Fail| H["Security regression: stop/roll back"]
  G -->|Pass| I["Time/load/cohort/SLO met?"]
  I -->|Not yet| J["Partial validation + monitoring"]
  I -->|Yes| K["Document evidence and resolution"]
  D --> L["Measure from failing vantage; roll back on stop trigger"]
~~~

There is no "all network fine" button from a single passing probe. If active testing from the exact source lacks permission, document the evidence gap and use validated telemetry; never make extra unapproved edits just to get an easier check to pass.

## 24. Post-Fix Validation Triage Matrix

| Post-Fix Observation | Plausible Conclusion | Next Step |
| --- | --- | --- |
| Bastion GET 200, affected Pod times out | Source paths differ | Test Pod/NIC/identity, routes/NetworkPolicy |
| Pod DNS returns B, Java socket peer stays A | Cache/socket reuse differs | Check Java resolver/pool, connection age/GOAWAY |
| TCP connect passes, TLS cert mismatch | L3/L4 progressed, TLS identity did not | Check SNI/hostname/cert/CA/ALPN |
| TCP SYN reaches DB, SYN-ACK missing | Return path or state issue | Inspect DB route, NAT/NVA firewall, and captures |
| Flow Log ACCEPT yet HTTP 503 | Policy allows at logged scope, L7 fails | Inspect LB upstream/backend/app logs |
| LB frontend 200 /health, business RPC fails | Health does not match business path | Trace dependency/auth/payload route |
| Route fixed, yet unauthorized source hits DB | Security regression | Roll back/least privilege, negative controls |
| One zone passes, another fails | Zone-specific NIC/route/health | Check effective route and backends per zone |
| First request after idle fails | Stale connection/NAT expiry | Check client pool reuse, FIN/RST, idle timer |
| Low load passes, peak fails | Capacity/concurrency/middlebox limit | Inspect NAT ports/conntrack/pools/DB SLO |
| DNS rolled back, yet backend B keeps getting requests | Cached answers/long-lived sockets | Verify draining/channels/selected targets |
| TCP/443 passes, yet gRPC unavailable | App/proxy/mTLS/H2 routing | Check `grpc-status`/trailers/backend method |
| cURL `-k` passes, verified TLS fails | TLS security not fixed | Fix trust/SNI/cert; no bypass |
| Route tool says reachable, real requests time out | Control plane ≠ data plane | Check PCAP/flow logs/return path/source |
| Error rate drops after restart | Correlated recovery, unknown cause | Gather same-source/path mechanism evidence |
| "Zero errors" in five requests | Weak sample | Use passive production metrics, stratify |
| Negative control untested | Unverified security risk | Gather policy/approval evidence, flag PARTIAL |

## 25. Scenario A — Bastion Succeeds While Failing Pod Still Times Out

**Hypothetical context:** After fixing route `0.0.0.0/0` on the management subnet, an engineer SSHs into a bastion and gets HTTP 200 from `api.example.com`. The incident is marked resolved. However, `checkout-7` in Kubernetes zone B still throws `ConnectTimeoutException` on 25% of requests.

**Diagram of two non-equivalent sources:**

~~~text
Bastion:
  source=10.42.50.20, subnet=management zone A
  DNS answer public VIP 203.0.113.80
  route -> NAT-A -> Internet -> API
  curl GET /health -> HTTP 200

Affected Pod checkout-7:
  source PodIP=10.42.10.25, node=zone B
  serviceAccount=checkout-prod, NetworkPolicy=egr-checkout
  DNS answer private endpoint 10.99.20.40
  route -> Transit/NVA-B -> private service
  app GET /api/items -> connect timeout
~~~

**Why the bastion check failed to validate:** Source subnet, DNS destination, effective route, NAT/inspection, and application path all differ. A passing bastion test cannot refute Pod timeouts. Even a debug Pod in the same namespace can differ in labels, serviceAccount, sidecars, or node.

**Measuring from the right source:** Capture app traces for selected IPs, Pod/Node/AZ, container DNS policy, source vNIC/PodIP, CNI/NVA logs, route associations, and NetworkPolicies. Where authorized, run diagnostics inside the Pod namespace or use client instrumentation for safe GETs preserving Host/SNI. Confirm SYN reaches `10.99.20.40`, proxy/NVA verdicts, SYN-ACK from the private service, and return paths. Compare against a healthy zone A Pod with identical URI/auth.

**Narrow fix:** If the zone B subnet lacks a route or source-specific firewall policy, update only that route association/next hop/NetworkPolicy with approval rather than altering global routes based on the bastion. If routed via a proxy, fix the specific Pod→proxy or proxy→private endpoint leg.

**Validation:** `checkout-7` and zone B replicas resolve `10.99.20.40`, pass TCP/TLS/business GET; zone A stays unaffected; private endpoint keeps rejecting unauthorized sources; error rates and p95 recover with adequate samples. **Close the incident only when the affected cohort recovers**, not the bastion.

## 26. Scenario B — Forward Path Fixed, Return Path Still Wrong

**Hypothetical context:** API VM `10.42.10.25` calls DB `10.99.20.30:5432` via a transit hub and stateful firewall appliance. The source route previously blackholed and was fixed to point to the valid transit attachment. Cloud route analyzer reports reachable, yet app JDBC connects still time out.

~~~text
BEFORE:
  Source route to 10.99.20.30 -> blackhole
  App capture: SYN sent, no response

AFTER SOURCE ROUTE FIX:
  Source route -> transit hub -> firewall F1 -> DB
  DB-side capture: SYN arrives from 10.42.10.25:51834
  DB sends SYN-ACK to 10.42.10.25:51834
  DB return route -> firewall F2 (different stateful device)
  Firewall F2: no matching state, drops SYN-ACK
  Client capture: SYN retransmissions, no SYN-ACK
~~~

**Analysis:** Forward routing was fixed properly, yet **the return path routes through F2 lacking connection state**—classic middlebox asymmetry. Never blame "DB isn't listening" when server captures confirm SYN arrival and SYN-ACK departure. Never open all inbound traffic from the DB "just in case"; restore route symmetry/stateful paths per architecture.

**Minimum evidence:** source/destination 5-tuple, timestamps, **both-side** effective routes, F1/F2 firewall session/verdict logs, NAT source translation (if present), DB listener, and reverse prefixes. Control-plane analyzer pass never guarantees return dataplane delivery.

**Narrow fix:** Update the return route to traverse the right stateful appliance/path or adjust inspection design via the owner, without altering unsolicited inbound rules. Canary one flow/DB instance with rollback ready if other cross-VPC paths could be impacted.

**Validation:** SYN→SYN-ACK→ACK observed on both client and DB, JDBC auth and read-only query pass; return flow sees zero denies, other sources' routes keep working; unauthorized source→DB stays blocked. Measure connect p95, errors, and DB connection pool post-fix.

## 27. Scenario C — Frontend VIP Healthy While Upstream Still Returns 503

**Hypothetical context:** Users report HTTP 503 on `/api/orders`. Operations edits the client→load balancer VIP firewall rule. From an admin laptop, HTTPS GET `/health` to the VIP returns 200 and gets marked fixed. Yet production requests still return 503 because LB→backend target `10.42.20.40:8080` is blocked by a new policy.

~~~text
Client -> VIP leg:
  DNS A=203.0.113.80
  TCP/443 established, TLS hostname verified
  GET /health -> 200 (LB serves local health page)

Real business:
  GET /api/orders -> 503
  LB access log: request-id=req-225
  selected upstream=10.42.20.40:8080
  upstream_connect_timeout=true

Backend leg:
  LB/private proxy source=10.42.1.10
  destination=10.42.20.40:8080
  backend subnet firewall: DENY matching TCP/8080
~~~

**Analysis:** HTTP 200 on `/health` proves only **one local L7 route**. The fault sits on the **LB→backend leg**, so changing frontend SGs or Internet gateways helps nothing. If 503 stems from no healthy targets instead of a matched deny, check backend health/readiness, app listeners, and dependencies instead of blaming firewalls solely from status codes.

**Controlled check:** Match Host/SNI/method/path/identity of the failing request, request IDs linking proxy and backend, target group choices, effective leg-2 routes/NSGs/SGs/NACLs, health check paths, and app logs. A client→VIP reachability analyzer cannot replace backend probing.

**Narrow fix:** Fix backend policy/health check/routing for the authorized LB source without exposing the backend publicly, leaving frontend rules intact.

**Validation:** From the failing user/workload, `GET /api/orders` returns expected business status/body, LB upstream connections pass, backend target health stabilizes, direct Internet→private backend stays denied, other API paths show no regressions, and 5xx/p95 drop within SLO.

## 28. Scenario D — Functionally Passing While Firewall Opened Any/Any

**Hypothetical context:** Payment Pod `10.42.10.25` needs private database `10.42.30.15:5432`. Pre-fix, an SG denied TCP/5432 because the source rule stopped matching. An operator adds `0.0.0.0/0 → TCP/5432` to unblock fast, verifies connection success, and moves to close the incident.

~~~text
Expected policy:
  Source checkout service / approved SG only -> DB TCP/5432 ALLOW
  Source other tenant / Internet -> DB TCP/5432 DENY

After hurried change:
  Source 10.42.10.25 -> DB 5432 CONNECT SUCCESS
  Source 10.99.50.25 (unauthorized) -> DB 5432 ALSO ACCEPTED
  Effective SG rule -> 0.0.0.0/0 TCP/5432 (hypothetical)
~~~

**Analysis:** Business function returned while a security invariant broke. A `0.0.0.0/0` rule alone does not prove Internet public exposure if VPC routing blocks public ingress, yet it opens access far wider than intended across reachable paths. Even without public routing, this **least-privilege violation** must be fixed.

**Evidence:** effective SG/security policy/route diffs, attached resources, real source identities, positive checkout checks, and **authorized negative controls** from an unauthorized subnet/role. Avoid scanning the Internet or probing without permission; pull matched deny/allow verdicts from authorized policy analysis/logs.

**Narrow fix:** Roll back or replace the rule with the exact source SG, service identity, or subnet prefix and TCP/5432 via the security owner without touching unrelated rules. Canary positive and negative checks and monitor security audits.

**Validation:** checkout→DB business queries pass, unauthorized→DB denies, IPv6 was not accidentally opened, flow logs/policies align, and other DB apps show no regression. Resolve only when **function and security both pass**.

## 29. Scenario E — DNS Rolled Back, Yet HTTP/2 Clients Keep Hitting Old Endpoint

**Hypothetical context:** Weighted DNS rollout A→B caused B to return gRPC `UNAVAILABLE`. Operations rolls back DNS to A-only and confirms A via `dig`; a fresh cURL to A succeeds. Yet Java clients keep sending RPCs over established HTTP/2 channels to B for 20 minutes.

~~~text
09:45 Weighted DNS: A 90%, B 10%
09:50 Client grpc-7 creates HTTP/2 connection to B:443
09:55 B starts failing OrderService/Create, grpc-status=UNAVAILABLE
10:00 DNS rollback to A-only
10:05 Recursive resolver returns A
10:05 New cURL connection to A -> HTTPS 200
10:12 Client grpc-7 still reuses existing HTTP/2 transport to B
10:12 RPCs fail on B
10:20 Channel properly drained/replaced -> A, calls recover
~~~

**Analysis:** DNS TTL governs cache answers; it **does not** switch the remote IP of established TCP sockets. A fresh cURL misrepresents live gRPC channels. Check gRPC resolver/load-balancing policies, subchannel states, selected IPs, connection age, and GOAWAY/draining; `UNAVAILABLE` can also stem from B's app logic rather than DNS.

**Evidence:** authoritative/recursive DNS answers aligned in UTC, actual client transport peers, backend A/B request counts, gRPC methods/statuses/trailers, channel reconnect events, retries, and idempotency. For write RPCs, retrying after `UNAVAILABLE` must never silently duplicate transactions.

**Narrow fix:** Drain B at the actual distribution layer, manage connection lifetimes/subchannel refreshes/draining per client contract, and protect in-flight streams. If B is unsafe, run a controlled channel-recycle canary rather than restarting the fleet blindly.

**Validation:** **original clients** stop sending RPCs to B past the accepted drain window, gRPC business methods succeed on A, old sockets close cleanly, attempt-level errors drop with zero duplicate writes, and both DNS and request shares are verified.

## 30. Scenario F — Light Load Passes, Peak Still Exhausts NAT Ports

**Hypothetical context:** A Java API in a private cloud subnet calls a payment provider via managed NAT. The team switches the subnet default route from a broken gateway to a healthy NAT. Post-change cURL to `https://partner.example.com/health` passes. At 16:00 peak, the app hits connect timeouts on 15% of new connections.

~~~text
11:00 UTC (off-peak):
  New TCP/443 connect success from app Pod
  TLS verified, partner GET /health -> 200
  NAT port allocation errors ~0

16:00 UTC (peak):
  App new connection rate >> baseline
  Pool reuse reduced after config change
  NAT port allocation/error counters spike
  Source app TCP connect timeouts increase
  Partner API backend still healthy for accepted connections
~~~

**Analysis:** Routing was fixed, yet a **state/resource capacity bottleneck** remains. One off-peak TCP connect fails to reproduce NAT port pressure. Causes include short-lived connection churn, retry storms, source ephemeral limits, provider rate limits, or per-destination NAT allocation caps—not automatically a NAT bug.

**Evidence:** app new-connection rates, pool/keepalive behavior, NAT port allocation failure/session metrics, public egress IPs, partner remote allowlists, backend 429/503s, client SYN/return captures, and source-zone time buckets. Check retry amplification: one user action can generate multiple TCP attempts.

**Narrow fix:** Fix HTTP connection reuse and retries/backoff, expand/adjust NAT capacity per provider architecture **with approval**, or bound concurrency/bulkheads. Never open all outbound traffic or shift unrelated default routes to mask exhaustion.

**Validation:** during peak-like or observed live peak traffic, connect errors/p95 drop, NAT port allocation errors stay flat, partner SLO holds, source public IPs/allowlists match, off-peak stays healthy, and negative egress controls stay denied.

## 31. Scenario G — IPv4 Works While IPv6 and Large Payloads Still Fail

**Hypothetical context:** After fixing an IPv4 firewall, a dual-stack app still times out intermittently. SRE runs `curl -4` to the HTTPS API, sees HTTP 200, and concludes it's done. Yet clients picking AAAA hit an IPv6 path with broken routing or blocked ICMPv6 Packet Too Big. Small requests pass; large payloads hang after TLS/TCP.

~~~text
FQDN:
  A    192.0.2.20
  AAAA 2001:db8::20

From affected dual-stack VM:
  curl -4 -> TCP/TLS/GET small 200
  curl -6 -> TCP may connect, larger response stalls
  IPv6 route/security/PMTUD incomplete

From IPv4-only bastion:
  curl -> 200, no IPv6 path ever exercised

Packet observations:
  IPv6 requests exhibit retransmits after larger TLS/HTTP records
  ICMPv6 Packet Too Big may be absent/blocked along path
~~~

**Analysis:** Fixing IPv4 does not verify IPv6. TCP connect to an endpoint can pass on small payloads while PLPMTUD/PMTUD issues block larger TLS/HTTP records. Never blame PMTUD solely from "large payload fails": HTTP body framing, proxy buffer limits, app streaming, or backend timeouts can look similar.

**Evidence:** actual selected DNS A/AAAA, OS IPv6 addresses/`::/0` routes, source NIC/zone, IPv6 allow/return rules, MTU and ICMPv6 PTB behavior, two-sided captures, TLS handshakes, and app body sizes. Test small vs. large authorized read-only responses without sending unauthorized data.

**Narrow fix:** Fix IPv6 routes, firewalls, PMTUD, or endpoint config per root cause; if IPv6 is unsupported, roll back AAAA cleanly instead of disabling IPv6 everywhere on a hunch. Validate both IPv4/IPv6, payload sizes, and negative controls.

**Validation:** exact dual-stack source passes small/large requests, TLS verification and HTTP body integrity hold, IPv6 path/ICMPv6 policy supports PMTUD, cohort latency/error rates normalize, and healthy IPv4 shows zero regressions.

## 32. Scenario H — "Fixed" via Restart, Yet Wrong Source and Recurrence After Idle

**Hypothetical context:** A Java client hits `Connection reset` on the first request after 90s idle calling upstream via an L7 proxy and NAT. Operations restarts the app, runs a new cURL, sees HTTP 200, and dashboards turn green temporarily. After 90 seconds, the client pool reuses expired sockets and hits RST again.

~~~text
Proxy/LB idle close configuration:
  60s (assumed in scenario, verify actual config)

Java HTTP client:
  pooled keep-alive connection idle age >90s
  first reuse after idle: Connection reset/EOF
  next new TCP/TLS: HTTP 200

After whole-app restart:
  all old sockets gone, first new requests pass
  after same idle threshold: intermittent reset returns
~~~

**Analysis:** Restarting alters many variables (DNS caches, sockets, JVM state) without proving the root cause was fixed. Inspect actual pooled socket 5-tuples/ages, proxy/client FIN/RSTs, LB idle timeouts/draining, and app response-body closure. When middleboxes drop NAT state silently, you may see TCP retransmits instead of FIN/RST. A single RST could be a deploy or crash; call it stale reuse only with lifecycle evidence.

**Controlled check:** From the exact Java process/replica, run read-only calls continuously and after 30/90/120s idle, logging reused vs. new TCP, remote IP/SNI, and outcomes; compare against a fresh cURL without relying solely on it. Audit client pool idle/maxLifetime/validation, proxy idle policy, and post-idle error rates across bounded samples.

**Narrow fix:** Tune client idle eviction/lifetime/validation with headroom below the shortest path timeout, enforce graceful LB draining, and add retries with idempotency safeguards. Never enable 1-second TCP keepalives globally or cron-restart apps. If the app holds long-lived streams, verify stream semantics separately from HTTP GET.

**Validation:** first-after-idle errors drop in metrics and controlled tests, HTTP/TLS business responses pass past the old threshold, connection churn/NAT ports and backend load stay steady, and affected replicas/regions recover while healthy peers remain unaffected.

## 33. Thirty Self-Check Exercises with Answers

### Exercise 1 — Is a Passing Bastion Check Enough?

Pod `checkout-7` in zone B subnet times out calling a private TCP/443 API. An engineer runs cURL from a zone A bastion and gets 200. Should the incident be closed?

**Answer:** No. The bastion and Pod differ in subnet, zone, SG, NetworkPolicy, DNS, and egress path. Test from the failing source Pod or an explicitly justified equivalent canary with identical destination IP, Host/SNI, port, identity, and app outcome, noting any unmeasured gaps.

### Exercise 2 — Guest Route vs. Cloud Route

`ip route get 198.51.100.40` in a VM returns a valid default gateway, yet the source subnet's cloud route table points to an invalid NAT target. Can the network be declared restored?

**Answer:** No. The guest sees only its virtual subnet gateway; cloud next-hop states can still blackhole packets. Check effective subnet/NIC routes/attachments, NAT telemetry, and real TCP/TLS/HTTP.

### Exercise 3 — Secondary NIC

An app binds `10.42.30.25`, while a technician tests from primary `10.42.10.25` and sees TCP succeed. Are these two flows equivalent?

**Answer:** No. Source IP/interface governs policy routing, SGs/NSGs, subnets/NAT, and return paths. Probe from the exact source NIC or inspect app socket logs/PCAPs and compare `ip route get DEST from SOURCE`.

### Exercise 4 — Return Route

Client sent SYN; server saw SYN and sent SYN-ACK, yet client never received it. Forward route analyzer passes. What must be inspected?

**Answer:** Effective reverse route, NAT mapping, stateful firewall symmetry, stateless return-port ACLs, NVA logs, and two-sided captures. Forward-path pass does not prove end-to-end TCP handshakes.

### Exercise 5 — Ephemeral Return Port

Client source `10.42.10.25:51834` calls server `10.42.30.15:443`. Which destination port does the return SYN-ACK carry?

**Answer:** `51834`, with source port `443`. Stateless return ACLs must allow the exact flow/ephemeral port. Never open all TCP ranges outside security policy; stateful SGs/NSGs have different semantics.

### Exercise 6 — NAT Translation

Client `10.42.10.25:51834` gets SNATed to `203.0.113.80:42019`. Which source does the remote server log see?

**Answer:** It sees `203.0.113.80:42019`. Not finding the private source IP in remote logs does not prove packets dropped; correlate NAT translation mapping/session logs and timestamps.

### Exercise 7 — Flow Log ACCEPT

Cloud flow log shows `ACCEPT` for TCP/443, yet app HTTP calls still return 503. Is that a contradiction?

**Answer:** No. `ACCEPT` at the logging vantage reflects policy/flow metadata, not TCP/TLS/HTTP business success. Check the actual LB/upstream leg, backend health/app logs, and selected targets.

### Exercise 8 — TLS Verify

After a firewall fix, `curl -k` succeeds while cURL with certificate verification reports hostname mismatch. Is the HTTPS incident fixed?

**Answer:** No. TCP works while TLS identity fails. Check SNI, Host, cert SAN/trust/CA, and exact endpoint; never skip verification to force a green result.

### Exercise 9 — HTTP 200 /health

The VIP returns GET `/health` 200, while POST `/api/payments` times out reaching DB. Is that enough to say all APIs recovered?

**Answer:** No. Health routes may terminate on the LB without touching backend→DB. Test safe business paths covering dependencies and identity, correlating request IDs and proxy/backend/DB traces. Payment writes require sandboxes, idempotency, and approval.

### Exercise 10 — gRPC HTTP Status

The gateway returns HTTP/2 status 200 with trailer `grpc-status=14`. Can the business RPC be called successful?

**Answer:** No. gRPC status 14 usually indicates `UNAVAILABLE`; check `grpc-status`/trailers and semantic payloads. HTTP/2 200 is only transport-level framing.

### Exercise 11 — Positive Control vs. Negative Control

An SG change lets the checkout Pod reach DB, yet an unauthorized Pod also gains access. How should validation status be classified?

**Answer:** Functional positive passed, **security validation failed**. Do not close as resolved; roll back/narrow the rule with security approval and re-test both allowed and denied sources.

### Exercise 12 — DNS A/AAAA

After an IPv4 route fix, `curl -4` passes; dual-stack apps occasionally choose AAAA and time out. Conclusion?

**Answer:** Still broken for affected clients. Inspect selected IPv6 addresses, `::/0`, v6 source/firewalls/return paths, TLS, and PMTUD. Never use IPv4 success to certify IPv6.

### Exercise 13 — DNS Rollback and Pooled Sockets

Authoritative DNS serves only A, yet an HTTP/2 client still holds a socket to B. Is DNS necessarily broken?

**Answer:** No. Established TCP connections retain their remote endpoint; inspect client resolvers/subchannels/pool age, draining/GOAWAY, and per-backend request share. TTLs do not migrate live sockets.

### Exercise 14 — Fixing NAT Off-Peak

A cURL at 11:00 passes, yet the prior failure occurred at 16:00 under 5,000 new TCP connections/min. Is acceptance sufficient?

**Answer:** No. Check NAT port allocation metrics, connection churn, app retries, remote allowlists, and peak-like monitoring or approved load tests. Mark partial validation if peak hasn't been observed yet.

### Exercise 15 — Stale Connection After Idle

New TCP requests always pass; a pooled Java HTTP client's first request after 90s idle hits RST. What must validation check?

**Answer:** Client socket age/reuse, peer/proxy/LB idle policies, FIN/RST captures, new vs. old sockets, session state, and bounded retries. A fresh cURL misrepresents pooled clients.

### Exercise 16 — Backend Leg

Client→public VIP TCP/TLS passes, yet the proxy logs `upstream_connect_timeout` to `10.42.20.40:8080`. Where should fixes target?

**Answer:** Diagnose the proxy→backend leg—routing, security, health, listeners, backends—rather than altering frontend IGW/SGs. It could be an unlistening backend or proxy egress policy; collect matched logs/PCAPs before changing anything.

### Exercise 17 — Packet Capture Vantage

Client capture shows SYN with no SYN-ACK; destination capture is missing. Does that prove an intermediate firewall dropped SYN?

**Answer:** No. SYN may have reached the server while SYN-ACK dropped on return, or capture missed it. Collect server/middlebox evidence matching 5-tuple/time plus logging coverage.

### Exercise 18 — Change Applied vs. Data Plane

Cloud dashboard reports route update success, yet the VM still times out. Is "apply success" enough proof?

**Answer:** No. Check effective routes/associations/propagation/next-hop states from the source alongside actual TCP/TLS/app outcomes. Apply is a control-plane event, not an end-to-end outcome.

### Exercise 19 — Traceroute Asterisks

Post-fix, traceroute prints `*` at one hop while verified HTTPS returns 200 on the exact source/endpoint. Is that hop definitely dropping app traffic?

**Answer:** No. Routers/cloud fabrics may suppress ICMP/TTL responses. Traceroute differs from TCP/TLS flows; rely on app/packet/route evidence rather than inferring drops from asterisks.

### Exercise 20 — Non-Equivalent Before/After IPs

Pre-fix, the app picked private endpoint `10.42.20.40` and failed; post-fix, cURL on a jumpbox picks the public VIP and passes. Is that a fair before/after test?

**Answer:** No. Destination IP, source, route, and TLS path all differ. Compare identical or explicitly mapped flows; if DNS policy intentionally switched endpoints, state the change and validate private/public paths separately.

### Exercise 21 — Single Test and Rare Faults

A system previously failed 1% of the time; post-fix, 100 requests run with 0 errors. Can you confidently state failure probability is near zero?

**Answer:** No. Under independent p=1%, the chance of 100 passing requests is ~\(0.99^{100}\approx 36.6\%\). Use passive metrics, larger samples, and cohort stratification; correlated faults require observing the affected cohort directly.

### Exercise 22 — Retries Masking Faults

Post-change, user-facing success reads 99.99% while 20% of backend attempts fail and retries tripled. Is recovery complete?

**Answer:** Unlikely. Retries may be masking dataplane faults and adding overload/duplicate risk. Track attempt-level failures, backend errors, p95, idempotency, and capacity rather than final status alone.

### Exercise 23 — Load Balancer Health Check

An LB marks three backends healthy while the business API returns 503. What does "healthy" prove?

**Answer:** Only that the configured health check passed, not business routes or dependencies. Inspect Host/path/auth/body, selected upstreams, backend logs, and real request outcomes.

### Exercise 24 — Source Security Identity

Testing from a debug Pod in the same subnet/PodIP range but with a different serviceAccount and NetworkPolicy labels than the failing Pod—are they equivalent?

**Answer:** Not by default. Identity/labels drive policy; use app telemetry or authorized debugging inside the exact context, documenting any mismatch. "Same subnet" is not enough.

### Exercise 25 — Unauthorized Negative Security Test

Lacking permission to probe unsolicited inbound access to a private DB, may you scan it yourself to confirm DENY?

**Answer:** No. Use effective policy inspection, approved security test sources, or firewall deny logs, marking `NOT VERIFIED` if coverage is missing; request authorization through policy channels. Never exceed permissions during an incident.

### Exercise 26 — Config Rollback

You revert a Terraform route and see an empty diff, yet cloud NVA state/propagation lags and users keep timing out. Is rollback done?

**Answer:** No. Verify effective routes, NAT/conntrack/target state, affected-source TCP/TLS/HTTP, and negative controls. IaC state does not prove dataplane convergence.

### Exercise 27 — 503 and Absent Backend Log

The proxy logs a request ID while the backend has no matching entry. Does that prove the backend never received the packet?

**Answer:** Not automatically due to log sampling/propagation differences, though upstream connect timeout plus absent backend logs forms a strong hypothesis. Check selected backends, captures, log coverage, and request ID forwarding.

### Exercise 28 — Large Payload Failure

GET `/health` returns 200 while large IPv6 response downloads stall after TLS. What must be inspected?

**Answer:** PMTUD/ICMPv6 PTB/MTU, TCP retransmissions, path asymmetry, TLS record sizing, proxy buffers, and app streaming. Test authorized read-only payloads from the same source and family rather than just pings or small GETs.

### Exercise 29 — DNS Rollback Still Seeing Traffic to B

Authoritative DNS serves A-only, yet 5% of traffic keeps hitting B during the drain window. Did rollback fail?

**Answer:** Not necessarily. Resolver/JVM caches and persistent sockets may still point to B; track new connections alongside backend request counts/connection age. If B causes severe damage, apply target-level mitigation and stop criteria rather than waiting passively.

### Exercise 30 — Criteria for Complete Incident Closure

After a route fix, the source Pod passes TCP/TLS/GET 200, yet negative controls, peak p95, and backend B remain unknown. Can you mark `RESOLVED` unconditionally?

**Answer:** No. Mark `PARTIALLY VERIFIED / MONITORING` per workflow, noting what passed and coverage gaps. Closing requires security negative controls, affected cohorts/return/related legs, SLO over meaningful load windows, backend distribution, and owners for residual risks.

## 34. Post-Remediation Validation Record Template

This template applies to a specific incident/network change. Populate it with **real evidence** across one or more flows; never copy hypothetical lesson numbers into production reports. Across proxies/NAT/LBs, one business request spans multiple TCP connections with distinct sources/destinations; correlate via request IDs/traces and matched tuples.

~~~text
INCIDENT / CHANGE:
Incident ticket, change ID, owner, security approver:
UTC incident start, apply time, config convergence, validation windows:
Business impact/SLO, originally affected users/cohorts/replicas:
Exact symptom before fix, error class/status/timeout and response:
Original hypothesis, evidence supporting and falsifying it:
Exact change: route, DNS, firewall, LB, NAT, TLS, app or policy:
Blast radius: accounts/projects/subscriptions, zones, subnets, services:
Backup/rollback revision, stop conditions, owner of monitoring:
Change approved and executed by whom:

ORIGINAL AFFECTED SOURCE:
Caller process/Pod/VM/host, image/JDK/runtime version:
PID/container/network namespace, source labels/serviceAccount/identity:
Source IPv4/IPv6, NIC/ENI/interface, subnet/VPC/VNet, AZ/region:
Guest OS route/source IP selection, cloud effective route association:
DNS resolver/hosts/browser/Java/Netty cache relevant:
Actual DNS A/AAAA/CNAME result, selected remote IP and family:
Proxy/PAC/mesh/egress gateway, post-NAT public IP if any:
Auth/mTLS/Host/SNI/ALPN and original request method/path:
Is test from exact source or an approximation? What differs?

MULTI-LEG PATH:
Leg 1 user/client -> edge/VIP source:port, dest:port, protocol:
Leg 2 proxy/LB -> backend source:port, dest:port, selected upstream:
Leg 3 app -> DB/partner source/dest, NAT mapping:
Additional VPN/peering/transit/NVA/Service Mesh hops:
Forward route/effective next hops, state/SG/NSG/ACL/NetworkPolicy:
Return route, stateless ephemeral rule, NAT/conntrack symmetry:
Cloud provider analyzer path coverage and unsupported segments:
Health check source/path/port vs actual business request:
Endpoint selection/weights and backend readiness/drain status:

BEFORE (EVIDENCE):
Window UTC, requests, failures, p95/p99 and retry attempts:
Client original error and source/dest identity:
DNS selected IP, source bind, TCP SYN/SYN-ACK/RST evidence:
TLS certificate/hostname/ALPN/mTLS state:
HTTP/gRPC/DB response and request ID:
Flow log rule/verdict and logging resource/coverage:
LB selected upstream/backend log, NAT/firewall counters:
Failed security control or loss of return path:
Known unaffected control cohorts:

AFTER (SAME OR EXPLAINED EQUIVALENT FLOW):
UTC/commit/config revision after apply and convergence:
Actual affected source test result, method/path/identity:
New vs reused connection, DNS selected IP and peer:
TCP handshakes/response, return path and NAT translation:
TLS verification with full security enabled:
HTTP status/body or gRPC grpc-status/business outcome:
Request IDs through proxy/LB/backend/dependency:
Per-source/per-zone/per-endpoint failure counts and sample sizes:
Acquisition/connect/TTFB/total latency, p95/p99:
Flow/NAT/firewall/LB metrics, active backends:
Performance under original incident trigger (peak/idle/TTL/size):
If not testable, residual risk and monitoring owner:

RELATED PATHS & CONTROLS:
Originally healthy source/subnet/zone still passes? Evidence:
Other backend replicas/regions/families/path still pass? Evidence:
Other services sharing route/NAT/firewall still pass? Evidence:
Positive control from allowed source -> destination, result:
Negative control from unauthorized source -> destination, result:
Forbidden ports, IPv6 path, cross-tenant segmentation still denied?
No widened 0.0.0.0/0 or ::/0 beyond intended policy?
Are in-flight long-lived connections/streams drained safely?
Did any regression/stop criterion fire?

VALIDATION DECISION:
Status: PASS / PARTIAL / FAIL / ROLLED BACK / MONITORING
Evidence supporting root cause vs still unknown:
Why remediation changes actual error mechanism:
Test coverage and missing vantage/sample size:
Residual risk, owner, timing and explicit next check condition:
Rollback instructions and rollback validation status:
UTC owner/security signoff, incident close criteria:
~~~

### 34.1. Weak Report to Avoid

"Edited route and SG; gateway ping now works. My laptop cURL `/health` got 200, so the entire network is normal; closing incident."

**Missing:** failing source, actual selected endpoint, TCP/TLS/business path, return route, shared-resource blast radius, negative security controls, peak/idle coverage, request denominators, and request IDs. `ping` and `/health` can pass while business APIs return 503, IPv6 times out, or a backend stays unready.

### 34.2. Evidence-Backed Report: Fixing Return Route for Zone B Pod

"09:00–09:15 UTC, `checkout-7` zone B (PodIP `10.42.10.25`, namespace and serviceAccount matched) called `db.example.com`, selected IPv4 `10.99.20.30:5432`, timing out acquiring JDBC connections. Pre-change source/DB captures confirmed SYN reached DB and DB sent SYN-ACK, yet client never received it; firewall F2 logged reply drops from asymmetric return routing. Change #C-101 updated the return route from DB prefix toward the source through the F1/stateful path. Post-convergence, the same source and destination showed SYN/SYN-ACK/ACK, passing JDBC authentication and read-only SELECT. Over 15 minutes monitoring, failed requests fell from 800/1,000 to 1/1,000 at comparable throughput; zone A stayed unaffected. Negative controls from an unauthorized namespace remained denied, with no widened port rules. Peak-hour traffic matching incident load remains to be observed; current status: FUNCTIONAL PASS, SECURITY PASS, PEAK VALIDATION PENDING."

This paragraph is a **hypothetical example**. The key takeaway is never omitting residual risk: if peak has not occurred yet, never claim "fully resolved for every load" simply because basic network flows passed.

### 34.3. Scoped Report with Limitations: Recovery After Restart

"After restarting the canary, new TLS connections to `api.example.com:443` and GET `/health` pass, yet the app previously failed on pooled sockets after 90s idle. No packet capture was gathered across an idle interval, nor were source Pods across all affected replicas checked. Currently we can only conclude **the canary's new-connection path works**. First-after-idle business calls, pool reuse, NAT/LB FIN/RST logs, and post-change negative controls still require monitoring. Evidence is insufficient to blame DNS or declare the root cause fixed."

A **properly scoped report noting limits** beats a bold speculative claim. Never fabricate missing measurements.

### 34.4. Audit Trail and Security Hygiene

Records should store change IDs, config revisions, request/log IDs, and UTC timestamps—never pasting raw packet captures or full tokens, cookies, passwords, or private keys into unrestricted issues. Flow logs contain sensitive source IPs, hostnames, egress public IPs, and user metadata. Use access-controlled internal links, retention policies, redaction, and least-privilege access.

## 35. Lesson and Incident Sign-Off Checklist

- [ ] Topic: **Re-validating from the failing source and related paths**, matching the **Remediation and Validation** chapter and `NETWORK_TROUBLESHOOTING` module.
- [ ] Recorded original symptom, error message, user impact, affected cohort/source, UTC timestamps, and applied change.
- [ ] Acceptance criteria and rollback/stop conditions defined before testing, not adjusted afterward to fit results.
- [ ] Distinguished `CHANGE APPLIED`, `CONTROL-PLANE CONVERGED`, `FUNCTIONAL PASS`, and `SERVICE RESTORED & SAFE`.
- [ ] Tested from the exact **process/Pod/VM/NIC/source IP/identity/zone** that failed, or explicitly noted any proxy/canary non-equivalence.
- [ ] Did not treat laptops, bastions, or monitoring agents as equivalent to production workloads by default.
- [ ] With multiple NICs, checked actual source bindings, guest routes, and cloud effective subnet/attachment routes.
- [ ] Checked network namespaces, PodIP vs. NodeIP, and NetworkPolicy labels/serviceAccount/sidecars in Kubernetes.
- [ ] Recorded actual selected destination IP/port, DNS resolver/A/AAAA/CNAME, private/public endpoint, and IP family.
- [ ] Did not use admin `dig` as proof of Java/browser/runtime selected IPs where separate caches/sockets exist.
- [ ] Distinguished new connections from pooled/HTTP/2/gRPC channels across DNS/LB updates.
- [ ] Preserved Host/SNI/TLS identity when pinning IPs to test endpoints; never used `-k` to sign off TLS.
- [ ] Confirmed routes/policies **apply to the exact source subnet/NIC**, not merely that an object exists.
- [ ] Checked longest-prefix match, route priority/attachments/next-hop states, and provider-specific enforcement.
- [ ] Checked both forward and **return paths**, symmetric stateful firewalls/NAT mappings, and ephemeral return ports.
- [ ] Did not treat forward analyzer reachability, Flow Log `ACCEPT`, or passing `ping` as proof of complete TCP/TLS/HTTP.
- [ ] For TCP timeouts, verified where SYN went and whether SYN-ACK returned or dropped.
- [ ] For TCP refused/RST, identified listeners/active rejects and RST sources before calling it a silent firewall drop.
- [ ] For TLS failures, checked SNI, cert hostname/trust, ALPN/mTLS, and the exact TLS termination leg.
- [ ] For HTTP/gRPC failures, checked method/path/Host/auth/body or `grpc-status`/trailers and business semantics.
- [ ] For proxies/LBs, separated client→VIP and proxy→backend legs, selected upstreams, health/readiness, and draining.
- [ ] When backends call DB/partners, checked dependency legs with their distinct sources/identities/NAT/return paths.
- [ ] Correlated request/trace IDs and log coverage across hops rather than guessing from one missing log.
- [ ] For cloud flow logs, checked event UTC, aggregation/sampling/ingestion delays, pre/post-NAT tuples, and exact resources.
- [ ] Established **before/after baselines** on identical source/target/protocol/time/load, or documented differences.
- [ ] Counted failed requests and per-cohort sample sizes rather than declaring SLO from one cURL 200.
- [ ] Separated user-facing success from attempt-level errors and retry amplification.
- [ ] Checked unaffected controls: previously healthy subnets/zones/services stay healthy after shared-resource edits.
- [ ] **Negative controls** for forbidden sources/ports/families/tenants remain denied per security policy.
- [ ] Did not open `0.0.0.0/0`, `::/0`, or any-any out of scope to force a positive pass.
- [ ] Did not scan unauthorized targets; negative validation relied on approved tests or policy/log evidence.
- [ ] Ran canaries with matching identity, traffic scope, health checks, and stop/rollback gates before broad rollout.
- [ ] When changes regressed, stopped/rolled back via owner instead of enabling retries to mask faults.
- [ ] **Post-rollback validated** from source/related paths rather than only confirming config diff revert.
- [ ] For post-idle faults, tested first-after-idle on pooled clients and inspected FIN/RST/NAT state.
- [ ] For TTL/rollout faults, waited for/verified resolver caches, selected IPs, old socket draining, and backend share.
- [ ] For peak-load faults, inspected NAT/conntrack/pool capacity and p95/error rates at relevant load or marked partial validation.
- [ ] For dual-stack, validated IPv4 and IPv6 separately, plus large payloads/PMTUD when relevant.
- [ ] Protected PCAPs, flow logs, request headers, credentials, and PII during evidence gathering.
- [ ] Recorded config/apply UTC, control-plane convergence, data-plane packet/outcomes, and business outcomes.
- [ ] Sampled/monitored other blast-radius cohorts rather than only the primary source.
- [ ] Marked missing evidence/canary coverage `NOT VERIFIED` rather than guessing `PASS`.
- [ ] Report includes `PASS/PARTIAL/FAIL/MONITORING/ROLLED BACK` status and owners for residual risks.
- [ ] Final validation proves **function, performance, and least privilege** meet criteria, not just "network reachable."

**Core principle:** **Always re-validate from the exact failing source using the actual remote IP/port, protocol, DNS/proxy/identity, and business request; then verify both the return path and all flows potentially impacted by the change.** Config applied does not equal dataplane passing, TCP connect passing does not equal TLS/HTTP/gRPC success, and positive tests passing do not prove security held. An incident is truly validated only when **the affected source recovers, forward and return paths are checked, related legs and negative controls show zero regressions, and SLOs hold under original trigger conditions**. Where a segment remains unmeasurable, explicitly document limits and owners instead of guessing.
