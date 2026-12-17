# Inspecting Multi-Homed Hosts and Source Address Selection

A computer with both Ethernet and Wi-Fi, a server with two NICs, a laptop connected to a VPN, or a container with multiple interfaces can reach the same destination along different paths. When a request reports `Connection timed out`, operators often check the domain name and destination port, yet overlook a critical question: **which interface did the OS send the packet out of, and which source IP address did it select?** The destination host or firewall might accept packets coming from the management network while rejecting packets sourced from the guest network; the return path may also differ from the outbound path.

This lesson belongs to the **IP Configuration** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to understand route, interface, and source address selection rules on multi-homed hosts; measure at the right spots to separate IP, routing, DNS, TCP, TLS, and HTTP failures; and finally confirm the cause with packet captures and logs instead of tweaking metrics or disabling firewalls by guesswork.

## 1. A Packet Has at Least Three Addresses Worth Checking

Suppose a workstation has two connections:

~~~text
                                     corporate internal network
                                    10.10.10.0/24
Workstation                   eth0  10.10.10.20/24
    ├───────────────────────────────────► Gateway 10.10.10.1
    │                                         │
    │                                         └──► API 10.20.30.40:443
    │
    │                               Wi-Fi / Internet-facing network
    └────────────────────────────── wlan0 172.16.50.20/24
                                          │
                                          └──► Gateway 172.16.50.1
                                                    │
                                                    └──► Internet
~~~

To send a request to API `10.20.30.40:443`, the operating system must decide:

1. **Destination address:** which IP is actually chosen after the application resolves the hostname (possibly IPv4 or IPv6)?
2. **Path and egress interface:** which route matches the destination; which gateway is the next hop; is the egress interface `eth0` or `wlan0`?
3. **Source IP address:** which IP is placed in the packet before any NAT; did the application explicitly bind to an IP/interface?

These three decisions are related but **not identical**. A device having two IPs does not mean both IPs are used in rotation. Interface, source address, and gateway can be decided by OS defaults, routing policy, application configuration, or network namespace. The original source IP may also be altered by **SNAT/NAT** on the machine or gateway before reaching the server.

> **Diagnostic rule:** record **destination IP + source IP + egress interface + route/next hop** for the exact failing transaction. Knowing only "the machine can ping the network" or "the NIC is up" is insufficient.

## 2. Why Does the Machine Pick That Path?

### 2.1. Route Lookup Usually Precedes Default Source Selection

In typical operation, the kernel performs a route lookup based on the destination address, routing rules, and socket metadata. Among routes in the same table, **longest-prefix match** normally takes precedence over broader routes:

| IPv4 Route | Coverage | Precedence When Target Is `10.20.30.40` |
| --- | --- | --- |
| `10.20.30.40/32` | Single host | Most specific, if present in the active lookup table |
| `10.20.30.0/24` | Subnet containing target | More specific than `/16` and default |
| `10.20.0.0/16` | Larger network | Used if no more specific route exists in the applicable route set |
| `0.0.0.0/0` | IPv4 default route | Used only when no more specific matching route applies |

**Metric does not override prefix matching.** In a standard routing table, a `10.20.30.0/24` route with a higher metric is still more specific than a default route with a lower metric. Among equivalent routes, metrics/priorities, interface states, and OS rules determine the winner. On Linux, multiple **routing tables** and `ip rule` (policy routing) can exist; rules can choose different tables by source IP, firewall mark, interface, or other attributes. Therefore never draw conclusions from a single default route line alone.

### 2.2. The Default Source Address Is Not Necessarily the "First" IP

If the application does not specify a source address, the OS typically selects an address matching the **resolved route/interface**, address validity, scope, and address-selection policy. For example, a Linux route attribute `src 10.10.10.20` hints at the preferred source address for flows using that route; this is not a rule forcing every app to use that IP if the app explicitly bound a source.

