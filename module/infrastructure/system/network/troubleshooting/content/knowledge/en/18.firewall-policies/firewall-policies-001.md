# Identifying Policy Enforcement Points on Hosts, Routers, and Cloud Platforms

## Learning Objectives

After this lesson, you can:

- Map **policy enforcement points (PEPs)** along a network flow path, from the source host to the destination application and along the return path.
- Distinguish policies **on the host**, **physical or virtual routers/firewalls**, **cloud network layers**, **Kubernetes/CNI**, and **application-layer proxies/service meshes**.
- Identify which **interface, direction, zone/VRF, NAT table, state/connection tracking, subnet, NIC/ENI, workload**, and **L7 route** a packet may be processed at.
- Collect evidence with the exact source/destination IP, protocol, port, timestamp, and pre/post-NAT state, rather than drawing conclusions from a rule name or configuration UI.
- Cross-check routes, listeners, effective policies, counters/logs, and packet captures across multiple points to distinguish **blocked**, **no route**, **no listening service**, and **lost return-path response**.
- Propose narrow policy changes with an owner, verification, and rollback; never disable firewalls wholesale for testing.

This lesson belongs to the **Firewall and Policies** chapter of the **NETWORK_TROUBLESHOOTING** module. The module guides network troubleshooting through a structured workflow: identify symptoms and scope, check DNS, IP, routing, TCP, TLS, and HTTP, and then use measurements, packet analysis, and logs to isolate the root cause. The content here focuses on answering: **at which point along the path does which rule likely decide whether to allow or block the exact failing flow?**

> **Principle:** finding a `deny` rule or not seeing an `allow` rule **is not enough to prove** that the rule dropped the packet. You must confirm whether the packet traversed that **policy enforcement point**, matched the **correct pre/post-NAT context**, and has a matching decision, packet count, or trace at the same timestamp.

## 1. What Is a “Policy Enforcement Point”?

A **policy enforcement point (PEP)** is a component or location in the processing path where traffic is inspected against conditions and can be **permitted, denied, rate-limited, or routed according to policy**. A PEP is not necessarily a dedicated firewall appliance; it can reside:

- In the kernel of the source or destination host.
- At the inbound/outbound interface of a transit router or firewall.
- In a cloud provider's virtual network, attached to a NIC/ENI, subnet, workload, network endpoint, or traffic routed through a centralized firewall.
- In Kubernetes CNI, a service mesh sidecar, ingress/reverse proxy, WAF, or API gateway.
- In the application's identity/authorization layer, which may return HTTP `403`, `429`, or gRPC `PERMISSION_DENIED`.

Different types of decisions operate at different layers. A **Network ACL** typically inspects addresses, protocols, ports, and direction. **TLS/mTLS** checks certificate identity. A **WAF** or gateway may inspect HTTP methods, paths, headers, or tokens. You cannot find the cause of an HTTP 403 triggered by missing permissions just by looking at a TCP firewall rule.

### 1.1. Bidirectional Path Diagram

```text
Client: 10.20.8.17                              Service: 10.40.2.15:8443
        |
        | [A] Host egress firewall / local VPN policy
        v
   Router / VPN gateway
        | [B] Interface ACL, VRF, stateful firewall, NAT
        v
   Cloud VPC/VNet network
        | [C] Subnet ACL / cloud firewall / security rule
        v
   Cloud LB / Ingress
        | [D] LB listener, L4/L7 policy, health, WAF
        v
   VM NIC / Pod CNI
        | [E] SG / NSG / network policy / host ingress
        v
   App listener (TCP 8443)
        | [F] TLS / HTTP / application authorization
        |
        +----------- Return response ---------------+
           (may take a different route, NAT/state, and policy)
```

This diagram is a general model; not every platform has all of A–F. L3/L4 policies may be applied **before or after NAT** depending on the device and hook position. Do not assume a device always sees the original destination IP or the translated IP. More importantly, the **return path** may traverse different points than the forward path due to asymmetric routing, load balancing, or VPN paths.

**A valid policy map must describe the actual running deployment**, rather than merely listing firewall types that might exist.

## 2. Start from the Real Flow, Not from the Rule List

### 2.1. Collect the 5-Tuple and Context

A TCP flow at a measurement point is identified by:

```text
source IP : source port  ->  destination IP : destination port / protocol
10.20.8.17:52144        ->  198.51.100.40:443 / TCP
```

Suppose the service is accessed via `https://api.example.test/health`. To look up rules accurately, you also need:

| Attribute | Example | Why the policy decision depends on it |
| --- | --- | --- |
| Source | Host `client-vpn-07`, `10.20.8.17` | ACL/SG may match by subnet, identity, tag, or post-SNAT address. |
| Actual destination | FQDN `api.example.test` → `198.51.100.40` | DNS/CDN may have multiple IPs, different routes, and destination-based policies. |
| Protocol/port | IPv4, TCP, source port `52144`, dest `443` | TCP/443 differs from UDP/443 (QUIC); return traffic uses dynamic source ports. |
| Timestamp | `2026-12-08T10:42:17+07:00` | Configuration and connection state may change during an incident. |
| Environment | VPN A, VPC `app-vpc`, namespace/pod, subnet | Policies vary by zone, virtual network, interface, or workload. |
| Entry point | Public LB, internal LB, proxy, or direct VM | Traffic to an LB does not mean going directly into a VM. |
| NAT mapping | Pre-NAT and post-NAT, if present | Downstream devices may only see the new IP/port. |
| Symptom | SYN timeout, RST/refused, TLS error, HTTP 403/502 | Indicates the priority layer and measurement points. |
| Control check | Same destination from another subnet, or same source via another endpoint | Helps isolate policies by source, zone, rule, or IP family. |

The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` used in this lesson are documentation ranges, not public endpoints for testing. `.test` names, resource names, and numbers are illustrative. Replace them with addresses you are authorized to test.

### 2.2. Do Not Mix Different Stages

```text
Domain name → Selected IP → route/source → TCP SYN/handshake
                → TLS handshake → HTTP/gRPC request → response
