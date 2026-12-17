# Network, Port, and Device Limitations in Rootless Mode

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Running Rootless  
> **Topic:** Network, Port, and Device Limitations in Rootless Mode
>
> **Core Question:** Running containers without a root daemon on the host reduces risk, yet why might an application fail to bind port 80/443, struggle to observe the real client IP address, or be unable to use a GPU, FUSE, TUN, or host device that a rootful container previously accessed?

## 1. Learning Objectives

Rootless containers are an important option in container security: instead of letting the container daemon or management process run with root privileges on the host, the system leverages **user namespaces** and supporting helpers to operate under an unprivileged user. Lower host privileges can reduce the blast radius of certain daemon/runtime or application bugs.

In return, tasks normally performed by root — **administering host networking, binding certain ports, configuring packet filtering, creating devices, or accessing drivers and device nodes** — become more complex. Rootless also does not create an isolated kernel or block all misuse of provisioned credentials and data.

After this lesson, learners will be able to:

1. Distinguish **rootful daemons**, **rootless daemons**, **non-root containers**, **`userns-remap`**, and **Kubernetes user namespaces**.
2. Explain the role of **RootlessKit**, userspace networking solutions such as `slirp4netns`, and other alternatives depending on runtime/version.
3. Trace **egress** and **ingress/port publishing** traffic paths through a rootless network stack.
4. Analyze restrictions on binding **privileged ports 0–1023**, options such as reverse proxies, sysctls, or targeted capabilities, and their associated risks.
5. Explain why `--network host` in rootless may not match host networking on a rootful daemon.
6. Assess **client source IP** preservation, TCP/UDP, IPv6, DNS support, performance, and network visibility by backend.
7. Explain limitations of `--device`, file/ACL permissions, the cgroups device controller, LSMs, user namespaces, and drivers.
8. Evaluate special cases — **GPUs, `/dev/dri`, FUSE, TUN/TAP, KVM, USB** — without reflexively granting broad root privileges.
9. Practice measuring rootless status, testing high ports, namespaces, and device permissions via safe commands in a lab environment.
10. Design rootless deployments with network security, device authorization, runtime monitoring, and alternatives when a workload is incompatible.

This lesson connects to the broader goals of **DEVSECOPS_CONTAINER_SECURITY**: image/registry/SBOM security, Linux privilege restriction, secrets protection, Docker/Kubernetes policies, runtime monitoring, and incident response.

## 2. What Rootless Is — and What It Is Not

### 2.1. Four Concepts to Keep Separate

| Mechanism | Primary Change | What Is Not Automatically Guaranteed |
|---|---|---|
| **Non-root container** (`USER app`, `--user 10001`) | UID/GID of the **application process** inside the container | Daemon may still run as root on the host |
| **User namespace / `userns-remap`** | Maps UID/GID inside the container to different UID/GIDs on the host | A rootful daemon may still wield root privileges |
| **Rootless Docker Engine** | Daemon and containers operate under an unprivileged host user per the rootless model | Does not create a new kernel; API/socket still controls the user's assets |
| **Rootless Podman / equivalent tool** | Containers are created by a regular user without requiring a rootful daemon | Network/device capabilities and syntax may differ from Docker |

Dockerfile example:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["id"]
```

`USER app` is a good choice for reducing process privileges. However, **if an operator runs this image via a rootful Docker Engine**, the daemon does not become rootless. Conversely, a process may see UID 0 inside a rootless container's user namespace while mapping to an unprivileged UID on the host.

### 2.2. Why Does User ID Mapping Matter?

Illustrative example:

```text
Inside user namespace         On Linux host
UID 0                    -->   UID 1000 (owner of rootless daemon)
UID 1..N                 -->   allocated subordinate UID range
```

Exact mapping depends on `/etc/subuid`, `/etc/subgid`, runtime, and namespace type. The example merely illustrates the principle; not all environments map identically.

A task holding `CAP_NET_ADMIN` **inside a user namespace** can modify objects within network namespaces it is permitted to administer, yet **does not automatically hold `CAP_NET_ADMIN` in the host's initial user namespace**. This explains why rootless requires extra networking components instead of directly configuring host networking like a rootful daemon.

### 2.3. At Which Boundaries Is Defense Stronger?

Rootless lowers the privilege level of the daemon/container toward many host resources. However:

- Containers still share the host environment's Linux kernel.
- An application hit by RCE can still read secrets/volumes granted to that process.
- The rootless daemon's Docker API remains a **sensitive administrative interface** for that user's workloads.
- Kernel/runtime bugs and kernel-interface abuse paths can still exist.
- Outbound network connections can still use credentials/API tokens for lateral movement.

Therefore, combine non-root applications, minimal capabilities, NNP, seccomp, LSMs, secret scoping, network egress controls, and kernel/runtime patching.

## 3. Rootless Network Architecture and Why Helper Stacks Are Needed

### 3.1. Why Can't Rootless Automatically Create Host Bridges/NAT?

A rootful daemon can use host administrative privileges to create interfaces/bridges, configure iptables/nftables, and manage routing per runtime policy. A rootless user **does not by default** hold those rights in the host's network namespace.

Rootless implementations therefore typically create a **separate network namespace** and use userspace networking or dedicated components to bridge that namespace with the host network.

Examples in the rootless Docker ecosystem:

- **RootlessKit** handles namespace separation, port forwarding, and connecting to the host network via suitable mechanisms.
- **`slirp4netns`** is one option building a network stack/NAT in userspace.
- Some platforms/runtimes support other backends, such as **VPNKit** or **`pasta`**, depending on tool, version, configuration, and environment.

Do not write "every rootless container always uses slirp4netns": default backends and compatibility vary across distros, engine versions, or rootless runtimes. Verify the **actual configuration**.

### 3.2. Conceptual Egress Diagram

```mermaid
flowchart LR
    subgraph USER["Host user's rootless zone"]
        C["Process in container"]
        N["Network namespace / virtual interfaces"]
        U["Userspace networking: slirp4netns or another backend"]
        C --> N --> U
    end
    U --> H["Host network stack"]
    H --> FW["Firewall / routing / DNS / VPN"]
    FW --> EXT["Registry, API, or Internet"]
```

Depending on the backend, traffic may be forwarded/NATed through a userspace process. Because of that intermediary layer, **source address, route visibility, packet capture, and performance** may differ from rootful bridge networking.

### 3.3. Ingress: Port Mapping Does Not Mean Direct Host Port Binding by the Process

Example:

```bash
docker run --rm -p 127.0.0.1:18080:8080 \
  busybox:1.36 sh -c 'mkdir -p /tmp/site; printf "rootless lab\n" > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

From the application's viewpoint, the server listens on **port 8080 inside the container**. The rootless forwarding layer attempts to open **port 18080 on host loopback** and forward traffic into the container. The relationship between the two ports does not grant the internal server privileges to open low ports on the host.

This is a lab example; verify the engine is **rootless**, the image supports BusyBox's `httpd` applet, the port is free, and the port-forwarding backend supports the syntax.

### 3.4. Conceptual Ingress Diagram

```mermaid
flowchart LR
    CLIENT["Authorized client"] --> ADDRESS["Host interface / 127.0.0.1"]
    ADDRESS --> PORT["Rootless port forwarding process"]
    PORT --> NS["Rootless engine's network namespace"]
    NS --> APP["App in container: 8080"]
    POLICY["Host firewall + API gateway / reverse proxy"] -. "Restricts inbound path" .-> ADDRESS
```

**Verification point:** observe which process actually binds the host port, what bind address is used, and whether host firewalls/network ACLs block unauthorized sources. Do not assume every backend establishes the exact same NAT/routing path.

## 4. How Does Rootless Networking Differ from Rootful?

### 4.1. Practical Comparison Table

| Criterion | Rootful Bridge (Typical) | Rootless Networking (Typical) |
|---|---|---|
| Host bridge/route configuration | Daemon holds necessary host privileges | User normally cannot alter host bridges/firewalls directly |
| Port publishing | Engine configures NAT/port mapping per mode | RootlessKit or backend-supported port forwarding |
| Source IP seen inside container | Depends on bridge/NAT/proxy and path | May be altered by forwarding layer; driver-dependent |
| Host ports below 1024 | Daemon/rootful path normally holds required rights | May be blocked by privileged-port policy |
| Network performance | May use more direct kernel network paths | May add CPU/latency overhead from userspace forwarding |
| Protocols | TCP/UDP and other features per driver | Depends on rootless backend; test TCP, UDP, IPv6 separately |
| Host network mode | Can share real host network namespace on rootful Linux | Does not automatically equal real host network namespace |
| Host firewall | Governed by iptables/nftables and network topology | Still subject to host network controls, though inspection/rule paths may differ |
| Packet/interface inspection | Can inspect bridge/veth on host | Interfaces inside userspace namespaces may look different |
| Host privilege scope | Rootful daemon holds broad network privileges | Daemon/rootless processes carry reduced host privileges |