For IPv6, source address selection is also governed by scope, tentative/deprecated state, OS address policies, and rules corresponding to **RFC 6724**. Temporary/privacy addresses may be preferred in some configurations, whereas server applications need stable addresses for listening or ACL registration. Do not assume IPv6 will always choose one fixed address merely because the interface has a global address.

For both address families, **an application can override the outcome** by binding its socket to a specific source address or interface, using a proxy/VPN, or selecting a different destination IP. Thus checking the default route is only the starting point; compare it against the live connection session.

### 2.3. Example Address Table: One Host, Two Networks, Two Target Types

Suppose a Linux host has the following setup (illustrative learning numbers, not captured from a live device):

~~~text
eth0:  10.10.10.20/24        (internal)
wlan0: 172.16.50.20/24       (Internet network)

10.10.10.0/24 dev eth0  proto kernel scope link src 10.10.10.20
10.20.30.0/24 via 10.10.10.1 dev eth0  src 10.10.10.20
172.16.50.0/24 dev wlan0 proto kernel scope link src 172.16.50.20
default via 172.16.50.1 dev wlan0 metric 50
~~~

| Target | Expected Route | Likely Default Source IP | Meaning |
| --- | --- | --- | --- |
| `10.20.30.40` | `10.20.30.0/24` via `eth0`, gateway `10.10.10.1` | `10.10.10.20` | Reaches internal API via specific route |
| `203.0.113.10` | Default route via `wlan0`, gateway `172.16.50.1` | `172.16.50.20` | Reaches public target via Internet route |

`203.0.113.10` belongs to a documentation address block, **not a real Internet server**; use it only as a route-lookup example or replace it with an authorized target IP. If the route to `10.20.30.0/24` disappears, packets to the API can fall back to the Wi-Fi default route, causing timeouts or ACL drops even though the IP addresses on both NICs remain intact.

## 3. Linux Diagnostics: Inspecting Routes and Sources with Evidence

Execute commands from the **exact machine or network namespace where the error occurs**. Do not inspect a physical host's config to deduce a container's or pod's config if they sit in different namespaces.

~~~bash
# View all interfaces and addresses (including multiple addresses per interface):
ip -br link
ip -4 addr show
ip -6 addr show

# View IPv4 and IPv6 routes visible in the main table:
ip -4 route show
ip -6 route show

# View policy routing and all related tables:
ip rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all
~~~

Read these fields in the output:

- **`dev`:** egress interface.
- **`via`:** next hop if routed through a gateway; on-link routes may show only `dev`.
- **`src`:** preferred source address on the route when the kernel chooses automatically, if set.
- **`metric`:** priority among eligible routes under OS rules.
- **`table` / `ip rule`:** different processes or packets may consult different routing tables.
- **`scope`, `proto`:** clarify route type and origin, though they do not prove packets actually reached the next hop.

### 3.1. Inspecting the Routing Decision for the Exact Destination IP

~~~bash
# Inspect expected route and source to internal API:
ip -4 route get 10.20.30.40

# Inspect expected route to illustrative external address:
ip -4 route get 203.0.113.10

# Test a hypothetical question: if flow has source 172.16.50.20, what happens to the route?
ip -4 route get 10.20.30.40 from 172.16.50.20

# For IPv6, use RFC 3849 documentation range for illustration:
ip -6 route get 2001:db8:20::40
~~~

**Hypothetical** output for the first command:

~~~text
10.20.30.40 via 10.10.10.1 dev eth0 src 10.10.10.20 uid 1000
~~~

This states that **under the lookup's conditions**, the kernel plans to use `eth0`, next hop `10.10.10.1`, and source IP `10.10.10.20`. It does not prove switches, firewalls, or the destination server received packets; nor does it guarantee an application using `SO_BINDTODEVICE`, socket bind, `fwmark`, VRF, or a proxy follows the unconditioned lookup.

