# NAT, Firewalls, and How They Affect Request Paths

## Objectives and Context

In the **Ports and Connectivity** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, keeping a container running is not enough: the application must also **receive requests on the right address/port**, reply to clients, reach dependent services, and comply with network security policies. Docker Engine creates bridge networks and can configure **Network Address Translation (NAT)** and **packet filtering** rules on the host so these traffic flows work. Misunderstanding the traffic path leads engineers to see `Up` in `docker ps` while failing to reach the API, accidentally exposing database ports externally, or breaking connectivity when editing firewalls.

This lesson focuses on **Docker Engine running Linux containers with the `bridge` network driver**, while explaining caveats for Docker Desktop, rootless Docker, host networking, IPv6, and different firewall backends. The scope aligns with learning Docker Engine, containers, networking, BuildKit, Compose, resource controls / supply chain security, and operational troubleshooting.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **container port**, **host port**, `EXPOSE`, `--publish/-p`, `-P`, DNS, routing, firewalls, and NAT.
2. Describe the **ingress** path of a request into a published port, including DNAT/forward/filter steps and the return path.
3. Describe **egress** from a container across a bridge to external networks, and when SNAT/MASQUERADE and conntrack are needed.
4. Explain why two containers on the same user-defined bridge usually communicate via container IP/name **without publishing ports**.
5. Understand the role of Docker-managed rules and policy hooks such as **`DOCKER-USER` with the iptables backend**, while recognizing differences under nftables.
6. Configure loopback-restricted port bindings and understand the risks of `0.0.0.0`, IPv6, direct routing, or proxy/host-forwarding environments.
7. Inspect `.NetworkSettings.Ports`, `docker port`, `docker network inspect`, app listeners, firewalls/NAT, and `curl` outputs from the actual request origin.
8. Design Compose `ports`/`expose`/`networks` for a frontend–API–database stack and verify real paths prior to release.
9. Troubleshoot `connection refused`, `timeout`, `no route`, `502`, DNS, and firewall issues without hastily opening all ports or disabling protective rules.

> **Core thesis:** `-p 127.0.0.1:18088:80` publishes an access path from the host to container port 80; it **does not change** where the app inside the container actually listens. **NAT rewrites packet address/port headers**, whereas **firewalls decide which traffic is permitted**. The two mechanisms can work together, yet are not synonymous.

## 1. Before Discussing NAT: Which Addresses Does a Request Traverse?

Suppose on a Linux Docker Engine, container `api` belongs to user-defined bridge `app-net`, has an illustrative IP `172.25.0.4`, and the application listens on `0.0.0.0:8080`. The container was started with:

```bash
# Syntax example; app-net and image must exist beforehand.
docker run -d --name api --network app-net \
  -p 127.0.0.1:18088:8080 my-api:1.0
```

Here:

| Component | Example value | Meaning |
| --- | --- | --- |
| Host bind address | `127.0.0.1` | Address on which Docker publishes the port on the host per active config |
| Host port | `18088/tcp` | Endpoint clients on the host can request |
| Container port | `8080/tcp` | Destination of forwarded traffic inside the container's network namespace |
| Container IP | `172.25.0.4` | Bridge endpoint IP; can change on recreate |
| App listen address | `0.0.0.0:8080` | Process accepts connections to matching addresses inside the container namespace |
| Host Docker daemon | Host/VM running Docker Engine | Where publishing/NAT and bridge attachment are configured |

`172.25.0.4` is **strictly an example** and should not be hardcoded in apps. `my-api:1.0` is also hypothetical. If the API listens only on `127.0.0.1:8080` **inside the container**, publishing the port does not move the listener to the container IP; external requests may get `connection refused` even while `docker ps` shows the port mapping.

### 1.1. Easily Confused Concepts

| Concept | Question it answers | What it does NOT do |
| --- | --- | --- |
| `EXPOSE 8080` in Dockerfile | Which port did the image author expect to use? | Does not publish the port to the host or open firewalls |
| `-p 18088:8080` | Which host port maps to which container port? | Does not start a server inside the container |
| `-p 127.0.0.1:18088:8080` | Which host address should be bound? | Does not replace external reachability testing |
| `-P` / `--publish-all` | Auto-publish **ports declared with EXPOSE** to dynamic host ports | Does not auto-publish every listening port |
| DNS | Which name resolves to which IP? | Does not prove a TCP/UDP listener is running |
| Routing | Which interface/next hop should packets take? | Does not guarantee permission past firewalls |
| DNAT | Rewrites the **destination** IP/port of a packet | Does not prove the application accepts requests |
| SNAT/MASQUERADE | Rewrites the **source** IP/port when needed | Does not mean encryption or authentication |
| Packet filtering | Allows/blocks/forwards per rules | Does not replace API authentication |

### 1.2. Two Views of One Port

```text
Client on host                   Docker host / VM               Container api
127.0.0.1:18088  ------------->  published port  ------------>  172.25.0.4:8080
       host endpoint               DNAT/proxy?                    listener
```

The `?` is a reminder that **implementation details depend on the Engine and environment**: Docker may use netfilter NAT, a userland proxy in certain situations, or Docker Desktop VM forwarding. In design docs, refer to this as a **published port**; when debugging a native Linux bridge, inspect specific DNAT/conntrack rules.

## 2. What Is NAT, and Why Does Docker Need It?

**Network Address Translation** rewrites source and/or destination IP addresses and/or ports in packet headers at a network processing boundary. In a standard Linux Docker bridge, containers get private bridge IPs such as `172.x.y.z`, which are normally not directly routable on the LAN. Docker configures routing and corresponding translation rules so containers can reach external networks and the host can accept connections on published ports.

### 2.1. DNAT — Rewriting Destination IP/Port on Inbound Requests

For example, a client connects to `HOST_IP:18088` while the real application sits at `172.25.0.4:8080`:

```text
Before DNAT:  CLIENT_IP:CLIENT_PORT  -> HOST_IP:18088
After DNAT:   CLIENT_IP:CLIENT_PORT  -> 172.25.0.4:8080
```

Destination rewriting steers traffic to the container endpoint. The return path of the connection is tracked by **connection tracking (conntrack)** to perform the reverse translation; the client still sees its peer as the endpoint it originally called.

Do not assume packets from every source traverse an identical DNAT rule: packets from the local host, external networks, other containers, or IPv6 may pass through different hooks and proxy mechanisms.

### 2.2. SNAT/MASQUERADE — Rewriting Source IP on Outbound Traffic

When a container calls an Internet API from its bridge IP:

```text
Before SNAT:  172.25.0.4:EPHEMERAL -> REMOTE_IP:443
After SNAT:   HOST_EGRESS_IP:PORT   -> REMOTE_IP:443
```

`MASQUERADE` is a form of SNAT suited for interfaces whose address may change. In typical NAT bridge mode, Docker uses MASQUERADE so responses from the Internet return to the host and get forwarded back to the container. However, if infrastructure directly routes container subnets or uses another driver configuration, handling may differ.

**Do not confuse egress SNAT with ingress DNAT:** publishing a port is not required for a container to reach the Internet, and a container can make outbound connections with zero published ports. An `--internal` network, egress firewall policy, or custom routing can alter outbound reachability.

