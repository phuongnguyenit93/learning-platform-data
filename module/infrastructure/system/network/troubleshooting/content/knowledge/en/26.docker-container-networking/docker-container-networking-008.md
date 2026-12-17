# Identifying Subnet Conflicts with VPNs or External Networks

A developer turns on the corporate VPN and runs an API inside Docker. On the **host**, `curl https://orders.corp.example` succeeds, yet **inside the container** the request times out. Container DNS returns the right `172.20.31.45`; the container also has a default gateway and Internet access works. The operator suspects a firewall blocking TCP/443 or broken Docker DNS. Upon inspection, the Docker bridge turns out to use **`172.20.0.0/16`**, overlapping the range containing the corporate server at the far end of the VPN. Because `172.20.31.45` falls inside the container's directly connected network, the container kernel may **ARP for that host on the Docker bridge** instead of sending traffic through the gateway/VPN. Changing DNS, raising timeouts, or opening firewall rules will not resolve a routing conflict.

This lesson belongs to the **Docker and Containers** chapter of the `NETWORK_TROUBLESHOOTING` module. The objective is to gather evidence of **CIDR overlap (subnet conflict)** between Docker, LAN/VPN networks, cloud VPCs, or remote sites; distinguish DNS, routing, NAT, firewall, TCP, TLS, and HTTP errors; and verify using read-only commands before proposing an approved re-addressing plan. The lesson primarily covers Docker Engine on Linux; Docker Desktop/Windows/WSL2 and other network drivers introduce additional virtualization layers, so you must verify where route lookups actually occur.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain why **overlapping CIDRs** cause a remote IP to be treated as **on-link**, or cause the host to pick a Docker bridge route instead of the VPN.
- Calculate when two IPv4 subnets intersect; use **longest-prefix match**, metrics, and policy routing to distinguish which path is chosen rather than assuming “the last route added wins.”
- Separate **routes inside the container namespace** from **routes on the Docker host, Docker Desktop VM/WSL2, VPN client, and external gateways**.
- Read `docker network inspect`, `docker inspect`, `docker info`, `ip address`, `ip route get`, `ip rule`, `Get-NetRoute`, and `tcpdump` within authorized scope without creating/deleting networks.
- Distinguish **Docker default bridge**, **user-defined bridge**, **overlay**, Docker Compose networks, and multi-network attachments; understand IPAM subnets differ from published ports.
- Trace packets across `app → container interface → veth/bridge → host routing/NAT → VPN → remote server` and the return path.
- Separate subnet conflicts from **split DNS, IPv4/IPv6, proxies, PMTU/VPN encapsulation, conntrack/NAT, and egress policies**.
- Propose a **non-overlapping IPAM and VPN/route alignment design**, documenting blast radius, backup/rollback, and post-change verification.

## 2. What Is a Subnet Conflict?

**Subnet overlap** occurs when two IP network domains use **the same range or two CIDRs sharing addresses**, while those addresses actually represent **two separate network domains**.

~~~text
Docker bridge path:
  172.20.0.0/16    -> container 172.20.0.7

Corporate VPN path:
  172.20.0.0/16    -> orders.corp.example = 172.20.31.45

One destination 172.20.31.45 belongs to both ranges.
The kernel must decide which route to use; hostname alone cannot tell.
~~~

**Not every pair of equal subnets breaks immediately:** across two completely isolated namespaces, duplicate addressing can be intentional. Failure occurs when **a flow must route between two domains with overlapping addresses**, or when routing/NAT/neighbor/ACL logic cannot disambiguate them under existing policy.

### 2.1. Overlap Patterns to Detect

| Pattern | Example | Symptom |
| --- | --- | --- |
| **Exact match** | Docker `172.20.0.0/16`; VPN `172.20.0.0/16` | Both domains share the range; equal prefixes or container treats remote IP as on-link |
| **Docker subnet wider than VPN** | Docker `172.20.0.0/16`; VPN `172.20.31.0/24` | Host may prefer VPN `/24`; container still holds connected `/16` |
| **Docker subnet narrower than remote route** | Docker `10.30.8.0/24`; VPN `10.30.0.0/16` | IP `10.30.8.42` easily hits Docker `/24`, while VPN IPs outside `/24` still work |
| **Two Docker networks overlap** | Bridge A `10.44.0.0/16`; Bridge B `10.44.5.0/24` | Docker IPAM may reject depending on driver/address space; inspect actual networks |
| **Container network overlaps physical LAN** | Bridge `192.168.1.0/24`; Wi-Fi `192.168.1.0/24` | Host/namespace routes, ARP, port publishing, and VPN can collide |
| **Overlay/VPN/remote VPC overlap** | Swarm overlay `10.80.0.0/16`; remote VPC `10.80.0.0/16` | Routing/encapsulation becomes ambiguous; not merely a bridge issue |

Conflicts can also happen with **IPv6 ULA**—for example a Docker IPv6 subnet `fd12:3456:789a::/64` overlapping a VPN subnet. Inspect real IPv6 configs; many Docker installs **do not enable IPv6 identically across every bridge**.

## 3. Flow Model: Container → Docker Host → VPN → Corporate Network

~~~mermaid
flowchart LR
    A["Container netns<br/>eth0: 172.20.0.7/16"] -->|"veth pair"| B["Docker bridge on host<br/>172.20.0.1/16"]
    B --> H["Host routing, forwarding, NAT<br/>policy and conntrack"]
    H --> V["VPN tun0 / wg0 / secure client"]
    V --> S["Corporate network<br/>172.20.31.45:443"]
    H --> I["Internet/other LAN"]
~~~

This diagram shows **one common Linux deployment**, not the universal topology across all systems. On Docker Desktop for Windows/macOS, the Linux engine runs inside a VM or virtualized environment and traffic can traverse **virtual networking, WSL2, or host proxy/VPN integrations**; Docker bridge routes usually do not appear on a Windows host like native Linux `docker0`.

### 3.1. What Decisions Does a Packet Pass Through?

1. App has a URL/hostname; DNS returns a destination IP. If DNS is wrong, there is no basis yet to call it subnet overlap.
2. **Container kernel** looks up the route to the destination IP inside the container's **network namespace**.
3. If the IP falls inside `eth0`'s connected subnet, the container treats the next hop as **directly on-link** (ARP/neighbor for IPv4 or ND for IPv6); it **does not send it via the default route through the bridge gateway** as an off-subnet target.
4. If the destination is **not on-link**, the container sends the packet to the Docker gateway over veth/bridge.
5. **Host kernel** performs its own route lookup, forwarding, and netfilter/conntrack/SNAT as appropriate; picking VPN vs. LAN depends on routes/policies.
6. The VPN gateway/corporate firewall routes to the remote service, and the return path requires valid routing/NAT state.
7. TCP handshake, TLS certificate/SNI, and HTTP status determine whether the service succeeds.

**The two route lookups are separate questions**: the container decides whether to send to the gateway; the host decides whether to forward over VPN or LAN for packets that reach the host properly.

## 4. CIDR and the Longest-Prefix Match Principle

### 4.1. Reading `/16` and `/24` Subnets

For IPv4:

| CIDR | Netmask | Representative range | Is example in range? |
| --- | --- | --- | --- |
| `172.20.0.0/16` | `255.255.0.0` | `172.20.0.0–172.20.255.255` | `172.20.31.45`: yes |
| `172.20.31.0/24` | `255.255.255.0` | `172.20.31.0–172.20.31.255` | `172.20.31.45`: yes |
| `10.30.8.0/24` | `255.255.255.0` | `10.30.8.0–10.30.8.255` | `10.30.8.42`: yes |
| `10.30.0.0/16` | `255.255.0.0` | `10.30.0.0–10.30.255.255` | `10.30.8.42`: yes |

