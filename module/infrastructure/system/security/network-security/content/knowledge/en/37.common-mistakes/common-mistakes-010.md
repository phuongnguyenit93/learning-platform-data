# Failing to Check Proxy or Firewall Bypass Paths

## 1. Problem: Security Policy Exists, Yet Does Traffic Actually Traverse the Control Point?

In the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module, an especially dangerous architectural and operational flaw is **inspecting only proxy or firewall configurations without verifying the paths capable of bypassing them**.

An organization may invest in network segmentation, firewalls, VPNs, IDS/IPS, DNS security, intrusion monitoring, and secure cloud infrastructure while still missing flows that never traverse the intended enforcement point. A firewall has strict block rules, yet one subnet has its own Internet route; a proxy enforces authentication, yet an application connects directly to the destination; IPv4 connections are inspected, while IPv6 takes a different path. In these cases, saying "the control is deployed" is far removed from "the control protects all in-scope traffic."

This lesson targets network security architects and operators, SOC analysts, cloud/platform engineers, and defensive testers. After studying it, readers can:

1. Explain what a **bypass path** is, why it exists, and when an alternate path is an approved exception.
2. Distinguish **configured policy**, **actual enforcement point**, and **observed traffic**.
3. Map paths and trust boundaries to uncover uncontrolled branches.
4. Design authorized tests covering both proxy/firewall paths and unexpected paths.
5. Collect evidence from routing, proxies, firewalls, DNS, NAT, flow logs, and telemetry—even when one system shows zero events.
6. Propose mitigations reducing bypasses via network architecture, guardrails, regression testing, and clear ownership.

**Safety scope:** all live tests must run on authorized systems, ideally lab networks, test accounts, canary services, and synthetic data. Never turn verification into bypassing production controls or evading monitoring defending the organization.

## 2. Concepts: Bypass, Exception, and Blind Spot

A **proxy** typically acts as an intermediary between client and target service. With a forward proxy or secure web gateway, the proxy can authenticate users, enforce web access policy, log URLs/domains, categorize risk, or inspect content per policy.

A **firewall** enforces policy at network or workload boundaries using zones, addresses, ports, protocols, session state, and sometimes app/user identity. A device protects only flows **that pass through it or fall within its enforcement scope**.

A **bypass path** is a connectivity route sitting outside a control point that the architecture intended to enforce. It can arise from routing, protocols, interfaces, proxy settings, cloud setups, overlays, emergency channels, or distributed designs.

Distinguish these concepts clearly:

| Concept | Interpretation | Evaluation |
| --- | --- | --- |
| **Unintended bypass** | Traffic required to undergo control traverses an unprotected path | Coverage or policy enforcement gap |
| **Approved exception** | Special flow authorized to use an alternate path with owner and compensating controls | Assess by scope, expiry, risk, and telemetry |
| **Out-of-scope path** | Traffic not intended to pass this control by design | Not automatically a flaw; document boundaries clearly |
| **Observation blind spot** | Flow may exist, yet logs/sensors cannot confirm its path | Evidence gap; requires further investigation |

A flow skipping a proxy is not automatically an attack. Internal services may intentionally avoid forward proxies; DNS resolvers communicate with authoritative DNS over authorized management paths; specialized workloads may have dedicated egress gateways. What matters is that **the actual path aligns with approved design, risk is controlled, and verification evidence exists**.

### 2.1. Four Decisive Questions

For any given connection, answer:

- **Who initiated it?** User, server, container, workload, account, VPN client, IoT device; how is its identity recorded?
- **Where is it going?** IP, FQDN, protocol, port, post-NAT address, internal or external target.
- **Which path did it take?** Interface, route, VPN, proxy, transit gateway, firewall, NAT, service mesh, cloud endpoint.
- **Who enforces and who observes?** Policy owner, enforcement point, allow/deny outcome, SOC log delivery, traceability.

Without identifying the path and enforcement evidence, do not conclude a control provides coverage merely because it exists in inventory.

## 3. Why Is This Mistake Dangerous?

Suppose an enterprise mandates that all workstation web traffic pass through an authenticated, domain-filtering, monitored secure web gateway. An administrator tests a browser on a sample host, sees proxy logs appear, and concludes all workstations are protected.

That conclusion can be wrong because:

- A host has multiple network interfaces, one reaching the Internet directly.
- An application ignores browser or OS proxy settings.
- A more specific route to the destination overrides the route to the inspection gateway.
- VPN split tunneling sends certain destinations outside the corporate path.
- IPv6 policies do not match IPv4 policies.
- Connections use UDP or another protocol outside the HTTP proxy's scope.
- A cloud workload has public egress outside the centralized gateway.
- The proxy fails and clients fall back to direct connections.
- A legacy exception or network ACL still permits an off-design path.

The impact goes beyond losing content filtering. Bypass paths also degrade **DNS security, IDS/IPS, data loss prevention, access logging, traffic analytics, and incident investigation**. Absence of gateway logs does not let the SOC conclude no connection occurred; traffic may have gone elsewhere.

~~~mermaid
flowchart LR
    C["Client / workload"] --> P["Forward proxy<br/>filter + log"]
    P --> F["Egress firewall"]
    F --> I["External service"]
    C -. "Unexpected branch" .-> R["Alternate gateway/route"]
    R -. "Skips intended proxy" .-> I
    P --> L["Telemetry / SOC"]
    F --> L
    R -. "May lack telemetry" .-> L
~~~

The diagram illustrates **architectural risk**, not a claim that every network contains a bypass branch. Confirming whether one exists requires checking connectivity maps, effective routes, active policies, and authorized testing.

## 4. What Does a Proxy or Firewall Actually Control?

### 4.1. Explicit Forward Proxy

The client or application knows the proxy address and actively sends requests to it. Settings may come from the app, OS, MDM, PAC files, or service configs.

**Common fallacy:** assuming setting one proxy environment variable on a host forces every app and protocol through the proxy. In reality, proxy support and compliance vary across apps, HTTP libraries, service daemons, and runtimes. Some traffic uses protocols unsupported by the proxy.

To make traffic **mandatory** through the proxy, enforce network-layer controls below—such as permitting outbound connections in proxy-mandated tiers only to approved proxy addresses/ports. Enforcement mechanics vary by defense model and cannot rely solely on client-side settings.

### 4.2. Transparent or Inline Inspection

