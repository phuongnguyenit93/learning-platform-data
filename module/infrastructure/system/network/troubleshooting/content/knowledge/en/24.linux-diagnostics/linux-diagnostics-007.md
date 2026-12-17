# Inspecting Network Namespaces and Using the Right Process Context

## 1. Why Does the Host Report Healthy Networking While a Linux App Times Out?

An API service runs inside a container on a Linux host. An administrator logs into the node and runs:

~~~bash
ip -br addr
ip route get 203.0.113.30
ss -lntp
curl --connect-timeout 3 https://api.example.test/health
~~~

Everything looks fine: the node has a default route, the host reaches HTTPS cleanly, and a service on the node is listening on port 8080. Yet the live API process inside the container reports `Network is unreachable` on outbound calls, while users get `Connection refused` when hitting `127.0.0.1:8080` from the host.

This is not necessarily a contradiction. **Commands executed on the host inspect the network namespace of the shell running them**, not automatically the API's namespace. A container can own its own `eth0`, loopback, routing tables, firewall, and socket table. A listener on `127.0.0.1:8080` inside the container is not the host's `127.0.0.1:8080`.

This lesson belongs to the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. Consistent with the module workflow, we start from symptoms and blast radius, inspect IP, routing, DNS, TCP, TLS, and HTTP in **the exact process context**, and correlate packets and logs to identify fault boundaries rather than editing configurations by guesswork.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain which networking components Linux **network namespaces (netns)** isolate and which components **do not** belong to netns.
2. Identify a process's netns via `/proc/PID/ns/net`, distinguishing **host PID, container PID, thread ID, and namespace inode**.
3. Distinguish named namespaces managed by `ip netns` from anonymous namespaces created by container runtimes/CNIs.
4. Use `nsenter --target PID --net` and `ip netns exec NAME` appropriately, understanding why **mount namespace, DNS files, PID namespace, and environment** do not switch automatically with `--net`.
5. Inspect interfaces, routes/policy routes, sockets/listeners, DNS resolvers, ICMP/TCP/TLS/HTTP, netfilter, and packet captures **in the exact netns**.
6. Correlate pods/containers with host veths, bridges, CNI, tunnels, NAT, service meshes, proxies, VRFs, and `hostNetwork` without conflating isolation layers.
7. Write falsifiable hypotheses, choose control tests, and produce investigation reports stating evidence, limitations, and safe change plans.

> **Safety scope:** `api.example.test` and addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation examples. `10.40.0.0/16` IPs merely simulate internal networks. Inspect namespaces, processes, and packet captures only on authorized hosts/clusters; do not modify routes, DNS, iptables/nftables, CNI, firewalls, container privileges, or PID/netns mappings without approval.

## 2. What Is a Network Namespace, and How Much Does It Isolate?

A Linux network namespace is a kernel context containing a set of **logical networking resources**. Each namespace can have its own:

- Visible network devices/links: `lo`, `eth0`, `veth`, bridges, tunnels, or physical interfaces moved into it.
- IPv4/IPv6 addresses, routing tables, policy-routing rules, and related network configuration.
- Per-namespace socket/address/port bindings: two namespaces can independently bind `127.0.0.1:8080`.
- Netfilter rules, connection tracking, and namespaced network stack settings depending on kernel/features.
- Neighbor/ARP/IPv6 ND state, interface statistics, and certain namespaced `/proc/sys/net` settings.

**A network namespace is not a VM**: namespaces share the same Linux kernel and underlying hardware/resources and can connect via veth/bridge/tunnel links. Nor does a netns **isolate files, hostnames, PIDs, cgroups, environment variables, or process user identities**.

### 2.1. Visualizing Multiple Contexts on One Host

~~~mermaid
flowchart LR
    subgraph H["Host network namespace"]
      HLO["lo: 127.0.0.1"]
      HV["veth-host"]
      BR["bridge/CNI/NAT"]
      NIC["physical NIC"]
      HV --> BR --> NIC
    end
    subgraph P["Pod/Container network namespace"]
      PLO["lo: 127.0.0.1"]
      PE["eth0: 10.40.2.21"]
      PLO --- PE
    end
    PE <-->|"veth pair"| HV
    NIC --> WAN["WAN / backend"]
~~~

If `curl http://127.0.0.1:8080` fails **on the node** while the same `curl` inside the **pod** returns 200, that can be completely expected: the two commands hit **two different loopback namespaces**.

### 2.2. Which Component Belongs to Which Namespace?

| Component | Scoped to Network Namespace? | Context to Check |
| --- | --- | --- |
| `ip addr`, `ip link`, `ip route` | **Yes** | Netns of the process running `ip` |
| Local TCP/UDP sockets, port bindings | **Yes**, per socket netns | Which namespace holds the socket |
| `127.0.0.1` and `::1` | **Yes** | Loopback of the current netns |
| `ip rule` and route selection | **Yes**, plus marks/VRFs | Netns, source, mark, table, VRF |
| `nft`/`iptables`/conntrack | Typically per-netns | Policy in this netns and intermediate netns |
| `/etc/resolv.conf`, `/etc/hosts` | **Not just netns** | Mount namespace/root filesystem and runtime config |
| `/etc/nsswitch.conf`, NSS libraries | **Not just netns** | User-space/mount/runtime of the process |
| Process PID | Separate PID namespace | Host PID differs from container-internal PID |
| Application DNS cache | Per application/process | Runtime, proxy, DoH/DoT, caching |
| HTTP/TLS proxy configuration | App/environment/config | Never infer from node IP |
| Container CPU/memory limits | Cgroup namespace/cgroups | Can affect latency without altering routes |

Key takeaway: **entering the right netns is crucial, yet insufficient on its own to reproduce full application context**.

### 2.3. Netns vs. VRF

**VRF (Virtual Routing and Forwarding)** on Linux is typically implemented using a VRF device and routing tables/policies **within one network namespace**; it **does not** create another netns. A process in the host netns bound to a specific VRF/interface can take a different route than a plain `ip route get`.

In routing incidents, distinguish:

- Wrong **network namespace**;
- Right netns, wrong **source address/route table/VRF/fwmark/UID rule**;
- Right route, yet the app uses a proxy or a socket bound to another device.

## 3. Processes, Threads, Sockets, and Network Namespaces

### 3.1. Which Netns Does a Command Run In?

Every Linux process references a network namespace. When you run `ip route` from a shell, it queries **the namespace of that shell/command**, not automatically that of the failing service.

~~~bash
# Run on an authorized host under investigation
readlink /proc/self/ns/net
readlink /proc/1/ns/net
~~~

Hypothetical example output:

~~~text
net:[4026531840]
net:[4026531840]
~~~

The `net:[...]` notation denotes the namespace object/inode exposed by the kernel via procfs. **This value is an identifier for comparing namespaces on the same system at that moment**, not an IP, Linux interface index, TCP socket ID, or persistent cross-reboot ID.

**Watch out for `/proc/1`:** if your shell sits inside a container with its own PID namespace, PID 1 is **the container's init process**, not host PID 1. Never use `/proc/1/ns/net` to represent "host netns" unless you know where your shell is running.

### 3.2. Host PID Differs from Container PID

For instance, a process may be PID **1** inside its container while the host runtime shows PID **24680**. Running:

~~~bash
# Assuming 24680 is verified on the host
PID=24680
readlink /proc/"$PID"/ns/net
~~~

looks up the **host-visible PID** in `/proc` where you run the command. If you mistake the container's PID 1 for host PID 1 and run `nsenter -t 1 -n`, you inspect the wrong namespace while still seeing plausible output.

Confirm PIDs via authorized sources such as runtime metadata or `ps -eo pid,comm` and process lifecycle. Avoid `pgrep -af` in production if CLI arguments could contain tokens or secrets. **PIDs are reused**; in long investigations, re-verify PID + process start time/container identity and namespace inode before every comparison.

### 3.3. Matching Network Namespaces by Inode

~~~bash
# Example with two verified PIDs
readlink /proc/24680/ns/net
readlink /proc/24681/ns/net
readlink /proc/self/ns/net
~~~

Example:

