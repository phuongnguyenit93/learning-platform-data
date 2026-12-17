# Verifying a Scoped Policy Change Instead of Disabling an Entire Protection Layer

A service cannot connect to its backend over TCP/8443. An engineer sees timeouts and suggests "disabling the firewall for a few minutes to see if the error goes away." Disabling the entire firewall may restore traffic, yet that outcome **fails to show which rule, direction, security zone, or NAT/connection tracking mechanism caused the failure**; meanwhile, you have stripped away protections across countless unrelated connections. Such a broad change also distorts test conditions, masks other mechanisms, and exposes unauthorized access paths.

The right approach is forming a **falsifiable hypothesis**, collecting evidence across both forward and return paths, scoping any change to exact **source, destination, protocol, port, direction, identity, and time window**, testing on a representative traffic cohort alongside **negative controls** proving unauthorized traffic remains blocked. Only with before/after metrics, device decision logs, and application outcomes do you have grounds to confirm policy as the cause or rule it out.

This lesson belongs to the **Firewall and Policies** chapter of the **NETWORK_TROUBLESHOOTING** module. The guiding method is identifying symptoms and impact scope, then cross-checking DNS, IP/routing, TCP/UDP, TLS, and HTTP/gRPC; using measurements, packet captures, and logs to isolate faults instead of guessing configuration edits.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **disabling the entire firewall**, opening `any/any`, or permitting `0.0.0.0/0` is not a safe minimal test.
2. Turn a connectivity failure into a testable hypothesis with a specific **5-tuple**, forward/return paths, policy zone, and security identity.
3. Distinguish network ACLs/stateless filters, stateful firewalls/conntrack, host firewalls, cloud security groups, NAT, proxies, and WAFs.
4. Determine **which policy applies on which hop**, along with priority, shadowing, explicit/implicit deny, and logging/counters.
5. Collect baseline metrics via `ip route`, `ss`, `tcpdump`, `nft`, `iptables`, PowerShell, firewall flow logs, and app logs without changing config.
6. Design **a narrow change with an owner, time limit, canary, pass/fail criteria, and rollback**.
7. Prove effectiveness with **positive tests** on the exact flow and **negative tests** confirming out-of-scope traffic stays blocked.
8. Assess impacts from IPv4/IPv6, multi-IP DNS, NAT/SNAT/DNAT, pre-existing connections, cloud policy propagation, and TLS/HTTP/gRPC.
9. Document before/after evidence, state conclusions at the proper confidence level, and prepare safe rollback.

Ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation addresses. Private addresses below illustrate a lab only; they are not configs to apply directly to real systems. Test only in authorized environments following organizational change control.

## 2. Why Disabling an Entire Protection Layer Is a Poor Test

Suppose only one client in subnet `10.40.16.0/28` needs to call backend `10.60.20.25:8443/TCP`. Overly broad "tests" like disabling the entire host firewall, disabling a security group, or allowing any-source to any-destination suffer three flaws:

- **Security risk:** exposes admin services, east-west traffic, Internet egress, or unrelated source ranges; violates least privilege.
- **Low diagnostic value:** alters hundreds of rules/inspection stages at once. Even if the error disappears, you still do not know which specific rule, wrong direction, NAT mapping, or inspection module blocked traffic.
- **Hard to roll back and compare:** connection tracking, caches, routes, TLS session reuse, health states, and traffic load shift while permissions are wide open; once the firewall turns back on, the issue may not reproduce under the old conditions.

**Principle:** Change only the smallest piece needed for verification, inside an approved window, backed by rule hit evidence and corresponding traffic behavior. If no safe change is possible, rely on logs/counters/packet captures or lab reproduction—**never substitute an open-everything test**.

### 2.1. Three Separate Questions

| Question | Example | How to Verify |
| --- | --- | --- |
| **Does the network path work?** | Does client send SYN to destination IP? | Routes, two-point captures, TCP handshake. |
| **Does policy permit the specific flow?** | Does firewall deny this source/port/zone? | Policy match, rule ID, log action, hit counters. |
| **Does the app work once permitted?** | Do TLS, HTTP, gRPC respond properly? | SNI/ALPN, certificates, HTTP status, gRPC trailers, and app logs. |

Allowing a flow only lets packets pass the filter; it does not guarantee a listener exists, backend routing works, or TLS certificates are valid.

## 3. Path Model: One Connection Crosses Many Layers

~~~mermaid
flowchart LR
    C["Client / Pod"] --> H["Host firewall / egress policy"]
    H --> N["NAT / router / network firewall"]
    N --> L["LB / WAF / reverse proxy"]
    L --> B["Backend ingress firewall"]
    B --> A["Application TCP/TLS/HTTP"]
    A --> D["DB / downstream"]
~~~

This diagram is illustrative. Real environments may include cloud security groups, subnet ACLs, Kubernetes NetworkPolicy, service mesh authorization, hypervisor firewalls, edge firewalls, and WAFs. **Not every layer is present or ordered identically to the diagram.**

A packet can be blocked at:

- **Client/container egress:** host firewall, network policy, or egress gateway.
- **Network firewall between two zones:** source/dest/port/identity blocks, stateful/NAT checks.
- **Backend ingress:** security group, OS firewall, or endpoint policy.
- **L7 gateway/WAF:** TLS handshake, HTTP method/path/headers, API tokens, bot/rate rules.
- **Application:** closed listener, wrong mTLS, auth 403, missing route, or dependency timeout.

Never blame every `timeout` on the firewall: a lost SYN-ACK, full SYN backlog, bad DNS IP, unlistening service, packet loss, or wrong NAT mapping can look identical.

### 3.1. Forward and Return Traffic

~~~text
Client 10.40.16.4:53142                    Backend 10.60.20.25:8443
          | SYN -----------------------------------> |
          | <-------------------------------- SYN-ACK |
          | ACK -----------------------------------> |
          | TLS ClientHello -----------------------> |
          | <--------------------- TLS ServerHello... |
          | HTTPS request -------------------------> |
          | <------------------------- HTTP response |
~~~

The path to the server and the return path **can use different hops/zones**; stateful firewalls must observe matching state, or asymmetric paths can cause packets to be flagged `INVALID`/out-of-state. When capturing at two points, compare timestamps, 5-tuples, and NATed addresses—never assume "SYN seen on client" means the backend received SYN.

### 3.2. 5-Tuple and Policy Metadata

A TCP flow is commonly identified by:

~~~text
(src IP, src port, dst IP, dst port, transport protocol)
(10.40.16.4, 53142, 10.60.20.25, 8443, TCP)
~~~

Policies may also evaluate **ingress/egress direction, interface/zone, user/workload identity, tags, VPC/VNet, IPv4/IPv6, schedule, and connection state**. Source port `53142` is typically OS-assigned; on **stateful** firewalls, never open all inbound ephemeral ports just to allow replies for outbound TCP.