In inline architectures, clients need not know the proxy/firewall, as network routing steers traffic through the enforcement point. This model depends heavily on **routing, forwarding policies, HA devices, NAT, and return paths**.

**Common fallacy:** testing one sample route during normal hours while ignoring backup paths, peering, cloud attachments, or policy-based routing. When routes shift, traffic may stop crossing the inspection point.

### 4.3. Firewalls and Segmentation

A stateful firewall enforces rules at the Internet edge, between zones, or inside a VPC. However, **perimeter firewalls do not automatically protect east–west traffic** when systems share a subnet, share a security domain, or communicate over uninspected peering.

A firewall rule saying "deny all direct connections" takes effect only where traffic traverses it. A path outside enforcement is an architectural gap even when rules are written accurately.

### 4.4. Proxies, Firewalls, and Zero Trust Do Not Fully Replace Each Other

Proxies offer application-level control for supported traffic types. Firewalls control connection paths by network or app attributes depending on the product. ZTNA binds resource access to user identity, device, and policy. DNS security controls or observes name resolution. IDS/NDR detects anomalies.

Each layer has distinct strengths and limits. Defensive architectures should combine layers while clearly recording **which flows must traverse which layers**.

## 5. Classifying Bypass Paths to Inspect

### 5.1. Alternate Network Paths and Routing

A host or subnet may have multiple default gateways, routes, VRFs, NICs, site-to-site tunnels, peering links, or direct cloud gateways. A more specific prefix route takes precedence over the default route.

**Indicators:** traffic appears at an unexpected NAT gateway; proxy session counts stay flat while an app connects; flow logs show a different next hop; SOC misses logs from a newly added zone.

**Verification principle:** map effective routes from the **actual source**, including return paths, NAT, and route propagation. A config dump on one device alone cannot prove the datapath.

### 5.2. Divergent Proxy Configurations Across Applications

Browsers may honor corporate proxy policies while runtimes, service daemons, background tasks, or HTTP client libraries behave differently.

Factors to govern:

- Proxy mechanisms for each app and device group.
- Approved `no-proxy`/bypass lists for internal targets or special flows.
- PAC/WPAD, proxy selection order, and failover behavior when the proxy is unreachable.
- Proxy authentication and session handling.
- Apps using HTTP CONNECT, SOCKS, or non-proxy protocols.
- Traffic from service accounts, updaters, or containers outside browser policies.

Having a PAC file or proxy setting does not prove applications use it; verify from both the client **and** enforcement logs/counters.

### 5.3. IPv4 vs. IPv6 Discrepancies

Networks often enforce tight IPv4 egress while overlooking IPv6 on dual-stack clients. Hostnames may resolve both A and AAAA; path selection depends on OS, application, and network reachability.

Never test only IPv4 and conclude all traffic is controlled. Verify routing and policies for both IPv4 and IPv6; if IPv6 is not yet supported, formally decide how to govern it and verify results rather than leaving an unmonitored active path.

### 5.4. Protocols and Ports Outside Proxy Scope

An HTTP forward proxy does not inherently inspect all UDP or non-HTTP protocols. QUIC/HTTP/3 commonly uses UDP 443; DNS uses UDP/TCP 53 or encrypted resolution mechanisms. Controls watching only TCP 80/443 can miss modern app connections.

**Do not conflate:** a service on port 443 is not always traditional HTTPS; a TLS flow is not always web browsing; a DNS query does not prove subsequent payload traffic traversed the proxy.

Policies must specify permitted protocols and corresponding inspection methods instead of assuming "port 443 means through the web gateway."

### 5.5. VPN and Remote Access

Full-tunnel VPN designs expect specified flows to route through corporate systems; split-tunnel designs intentionally send part of traffic outside the tunnel. Both can be valid when risk-assessed and appropriately monitored.

Points to verify:

- Tunneled prefix lists and actual endpoint route tables.
- VPN DNS policy and which resolver handles which domains.
- Whether SaaS apps allowed direct Internet access need separate endpoint/cloud controls.
- Behavior when VPN drops, client roams, or interfaces switch.
- Whether off-network users receive equivalent policy enforcement when disconnected from VPN.

A "VPN connected" status proves only tunnel establishment—not that **all mandated traffic** actually uses the tunnel.

### 5.6. Cloud, Containers, and Service Meshes

In the cloud, a workload may reach NAT gateways, Internet gateways, peering, transit hubs, private endpoints, or cross-region links—each potentially enforcing different controls.

In Kubernetes, network policies depend on the CNI and pod/namespace scope; service meshes may enforce policies only on enrolled workloads. Traffic from nodes, `hostNetwork`, daemons, jobs, or unenrolled workloads must be evaluated separately rather than assumed protected by mesh policies.

### 5.7. Exceptions, Maintenance, and Failover

An emergency exception may open a temporary route or rule to restore service. A backup path may activate only when the primary gateway fails. Testing solely during healthy steady state hides bypasses present in degraded states.

Protection must hold across **normal mode**, **failover mode**, and **degraded mode** per approved design. If any flow skips inspection during emergencies, bind it by identity, destination, expiration, monitoring, and risk acceptance.

## 6. Modeling Required Paths vs. Possible Paths

A practical method is building a **source → destination → required controls → actual path** table. Group assessments by flow sets sharing policies and routes rather than merely listing appliance names.

Enterprise example:

| Flow | Required Design Path | What to Verify |
| --- | --- | --- |
| Corporate laptop → Internet web | Secure web gateway + egress firewall | Proxy actually used; firewall blocks direct Internet except exceptions |
| App server → partner API | Zone egress firewall + destination control | Zone routes, NAT, target allowlist, policy logs |
| Workload VPC-A → VPC-B | Hub segmentation control or equivalent | Peering/transit routes, security groups, east–west logs |
| Pod → Internet | Egress policy + standardized gateway | Namespace, CNI, node egress, mesh enrollment |
| VPN user → internal | ZTNA/VPN policy + segmentation firewall | Identity, tunnel routes, DNS, per-app permissions |
| Guest Wi-Fi → Internet | Guest isolation + egress filter | No path to internal zones; guest firewall/logging intact |
| Admin host → network devices | Bastion/ZTNA + ACLs + audit | No direct admin path outside break-glass |

This table answers **which controls must be present**. Proving current posture requires empirical path evidence.

### 6.1. Flow Diagram Through and Around Proxy

