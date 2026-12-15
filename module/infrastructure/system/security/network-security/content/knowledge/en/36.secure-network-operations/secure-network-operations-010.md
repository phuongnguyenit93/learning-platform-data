# Runbooks for Common Connectivity Issues

## 1. Purpose, Scope, and Usage

In the **Secure Network Operations Governance** chapter of the **SECURITY_NETWORK_SECURITY** module, a runbook is an operational guide enabling on-call engineers to diagnose, isolate, and restore connectivity incidents through a repeatable, evidence-backed, handoff-ready process. This topic applies network models, segmentation, firewalls, VPN, IDS/IPS, DNS protection, Wi-Fi, and cloud networking to live troubleshooting.

A “cannot reach service” report can stem from many points: a laptop failed to obtain an IP; DNS failed to resolve; routing is wrong; a firewall denied traffic; VPN assigned wrong permissions; TLS verification failed; a proxy errored; the backend is down; or missing logs misled responders. Runbooks help distinguish these possibilities before altering configurations.

**Learning objectives:** after this lesson, learners can:

1. Classify symptoms and isolate failures along the client-to-service path.
2. Gather contextual network evidence without leaking secrets or impacting systems.
3. Run diagnostic checks across DNS, TCP, routing, firewalls, VPN, TLS, Wi-Fi, proxies, load balancers, cloud, and Kubernetes.
4. Apply clear criteria for handling locally, escalating to another team, or invoking incident response.
5. Restore safely, verify function, update records, and propose recurrence prevention.

This document uses hypothetical examples and documentation addresses such as **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **example.test**. Substitute real assets **strictly within authorized scope**.

### 1.1. Safety Principles

- Start with **read-only checks**, existing logs, monitoring metrics, and a single bounded connectivity probe. Never run broad scans, generate heavy load, flush caches, bounce links, or edit rules without justification and authorization.
- **Never disable firewalls, IDS/IPS, certificate validation, MFA, segmentation, or logging** just to make traffic pass. When policy edits are needed, follow change/incident workflows with minimal scope, expiration, approval, and rollback.
- Never paste passwords, tokens, cookies, PII, private keys, or sensitive payloads into tickets, shared logs, or screenshots. Perform packet captures only when authorized, with controlled access and retention limits.
- Separate **observed facts**, **root-cause hypotheses**, and **actions taken**. A failed ping does not prove the whole network path is broken, because ICMP may be blocked by policy.
- When multiple services fail simultaneously or indicators of attack appear, transition to organizational incident response; preserve logs and coordinate with SOC instead of making ad-hoc changes.

## 2. Standard Handling Framework: From Intake to Closure

Every runbook below follows the same loop:

~~~mermaid
flowchart TD
    A["Intake: who, where, since when?"] --> B["Assess impact level\nand safety constraints"]
    B --> C["Record expected path\nsource → DNS → route → destination:port"]
    C --> D["Collect logs, metrics, and read-only probes"]
    D --> E{"Hypothesis backed by evidence?"}
    E -->|Not yet| F["Check next layer\nor escalate to owning team"]
    F --> D
    E -->|Yes| G["Select authorized remediation\n+ rollback plan"]
    G --> H["Verify: connectivity, security,\ntelemetry, and adjacent impact"]
    H --> I{"Recovery criteria met?"}
    I -->|No| F
    I -->|Yes| J["Update ticket / timeline\nand prevent recurrence"]
~~~

### 2.1. Minimum Ticket Data

| Field | What to Record |
|---|---|
| **Incident/change ID** | Record ID and priority tier |
| **Timestamps** | Start time and observation time; UTC or explicit timezone |
| **Source** | Asset, user/identity, current IP, subnet/VLAN/VPC/namespace, access location |
| **Destination** | FQDN, resolved IP, protocol, port, URL, or service name |
| **Expected path** | Wi-Fi/LAN → router → VPN/ZTNA → firewall/segment → proxy/LB → workload |
| **Symptoms** | Exact error message, failing step, frequency, reproducibility |
| **Impact** | Affected users/sites/workloads; business or security impact |
| **Recent changes** | DNS, policies, routes, certificates, deployments, agent versions, ISP |
| **Test outcomes** | Command or tool, timestamp, output, related event/request IDs |
| **Owner & escalation** | Responsible team, on-call channel, next update deadline |
| **Recovery** | Approved action, pre/post evidence, rollback, open follow-up items |

**High-priority indicators:** multi-site outages, lost management connectivity to infrastructure, critical security control outages, widespread authentication failures, routing failures across core networks, or signs of malicious traffic/data exposure. Assign severity per internal standards rather than guessing from a single error code.

### 2.2. First-Minutes Triage Questions

- Is the issue affecting **one user**, **one device**, **one VLAN/site**, **one application**, or **multiple zones**?
- Does access via **hostname** fail while **IP** works, or do both fail?
- Did the issue begin **before or after** a policy, route, DNS, certificate, or application change?
- Is there a difference between wired LAN, Wi-Fi, VPN, intra-VPC, Internet, or workload-to-workload traffic?
- Is there evidence the target service is listening on the right port and healthy?
- Is traffic blocked **by security design** or due to a misconfiguration?
- Do we have visibility at both endpoints and intermediate devices?

## 3. Symptom Map: Selecting the Right Runbook