### 3.3. NAT Changes the 5-Tuple Across Measurement Points

Example of a gateway performing SNAT:

~~~text
Pre-SNAT:
10.40.16.4:53142 -> 10.60.20.25:8443

Post-SNAT:
10.50.0.8:41005 -> 10.60.20.25:8443
~~~

Rules before and after the gateway can see **different source IPs/source ports**. DNAT at load balancers or firewalls similarly changes destinations. Some devices evaluate rules pre-NAT, others post-NAT or across multiple hooks; never guess from field names. Verify the **policy match stage in product documentation and real logs**.

## 4. Distinguish Policy Layers to Avoid Fixing the Wrong Place

| Layer | Characteristics | Example Failure | Strong Evidence |
| --- | --- | --- | --- |
| Linux/Windows host firewall | Rules on host/namespace, usually ingress/egress | Blocks TCP/8443 on backend | Counters, rule match, host packet capture/logs |
| Subnet network ACL | Can be **stateless**, applied to subnet ingress and egress | Blocks return packet to client's ephemeral port | ACL hit/log and captures in both directions |
| Stateful network firewall | Tracks connections/flows, policy zones, conntrack | SYN misses allow; asymmetry causes invalid state | Session table, deny reason, rule ID, both directions |
| Cloud security group | Usually stateful, attached to ENI/instance/service per provider | Client egress or backend ingress lacks allow | Resource attachment, flow logs, matched policy/telemetry |
| Kubernetes NetworkPolicy | Pod/namespace level, implemented by CNI; defaults depend on isolation/allow policies | Pod egress to service blocked | Policy selector, endpoint labels, CNI flow verdict |
| Service mesh/sidecar | Identity, mTLS, L7 authorization/routing | Proxy denies despite TCP reaching pod | Sidecar access logs, response flags, identity |
| WAF/API gateway | HTTP path/method/headers/body, rate/bot rules | Only one API returns 403/429 | Request ID, WAF rule ID, action, HTTP details |
| Proxy/LB | Backend selection, TLS termination, upstream pool | 502/504 from backend connect/timeout | Selected upstream, connect error, retries |

One system can enforce multiple layers simultaneously. If a WAF blocks HTTP POST with 403, opening TCP/443 on the OS firewall will not change the WAF policy. Conversely, a TCP SYN dropped before TLS will never generate an HTTP request for the WAF to inspect. Pick the right layer by **earliest failure stage**.

### 4.1. Stateful vs. Stateless: Return-Path Rules

Stateful filters remember permitted connections by state; matching response packets pass without requiring inbound rules across the entire ephemeral range. Stateless ACLs may require explicit rules for the return direction, restricted by source/destination/port per architecture.

**Do not copy blindly:** Port/direction rules from a stateless cloud ACL are not equivalent to a stateful security group. UDP lacks a TCP handshake yet many firewalls use pseudo-connection timeouts/state; ICMP errors essential for Path MTU Discovery can also be blocked and create subtle failures.

### 4.2. Default Deny, Ordering, and Shadowed Rules

A device may use ordered `first match wins` evaluation, or combine chain priorities, tags, and other policy engines. A new rule inserted after a broad deny may **never be evaluated**; a broad allow placed ahead of a specific deny can shadow the deny.

Example:

~~~text
Rule 10: DENY  src=10.40.0.0/16 dst=10.60.20.25 tcp/8443
Rule 20: ALLOW src=10.40.16.0/28 dst=10.60.20.25 tcp/8443
Default: DENY
~~~

If the firewall evaluates sequentially and stops on first match, rule 20 **has no effect** because rule 10 matched first. On other products, ordering/precedence may work differently. Use the platform's rule trace/decision logs or policy simulation before assuming a "created" rule is "active."

### 4.3. Policy-to-Dataplane Propagation Delay

Cloud rules, distributed firewalls, CNI policies, and LB configs can take time to propagate. An API returning "update succeeded" does not guarantee every dataplane instance has applied the rule. Record commit time, revision/config hash, deployment target, apply status, and test timestamp to prevent before/after skew.

## 5. Gather Information Before Touching Rules

### 5.1. Identify Symptoms and Scope

Ask:

1. Which clients fail? One host, pod, tenant, VPC, zone, subnet, or all?
2. Which hostname, destination IP, and port? Do DNS A/AAAA records have multiple values or change per TTL?
3. Does the failure occur **continuously, intermittently, under load**, after a deploy, or after a policy change?
4. Do connections fail at DNS, TCP SYN, TLS handshake, HTTP/gRPC, or a backend dependency?
5. Did this flow work previously? If so, which rule/policy revision changed around then?
6. Does it fail only over IPv6 or IPv4, one VPN/ISP, one AZ, or one source identity?
7. Are NAT, proxies, service meshes, WAFs, or client-side proxies involved?
8. Do you have authorization to observe and make a narrow change? Who is the rule owner?

A single `curl` test from a laptop does not represent traffic from a cluster pod because source IP, routing, proxies, mTLS, security identities, and DNS can be completely different.

### 5.2. Flow Contract Template to Verify

~~~text
SERVICE: inventory-api, production
REQUEST: GET /health (read-only, authorized)
SOURCE: workload inventory-worker in subnet 10.40.16.0/28
SOURCE_IDENTITY: actual service-account/SG/tag if applicable
DESTINATION: inventory-backend, 10.60.20.25:8443
TRANSPORT: TCP, TLS with SNI inventory.example.com
DIRECTION: client egress -> backend ingress; response permitted by state
EXPECTED: TCP + TLS + HTTP 200 and valid body/schema
ACTUAL: TCP SYN timeout on 30% of attempts
POLICY CANDIDATE: fw-app-prod rule-group revision r17
WINDOW: UTC 09:00–09:15
EVIDENCE: request IDs, 5-tuples, firewall deny log, packet captures
~~~

This is **hypothetical** data. When an FQDN resolves to multiple IPs, a single-IP rule fits only if endpoints are explicitly enumerated and lifecycle-managed. Avoid treating a hostname as the sole source of truth for IPs when the firewall lacks reliable FQDN objects.

### 5.3. Baseline Measurements Needed

| Before Change | Record |
| --- | --- |
| Flow/control | Actual source and destination, 5-tuple, NAT mapping, zone/interface, IPv4/IPv6 |
| Rule/policy | Rule ID, action, priority, hit counter, revision, owner, expiry |
| Network | SYN/SYN-ACK, retransmissions, RST, ICMP errors, bidirectional routes |
| TLS/HTTP | TCP success, TLS verify/SNI/ALPN, HTTP status and latency |
| Firewall verdict | ALLOW/DENY/DROP/REJECT, reason, policy engine, state table |
| Load | Connects/s, failure rate, requests/s, p95/p99, and backend health |
| Negative controls | Out-of-scope sources/ports currently blocked |
| Timeline | Synchronized UTC clock, sample timestamps, version/deploys |

