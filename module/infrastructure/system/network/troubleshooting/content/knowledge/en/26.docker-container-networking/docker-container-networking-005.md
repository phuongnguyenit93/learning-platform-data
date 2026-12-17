# Checking Bridge, veth, and Outbound Paths Through the Host

A container repeatedly times out calling `https://api.demo.example/health`, while the same command succeeds on the Linux host. An operator sees interface `docker0` is `UP`, assumes the bridge is healthy, and tries restarting Docker. Yet the container may sit on a **user-defined bridge other than `docker0`**, the container's default route may be wrong, the host may not be forwarding packets, a firewall may block at `FORWARD`, NAT/MASQUERADE may not apply, container DNS may be failing, or the server may reply while the return path drops. The status `docker0 UP` alone rules out none of these scenarios.

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice a structured workflow from symptoms and blast radius to **network namespace, Linux bridge, veth pair, IP/routing, forwarding, firewall/NAT/conntrack, DNS, TCP/TLS/HTTP**, using measurements and packets/logs to locate the bottleneck **instead of modifying configs by guesswork**.

> **Default scope:** main diagrams and commands describe **rootful Docker Engine on Linux** using the standard bridge driver. Docker Desktop, rootless Docker, `network_mode: host`, `none`, macvlan/ipvlan, overlay, and network plugins have **different paths**; check the network type before applying bridge steps. `172.18.0.0/16`, `192.0.2.10`, `198.51.100.20`, and `api.demo.example` are only examples, not values from your host. Inspect only containers/hosts you are authorized to administer. Never run commands that modify networks, flush firewalls, or capture secret payloads for a “quick test” on production.

## 1. Learning Outcomes

Upon completion, learners can:

1. Distinguish a Docker **bridge network**, a Linux **bridge device**, a **veth** pair, a network namespace, and the **host uplink**.
2. Identify which network mode and network a container uses, plus its IP/gateway/DNS and veth/bridge without **guessing `docker0`**.
3. Trace the path `container→bridge→host routing→forwarding/firewall→SNAT/physical uplink→remote`, as well as the return path.
4. Check L2: veth state, peer ifindex/iflink, bridge membership, ARP/IPv6 Neighbor Discovery, and forwarding database (FDB).
5. Check L3: default route, source address, host routes, IP forwarding, policy routing/VRF, NAT MASQUERADE, conntrack, and `FORWARD` firewall.
6. Distinguish **container egress**, **host-originated traffic**, **container-to-container**, **ingress port publishing**, and **DNS name resolution**.
7. Use `docker inspect`, `docker network inspect`, `ip`, `bridge`, `ss`, `nft`/`iptables`, `conntrack`, `tcpdump`/Wireshark, and test apps with read-only/bounded scope.
8. Pinpoint whether packets stop at container, veth, bridge, host, uplink, remote, or **return path** using multi-point captures/counters rather than concluding from a single `ping` or rule hit.
9. Recognize exceptions involving rootless/Desktop/host/overlay, dual-stack IPv6, DNS, PMTU, published ports, and firewall policy conflicts.
10. Write a report covering current state, evidence, limitations, remediation options, and post-approval verification checks.

## 2. Mental Model: Layers and Observation Points

| Component | Role in rootful Linux Docker bridge | Does NOT prove by itself |
| --- | --- | --- |
| **Container network namespace** | Holds its own interfaces, addresses, routes, sockets, and sometimes firewall view | Actual traffic left the physical host NIC |
| **`eth0` inside container** | Namespace-side end of the veth pair (name may vary) | Always attached to `docker0` |
| **Host-side veth peer** | Port attached to Linux bridge, carrying Ethernet frames across the veth pair | External Internet works |
| **Linux bridge `docker0` or `br-*`** | L2 switching between bridge ports/containers and host L3 interface | Host `FORWARD`/NAT for egress is right |
| **Bridge gateway IP** | Host address on container subnet, usually the container's next hop | Gateway has a return route to remote |
| **Host routing/forwarding** | Routes between bridge and WAN (and back) | Firewall/NAT allows all traffic |
| **Netfilter/nftables/iptables** | Forward policy, DNAT/SNAT/MASQUERADE per config/backend | An allow counter guarantees HTTP success |
| **Conntrack** | State enabling NAT/return traffic in many configurations | Entry exists means response reached app |
| **Host uplink** | Physical NIC, VPN, bond, VLAN, or vNIC carrying packets outward | Remote service and DNS/TLS/HTTP work |
| **Remote endpoint/proxy** | Receives packets, processes/forwards, or returns response | IP/TCP ACK equals business success |

**Distinction:** a container can have `eth0` and a valid IP with the bridge link `UP`, yet still have no Internet access because IP forwarding is off, firewall blocks it, NAT is invalid, return route is missing, or TLS/HTTP fails. Diagnosis must inspect **layer by layer and direction by direction**.

## 3. Reference Topology: Egress Through a Linux Host

Assume a user-defined bridge with subnet `172.18.0.0/16`, gateway `172.18.0.1`, container A `172.18.0.2`. Linux host has WAN NIC `ens192` with illustrative IP `192.0.2.10`. Remote test endpoint is `198.51.100.20:443`.

```mermaid
flowchart LR
    subgraph CN["Container network namespace"]
        APP["App TCP/443 request"]
        CE["eth0: 172.18.0.2/16<br/>default via 172.18.0.1"]
        APP --> CE
    end
    CE <--> VH["vethXYZ (host peer)"]
    VH <--> BR["Linux bridge br-...<br/>gateway 172.18.0.1"]
    BR --> F["Host IP routing<br/>FORWARD policy + conntrack"]
    F --> NAT["SNAT/MASQUERADE (if configured)"]
    NAT --> WAN["Host uplink ens192<br/>192.0.2.10"]
    WAN <--> REM["Remote 198.51.100.20:443"]
```

**Conceptual sequence:** the container routes the packet to the gateway address, resolves the gateway MAC via ARP/ND, and transmits the Ethernet frame across the veth; the bridge delivers the frame to the host L3 stack; the host determines the egress route, applies forwarding/firewall/conntrack and typically SNAT per Docker bridge policy, and sends it out the uplink. Reply packets must return to the host, traverse reverse NAT/stateful forwarding, and cross the bridge/veth back to the container.

**Caution:** this diagram is a logical model, not the exact ordering of every netfilter hook, XDP, TC/eBPF, or Docker backend across all versions. **The Linux bridge switches at L2**, while the host **routes/NATs at L3/L4**; those two roles are not a single operation.

### 3.1. IPs and MACs on Both Segments

```text
Container:
  eth0 IP 172.18.0.2/16
  default via 172.18.0.1 dev eth0

Host:
  bridge br-<id> IP 172.18.0.1/16
  physical uplink ens192 IP 192.0.2.10/24
  default route via upstream router on ens192

Before SNAT (container->host bridge):
  IP src 172.18.0.2:51422, dst 198.51.100.20:443
After SNAT (host WAN, when MASQUERADE applies):
  IP src 192.0.2.10:<translated-port>, dst 198.51.100.20:443

Reply WAN:
  IP src 198.51.100.20:443, dst 192.0.2.10:<translated-port>
Reply after reverse NAT:
  IP src 198.51.100.20:443, dst 172.18.0.2:51422
```

Source port **may be preserved or translated** depending on NAT collisions/policy; do not assert PAT always rewrites the port. Packets on veth/bridge versus WAN can have different source IPs due to SNAT, yet must correlate by tuple/conntrack/timestamps and TCP SEQ/ACK; if a TCP proxy terminates the connection, sequence spaces differ too.

## 4. First Identify the Exact Network Mode

Do not start with `docker0`. Docker supports multiple networking models; the same symptom “container cannot reach outside” has different boundaries.

| Network mode | Typical path | Uses bridge/veth as in diagram? |
| --- | --- | --- |
| **Default bridge** | Rootful Linux Docker, usually `docker0` | Usually veth→`docker0`, verify in reality |
| **User-defined bridge** | Each network has its own bridge, usually named `br-...` | Usually veth→corresponding bridge |
| **host** | Container shares host networking stack | **No** isolated container eth0→Docker bridge as shown |
| **none** | Container typically has loopback only | No default outbound path |
| **container:<id>** | Shares network namespace with another container | Inspect the shared container's namespace |
| **macvlan/ipvlan** | Container attaches at L2/L3 per that driver | Does not follow standard Docker bridge/veth pattern |
| **overlay / swarm** | VXLAN/overlay, distributed dataplane | Adds encapsulation/peers, not just one bridge |
| **rootless Docker** | User-space network stack like slirp4netns/pasta depending on setup | No `docker0` in host root namespace automatically |
| **Docker Desktop** | Docker Engine may run inside a VM | The “real” Linux host may live inside the VM, not the desktop OS |

### 4.1. Safe Commands to Identify Mode

```bash
# Inspect only an authorized container; replace <container> with real name/ID.
docker inspect --format \
  'name={{.Name}} running={{.State.Running}} pid={{.State.Pid}} network_mode={{.HostConfig.NetworkMode}}' \
  <container>

# View network attachments/IP/gateway of that specific container.
docker inspect --format '{{json .NetworkSettings.Networks}}' <container>

# List network objects with names and drivers.
docker network ls
```

`docker inspect` can print sensitive metadata; **never dump full container configuration including environment variables** into tickets or public channels. Commands reading the Docker API may require access to the Docker daemon socket, which is highly privileged; never add users to the `docker` group just for a one-off read.

### 4.2. The Docker API Endpoint May Not Be the Host You Are Sitting On

```bash
# Read local Docker context only; check whether it points to a remote daemon or Desktop?
docker context show
docker context ls
docker info --format 'OperatingSystem={{.OperatingSystem}} OSType={{.OSType}}'
```

If the CLI points to a **remote Docker context**, `ip link` in your local shell belongs to a different machine from the host running containers. With Docker Desktop, Linux bridges/veths reside inside the VM; running `ip link` on macOS/Windows will not show those bridges like a rootful Linux host. Always confirm host/daemon identity before comparing counters.

## 5. Observation Preflight: Do Not Touch Configurations

Record an “evidence envelope” before probing:

```text
Incident ID / UTC time / timezone:
Client host + Docker daemon context/OS:
Container name/ID (redacted in shared ticket), running state/PID:
Docker network mode, network ID, bridge driver/options:
Container namespace (inode), eth interface, IP/IPv6/gateway:
Host bridge name/IP/ifindex, veth peer mapping:
Host uplink IP/interface/VRF, route to destination:
Effective DNS server/resolv.conf (secrets redacted):
Host IP forwarding and relevant firewall/NAT backend:
Counter epoch/boot ID, capturing interface, dropped capture packets:
Target protocol/host/IP:port + test window + permissions:
```

**Do not run right away:** `docker network rm`, `docker network disconnect/connect`, `docker restart`, `ip link set down`, `sysctl -w net.ipv4.ip_forward=1`, `iptables -F`, `nft flush ruleset`, `conntrack -F`, or ad-hoc DNS/MTU edits. Those commands can disrupt many containers, wipe NAT/established states, and destroy investigative evidence.

## 6. Identify the Network and Corresponding Bridge

### 6.1. Read the Docker Network Object

```bash
# Assuming container is attached to user-defined network 'app_net'.
docker network inspect app_net

# Print fewer fields if Docker CLI version supports Go templates:
docker network inspect --format \
  'name={{.Name}} id={{.Id}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}} options={{json .Options}}' \
  app_net
```

Fields to read: whether `Driver` is `bridge`, `IPAM.Config` `Subnet`/`Gateway`, `Internal`, `Options` such as bridge name/NAT, attached containers, and endpoints. `Internal=true` may intentionally isolate the network from external routing (details depend on Docker/network implementation); **do not call lack of Internet a bug** when design intentionally forbids external connectivity.

### 6.2. Bridge Names Can Be Set via Options

- The default bridge on rootful Linux Docker Engine is usually named `docker0`.
- A user-defined bridge network usually creates a bridge named `br-<network-id-prefix>`, though it can be overridden via driver options (e.g. `com.docker.network.bridge.name`).
- **Do not assume** every bridge starting with `br-` belongs to Docker, nor that `docker0` carries the container in question.
- If Docker networking is managed by another plugin/CNI or rootless, do not apply these naming rules.