| Initial Symptom | Layer to Inspect First | Runbook |
|---|---|---|
| No valid IP, self-assigned address, missing gateway | Link/Wi-Fi, VLAN, DHCP, NAC | §5 |
| Name fails to resolve or returns wrong IP | Resolver, DNS, split-horizon | §6 |
| No route, unreachable, or single subnet failing | Routing, ACL, NAT, overlay | §7 |
| Timeout reaching exact IP:port | TCP path, firewall, service, packet loss | §8 |
| Connection refused | Target sent RST, listener, proxy | §8 |
| Firewall deny, policy miss, cross-zone access fails | Security policy/segmentation | §9 |
| VPN connects yet cannot reach apps | VPN routes, ZTNA policy, identity | §10 |
| TLS handshake / certificate error | TLS, PKI, mTLS, system clock | §11 |
| HTTP 502/503/504, proxy error | Proxy, WAF, LB, backend | §12 |
| Fails only on Wi-Fi or while roaming | RF, 802.1X, DHCP, AP, NAC | §13 |
| Fails only across cloud VPCs or Kubernetes services | Routes, security groups, NetworkPolicy, endpoints | §14 |
| Intermittent sluggishness; large transfers stall | Loss, MTU, PMTUD, QoS, asymmetric routing | §15 |

### 3.1. Layer-by-Layer Reading Without Guessing

~~~text
From client to service:

Wi-Fi/Ethernet
   ↓
IP address + default gateway + local route
   ↓
DNS FQDN → IP          (when connecting by name)
   ↓
Route + NAT + firewall/segmentation + VPN/overlay
   ↓
TCP or UDP to target service port
   ↓
TLS handshake / identity / certificate
   ↓
HTTP/API/proxy/load balancer/service health
   ↓
Application and backend data
~~~

Each step represents a diagnostic check **applicable on relevant paths**, not a rigid linear sequence. For instance, DNS runs before TCP; proxies may resolve DNS for the client; ICMP policies may differ from TCP; QUIC uses UDP 443 instead of TCP 443.

## 4. Read-Only Diagnostic Toolkit

Run probes from **the actual failing location** and, where permitted, a known-working control location. Testing from an admin workstation in the management network often traverses a completely different path.

### 4.1. Linux

~~~bash
# Interfaces, addresses, link status
ip -br address
ip -s link

# Current routing table and route chosen for target
ip route
ip route get 198.51.100.20

# Resolver: availability depends on distro / DNS service
resolvectl status
resolvectl query api.example.test

# DNS tools where installed
dig api.example.test A
dig api.example.test AAAA

# Probe TCP/TLS/HTTP for requested URL and port
curl -v --connect-timeout 5 --max-time 15 https://api.example.test/health

# Check listening sockets on the TARGET host itself (if authorized)
ss -lntp

# Ping is only one signal and may be blocked by policy
ping -c 4 198.51.100.20

# Observe hop-by-hop path (may miss or differ from application path)
traceroute 198.51.100.20
~~~

You can use `curl --resolve api.example.test:443:198.51.100.20 https://api.example.test/health` to **temporarily** map a hostname to an IP within that curl invocation while keeping the hostname for TLS/SNI and certificate verification. This check is valid only when direct connectivity is an authorized path; if the app must traverse a proxy, service mesh, or gateway, never use this result to judge the live production path. Never pass `curl -k` to excuse certificate failures.

### 4.2. Windows PowerShell

~~~powershell
# IP addresses, DNS servers, gateways
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute

# DNS queries
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA

# Test TCP port and route observed from client
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed

# Classic network diagnostics
ipconfig /all
route print

# Inspect interfaces
Get-NetAdapter
~~~

`Test-NetConnection` with `-Port` tests TCP reachability only—it **does not prove HTTPS, TLS, authentication, or application health**. `PingSucceeded: False` may simply reflect blocked ICMP. Use dedicated HTTP/API tools to validate service behavior.

### 4.3. Network Appliances and Cloud

On routers, firewalls, and switches, use **read-only** GUI or CLI queries: interface state, VLANs, VRFs, routes/FIB, session tables, policy hit counts, NAT translations, deny logs, tunnel status, packet drops, and HA failover events. Exact syntax varies by vendor; never copy guessed commands across platforms.

In the cloud, inspect route tables, security groups/NSGs, network ACLs, flow logs, load balancer target health, and audit events. Seeing “allow” at one cloud layer does not prove every layer allows traffic. Check both outbound and return paths.

### 4.4. Bounded Packet Captures When Needed

When logs, metrics, and probes cannot explain a failure, authorized staff may run a capture bounded by duration, packet count, IP/port filter, and snaplen.

~~~bash
# Lab example on an authorized interface within approved scope.
# Captures max 100 packets, first 96 bytes each; file still contains sensitive metadata.
sudo tcpdump -ni eth0 -c 100 -s 96 \
  'host 198.51.100.20 and tcp port 443'
~~~

Never upload PCAPs to external third-party services or share them publicly. Capturing at one endpoint reflects only that endpoint's vantage point; locating where packets drop requires corroborating intermediate or destination logs. TLS payloads are encrypted; never attempt unauthorized decryption of user traffic.

## 5. Runbook A — Missing IP Address, Gateway, or Access-Layer Link

**Symptoms:** host has no valid IP; OS shows “No Internet”; only one VLAN/SSID fails; host holds self-assigned `169.254.0.0/16` when IPv4 DHCP is expected; missing default gateway.

**Possibilities to separate:** physical/Wi-Fi fault, wrong VLAN, NAC/802.1X failure, exhausted DHCP pool, broken DHCP relay, down gateway, or bad static IP config.

**Diagnostic steps:**

1. Confirm which interface is actually used, its link status, SSID/BSSID, VLAN, and expected network. Multi-NIC or VPN hosts can pick the wrong interface.
2. Compare IP, prefix, gateway, and DNS servers against **IPAM** or baseline specs; check for IP conflicts if symptoms suggest duplicates.
3. For DHCP: trace leases and DHCP Discover/Offer/Request/Ack in authorized logs or captures; check pool exhaustion and DHCP relay reachability.
4. For NAC networks: inspect 802.1X status, certificate validity, assigned VLAN, and RADIUS/NAC rejection reasons.
5. Inspect switch port/AP, interface errors, flapping, quarantine state, or segmentation policies.
6. Compare a peer device on the same VLAN against one on another VLAN to isolate blast radius.