```

- If **DNS does not resolve**, there is no TCP flow to that address yet to evaluate a TCP/443 rule.
- If **SYN is sent with no response**, suspect routing, host/network policy, or the return path, but the blocking point is not yet known.
- If **SYN receives an immediate RST**, there may be no listener or a firewall may `REJECT` with a TCP reset; do not assign the cause solely from an RST.
- If **TLS handshake succeeds and HTTP returns 403**, the network path to the first endpoint worked at that time; inspect WAF/gateway/app authorization. Another upstream hop could still be blocked.
- If **HTTP 502/504 is generated by a gateway**, client → gateway has an HTTP response; inspect the **gateway → upstream** flow using the gateway's source IP/port, not just the client flow.

### 2.3. Identify Where the Policy Is Attached

An effective rule must be verified with three questions:

1. **Where is it attached?** Interface/VLAN/VRF, host interface, process/user, subnet, cloud NIC/ENI, security group, pod label/namespace, LB listener, or HTTP route?
2. **Which direction and packet type does it apply to?** Ingress/egress, TCP/UDP/ICMP, pre/post-NAT IP, new/established connection, destination port or return port?
3. **Did the decision actually happen?** Do effective policy, rule priority/hit count, flow logs, packet capture, state table, and timestamp support it?

If any of the three questions is unclear, mark it **unverified**. Do not use a rule name like `allow-web` to conclude that the rule is in effect for that exact traffic.

## 3. Identifying Enforcement Points on Linux Hosts

On Linux, the source host can filter **OUTPUT/egress** while the destination host filters **INPUT/ingress**. A host acting as a router/gateway can filter **FORWARD**. In nftables/iptables environments, processing also involves hooks, chains, priorities, NAT, network namespaces, and conntrack.

### 3.1. Understanding the Packet Path on a Host

```text
Local application -----> OUTPUT / egress policy -----> NIC
                                                         |
                                                         v
NIC ------> ingress policy / INPUT -----> local socket listener

NIC ------> FORWARD policy (if host acts as router) -----> another NIC
```

This is a simplified diagram, not a complete depiction of netfilter hooks (`prerouting`, `input`, `forward`, `output`, `postrouting`) or conntrack/NAT ordering. With nftables, **chain hook and priority** govern multiple processing steps. An `accept` policy or verdict in one base chain does not mean a packet cannot be **dropped by another base chain or a later stage**. Do not read a single `accept` line and ignore the rest of the path.

### 3.2. Initial Read-Only Commands

Use commands appropriate for the OS and granted permissions:

```bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 198.51.100.40
ip rule show
ss -lntp
```

- `ip route get` shows the **expected** source IP, interface, and next hop for the destination; it does not prove the packet left the interface.
- `ip rule show` is necessary if the host uses policy routing by source/mark/table.
- `ss -lntp` observes **LISTEN sockets on the right host/namespace**; a listening socket does not guarantee the firewall permits traffic.
- For IPv6, record the IPv6 destination and use `ip -6 route get ...`; do not extrapolate from IPv4 measurements to IPv6.
- If the process runs inside a container/pod, check the **exact network namespace and CNI path**; the host's routes/filters may not represent the container's internal network stack.

### 3.3. nftables: Chains, Hooks, Priorities, and Counters

On systems using nftables, read the full ruleset:

```bash
sudo nft -a list ruleset
```

Inspect these elements:

- `table`/`family` (`ip`, `ip6`, `inet`, `bridge`…), to avoid missing IPv6 or bridged traffic.
- `chain` with `type filter`, `hook input/output/forward`, `priority`, and `policy`.
- Match criteria `iifname`, `oifname`, `ip saddr`, `ip daddr`, `tcp dport`, `udp dport`, `ct state`, sets/maps.
- Verdicts `accept`, `drop`, `reject` and jump/goto branches; evaluate the **entire chain path and rule order**.
- `counter packets/bytes` **if the rule has a counter**; a rule without a counter cannot measure hits that way.

Illustrative configuration **for reading only, do not apply**:

```nft
table inet example_filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    ip saddr 10.20.0.0/16 tcp dport 8443 accept
  }
}
```

Interpretation: the `input` chain defaults to drop if no allow rule matches in this chain; connections already tracked as established/related have a pass rule; TCP traffic to port 8443 is permitted **only when the source IP observed by the chain is within `10.20.0.0/16`**. If upstream NAT changes the source to `198.51.100.8`, the rule `ip saddr 10.20.0.0/16` may fail to match.

This is only a logic example. Do not infer that a single rule in nftables is decisive if there are chains on other hooks, policies outside the kernel, or cloud security groups. **Do not execute** example configuration snippets on production.

### 3.4. iptables, firewalld, and ufw

If the system still uses iptables (or an nftables-compatible frontend), you can inspect:

```bash
sudo iptables -S
sudo iptables -L -n -v --line-numbers
sudo iptables -t nat -S
sudo ip6tables -S
```

`iptables -L -v` can provide counters to compare the **delta before/after an authorized test**; a total packet counter since creation does not mean a current flow matched. A system may have both an iptables-nft frontend and other nftables rules; verify the backend. Do not run `-Z` (zero counters), `-F` (flush rules), or `-P ACCEPT` for "quick troubleshooting."

If using firewalld:

```bash
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --zone=public --list-all
```

The name `public` is only an example: get the actual zone from `--get-active-zones`, and check assigned sources/interfaces, rich rules, and related policies. `firewall-cmd` supports runtime/permanent configuration; use only **read-only** commands in this lesson.

If using UFW:

```bash
sudo ufw status verbose
sudo ufw status numbered
```

UFW or firewalld status does not replace checking the datapath and actual nftables/iptables rules if there are other management sources, container runtimes, or additional security software installed.

### 3.5. Why Counters/Logs Alone Are Not Enough

- High counters can come from **traffic from many other sources**, health checks, or earlier tests.
- Unchanged counters may mean **packets never reached that hook/rule** or logging/counters are not configured—it does not prove routing is right.
- A rule with `log` missing logs does not rule out drops: there may be rate-limiting, sampling, a wrong interface, or no rule match.
- An increasing counter must be correlated with timestamp, flow filter, and rule conditions; if the rule is broad, do not automatically attribute it to the specific request under investigation.
- An `accept` verdict on a host speaks only for the **host point**; it does not prove the upstream received it or the cloud layer allowed it.

### 3.6. Firewalls on Windows Hosts

Windows Defender Firewall can have rules by **network profile, direction, local/remote address, protocol, port, program, service**, and other conditions. Inspect the **effective policy** of the system, not just a single GPO or manual rule.

Read-only PowerShell commands:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetConnectionProfile
Get-NetFirewallProfile -PolicyStore ActiveStore
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.DisplayName -like "*API*" } |
  Select-Object DisplayName, Enabled, Direction, Action, Profile
```

`*API*` is an illustrative filter; **not finding a rule by name does not prove the firewall has no matching rule**, because there may be a general rule, service/program rule, or default policy. To inspect a specific rule, pipe it to port and address filters:

```powershell
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.DisplayName -like "*API*" } |
  Get-NetFirewallPortFilter
```

Also check `Get-NetFirewallAddressFilter` and program/service constraints for the relevant rule, if authorized. An `Allow TCP 8443` rule is insufficient if another rule has blocking precedence, the profile does not match, or no listener exists.

Read the actual listener on the destination machine:

```powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -eq 8443 } |
  Select-Object LocalAddress, LocalPort, State, OwningProcess
```

`Test-NetConnection -Port` tests **TCP** to an address/port from the exact machine running the command; it does not verify UDP, TLS, HTTP, or every policy along the path. Identifying the packet drop point may require Windows packet traces and Windows Filtering Platform logs following the operations team's procedure; do not turn on broad payload logging on your own.

