# Troubleshooting MTU, Packet-Capture Permissions, and Containers Missing Diagnostic Tools

## Lesson Objectives

In the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson builds a diagnostic workflow for three scenarios that are very easy to confuse:

1. **Small TCP packets get through while HTTPS, gRPC, or large data transfers hang:** this may relate to MTU/Path MTU Discovery (PMTUD), encapsulation, and MSS; it may also be a TLS/HTTP-layer timeout—never assume MTU automatically.
2. **`tcpdump` reports “Permission denied/Operation not permitted”:** this may stem from Linux capabilities, user namespaces, seccomp, container runtime policies, or capture point limits; it is not proof the network path is blocked.
3. **The container lacks `ping`, `curl`, `ip`, or even `sh`:** this is normally a property of minimal/distroless images, not broken container DNS/IP; choose an observation method that does not mutate production images.

This lesson aligns with the **NETWORK_TROUBLESHOOTING** service approach: start from symptoms and blast radius, check DNS, IP, routing, TCP, TLS, HTTP, packets, and logs, and isolate evidence rather than altering configurations by guesswork.

After this lesson, you will be able to:

- Sketch the packet path across the container network namespace, veth, Linux bridge, Docker NAT, host physical interface, overlay/tunnel, and destination.
- Distinguish **link/interface MTU**, **path MTU**, **TCP MSS**, IPv4 Don't Fragment (DF), IPv4 ICMP Fragmentation Needed, and IPv6 ICMPv6 Packet Too Big.
- Compute ICMP payloads for MTU probes matching IPv4/IPv6 headers, explain VXLAN/VPN overhead, and avoid forcing one fixed MTU onto every tunnel.
- Verify a **PMTUD black hole** using packet sizes, SYN MSS, TCP sequence/ACKs, ICMP feedback, two-point packet captures, and client/server logs.
- Distinguish **`CAP_NET_RAW`** from **`CAP_NET_ADMIN`**, root inside a container, user namespaces, rootless Docker, seccomp/AppArmor/SELinux, and file/PCAP storage restrictions.
- Diagnose `tcpdump` permission errors **without defaulting to `--privileged`**, disabling seccomp, or granting excessive capabilities.
- Use `docker inspect`, `docker network inspect`, `docker exec`, `ip`, `ss`, `tracepath`, `tcpdump`, `nsenter`, or an approved debug container targeting where the network namespace actually resides.
- Work with images lacking tools or shells via logs, runtime metadata, host-side namespace diagnostics, and **approved** debug tools instead of running `apt`/`apk` inside live containers.
- Distinguish issues across Docker bridge, rootless networking, Docker Desktop VM, overlay, Kubernetes/CNI, and external firewalls.
- Write a report structured by **Observed / Inferred / Unknown**, including falsification tests, data-collection scope, and final verification steps.

> **Core rule:** “Cannot ping,” “no `tcpdump`,” and “large packets fail” are **three distinct observations**. Never use a tool/permission/file-write error as proof packets were dropped on the wire.

## 1. Opening Scenario: Container Calls API Quickly on Health Checks, Hangs on Large Transfers

Suppose an app container `orders-worker` on a Linux Docker host calls `https://api.example.com`:

- DNS resolves and TCP/443 usually connects.
- Small responses or `/health` sometimes succeed.
- Requests sending large bodies or TLS handshakes with large certificate chains time out; host packet captures show repeated TCP retransmissions.
- An engineer runs `docker exec orders-worker tcpdump ...` and gets `executable file not found`.
- Another engineer installs `tcpdump` in a test container, yet running capture reports `Operation not permitted`.

None of those lines alone proves “MTU 1500 is wrong” or “Docker firewall drops packets.” Separate **three independent issues**:

| Phenomenon | Suspect group | First verification step |
|---|---|---|
| Small packets OK, large ones time out | MTU/PMTUD, MSS, tunnel overhead, TLS/HTTP flow | Collect packet sizes, MSS, ICMP/ICMPv6 PTB, and drop point |
| `tcpdump` does not exist | Minimal image / missing package | Check image/runtime metadata; use host-side or authorized debug container |
| `tcpdump` exists yet cannot open interface | Capabilities, userns, seccomp/LSM, interface, filesystem | Read effective privileges, exact error, interface/namespace, policy owner |
| `ping` missing or permission denied | Image tool or `CAP_NET_RAW`, ping implementation | Do not infer network unreachable; test TCP/DNS with other tools |
| Only a VPN-routed path fails | Path MTU, routing, return path, different policy | Compare direct path vs. VPN/overlay; synchronize endpoint captures |
| HTTPS returns HTTP 413/403/504 | HTTP/proxy/application response, not simply MTU | Read status, request ID, upstream logs, and TCP/TLS timeline |

**Goal of investigation:** identify the affected segment, failing layer, and which probe could falsify your hypothesis. Never “fix” via `docker network rm`, lowering host-wide MTU, opening firewalls completely, or `--privileged`.

## 2. Packet Paths in Docker: Identify the Exact Network Mode

### 2.1. Three Layers to Observe

A container has no “magical single Ethernet wire.” Normally separate:

- **Namespace inside the container:** `eth0` or other interfaces, local IPs, routes, sockets, DNS config.
- **Host/VM running Docker Engine:** veth peer, Linux bridge, forwarding/NAT/filtering/conntrack, physical NIC, overlay/VPN.
- **Layers outside the host:** cloud security groups, routers/firewalls, load balancers, DNS resolvers, and remote endpoints.

Example for Docker bridge on native Linux:

```mermaid
flowchart LR
  A["Container app<br/>netns: eth0"] --> V["veth peer on host"]
  V --> B["Linux bridge<br/>bridge network"]
  B --> F["Host routing + NAT/conntrack<br/>iptables/nftables"]
  F --> N["Host NIC / VPN / Overlay"]
  N --> R["Firewall / Internet / Remote API"]
  R -. "ACK, ICMP PTB, or reply" .-> N
```

This diagram is a conceptual model. Docker can use a userspace proxy or another mode; **`host`**, **`none`**, **`macvlan`**, **`ipvlan`**, **`overlay`**, **`rootless`**, and Docker Desktop do not follow the exact same veth-bridge-NAT chain.

### 2.2. Inventory Network Mode Without Modifying the Container

```bash
# Docker CLI must talk to the environment's right daemon/engine.
docker context show

# Identify the container assigned for inspection.
docker ps --no-trunc

# Network mode, container host PID, process state.
docker inspect --format \
  'name={{.Name}} mode={{.HostConfig.NetworkMode}} pid={{.State.Pid}} running={{.State.Running}}' \
  orders-worker

# Network attachments (do not dump full env/secrets).
docker inspect --format \
  '{{range $name, $net := .NetworkSettings.Networks}}network={{$name}} ip={{$net.IPAddress}} gateway={{$net.Gateway}} {{end}}' \
  orders-worker

# Inspect only the network attached to the container once name is verified:
docker network inspect app-net
```

Names like `orders-worker` and `app-net` are illustrative. Full `docker inspect` can expose environment variables, mounts, labels, and sensitive details; prefer `--format` to extract only needed fields. If a container is stopped, `State.Pid` is normally no longer a live namespace PID you can observe.

### 2.3. Network Modes to Distinguish

| Docker network mode/driver | Key diagnostic traits | Trap |
|---|---|---|
| **bridge** on Linux | Container has netns, veth/bridge; egress usually NAT/forwarded | `eth0` in container differs from `eth0` on host |
| **host** | Container shares host network namespace in matching mode | Host routes/sockets/captures share the same namespace |
| **none** | No Docker-created connectivity beyond loopback per mode | Missing external route is not necessarily a firewall drop |
| **overlay** | Cross-host traffic may use VXLAN or other encapsulation | Inner MTU must account for underlay overhead |
| **macvlan/ipvlan** | IPs and datapaths differ from normal bridge/NAT | Does not automatically have a Docker veth peer/bridge |
| **rootless engine** | Networking may traverse user-mode stack like `slirp4netns`/`pasta`, per setup | Host-side veth/iptables/caps differ from rootful Docker |
| **Docker Desktop** | Engine normally runs inside a Linux VM on macOS/Windows | Host shell cannot directly see Linux VM netns/veth |

Do not infer topology solely from `eth0` naming or IP prefix `172.17.0.0/16`. Docker networks vary by configuration; Kubernetes/CNI, Swarm/overlay, and Desktop use distinct datapaths.

### 2.4. Published Port Is Not the Container Application Port

Example:

```text
Client TCP -> Docker host:8443
                   |
             DNAT / forwarding / proxy (config-dependent)
                   |
             Container:8080
```