### 6.3. Correlate with the Real Linux Bridge

```bash
# On the actual Linux host of the Docker daemon, read-only.
ip -br link
ip -d link show type bridge
ip -j addr show

# List ports attached to Linux bridges
bridge link show

# For a confirmed bridge name, e.g. br-app:
ip -d link show dev br-app
ip -4 addr show dev br-app
```

`br-app` is only an example: substitute the actual bridge from `docker network inspect` or host config. Bridge status `UP` does not confirm the right veth port is attached, container routes are valid, or host forwarding/NAT works.

## 7. veth Pairs: Two Ends in Two Network Namespaces

A **veth** is a directly connected virtual interface pair: packets transmitted into end A appear out of end B. In common rootful Docker bridge setups, one end is typically named `eth0` in the container netns, while the other end is named `veth...` in the host namespace and enslaved as a bridge port.

```mermaid
flowchart LR
    subgraph CONT["Container netns"]
        E["eth0<br/>ifindex 5<br/>iflink 27"]
    end
    E <-- "veth pair" --> V["host vethXYZ<br/>ifindex 27<br/>master br-app"]
    V <--> B["br-app<br/>172.18.0.1/16"]
```

`ifindex 5/iflink 27` are **illustrative only**, not fixed IDs. In Linux, `ifindex` is the interface identifier inside a namespace, while a veth's `iflink` normally references the **peer's ifindex in the other namespace**. Many tools render this as `eth0@if27` or `vethXYZ@if5`.

### 7.1. Inspecting the Container Side

```bash
# Run only if container has 'ip' (minimal images may lack it).
docker exec <container> ip -d link show
docker exec <container> ip -j addr show
docker exec <container> ip -4 route show
docker exec <container> ip -6 route show

# Read peer link index from sysfs if container has a shell and path:
docker exec <container> sh -c 'cat /sys/class/net/eth0/ifindex; cat /sys/class/net/eth0/iflink'
```

**These are read-only network state commands**, yet `docker exec` spawns a process inside the container; that may be disallowed on production workloads or fail if the image lacks a shell/`ip`. Do not install `iproute2` into production containers just to debug without change control. If the container lacks `ip`, inspect the namespace from the host when authorized.

### 7.2. Inspecting the Host Side and Matching Peers

```bash
ip -d link show
bridge link show

# For the identified host veth:
ip -d link show dev vethXYZ
cat /sys/class/net/vethXYZ/ifindex
cat /sys/class/net/vethXYZ/iflink
```

Match **container `eth0` `iflink` = host `veth` `ifindex`** at the same point in time; verify the reverse direction, namespace, bridge membership, and container ID. If the container restarts and its netns/veth are recreated, old mappings become invalid; record timestamps and never treat `ifindex` as a permanent key.


## 8. Reading the Network Namespace from the Host When the Container Lacks Tools

Minimal containers may lack `ip`, `ping`, `ss`, or a shell. Never install tools into a running image just to investigate. If you **have administrative privileges on the Linux host and authorization for the container**, you can inspect the container process's **network namespace** with host binaries via `nsenter`.

### 8.1. Get the Running PID and Verify Identity

```bash
# Only on the actual Docker daemon/host; substitute real container.
docker inspect --format \
  'running={{.State.Running}} pid={{.State.Pid}} id={{.Id}}' \
  <container>

# Store PID in a variable if permitted; do not run when container is stopped.
PID=$(docker inspect --format '{{.State.Pid}}' <container>)
printf 'PID=%s\n' "$PID"
```

**Prerequisites:** confirm `Running=true` and `PID` is a **positive integer belonging to the target container**. Avoid `PID=0` or a stale PID after a restart. `docker inspect` returns the PID on the Docker daemon host; if the CLI points to a remote Docker context, that PID does not refer to a process on your local shell machine.

### 8.2. Read the netns Without Changing the Host Namespace

```bash
# On the exact Linux Docker Engine host with approved permissions.
# -n switches only the network namespace for the process launched by nsenter.
sudo nsenter --target "$PID" --net ip -d link show
sudo nsenter --target "$PID" --net ip -j addr show
sudo nsenter --target "$PID" --net ip -4 route show table all
sudo nsenter --target "$PID" --net ip -6 route show table all
sudo nsenter --target "$PID" --net ip -4 rule show
sudo nsenter --target "$PID" --net ss -tan
```

`nsenter` **spawns a process running a command inside that namespace** without modifying the running PID/container's network when the command is read-only. Still, these commands require namespace privileges and may be restricted by policy; **never use `--privileged`, grant `CAP_SYS_ADMIN`, or join the host PID namespace** just to observe. `nsenter --net` does not switch the **mount namespace**, so reading `/etc/resolv.conf` via host mounts may **not show the container's resolver file**; to view the container's file, run read-only `docker exec <container> cat /etc/resolv.conf` if available and permitted, or obtain it from owner-provided config/runtime.

### 8.3. Matching iflink Inside the netns with the Host veth

Example:

```text
Inside container netns:
  5: eth0@if27: ... state UP ... link-netnsid 0
  /sys/class/net/eth0/ifindex = 5
  /sys/class/net/eth0/iflink  = 27

On host namespace:
  27: vethc01@if5: ... master br-app ... state UP

Linux bridge membership:
  vethc01 listed under br-app
```

Here, **host ifindex 27** corresponds to the peer of container `eth0`; `ifindex 5` inside the container may match an unrelated interface's index on the host without conflict because namespaces are independent. Cross-check container ID/network attachment and timestamps to avoid confusion during rapid veth churn.

## 9. Checking L2 State: Bridge Ports, MACs, and FDB

A bridge is an **L2 switch** in the kernel. It uses MAC/port state and its Forwarding Database (FDB) to switch Ethernet frames between veth ports or deliver frames to the host stack via the bridge interface. **Not every packet leaving a container for the Internet is “switched” by the bridge directly to the physical NIC as a bridge port:** in a typical topology, the bridge gateway lives on the host, so frames enter **host L3 routing** before leaving for the WAN.

### 9.1. Observation Commands

```bash
# On the actual Linux host:
ip -d link show type bridge
bridge link show
bridge fdb show

# For the bridge identified from inspect:
bridge fdb show br br-app

# MAC/MTU/operstate of bridge and veth:
ip -d link show dev br-app
ip -d link show dev vethc01
```

`bridge fdb show` lists MAC→port mappings, including local/permanent/learned entries; **not seeing a MAC in the FDB at a given instant does not mean no packets exist**: dynamic entries age out, some addresses are not yet learned, and bridge forwarding varies with flags, VLAN filtering, or offload. Verify MACs of container `eth0`, host `veth`, and bridge, plus ARP/neighbor state before blaming L2.

### 9.2. Bridge Membership Matters More Than Interface Names

A veth pair existing while the host peer **does not belong to the bridge holding the container's gateway** can prevent ARP resolution for the gateway. Conversely, a veth on the right bridge with link `DOWN`, STP blocking, or VLAN filtering policy can stop frames from forwarding. Check:

- `master br-app` on the host veth; interface `UP`/carrier/operstate.
- Bridge link state, bridge port flags/learning, STP state if enabled.
- Bridge VLAN settings and PVID if Docker/host actually uses VLAN filtering: `bridge vlan show`.
- Source/destination MAC addresses, FDB, and ARP/ND packets on the exact veth/bridge.
- Host gateway interface having an IP in the matching subnet.

Do not enable promiscuous mode, disable STP, or modify bridge membership by guesswork; those are **changes that can impact the entire network**.

## 10. ARP and Neighbor Discovery: Can It Reach the Gateway?

For container `172.18.0.2` to send packets outside its subnet, it typically needs the MAC of gateway `172.18.0.1` via ARP (IPv4) or Neighbor Discovery (IPv6). If next-hop MAC resolution fails, packets cannot leave at L2 even when the routing table has a default route.

### 10.1. Reading Neighbor State

```bash
# Inside container, if iproute2 exists:
docker exec <container> ip -4 neigh show
docker exec <container> ip -6 neigh show

# Or inside exact container netns using host binary (when authorized):
sudo nsenter --target "$PID" --net ip -4 neigh show
sudo nsenter --target "$PID" --net ip -6 neigh show

# Host bridge neighbor entries (host namespace):
ip -4 neigh show dev br-app
ip -6 neigh show dev br-app
```

States `REACHABLE`/`STALE`/`DELAY`/`PROBE` and `INCOMPLETE` mean different things; `STALE` **is not automatically an error**, as the entry may still be valid though not recently confirmed. Persistent `INCOMPLETE` while the app calls the gateway suggests a neighbor resolution issue; inspect ARP requests/replies or IPv6 NS/NA on veth/bridge and the gateway stack.

### 10.2. Do Not Rely on ping as Sole Proof

```bash
# Example only if gateway and ICMP permissions are confirmed:
docker exec <container> ping -c 3 -W 1 172.18.0.1
```

If pinging the gateway fails yet ARP/neigh resolves, the gateway may block ICMP Echo or the container image lacks `ping`. If pinging the gateway succeeds, you have verified **part of container→host gateway reachability**—not host NAT, WAN/Internet, DNS, TCP/443, TLS, or the HTTP app.

## 11. Checking Routes and Source IP Inside the Container

### 11.1. State to Read

```bash
# Container already has iproute2; otherwise use nsenter as in section 8.
docker exec <container> ip -4 addr show
docker exec <container> ip -4 route show
docker exec <container> ip -4 rule show
docker exec <container> ip -4 route get 198.51.100.20

# IPv6 if network actually enables it and app uses IPv6:
docker exec <container> ip -6 addr show
docker exec <container> ip -6 route show
docker exec <container> ip -6 route get 2001:db8::20
```

Reference state:

```text
172.18.0.2/16 dev eth0
172.18.0.0/16 dev eth0 proto kernel scope link src 172.18.0.2
default via 172.18.0.1 dev eth0
ip route get 198.51.100.20:
  198.51.100.20 via 172.18.0.1 dev eth0 src 172.18.0.2
```

**This is illustrative output**, not a guarantee Docker always uses that subnet/gateway. `ip route get` simulates a route lookup in the namespace for the provided arguments; it **sends no packets** and does not confirm firewall/NAT/remote services work. With multiple attached networks, a container can have multiple routes, metrics, and source IPs; check the exact source chosen for the real destination rather than just reading the first network's IP.

### 11.2. Container Lacking a Default Route

If a container belongs to an `--internal` network or uses `network_mode: none` by design, **having no route to the Internet can be completely intentional**. If an app is expected to need egress, check network mode/attachments/`Internal`, policy, and owner first. Never run `ip route add default ...` in a production container; routes managed by Docker/network plugins may be overwritten on restart and cause config drift.

## 12. Host L3 Routing: Does the Gateway Know the Way Out?

A packet from `172.18.0.2` to `198.51.100.20` arrives at the Linux host bridge gateway. The host must have an **egress route** (and in routed/no-NAT setups, the return path must also know the container subnet).

### 12.1. Reading Routes, Policy Rules, and Uplink

```bash
# On the Docker daemon's Linux host:
ip -4 route show table all
ip -4 rule show
ip -6 route show table all
ip -6 rule show
ip -br addr
ip -d link show

# Illustrative route lookup; sends no packet:
ip -4 route get 198.51.100.20
```

Note: `ip route get DEST` on the host computes a **host-originated route** in the default context. **Forwarded packets from a bridge** can hit different policy routing based on `iif`, source, `fwmark`, or VRF. To simulate a forwarded context, iproute2's `ip route get` supports `from`/`iif`, yet that remains a **lookup simulation**, not a substitute for packet/conntrack/firewall evidence. Check the host's routing tables/rules and routing domain.

### 12.2. IP Forwarding Is Necessary, Not Sufficient

```bash
# Read-only, host namespace:
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
```

When a Linux host routes IPv4 between a Docker bridge and WAN, `net.ipv4.ip_forward=1` is normally required for forwarding. Yet even when `=1`, `FORWARD` firewall/nftables/conntrack/NAT can still block packets. If `=0`, verify the **exact namespace/backend/rootless path and design intent** before calling it a bug. Never run `sysctl -w` casually; Docker or administrators may manage the flag per policy.