## 4. Routers, Transit Firewalls, and VPNs: Right Interface, Direction, and State

### 4.1. Router ACLs Are Not Host Firewalls

An ACL can be attached **inbound** or **outbound** on different interfaces/subinterfaces/VLANs/zones:

```text
LAN client --> [Router interface A: ACL IN]
                [route lookup / forwarding]
                [Router interface B: ACL OUT] --> Cloud/VPN

Return from cloud --> [Interface B: ACL IN]
                      [route lookup]
                      [Interface A: ACL OUT] --> Client
```

The names `IN`/`OUT` are defined **relative to traffic crossing the device's interface**, not "user sends request" or "Internet coming in." If a rule only sits on interface A outbound, it does not necessarily inspect SYN packets entering interface A from the LAN.

A device may have VRFs, zone-based firewalls, VLAN SVIs, port-channels, tunnels, or logical interfaces. Determine **which routing table/VRF and physical/virtual interfaces** the flow actually traverses. Do not inspect only the default gateway's ACL when routes may divert traffic through a tunnel or policy routing.

### 4.2. Stateful vs. Stateless: The Difference That Decides the Return Path

| Type | How connections are handled | What to check |
| --- | --- | --- |
| **Stateless ACL** | Evaluates each packet independently against rules and direction; does not automatically permit replies. | Must inspect **forward and return** rules, including dynamic/ephemeral source ports. |
| **Stateful firewall** | Maintains flow/connection state to recognize replies of tracked connections. | Connection state, timeouts, NAT mappings, asymmetric routes, and untracked flows. |
| **Application proxy/WAF** | Creates separate sessions/responses, deciding based on HTTP/gRPC content, tokens, headers, or rate limits. | Request IDs, routes, WAF/rule actions, upstream policies, HTTP status, and gateway logs. |

For TCP:

```text
Client: 10.20.8.17:52144  --> Server: 10.40.2.15:8443
Forward SYN : source port 52144 -> destination port 8443
Return SYN-ACK: source port 8443 -> destination port 52144
```

A stateless ACL filtering the return path may have to permit **destination port 52144** or an ephemeral range appropriate for the client; do not just open port 8443 in both directions and assume return traffic passes. **The actual ephemeral range** depends on OS, NAT, and system configuration; do not hardcode a wide range without collecting real data.

On a stateful firewall, return traffic is typically allowed based on the state of the traversed connection; however, if SYN crosses firewall A and SYN-ACK returns through firewall B **without shared state**, B may drop it. For UDP, many devices create temporary state by 5-tuple with shorter timeouts than TCP; read actual policies and logs.

### 4.3. NAT Changes Rule Matching

SNAT example:

```text
Pre-SNAT:
  10.20.8.17:52144 -> 198.51.100.40:443/TCP
Post-SNAT:
  203.0.113.5:61042 -> 198.51.100.40:443/TCP
```

A firewall **after SNAT** may see source `203.0.113.5:61042` instead of `10.20.8.17:52144`. With DNAT/load balancers, the destination IP/port changes before reaching the backend. Collect:

- NAT translation table or connection tracking records by timestamp.
- 5-tuple **before and after** the translation point.
- Ingress/egress interfaces, zone/VRF, and applied rules/routes.
- Platform exceptions (e.g., whether policy evaluates on original IP or translated IP).

Do not apply a blanket rule like "ACLs always inspect pre-NAT IPs" or "always inspect post-NAT IPs": **processing order and matching semantics depend on the platform/hook**. Verify on the exact device and version.

### 4.4. Separating ACL Drops from Missing Routes

If a router lacks a valid route or ARP/ND adjacency to the next hop fails, packets may **fail to reach the next hop** even when the ACL allows them. Conversely, a correct route does not guarantee the ACL permits them.

Comparison table:

| Observation | Which hypothesis it supports | What cannot be concluded yet |
| --- | --- | --- |
| FIB has next hop, pre-ACL capture shows SYN, drop log matches tuple | Policy likely drops at this measurement point. | That all app errors are caused by this rule without matching timestamp/flow. |
| Route lookup points to a different tunnel than expected | Wrong path context / policy routing. | That the firewall on the old path dropped it. |
| SYN passes egress firewall, server does not receive it | Packet loss occurs after egress. | That the server host firewall definitely blocked it; transit/cloud remains possible. |
| Server receives SYN, sends SYN-ACK; client does not see it | Suspect return path, state/NAT/ACL. | That the server's TCP listener is not running. |
| Host/firewall `ACCEPT`, app returns HTTP 403 | L3/L4 passed this point in that test. | That HTTP authorization succeeded; WAF/L7 may reject. |

## 5. Policy Enforcement Points on AWS

**Examples of common layers:** Security Groups (SG), Network ACLs (NACL), AWS Network Firewall or route-based firewall appliances, policies attached to load balancers/WAF, host firewalls, and workload/container policies. List **only the layers actually present in the path being diagnosed**.

### 5.1. Security Groups Attached to Network Interfaces

In Amazon VPC, a **Security Group** is a stateful *allow* rule set associated with the relevant resource/elastic network interface (ENI). For a tracked connection, return traffic is generally allowed based on state and does not require a matching outbound rule for ephemeral ports like a stateless NACL. You must still check connection tracking exceptions/details in documentation and actual deployments, especially when asymmetric paths or middleboxes exist.

To determine which SGs apply:

1. From the backend IP or VPC endpoint, trace back to the **actual ENI/resource**, subnet, VPC, and all SGs attached to **that exact ENI**.
2. Compare inbound rules for the source the ENI actually sees, protocol, and destination port.
3. Compare outbound rules for flows **initiating new connections from that resource** (e.g., app → DB). Do not confuse them with responses to a tracked inbound flow.
4. If multiple SGs exist, remember that **allow rules are aggregated** for the ENI; one SG lacking a matching allow does not prove traffic is blocked if another SG permits it.
5. Check that the LB has **its own SG** and the LB → target hop has a different source/port; do not use the target's inbound SG to judge listener rules.
6. Cross-check VPC Flow Logs/telemetry and the path; `ACCEPT` at an ENI does not prove the process accepted/answered TCP or that TLS succeeded.

**SGs do not provide arbitrary `deny` rules like NACLs.** Having no matching allow means traffic is not permitted within that SG's scope, but proving the root cause of an incident still requires the right ENI, tuple, post-NAT source, and layers outside the SG.

### 5.2. Network ACLs Attached to Subnets

NACLs operate **statelessly** at the subnet level; rules are evaluated in order of rule number/priority defined by the platform and can **allow or deny**. Inspect both ingress and egress of **both the source subnet and destination subnet** along the path, not just the NACL on the destination subnet.

Example for a SYN from `10.20.8.17:52144` to `10.40.2.15:8443`:

- Inbound to server subnet: destination TCP/8443 must match an allow for the source/direction.
- Outbound from server subnet: SYN-ACK has **destination port 52144** on the client side, which must be permitted for the return under a stateless NACL.
- Return to client subnet (if in a VPC with NACLs): must check corresponding ingress rules.
- Actual ports after NAT may differ: check translations before matching rules.

A server SG inbound allow for 8443 cannot override a NACL deny. Conversely, a NACL allow cannot override an SG or host firewall deny.

### 5.3. Network Firewall, Routing, and Flow Logs

If traffic is routed through AWS Network Firewall, Gateway Load Balancer, or a firewall appliance:

- Verify whether the route table actually **directs the flow through the firewall endpoint**.
- Check policies/zones/rules, state tracking, NAT, and the corresponding return path.
- Note that asymmetric routing can break stateful inspection.
- Distinguish ENI SG/NACL rules from centralized firewall rules; an `ACCEPT` log at one layer **does not replace** evidence at another layer.

**VPC Flow Logs** can report `ACCEPT`/`REJECT` decisions in the context of the observed interface, but they are aggregated data subject to latency, configuration, and varying capture scope. Do not treat an `ACCEPT` line as proof the application processed the packet; do not treat missing records as proof no traffic occurred.

**Reachability Analyzer** analyzes connectivity paths based on supported network configurations; it does not send end-to-end application packets and does not verify all host firewall/TLS/HTTP runtime behavior. Use its output to prioritize measurement points, not to replace real captures/logs.

## 6. Policy Enforcement Points on Azure

### 6.1. NSGs at Subnet and NIC

An Azure **Network Security Group (NSG)** can be associated with a **subnet** or a **network interface (NIC)**, with inbound/outbound rules. When both apply, traffic must be permitted through the relevant NSGs; a block at one layer is enough to stop the packet. NSGs have stateful flow handling and default rules, but you must still check new flows, forward/return paths, routes, and additional proxies/firewalls.

To isolate:

1. Identify the **actual NIC of the VM/endpoint**, private/public IPs, and subnet.
2. Record NSGs attached to **both the NIC and subnet**, including the effective policy at the time of failure.
3. Check source/destination evaluated by the NSG, protocol/port, direction, service tags, and Application Security Groups (ASGs) if used.
4. Within an NSG, read rules by priority (lower priority number takes precedence), including default rules.
5. Use **Effective security rules** to inspect the combined effective policy on the NIC, rather than looking at only one selected NSG.
6. If Azure Firewall/NVA, UDRs, VPN/ExpressRoute, or Application Gateway/WAF are present, map those points separately according to actual routes and hops.

**Azure Network Watcher IP flow verify** can check whether an expected tuple is allowed/denied by NSG rules on a VM NIC within its supported scope. That is policy analysis, **not a substitute** for proving packets reached the application; combine it with logs and captures if runtime behavior differs from the model result.

### 6.2. Azure Firewall and Network Appliances

When a VNet route table or UDR routes traffic through Azure Firewall/NVA:

- Verify whether forward and return paths through the firewall are symmetric.
- Check the right rule collection type (network, application, NAT depending on config) and order/applied policies.
- Distinguish public-IP DNAT → private target from internal VM → VM traffic.
- Verify flow logs, firewall diagnostics, backend listeners, and NSGs on the subsequent NIC/subnet.

Do not treat `allow` at Azure Firewall as proof that traffic cleared NSGs or host firewalls. Each decision is meaningful only at **its exact PEP**.

## 7. Policy Enforcement Points on Google Cloud

In Google Cloud, VPC firewall rules and higher-level firewall policies can apply by **VPC, target VM/NIC, direction, source/destination, protocol/port, tag, or service account**, depending on policy type and configuration. Evaluating precedence across policy layers must rely on the **actual effective rules and hierarchy** of the project/organization, without treating a single rule as the entire decision.

### 7.1. Key Questions

- Which VPC/network/interface does the **actual packet-receiving VM/instance** belong to?
- Does the rule target the exact instance by target tag/service account or another selector type?
- Is the flow ingress to the VM or egress from the VM? Are there cloud load balancers, proxies, and separate backend hops?
- Are there applicable hierarchical/global/regional firewall policies, rule priorities, deny/allow/go-to-next actions, or exceptions?
- Do routes to VPN/Interconnect, Cloud NAT, appliances, or load balancers alter the path or source IP?
- Does the VM have a host firewall, Kubernetes NetworkPolicy, or service mesh blocking further?

Standard VPC firewalls have **implied rules** in certain contexts, often described as implied ingress deny and implied egress allow when no higher-priority rule matches; however, organizational/hierarchical policies or custom configurations can change effective results. **Do not use implied rules as a conclusion without checking effective policies in the real environment.**

### 7.2. Diagnostic Tools

- **VPC Flow Logs** and **Firewall Rules Logging** provide flow and decision details within their configured scope, subject to sampling, aggregation, and latency.
- **Network Intelligence Center Connectivity Tests** analyze paths based on supported configurations/features; they do not replace packet captures or application logs.
- You must cross-check effective VPC/firewall policies, target instances, routes, load balancer backends, and OS firewalls.
- If the VM is in a GKE cluster, node-level VPC rules do not necessarily represent pod-to-pod policies; check CNI/NetworkPolicy and NAT.

A cloud firewall "allowing" at one point **does not** prove pod ingress or TLS/HTTP succeeded. It is useful evidence for continuing down subsequent PEPs.

## 8. Kubernetes, CNI, Service Mesh, and Proxies: Which Policy Belongs to Which Layer?

### 8.1. Kubernetes NetworkPolicy

A standard **Kubernetes NetworkPolicy** selects pods via `podSelector` within a namespace and can apply to ingress/egress. For traffic types where a pod is isolated in a given direction, allow policies are **additive** under Kubernetes semantics—not first-match-wins like typical router ACLs. **Enforcement** depends on the CNI/network policy implementation supporting those features.

YAML example **for learning to read, do not deploy**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-from-gateway
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              team: gateway
      ports:
        - protocol: TCP
          port: 8443