An IPv4 CIDR `a/b` contains addresses sharing the **first `b` prefix bits**. Two IPv4 ranges overlap if **at least one IP address** belongs to both. To check quickly once normalized to network addresses, compare the `[start, end]` intervals of both subnets:

\[
\mathrm{overlap}\iff
\max(\mathrm{start}_A,\mathrm{start}_B)
\leq
\min(\mathrm{end}_A,\mathrm{end}_B).
\]

A `/24` subnet inside a `/16` subnet **is still an overlap**; the two network addresses do not need to be identical.

### 4.2. How Is a Route Selected?

In standard IPv4/IPv6 FIB lookups, policy/routing tables are evaluated first, then the **longest matching prefix** wins:

~~~text
10.30.8.0/24  dev br-abc    (Docker)
10.30.0.0/16  dev tun0      (VPN)
0.0.0.0/0     via 192.168.1.1

Target 10.30.8.42:
  /24 beats /16, so it routes dev br-abc in the same lookup context.

Target 10.30.9.42:
  not in /24; matches /16 via tun0.
~~~

**Metric cannot rescue a `/16` route when a valid `/24` route exists** in the same policy lookup: longest-prefix match precedes metric across differing prefix lengths. However, when two routes have the **same prefix length** (e.g. Docker `/16` and VPN `/16`), metric, table preference, route type, and policy decide—or route insertion may conflict/be rejected. Never assume “Docker always beats VPN” or “VPN connected later always wins.”

### 4.3. Source Address, Policy Routing, and VRF

Linux can use `ip rule`, multiple routing tables, `fwmark`, source-based policy routing, and VRFs. Looking only at `ip route show` in `main` can miss the real route. When troubleshooting, ask:

- Which **namespace** did the command run in?
- Does the route lookup match the packet's **source IP, mark, ingress interface/VRF**?
- Which table did Docker/overlay/VPN insert routes into?
- Do actual routes change when VPN connects/disconnects or the endpoint switches IP families?
- Is the destination an **actually resolved IP** or only a hostname?

## 5. Three Conflict Patterns Producing Different Failure Modes

### 5.1. Container Treats VPN IP as On-Link

~~~text
Container:
  eth0        172.20.0.7/16
  default     via 172.20.0.1 dev eth0
  connected   172.20.0.0/16 dev eth0

Corporate target:
  orders.corp.example -> 172.20.31.45

ip route get 172.20.31.45:
  172.20.31.45 dev eth0 src 172.20.0.7

Possible outcome:
  ARP "Who has 172.20.31.45?" on Docker bridge;
  no reply because real server sits across VPN;
  TCP SYN to remote service never enters VPN.
~~~

Even when the **host** has `172.20.31.0/24 dev tun0` and calls the service cleanly, the container still thinks `172.20.31.45` belongs to its `/16` subnet. The host **does not participate in the route decision** if the container never sends the packet to the gateway.

### 5.2. Host Picks Docker Bridge Instead of VPN

~~~text
Linux host:
  172.20.0.0/16 dev br-abc      src 172.20.0.1
  172.20.0.0/16 dev tun0        metric 200

If route for destination 172.20.31.45 picks br-abc:
  host sends ARP on bridge instead of out tun0.
~~~

**Check `ip route get 172.20.31.45` directly** rather than guessing from line order in the routing table. Tie-breakers can shift with VPN connect/disconnect, interface link state, metrics, and policies.

### 5.3. Narrower Docker Subnet Shadows Part of the Corporate Network

~~~text
Docker connected network:   10.30.8.0/24
VPN corporate route:        10.30.0.0/16
Remote service A:           10.30.8.42   -> hits wrong Docker route
Remote service B:           10.30.9.42   -> takes VPN normally
~~~

This explains why **“one corporate server fails while another still works”** fits overlap. The conflict affects only IPs inside the **intersection**, without necessarily breaking the entire VPN or Internet.

## 6. Do Not Confuse Overlap with Competing Causes

| Symptom | Could it be overlap? | Must rule out |
| --- | --- | --- |
| Container DNS resolves right private IP yet TCP times out | Yes, especially if IP sits in bridge subnet | VPN route, firewall, conntrack, server listener, proxy |
| Host succeeds, container fails | Strongly suspect **in-namespace routing** | Container DNS/env, user permissions, NAT egress, MTU |
| Only one remote `/24` fails | Yes, if inside Docker `/16` or `/24` | Remote ACL, route specificity, split tunnel |
| Container cannot resolve internal hostname | Does not prove overlap yet | Docker DNS, VPN split DNS, resolver cache/search domain |
| TCP SYN/SYN-ACK succeed yet TLS verify fails | Overlap is not primary hypothesis | SNI/SAN/CA/chain, clock, proxy inspection |
| HTTP 502/504 from reverse proxy | Possible proxy upstream route into overlapping subnet | Backend health, proxy DNS, proxy conntrack, policy |
| HTTP/QUIC fails only after idle | More likely NAT/UDP state than overlap | Conntrack UDP timeout, NAT rebinding, keepalive |
| Only large packets hang, small packets PASS | Not characteristic of overlap | PMTUD/tunnel overhead, ICMP Packet Too Big |
| New Docker containers fail to create | Possible Docker IPAM detected overlapping pool | Network allocation conflict, exhaustion, driver constraint |
| One public TCP/443 server fails | Not overlap by default | DNS/CDN, firewall, egress proxy, TLS/HTTP |

**An IP falling inside two CIDRs is configuration evidence of overlap, not automatic proof every related packet drops there.** Check **actual routes in namespace and host** plus synchronized packet/neighbor traces.

## 7. First Step: Confirm the Right Docker Context and Platform

Docker CLI may talk to a **remote Docker Engine** or a Docker Desktop VM, not necessarily the daemon on the Linux host where you type commands.

~~~bash
# Read-only commands, run on authorized host/terminal
docker context show
docker context ls
docker version
docker info

# List networks and containers only on the selected engine
docker network ls
docker ps --no-trunc
~~~

Read `docker info` within authorized scope: output can contain system, registry/proxy, and infrastructure details; never paste all of it into public tickets. Record **Engine host/context, Linux vs. Docker Desktop, rootless mode, version, network driver**, and VPN environment.

### 7.1. Why Context Matters

- `docker context show` shows the **context the CLI uses**, not proof that subsequent `ip route` commands run on that engine host.
- With Docker Desktop for Windows/macOS, Docker Engine uses a VM/virtualized environment, so Linux bridge routes exist **inside the Engine environment**.
- With a remote `docker context`, `docker network inspect` reflects networks **on the remote Engine**, not your local laptop's VPN/subnets.
- With rootless Docker, the network stack may use **userspace networking** such as RootlessKit/`slirp4netns`/`pasta` depending on config; never assume `docker0` and rootful iptables NAT exist.

**Compare “host” routes against Docker networks only if that host is genuinely where container packets are routed.**

## 8. Reading Docker Networks and IPAM Without Modifying State

~~~bash
# List Docker networks (read-only)
docker network ls

# Read default network; normally named bridge, check actual subnet
docker network inspect bridge

# If app's network name is known:
docker network inspect app_net

# Inspect container and network attachments (substitute valid name)
docker inspect app-api
~~~

In `docker network inspect` output, check:

| JSON field/group | Meaning | What to compare against |
| --- | --- | --- |
| `Name`, `Id` | Network identity | Exact network of failing service; avoid wrong Compose name |
| `Driver` | `bridge`, `overlay`, `macvlan`, etc. | Topology/routing differs by driver |
| `Scope` | `local` or `swarm` network | Which node/Engine manages it |
| `IPAM.Config[].Subnet` | Docker network CIDR | Compare with VPN, LAN, VPC, remote services |
| `IPAM.Config[].Gateway` | Docker subnet gateway | Distinguish bridge gateway from VPN gateway |
| `Options` | Network-specific options | Bridge name, forwarding, mode if set |
| `Containers` | Endpoints attached to network | Container IP/MAC; right app? |
| `IPv6` / IPv6 config | Whether IPv6 network is enabled/assigned prefix | Compare with VPN IPv6 ULA if relevant |