The `from` parameter simulates a route lookup **with a specified source address**; it does not actually emit packets and does not change an application's source IP. If `from` yields a different interface than a plain lookup, investigate source rules/routing tables. If policy routing depends on port, mark, interface, VRF, or user, reproduce the relevant attributes or cross-check with packet captures, because a plain `route get` cannot simulate every socket condition.

### 3.2. Inspecting Live TCP Connections and Addresses Actually Used

~~~bash
# While the app holds an active TCP session, view local IP:port and remote IP:port:
ss -tn

# Also inspect TCP states, timers, and processes with sufficient privileges:
ss -ntp

# View listening TCP ports by bound address:
ss -ltn
~~~

Example (illustrative):

~~~text
ESTAB 0 0 10.10.10.20:46218 10.20.30.40:443
~~~

The left address is the **local socket address**; this is stronger evidence of the source IP a TCP socket uses than simply listing IPs on an interface. Still, if NAT happens downstream of the socket or at a gateway, the IP observed by the server may differ. A socket `0.0.0.0:443` in **LISTEN** state means a service is listening on wildcard IPv4, not that clients go out to the Internet as `0.0.0.0`.

## 4. Using Controlled Measurements to Confirm Source and Path

Once you know the target API, measure **exact hostname/URL, calling source, timestamp, TCP port, and error logs** together. A successful ping from source A does not prove HTTPS from source B succeeds.

### 4.1. Test Default Connection, Then Compare Another Source IP

~~~bash
# Normal HTTPS test from the failing machine:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Specify a valid local source IP on the host for a control check:
curl -v --interface 10.10.10.20 \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`api.example.test` is an **illustrative hostname**; replace it with an authorized service. `--interface 10.10.10.20` tells `curl` to bind the connection's local end to that address; support depends on build and environment. It **does not** guarantee routing will go via `eth0`: the kernel must still have a valid route, and policies may reject packets with that source. Do not force an IP not assigned to the host.

If a proxy is configured via environment variables or system policy, `curl` may connect **to the proxy** first instead of directly to the application server. Only when checking the direct path with authorization to bypass the proxy in a test environment should you consider `--noproxy '*'`; never bypass mandatory corporate proxies arbitrarily. Read `curl -v` logs to see the actual TCP destination, negotiated protocol, and HTTP/TLS codes; redact credentials before sharing.

If DNS returns multiple addresses, record **which destination IP the connection actually used**. Example verifying a specific IP while preserving the hostname for HTTPS:

~~~bash
# 10.20.30.40 is a verified target IP; avoid pinning stale CDN IPs.
curl -v --resolve api.example.test:443:10.20.30.40 \
  --interface 10.10.10.20 \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`--resolve` creates a temporary hostname/port/IP mapping for matching requests while keeping the hostname in the URL for TLS certificate verification and HTTP Host/SNI. When using a proxy, resolution/routing behavior can differ; do not treat this test as proof that client DNS is "fixed." Never use `curl -k` to mask certificate validation errors.

### 4.2. Source-Selected Ping — Tests ICMP Only

~~~bash
# Linux: -I accepts an interface or source IP; specifying IP here:
ping -I 10.10.10.20 -c 4 10.20.30.40

# Control check via Wi-Fi source already on the host:
ping -I 172.16.50.20 -c 4 10.20.30.40
~~~

If the first succeeds and the second times out, that only proves **two ICMP tests yielded different outcomes**. Check routes, intermediate device policies, and the return path; a gateway/filter may block source `172.16.50.20`, or the route might still traverse `eth0` with an unexpected source. Do not equate ICMP with HTTPS: the target may rate-limit or drop ICMP.

### 4.3. Packet Capture to See Source, Port, and Direction

On Linux with capture privileges, after confirming the actual interface:

~~~bash
# Capture a bounded number of packets on eth0 toward internal API:
sudo tcpdump -ni eth0 -c 40 \
  'host 10.20.30.40 and (tcp port 443 or icmp)'

# When egress interface is unclear, watch all Linux interfaces supported by -i any:
sudo tcpdump -ni any -c 60 \
  'host 10.20.30.40 and (tcp port 443 or icmp)'