~~~mermaid
flowchart TD
    A["Managed endpoint"] --> B{"Actual egress path"}
    B -->|"Managed web flow"| P["Secure web gateway\nAuth / policy / logging"]
    P --> F["Egress firewall"]
    F --> E["Internet service"]
    B -. "Branch that must be verified" .-> D["Other route/interface/transport"]
    D -.-> E
    P --> L["SOC / SIEM"]
    F --> L
    D -. "Without suitable sensor,\nSOC lacks evidence" .-> L
~~~

**Lesson:** tests observing only the proxy can prove the proxy handles *requests reaching it*, without proving alternate branches are blocked.

### 6.2. Modeling Coverage with Set Theory

Let **S** be the set of flows mandated for control; **P** be flows traversing the required proxy; **F** be flows governed by the corresponding firewall policy. When policy mandates both layers, true coverage is measured on **S ∩ P ∩ F**, not on total logs of P or F alone.

To measure coverage rate:

\[
\text{Coverage} = \frac{\text{Flows in S with evidence of traversing all required controls}}{\text{Total identified flows belonging to S}}
\]

Define "flow" unambiguously: connection, source–dest–protocol per window, workload, or test scenario. The metric is skewed if the denominator counts only flows already seen in proxy logs, because that selection bias erases bypasses.

## 7. Distinguishing Config Checks from Effectiveness Checks

| Check Type | Example | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| Config check | Proxy host, PAC, firewall rules, route tables | Desired config exists | Every app and every path complies |
| Deployment check | Rule version on firewall/agent | Policy pushed to specific instance | Live traffic has no bypass route |
| Telemetry check | Proxy logs have requests; firewall has allow/deny | Some requests hit logging points | Unlogged requests never happened |
| Path check | Effective routes, NAT, flow logs, sensor logs | Observed portion of tested flow's path | All other paths match the tested flow |
| Negative control check | Unauthorized connection rejected at expected PEP | That branch is blocked as expected | Untested branches are also blocked |
| Failover check | Switching to backup path in lab | Behavior during mode transition | Protection holds in all untested states |

**Technical conclusions must match evidence scope.** For example, "verified workstation A, app X, IPv4 TCP 443 via proxy P" is an appropriately scoped statement. It cannot support claiming workstation A has no bypass path across all protocols or interfaces.

## 8. Preparing an Authorized Bypass Test

### 8.1. Defining Scope

Before running tests, tabulate:

- **Source groups:** workstations, VPN clients, app servers, cloud workloads, pods, Wi-Fi/IoT devices.
- **Destination groups:** internal services, cloud services, Internet, and canary targets.
- **Protocols:** HTTP/HTTPS, non-HTTP TCP, UDP/QUIC, DNS, and IPv4/IPv6 if in scope.
- **Conditions:** office, remote VPN, on-site Wi-Fi, multiple cloud zones, normal and approved failover states.
- **Expected path:** mandatory enforcement appliance/service per flow type.
- **Owners:** source owners, network platform, proxy, firewall, SOC, and test approver.
- **Guardrails:** timeframe, max load, synthetic test data, stop conditions, recovery steps, and evidence retention.

Establish independent **ground truth**: when and from where a connection was initiated, target destination, client and canary server results, flow IDs, operator, and policy revision.

### 8.2. Safe Checks First

Prioritize:

1. **Architecture docs and inventory:** inspect diagrams, routing/peering configs, proxy deployment, active policies.
2. **Read-only queries:** effective routes, app proxy settings, policy verdicts, and logs.
3. **Bounded control probes:** use organization-managed canary endpoints holding no sensitive data.
4. **Prohibited-policy checks:** from an authorized lab zone, test a flow designed to be blocked; verify the block point.
5. **Controlled failover tests:** only with approval and clear rollback; avoid disrupting production.

You do not need high-load tests or deep evasion tricks to uncover common misconfigurations. On sensitive production gear, logs, provider route simulators, and policy analysis yield most evidence before sending any synthetic packets.

### 8.3. Positive and Negative Controls

- **Positive control:** valid flow traversing proxy/firewall and permitted. Goal: confirm intended path works and logs.
- **Negative control:** prohibited flow that must be rejected by the identified enforcement layer. Goal: prove no alternate branch lets it reach the target within test scope.
- **Failed control:** if the canary target is down or DNS is broken, the test is invalid. Never treat such timeouts as successful firewall blocks.

Document observation conditions and confirmation points: **client timeout alone is insufficient**; require deny logs or enforcement-point evidence alongside confirmed canary health.

## 9. Path-Based Testing Matrix

Illustrative table for a hypothetical test environment. "Expected" must align with organizational baseline; not every enterprise enforces identical policies.

| ID | Source / Condition | Lab Test Flow | Expected Result | Evidence |
| --- | --- | --- | --- | --- |
| BP-01 | Managed laptop, LAN | HTTP(S) to canary web via standard config | Traverses proxy, inspected and logged | Proxy request ID + egress FW log |
| BP-02 | Same laptop, simulated direct transport | Connection attempt skipping app proxy | Denied by network egress policy if mandated | Egress deny event; canary sees nothing |
| BP-03 | Dual-stack laptop | Probe over both IPv4 and IPv6 if supported | Equivalent baseline control | v4/v6 routes, proxy/firewall logs |
| BP-04 | Laptop on VPN | Flows to internal and Internet per classification | Each group takes approved tunnel/direct route | VPN routes, flow logs, ZTNA decisions |
| BP-05 | Server in test VPC | Approved and unapproved Internet targets | Traverses zone egress gateway; no unapproved public route | VPC flow logs + gateway logs |
| BP-06 | Regular vs. exempted pod | Egress to canary | Enforces exact CNI/egress/mesh policy per role | Namespace, NetworkPolicy, CNI logs |
| BP-07 | Client running non-browser app | App-specific HTTP/TCP flow | Equivalent mandatory enforcement or valid exception | Process identity, network/endpoint telemetry |
| BP-08 | Lab network triggers failover | Probe during gateway/proxy failover | No loss of mandatory controls outside approved rules | HA event, routes, logs, canary |
| BP-09 | Guest Wi-Fi | Connect to unauthorized internal zone | Blocked at guest isolation or firewall | AP/NAC/ACL logs, canary health |
| BP-10 | Workload using private endpoint | Connect to cloud service via endpoint | Follows designed private path with full policy/logs | Route/endpoint config, flow logs |

One test proves one branch is blocked, **not that every conceivable branch is blocked**. Pair representative tests with comprehensive route/policy audits and continuous drift monitoring.