**Important:** if network mode is `host` or traffic uses a user-space proxy, packet paths do not follow `bridge→host FORWARD`. Do not apply rootful bridge `ip_forward` logic to rootless `slirp4netns` just because a container hits a TCP timeout.

## 13. Forwarding Firewall: FORWARD Differs from INPUT

Packets traversing the host from a container to a remote host **are not the same as packets destined for a service on the host itself**. With rootful Linux bridge routed egress, inspect the **FORWARD hook** (and Docker-managed chains/nft rules), not just `INPUT`. External packets to a published port may undergo DNAT and forward to the container, while host-originated requests take another path.

| Packet type | Logical path | What to check |
| --- | --- | --- |
| Host runs `curl remote` | Local host `OUTPUT→POSTROUTING→uplink` | Host output policy, route, DNS/TLS |
| Container calls remote | `Container→bridge→host FORWARD→NAT→uplink` | `FORWARD` policy, NAT/conntrack, route |
| Remote replies to container | `Uplink→conntrack reverse NAT→FORWARD→bridge→veth` | State/return route/filter |
| Container calls host gateway | `Container→bridge→host local INPUT` | Host listener/policy, not the Internet egress path |
| Remote calls published host port | `Uplink→DNAT/proxy→container` or host listener | Published mapping, policy, DNAT, proxy |
| Container A calls B on same bridge | L2 bridge/veth, potentially via bridge netfilter/policy | Bridge ports, endpoint isolation, L2/ACL |

### 13.1. Viewing Policy on the Active Backend

```bash
# Read-only; required permissions depend on host.
sudo -n nft -a list ruleset

# If the system uses the iptables compatibility backend:
sudo -n iptables -t filter -S
sudo -n iptables -t filter -L FORWARD -n -v -x
sudo -n iptables -t nat -S
```

Docker can use either an iptables backend or an nftables backend depending on version/configuration; some hosts run nftables via `iptables-nft` alongside non-Docker policies added by admins/cloud/CNI. **Do not assume the `DOCKER-USER` chain exists on every backend.** In iptables Docker-managed deployments, `DOCKER-USER` is typically where administrator policies belong; on an nftables backend or other paths, inspect the **actual hook priorities and ruleset**. **An ACCEPT in one chain does not guarantee packets are not dropped in another chain/hook.**

### 13.2. Watch Out for Host Firewall Managers

`ufw`, `firewalld`, nftables services, and Docker can interact unexpectedly if an operator inspects **only one tool**. Rules can be inserted in different orders depending on the network manager/runtime. Before proposing an allow rule, record:

- Policy/ruleset owner, backend, and managing service.
- Chain/hook, priority, interface matches, source/dest, conntrack state.
- Rule hit counters **before and after** a test—can they isolate this flow?
- Blast radius of changing the rule and rollback plan.

Never run `iptables -P FORWARD ACCEPT`, `iptables -F`, `ufw disable`, `systemctl stop firewalld`, or `nft flush ruleset` to “verify”; those actions can expose networks against policy or break other containers.

## 14. NAT/SNAT/MASQUERADE: Which Source IP Does the Container Use Outbound?

In typical rootful IPv4 bridge setups, Docker may configure **MASQUERADE/SNAT** so a container's private IP goes out under the host uplink's IP. When external networks have no route back to the container subnet, SNAT establishes the return path via conntrack. However, Docker offers routing/gateway/NAT modes, `internal`, `enable_ip_masquerade`, and external policies, so **never assume every bridge always SNATs**.

### 14.1. Checking Docker Network Options and NAT Rules

```bash
# Docker network object containing driver/ipam/internal/options:
docker network inspect app_net

# Read-only, backend-dependent:
sudo -n iptables -t nat -S
sudo -n nft -a list ruleset
```

In an iptables NAT backend, rules might match `-s 172.18.0.0/16 ! -o br-app -j MASQUERADE`, yet **do not apply that specific command to a host** without knowing its setup. Some routed/no-NAT networks rely on external routes to the container subnet. If a bridge is an internal network, having no MASQUERADE to the Internet can be **by design**.

### 14.2. Evidence That SNAT Is Happening

| Capture point | Expected source IP in SNAT example | Note |
| --- | --- | --- |
| Container `eth0` outbound | `172.18.0.2` | Pre-NAT source |
| Host veth peer outbound | `172.18.0.2` | Depends on hook/capture position |
| Host bridge outbound | `172.18.0.2` | Bridge may show both directions/duplicate frames |
| Host WAN NIC `ens192` outbound | `192.0.2.10` | Only when SNAT/MASQUERADE applies |
| Remote server ingress | `192.0.2.10` (or upstream NAT) | ISP/VPN/proxy may NAT further |

Do not rely on an **unchanged source port** as the sole condition to match pre/post-NAT traffic, since PAT can rewrite ports on collision. Correlate timestamps, destination, translated tuples/conntrack, TCP SEQ/ACK, or UDP application sequence. If a transparent proxy/TCP terminator sits inline, the new stream will not necessarily share SEQ numbers.

## 15. Conntrack and the Return Path

Many Docker/Linux NAT/forwarding configs use **conntrack** to maintain original/reply tuple mappings and state. An outbound WAN TCP flow holds state so that when replies return to the host, packets undergo **reverse NAT** back to the container. Yet having a conntrack entry **does not mean** packets reached the app or TLS/HTTP succeeded.

### 15.1. Read-Only Conntrack Observation

```bash
# Only when CLI/permissions are available:
sudo -n conntrack -S

# A specific flow, filtered purposefully if authorized:
sudo -n conntrack -L -p tcp --orig-src 172.18.0.2

# Read-only current usage (gauge):
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

`conntrack -L` can reveal internal IPs/ports across many flows; **never export the full table externally**. CLI flags depend on version and protocol family; verify the exact namespace/zone and user privileges. `nf_conntrack_count` is a gauge and `max` is the cap; seeing low counts at two instants **does not rule out** table exhaustion between them. `conntrack -S` reports per-CPU/aggregate counters; compare within the same epoch/time.

### 15.2. When the Return Path Drops

Suppose a WAN pcap sees container-originated SYN SNATed to `192.0.2.10:41000` and the remote sends SYN-ACK back to that source. If host WAN ingress sees SYN-ACK yet bridge/container does not:

1. Check NAT original/reply tuples and conntrack state/zone/timeouts.
2. Check host `FORWARD`/nftables and reverse NAT mapping.
3. Check the reverse route toward the bridge subnet.
4. Check `rp_filter`/anti-spoofing or per-interface firewall policies (if applicable).
5. Check capture point/filter, namespace, local routes, and packet drops.

**Do not say the remote server failed to respond** once SYN-ACK appears on host WAN; the suspect boundary is now **WAN ingress→container ingress**. Never flush conntrack to test: doing so can sever thousands of established connections.

## 16. DNS Inside Containers: Different from Host, Different from Bridge

A container may **reach remote IPs fine yet fail to resolve hostnames**. Docker handles DNS per network type and daemon/container configuration:

- On **user-defined networks**, Docker typically provides an **embedded DNS resolver `127.0.0.11`** inside the container namespace to resolve container/service names and forward queries as configured.
- On the **default bridge**, containers may inherit resolver config from the host/daemon differently and do not automatically get user-defined bridge service discovery.
- Custom `--dns`, Compose `dns:`, or Docker daemon DNS policies can alter behavior; apps with built-in resolvers can also bypass the OS.
- **`127.0.0.11` is loopback inside the container network namespace**, not a host DNS daemon listening on `127.0.0.11`.

### 16.1. Reading the Actual Resolver Inside the Container

```bash
# Only if container has cat/shell; do not print secrets.
docker exec <container> cat /etc/resolv.conf

# On some images with getent / nslookup:
docker exec <container> getent ahosts api.demo.example

# Compare with host: host resolver may use a DIFFERENT namespace/path
resolvectl status
```

When a container lacks a shell/`cat`, use authorized host/runtime metadata or instrumentation rather than **assuming the Linux host's `/etc/resolv.conf` matches the container's**. For DNS failures:

1. Confirm the actual hostname/endpoint the app needs and the exact `NXDOMAIN`/`SERVFAIL`/timeout error.
2. Check container DNS server config, network attachment, and search domains.
3. Measure queries/responses at the resolver/socket with authorized tools without flooding queries.
4. Check Docker embedded resolver/daemon forwarding and host→upstream DNS path if relevant.
5. If names resolve to IPv6 first, check IPv6 routing/egress and app fallback; hostname errors are sometimes **address family selection**.

**Host `getent` succeeding does not prove container DNS works**, since resolvers, namespaces, search domains, and source/routes differ. **IP connect succeeding does not prove DNS works.** And even successful DNS resolution does not prove end-to-end TCP/TLS/HTTP.

## 17. Ordering Probes from L2 to Application

Assuming you have confirmed rootful bridge mode, container IP/gateway, remote IP, and test authorization, pick small probes:

| Step | Test and observation point | If it passes | If it fails |
| --- | --- | --- | --- |
| 1 | Container `ip addr/route` | Valid source and default/connected routes | Check attachment, mode, route intent |
| 2 | Container ARP/ND to gateway | Neighbor resolution works | Bridge/veth, VLAN/ARP/ND |
| 3 | Container → gateway ICMP (if permitted) | Part of local path works | Insufficient to blame network due to ICMP policy |
| 4 | Container → remote IP TCP/443 | L3/L4 egress to peer / SYN-ACK works | Capture bridge/WAN, `FORWARD`/NAT/route |
| 5 | Container → hostname DNS | Resolver returns expected result | Embedded DNS/daemon/upstream/source |
| 6 | Container → hostname HTTPS | TLS/HTTP from right peer completes | Separate cert/proxy/status/backend |
| 7 | Compare host-originated test | Control reference | Host `OUTPUT` differs from container `FORWARD` |
| 8 | Capture return path | Reverse-NAT packets reach container | Isolate between WAN ingress and bridge/veth |

With `curl`, measure DNS/connect/TLS/TTFB/total components. With HTTPS, HTTP payloads are encrypted on the wire; TCP captures alone cannot inspect URI/status without authorized decryption. **Never ask to export TLS session secrets on production** just for easier viewing.


## 18. Small TCP/TLS/HTTP Probes and How to Read Results

The following commands are appropriate only if the container **already has the tool**, you are authorized to call that endpoint, and it is a read-only HTTP GET. Never install tools or spin up a new privileged debug container in production just to get `curl`.

```bash
# Inside running container, if curl exists:
docker exec <container> curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} local=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

# Check TCP connect / socket states separately if container has ip/ss:
docker exec <container> ss -tan
```

**Notes on commands and output:**

- `api.demo.example` is a placeholder; use an authorized real endpoint and never put tokens/cookies into probe logs.
- `time_*` values are cumulative milestones from transfer start—do not sum them to get total. With connection reuse/proxies/TLS resumption, stage timings differ from a fresh connection.
- `http_code=000` usually means no HTTP response was received; inspect **exit code and stderr**, rather than calling it HTTP 500.
- `curl` by default honors `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` inside the executed process; the actual peer may be a proxy rather than the backend.
- Host `curl` succeeding while container `curl` fails does not automatically indicate a firewall: the two requests can differ in DNS, CA bundle, protocol family, proxy config, source IP, route, or network mode.
- If the app uses mTLS, a custom trust store, gRPC, or WebSocket, a simple `curl` does not reproduce everything. Collect authorized app logs/traces and test **along the exact same path**.

### 18.1. Distinguishing Common Error Classes

| Result | What we know | Next step |
| --- | --- | --- |
| `Could not resolve host` | Client resolver got no usable answer | Docker DNS/network config, query/response, search domain |
| `Network is unreachable` | Route/source/protocol family lacks a valid path | Container `ip route/rule`, IPv6, network mode |
| `No route to host` | Route/ICMP unreachable/firewall reject depending on OS | Neighbor, host route/ACL/ICMP, and pcap |
| `Connection timed out` on TCP connect | Handshake did not complete in time | Two-leg SYN, SYN-ACK return, `FORWARD`/NAT |
| `Connection refused` | Stack/middlebox actively declined connect | Peer/port/service listener, origin of RST/REJECT |
| `SSL certificate problem` | Reached TLS validation stage | CA/SNI/hostname/time/proxy; not packet loss itself |
| HTTP `403` | HTTP responder rejected request | WAF/authz/gateway/app logs, request ID |
| HTTP `502` or `504` | Often gateway/upstream failure/timeout semantics | Proxy upstream attempts/backend, not just host networking |
| HTTP `200` yet truncated body | Status header alone doesn't prove full transfer | Framing, TCP RST/FIN, app client exit |

**Absence of HTTP status in an encrypted TCP capture** does not prove the server failed to respond: TLS hides the payload; correlate client/proxy logs or authorized lab decryption.

## 19. Capturing at Each Boundary: veth, Bridge, and Uplink

A pcap shows only packets **recorded at that capture point**. To pinpoint where packets disappear, capture simultaneously at two or more consecutive points along the path, capture **both directions**, and check clocks and capture drop counters.

```mermaid
flowchart LR
    E["Container eth0<br/>pre-NAT"] --> V["Host veth<br/>pre-NAT"]
    V --> B["Docker bridge<br/>pre-NAT"]
    B --> H["Host forwarding/NAT"]
    H --> W["Host WAN<br/>post-NAT"]
    W --> R["Remote server"]