~~~

Pay close attention to **which source address SYN carries**, whether SYN-ACK returns, where RST appears, and whether packets truly leave the **interface you believe is used**. `-i any` on Linux typically uses cooked capture format; it may omit full Layer 2/VLAN details or obscure NIC offload, NAT, and observation points. Host packet captures show pre- or post-NAT addresses depending on capture point; inspect firewall/gateway captures or server logs when you need the source IP actually received by the destination.

Seeing no packets is **not enough** to conclude the app didn't send: you might be capturing in the wrong namespace, filtering the wrong IP because DNS picked another address, going through a proxy, sending IPv6, or using another interface. Capture only within authorized scope, limit duration, and protect sensitive data.

## 5. On Windows: IPs, Route Metrics, and Source Addresses

Windows can also have multiple physical/virtual adapters: Ethernet, Wi-Fi, VPN, Hyper-V, WSL, or tunnels. Interface metrics and route metrics help prioritize routes, yet **specific route rules, policies, and address types** must still be examined before concluding.

Open PowerShell and run read-only inspection commands:

~~~powershell
# List adapters and IPv4 addresses, source eligibility:
Get-NetAdapter
Get-NetIPAddress -AddressFamily IPv4 |
  Format-Table InterfaceAlias,IPAddress,PrefixLength,SkipAsSource,AddressState -AutoSize

# IPv6 can include global, link-local, and temporary addresses:
Get-NetIPAddress -AddressFamily IPv6 |
  Format-Table InterfaceAlias,IPAddress,PrefixLength,AddressState -AutoSize

# View gateway and DNS per adapter:
Get-NetIPConfiguration
Get-DnsClientServerAddress

# View routes and metrics; interface metrics must be read separately:
Get-NetRoute -AddressFamily IPv4 |
  Format-Table DestinationPrefix,NextHop,InterfaceAlias,RouteMetric -AutoSize
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias,InterfaceMetric,ConnectionState -AutoSize

# Optionally use route print for a consolidated view:
route print -4
~~~

In Windows, when comparing matching routes, effective cost generally combines **route metric and interface metric**, while prefix specificity still applies. A Wi-Fi default route with a low metric will not automatically beat a specific `10.20.30.0/24` static route over Ethernet. `SkipAsSource` affects automatic IPv4 source address selection in certain setups, but **does not override routing** and does not prevent an application from explicitly binding that address.

To inspect route and source for a target on supported Windows versions:

~~~powershell
# Inspect selected path to destination IP; may return interface/source:
Find-NetRoute -RemoteIPAddress 10.20.30.40

# Test a TCP connection and observe SourceAddress, InterfaceAlias:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# Diagnose route selection on versions supporting -DiagnoseRouting:
Test-NetConnection -ComputerName 10.20.30.40 -DiagnoseRouting -InformationLevel Detailed

# ICMP from a specific source address (replace IP per actual host):
ping -S 10.10.10.20 -n 4 10.20.30.40
~~~

Cmdlets depend on Windows/PowerShell version and available network modules. If your PowerShell lacks `Find-NetRoute` or `-DiagnoseRouting`, use `route print`, `Get-NetRoute`, and available `Test-NetConnection` outputs and document measurement limits; a "command not recognized" error does not prove the network is broken. `Test-NetConnection -Port` tests TCP only, not TLS or HTTP. Windows `ping -S` sets the source only for ICMP, not for all applications.

## 6. When IPv4 Works but IPv6 Fails

Multi-homed machines often have many IPv6 addresses: `fe80::/10` link-local per interface, global addresses, temporary/privacy addresses, and potentially multiple IPv6 default routes. Applications accessing a hostname with both `A` and `AAAA` records may attempt IPv6 first or in parallel under **Happy Eyeballs** policies; destination selection and source selection are two related but distinct steps.

Inspection example:

~~~bash
# Observe IPv6 addresses and the source of a route:
ip -6 addr show
ip -6 rule show
ip -6 route get 2001:db8:20::40

# Test the same hostname per address family where supported by the tool:
curl -4 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
curl -6 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`2001:db8::/32` is an IPv6 documentation range. If `curl -4` succeeds while `curl -6` fails, do not immediately blame "wrong source address": there may be no IPv6 default route, a gateway block, the `AAAA` endpoint may not be listening, an IPv6 firewall may block it, DNS may return a different answer, or the IPv6 source state may be unsuitable. Check the IPv6 route to the **exact AAAA address**, selected source address, and TCP/TLS for that address family.

**IPv6 link-local addresses** are valid only within a link; when a machine has multiple interfaces, `fe80::...` usually requires a zone/interface identifier (such as `%eth0` suffix where supported on Linux). You cannot use an `fe80::` address as a source address to reach Internet services.

## 7. Situations Where Results Differ from the Expected Route

### 7.1. VPN and Split Tunnel

When a VPN connects, routes to corporate networks or even a default route may be added. If an internal route over the VPN has a more specific prefix, application traffic can take the VPN even when Ethernet/Wi-Fi remains the default route. Internal DNS may also return **private IPs** differing from public DNS.

**How to verify:** record when VPN went up/down, compare routing/policy tables, DNS answers, destination IP, and source before/after, and check the live route. Do not disable the VPN to "fix" the fault: turning off VPN changes both the path and security policy, breaking test equivalence.

### 7.2. Two Interfaces in the Same Subnet or with Multiple Default Routes

For example, a machine has Ethernet `192.168.1.10/24` and Wi-Fi `192.168.1.11/24`, both on the same subnet in an unintended layout. Overlapping `192.168.1.0/24` routes can cause ARP/neighbor resolution, egress interface choice, and reply MACs to behave unexpectedly. With two default routes, applications may also switch paths after metric, link state, or policy changes.

**How to verify:** compare `ip route get`/`Find-NetRoute`, interface metrics, ARP/neighbor caches, and captures on both interfaces. Never assume "wired Ethernet always wins" or "pinging over one interface means all apps use that interface."

### 7.3. Containers, Pods, Network Namespaces, and VRFs

A container/pod can have its own routing table, interfaces, and IPs, typically separate from the host. On Linux, check the current namespace:

~~~bash
readlink /proc/self/ns/net
ip -br addr
ip route
~~~

Run checks from the **application's exact network namespace**. `ip route get` on the host does not prove routes inside a pod match. With a service mesh, egress proxy, CNI, VRF, or `fwmark`-based policy routing, you must also inspect which traffic is redirected; `curl` using a proxy may not connect directly to the IP in the URL. Using `nsenter` into a network namespace **does not automatically switch** mount namespace, `/etc/resolv.conf`, or application proxy environment variables.

### 7.4. Firewalls, NAT, and Asymmetric Return Paths

The destination server might receive a SYN with a source IP not in its allowlist; the firewall rejects or drops it. Even if SYN leaves the intended interface, if no return path exists to the source or it passes through a different stateful device, the connection still times out. Some Linux hosts enable **reverse path filtering (`rp_filter`)**, which can drop incoming packets when the reverse path does not match the ingress interface depending on mode and configuration; do not assume every asymmetric path is dropped.

You can check status (read-only, no changes) on Linux:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
ip -4 route get 10.10.10.20
~~~

Replace `eth0` with the real interface. Effective `rp_filter` behavior involves both `all` and interface-specific settings; a single sysctl value does not prove packets were dropped by RPF. Confirm with logs/counters/captures and actual packet directions.

When NAT occurs at a gateway, the target server may see the gateway's public IP instead of `10.10.10.20`. Do not infer which interface the OS picked solely from the source IP seen by the server; correlate using **timestamps, 5-tuple (protocol, source IP, source port, destination IP, destination port), NAT translations, and logs** at the exact translation point.