~~~text
/proc/24680/ns/net -> net:[4026532701]
/proc/24681/ns/net -> net:[4026532701]
/proc/self/ns/net  -> net:[4026531840]
~~~

Processes 24680 and 24681 share `net:[4026532701]` during measurement, different from the shell's `net:[4026531840]`. This strongly proves that running commands directly in the host shell **does not inspect those processes' sockets or routes**.

Do not conclude two PIDs belong to the same **application instance** purely from matching namespace inodes: multiple containers in one Pod share a netns, and a `hostNetwork` Pod shares the host netns.

### 3.4. Namespaces Can Even Differ by Thread

In specialized programs, individual threads can call `setns()`/`unshare()` to switch namespaces given appropriate kernel capabilities. When suspected, compare:

~~~bash
# PID/TID are illustrative; substitute live TIDs
readlink /proc/24680/task/24680/ns/net
readlink /proc/24680/task/24689/ns/net
~~~

**Most services never require thread-level inspection**, yet keep in mind that a process leader might not reflect every thread's networking context. Furthermore, **a socket created in one netns** remains bound to the namespace where it was created even if the thread later switches netns or passes the file descriptor to another process. Thus `/proc/PID/ns/net` is a starting point, not absolute proof for every open socket.

### 3.5. A Netns Can Outlive Its Original Process

A network namespace persists as long as any reference remains—from a process, open socket, bind mount, or other handle. Not seeing an expected PID **does not prove the namespace vanished**; conversely, a process exit/restart can create a new namespace for the same container/pod name with a new inode. Record timestamps, inodes, and container/pod instances whenever comparing captures across restarts.

## 4. Named Network Namespaces vs. Anonymous Network Namespaces

### 4.1. `ip netns list` Lists Only Managed Named Namespaces

~~~bash
# Read named namespaces managed by iproute2
ip netns list

# If util-linux lsns is available:
lsns -t net
~~~

A host can run dozens of containers while `ip netns list` **shows nothing**. Container runtimes and CNIs commonly hold namespaces via process references or bind mounts in runtime-specific directories rather than registering named netns files where `ip netns` expects them.

**Common mistake:** "`ip netns list` is empty so all processes use the host netns." More accurately: **no named namespaces were found in that registry**—check `/proc/PID/ns/net` on the target process.

### 4.2. `lsns` Helps Discovery Without Guaranteeing Complete Visibility

~~~bash
# Inspect network namespaces visible to your process privileges
lsns -t net
~~~

`lsns` infers namespaces from `/proc` processes and references it can inspect. Output may omit entries due to permissions, PID namespaces, container sandboxes, inaccessible processes, or non-process references. Never treat its output as an exhaustive inventory of every kernel namespace in all contexts.

### 4.3. `ip netns identify` and `ip netns pids` Are for Named Namespaces

~~~bash
# Example only when named namespace 'blue' exists
ip netns identify 24680
ip netns pids blue
~~~

`ip netns identify PID` returns a name only when a matching named namespace is recognized by iproute2. `ip netns pids blue` lists processes matching `blue` per iproute2 tracking. Seeing no name does not contradict an inode differing from the host; an anonymous netns simply lacks an alias in `ip netns list`.

### 4.4. Do Not Confuse Inodes with NSIDs

`ip netns list-id` (when used) displays **network namespace IDs (NSIDs)** assigned by the kernel relative to the **observing namespace**. Those NSIDs are neither global IDs, `net:[...]` inodes, nor pcapng interface IDs. Always document the source and method used to collect any ID.

## 5. Choosing the Right Way to Run Commands in a Network Namespace

### 5.1. Using `nsenter -t PID -n` to Enter a Process's Netns

On an authorized host, once `PID` is verified:

~~~bash
PID=24680

# Inspect addresses inside this PID's network namespace
sudo nsenter --target "$PID" --net -- ip -br addr

# Inspect routes and policy rules inside the PID's netns
sudo nsenter --target "$PID" --net -- ip route show
sudo nsenter --target "$PID" --net -- ip -6 route show
sudo nsenter --target "$PID" --net -- ip rule show
sudo nsenter --target "$PID" --net -- ip -6 rule show

# Inspect socket listeners and TCP connections inside the netns
sudo nsenter --target "$PID" --net -- ss -lntup
sudo nsenter --target "$PID" --net -- ss -ntoi state established
~~~

**`nsenter --net` switches the new command's network namespace** while **leaving mount namespace, PID namespace, user namespace, root filesystem, working directory, environment, cgroup, and proxy settings unchanged**. This mismatch explains many false DNS tests analyzed in Section 10.

Entering a netns requires sufficient capabilities and must not be blocked by LSM/runtime policies. Having `sudo` on the host does not guarantee every container sandbox allows `setns`; if denied, use approved runtime/debug tools rather than escalating privileges without authorization.

### 5.2. Using `ip netns exec NAME` with Named Namespaces

~~~bash
# Applies only when 'blue' actually appears in ip netns list
sudo ip netns exec blue ip -br addr
sudo ip netns exec blue ip route get 203.0.113.30
sudo ip netns exec blue ss -lnt
~~~

`ip netns exec blue COMMAND` enters the named netns and also sets up **temporary mount namespace/bind mounts for config files under `/etc/netns/blue/...`** per iproute2 convention so legacy apps read per-netns settings. Consequently, it can see a different `/etc/resolv.conf` than `nsenter -t PID -n`. **Do not equate either command with "100% reproducing the container."**

### 5.3. `ip -n NAME` Is Handy, Yet Works Only for Named Namespaces

~~~bash
ip -n blue -br addr
ip -n blue route show
ip -n blue rule show
~~~

`ip -n blue` executes `ip` subcommands in the named namespace `blue`; it does not work directly on unnamed container netns. Never create a new named namespace link just to investigate when you already have a valid process PID.

### 5.4. Entering Netns Does Not Run the App Inside the Container Rootfs

The following command often misleads operators:

~~~bash
# curl uses the PID's network namespace, yet many other contexts remain host-side
sudo nsenter -t "$PID" -n -- curl -v https://api.example.test/health
~~~

Here `curl` may still read **the host's `/etc/resolv.conf`, `/etc/hosts`, CA trust store, NSS libraries, proxy env vars, and config files**. The containerized app might use a different DNS server, TLS trust store, or app-level cache.

To reproduce the container's *user-space context*, prefer **executing inside the container via standard runtime exec**, if tools exist and you are authorized, or an approved debug container. When using `nsenter -n` strictly for network-path testing, **pin destination IPs, document resolver/rootfs differences**, and never blame DNS/TLS failures on the namespace when user-space contexts diverge.

### 5.5. Entering Mount/PID/User Namespaces Requires Understanding Scope and Risks

`nsenter` also offers flags for mount and other namespaces, yet doing so alters root filesystem, process visibility, and privilege assumptions. `--mount` **does not automatically ensure** the app's exact root/cwd, NSS libraries, environment, or capabilities. Entering PID/user namespaces may require different privileges and change what processes are visible.

In production, **never switch namespaces wholesale or alter mounts** just to "match context." Use authorized `docker exec`/`kubectl exec` or approved debug workflows, and document any remaining context differences.

## 6. Workflow to Find PID and Namespace Across Environments

### 6.1. Standard Linux Services (systemd/Process)

Find the true PID via the service manager or authorized process inventory. For example, given a known unit and process:

~~~bash
# Read-only on host; substitute actual service name
systemctl show my-api.service -p MainPID
ps -eo pid,comm
~~~

`MainPID` is not always the process performing socket I/O if the service spawns worker processes/threads. Check the PID **actually holding the listener/connection**, and check worker namespaces:

~~~bash
readlink /proc/24680/ns/net
readlink /proc/self/ns/net
~~~

Never run `pgrep` on a generic name like `java` and pick a random PID on a host running dozens of Java apps.

### 6.2. Docker Containers

If a local Docker daemon/runtime is used on the investigated host, container PID can be queried via:

~~~bash
# Container ID is illustrative; read-only command
docker inspect --format '{{.State.Pid}}' my-api-container
~~~