**Directional findings:**

| Observation | Primary Hypothesis |
|---|---|
| Link down, cable/AP offline | Physical layer, AP/switch, interface |
| Link up yet no DHCP Offer | DHCP server/relay, VLAN, ACL on DHCP path |
| Valid lease yet wrong gateway | DHCP scope/options, static override, IPAM mismatch |
| RADIUS reject affecting specific users | 802.1X identity/certificate/posture, NAC policy |
| Valid IP/gateway yet cannot reach external networks | Proceed to routing, DNS, or firewalls in §6–§9 |

**Controlled remediation:** hand off to the switch/AP, DHCP, NAC, or network platform owner; apply changes via change control, avoiding mass lease renewals or site-wide DHCP restarts without impact assessment. **Acceptance:** client obtains exact IP, gateway, and resolver; authorized flows traverse permitted segments; NAC/DHCP logs clear; verified on a control device.

## 6. Runbook B — DNS Failure or Incorrect Name Resolution

**Symptoms:** `Could not resolve host`, `DNS_PROBE_FINISHED_NXDOMAIN`, `SERVFAIL`, resolving to a stale IP, or failing by hostname only.

**Diagnostic steps:**

1. Record exact FQDN, record type (A, AAAA, CNAME, SRV...), resolver used by the OS/app, timestamp, and source network.
2. Query the exact FQDN against the active resolver. Distinguish:
   - **NXDOMAIN:** resolver reports the name does not exist in the current view; could be a typo, wrong zone/view, or negative caching.
   - **SERVFAIL:** query could not complete; inspect forwarders, authoritative zones, DNSSEC validation, upstreams, or service faults.
   - **NOERROR with no expected record:** the name exists but lacks the requested A/AAAA record.
   - **Timeout:** resolver unresponsive or UDP/TCP 53 path blocked.
3. Compare answers from **approved resolvers** at failing and working locations; watch for split-horizon and private DNS. Never point clients to public resolvers to bypass enterprise policy.
4. Check TTLs, authoritative records, recent changes, zone delegations, forwarders, DNS filtering blocks, and local caches.
5. Check IPv4 vs. IPv6: a working A record alongside an unreachable AAAA record can break apps/OSes depending on dual-stack preference.
6. If IP resolution succeeds yet TCP/TLS fails, proceed to §7, §8, or §11.

**Sample case:** `api.example.test` resolves to `198.51.100.20` in Office A and `203.0.113.10` over VPN. Before altering DNS, verify whether the two split-horizon views are intentionally distinct; if one hostname serves different network tiers, both answers may be valid.

**Remediation:** fix zones, delegations, resolvers/forwarders, or DNS policies through the owner and change control; avoid flushing caches everywhere “just in case,” as that masks root causes. **Verification:** accurate queries across every required view, connectivity to the returned IP succeeds, resolver logs stay clean, and TTL/app behavior stabilizes.

## 7. Runbook C — Missing Route or Unreachable Destination

**Symptoms:** `Network is unreachable`, `No route to host`, `Destination unreachable`, single subnet/VPC/site failing, or unexpected hops in traceroutes.

**Diagnostic steps:**

1. Confirm target IP and local route on the source (`ip route get` or Windows route table); identify chosen gateway, VRF, and interface.
2. From **both ends where authorized**, inspect routes toward the peer address; return routes are critical, especially with NAT, peering, VPNs, or tunnels.
3. Inspect router RIB/FIB, route specificity, policy-based routing, BGP/OSPF advertisements, overlapping CIDRs, next-hop health, and route propagation.
4. Check ACLs/firewalls: “host unreachable” can come from an active ICMP reply by an intermediate device, whereas silent drops look like timeouts.
5. Across tunnels, inspect tunnel state, selectors, peer routes, MTU, and route import/export.
6. With NAT, confirm where translation occurs, source/destination mappings, session state, and which IP downstream firewalls actually see.

~~~text
Source 192.0.2.15
    ↓ default gateway/VRF
Router A ── route/ACL/NAT ── Router B
    ↓                           ↓
Source-side logs           Dest-side logs
    └──────── Reconcile return path ────────┘
Destination 198.51.100.20:443
~~~

**Interpretation caution:** a missing hop (`* * *`) in traceroute does not mean that router is down; ICMP TTL-exceeded replies may be rate-limited or blocked. ECMP or asymmetric paths can also send probes differently from application traffic.

**Remediation:** restore missing routes or fix next-hops, propagation, or VRFs under proper authority; CIDR overlaps require architectural resolution rather than ad-hoc routes. **Verification:** bidirectional routing works, target port connects, segmentation holds, and no bypass paths opened.

## 8. Runbook D — TCP Timeout, Connection Refused, or Packet Loss

**Symptoms:** `Connection timed out`, `Connection refused`, slow handshakes, stalled transfers, or a single failing port.

### 8.1. Distinguishing Observations

| Observation | Careful Interpretation | Next Step |
|---|---|---|
| SYN sent with no reply | Drop, packet loss, unreachable target, dead listener, or broken return path | Compare logs/sensors along path, bidirectional routes, policies |
| SYN → RST | Active TCP rejection, usually closed port or firewall reject policy | Identify RST source, check service/listener and firewall |
| SYN → SYN-ACK → ACK | TCP succeeded; fault lies in TLS, proxy, app, or later | Inspect TLS/HTTP and application logs |
| Rising SYN retransmissions | Loss, drops, congestion, policy, or lost replies | Compare interface, firewall, flow, and path metrics |
| TCP connects yet API times out | Transport handshake does not guarantee healthy backend | Move to TLS, proxy, LB, or application |
| UDP only fails | UDP path, state timeouts, ACLs, NAT, or target service | Use UDP-appropriate probes; avoid inferring from TCP |