Never capture only the **total denied packets** across an entire firewall and blame a rule; filter by source/destination, port, policy/zone, and time. Cumulative counters must be measured as **deltas** over equivalent windows.

## 6. Read-Only Linux Tools Without Changing Policies

### 6.1. Check DNS, Routes, and Listeners

```bash
date -u +%FT%TZ

# If dig is available; record resolver and TTL from actual output.
dig inventory.example.com A
dig inventory.example.com AAAA

# From the exact network namespace of the source when authorized.
ip -4 route get 10.60.20.25
ip -6 route get 2001:db8::25

# Check TCP listener on authorized backend.
ss -lntp
ss -tan state syn-sent
ss -tan state established
```

`ip route get` in an admin shell does not necessarily reflect the route of a failing pod/container or host. `ss` shows socket state at observation time; if there is no TCP SYN yet, the failure may occur in the app before calling `connect`, or in DNS/proxy.

### 6.2. Read-Only nftables and iptables

On Linux with nftables:

```bash
sudo nft list ruleset
sudo nft -a list ruleset
```

On systems with iptables (legacy/nft compatibility depends on distro):

```bash
sudo iptables -S
sudo iptables -L -n -v
sudo iptables -t nat -L -n -v

# Only when IPv6 uses matching ip6tables.
sudo ip6tables -S
```

These commands are **read-only**. Do not zero counters, flush tables, or alter chains while collecting baseline. `iptables` and `nftables` can be different frontends to the same netfilter ruleset or run side by side; verify which backend, table/hook/priority executes rather than seeing "no rules" in one CLI and concluding the host does not filter.

An incrementing rule hit counter shows the **rule matched packets** per counter definition—not that business requests succeeded. A rule can see many packets from retransmissions rather than distinct requests. Conversely, a flat deny counter does not exclude a rule if traffic missed the hook or logs/counters are sampled.

### 6.3. Host Packet Capture: SYN, ACK, RST

```bash
# In authorized lab/host, substitute the right interface.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.60.20.25 and port 8443'

# Isolate SYN without ACK to track connect attempts.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.60.20.25 and port 8443 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
```

Observe two points (client-side and server-side) when possible:

| Client-Side | Server-Side | Investigation Direction |
| --- | --- | --- |
| SYN never leaves source | No SYN seen | App/host route/egress policy or wrong capture interface |
| SYN leaves source | No SYN seen | Path between points: firewall/NAT/route/ACL |
| SYN reaches server, no SYN-ACK | SYN arrives | Server listener, host firewall, backlog, local route |
| SYN-ACK leaves server, client misses it | Sees SYN/SYN-ACK | Return path, NAT/asymmetric routing/stateful inspection |
| TCP handshake finishes | TCP established | Investigate TLS/HTTP/gRPC instead of just TCP allow |

A capture missing packets **does not suffice** to prove packets do not exist: wrong interface, namespace, capture filter, offload, tool packet drops, or mismatched timestamps can all cause gaps. Record capture vantage and clock sync.

## 7. Windows and Cloud Infrastructure: Locating the Decision Source

### 7.1. Windows Firewall: Inspect Rules Instead of Disabling

PowerShell examples (require appropriate privileges):

```powershell
Get-NetFirewallProfile

Get-NetFirewallRule -Enabled True |
  Select-Object DisplayName, Direction, Action, Profile

# Use the real identified rule name when reading detailed filters.
Get-NetFirewallRule -DisplayName "Inventory Backend TCP 8443" |
  Get-NetFirewallPortFilter

Get-NetFirewallRule -DisplayName "Inventory Backend TCP 8443" |
  Get-NetFirewallAddressFilter

Get-NetTCPConnection -State SynSent
```

`Get-NetFirewallRule` displays rule metadata and linked filters; the rule name above is illustrative only. GPO/MDM policies, firewall profiles (Domain/Private/Public), local vs. centrally managed rules, and IPsec can affect effective policy. Never run `Set-NetFirewallProfile -Enabled False` as a routine test.

### 7.2. Cloud Security Groups, NACLs, and Workload Identity

In the cloud, collect:

- Specific resources (instance, ENI, subnet, security group, route table, NAT gateway);
- Effective ingress/egress policies and attachments;
- Flow logs or policy analyzers/logs;
- Stateful vs. stateless semantics of the inspected layer;
- Recent revision changes/audit trails;
- Identity/tags/source groups if rules reference objects instead of CIDRs.

**There is no universal CLI across all providers.** Before changing anything, confirm the exact cloud/project/account/region and permissions; never run an "allow all `0.0.0.0/0`" edit on a shared security group used by multiple workloads just to isolate a fault.

### 7.3. Kubernetes NetworkPolicy and CNI

When source/destination are pods, policy matching may rely on namespace labels, pod selectors, `ipBlock`, and transport ports. The CNI implementation determines log/flow visibility and detailed behaviors. Service DNS resolving `ClusterIP` while pod egress is blocked does not prove DNS is broken.

Verify selectors match **exact pod labels at that time**; check source namespace policies and destination namespace ingress policies, node-level routing/SNAT, and CNI logs. A NetworkPolicy allowing pod communication does not guarantee cloud security groups outside the cluster permit it.

## 8. Formulating a Falsifiable Hypothesis

Weak hypothesis: **“The firewall is blocking; turning it off will fix it.”**

Testable hypothesis: **“From workload `inventory-worker` in namespace X, TCP SYNs to `10.60.20.25:8443` during the failure window traverse firewall `fw-app-prod` and match DENY rule R142 due to a source-zone mismatch. Adding a narrow exception for the exact source identity and destination TCP/8443 at the right chain/priority will allow SYNs through; TCP/TLS/HTTP will succeed, while the same source to 8444 and unauthorized sources to 8443 will remain blocked.”**

This hypothesis includes:

1. **Subjects:** source workload, destination/port/protocol, and firewall hop.
2. **Expected cause:** specific rule/priority/zone backed by deny logs/hit counters.
3. **Test change:** minimal exception only, leaving other rules untouched.
4. **Success indicators:** ALLOW matches increment for exact tuple, TCP/TLS/HTTP succeed.
5. **Falsification indicators:** denies disappear yet SYN still times out, or independent TLS/HTTP errors emerge.
6. **Negative controls:** out-of-scope traffic stays denied.
7. **Rollback:** ability to revert the rule, restore baseline, and verify.

The narrower the hypothesis, the easier it is to prove. If logs show only "connection timed out" with no rule ID/packet path, there is not enough justification to add an allow; keep observing at the right points.