In standard Linux Docker setups, `.State.Pid` returns the **host-visible PID of container init**. Verify it is alive and inspect `/proc/PID/ns/net` before running `nsenter`. If the Docker CLI talks to a **remote daemon**, that PID refers to the **daemon host**, not your local laptop; do not run `nsenter` with that PID locally.

Runtimes like containerd/CRI/rootless retrieve PIDs differently; never assume `docker inspect` exists or applies on Kubernetes/Podman everywhere.

### 6.3. Docker exec When User-Space Context Is Needed

~~~bash
# When tools exist inside the container and you are authorized
docker exec my-api-container ip -br addr
docker exec my-api-container ip route show
docker exec my-api-container ss -lnt
docker exec my-api-container cat /etc/resolv.conf
~~~

`docker exec` launches the command inside the container runtime's network/mount/user context, far closer to the app than `nsenter -n` alone. Still, **command environment and app runtime settings may differ**, minimal images may lack `ip`/`ss`, and `exec` may miss sockets opened before an app switched namespaces.

Never install packages or modify production images without approval simply because a container lacks `ping`.

### 6.4. Kubernetes: Network Namespace Is Normally Shared Per Pod

Containers **within the same Pod** typically share **one network namespace and Pod IP**, communicating over `localhost`. **Different Pods** normally have separate namespaces and loopbacks, even on the same node.

When the container includes tools and RBAC permits:

~~~bash
# Replace namespace/pod/container with live values
kubectl exec -n app-space pod/my-api-0 -c app -- ip -br addr
kubectl exec -n app-space pod/my-api-0 -c app -- ip route show
kubectl exec -n app-space pod/my-api-0 -c app -- cat /etc/resolv.conf
~~~

`kubectl exec` does not automatically pick the failing replica. Verify Pod UID, node, container name, Service/EndpointSlice mapping, and timestamp. With distroless/minimal images, CLI tools may be absent; use approved diagnostics or ephemeral containers per procedure rather than injecting privileged debug pods unilaterally.

### 6.5. Kubernetes hostNetwork

A Pod configured with `hostNetwork: true` typically shares **the node's network namespace**. That **does not mean** the Pod shares mounts, PIDs, or user context with the host. Moreover, a `hostNetwork` Pod's DNS policy (`dnsPolicy`) can still differ from the node's; never assume identical DNS config solely from sharing the netns.

Always **compare netns inodes** when host access is available rather than guessing from Pod names, external IPs, or node command results.

### 6.6. When Lacking Host PIDs or Root Privileges

Never try to bypass sandboxes. Document the access limitation:

~~~text
Container runtime PID unavailable
Node-level /proc restricted by RBAC/LSM/hidepid
No permission for nsenter or tcpdump
Can run approved kubectl exec or read app/proxy/CNI metrics
~~~

Select alternative evidence-bearing checks: application logs, service mesh telemetry, Kubernetes events/logs, container `/etc/resolv.conf`, and existing traces. If node-level captures or `nsenter` are essential, request an authorized operator to run them rather than weakening security controls.

## 7. Inspecting Interfaces and Loopback in the Right Netns

### 7.1. Do Not Be Misled by Identical `eth0` Names

Many Pods and containers name their interface **`eth0`**, yet these are **separate devices in distinct namespaces**, not the physical NIC.

~~~bash
PID=24680

# Host view
ip -br addr
ip -d link show

# Target namespace view
sudo nsenter -t "$PID" -n -- ip -br addr
sudo nsenter -t "$PID" -n -- ip -d link show
sudo nsenter -t "$PID" -n -- ip -s link show
~~~

Hypothetical example:

~~~text
HOST:
eth0        UP   192.0.2.10/24
veth92c1    UP   ...

POD NETNS:
lo          UNKNOWN 127.0.0.1/8 ::1/128
eth0        UP      10.40.2.21/24
~~~

Not seeing `192.0.2.10` inside the Pod netns is **normal**, not a missing node IP. Conversely, host `ip -br addr` hiding the Pod IP does not prove the Pod lacks an interface; the host sees only the `veth` peer or tunnel interface.

### 7.2. Check Link State, Drops, and MTU at the Right Point

~~~bash
sudo nsenter -t "$PID" -n -- ip -s -d link show
sudo nsenter -t "$PID" -n -- ip -br address
~~~

`RX/TX dropped` on a virtual interface counts events at **that point**, not automatically WAN loss. Pod interface MTU and underlay NIC MTU may also differ due to overlay/tunnel headers. Never alter host-wide MTU simply because a Pod `veth` reports `1450`.

### 7.3. Loopback Is Distinct per Netns

When an app binds `127.0.0.1:8080` inside the Pod netns, clients **in the same netns** can reach it. A client on the host hitting `127.0.0.1:8080` targets **the host's loopback**, unless special port-forwarding or proxying exists.

To test from outside the Pod, verify whether the app binds `0.0.0.0`/Pod IP vs. loopback only, plus Service/NAT/Ingress mappings and network policies. **`port-forward`** creates an alternate tunnel path and does not verify production networking, though it helps test the app listener.

### 7.4. Linking Host veth to Pod Interface

Useful commands:

~~~bash
# Link info inside target netns
sudo nsenter -t "$PID" -n -- ip -o -d link show

# Host-side veth/bridge info
ip -o -d link show
bridge link show
~~~

A `veth` peer may appear as `eth0@if123`, while the host side carries another interface index/name. Each `ifindex` is scoped **within its own namespace**; use CNI/runtime metadata to map the exact peer reliably. Do not guess among `veth*@if123` entries on a node hosting hundreds of pods.

## 8. Routing in the Right Namespace, Source, and Policy

### 8.1. Why Host `ip route get` Can Mislead

Suppose:

~~~text
Host netns: default via 192.0.2.1 dev eth0
Pod netns:  10.40.2.0/24 dev eth0; no default route

Host curl to 203.0.113.30:443 -> success
Pod curl to 203.0.113.30:443 -> Network is unreachable
~~~

Host routing cannot compensate for a missing Pod default route. Run the same lookup inside the **Pod netns**:

~~~bash
sudo nsenter -t "$PID" -n -- ip -4 route show
sudo nsenter -t "$PID" -n -- ip -6 route show
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip rule show
~~~

`RTNETLINK answers: Network is unreachable` points to a **local route lookup failure** before any packet leaves the host/Pod. Still verify source address, policy routing, and the live application socket.

### 8.2. Lookups Without Source Context Can Differ from the App

Example:

~~~bash
# Read-only route lookup; source IP must actually be valid in that netns
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30 from 10.40.2.21
sudo nsenter -t "$PID" -n -- ip rule show
~~~

Linux selects routes using source IP, UID, fwmark, TOS/DSCP, device binding, policy rules, VRFs, or namespaces. A proxy or service mesh can redirect/mark traffic in ways basic `ip route get` cannot reflect. If the app uses `SO_BINDTODEVICE`, `SO_MARK`, or proxy env settings, record those separately rather than relying solely on the default route.

### 8.3. IPv4 and IPv6 Have Separate Paths

~~~bash
sudo nsenter -t "$PID" -n -- ip -4 addr show
sudo nsenter -t "$PID" -n -- ip -6 addr show
sudo nsenter -t "$PID" -n -- ip -4 route show
sudo nsenter -t "$PID" -n -- ip -6 route show
~~~

An app may resolve AAAA and attempt IPv6 first while an operator tests only `ping -4` on the host. IPv6 may lack routes or face different firewalls/ND/PMTU; record the **actual resolved destination IP and address family** used by the socket.

### 8.4. A VRF Inside a Netns Is Not Another Namespace

A process inside the same network namespace can bind a VRF or device. `ip route show` inspecting only `main` misses VRF-table routes. When suspected, inspect `ip -d link`, `ip rule`, relevant routing tables, and socket bindings if authorized. Never create new namespaces or move interfaces across VRFs to "test" before verifying live routing.

## 9. Sockets and Listeners: Run `ss` in the Right Place

### 9.1. `ss` Inspects the Current Netns Socket Table

~~~bash
# Host netns view
ss -lntup

# Target PID netns socket table
sudo nsenter -t "$PID" -n -- ss -lntup
sudo nsenter -t "$PID" -n -- ss -ant
sudo nsenter -t "$PID" -n -- ss -ntoi state established
~~~