**Abbreviated** example output:

~~~json
{
  "Name": "app_net",
  "Driver": "bridge",
  "IPAM": {
    "Config": [
      {
        "Subnet": "172.20.0.0/16",
        "Gateway": "172.20.0.1"
      }
    ]
  },
  "Containers": {
    "...": {
      "Name": "app-api",
      "IPv4Address": "172.20.0.7/16"
    }
  }
}
~~~

This is **sample data**, not a user's live config. Network name `app_net` may be prefixed by Compose as `<project>_<network>`; read the real name from `docker network ls` rather than guessing.

### 8.1. Default Docker Network vs. User-Defined Bridge

- Rootful Linux Docker Engine typically creates a **default bridge** named `bridge`, usually backed by `docker0`, yet **never guess its subnet from memory**.
- **User-defined bridges** receive ranges from Docker/IPAM unless specified; Compose networks usually belong here.
- Docker may refuse creating a network that **overlaps another network in its managed address space**, yet **never trust the allocator to detect and avoid every external VPN/LAN/remote VPC in all environments**.
- A network created **before the VPN connected** can be valid at creation time and collide once the VPN client injects routes.
- Two Docker networks on **different daemons/hosts** can share a subnet intentionally; trouble starts when traffic needs to route between them.

### 8.2. A Container with Multiple Network Attachments

A container can attach to multiple networks, each interface adding a connected route:

~~~text
eth0: 172.20.0.7/16   (app_net)
eth1: 10.30.8.7/24    (backend_net)
default: via 172.20.0.1 (example)

Target 10.30.8.42 -> directly via eth1
Target 172.20.31.45 -> directly via eth0
Target 10.60.2.30 -> via default gateway (if no more specific route)
~~~

A valid default route **does not fix overlapping connected routes**. Docker has options affecting gateway priority by network/version; during diagnosis trust only the **actual routes inside the container**, never assuming attachment order always picks the default route.

## 9. Reading Addresses, Routes, and Neighbors Inside the Container

If the container is running and you have observation permissions, you do not need to install extra packages:

~~~bash
# Read IP/route/container DNS; tools may be absent in minimal images
docker exec app-api sh -c 'ip -br addr; ip -4 route; ip -6 route'
docker exec app-api sh -c 'cat /etc/resolv.conf'

# Route lookup to failing destination IP in the container's exact namespace
docker exec app-api sh -c 'ip -4 route get 172.20.31.45'

# Read neighbor table if iproute2 exists
docker exec app-api sh -c 'ip -4 neigh show'
~~~

`docker exec` spawns a **new process** inside the container (read-only in these examples), yet still has slight system impact and may be blocked by read-only runtime/security policies. On distroless/scratch images lacking `sh` or `ip`, **never install via `apt`/`apk` or rebuild production images** just for tools. Admins can inspect the namespace from outside via approved procedures, explicitly noting whether it matches the app's network namespace.

### 9.1. How to Interpret `ip route get` Inside the Container

**Overlap-suspect pattern:**

~~~text
$ ip -4 route get 172.20.31.45
172.20.31.45 dev eth0 src 172.20.0.7
~~~

No `via 172.20.0.1`; the destination is treated as **on-link** on the container interface. Because no container/peer actually holds `172.20.31.45` on that bridge, ARP fails and the app times out. **Stronger evidence**: unresolved/`FAILED` neighbor entry and no TCP SYN leaving VPN egress during the exact window.

**Gateway-routed pattern:**

~~~text
$ ip -4 route get 10.60.2.30
10.60.2.30 via 172.20.0.1 dev eth0 src 172.20.0.7
~~~

The container will forward this packet to the bridge gateway. **Do not conclude the VPN works**: the host still needs a route to `10.60.2.30`, valid forwarding/NAT/return path, firewall clearance, and remote listener.

### 9.2. ARP/Neighbor Failure Alone Is Not Proof

A `FAILED` neighbor entry for a remote IP mistakenly treated as on-link **is consistent with** subnet overlap. Yet neighbor failure can also stem from L2 bridge/virtual-switch issues, a host ignoring ARP, or proxy-ARP policies. If the remote IP genuinely belongs to the Docker link (e.g. another container), that is a different case. Always combine **IPAM topology, routes, ARP captures, and whether packets cross the gateway**.

## 10. Reading Linux Host Routes and the VPN Path

On the **Linux host actually running the Docker Engine**:

~~~bash
# Existing interfaces and addresses
ip -br link
ip -br address

# IPv4/IPv6 routes and policy rules (read-only)
ip -4 route show table main
ip -6 route show table main
ip -4 rule show
ip -6 rule show

# Check selected route to the remote service IP
ip -4 route get 172.20.31.45

# If marks/VRF/source policy apply, simulate that exact context;
# do not treat one shell route lookup as the whole reality.
~~~

**Focus on two moments:** VPN **connected** vs. **disconnected** if metrics exist or you are authorized to observe user state changes. Toggling a working user's VPN is a **network-impacting action**; never disconnect a production VPN just to “test.”

### 10.1. Compare Real Routes with Docker IPAM

~~~text
Docker network inspect app_net:
  Subnet = 172.20.0.0/16

Host ip -4 route:
  172.20.0.0/16 dev br-abc proto kernel src 172.20.0.1
  172.20.31.0/24 dev tun0  ... (VPN)

Host ip route get 172.20.31.45:
  ... dev tun0 ...           (VPN /24 beats host Docker /16)

Container ip route get 172.20.31.45:
  ... dev eth0 ...           (container still treats /16 as on-link)
~~~

This illustrates **“host OK, container FAIL.”** The host has a VPN `/24` more specific than Docker's `/16`, yet the container never sends packets to the host gateway for the host to apply `/24`. Never alter the host `/24` route to work around a container on-link conflict without assessing impact.

### 10.2. Reverse Path and Return Traffic

A container using a private Docker IP going outbound via the host can undergo **masquerade/SNAT** so the remote sees the host/VPN IP. Without SNAT—or if firewall/VPN policies reject NATed traffic—the remote may lack a return route to the Docker subnet. Thus:

- **Right host route** + container route via gateway **is still not enough**.
- Verify NAT/conntrack, return routing, VPN policy, returning TCP SYN/ACK, and counters.
- If the remote sees source `172.20.0.7` without a route back to that subnet, replies may never return.
- If the remote subnet **overlaps the Docker subnet**, simple NAT alone still does not fix **destination overlap inside the container namespace**.

## 11. Docker Desktop on Windows and WSL2: Do Not Look for `docker0` in the Wrong Place

Docker Desktop on Windows normally runs Linux containers via the **WSL2 backend or a VM environment**; macOS likewise uses a VM. Paths from container to VPN may traverse a VM virtual NIC, the Windows host network stack, VPN/security agents, NAT, and DNS/proxy integrations.

### 11.1. Read-Only Tools on a Windows Host

~~~powershell
# Verify right Docker context first
docker context show
docker network ls
docker network inspect bridge

# Windows host addresses and routes, not necessarily identical to Docker VM
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6

# Windows host may use VPN/split tunnel differently from container/WSL2
Get-DnsClientServerAddress
Test-NetConnection -ComputerName vpn-service.corp.example -Port 443 -InformationLevel Detailed
~~~

In PowerShell, `Get-NetRoute` reflects the Windows host. It **does not replace** `docker network inspect` and container `ip route` inside the Linux network namespace. With a remote Linux Docker Engine or WSL2, the Windows host may **lack a `172.20.0.0/16` route like a rootful Linux host**.

### 11.2. When WSL2 Is Involved

~~~powershell
# List distributions/mode without modifying WSL networking
wsl.exe --list --verbose
~~~