## 9. Designing a Minimal Policy Change

### 9.1. Describe a Flow Contract, Not Just “Open Port”

A request to "open port 8443" does not specify who connects to whom, through which firewall, or in which direction. Minimum details:

| Attribute | Hypothetical Value | Purpose |
| --- | --- | --- |
| Owner / ticket | `INC-2026-042`, network/security approvers | Accountability and rollback |
| Source | `10.40.16.0/28` or exact workload identity | Only clients requiring access |
| Destination | `10.60.20.25/32` | Do not open the entire destination subnet |
| Transport / destination port | `TCP/8443` | Do not open UDP or all ports |
| Zone/direction | `prod-app-egress → prod-backend-ingress` | Exact enforcement point |
| NAT match stage | Pre/post-NAT source/destination | Rule matches the IP actually observed |
| Precedence | Narrow allow is effective; keep default deny | Neither shadowed nor over-broadened |
| Observability | Rule ID, verdict logs, counters, UTC | Before/after evidence |
| Change window | Approved window, owner, and expiry | No indefinite exceptions |
| Rollback | Revert only the new rule/revision | Unrelated rules unaffected |

If an FQDN returns multiple IPs, know the endpoint set and supported identity/FQDN objects. Never open `0.0.0.0/0` just because DNS changes.

### 9.2. A Change Specification for Review

~~~yaml
change_id: INC-2026-042
policy: fw-app-prod
change_type: narrow_allow
match:
  source_identity: inventory-worker
  source_cidr: 10.40.16.0/28
  destination_cidr: 10.60.20.25/32
  destination_port: 8443
  transport: tcp
  direction: client_egress_to_backend_ingress
  zone: prod-app-to-prod-backend
verification:
  exact_rule_match: required
  negative_controls: required
  keep_default_deny: true
  rollback_and_expiry: required
~~~

This is **scope-describing pseudocode**, not implementation syntax for a specific product. Never run it as a command. If multiple firewalls sit on the path, multiple enforcement points may need review, each tied to the same flow contract and reviewed individually.

### 9.3. Testing Practices to Avoid

~~~text
DO NOT:
  DISABLE entire host firewall or WAF
  FLUSH entire ruleset or reset conntrack
  ALLOW any source -> any destination any port/protocol
  ALLOW 0.0.0.0/0 -> management services

Scoped test:
  ALLOW inventory-worker -> 10.60.20.25 TCP/8443
  right zone, right identity, with logs, owner, and rollback
~~~

Client ephemeral source ports change per connection, so rules must account for stateful return traffic; never open the entire inbound ephemeral range on a stateful firewall because of that. Likewise, an allow on firewall A does not substitute for an ingress rule on backend B.

## 10. Confirm Rule Match Before Committing

### 10.1. Policy Simulation and Priority Order

If the device provides a policy simulator/packet tracer, enter source IP/identity/zone, destination IP/port, transport, direction, state, and NAT perspective. Capture the **matched rule ID and action**, not merely "configuration valid."

A higher-priority broad deny can shadow a narrow allow. Never drag or delete a broad deny that protects other workloads; use an approved exception in the right position and verify effective rule matching.

### 10.2. Effective Policy Differs from Edited Files

A cloud security group might not be attached to the ENI, a CNI selector might miss the pod, Windows Firewall might be using another profile, or a distributed dataplane might not have received the revision. Record target resource, policy revision, apply timestamp, active node, and rule hits. Simulation PASS **does not replace a dataplane test**.

If you make a change while simultaneously restarting the app or shifting a VIP, post-change outcomes cannot isolate the firewall as root cause. Keep out-of-scope variables steady.

## 11. Positive and Negative Controls

### 11.1. Positive Test for the Valid Flow

After applying the narrow rule, source `10.40.16.4` to `10.60.20.25:8443/TCP` must be ALLOWED under the exact rule ID; TCP connect, TLS certificate verification, HTTP/gRPC, and read-only application results are verified individually.

### 11.2. Negative Controls Proving Boundaries Remain Intact

Select **flows confirmed as DENY at baseline** and authorized for testing:

| Flow | Before | After | Evidence |
| --- | --- | --- | --- |
| `10.40.16.4 → 10.60.20.25:8443/TCP` | DENY R142 | ALLOW new rule | Firewall verdict and app outcome |
| `10.40.17.20 → 10.60.20.25:8443/TCP` | DENY | DENY | Deny log matches source |
| `10.40.16.4 → 10.60.20.25:8444/TCP` | DENY | DENY | Port restriction intact |
| `10.40.16.4 → 10.60.20.26:8443/TCP` | DENY | DENY | Destination restriction intact |
| Other previously allowed flow | ALLOW | ALLOW | No regression introduced |

An application HTTP 403 **is not** proof of network deny, because TCP/TLS/HTTP already passed. A lone timeout also cannot identify a specific firewall. Run negative tests only against approved endpoints and rates; never run indiscriminate port scans.

### 11.3. Keep Measurement Conditions Equivalent

Compare before/after using the same client/namespace/identity, destination IP/port, NAT path, Host/SNI, TLS trust/ALPN, read-only HTTP method/path and payload, load, and UTC timing. If DNS returns multiple A/AAAA records, record the actual destination IP for each attempt.

## 12. Controlled TCP/TLS/HTTP Verification

### 12.1. Test a New Connection from the Real Source

~~~bash
date -u +%FT%TZ

curl --resolve inventory.example.com:8443:10.60.20.25 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} peer=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://inventory.example.com:8443/health
printf 'curl_exit=%s\n' "$?"
~~~

`--resolve` keeps the URL hostname so SNI/certificate/HTTP Host match while pinning the direct connection's IP. With a forward proxy, the proxy may resolve independently and take a different path; verify the actual path. Never skip TLS verification with `-k` and claim HTTPS passed. cURL timing milestones must not be summed as independent durations.

### 12.2. Trace Layer by Layer

~~~text
DNS/endpoint selected?
  -> IP route/NAT hits right policy?
  -> TCP SYN / SYN-ACK / ACK succeed?
  -> TLS SNI/certificate trust/ALPN match?
  -> Valid HTTP response or gRPC-status?
  -> Read-only business contract succeeds?
~~~

If pre-change had SYN timeout and post-change has TLS hostname mismatch, you may have proved transport opened while **the application has not yet recovered**. Never open more ports to fix a certificate error. If real endpoints have side-effecting POSTs, use a sandbox/test tenant with idempotency and cleanup, or read existing production logs; never generate unauthorized production transactions.

## 13. Measuring the Difference via Rule Counters and Logs

### 13.1. Counter Deltas Instead of Cumulative Totals

Suppose the firewall records:

~~~text
09:00 UTC, pre-change:
  rule R142 DENY total = 120450 packets