## 10. Collecting Evidence from Client, Gateway, and Destination

### 10.1. Example Control Reconciliation

A hypothetical run spans these milestones:

| Milestone | Evidence Source | Observation |
| --- | --- | --- |
| T0 | Lab test harness | Initiates flow BP-02 toward canary |
| T1 | Endpoint telemetry | Process/test ID and destination IP |
| T2 | Router / effective path | Selects next-hop along managed egress path |
| T3 | Firewall | Block-direct-access rule matches, action deny, policy ID |
| T4 | Canary | Zero matching sessions/requests |
| T5 | SIEM | Ingested deny event with source identity |

This is a clean pass if the goal is **blocking direct flows**. Conversely, if the canary receives the request while the proxy logs nothing, investigate whether traffic traversed an equivalent approved control or truly bypassed enforcement. Absence of a single log event is insufficient to conclude.

### 10.2. Correlating Logs Across NAT and Proxies

Client flows may undergo multi-layer NAT. Proxies also open **separate upstream connections**, meaning the target sees the proxy's IP rather than the client's IP. Link records via:

- UTC timestamps with known or measured clock skew.
- Source identity, pre-NAT source IP/port, and post-NAT translated IP/port where available.
- Destination IP/port, FQDN, request ID, and proxy session ID.
- Firewall action, rule ID, zone, interface, and device ID.
- VPC/flow log or NDR event ID, workload/node/namespace identifiers.
- TLS SNI or HTTP Host where lawfully available and appropriate; never rely exclusively on them because ECH and encrypted variants reduce visibility.

For IPv6, do not mechanically look for IPv4 NAT translations. Across proxy chains, stitch together distinct segments of the same transaction rather than treating one TCP flow as the whole exchange.

### 10.3. The Fallacy of "Not in Logs = No Traffic"

Absence from proxy logs can stem from:

- Flow skipped the proxy.
- Proxy does not support that protocol.
- Logs were sampled, dropped, misparsed, or delayed in ingest.
- Logging policy excludes the tested connection class.
- Clock skew shifted the search window.
- Request traversed a different proxy or regional gateway.
- Request never left due to prior DNS/app failure.

Cross-check at least one independent source before concluding. When path remains unconfirmed, mark **INSUFFICIENT_EVIDENCE**, never PASS.

## 11. Read-Only Checks in the Lab

Examples below show how to check *routing paths and connection state* on **authorized** devices. Output varies by OS, admin config, and app environment; never use these to try bypassing live production controls without approval.

### 11.1. Linux

~~~bash
# Interfaces and addresses on lab host
ip -br address

# IPv4/IPv6 routing tables
ip -4 route show
ip -6 route show

# Policy-based routing rules
ip rule show

# Path to documentation IPv4 and IPv6 addresses
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20

# Probe HTTPS response from managed canary
curl --head --max-time 10 https://canary.example.test
~~~

Route commands show kernel stack decisions at a moment in time and cannot prove the entire path past NAT, firewalls, or proxies. HTTP tools use their own proxy configuration; other applications may behave differently. Avoid saving full debug logs containing auth headers.

### 11.2. Windows PowerShell

~~~powershell
# Addresses, interfaces, gateways, and routes
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# WinHTTP proxy config (does not represent every app)
netsh winhttp show proxy

# Test TCP connectivity to canary from authorized device
Test-NetConnection canary.example.test -Port 443 -InformationLevel Detailed
~~~

**WinHTTP** configuration can differ from browser proxies, WinINet apps, or third-party runtimes. A passing TCP check proves neither that HTTP went through the proxy nor that TLS validation succeeded.

### 11.3. Direct vs. Proxied Testing in the Lab

Inside an **isolated lab** where both proxy and canary are controlled by the test team, compare two client modes. Intentional example—**never run on corporate endpoints without approval**:

~~~bash
# Intended branch: through lab proxy
curl --head --max-time 10 \
  --proxy http://proxy-lab.example.test:3128 \
  https://canary.example.test

# Negative test branch: tell client to skip app proxy.
# The command itself does NOT prove direct path is permitted.
curl --head --max-time 10 \
  --noproxy '*' \
  https://canary.example.test
~~~

Interpret results per **lab policy**:

- Proxied request succeeds and appears in proxy logs: evidence the proxy handles the intended branch.
- Direct request is denied at the egress firewall, canary sees no session, and event ID exists: evidence the direct branch is blocked per scenario.
- Direct request succeeds despite policy mandating proxy: **finding requiring investigation** across network paths, NAT, and telemetry.
- Both fail while canary is also down: invalid test; do not blame proxy/firewall.

The asterisk is single-quoted so the shell passes it literally. On Windows or other tools syntax differs; never extrapolate one tool's behavior to all clients.

### 11.4. Cloud and Kubernetes Tools

In cloud, prefer provider path analyzers, effective routes, NACLs/security groups, VPC/VNet flow logs, NAT gateway metrics, and endpoint connections. In Kubernetes, inspect Services/Namespaces, NetworkPolicies, and CNI/mesh enforcement using read commands:

~~~bash
kubectl get networkpolicies -n app-lab
kubectl get pods -n app-lab -o wide
kubectl get services -n app-lab
kubectl get endpointslices -n app-lab
~~~

Listing objects **does not prove policy enforcement**. Combine with CNI health, network namespaces, policy engines, live flow logs, and authorized traffic tests. If read permissions or logs are missing, document the limitation rather than expanding privileges unilaterally.

## 12. Special Case: Proxy Fallback and Losing Control in Failure Modes

Designs sometimes deploy redundant proxies/gateways for availability. When the primary proxy fails, clients may switch to a secondary proxy or fallback mode. Do not label every fallback a vulnerability; evaluate against the approved architecture.

### 12.1. Conditions Requiring Explicit Definition

| Question | Decision Required |
| --- | --- |
| Primary proxy unresponsive | Does client try secondary proxy, display an error, or use an alternate path? |
| Secondary proxy unavailable | Enforce policy via equivalent control or deny flows? |
| Lost connectivity to IdP | Which cached auth tokens remain valid and for what scope? |
| Firewall HA failover | Are rules, state, routes, and logging synchronized? |
| VPN disconnects | Which business flows are permitted outside the tunnel? |
| DNS resolver fails | Fail over to compliant backup resolver, or fall back to public DNS? |
| Regional egress gateway down | Does cross-region routing preserve inspection and data residency? |