Cells describe **general tendencies**, not guarantees across every runtime. Features like IPv6, ICMP, source-IP preservation, UDP port forwarding, and host-network behavior require testing on the **exact engine/backend**.

### 4.2. "No Host Bridge" Does Not Mean "No Network"

A rootless container can reach the Internet, registries, internal APIs, and other services when networking is configured. Hence:

- Having no published ports **does not mean egress is blocked**.
- `EXPOSE 8080` in a Dockerfile does not open ingress by itself.
- `--network none` is one lab configuration leaving no standard network interfaces beyond loopback.
- A host firewall blocking inbound traffic does not automatically block outbound traffic.
- Rootless by itself does not provide Kubernetes NetworkPolicy.
- If a process holds an API token, outbound traffic can still exfiltrate data even without host root.

### 4.3. Docker Network Drivers Do Not Always Keep Identical Semantics

In rootless mode, a container may see different subnets/private IPs from the host's addresses. When routed through userspace NAT, container-to-container reachability, access to host services, multicast, IPv6, and network discovery depend on the runtime backend.

Do not migrate an application from rootful to rootless and assume:
- Hostnames/subnets/routes remain unchanged.
- Remote client source IPs still appear identically in access logs.
- `--network host` works identically to before.
- Network debugging via `tcpdump` on the host sees every packet the same way.
- All UDP/multicast use cases work unmodified.

These properties require application-level **regression tests**.

## 5. Privileged Ports 0–1023 and Why Rootless Commonly Fails

### 5.1. Linux Low-Port Policy

On traditional Linux, binding a TCP/UDP port **below 1024** is usually treated as a privileged operation unless kernel/namespace settings shift that threshold. Privilege evaluation depends on kernel/network namespaces, and rootless port forwarding must open a **host-side listening socket**.

Consequently, a command on a rootless engine like:

```bash
# FOR ANALYSIS ONLY; do not run blindly on production machines.
docker run -p 80:8080 some-web-image
```

can be rejected because the rootless forwarding process lacks permission to open **host port 80**. The error is not necessarily inside the container app; the internal server may listen on 8080 cleanly.

**Remember:** host port 80 and container port 8080 sit on two distinct boundaries.

### 5.2. Do Not Think "Root Inside the Container Will Bind Host Port 80"

UID 0 inside a user namespace does not automatically equal UID 0 on the host. A capability may apply inside the container's namespace while remaining invalid in the host network namespace. Therefore:

- `--user 0` inside the container does not fix rootless host-port denial.
- `--cap-add NET_BIND_SERVICE` on the container process does not automatically help the **external RootlessKit port forwarder** bind low host ports.
- `--privileged` on a rootless container does not make the daemon host-rootful and should not be used to fix port errors.

Identify **which process is calling `bind()`** on the host port; only by tracing that path can you fix the right component.

### 5.3. Design Options

| Solution | Model | Benefits | Trade-Offs / Risks |
|---|---|---|---|
| **Use high host ports (≥1024)** | `127.0.0.1:18080 → container:8080` | Avoids needing host rights to open low ports | Clients need a proxy or non-standard port |
| **Dedicated reverse proxy/ingress** | Trusted proxy binds 80/443 and forwards to high rootless port | Separates TLS/edge privileges from rootless app/daemon | Proxy is a privileged asset requiring hardening |
| **Adjust `net.ipv4.ip_unprivileged_port_start`** | Host policy lets regular users bind a wider port range | Can support rootless low ports directly | Widens bind rights for **many processes** within scope; needs change control |
| **Grant `CAP_NET_BIND_SERVICE` to RootlessKit binary** | File capability grants low-port bind rights to that specific executable | Narrows privileges compared to host-wide sysctl | Binary gains new privilege; package updates and file security need management |
| **Service/socket activation or gateway** | Authorized component opens port and forwards per policy | Separates responsibilities and logging | Depends on software support and deployment architecture |

**Recommendation for most web workloads:** have rootless containers/apps listen on **high ports**; use a platform-managed edge proxy/ingress to accept 80/443 and enforce TLS, authentication, rate limits, and logging.

### 5.4. Observe Current Policy Before Changing Anything

On a Linux lab host, inspect:

```bash
sysctl net.ipv4.ip_unprivileged_port_start
ss -ltnp
id
```

`net.ipv4.ip_unprivileged_port_start` defines the **lowest TCP/UDP port not requiring privileges** within the network namespace where the setting applies. Query from the **exact host/netns** relevant to the binding process. Some environments set values different from the historical default.

With appropriate tools and executables, an administrator can **inspect** file capabilities:

```bash
command -v rootlesskit
getcap /usr/bin/rootlesskit
```

`/usr/bin/rootlesskit` is an illustrative path; if `command -v` returns another path, inspect the real binary. Not every installation places RootlessKit directly at that path.

**Do not modify sysctls or run `setcap` during this lesson:** these are host privilege changes needing security review, binary path verification, package-upgrade tracking, and organizational approval.

### 5.5. Why Do the Two Low-Port Options Carry Different Risks?

Lowering the sysctl for unprivileged ports can allow **many users/processes** to open previously restricted ports across the affected namespace. Conversely, assigning capabilities to a specific helper concentrates the privilege on that executable; risk shifts to protecting the binary, restricting who can run it, and ensuring package upgrades do not silently strip or alter file capabilities.

There is no "privilege-free" shortcut. Any chosen approach must include:

1. Owner and approval for network exposure.
2. Host bind address and firewall/network ACLs.
3. File/service permissions for the proxy/helper.
4. TLS/certificate management.
5. Auditing, software versioning, and rollback plans.
6. Testing against port conflicts, crash/restart, IPv4, and IPv6.

## 6. Secure Port Publishing Strategies

### 6.1. Use Loopback for Development or Backends

Example:

```bash
docker run -d --rm --name rootless-http-lab \
  -p 127.0.0.1:18080:8080 \
  busybox:1.36 sh -c 'mkdir -p /tmp/site; echo hello-rootless > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

The app inside the container serves HTTP on 8080; clients on the lab host reach `http://127.0.0.1:18080`. Loopback helps avoid unintentionally exposing every host interface during testing.

Do not assume `127.0.0.1` behaves identically across all virtualization layers, proxies, or networking versions; verify which clients can actually connect in the target environment. A reverse proxy running on the host can reach this port when configured properly.

### 6.2. Publishing Intentionally to Admin/Public Interfaces

Illustrative forms:

```text
127.0.0.1:18080:8080  => requests binding to host loopback
0.0.0.0:18080:8080    => requests binding to all relevant IPv4 interfaces
18080:8080            => default bind per engine/network mode
```

**Do not switch to broad binds merely because curl from another machine failed.** Verify intended clients, firewalls, cloud security groups, and IPv6 behavior before opening interfaces.

### 6.3. Separating Functions with a Reverse Proxy

```mermaid
flowchart LR
    INTERNET["Internet client"] --> FW["Firewall / WAF / edge policy"]
    FW --> PROXY["Trusted proxy: TLS 443"]
    PROXY -->|"HTTP/mTLS via loopback or restricted network"| ROOTLESS["Rootless service: host port 18080"]
    ROOTLESS --> APP["App in container: port 8080"]
    API["Rootless Docker API socket"] -. "Never expose to reverse proxy or app" .-> ROOTLESS
```

Decisions required:

- Does the proxy authenticate clients/backends or only terminate TLS?
- How are user identities and real client IPs passed downstream?
- Can other clients reach the backend directly, or only the proxy?
- Trust `X-Forwarded-For`/`Forwarded` **only** when requests arrive from a **trusted proxy** with spoofing controls.
- Never pass the rootless daemon API socket into the app or proxy just because they share a user.

## 7. Source IP and Network Observability

### 7.1. Why Do Logs Show Unexpected IPs?

In some rootless port-forwarding drivers, connections are relayed/NATed by a userspace component. The application may see the proxy/forwarder's IP instead of the original client IP — for example, a loopback/private IP inside the namespace.

Observability and preservation of **real source IP** depend on:

- Rootless networking driver and port driver.
- Engine/runtime versions.
- TCP/UDP and forwarding mode.
- Proxies, load balancers, Docker Desktop/VM, and firewalls.
- IPv4/IPv6 connectivity and infrastructure NAT.

Certain RootlessKit/`slirp4netns` combinations offer port-driver modes that better preserve source IP, with compatibility/performance trade-offs; **never assume the active driver solely from the engine being rootless**.

### 7.2. Security Implications