An inbound packet enters the host on destination port 8443; inside the container after mapping it may be 8080. A BPF filter inside the container using `tcp port 8443` **will not match**. With outbound SNAT, source IP/port seen outside the host differ from source inside the container. Record **the tuple at each point**, rather than reusing one IP/port filter across all captures.

## 3. MTU, MSS, and Path MTU: Three Different Numbers

### 3.1. Interface MTU

**MTU (Maximum Transmission Unit)** normally denotes the maximum size of an **IP-layer packet** transmissible on a link/interface without IP fragmentation on that specific hop. It excludes Layer-2 framing headers and is not throughput/bytes per second.

For example, an Ethernet interface with MTU 1500 can carry a 1500-byte IPv4 packet (IPv4 header + TCP header + TCP payload), excluding Ethernet framing. However, veths, bridges, VXLANs, VPN tunnels, and underlays impose their own overhead and limits.

### 3.2. Path MTU

**Path MTU** is the largest IP packet size able to traverse the path from source to destination **under the actual encapsulation** without needing fragmentation at intermediate hops. Intuitively, it cannot exceed the lowest effective limit along the path.

An interface showing `eth0 MTU=1500` **does not prove** the entire path from container through VPN supports 1500. A tunnel adding outer IP/UDP/VXLAN/IPsec/WireGuard headers forces inner payloads to be smaller.

### 3.3. TCP MSS

**Maximum Segment Size (MSS)** is the maximum TCP payload per segment negotiated by TCP, tied to PMTU and IP/TCP overhead. For IPv4 without options:

```text
IPv4 path MTU 1500:
  IPv4 header 20 bytes
  TCP header  20 bytes
  TCP MSS ≈ 1500 - 20 - 20 = 1460 bytes

IPv6 path MTU 1500:
  IPv6 base header 40 bytes
  TCP base header  20 bytes
  TCP MSS ≈ 1500 - 40 - 20 = 1440 bytes
```

Actual MSS can be lower due to TCP/IP options, IPv6 extension headers, encapsulation, policies, or MSS clamping. Never assume exact MSS comes simply from subtracting 40 or 60 on every packet. TCP MSS options are advertised in SYN; both sides may propose different MSS values.

### 3.4. Crucial Distinctions

- **MTU 1500** does not mean an app can send at most 1500 bytes per request.
- **MSS 1460** does not mean a connection can carry only one segment.
- **Small Path MTU** does not mean all TCP traffic times out: TCP works fine if the sender uses properly sized segments and PMTUD receives feedback.
- **Low TCP throughput** does not automatically mean MTU is at fault: windows, cwnd, queues, CPU, application, or TLS/HTTP can bottleneck too.

## 4. Overlay/VPN Encapsulation and Overhead

### 4.1. Why Tunnels Consume “Payload Space”

An inner packet may be encapsulated as:

```text
Outer Ethernet
  Outer IPv4/IPv6
    Outer UDP (if used)
      VXLAN / VPN headers
        Inner Ethernet/IP/TCP
          Application data
```

If the outer underlay IP MTU is 1500, an inner packet cannot remain 1500 **plus tunnel headers** and still fit the outer path; you need a smaller inner MTU or proper fragmentation/PMTUD.

### 4.2. VXLAN Overhead Example

For standard VXLAN over outer IPv4 without options:

```text
Outer IPv4 header = 20 bytes
Outer UDP header  =  8 bytes
VXLAN header      =  8 bytes
Inner Ethernet    = 14 bytes
--------------------------------
Overhead          = 50 bytes

Underlay IP MTU 1500 -> max inner IP MTU roughly 1450 bytes
```

With outer IPv6:

```text
Outer IPv6 base   = 40 bytes
UDP               =  8 bytes
VXLAN             =  8 bytes
Inner Ethernet    = 14 bytes
--------------------------------
Overhead          = 70 bytes

Underlay IP MTU 1500 -> max inner IP MTU roughly 1430 bytes
```

This is an **estimate for a specific encapsulation**, omitting VXLAN extensions, underlay VLANs (which affect framing/L2 constraints), IPsec/WireGuard headers, or nested tunnels. **Never** claim “every Docker overlay uses MTU=1450” from this arithmetic; inspect actual engine/network driver settings, underlay MTU, and options.

### 4.3. VPNs and Cloud Paths

VPN clients, WireGuard, IPsec/ESP, GRE, cloud overlays, and service mesh datapaths each carry different overhead. A path already inside one tunnel can be nested inside another; the MTU advertised inside the container does not reflect **effective path MTU** to the remote endpoint. Troubleshooting requires knowing:

- Inner interface MTU (container/veth).
- Bridge/overlay interface MTU.
- Host egress interface or VPN tunnel MTU.
- Underlay/bottleneck MTU, including any ECMP/link with tighter limits.
- Outer tunnel IP family, fragmentation policy, and ICMP feedback.

## 5. PMTUD: Large Packets Drop While Small Packets Succeed

### 5.1. IPv4 DF and ICMP Fragmentation Needed

With an IPv4 packet carrying **Don't Fragment (DF)** set, a router cannot forward the packet over a smaller-MTU link without fragmenting. Normally the router drops the packet and returns **ICMP Destination Unreachable — Fragmentation Needed** (type 3, code 4) containing the next-hop MTU.

```text
Container -> Host -> VPN -> Router [small MTU bottleneck]
   |                          |
   | ---- IPv4 DF, size 1500 ->X
   |                          |
   |<--- ICMP frag needed ----|
   |
   +-- TCP shrinks packetization if feedback reaches sender
```

When ICMP feedback is blocked, routed back wrongly, or ignored by the sender, large data keeps retransmitting. This condition is commonly called a **PMTUD black hole**.

### 5.2. IPv6 Packet Too Big

IPv6 routers **do not fragment packets while forwarding**. When a packet is too large for an outbound link, a router sends **ICMPv6 Packet Too Big (type 2)** back to the source. Blocking this ICMPv6 message severely breaks IPv6 path MTU discovery.

Do not apply IPv4 DF-bit logic to IPv6, and never treat “block all ICMP/ICMPv6” as harmless security hardening. Alongside `ping`/`tracepath`, examine ICMPv6 PTB, TCP MSS, packet sizes, and TCP ACK timelines.

### 5.3. PLPMTUD and Implementation Differences

Some TCP stacks support **Packetization Layer PMTUD (PLPMTUD)** or MTU probing to detect black holes even when ICMP is unreliable. However, **never assume every container/host/kernel enables and succeeds with PLPMTUD**. Sysctls and kernel behavior vary across platforms/implementations.

**Do not** treat a request that eventually succeeds after several retransmissions as proof PMTUD is healthy; the stack may have fallen back after timeouts, causing severe tail latency.

### 5.4. Clues Suggesting a PMTUD Black Hole

- Small SYN/SYN-ACK/ACK succeed, while **large TLS certificate flights, large HTTP response bodies, or large uploads** stall.
- Repeated retransmissions of the **same TCP sequence range and similar segment sizes**.
- Large packets leave point A yet never reach point B; small packets get through.
- IPv4 ICMP frag-needed / IPv6 PTB is dropped or routed asymmetrically.
- Failure occurs only over **VPN/overlay/tunnel**, not on a direct path to the same endpoint.
- Similar app flows over an alternate route or with smaller payloads succeed.

These clues **only form a hypothesis**, since large TLS certificates/HTTP bodies can also hit proxy size limits, app stalls, WAFs, timeouts, or congestion. You still need packet-size and drop-point evidence.

## 6. Calculating MTU Probe Payloads: Do Not Confuse Sizes

### 6.1. IPv4 Ping with DF on Linux

If a real path has IPv4 IP MTU 1500 with a 20-byte IPv4 header + 8-byte ICMP Echo header:

```text
ICMP Echo payload = 1500 - 20 - 8 = 1472 bytes
```

Test on a **host/container with appropriate tools and permissions**, targeting only authorized endpoints:

```bash
# Documentation address example; replace with authorized lab/endpoint.
ping -4 -M do -s 1472 -c 3 198.51.100.20

# Smaller payload for correlation.
ping -4 -M do -s 1372 -c 3 198.51.100.20
```

`-M do` is a Linux iputils option for DF/PMTU; it is not identical on every BusyBox, Windows, or third-party tool. In some environments, `ping` uses raw vs. dgram ICMP with different capability requirements. **Ping failing does not prove an MTU limit**: ICMP Echo may be blocked by policy or rate-limited; a passing ping verifies **only that probe's path**, not that TCP/443 uses the same route/QoS/ECMP.

### 6.2. Equivalent IPv6 Echo Sizing

With a 40-byte IPv6 base header and 8-byte ICMPv6 header:

```text
IPv6 MTU 1500 -> ICMPv6 Echo payload ≈ 1500 - 40 - 8 = 1452 bytes
```

Illustrative probe:

```bash
ping -6 -s 1452 -c 3 2001:db8:20::20
```

`2001:db8::/32` is reserved for documentation. IPv6 has different fragmentation/MTU semantics from IPv4, and ICMPv6 Echo passing/failing alone cannot locate a PTB black hole. Inspect **packet sizes, ICMPv6 Packet Too Big, routes, and captures** rather than concluding from ping alone that every TCP/IPv6 flow carries 1500 B.

### 6.3. `tracepath` Can Help Yet Is Not Absolute Proof

```bash
# Use only if tool exists and endpoint is authorized.
tracepath -n 198.51.100.20

# On many builds, -p picks probe port; it is not a TCP handshake.
tracepath -n -p 443 198.51.100.20
```

`tracepath` typically uses UDP probes/ICMP feedback to estimate PMTU; firewalls can block replies, ECMP can pick a different path from TCP traffic, and output depends on OS/version. Do not read one `pmtu 1500` line as proof every TCP path supports 1500.

### 6.4. Record Probe Sizes in a Structured Table

| Probe | Payload | Assumed IPv4 size | Observation | Limitation |
|---|---:|---:|---|---|
| Small Echo | 1200 B | 1228 B | Actual pass/fail | ICMP policy and routing |
| Medium Echo | 1372 B | 1400 B | For correlation | IPv4 options if any |
| Large Echo | 1422 B | 1450 B | For correlation | Does not verify TCP MSS |
| Near-1500 Echo | 1472 B | 1500 B | For correlation | Tool-specific DF/fragmentation semantics |

Increase/decrease sizes controllably; never spam probes. If probes impact traffic or hit ICMP filtering, switch to TCP captures/endpoint telemetry instead of continuing ICMP sweeps.

## 7. TCP MSS and SYN: Guiding Large-Packet Investigation

### 7.1. MSS Is Advertised During Handshake

In TCP SYN and SYN-ACK, each side can advertise an **MSS option** for data it wishes to receive. A middlebox can **clamp MSS** so inner packets do not exceed a VPN's MTU. If a capture starts mid-connection, **SYN/MSS will be missing**, so you cannot infer the negotiated MSS.

Example:

```text
Container client SYN:
  MSS=1460, WS=7, SACK permitted
Host egress over tunnel:
  MSS may be clamped to 1360 (if policy configured)
Server SYN,ACK:
  MSS=1360
```

Numbers are illustrative; each direction has its own MSS, so inspect the data-carrying direction carefully. **MSS clamping does not apply automatically to every TCP flow and does not replace checking ICMP/PTB or underlay MTU.**

### 7.2. Observation Is Non-Intrusive

Use Wireshark or `tshark` to read SYN/MSS:

```bash
# Analyze an existing PCAP file only; changes nothing in the environment.
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.flags.syn == 1' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.options.mss_val

# Read segment lengths, retransmissions, and ICMP in that same file.
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.analysis.retransmission || icmp || icmpv6' \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.len -e ipv6.plen -e tcp.seq -e tcp.len
```

Depending on Wireshark version, field names and dissection vary. IPv4 `ip.len` is total length per IP header, whereas IPv6 `ipv6.plen` is payload length **excluding the 40-byte IPv6 base header**. Never treat the two fields as directly equal when computing IP packet sizes.

### 7.3. MSS 1460 Does Not Prove the Tunnel Carries 1500-Byte Packets

The sender may emit smaller TCP payloads, or use PLPMTUD, segmentation offload, ACK pacing, or a proxy. Proving large packets dropped requires observing **real data and ACK packets at the exact boundary**.

## 8. Offloading: “Oversized” Packets in Host PCAPs May Not Be on the Wire

TSO/GSO mechanisms can show TCP/IP “packets” larger than link MTU in host captures before the NIC segments them. GRO/LRO can coalesce inbound packets on the receive path before the capture hook.

| Mechanism | What PCAP looks like | Must NOT infer |
|---|---|---|
| **TSO/GSO** | Outbound TCP segment larger than interface MTU | Router transmitted a giant Ethernet frame |
| **GRO/LRO** | Inbound packets merged on host | App received one giant wire packet |
| **Checksum offload** | Outbound checksum marked “bad” | Cable/NIC corrupted the packet |
| **Virtual switch/VPN encapsulation** | Inner vs. outer headers differ | Two captures belong to different flows |

Never disable production offloading just to silence Wireshark warnings. To verify on-wire sizes, capture **at an appropriate post-segmentation point**, a NIC/switch mirror, or peer ingress, synchronize timestamps, and check for capture drops.

## 9. Safe Read-Only Checks for IP/Route/Interface MTU

### 9.1. Inside the Container When Tools Exist

```bash
# Example inside container with iproute2; read-only, do not modify.
ip -br address
ip -d link show
ip -4 route show
ip -6 route show
ip -4 route get 198.51.100.20
ss -tn
```

`ip -d link show` reports MTUs and interface details seen by the container. `ip route get` computes the expected route in the active namespace/scope, though it may not hold if the app uses a proxy, `SO_MARK`, policy routing, alternate source, or another namespace.

### 9.2. From the Native Linux Docker Host

```bash
# View host interfaces and MTUs, bridge/veth/overlay if present.
ip -d link show

# Read-only list of Docker networks.
docker network ls

# Inspect specific network once name is verified.
docker network inspect app-net
```

Docker bridge interfaces may be named `docker0` or `br-...`; container veth peers have generated names. **Never assume** an interface is the real peer solely because its name looks familiar. Combine interface index/peer mappings, Docker metadata, namespaces, and routes when needed.

### 9.3. Differing MTUs Can Still Be Valid

```text
Container eth0         MTU 1500
Host docker bridge     MTU 1500
Host tun0 VPN          MTU 1380
Physical NIC           MTU 1500
Remote path            PMTU 1380 or lower
```

This alone does not prove an error: TCP can adapt via MSS/PMTUD and run fine. Check whether **container traffic actually traverses `tun0`**, and whether ICMP/PTB + MSS feedback reaches the sender.

### 9.4. Docker Network MTU Option Is Configuration, Not Evidence

Some Docker network drivers accept MTU network options; defaults, option keys, and container inheritance depend on engine version, driver, and daemon config. Seeing no network MTU option **does not prove MTU=1500** in every case.

Never edit `/etc/docker/daemon.json`, recreate networks, or restart Docker to “test MTU” before locating the bottleneck; changes can cause downtime across many containers.

## 10. Linux Network Namespaces: Where Is “eth0”?

### 10.1. Host and Container Are Two Perspectives

Inside the container:

```text
eth0 (container netns)
  -> veth peer on host
  -> Linux bridge / routing/NAT
  -> host egress interface
```

Running `tcpdump -i eth0` inside the container captures a different point from `tcpdump -i eth0` on the host. On Docker Desktop, the daemon lives inside a Linux VM; `ip link` on a macOS/Windows host **cannot directly see the Linux VM's veths**.

### 10.2. Getting the PID and Permission to Observe the Right Namespace

```bash
# From native Linux Docker Engine; container must be running.
docker inspect --format '{{.State.Pid}}' orders-worker

# If host permissions allow and real PID is 12345:
sudo nsenter -t 12345 -n ip -d link show
sudo nsenter -t 12345 -n ip route show
sudo nsenter -t 12345 -n ss -tn
```

These `nsenter` commands **only read network state**, yet entering another process's network namespace requires elevated host privileges, and `12345` is an illustrative PID. Never target an unverified PID or an unauthorized host. On rootless Docker, user namespaces, Docker Desktop, or remote daemons, host PIDs and `nsenter` privileges may not behave like this example.

### 10.3. Do Not Confuse Visibility into a Namespace with Permission to Modify It

Having permission to run `docker exec` or `nsenter` does not grant permission to change IPs, MTUs, routes, iptables, sysctls, or live processes. **Read first, preserve the scene**, and obtain approval before modifying configs.

## 11. Packet-Capture Permissions: CAP_NET_RAW, CAP_NET_ADMIN, and Root

### 11.1. What Does `tcpdump` Need on Linux?

On Linux, `libpcap`/`tcpdump` normally opens packet sockets (e.g. `AF_PACKET`). **`CAP_NET_RAW`** is the capability typically tied to creating raw/packet sockets. **`CAP_NET_ADMIN`** covers broader network/interface administration and certain capture modes such as promiscuous interface configuration. Actual requirements depend on capture mode, kernel, LSM/seccomp, and environment policies.

**Key points:**