## 8. Diagnostic Decision Tree from Source Address to Application

~~~mermaid
flowchart TD
    A["Record hostname/target, time, app, and expected IP"] --> B{"Actual target A/AAAA/proxy identified?"}
    B -- "No" --> B1["Check DNS, URL, proxy, IPv4/IPv6, and actual peer IP"]
    B -- "Yes" --> C["Read IP/interface; ip rule + ip route get or Windows Find-NetRoute"]
    C --> D{"Route, gateway, interface, and source match design?"}
    D -- "No" --> D1["Investigate prefix, metric, policy routing, VPN, source bind"]
    D -- "Yes" --> E["Run bounded TCP/ICMP tests and inspect sockets/captures"]
    E --> F{"Does SYN leave host with expected source?"}
    F -- "No" --> F1["Check app, local firewall, namespace, proxy, interface capture"]
    F -- "Yes" --> G{"Does SYN-ACK return and TCP complete?"}
    G -- "No" --> G1["Check ACL, NAT, return route, RPF, firewall, server listener"]
    G -- "Yes" --> H["Proceed to check TLS, HTTP, request ID, and app logs"]
~~~

**Do not reduce this tree to "change metric."** Adjusting metrics only helps once you have proven the fault lies in priority ordering among competing routes. If a more specific route is wrong, policy routing applies, or the app binds the wrong source, changing a default-route metric may have no effect or break other services.

## 9. Real-World Scenarios: Analysis from Observation to Conclusion

### Case A — Internal Server Only Reachable Over Ethernet

**Symptom:** machine has both `eth0 10.10.10.20` and `wlan0 172.16.50.20`. HTTPS calls to `10.20.30.40` occasionally time out after VPN or Wi-Fi state changes.

**Hypothetical evidence:**

~~~text
When working:
10.20.30.40 via 10.10.10.1 dev eth0 src 10.10.10.20
tcpdump eth0: SYN 10.10.10.20:46000 -> 10.20.30.40:443, SYN-ACK returns

When failing:
10.20.30.40 via 172.16.50.1 dev wlan0 src 172.16.50.20
tcpdump wlan0: SYN 172.16.50.20:46300 -> 10.20.30.40:443, no SYN-ACK seen
~~~

**Analysis:** source address and route change coincide with the failure time. A reasonable hypothesis is that the specific route to the API subnet disappeared or policy changed, sending packets over a network with no path to the API or blocked by an ACL. **You cannot yet conclude** exactly which firewall or router dropped them from client capture alone. Compare routing tables, VPN logs, gateway/ACL logs, and return-path info to confirm.

### Case B — App Fails Even Though `ip route get` Shows the Right Path

**Symptom:** `ip route get 10.20.30.40` shows `eth0 src 10.10.10.20`, yet a Java application calling the API still times out. `ss -ntp` reveals the process's socket uses source `172.16.50.20` or connects to a proxy IP instead of the API.

**Analysis:** the route lookup lacked all conditions applied by the application. Inspect socket bind configuration, proxy/VPN, network namespace, and source-based routes; use packet captures to verify actual packets. Do not alter routes simply assuming all apps follow the default lookup.

### Case C — IPv4 Works, IPv6 Fails

**Symptom:** `curl -4 https://api.example.test` succeeds; `curl -6` times out. DNS has both A and AAAA. The machine has global IPv6 on two interfaces, and `ip -6 route get <AAAA address>` shows a source unaccepted by the target network or no suitable route.

**Analysis:** this is a fault scoped to **IPv6/path to the AAAA address**; check IPv6 routes, source, gateway, ACLs, DNS, and remote logs before blaming source-selection policy. Do not disable IPv6 as a default workaround before identifying the cause.

### Case D — Destination Firewall Rejects Source IP, NAT Confuses Diagnosis

**Symptom:** client capture sees `10.10.10.20:50000 → 10.20.30.40:443`, while server logs record packets from `10.99.0.5`. The gateway config applies SNAT from `10.10.10.0/24` to `10.99.0.5`.