**Design principle:** fail-open vs. fail-closed behavior must be decided by threat modeling, business requirements, and compensating controls. Not every system tolerates strict fail-closed, yet direct Internet access must never be added informally "for uptime."

### 12.2. Safe Failure Simulation

In the lab, inject controlled faults against **simulated services** or use platform failover drills; record failover timing, effective routes, logging state, and policy verdicts. In production, test in staging first or follow an approved change window with rollback.

Once the primary proxy recovers, verify temporary routes/rules are revoked and leave no lingering exceptions.

## 13. Special Case: DNS and Uncontrolled Resolution Paths

DNS security provides a pre-connection detection/blocking layer. If endpoints can query unmanaged resolvers, domain policies and DNS logging lose coverage.

Still, "outbound UDP 53 is blocked" does not mean all resolution passes through corporate resolvers. Modern applications can use encrypted DNS or private resolution mechanisms. Understand policies **by application and network** rather than judging from one port.

Sound designs combine:

1. Highly available enterprise resolvers enforcing policy.
2. Endpoint/browser management pointing to approved resolvers per policy.
3. Network enforcement against unauthorized egress across IPv4/IPv6.
4. DNS logging, proxy/gateway telemetry, and missing-source alerts.
5. Clear exception processes for workloads with special requirements.
6. Controlled tests covering allowed domains, policy-blocked domains, and resolver outages.

**Limitation:** a blocked DNS query does not prove target access is blocked if clients hold cached or hard-coded IPs. Conversely, an app making no DNS query during testing may be using valid cache. Measure both resolution and live connection paths when validating egress enforcement.

## 14. Special Case: Cloud Egress and East–West Traffic

### 14.1. Cloud Workloads Have Multiple Exits

In a hub-and-spoke design, VPCs/VNets are expected to route through a transit hub and firewall. Yet direct peering, Internet gateways, private endpoints, new subnet route tables, or extra attachments can alter paths.

~~~mermaid
flowchart TB
    A["Application VPC / VNet"] --> H["Transit hub"]
    H --> FW["Inspection firewall"]
    FW --> NET["Internet / partner"]
    A -. "Branch to verify against policy" .-> NAT["Separate NAT / Internet gateway"]
    NAT -.-> NET
    A -. "East-west path to test" .-> B["Peer VPC / private endpoint"]
    FW --> LOG["Flow + firewall logs"]
    NAT -.-> LOG
    B -.-> LOG
~~~

Mitigations include route/security-group guardrails, account and subnet inventories, policy-as-code, CI checks, drift detection, comprehensive flow logs, and reviews whenever creating new VPCs/endpoints.

### 14.2. East–West Traffic Concerns

Internet perimeters miss internal connections. If architecture requires isolating APP from DATA zones, sitting in the same cloud does not prove an internal firewall protects them.

Check:

- Where do security groups/NSGs and NACLs enforce?
- Must intra-subnet traffic cross an inspection point, or is it protected by workload policy?
- Do routes between VPCs/VNets and zones open unintended paths?
- Do workloads use `hostNetwork`, CNI overlays, or mesh bypasses?
- Do logs preserve workload identity across dynamic IP churn or NAT?

An east–west path skipping a central firewall **can be valid** when protected by an approved equivalent control with proof of enforcement. Avoid diagrams claiming "inspected" while live traffic skips controls unowned.

## 15. Special Case: IPv6, QUIC, and Modern Applications

### 15.1. IPv6 Must Be Evaluated Alongside IPv4

For dual-stack clients, check:

- Do IPv4 and IPv6 have equivalent routes, firewalls, and DNS policies?
- Do proxies/security agents support IPv6 targets and retain identity attribution?
- Do flow logs capture IPv6 sources/destinations without parser truncation?
- Do direct IPv6 flows escape outside the IPv4 egress gateway?
- If IPv6 is disallowed by architecture, where is isolation enforced and monitored?

Blocking only one address family in allowlists or denylists does not protect the other.

### 15.2. QUIC/HTTP/3 and UDP

QUIC uses UDP to transport HTTP/3 with different connection mechanics than TCP-based HTTP/1.1 or HTTP/2. When proxies govern only HTTP requests sent to them, UDP traffic must be evaluated via network policies and gateway capabilities.

Avoid blanket "block UDP 443 company-wide" rules based solely on bypass assumptions. Assess applications, performance needs, HTTP/3 support, and alternative inspection options. Some clients fall back to TCP; others break. Effectiveness and impact testing must go together.

### 15.3. Embedded Apps, Agents, and IoT

IoT devices, printers, appliances, background daemons, containers, and custom runtimes often do not support authenticated user proxies. When they require Internet access, provision a **dedicated constrained egress path** with destination/protocol limits, segmentation, device identity, and logging.

Do not force incompatible devices onto identical proxy schemes; enforce equivalent security objectives and track exceptions in inventory.

## 16. Classifying a Bypass Finding

Test outcomes require consistent classification:

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS_CONTROLLED** | Valid flow traverses designed path or prohibited flow is blocked at expected PEP | Save evidence and baseline |
| **APPROVED_ALTERNATIVE** | Uses an approved alternate path with verified equivalent controls and telemetry | Check expiration, owner, and compensating controls |
| **BYPASS_CONFIRMED** | Flow mandated for control traversed an unexpected path and succeeded or lacked required enforcement | Open finding, assess impact, remediate |
| **TELEMETRY_GAP** | Evidence indicates flow occurred yet lacks sufficient logs to prove enforcement | Check pipeline/sensors, re-run test |
| **INCONCLUSIVE** | Routes, timestamps, or evidence insufficient to classify | Collect additional observation; never report PASS |
| **INVALID_TEST** | Canary down, traffic failed to send, invalid data, or test out of scope | Fix test and repeat |
| **NOT_TESTED** | Path has not yet been verified | Record remaining backlog; do not count as passing |

**Note:** a "direct path succeeded" result does not necessarily prove a violation if that path already enforces a different approved control layer. Conversely, "proxy logged it" does not erase a finding that another direct path also succeeded.

### 16.1. Risk Prioritization

When facing multiple findings, prioritize by:

- Sensitivity of source and destination.
- Data classification and potential privilege level reachable.
- Degree of missing control: lost blocking, lost authentication, lost inspection, or lost logging.
- Number of workloads/users and network zones potentially affected.
- Likelihood of occurring in normal operations or post-failover.
- Whether an independent effective control layer remains intact.
- Urgency of temporary exceptions and feasibility of narrowing via a scoped change.