```

### 19.1. Capture Example on an Authorized Linux Host

```bash
# Only for approved container/host/peer.
# Stop after at most 50 packets or 15 seconds (GNU timeout).
# Use real host veth/bridge/uplink; DO NOT guess from example names.
sudo timeout -s INT 15s tcpdump -i vethXYZ -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'

sudo timeout -s INT 15s tcpdump -i br-app -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'

sudo timeout -s INT 15s tcpdump -i ens192 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

When analyzing a brief event, set up **simultaneous captures** across multiple boundaries (within permissions and traffic budgets), then trigger one request. Running commands sequentially with separate requests risks comparing **unrelated calls**. `-s 160` may miss long protocol headers, TCP options/HTTP payloads, or tunnel encapsulation; choose snaplen for needed evidence while avoiding storing credentials. `tcpdump` usually requires `CAP_NET_RAW`/`CAP_NET_ADMIN` or equivalent host privileges; never grant `--privileged` to a container just to capture packets.

### 19.2. Capture Matrix Under SNAT

| Point | When sending SYN | When replying SYN-ACK | What can be inferred |
| --- | --- | --- | --- |
| Container `eth0` | `172.18.0.2:51422 → 198.51.100.20:443` | `198.51.100.20:443 → 172.18.0.2:51422` | TCP path on container side |
| Host `veth` | Pre-NAT container source | Reply after reverse NAT | Veth/bridge ingress/egress |
| Host `br-app` | Still pre-NAT | Returning toward container | L2 gateway boundary; may show duplicate records |
| Host WAN `ens192` | Host source `192.0.2.10:41000` after SNAT | Host dest `192.0.2.10:41000` | Host handled egress/NAT to WAN |
| Remote server NIC | Host source or upstream NAT | Host/public NAT dest IP | Reached remote host capture hook |

Values are illustrative and depend on firewall/NAT mode. If `tcpdump -i br-app` records the same frame twice due to capture point/bridge, **do not double-count it as two app packets**. “Incorrect” TCP checksums in host outbound pcaps can also be checksum offload, not wire corruption.

### 19.3. Inference by Packet Drop Point

1. **Container sees SYN**, host veth **does not see SYN**: check peer mapping, container netns, capture coverage/filters, veth, and interface state.
2. Veth sees SYN, **bridge does not**: check bridge port membership, bridge/VLAN filtering, local capture hooks; do not blame `FORWARD` firewall before confirming.
3. Bridge sees SYN, **WAN does not**: prioritize host routing, forwarding, firewall/NAT, policy/conntrack, qdisc/driver egress.
4. WAN sees SYN, **remote does not**: suspect intermediate upstream/ISP/VPN/firewall, though check remote routing/capture and actual egress path.
5. Remote sees SYN and sends SYN-ACK, **host WAN does not see reply**: return path/upstream NAT/ACL or missed capture.
6. Host WAN sees SYN-ACK, **container does not**: reverse NAT/conntrack, forwarding/firewall, reverse route, bridge/veth/neighbor.
7. Container receives SYN-ACK, yet TLS/HTTP fails: move to checking certificates/SNI/ALPN/proxy/app/backend, not the SYN path.

**Absence of a packet in one capture does not prove packet loss**: one side may be filtered, capture started too late, asymmetric routing exists, host NIC offload applies, traffic took another interface, or the capture kernel dropped packets. Record timestamp, interface, filter, snaplen, and `captured vs dropped`.

## 20. NAT Mappings and Counter Deltas: Evidence Never Lives in One Number

To measure config and counters before/after a probe, capture two snapshots across a short window:

```bash
# All read-only, run on authorized host.
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
ip -s link show dev br-app
ip -s link show dev vethXYZ
ip -s link show dev ens192
tc -s qdisc show dev ens192
sysctl net.ipv4.ip_forward

# Firewall/NAT stats require privileges and the right backend:
sudo -n nft -a list ruleset
sudo -n conntrack -S
```

After running a bounded GET, repeat the exact same metrics within the **same boot ID/namespace/ifindex/counter epoch**; if an interface/driver/qdisc/chain resets, never subtract counters across epochs. `rx_dropped`/`tx_dropped` are cumulative per source, not drops belonging solely to your GET. `conntrack_count` is a gauge, so subtracting two snapshots cannot measure “connections created.” If a test GET sends a few packets while qdisc drops rise by 100, those 100 drops likely belong to background traffic.

### 20.1. The “ACCEPT Rule Counter Incremented” Trap

A Docker-managed firewall ACCEPT rule hit shows packets matched that rule/hook, yet:

- Packets may still be dropped by policy at **another hook/priority**.
- Next-hop routing, NAT, or the remote server can still fail.
- NAT translation may not exist or the return path may be blocked.
- Rule counters can aggregate multiple containers/flows.

Thus **rule hit ≠ HTTP 200**, just as **Docker bridge UP ≠ healthy Internet**. To tie to a specific request, correlate flow tuple, request time, per-flow pcap/conntrack, and app logs.

## 21. Published Ports and Egress Are Two Separate Problems

Docker `-p 8080:80` or Compose `ports:` serves **ingress to the container** via a host address/port. It is not required for a container to call the Internet; on a bridge network with valid outbound routing/NAT, **a container with no published ports can still egress**.

### 21.1. Ingress Diagram

```mermaid
flowchart LR
    C["External client"] --> HP["HostIP:8080"]
    HP --> RULE["DNAT/firewall or userland proxy"]
    RULE --> CP["ContainerIP:80"]
    CP --> APP["HTTP service"]
```

### 21.2. Commands to Inspect Current State Without Publishing New Ports

```bash
docker port <container>
docker inspect --format '{{json .NetworkSettings.Ports}}' <container>
docker inspect --format '{{json .HostConfig.PortBindings}}' <container>

# Host listeners may not show all kernel DNAT paths.
ss -lntup
```

If `ss -lntup` shows no process listening on `8080`, **do not assume the port isn't published**, because Docker may handle it via NAT without a userland proxy process. Conversely, an existing Docker port mapping does not prove external firewalls/security groups/WAN routes allow traffic.

### 21.3. Binding 127.0.0.1 Does Not Mean Public

A mapping like `127.0.0.1:8080:80` normally aims to restrict access to host-local only, while `0.0.0.0:8080:80` can open across host interfaces depending on firewall/network policy. However, **actual security depends on Docker version, host routing, firewalls, and external networks**, so never rely solely on a bind string to claim a service is unexposed. Verify from an authorized external client on the same site/segment and inspect the ruleset.

### 21.4. Hairpin and Loopback Calls to a Published Host Port

A container calling `http://HOST_IP:8080` to reach another container or itself can take a different path from calling `http://other-container:80` directly. Hairpin NAT, userland proxy, host routing, bridge policy, and source IP differ; never use a hairpin result as proof that “Internet egress is healthy.” Inspect packets on the exact bridge/host interfaces and verify backend reachability.

## 22. Container-to-Container on the Same Bridge and Across Multiple Networks

Within a user-defined bridge, endpoints on the same network typically communicate via container address/name per Docker DNS/bridge policy. However, Docker can enforce **container isolation**, inter-container communication settings, and firewall rules depending on network/config. Two containers on **two different user-defined bridges** do not automatically get direct L2 communication.

| Case | What to inspect | Trap |
| --- | --- | --- |
| A and B on same bridge, A pings B | veth peers, bridge FDB, ARP/ND, ICMP policy | ICMP ping failing doesn't prove TCP app fails |
| A calls B by name | Docker embedded DNS/aliases and network attachment | B has multiple networks/aliases; DNS answer varies by netns |
| A and B on different bridges | L3 forwarding, isolation, published ports, intended topology | Do not expect a shared L2 broadcast domain |
| Container A calls host gateway | Host local `INPUT` and listener | Do not test host `FORWARD` egress via a gateway ping |
| Container A calls remote Internet | Container route, host `FORWARD`/NAT, return | Published ports do not govern outbound traffic |
| Container calls host-side service | Host bind address, bridge gateway, policy | Host service bound only to `127.0.0.1` won't accept bridge IP packets |

**Never enable `com.docker.network.bridge.enable_icc` or attach a container to a sensitive network as a “fix”** without security review. Isolation between networks may be an intentional product requirement.

## 23. IPv6 and Dual-Stack on Docker Bridges

Do not assume every Docker bridge has IPv6. If a user-defined network enables IPv6, containers can have IPv6 addresses/routes distinct from IPv4; outbound paths through the host can use **routed IPv6** or another NAT/gateway mode per network config. Therefore:

- Check `EnableIPv6` and `IPAM.Config` on the exact network, plus `docker inspect` container IPv6 address/gateway.
- Read `ip -6 addr/route/rule/neigh` in the container netns, bridge gateway IPv6, and host IPv6 forwarding.
- Check ICMPv6 Neighbor Discovery and **Packet Too Big** to prevent PMTU black holes.
- Verify host/upstream IPv6 routing and firewalls; **never assume IPv4 MASQUERADE applies to IPv6**.
- When DNS returns both A and AAAA, apps may pick IPv6; if IPv6 fails and the client falls back to IPv4, failures appear “intermittent” or slow rather than failing cleanly.

### 23.1. Forced IP-Family Control Tests When Supported by App/Tool

```bash
# Run only if container already has curl and test endpoint is authorized:
docker exec <container> curl -4 -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
docker exec <container> curl -6 -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
```

If `-4` passes and `-6` fails, that proves a difference **by address family** under those test conditions; it does not yet show whether the cause is DNS AAAA, IPv6 routing, upstream firewall, PMTU, server listener, or TLS app. Check `curl -v`/authorized logs and capture IPv6/ICMPv6 on veth/host/uplink. **Do not disable IPv6 host-wide just to silence alerts.**


## 24. Rootless Docker Exception: Do Not Hunt for `docker0` in the Host Root Namespace

Rootless Docker runs the daemon and containers without traditional rootful host privileges. Egress can pass through a **user-space networking stack** such as `slirp4netns` or another backend (e.g. `pasta`, depending on setup/runtime). Therefore:

- The Docker network object may say `bridge` in the Docker context while **the host root namespace lacks a `docker0` interface as in rootful setups**.
- Container addresses/gateways may differ from rootful Docker Engine defaults.
- NAT/port forwarding may be handled by a user-space backend, not appearing in root namespace iptables/NAT chains.
- The Docker daemon socket and network namespaces belong to the user and may reside in different paths/namespaces.

### 24.1. Identify the Real Backend Before Inferring

```bash
# Read only the Docker daemon context this shell connects to:
docker context show
docker info --format 'SecurityOptions={{json .SecurityOptions}}'
docker inspect --format '{{.HostConfig.NetworkMode}}' <container>
docker network inspect app_net

# On host, inspect processes/interfaces per permissions; do not modify config:
ip -br link
ip -4 route show
```