09:10 UTC, same flow/load:
  rule R142 DENY total = 120510 packets
  delta DENY = 60 packets / 10 minutes

09:20 UTC, post-change + test:
  rule R142 DENY total = 120512 packets
  rule CHG-INV-8443 ALLOW total = 84 packets
~~~

These are **hypothetical numbers**; packet counters do not equal HTTP requests. One TCP connection includes SYN/ACK, TLS records, retransmissions, and multiple requests under keep-alive. Some firewalls log only the initial packet, sample, or aggregate by session. Compare **the same rule ID, same policy revision, no counter resets, equal duration, and comparable traffic mix**.

### 13.2. Before/After Comparison Table

| Signal | Before | After | Evidentiary Value |
| --- | --- | --- | --- |
| Client SYN leaves source | Yes | Yes | Client attempted connection |
| Backend receives SYN | No | Yes | Flow delivery to backend changed |
| Rule R142 deny match | Yes, matching tuple | Drops/gone for allowed flow | Supports policy mismatch |
| New allow rule match | Not present | Yes, right source/port/dst | Proves rule applied |
| TCP handshake | Timeout | Succeeds | Transport hop progressed |
| TLS verify/SNI | Never reached TLS | Succeeds or distinct error | Separates TLS from network |
| HTTP/gRPC | No response | Contract result | Verifies application |
| Negative controls | DENIED | Still DENIED | Out-of-scope protections intact |

If the allow counter rises while the backend still sees no SYN, captures may be misplaced, another firewall hop drops it, NAT mapping is wrong, or a later policy still blocks. "Rule matched" does not equal "end-to-end flow succeeded."

### 13.3. Critical Measurement Caveats

- **Pre-established connections:** stateful firewalls may keep passing existing sessions via conntrack, so testing over them misses the `NEW`-flow rule. Test with a **fresh connection** bearing an identifiable 5-tuple and timestamp.
- **Do not bulk-delete conntrack:** doing so can sever every production connection; pick a fresh test flow or let natural state timeouts expire per design.
- **Log/metrics propagation:** cloud dashboards or SIEMs can lag; align UTC clocks and inspect raw verdict logs if authorized.
- **NAT:** tuples in firewall logs may be pre- or post-SNAT/DNAT IPs differing from client captures. Check mapping/hook stage.
- **Dynamic source ports:** ports change across connections; never treat a different source port as a different request type.
- **Load-dependent errors:** measure when traffic reproduces the issue rather than comparing 10 peak minutes with 10 near-idle minutes.

## 14. Disciplined Canary Changes and Rollback

### 14.1. Prerequisites

A change record should include objective, hypothesis, rule ID, network/security/app owners, approvals, blast radius, UTC window, baseline measurement plan, allowed source cohort, negative controls, rollback thresholds, policy revision, and post-change notification.

You may canary by test service account, small source subnet, zone, or single backend IP; depending on the firewall, not all platforms support per-request rule verification. Choose a canary unit so **all packets of a flow** hit a consistent policy, avoiding SYN passing while subsequent packets hit a different rule.

### 14.2. Rollback Criteria

Revert **only the new exception**—never disable or reset the entire firewall—if:

1. A negative control unexpectedly passes.
2. The rule matches sources/destinations/ports outside the flow contract.
3. Unrelated traffic shows rising errors or abnormal p95/p99 latency.
4. Firewall CPU, session table, conntrack, or NAT pressure exceeds thresholds.
5. No evidence of improvement for valid flows appears within the approved test window.
6. Control over expiry/owner is lost or critical monitoring drops out.
7. A security alert requires terminating the exception.

Rollback is not merely deleting the rule and walking away: verify the applied policy revision, confirm negative controls remain DENIED, ensure previously healthy requests suffered no regression, and confirm open connections are handled per policy.

### 14.3. Temporary Rules Must Have a Lifecycle

A narrow allow created for diagnostics may need review to become a formal production policy. If a rule is set to auto-expire, notify the owner ahead of expiry so services do not break unexpectedly. If the test fails to support the hypothesis, roll back and keep investigating—**never leave "just-in-case" allow rules behind**.

## 15. Factors Often Mistaken for Firewall Causes

### 15.1. DNS and Multiple Endpoints

If a hostname has two A records `10.60.20.25` and `10.60.20.26`, clients can connect to a different IP between attempts. A rule for `.25` will not fix `.26`. Do not open unrelated CIDRs; verify actual client DNS results, split DNS, IPv4/IPv6, and service discovery.

### 15.2. Return Path, Asymmetric Routing, and NAT

SYN may reach the backend via a valid allow while SYN-ACK returns on a different path. A second stateful firewall lacking the initial SYN can block the reply as out-of-state. Capture **both sides** and check NAT mappings. Never disable stateful inspection or open all inbound ephemeral ports to paper over broken return routing.

### 15.3. TLS/HTTP/gRPC Is the Next Layer

Once TCP connects, TLS can fail on SAN/chain, SNI, mTLS, TLS version, or ALPN. `openssl s_client` helps inspect the exact TLS peer:

~~~bash
openssl s_client \
  -connect 10.60.20.25:8443 \
  -servername inventory.example.com \
  -verify_hostname inventory.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

An OpenSSL handshake does not send a valid HTTP/2 request. With TLS 1.3, the server-selected ALPN sits inside encrypted `EncryptedExtensions`; unencrypted PCAPs may not show it. HTTP 403 from a WAF after TLS requires the WAF rule ID; gRPC HTTP/2 status 200 still requires reading `grpc-status` trailers. Stop opening ports once logs locate the error at a higher layer.

### 15.4. IPv4 Network Policies Do Not Grant IPv6 Access

IPv6 sources can hit AAAA endpoints or clients using Happy Eyeballs may pick IPv6. An IPv4 rule `10.40.16.0/28` does not cover IPv6. Verify IPv6 policies and run matching tests; never disable IPv6 or open `::/0` to work around one service failure.

### 15.5. UDP and ICMP Differ from TCP

DNS UDP/53 and HTTP/3 QUIC UDP/443 have no TCP SYN/SYN-ACK. A TCP/443 rule does not permit QUIC/UDP/443. Stateful UDP uses device-dependent pseudo-states/timeouts. ICMP/ICMPv6 messages for PMTU Discovery can be vital; blocking all ICMP creates PMTU black holes where small probes pass while large TLS/uploads stall. Never treat a failing ping as proof TCP/8443 is denied, nor a passing ping as proof HTTP works.

## 16. Signals That Weaken a Firewall Hypothesis