### 8.2. Procedure

1. Confirm exact **destination IP + port + protocol** and error text. Proxies/LBs may forward to a backend port different from the URL port.
2. Verify whether the client chose IPv4 vs. IPv6, a proxy, or a gateway; test with an app-appropriate client.
3. On the destination host, check listeners (`ss -lntp` or OS equivalent) and service health. A process bound to `127.0.0.1` rejects external network traffic.
4. Check firewalls/ACLs/NAT: allow/deny verdicts, session state, policy IDs, return routes, and conntrack/NAT table exhaustion.
5. Inspect interface counters: drops, errors, retransmissions, RTT; watch behavior over time rather than relying on one packet.
6. Where evidence remains insufficient, capture bounded packets at source and destination to trace where SYN/SYN-ACK/RST stops while safeguarding data.

**Remediation:** missing listeners go to the app owner; wrong rules go through change control; saturation triggers capacity/limit tuning; hardware loss goes to network platform. **Verification:** transport connects, app responds within SLO, logs clear, and no excess privileges opened.

## 9. Runbook E — Firewall, ACL, Segmentation, or IDS/IPS Block

**Symptoms:** firewall deny logs, failures after VLAN changes, blocked east–west flows, IDS/IPS signature resets, or valid flows dying after a policy edit.

**Diagnostic steps:**

1. Capture the contextual **flow tuple**: UTC timestamp, source/destination IP, port, protocol, source/destination zone, user/workload identity, and enforcement device.
2. Pull the matched rule/policy ID from logs or session tables; verify the **live enforced rule** on the real path rather than trusting a repository file alone.
3. Compare against the **approved flow matrix**: is there a valid request, may these segments talk, and is mTLS/ZTNA required?
4. Check pre/post-NAT order, rule precedence, firewall HA, asymmetric routing, stateful inspection, and blocks from IPS, WAF, DLP, or threat feeds.
5. Classify: **intentional policy deny**, **missing rule for valid flow**, **false positive**, **route bypass**, or **incomplete logging**.
6. If intrusion alerts or attack signs appear, engage SOC/Incident Response before changing enforcement.

**Never do:** add `any → any`, disable all IDS/IPS inspection, remove segmentation, wipe broad blocklists, or turn off logging to test. Any rule exception requires target, source, service, expiration, and approver.

**Remediation:** if intentionally denied, report the policy constraint and suggest approved alternatives; if missing a legitimate rule, add least-privilege access via change control; if false positive, tune a narrow scoped exception/signature via security review. **Verification:** permitted flows pass, **negative tests** stay blocked, and event IDs prove enforcement/telemetry.

## 10. Runbook F — VPN, ZTNA, or Remote Access

**Symptoms:** cannot connect VPN, tunnel up yet internal apps unreachable, one user group blocked, split-tunnel discrepancies, or expired auth tokens.

**Diagnostic steps:**

1. Separate **authentication failure**, **tunnel establishment failure**, **tunnel up without assigned routes**, and **routes present yet destination rejects**.
2. Inspect client/gateway logs: auth outcome, MFA, device posture, certificates, session expiry, assigned IP/routes/DNS, and policy verdict; mask all tokens.
3. Verify tunnel interfaces, split-view DNS, route precedence, and permitted subnets post-connect.
4. Confirm **user identity**, device posture, and entitlement groups match the target resource; VPN “connected” never grants blanket internal access.
5. For ZTNA, inspect connectors, app health, identity-based policies, and application auth.
6. For IPsec/site-to-site, inspect IKE/SA state, traffic selectors, rekeying, routes, NAT traversal, and time sync in product logs; never paste secrets into tickets.

**Remediation:** IAM/ZTNA owners fix auth/policies; network platform fixes tunnels/routes; app owners confirm backend health. Never disable MFA or grant broad admin groups as a workaround. **Verification:** authorized test user connects cleanly, unauthorized control user stays blocked, full access logs appear, and sessions stay stable.

## 11. Runbook G — TLS, mTLS, and Certificates

**Symptoms:** `certificate verify failed`, `hostname mismatch`, `unknown ca`, `handshake failure`, `bad certificate`, or TCP succeeds yet HTTPS fails.

### 11.1. Cause Categories

| Symptom | Causes to Verify |
|---|---|
| Certificate expired / not yet valid | Cert validity window or wrong client/server clock |
| Hostname mismatch | Requested hostname absent from certificate SANs |
| Unknown CA / unable to build chain | Client trust store missing CA or server omitting intermediate certs |
| Handshake failure | Incompatible TLS version/cipher suite/SNI/ALPN or policy block |
| mTLS certificate rejected | Client cert wrong identity, expired, untrusted, or fails policy |
| TLS resets behind proxy | TLS inspection issues, backend TLS policy, or proxy/WAF errors |

### 11.2. Procedure

1. Confirm FQDN, service port, SNI hostname, TLS termination point (proxy/LB/backend), and client trust store.
2. Inspect certificate chain, SANs, validity dates, issuer, mTLS rules, and rotation schedule.
3. Check system clocks/NTP; clock drift breaks certificate validation.
4. From an authorized client, run read-only TLS diagnostics. Example:

~~~bash
# Read-only TLS handshake test against authorized hostname and port.
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
~~~