### 2.3. Stateful NAT and Conntrack

Linux conntrack tracks active connections/flows by 5-tuple (protocol, source IP/port, destination IP/port) and state. Docker and firewalls rely on conntrack to allow reply packets and reverse NAT translations.

```mermaid
flowchart LR
  C["Client<br/>198.51.100.20:54000"] -->|"to host:18088"| H["Docker host<br/>DNAT / filtering"]
  H -->|"to 172.25.0.4:8080"| A["Container API"]
  A -->|"response"| H
  H -->|"conntrack reverse mapping"| C
```

`198.51.100.20` belongs to a documentation-reserved block, **not** a real client. Under heavy connection volume, the conntrack table has finite capacity and saturation can hurt latency/throughput; do not tune sysctl/conntrack limits in production without confirming it as the bottleneck.

### 2.4. NAT Is Not Encryption, Authentication, or a Firewall

NAT may hide internal addresses along certain hops, yet it **does not verify identity**, cannot inspect API methods, and does not encrypt data. A published port can still receive requests from unwanted sources if host/network policies allow. Security still requires TLS, application authentication, firewalls, network segmentation, and least privilege.

## 3. Three Distinct Request Paths to Separate

### 3.1. Flow A: External Client to a Host Published Port

```mermaid
flowchart TB
  EXT["External client<br/>HOST_IP:18088"] --> NIC["Host NIC, routing"]
  NIC --> NAT["Docker NAT / proxy<br/>rewrites destination if applicable"]
  NAT --> FILTER["Packet filtering / forwarding"]
  FILTER --> BR["Bridge interface / veth"]
  BR --> APP["Container:8080<br/>App listens on 0.0.0.0"]
  APP --> RETURN["Response: conntrack/return path"]
  RETURN --> EXT
```

This flow depends simultaneously on:

1. Client resolving the hostname to the right host IP.
2. Connectivity reaching **host IP:host port** (routing, security groups, host firewall).
3. Docker having a published port mapping with the right protocol, host address, and target port.
4. Host NAT/filtering/proxy rules permitting traffic to the bridge/endpoint.
5. The app listening on the right container IP/port and ready to respond.
6. The return path and NAT/conntrack working, plus matching app/TLS protocols.

If any step fails, the client may report `connection refused`, `timeout`, TLS errors, or HTTP 4xx/5xx; check layer by layer instead of blaming "broken Docker networking."

### 3.2. Flow B: Container A Calling Container B on the Same Bridge

Suppose two containers sit on user-defined bridge `lab08-net`:

```text
client container  --DNS-->  lab08-web -> container IP
client container  --TCP-->  lab08-web:80
```

On a standard Linux user-defined bridge, two containers on the same network communicate via **internal ports** without `-p`, without traversing host published ports, and without host-port DNAT. The bridge network remains subject to Docker/host isolation and firewall rules.

If the client calls `http://localhost:80` inside the **client container**, that address is the client's own loopback, **not the web container**. Use the container/service name and the port the server actually listens on. Do not use the host port (`18088`) instead of the container port (`80`) unless intentionally routing via the published host endpoint.

### 3.3. Flow C: Container Calling a Service Outside Docker

```text
Container app:EPHEMERAL
   -> container default route -> bridge/veth
   -> host forwarding/filtering
   -> SNAT/MASQUERADE if required by driver/mode
   -> LAN / Internet / external API
```

This flow does not depend on `EXPOSE`/`-p`. If only outbound traffic fails, inspect DNS resolvers, default routes, egress firewalls, proxies, TLS trust stores, VPNs, and outbound NAT; **opening inbound ports never fixes an egress failure**.

### 3.4. Host Calling Its Own Published Port

The host running `curl http://127.0.0.1:18088/` is a **different flow** from a LAN machine calling `HOST_LAN_IP:18088`. On Linux, host-originated packets can traverse the netfilter `OUTPUT` hook or userland proxy, whereas packets arriving on an external NIC traverse `PREROUTING`/forwarding. Docker Desktop also adds a forwarding layer between the host OS and Linux VM.

Therefore: **host-local `curl` succeeding does not prove external machines can reach the port**; conversely, blocked remote access does not prove the app or container is down. Always test from the real request origin as well.

## 4. Published Ports: Host Address, Protocol, and Reachability Scope

### 4.1. Reading `-p` Forms Correctly

Docker CLI supports these common forms:

```bash
# Illustrative only; each starts a separate container—do not run simultaneously on the same port.
docker run --rm -p 18088:80 nginx:alpine
docker run --rm -p 127.0.0.1:18088:80 nginx:alpine
docker run --rm -p 127.0.0.1:18088:80/tcp nginx:alpine
docker run --rm -p 18053:53/udp some-dns-image:tag
```

`some-dns-image:tag` is a placeholder, not an image to run literally. General syntax:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp|sctp]
```

If no protocol is stated, the default is **TCP**. To publish UDP, append `/udp`; publishing TCP does not open UDP on the same port number. SCTP support depends on the kernel/Engine and an appropriate driver.

| Syntax | Meaning and note |
| --- | --- |
| `-p 18088:80` | Host port 18088 → container port 80; default host bind address may cover all interfaces |
| `-p 127.0.0.1:18088:80` | Specifies host IPv4 loopback as the publish address |
| `-p 192.0.2.10:18088:80` | Specifies a concrete host address; valid only if host/network supports that IP |
| `-p 18053:53/udp` | Forwards host UDP 18053 to container 53/UDP |
| `-p 80` | Docker picks a dynamic host port when publishing container port 80 |
| `-P` / `--publish-all` | Publishes ports declared in the image via `EXPOSE` to dynamic host ports |

**Beware of default addresses:** When `-p HOST_PORT:CONTAINER_PORT` omits a host IP, Docker Engine may default to publishing on all host addresses (`0.0.0.0`, potentially also IPv6) depending on daemon/network settings. Never treat it as localhost-only. Verify with `docker port`, `docker inspect`, firewall rules, and an authorized external client test.

### 4.2. `EXPOSE` Does Not Open Ports; `-p` Does Not Start Listeners

Dockerfile:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` is metadata documenting expected ports; an image or Dockerfile may declare them. With `docker run -P`, Docker uses exposed ports to pick host ports. However:

- `docker build` does not publish ports to the host.
- `EXPOSE 80` does not insert host NAT/firewall rules.
- `-p 18088:80` does not reconfigure Nginx or launch another process.
- The application must genuinely listen on port 80 **on a suitable address** inside the container namespace.

Inspect image metadata with:

```bash
docker image inspect nginx:alpine --format '{{json .Config.ExposedPorts}}'
```

This is image design metadata, not process `ss`/`netstat` output. An image without `EXPOSE` can still use `-p` for a port with a real listener.

### 4.3. `0.0.0.0`, `127.0.0.1`, and Addresses Inside the Container

*Inside* the container:

- Server binds `0.0.0.0:80`: listens across suitable IPv4 addresses in the container namespace.
- Server binds `127.0.0.1:80`: accepts connections only via **that container's** loopback, so requests forwarded to the container IP over a bridge normally miss the listener.
- Server binds `172.25.0.4:80`: coupled to one specific endpoint IP, prone to breaking when containers are recreated or reattached.

*Outside* the container:

- `-p 127.0.0.1:18088:80` instructs Docker to publish on **host** loopback.
- `-p 0.0.0.0:18088:80` allows off-host clients to attempt connections to the host port across IPv4 interfaces unless policy blocks them.
- The identical number `127.0.0.1` on the host and inside a container **does not refer to the same network namespace**.

Specifically, host loopback binding narrows exposure, yet **is not an absolute security guarantee**. Older Engine versions or specialized routing/network setups may allow hosts on the same L2 segment or other routes to reach published ports unexpectedly; review the network security notes for your version.

### 4.4. IPv6 and Direct Routing Can Change Behavior

Docker may publish ports on IPv4 and/or IPv6 depending on host IP bindings, daemon flags, network config, and userland proxy settings. Sample output:

```text
0.0.0.0:18088->80/tcp
[::]:18088->80/tcp
```

This is **not** guaranteed default output on every Engine; it is illustrative only. If your team audits only IPv4 ports while Docker also publishes on IPv6, exposure can be wider than expected.

With the bridge driver, Docker also supports gateway/direct-routing modes in certain versions, such as NAT and routed modes. When direct routing is permitted, remote hosts with valid routes to the **container subnet** may reach published container ports directly (or ports per active mode) rather than always calling `HOST_IP:HOST_PORT`. In `routed` gateway mode, **host ports in `-p` may not carry the same NAT semantics as in `nat` mode**. Avoid explaining every system with a single DNAT diagram.

Settings such as `allow-direct-routing`, `com.docker.network.bridge.gateway_mode_ipv4`, `gateway_mode_ipv6`, trusted host interfaces, and `ip_forward` are infrastructure-level; consult exact version/driver docs before applying. **Never make these changes during a lab on a shared host.**

## 5. Linux Packet Filtering: Docker, Firewalls, and Processing Order

Docker Engine typically configures Linux netfilter rules to implement bridge isolation, published ports, forwarding, and masquerading. Depending on version/config, Docker uses either the **iptables backend** or the **nftables backend** where supported/configured. On modern Linux, the `iptables` binary may be an `iptables-nft` frontend, which **does not by itself tell you** which firewall backend the Docker daemon manages.

### 5.1. Separating NAT and Filter Hooks

Conceptual diagram for traffic **entering an external NIC toward a bridge** on a Linux host:

```mermaid
flowchart TD
  IN["Packet enters host NIC"] --> PRE["PREROUTING<br/>NAT DNAT if applicable"]
  PRE --> ROUTE{"Routing decision"}
  ROUTE -->|"Destination is host"| INPUT["LOCAL INPUT path<br/>host service/proxy"]
  ROUTE -->|"Destination is container via bridge"| FWD["FORWARD/filter hooks<br/>Docker + host policies"]
  FWD --> OUT["Bridge/veth → container"]
  INPUT --> PROC["Host process / userland proxy<br/>if any"]
```

This diagram shows the **common flow**, not literal chains for all environments. Host-originated packets can traverse `OUTPUT` and other paths; hairpin, overlay, rootless, Docker Desktop, IPv6 routed mode, and userland proxy must be examined separately.

### 5.2. With the iptables Backend: Docker Rules and `DOCKER-USER`

On Linux Docker Engine using the iptables firewall backend, Docker manages DNAT/filter chains such as `DOCKER`, `DOCKER-FORWARD`, `DOCKER-CT`, `DOCKER-USER`, or other version-dependent names. Rules inserted into `DOCKER-USER` serve as the **operator extension point for custom forwarded-traffic policy** under the iptables backend.

Key subtlety: Docker DNAT may run **before** packets reach `DOCKER-USER`, so at that filtering point the packet's **destination IP/port may already be the container IP/port**, no longer the host IP/host port called by the client. If you truly need to filter by **original destination**, iptables conntrack original-destination matches can be used, keeping performance and existing policies in mind.

Do not guess exact rules solely from `.NetworkSettings.Ports`. In production, inspect live rules, check hook priorities, and test traffic; **never delete or alter Docker-managed chains**.

### 5.3. With the nftables Backend: Do Not Blindly Apply `DOCKER-USER` Patterns

Docker supports a native nftables firewall backend in specific versions and configurations. Under this backend, **the iptables `DOCKER-USER` mechanism does not exist in the same way**; administrators design dedicated nftables tables/chains with suitable hooks and priorities per the running Docker version's documentation.

An `accept` verdict in one base chain does not automatically override a `drop` in another chain on the same hook; coordinating multiple chains by priority requires understanding netfilter semantics. Therefore, **never** copy an `iptables -I DOCKER-USER ...` rule onto an nftables host and assume traffic is blocked.

### 5.4. Why Can `ufw`/`firewalld` Produce Surprising Results?

Some host firewall tools primarily manage **INPUT** traffic or specific zones/rules, whereas Docker published ports use DNAT and forwarded packets traversing **FORWARD**. A policy like `ufw deny 18088` is not always enough to block every path to a published container port. With firewalld, Docker integrates networks/zones/forwarding in ways that depend on backend and configuration.

Apply policies at the **correct hook and path**, or prefer restricting host bind addresses, isolating networks, using reverse proxies/TLS/auth, and enforcing infrastructure-level firewalls. Do not assume Docker maliciously "bypasses firewalls"; it is a consequence of netfilter hooks, chains, and NAT/filter ordering that must be understood.

### 5.5. Controlled Read-Only Observation Commands

On a **Linux Docker daemon host** where you have inspection rights, you can observe:

```bash
# Requires privileges to read host firewall tables and installed tools.
sudo iptables -S
sudo iptables -t nat -S
sudo ip6tables -S
sudo nft list ruleset
```

Not every host has both toolsets installed; Docker Desktop requires inspecting the Linux VM, rootless Docker has its own networking path, and organizational policies may forbid `sudo`. These commands are **read-only observations**; never run `iptables -F`, `nft flush ruleset`, change `FORWARD` policy, or restart firewalls/daemons in this lesson.

If `tcpdump`, `conntrack -L`, packet counters, or tracing are needed, perform them only on test hosts per safety procedures and keep sensitive IPs, tokens, or payloads out of shared logs. In most incidents, Docker `inspect`, listener checks, and connectivity probes isolate the fault before packet captures are needed.

### 5.6. Do Not Abuse Disabling Docker's Firewall Management

The Docker daemon has options controlling iptables/ip6tables/nftables management depending on environment. Turning off automatic rule setup without providing equivalent network policies and routing can break **egress NAT, port publishing, and isolation** or leave hosts insecure. Never disable iptables as a "quick fix" for a port problem; investigate the root cause and consult the Engine docs for your exact version.

## 6. Lab A — Observing Two Access Paths to a Web Container

### 6.1. Prerequisites and Safety Boundaries