Inside an authorized WSL distro, you can read `ip route`/`ip addr` from Linux, yet **never assume** a user WSL distro shares the exact network namespace/stack with the Docker Desktop Engine. WSL2 uses NAT/mirrored networking and VPN integrations varying by version/config; verify **where the Docker Engine actually runs**.

**Never fix by arbitrarily editing Windows route metrics** when the container holds its own on-link route. Also check Docker Desktop networking/proxy settings that can diverge from rootful Linux Docker, along with DNS/proxy and VPN agent policies.

## 12. Docker Bridge, Published Ports, and NAT Are Not the Same Thing

| Component | Function | What it CANNOT automatically fix |
| --- | --- | --- |
| **Docker bridge subnet** | Assigns IPs and connected routes to containers/bridge | Cannot automatically know every external VPN/VPC subnet |
| **Container default gateway** | Sends packets to host when destination is off-link | Not used for IPs treated as within the connected subnet |
| **SNAT/masquerade** | Rewrites egress source to support return paths | Cannot fix a wrong destination route inside the container |
| **DNAT/published port** | Maps `host:port` to `container:port` for **inbound** | Does not fix container outbound routing to remote VPN |
| **Docker DNS/resolver** | Translates hostnames to IPs, service discovery | Does not resolve conflicts between two routes sharing the same IP |
| **Firewall/conntrack** | Permits/blocks traffic, maintains NAT state | Cannot disambiguate overlapping destination IP domains |
| **VPN tunnel** | Connects remote private networks | Cannot automatically re-address already assigned Docker networks |

**Example:** `docker run -p 8080:80` can let a host browser reach the container fine, yet **proves nothing** about whether the container has a valid route to `172.20.31.45` over the VPN. Inbound port publishing and outbound client routing are two distinct problems.

### 12.1. Use Firewall Counters to Corroborate, Not Jump to Conclusions

On a rootful Linux Docker host, policies can involve `nftables`, `iptables`, Docker-managed chains, bridge networking, and conntrack. Read-only when authorized:

~~~bash
# Inspect to identify backend/rules; do not modify or flush
sudo nft -a list ruleset
sudo iptables -t nat -S
sudo iptables -nvL FORWARD

# If tools are installed and scope is authorized
sudo conntrack -S
~~~

Depending on Docker/kernel versions, firewall backends, rootless mode, Desktop VM, and offload, rules/counters differ. **Never** run `iptables -F`, `nft flush ruleset`, or `systemctl restart docker` just to prove subnet overlap; those disrupt traffic/containers across many services.

## 13. Split-Horizon DNS: Separating Wrong Name from Wrong Route to IP

Corporate VPNs often provide **split DNS**: `orders.corp.example` resolves properly only when DNS queries go to the corporate resolver. Docker containers may use:

- Docker daemon/host DNS settings.
- The container's own `/etc/resolv.conf`.
- Docker embedded DNS, commonly `127.0.0.11` on user-defined networks, handling service discovery and forwarding external DNS per config.
- An app-specific resolver, DoH, or proxy DNS.

### 13.1. Step-by-Step Diagnosis

1. From host and container, record **hostname → returned A/AAAA**, TTL/cache/response code in the same time window.
2. If host returns `172.20.31.45` while container returns `NXDOMAIN` or a public IP, investigate **DNS/resolver/split DNS** first.
3. If both return **the exact same `172.20.31.45`**, compare routes inside container and host/VPN—overlap then becomes a strong hypothesis.
4. If the container uses a proxy, confirm **whether the proxy or the container** resolves the origin.
5. If IPv6 AAAA exists, inspect IPv4/IPv6 and routes separately; never extrapolate an IPv4 result to IPv6.

~~~bash
# Run only if image contains required tools
docker exec app-api sh -c 'cat /etc/resolv.conf; getent ahostsv4 orders.corp.example'

# Linux host: check resolver if tools exist
getent ahostsv4 orders.corp.example
resolvectl status
~~~

If `getent`/`resolvectl` are absent, never install packages on production containers. Use telemetry/app logs or existing approved admin tools. Never edit `/etc/resolv.conf` to “fix” anything before confirming routes.

### 13.2. Why Pinning an IP Only Isolates a Layer

An authorized lab HTTPS probe:

~~~bash
# Only internal endpoints you are authorized to access.
# --resolve pins the hostname's IP to isolate DNS while preserving Host/SNI and TLS verify.
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  --resolve orders.corp.example:443:172.20.31.45 \
  https://orders.corp.example/health
~~~

If run inside the namespace suffering a wrong on-link route, `--resolve` **does not fix** the failure; it merely eliminates DNS from the variables. `--noproxy '*'` instructs cURL to go direct; use it only when policy allows and to compare against a direct-running app, never to bypass a mandatory proxy.

### 13.3. Do Not Confuse DNS Resolved by a Proxy

Through an HTTP proxy using `CONNECT` to a hostname, the app may only resolve the **proxy** IP while the proxy resolves the **origin**. Host direct `curl` and container proxied app can share the same hostname yet use different DNS/paths; always record **DIRECT vs. PROXY** before blaming overlap.

## 14. Targeted Packet Capture: ARP on Bridge or TCP SYN Entering VPN?

This step turns a “subnet overlap” hypothesis into path evidence. After checking `ip route get` inside the container, pick **at least two capture points**:

1. **Docker bridge/veth** on the Engine host: is there ARP searching for a **remote IP that belongs across the VPN**?
2. **VPN/tunnel egress** on the Engine host: does SYN reach the remote server at that exact timestamp?
3. **Remote server ingress** (if authorized): did SYN actually arrive?
4. **Return path**: did the server send SYN/ACK? Did it return through VPN/host/bridge to the container?

### 14.1. Example on a Rootful Linux Host with Bridge `br-abc` and VPN `tun0`

~~~bash
# Only when capture is authorized; substitute real interfaces and endpoints.
# Limit to 120 records, small snaplen, never run unbounded.
sudo tcpdump -i br-abc -nn -tttt -vvv -s 160 -c 120 \
  'arp or (tcp and host 172.20.31.45 and port 443)'

# In another terminal, check IP packets going into VPN; tun may have no ARP.
sudo tcpdump -i tun0 -nn -tttt -vvv -s 160 -c 120 \
  'host 172.20.31.45 and tcp port 443'
~~~

**When on-link routing is wrong:** you might see:

~~~text
Docker bridge:
  ARP, Request who-has 172.20.31.45 tell 172.20.0.7
  Repeated ARP Requests / neighbor entry FAILED

VPN tun0:
  No SYN from this test seen in window with verified filter

Container route:
  172.20.31.45 dev eth0 src 172.20.0.7
~~~

This combined evidence **strongly matches** the container sending ARP on the bridge because the destination IP is treated as on-link. Saying only “`tun0` saw no packets” **is insufficient**: the tunnel may use another interface, offload, different routing policy/forwarding, wrong filter, or dropped capture packets.

### 14.2. When the Host Route Is Wrong

~~~text
Host route get 172.20.31.45:
  ... dev br-abc src 172.20.0.1

Host sends request to 172.20.31.45:
  ARP on br-abc, no data entering tun0
~~~

Here both host and container **can fail**. Yet if the host uses a PAC/HTTP proxy, host applications may still PASS because **the proxy resolves DNS/routing**, while direct commands fail. Document **proxy config of the probe** before declaring the host route healthy.

### 14.3. A “Missing” Packet Can Be a Capture Artifact

- `tcpdump` can miss packets if its ring buffer overflows; inspect packets captured/received/dropped statistics.
- On host TX, **TSO/GSO/checksum offload** can create “giant packets” and false `bad checksum` warnings before the NIC; never call that MTU or wire corruption.
- `-i any` can capture the same packet multiple times across interfaces, not proof of duplicate wire packets.
- NAT can rewrite **source IP/port**; pre-NAT host bridge captures show `172.20.0.7`, while VPN shows the host VPN IP post-SNAT if configured.
- VPNs can encrypt packets inside **outer UDP/TCP/ESP**; physical NIC captures will not necessarily show the inner private destination IP.