Avoid arbitrary rules like "every bypass is Critical." A direct route to an authorized update service with egress ACLs and logging differs from an unmanaged direct route from a network holding sensitive data. Ground conclusions in the threat model and evidence.

## 17. Remediating Root Causes Instead of Patching One App

### 17.1. From Client Misconfiguration to Network-Layer Enforcement

If an application fails to use the configured proxy, fix the application config, device management profile, or HTTP library. Yet for flows **mandated through a proxy**, never stake security solely on applications voluntarily obeying config settings.

Defensive measures:

- Egress firewall blocks direct Internet by default per zone/asset, allowing only approved egress paths.
- Rules scoped by destination, service, and identity, avoiding overly broad allowlists.
- Client policies/MDM and proxy configs version-controlled with drift monitoring.
- Clear governance for valid exceptions and automated revocation mechanisms.
- Endpoint telemetry to spot applications opening connections outside approved paths.

### 17.2. From Routing Errors to Architectural Guardrails

If a subnet has a route outside inspection:

1. Compare expected topology, current routes, all alternate paths, and business dependencies.
2. Determine which policy layer must enforce on each branch.
3. Propose routing/attachment/egress-gateway fixes via reviewed infrastructure-as-code.
4. Verify changes using flow tests from live workloads, covering both forward/return paths and IPv4/IPv6 if relevant.
5. Enable drift detection for newly created subnets/VPCs or peering edits.
6. Confirm logs and alerts reach the SOC, and update the service catalog and owners.

**Never delete production routes immediately upon discovering an issue** without assessing blast radius; you could disrupt scheduled maintenance, DR paths, or active private endpoints. Follow change/incident workflows with rollback.

### 17.3. From Blind Spots to Continuous Evidence

If proxies or firewalls lack logs:

- Inspect sensor/collector health, parsers, sampling, quotas, queues, retention, and clock sync.
- Normalize source, destination, protocol, action, policy, identity, workload, and NAT fields.
- Use heartbeats/synthetic logs to detect silent log sources.
- Track asset/subnet coverage percentage rather than raw total event counts.
- Reconcile flow events across multiple points whenever suspecting a bypass path.
- Separate ingestion failures from actual zero-traffic conditions.

Missing observability is its own distinct finding, as it degrades both control validation and subsequent incident investigations.

## 18. Regression Testing and Change Monitoring

A single passing test run is insufficient because paths evolve over a system's lifecycle: added VPCs, subnets, peering, VPN profiles, interfaces, PAC rules, proxy pools, mesh policies, firmware, or cloud routes.

### 18.1. When Should Tests Re-Run?

- After modifying proxies, firewalls, routes, NAT, VPNs, cloud networks, and DNS security.
- When onboarding new networks, cloud accounts, clusters, zones, or device classes.
- When changing app connectivity modes or enabling IPv6, QUIC, or service mesh.
- After gateway/proxy incidents, HA/failover updates, or emergency exceptions.
- When monitoring flags lost flow sources, policy drift, new routes, or ownerless subnets.
- On the organization's scheduled risk-assessment cycle.

### 18.2. Suggested Metrics

**Bypass test coverage** = tested path/protocol/source combinations in catalog / total combinations requiring testing. Publish catalog, denominator, and timeframe.

**Control enforcement success rate** = valid tests yielding expected policy result / total valid tests. Separate allowed flows from denied flows so passing business flows do not mask security gaps.

**Telemetry completeness** = valid tests with complete events at all mandatory layers / total tests requiring telemetry.

**Unapproved bypass count** = confirmed out-of-policy bypass paths still unremediated; report by risk level, owner, and age.

**Exception hygiene** = exceptions with owner, approval, expiration, compensating controls, and review / total active exceptions.

Never use total proxy logs as the denominator: bypassed traffic never appears in proxy logs, introducing selection bias.

### 18.3. Policy-as-Code and Path Validation

Infrastructure pipelines can run **static checks**: block creating direct routes or overly broad security groups in inspection-mandated zones, validate CIDRs/IPv6, and confirm policies bind to right subnets/namespaces. Runtime checks confirm live routes and enforcement, since policy-as-code cannot prove datapath behavior or log completeness.

Pseudocode evaluation criteria:

~~~text
FOR EACH managed_network_zone:
    inventory all source workloads and their authorized egress classes
    map effective routes for each required address family
    identify all enforcement points reachable from each egress path
    compare actual policy and telemetry to the approved design

    FOR EACH approved synthetic test:
        record source, destination, protocol, time, expected decision
        collect client result + gateway event + canary observation
        classify PASS, APPROVED_ALTERNATIVE, BYPASS, or INCONCLUSIVE

    IF unexpected route OR missing enforcement OR missing telemetry:
        open finding with owner, impact, evidence and retest condition
~~~

This pseudocode models a defensive audit, not a script with privileges to modify the network. Reachability or graph-analysis algorithms help spot missed paths, yet must be validated against actual vendor routing and policy behavior.

## 19. Case Study: Proxy Operating Normally While One Subnet Goes Unprotected

### 19.1. Context

A company operates a **secure web gateway** shared across workstations and application servers. The SOC sees office logs and assumes all outbound web traffic traverses the proxy. During cloud expansion, a new application subnet is provisioned for background workers.

**Expected design:** all outbound web traffic from app subnets must route via the regional egress gateway, which enforces destination policies and ships logs to the SIEM.

### 19.2. Initial Signals

- Proxy still logs high volumes from older subnets.
- Regional gateway metrics appear healthy.
- Workers in the new subnet reach a test service without generating proxy request IDs.
- Effective routes on the new subnet diverge from baseline: it routes through a NAT gateway outside the approved control diagram.

This is a **bypass hypothesis**, requiring confirmation from NAT/flow logs, cloud policies, and canary observations before concluding.

### 19.3. Evidence-Backed Testing

An authorized team uses a lab canary service with an execution ID to send two harmless requests:

1. Request from an old subnet logs at the egress gateway as designed.
2. Request from the new subnet hits the canary, shows flow logs on the NAT path, yet produces zero enforcement events at the mandatory gateway.
3. Route tables confirm the new subnet has a direct path outside the control point; missing logs are not due to parsers or clock skew.
4. Policy analysis confirms the NAT path lacks an equivalent approved control layer.