```

If this policy is applied and the CNI enforces it, it selects pods labeled `app=api` in namespace `app`, permitting TCP/8443 traffic from pods in namespaces labeled `team=gateway` under those conditions. **It does not mean** all other traffic is blocked if other NetworkPolicies select the same pod and open additional ingress; allowances are combined. Also check **egress isolation of the source pod** if present.

Common sources of confusion:

- **Service ClusterIP or LB VIP differs from pod IP**: NAT/LB may translate the destination before policy evaluation; the exact point depends on the CNI.
- **NetworkPolicy applies only if the CNI enforces it**: a resource present on the API server does not guarantee datapath enforcement.
- **No NetworkPolicy** does not mean there are no cloud/host firewalls, service mesh authorization, or admission policies.
- **DNS egress** may need to be allowed separately when a pod is egress-isolated; do not confuse resolution errors with a TCP/8443 deny.
- **Policies target by labels/namespaces**: wrong labels or namespaces cause rules not to apply to the expected pods even if the YAML looks right.
- eBPF-based CNIs may have their own extended policies, precedence, and logs; do not lump them into core NetworkPolicy without inspecting the deployment.

### 8.2. Service Mesh and L7 Authorization

A sidecar proxy/ambient gateway can enforce:

- mTLS client/server identity and trust policies.
- Authorization by principal/service account, namespace, or HTTP method/path.
- Destination routing, retries, circuit breakers, and rate limits.
- gRPC/HTTP responses distinguishing `403`, `429`, `503`, or `grpc-status`.

If traces show a connection to the sidecar succeeded and the sidecar returned `HTTP 403`, **do not conclude a VPC firewall blocked TCP**. It may be L7 authorization. Conversely, missing requests in service mesh logs might mean traffic never reached the pod, or tracing/logging is sampled; use captures and network counters to locate it.

### 8.3. Multi-PEP Path for a Pod

```text
Client --> Cloud LB/WAF --> Ingress gateway pod
                                  |
                                  | Gateway pod CNI egress policy
                                  v
                         Service/Pod routing
                                  |
                                  | App pod CNI ingress policy
                                  v
                          Sidecar / mesh authz
                                  |
                                  v
                            App port 8443
```

Each point needs its own question:

- Does the Cloud LB forward to the **right target** and port?
- Does the node/NIC cloud firewall/SG/NSG permit that hop?
- Does the gateway pod's egress NetworkPolicy permit outbound traffic?
- Does the app pod's ingress NetworkPolicy permit that source/port?
- Does mesh mTLS/AuthorizationPolicy accept the identity and method?
- Does the app have the listener, TLS/SNI, and matching route?

Do not open a host firewall to "fix" an L7 deny caused by an invalid token. Do not disable mesh authorization for testing in production without authorization and security impact assessment.

## 9. Mapping Real Policies Along an End-to-End Flow

### 9.1. Illustrative Scenario

A client `10.20.8.17` on VPN A calls `https://api.example.test/health`. DNS selects VIP `198.51.100.40:443`. The LB forwards to ingress and then to API VM/pod `10.40.2.15:8443`. The client reports **TCP connect to VIP succeeded, but HTTP 502**.

Diagram:

```text
Client 10.20.8.17:52144
  |
  | (1) host egress policy; VPN route
  v
VPN Gateway / Firewall
  |
  | (2) ACL, NAT, connection tracking
  v
Cloud ingress / LB VIP 198.51.100.40:443
  |
  | (3) cloud network and LB listener policy
  v
Ingress proxy
  |
  | (4) NEW TCP 10.40.1.10:44000 -> 10.40.2.15:8443
  |     network policy, cloud SG/NSG, firewall, routing
  v
Backend 10.40.2.15:8443
  |
  | (5) host firewall, socket listener, TLS/mTLS, application
  v
HTTP response / gRPC status
```

At hop (4), the **source** is the ingress proxy, not necessarily `10.20.8.17` anymore. `X-Forwarded-For` or `Forwarded` headers can pass client identity to the application, but **that is HTTP data**—it does not change the source IP seen by network ACLs. Only trusted proxies should be allowed to supply these headers; never use client-supplied headers to prove source identity at the network layer.

### 9.2. Enforcement Point Matrix

| Order | Measurement Point | Flow Seen at That Point | Policy/Object | Minimum Evidence |
| --- | --- | --- | --- | --- |
| 1 | Client egress | `10.20.8.17:52144 → 198.51.100.40:443` | Host outbound, local VPN policy | Source/interface, SYN capture, and OS policy. |
| 2 | VPN gateway | Possible pre/post-SNAT | Interface ACL, stateful firewall, NAT, VRF | Translation mapping, allow/drop log, ingress/egress capture. |
| 3 | Cloud LB / VIP | TCP to `198.51.100.40:443` | LB listener, cloud SG/NSG/firewall, WAF if HTTP | LB listener/target status, logs, flow telemetry. |
| 4 | Ingress upstream egress | `10.40.1.10:44000 → 10.40.2.15:8443` | Proxy egress, CNI, cloud network policy | Upstream host, error reason, source port/route. |
| 5 | Backend NIC/host | Flow from ingress (or post-NAT) to `8443` | Cloud ingress, host INPUT, CNI ingress | Packet capture, effective policy, listener. |
| 6 | Application | HTTP request after TCP/TLS | mTLS, WAF, authz, route | Request ID, TLS/app logs, response status. |
| 7 | Return path | `8443 → 44000` and other sessions | Stateful return or stateless reverse rules | SYN-ACK/response capture, NAT state, return route. |

**Symptom analysis:** the client received **HTTP 502 from the LB/ingress**, meaning connectivity to the **502-generating layer** worked at the HTTP level. Do not immediately open client → VIP firewalls. Read ingress upstream errors first: ingress may fail to reach `10.40.2.15:8443`, blocked by a host firewall or cloud policy on hops (4)–(5); or the backend may have a TLS error or return an invalid response. Only logs/captures at the upstream hop distinguish them.

### 9.3. Example of an Unrelated “Allow 443” Rule

Operations finds a cloud SG on the VM:

```text
Inbound:
  allow TCP 443 from 10.20.0.0/16
```

They conclude "the VM already opened 443 for VPN A." However, ingress actually connects to **VM port 8443** from IP `10.40.1.10`. The rule above **matches neither the destination port nor the source of the upstream flow**; there is no basis to treat it as proof of allow. You must verify the ENI/backend's effective policy for **TCP/8443 from the actual source**, while also checking the host firewall, namespace, and listener.

## 10. Collecting Evidence from Multiple Points Before Blaming the Firewall

### 10.1. Minimal Tests and Captures

For an authorized, safe read URL on the client:

```bash
date --iso-8601=seconds
curl -sS --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`http_code=000` when there is no response is not an HTTP status. `time_connect`/`time_appconnect` are **cumulative timestamps**, so do not use a single number to conclude TLS duration alone. With a proxy or VPN, `remote_ip` may be a peer other than the origin. `curl` may also use HTTP/2 or HTTP/3 depending on configuration; record the actual transport before filtering for TCP/443.

If suspecting TCP SYN cannot leave the egress interface:

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 198.51.100.40 and tcp port 443'
```

If checking the proxy → backend flow on the **ingress host**:

```bash
sudo tcpdump -i eth0 -nn -tttt -c 40 \
  'host 10.40.2.15 and tcp port 8443'
```

These are illustrative commands; substitute the appropriate interface, host, filter, namespace, and permissions. A capture on the client does not prove the packet reached the cloud/LB. A capture on ingress might not observe traffic traversing a different interface, veth, overlay, or tunnel; identify the datapath before interpreting "no packets seen."