Because network namespaces isolate port tables, missing port `8080` in host `ss -lnt` **does not prove the container isn't listening**. One process can listen on `0.0.0.0:8080` in Pod netns while another listens on `0.0.0.0:8080` in host netns with zero conflict.

`ss -p` may omit process names/PIDs if permissions or `/proc`/PID namespace visibility restrict access; **missing process metadata does not mean an unowned socket**.

### 9.2. Bind Address Determines Reachability Scope

| Local Bind in Pod Netns | Within Same Pod | From Node / Other Pod | Condition |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Works | Usually **not directly** via Pod IP | Loopback scoped to netns |
| `0.0.0.0:8080` | Works | Works via Pod IP | Subject to policy, routing, firewall |
| `10.40.2.21:8080` | Works via Pod IP | Works from permitted routed sources | App bound specific Pod IP |
| `[::1]:8080` | IPv6 loopback in netns | Not directly from elsewhere | Isolated IPv6 loopback |
| `[::]:8080` | IPv6 wildcard | Depends on IPv6 policy and `IPV6_V6ONLY` | Does not automatically accept IPv4 |

**Do not equate** an IPv6 wildcard listener with dual-stack IPv4+IPv6 support. `IPV6_V6ONLY`, socket options, and frameworks vary; check with `ss` and authorized IPv4/IPv6 tests.

### 9.3. Reading TCP States to Isolate Issues

~~~bash
sudo nsenter -t "$PID" -n -- ss -ntoi state syn-sent
sudo nsenter -t "$PID" -n -- ss -ntoi state established
sudo nsenter -t "$PID" -n -- ss -ntoi state close-wait
~~~

Reference guide:

- **Many `SYN-SENT`:** handshake incomplete; check route, SYN egress/SYN-ACK ingress, proxy, and firewall.
- **`ESTABLISHED`:** TCP connected; **does not prove TLS/HTTP succeeded**.
- **Steadily growing `CLOSE-WAIT`:** peer closed its write side; local app may be leaking closes—inspect lifecycle rather than blaming firewalls.
- **Retransmissions/RTT** in `ss -i` apply to sockets in that netns and do not identify the exact drop hop.

If the Pod shows no sockets while app logs report connect errors, the socket may be short-lived, opened in **another thread/netns**, routed via a proxy, or you may be inspecting the wrong replica.

### 9.4. Sockets Created Before Switching Netns

A socket belongs to the netns active when it was created; if a process later enters another netns, older socket FDs may still reside in the original netns. In daemons using socket activation, FD passing, privileged network setup, or dynamic `setns()`, checking `/proc/PID/ns/net` alone does not tell the full story. Inspect service/socket activation, FD ownership, and actual socket netns via authorized instrumentation.

This is an **advanced exception**, not expected in typical containers; consider it when current PID netns data contradicts observed connections.

## 10. DNS: `nsenter -n` Does Not Reproduce Application DNS

### 10.1. DNS Spans Both Network and User-Space Layers

When an app calls `getaddrinfo()` or a resolver library, results depend on:

- `/etc/resolv.conf`: nameservers, search domains, `ndots`, options;
- `/etc/hosts` and `/etc/nsswitch.conf`;
- Container mount namespace, root filesystem, libc/NSS modules;
- `systemd-resolved` local stub `127.0.0.53` or D-Bus;
- Local caches/negative caches in OS, JVM, Go, browsers, or app code;
- DoH/DoT, DNS proxies, and VPN split DNS;
- Which network namespace actually transmits DNS packets;
- Kubernetes Pod `dnsPolicy` and runtime network mode.

**`/etc/resolv.conf` lives in the filesystem/mount context**—it does not magically turn into the container's file when you run `nsenter -n`. Meanwhile, `127.0.0.53` when configured targets loopback **inside the active netns**: the host listening on `127.0.0.53:53` does not mean a Pod has a resolver on `127.0.0.53`.

### 10.2. Compare Two Tests to Spot Context Divergence

~~~bash
# Host user-space context
cat /etc/resolv.conf
getent ahosts api.example.test

# Inside target netns, yet still using host files/libs
sudo nsenter -t "$PID" -n -- cat /etc/resolv.conf
sudo nsenter -t "$PID" -n -- getent ahosts api.example.test
~~~

If both `cat /etc/resolv.conf` outputs match, **that does not prove the container uses the same DNS**; because `nsenter --net` keeps the host mount namespace, both commands may be reading **the same host file**.

To read live user-space DNS config, prefer when authorized:

~~~bash
docker exec my-api-container cat /etc/resolv.conf
docker exec my-api-container cat /etc/hosts
docker exec my-api-container getent ahosts api.example.test
~~~

Or inside a Pod with tools:

~~~bash
kubectl exec -n app-space pod/my-api-0 -c app -- cat /etc/resolv.conf
kubectl exec -n app-space pod/my-api-0 -c app -- getent ahosts api.example.test
~~~

These commands may not exist in distroless images; never swap production images out-of-process to test. If the app uses custom DNS/DoH, `getent` can still differ from app behavior; check runtime resolver logs.

### 10.3. Direct `dig` Is Not the OS Resolver

~~~bash
# Capture DNS in the right netns if traffic uses UDP/TCP 53
sudo nsenter -t "$PID" -n -- tcpdump -ni any -c 80 'udp port 53 or tcp port 53'

# Only when specifically testing a known resolver IP, avoiding other paths
sudo nsenter -t "$PID" -n -- dig @192.0.2.53 api.example.test A
~~~

`dig @server` queries that server directly, **bypassing NSS/hosts/search/app caches** and potentially taking another route/source/protocol. If the app uses DoH/DoT, filtering port 53 misses queries completely.

When DNS fails only inside a Pod, place captures along **Pod DNS client → CoreDNS/resolver → response** and inspect Pod/DNS logs rather than claiming "network outage" from a timeout.

### 10.4. `ip netns exec` and Per-Netns Config Files

For a named namespace `blue`, iproute2 supports per-namespace files such as `/etc/netns/blue/resolv.conf` when running `ip netns exec blue ...`. Hence `nsenter -n` and `ip netns exec` can read **different DNS configs** even in the same network namespace.

**Never create/modify** `/etc/netns/blue/resolv.conf` on production just to run a test. Always record tool, namespace, mount context, and exact files read.

## 11. Testing IP, TCP, TLS, and HTTP in the Right Netns

### 11.1. Short, Scoped Tests with Clear Source and Destination

~~~bash
# Test only against authorized targets/traffic
sudo nsenter -t "$PID" -n -- ping -n -c 3 -W 1 192.0.2.1

# Documentation IP; substitute valid service IP in practice
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
~~~

If `ping` returns `Operation not permitted` in a container, `CAP_NET_RAW` may be absent or restricted by policy—**it does not prove network unreachable**. ICMP may also be blocked/rate-limited while TCP/443 works fine.

### 11.2. TCP Connect Is Not Full HTTPS

~~~bash
# Host binary in target netns, though resolver/CA/proxy context stays host-side
sudo nsenter -t "$PID" -n -- curl \
  --noproxy '*' --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null -w 'remote=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--noproxy '*'` is strictly a **direct-path control check**; it does not mirror an app configured to require a proxy. Divergence between a direct IP test and a proxied/mTLS app is normal.

With `nsenter --net` alone, `curl` uses the host CA trust store. **Never pass `-k` to bypass certificate verification** as a workaround, and do not blame TCP when the test environment merely lacks the app's CA.

### 11.3. Preserving HTTPS Hostname When Testing a Specific IP

~~~bash
# Illustrative: --resolve pins destination IP while keeping URL Host/TLS SNI
sudo nsenter -t "$PID" -n -- curl \
  --noproxy '*' \
  --resolve api.example.test:443:203.0.113.30 \
  --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null -w 'remote=%{remote_ip} http=%{http_code}\n' \
  https://api.example.test/health
~~~

In live environments, supply valid hostnames/certs/IPs. `--resolve` **does not replicate** proxy DNS or app DNS caching; it isolates **network path to a specific IP** from **name resolution**. If certificate mismatches occur, do not attribute them to netns.