5. When TLS terminates at a load balancer, inspect the listener certificate and the LB-to-backend TLS leg **separately**. Client → LB success never guarantees LB → backend succeeds.
6. Reconcile CA/certificate audit logs, certificate manager state, secret distribution, and app logs.

**Remediation:** issue/renew certs with proper SANs and chains, fix trust bundles or safe TLS policies, restore NTP, or update mTLS configs through owners. Never leave `--insecure`, `-k`, or disabled certificate checks as a fix. **Verification:** trusted TLS handshake succeeds with valid identity/policy, app responds cleanly, and both ingress and backend legs work.

## 12. Runbook H — Proxies, WAF, Load Balancers, and HTTP Errors

**Symptoms:** TCP/TLS succeeds yet returns `HTTP 403`, `407`, `429`, `502`, `503`, `504`; one backend fails or one access path outperforms another.

| HTTP / Symptom | Initial Interpretation | Next Check |
|---|---|---|
| **403 Forbidden** | Rejected by authorization, WAF, or policy | Origin of 403, WAF rule ID, app auth |
| **407 Proxy Authentication Required** | Proxy requires authentication | Proxy credentials/session, config, identity |
| **429 Too Many Requests** | Rate limit / quota triggered | Timestamp, key, route, policy, and load |
| **502 Bad Gateway** | Proxy/LB got invalid/errored upstream response | Backend TCP/TLS, process, gateway logs |
| **503 Service Unavailable** | No healthy backends, maintenance, overload, or app error | Target health, health checks, autoscaling |
| **504 Gateway Timeout** | Proxy/LB timed out waiting on upstream | Backend latency, routes, timeouts, dependencies |
| TCP OK yet 404 | Reached an HTTP listener, yet path/routing/app lacks resource | Host header, path rewrites, virtual hosts |

HTTP status codes often originate at an **intermediate layer**; never assume `503` always means the backend crashed. Identify which hop generated the response via authorized headers, request IDs, and layer logs.

**Diagnostic steps:**

1. Capture URL, method, request ID (if any), Host header, SNI, source network, and timestamp. Redact sensitive query strings and auth headers.
2. Inspect proxy settings, `HTTP_PROXY`/`HTTPS_PROXY` env vars, PAC files, proxy DNS, and upstream connectivity.
3. For WAF: find matched rules, bot/rate limits, source reputation, and sanitized request samples; separate valid security blocks from false positives.
4. For LB: check listeners, target groups, health-check path/port, healthy backend counts, backend TLS errors, connection draining, and recent deploys.
5. Inspect application logs, dependency health, latency, and readiness vs. liveness probes under orchestrators.
6. If only one region/path fails, compare traffic steering and backend pools; never shift all traffic onto an untested region.

**Remediation:** fix health checks, routing, upstream configs, or roll back via owners; keep WAF exceptions narrow and approved. **Verification:** expected HTTP status and payloads return within SLO, no WAF bypasses appear, and 5xx/4xx rates return to baseline.

## 13. Runbook I — Wi-Fi, 802.1X, and Device Access

**Symptoms:** one SSID drops intermittently; device associates to Wi-Fi yet gets no IP; single floor/area affected; 802.1X rejects; roaming between APs drops sessions.

**Diagnostic steps:**

1. Identify SSID, AP/BSSID, radio band, signal strength, link quality, roam timestamps, and client density; note that RF metrics change rapidly.
2. Check association/authentication state, EAP/RADIUS logs, certificates, and NAC VLAN assignments.
3. Check DHCP and DNS post-association; 802.11 association does not guarantee an IP or Internet access.
4. Compare the same user on another device, the same device at another AP, wired Ethernet, or another SSID where policy allows.
5. Check AP uplinks, switch ports, PoE, RF interference, channel utilization, roaming settings, and guest isolation.
6. Correlate controller logs, NAC logs, and client events by timestamp.

**Remediation:** Wi-Fi/NAC teams tune approved AP/RADIUS/DHCP configs; never disable 802.1X or bridge guest SSIDs onto internal VLANs. **Verification:** devices authenticate with right identity, land on the right VLAN, roam smoothly in test scope, and remain blocked from restricted zones.

## 14. Runbook J — Cloud VPC/VNet and Kubernetes

### 14.1. Cloud Networking

**Symptoms:** VM in one subnet cannot reach a service in another subnet/VPC; newly deployed resources lack connectivity; public vs. private endpoints behave differently; site-to-cloud fails.

**Diagnostic steps:**

1. Confirm source/destination resource IDs, private/public IPs, subnets, route tables, and DNS responses observed directly from the workload.
2. Inspect effective routes, transit/peering attachments, return paths, CIDR overlaps, NAT/egress gateways, and inline network appliances.
3. Check **stateful security groups/NSGs** and **stateless network ACLs** using exact provider semantics; evaluate forward/return paths and ephemeral return traffic per platform.
4. Verify private DNS zones, private links/endpoints, firewall inspection routing, and proxy requirements.
5. Inspect flow logs, LB health, and cloud audit logs at the failure timestamp; check for config drift from IaC.
6. Separate provider service disruptions from tenant configuration using provider health dashboards, metrics, and control tests.

**Remediation:** update policies, routes, or endpoints via cloud/network platform teams and approved IaC/changes. Never attach public IPs or open `0.0.0.0/0` security groups as an uncontrolled workaround. **Verification:** bidirectional flows work, permitted traffic traverses mandatory security appliances, flow logs capture events, and negative controls stay denied.

### 14.2. Kubernetes: Service Reachable or NetworkPolicy Deny?

**Symptoms:** Pod cannot call Service, single namespace fails, ingress returns 503, or connections time out after a NetworkPolicy edit.

Read-only diagnostic commands in a test namespace:

~~~bash
kubectl get pods -n application-prod -o wide
kubectl get services -n application-prod
kubectl get endpointslices -n application-prod
kubectl get networkpolicies -n application-prod
kubectl describe service internal-api -n application-prod
kubectl describe pod backend-pod -n application-prod
~~~

Never assume a NetworkPolicy is enforced if the CNI lacks support or cluster config exempts it.

**Diagnostic steps:**

1. Verify Service name/namespace, `port`, `targetPort`, selectors, EndpointSlices, and pod readiness; a Service with no ready endpoints cannot deliver traffic normally.
2. Test cluster-internal DNS resolution directly from the failing workload, not only from a management node.
3. Inspect ingress policies **at the destination** and egress policies **at the source**, plus global/cluster CNI policies; confirm selectors match live pod labels.
4. Check kube-proxy/eBPF datapath, CNI health, overlay/underlay, MTU, and node-to-node connectivity per platform docs.
5. If using a service mesh, check sidecar/ambient policies, mTLS, service identities, and traffic routing; mesh rules frequently cause denials.
6. Check ingress controllers/LBs, backend readiness, recent deployments, and node resource pressure.

**Remediation:** fix selectors, readiness probes, service ports, or policies cleanly with platform and app owners. Never mass-delete NetworkPolicies to troubleshoot. **Verification:** positive probes through the Service pass, negative probes from disallowed namespaces remain blocked, and network metrics/logs remain traceable.

## 15. Runbook K — Jitter, Latency, MTU, or Asymmetric Routing

**Symptoms:** connections establish yet large file downloads hang, sporadic timeouts occur, only UDP/QUIC fails, performance drops behind VPN/overlays, or encapsulated traffic stalls.

**Diagnostic steps:**

1. Establish **baseline**, timing, and pattern: peak hours only, large payloads only, one direction only, or all flows?
2. Compare throughput/RTT/jitter/packet loss from telemetry or bounded probes; separate network latency from backend processing time.
3. Inspect interface errors/drops, queues, congestion, bandwidth saturation, QoS shaping, and session/conntrack/NAT limits.
4. Verify **hop-by-hop MTU**, VPN/GRE/VXLAN/IPsec overhead, Path MTU Discovery (PMTUD), and required ICMP messages. TCP handshakes can succeed cleanly and then hang on large data segments.
5. In dual-stack networks, compare IPv4 vs. IPv6 and bidirectional paths. Inconsistent IPv6 routes or firewalls break subsets of clients.
6. Check ECMP/asymmetric routing: a stateful firewall seeing only one direction drops the reverse flow; confirm via session logs and flow paths.
7. Review recent changes: firmware, routing, BGP convergence, VPN profiles, tunnel MTUs, IPS policies, or CDN/LB updates.

### 15.1. Notes on MTU Testing

- Packet size tests must account for IPv4/IPv6 headers, transport headers, and tunnel overhead.
- Ping flags for payload size and Don't Fragment differ across OSes; pick exact syntax and avoid flooding.
- Blocked ICMP does not automatically prove PMTUD failure; check observed MSS/MTU, counters, and authorized captures.
- Never lower MTU globally before pinpointing the failing layer; global changes mask routing/policy bugs and hurt other workloads.

**Remediation:** fix required PMTUD/ICMP rules, tunnel MTU, or MSS clamping **where architecturally sound and tested**; address congestion/capacity via owners. **Verification:** realistic payload transfers succeed, unrelated flows stay healthy, counters/latency stabilize, and security controls stay enforced.

## 16. When Data Conflicts: Cause-Isolation Table

In complex incidents, tools can appear to contradict one another. Prioritize **evidence from the exact same flow, timestamp, and path**, rather than mixing non-equivalent checks.

| Observation | Avoid Jumping To | Additional Proof Needed |
|---|---|---|
| Ping fails yet HTTPS works | “The network is down” | ICMP may be blocked; probe TCP/TLS/HTTP on target port |
| DNS answers yet HTTPS fails | “DNS is fine so everything is fine” | Routing, TCP, TLS, proxies, application health |
| Firewall logs allow yet client times out | “Firewall isn't involved” | Check return route, NAT, IPS, downstream firewalls, target service |
| Client sees RST | “Application actively rejected” | Firewall/proxy can emit RST; verify which hop sent it |
| VPN shows connected | “Full network access works” | Split routes, ZTNA authz, DNS, segmentation policy |
| TCP connects | “Service is healthy” | TLS, HTTP status, backend dependencies, latency |
| Admin workstation DNS works | “Clients resolve correctly too” | Split DNS, proxy DNS, caches, different network contexts |
| Kubernetes Service exists | “Service has healthy backends” | EndpointSlice, pod readiness, CNI/NetworkPolicy |
| Route table shows valid route | “Every packet reaches target” | Next-hop health, ACLs, MTU, sessions, return path |
| IPS raises alert | “Traffic was blocked” | IDS detects only vs. IPS blocks; check exact action/disposition |

### 16.1. Minimal Control Comparisons

Vary **one variable at a time** whenever possible:

- Same client, same path, same service, comparing hostname vs. resolved IP.
- Same app and config, testing from two zones with distinct policies.
- Same subnet, comparing two hosts with different posture or identity.
- Same FQDN before vs. after a DNS change (respecting TTL windows).
- Same deployment across two backends or regions with request-routing evidence.

Control tests isolate variables without authorizing policy bypasses. Never test via a path that violates segmentation or security policy in production.

## 17. Quick On-Call Decision Tree