**Safety:** PCAPs may contain internal IPs, DNS names, unencrypted payloads, cookies, or tokens. Capture small, targeted packet counts, store in access-controlled locations, limit retention, and share sanitized excerpts. Avoid enabling high-rate logging or packet tracing that increases production CPU/cost without authorization.

### 10.2. Location-Based Comparison Table

| Observation | Supported Interpretation | Next Verification Step |
| --- | --- | --- |
| Client sends no SYN in capture on expected interface | App may not call TCP, may use a different IP/IPv6/proxy, different route/namespace, or wrong filter. | Check socket, selected DNS/IP, route, proxy, and app logs. |
| Client sends SYN, firewall ingress does not see it | Packet may be lost before firewall or not traversing that interface. | Check gateway route/NAT and intermediate captures. |
| Firewall ingress sees SYN, egress does not, drop log matches tuple | Strongly supports blocking at the firewall. | Check effective rule, NAT stage, and state/counter at the same timestamp. |
| Firewall egress sees SYN, server ingress does not | Packet loss occurs between the two points. | Cloud subnet/NIC ACL/SG/NSG/VPC firewall and routing path. |
| Server ingress sees SYN, RST returns | Possibly no listener or active reject. | Listener, host firewall, RST source, and server logs. |
| Server ingress sees SYN, SYN-ACK leaves; client still times out | Suspect return path/NAT/stateful/stateless return ACL. | Capture gateway return, NAT mapping, and related egress/ingress rules. |
| TCP/TLS to gateway finishes, HTTP 403 | L7/WAF/authz layer may deny. | HTTP request ID, gateway/WAF/rule logs; do not assume L3 firewall. |
| TCP/TLS to gateway finishes, HTTP 502 | Gateway may fail on upstream connection. | Upstream host/port, proxy → backend policy, TLS/logs. |
| Cloud log `ACCEPT`, host does not see packet | Cloud PEP observed accept in that scope; datapath/host or wrong measurement point remains possible. | Route, ENI, capture, and host filter; do not treat ACCEPT as app OK. |
| Rule counter does not increase | Rule may not match or traffic did not traverse rule; counter may also be disabled. | Verify hook/interface/direction/flow and telemetry source. |

### 10.3. When ICMP Is Blocked but TCP Works

Ping/ICMP does not replace testing TCP/443, UDP/53, or QUIC/UDP/443. A policy can permit service TCP while dropping ICMP Echo; intermediate devices can rate-limit ICMP Time Exceeded. Do not conclude "no network" just because ping fails. Nor should you use a successful ping to claim TCP/8443 is allowed.

## 11. Common Scenarios

### Scenario A — Linux Host INPUT Drops Despite Cloud Policy Allow

**Symptom:** Cloud flow logs on the backend VM record TCP/8443 traffic from ingress as `ACCEPT`, but ingress reports TCP connect timeout. The backend host has an nftables drop policy on input.

**Evidence chain to collect:**

1. Cloud NIC/ENI, subnet, and flow log must match **actual ingress IP → backend:8443** at the same timestamp.
2. Does a capture on the backend ingress interface see SYN?
3. `nft -a list ruleset` shows the input chain, policy, matching rules, and related hooks; if there is a counter/log matching the SYN, confidence in host drop increases.
4. Check `ss -lntp` to know if the backend actually has a listener on the right IP:8443.
5. If the backend does not see SYN, investigate between the cloud PEP and capture before jumping to nftables drop.

**Valid conclusion:** Cloud `ACCEPT` does not rule out drops on the Linux host. Only after host-side evidence is gathered should you propose a narrow allow rule by ingress source/port 8443 through the approval process. Do not flush nftables or open all ports to test.

### Scenario B — AWS SG Allows, but Return NACL Blocks Ephemeral Port

**Symptom:** SYN to VM TCP/8443 may be allowed by SG and ingress NACL, but the client receives no SYN-ACK. The server subnet's egress NACL lacks an allow for return traffic to source port `52144`.

**Analysis:** NACLs are stateless, so you must inspect the server subnet's outbound direction for **destination port 52144** on the SYN-ACK, whereas stateful SGs generally permit tracked return traffic. If NAT exists, the post-translation port is what must be checked at the respective NACL boundary. Read rule priorities/implicit deny and flow logs, and check whether the server actually sent SYN-ACK.

**Do not rush fixes:** Opening an ephemeral range must align with system configuration, network scope, and security requirements. Before changing anything, document which NACL, which subnet, which rule, actual source/dest, and return-path verification tests.

### Scenario C — Azure Subnet NSG Allows, NIC NSG Denies

**Symptom:** An operator looks at a subnet NSG and sees `allow TCP/443`, yet the VM still receives no connections from the service subnet. The VM's NIC has another NSG attached with an effective deny rule.

**Analysis:** You must check **effective security rules** on the NIC and the specific flow; looking only at the subnet NSG is insufficient. Inspect rule priorities, actual post-NAT source, protocol, port, and routes. If needed, use IP flow verify as an authorized policy analysis, then correlate with actual logs/captures.

**Lesson:** An allow at one layer does not nullify a deny at another PEP.

### Scenario D — Kubernetes Policy with Wrong Label

**Symptom:** A gateway pod calling an API pod on TCP/8443 times out. The NetworkPolicy specifies `namespaceSelector team=gateway`, but the actual source namespace is labeled `team=edge`. The destination pod is ingress-isolated and has no other allowing policy.

**Analysis:** The rule does not match the source namespace. Confirm the **effective labels on the namespace/pod** at the time of failure, `podSelector`, `policyTypes`, other policies selecting the pod, and whether the CNI enforces them. Also check the gateway's egress policy, cloud/host policies, and Service NAT. Do not change namespace labels on guesswork as that can affect many workloads.

### Scenario E — HTTP 403 at WAF Mistaken for L3/L4 Firewall

**Symptom:** The client receives HTTP 403 with a request ID from the gateway/WAF; TCP and TLS completed. Security Groups, NACLs, and host firewalls show no corresponding drops.

**Analysis:** Prioritize inspecting WAF rule/action, HTTP method/path/headers, authentication, tokens, and gateway-trusted source identity. A WAF can reject a request based on L7 content/policy **even though TCP 443 is permitted**. Do not open more security group rules to fix HTTP 403.

### Scenario F — Router ACL Is Correct, but Return Traverses Another VRF

**Symptom:** On the forward path, router A forwards SYN and the stateful firewall creates a session. The server sends SYN-ACK along a different route through router/firewall B, which lacks state; the client times out.

**Analysis:** Compare forward and return routes/FIB, NAT mappings, VRFs, ECMP/VPN policies, and state tables on each device. Do not conclude A's inbound ACL blocked the return if the return did not traverse A. Any remediation should follow routing design and state sharing, not enabling allow-any on B to mask an asymmetric path.