| Signal | Why You Should Not Keep Opening Rules | Where to Check |
| --- | --- | --- |
| TCP handshake and TLS completed | L3/L4 path passed during the test | HTTP/gRPC, WAF/app logs |
| HTTP 401/403 with backend request ID | Likely authentication/authorization | Who emitted status and reason |
| Server listener not open on destination | No process accepting connections | `ss -lntp`, service startup |
| Firewall allows and backend sees SYN | That filter hop already passed the flow | Return path and next layers |
| Fails only when DB pool is full | Resource saturation likely | App/DB latency, FDs, pool metrics |
| Fails only on large payloads | Possible PMTU, proxy limit, TCP retransmits | MTU/MSS, packet captures, HTTP framing |
| Fails only after certificate change | TLS identity/trust likely wrong | SNI/SAN, mTLS, chain |
| Only one canary backend fails | Node/config/version likely differs | Target selection and app logs |
| Client DNS returns a different IP | Old-IP rule does not match | Real DNS, TTL/AAAA/split-horizon |

**No deny log** does not refute policy if logging is sampled/disabled or packets missed the hook. **Having a deny log** also does not prove it relates to the incident without matching 5-tuple, UTC time, and rule ID.

## 17. Scenario A — Only One Client Subnet Is Denied TCP/8443

**Hypothetical context:** two app groups call `inventory.example.com:8443`. Client `10.40.16.4` in subnet A times out; client `10.40.32.4` in subnet B succeeds. Backend health and DNS are fine.

**Baseline:**

~~~text
UTC 09:00
Client A SYN 10.40.16.4:53142 -> 10.60.20.25:8443
Firewall fw-app-prod verdict DENY rule R142, zone mismatch
Backend capture: no corresponding SYN seen
Client B to same IP:8443: TCP/TLS/HTTP 200
~~~

**Hypothesis:** R142 wrongly denies workload A's identity/zone. There is no reason to open access for all users or disable the firewall.

**Approved change:** narrow allow for source `10.40.16.0/28`, destination `10.60.20.25/32`, TCP/8443, exact zone and effective priority, with logging/expiry. Check post-SNAT source and policy precedence before committing.

**Verification:** packet A passes via the exact rule ID, backend sees SYN, and TLS plus read-only GET return valid results. Sources outside subnet A, port 8444, and other destinations **remain DENIED** per baseline policy. If connections still fail, locate the next enforcement point instead of widening the rule.

**Rollback:** revert the new rule if any negative control unexpectedly passes or unrelated traffic is impacted; verify effective policy revision.

## 18. Scenario B — Security Group Allows, Return NACL Blocks

**Hypothetical context:** a cloud VM source connects to `backend:5432/TCP`. The backend's ingress security group allows the source, yet a stateless NACL on the client subnet blocks return traffic to the client's ephemeral port range.

**Observations:**

~~~text
Client -> Backend SYN: seen at backend
Backend -> Client SYN-ACK: leaves backend
Client capture: no SYN-ACK received
NACL/flow log: return packet dropped at exact subnet/direction
~~~

**Conclusion:** this is no reason to disable the security group. The return stateless policy or route/NAT needs verification. Inspect the actual NACL, client ephemeral range, and post-NAT tuple before designing a rule.

**Change:** a return-direction stateless exception limited to the required subnet, protocol, and port range per baseline policy, with owner and review. Avoid opening all inbound ports across all subnets by default; stateless return rules must match platform mechanics and approved blast radius.

**Verification:** new matching TCP connections complete, negative controls on unrelated sources/ports remain DENIED, and read-only backend queries succeed. If SYN-ACK still misses the client despite NACL allow, check routes/NAT/other firewall hops.

## 19. Scenario C — One IP Allowed While DNS Rotates Destination

**Hypothetical context:** service `api.example.com` has IPs `10.60.20.25` and `10.60.20.26`. A rule allows `.25`, so half the requests resolving `.26` time out.

**Evidence:** client logs and `curl` record the remote destination per attempt; policy logs `.26` as denied; `.25` completes TLS/HTTP. Health of both endpoints may be independent.

**Remediation:** confirm the backend endpoint set via service discovery/identity, per-hop policies, and IP rotation lifecycle. If both `.25` and `.26` are contracted, allow **only those two destinations** via managed identities/objects—never open `10.60.0.0/16` or `0.0.0.0/0`.

**Verification:** requests to each allowed IP pass TLS/HTTP, all negative controls remain DENIED, and DNS failover/rotation is tested within authorized scope.

## 20. Scenario D — HTTP 403 from WAF, Not TCP Firewall

**Hypothetical context:** an HTTPS client to `shop.example.com:443` completes TLS; `GET /products` returns 200, while `POST /api/orders` returns 403. Someone suggests opening TCP/443 wider because "the firewall is blocking."

**Evidence:**

~~~text
Client DNS/TCP/TLS: PASS, valid certificate
GET /products -> HTTP 200
POST /api/orders -> HTTP 403, request-id R902
WAF log R902 -> BLOCK, policy rule API-PAYLOAD-47
Network firewall -> ALLOW TCP/443
Backend app -> never saw POST R902
~~~

**Analysis:** the blocking layer is **WAF/HTTP policy**; L3/L4 already passed TCP traffic. Opening TCP/443 to more sources will not alter the WAF verdict and only increases exposure.

**Safe verification:** check WAF rule ID, HTTP method/path, trusted identity, and request ID. If a true false positive exists, review an exception strictly for the valid case, scoped by route/rule/identity with TTL and negative controls; never disable WAF site-wide or send attack test payloads to production.

**Verification:** valid requests succeed while policy-intended blocks continue blocking.

## 21. Scenario E — Stateful Firewall and Asymmetric Return Path

**Hypothetical context:** SYN goes from client through F1 to backend, while SYN-ACK returns through F2 (ECMP/asymmetric routing). F2 never saw the initial SYN and treats the reply as out-of-state.

~~~text
Client: sends SYN, retransmits, no SYN-ACK received
Backend: receives SYN, sends SYN-ACK
F1: sees SYN and allows NEW flow
F2: drops SYN-ACK, reason INVALID/out_of_state
~~~

**Analysis:** investigate **routing, NAT, and session state**, not simply adding an inbound rule for all ephemeral ports. Disabling stateful inspection or allowing all return traffic compromises protection.

**Controlled change:** align return routing or state synchronization per approved architecture, checking exact 5-tuples/zones; if a separate stateless ACL exists, track that as its own policy change matching its semantics.

**Verification:** two-sided captures show SYN/SYN-ACK/ACK completing, TLS/HTTP work, and negative controls stay DENIED.

## 22. Scenario F — IPv4 Allowed, IPv6 Omitted

**Hypothetical context:** a service has A and AAAA records. A new rule allows `10.60.20.25:443/TCP`, while a client picks `2001:db8:20::25` over IPv6 and times out.

**Evidence:** client logs show IPv6 destination on failure; IPv6 firewall logs deny matches, while `curl -4` succeeds. Clients with different fallback behavior show varying latency/error rates.