### 11.4. Symptom Breakdown

| Observed in Right Netns | Priority Layer to Check | Additional Evidence |
| --- | --- | --- |
| `Network is unreachable` on `connect` | Route/policy rules/IPv6/source | `ip route get`, `ip rule`, socket bind |
| `No route to host` | Route/ICMP unreachable/policy | Packet capture and error origin |
| `Connection refused` | No listener or RST from peer/middlebox | `ss -lnt`, two-point SYN/RST |
| Long TCP `SYN-SENT` | SYN/SYN-ACK path, ACL/NAT, server backlog | `ss -ntoi`, pcap, firewall logs |
| TCP `ESTABLISHED`, TLS fails | SNI/cert/ALPN/CA/mTLS/proxy | TLS logs/verbose curl, no `-k` |
| HTTPS 502/504 | Proxy/upstream/backend, queues/timeouts | HTTP request ID, proxy/backend traces |
| DNS timeout only in Pod | Resolver/route/UDP policy | Pod `resolv.conf`, DNS captures |
| IPv6 fails, IPv4 succeeds | Family-specific address/route/firewall/PMTU | `ip -6 route`, live resolved IP |
| Pod localhost 200, node localhost refused | Loopback scoped to Pod netns | `ss` in Pod and host, Pod IP reachability |

## 12. Netfilter, NAT, and Conntrack: Right Netns Doesn't Mean Only One Firewall

### 12.1. Rules Can Evaluate Across Multiple Namespaces

A packet exiting a Pod netns across a `veth` to the host netns and out a physical NIC can hit:

- Netfilter/hooks inside the Pod netns, if configured;
- CNI/eBPF/network policies on host/veth hooks;
- Host netns iptables/nftables, NAT/conntrack;
- Cloud/security-group rules outside the host;
- Intermediate firewalls/load balancers.

Thus, an empty `nft list ruleset` **inside the Pod netns** **does not rule out host/CNI policies blocking traffic**. Conversely, seeing an `ALLOW` rule in host netfilter does not prove Pod routing or sockets are right.

~~~mermaid
flowchart LR
    P["Pod netns<br/>route / socket / possible filter"] --> V["veth / CNI"]
    V --> H["Host netns<br/>netfilter / NAT / conntrack"]
    H --> F["External firewall / LB"]
    F --> S["Destination"]
~~~

### 12.2. Policy Observation Commands Require Privileges

~~~bash
# Read-only; root/capabilities may be required
sudo nsenter -t "$PID" -n -- nft list ruleset

# Read ruleset in host shell namespace (different from target netns)
sudo nft list ruleset
~~~

Not all hosts use nftables: systems may use `iptables-legacy`, CNI eBPF, external appliances, or host managers. An empty ruleset does not prove zero policy in the datapath.

`conntrack -L` can output massive tables and consume resources; use it only in authorized windows with narrow filters, never as step one for every ticket. Host conntrack state normally differs from Pod netns state.

### 12.3. Source IP Can Change After NAT

~~~text
Inside Pod:
  TCP 10.40.2.21:51024 -> 203.0.113.30:443

After host SNAT:
  TCP 198.51.100.20:42011 -> 203.0.113.30:443
~~~

A host egress capture filtering for `10.40.2.21` may look empty because SNAT translated the source. Never conclude the Pod sent no packets; compare **Pod veth pre-NAT** against **host egress post-NAT**, matching by NAT mapping, timestamps, and flow.

### 12.4. Security Context and Capabilities

`nsenter`, packet captures, policy inspection, and raw sockets may require `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_NET_RAW`, or specific kernel/user namespace/LSM permissions. **Lacking permission to run a tool is not proof of a network fault.** Record `EPERM` and switch to authorized telemetry instead of running privileged containers or relaxing security controls ad hoc.

## 13. Where to Capture Packets: Pod, Host veth, Bridge, or Underlay?

One packet can be observed at **Pod `eth0`, host-side `veth`, bridge/CNI, tunnel, and underlay NIC**. Those are multiple **observation points**, not necessarily multiple transmissions or retransmissions.

~~~mermaid
flowchart LR
    A["App in Pod netns"] --> B["Pod eth0 / P1"]
    B --> C["Host veth / P2"]
    C --> D["CNI / bridge / policy"]
    D --> E["Host NIC / P3"]
    E --> F["WAN / LB / server"]
    D -. "Overlay if any" .-> T["VXLAN / tunnel"]
    T --> E
~~~

### 13.1. Capturing Inside the Process's Netns

~~~bash
PID=24680

# Bounded capture; only on authorized hosts
sudo nsenter --target "$PID" --net -- tcpdump \
  -ni any -tttt -s 192 -c 120 \
  'tcp port 443 or udp port 53 or icmp or icmp6'
~~~

Read output with these caveats:

- `-i any` watches interfaces inside **the `tcpdump` command's netns**, not all host/Pod namespaces.
- One packet may log multiple records across virtual interfaces/hooks; `any` also uses Linux cooked SLL/SLL2 headers.
- `-s 192` trims payload to protect sensitive data yet may truncate quoted ICMP payloads or TLS metadata.
- Port 53 filters miss **DoH/DoT**, and this filter misses QUIC UDP/443 or outer tunnel headers.
- `tcpdump` failing with `EPERM` reflects `CAP_NET_RAW`/`CAP_NET_ADMIN`/LSM permissions, **not network packet loss**.

### 13.2. Comparing Pod eth0, Host veth, and NIC

~~~bash
# Capture on Pod eth0 (original addresses)
sudo nsenter -t "$PID" -n -- tcpdump \
  -ni eth0 -tttt -c 100 'host 203.0.113.30'

# Capture on host-side veth verified to match the peer
sudo tcpdump -ni veth92c1 -tttt -c 100 'host 203.0.113.30'

# Underlay NIC after NAT/tunnel may require a different filter
sudo tcpdump -ni eth0 -tttt -c 100 \
  'host 203.0.113.30 or icmp or icmp6'
~~~

These three commands illustrate **probe structure**; do not run them sequentially and compare them as simultaneous captures. Run them in the same window/flow and verify the host `veth` still maps to the exact Pod. Network policies, SNAT, or tunnels can alter tuples/encapsulation so NIC filter `host 203.0.113.30` misses outer-encapsulated packets.

### 13.3. One TCP Segment, Multiple Records

~~~text
Pod eth0 OUT: seq=9001, len=1000
Host veth RX: seq=9001, len=1000
Host bridge:  seq=9001, len=1000
NIC egress wire-side: one matching transmission
~~~

This can represent **the exact same segment passing multiple hooks**. Never report three retransmissions from three records, nor dismiss real retransmissions: when the sender actually retransmits, **each retransmission can also appear multiple times**. Distinguish using single-interface/wire-side captures, TCP ACK/SACKs, and retransmission counters.

### 13.4. Headers Change After NAT or Overlay

~~~text
Pod eth0:
  10.40.2.21:51024 -> 203.0.113.30:443 TCP SYN

Host egress after SNAT:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP SYN

If VXLAN overlay:
  Outer 192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP
  Inner TCP packet carried inside VXLAN
~~~

Correlate using NAT mappings, timestamps, TCP signatures, and tunnel context. Never treat packet hashes or **source Pod IPs** as invariant across the entire path.

### 13.5. Which Mount Context Writes the Capture File?

~~~bash
sudo nsenter -t "$PID" -n -- tcpdump -ni eth0 \
  -s 160 -c 150 -w /tmp/approved-lab.pcap \
  'host 203.0.113.30'
~~~

`/tmp/approved-lab.pcap` resolves in the **command's mount/root context**, normally still the host when entering only the network namespace. It **need not** appear in the container's `/tmp`. Never write files containing credentials to unauthorized shared paths; cap snaplen/size, enforce permissions, and follow retention rules.

## 14. How `/proc/PID/net` Differs from `/proc/PID/ns/net`

### 14.1. Namespace Identity vs. Network Tables

~~~bash
# Returns network namespace identity
readlink /proc/24680/ns/net