## 12. Step-by-Step Troubleshooting Workflow

### Step 1 — Define the Error by a Measurable Flow

Write: "At `2026-12-08T10:42:17+07:00`, from `10.20.8.17` in VPN A, TCP to `198.51.100.40:443` [timeout/refused/success]; if the request hits the LB, what is the status of upstream to `10.40.2.15:8443`?" Record the client, actual source port if known, FQDN, IP family, and error type.

### Step 2 — Draw the Real Path

Identify the entry point and connection hops: host egress, VPN/router, cloud subnet/NIC, LB/ingress, pod/VM, host ingress, and app. For each hop, note the **source/dest it observes** after NAT/proxy. If uncertain of the path, use route tables, LB target maps, service discovery, and logs to verify; do not treat DNS names as sufficient proof.

### Step 3 — List Only the PEPs Along That Path

Create a table with columns `PEP`, `scope`, `interface/subnet/NIC/pod`, `direction`, `protocol/port`, `effective decision`, `evidence`. Do not read the entire rule set of every VPC when the flow crosses only one subnet/ENI; scoping down reduces mistakes and avoids exposing sensitive data.

### Step 4 — Compare Effective Rules, Not Just Declared Rules

- Host: chain/hook/priority, network profile, source, port, connection state.
- Router/firewall: interface, zone, VRF, NAT stage, rule order, and flow state.
- AWS: ENI SG, subnet NACL, firewall appliance, and routes across layers.
- Azure: subnet/NIC NSGs and effective rules, Azure Firewall/NVA, UDR.
- GCP: effective VPC/hierarchical firewall policies and target VM, load balancer.
- Kubernetes: source/dest pod/namespace labels, isolation, union of allowed policies, CNI.
- L7: WAF/API gateway/service mesh policies by request/identity.

### Step 5 — Collect Traces Before and After the Suspected PEP

Use access logs/flow logs, scoped packet captures, counter deltas, and NAT/conntrack records at the same timestamp. To pinpoint where packets stop, at minimum observe the packet entering **one point** and missing from all plausible exit paths after verifying filters/interfaces, preferably backed by a **drop reason** at the PEP. For TCP flows, compare SYN/SYN-ACK/RST; for UDP, send a protocol-appropriate request and check replies/ICMP.

### Step 6 — Check the Return Path and State

If SYN reaches the server but SYN-ACK does not reach the client, check stateless return NACLs/ACLs, NAT translations, firewall state/timeouts, and asymmetric routes. Do not increase timeouts or change default routes just because the client retransmits SYN.

### Step 7 — Rule Out Non-Firewall Causes

Inspect listeners (`ss`/`Get-NetTCPConnection`), actual DNS IP, route/FIB, TLS certificate/SNI, HTTP/WAF request ID, load balancer health, and backend errors. For HTTP 502/504, diagnose the **exact upstream flow** rather than reflexively changing policies on the client → LB hop.

### Step 8 — Propose a Narrow Change and Re-Measure

If there is evidence a rule is wrongly blocking traffic:

1. Confirm owner/approval and impact.
2. Back up the current rule/route/policy and rollback method.
3. Change only the minimum required scope: **exact source, destination, protocol, port, direction, endpoint**.
4. Predict which metrics should change: drop counter, flow logs, SYN/SYN-ACK, TCP connect, TLS/HTTP.
5. Retest from the **same source and flow**; monitor other workloads, security logs, and regressions.
6. If results do not match expectations, roll back per procedure and update the hypothesis.

Do not disable the host firewall, set an uncontrolled `0.0.0.0/0` SG, open all NACL ephemeral ports across subnets, or bypass WAF/mTLS just to test "whether it's a policy."

## 13. Policy Enforcement Point Investigation Report Template

The following YAML example illustrates evidence structure only, **not a real incident record**:

```yaml
incident_id: NET-FW-20261208-001
topic: "Identify PEPs on host, router, and cloud"
status: "investigating"
impact: "API from VPN A times out on ingress -> backend hop"
time_window:
  start: "2026-12-08T10:42:17+07:00"
  end: "2026-12-08T10:45:00+07:00"
  clock_sync: "unverified across measurement points"
client_flow:
  client_host: "client-vpn-07"
  source_ip: "10.20.8.17"
  source_port: 52144
  destination_fqdn: "api.example.test"
  destination_ip: "198.51.100.40"
  destination_port: 443
  protocol: "TCP"
  ip_family: "IPv4"
  observed_result: "Client TCP/TLS to gateway succeeded, HTTP 502"
upstream_flow:
  source_component: "ingress proxy"
  source_ip: "10.40.1.10"
  source_port: 44000
  destination_ip: "10.40.2.15"
  destination_port: 8443
  protocol: "TCP"
  result: "SYN has no SYN-ACK at ingress, needs correlation with server"
enforcement_points:
  - name: "VPN gateway"
    scope: "client -> LB hop"
    policy: "stateful firewall and NAT"
    effective_decision: "unverified from logs"
  - name: "Cloud LB/ingress"
    scope: "LB listener/forwarding"
    policy: "L4/L7 listener and routing"
    effective_decision: "HTTP 502 observed at this layer"
  - name: "Cloud VM NIC"
    scope: "ingress -> backend hop"
    policy: "platform-dependent SG/NSG/VPC firewall"
    effective_decision: "unverified"
  - name: "Backend host input"
    scope: "TCP/8443 at backend"
    policy: "host firewall and listener"
    effective_decision: "unverified"
  - name: "Container/CNI"
    scope: "if backend runs in pod"
    policy: "NetworkPolicy/CNI if applicable"
    effective_decision: "unverified"
nat:
  pre_nat_tuple: "unverified"
  post_nat_tuple: "unverified"
  return_state: "unverified"
evidence_collected:
  - "Client received HTTP 502 during failure window"
  - "Ingress log selected backend 10.40.2.15:8443"
  - "Ingress capture shows outbound SYN, no response seen"
not_proven:
  - "Insufficient data to state SG/NACL/host firewall dropped SYN"
  - "Unknown whether SYN reached backend or return path was lost"
  - "Not all relevant interfaces and NAT mappings verified"
next_actions:
  - "Collect effective policy at exact NIC/subnet and host firewall"
  - "Capture backend ingress in same window; locate drop reason"
  - "Check listener, return route, and NAT/connection state"
changes_made: "None"
owner: "network/cloud team collaborating with ingress and backend"
```

Note: in a real ticket, specify the **actual cloud platform**; do not list SG/NSG/VPC firewall together as if they were the same resource. Attach commands/outputs, anonymized IPs/ports when needed, timestamps, rule IDs, action logs, and observation limits. Do not publicly expose internal network configs, IAM tokens, keys, or PCAPs containing user data.

## 14. Practice Exercises and Guided Answers

### Exercise A — Port Has a Listener, but Client Times Out