This lab targets **Linux containers** on Docker Engine with Docker CLI on a **test/local daemon** where you may create networks/containers. You need to pull `nginx:alpine` and `busybox:1.36` if not cached; the host should have `curl` or an equivalent HTTP tool. Examples use Bash; PowerShell/Windows learners should adjust host commands accordingly.

Use `lab08-net`, `lab08-web`, `lab08-client`, and host port `18088` only if they are **not already in use** in your test environment. Never test publishing a port on a production daemon or shared runner without inventorying first; do not alter firewall rules, host routing, or daemon settings during this lab.

```bash
docker context show
docker version
docker network ls
docker ps -a --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'

# If lab08-net already exists, stop and verify ownership.
docker network inspect lab08-net
```

The final `network inspect` should report not found **before creation**; if it exists, choose a new lab name and never delete a network whose owner you have not confirmed.

### 6.2. Create a Dedicated Bridge Network

```bash
docker network create --driver bridge \
  --label training.lesson=ports-008 \
  lab08-net

docker network inspect lab08-net \
  --format 'Driver={{.Driver}} Internal={{.Internal}}'
docker network inspect lab08-net --format '{{json .IPAM.Config}}'
```

Expect `Driver=bridge`. Docker picks a subnet from an appropriate pool; do not hardcode assumed IPs in the exercise. Do not pick a custom `--subnet` without checking host routes/VPNs.

### 6.3. Launch Nginx Bound to Host Loopback

```bash
docker run -d --name lab08-web \
  --network lab08-net \
  --publish 127.0.0.1:18088:80/tcp \
  nginx:alpine

docker ps --filter name=lab08-web
docker port lab08-web
docker inspect lab08-web \
  --format '{{json .NetworkSettings.Ports}}'
```

The Nginx image serves HTTP on port 80, and Docker publishes container port 80 to **host IPv4 loopback:18088**. `docker port` should contain `127.0.0.1:18088` for `80/tcp`; this shows the actual Docker Engine mapping, not proof that off-host clients can reach it.

If `docker run` reports **port already allocated**, never pick a random port in production: inspect `docker ps`/port-owning processes and choose another free demo port. Also never `kill` a host process holding a port just to run a lab.

### 6.4. Access the Published Endpoint from the Host

```bash
curl --verbose --max-time 5 http://127.0.0.1:18088/
```

Expected: Nginx HTTP response and default HTML. `--verbose` shows the IP and port the client connects to; it can also expose sensitive HTTP metadata on real apps, so use it only against public/demo endpoints. If `curl` is absent on the host, use an equivalent preinstalled tool.

At this step you have proven the host has a path through the **published port**. You have not yet proven which specific NAT rule is used or whether a LAN machine is allowed—use read-only host firewall/netfilter inspection if needed without modifying rules in this lab.

### 6.5. Access from a Client Container Without Using Host Port

```bash
docker run -d --name lab08-client \
  --network lab08-net \
  busybox:1.36 sh -c 'sleep 3600'

# Resolve name via user-defined bridge embedded DNS:
docker exec lab08-client nslookup lab08-web

# Access server port 80 directly on the same network:
docker exec lab08-client wget -T 5 -qO- http://lab08-web:80/
```

This is the **container-to-container path**:

```text
lab08-client -> Docker DNS -> lab08-web endpoint IP:80 -> Nginx
```

The client never connects to host `127.0.0.1:18088`, and Nginx needs no published port to serve a same-network container. Service names in Compose play the same role when sharing a network.

### 6.6. Diagnosing the `localhost` Mistake

```bash
# 127.0.0.1 inside lab08-client points to the client container itself.
docker exec lab08-client sh -c \
  'wget -T 3 -qO- http://127.0.0.1:80/ || echo "expected: no listener in client"'
```

Normally this fails because the BusyBox client runs no server on port 80. **Do not** change the app URL to `localhost:18088` trying to "share the host port": that is still the client's loopback. On the same user-defined bridge, use `http://lab08-web:80/`.

### 6.7. Cross-Check Endpoints and Published Ports

```bash
docker network inspect lab08-net \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'

docker inspect lab08-web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect lab08-web \
  --format '{{json .HostConfig.PortBindings}}'

docker inspect lab08-web \
  --format '{{json .NetworkSettings.Ports}}'

docker port lab08-web
```

`HostConfig.PortBindings` expresses the bind/publish request from container config; `NetworkSettings.Ports` shows mappings recorded by Docker. `docker port` provides a concise summary. `.NetworkSettings.Networks` shows only IPs and network attachments, not full NAT rules or firewall outcomes.

### 6.8. Clean Up Only Lab Resources (After Completing Section 7)

**If you intend to continue to Lab B in Section 7, keep `lab08-net`, `lab08-web`, and `lab08-client` until finished.** The commands below are the final cleanup for both labs, not required before moving to the next section.

```bash
docker ps -a --filter name=lab08
docker network inspect lab08-net --format '{{json .Containers}}'

# Run only if both containers truly belong to your lab:
docker rm -f lab08-client lab08-web

# Delete your network only when no other endpoints remain:
docker network inspect lab08-net --format '{{json .Containers}}'
docker network rm lab08-net
```

`docker rm -f` immediately stops and removes a running container; **never run it on someone else's container**. `docker network rm` fails if active endpoints remain; check ownership instead of forcing deletion. Never run `docker system prune`, `docker network prune`, or flush all firewall rules for cleanup.

## 7. Lab B — Distinguishing Missing Publish, Missing Listener, and Firewall

This section is a **test scenario sequence** that can be run on the demo network recreated in Lab A or walked through as a logical checklist if you lack environment permissions. These three failure types often look very similar from the client side.

### 7.1. Unpublished: Container Still Serves Internally

```bash
# Run only on an existing lab network when this container name is unused.
docker run -d --name lab08-private \
  --network lab08-net \
  nginx:alpine

docker port lab08-private
docker inspect lab08-private --format '{{json .NetworkSettings.Ports}}'
```

With no `-p`, the host has no new host-port mapping for `lab08-private`. However, `lab08-client` on the same network can still call:

```bash
docker exec lab08-client wget -T 5 -qO- http://lab08-private:80/
```

To **execute** these two commands, keep `lab08-net` and `lab08-client` from Section 6 (or recreate them if already cleaned up). If the network/client was removed, treat the example as explanatory. Clean up `lab08-private` once confirmed self-created:

```bash
docker rm -f lab08-private
```

Seeing no published port **does not prove** the server is not listening. To know whether the process is listening, check logs/readiness and the server's network namespace.

### 7.2. Published Mapping Exists, Yet App Listens on the Wrong Address

A web process inside a container listening on `127.0.0.1:8080` can answer requests from **inside the same container**:

```text
Inside app container:
  curl http://127.0.0.1:8080/ -> may succeed

From another container on bridge:
  curl http://app-name:8080/  -> typically fails

From host published port:
  curl http://127.0.0.1:18088/ -> typically fails
```

To accept connections over a bridge, an application server usually must bind `0.0.0.0:8080` or the container's interface IP; prefer listening on required interfaces **inside the container**, paired with network policies and host publishing to control allowed sources.

Running `docker ps` and seeing `0.0.0.0:18088->8080/tcp` only shows Docker configured publishing; it **does not prove** the app opened the socket.