- Access logs may **not reflect the real client IP**.
- Application-level rate limits keyed on remote IP may misfire.
- In-app IP allowlists may falsely block or falsely allow traffic.
- Intrusion detection using flow logs must account for where NAT/proxying occurs.
- Incident response must correlate **edge proxy, host forwarding, and application logs**.

**Never blindly trust client-supplied `X-Forwarded-For` headers.** Accept forwarded identity only from trusted proxies enforcing header stripping/normalization.

### 7.3. Proper Verification Method

A valid test:

1. Use **two clients at different authorized addresses** inside the lab network.
2. Have them call a non-sensitive test endpoint.
3. Record client source IP at the edge proxy, the rootless forwarding layer if telemetry exists, and inside the application.
4. Correlate by timestamp and request ID.
5. Conclude strictly for your **specific runtime/network/port driver/version**, not for every rootless setup.

Do not scan networks or stand up public endpoints solely for coursework.

## 8. DNS, Egress, UDP, IPv6, and ICMP

### 8.1. DNS Does Not Always Follow the Standard Host Path

The rootless network stack may supply a DNS resolver or forward queries based on host DNS and backend settings. Points to examine:

- What resolver config exists inside the network namespace?
- Can it reach internal VPN/split-DNS resolvers?
- How are search domains and service discovery handled?
- Is DNS traffic governed by egress policies?
- When the host changes VPNs or default routes, do the rootless daemon and apps need restarts/reconnects?

Verify via requests to **authorized** lab domains/endpoints, not merely by reading `/etc/resolv.conf`, which does not prove the entire DNS path works.

### 8.2. Outbound Does Not Imply Inbound

A container can resolve domains and send outbound HTTPS traffic while having zero published ports. Conversely, a published port does not prove outbound DNS/registry access works.

Separate the tests:

| Test | What Does It Verify? |
|---|---|
| DNS lookup inside container | Resolver path, search domains |
| HTTP/HTTPS to lab endpoint | TCP egress, proxy, TLS, and routing |
| UDP to lab service | Backend UDP forwarding/egress |
| Curl to published port from host | Loopback port forwarding and app |
| Curl from another authorized host | Firewall/source IP/bind interface |
| IPv6 endpoint test | IPv6 enablement and addressing/routing |
| ICMP/`ping` | ICMP sockets/capabilities/backend behavior; **does not replace TCP reachability** |

### 8.3. `ping` Is Not the Sole Connectivity Metric

Some rootless modes do not provide full ICMP raw socket capabilities, or require host sysctl/permission settings for `ping` to work as expected. Therefore:

- Failing `ping` **does not prove** HTTPS is broken.
- Working HTTPS **does not prove** raw sockets/ICMP are permitted.
- Never grant `CAP_NET_RAW` indiscriminately just so an app can `ping`.
- Test using the **actual business protocol** (HTTP, gRPC, DNS, UDP, etc.).

### 8.4. IPv6 Requires Separate Feature Testing

Rootless backends, port drivers, Docker Desktop/VMs, and network configs can vary on:

- Is an IPv6 address assigned inside the container?
- Is IPv6 egress routed/translated?
- Does port publishing bind an IPv6 listener or IPv4 only?
- Do DNS AAAA resolution and Happy Eyeballs work properly?
- Do firewall rules cover both IPv4 and IPv6?

Never state "rootless never supports IPv6" as a blanket rule, nor assume IPv6 is firewalled just because IPv4 is.

## 9. `--network host` in Rootless: Easy to Misunderstand

### 9.1. Host Network in Rootful

On traditional rootful Linux Docker Engine, `--network host` instructs the container to share the host's network namespace, allowing apps to bind directly on host interfaces subject to process rights and policies.

### 9.2. Rootless Has an Intermediate Network Namespace Layer

Some rootless Docker setups place the daemon/containers inside a network namespace managed by RootlessKit. In those setups, `--network host` may only use the **network namespace of the rootless engine/RootlessKit**, **not the initial host network namespace**.

Consequences:

- The container sees interfaces/routes distinct from the real host.
- A listener inside that namespace does not automatically appear on all real host interfaces.
- Host port mapping may still require separate forwarding.
- The word `host` in the flag **does not guarantee** rootful-equivalent network sharing.

**Accurate phrasing:** verify behavior on your **specific version/runtime**; never default to `--network host` to bypass rootless port-publishing errors.

### 9.3. Why Not Fix Errors with `--privileged`?

`--privileged` can relax certain restrictions within the runtime scope, yet **does not create host root privileges** for a rootless user. It also widens the workload's kernel/device exposure. Rather than "trying privileged to make it work", determine:

1. In which namespace is the listener binding?
2. Which host port is forwarded by which process?
3. Does the port sit below the privileged-port threshold?
4. Do firewall rules and IP bindings permit the intended clients?
5. Do the active network driver and port driver support the needed behavior?

## 10. Performance and Network Observability Limits

### 10.1. Network Emulation/Forwarding Has Overhead

Userspace networking paths can add context switches, data copies, or CPU load, producing different throughput/latency from a rootful bridge. Results depend on hardware, kernel, MTU, driver, packet sizes, connection count, and workload.

**Do not assert** "rootless is always N times slower". Benchmark on your exact workload and environment instead of dismissing rootless over a generic number.

### 10.2. Cases Requiring Thorough Testing

- High-throughput reverse proxies/gateways.
- Real-time UDP workloads or gaming/voice protocols.
- DNS proxies/recursive resolvers.
- High-rate short-lived connections or large keepalive pools.
- Multicast/broadcast discovery.
- IPv6-only or dual-stack setups.
- VPNs, transparent proxies, raw packets, and network appliances.
- Packet capture/IDS across namespaces.

### 10.3. Minimum Benchmark Data

A fair rootful vs. rootless comparison should keep consistent:

| Attribute | Must Keep Consistent |
|---|---|
| Image digest and application | Identical binary/config |
| Host/kernel/runtime | Record exact versions and network backend |
| CPU/RAM constraints | Identical resource allocation |
| Protocol/MTU | Matching TCP/UDP, IPv4/IPv6, and payload |
| Test location | Local loopback, LAN, or remote with latency |
| Concurrent clients | Connection count and duration |
| Metrics | Throughput, p50/p95/p99, CPU, packet loss |
| Security requirements | TLS, firewalls, and auth not disabled to inflate numbers |

**Never sacrifice network policies or rootless security purely for benchmark throughput**; weigh trade-offs against the threat model.

## 11. Host Devices: Why Can't Rootless Automatically "Open Every `/dev`"?

### 11.1. Device Nodes Are Real Host Resources

In Linux, files such as `/dev/null`, `/dev/fuse`, `/dev/net/tun`, `/dev/dri/renderD128`, `/dev/kvm`, `/dev/video0`, and `/dev/snd/*` can be **device nodes** pointing to kernel drivers or physical hardware.

Seeing a device node inside a container **does not automatically mean** it can be opened and used. The kernel also verifies:

- Ownership, permission bits, and ACLs on the host device node.
- UID/GID mapping across the user namespace.
- Cgroups device policies and delegation rights for device control.
- Linux capabilities within the relevant namespace.
- LSM (SELinux/AppArmor) and seccomp.
- Drivers/kernel modules, ioctls, and device-specific checks.
- Container runtime and device plugin/driver integration.

A rootless user lacking host root **cannot grant full host-device privileges merely via `--device` or `--privileged`**.

### 11.2. What `--device` Does and Does Not Do

Docker provides `--device HOST_PATH:CONTAINER_PATH` to expose devices into containers when permitted by runtime/host. In rootless mode:

- The host user must hold permissions on the device node.
- User namespace GID mapping or supplementary groups may need handling.
- Some runtime/kernel/cgroup combinations disallow device authorization patterns common in rootful mode.
- Runtime hooks, driver packages, or special setup may be required.
- On permission denied, **never** run `chmod 666` across host devices.

**Right mindset:** before asking "how do I enable `--device`?", ask "which trust boundary owns this device, does the workload genuinely need direct access, what least privilege does the host user hold, and how will access be audited?"

### 11.3. Device Cgroups Are Not DAC

In rootless mode, not every cgroup controller or device policy can be configured because an unprivileged user lacks host delegation. Meanwhile, **even when device cgroups permit access**, a process must still pass DAC/ACL/LSM checks and driver permissions.

| State | Likely Outcome |
|---|---|
| Host device visible, DAC denies | `EACCES` even though path exists |
| DAC allows, LSM denies | AVC/AppArmor denial or permission error |
| DAC/LSM allow, driver requires another capability | `EPERM` or ioctl failure |
| Runtime lacks device mapping/delegation support | Container creation failure |
| Device mapped cleanly, app incompatible with driver | Functional app failure, not necessarily a privilege error |
| Cgroup controller not delegated | Certain resource/device flags ignored or unapplied; verify |

Hence a `Permission denied` error alone never pinpoints the exact cause. Avoid prescribing `--privileged` for every case.