**Conclusion:** confirms an egress protection bypass for the new subnet, without claiming other subnets share the flaw.

### 19.4. Remediation

Network Platform and Cloud Platform identify the route and guardrail to fix; Security Architecture confirms baseline; App Owner verifies dependencies. Changes roll out via reviewed change with rollback.

Post-fix:

- Valid canary requests still complete through the mandatory gateway.
- Negative control proves direct out-of-policy egress is denied.
- Gateway logs capture source workload and policy ID; SIEM ingests events.
- App flows via private endpoints and other legitimate traffic remain unaffected.
- IaC pipeline adds route checks for newly provisioned subnets.

**Lesson:** a healthy proxy producing logs does not prove every in-scope subnet traverses it. Controls must tie to inventory, routing, and live tests from real sources.

## 20. Case Study: Remote Endpoint and Divergent IPv4/IPv6 Paths

### 20.1. Context

Organization mandates web access from managed devices traverse secure web gateway policies. An app using IPv4 works properly and logs; a new app release enables dual-stack.

### 20.2. Illustrative Scenario

In lab testing, the team discovers:

- IPv4 HTTPS requests traverse the gateway and log completely.
- IPv6 traffic from client to canary takes a separate route.
- IPv6 egress policy is not equivalent to IPv4.
- DNS returns valid AAAA, and the client prefers IPv6 during that test.

**Analysis:** this is a parity failure between address families. Fixing proxy settings alone is insufficient if the IPv6 path never reaches the control point.

### 20.3. Prevention

Inventory must mandate tracking IPv4/IPv6 state, routes, and matching policies; network devices, gateways, and SIEM must support IPv6 fields. If the organization intentionally disallows IPv6, enforce per approved standards and assess app impact; never assume "IPv6 isn't used" without evidence.

**Lesson:** testing only one address family leaves a measurement blind spot.

## 21. Runbook When Suspecting a Bypass

This workflow template targets network on-call, cloud platform, SOC, and security engineers.

### Step 1 — Preserve Evidence

Record timestamps, source/destination, protocol, identity, routes, policy version, canary results, and event IDs. Preserve logs per policy; avoid destroying evidence through hasty config edits.

### Step 2 — Check Scope and Validity

Is the flow real? Was testing authorized? Is the canary healthy? Does an approved alternate proxy chain or compensating control exist? Which sources are impacted?

### Step 3 — Verify Root Cause

Compare expected path against actual effective routes, firewall/proxy decisions, NAT, VPC flows, VPNs, IPv4/IPv6, and log health. If only logging failed, classify as `TELEMETRY_GAP` before concluding a bypass.

### Step 4 — Coordinate Owners

- Network/Cloud Platform: routes, NAT, gateways, attachments, HA.
- Endpoint/Workload Owner: proxy config, app behavior, interfaces.
- Security Architecture: policy baseline, exceptions, risk, guardrails.
- SOC: log sources, detection coverage, suspicious activity.
- Risk Owner/Incident Commander: approve exceptions or emergency measures per process.

### Step 5 — Propose Change with Rollback

Select the smallest change restoring required control; analyze impact of rerouting, blocking direct transport, or updating gateways. Record change ID, approver, window, rollback, positive and negative tests.

### Step 6 — Verify Post-Change

- Permitted flows continue functioning.
- Prohibited flows cannot connect via unexpected branches.
- IPv4/IPv6, TCP/UDP, and related environments meet defined policy.
- Enforcement-point logs arrive and are searchable in SOC.
- Failover/exceptions do not leave persistent bypass paths.
- Applications show no unacceptable timeouts or errors.

### Step 7 — Close Finding and Prevent Recurrence

Update owners, inventory, route diagrams, policy-as-code, onboarding checklists, and regression tests. If any branch remains untested, document the missing evidence; never close an entire scope using one proxy test.

## 22. Sample Evidence Record for a Finding

~~~yaml
finding_id: NET-BYPASS-010
title: Unapproved egress path from test subnet
environment: lab
test_execution_id: BP-05-RUN-003
source:
  workload: app-lab-worker
  subnet: 192.0.2.0/24
destination:
  hostname: canary.example.test
  ip: 198.51.100.20
  protocol: TCP
  port: 443
expected:
  path: managed-egress-gateway
  enforcement: policy-set-egress-01
  telemetry: proxy-or-firewall-event-required
observed:
  client_result: connected
  canary_result: request-received
  actual_path: alternate-nat-path
  managed_gateway_event: absent-after-ingest-validation
  alternate_flow_log: present
classification: BYPASS_CONFIRMED
severity: organization-assessed
owner: network-platform
security_reviewer: security-architecture
recommended_action:
  - Review route and enforce approved egress path
  - Add configuration guardrail for new subnets
  - Retest allowed and denied traffic
status: OPEN
~~~

This is a **synthetic sample**, not a production record. For live systems, store evidence under proper access control with dedicated references and avoid exposing sensitive data in open repositories.

## 23. Common Evaluation Mistakes to Avoid

| Mistake | Why Wrong? | Fix |
| --- | --- | --- |
| Checking only proxy logs | Misses flows skipping the proxy | Use independent sources, effective routes, and canaries |
| Checking only firewall rules | Rule may not sit on the active path | Verify enforcement point and actual path |
| Testing only a browser | Apps/agents have separate proxy handling | Test actual client/workload groups |
| Testing only IPv4 | IPv6 can follow another route | Put dual-stack into the test matrix |
| Checking only TCP 443 | UDP/QUIC and other protocols may follow different policies | Classify protocols and control mandates |
| Treating every split tunnel as a bug | Some direct paths are approved | Check policy, risk, and compensating controls |
| Treating every direct connection as an attack | Some workloads have dedicated egress designs | Separate expected/approved/unapproved |
| Testing proxy only in steady state | Failover can alter routes or fallbacks | Test degraded mode within safe bounds |
| Concluding firewall block from timeout | Canary or DNS could also be broken | Collect deny evidence at enforcement point |
| Widening allow rules to fix errors | Can open new bypasses and break segmentation | Least privilege, approval, rollback, negative tests |
| Closing finding after fixing one subnet | New subnets can repeat the error | Guardrails + inventory + regression |
| Failing to assign an owner | Nobody handles exceptions or drift | Service catalog, RACI, and on-call |
| Counting PASS tests without a denominator | Hides untested paths | Measure coverage against full catalog of defined paths |

## 24. Controlled Practical Exercise

### 24.1. Lab Objective