If results show rootless mode, **do not report “missing docker0 = broken bridge.”** Identify the host/container namespaces, user-space network backend, app logs, socket/forwarder stats, and actual outbound path. Container Internet reachability can be verified via packets/app tests even when rootful host bridge commands show nothing.

### 24.2. Permission Limits in Rootless Mode

Rootless does not mean every `nsenter` command works or that mount namespaces are trivially inspected by another root user. Never run a second rootful Docker daemon alongside, switch network modes, or use privileged helpers to “fix” without owner approval. If permissions are missing, report **rootless backend unobserved** clearly and gather authorized telemetry/daemon logs.

## 25. Exceptions: Docker Desktop, Host Mode, Overlay, Macvlan/Ipvlan

### 25.1. Docker Desktop Uses a Linux VM

On macOS/Windows Docker Desktop, Linux container network namespaces/bridges typically reside **inside a Linux VM**, not in the desktop OS's host networking stack. Therefore:

- `docker network inspect` via CLI reads config inside the VM.
- `ip link show` inside the Linux VM differs from Windows `ipconfig` or macOS network interfaces.
- Published port forwarding can cross a **Desktop networking/VM boundary** before reaching the container.
- Never infer desktop OS LAN ARP/routes/bridges from `docker0` inside the VM, or vice versa.

To isolate, record **Docker context/daemon OS** and separate three points: desktop/host client, VM/container dataplane, and remote service. With limited VM access, use Docker-level metadata, container app probes, and Desktop networking diagnostics per owner workflow; never access the internal VM outside authorized boundaries.

### 25.2. `network_mode: host`

In Linux host mode, the container shares the **host network namespace**; `127.0.0.1` inside the container is normally host loopback. Do not look for a dedicated container veth/bridge pair as in rootful bridge. Port publish options lack the same meaning when the process binds host sockets directly; inspect host `ss -lntup`, process bindings, routes/firewalls, and app logs. Host mode support/semantics can differ on Docker Desktop, so do not equate it with bare-metal Linux without verifying the environment.

### 25.3. `none`, Macvlan, and Ipvlan

- `none`: container normally has no network attached beyond loopback; no Internet egress is **by design** unless configured otherwise.
- **macvlan**: container gets its own L2 identity on the parent uplink, and some modes restrict **host↔container** communication by default; do not apply the bridge/veth model.
- **ipvlan**: shares/maps traffic over a parent interface in L2/L3 mode; read the actual network driver/IPAM/routes.

### 25.4. Overlay/Swarm

Overlay can add VXLAN encapsulation, distributed peers, overlay routes, and firewall/port requirements. Pinging on a single-node bridge does not evaluate cross-node overlay. Verify **local container veth, overlay interface/tunnel, underlay route/MTU, VTEP peers, and ingress load balancing** per permissions rather than blaming `docker0` for every overlay issue.

**General rule:** whenever the network driver/mode is not rootful bridge, use that driver's architecture instead of forcing observations onto the wrong diagram.

## 26. Subnet Overlap, Policy Routing, and VPN: Right Port Does Not Mean Right Path

Docker bridges typically use RFC1918 subnets. If container network `172.18.0.0/16` overlaps a **VPN/office subnet** also using `172.18.0.0/16`, the host or container may pick the connected route to the Docker bridge instead of the VPN per metric/longest-prefix match. Consequences:

- Host accessing `172.18.5.10` across the VPN sends ARP on the bridge instead.
- Container accessing corporate `172.18.10.20` thinks it is **on the same subnet**, ARPing directly on the bridge instead of using the default gateway.
- DNS points to a private IP inside the overlapping subnet, yielding **“public Internet works while corporate hosts fail.”**

### 26.1. Observing in Container and Host

```bash
# Inside container network namespace:
docker exec <container> ip -4 addr show
docker exec <container> ip -4 route get 172.18.10.20

# On host:
ip -4 route show table all
ip -4 rule show
ip -4 route get 172.18.10.20
```

`ip route get` is a **route lookup**, not a sent network packet; compare the destination prefix against actual routes, VPN tables/VRFs, and Docker IPAM subnets. If a host runs multiple bridges with overlapping ranges or source policy routing/marks, results can vary by source/container; inspect `ip rule` and tables, not just `default via`.

**Never change a running Docker bridge subnet** just because you spot an overlap; recreating the network can alter IPs/routes across many containers. Raise a change request covering IPAM ownership, migration plan, firewall/NAT/DNS dependencies, rollback, and post-rollout verification.

## 27. PMTU, Tunnel Overhead, and “Small Packets Work, Large Packets Hang”

The `Docker bridge→host→VPN/overlay` path can add multiple layers of encapsulation. Small TCP SYNs succeed, yet TLS application data or large HTTP responses hang if Path MTU Discovery is blocked.

- IPv4 DF paths may require ICMP Destination Unreachable **Fragmentation Needed (Type 3/Code 4)**.
- IPv6 routers emit **ICMPv6 Packet Too Big (Type 2/Code 0)** when MTU must drop.
- TCP MSS is negotiated during handshake; it can be tuned per tunnel design, yet never blindly “set MSS 1200” across every network.
- UDP/QUIC handles packet sizing/PMTU per its own protocol rules; HTTP/3 failures over UDP differ from TCP probes to the same hostname.

### 27.1. Data to Collect

```bash
# Read-only interface MTU/route/link state:
ip -d link show dev br-app
ip -d link show dev ens192
ip -4 route get 198.51.100.20
ip -6 route show

# If authorized to capture, bounded check for ICMP PMTU errors:
sudo timeout -s INT 15s tcpdump -i ens192 -nn -s 160 -c 30 \
  'icmp or icmp6'
```

Example: `GET /health` returns 200 while a 10 MiB upload/download hangs; bridge veth shows SYN/ACK/TLS handshake, WAN capture shows retransmissions of large segments, and remote traces or router logs show ICMP PTB blocked. Evidence points toward a **PMTU black hole**, though you must verify packet sizes, ICMP quotes, two-way captures, and server app behavior rather than vaguely calling it “Docker bridge packet loss.”

## 28. Security and Observation Boundaries: Root Is Not the Default Debug Method

The Docker Engine socket carries broad infrastructure control; `docker inspect`/`docker exec` can reveal internal data. Root on the host can see packets/keys/secrets of other workloads. When writing runbooks:

1. Inspect only containers/networks with owner consent and authorization; record purpose, timestamp, and operator role.
2. Prefer **Docker metadata, routes, counters, TCP handshake headers, and redacted app logs** before capturing full payloads.
3. Bound captures by interface, host:port, duration, snaplen, and packet count; never capture promiscuously host-wide.
4. Never use `--privileged`, `--net=host`, `CAP_SYS_ADMIN`, host PID namespace, `nsenter` into unrelated containers, or mount the Docker socket into a debug image without approval.
5. Keep tokens, cookies, Authorization headers, mTLS material, and environment variables out of public tickets/logs.
6. Never flush conntrack, nft rules, or bridge networks on production to “verify”; that can sever all connections or break isolation.
7. If a test change is needed, the owner must provide rollback, a traffic budget, and before/after baseline evidence.

**Greater read visibility demands stricter privilege control.** A solid diagnosis can stop cleanly at “lacking permission to inspect upstream firewall” and specify exactly what evidence the owner must provide.

## 29. Flowchart for Isolating a Container→Internet Failure

```mermaid
flowchart TD
    A["Container cannot call external service"] --> B{"Right Docker daemon and network mode?"}
    B -->|No| C["Confirm Desktop/rootless/host/overlay; use matching topology"]
    B -->|Rootful bridge| D{"Container has IP + valid route to peer?"}
    D -->|No| E["Network attachment, IPAM, default route, internal mode"]
    D -->|Yes| F{"Gateway neighbor / L2 veth->bridge working?"}
    F -->|No| G["veth peer, bridge master, ARP/ND, VLAN/filter"]
    F -->|Yes| H{"Host bridge sees SYN/UDP probe?"}
    H -->|No| I["Capture coverage, veth/bridge filtering, local policy"]
    H -->|Yes| J{"Host WAN sees matching packet after FORWARD/NAT?"}
    J -->|No| K["Host route, ip_forward, firewall, NAT, conntrack, qdisc"]
    J -->|Yes| L{"WAN receives reply from remote?"}
    L -->|No| M["Remote listener, upstream path/ACL, return routing"]
    L -->|Yes| N{"Container receives reply after reverse NAT?"}
    N -->|No| O["Conntrack, FORWARD return policy, bridge/veth, capture"]
    N -->|Yes| P{"App DNS/TLS/HTTP succeeds?"}
    P -->|No| Q["Resolver, SNI/cert, proxy, HTTP/gRPC status, backend"]
    P -->|Yes| R["Repeat control checks, bound scope, and write report"]
```

**A “No” branch means verify evidence at that boundary**, not change a firewall line by guesswork. If captures are one-sided or report dropped packets, improve the measurement before declaring a packet-drop boundary.

## 30. Scenario A — Looking Only at `docker0 UP`, Missing User-Defined Bridge

**Context:** an app container belongs to Docker network `frontend_net`, yet the investigator runs `ip addr show docker0`, sees `docker0` is up, and declares L2 healthy.

**Simulated evidence:** `docker network inspect frontend_net` shows driver `bridge`, IPAM `172.18.0.0/16`, gateway `172.18.0.1`, and bridge name `br-abc`. Container `eth0@if27` connects to host `vethc01`, whose master is `br-abc`. `docker0` owns `172.17.0.0/16` and holds no connection to this container.

**Explanation:** the investigator checked **the wrong network object**. `docker0` being UP tells you nothing about the packet path of a container on `br-abc`.

**How to confirm:** check container `NetworkSettings.Networks`, network ID/bridge option, veth peer `iflink`/`ifindex`, master, and container IP routes. Then capture on the actual `br-abc`/veth/host WAN. Never edit `docker0` or alter network attachments by guesswork.

## 31. Scenario B — veth Pair Exists, Yet Bridge Port Is Wrong

**Context:** the container sees IP `172.18.0.2/16` and `default via 172.18.0.1`, yet ARP neighbor `172.18.0.1` is `INCOMPLETE`. The host has a corresponding veth interface.

**Evidence:** container `eth0` `iflink=27` matches host `veth` `ifindex 27`. `bridge link show` reveals that veth is not attached to `br-app` per network design, or its link state is `DOWN`. Container ARP requests appear on the veth pcap, yet the gateway never replies on the bridge.

**Explanation:** the issue is isolated to **veth/bridge/L2 membership or forwarding**, before host NAT/WAN is even reached.

**Next steps:** check whether a container restart recreated the peer, master/bridge VLAN settings, gateway bridge IP, bridge pcap/ARP, and owner policy. Do not run `ip link set master ...` in production as a hotfix without understanding Docker controller lifecycle: Docker may overwrite it.

## 32. Scenario C — Gateway Ping Works, Internet TCP Fails Due to Forwarding Policy

**Context:** the container pings `172.18.0.1` successfully; container TCP SYN to remote `198.51.100.20:443` appears on the bridge, yet never appears on host WAN.

**Simulated evidence:** host route to remote via `ens192` is valid, and `net.ipv4.ip_forward=1`. An nftables/iptables `FORWARD` policy/drop rule matching the bridge source subnet increments its counter in the exact test window; WAN pcap has no SYN.

**Explanation:** local gateway reachability tests **`container→host INPUT`**, not **`container→WAN FORWARD`**. Data points to forwarding policy blocking the flow—not DNS or the remote server.

**Verification:** check rule hook/priority, source/dest/ports, rule owner, per-flow captures, and Docker firewall backend. Only the owner approves a policy change after risk review, then verifies outbound SYN on WAN and returning SYN-ACK to the container; **never set `FORWARD ACCEPT` globally**.

## 33. Scenario D — NAT Missing on a Network Expecting Masquerade

**Context:** container `172.18.0.2` has route/gateway; host `FORWARD` allows it; WAN capture shows outbound SYN with **source `172.18.0.2`**, and the remote/public network lacks a return route to that RFC1918 subnet. Host's own `curl` succeeds.