## 12. GPUs and Graphics Devices in Rootless Mode

### 12.1. Common Device Types

- **DRM/render nodes** such as `/dev/dri/renderD128` for graphics/video/compute workloads.
- **NVIDIA GPUs** and specialized device nodes, runtime hooks, container toolkits, drivers, and userspace libraries.
- Video capture/encode and specialized hardware accelerators.

Using devices in rootless requires verifying **host permissions**, available devices/drivers, runtime integration, and user/group mappings. Seeing a GPU in `lspci` does not mean a rootless container can use it.

### 12.2. Risks of Device Access

GPU/device access is not just a feature question. Driver interfaces can expose large kernel/ioctl attack surfaces, data inside GPU memory, or DoS/availability impacts on co-located workloads.

Rootless's risk reduction can erode if workflows demand:

- Overly broad device node grants.
- Adding processes to entire unneeded device groups.
- Disabling device isolation or SELinux/AppArmor globally.
- Using privileged helpers lacking authorization/auditing.

**Never prescribe `--privileged` and "nvidia no-cgroups" blindly** as a universal recipe. NVIDIA Container Toolkit compatibility with rootless and cgroups depends on version; certain configurations weaken isolation and require checking official driver/runtime docs and testing on a dedicated GPU node.

### 12.3. Safe Approach

1. Identify the exact device needed, e.g., a single render node rather than all of `/dev/dri`.
2. Inspect host device owner/group/ACL and rootless daemon user identity.
3. Verify runtime/driver compatibility, toolkits, and cgroup delegation.
4. Segregate GPU hosts/nodes with appropriate trust boundaries; never share across untrusted tenants without isolation.
5. Enforce quotas, monitoring, and driver/kernel patch policies.
6. Verify functionality in the lab; read permission/driver logs instead of guessing causes.
7. If incompatible with the threat model, use a controlled GPU service/VM/agent instead of giving containers broad host access.

## 13. FUSE, TUN/TAP, KVM, and Specialized Devices

### 13.1. FUSE: Userspace Filesystems vs. Host Filesystem Privileges

FUSE allows most filesystem logic to run in userspace via kernel interfaces like `/dev/fuse`. Some rootless runtimes can use **`fuse-overlayfs`** for storage when supported.

This **does not mean** every rootless container can:

- Mount arbitrary host filesystems.
- Create FUSE mounts with arbitrary flags.
- Access a `/dev/fuse` device node disallowed by the host.
- Bypass SELinux/AppArmor/namespace restrictions.

Distinguish **FUSE used by the engine's storage driver** from **FUSE exposed inside the application container** — these are two distinct needs with different privileges and risks.

### 13.2. TUN/TAP and VPN Applications

`/dev/net/tun` supports tunnel interfaces. Some VPN apps need:

- The device node present inside the container.
- Host permission to open it.
- `CAP_NET_ADMIN` in the appropriate network namespace to configure interfaces/routes.
- An environment supporting routing, packet forwarding, and userspace network backends.

If a VPN needs to modify routes **of the real host**, capabilities inside the container's user namespace are insufficient. You cannot use rootless as "a VPN with full host control" while keeping the original security goal intact.

### 13.3. KVM and Nested Virtualization

`/dev/kvm` exposes the KVM virtualization interface. A workload launching VMs/microVMs may require host device access and suitable kernel/hypervisor configs. It is a **privileged resource** needing a dedicated threat model.

With rootless Docker:

- Do not assume containers can use KVM by default.
- Permissions/LSM and driver behavior must be tested.
- Depends on CPU virtualization flags, host policies, and potentially additional sandbox boundaries.
- If a workload does not need KVM, **never mount `/dev/kvm`**.

### 13.4. USB, Cameras, Audio, and IoT Devices

Devices like `/dev/bus/usb`, `/dev/video*`, and `/dev/snd/*` often carry permissions tied to udev/logind-managed user groups/ACLs. Those permissions can shift on hot-plug or re-login; mapping them into rootless containers must account for identity, namespaces, and lifetime.

**Discouraged:**

- `chmod -R 777 /dev`.
- Adding all users to every device group.
- Mounting all of `/dev` into untrusted containers.
- Disabling LSMs to "avoid permission denied".
- Leaving unneeded device mounts in production deployments after debugging.

**Proper practice:** specify exact devices and least-privilege permissions, assign an owner, test on the target host/runtime, and document residual risks.

## 14. Rootless in Kubernetes Does Not Mean Non-Root Pod

### 14.1. Separating Application Rights from Node Runtime Rights

A Pod containing:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

…merely asks Kubernetes to run container processes as non-root. **Never infer** that kubelet, `containerd`, or `CRI-O` on the node runs under an unprivileged user.

Kubernetes uses CRI to coordinate container runtimes. Running **the entire node runtime rootless** is a host-architecture design with numerous dependencies, not something enabled by `runAsNonRoot` or `allowPrivilegeEscalation: false`.

### 14.2. Pod User Namespaces and Rootless Daemons Are Two Different Mechanisms

Some Kubernetes versions/platforms support **Pod user namespaces**, such as `hostUsers: false` when runtime, kernel, and feature support align. This changes UID/GID mapping between the Pod and host, **without making kubelet and the CRI daemon rootless**.

Before adopting, verify:

- Kubernetes version and feature support status in the cluster.
- Runtime/CRI and filesystem support for user namespaces/ID mapping.
- Compatibility with volume types, `fsGroup`, SELinux, and host resources.
- Whether admission/policies permit the setting.
- Compatibility constraints with networking, host namespaces, and devices.
- Which namespace processes actually run in and how UID/GID map to the host.

Do not insert `hostUsers: false` into all production manifests without verifying the platform. A Pod using user namespaces while still requesting devices or host networking requires separate evaluation.

### 14.3. Kubernetes `hostPort` Differs from `docker -p` on a Rootless Daemon

In Kubernetes, `hostPort` or Services of type `NodePort`/`LoadBalancer` are typically handled by CNI, `kube-proxy`, or the cluster dataplane under node privileges and network architecture. Thus, a rootless Docker failure binding port 80 does not prove **non-root Pods cannot serve HTTPS on port 443**.

Suitable model:

```text
Client TCP/443
    ↓
Load balancer / ingress controller (platform-managed)
    ↓
Kubernetes Service
    ↓
Unprivileged Pod app process, listening on 8080
```

The application process does not need to bind port 443 directly on the host. However, edge controllers/host agents become assets requiring API privilege checks, TLS hardening, credential protection, admission controls, and network segmentation.

### 14.4. Device Plugins and Node Agents

Kubernetes device plugins (GPUs, accelerators, networking devices) typically include a **node component with specialized operational privileges** to advertise/prepare devices for Pods. Granting devices to a Pod does not prove the Pod is rootless, nor does it mean the plugin holds least privilege.

Evaluate:

1. With what privileges does the device plugin/driver run on the node?
2. Which Pods are allowed to request device resources?
3. Do driver/ioctl and memory isolation fit the trust boundary?
4. Do Kubernetes admission/RBAC and quotas restrict who can deploy them?
5. Can dedicated node pools, sandboxes, or cloud services replace attaching host devices?

## 15. Architectural Patterns When Rootless Must Serve Real Applications

### 15.1. Web Service: Reverse Proxy and High Ports

A typical deployment:

| Component | Privilege Scope | Interface |
|---|---|---|
| Hardened reverse proxy/ingress | Authorized to serve 443, manage TLS and logs | Public or admin network per design |
| Host firewall/network ACL | Restricts sources and destinations | Blocks backend port from unneeded sources |
| Rootless app backend | Rootless user UID, no host privileges needed | High port like 18080 via loopback |
| App process | Non-root and minimal capabilities | Port 8080 inside container |
| Rootless daemon API | Protected user Unix socket | Excluded from app/proxy |
| Registry/secrets | Narrow pull tokens, scoped runtime secrets | No registry admin tokens baked into images |

Benefit: the app needs no privileges to bind low ports. The proxy itself must still be hardened, since proxy flaws or ingress misconfigurations can impact public exposure.

### 15.2. Batch Job: Do Not Publish Ports If Unneeded

Many batch workloads need no inbound connections. With rootless:

- Publish no ports.
- Restrict network egress per policy.
- Mount inputs read-only and outputs via narrowly scoped paths.
- Never pass the rootless Docker socket into the job.
- Use unprivileged user, `no-new-privileges`, seccomp/LSM, and supported resource limits.

**Reducing network surface** typically delivers stronger security value than trying to replicate every rootful network feature in rootless mode.

### 15.3. Hardware-Accelerated Workloads

For video encoding, AI inference, cameras, or USB:

1. Document exact required resources/devices.
2. Confirm driver and runtime version support rootless.
3. Segregate hosts/nodes by trust level and asset sensitivity.
4. Expose only exact needed device nodes or device resources.
5. Maintain managed group/ACL/udev policies; avoid host-wide permissions.
6. Account for device path changes across reboots/hotplugs.
7. Test kernel driver updates and rollbacks before production.

If a driver only works by granting overly broad host privileges, **document rootless's limitation for that workload**. Choose dedicated VMs/nodes or a policy-enforced intermediary service rather than assuming every workload suits a single rootless daemon.

## 16. Rootless Network Troubleshooting Workflow

### 16.1. Categorize Before Changing Privileges

When someone reports "rootless container has no network", do not open port 80, enable host networking, or disable the firewall right away. Categorize:

- Is the Docker/rootless daemon down?
- Did the container fail to create a network namespace?
- Is the network backend missing its executable/config?
- Does the container have DNS without egress routing?
- Does egress work while inbound port forwarding fails?
- Did the kernel reject binding a low host port?
- Is the host port already taken by another process?
- Does a firewall/proxy reject the source?
- Is source IP or a UDP/IPv6 feature unsupported by the backend?
- Is the container app listening on the wrong interface/port?
- Is the Docker context pointing to a different engine than assumed?

### 16.2. Decision Tree

```mermaid
flowchart TD
    A["Network error when moving workload to rootless"] --> B["Verify actual Docker context and rootless daemon"]
    B --> C{"Is the app running inside the container?"}
    C -->|"No"| D["Check image, rootless runtime, logs, namespaces"]
    C -->|"Yes"| E{"Egress or ingress failure?"}
    E -->|"Egress"| F["DNS, route, proxy/VPN, backend, TCP/UDP/IPv6 protocol"]
    E -->|"Ingress"| G["Container listener, published port, host bind address"]
    G --> H{"Host port < 1024?"}
    H -->|"Yes"| I["Review privilege threshold, proxy/high port, or exception"]
    H -->|"No"| J["Port conflict, forwarding process, firewall, and network path"]
    F --> K["Retest end-to-end business flow"]
    I --> K
    J --> K
    D --> K
```

### 16.3. Symptoms, Hypotheses, and Verification

| Symptom | Hypothesis to Check | Suitable Evidence |
|---|---|---|
| `bind: permission denied` publishing 80 | Host-side port forwarder lacks privileged port rights | Rootless status, sysctl, and port driver logs |
| `address already in use` | Host port occupied, not necessarily a privilege issue | `ss -ltnp`, container mappings, process owner |
| Host curl to high port fails | App not listening, missing mapping, or firewall | `docker ps`, logs, inspect, `ss` |
| Local curl succeeds, remote client fails | Loopback bind, host firewall, or network path | Listening address, ACL, and client reachability |
| App logs always show proxy IP | Forwarding/NAT alters source address | Proxy logs, request ID, and driver config |
| DNS fails while TCP to lab IP works | Resolver/VPN/split-DNS | Resolver config, DNS test, network backend |
| App UDP fails while HTTP works | UDP path/driver/policy differs from TCP | UDP test against authorized service |
| Ping fails while HTTPS works | ICMP/raw socket capability differs from TCP | Protocol-specific test |
| `--network host` misses host interfaces | RootlessKit namespace differs from real host | `/proc/self/ns/net`, route/interface inspection |
| Container misses GPU device | Missing mapping/host permissions/driver/plugin | Device metadata, runtime logs, driver compatibility |

### 16.4. Check the Application Before Blaming Rootless

Sometimes the issue is simple: the server listens only on `127.0.0.1:8080` **inside the container** instead of an address reachable across the container's network namespace. Rootless forwarding cannot reach an app not listening on the right interface/path for the backend.

When running an HTTP server inside a container, verify:

- The server listens on `0.0.0.0:8080` or the proper in-container address if reached from outside the namespace.
- Host:container port mapping is correct.
- No port conflict exists.
- App health/readiness checks pass.
- Upstream proxy and headers are configured properly.
- No confusion between the Docker CLI client host and Docker daemon host.

## 17. Rootless Device Troubleshooting Workflow

### 17.1. Start by Asking "Which Device, Which Permission?"

```mermaid
flowchart TD
    A["Rootless app cannot open device"] --> B["Verify /dev path on daemon host"]
    B --> C["Verify device and driver work on host"]
    C --> D["Inspect device owner/group/ACL and UID/GID mapping"]
    D --> E["Inspect runtime mapping/driver/device plugin"]
    E --> F["Inspect cgroup delegation, capabilities, seccomp, LSM"]
    F --> G{"Can least privilege be granted while preserving isolation?"}
    G -->|"Yes"| H["Test in lab granting exact device only; re-measure"]
    G -->|"No"| I["Dedicated node / VM / managed device service or redesign"]
```

### 17.2. Distinguishing Error Messages

| Error / Behavior | Possible Explanation | Do Not Rush To |
|---|---|---|
| `No such file or directory` | Device node unmapped or absent on host | Create arbitrary devices or mount all of `/dev` |
| `Permission denied` | DAC/ACL/LSM or user ID mapping | `chmod 666` or disable SELinux |
| `Operation not permitted` | Capability/cgroup/driver/ioctl disallowed | Run `--privileged` broadly |
| Device path shifts after hotplug | udev or device replacement | Hardcode an un-managed path without lifecycle |
| Container starts yet driver fails to load | Runtime toolkit/host driver version mismatch | Conclude rootless never supports GPUs |
| One user group works, another fails | Host group/ACL, userns GID mapping, or session ACL | Add every user to device groups |

### 17.3. Minimum Evidence

- Rootless daemon user/UID/GID.
- Device path, ownership, mode, and ACLs on the **actual host**.
- `/proc/self/uid_map` and `gid_map` of the target process.
- Device mappings configured in Docker/container runtime.
- Kernel driver and matching userspace library versions.
- SELinux/AppArmor audit logs, seccomp status, and cgroup delegation.
- Results of functional tests using dummy data in the lab.

This inspection requires appropriate access and skills. **Reading ACLs does not grant extra privileges to processes**; if lacking permission to gather evidence, report `UNKNOWN` rather than granting arbitrary privileges.

## 18. Protecting the Rootless Docker API and User Environment

### 18.1. Rootless Daemons Still Wield Administrative Power

A rootless Docker daemon usually listens on a Unix socket in the user's `XDG_RUNTIME_DIR` (e.g., `/run/user/<uid>/docker.sock`). The user can control containers and data within their daemon's scope.

Risks if the socket is shared:

- Untrusted workloads/agents can create or alter other containers in the same daemon.
- The user's secrets and volumes are exposed under daemon privileges.
- Registry credentials can be abused.
- Runners sharing the user can interfere with one another.

Therefore, **never mount the rootless socket into containers merely because it is not a rootful socket**. Smaller privileges **do not mean negligible privileges**.

### 18.2. User Services, Runtime Directories, and Login Sessions

With rootless Docker running under a user systemd service on certain distros:

- The service may be managed via `systemctl --user`.
- The runtime socket typically lives in the user's runtime directory.
- Keeping the daemon alive after logout may depend on user service/lingering configuration.
- Startup and log paths may differ from rootful system services.
- Some environments do not use systemd user services.

**Observation-only** example:

```bash
systemctl --user status docker --no-pager
docker context ls
docker info --format '{{json .SecurityOptions}}'
```

If `systemctl --user` fails, do not enable lingering or alter user services in production just to match an example; verify the actual process manager and runbook.

### 18.3. Do Not Grant Broad Host Privileges to "Compensate" for Rootless

Anti-patterns to avoid:

- Exposing the rootless daemon API over unauthenticated TCP.
- Lowering host privileged-port sysctls globally just to avoid configuring a reverse proxy.
- Assigning file capabilities to unmanaged/unprotected executables.
- World-writable device nodes or sockets.
- Using `--privileged` and mounting all of `/dev`.
- Disabling seccomp/LSMs or host firewalls during troubleshooting.
- Adding the rootless user to unrelated privileged host groups.

Rootless protects primarily by **keeping privilege paths from user to host narrow**. Every time host privileges are opened for workload compatibility, treat it as a threat-model change.

## 19. Lab 1 — Verifying Whether Docker Engine Is Genuinely Rootless

### 19.1. Prerequisites

A Linux lab machine with **rootless Docker Engine** or a pre-managed rootless lab environment; no need to self-install or alter the OS. If only rootful Docker exists, you may perform the **observation steps**, yet **do not conclude the result is rootless** and do not proceed with measurements designed specifically for rootless.

Do not read unauthorized config files, modify Docker sockets, or open TCP APIs.

### 19.2. Gathering Information

```bash
docker context ls
docker context show
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
id
command -v rootlesskit
```

If the service uses the systemd user manager:

```bash
systemctl --user status docker --no-pager
```