# Read kernel network tables inside PID's network namespace
cat /proc/24680/net/route
cat /proc/24680/net/tcp
cat /proc/24680/net/tcp6

# Read corresponding tables for the current shell
cat /proc/net/route
cat /proc/net/tcp
~~~

`/proc/24680/net/tcp` shows **all TCP sockets in PID 24680's netns**, **not only sockets owned by PID 24680**. When two processes share a netns, `/proc/PID/net/tcp` looks identical regardless of which app owns the sockets.

- `/proc/PID/ns/net`: namespace identity.
- `/proc/PID/net/*`: **per-namespace** network stack tables.
- `/proc/PID/fd/*`: **per-process** file descriptors, including socket FDs (subject to permissions and cross-netns socket creation caveats).
- `/proc/sys/net/*`: partially namespaced tunables; not every kernel sysctl is independent per netns.

`ss` is usually far easier to parse than raw `/proc` tables, provided you run it in the **right netns**.

### 14.2. PID Disappearance, Restarts, or Reuse

If an app restarts, its host PID changes and an older PID may be recycled. Verify **process identity, start time, namespace inode, and capture timestamps** before comparing data. Never claim "the route changed spontaneously" when two tests hit two different Pods or restarted replicas.

### 14.3. Legacy Sockets Can Remain in an Older Netns

In daemons employing `setns()`, `unshare()`, socket activation, or FD passing, **a socket opened in netns X** can persist while the thread/process later sits in netns Y. Then `/proc/PID/ns/net` of the leader **does not reflect** all socket traffic. Check thread namespaces, socket lifecycles, file descriptors, and authorized service instrumentation. This is an advanced edge case, not needed for routine container checks.

## 15. One Network Namespace, Multiple Application Contexts

### 15.1. Three Context Layers to Separate

~~~mermaid
flowchart TD
    P["Failing process"] --> N["Network namespace<br/>IP, route, socket, loopback"]
    P --> M["Mount / root filesystem<br/>resolv.conf, hosts, NSS, CA"]
    P --> E["Runtime/user context<br/>proxy env, UID, cgroup, capabilities"]
    N --> R["CNI / host NAT / VPN / path"]
    M --> D["DNS and TLS certificate trust"]
    E --> S["Device binding, mark, permission, scheduling"]
~~~

`nsenter -t PID -n` addresses **only the network namespace**. It does not inherit the app's libraries, CA store, app resolver cache, environment variables, or socket options.

### 15.2. Example of a Misleading DNS Context Check

~~~text
Host /etc/resolv.conf:
  nameserver 127.0.0.53

Pod /etc/resolv.conf:
  nameserver 10.96.0.10
  search app-space.svc.cluster.local svc.cluster.local
  options ndots:5
~~~

If an operator runs `nsenter -t PID -n -- getent ahosts api.example.test` on the host, the command reads the **host `resolv.conf`** yet sends packets in the **Pod netns**. Loopback stub `127.0.0.53` has no listener inside the Pod → test times out, even while the live app uses CoreDNS `10.96.0.10` and succeeds.

Diagnostic fix: verify DNS/NSS files inside the container runtime context (e.g., `kubectl exec` if tools exist), inspect app resolvers/DoH/caches, and capture toward the real DNS server. **Never alter CoreDNS based on a mount-mismatched `nsenter -n` test.**

### 15.3. Proxies and Service Meshes Alter Connection Targets

Apps may honor `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, Java proxy flags, local sidecars, or transparent redirects. Running `curl --noproxy '*'` in the right netns tests **only the direct path**, not the app's proxied path. With an mTLS sidecar, the upstream TCP socket is opened **by the sidecar** with a fresh tuple/sequence space despite sharing the Pod netns.

Record **actual remote IP:port, request ID, proxy upstream, SNI/ALPN, and app config**. Never dump entire process environments into tickets, as they often contain secrets.

### 15.4. Cgroups and Scheduling Can Delay Apps Even with Healthy Routing

CPU throttling, process starvation, JVM pauses, or exhausted app connection pools can cause DNS/TLS/HTTP timeouts over a completely healthy TCP path. Netns itself isn't the culprit. When TCP RTT/captures look clean while HTTP TTFB spikes, check **cgroup CPU/IO metrics, proxy queues, app traces, and DB dependencies** instead of repeating `ip route`.

## 16. Standard Workflow from Symptom to Exact Boundary

~~~mermaid
flowchart TD
    A["App reports DNS/TCP/TLS/HTTP failure"] --> B["Verify instance, host PID, Pod/container"]
    B --> C["Compare /proc/PID/ns/net with shell"]
    C --> D{"Different netns?"}
    D -->|Yes| E["nsenter --target PID --net or runtime exec"]
    D -->|No| F["Note matching netns; check other contexts"]
    E --> G["ip addr/route/rule + ss in target"]
    F --> G
    G --> H["DNS mount/NSS/proxy/source route/IPv6"]
    H --> I["Reproduce authorized traffic, log actual flow"]
    I --> J{"TCP handshake completed?"}
    J -->|No| K["Pod veth -> CNI -> NAT -> return path"]
    J -->|Yes| L["TLS/HTTP/proxy/backend/CPU/queue"]
    K --> M["Capture two boundaries, match NAT/counters"]
    L --> M
    M --> N["Conclusion, uncertainty, verification, and approved change"]
~~~

### Step 1 — Verify the Process Actually Opening Sockets

Record container/Pod UID, node, host and container PIDs, process start time, replica, request ID, error string, and timestamp. Avoid picking a random PID by `java` or testing another Pod after a rollout.

### Step 2 — Compare Network Namespace Identities

~~~bash
readlink /proc/self/ns/net
readlink /proc/24680/ns/net
readlink /proc/24681/ns/net
~~~

If inodes differ, host-shell `ip`/`ss` outputs **do not describe** the target process. If they match, still verify DNS/mount/proxy/user contexts.

### Step 3 — Inspect Routes, Sources, and Sockets in the Right Netns

~~~bash
PID=24680
sudo nsenter -t "$PID" -n -- ip -br addr
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip -6 route show
sudo nsenter -t "$PID" -n -- ip rule show
sudo nsenter -t "$PID" -n -- ss -lntup
sudo nsenter -t "$PID" -n -- ss -ntoi state established
~~~

If local route lookup fails, don't touch WAN firewalls yet. If the route exists yet Pod `veth` shows no SYN, inspect app sockets, policy hooks, and capture coverage. If SYN leaves the Pod yet fails to arrive, isolate across host/CNI/NAT and the return path.

### Step 4 — Verify User-Space Context

Check resolver files, NSS/hosts, runtime DNS policies, proxy settings, and app CA stores. `nsenter -n` keeps the host filesystem and **does not clone the container**. On distroless Pods, rely on authorized logs/telemetry/debug tools rather than altering production images.

### Step 5 — Place Two Capture Points with Scope and Clock Alignment

Capture simultaneously on Pod `eth0` and host-side `veth`, then step outward to CNI/NAT egress or LBs. Check SYN/SYN-ACK/RST, DNS, ICMP, TLS handshakes, and responses. Account for capture drops, multi-interface duplicates, offloads, NAT translations, and direction. Record packet evidence confirming or refuting hypotheses.

### Step 6 — Do Not Blame IP/Routing for Every Failure

TCP `ESTABLISHED` can still fail at TLS SNI/cert/ALPN. HTTP 413/502/504 are application/proxy responses, not automatic route failures. If a single Pod has stale DNS cache, inspect resolver context rather than editing NAT.

### Step 7 — Propose Scoped Changes

Adjust Pod routing/CNI, DNS policies, listener binds, network policies, or proxy configs only after documenting **target component, evidence, owner, rollback, and before/after checks**. Avoid altering namespaces or weakening production security controls "for a quick test."

## 17. Symptom and Discriminating-Test Matrix

| Symptom | First Measurement Point | Cannot Yet Conclude |
| --- | --- | --- |
| Host `curl` succeeds, Pod `curl` times out | PID netns, Pod route/DNS/proxy, Pod capture | Host route proved Pod path works |
| `ip netns list` is empty | `/proc/PID/ns/net`, `lsns` | No anonymous netns exist |
| Host `ss` lacks `:8080` | `ss` inside process netns | App is not listening |
| Pod localhost 200, host localhost refused | Loopback scoping and bind address | Host firewall drop |
| App DNS OK, `nsenter -n getent` fails | Command's mount/hosts/`resolv.conf` | CoreDNS is broken |
| Pod DNS fails, host DNS works | Pod DNS policy, NSS, real resolver IP | WAN connectivity lost |
| Pod emits SYN, WAN NIC filter for Pod IP misses it | NAT mapping, translated tuple, tunnel | SYN was lost |
| Pod has route, host sees no original SYN | Pod socket, veth/CNI hooks, filters | Packet definitely blocked by firewall |
| TCP `ESTABLISHED`, HTTPS fails | TLS SNI/CA/ALPN, proxy logs | TCP/IP network completely broken |
| One replica fails, others OK | Exact Pod UID/PID/node, CNI identity | Whole cluster down |
| `hostNetwork` Pod DNS fails | Mounts, Pod DNS policy, app proxy | Netns differs from node |
| IPv6 fails, IPv4 OK | Pod AAAA/IPv6 source, route, PMTU | App server is down |
| mTLS sidecar opens new upstream TCP | Proxy request ID and per-leg sockets | Different TCP seq means packet loss |
| `ss -p` omits process | Proc visibility/permissions/PID ns | Socket has no owner |
| `ping` returns permission denied | Capabilities/LSM, TCP probe | No route exists |
| `tcpdump -i any` shows multiple copies | Veth/bridge/overlay path, single-interface | Sender retransmitted multiple times |

## 18. Eight Field Operational Scenarios

### Scenario A — Host Has Default Route, Pod Lacks Default Route

**Symptom:** Node reaches HTTPS; containerized app reports `Network is unreachable`.

**Evidence:** Host `ip route get` chooses gateway; Pod `ip route get 203.0.113.30` fails. Pod routing table shows only the connected subnet; no SYN exits the Pod. Pod netns inode differs from host.

**Conclusion:** Prioritize routing/CNI setup **inside the Pod netns**; no evidence of Internet firewall drops yet. Check Pod lifecycle, route rules, and CNI rather than pushing host default routes into pods unapproved.

### Scenario B — Listener Bound Only to Pod Loopback

**Symptom:** Pod `curl http://127.0.0.1:8080` gets 200; host `curl` to the same URL is refused.