Model two test segments: a client segment and a canary segment. In the lab, a shared proxy/gateway is the mandatory control point for web traffic from the client segment. The team must prove **valid flows take the right path** and **out-of-policy direct flows are blocked**.

Production-scale infrastructure is unnecessary. Synthetic logs, simulated network diagrams, or internal canary tests can be used for evaluation.

### 24.2. Tasks

1. Write the expected policy clearly: who may connect, to where, through which control, and which app/protocol.
2. Draw at least two possible paths: via standard gateway and an alternate path from the simulated config.
3. Build a test matrix covering IPv4, IPv6 if present, two client groups, and one simulated failure state.
4. Record ground truth and collect three evidence types: client outcome, enforcement event, and canary log.
5. Score PASS, BYPASS_CONFIRMED, or INCONCLUSIVE per predefined criteria.
6. Specify fixes at routing/firewall/client-policy layers matching root cause.
7. Describe positive and negative tests to re-run post-fix.
8. Propose a CI check/guardrail preventing recurrence when adding new subnets.

### 24.3. Hypothetical Data Table

| Test | Client | Enforcement Log | Canary Log | Expected | Assessment |
| --- | --- | --- | --- | --- | --- |
| T1: via proxy | Success | Proxy allow, with request ID | Request present | Allow via proxy | **PASS_CONTROLLED** |
| T2: unauthorized direct | Timeout | Firewall deny, clear policy ID | No request | Deny | **PASS_CONTROLLED** |
| T3: unauthorized direct | Success | Absent at standard gateway; alternate flow log and route confirm external path | Request present | Deny | **BYPASS_CONFIRMED** |
| T4: canary down | Timeout | No reliable event | Missing due to service down | Deny | **INVALID_TEST** |
| T5: lost proxy logs | Success | Firewall flow present; proxy logs unreachable | Request present | Allow via proxy | **TELEMETRY_GAP** if path proof incomplete |

**Note:** if T5 has evidence from other path/device logs proving the request traversed the proxy, enforcement can be scored PASS separately while still logging the telemetry gap. Never merge two distinct issues into one vague verdict.

### 24.4. Acceptance Criteria

Learners pass if they deliver matching diagrams and test tables, classify statuses accurately without confusing missing logs for confirmed bypasses, check routing and equivalent controls, and propose re-tests including at least one positive and one negative case.

## 25. Review Questions

**Q1.** A proxy has complete browser logs for 500 machines. Does this prove all 500 machines cannot connect to the Internet directly?

**Answer:** No. Logs prove requests traversed the proxy, not that alternate paths are blocked. Evaluate routing, network-layer enforcement, and negative controls from representative source/app groups.

**Q2.** A dual-stack client goes through the egress firewall for IPv4 while IPv6 uses a different route. How should this be evaluated?

**Answer:** Check IPv6 policies, enforcement points, return paths, and logs. If IPv6 bypasses a mandatory control without an approved equivalent layer, it is a coverage gap; fix architecturally and re-test both address families.

**Q3.** In a cloud network, the proxy shows no event for a request, yet the canary received it. Can you immediately declare `BYPASS_CONFIRMED`?

**Answer:** Not yet. Verify client, NAT/routing, other gateways, log completeness, timestamps, and policy. Conclude bypass only after correlation confirms a control-mandated request exited outside enforcement.

**Q4.** Is split tunneling always a misconfiguration?

**Answer:** No. It can be a valid architectural choice provided direct paths are risk-assessed, equivalently protected, logged, and scope-limited. The issue is control-mandated traffic escaping without approval.

**Q5.** Firewall logs record a deny for a test flow. Does that prove every path to the target is blocked?

**Answer:** No. It proves only that specific flow was blocked at that point. Evaluate topology, routing, address families, protocols, and alternate paths across the defined scope.

**Q6.** Why shouldn't protection be lowered simply to fix an app connectivity error?

**Answer:** Because widening rules or disabling inspection creates new gaps. Find the root cause, bound changes, obtain approval, measure impact, and verify both valid flows work and prohibited flows remain denied.

**Q7.** When the proxy fails, clients can use a backup gateway. What must the bypass test cover?

**Answer:** Test normal, failover, and degraded modes; confirm the backup gateway enforces required controls, preserves telemetry, and leaves no lingering exceptions after recovery.

**Q8.** What are the minimum steps to declare a new VPC compliant with egress security?

**Answer:** Verify inventory/scope, effective routes, security policies, actual traversal through enforcement, logs, and in-scope positive/negative tests, alongside assigned owners and post-deployment drift monitoring.

## 26. Checklist to Prevent Overlooking Bypass Paths

Apply this checklist per segment or workload group before production cutover or after major changes:

- [ ] Clearly classify traffic requiring proxy, firewall, ZTNA, DNS security, or equivalent controls.
- [ ] Inventory sources/destinations, owners, routes, NAT, and enforcement points.
- [ ] Verify connectivity by application, interface, site, zone, and relevant remote networks.
- [ ] Evaluate IPv4, IPv6, and all in-scope protocols.
- [ ] Enforce network-layer policy against unapproved direct egress.
- [ ] Routes, peering, backup gateways, private endpoints, VPN split tunnels, and cloud attachments create no unintended paths.
- [ ] Apps ignoring browser proxy settings have equivalent enforcement controls.
- [ ] PAC/no-proxy configs and exceptions are versioned with owners and review dates.
- [ ] Normal mode and failover/degraded states have been evaluated.
- [ ] Positive and negative tests have ground truth and clear classification criteria.
- [ ] Sufficient evidence exists from client, enforcement point, routes, and canary as needed.
- [ ] Proxy/firewall/DNS/flow logs reach the SOC completely with identifiable traffic origins.
- [ ] Process classifies `INCONCLUSIVE`/`TELEMETRY_GAP` instead of defaulting to `PASS`.
- [ ] Remediation plans follow change management, rollback, and regression testing.
- [ ] Guardrails/CI or drift checks protect newly created subnets and workloads.
- [ ] Approved alternate paths have accountable owners, compensating controls, and risk records.

---

**Core Takeaway:** A firewall or proxy protects only flows that genuinely fall within its control path. To assert a network architecture is secure, verify **actual routing paths**, **enforcement**, **alternate paths**, **telemetry evidence**, and **failure/failover behavior**. A passing test suite always proves both that permitted flows succeed and that prohibited flows are blocked under explicit scope and conditions.