### 19.3. Interpretation

| Evidence | Question |
|---|---|
| Docker context/endpoint | Which daemon is the CLI talking to? |
| `SecurityOptions` | Does the server report a `rootless` indicator? |
| Client/server version | Did you distinguish Docker CLI version from Engine server version? |
| `id` | Is the client shell user the user running the daemon? |
| `rootlesskit` executable | Is the binary available; **insufficient** alone to conclude the daemon uses it |
| User service | Is the daemon managed by systemd user or another runtime? |

**Important:** Docker Desktop or remote contexts can connect to a Linux daemon on a different host from your shell. When concluding, verify the **daemon host**, not just whether `rootlesskit` exists on the client machine.

**Success criterion:** explain at least two pieces of evidence supporting rootless and one limitation of the measurement.

## 20. Lab 2 — Publishing HTTP on a High Port Without Root

### 20.1. Preparation

Use rootless Docker Engine on a **lab machine**, with host port 18080 unused and the BusyBox image available. Bind loopback only; do not alter host firewalls or admin config.

### 20.2. Launching the Container

```bash
docker run -d --rm \
  --name rootless-port-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -p 127.0.0.1:18080:8080 \
  busybox:1.36 \
  sh -c 'mkdir -p /tmp/site; echo rootless-hello > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

This example uses BusyBox's `httpd` applet; if your image/build omits that applet, the container may exit — record image compatibility rather than blaming rootless networking.

### 20.3. Observing Results

```bash
docker ps --filter name=rootless-port-lab
docker port rootless-port-lab
docker logs rootless-port-lab
curl -fsS http://127.0.0.1:18080/
ss -ltnp
```

A successful request returns `rootless-hello`; results depend on the container running, an active network backend, and an unbound port. With a remote Docker context, `curl` on a local laptop **will not reach the remote daemon host's loopback**. Test on the actual daemon host, or over an authorized SSH tunnel.

### 20.4. Interpretation

- Port **8080** is where the app listens inside the container.
- Port **18080** is the host-side published port.
- `127.0.0.1` restricts the bind scope per engine/backend behavior.
- No step requires a host process to bind port 80.
- `CapEff` and `NoNewPrivs` are a separate layer from port-forwarding capability.

### 20.5. Cleanup

```bash
docker stop rootless-port-lab
```

If the container already exited, the command may report not found; no need to recreate just to clean up. Avoid `docker system prune` commands since they can wipe other lab assets.

## 21. Lab 3 — Analyzing Privileged Ports Without Changing Host Privileges

### 21.1. Reading Port Policies

On the verified rootless **Linux daemon host**:

```bash
sysctl net.ipv4.ip_unprivileged_port_start
ss -ltnp
command -v rootlesskit
```

Depending on platform, the sysctl, tool, or `rootlesskit` may not sit at a predictable path. Record `N/A` or `UNKNOWN` where appropriate.

If `getcap` and the confirmed RootlessKit binary path are available, inspect file capabilities read-only:

```bash
# /usr/bin/rootlesskit is illustrative; replace with actual executable path.
getcap /usr/bin/rootlesskit
```

Never run `setcap` or `sysctl -w` in this lab.

### 21.2. Analyzing Three Options

Suppose the team wants to expose public HTTPS on 443:

| Option | Who Binds Host 443? | Changes Requiring Approval |
|---|---|---|
| Managed reverse proxy/ingress at host/edge | Platform-managed proxy | TLS/certs, ACLs, firewalls, upstream |
| Adjust unprivileged port threshold on host/netns | Rootless port forwarder after policy change | Sysctl policy, impact across users/processes |
| Grant bind capability to RootlessKit helper | Executable/helper holds file capability | Binary permissions, package updates, privilege review |

This exercise asks you to compare **risk and rollback** for each option without actually opening port 443.

### 21.3. Questions

1. If the app inside the container runs as UID 0, can the host-side helper automatically bind 443? **Not by default.**
2. Why does `--cap-add NET_BIND_SERVICE` on the container not necessarily solve the external helper?
3. Why can a sysctl change affect **multiple processes** beyond this single app?
4. What evidence distinguishes a low port blocked by policy from a port conflict?

## 22. Lab 4 — Distinguishing Network Namespaces and Egress Capability

### 22.1. Command in a Container with Default Networking

Run on the rootless Docker **lab**:

```bash
docker run --rm busybox:1.36 sh -c \
  'echo default-network; ip addr; ip route; cat /proc/self/net/route'
```

`ip` applet or `/proc` output formatting may vary by image/kernel. Do not scan networks; the command only reads interfaces/routes inside the container.

### 22.2. Comparing with `network none`

```bash
docker run --rm --network none busybox:1.36 sh -c \
  'echo no-network; ip addr; ip route; cat /proc/self/net/route'