### 7.3. Firewall Blocking: Same Listener, Different Path

If the host succeeds with `curl 127.0.0.1:18088` while an external machine cannot reach `HOST_IP:18088`, common hypotheses include:

- Published only on `127.0.0.1`, not on the host's LAN interface.
- Host firewall, security group, cloud load balancer, or upstream ACL blocks the request.
- Public hostname points to the wrong IP, or proxy forwards to the wrong port.
- IPv4/IPv6 resolves to a different address, or the Docker daemon sits inside a Desktop VM.
- External router/NAT lacks the corresponding port-forwarding rule.

Never conclude the host firewall is definitely at fault without checking the mapping first. Switching to `-p 0.0.0.0:...` can **expose ports externally**; do so only with an approved access requirement, ingress policy, and tests from an authorized client.

## 8. Docker Compose: Configuring Ports and Application Traffic Paths

Compose typically creates a user-defined bridge network for the project. Services sharing that network can use **service name + container port**, eliminating the need to publish all database or internal API ports to the host.

### 8.1. `ports` Differs from `expose`

Sample `compose.yaml` using easy-to-test images:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"
    networks: [front]

  checker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks: [front]

networks:
  front:
    driver: bridge
```

Inside the directory with `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps

# From host:
curl --max-time 5 http://127.0.0.1:18088/

# From service checker:
docker compose exec checker nslookup web
docker compose exec checker wget -T 5 -qO- http://web:80/

# Stop/remove only the demo project's resources when done:
docker compose down
```

`ports:` creates host publishing; `checker` reaches `web:80` via service name because both share `front`. If port `18088` is taken, choose another verified free host port. `docker compose down` does not delete bind-mounted host data; it does affect the project's containers and networks, so run it only inside the demo project.

In Compose:

```yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"
    networks: [internal]

networks:
  internal:
    driver: bridge