**Evidence:** Pod `ss -lnt` shows `127.0.0.1:8080`; host `ss` shows nothing on 8080; inodes differ.

**Conclusion:** Two independent loopbacks. If Service/Ingress must reach the Pod IP, the app likely needs to bind Pod IP or wildcard per valid configuration. Never open host firewall rules as a fix for a loopback-only listener.

### Scenario C — `ip netns list` Empty, Yet Container Has Its Own Netns

**Symptom:** Operator concludes "Docker isn't isolating networks."

**Evidence:** `ip netns list` is empty, yet `readlink /proc/self/ns/net` on host and `readlink /proc/$PID/ns/net` on container return different inodes.

**Conclusion:** Container runs in an **anonymous netns**. Use `nsenter -t PID -n` or runtime `exec`; never run `ip netns add` ad hoc to "restore" it.

### Scenario D — DNS Test Run in Wrong Mount Context

**Symptom:** `nsenter -n getent` times out while the live app resolves hostnames cleanly.

**Evidence:** Host `resolv.conf` points to `127.0.0.53`; Pod `resolv.conf` points to cluster DNS `10.96.0.10`. `nsenter -n` kept host mounts while routing loopback to the Pod.

**Conclusion:** The test combined **host resolver config + Pod network path**, failing to match the app. Inspect DNS inside the container mount context first; do not touch cluster DNS over a flawed test.

### Scenario E — Host nft Allows Traffic, Yet CNI eBPF Policy Drops It

**Symptom:** Pod outbound TCP/443 fails; host nftables shows `ACCEPT`.

**Evidence:** SYN reaches host `veth`; CNI policy telemetry logs a drop for that Pod identity/flow; host egress shows no translated SYN. Pod-local nft rules are empty.

**Conclusion:** Inspect CNI/eBPF/network policies at the host boundary rather than treating empty Pod nft or host `ACCEPT` as end-to-end permission. Update policies through approval.

### Scenario F — Sidecar Opens New Connection So TCP Sequence Differs

**Symptom:** Downstream and upstream proxy captures show different TCP sequence numbers; operator thinks packets were "rewritten."

**Evidence:** The sidecar terminates TLS and opens a separate upstream TCP socket; request IDs/traces show the same RPC forwarded. Pod and sidecar share netns yet hold separate sockets.

**Conclusion:** Independent sequence spaces are normal across a **full proxy**. Measure per-leg and proxy dwell time via tracing rather than inferring loss from seq mismatches.

### Scenario G — `hostNetwork` Pod Still Has Different Resolver from Host

**Symptom:** Host `curl` works; `hostNetwork` Pod DNS times out.

**Evidence:** Pod and node netns inodes match; Pod mounts/`resolv.conf` and DNS policy differ from host, or the app uses a custom resolver/proxy.

**Conclusion:** `hostNetwork` **shares only the network namespace**, not filesystems or app configs. Check mounts, runtime, and app resolvers before blaming routing.

### Scenario H — IPv6 Fails in Only One Replica

**Symptom:** 1 of 3 Pods times out calling an FQDN; the other two succeed.

**Evidence:** The failing replica selected AAAA and lacks valid IPv6 routes/policies in its current node/netns; `curl -4` to the endpoint succeeds. The other two replicas use IPv4 or healthy CNI state.

**Conclusion:** Check address families, routes/ND/firewalls/PMTU, and live remote IPs for **that specific Pod**. Do not declare cluster DNS broken when only one family path fails.

## 19. Nine Practice Exercises with Hints

### Exercise 1 — Do Two Processes Share the Same Netns?

~~~text
Host shell: net:[4026531840]
App PID 24680: net:[4026532701]
Worker PID 24681: net:[4026532701]
~~~

**Answer:** App and worker share the same netns at measurement time; the host shell differs. Host `ip route` does not describe the app's routes. Sharing a netns **does not guarantee** identical mounts, proxies, or env vars.

### Exercise 2 — What Does an Empty `ip netns list` Mean?

~~~text
ip netns list -> empty
readlink /proc/24680/ns/net -> net:[4026532701]
readlink /proc/self/ns/net -> net:[4026531840]
~~~

**Answer:** No named namespaces are listed by iproute2, yet PID 24680 runs in an anonymous/separate netns. Do not create a named namespace just to investigate; use `nsenter` on the real PID.

### Exercise 3 — Host Routing Healthy, Pod Route Fails

~~~text
host route get 203.0.113.30: via 192.0.2.1 dev eth0
pod route get 203.0.113.30: Network is unreachable
pod tcpdump: no SYN for this connection
~~~

**Answer:** Local route lookup failure inside the Pod netns is the primary hypothesis; the app may not even emit packets. Check Pod IP/default route/rules/IPv4-vs-IPv6/CNI setup rather than editing host WAN firewalls first.

### Exercise 4 — DNS Tested Against Wrong Filesystem

~~~text
host resolv.conf: nameserver 127.0.0.53
pod resolv.conf:  nameserver 10.96.0.10
nsenter -t PID -n -- cat /etc/resolv.conf -> 127.0.0.53
~~~

**Answer:** `nsenter -n` enters the Pod netns while still reading the **host mount file**. Use container runtime `exec`/Pod config to verify the real resolver, then trace the DNS path.

### Exercise 5 — Pod Localhost vs. Node Localhost

~~~text
Pod ss:  LISTEN 127.0.0.1:8080
Host ss: no 8080
Pod curl localhost: 200
Host curl localhost: refused
~~~

**Answer:** Loopbacks are isolated per netns. To accept external traffic, verify Pod IP/wildcard listener binding, Service/Ingress target, and network policies. Never declare the app dead from the host socket table.

### Exercise 6 — Correlating Packets Across SNAT

~~~text
Before SNAT:
10.40.2.21:51024 -> 203.0.113.30:443 SYN