**Record** interface, network namespace, filter, snaplen, UTC time/offset, offload state, and capture dropped packets; two captures can be matched by packet identity only after accounting for NAT and encapsulation.

## 15. Tracing TCP, UDP, and Application Across Layers

### 15.1. When TCP Times Out

~~~mermaid
flowchart TD
    A["Container calls 172.20.31.45:443"] --> B["Right DNS A/AAAA?"]
    B -->|"Wrong"| C["Investigate resolver/split DNS"]
    B -->|"Right"| D["Container ip route get destination"]
    D -->|"dev eth0 directly, IP in Docker subnet"| E["Check ARP, IPAM overlap, bridge vs. VPN"]
    D -->|"via Docker gateway"| F["Host route get, policy/VPN/forwarding/NAT"]
    E --> G["Capture bridge and VPN egress"]
    F --> G
    G --> H{"Did SYN reach remote server?"}
    H -->|"No"| I["Locate route/ACL/NAT/tunnel boundary"]
    H -->|"Yes"| J["Server listener/SYN-ACK return path"]
    J --> K["TLS verify/SNI, proxy, HTTP/backend"]
    C --> L["Propose evidence-backed next check"]
    I --> L
    K --> L
~~~

**TCP SYN never leaving for VPN** while the container ARPs the remote IP on the bridge is completely different from **TCP SYN reaching the server and receiving RST**. The latter points to listener/ACL/server/app rather than blaming overlap just because CIDRs intersect.

### 15.2. When Only UDP/QUIC Fails

UDP has no TCP SYN/SYN-ACK, yet route lookups and connected subnets still apply. For QUIC or UDP services:

- Read UDP source/destination IP:port and **routes in the exact container namespace**.
- If the destination is treated as on-link, the container sends ARP/ND before sending UDP.
- If packets do go out, check **conntrack UDP state/idle timeout, NAT rebinding, and firewall return path** rather than blaming every timeout on overlap.
- MTU/VPN overhead/ICMP Packet Too Big matter heavily for large UDP/QUIC datagrams; route overlap does not explain every packet-size anomaly.

### 15.3. When TCP Succeeds Yet TLS/HTTP Fails

If the container establishes TCP to the **right remote IP** across the VPN with full SYN/ACK, never change the Docker subnet just because HTTP 503 or TLS certificate verification failed. Diagnose further:

- **TLS:** SNI, SAN, certificate chain, CA trust, hostname/clock, TLS inspection, and proxy.
- **HTTP:** status, `Host` header, request ID, upstream/backend latency, load balancer/CDN.
- **TCP performance:** RTT, retransmissions, receive window, idle timeout, tunnel PMTUD.

A subnet overlap can still exist in config yet **not be the cause of the failing flow** once real routes and packet captures show data took the right path.

## 16. Detecting Subnet Overlap Offline

With many Docker networks and VPN routes, the human eye easily misses partial CIDR overlaps. You can compute intersections **offline from supplied CIDRs** without touching live networks or altering configs.

### 16.1. Gathering Data from Real Sources

| Source | Fields to extract | OS |
| --- | --- | --- |
| `docker network inspect` | `IPAM.Config[].Subnet` for each network in use | Docker Engine (local/remote) |
| `ip -4 route show` | Docker connected prefixes and VPN prefixes | Linux host/Engine VM |
| `ip -4 route` inside container | Connected prefix, gateway, policies if any | App Linux netns |
| `Get-NetRoute` | Windows VPN/physical adapter routes and metrics | Windows host |
| VPN/SD-WAN admin | Allowed/private prefixes, split-tunnel, site CIDRs | Network team/appliance |
| DNS logs | Real remote service IP and IPv4/IPv6 family | Client/container/proxy |

**Compare IPAM only against ranges authorized for access.** Never upload full internal network lists or sensitive IPs to public services.

### 16.2. Python Example Computing CIDRs Only

This code is an **academic example run on an authorized lab machine**, not a live worker script, and touches no network:

~~~python
from ipaddress import ip_network, ip_address

docker_nets = [
    ip_network("172.20.0.0/16"),
    ip_network("10.30.8.0/24"),
]
external_nets = [
    ip_network("172.20.31.0/24"),
    ip_network("10.30.0.0/16"),
    ip_network("10.70.0.0/16"),
]

for dn in docker_nets:
    for en in external_nets:
        if dn.version == en.version and dn.overlaps(en):
            print(f"OVERLAP Docker={dn} External={en}")

target = ip_address("172.20.31.45")
print("Docker subnet contains target:", target in docker_nets[0])
~~~

Expected output:

~~~text
OVERLAP Docker=172.20.0.0/16 External=172.20.31.0/24
OVERLAP Docker=10.30.8.0/24 External=10.30.0.0/16
Docker subnet contains target: True
~~~

`ip_network` also supports IPv6. Yet **a tool reporting overlap does not determine which route the kernel chooses**: verify namespace, FIB lookup, gateway, NAT, and packet flow. This merely filters **candidate conflict pairs**.

### 16.3. Do Not Confuse “Same Range” with “Same Broadcast Domain”

Two `172.20.0.0/16` networks—on Docker bridge and across VPN—**do not become the same Ethernet LAN** just by sharing IP ranges. ARP broadcasts do not automatically travel across routed tunnels to the corporate site. The container treating a remote IP as on-link causes **misplaced ARP**, not the Docker bridge magically broadcasting to servers across the VPN.

## 17. Five Diagnostic Scenarios to Distinguish

### Scenario A — Host Works, Container Times Out After Connecting VPN

**Context:** App container sits in `172.20.0.0/16`; VPN server IP is `172.20.31.45`. Host has VPN route `172.20.31.0/24`; container default gateway is `172.20.0.1`.

**Observations:** Host direct test to server IP over `tun0` PASSES. Container `ip route get 172.20.31.45` prints `dev eth0` with no `via`; bridge sees ARP for `172.20.31.45`, and VPN capture sees no container request.

**Conclusion:** **Container on-link subnet overlap** is the strong root cause. Raising DNS timeouts, opening `FORWARD`, or adding `--add-host` will not change the container's route. Durable fix: redesign the Docker subnet to avoid overlapping accessed private prefixes, under IPAM management and safe rollout.

### Scenario B — One Corporate `/24` Fails, Other Ranges Over VPN Work

**Context:** Docker network `10.30.8.0/24`; corporate VPN route `10.30.0.0/16`; failing server at `10.30.8.42`, healthy server at `10.30.9.42`.

**Observations:** `ip route get 10.30.8.42` on host or container picks Docker's connected `/24`; `10.30.9.42` picks the VPN `/16` route.

**Conclusion:** **Longest-prefix match** explains why only one subset of targets fails. Do not alter the default route when the collision occurs on a **more specific route**.

### Scenario C — Wrong Split-Tunnel DNS, No Docker Subnet Overlap

**Context:** Host VPN resolves `billing.corp.example` to `10.70.4.20`; container resolves it to a public IP lacking that service. Docker subnets use only `172.24.0.0/16`, intersecting no remote private prefixes.

**Observations:** Container route to `10.70.4.20` properly goes via default gateway; yet the app dials a public IP due to a different resolver.

**Conclusion:** Prioritize **split DNS/resolver config**, do not change Docker IPAM. Once DNS is fixed, still verify host VPN routing/NAT/ACLs.

### Scenario D — Container Routes Through Gateway Properly, VPN Policy Rejects Forwarded Traffic

**Context:** Container uses `172.24.0.0/16`; server is `10.70.4.20`; Docker subnet does not intersect VPN. Container routes to server `via 172.24.0.1`, and host route picks `tun0`.