**Explanation:** container traffic reached WAN **without SNAT** as expected by design; remote drops or cannot return to a private/unroutable source. This differs from host-originated traffic, which uses the host WAN source IP via `OUTPUT`.

**Next checks:** Docker network options/internal/gateway mode, NAT backend/rules, route policy, external return route, and WAN source IP; if the network is **intentionally routed/no-NAT**, upstream needs a route back to the subnet. Never blindly add `MASQUERADE` for every subnet, as that can break routed models or bypass auditing.


## 34. Scenario E — SYN-ACK Reaches Host WAN, Yet Drops Before Container

**Context:** a container sends TCP SYN to a remote API over a rootful bridge. Bridge pcap shows `172.18.0.2:51422→198.51.100.20:443`, while WAN shows translated source `192.0.2.10:41000`. The remote sends SYN-ACK; host WAN ingress capture sees SYN-ACK to `192.0.2.10:41000`, yet the container never receives it.

**Explanation:** you cannot claim the remote did not reply because **WAN received the response**. Suspect the **WAN ingress→reverse NAT/conntrack/FORWARD→bridge/veth** boundary.

**Additional evidence:** inspect `conntrack -L` for the original/reply tuple in the exact zone/netns; nftables/iptables return-direction drops, host routing to the bridge subnet, `rp_filter` if relevant, veth/bridge pcap, and capture drop counts. If conntrack overflow/eviction or a rule reset occurred mid-test, replies may fail to match state.

**Verification:** after an approved policy fix, **the exact same SYN-ACK** after reverse NAT must appear on veth/container and TCP connect must complete. Never flush conntrack to test.

## 35. Scenario F — Host Resolves DNS, Container Cannot Resolve

**Context:** on the host, `getent ahosts api.demo.example` returns an IP, while container `curl` reports `Could not resolve host`. The container sits on a user-defined bridge.

**Evidence:** `docker exec <container> cat /etc/resolv.conf` shows `nameserver 127.0.0.11`, yet app DNS queries time out; `docker network inspect` confirms container attachment and the network is not `none`. A lab test using the remote IP/`curl --resolve` (preserving proper hostname validation and path) completes TCP/TLS/HTTP, tying the fault to the resolver.

**Explanation:** Docker embedded DNS inside the container namespace and upstream forwarding differ from the host resolver. Healthy host DNS **does not prove healthy container DNS**. `127.0.0.11` is not a service on host loopback to ping from the host.

**Next measurements:** DNS queries/replies at the container resolver boundary, authorized Docker daemon/runtime logs, upstream DNS ACL/route, `--dns` policy, search domains, and IPv4/IPv6 DNS answers. Do not edit `/etc/resolv.conf` directly inside the container and call it a durable fix.

## 36. Scenario G — Remote Corporate IP Overlaps Docker Subnet

**Context:** Docker user bridge is `172.18.0.0/16`, and the corporate VPN also routes `172.18.0.0/16`. Inside the container, `ip route get 172.18.10.20` returns `dev eth0 scope link`, whereas `172.18.10.20` lives on the corporate network across the VPN.

**Evidence:** container ARP requests “Who has `172.18.10.20`?” appear on veth/bridge with no reply; the host VPN route for that prefix sits in another table. Calls to public IPs still work.

**Explanation:** the connected subnet inside the container keeps traffic from **going to the gateway**; the fault is **IPAM address overlap/route selection**, not “Docker NAT broken.” Changing DNS servers alone will not help while the A record still points to an IP inside the overlapping subnet.

**Owner-driven remediation:** align on a non-overlapping IPAM design, assess dependencies, schedule a network recreation/migration window, and prepare rollback. Never run `docker network rm` or edit the subnet of a live bridge directly.

## 37. Scenario H — Published Port Works, Outbound Egress Still Fails

**Context:** an external client calls `HostIP:8080` and receives HTTP 200 from container port 80, yet the container itself cannot call remote HTTPS. An engineer assumes NAT works because the inbound mapping works.

**Explanation:** **published inbound DNAT/proxy** and **container-originated outbound SNAT/forward** are two separate paths. One path working does not guarantee the other, especially when firewall chains, source routes, or NAT policies differ.

**Next measurements:** container route/DNS, bridge SYN, WAN source IP, outbound `FORWARD`, and return conntrack. If the inbound mapping uses a userland proxy, the ingress path differs even further. Never publish additional outbound ports hoping to fix egress: publishing is not required for containers to reach the Internet.

## 38. Scenario I — Rootless: No `docker0` on Root Host

**Context:** Docker CLI points to a user's rootless daemon. `docker network inspect` shows a bridge network; root host `ip link` has no `docker0`/`br-*` as expected. Yet containers still reach the Internet.

**Explanation:** network egress runs inside the rootless namespace/user-space backend; lacking `docker0` in the root host namespace **is not a bug**. Root host counters/iptables may likewise fail to reflect the container's NAT path.

**Next measurements:** Docker context, `docker info` security options, rootless backend/processes, container app logs, authorized namespace/network stack observations, and host uplink/remote checks. Never switch the daemon to rootful just for easier debugging.

## 39. Scenario J — Docker Desktop VM Boundary Skews Pcap Vantage

**Context:** a Linux container runs on Docker Desktop. On Windows, an investigator checks the Ethernet adapter, sees no `vethXYZ`, and reports Docker failed to create a veth. A pcap on the physical adapter also sees no container IP `172.18.0.2`.

**Explanation:** the Linux bridge/veth resides **inside the VM**; by the time packets reach the physical adapter, they have passed Desktop/VM forwarding/NAT/proxy or been encapsulated/re-addressed. Absence of raw container IPs on the desktop NIC does not prove container packets never left the VM.

**Next measurements:** Docker context/VM architecture, `client↔Desktop VM` boundary, packets inside the container (when permitted), host/VM egress, and remote responses. Never force bare-metal Linux `ip link` expectations onto a Windows/Mac host.

## 40. Scenario K — On the Same Bridge, Container A Reaches B Yet Fails Host Gateway Service

**Context:** A calls B by Docker network name and gets HTTP 200; A calls `172.18.0.1:9000` on the host and times out/is refused. The host app service binds only `127.0.0.1:9000`.

**Explanation:** `container→container` on the bridge and `container→host-local listener` are two different targets. A process bound to host loopback `127.0.0.1` normally does not listen on host bridge IP `172.18.0.1`; lacking a listener on the bridge address may be intentional policy.

**Evidence:** host `ss -lntup` shows the bind address, bridge pcap shows SYN to the host gateway, and host input firewall/listener logs confirm. Do not alter bridge veth when L2 works; let the owner decide whether the service should listen on the bridge/gateway and under what ACLs. Never open `0.0.0.0` across all interfaces without security review.

## 41. Scenario L — Container IPv4 Healthy, IPv6 Fails While App Waits for Fallback

**Context:** a Docker network has IPv4/IPv6 attachments; service DNS returns A/AAAA. `curl -4` inside the container succeeds while `curl -6` times out. The container has an IPv6 address yet lacks a usable default IPv6 route, or host IPv6 forwarding/upstream routing is missing.

**Explanation:** **dual-stack does not mean both address families have working egress**. Apps may try AAAA and fall back to A, adding latency or causing client-dependent intermittent failures.

**Next measurements:** container `ip -6 addr/route/get`, bridge IPv6 gateway, host `net.ipv6.conf.all.forwarding`, ICMPv6 NS/NA/PTB, external IPv6 route/firewall, and TLS SNI/endpoint. Never assume IPv6 uses MASQUERADE just because IPv4 does.

## 42. Scenario M — PMTU Black Hole on Tunnel Stalls Large Responses

**Context:** container sends a small GET and receives HTTP 200, yet downloading a large response over VPN/overlay hangs. TCP handshake, routing, and MASQUERADE look normal; the server shows TCP retransmissions of large segments. An intermediate router tries to send **ICMP Packet Too Big/Fragmentation Needed**, yet policy blocks the return direction.

**Explanation:** consistent with a **Path MTU Discovery failure**, not the bridge dropping every byte. IPv6 routers never fragment forwarded packets; the sender must learn path MTU via PTB. Differing veth/bridge vs. effective tunnel MTUs can complicate this further.

**Next measurements:** packet sizes, MSS, tunnel overhead, IPv4 DF/ICMP Type 3 Code 4 or ICMPv6 Type 2, gateway captures before/after the tunnel, and server/application logs to rule out backend stalls. Never change host-wide MTU or allow all ICMP blindly without policy.

## 43. Scenario N — `FORWARD ACCEPT` Exists, Yet Another Policy Drops Return

**Context:** an iptables/nftables rule for the outbound bridge subnet says `ACCEPT` and increments its counter. TCP SYN appears on host WAN, and SYN-ACK returns to the host, yet the container times out. Another security chain on a different hook drops packets from WAN to bridge, or conntrack state was lost.

**Explanation:** an `ACCEPT` in one chain **is not guaranteed to be the final verdict across the entire dataplane**, especially with multiple base chains/hook priorities, XDP/TC/eBPF, or host security tooling. “Docker firewall allow” alone does not ensure the return path.

**Next measurements:** actual backend ruleset, counters by **source/destination/conntrack state in both directions**, reverse NAT mapping, bridge/veth pcap, and firewall logs. Propose a targeted rule with owner, scope, audit, and rollback; never wipe the entire `FORWARD` policy.

### 43.1. Summary of All 14 Scenarios by Boundary

| Case | Suspect boundary | Decisive evidence to gather |
| --- | --- | --- |
| A | Wrong bridge chosen | `docker inspect` network/bridge and veth master |
| B | Container→bridge L2 | `iflink↔ifindex`, bridge membership, ARP/ND |
| C | Host forwarding | Bridge sees SYN, WAN does not, matching `FORWARD` drop |
| D | NAT/source address | WAN SYN uses private source, missing return route |
| E | Return path | WAN sees SYN-ACK, container does not; conntrack/filter |
| F | DNS | `127.0.0.11` query/forward, IP-connect control test |
| G | IPAM/VPN overlap | Container connected route chooses L2 over VPN |
| H | Ingress vs. egress | Published port works, outbound `FORWARD`/SNAT fails |
| I | Rootless backend | No rootful `docker0` yet user-space network path exists |
| J | Desktop VM | Desktop capture point cannot see inner veth/bridge |
| K | Host listener | Service binds loopback only, not bridge IP |
| L | IPv6 | `curl -4` works, `-6` fails; separate route/ND/forwarding |
| M | PMTU | Large payloads fail; ICMP PTB/tunnel MSS |
| N | Firewall layering | One allow rule hits, another hook/return path drops |


## 44. Synthesis Lab: One Container, Three Capture Points, Two Directions

### 44.1. Objective and Prerequisites

You are in a **rootful Linux Docker Engine lab** with a user-defined bridge (not rootless/Desktop/overlay), authorized to observe **one container A** and the host. The host has an uplink to a **read-only HTTPS test server**. The Docker network is not internal-only and uses outbound NAT by design. Learners **modify no configuration**: read only, send one safe GET to the test endpoint, and capture small packet samples if authorized.

The goal is to answer:

- Which bridge actually serves the container, and which host veth is the peer of `eth0`?
- Which source/default route and gateway neighbor does the container pick?
- How far does SYN travel? Do source IP/port change after NAT?
- Does SYN-ACK return through host `FORWARD`/reverse NAT to the container?
- Do DNS/TLS/HTTP succeed, and if not, which layer fails?

### 44.2. Step 1 — Lock Scope and Record Config

```bash
# On the exact Linux Docker Engine host:
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
docker context show
docker inspect --format \
  'running={{.State.Running}} pid={{.State.Pid}} network_mode={{.HostConfig.NetworkMode}}' \
  <container>
docker inspect --format '{{json .NetworkSettings.Networks}}' <container>
docker network inspect app_net
ip -d link show type bridge
bridge link show
ip -4 route show table all
ip -4 rule show
sysctl net.ipv4.ip_forward
```