~~~mermaid
flowchart TD
    A["Cannot reach service"] --> B{"Client has valid IP, gateway, link?"}
    B -->|No| C["§5 L2 / DHCP / NAC / Wi-Fi"]
    B -->|Yes| D{"Connecting via hostname?"}
    D -->|Yes| E{"DNS right view & valid IP?"}
    E -->|No| F["§6 DNS"]
    E -->|Yes| G{"Valid route to target?"}
    D -->|No| G
    G -->|No| H["§7 Routing / tunnel / NAT"]
    G -->|Yes| I{"TCP/UDP reaches target port?"}
    I -->|No| J["§8-10 Firewall / TCP / VPN / cloud path"]
    I -->|Yes| K{"TLS/mTLS succeeds?"}
    K -->|No| L["§11 TLS / PKI"]
    K -->|Yes| M{"HTTP/API returns valid result?"}
    M -->|No| N["§12-14 Proxy / LB / app / K8s"]
    M -->|Yes| O{"Meets SLO and stable?"}
    O -->|No| P["§15 Loss / MTU / QoS"]
    O -->|Yes| Q["Reconcile security logs,\nclose ticket with evidence"]
~~~

**Checkpoint:** this tree outlines typical TCP/HTTPS triage. For UDP-only, ICMP, proxy-initiated legs, multi-hop mTLS, or other protocols, adapt branches to match the real architecture.

## 18. Roles, Escalation Criteria, and Communication

| Team | Typical Scope | Info to Send When Escalating |
|---|---|---|
| Helpdesk/endpoint | NIC, client DHCP, proxy settings, user/device state | Asset, interface, timestamp, exact error, client outputs |
| Network operations | Switches/routers, VLANs, routing, tunnels, NAT, HA | Source/dest, route path, interface counters, recent changes |
| DNS/PKI/IAM | Resolvers, zones, certificates, trust, authentication | FQDN, resolver, error code, non-secret cert info, auth events |
| Network security | Firewalls, segmentation, ZTNA policies, IPS/WAF | Flow tuple, rule ID, policy purpose, requested business access |
| Cloud/Kubernetes platform | VPC/NSG, CNI, service routing, cluster networking | Resource/namespace, route/policy, endpoints, flow logs |
| Application/SRE | Listeners, backends, health checks, app logs, latency | Request ID, HTTP status, hostname, timeouts, deploy version |
| SOC/Incident response | Attack indicators, exfiltration, log anomalies | Timeline, raw event references, actions already taken |

A strong escalation avoids vague statements like “the network is broken”:

> From workload `web-a` (192.0.2.15, APP zone) to `api.example.test` (198.51.100.20:443), starting 08:45 UTC on test date: DNS returns the right IP, route uses gateway G1, TCP SYN times out. Internal firewall logged deny event ID `fw-2741` under policy `APP-TO-DATA`. No config changes made. Requesting Network Security confirm whether this deny is intentional or a missing policy for an approved flow; app owner provided change request `NET-321`.

For major incidents, communicate **confirmed scope**, **approved actions underway**, **valid impact-reduction workarounds**, and **next update time** per policy. Never announce “root cause found” when you only have a hypothesis.

## 19. Two End-to-End Practice Cases

### 19.1. Case 1 — Internal Website Unreachable Over VPN

**Description:** Staff access `portal.example.test` fine from the office, yet browsers time out over VPN.

**Collected data:**

- VPN connects and receives an IP in the expected tunnel pool.
- VPN resolver returns `198.51.100.20` for `portal.example.test`.
- TCP to `198.51.100.20:443` times out from VPN; works from the office.
- Client routes send traffic into the tunnel rather than direct Internet.
- Firewall between VPN zone and APP zone logs a deny with a specific policy ID.

**Analysis:** evidence shows the VPN zone has routing, yet the enforcement point blocks the flow. Verify whether the deny is intentional or an un-updated policy. Do not touch DNS and do not assume the server is down.

**Action:** application owner confirms access need; policy owner decides authorization; network platform applies an approved narrow change if valid. SOC monitors if required.

**Verification:** authorized users/groups connect while unauthorized control users remain blocked; allow/deny logs match, trusted TLS loads cleanly, and ticket plus rule review date are updated.

### 19.2. Case 2 — Kubernetes API Returns 503 After Deployment

**Description:** Ingress returns 503 following a new deployment, while DNS to ingress and TLS handshakes succeed.

**Collected data:**

- Client → ingress DNS, TCP, and TLS all succeed.
- Ingress controller logs no healthy upstream.
- Service `internal-api` exists, yet EndpointSlice lists zero ready endpoints.
- New pods exist, yet readiness probes fail after a `targetPort` or health-check path edit.

**Analysis:** fault sits in service/port mapping or backend readiness; opening Internet firewall ports will not fix missing healthy upstreams.

**Action:** application owner inspects `targetPort`, labels, readiness probes, and deployment version; platform owner assists if CNI/ingress issues appear. Roll back cleanly under approval if needed.

**Verification:** EndpointSlice shows ready endpoints, ingress routes to valid backends, 503 rate drops, API functions and logs normalize, and NetworkPolicies blocking unauthorized callers remain active.

## 20. Recovery and Ticket Closure Checklist

### 20.1. Before Remediation

- [ ] Incident/change ID, owner, and confirmed scope exist.
- [ ] UTC timestamps, source, destination, port, identity, and exact error symptoms exist.
- [ ] At least one log source is correlated with a specific diagnostic check.
- [ ] Root-cause hypothesis, confidence level, and potential counter-evidence are stated.
- [ ] Proposed action preserves critical protections; exceptions hold approval.
- [ ] Change scope, monitoring plan, and tested rollback are ready.

### 20.2. After Remediation