**Observations:** SYN reaches host gateway, yet VPN client policy or firewall blocks **forwarded/SNAT traffic**, or the remote lacks a return route. Host-originated traffic still works.

**Conclusion:** This is **forwarding/NAT/host VPN security integration**, not CIDR overlap. Investigate that leg using gateway counters/proxies/logs rather than loosening VPN policy blindly.

### Scenario E — Docker Desktop on Windows Lacks `docker0` in `Get-NetRoute`

**Context:** Docker Desktop/WSL2 Engine uses bridge `172.20.0.0/16`; Windows host VPN carries remote subnet `172.20.31.0/24`. Running `Get-NetRoute` on Windows does not show `172.20.0.0/16`.

**Observations:** `docker network inspect` shows IPAM overlap; container `ip route get` picks `eth0` on-link; Windows browser still works via proxy/VPN.

**Conclusion:** Missing Docker routes in the Windows host table **do not rule out overlap inside the Linux container namespace**. Inspect the Engine/VM/WSL2 network context rather than editing the Windows routing table by guesswork.

### Scenario F — Server VIP Returns HTTP 502 When Docker Network Changes

**Context:** Reverse proxy inside a container has network `10.44.0.0/16`, upstream service at another site is `10.44.8.20`. Client→proxy TCP works yet proxy→upstream times out and returns HTTP 502/504.

**Observations:** Upstream DNS is right, proxy container `ip route get 10.44.8.20` outputs local `eth0`, and bridge sees ARP instead of SYN entering VPN. Proxy access logs show upstream connect timeout.

**Conclusion:** **Subnet overlap at the reverse proxy's container** can trigger 502/504, not client↔proxy network loss. Isolate **both TCP connections** and request IDs; do not edit client firewalls.

## 18. Two-Part Lab: Proving an Address Is Treated as On-Link

### 18.1. Lab Conditions

Use **simulated configuration snapshots and traces**, or an **organization-authorized Docker test environment**. This lab does not ask you to create/delete networks or toggle production VPNs. If using a real test host, send traffic only to endpoints you manage; avoid scanning whole subnets.

~~~text
Docker network app_net:
  CIDR = 172.20.0.0/16
  Gateway = 172.20.0.1

App container:
  IPv4 = 172.20.0.7/16
  Default = via 172.20.0.1 dev eth0

Corporate VPN:
  Route on Linux host = 172.20.31.0/24 dev tun0
  Remote API IP = 172.20.31.45:443

Observations:
  Linux host route get 172.20.31.45 -> tun0
  Container route get 172.20.31.45 -> dev eth0
  Docker bridge ARP who-has 172.20.31.45, no reply
  VPN capture shows no SYN from container in verified window
  Host curl DIRECT to remote API -> TCP/TLS/HTTP PASS
  Container curl DIRECT to remote API -> TCP timeout
~~~

### 18.2. Analysis

**Question:** Is DNS the cause? **Not per this evidence**, because the hostname already resolved to `172.20.31.45` and pinning the IP still times out.

**Question:** Is the host route wrong? **In the example, the host picks `tun0` properly**; yet the container never uses the host route if it treats the remote IP as on-link.

**Question:** Where were packets sent? The container tried ARP on the bridge for the remote address; because the remote host is not on the bridge and no suitable proxy ARP exists, neighbor resolution failed.

**Question:** Can you declare TCP/443 on the server closed? **No**; the client container never even emitted a SYN toward the server. Meanwhile the host completed TCP/TLS/HTTP over the VPN.

**Question:** What needs fixing? Redesign **Docker IPAM** so it does not overlap accessed remote private networks; deploy via a change plan rather than trying to make firewall rules carry ARP “across a VPN.”

### 18.3. Before/After Boundary Diagram

~~~mermaid
sequenceDiagram
    participant C as Container 172.20.0.7/16
    participant B as Docker bridge 172.20.0.1
    participant V as VPN tun0
    participant S as Server 172.20.31.45
    Note over C: Destination falls inside connected /16
    C->>B: ARP who-has 172.20.31.45?
    Note over B: No container/host holds that IP on bridge
    B--xC: No useful ARP reply
    Note over V,S: No TCP SYN reaches server in this test
~~~

After a **non-overlapping IPAM design** and controlled rollout, container routing to `172.20.31.45` will go **via the new Docker network's gateway** so the host/VPN can handle it. You still must verify **forwarding/NAT/return path**, since changing subnets does not automatically fix every policy.

## 19. Change Scenarios: How to Adjust a Docker Subnet Safely

**Do not run state-changing commands directly in this lesson.** The options below describe design trade-offs and blast radius, not an open runbook to modify production.

| Measure to consider | When appropriate? | Risks/caveats |
| --- | --- | --- |
| **Assign a dedicated CIDR to Docker user-defined network** | You control the Compose/app network and IPAM | Live networks usually need recreate/migration; container IPs change, downtime |
| **Configure Docker daemon `default-address-pools`** | Many user-defined bridges are auto-assigned by IPAM | Affects **new** networks primarily; does not auto-migrate existing IPAM |
| **Configure default bridge subnet** | Conflict on `bridge`/`docker0` network | Handled differently from user-defined networks; can affect many containers |
| **Change route/VPN prefix** | You manage VPN/SD-WAN and topology allows | Can affect entire sites/users; won't fix container on-link if connected overlap stays |
| **Re-address remote service/VPC or use translation** | Both domains must keep colliding ranges | High complexity: bidirectional NAT, mappings, DNS, audit, MTU, state, security |
| **Isolate context/Engine or move workloads** | Environments need duplicate ranges without talking | Must define explicitly which points need routing between domains |
| **More specific route in exact namespace** | Clear, approved route/next-hop design, lab-suitable | Fragile when VPN routes change, may violate subnet/L2 model; not a general fix |

### 19.1. Example Docker Engine IPAM Design (Reference Only)

One form of Docker Engine daemon configuration for address ranges allocated to **new networks**:

~~~json
{
  "default-address-pools": [
    {
      "base": "10.240.0.0/16",
      "size": 24
    }
  ]
}
~~~

`base=10.240.0.0/16` and `size=24` allow the allocator to carve **/24** subnets out of that base range for suitable networks. **The range `10.240.0.0/16` is illustrative ONLY and MUST NOT be assumed automatically safe**: before using any range, verify it against **all allocated VPN/site/VPC/overlay/cluster CIDRs**. Actual daemon config file paths vary by Engine/Desktop platform; never edit directly or restart the daemon without approval and a plan.

**Note:** changing `default-address-pools` does not automatically move existing `app_net` networks to new subnets. Docker's default bridge has its own addressing mechanism (e.g. Engine's `bip` parameter in some deployments), which is **not identical** to user-defined network IPAM. Some drivers/Swarm/Compose pull subnet configs from other sources.

### 19.2. Example Compose Network IPAM (Reference Only)

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
    ipam:
      config:
        - subnet: 10.240.10.0/24
~~~

This is syntax illustration, **not an instruction to create a Compose file or run `docker compose up`**. If a real project relies on static container IPs, reverse proxy upstream IPs, firewall allowlists, monitoring labels, service discovery assumptions, or network peerings, changing subnets has wide impact. Coordinate **CIDR governance** and execute under a release/rollback plan.

### 19.3. Mandatory Steps Before Changing a Subnet

1. Inventory live networks from the exact Docker Engine/context/node, container attachments, and Compose/Swarm configs.
2. Inventory corporate IP ranges: LAN, VPN split tunnels, cloud VPCs/VNets, site-to-site, overlays, peerings, remote services, both IPv4 and IPv6.
3. Choose an **unused CIDR confirmed by the network/IPAM team**, never picking an arbitrary RFC1918 block that “looks quiet.”
4. Check prefix overlaps programmatically, then verify routes/policies/neighbors on host and containers.
5. Map **blast radius**: containers requiring recreate, IP changes, dropped live sessions, affected firewall rules/proxies/static upstream IPs.
6. Snapshot configs/backups per policy; define **change window, approvers, notifications, and rollback**.
7. Validate in a **lab or equivalent staging environment** first; test service discovery, published ports, forward/NAT/VPN, and app monitoring.
8. After rollout, test routes from the exact namespace plus **positive/negative access tests**. Never measure with a single ping and call the system healthy.