After SNAT:
198.51.100.20:42011 -> 203.0.113.30:443 SYN
~~~

**Answer:** One flow appears in two forms when NAT translation is verified. A WAN capture filtering for source `10.40.2.21` misses it. Keep original/translated tuples, TCP seq/timestamps, and counters together.

### Exercise 7 — Does `hostNetwork` Make Every Context Match the Node?

**Answer:** No. The netns may be shared, yet rootfs/mounts, `/etc/resolv.conf`, app resolvers, proxy env vars, CA trust stores, and process privileges can differ. Verify each layer independently.

### Exercise 8 — Pod Has Route, Yet NIC Sees No Original SYN

**Task:** List 8 steps before declaring a firewall drop.

**Solution guide:** Verify Pod/PID/netns; inspect route/`ip rule`; check `SYN-SENT` socket; capture on Pod `eth0`; map host-side `veth`; check CNI/eBPF policies; check host NAT mapping and egress capture for translated tuple; check outer tunnels/filters and return SYN-ACK; verify capture drops/snaplen/clock sync; gather matching boundary evidence before proposing any change.

### Exercise 9 — Old Socket After `setns()`

A daemon creates a TCP socket in netns X, a thread later switches to netns Y; the leader symlink shows Y, yet the socket keeps operating via X.

**Answer:** Sockets remain bound to the netns in which they were created, so current thread namespace **does not prove** all sockets live in Y. Check socket activation, FD passing, thread-level namespaces, and authorized socket telemetry.

## 20. Common Misconceptions

| Premature Conclusion | More Accurate Fact |
| --- | --- |
| "Host default route works so Pod works." | Routes/rules depend on netns and context |
| "Host `ss` lacks the port so container isn't listening." | Socket tables are per-netns |
| "Pod `localhost` equals node `localhost`." | Loopback is isolated per netns |
| "`ip netns list` empty means no namespaces." | Containers use anonymous netns |
| "PID 1 is always host init." | PID namespaces have their own PID 1 |
| "Same netns means same `resolv.conf`." | Mount namespaces and DNS policies are independent |
| "`nsenter -n` is identical to `docker exec`." | Switches only netns; mounts/env/user stay host-side |
| "`ip netns exec` and `nsenter -n` always share DNS." | Named netns supports per-netns bind mounts |
| "`/proc/PID/net/tcp` lists only that PID's sockets." | Usually lists sockets for the whole netns |
| "Sockets always follow the process's current netns." | Sockets can persist across `setns()`/FD passing |
| "Empty Pod `nft` means no network policy." | CNI/eBPF/host/cloud filters apply outside |
| "Host `nft` allow means Pod outbound is permitted." | Multiple policy boundaries exist |
| "`ping` `EPERM` means network unreachable." | Likely missing raw-socket privileges |
| "`ss -p` missing PID means orphan socket." | PID namespace/procfs permissions |
| "Host DNS test passed so app resolver works." | App/cache/DoH/search/mounts can differ |
| "TCP `ESTABLISHED` means HTTPS succeeded." | TLS/proxy/HTTP/backend can still fail |
| "Host WAN doesn't see Pod source IP = dropped." | NAT/tunnels rewrite tuples |
| "Pod `-i any` captures all Pods on the node." | `any` captures only the current netns |
| "Three capture records mean three transmissions." | Veth/bridge/tunnel hooks log multiple times |
| "Distroless lacks tools so install them into Pod." | Use approved debug/telemetry; don't mutate prod images |
| "Change routes immediately to see if it fixes it." | Destroys evidence and introduces production risk |

## 21. Network Namespace Investigation Ticket Template

~~~text
Incident ID, owner, impact, timestamp/timezone:
Application/URL/protocol, request ID, actual destination IP:port:
Host/node, container runtime, Pod UID/replica, and container:
Host PID, container PID, process start time:
Host/shell netns inode:
Target PID (and worker/TID if needed) netns inode:
Named/anonymous netns, PID source/mapping:
Netns of diagnostic commands and checked scope:
Mount/rootfs of diagnostic commands, resolv.conf, hosts, NSS:
Application DNS resolver/DoH/cache, actual A/AAAA result:
Proxy env/sidecar config (secrets redacted), TLS CA context:
Pod interfaces/IPv4/IPv6/MTU/link state:
Pod routes/rules/source IP/VRF/fwmark/device binding:
Local listeners/bind addresses, TCP socket states in netns:
Capture P1: Pod eth0, direction, time, filter:
Capture P2: host veth/CNI boundary, time, filter:
Capture P3: host egress post-NAT/tunnel, time, filter:
NAT original/translated/outer tuples, mapping metadata:
Capture drop/offload/duplicate observation caveats:
Netfilter/CNI/network policy counters and return path:
TCP SYN/SYN-ACK/RST/retransmissions, DNS/ICMP/TLS/HTTP outcomes:
Proxy/backend/app traces, CPU/queue metrics:
Did symptom reproduce under app/runtime exec/nsenter?:
H1/H2 hypotheses, confirming/falsifying conditions:
Verified facts vs. unproven gaps:
Proposed change, approval, rollback, and post-fix verification:
Storage location of logs/PCAPs, access control, retention:
~~~

A report saying "host `curl` worked while Pod `curl` failed" states only a symptom. A report containing **process PID + netns inode, resolver/mount context, routes/listeners, two-sided captures, CNI/NAT counters, and request IDs** equips the next team to pinpoint the cause immediately.

## 22. Checklist Before Modifying Linux Networking

- Confirmed you targeted the **right service/Pod/replica/process/PID** opening connections?
- Compared shell vs. process netns inodes? Checked for PID reuse/redeploys?
- Accounted for anonymous container netns even when `ip netns list` is empty?
- Separated network namespace from mount/PID/user/cgroup contexts?
- Checked whether `nsenter -n` reads host DNS/CA/proxies instead of app settings?
- Verified `127.0.0.1` and listener binds inside **the right netns**?
- Verified `ip route get` with right source/IPv4/IPv6/policy/mark/VRF/socket binding?
- Checked whether app DNS uses `getaddrinfo`/caches/DoH/proxies differing from `dig`?
- Checked all policy boundaries: netfilter/CNI/host NAT/security groups?
- Captured on exact Pod `veth`/host peer and post-NAT/outer tuples?
- Checked time windows, capture drops, offloads, and packet duplication?
- Checked whether TCP handshake passed while TLS/HTTP/backend actually failed?
- Obtained change approval, rollback, and before/after user-facing measurements?

## 23. Summary

- **Netns scopes interfaces, IPs, routes, socket tables, and loopback.** Host commands **do not automatically apply** to containerized app contexts.
- **`/proc/PID/ns/net` is the first check.** Record real PIDs, namespace inodes, and lifecycles to avoid mixing Pods/replicas or reused PIDs.
- **`ip netns list` shows only named namespaces** managed by iproute2. Containers typically use **anonymous netns**; `nsenter -t PID -n` enters them when authorized.
- **`nsenter --net` does not switch mounts/rootfs/env/CA/DNS files.** For DNS/TLS checks, match user-space runtime context or document the difference.
- **`ss` and loopback are per-netns**, so missing a host listener does not mean the app isn't listening. Sockets opened prior to `setns()` are an advanced exception.
- **Pod, host, CNI, and cloud layers can filter across multiple hops.** Empty Pod rules do not mean end-to-end allow.
- **Capture at exact boundaries:** Pod `eth0` → `veth`/CNI → host NAT/tunnel → target. Preserve NAT mappings, live IP/ports, timestamps, and capture fidelity.
- **Apps rely on proxies, sidecars, DNS caches, TLS trust, and CPU quotas**; clean IP connectivity alone never guarantees end-to-end HTTP/gRPC health.
- **Never edit configuration by guesswork.** Form falsifiable hypotheses, run minimal authorized probes, re-measure on the same workload, and keep rollback ready.

**Final principle:** whenever Linux host checks look "healthy" while a live process fails, ask first: **did these commands run inside the exact same network namespace and DNS/proxy/socket context as the failing process?** Verify the context and measurement boundaries first, then isolate the root cause and decide on changes.