- [ ] **Permitted** flows work from real user locations or true path equivalents.
- [ ] **Unauthorized** flows remain denied per approved policy.
- [ ] DNS, TLS, identity, routing, and application responses match design.
- [ ] No new errors appeared across adjacent sites, subnets, or backends.
- [ ] Health metrics, latency, error rates, and telemetry returned to acceptable thresholds.
- [ ] Required logs/audits are intact; no unapproved open-ended exceptions remain.
- [ ] Ticket records cause, actions, approvers, pre/post evidence, and prevention items.
- [ ] If root cause remains uncertain, unconfirmed pieces and follow-up investigation plans are noted.

### 20.3. Incident Learning Metrics

Measure consistently with explicit definitions:

- **MTTD:** from incident start until detected by systems/staff (define exact start anchor).
- **MTTA:** from alert/ticket creation until acknowledged by responder.
- **MTTR:** mean time to recover per internal definition; pair with impact and reopen rate.
- **Change failure rate:** share of changes triggering rollbacks or emergency fixes.
- **Repeat incident rate:** share of failures recurring from the same cause within a defined period.
- **Telemetry completeness:** sufficiency of flow, DNS, firewall, VPN, proxy, or app logs for tracing.

Never optimize MTTR by skipping security checks or closing tickets before users actually work. Balance speed, evidence, and risk control.

## 21. Practice Scenarios and Self-Check

### Exercise 1 — Building a Runbook Step from an Error Report

**Prompt:** A client on VLAN-20 times out reaching `billing.example.test` on TCP 443. DNS returns `203.0.113.45`, client IP/gateway are valid, and other apps work. Network flow logs show the source subnet routes via the DATA firewall, which logs a policy drop.

**Task:** write a concise ticket note, pick the next check, identify the escalation team, and define two post-change security verification tests.

**Suggested answer:** gather source/destination tuple and rule ID, check against approved data-flow matrices; escalate to Network Security/policy owner. If least-privilege access is approved and applied, verify billing connects cleanly and an unauthorized flow remains blocked.

### Exercise 2 — HTTPS Fails While Ping Works

**Prompt:** `ping api.example.test` succeeds while `curl` reports `certificate verify failed`. TCP to 443 succeeds. The LB certificate was just rotated.

**Task:** pinpoint the failing layer, inspection order, and recovery method.

**Suggested answer:** focus on TLS/PKI—check SANs, chain, SNI, issuer, validity dates, trust store, and system clocks. Restore the valid certificate/chain via the owner; **never** ship `curl -k` as a fix.

### Exercise 3 — Failure Occurs Only on Large Payloads

**Prompt:** An app over VPN fetches small JSON payloads fine yet stalls on large files. Firewall shows no denies and TCP handshakes work.

**Task:** list three hypotheses and what evidence to look for.

**Suggested answer:** (1) PMTUD/MTU across encapsulation, (2) packet loss or congestion causing retransmissions, (3) app or proxy timeouts/size limits. Inspect MTU/MSS, TCP retransmissions, interface counters, proxy/backend timings, and payload sizes; never alter network-wide settings blindly from symptoms alone.

### Review Questions

**Q1.** A firewall logs `allow`, yet TCP times out. Is the firewall completely ruled out?

**Answer:** No. Check session/inspection behavior, NAT, return routing, downstream firewalls, target listeners, and backend responsiveness.

**Q2.** Does a DNS `NXDOMAIN` response always mean the domain was deleted from the Internet?

**Answer:** No. It may reflect wrong zone, split-horizon views, stale negative caches, or resolver policy. Check authoritative data and the context-appropriate resolver.

**Q3.** VPN shows connected, so why are internal apps still unreachable?

**Answer:** Because routing, DNS, ZTNA policies, user authorization, segmentation firewalls, and service health must also align. Tunnel up covers only one leg.

**Q4.** After opening an allow rule, why must blocked connections also be tested?

**Answer:** To prove the edit did not widen access or break segmentation; a working allowed flow never proves the policy is secure.

**Q5.** During an incident with suspected intrusion, should you reset firewalls or clear logs for fast recovery?

**Answer:** No. Coordinate Incident Response, preserve evidence, assess impact, and apply approved containment/recovery controls.

---

## 22. Reusable Runbook Template for an Incident Class

Copy and populate this template in your operations knowledge base. All fields are **placeholders** to standardize with owners before deployment.

~~~markdown
# RB-NET-XXX: <Symptom Name>

Owner: <Responsible Team>
Approver / escalation: <Team and Channel>
Scope: <Site, zone, service, cloud account, cluster>
Prerequisites: <Privileges, accounts, tools, log sources>
Safety: <Permitted read-only checks / actions requiring approval>
Severity rules: <Indicators requiring emergency incident bridge>

## Trigger
- Symptom:
- Expected:
- Observed:
- First seen (UTC):

## Context
- Source identity / IP / VLAN:
- Destination FQDN / IP / port / protocol:
- Expected path / trust boundaries:
- Change and deployment history:

## Diagnostics (read-only)
1. <Check>
   - Evidence:
   - Pass/Fail condition:
2. <Check>
   - Evidence:
   - Pass/Fail condition:

## Decision
- If <condition> -> <runbook or owner>
- If <security alert> -> <incident response>
- If <evidence insufficient> -> <bounded next test>

## Approved remediation
- Change/incident ID:
- Proposed fix and blast radius:
- Approver:
- Rollback:
- Verification checks:

## Closure
- Positive test and negative test:
- Logs/metrics restored:
- Evidence links:
- Root cause or unresolved hypothesis:
- Follow-up action and owner:
~~~

**Closing principle:** troubleshooting connectivity in a secure network means verifying **path, access privileges, policy enforcement points, service health, and monitoring evidence**. A strong runbook restores legitimate connectivity while preserving segmentation, authentication, access control, and incident traceability.