## 20. Distinguishing Subnet Overlap from Duplicate IPs on One Docker Network

Two different errors:

| Error | Description | Characteristic evidence |
| --- | --- | --- |
| **Subnet overlap with VPN/remote** | Docker and a remote private range share IP space | `IPAM subnet` intersects VPN route, `ip route get` picks wrong interface/on-link |
| **Duplicate IP on same L2** | Two real endpoints receive the same IP on one bridge/VLAN | ARP/MAC mappings flip, gratuitous ARP, neighbor flapping, intermittent connectivity |

A Docker network managed by IPAM normally avoids assigning duplicate IPs to containers on that network, yet `macvlan`, external static IPs, manual route/host edits, and multi-Engine topologies can create edge cases. **Never call every `ARP FAILED` a duplicate IP**, and **never call every route overlap a MAC conflict**.

### 20.1. Docker Network Drivers Change How You Inspect

- **Bridge:** has veth/Linux bridge, connected route, common host forwarding/NAT.
- **Host network mode:** container shares the host network namespace in many Linux deployments; no separate bridge CIDR for flows like bridge mode.
- **None network mode:** no network connectivity beyond loopback unless supplemented; do not suspect VPN overlap.
- **Macvlan/ipvlan:** container has different L2/L3 integration; routes/neighbors/policies with the physical LAN are more complex than bridge.
- **Overlay/Swarm:** network addresses span multiple nodes and tunnels; compare overlap against underlay/overlay/VPN on the exact node and network scope.

**The first question is which network driver is the container using?** Read `docker network inspect` and the container's real mode before applying the `docker0` mental model.

## 21. Verifying IPv6 and Dual-Stack VPN Paths

A hostname having both `A` and `AAAA` records may cause apps to try **IPv6 before or after IPv4** per Happy Eyeballs and resolver policy. An IPv4 conflict does not automatically break IPv6, and vice versa.

~~~bash
# Read container and host IPv6 when authorized and tools exist
docker exec app-api sh -c 'ip -6 addr; ip -6 route'
ip -6 route show table main
ip -6 rule show

# If remote has an organization-authorized IPv6 address
ip -6 route get fd12:3456:789a::45
~~~

**ULA** `fc00::/7` is reserved for local IPv6 use, often `fd...` in private networks; if a Docker IPv6 subnet overlaps a remote ULA, compare prefixes just like IPv4. IPv6 uses **Neighbor Discovery (ND)** instead of ARP; Neighbor Solicitation on the bridge for a wrongly on-link remote IPv6 causes a similar failure. **ICMPv6 Packet Too Big/ND** must be permitted per policy for IPv6 to work; never block all ICMPv6 wholesale.

### 21.1. Distinguishing PMTU from Subnet Overlap

If TCP SYN and SYN/ACK already cross the VPN, yet TLS handshakes or large HTTP bodies hang, inspect:

- Inner IP packet MTU vs. outer VPN encapsulation, DF/Fragmentation Needed, or ICMPv6 PTB.
- TCP MSS option and MSS clamping per policy.
- TCP retransmissions/ACK/SACK in two-ended captures.
- Firewall ICMP/PTB, tunnel MTU, and server/backend processing.

A host pcap showing a `32 KiB` TCP payload can be **pre-segmentation GSO/TSO**, not proof wire frames exceed MTU. Changing Docker IPAM will not fix PMTUD once routes are already right.

## 22. Exercises with Answers

### Exercise 1 Data

~~~text
Container A:
  eth0 = 172.18.0.5/16
  connected = 172.18.0.0/16 dev eth0
  default via 172.18.0.1

Host VPN:
  172.18.34.0/24 dev tun0

Service 1:
  IP = 172.18.34.25
Service 2:
  IP = 10.60.2.30
~~~

**Question 1.** Which connected network of the container does Service 1 belong to?

*Answer:* `172.18.34.25` falls inside `172.18.0.0/16`, so the container can treat the destination as **on-link** on `eth0` and ARP instead of going through the default gateway.

**Question 2.** Does the host having a more specific VPN `/24` than Docker's `/16` enable the container to reach Service 1?

*Answer:* Not yet. The container must send packets **to the host gateway** to use the host route; if the container routes on-link, packets may never reach the gateway.

**Question 3.** Does Service 2 `10.60.2.30` share the same connected `/16` error?

*Answer:* No, because that IP is outside `172.18.0.0/16`. It normally goes via the default gateway, though still subject to host routing/NAT/VPN/policy.

**Question 4.** Which capture strengthens the hypothesis for Service 1?

*Answer:* Bridge shows ARP `who-has 172.18.34.25`; VPN egress shows no matching SYN during that window; route/neighbor entries align. Check capture drops and filters before finalizing.

### Exercise 2 Data

~~~text
Host FIB (same routing table/context):
  10.40.0.0/16 dev tun0 metric 50
  10.40.8.0/24 dev br-app metric 900
  default via 192.168.1.1
Destination = 10.40.8.99
~~~

**Question 5.** Which route wins and why?

*Answer:* `10.40.8.0/24 dev br-app` because **`/24` is more specific than `/16`**, even though metric 900 is higher than 50. Also verify policy routing tables before applying the rule.

**Question 6.** If the destination changes to `10.40.9.99`, which route matches?

*Answer:* Outside `10.40.8.0/24`; matches `10.40.0.0/16 dev tun0`.

**Question 7.** If the Docker network is `10.40.0.0/16` and the VPN is also `/16`, is the Docker route guaranteed to win?

*Answer:* No. Two equal-prefix routes depend on metric, routing table/policy, route type, and state; verify with `ip route get` in the exact context.

**Question 8.** If an app uses an HTTP proxy, can you apply the container's `ip route get <origin IP>` result to explain why the app failed?

*Answer:* Not by default. The app may only route to the **proxy IP**; the proxy resolves and connects to the origin. Confirm whether the request is actually direct or proxied.

### Exercise 3 Data

~~~text
Docker network: 10.88.4.0/24
VPN route:      10.88.0.0/16
Container DNS:  reports.corp.example = 10.88.4.77
Host DNS:       reports.corp.example = 10.88.4.77
Container app:  TCP timeout
Host app:       HTTP 200 via corporate proxy
~~~

**Question 9.** Is differing DNS the cause?

*Answer:* Both resolvers returned the exact same IP. Prioritize route/overlap while still recording proxy behavior and caches.

**Question 10.** Does HTTP 200 on the host prove the host's direct route to `10.88.4.77` works?

*Answer:* **No**, because the host app uses a corporate proxy. Concluding on the direct route requires a policy-permitted direct probe or matching logs/paths.

**Question 11.** Should you just add `extra_hosts` to pin the IP?

*Answer:* No. DNS already returned the right IP; pinning hostname/IP does not change the connected route to an overlapping target.

**Question 12.** Should you immediately change the Compose subnet to `10.240.10.0/24`?

*Answer:* Not yet. You must verify that range **does not belong to any LAN/VPN/VPC/overlay**, inventory networks and static IP dependencies, and plan recreation and rollback. Example ranges are not automatically safe.

### Advanced Questions

**Question 13.** Docker Desktop on Windows shows no Docker route in `Get-NetRoute`, so overlap cannot occur?

*Answer:* False. The Linux Engine inside the VM/WSL2 and container netns still hold connected routes; inspect Docker network IPAM and container routes.

**Question 14.** The remote service IP does not fall inside any Docker CIDR, yet TCP still times out. Is that enough to conclude IPAM is broken?