**Analysis:** both observations can be true because the vantage points differ. To correlate sessions, match timestamps, ports, protocol, the NAT translation table, and firewall logs. If the server ACL allows only `10.10.10.20` while actually seeing `10.99.0.5`, verify the policy and NAT design before editing the whitelist.

### Case E — Two Default Routes Do Not Break a Specific Route

**Symptom:** Wi-Fi default metric 20, Ethernet default metric 100. A user concludes traffic to `10.20.30.40` must use Wi-Fi. However, the route to `10.20.30.0/24` via Ethernet is still present and `ip route get` points to `eth0`.

**Analysis:** the initial conclusion ignored **longest-prefix match**. Check the route to the exact target and verify policy; a default route's metric does not determine the route for a specific internal subnet.

## 10. Practice Exercises and Solutions

| Exercise / Observation | Evidence-Based Answer |
| --- | --- |
| Machine has `10.0.0.20/24` on Ethernet and `192.168.50.20/24` on Wi-Fi; route `10.1.0.0/16 via 10.0.0.1`, default via Wi-Fi. Where does `10.1.2.3` go? | Route `10.1.0.0/16` is more specific than default, so normal lookup chooses Ethernet via `10.0.0.1`; confirm with `ip route get 10.1.2.3` and actual policy. |
| `ip route get` points to the right interface, yet packet capture sees no SYN on it. | Does not prove the app sent directly; check app bind/proxy, DNS picking another IP, IPv6, namespace, local firewall, and capture filter. |
| SYN leaves host with source `172.16.50.20`, no SYN-ACK returns. | Check routes/ACL/NAT and return path; a timeout alone does not pinpoint which device dropped packets. |
| Windows shows Wi-Fi metric lower than Ethernet, but target IP belongs to a network with a static route over Ethernet. | A more specific prefix can beat a lower-metric default route; verify `Find-NetRoute`, `Get-NetRoute`, and actual sockets. |
| API via hostname succeeds with `curl -4` but fails with `curl -6`. | Separate the IPv6 path to AAAA from the IPv4 path to A; check IPv6 source, route, gateway, and ACLs without blaming DNS/IPv6 source prematurely. |
| Server logs see a different source IP than `ss` shows at the client. | Likely NAT/proxy; correlate 5-tuple, translation table, and intermediate logs before concluding. |
| `ping -I eth0` succeeds, yet HTTPS via proxy fails. | Two tests with different targets and protocols; inspect actual proxy, route to proxy, and TLS/HTTP responses rather than inferring from ICMP. |

### Investigation Session Record Template

~~~text
Timestamp / timezone:
Host or workload; OS, network namespace, VPN/proxy:
Application, URL/hostname, actual target IP (A/AAAA), port, protocol:
Interfaces and present IPs/prefixes:
Route/policy/metric to target; expected gateway, interface, and source:
Does the app bind a source or go through a proxy?
Local socket IP:port / remote socket IP:port:
Bounded packet capture: SYN, SYN-ACK, RST, interface, timestamp:
NAT translation / firewall logs / server logs, if available:
Confirmed findings:
Hypotheses and next tests:
Approved fix; post-change verification and rollback plan:
~~~

## 11. Takeaways

On multi-homed hosts, verifying connectivity is not just "has an IP and a default route." You must verify the **actual target IP chosen**, look up routes and policies for that target, check the **interface/next hop**, check the **source IP before and after NAT**, and cross-check against **live sockets and packets**. A valid route on paper does not prove outbound and return paths are both clear.

When DNS, IPv4/IPv6, VPNs, proxies, policy routing, or application socket binding are involved, host-level tests may differ from the failing transaction. Only after correlating routes, sources, packets, ACLs, and logs do you have grounds to decide whether configuration needs changing; tweaking metrics, disabling firewalls, or deleting routes by guesswork can disrupt working connections.