**Remediation:** confirm whether the service truly supports IPv6, configure narrow IPv6 source/destination/identity for the exact port and zone per policy. Never open `::/0` or disable IPv6 protections.

**Verification:** both IPv4 and IPv6 yield expected results from the right source; negative controls per IP family remain intact.

## 23. Scenario G — Small Probes Pass, Large Payloads Hang

**Hypothetical context:** `GET /health` is always 200, while uploads or large TLS responses routinely time out. A firewall is suspected of blocking ICMP/ICMPv6 messages used for Path MTU Discovery.

**Investigation:** inspect MSS/MTU, ICMP Packet Too Big/Fragmentation Needed, retransmissions, packet sizes, and timeouts; concurrently rule out proxy body limits, TCP receive windows, server memory, and app timeouts. "Fails on large files" alone does not prove firewall involvement.

**Approved change:** if evidence proves essential ICMP types/codes are blocked, design rules for **only the required types/codes** within sensible source/destination/zone scopes, with logging/rate limits per architecture. Never open all ICMP from all sources.

**Verification:** PMTU and full-payload transfers succeed, retransmissions drop, and out-of-scope traffic continues obeying policy.

## 24. Scenario H — Pre-Existing Connections Mislead Conclusions About New Rules

**Hypothetical context:** a pre-change HTTP/2 connection is ESTABLISHED and keeps sending requests cleanly. New connections from pod B time out, while dashboards show "traffic is flowing."

**Analysis:** stateful conntrack can continue passing existing connections under old session state; that does not prove the allow rule applies to NEW flows. Pod B may also have a different source CIDR/identity.

**Verification:** open an authorized **new connection** from pod B itself, recording tuple/UTC and matched-rule ID; inspect policy attachment, NAT source, and backend without flushing all conntrack. Distinguish existing connections vs. new connections in reports.

**Verification check:** in-scope new connections succeed; negative controls remain DENIED; no regression on established flows.

## 25. Self-Check Exercises and Answers

### Exercise 1 — Why Not Disable the Whole Firewall?

Only one client cannot reach TCP/8443. Why is "disable firewall for 5 minutes" a weak test?

**Answer:** It opens access for countless unrelated flows, changes many variables at once, and fails to identify which rule/zone/direction blocked traffic. Use rule logs/counters, packet captures, and a narrow exception for that exact flow with rollback.

### Exercise 2 — Defining a Flow

For connection `10.40.16.4:53142 → 10.60.20.25:8443/TCP`, which attributes must be recorded?

**Answer:** Source IP/port, destination IP/port, and protocol; plus direction, interface/zone, NAT mapping, and workload identity if used by policies.

### Exercise 3 — NAT Changes Source IP

Client `10.40.16.4` is SNATed to `10.50.0.8`. Which source IP might a post-NAT firewall match?

**Answer:** Possibly the post-SNAT IP, depending on which hook/stage the device matches at. Check rule semantics, NAT session mappings, and flow logs instead of guessing from client source.

### Exercise 4 — Stateful vs. Stateless

A stateless NACL blocks SYN-ACK to the client's dynamic source port, while a stateful security group already allows the flow. Should you disable the security group to test?

**Answer:** No. Address the return-traffic rule/direction on the stateless NACL and routing/NAT, scoped per platform and negative controls. The stateful group has its own response tracking.

### Exercise 5 — Rule Shadowing

Broad DENY at rule 10, narrow ALLOW at rule 20. In a first-match-wins engine, does rule 20 take effect?

**Answer:** No, if DENY matches first. Check simulation/decision logs and insert reviewed exceptions at the right priority/zone; never delete broad denies carelessly.

### Exercise 6 — Positive Test Passing Is Not Enough

After a change, API `GET /health` from an authorized source returns 200. Have you proven the firewall preserves least privilege?

**Answer:** Not yet. Verify negative controls outside CIDR, destination, port, and IP family remain DENIED by the right policy, with no regression on existing valid flows.

### Exercise 7 — HTTP 403

TCP/TLS succeeded; WAF logs BLOCK rule W55 and the client gets 403. Should TCP/443 be widened?

**Answer:** No. The failure is in WAF/application-layer policy; check request ID, method/path, principal, and rule; add a WAF exception only when a false positive is proven.

### Exercise 8 — Counters Are Not Requests

An allow counter rises by 90 packets. Can you report "90 requests succeeded"?

**Answer:** No. One request can span multiple packets/flows, retransmits, or counters may be sampled. Check counter semantics, 5-tuple, TCP/TLS/HTTP, and application outcomes.

### Exercise 9 — Pre-Existing Connections

An ESTABLISHED HTTP/2 connection keeps working after a rule change while NEW connections time out. What does that prove?

**Answer:** It does not prove the new rule works for NEW flows. Conntrack may preserve old state; test a new connection from the exact source/identity rather than wiping the state table.

### Exercise 10 — Multi-IP DNS

Hostname returns two A records while the rule allows only one IP; half of requests time out. What should you do?

**Answer:** Record actual destination per attempt, verify the service endpoint set and narrow policies for required IPs/identities. Never open `0.0.0.0/0` or huge networks to avoid DNS rotation.

### Exercise 11 — IPv4 and IPv6

A rule allows IPv4 only, while clients select AAAA/IPv6 and fail. Appropriate test?

**Answer:** Analyze IPv6 addresses/routes/firewalls, then test the same protocol/port under an approved IPv6 policy; never open `::/0` or disable IPv6 protections.

### Exercise 12 — TCP Passes, TLS Fails

After an allow, TCP handshake succeeds yet `curl` reports `certificate hostname mismatch`. Need more firewall openings?

**Answer:** No by default. Transport progressed; inspect TLS SNI/SAN/trust on the right endpoint and application. Never use `-k` to hide cert errors and declare success.

### Exercise 13 — Asymmetric Return Path

Backend receives SYN and sends SYN-ACK, client receives nothing; F2 logs out-of-state. Investigation direction?

**Answer:** Return routing, NAT, ECMP/asymmetry, and session state across F1/F2; never open all inbound ephemeral ports or disable stateful inspection.

### Exercise 14 — PMTU and ICMP

Small probes pass, large payloads stall, and capture shows ICMP Packet Too Big denied by firewall. Should all ICMP be opened?

**Answer:** No. Evaluate allowing only essential ICMP types/codes per source/destination/zone, with security review, telemetry, and negative controls.

### Exercise 15 — Negative Control Unexpectedly Passes

The new rule gets the target API working, yet hosts outside the approved subnet can also connect to a previously denied port. Decision?

**Answer:** Halt canary / roll back per approved criteria, inspect rule precedence, identity matching, or NAT, and confirm policy denies out-of-scope traffic.

### Exercise 16 — Exception Expiry

A temporary rule stays in place post-incident with no owner/expiry. Why does this fail acceptance?