*Answer:* No. Check host forwarding/SNAT, firewall/VPN client policies, split DNS, remote listener, and return paths; overlap may be unrelated to this flow.

**Question 15.** When only IPv6 fails, is reading the Docker IPv4 bridge subnet enough?

*Answer:* Not yet. Check IPv6 ULA/prefix overlap, routing/ND/ICMPv6 PTB, AAAA records, and VPN IPv6 policies.

**Question 16.** After migrating the Docker network, container `curl` returns HTTP 200. Is acceptance testing finished?

*Answer:* Not yet. Check DNS, TLS verification/business HTTP, return NAT, outbound policies, service discovery, inbound published ports, other containers, and **negative tests** ensuring disallowed paths stay blocked.

## 23. Twelve-Step Practical Investigation Procedure

1. **Lock down the incident:** hostname/IP/port, DNS/TCP/TLS/HTTP error, UTC time, app container/host, VPN status, target site.
2. **Select the right Docker Engine/context:** `docker context show`, Linux/rootless/Desktop/remote Engine; bridge/overlay/host/macvlan driver.
3. **Inventory Docker IPAM:** `docker network ls` and `inspect` on **the network holding the failing container**; collect IPv4/IPv6 subnets, gateways, attachments.
4. **Locate the real container:** name/ID, PID if authorized, network namespace, multiple interfaces, routes/default gateway.
5. **Verify remote DNS:** host vs. container vs. proxy, real A/AAAA, used IP, split DNS/caching.
6. **Compare CIDRs:** Docker networks against VPN LAN/VPC/remote sites; check **both exact matches and partial overlaps** using CIDR math.
7. **Check FIB everywhere:** `ip route get destination` inside container, Engine host, Windows/WSL2 if relevant; read policy/VRF/marks and prefix specificity.
8. **Check neighbors/captures:** ARP/ND on container bridge, packets on host egress and VPN/tunnel, matched filters/NAT/time window.
9. **Check remaining layers:** forwarding/SNAT/conntrack/firewall/VPN client restrictions, remote ingress/reply, TCP/TLS/HTTP/QUIC logs.
10. **Form an evidence-backed hypothesis:** wrong on-link route? Wrong host route? DNS/proxy/NAT/PMTU mimic? Propose edits only after confirming the boundary.
11. **Design IPAM/change plan:** coordinate with network/VPN teams, avoid external ranges, quantify downtime, backup/rollback, and egress security.
12. **Validate:** re-test same container/URL/time/route, positive + negative security tests, multi-region/IPv4-IPv6, inbound/outbound, and monitor for recurrence.

## 24. Pre-Root-Cause Confirmation Checklist

| Question | Evidence gathered? |
| --- | --- |
| Does Docker CLI point to the exact Engine running the failing container? | |
| Which container network driver is active: bridge/overlay/host/macvlan? | |
| Were actual `IPAM.Config[].Subnet` and `Gateway` of the container recorded? | |
| Do any Docker subnets intersect VPN/site/VPC ranges by CIDR math? | |
| Does the remote IP resolve properly via DNS inside the app namespace? | |
| Is the app going DIRECT or via HTTP proxy? Who is the remote TCP peer? | |
| Inside the **container**, what `dev`/`via` does `ip route get` choose for the remote IP? | |
| On the **Engine host**, which Docker/VPN/LAN route does `ip route get` pick? | |
| Do policy routing/VRF/`fwmark`/WSL2/Desktop virtualization affect the lookup? | |
| Is there ARP/ND searching for the remote IP on the Docker bridge? | |
| Do matching packets leave over the VPN and reach the server? | |
| Have NAT/conntrack/firewall/return path been ruled out? | |
| Was TCP timeout separated from TLS/HTTP/PMTUD errors? | |
| Were capture filters, timestamps, and packet drops verified? | |
| Did the IPAM/network team confirm the new CIDR has no overlap? | |
| Are change approval, migration/rollback, and security negative tests ready? | |

## 25. Subnet Overlap Incident Report Template

~~~text
Incident ID, UTC date, clock offset across log/capture sources:
App symptom: hostname, protocol, port, timeout/status:
Source: Docker host/context/node, Engine version, Desktop/rootless:
Container name/ID, image, Compose/Swarm network, driver:
Container network attachments, IPv4/IPv6, mask, gateway:
Docker IPAM CIDRs, subnet source, and network creation time:
VPN/LAN/VPC/remote site CIDRs, split tunnel/route policies:
Resolved destination A/AAAA, actual IP, and direct/proxy path:
Overlapping subnet pairs / intersecting addresses:
Container route get destination; output source dev/via:
Engine host route get destination; metric/prefix/table:
Windows host/WSL2 routes if any; VRF, policy/fwmark:
Docker veth/bridge ARP/ND, failed neighbors:
Host egress VPN capture, server ingress, TCP seq/ack:
NAT/SNAT source IP, return path, firewall/conntrack counters:
TLS/HTTP/QUIC app logs and upstream request IDs:
Capture timing/filter/snaplen/drops/offload notes:
Cause supported by packets + routes and competing hypotheses:
New subnet/IPAM plan allocated by network team:
Blast radius (static IPs, endpoints, published ports, DNS, ACLs):
Change window, approvals, backup/rollback:
Validation across source container, host, peers, IPv4/IPv6:
Positive/negative egress tests, SLO, and post-change monitoring:
Bounded conclusion and responsible owner:
~~~

### 25.1. Example of a Non-Speculative Conclusion

> **Observations:** Docker network `app_net` uses `172.20.0.0/16`; the API container holds `172.20.0.7/16`. DNS returns `orders.corp.example=172.20.31.45`, falling inside both Docker `/16` and remote VPN `/24`. Host routing to `172.20.31.45` goes via `tun0`, yet container `ip route get` chooses `dev eth0` on-link.
>
> **Packet evidence:** Inside the same test window, captures on the Docker bridge show ARP `who-has 172.20.31.45` from the container; no corresponding SYN appears on VPN egress, while a direct probe from the host over VPN completes TCP/TLS and returns HTTP 200. Limitation: findings apply to the tested flow/namespace/time window, and captures were checked for zero drops.
>
> **Conclusion:** A routing mismatch **inside the container namespace caused by the Docker subnet overlapping the remote VPN prefix** is the strongest cause of the TCP timeout; there is no evidence of wrong DNS, a down server, or TLS errors for the container request since SYN never reached the server.
>
> **Action:** Coordinate with the IPAM/VPN team to choose a non-overlapping Docker subnet with a change/recreate plan and audit static IP/NAT/firewall/Compose dependencies; post-rollout verify container routes to the remote IP go via the Docker gateway and host routes go via VPN, TCP/TLS/HTTP PASS, other container services remain unaffected, and egress restrictions stay enforced.

## 26. Takeaways

**Subnet conflicts are addressing and routing-decision problems, not simple DNS or firewall bugs.** A remote IP can land inside a **container's connected subnet**, causing the container to send ARP/ND on the Docker bridge instead of sending packets via the host gateway/VPN. Or the **host** can hold a more specific Docker route than the VPN route, steering traffic out the wrong interface by **longest-prefix match**. Docker Desktop/WSL2, proxies, and rootless/overlay networking add extra layers, so always verify **the exact Engine, network driver, and namespace** before interpreting results.

Diagnostic sequence: **confirm real IP and direct/proxy → read Docker IPAM subnets → compare VPN/LAN/VPC CIDRs → `route get` inside container then on host → check bridge ARP/ND and VPN egress TCP/UDP → rule out NAT, firewall, return path, TLS/HTTP, MTU → propose approved non-overlapping IPAM → validate along the exact path plus negative security tests**. Never pick arbitrary RFC1918 subnets or modify production configs just to “test”; edit only once packets, routes, and logs converge on the root cause.