```

`example/api:1.0` is a placeholder. `expose` documents container ports for inter-service communication; it **does not** create host port mappings. On a user-defined bridge, containers on the same network can normally reach listening ports **even without `expose`**, as `expose` is not a firewall ACL. To isolate networks, declare appropriate network memberships and policies.

### 8.2. Segmenting `frontend`, `backend`, and Ingress

Topology pattern:

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [frontend]
    ports:
      - "127.0.0.1:18088:80"

  api:
    image: example/api:1.0
    networks: [frontend, backend]

  database:
    image: example/database:1.0
    networks: [backend]

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

This is a **topology illustration**: the `example/*` images are not verified runnable images. Design intent:

- Off-host clients enter only through `proxy`'s published port (and permitted firewall/ingress layers).
- `proxy` calls `api` by service name `api` and the port **API** actually listens on.
- `api` calls `database` by service name and the database container port.
- `database` needs no published host port.

Because `api` joins both networks, it bridges both zones. `backend.internal: true` helps limit egress from the backend network per driver/Engine, yet **does not replace** database authentication, network firewalls, or securing the other networks `api` attaches to.

### 8.3. `ports` Configuration Does Not Alter the App Listener

Example API in Compose:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18088:8080"
```

To work, the application process **inside** this image must still listen on `0.0.0.0:8080` or a suitable container address. If the app picks `127.0.0.1` or port 3000, update the app config/startup command; `ports` does not rewrite the listener.

Some Compose implementations support long syntax with `target`, `published`, `host_ip`, `protocol`, `mode`, though `host_ip` support can depend on runtime/platform. For simple stacks, short syntax with explicit host binding is straightforward to inspect via `docker compose config` and `docker inspect`.

### 8.4. `network_mode: host` Does Not Use Bridge-Style Publishing

In host network mode on supported platforms, the container shares the host's network namespace (or corresponding behavior on Docker Desktop), so there is no bridge `HOST_PORT:CONTAINER_PORT` mapping like `-p`; published port options are typically ignored or trigger warnings. Any process binding `0.0.0.0:8080` becomes a listener on the host network stack, creating a broader access surface.

**Never** switch to `network_mode: host` just to bypass NAT/firewall errors without analyzing security bounds. In Compose projects, `network_mode: host` also lacks user-defined bridge service-name DNS. This is an architectural network change, not a minor tweak.

## 9. Environments Where Paths Differ from Standard Linux Bridge

### 9.1. Docker Desktop on Windows/macOS

Docker Desktop normally runs a Linux daemon in a VM with a **host↔VM forwarding** layer. A host-local request to `127.0.0.1:18088` may traverse Desktop's forwarding mechanism before reaching Docker's Linux networking. Host tools like PowerShell `Get-NetTCPConnection` or `netstat` do not necessarily reflect the DNAT rules inside the Linux VM.

Therefore:

- Verify Docker context and confirm Docker Desktop is in Linux containers mode.
- Use `docker port` and `docker inspect` to verify Docker's host mappings.
- Check Windows/macOS inbound firewall rules and Desktop settings if external machines connect.
- Do not run `iptables` commands on the Windows host expecting to modify rules inside the Linux VM.
- Distinguish `host.docker.internal`—the special name letting containers reach the host in many Desktop setups—from `localhost`, `web`, or Compose service DNS; on Linux Engine, this name may not exist without extra configuration.

### 9.2. Rootless Docker and User Namespaces

Rootless Docker runs daemon and containers inside a user namespace with networking that may use a user-mode network stack or port forwarder. Thus, seeing or not seeing netfilter rules on the **rootful host** does not explain a rootless daemon's published ports.

Rootless constraints around privileged ports, forwarding, source IP preservation, IPv6, or performance also depend on version and runtime components. Never apply rootful Linux Engine `iptables` instructions blindly to a rootless backend without verification.

### 9.3. Cloud VMs, Security Groups, and Load Balancers

In the cloud, traffic crosses additional layers:

```mermaid
flowchart LR
  U["Internet client"] --> LB["Load balancer / WAF"]
  LB --> SG["Cloud security group / VPC ACL"]
  SG --> H["VM host firewall + Docker"]
  H --> APP["Container service"]
```

A request can be blocked at the load balancer, VPC, host firewall, or Docker forwarding. Passing `-p 8080:80` **does not configure cloud security groups**; opening a security group **does not create a container listener**. Identify ownership of each layer and test sequentially.

When ingress passes through a reverse proxy, the TCP source IP seen by the container may be the proxy/host IP rather than the original client. HTTP headers like `X-Forwarded-For` should be trusted only when created/sanitized by a trusted proxy and the app explicitly tracks trusted proxies; never treat arbitrary client-supplied headers as verified identity.

### 9.4. IPv4, IPv6, and `--internal` Networks

IPv6 may be routed directly or handled under a different Docker gateway mode than IPv4 NAT. If a service supports dual stack, verify port bindings and ingress policies for both IPv4 and IPv6. When testing an FQDN, clients may prefer AAAA records over A records, giving different results from literal IP tests.

`--internal` or Compose `internal: true` modifies routing/egress policies per Docker network driver; it does not guarantee every container on the host lacks outbound connectivity. A container attached simultaneously to an internal network and another network can still have egress. Never claim "complete Internet blocking" without inspecting multiple network attachments via `docker inspect`, default routes, and actual firewalls.

## 10. Layered Diagnostic Process: From Domain Name to Container Listener

When someone reports "cannot reach the Docker app," do not stop at checking `Up` status. Establish **who is calling, from where, what protocol, which target host/port, and the exact result**.

### 10.1. Test from Client to Host Endpoint

On an authorized test client:

```bash
# With a real FQDN/port, never pass tokens or credentials in debug commands.
curl -v --connect-timeout 3 --max-time 8 \
  http://HOSTNAME_OR_IP:HOST_PORT/
```

`HOSTNAME_OR_IP`/`HOST_PORT` are placeholders—**do not run verbatim**. Observe:

- Does DNS return the expected A/AAAA record?
- Does the TCP connection succeed, time out, or get refused?
- If HTTPS, do the TLS handshake and certificate validate?
- Then, is the HTTP status 2xx, 3xx, 4xx, or 5xx?

Failures at different layers demand different actions. Receiving HTTP `403` or `502` means traffic usually progressed past initial TCP connect; inspect application/reverse-proxy logs, auth, and upstreams instead of reflexively opening host ports.

### 10.2. Check Docker Daemon, Port Mapping, and Networks

```bash
docker context show
docker version
docker ps -a
docker port <container-name>

docker inspect <container-name> \
  --format '{{json .HostConfig.PortBindings}}'

docker inspect <container-name> \
  --format '{{json .NetworkSettings.Ports}}'

docker inspect <container-name> \
  --format '{{json .NetworkSettings.Networks}}'

docker logs --tail 100 <container-name>
```

Values in `<...>` are placeholders to replace with the real container name. `docker port` shows no mappings if the container publishes none. If Docker Engine runs on a remote daemon, these commands reflect the remote daemon, not necessarily the IP of the machine running the CLI.

**Note:** `docker ps` `PORTS` may show `80/tcp` from `EXPOSE` even **without** `0.0.0.0:...->80/tcp` or `127.0.0.1:...->80/tcp` host mappings. Never treat a standalone `80/tcp` as proof a port is published.

### 10.3. Check the Listener Inside the Container

Suppose an `api` app must listen on port 8080; depending on available tools in the image, run:

```bash
# If the image has ss:
docker exec <container-name> ss -lnt

# If the image has an HTTP tool and the app serves HTTP:
docker exec <container-name> \
  sh -c 'wget -T 3 -qO- http://127.0.0.1:8080/ || true'
```

Not every distroless/scratch image contains `sh`, `ss`, or `wget`. In those cases, use an approved debug image/stage or inspect app logs/healthchecks instead of installing packages into production containers.

When `wget localhost:8080` succeeds **inside the server** while other clients fail to connect, check whether the server binds `127.0.0.1` vs. `0.0.0.0`, network attachments, and firewalls. If even internal loopback fails, resolve the app/listener fault before investigating DNAT.

### 10.4. Test from Another Container on the Same Network

Internal request paths use service names and container ports:

```bash
# Run only while lab08-net and lab08-web exist.
docker run --rm --network lab08-net \
  busybox:1.36 nslookup lab08-web

docker run --rm --network lab08-net \
  busybox:1.36 wget -T 5 -qO- http://lab08-web:80/
```

If DNS fails to resolve, check network memberships/aliases; if DNS resolves yet TCP is refused, check the listener. If internal access works while the host published port fails, narrow the investigation to port mapping, host DNAT/proxy, and firewalls/forwarding.

### 10.5. Check Host Ports and Firewalls Without Missing Packet Types

On a Linux host where inspection is authorized:

```bash
# Some setups use a userland proxy or host socket listener.
# Not seeing a port in ss does NOT prove there is no NAT rule.
ss -lnt

# Run only on hosts with the right tools and permissions.
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
```

A published port can be handled purely by **kernel netfilter** without showing up as a normal user-space listener in `ss`; conversely, `docker-proxy` may appear as a listener in some configurations. `ss` and `docker port` answer **different questions**.

Never edit or flush rules without knowing the active backend, Docker-managed chains, hook priorities, and host firewall policy. When testing from remote clients, coordinate with network/cloud administrators to verify routes, security groups, and proxies.

### 10.6. Root-Cause Isolation Table

| Symptom | Priority hypotheses | Next test |
| --- | --- | --- |
| `curl: Could not resolve host` | Client DNS issue, FQDN lacks A/AAAA | Check DNS resolver, records, client network |
| `Connection refused` from host | Missing port mapping/listener, host/proxy rejection, wrong target | `docker port`, logs, listener, host endpoint |
| Remote timeout while host-local `curl` succeeds | Loopback bind, firewall/SG, router/LB, IPv6, VPN | Check `NetworkSettings.Ports` and test from authorized remote |
| `docker ps` shows `80/tcp` with no publish arrow | Only `EXPOSE`, no `-p` used | `docker port`, run/Compose config |
| `-p 8080:80`, yet calling `localhost:80` fails | Calling the wrong **host port** | Call `localhost:8080`; container-to-container uses port 80 |
| Host `curl` works, another container calling `localhost:8080` fails | Other container's loopback, not host | Use service DNS and container port, or intentional host endpoint |
| Client resolves service name, `Connection refused` | Server bound to loopback, unready, or wrong port | Logs, listener inside container, health |
| `No route to host` | Routing/firewall reject, container network attachments, or bad gateway | Network inspect, routes, and policies |
| DNS works, requests simply time out | Firewall, hung app, proxy, dropped SYN, MTU | Multi-layer checks, plus controlled `tcpdump` if needed |
| Container cannot reach Internet | Egress DNS, default route, SNAT, proxy, `internal` network | `inspect Networks`, routes, egress policy, HTTPS test |
| Published port wrong for UDP | Omitted `/udp` or app uses UDP | `docker port`, `NetworkSettings.Ports`, protocol |
| Port 8080 already in use | Host port collision with another container/process | `docker ps`, `ss`, pick a verified free host port |
| `iptables` chains look empty yet Docker runs | Docker uses nftables backend or another VM/rootless stack | Verify Engine/backend/context, `nft list ruleset` on right host |
| `ufw deny` set, yet port still reachable | DNAT+FORWARD bypasses input-only policy | Place firewall rules on the forwarded path; test before/after |
| HTTP 502 from reverse proxy | Proxy running, upstream wrong/unreachable | Proxy logs, service name/port, upstream health |
| HTTP 504 from reverse proxy | Upstream too slow to respond | Latency, timeouts, routes, pool/resources |
| HTTP 401/403 | App/proxy received request and denied it | Auth, ACLs, app policies, logs |
| HTTPS certificate error | Certificate/hostname/CA trust mismatch | TLS config, reverse proxy, trust store |
| IPv4 works, IPv6 fails | Different AAAA, host bind / IPv6 routing / firewall | `curl -4/-6`, Docker IPv6, DNS, ingress rules |
| Fails only on Docker Desktop | Extra host↔VM forwarding/file-share/firewall layer | Check Desktop mode, Linux daemon, host firewall |

### 10.7. Practical Investigation Flowchart

```mermaid
flowchart TD
  A["Request to Docker app fails"] --> B{"Client DNS right?"}
  B -- "No" --> C["Check A/AAAA DNS, FQDN, and resolver"]
  B -- "Yes" --> D{"TCP/UDP reaches<br/>host endpoint?"}
  D -- "No" --> E["Port binding / route / firewall / LB / SG"]
  D -- "Yes" --> F{"Docker publish mapping right?"}
  F -- "No" --> G["Fix docker run -p or Compose ports"]
  F -- "Yes" --> H{"App listening on right<br/>container IP and port?"}
  H -- "No" --> I["Fix listener, readiness, config, logs"]
  H -- "Yes" --> J{"Internal container-to-container<br/>request succeeds?"}
  J -- "No" --> K["Network membership, DNS, policy, host forwarding"]
  J -- "Yes" --> L["Inspect ingress/host rules,<br/>proxy/TLS/app auth/latency"]
  C --> M["Retest from right client"]
  E --> M
  G --> M
  I --> M
  K --> M
  L --> M
```

This diagram lays out an orderly questioning flow, not a rigid algorithm covering every case. For instance, HTTP 502 already proves the proxy listener works while the upstream failed; there is no need to start by "opening firewalls" when evidence points to the application layer.

## 11. Secure Design: Minimal Public Ports, Verified Evidence

### 11.1. Segmenting Network Roles

A typical architecture includes:

1. **Ingress:** reverse proxy/load balancer acting as a controlled entry point with TLS/auth/rate limiting as needed.
2. **Application:** API services attached only to necessary networks, listening on container ports.
3. **Data plane:** databases/caches/queues, typically without public host port publishing.
4. **Egress:** explicit DNS/proxy/firewall policies for outbound calls rather than relying blindly on NAT defaults.

In Compose or orchestrators, declare topology explicitly rather than running ad-hoc `docker network connect`/`-p` outside versioned configs. Verify at deployment time:

```bash
docker compose config
docker compose ps
docker network ls
docker inspect <container-name> --format '{{json .NetworkSettings.Ports}}'
```

These commands **confirm configuration and state**, yet must be paired with tests from meaningful locations (host, external network, reverse proxy, and container client) for true reachability proof.

### 11.2. Loopback Binds, Firewalls, and Defense in Depth

For services meant only for local developers or a reverse proxy on the same host, consider `127.0.0.1:HOST_PORT:CONTAINER_PORT`. However:

- Never treat loopback publishing as your only defense; evaluate Engine version, direct routing, and IPv6.
- For internet-facing services, publish only approved ports and apply TLS and auth at the appropriate layers.
- In the cloud, restrict security groups/LBs and host forwarding. Never rely solely on `ufw` INPUT policies when published traffic traverses FORWARD.
- Protect the Docker API/socket and allow only trusted operators to modify networks/firewalls.
- Never allow `--privileged` containers or `network_mode: host` just because a lab networking step failed.

### 11.3. Never Confuse NAT with Application Access Policy

An HTTP server with a single published port can still suffer from API vulnerabilities, CSRF, SSRF, weak auth, or secret leaks. NAT/firewalls do not inspect user permissions, SQL queries, JSON payloads, or tokens; enforce application authorization and secrets management. Conversely, strong auth does not replace firewalls for reducing internal service exposure.

Behind a reverse proxy, accept `X-Forwarded-For`/`Forwarded` only when the proxy is genuinely within a trusted zone and header chains are sanitized; attackers can spoof these headers if apps fail to restrict trusted proxies. When reading logs, distinguish **peer TCP IP** from **proxy-verified/forwarded client IP**.

### 11.4. Firewall Changes Are High-Risk Production Changes

When modifying rules on real systems:

- Identify iptables vs. nftables backend, Engine version, network drivers, and rule ownership.
- Capture current state, maintain out-of-band management access, and prepare a rollback plan.
- Design tests from the right client, protocol, and network; check both IPv4/IPv6 if dual-stack is enabled.
- Insert rules at the **right hook/chain** per Docker documentation and organizational firewall policy.
- Never reset/flush entire filter or NAT tables while Docker is running; doing so disrupts all containers.
- Collect appropriate counters/logs and monitor connection failures post-change.

In this lesson, perform **read-only** firewall/NAT observation only. Learners do not need root access to rewrite live rules just to "demonstrate" packet filtering.

## 12. Pre-Exposure Checklist Before Taking a Docker App Off-Host

| Category | Item to verify | Evidence |
| --- | --- | --- |
| Docker daemon | Right context, Engine, and running containers | `docker context show`, `docker version`, `docker ps` |
| Image/application | App listens on right port, not just `EXPOSE` | Logs, healthcheck, listener |
| Network | Proper network memberships and container IPs/aliases | `docker network inspect`, `.NetworkSettings.Networks` |
| Host publishing | Accurate host IP, host port, container port, TCP/UDP | `docker port`, `.HostConfig.PortBindings` |
| IPv4/IPv6 | Tested both deployed families | DNS A/AAAA, host bind, and remote tests |
| DNAT/forwarding | Docker/network backend handles packet paths cleanly | Controlled host rules/metrics if needed |
| Host firewall | Rules on right hook/path, not just INPUT | Firewall config + external test output |
| Cloud ingress | SG/NACL/LB/proxy permit inbound flow to target | Cloud config and logs |
| Runtime security | Database/admin/debug endpoints unpublished unless needed | Compose/review + port inventory |
| TLS/auth | Certificates, server identity, permissions, trusted proxies | TLS tests, application logs |
| Resources/availability | Timeouts, readiness, conntrack/network saturation | Metrics/health/logs |
| Rollback | Plan to revert previous port/firewall config | Change record and recovery procedure |

Never treat "`curl localhost` returned 200" as signing off the whole checklist. For services accessed from external networks, **test from an authorized external network**, verify IP and protocol, and complete a security exposure review.

## 13. Applied Exercises

### Exercise A — Reading a Port Mapping and Tracing the Path

Docker on a Linux bridge runs:

```bash
docker run -d --name task-api \
  --publish 127.0.0.1:19090:9090/tcp \
  example/api:1.0
```

`example/api:1.0` is a **hypothetical** image—do not run verbatim. Answer:

1. What are the host bind address, host port, container port, and protocol?
2. Where must the application inside listen to receive requests forwarded to the container IP?
3. From the **host**, what URL corresponds to this mapping?
4. From **another container on the same user-defined bridge**, what address/port should be used if the service name is `task-api`?
5. If the app binds `127.0.0.1:9090` inside the container, will the published mapping work reliably?
6. After changing the config to `-p 0.0.0.0:19090:9090`, which security factors must be re-reviewed?

Hint: The host flow starts at `127.0.0.1:19090` targeting container port 9090, while same-bridge clients go straight to `task-api:9090`. Changing host bind to all interfaces widens network reachability without adding app authorization.

### Exercise B — Distinguishing DNAT, SNAT, and Bridge Traffic Without Host Port NAT

Consider three requests:

1. External browser calls `https://HOST:443`, where a reverse proxy container is published `443:443`.
2. Container `api` calls `https://api.vendor.example/v1/data` over host bridge NAT.
3. Container `api` calls `http://db:5432` inside Docker's `backend` network.

Identify which paths involve **DNAT**, **SNAT/MASQUERADE**, or **internal bridge communication bypassing host published ports**. Why does case 3 not require `-p 5432:5432`? Does NAT replace TLS, auth, or database ACLs?

### Exercise C — Host Connects, External Clients Do Not

Given:

```text
docker port web:
  80/tcp -> 127.0.0.1:18088

curl http://127.0.0.1:18088/ on host:
  HTTP 200

curl http://HOST_LAN_IP:18088/ from another laptop:
  Connection refused or timeout
```

Identify the primary hypothesis from the loopback port binding. Should you turn off the firewall or immediately switch to `-p 18088:80`? If the business **genuinely needs LAN access**, propose a controlled change sequence checking IPv4/IPv6, host firewalls, Docker Engine version, and network policies.

### Exercise D — `ufw deny`, Yet the Container Port Remains Reachable

A Linux VM uses a Docker bridge with published port `0.0.0.0:18088:80`. The operator believes `ufw deny 18088` blocks all requests, yet a LAN client still connects.

1. Why might a host **INPUT** rule miss the FORWARD path after DNAT?
2. If Docker uses the **iptables firewall backend**, what role does `DOCKER-USER` play? Why might the destination port at the filtering point already be container port 80 rather than host port 18088?
3. If Docker uses the **nftables backend**, should you manipulate `DOCKER-USER` the same way as with iptables?
4. Describe a **read-only** investigation before proposing a policy change.

Do not make real firewall changes just to answer this exercise; analyze it conceptually using network hooks.

### Exercise E — API Calling DB via `localhost`

Compose file (abbreviated):

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: localhost
      DB_PORT: "5432"
  db:
    image: example/postgres:1.0
```

Suppose `api` and `db` share the project's default network and Postgres listens on the right network interface. Why is `DB_HOST=localhost` wrong inside the API container? What name should replace it? Is `ports: ["5432:5432"]` needed on the database for the API to connect? Outline how to verify DNS + TCP/DB readiness before touching firewalls.

The `example/*` images are illustrative, not a production PostgreSQL deployment guide.

### Exercise F — Egress Fails While Ingress Works

A web service is published on the host and serves HTTP 200, yet calls to an external billing API time out. Plan checks across DNS resolvers, container default routes, egress policies, `internal` networks, SNAT/MASQUERADE, VPN/proxy/TLS, and conntrack quotas. Why does adding `-p 443:443` to the web container **not fix** an outbound HTTPS call?

### Exercise G — Separating Firewall Errors from Application Errors

Classify these symptoms:

| Symptom | Likely failing layer |
| --- | --- |
| DNS fails to resolve FQDN | DNS prior to socket creation |
| TCP `connection refused` from right IP | Listener / host port / proxy reject or local reject |
| TCP timeout only from external network | Routing / firewall / SG / LB or host binding |
| HTTP `401/403` | Request reached HTTP layer, rejected by policy/auth |
| HTTP `502` | Reverse proxy received invalid/no upstream response |
| HTTP `504` | Upstream did not reply before timeout |
| `curl` inside container to `127.0.0.1` works, via container IP fails | Listener bound to container loopback |
| `wget http://web:80` works on bridge, `curl HOST:18088` fails | Host publish / DNAT / proxy / firewall, not internal DNS |

Pick **two follow-up verification commands** for each case and explain which layer they check. Do not treat a successful `ping` as proof a TCP application works.

### Exercise H — Designing a Secure Production Path

A system has an Nginx ingress, API, PostgreSQL, and an outbound job fetching external data. Propose:

- Which services publish host ports (if any), and what source restrictions apply?
- Which services communicate purely over Compose networks/service names?
- Which credentials/accounts need auth/TLS independent of NAT?
- Which firewall layers need review across cloud/LB/host/Docker?
- What tests should run from an authorized external machine, from the reverse proxy, and from the API?
- On rollback, which policies must be preserved so new ports are not opened and connectivity is not broken?

### Practical Assessment Rubric

| Competency | Passing evidence |
| --- | --- |
| Reading `-p` accurately | Distinguishes host IP/port, container IP/port, and protocol |
| Distinguishing NAT | Explains ingress DNAT, egress SNAT, and conntrack |
| Separating network flows | Knows container-to-container connectivity needs no host port |
| Understanding firewall hooks | Knows INPUT differs from FORWARD and DNAT can precede filtering |
| Backend awareness | Does not misuse `DOCKER-USER` on native nftables |
| Security | Publishes minimally, verifies IPv4/IPv6 and host/cloud rules |
| Diagnostics | Compares tests from host, remote client, and same-bridge container |
| Compose | Uses `ports`, `expose`, and networks for their intended purposes |
| Operational discipline | Never flushes firewalls or uses privileged/host network as a "quick fix" |

## 14. Summary

NAT and firewalls shape request paths because they **translate addresses/ports, route packets, and enforce traffic policies** between clients, the Docker host, and container network namespaces. Published host ports typically rely on DNAT or an appropriate forward/proxy mechanism, while outbound bridge traffic normally relies on SNAT/MASQUERADE. Conntrack manages return paths for NATed flows.

The most critical principle is **matching the traffic path**: an external client hitting a published host port differs from Container A calling Container B on a user-defined bridge, and differs from a container making outbound calls to the Internet. `EXPOSE` does not publish; `-p` does not create a listener; `localhost` differs in each namespace; publishing on `0.0.0.0` widens the attack surface. Because Docker Engine supports different firewall backends, never generalize a single iptables rule to every environment.

Diagnostic workflows should progress from **context and endpoint → port binding → listener → network membership/DNS → NAT/filtering/routing → TLS/app response**, testing from the actual origin. In production, define topologies declaratively in Compose or an orchestrator, minimize published ports, and verify actual host and cloud firewall policies.

## References

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network drivers, internal communication, DNS, and port publishing.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host binding, IPv4/IPv6, NAT/routing modes, and reachability scope.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): iptables/nftables backends, bridge forwarding, `DOCKER-USER`, and firewall interactions.
- [Docker Docs — Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/): constraints and designing user filtering rules on the native nftables backend.
- [Docker Docs — Bridge driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges, external connectivity, and network options.
- [Docker Docs — Host driver](https://docs.docker.com/engine/network/drivers/host/): host networking behavior and why bridge publishing does not apply.
- [Docker Docs — `docker run`](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--publish-all`, `--network`, and runtime options.
- [Docker Docs — `docker port`](https://docs.docker.com/reference/cli/docker/container/port/): container port mappings.
- [Docker Docs — Dockerfile `EXPOSE`](https://docs.docker.com/reference/dockerfile/#expose): image port metadata without host publishing.
- [Docker Docs — Compose services: `ports`, `expose`, `network_mode`](https://docs.docker.com/reference/compose-file/services/): declaring host mappings and service settings.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, networks, and internal communication ports.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): privilege limits and rootless networking.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): Linux VM forwarding and host/container reachability.