Record snapshots of these observed values without sending raw inspect output externally, as it contains container names and internal IPs. If the Docker network driver is not `bridge`, or runs rootless/VM, **stop and switch to the matching topology runbook**.

### 44.3. Step 2 — Match veth and Gateway

Suppose:

```text
Docker network: app_net
  Driver=bridge Internal=false
  IPAM subnet=172.18.0.0/16 gateway=172.18.0.1
  Linux bridge=br-app

Container A:
  eth0 ifindex=5 iflink=27
  IP 172.18.0.2/16
  default via 172.18.0.1 dev eth0

Host:
  vethc01 ifindex=27 iflink=5, master br-app
  br-app IPv4 172.18.0.1/16
  ens192 IPv4 192.0.2.10/24
```

Numbers are a **simulated dataset**. On a real machine, use authorized `nsenter` or `docker exec` to read the real `iflink` and container routes. If `eth0` `iflink` does not match the host veth `ifindex`, check container restarts/netns identity before blaming a fault.

### 44.4. Step 3 — Record One Request and Application Logs

```bash
# Only when container already has curl and read-only GET endpoint is approved:
docker exec <container> curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Record **curl exit code/stderr**, real peer IP (possibly a CDN/proxy), local source IP/port, HTTP version, and request ID if present. Do not assume a request ID exists or that HTTP 200 always equals business success; if the endpoint returns 3xx/4xx/5xx, verify DNS/TLS/HTTP response source within scope.

### 44.5. Step 4 — Compare Packets Across veth, Bridge, and Host WAN

On the host, if authorized and bounded by duration/packet count, capture **simultaneously** at all three points in the same window. Do not run captures sequentially and treat three different requests as one flow.

| Time | Container/veth | Bridge | WAN | Meaning |
| --- | --- | --- | --- | --- |
| t=0 ms | C SYN src `172.18.0.2:51422` | Same SYN | SYN src `192.0.2.10:41000` | Evidence of Container→WAN and SNAT |
| t=18 ms | — | — | SYN-ACK arrives at host WAN | Remote or middlebox replied |
| t=19 ms | SYN-ACK reverse-NATed to `172.18.0.2` | SYN-ACK | — | Return path to container works |
| t=20 ms | Client ACK | ACK | ACK after SNAT | TCP handshake complete |
| t=32 ms | ClientHello/TLS app data | Frame passes | Packet SNATed | TLS bytes on the wire |
| t=180 ms | Inbound TLS app data | Packet received | WAN reply | Encrypted response bytes present; HTTP status still unknown from pcap alone |

**This is purely an illustrative timeline**, not real measured figures. SYN/ACK/SEQ/port/capture timestamps must come from pcaps of the same flow; if a TCP proxy terminates the connection, TCP SEQ numbers will differ on either side of the proxy. HTTPS HTTP status/URI cannot be seen inside encrypted pcaps without authorized decryption; use client/app logs.

### 44.6. Step 5 — Analyze Four Hypothetical Outcomes

**Scenario 1:** bridge sees SYN, WAN does not; `FORWARD` drop rule matching the flow increments. Provisional conclusion: **host forwarding policy** at the `bridge→WAN` boundary; app layer not yet tested.

**Scenario 2:** bridge sees SYN, WAN sees SYN with source `172.18.0.2`; Internet server lacks a route back to the container subnet. Provisional conclusion: **SNAT/routed network mismatch**; owner must confirm NAT mode/return route.

**Scenario 3:** WAN sees SYN-ACK, bridge does not see reply and conntrack state does not match. Provisional conclusion: **return-path NAT/filter/route**; remote replied over TCP, so do not blame remote server timeout.

**Scenario 4:** container completes TCP/TLS, `curl` reports HTTP 403. Conclusion: **HTTP responder denied per policy/auth**; inspect WAF/gateway/app logs and request ID rather than editing bridge or NAT because of a 403.

### 44.7. Step 6 — Safe Control Comparisons

Keep container, DNS answer/peer, source network, protocol, method, and test duration consistent where possible. Compare:

- Rootful Docker container test vs. host-originated `curl`, **explicitly noting `OUTPUT` differs from `FORWARD`**.
- Container IP literal/forced resolver target vs. hostname **in lab only while preserving TLS hostname verification** to isolate DNS.
- IPv4 vs. IPv6 when the network is genuinely dual-stack.
- A passing GET vs. a timing-out call to the same endpoint with distinct request IDs and packet traces.

**Do not trigger stress tests, restart containers/daemon, or edit firewall/NAT during the exercise.** If the owner approves an edit, open a **new run ID** and re-capture configs + packets under the same conditions rather than overwriting baseline pcaps.

## 45. Exercises with Answers

### Exercise 1 — Does `docker0` Mean the Container Is Definitely Attached to It?

A container belongs to network `orders_net`, and host `docker0` is `UP`. **Answer:** No; user-defined bridges usually have their own Linux bridge. Check `docker inspect`/`docker network inspect`, veth master mapping, and IPAM.

### Exercise 2 — Distinguish Linux Bridge and veth

Inside container `eth0@if27`, host `vethc01` has ifindex 27 and master `br-app`. **Answer:** `eth0` and `vethc01` are the two ends of the veth pair; `br-app` is the L2 switch to which the host peer attaches. `iflink=27` is neither an IP address nor a TCP port.

### Exercise 3 — Container Has an IP Yet Lacks a Default Route

`ip addr` shows `172.18.0.2/16`, yet `ip route` shows only the connected route. **Answer:** packets outside the subnet may have no path; check `Internal` network flag, Docker IPAM/gateway/route design. If internal-only is intentional, never add a default route manually.

### Exercise 4 — ARP Neighbor `INCOMPLETE`

Container has `default via 172.18.0.1`, neighbor `INCOMPLETE`. **Answer:** suspect L2 ARP/gateway; check host veth peer, bridge port, ARP request/reply, interface/link state, and gateway IP. Do not jump to Internet NAT while the gateway MAC remains unresolved.

### Exercise 5 — Gateway Ping Succeeds, Internet Does Not

**Answer:** pinging the gateway checks only the `container→host` local path; Internet egress traverses **host `FORWARD`/NAT/routing**. You need SYN/UDP on bridge and WAN rather than treating gateway ping as proof.

### Exercise 6 — Is Enabling the Forwarding Flag Enough?

Host has `net.ipv4.ip_forward=1`, yet the container still cannot reach the Internet. **Answer:** Not enough; check `FORWARD` firewall, routing policy, NAT/conntrack, uplink/return, and DNS/TLS/HTTP.

### Exercise 7 — `INPUT` Accepts, Yet Container Traffic Fails

Host firewall `INPUT` accepts, while `FORWARD` drops. **Answer:** `container→Internet` normally traverses **`FORWARD`**, not host `INPUT`. Inspect the exact hook, state, and NAT backend.

### Exercise 8 — Must SNAT Change the Source Port?

Container source port is 51422, and WAN host source port is also 51422. **Answer:** Possibly valid; MASQUERADE/SNAT can preserve the port when there is no collision. Verify source IP, conntrack tuple, and packet flow rather than expecting PAT to rewrite ports unconditionally.

### Exercise 9 — Does a Published Port Help Outbound?

Container calling the Internet times out; an operator suggests `docker run -p 8080:80`. **Answer:** a published port is a `host→container` ingress mapping, not a requirement for outbound egress; it will not fix missing `FORWARD`/SNAT/DNS.

### Exercise 10 — WAN Sees SYN, Yet Source Is Private

SYN goes to external `198.51.100.20` with source `172.18.0.2`, and upstream lacks a route to that subnet. **Answer:** suspect missing SNAT or a routed/no-NAT design missing a return route; check Docker bridge gateway mode/NAT policy. Never add `MASQUERADE` indiscriminately before confirming intent.

### Exercise 11 — WAN Receives SYN-ACK, Container Does Not

**Answer:** the remote already replied; prioritize reverse NAT/conntrack, `FORWARD` return policy, reverse route/bridge/veth, and pcap coverage.

### Exercise 12 — Is Docker `127.0.0.11` a Host Resolver?

**Answer:** it is typically Docker's embedded resolver inside a user-defined bridge container's network namespace. Host `127.0.0.11` does not necessarily host a matching service. Read container `resolv.conf` and the Docker/upstream DNS path.

### Exercise 13 — Host DNS Works, Container DNS Fails

**Answer:** host resolver/namespace/route differ from the container's; inspect `127.0.0.11`, DNS queries/responses, Docker network and upstream DNS, and search domains. Never infer container health from host DNS health.

### Exercise 14 — Container IP Succeeds, Hostname Fails

**Answer:** suspect DNS or hostname/IPv6 selection; check the resolver. If testing HTTPS via IP literal in a lab, preserve TLS hostname/SNI and certificate validation; never disable verification to call it a success.

### Exercise 15 — `-4` Succeeds, `-6` Times Out

**Answer:** an address-family discrepancy. Check Docker IPv6 enablement, container routes, gateway, host forwarding/ND/PTB, upstream route/firewall, and actual AAAA records; never disable production IPv6 by guesswork.

### Exercise 16 — Rootless Does Not Show `docker0`

**Answer:** can be normal due to a user-space networking backend; identify the daemon/rootless mode and observation point. Never switch to rootful just to fix it.

### Exercise 17 — Docker Desktop Pcap Does Not Show veth

**Answer:** Linux bridges may sit inside the VM; desktop OS captures cannot see inner interfaces. Check Docker context and the VM boundary rather than claiming no veth was created from physical OS NIC captures.

### Exercise 18 — Right Bridge, Right veth, Yet Corporate Host Unreachable

Both Docker subnet and VPN use `172.18.0.0/16`. **Answer:** suspect subnet overlap / connected route winning the wrong path; compare container/host `ip route get` and IPAM policy, and remediate via an owner-led migration.

### Exercise 19 — TCP/443 Handshake Works, HTTP 403

**Answer:** an HTTP responder actively denied the request; check WAF/authz/gateway/app logs and request ID rather than blaming bridge/NAT.

### Exercise 20 — HTTP/1.1 200 Yet Response Body Truncated

**Answer:** status 200 alone does not prove full transfer; inspect `Content-Length`/framing, client exit, TCP FIN/RST, and proxy/backend logs.

### Exercise 21 — Host qdisc Drops Rose by 30 During Test

Can you conclude 30 packets from container A were dropped? **Answer:** No; counters may aggregate multiple flows or another qdisc stage. You need matched time/counter epochs, per-flow pcaps, source/dest/DSCP, and app metrics.

### Exercise 22 — Conntrack Count Low at End of Test

`nf_conntrack_count` is low in two snapshots, yet logs reported table full in between. **Answer:** count is a gauge that can peak and drop. You need a time series and `conntrack -S`/insert-failure stats; never flush state.

### Exercise 23 — Small MTU Means Editing Docker Bridge?

Large responses stall over VPN, and ICMPv6 PTB is blocked. **Answer:** suspect PMTU/tunnel overhead and return ICMP; changing bridge MTU is not automatically right. Check sizes/DF/MSS, tunnel path, and security-approved policy.

### Exercise 24 — `ss -lntup` Does Not Show Published Port

Docker shows `HostPort=8080`, yet the host shows no listening process. **Answer:** Docker can use kernel DNAT rather than a userland proxy listener. Check published mapping, NAT/backend rules, external path, and firewall.

### Exercise 25 — Concluding When a Packet Is Missing in One Capture

Bridge sees SYN, WAN pcap does not; WAN capture used only `tcp dst port 443`. **Answer:** that filter captures outbound SYN yet misses replies (`src port 443`). When concluding outbound SYN is lost, check filters/NAT IPs/capture drops/timestamps/interfaces; **packet absence in a pcap alone does not prove a drop**.

### Exercise 26 — An ACCEPT Rule Hit Increments, Yet Connection Times Out

**Answer:** ACCEPT at one hook does not guarantee remaining hooks/policies allow it; check conntrack return, NAT, routing, XDP/TC/nft priorities, and peer logs.

### Exercise 27 — `network_mode: host` Has No Container veth

**Answer:** in Linux host networking mode, the container uses the host network namespace and normally has no separate veth/bridge pair. Use host sockets/routes/firewall logs; do not treat missing veth as an error.

### Exercise 28 — Re-Testing After an Approved Fix

A firewall change was approved and one GET succeeded. **Answer:** record revision/owner/rollback, open a new run ID, capture across `container→host→WAN/return`, verify DNS/TCP/TLS/HTTP and other flows, and repeat under load; never treat a single HTTP 200 as proof every path is healthy.


## 46. Frequently Asked Questions When Troubleshooting Docker Bridge

### 46.1. Container Calls `127.0.0.1:8080` and Misses a Service Running on the Host — Why?

Inside a bridge container network namespace, `127.0.0.1` is normally **the container's own loopback**, not the host. If the host service binds only `127.0.0.1`, a container calling the host bridge gateway IP will not reach that listener either. To allow a container to access a host service, confirm **host bind address, network path/firewall/identity policy** per design rather than binding all interfaces blindly. `network_mode: host` and Docker Desktop have different semantics, so verify mode first.

### 46.2. Why Does `ping` Host Gateway Work While External HTTPS Fails?

Pinging the gateway tests local L2/L3 to the host bridge gateway; Internet access also requires **host `FORWARD`**, NAT/conntrack, uplink routing, return path, DNS, TCP/TLS, and HTTP. Ping also uses ICMP, which can be prioritized or filtered differently from TCP/443. Capture one flow to the exact remote IP across veth, bridge, and WAN in both directions to locate the boundary.

### 46.3. Is Missing `DOCKER-USER` a Docker Firewall Bug?

Not by default. Docker-managed chains/hooks depend on the firewall backend, Docker version, and network mode. Check `docker info`/host firewall backend alongside `nft -a list ruleset` or `iptables -S` per permissions; rootless/overlay/Desktop differ further. Never create chains with Docker-like names or flush rulesets just to “match documentation.”

### 46.4. Can One Container Attach to Multiple Bridge Networks?

Yes, depending on runtime/driver policy. A container can have multiple interfaces/IP addresses and route/source selection; DNS answers also depend on attachments/aliases. Therefore, before picking one veth, inspect **all entries in `NetworkSettings.Networks`** and run `ip route get` for the exact destination. If routes change upon attach/detach, before/after snapshots are no longer under identical conditions.

### 46.5. Does a Retransmitted TCP Request Prove the Bridge Dropped Packets?

No. Retransmissions can result from data loss, return-path TCP ACK loss, reordering, host/app capture drops, or middleboxes. TCP `ACK` confirms byte ranges, **not HTTP handler completion**. Compare client/server captures of the same connection, TCP SEQ/ACK, NAT mappings, and capture drop statistics to isolate real loss.

### 46.6. Should You Run `docker run --network container:<id> nicolaka/netshoot` to Debug?

Some lab environments use that technique to run tools in a **shared network namespace**, yet it **spawns an extra container/process**, shares the workload's network access, and can raise security/exposure risks. Do not treat it as strictly read-only or a default production recommendation. Prefer Docker metadata, app logs, and authorized read-only `nsenter`; any debug container must comply with organizational image, permission, artifact, and cleanup policies.

### 46.7. Is a Docker Network with `Internal=true` an Incident?

Not necessarily. An internal-only network may be designed to restrict egress. If the container also attaches to another network with outbound access, the app might use that route instead. Confirm **intended architecture** with the owner and inspect source routes; never “fix” it by disabling isolation or attaching a public bridge without approval.

### 46.8. Container DNS Returns an Answer—Why Does It Still Time Out?

DNS only translates name→address. TCP SYN may drop, routing/NAT may be wrong, IPv6 may be unreachable, TLS certificate/SNI may fail, a proxy ACL may block it, or the backend service may be overloaded. Record the DNS answer and actual peer, then measure connect/TLS/HTTP per direction using pcaps/request IDs.

### 46.9. If a Docker Container Has IP `172.18.0.2`, Must the Remote Host See That Exact IP?

No, when the network uses outbound SNAT/MASQUERADE; the remote host usually sees the host WAN IP (or upstream NAT/proxy). In a routed/no-NAT setup, the remote host may see the container IP if upstream has routes and policies. Never assume source IP stays unchanged or port always changes; check NAT mode and real packet captures.

### 46.10. Why Does `docker port` Show a Mapping Yet External Clients Cannot Connect?

Port publishing is only the mapping configuration; the external path also involves host bind address, firewall/ACL/security group, router/NAT, userland proxy or kernel DNAT, container listener, app protocol, and DNS. Some Docker Desktop setups add a VM port-forwarding layer. Inspect each boundary with packets/logs rather than blaming the bridge as a whole.

### 46.11. Why Does `docker exec <container> ip` Say Command Not Found?

The image may be minimal/distroless without `iproute2` or a shell. That **is not evidence of broken networking**. Use `docker inspect` or authorized host `nsenter --net ip ...`, keeping namespace/host identity and permissions in mind. Never install new tools into production images just for convenience.

### 46.12. When Is an Investigation Considered Complete?

When you have identified the **container/netns/network mode**, veth/bridge if applicable, IP route/neighbor, host forwarding/NAT, two-way packets or capture limitations, and DNS/TLS/HTTP outcomes—complete with **confidence level**, owner, remaining open hypotheses, and re-test steps after an approved change. Having enough evidence to hand off to an owner does not grant permission to apply changes.

## 47. Investigation Report Template and Conclusion Examples

A strong report should remain readable days later without someone asking “where were you capturing?” or “which file does `tcp.stream=4` belong to?”:

```text
Incident ID / UTC timestamp + timezone:
Service=NETWORK_TROUBLESHOOTING / symptom / affected user scope:
Container name/ID (redacted for sharing), running/PID:
Docker daemon host/context, rootful/rootless/Desktop, OS/kernel:
Network mode, Docker network ID/driver, Internal, IPAM subnet/gateway:
All NetworkSettings.Networks attachments, IPv4/IPv6:
Container netns ID, eth0 ifindex/iflink, link/IP/MTU:
Host veth peer name/ifindex/iflink/master:
Host Linux bridge name/IP and bridge VLAN/FDB context:
Container route/rules/source to real destination:
Host routing tables/rules, uplink, VRF/VPN, IPv4/IPv6 forwarding:
Nftables/iptables backend, FORWARD policy/hook/priority:
NAT/MASQUERADE config, pre-NAT and post-NAT tuples:
Conntrack original/reply tuples, current count/limit, state:
Container DNS resolver, 127.0.0.11 if present, effective answers:
Actual remote peer/proxy, TCP/UDP port, SNI/HTTP version:
Authorized probe type/method, max requests/timeouts/packet budget:
Start/end time, client exit code, DNS/connect/TLS/HTTP timings:
Capture points: container/veth/bridge/host WAN/remote:
Per-capture interface, snaplen, filter, packet count/dropped count:
TCP SYN/ACK/SEQ or UDP sequence, direction, NAT translation:
Last observed packet and first point where absent:
ICMP errors/PMTU, interface/qdisc/firewall counters:
Request ID/trace ID, proxy/backend app logs if applicable:
Topology assumptions and exception checks (rootless/Desktop/overlay):
Evidence gathered vs. hypothesis vs. unknown; clock offsets:
Security handling: redaction, retention, permissions:
Owner, approved change scope, rollback, post-change validation:
```

### 47.1. Good Conclusion — Evidenced and Scoped

> “Container A uses Docker bridge network `app_net`, IP `172.18.0.2/16`, gateway `172.18.0.1`; `eth0` `iflink=27` matches host `vethc01` `ifindex=27`, master `br-app`. During a read-only GET to `198.51.100.20:443`, TCP SYN appears on host veth and bridge, yet is absent on `ens192` in a capture window verified for capture drop stats. The host has a WAN route and `net.ipv4.ip_forward=1`. A `FORWARD` firewall rule matching source `172.18.0.0/16` and TCP/443 incremented its drop counter during the exact probe interval. Data strongly supports forwarding policy blocking container egress before NAT/WAN. However, it is not yet proven whether all other flows share this issue; the firewall owner needs to review chain/hook/priority, apply a narrow change with rollback, then verify SYN/SYN-ACK and application HTTPS completion.”

This conclusion **does not** infer packet loss from a single counter: it correlates **config + packets + rules + timestamps + scope**. If you only have a one-sided pcap with an unverified filter, lower the confidence level accordingly.

### 47.2. Inadequate Conclusion

> “`docker0` is UP so the Docker network is fine. The container cannot reach the Internet because of Linux firewall; run `iptables -F`, delete the network, and recreate it.”

Wrong because the container may not even use `docker0`, veth/bridge/WAN/return paths were not observed, DNS/TLS/app were not separated, and dangerous actions were proposed that can trigger a host-wide outage or break isolation.

### 47.3. Hand Off to the Right Owner

If the fault is isolated to **Docker network attachment/veth**, hand off to the Docker/CNI/runtime owner; if at **host NAT/FORWARD**, hand off to host security/networking; if at **WAN/VPN/ISP**, hand off to routing; if at **DNS**, hand off to resolver/platform; if at **TLS/WAF/HTTP/gRPC**, hand off to application/edge. Never vaguely tell every team to “check the network”: provide **the last packet timestamp, first missing point, tuples, and relevant logs**.

## 48. Completion Checklist and Final Message

An investigation of **bridge, veth, and outbound paths through the host** meets quality standards when you:

1. **Confirm the right Docker daemon/host/context**, whether rootful Linux bridge or rootless/Desktop/host/overlay/macvlan, to apply the right topology.
2. **Read container/network attachments accurately**, Driver, IPAM subnet/gateway, `Internal`, and network mode without guessing from `docker0`.
3. **Verify network namespace and `ifindex`/`iflink`**, matching container `eth0` with the host veth peer and Linux bridge master at the same point in time.
4. **Verify L2/neighbors**, link state, bridge port/FDB/VLAN, and ARP or IPv6 ND to the gateway; understand gateway ping checks only the local path.
5. **Verify container routing**, source IP and default/connected routes for the real destination, catching multi-interface, IPv6/IPv4 selection, or overlapping VPN subnets.
6. **Verify host routing/forwarding**, uplink/interface, policy routing, VRF, and host `ip_forward` in the right context; host `OUTPUT` differs from container `FORWARD`.
7. **Inspect the actual firewall backend**, rules/hooks/priorities, state, and counters, without assuming one `ACCEPT` or `DOCKER-USER` tells the whole story.
8. **Inspect NAT and conntrack**, pre/post-MASQUERADE source/port, original/reply mappings, and return paths; never assume every bridge NATs or every published port governs egress.
9. **Separate DNS**, container resolver/`127.0.0.11`, and host DNS; verify queries/answers before mistaking a DNS timeout for TCP.
10. **Measure TCP/TLS/HTTP within bounds**, actual peer/IP/port, errno, exit code, status, SNI/cert, timings, and request ID; never equate TCP ACK with HTTP success.
11. **Capture packets with exact placement**, across veth/bridge/WAN/remote when permitted, both directions, matched flows/timestamps/filters/snaplen, checking capture drops, offload, and NAT translations.
12. **Compute before/after counter deltas in the same epoch**, knowing NIC/qdisc/conntrack drops may be aggregates rather than assigning them to one GET without per-flow proof.
13. **Check exceptions**: Docker Desktop VM, rootless user-space stack, host/none, overlay, routed/NAT IPv6, published ports, MTU/PMTUD, and cross-network isolation.
14. **Maintain safety with no guesswork edits**: never flush firewalls/conntrack, restart Docker, attach privileged debug containers, edit IPAM/MTU/VLAN, or open ports blindly.
15. **Deliver a reproducible report**: symptom/path, packet at last boundary, falsifiable hypotheses, missing data, owner, and post-approval validation/rollback.

**Key reminder:** In a rootful Linux bridge setup, **container `eth0` connects across veth to a Linux bridge, off-subnet packets enter host L3 forwarding, may undergo NAT at the host uplink, and replies must return via the right conntrack/route and veth**. Each step is a boundary to observe—not a toggle to flip experimentally. With **NETWORK_TROUBLESHOOTING**, always check network mode first, correlate two-way packets and logs, run small controlled probes, and modify configs only once evidence isolates the root cause.