- **Root inside a container ≠ root on the host** and does not automatically hold all capabilities.
- Default rootful Docker grants a bounded capability set; `NET_RAW` may be present while `NET_ADMIN` usually is not, depending on engine/policy.
- **`CAP_NET_RAW` does not guarantee** the tool can access an interface or write PCAP files.
- **`CAP_NET_ADMIN` is not needed for every read/capture**; never grant it when `NET_RAW` and non-promiscuous capture suffice.
- `--privileged` grants excessively broad privileges far beyond tracing one flow; never use it as a default shortcut.

### 11.2. Common Symptoms

| Symptom | Likely cause | Next check |
|---|---|---|
| `tcpdump: command not found` | Image lacks binary | Image/tool inventory, host namespace/debug image |
| `tcpdump: Operation not permitted` | Missing capability, seccomp/LSM, namespace | Effective capabilities, runtime policy, capture point |
| `tcpdump: Permission denied` writing PCAP | Directory/volume permissions, read-only filesystem | `-w` path, mount ACL, disk/quota |
| `tcpdump: No such device` | Interface absent in netns | `ip link`/`tcpdump -D` inside exact namespace |
| Capture runs yet records zero packets | Wrong BPF, route, namespace, NAT, offload, or no traffic sent | Flow/path, two-point capture, drop counters |
| `ping: permission denied` | ICMP socket/capabilities/sysctl/tool behavior | Test TCP connect and logs before blaming network |

One command can fail for multiple reasons. Read verbatim **stderr, image, UID, caps, seccomp/LSM, interface name, and capture output path** rather than latching onto a single word like “denied.”

### 11.3. Inspect Effective Capabilities Without Altering Them

```bash
# If procfs and read permissions exist inside container:
grep -E '^(Name|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status

# Check Docker caps/security options from host.
docker inspect --format \
  'cap_add={{.HostConfig.CapAdd}} cap_drop={{.HostConfig.CapDrop}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  orders-worker

# If capsh is available on host/debug environment:
capsh --decode=00000000a80425fb
```

The hex string in `capsh` **illustrates decoding only**, not guaranteed default caps for every container; substitute your real `CapEff`. Empty `CapAdd` does not prove full rights; `CapDrop`, effective set, user namespaces, daemon/rootless settings, and security policies all matter. `grep`/`capsh` may be absent inside distroless images.

### 11.4. Capture Permissions Differ from Output File Access

Example:

```bash
# Once authorized to capture, print metadata to terminal only:
tcpdump -ni eth0 -p -s 128 -c 20 'tcp port 443'

# Using -w writes a file: requires an authorized directory, ACLs, quota,
# collection window, and retention/deletion plan per policy.
tcpdump -ni eth0 -p -s 128 -c 100 \
  -w /secure/incident/short-capture.pcap \
  'host 198.51.100.20 and tcp port 443'
```

`-p` requests non-promiscuous mode, useful to reduce requirements/impact in some setups, though **not guaranteed** to bypass every restriction. Run captures only on authorized systems/flows; `/secure/incident` is an illustrative path—never write or export captures to unprotected locations.

## 12. Seccomp, AppArmor/SELinux, User Namespaces, and Rootless

### 12.1. Capabilities Are One Layer, Not the Entire Permission Model

Linux enforces independent layers:

- **Capabilities:** e.g. `CAP_NET_RAW` for packet sockets, `CAP_NET_ADMIN` for network administration.
- **User namespaces/rootless Docker:** UID/GID mapping and namespace execution privileges; not equivalent to host root.
- **Seccomp:** syscall filtering; profiles may restrict tools or socket options.
- **AppArmor/SELinux:** mandatory access control restricting device/file/socket actions.
- **Read-only root filesystems, mounts, ACLs, quotas:** can fail PCAP writes even when packet sockets open cleanly.
- **Runtime/orchestrator policy:** may forbid adding capabilities, host namespaces, or debug containers.

**Never recommend** `--security-opt seccomp=unconfined`, `--privileged`, or disabling AppArmor/SELinux in production just to make `tcpdump` run. If an exception is required, the security owner must evaluate scope, duration, and rollback.

### 12.2. Rootless Docker

Rootless mode may use user-mode networking (`slirp4netns`/`pasta` depending on engine), changing routes/MTUs, port mappings, and capture points compared to rootful Linux bridge. `nsenter` from the host may fail to enter namespaces like a rootful daemon, or may observe only one layer of user-mode forwarding. Identify the rootless Docker context/daemon first and pick supported observability tools. Never guess packets “dropped in Docker iptables” when traffic never traverses that path.

### 12.3. Docker Desktop

On Windows/macOS, the Engine runs inside a Linux VM or equivalent virtualization layer. `docker exec` targets containers inside that engine, whereas Linux host-side `ip link`/`nsenter` requires the actual VM environment. Running `nsenter -t <pid>` in a Windows PowerShell host **cannot access the Linux VM's netns**. Use platform-owner-approved tooling or controlled debug containers.

## 13. Containers Lacking `ping`, `curl`, `ip`, `ss`, or a Shell

### 13.1. Minimal Images Are a Feature, Not a Bug

Many production images use `scratch`, distroless, slim Alpine, or multi-stage builds to shrink size and attack surface. They often **omit**:

- `bash`, `sh`, or package managers.
- `ping`, `traceroute`, `tracepath`, `curl`.
- `ip`/iproute2, `ss`, `netstat`, `tcpdump`.
- `nslookup`/`dig` or file utilities.

`docker exec orders-worker sh` failing because `sh` does not exist **does not mean the container crashed or the network is unreachable**. `ping: not found` proves only that the binary is absent from the filesystem/runtime.

### 13.2. Never Install Packages into Production Containers for a “Quick Debug”

```text
docker exec ... apk add tcpdump
docker exec ... apt-get install iproute2
docker exec ... sh -c 'curl | sh'
```

These are **anti-patterns to avoid by default**, not recommended commands. Installing packages into a live container can:

- Fail due to distroless, no shell, or non-root user.
- Mutate the workload under investigation, breaking reproducibility and auditability.
- Violate read-only rootfs or egress policies.
- Pull from unapproved repositories, introducing supply-chain risk.
- Vanish upon container recreation without reaching the official image build.

Prefer logs, Docker metadata, host-side namespace tools, or **approved** debug images. Never say “just add `curl` to the production image” if security posture forbids it.

### 13.3. Observations That Require No Tools Inside the Container

```bash
# From host with Docker CLI and authorized scope.
docker ps --no-trunc

# Network mode, PID, state; do not print Environment secrets.
docker inspect --format \
  'name={{.Name}} mode={{.HostConfig.NetworkMode}} pid={{.State.Pid}}' \
  orders-worker

# Workload logs if permitted by owner.
docker logs --since 10m --tail 100 orders-worker

# Port mappings from Docker metadata (differs from actual listener).
docker port orders-worker

# Network metadata.
docker network inspect app-net
```

`docker logs` can hold tokens, URL query secrets, and customer data; read only within authorized scope. `docker port` reports published port mappings, not proof the service is listening or network ingress rules allow traffic.

### 13.4. “No Tools” Does Not Mean Zero Observability

An application can expose health/readiness metrics, structured error logs, built-in HTTP client tracing, socket telemetry, or OpenTelemetry spans. Use them to pinpoint DNS/TCP/TLS/HTTP stages. When raw packets are truly needed, use **host/VM captures targeting the right namespace** or an **approved temporary debug container** per policy. If Docker Engine runs on Desktop or a remote daemon, never apply native local host commands blindly.

## 14. Three Debugging Approaches When the Container Lacks Tools

Pick in order of **least invasiveness first**. An image lacking `sh`/`tcpdump` does not halt the investigation.

### 14.1. Option A — Metadata, Application Logs, and Telemetry

Use `docker inspect --format` to confirm network mode, IP addresses, PID, and published ports; use `docker logs`/traces to see DNS/TCP/TLS/HTTP stages. If the app logs remote sockets/exceptions and request IDs, that may be enough to isolate the fault. Prefer classified logs and never dump raw `Environment` containing tokens.

### 14.2. Option B — Host Tools Entering the netns on Native Linux

On **rootful native Linux** Docker Engine, authorized operators can run host tools inside the container's network namespace:

```bash
# Container must be running; verify PID from the right engine.
PID="$(docker inspect --format '{{.State.Pid}}' orders-worker)"
printf 'Container init PID: %s\n' "$PID"

# Read-only network namespace checks when authorized.
sudo nsenter -t "$PID" -n ip -d link show
sudo nsenter -t "$PID" -n ip -4 route show
sudo nsenter -t "$PID" -n ss -tn

# Short, non-promiscuous capture within approved scope only.
sudo nsenter -t "$PID" -n tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

**Limitations:** `PID` changes on container restart; verify it is non-empty and belongs to the target process rather than using a guessed PID. `nsenter -n` switches only the **network namespace**, using host filesystems/binaries without installing `ip`/`tcpdump` into the target. Entering namespaces requires Linux host privileges under security controls. Do not apply mechanically to rootless, Docker Desktop, or remote daemons.

### 14.3. Option C — Approved Debug Container Sharing the Network Namespace

Docker lets a debug container share a target container's network namespace via `--network container:<target>`. Run the following **only when approved by platform/security owners**, using a trusted image/digest and minimal privileges:

```bash
# $APPROVED_DEBUG_IMAGE provided by owner; never use a random image.
docker run --rm \
  --network container:orders-worker \
  --cap-drop ALL \
  --cap-add NET_RAW \
  --security-opt no-new-privileges \
  "$APPROVED_DEBUG_IMAGE" \
  tcpdump -ni eth0 -p -s 128 -c 60 \
  'host 198.51.100.20 and tcp port 443'
```

This **creates a new container**—it is not a read-only operation. The debug container shares the **network namespace**, yet **does not automatically share the target's filesystem, PID namespace, or environment**. `/etc/resolv.conf` inside the debug image may differ from the mount seen by the real application. `CAP_NET_RAW` is normally the minimum capability for packet sockets; seccomp/LSM/rootless can still block capture. Never add `NET_ADMIN`/`SYS_ADMIN`, `--privileged`, or host networking without justification and approval. A debug container can observe sensitive traffic inside the shared netns; bound filters and duration tightly.

No `docker exec -u root` flag can grant a running container additional capabilities beyond its bounding set. Pulling an image from a registry must follow supply-chain, pinned-digest, and registry-access approvals. `--rm` deletes only the debug container on exit, not any PCAP files saved to external mounts.

### 14.4. Kubernetes or Docker Desktop Contexts

- **Kubernetes:** ephemeral debug containers can help if RBAC/admission policies allow them. Never assume debug images receive `CAP_NET_RAW` or host namespace access.
- **Docker Desktop:** Engine normally runs in a Linux VM; Windows/macOS host shells lack direct Linux host PIDs/netns for `nsenter`.
- **Rootless Docker:** user-mode network stacks change capture points; rootful host `nsenter` instructions do not map directly.
- **Capture disallowed:** rely on application logs, proxy metrics, and flow logs; never sneak privilege escalations just to “get evidence.”

### 14.5. Decision Matrix

| Situation | Preferred observation method | Avoid |
|---|---|---|
| Need to tell DNS/TCP/TLS failure apart | App logs/traces/inspect | Installing lots of tools into image |
| Linux host with netns permissions | Host `nsenter -n` + host tools | Modifying routes/MTU inside netns |
| Host lacks permission to enter netns | Approved debug container or platform observability | `--privileged` |
| Stdout capture works, `-w` fails | Check filesystem/volume/ACL | Granting unrelated `NET_ADMIN` |
| Distroless container has no shell | Host/runtime diagnostics | Retrying `docker exec sh` repeatedly |
| Docker Desktop/remote daemon | Debug via the exact Engine/VM | `nsenter` on the wrong OS host |
| PCAP not allowed | Existing metrics/logs/flow data | Unapproved full packet capture |

## 15. Two-Point Packet Capture Across Docker/NAT/Tunnels

### 15.1. Each Capture Point Answers a Different Question

| Observation point | What it tells you | What remains unknown |
|---|---|---|
| Container `eth0` | Flow/tuple, TCP SYN/MSS, data/ACK in netns | Host NAT, whether packet left the host |
| Host veth/bridge | Whether packet crossed bridge/forwarding | Whether it reached remote peer |
| Host egress/VPN | Outer/translated tuple, encapsulation, packet size | Whether real peer received it |
| Remote peer ingress | Whether data arrived at receiver | Whether return ACK reached sender |
| ICMP/PTB reply | Whether path feedback returned to origin | Whether app processed it / shrank segment size |

Not every incident needs every point. Pick **two points that discriminate a hypothesis** and expand only if evidence remains inconclusive.

### 15.2. BPF Filters Must Match IP Family and NAT Tuples

```text
Container:      172.18.0.2:51500 -> 203.0.113.80:443
Host post-SNAT: 198.51.100.25:62000 -> 203.0.113.80:443
Return:         203.0.113.80:443 -> 198.51.100.25:62000
Reverse NAT:    203.0.113.80:443 -> 172.18.0.2:51500
```

Filtering `host 172.18.0.2` on the physical NIC post-SNAT can return zero packets even when packets left the host. With overlay/VPN, physical captures see **outer tunnel tuples** rather than inner TCP. Match each filter to the tuple at that capture point, correlating conntrack/NAT mappings and timestamps.

### 15.3. Short Metadata Capture Example When Authorized

```bash
# Only on the exact netns/interface and authorized flow.
# Include ICMP/ICMPv6 so router-generated PTB messages are not missed.
tcpdump -ni eth0 -p -s 128 -c 100 \
  '(host 203.0.113.80 and tcp port 443) or icmp or icmp6'

# Writing PCAP requires an authorized directory, ACLs/quota/retention.
tcpdump -ni eth0 -p -s 160 -c 200 \
  -w /secure/incident/container-flow.pcap \
  '(host 203.0.113.80 and tcp port 443) or icmp or icmp6'
```

`/secure/incident` is illustrative. `-p` avoids promiscuous mode without removing all privilege requirements. `icmp6` is standard libpcap syntax; verify tool version if needed. Never filter ICMP/PTB by the remote server IP alone, because intermediate routers emit ICMP from their own IPs. `-s 160` can still capture sensitive data in small packets; restrict sharing.

### 15.4. Check for Capture Artifacts

- `tcpdump -i any` on a forwarding host sees the same packet on ingress and egress → duplicate frames that Wireshark may mislabel as retransmissions.
- TSO/GSO and GRO/LRO make host capture packet sizes differ from the wire.
- Capture buffer drops create `Previous segment not captured`, which is not automatically network loss.
- Mid-flow captures miss SYN/MSS/window scaling.
- Outer VXLAN/IPsec packets appear only as UDP/ESP, missing `tcp port 443`.
- Clock skew/NAT/policy routing prevents matching two files solely by Wireshark's internal `tcp.stream` index.

Never pinpoint a drop hop before confirming both captures cover the same flow, have no capture drops, and align in time.

### 15.5. Do Not Count Packets to Infer Throughput Under Offload

Container captures may show many small segments while host captures show coalesced packets, or vice versa. Compare **byte/sequence ranges, ACKs, retransmissions, and application outcomes** instead of raw frame counts. For encrypted tunnels, never decrypt payloads outside authorized scope.

## 16. Reading TLS/HTTP and TCP When Suspecting PMTUD

### 16.1. Illustrative Timeline

```text
09:10:00.000 C -> S SYN MSS=1460
09:10:00.025 S -> C SYN,ACK MSS=1460
09:10:00.026 C -> S ACK
09:10:00.030 C -> S TLS ClientHello (small)
09:10:00.055 S -> C TLS ServerHello (small)
09:10:00.060 S -> C data seq=5000 len=1460
09:10:01.060 S -> C retransmit seq=5000 len=1460
09:10:03.060 Client TLS handshake timeout
```

Those frames alone do not prove MTU. Confirm:

1. Were SYN/MSS seen from the **start of the flow** in the right direction?
2. Did the server send bytes `5000..6459`, and did the receiver ACK/SACK those bytes?
3. Which direction lost data/ACKs, and at which point? Did either capture drop packets?
4. Do **on-wire** packet sizes post-tunnel/segmentation exceed the real path MTU?
5. Was there an IPv4 ICMP frag-needed or IPv6 PTB, and did the sender receive it?
6. Did a proxy terminate TCP or reconnect with a separate sequence space?
7. Do client/proxy/server TLS logs report certificate/SNI/ALPN errors or strictly transport timeouts?

If peer ingress received all data and the client reports a certificate verification failure, “MTU dropped data” does not fit. If server egress emits large data, VPN ingress sees it, VPN egress drops it, and PTB is blocked, the PMTUD hypothesis is strengthened.

### 16.2. Similar Symptoms with Different Causes

| Observation | Hypothesis to check | Differentiating evidence |
|---|---|---|
| Small packets OK, large TCP payloads stall over tunnel | PMTU/MSS/ICMP | Sizes, DF/PTB, 2 PCAPs |
| RTT climbs under load, retransmissions across all sizes | Congestion/queueing/policer | RTT, qdisc drops/marks, ACK/SACK |
| Large HTTP upload returns **413** | Gateway body-size policy | HTTP status/proxy logs |
| TLS reports hostname mismatch | Cert/SNI/trust issue | TLS verification logs |
| HTTP 504 from gateway | Upstream transport/backend timeout | `Proxy→backend` leg and app logs |
| Only DNS fails to resolve | Resolver/search/cache/DoH | DNS query/reply and app resolver |
| Idle reused TCP fails, fresh TCP succeeds | Conntrack/NAT expiry/FIN race | Session logs, idle timing, FIN/RST |
| IPv4 TCP OK, large IPv6 stalls | IPv6 PMTU/PTB/routing | IPv6 packet sizes, PTB, path |
| No HTTP status visible in TLS PCAP | Encrypted payload | Proxy/app logs; never guess |

### 16.3. You Do Not Need TLS Private Keys to Read TCP

Even when TLS application data is encrypted, TCP flags/seq/ACK/packet sizes/timing remain readable. Still, **not seeing an HTTP response in an encrypted PCAP does not prove the server never sent HTTP**. Never turn on TLS key logging or extract private keys in production to diagnose MTU.

## 17. Firewalls, Conntrack, and Return Paths Can Mimic MTU

### 17.1. Inspect State, Never Flush Rules

```bash
# Read-only on Linux host when authorized.
sudo iptables -V
sudo iptables -S
sudo iptables -t nat -S
sudo nft -a list ruleset