**Answer:** Lacks lifecycle/audit and risks leaving unnecessary access open long-term. Review to convert into an owned formal policy with re-verification, or roll the rule back.

### Exercise 17 — QUIC vs. TCP

TCP/443 works, HTTP/3 over QUIC/UDP/443 fails. Will opening TCP/443 further help?

**Answer:** Not by default. QUIC uses UDP; check the UDP/443 path, QUIC endpoint, and separate policy, distinguishing HTTP/2/TCP fallback.

### Exercise 18 — Causal Conclusion

A rule changed at the same time DNS updated and the backend restarted; afterward the app recovered. Can you be certain the rule fixed it?

**Answer:** No. Multiple variables changed simultaneously; you need matched-rule logs, 5-tuples, packet paths, timestamps, and controlled checks to isolate impact—and must document evidence limits.

### Exercise 19 — First Hop Allows, Next Hop Denies

Firewall A logs ALLOW while firewall B logs DENY on the same post-NAT flow. What should be checked first?

**Answer:** Verify B's tuple/NAT stage and specific policy, and design an approved narrow exception for the flow; A allowing does not prove the full path passes.

### Exercise 20 — Canary Passed, Production Fails for Another Source

Test source A works post-change, while another pod still times out. Can you declare the change failed?

**Answer:** Not yet. The other pod may have a different source identity/NAT/zone and destination DNS; inspect that real flow and check whether the change matched its approved scope contract. Never widen permissions unconditionally.

## 26. Change/Investigation Report Template

~~~text
INCIDENT / CHANGE:
Ticket, requester, network/security/app owners:
UTC timestamps, baseline/canary/post-change windows:
Service/hostname, environment, failing client scope:
Symptom and verbatim error, failure rate/load:
Related recent deploy/DNS/route/policy changes:

FLOW CONTRACT:
Verified source IP/CIDR and workload identity:
Source port if needed to trace 5-tuple:
Destination IP/CIDR/port, transport, IPv4/IPv6:
Source/destination zone, interface, ingress/egress:
Pre/post-NAT/SNAT/DNAT IPs and ports:
DNS answers, resolver/client vantage, TTL:
TLS SNI, trust/ALPN, and HTTP/gRPC route/test:

BASELINE EVIDENCE:
Forward and return routes, packet capture vantages:
Client SYN, server SYN/SYN-ACK, retransmissions/RST:
Firewall rule ID/action/deny reason, hit counter:
Stateless ACL vs. stateful conntrack semantics:
Policy revision, attachment, precedence/shadowing:
Application response/error, request ID, p95/p99:
Baseline negative controls and expected outcomes:

CHANGE SPECIFICATION:
Hypothesis and falsification indicators:
Policy/enforcement point to modify:
Exact source/dest/port/identity/zone/protocol:
Rule priority, policy revision, logging/expiry:
Approvals, blast radius, canary cohort:
Success/stop/rollback criteria and owner:

POST-CHANGE:
Verified dataplane apply/version/time:
Matched ALLOW rule ID, counter delta, flow/session ID:
Positive flow: TCP/TLS/HTTP/gRPC + business result:
Negative controls remain DENIED per policy:
Regression tests on other valid flows:
Remaining errors in DNS, routes, TLS, app?
Network/firewall resource/CPU/conntrack changes?
Canary result, rollback if any, post-rollback checks:

CONCLUSION:
Proven cause and supporting evidence:
Hypotheses lacking data and measurement limits:
Permanent fix or mitigation only?
Exception expiry/review and cleanup responsibility:
Monitoring across peak hours / failure reproduction window:
~~~

**Example evidence-backed conclusion:** “From 09:00–09:10 UTC, workload `inventory-worker` (`10.40.16.4`) sent SYN to `10.60.20.25:8443/TCP` and firewall `fw-app-prod` logged deny rule R142; the backend saw no SYN. In the approved canary, exception `CHG-INV-8443` permitting only source `10.40.16.0/28` to that exact backend/port was applied, and its hit counter incremented for the test 5-tuple. Post-change, the backend received SYN, and TCP/TLS handshake plus `GET /health` returned 200. Negative controls from `10.40.17.20`, port 8444, and destination `10.60.20.26` continued to DENY. This supports R142 as the point blocking the tested flow; monitor other workloads under the same contract and track exception review expiry.”

## 27. Acceptance Checklist

- [ ] Identified exact client/source identity, destination IP/port/protocol, direction, zone, and NAT stage.
- [ ] Collected symptom baseline, UTC timestamps, verbatim errors, and corresponding flow/packet/rule logs.
- [ ] Distinguished DNS, route/return path, TCP, TLS, and HTTP/gRPC; never blamed firewalls from timeout alone.
- [ ] Suspected rule/policy has matched rule ID, action, priority, effective attachment, and counters.
- [ ] Distinguished stateful vs. stateless ACLs, avoiding broad inbound ephemeral port openings when unnecessary.
- [ ] Did not disable full host firewalls/WAFs, flush rulesets, or create allow any/any rules.
- [ ] Scoped change strictly by source, destination, protocol, port, zone, identity, duration, and owner.
- [ ] Secured security/application/network approvals, defined blast radius, canary, and explicit rollback.
- [ ] Checked rule shadowing, attachment, NAT perspective, and dataplane policy revision.
- [ ] Ran positive tests from exact vantage recording selected IP/tuple; tested a NEW flow.
- [ ] Confirmed out-of-scope negative controls stay DENIED with rule verdicts and no unauthorized network scanning.
- [ ] Compared rule counters by deltas with proper semantics, never equating packets with requests.
- [ ] Did not wipe conntrack; assessed impact on established sessions/draining.
- [ ] Tested IPv4/IPv6, TCP/UDP/QUIC, or ICMP/PMTU when required by real protocols.
- [ ] Checked TLS SNI/certificate/ALPN and HTTP/gRPC/app outcomes after TCP connect.
- [ ] On failure, rolled back only the new rule and verified effective policy plus unrelated flows.
- [ ] Attached expiry/review and cleanup owner to exceptions so test rules never persist indefinitely.
- [ ] Distinguished "policy passed flow" from "business service restored" in report, noting remaining uncertainties.
- [ ] Monitored across the historically failing window and relevant load/network sources before closing the incident.

**Core principle:** **Never trade away an entire protection layer just to test one connection.** A trustworthy policy test requires a **specific flow contract, rule ID and packet-path evidence, a bounded allow, positive tests, negative controls, rollback, and application-outcome verification**. Separate DNS → IP/routing/NAT → TCP/UDP → TLS → HTTP/gRPC, hold out-of-scope variables steady, and state explicitly what has been proven. That way, firewall changes are verified by data rather than guesswork while unrelated protection boundaries remain intact.