```

Observe and explain:

- Which network namespace has interfaces beyond loopback?
- Is there a default route?
- Can Internet access be inferred solely from a route? **No** — firewalls/DNS/proxies still matter.
- Can a `--network none` container perform normal HTTP egress? It lacks standard network interfaces to reach outside in standard setups, barring specially provisioned channels.
- Does having a default route prove an ingress port is published? No.

### 22.3. Do Not Use Host Networking to "Fix" Tests

If comparing `--network host`, do so strictly in an authorized lab and **never use the result to claim** the rootless container entered the initial host network namespace.

A rigorous comparison must inspect actual namespace handles/processes:

```bash
readlink /proc/self/ns/net
```

On a suitable Docker host with appropriate permissions, also inspect the daemon/helper process's namespace and compare against the host's; never assume they match simply because the CLI flag contains the word `host`.

## 23. Lab 5 — Inventorying Devices and Access Permissions Without Mapping Devices

### 23.1. Prerequisites

Run read-only commands on a Linux lab host; **never use `--device`, `--privileged`, `sudo chmod`, or edit udev rules**.

```bash
id
ls -l /dev/null /dev/zero /dev/urandom
ls -l /dev/fuse /dev/net/tun
ls -ld /dev/dri
ls -l /dev/dri
ls -l /dev/kvm
```

Some paths not existing is normal: the host lacks a GPU, TUN, or corresponding virtualization hardware. Record absences; never create device nodes for the exercise.

### 23.2. Assessment Table

| Device | Host Path Exists? | Owner/Group/ACL | Business Purpose | Rootless Risks |
|---|---|---|---|---|
| `/dev/null` | Per host | Usually broadly permitted | Basic system/app I/O | Low, still verify image |
| `/dev/fuse` | Kernel/distro dependent | Policy dependent | FUSE filesystems | Mount/LSM/userns/driver constraints |
| `/dev/net/tun` | Host dependent | Policy dependent | Tunnel interfaces | `NET_ADMIN` in right namespace, host route access |
| `/dev/dri/renderD128` | GPU dependent | Often group/ACL protected | Rendering/compute | Driver/ioctl/GPU isolation |
| `/dev/kvm` | Host dependent | Often group/ACL protected | Virtualization | Kernel virtualization attack surface |

Entries in the table are **illustrative prompts**, not replacements for actual host measurements.

### 23.3. Questions

1. Does a device node existing prove a rootless container is allowed to use it?
2. Why can UID/GID mapping cause permissions inside the container to differ from the host?
3. Why is mounting all of `/dev` into a web container an anti-pattern?
4. If an application only needs GPU compute, what must you ask about drivers/runtimes/device plugins before granting access?
5. If least-privilege access cannot be achieved, what suitable node/VM/service alternatives exist?

## 24. Lab 6 — Designing Alternatives for Incompatible Workloads

### 24.1. Scenario A — Web API Requiring TLS on 443

**Requirement:** service must serve public HTTPS, Docker Engine runs rootless under a managed account, and the app listens on 8080.

Preferred design:

1. Run the rootless container publishing on a **high port** bound to loopback/an appropriate backend interface.
2. Place a platform-managed reverse proxy/ingress in front to serve 443.
3. Permit only the proxy to reach the backend; avoid unnecessary backend exposure.
4. Keep TLS keys in a secret store or authorized path, never baked into images.
5. Monitor access logs, request IDs, latency, and forwarded headers.
6. Never expose the Docker socket to the proxy or app.
7. Verify real source IP and IPv4/IPv6 behavior per backend.

### 24.2. Scenario B — Job Requiring a GPU

**Requirement:** process data using a GPU on a node shared with other workloads.

Questions to resolve:

- Are the driver and toolkit vendor-certified for rootless/your version?
- Can exact render/device resources be granted via ACL/driver rather than all of `/dev`?
- Does the container require kernel capabilities? If so, in which user namespace?
- Do data privacy and GPU memory isolation satisfy the tenant trust boundary?
- Is a dedicated GPU node or managed GPU service required?
- How will device usage be audited and access revoked when the job finishes?

### 24.3. Scenario C — VPN Needing to Alter Host Routes

**Requirement:** rootless container runs a VPN intending to configure routes in the **initial host network namespace**.

Key finding: a rootless container does not hold host-route modification rights by default, even though it may create tunnels/interfaces inside an appropriate namespace if granted device/capability access and driver support.

Safer alternative per requirements: operate the VPN in a **managed host/network control plane** with dedicated privileges, then expose needed network policies/interfaces to the workload. Never grant `--privileged` to an app merely to edit host routes.

### 24.4. Submission

For each scenario, document:

| Attribute | Required Details |
|---|---|
| Functional requirement | Which port/network/device is truly required |
| Threat boundary | Who can access/control the resource |
| Rootless constraint | Which permission/kernel/backend limits apply |
| Proposed architecture | Appropriate proxy, volume/device/service/node pool |
| Compensating controls | IAM, firewall, LSM, ACL, auditing, sandbox |
| Validation | Functional tests, permission negative tests, logs |
| Residual risk | What remains unmitigated |
| Owner and rollback | Who deploys and how to revert |

## 25. Threat Model and Control Prioritization

### 25.1. Risk Paths That Do Not Vanish with Rootless

| Risk Path | What Does Rootless Reduce? | Controls Still Required |
|---|---|---|
| App RCE → read Secret volume | Does not block data the user is permitted to read | Least-privilege secrets, mount scoping, rotation |
| Client → Docker API socket | Reduces daemon host privileges relative to rootful | Unix socket permissions, API authorization, auditing |
| App → kernel vulnerability | Changes privilege preconditions; does not create a new kernel | Kernel patching, seccomp, LSM, sandboxing if needed |
| Public ingress → workload | Does not automatically provide WAF/TLS/auth | Reverse proxy, network ACL, mTLS, monitoring |
| Outbound → API/cloud resources | Does not restrict credentials/API verbs | Egress policy, workload identity, RBAC/IAM |
| GPU/device misuse | Reduces host privilege grants depending on model | Device permissions, driver hardening, node isolation |
| CPU/memory/port DoS | Does not automatically cap all resources | Delegated cgroups, quotas, telemetry |
| Supply-chain compromise | Does not verify image/digest trust | Image scanning, SBOM, provenance, registry permissions |

### 25.2. Prioritizing by Function and Assets

A web service using no host devices can usually run rootless with a high port and reverse proxy. A workload attempting direct manipulation of host networking/GPUs/USB demands a thorough threat model. Categorize:

1. **Easy to run rootless:** web backends, batch jobs, file processing needing no host privileges.
2. **Requires network testing:** gateways, UDP-heavy apps, VPNs, network appliances, high-throughput services.
3. **Requires device testing:** GPUs, FUSE apps, video capture, KVM/USB.
4. **Needs stronger isolation or redesign:** untrusted code wanting full host devices, different-trust-level tenants sharing drivers/daemons, workloads requiring host-root networking.

Never declare "cannot run rootless" simply over port 80; equally, never force rootless if doing so forces opening wholesale host privileges that defeat the original security goal.

## 26. Production Readiness Checks

### 26.1. Network Readiness

| Control | Required Evidence |
|---|---|
| Rootless genuinely enabled | Daemon security options, user service/runtime state |
| Backend/driver identified | Runtime networking and port driver version/config |
| Ingress bound to intended interface | Host listeners, port mappings, firewall/network ACLs |
| Privileged-port design | Reverse proxy or approved exception |
| TLS/AuthN/AuthZ | Proxy/ingress and backend identity policies |
| Source IP | Source IP/forwarded header tests at exact layers |
| DNS/egress | Reachability to allowed registries/internal APIs; unneeded destinations blocked |
| UDP/IPv6 | Tests matching actual application protocols |
| Runtime performance | Measured workload latency/throughput/CPU |
| Availability | Health checks, restart/user-service lifecycle, port conflict checks |

### 26.2. Device Readiness

| Control | Required Evidence |
|---|---|
| Needed devices identified | Explicit resource requirement |
| Suitable host permissions | UID/GID mapping, ACLs, udev lifecycle |
| Runtime/driver support | Vendor compatibility, kernel/modules, toolkit version |
| Privileges not overly broad | Device paths, groups, LSM, seccomp/capabilities |
| Cgroup delegation | Which controllers enforce under rootless |
| Multi-tenant safety | Node segregation or sandbox if required |
| Monitoring | Device utilization, errors, workload attribution |
| Recovery | Driver/runtime rollback, node replacement |

### 26.3. Daemon API and Supply-Chain Governance

- Rootless socket is never world-writable and never passed into apps needlessly.
- Users/CI jobs are separated by trust boundaries and credentials.
- Images come from approved registries and are digest-pinned per policy.
- Build secrets, SBOMs, CVE scanning, and artifact provenance are controlled.
- Rootless daemon/user service and host kernel/runtime follow a patch lifecycle.
- Logs and incident runbooks identify container ID, image digest, endpoint, network backend, and devices.
- Exceptions for privileged ports/sysctls/devices have owners, expiry dates, and security reviews.

## 27. Monitoring, Alerting, and Incident Response

### 27.1. Operational/Security Signals to Watch

| Signal | Source | Causes to Distinguish |
|---|---|---|
| Rootless port-forward process unexpectedly listens broadly | `ss`, daemon events, host audits | Valid deploy vs. configuration drift |
| Rootless socket shared with more users/workloads | File permissions, mounts, process audits | Exception vs. API misuse risk |
| High-port backend suddenly exposed publicly | Firewall/proxy configs, network tests | Reverse proxy change vs. bind mistake |
| Source IP/app logs change after driver upgrade | Access logs, runtime config, release diffs | Changed forwarding path |
| DNS/UDP/IPv6 failures after VPN/host network update | App/network telemetry | Routes, resolvers, backend compatibility |
| Widened device permissions | udev/ACL audits, config drift | Unapproved workaround |
| Container requests `--privileged` or broad `/dev` mount | Runtime/admission/config reviews | New requirement vs. regression |
| GPU/driver crash, device DoS | Host/driver logs, resource metrics | Compatibility, workload bug, or abuse |
| Host port threshold sysctl or RootlessKit file capabilities modified | Config audits, binary inventory | Approved host privilege change or not |
| Runtime/kernel/security policy unexpectedly disabled | Host audits, patch/config tools | Temporary fix vs. sign of compromise |

### 27.2. Response Workflow by Risk Type

```mermaid
flowchart TD
    A["Rootless network/device alert"] --> B["Identify daemon user, host, image digest, runtime, and timestamp"]
    B --> C["Collect logs, listeners, network driver, device ACL/LSM, and API activity"]
    C --> D{"Signs of compromise or merely compatibility?"}
    D -->|"Compatibility"| E["Review functional need, apply minimal fix in lab"]
    D -->|"Suspected compromise"| F["Isolate workload/host per IR runbook, preserve evidence"]
    F --> G["Inspect secrets, rootless socket, host user data, registry, and network egress"]
    E --> H["Regression tests and least-privilege validation"]
    G --> I["Revoke credentials, patch root cause, restore trusted state"]
    I --> H
    H --> J["Record exception, owner, monitoring, and follow-up"]