# Tool may not be installed.
sudo conntrack -S
sudo conntrack -L -p tcp
```

Reading `iptables` alone is insufficient because nft/legacy backends, Docker network drivers, rootless stacks, and CNI eBPF handle paths differently. Host `INPUT` rules usually miss forwarded container traffic.

### 17.2. Why Inspect the Return Path?

A SYN/data packet may leave container/host cleanly while ACK/SYN-ACK is dropped by a stateful firewall lacking valid conntrack state or return NAT mappings. Retransmissions alone cannot prove MTU. Check original/reply tuples, NAT state, remote peer routes, and return-direction packet captures.

### 17.3. Actions to Avoid

```text
conntrack -F
iptables -F
nft flush ruleset
systemctl restart docker
docker network rm ...
ip link set dev eth0 mtu ...
```

These are **high-risk example commands never to run without change approval**. Flushing state, restarting Docker, or changing MTU can break multiple workloads, destroy evidence, and trigger new incidents. Modify only the confirmed layer with an owner, impact analysis, and rollback.

## 18. Environments Requiring Different Runbooks

### 18.1. Linux Rootful Bridge

You can correlate Docker metadata, container netns, host veth/bridge/NAT, authorized `nsenter -n`, and two-point captures. Still confirm Docker Engine version/driver and real routes.

### 18.2. Rootless Docker

User-mode networking such as `slirp4netns`/`pasta` (config-dependent) has different MTU, forwarding, and capability semantics from rootful Linux bridge. Do not expect rootful Docker bridge/iptables paths. Host captures see translated user-mode flows rather than inner packets; choose context-appropriate observability.

### 18.3. Docker Desktop Linux VM

Engine normally runs inside a Linux VM on Windows/macOS; host CLI controls the daemon, yet Linux netns do not reside in the host OS namespace. Never run `nsenter -t PID` on a Windows host. Use approved engine/VM observability or a debug container in the right context.

### 18.4. Swarm Overlay, Kubernetes, and CNI

Overlay adds VXLAN overhead, whereas Kubernetes CNIs may use eBPF, direct routing, or different tunnels. Kubernetes `NetworkPolicy` can block traffic ahead of Docker-related netfilter hooks. Principles of **MTU/MSS/ACK/PTB/capabilities/least privilege** still hold, yet verify the actual driver/owner and measurement points.

## 19. Twelve-Step Runbook for Suspected Container MTU Issues

### Step 1 — Pin Down Symptoms

Record service, request ID, timestamp/timezone, remote hostname/IP:port, failing payload size, load/time window, failure rate, and blast radius. Never substitute “network flaky” for evidence.

### Step 2 — Identify the Real Endpoint

DNS A/AAAA, proxy, app socket, IPv4/IPv6, and network protocol (TCP vs. QUIC/UDP). A URL hostname is not always the TCP peer IP if the app uses a forward proxy.

### Step 3 — Identify Docker Context/Driver/Mode

`docker context show`, `docker inspect --format`, `docker network inspect`. Separate rootful/rootless, native Linux/Desktop VM, bridge/host/overlay/macvlan, and confirm container running state.

### Step 4 — Trace Container→Destination Path

Container `eth0` → veth/bridge/NAT or user-mode path → host VPN/physical NIC → tunnel/underlay → remote endpoint, plus return path. Identify owners per layer.

### Step 5 — Measure MTU on Every Relevant Interface

`ip -d link show` in the exact namespace/host, Docker network driver options, VPN/tunnel MTU, and underlay. Link MTU=1500 does not guarantee Path MTU=1500.

### Step 6 — Read SYN/MSS

Capture from handshake if possible, inspect bidirectional MSS, IPv4/IPv6, NAT tuples, and TCP sequences. Never guess SYN options from mid-flow captures.

### Step 7 — Identify the Stalling Packet Size

Find exact retransmitting data ranges, IP total lengths, and TCP lengths while filtering out TSO/GRO false giants. Compare small vs. large requests to the same endpoint, path, and load.

### Step 8 — Check ICMP/PTB

IPv4 ICMP Fragmentation Needed, IPv6 Packet Too Big, quoted packets, and where feedback is generated/received. `ping`/`tracepath` remain secondary probes constrained by ICMP policy and routing.

### Step 9 — Capture at Both Ends

At container egress and peer ingress—or pre/post-tunnel—preserving NAT mappings and clock sync. Check capture drops and filter accuracy before claiming “absent means dropped.”

### Step 10 — Rule Out Competing Causes

Load RTT/queueing, ACK/SACK/conntrack, TLS verification, proxy 413/504, HTTP/2 flow control, app logs, and endpoint CPU. A TCP retransmission alone does not name the cause.

### Step 11 — Write a Falsification Test

Hypothesis “effective VPN MTU is 1380 and PTB fails to return to sender” predicts large data packets leave A yet fail to arrive at B, while PTB is emitted at the bottleneck without reaching A. If B actually receives and ACKs the original data, revise the data-loss hypothesis.

### Step 12 — Change Only via Owner, Then Verify End-to-End

Adjust MTU/MSS/PMTUD rules only after isolating the layer with approval, rollback, and before/after baselines. Verify TLS handshakes, large HTTP/gRPC requests, error rate, RTT, and non-regression across other services.

## 20. Runbook When Tools Are Missing or Capture Is Disallowed

### Step 1 — Classify the Error Before Requesting Privileges

```text
tcpdump: not found
tcpdump: socket: Operation not permitted
tcpdump: eth0: No such device
tcpdump: /capture/out.pcap: Permission denied
docker exec: "sh": executable file not found
```

“Missing binary,” “socket operation denied,” “wrong interface,” and “file write denied” are four distinct problems.

### Step 2 — Read Effective Context

Docker mode/context, container process state/PID, `CapEff`/`CapBnd`, `CapAdd`/`CapDrop`, userns/rootless, runtime seccomp/LSM, and read-only rootfs. Never assume `uid=0` holds all capabilities.

### Step 3 — Pick the Least-Privilege Method

App logs/metrics first, authorized host-side `nsenter` if appropriate, then an approved debug container with minimal `CAP_NET_RAW` only when genuinely required. Never enable `--privileged`, `seccomp=unconfined`, or `NET_ADMIN` out of habit.

### Step 4 — Verify Capture Matches the Real Flow

Network namespace, interface, NAT IP/port, DNS/IPv6 answer, start time, BPF, inner/outer TCP/UDP, capture drops, and offload. An empty PCAP alone does not prove packets weren't sent.

### Step 5 — Minimize Data Collection

Capture only 5-tuples/flags/MTU/ICMP over a short window. Store PCAPs under proper ACL/retention without recording TLS keys or customer bodies unnecessarily. Never send raw PCAPs to external vendors/AI tools against policy.

### Step 6 — Report What Could Not Be Observed

For example: “Distroless container lacks iproute2; only Docker metadata and client app logs are available. No PCAP collected because security policy disallows `CAP_NET_RAW`.” This is honest reporting, **not a reason to claim Docker networking is broken**.

## 21. Eight Realistic Diagnostic Scenarios

### Scenario A — VXLAN Inner 1500 Over Underlay 1500

**Symptom:** Docker overlay across two nodes; small requests OK, large uploads time out. Container `eth0 MTU=1500`, underlay 1500, VXLAN over outer IPv4.

**Hypothesis:** ~50 B of encapsulation overhead makes 1500-byte inner packets exceed the 1500-byte outer IP MTU unless packetization/PMTUD handles it properly.

**Test:** Capture inner and outer sizes, DF/PTB, SYN MSS, ACK/SACK, capture quality, and actual tunnel options. Never force 1450 across every network when VPNs, outer IPv6, or extra encapsulation apply.

**Action:** Owner evaluates inner MTU/MSS and underlay, updating network driver config through change control once proven.

### Scenario B — IPv4 PTB Blocked by Firewall

**Symptom:** TCP handshake over VPN succeeds, large TLS data retransmits. Router ahead of low-MTU hop emits ICMP Fragmentation Needed, yet sender capture never sees it.

**Hypothesis:** PMTUD black hole caused by blocked feedback or wrong return route.

**Test:** Capture where PTB is generated and where sender expects it; check type=3 code=4, quoted packet, flow/timestamp, outer MTU, and ACKs. If deny logs match PTB, the owner has grounds to permit that specific type/path rather than opening all ICMP indiscriminately.

### Scenario C — IPv6 Packet Too Big Treated as Bad Traffic

**Symptom:** IPv4 HTTPS works; IPv6 TCP handshake OK, large responses fail; firewall logs drops on ICMPv6 type 2.

**Analysis:** IPv6 routers do not fragment when forwarding; PTB is mandatory for the source to shrink packet sizes.

**Test:** IPv6 data sizes, PTB, route/source, TCP MSS/ACK, and two-point captures. Do not assume health just because IPv4 ping works. Security owner governs policy changes.

### Scenario D — `tcpdump` Reads Packets Yet Cannot Write File

**Symptom:** `tcpdump -ni eth0 -p -c 20` prints packets, yet adding `-w /captures/out.pcap` reports Permission denied.

**Explanation:** Packet socket works; failure stems from read-only filesystem, bind-mount ACL, directory ownership, or quota. Check path per policy; never add `NET_ADMIN` or `--privileged` without evidence of missing network permissions.

### Scenario E — Distroless Has No Shell

**Symptom:** `docker exec orders-worker sh` returns executable not found, and `ping`/`curl`/`tcpdump` are absent too.

**Explanation:** Minimal image intentionally omits utilities. Use app logs/Docker metadata, host namespace diagnostics, or a trusted debug container; never install packages into the production target.

### Scenario F — `CAP_NET_RAW` Granted Yet Capture Still Denied

**Symptom:** Debug container has `CAP_NET_RAW` per deployment, yet `tcpdump` reports Operation not permitted.

**Hypothesis:** Effective capability/bounding set, userns/rootless, seccomp/LSM, interface permissions, or capture mode mismatch.

**Test:** Inspect `CapEff`/`CapBnd`, runtime security config, exact netns/interface, and try non-promiscuous mode when allowed. Never escalate to `SYS_ADMIN` or `--privileged`.

### Scenario G — Container Sees TCP, Host Uplink Sees UDP

**Symptom:** `tcpdump` inside container sees TCP/443, while host physical NIC filtered on `tcp port 443` shows nothing because overlay uses UDP encapsulation.

**Explanation:** The uplink sees the outer UDP tunnel; filtering outer packets for TCP returns empty. Check driver/outer UDP tuple, decode inner packets at the right layer, and align timestamps. Never report this as TCP packet loss.

### Scenario H — Post-Idle Retransmissions Caused by Stateful NAT

**Symptom:** Reused HTTPS connection times out after 90 seconds idle, while fresh connections succeed; packets involved are not unusually large.

**Priority hypothesis:** NAT/conntrack idle expiry, stale keepalive, or return path/state asymmetry, not PMTUD.

**Test:** Track FIN/RST, tuple/state logs, fresh-vs-idle comparisons, MSS/packet sizes, and receiver ACKs. Never alter MTU simply because retransmissions appear.

## 22. Quick Decision Table

| Evidence | Check first | Do NOT jump to concluding |
|---|---|---|
| Container MTU 1500 | Host bridge/tunnel/underlay path | Path MTU is always 1500 |
| VXLAN IPv4 50 B overhead | Effective inner MTU and PMTUD | Every overlay must use MTU 1450 |
| DF ping 1472 fails | ICMP policy, PMTU, and routing | TCP/443 definitely fails due to MTU |
| IPv6 PTB blocked | IPv6 PMTUD and routing | All ICMPv6 can stay blocked |
| Outbound giant segments in host PCAP | TSO/GSO, on-wire capture | Wire MTU was definitely exceeded |
| `tcpdump not found` | Image lacks binary | Network is unreachable |
| `tcpdump Operation not permitted` | Capabilities/userns/LSM/seccomp | Need `--privileged` |
| `tcpdump -w Permission denied` | Volume/rootfs/quota/ACL | Need `NET_ADMIN` |
| `docker exec sh` fails | Distroless/scratch image | Container is dead |
| Rootless mode | User-mode networking/capture points | Host Docker bridge always exists |
| Physical NIC misses TCP/443 | Outer tunnel filter/encapsulation | Packets were dropped |
| `-i any` duplicates TCP seq | Multi-interface observation | Sender genuinely retransmitted |
| HTTP response **413** | Proxy/body-size policy | MTU caused the failure |
| TLS hostname mismatch | Certificate/SNI/endpoint | Tunnel dropped packets |
| Idle reused TCP fails, fresh OK | NAT/conntrack/FIN/reply path | MTU must be changed |

## 23. Incident Report Template

Names and numbers below are for practice only—**not real measured outputs**:

```text
Incident ID         : DOCKER-MTU-DEBUG-DEMO-009
Service             : orders-worker -> api.example.com HTTPS/443
Time window         : 2026-12-08 09:10-09:30 ICT (+07:00)
Docker context      : Linux Docker rootful bridge (verified)
Container           : orders-worker; running PID/namespace confirmed
Network mode        : bridge; network app-net
Container IP/MTU    : 172.18.0.2/16, eth0 MTU 1500
Host bridge/veth    : Peer/route matched, MTU 1500
VPN interface       : tun0 MTU 1380
Physical uplink     : MTU 1500
Original TCP tuple  : 172.18.0.2:51500 -> 203.0.113.80:443
SNAT tuple          : 198.51.100.25:62000 -> 203.0.113.80:443
Small response      : Succeeded over same path
Large response      : Timed out, same endpoint verified
TCP SYN MSS         : 1460 in container PCAP (illustrative)
Packet evidence     : Long TCP seq ranges retransmitted
ICMP/PTB evidence   : Not yet captured on sender/underlay
Debug tools         : Image lacks sh/tcpdump, app logs available
Capture permission  : Host nsenter/NET_RAW approved by owner
Capture quality     : Time synced; exact netns, capture drops=0
Observed            : Size-dependent failure, VPN MTU smaller than inner
Inferred            : PMTUD/MSS mismatch suspected; unconfirmed
Unknown             : Which leg drops large packets, whether PTB returns
Next discriminator  : Capture before/after VPN and ICMP PTB on same flow
Not performed       : No MTU/MSS/firewall edits, no Docker restart
Post-fix check      : Large TLS/HTTP requests OK, ACK/RTT/retrans healthy
Data handling       : Short metadata PCAP, ACL and retention per policy
```

### 23.1. Three Statement Confidence Levels

- **Observed:** “Container `eth0` MTU is 1500, host `tun0` MTU is 1380; large requests time out with TCP retransmissions.”
- **Inferred:** “The tunnel has a lower effective MTU; PMTUD/MSS mismatch is a hypothesis to test.”
- **Confirmed:** “Original data packets left A yet failed to reach B across two valid captures; PTB was blocked on an identified leg, and an approved change restored the flow.” Use this level only when direct evidence supports it.

### 23.2. Handoff Checklist

```text
[ ] Symptoms by request/time/size, client/server IPs, and protocol
[ ] Docker context/engine, driver/network mode, and rootless/Desktop
[ ] Actual container/veth/bridge/tunnel/underlay MTUs and routes
[ ] IPv4/IPv6, SYN MSS, DF/PTB, data seq/len, and ACK/SACK
[ ] Capture points, timestamps, NAT tuples, offload, capture drops
[ ] Missing tool vs. permission denied; stdout vs. -w file permission
[ ] CapEff/CapBnd, userns/rootless, seccomp/LSM if relevant
[ ] Least-privilege debug method approved by owner
[ ] Application/TLS/HTTP/proxy logs and control tests
[ ] Confidence level, falsification test, owner, approval, and rollback
[ ] PCAP/metadata sharing, retention, and deletion policy
```

## 24. Very Common Mistakes

- **“Container MTU=1500 means path MTU=1500.”** Tunnels/underlays can be smaller.
- **“VXLAN always means MTU 1450.”** Outer IPv6, VPNs, extensions, and underlays change overhead.
- **“MSS is always MTU−40.”** IPv6, TCP options, and encapsulation alter the math.
- **“IPv6 uses DF like IPv4.”** IPv6 routers never fragment; ICMPv6 PTB plays a distinct role.
- **“DF ping 1472 failing means TCP definitely drops on MTU.”** ICMP policy/routing differs from TCP.
- **“`tracepath` saying `pmtu 1500` means every flow gets 1500.”** Probe paths and transports can differ.
- **“Block all ICMP for security.”** That can break PMTUD.
- **“TCP retransmissions prove MTU.”** Congestion, reordering, ACK loss, and idle NAT also cause retransmissions.
- **“TLS failure means bad cert or always MTU.”** Inspect handshake logs and packet paths.
- **“HTTP 413 means large packets couldn't traverse the network.”** An HTTP body-size policy responded.
- **“Host sent a 64 KiB TCP segment on the wire.”** TSO/GSO creates capture artifacts.
- **“Host NIC sees only UDP, so container TCP dropped.”** Overlay/VPN encapsulation changes the outer protocol.
- **“Container lacks ping, so DNS is broken.”** Tooling and connectivity are separate issues.
- **“Image has no shell, so the container crashed.”** Distroless images omit shells intentionally.
- **“Installing `tcpdump`/`curl` into production containers is harmless.”** Mutates the scene and widens attack surface.
- **“UID 0 inside container has all capabilities.”** Userns/capabilities/LSM/seccomp restrict privileges.
- **“`CAP_NET_RAW` guarantees every capture works.”** Depends on interface, runtime, mode, and file permissions.
- **“Missing `NET_ADMIN`? Just use `--privileged`.”** Excessively broad and high-risk.
- **“Permission denied on `-w` means packet socket failed.”** It may just be filesystem permissions.
- **“TCP absent in `-i any` means never sent.”** Wrong filter/netns/NAT/capture drops remain possible.
- **“Host `eth0` is container `eth0`.”** Different network namespaces.
- **“Docker Desktop exposes Linux netns on Windows host.”** Engine normally lives inside a Linux VM.
- **“Rootless networking matches rootful Docker bridge.”** It uses a different user-mode stack and privilege model.
- **“Debug container `--network container` shares target filesystem.”** It shares only the network namespace.
- **“Any debug image from the Internet is safe.”** Requires trust/digest/approval.
- **“`docker port` proves app is LISTENing.”** Published mappings do not create listeners.
- **“Empty iptables `INPUT` means container faces no firewall.”** `FORWARD`/NAT/nft/CNI still apply.
- **“Restart Docker/flush conntrack to test.”** Disrupts multiple workloads.
- **“Raw PCAP headers aren't sensitive.”** IPs, topology, DNS, and metadata still require protection.
- **“Small ping works, so large HTTP requests will work.”** Verify real business TCP/TLS/HTTP.
- **“Change host-wide MTU first to see if it helps.”** Masks root cause and risks outages.

## 25. Self-Assessment Exercises

### Exercise 1 — IPv4 MSS

IPv4 IP MTU is 1500 with minimum 20+20 B IPv4/TCP headers. Approximate ideal MSS?

**Answer:** **1460 bytes**; actual MSS can be lower due to options/tunnels/PMTU.

### Exercise 2 — IPv6 MSS

IPv6 base header 40 B and TCP base header 20 B on a 1500-MTU path. Approximate MSS?

**Answer:** **1440 bytes** under simple assumptions; extension headers/options can change it.

### Exercise 3 — VXLAN Outer IPv4

Outer IPv4 20 B, UDP 8 B, VXLAN 8 B, inner Ethernet 14 B. Underlay MTU 1500. Approximate inner MTU?

**Answer:** `1500 - 50 =` **1450 bytes** in this example; do not generalize everywhere.

### Exercise 4 — VXLAN Outer IPv6

Replace outer IPv4 20 B with IPv6 40 B, ~70 B overhead. Approximate inner MTU?

**Answer:** **1430 bytes** holding other assumptions constant.

### Exercise 5 — IPv4 DF Ping Payload

IPv4 IP MTU=1500, IPv4 header=20, ICMP Echo header=8. Echo payload for a full-size packet?

**Answer:** **1472 bytes**, though failing ping alone does not prove TCP PMTU failure.

### Exercise 6 — PMTUD Black Hole

TCP handshake works, large data retransmits, gateway sends frag-needed yet sender never gets it. Hypothesis?

**Answer:** PMTUD feedback may be blocked or misrouted; inspect two-sided/return ICMP captures, sizes, and ACK correlation.

### Exercise 7 — ICMPv6 PTB

Large IPv6 payloads hang while a firewall blocks ICMPv6 type 2. Should you keep blocking all ICMPv6?

**Answer:** No; PTB is vital for IPv6 PMTUD. Inspect types/flows and owner policy.

### Exercise 8 — TSO/GSO

Host outbound PCAP shows >1500 B segments, and remote peer ACKs normally. Did Ethernet definitely transmit frames over MTU?

**Answer:** No. TSO/GSO can produce giant pre-segmentation packets in host captures.

### Exercise 9 — Missing Tool

`docker exec orders-worker tcpdump` reports executable not found. Does this prove Docker blocks the network?

**Answer:** No. The image may lack the tool. Use logs, host-side tools, or an approved debug image.

### Exercise 10 — CAP_NET_RAW

Which capability normally governs opening Linux packet sockets, and is `NET_ADMIN` always needed?

**Answer:** **`CAP_NET_RAW`**. `NET_ADMIN` applies to certain network/interface/capture operations, not every capture by default.

### Exercise 11 — UID=0 Yet Denied

Container process runs as UID=0, yet `tcpdump` gets Operation not permitted. Contradictory?

**Answer:** No; `CapEff`/`CapBnd`, userns/rootless, LSM/seccomp, and interface policies can restrict it.

### Exercise 12 — `-w` Failed

`tcpdump` prints to stdout fine, yet `-w /captures/a.pcap` gets Permission denied. What do you check?

**Answer:** Volume/read-only FS/path ACL/quota; do not rush to grant `NET_ADMIN`.

### Exercise 13 — Distroless

`docker exec orders-worker sh` fails because `sh` does not exist. How should you investigate?

**Answer:** Docker metadata/logs, approved host `nsenter -n`, or a trusted debug container; never install a shell into production.

### Exercise 14 — Shared-netns Debugging

What does `--network container:orders-worker` share, and what does it NOT automatically share?

**Answer:** It shares the **network namespace**, not filesystem, PID namespace, or environment; separate capture privileges still apply.

### Exercise 15 — Outer UDP

Container sees TCP/443, host physical NIC sees no TCP under a TCP BPF filter, while overlay uses UDP. Did TCP definitely drop?

**Answer:** No. The outer tunnel may use UDP; capture at the right layer and filter by outer tuple.

### Exercise 16 — Stale Socket

Reused TCP times out after 90 seconds idle, fresh connections succeed, and packet sizes are small. What do you suspect?

**Answer:** NAT/conntrack idle expiry, stale keepalive, or reply path first; never blame MTU solely from retransmissions.

### Exercise 17 — Rootless

Rootless Docker Engine host capture shows no expected Docker veth. Is that evidence of packet loss?

**Answer:** No. User-mode networking and namespaces/capture points differ from rootful; verify context/driver.

### Exercise 18 — Cluster-Wide MTU Change?

DF ping 1472 fails, ping 1200 works, large HTTPS requests time out. Is that enough to change MTU cluster-wide?

**Answer:** Not yet. Verify exact path/flow, TCP MSS/data sizes, PTB, two-point captures and logs, approval/rollback; ICMP filtering can cause false positives.

---

**Conclusion:** When **troubleshooting MTU, packet-capture permissions, and containers missing diagnostic tools**, first determine **which Docker Engine and network namespace** the container actually runs in. For hanging large packets, correlate **inner/outer MTU, MSS, ICMP/PTB, TCP sequences/ACKs, and two capture points** before changing MTU. For `tcpdump` errors, separate **missing binary, `CAP_NET_RAW`/`NET_ADMIN`, seccomp/LSM/userns, wrong interface, and file-write permissions** before elevating privileges. For minimal images, use logs/host tools or an approved debug container without mutating the workload to add tools. Conclude only with matching flows, timestamps, capture quality checks, and falsification tests; **never alter network configs or security permissions by guesswork**.