**Prompt:** A Linux backend shows `ss -lntp` listening on TCP/8443; the client sends repeated SYNs without receiving SYN-ACK. Can we conclude the host firewall is blocking?

**Guided Answer:** No. A listener only confirms the socket at that measurement point, while SYN may not reach the host due to routes, cloud firewall/NACL/NSG, VPN, or NAT. Collect client capture, gateway/ENI flow logs, server ingress capture, nftables/iptables effective rules, and the return path. Conclude host drop only when there is flow-specific evidence on the host.

### Exercise B — SG Inbound Allows 8443, but SYN-ACK Is Lost

**Prompt:** An AWS SG attached to the backend ENI allows TCP/8443 from the corresponding source; the server sees SYN and sends SYN-ACK, yet the client sees no reply. The subnet uses a stateless NACL.

**Guided Answer:** Inspect the **server subnet's egress NACL** for the client's ephemeral destination port (matching the real tuple, post-NAT if any), and other return NACLs/ACLs. Stateful SGs typically permit tracked return traffic, but NACLs are stateless and can still block it.

### Exercise C — Azure Subnet NSG Allows, NIC NSG Denies

**Prompt:** An operator checks the subnet-attached NSG, sees allow 443, and concludes the VM must receive TCP. Another NSG attached to the NIC has a deny for that source.

**Guided Answer:** Check **effective security rules** at the NIC, priorities, and actual source/port. An allow in one NSG does not override a deny in another NSG along the applied path. Use IP flow verify / appropriate flow logs and correlate with host traffic; do not open all sources.

### Exercise D — Kubernetes Ingress Policy Exists but Does Not Behave as Expected

**Prompt:** An `app=api` pod is ingress-isolated; a NetworkPolicy allows only namespaces labeled `team=gateway`, whereas the gateway runs in a namespace labeled `team=edge`. Why does TCP time out?

**Guided Answer:** Likely because `namespaceSelector` does not match. Check actual labels, other policies selecting the pod, the source's egress policy, and CNI enforcement. If that policy is indeed blocking, adjust the selector after approval; do not disable all NetworkPolicies.

### Exercise E — Cloud Flow Log Shows ACCEPT, HTTP 502 Still Appears

**Prompt:** Cloud logs show inbound to the VM is ACCEPT, yet ingress returns 502 when connecting to the backend.

**Guided Answer:** `ACCEPT` at a cloud PEP does not prove the host firewall, listener, TLS, or backend response succeeded. Identify the upstream IP/port, server packet capture, effective host policy, sockets, and logs, distinguishing timeout/refused/TLS. Do not alter the SG when logs and flow do not point to the SG as the blocking point.

### Exercise F — Source IP in Rule Is Not the Real Source IP

**Prompt:** The host firewall only allows `10.20.8.0/24`, but traffic passes through an SNAT gateway that translates the IP to `203.0.113.5`. Host capture shows SYN from `203.0.113.5`.

**Guided Answer:** The host firewall matches against the source **it actually sees**, so the rule for `10.20.8.0/24` may not match post-SNAT. Verify NAT tables/logs, rule chain/hook, and the appropriate source. Design a narrow allow for the approved address; do not open `0.0.0.0/0` as a "quick fix."

### Exercise G — HTTP 403 Generated by WAF

**Prompt:** TLS completes, the WAF returns HTTP 403 with a rule ID, and backend ingress receives no request. The on-call engineer plans to open TCP/443 on the router.

**Guided Answer:** HTTP 403 at the WAF is an L7 decision, not proof the router is blocking TCP. Inspect the rule/action, request ID, path, and HTTP/auth policy; adjust the WAF rule only when a false positive is proven and the owner approves. Opening router TCP will not resolve a WAF decision.

### Exercise H — Return Traverses a Different Firewall

**Prompt:** Client SYN passes through firewall A to the server; SYN-ACK returns through firewall B, which has no session state. The client times out even though the forward ACL on A permits it.

**Guided Answer:** Check return route/FIB, NAT/conntrack, zone/VRF, and state-sharing design. Stateful policy on B may drop due to an untracked flow. Do not conclude firewall A blocked it when return packets never traversed A; address via routing design with rollback.

### Exercise I — Rule Counter Increases After Test

**Prompt:** A deny rule on a router increments by 500 packets in 1 minute, coinciding with when a client reports an error. Is that enough to prove the rule blocked the client's flow?

**Guided Answer:** Not enough, especially if the rule is broad. You need tuple/source/destination/port, interface/direction, and timestamp; use flow logs/drop logs or counters on a narrow rule and compare before/after deltas for an authorized test. Counter increases from other traffic can overlap in time.

## Checklist for Pinpointing the Right Policy Enforcement Point

1. Have the **actual flow** parameters been identified: source, destination, IP family, protocol, port, time, route, and application?
2. Are client → LB and LB/proxy → backend separated as **two distinct connections**?
3. Have **both forward and return paths** been mapped, including VPN, routes/VRFs, NAT, subnet/NIC/ENI, CNI, and proxies?
4. At each PEP, are the **rule attachment scope**, ingress/egress direction, and **actually observed** source/dest known?
5. Have stateless return ports, stateful sessions, conntrack timeouts, and asymmetric routing been considered?
6. Linux: are the right nftables/iptables hook, priority, chain, default policy, counters, and network namespace checked?
7. Windows: are effective firewall rules, profile, program/service/port/address, and actual listener checked?
8. AWS: are ENI SGs, subnet NACLs, routes through firewall appliances, and flow logs correlated properly?
9. Azure: have NIC/subnet NSG effective rules, UDRs, and Azure Firewall/NVAs (if present) been cross-checked?
10. GCP: have effective VPC/hierarchical firewall policies, target instance/network, and logging been inspected?
11. Kubernetes: have pod/namespace selectors, ingress/egress isolation, union of policies, and CNI implementation been verified?
12. L7: are HTTP 403/429, mTLS, or gRPC statuses being mistaken for L3/L4 denies?
13. Are there **captures/logs at least at two appropriate points** or a clear drop reason to locate where packets stop?
14. Do all logs/counters include timestamps, collection scope, latency/sampling, observation limits, and fact vs. hypothesis separation?
15. Before any policy change, are owner, approval, narrow scope, baseline, rollback, and verification from the **failing source** in place?

## Key Takeaways

**A flow can traverse multiple policy enforcement points, and an `allow` rule at one layer does not override a `deny` rule at another.** Trace the **exact failing flow**: establish routes and NAT, host egress, router/firewall, cloud subnet/NIC, LB/ingress, CNI/host ingress, and finally L7. At each point, check the exact interface, direction, tuple, and state, then correlate packet captures, effective policies, drop logs, and timestamps. When no reply arrives, always inspect the **return path**; when an HTTP/gRPC response is received, identify the application layer generating the error before altering firewall rules. Change policies only after proving an actual block, applying narrow changes with verification and rollback plans.