```

If kernel/host compromise is suspected, never treat a rootless daemon as proof the node remains trustworthy. Inspect off-node evidence and consider replacing the host and rotating credentials commensurate with actual suspicion.

### 27.3. What Should an Incident Record Contain?

```text
Asset/daemon host:       <asset id>
Rootless daemon owner:   <user principal, not secret>
Docker context:          <context type>
Runtime/backend:         <versions and network/port drivers>
Container/Image digest:  <IDs, digest>
Network issue:           <ingress/egress/UDP/DNS/IPv6/source IP>
Host port and bind IP:   <port and interface>
Device issue:            <path/driver/permissions, if relevant>
Linux namespace:         <which namespace was observed>
Observed event/time:     <UTC timestamp>
Expected behavior:       <approved requirement>
Identity and secrets:    <redacted references only>
Evidence:                <logs, audit, command outputs>
Hypothesis:              <what is not yet proved>
Fix/revalidation:        <test and result>
Owner/exceptions:        <approvals and expiry>
```

Never place private keys, registry credentials, or raw secrets into case reports.

## 28. Common Pitfalls and Misconceptions

| Incomplete/Incorrect Statement | Accurate Interpretation |
|---|---|
| "Dockerfile `USER app` means rootless Docker is in use." | Non-root app does not prove a rootless daemon. |
| "Rootless has its own kernel." | Traditional Linux containers still share the daemon host's kernel. |
| "Root inside a container can bind any host port." | Host-side forwarding requires rights per host/netns policy; userns root differs from host root. |
| "`--cap-add NET_BIND_SERVICE` always fixes `-p 80`." | Capabilities inside the container do not automatically apply to the RootlessKit port forwarder. |
| "Having port 8080 in the image automatically publishes 8080." | `EXPOSE` is metadata; ingress requires runtime port mapping. |
| "Rootless has no networking." | Rootless usually supports egress/port forwarding via backends, with specific limits. |
| "Not publishing ports means zero exfiltration risk." | Egress may still operate; policies/credential controls remain needed. |
| "Rootless is always N times slower." | Performance depends on backend, kernel, workload, and measurement methodology. |
| "Source IP in app logs is always the real client IP." | Port forwarding/proxies/NAT can rewrite source IP; verify empirically. |
| "Rootless `--network host` equals the initial host network namespace." | In some setups it uses only the rootless engine/RootlessKit network namespace. |
| "Failing `ping` means HTTPS is broken." | ICMP capability differs from TCP reachability. |
| "Seeing no IPv6 means rootless never supports IPv6." | Depends on backend/version/config; test separately. |
| "`--device` automatically authorizes opening any host device." | Still subject to DAC, ACLs, userns, LSM, cgroups, and drivers. |
| "Rootless `--privileged` makes the container host root." | No; it can widen runtime-scoped rights without granting host root. |
| "GPU support only requires seeing the device in the container." | Requires host drivers/toolkits/ACLs/mappings and functional tests. |
| "Working rootless FUSE storage driver means any FUSE app inside the container works." | Engine storage driver and app-level device access are distinct paths. |
| "`CAP_NET_ADMIN` inside a container can alter host routes." | Capability is scoped to its namespace and other conditions. |
| "Enabling rootless removes the need to protect the API socket." | The socket still manages workloads/data belonging to the daemon user. |
| "Kubernetes `runAsNonRoot` makes the node runtime rootless." | It controls only Pod process identity; the node runtime is a separate layer. |
| "If rootless doesn't work, the only alternative is rootful privileged." | Reverse proxies, segregated nodes, device services, or architectural redesign remain options. |

## 29. Self-Assessment Checklist

Check items only when you can **explain them using mechanisms and real evidence**:

- [ ] I distinguish non-root containers, `userns-remap`, and rootless daemons.
- [ ] I know a rootless user namespace does not automatically grant `CAP_NET_ADMIN`/host root.
- [ ] I can describe egress and ingress through a rootless networking backend.
- [ ] I know RootlessKit/`slirp4netns` are configuration/version-dependent components.
- [ ] I understand host port and container port are two distinct boundaries.
- [ ] I can explain why host ports below 1024 may be denied.
- [ ] I can name three safe options to serve ports 80/443.
- [ ] I know why changing host sysctls or granting file capabilities requires review.
- [ ] I avoid `--privileged` or host network mode as reflex fixes for port errors.
- [ ] I can verify high-port loopback publishing in a rootless Docker lab.
- [ ] I know how to verify source IP / forwarded headers.
- [ ] I distinguish DNS, egress, ingress, UDP, IPv6, and ICMP failures.
- [ ] I know how to inspect interfaces/routes inside a container's namespace.
- [ ] I know host devices require DAC/ACL/LSM/cgroups/drivers beyond `--device`.
- [ ] I can analyze GPU, FUSE, TUN, and KVM scenarios in rootless mode.
- [ ] I never make device nodes or daemon sockets world-writable.
- [ ] I distinguish Kubernetes non-root Pods from rootless node runtimes.
- [ ] I can document threat models and residual risks when adding hardware exceptions.
- [ ] I know how to gather evidence for network/device issues without causing outages.
- [ ] I connect rootless to image provenance, secrets, RBAC/IAM, and runtime monitoring.
- [ ] I completed at least two labs, including read steps, outputs, interpretation, and test limitations.

## 30. Review Questions with Short Answers

1. **How does Rootless Docker differ from `USER app`?** Rootless reduces daemon/runtime privileges against the host; `USER app` sets only the application process identity.
2. **Does rootless isolate the kernel?** Not for traditional Linux containers; they still share the daemon host's kernel.
3. **Why does rootless typically need RootlessKit or a networking backend?** Regular users cannot configure host bridges/NAT/routes like a rootful daemon, requiring namespace/userspace forwarding mechanisms.
4. **Why can `-p 80:8080` fail?** The rootless forwarding process must bind a low host port and may lack permission under privileged-port policy.
5. **Does `--cap-add NET_BIND_SERVICE` guarantee fixing host port 80?** No; in-container capabilities do not apply by default to the host-side forwarder.
6. **Should `net.ipv4.ip_unprivileged_port_start=0` be set on all hosts?** No; it changes bind privilege scope and requires a threat model and change control.
7. **What is a sound way to deploy HTTPS 443 with a rootless app on 8080?** Have a managed reverse proxy/ingress bind 443 and forward to the high/loopback backend port, restricting network access and protecting TLS.
8. **Does not publishing ports mean zero egress?** No; the app can still send outbound traffic if networking and credentials permit.
9. **Why might logs lose real client IPs?** Userspace forwarding/NAT/proxies can alter source addresses; correlate logs and test the backend.
10. **Does rootless `--network host` always enter the host netns?** No; in some setups RootlessKit's network namespace differs from the host initial namespace.
11. **Does failing `ping` prove TCP is broken?** No; ICMP/raw sockets have separate conditions.
12. **Why can `--device /dev/dri/...` fail?** Host user permissions, UID/GID mapping, LSM, cgroups, drivers, or runtime integration mismatches.
13. **Does a working rootless FUSE storage driver prove container apps can use FUSE?** No; the two use cases involve different permission and device-mount paths.
14. **Can TUN/TAP change default host routes from inside a rootless container?** No; `CAP_NET_ADMIN` in a container namespace does not automatically apply to the host initial namespace.
15. **Does Kubernetes `runAsNonRoot` mean the container runtime is rootless?** No; it governs process identity only.
16. **If a GPU app cannot run with least privilege, what should you do?** Evaluate managed device services, isolated nodes/VMs, policy exceptions, and residual risks.
17. **Can the rootless Docker socket be passed into a web app?** It should not; the socket still manages workloads/assets of the daemon user.
18. **When debugging port forwarding, what three items should you verify first?** Actual context/daemon, app listener/container port, and host-side published port/bind address.
19. **Why doesn't a GPU error automatically prove a missing capability?** It could be a driver mismatch, device path, ACL, mapping, cgroup, or LSM block.
20. **How should rootless security posture be measured?** By the privilege boundaries actually reduced, host exceptions opened, and functional/monitoring verification aligned with the threat model.

## 31. References and Conclusion

Consult official documentation matching the **exact Docker, RootlessKit, `slirp4netns`, Podman, Linux kernel, and hardware versions in use**. Never apply a specific configuration command if the distro/feature/network driver has changed.

- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): setup and limitations of rootless Docker, port and environment constraints.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon/socket permissions and security model.
- [Docker Docs — Docker networking](https://docs.docker.com/engine/network/): port publishing, network drivers, and networking principles.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): meaning of host port, container port, and bind address.
- [Docker CLI — docker run](https://docs.docker.com/reference/cli/docker/container/run/): `-p`, `--network`, `--device`, and security/resource flags.
- [RootlessKit](https://github.com/rootless-containers/rootlesskit): network/user namespace architecture, network and port drivers.
- [slirp4netns](https://github.com/rootless-containers/slirp4netns): userspace networking for unprivileged network namespaces.
- [Podman — Rootless containers](https://docs.podman.io/en/latest/markdown/podman.1.html): rootless model and CLI/runtime differences.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping and privileges inside user namespaces.
- [Linux manual — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): isolation of network stacks and interfaces.
- [Linux kernel — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): `ip_unprivileged_port_start` and other network parameters.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): `CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN`, and capability scopes.
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/): documentation for GPU containers and rootless/version conditions.
- [Kubernetes — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): distinguishing Pod user namespaces from node runtimes.
- [Kubernetes — Device Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/): allocating devices to Pods and plugin model.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod/node privilege limits.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing containers across their lifecycle.

**Conclusion:** rootless mode is not "rootful with one flag toggled", but a **shift in privilege boundaries and network/device paths**. Many web apps and batch jobs run smoothly with high ports, network forwarding, and zero host devices; whereas gateways, VPNs, GPUs, FUSE, KVM, or device-heavy workloads require inspecting backends, user namespaces, DAC/ACLs, cgroups, kernels/drivers, and architecture. When hitting a limit, trace **functional need → host/network/device resource → which process needs permission → in which namespace → minimal solution → verification → residual risk**, rather than opening host-wide privileges. Combine rootless with image/registry security, secrets protection, Linux privilege minimization, Kubernetes policies, runtime telemetry, and incident response to achieve layered defense in DEVSECOPS_CONTAINER_SECURITY.
