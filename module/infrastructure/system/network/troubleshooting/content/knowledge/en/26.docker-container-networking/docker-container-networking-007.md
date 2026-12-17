# Analyzing NAT, Firewalls, and Ports on the Inbound Path to a Container

A web service running in Docker responds normally when calling `http://127.0.0.1:8080/health` **from inside the container**, yet users on another machine cannot reach `http://192.0.2.10:8443/health`. A technician sees `EXPOSE 8080` in the app config and concludes the firewall is blocking port 8080. In reality, `EXPOSE` does not create a public port; the container may be listening only on `127.0.0.1:8080`, or Docker may have published **host port 8443 → container port 8080** via DNAT while packets are blocked at another boundary. Blindly opening host port 8080 on the firewall will not necessarily fix the issue and can widen the attack surface.

This lesson belongs to the **Docker and Containers** chapter of the `NETWORK_TROUBLESHOOTING` module. Consistent with module goals, learners start from symptoms and blast radius, then use IP, routing, TCP, NAT/conntrack, firewalls, packet captures, and logs to isolate the fault instead of flushing rules or changing configs by guesswork. The focus is on **analyzing NAT, firewalls, and ports on the inbound path to a container** in Linux Docker bridge networking; host, rootless, IPv6, and implementation variants are also distinguished to avoid applying the wrong model.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish host IP, host port, container IP, container port, published port, and what the app is actually listening on.
2. Explain why `EXPOSE`, `-p`/`--publish`, `-P`/`--publish-all`, and Compose `ports` are not synonymous.
3. Read `docker ps`, `docker port`, `docker inspect`, network configs, and sockets inside containers.
4. Sketch the packet path across the host interface, netfilter DNAT, route/`FORWARD` decisions, Docker bridge/veth, and network namespace, while noting the userland proxy variant.
5. Distinguish outbound SNAT/MASQUERADE from reverse translation of an inbound DNAT connection.
6. Understand why a firewall rule applied only at `INPUT` does not necessarily govern packets forwarded to a container.
7. Inspect iptables/nftables firewalls, Docker-managed chains, `DOCKER-USER` (if supported by the backend), and conntrack without modifying rules.
8. Pick pre/post-DNAT capture points, correlate TCP 5-tuples and timestamps, and pinpoint where packets are blocked or lost.
9. Distinguish IPv4/IPv6 host-published ports, localhost/all-interface binds, bridge/host/rootless, container-to-container, and proxy/ingress.
10. Investigate TCP vs. UDP differences, return routing, DNS/TLS/HTTP, and loopback-only application binds.
11. Run read-only diagnostic commands or bounded TCP/HTTP probes on authorized systems.
12. Write an incident report containing hypotheses, evidence, unproven aspects, change owners, and post-checks.

> **Safety:** IPs `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation ranges; `172.18.0.0/16` and container names in this lesson are examples only. Diagnostic outputs can expose IPs, hostnames, rules, and sensitive data; run only in authorized environments. Never run new `docker run -p`, edit Compose, restart Docker, flush `iptables`/`nftables`, disable UFW/firewalld, change `ip_forward`, edit `DOCKER-USER`, or clear conntrack on production for a “quick fix.” Such changes require owner review, rollback, and security verification.

---

## 2. Distinguish Four Addresses/Ports Before Investigating

Suppose an app inside a container listens on TCP `8080`, and Docker publishes from host `192.0.2.10:8443` to container `172.18.0.5:8080`.

```text
External client                   Docker host                     Container
198.51.100.25:52344          192.0.2.10:8443               172.18.0.5:8080
       |                           |                               |
       | SYN dst 192.0.2.10:8443   |                               |
       +-------------------------->| netfilter DNAT/proxy          |
                                   | dst -> 172.18.0.5:8080       |
                                   +------------------------------>|
                                   |             TCP listener 0.0.0.0:8080
       <-----------------------------------------------------------+
                 Reply tracked/retranslated as applicable
```

Record clearly:

| Component | Example | Question |
|---|---|---|
| Client source | `198.51.100.25:52344` | Where does the real client come from? Behind client-side NAT? |
| Host destination | `192.0.2.10:8443` | Which host IP/port is published? |
| Container destination | `172.18.0.5:8080` | Is this the real backend and listener? |
| Protocol | TCP | Do rules/tests match TCP rather than confusing UDP? |
| Network | Docker bridge `app-net` | Does the host have a route/veth into that subnet? |
| Application bind | `0.0.0.0:8080` inside container | Does the app accept connections to the container IP? |
| Source after proxy/NAT | Path-dependent | Does the container see the original client IP? |
| TLS/HTTP identity | `api.internal.example` | Do SNI/Host match the endpoint? |

Host port and container port **do not have to match**. External callers dial TCP/8443, while inside the container the app receives TCP/8080. A firewall rule matching TCP/8080 on the Internet interface may not match the **pre-DNAT** destination, whereas a `FORWARD` rule after DNAT sees container destination port 8080.

### 2.1. A Container Can Have Multiple IPs/Network Paths

A container can attach to multiple Docker networks, each providing its own address and interface. In bridge networking, the default bridge is normally named `docker0`, while a **user-defined bridge** usually has a name like `br-<id>`. Never conclude all traffic traverses `docker0`; inspect actual network info and verify the capture point.

### 2.2. Port Numbers Belong to an Endpoint and Protocol

TCP/8443 and UDP/8443 are two separate services. `docker port` or `docker inspect` may show `8080/tcp` and `8080/udp`; never merge them. DNS/QUIC/game servers commonly use UDP; HTTP/1.1 and HTTP/2 commonly use TCP/TLS, while HTTP/3 uses QUIC/UDP. A successful TCP SYN does not prove UDP on the same port number works.

## 3. EXPOSE, Publish, and Listen: Three Concepts Never to Confuse

### 3.1. EXPOSE Is Metadata, Not Opening a Public Port

In a Dockerfile, the following instruction documents the app's expected port:

```dockerfile
EXPOSE 8080/tcp
```

This is image metadata; it **does not force a process to listen** and **does not publish a host port**. The container listens only if the app actually opens a socket; Docker creates a host mapping only via publish/config flags.

### 3.2. `-p` Maps `hostIP:hostPort:containerPort/protocol`

Illustrative syntax—**not a command to execute during diagnosis**:

```text
-p 192.0.2.10:8443:8080/tcp
```

Meaning: accept TCP connections on `192.0.2.10:8443` on the Docker host and deliver them to container TCP/8080 per supported networking mode/implementation. It does not mean the app inside the container must listen on port 8443.

Shorthand form:

```text
-p 8443:8080
```

This may bind the host port across host addresses per the default binding—often `0.0.0.0` when no host IP is given, though it can vary by Docker daemon/network config and IPv6. Therefore **never assume** omitting the host IP means localhost-only or always all interfaces; inspect the actual published binding.

### 3.3. Compose `ports` and `expose`

YAML example **for explanation only**, not to apply to real systems:

```yaml
services:
  web:
    image: example/web:latest
    ports:
      - "192.0.2.10:8443:8080/tcp"
    expose:
      - "8080"
```

In Compose, `ports` requests host publishing, whereas `expose` documents ports inside the network for the service; `expose` **does not create a host mapping**. Containers on the same network can reach each other by container IP/service name on internal ports **without publishing**, subject to isolation/policy and listeners.

### 3.4. `-P` or `publish-all`

`-P`/`--publish-all` can automatically publish ports declared via `EXPOSE` to Docker-chosen host ports. Host ports can therefore **differ and change when the container is recreated**. Seeing `0.0.0.0:32770->8080/tcp`, do not hardcode `host:8080`; read `docker port`/inspect.

### 3.5. Container App Must Listen on an Appropriate Address

Inside the container namespace:

```text
Application listener: 127.0.0.1:8080    (only container loopback)
Docker forward target: 172.18.0.5:8080 (container eth0 address)
```

If the app binds only `127.0.0.1`, `curl http://127.0.0.1:8080` **inside** can PASS while host publishing to `172.18.0.5:8080` still FAILS. Verify `ss -lnt` inside the container, app bind config, and packets reaching the container interface.

Never change app bind to `0.0.0.0` unconditionally: doing so widens listening scope and requires network/firewall/authentication controls.

## 4. Read Real State Before Blaming the Firewall

On a Linux Docker host, read-only commands:

```bash
# List status, names, published ports
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Port mappings of a specific container
docker port webapp

# Port binding and network endpoint metadata, JSON output
docker inspect --format '{{json .HostConfig.PortBindings}}' webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# Actual network mode
docker inspect --format '{{.HostConfig.NetworkMode}}' webapp
```

Simulated output:

```text
docker ps:
  NAMES   STATUS         PORTS
  webapp  Up 2 hours     192.0.2.10:8443->8080/tcp

docker port webapp:
  8080/tcp -> 192.0.2.10:8443

NetworkSettings.Networks:
  app-net => IPAddress 172.18.0.5
```

**Do not read only the `PORTS` column of `docker ps`**: it can list exposed `8080/tcp` **without** `hostIP:hostPort->...`. If an image has `EXPOSE` yet `docker port webapp` shows no mapping, remote clients do not automatically have a path to host port 8080.

### 4.1. Docker Context and Target Host

The `docker` CLI may connect to a remote Docker daemon via a context; `docker ps` could list containers on **a different host** from where you run `ip route` or `tcpdump`.

```bash
# Inspect active Docker context/endpoint only
docker context show
docker context ls

# Docker Engine info if permitted by policy
docker info
```

`docker info` can contain sensitive metadata; store only needed fields. Confirm that Docker daemon, published host IP, and host network commands all target **the same system** before comparing outputs.

### 4.2. Is the Right Version/Service Running?

An old container may still publish the port while the app has crashed, lacks a listener, or fails health checks.

```bash
docker ps --filter name=webapp
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' webapp
```

The health inspect command above works only if the container **defines a `HEALTHCHECK`** and the `Health` field exists; inspect `State` as JSON to avoid missing-field errors:

```bash
docker inspect --format '{{json .State}}' webapp
```

`docker logs` can contain tokens, customer data, and headers; read only authorized time ranges and never paste entire log files into public tickets.

## 5. Determine Networking Mode Before Sketching the Packet Path

| Mode/case | What does a published port mean? | Observation boundaries |
|---|---|---|
| Default/user-defined bridge | Host port usually NATed/proxied to container IP:port | Host firewall, bridge/veth, container namespace |
| Linux host networking | Container shares host network namespace; publish flags do not apply like bridge | Host listener and host firewall; no standard bridge DNAT |
| None | No ordinary network interface beyond loopback | Cannot publish externally by default |
| Rootless Docker | User-mode networking/port forwarding differs from rootful Linux netfilter | RootlessKit, `slirp4netns`/`pasta`, and user service |
| Docker Desktop | Containers run inside a separate VM/network backend | Host OS, VM networking, Desktop port forwarding |
| Overlay/Swarm ingress | Published service port may traverse routing mesh/IPVS/overlay | Multiple nodes, VIP/tasks, ingress policy |
| macvlan/ipvlan | Container may join L2/L3 directly per config | Does not go through bridge DNAT by default |
| Internal user-defined bridge | May restrict external connectivity | Check gateway/routing/firewall/network options |

**The main exercise** assumes **rootful Linux Docker Engine, bridge driver, and a published TCP port**. Never copy `DOCKER-USER`/bridge forwarding conclusions straight to host network, rootless, Desktop, or Swarm without verifying the implementation.

## 6. Typical Processing Chain of an Inbound Packet

In a rootful Linux Docker bridge deployment using netfilter NAT, picture:

```text
Client SYN: 198.51.100.25:52344 -> 192.0.2.10:8443
                            |
                     [HOST eth0 RX]
                            |
                     [PREROUTING NAT]
                      DNAT destination
                            |
               172.18.0.5:8080
                            |
                     [ROUTING DECISION]
                     Forward to br-app
                            |
                     [FORWARD FILTER]
                  Docker/firewall policy
                            |
                        [BRIDGE/veth]
                            |
                 [CONTAINER eth0 RX]
                            |
              socket listener 172.18.0.5:8080
                            |
                        [TCP response]
                            |
                  conntrack reverse NAT
                            |
Client sees: reply from 192.0.2.10:8443 (normal published flow)
```

This is a **typical logical model**, not an invariant hook ordering across every version/backend:

- Depending on iptables vs. nftables backend, Docker uses different chains/rules.
- Host-local clients usually traverse `OUTPUT` NAT or a userland proxy rather than the inbound `PREROUTING` path.
- A userland proxy can open its own socket/process and create **two separate connections** across two legs.
- Rootless/Desktop/Swarm use different forwarding mechanisms.
- Native IPv6 routing, bridge gateway modes, or direct routing may not match the IPv4 DNAT example.
- Cloud/provider firewalls or host input ACLs can drop packets **before** they ever touch the Docker bridge.

When confirming reality, **measure at each boundary** rather than assuming everything from the diagram.

### 6.1. Original Tuple and Translated Tuple

Pre-DNAT:

```text
SRC 198.51.100.25:52344 -> DST 192.0.2.10:8443/TCP
```

Post-DNAT:

```text
SRC 198.51.100.25:52344 -> DST 172.18.0.5:8080/TCP
```

Reply packets on the same connection undergo conntrack reverse translation as appropriate so the remote client sees replies from the published host endpoint. Seeing the container reply from `172.18.0.5:8080` in a bridge capture **does not mean Internet clients directly see** that private source.

### 6.2. INPUT or FORWARD Decision?

When a packet arrives at `hostIP:hostPort` and **is DNATed to `containerIP`** before the routing decision, the translated destination is no longer host-local: the packet normally takes the **`FORWARD`** path, not `INPUT` alone. An `INPUT` allow rule for TCP/8443 does not prove the packet passes `FORWARD` and Docker-managed chains.

With a **userland proxy**, the host may hold a local listener so incoming packets enter `INPUT`, and then the proxy opens a separate connection to the container. Therefore never force a single netfilter model onto every deployment.

## 7. NAT: DNAT Differs from SNAT/MASQUERADE

- **DNAT**: rewrites destination IP/port for inbound packets (e.g. `hostIP:8443 → containerIP:8080`).
- **SNAT**: rewrites source IP/port, commonly for egress or certain hairpin/bridge scenarios.
- **MASQUERADE**: an SNAT variant picking the source address of the egress interface, common for container outbound traffic.
- **Conntrack**: tracks connections, storing translation/state for packets in both directions.

When a container initiates an Internet connection:

```text
Container 172.18.0.5:51515 -> Remote 203.0.113.50:443
 Host egress may SNAT/MASQUERADE 172.18.0.5 -> 192.0.2.10
```

When a remote client accesses a **published host port**, never say “MASQUERADE from container to host is the publish mechanism.” Inbound uses DNAT/port forwarding per deployment; return traffic uses reverse mapping on the tracked connection, with possible additional SNAT in hairpin/proxy cases.

**Key takeaway:** write out **both tuples** (pre/post-NAT) and never expect IPs across captures to stay identical.

## 8. Right Port Yet Wrong Bind Address on the Docker Host

Common host bindings:

| Observed host binding | Expected inbound reachability |
|---|---|
| `127.0.0.1:8443->8080/tcp` | Host loopback; normally not directly exposed to remote hosts |
| `192.0.2.10:8443->8080/tcp` | Specific host IP, subject to routing/firewall and Docker version |
| `0.0.0.0:8443->8080/tcp` | All IPv4 host addresses per effective configuration |
| `[::]:8443->8080/tcp` | IPv6 bind; dual-stack behavior depends on backend/config |
| `32770->8080/tcp` | Auto-selected host port under `publish-all` |
| `8080/tcp` (no arrow) | Exposed/declared port, not necessarily host-published |

Never treat `0.0.0.0` as “the IP clients should connect to.” Clients need a routable Docker host address or ingress; `0.0.0.0` is a bind wildcard, not a valid network destination.

### 8.1. 127.0.0.1 Is Not the Only Security Control

Publishing on `127.0.0.1` normally aims to restrict access to the host itself, yet older Docker versions, L2-adjacent networks, direct routing, or proxies/backends can create exceptions. Security must rely on threat modeling, firewall policy, authentication, and actual Engine/OS version; never assume localhost binding guarantees total isolation in every setup.

### 8.2. Host IP Is the Host's IP, Not the Container's

Syntax:

```text
192.0.2.10:8443:8080
```

The first field is the host IP used for publishing, not an IP inside the container. If the host loses that IP via DHCP/failover, the mapping may stop working as expected. Check `ip -br addr`, Docker bindings, and routing/NAT; never edit `hostIP` in Compose without checking owner/HA.

## 9. Port Inside the Container: Verify the Real Listener

Verify both service state and sockets **inside the container's network namespace**.

```bash
# Image-dependent; ss may not be installed
docker exec webapp ss -lnt

# Bounded process/container state and logs, requires authorization
docker inspect --format '{{json .State}}' webapp
docker logs --since 10m --tail 100 webapp
```

Simulated output:

```text
State: LISTEN local address 127.0.0.1:8080
State: LISTEN local address 0.0.0.0:8080
```

These are **two opposing hypothetical states**, not two lines expected simultaneously. An app listening only on container loopback can still PASS when called from inside the container:

```bash
# Only if image has curl and test endpoint is authorized
docker exec webapp curl --max-time 5 -fsS http://127.0.0.1:8080/health
```

Yet that PASS does not prove the app listens at `172.18.0.5:8080` for Docker DNAT. Test the container IP separately from an appropriate vantage point, or inspect socket binds and captures.

### 9.1. Minimal Images May Lack ss, curl, sh

Distroless/scratch images often lack a shell and diagnostic tools. `docker exec webapp ss` failing with “executable not found” **does not prove** the network is broken. Rely on app logs, metrics, `docker inspect`, and authorized host/namespace captures rather than installing packages into production images just to diagnose.

### 9.2. 0.0.0.0 Inside the Container Does Not Publish a Host Port

An app listening on `0.0.0.0:8080` accepts traffic on matching IPv4 addresses inside the container namespace, yet if Docker has not published a port, external callers will not automatically be routed/NATed in. **Listener** and **host publishing** are two independent requirements.

## 10. Host Listener: Why Might Host `ss` Not Show 8443?

In kernel DNAT mode, the host may have no userspace process `LISTEN`ing on `:8443`. Packets are DNATed/routed directly to the container socket. Therefore:

```bash
# Reads host sockets only; absence does not prove port isn't published
sudo ss -lntp
```

If `ss` shows no `0.0.0.0:8443` while `docker port webapp` and NAT rules exist, that can be valid behavior. If `docker-proxy` (userland proxy) is active, the host may show the proxy process listening on the port.

**Never substitute a single host `ss` command for `docker port` + NAT/firewall + container `ss`.** Conversely, a process `LISTEN`ing on `:8443` on the host does not guarantee Docker publishes to the right container; it could be another service or a misconfigured proxy.

## 11. Why Remote, Host-Local, and Container-Local Tests Differ

Three tests are frequently conflated:

| Call origin | Target address | What is primarily tested |
|---|---|---|
| Inside container | `127.0.0.1:8080` | App loopback listener |
| On Docker host | `172.18.0.5:8080` | Direct host→container bridge route when supported |
| On Docker host | `127.0.0.1:8443` | Host-local published path via `OUTPUT`/proxy if bound suitably |
| On Docker host | `192.0.2.10:8443` | Host-local access to host published address |
| Remote client | `192.0.2.10:8443` | Full ingress path from external network |
| Remote client | `172.18.0.5:8080` | Only if direct routing to container subnet is explicitly configured/allowed |

Host-local requests **do not necessarily traverse the same netfilter hooks and firewalls** as remote requests. Thus “`curl` on host PASSES” does not disprove firewall/cloud ACL drops on remote ingress.

For remote callers, public IPs/edge forwarders may be NATed by routers/clouds before reaching the Docker host; never assume source/destination seen on the Docker host match the external client verbatim.

## 12. Structuring Diagnosis by Boundary

Before running probes, divide the path into boundaries to pinpoint where packets disappear:

```text
A. Client network -> upstream router/cloud firewall
B. Router/cloud -> Docker host NIC
C. Host NIC -> DNAT/policy routing
D. Host FORWARD -> Docker bridge/veth
E. Container eth0 -> listening socket
F. Application -> TLS/HTTP response
G. Container reply -> reverse NAT -> client
```

Each boundary has distinct verification evidence:

- A/B: traceroute/path, upstream ACL/security group counters, ingress capture.
- C: published host binding, NAT rules, conntrack original/reply tuples.
- D: `FORWARD`/filter/`DOCKER-USER` or nftables policy, bridge/veth capture.
- E: container IP, listening port/interface, endpoint app health.
- F: TLS SNI/certificate, HTTP status, app logs.
- G: reply TCP seq/ack, NAT state, egress interface, client capture.

The goal is not finding one rule to blame, but confirming **which boundary packets reached and where they vanished or changed tuples**.

## 13. Reading NAT Rules and Firewall Rules on the Docker Host

On rootful Linux Docker Engine, Docker can manage firewall/NAT rules to publish ports and isolate bridges. However, the backend may be **iptables**, iptables frontend over nftables, or Docker's **nftables backend** depending on config/version. Never assume every host has chains named `DOCKER` or `DOCKER-USER` in the same layout.

### 13.1. When the Backend Uses iptables

The following commands are **read-only** and alter no rules:

```bash
# NAT chains/rules; can be long and expose infrastructure info
sudo iptables -t nat -S

# Filter forwarding policy/rules
sudo iptables -t filter -S FORWARD

# If DOCKER-USER exists on the active backend
sudo iptables -t filter -S DOCKER-USER

# IPv6 if used and backend has ip6tables
sudo ip6tables -t filter -S FORWARD
sudo ip6tables -t nat -S
```

Not all commands succeed on every backend: `iptables: No chain/target/match by that name` may mean **that chain does not exist in the active ruleset**, not that Docker networking is broken.

Read rules carefully for:

- Actual chain/table, hook, and jump order.
- Source/destination interface, protocol, source/destination IP:port matches.
- Host NAT rules **pre-DNAT** vs. filter rules inspecting packets **post-DNAT**.
- Rule hit counters (if supported) before/after a controlled probe.
- Accept/drop/reject policies, `ct state established/related`, and direct routing.
- Docker-managed rules can be regenerated when daemon/containers/networks change.

### 13.2. When Using nftables

Observe when the host uses nftables:

```bash
# Read-only; output can be long, requires appropriate privileges
sudo nft list ruleset
```

With Docker's nftables backend, table/chain names and hooks differ; inserting user policy also differs. In particular, **`DOCKER-USER` is not the default equivalent mechanism for the nftables backend**. Never create a `DOCKER-USER` chain manually inside nftables expecting Docker to jump to it automatically.

Docker can use nftables-native rules or `iptables-nft` compatibility to populate chains in nftables. **The `nft` tool name alone does not reveal rule ownership**; check `docker info`, authorized Engine/backend config, ruleset, and version. `iptables -S` and `nft list ruleset` may display overlapping layers—avoid double-counting.

### 13.3. Rules Owned by Other Tools

A host may also have:

- UFW or firewalld.
- Docker-managed bridge isolation.
- Cloud security groups, network ACLs, provider edge firewalls.
- CNI/eBPF/XDP/tc policies.
- VPN overlays, WireGuard/IPsec.
- Reverse proxies/WAFs/rate limiters.

**Never conclude “there is no firewall” when `iptables -S` is empty.** Upstream/cloud filters may drop before the host, while nftables backends hold rules separate from legacy iptables.

## 14. DOCKER-USER: Understanding Purpose and Limits

On Linux Docker using the **iptables backend**, the `DOCKER-USER` chain typically lets operators place filter policies on **forwarded** traffic ahead of certain Docker-managed forwarding rules. It is commonly used to control packets entering published containers without editing Docker-managed chains directly.

However, verify:

1. The host actually uses a backend containing `DOCKER-USER` and calls it from `FORWARD`.
2. The real flow traverses forwarding rather than a host-local proxy listener.
3. Rules at the filter stage see **post-DNAT** tuples.
4. Rule placement relative to conntrack/state conditions in the chain order.
5. Separate IPv4 and IPv6 rules if needed.
6. Docker daemon/Engine version and firewall manager effects on implementation.

### 14.1. Which Destination Port Do Filter Rules See?

Suppose a remote client calls:

```text
Original:   198.51.100.25:52344 -> 192.0.2.10:8443
Translated: 198.51.100.25:52344 -> 172.18.0.5:8080
```

In `FORWARD` post-DNAT, packets normally carry **destination port 8080**, not 8443. Therefore a rule filtering `--dport 8443` in `FORWARD` may not match DNATed packets as an operator expects.

When policy needs to match the **pre-DNAT** destination, conntrack stores original destination/port and iptables conntrack matchers have fields for original destination/port. However, matching conntrack original tuples has performance and backend considerations; this lesson covers **reading state** only, not inserting new rules.

**Trap:** “UFW already allowed TCP/8443 on `INPUT`, so the container definitely receives it”—false if packets traverse `FORWARD`/Docker chains governed by other policies.

### 14.2. Never Insert Rules Directly into Docker-Managed Chains

Docker can recreate/adjust rules when networks or containers change. Editing Docker-managed chains directly risks overwrites or breaking other networks. The owner must determine firewall ownership, engine backend, policy tooling, and rollback, rather than hand-deleting a rule because it says `DROP`.

## 15. UFW and firewalld: Why Rules That Look Right May Not Take Effect

Some systems configure UFW solely with `INPUT` rules, while published Docker traffic is DNATed/forwarded via separate Docker rules and chains. Thus **`ufw status` alone** does not prove a published port is blocked or allowed.

Read-only observations on matching systems:

```bash
# Read host firewall status only
sudo ufw status verbose

# If host uses firewalld, runtime zone info
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all

# Cross-check actual ruleset
sudo iptables -t nat -S
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

Docker can integrate with firewalld depending on version/config—for example placing bridge interfaces in a dedicated zone. **Do not call every firewalld setup broken** just because of an unfamiliar zone name.

When remote fails while host-local `curl` PASSES:

- Capture on the **host external NIC** to see if SYN arrives.
- If SYN does not reach the NIC, investigate cloud SG/router/edge ACLs before UFW.
- If SYN arrives, inspect NAT translation, `FORWARD`/drop counters, and bridge capture.
- If the bridge receives SYN, inspect container listener, replies, and app.
- If TCP completes yet HTTP returns 403, inspect app/WAF/authz rather than IP firewalls alone.

**Never run `ufw disable` or `systemctl stop firewalld`** to test blindly; doing so can expose the entire host and alter behavior across many apps.

## 16. Conntrack: Connection State and Bidirectional Mapping

Connection tracking (conntrack) maintains flow/NAT translation state along the Linux netfilter path. For a published-port flow, inspect **original tuple**, **reply tuple**, and TCP state.

Logical example:

```text
Original request:
  198.51.100.25:52344 -> 192.0.2.10:8443

After DNAT:
  198.51.100.25:52344 -> 172.18.0.5:8080

Expected reply through connection:
  172.18.0.5:8080 -> 198.51.100.25:52344
  Reverse NAT as appropriate:
  192.0.2.10:8443 -> 198.51.100.25:52344
```

Real conntrack records can show different original/reply fields depending on NAT, TCP state, routing, proxy/hairpin, and tool version. Never infer **application success** merely because a conntrack entry exists.

### 16.1. Narrowly Scoped State Inspection

When approved by owner and `conntrack-tools` is present:

```bash
# Read-only, filtered by protocol and client source; still contains infra details
sudo conntrack -L -p tcp --orig-src 198.51.100.25

# Conntrack stats if authorized/available
sudo conntrack -S

# Current usage and ceiling via read-only sysctl
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

`--orig-src` syntax depends on `conntrack` version; check tool help on the host if needed. `conntrack -L` can be expensive on hosts with large tables, so avoid running it continuously or unfiltered in production.

### 16.2. Missing Entries Do Not Always Mean “Firewall Drop”

A conntrack entry may be absent because:

- It was never created because packets never reached the host.
- It expired before the investigator ran the command.
- It does not exist because the flow used a userland proxy or another non-netfilter path.
- It was bypassed via `notrack` or offload mode.
- It is tracked inside another network namespace.
- The filter targeted the wrong original tuple.

If `nf_conntrack_count` approaches `nf_conntrack_max`, that signals **table-pressure risk**, not automatic proof a specific packet was dropped. Verify with counters, kernel logs, timelines, and captures.

**Never run `conntrack -F` or delete entries** in this exercise; doing so breaks live sessions and destroys evidence.

## 17. Two Capture Points: Pre-DNAT and Post-DNAT

Port-publishing troubleshooting works best when comparing packets at the **external NIC** and **Docker bridge/veth**.

Suppose:

- Client `198.51.100.25`.
- Host external `eth0`, IP `192.0.2.10`.
- Host published TCP/8443.
- Container IP `172.18.0.5`, port TCP/8080.
- Docker bridge interface `br-app` (**illustrative name only**).

### 17.1. Capture at the External NIC

```bash
# Only when authorized; bound packet count and header snaplen
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'host 198.51.100.25 and tcp port 8443'
```

Here you expect SYN from client to `hostIP:8443` **if packets actually reach the external NIC and are not steered elsewhere beforehand**.

### 17.2. Capture at the Docker Bridge

```bash
# Bridge name must be verified from Docker network inspect first
sudo tcpdump -ni br-app -tttt -s 160 -c 100 \
  'host 172.18.0.5 and tcp port 8080'
```

Here you can see the post-DNAT translated destination `172.18.0.5:8080`. If the first capture sees SYN and the second does not, investigate NAT/`FORWARD`/route/bridge or capture drops. If both see SYN to the container with no SYN-ACK, suspect listener, container firewall, or reply path.

**Vantage warning:** `tcpdump -i any` on Linux can display the same flow multiple times across bridge/veth and cooked link types; never treat duplicate records as network retransmissions without separating interfaces. NIC offload can also alter apparent checksums/packet lengths in host captures.

### 17.3. Distinguishing Real Drops from Capture Gaps

If no packets appear:

- Right interface/veth and network namespace?
- Right TCP/UDP port on **that side of DNAT**?
- Capture started before the request?
- Did BPF exclude ICMP or a TLS proxy on another leg?
- How many kernel/NIC/capture packets dropped?
- Rootless/host-network/IPv6 path?
- Did a cloud/load balancer NAT the source so the host sees a different client IP than assumed?

**Never conclude “Docker firewall drop” just because a PCAP on the wrong bridge shows no SYN.**

## 18. What Do SYN, SYN-ACK, and RST Say?

| Observation | Remaining hypotheses | Differentiating step |
|---|---|---|
| No SYN at host NIC | Upstream ACL, wrong DNS IP, client route, different host | Client capture, cloud/router logs |
| SYN at NIC, absent at bridge | Publish rule, DNAT, `FORWARD` filter, different backend | Ruleset, counters, post-DNAT capture |
| SYN reaches container IP, no SYN-ACK | Loopback-only bind, app not listening, container firewall | Container sockets, logs, veth capture |
| SYN reaches container, RST sent from container | No listener or process rejects | `ss` inside container, app logs |
| SYN-ACK leaves container, absent at host NIC | Reverse NAT, host forwarding, conntrack, routing | Reply tuples/two-sided capture |
| SYN-ACK leaves host NIC, client never receives | Upstream return path/firewall, client ACL | Client capture, router/SG logs |
| TCP handshake done, HTTP 404/403 | App routing/authz/WAF or `Host` header | HTTP request ID, backend logs |
| TCP handshake done, TLS fails | SNI/certificate/CA/mTLS, proxy | TLS diagnostics |
| Only large packets time out | PMTU/ICMP black hole, tunnel overhead | TCP MSS/PTB, two-sided capture |

Any RST must be attributed to its **true origin** in captures/logs; an RST can come from a firewall REJECT, the container TCP stack, or a proxy. An RST does not automatically mean the Docker daemon generated it.

## 19. Host-Local Traffic: OUTPUT/Hairpin Differs from Remote Ingress

When the client runs on the **Docker host itself** calling `127.0.0.1:8443` or `192.0.2.10:8443`, packets do not necessarily traverse external `eth0`. The system may use host-local NAT via `OUTPUT` or route through a userland proxy.

Therefore:

```text
Docker host local curl to 127.0.0.1:8443: PASS
Remote client curl to 192.0.2.10:8443: FAIL
```

is not contradictory. Both tests can traverse different firewall hooks; moreover, if publishing is `127.0.0.1`-only, remote FAIL is expected.

### 19.1. Hairpin from Container to Published Host Port

A container calling a published host IP:port to reach a container on the same bridge or itself may use **hairpin NAT/proxy**. This depends on bridge gateway mode, NAT rules, userland proxy, IP family, and actual network. Under hairpinning, the source IP seen by the app may be the host gateway or an SNATed address rather than the original container source.

Do not infer from a container-to-container request hitting a published host port that the remote Internet path also works. When needed, test the service name/container IP directly on the same network to separate internal discovery from published ingress without altering production endpoints against design.

## 20. Rootless Docker, Docker Desktop, and Host Networking

The rootful Linux netfilter DNAT/`FORWARD` model **does not apply verbatim** everywhere.

### 20.1. Rootless Docker

In rootless mode, the daemon/network can use RootlessKit, user-mode port forwarding, `slirp4netns`, or `pasta`. Host-port traffic to the container can flow through helper processes rather than normal root-owned Docker iptables `FORWARD` rules.

When debugging:

- Confirm Docker context/rootless status with the owner.
- `docker port` and `docker inspect` remain useful for publish intent.
- Look for listening helpers/processes if authorized rather than expecting `DOCKER-USER`.
- Check rootless networking logs/namespaces and host port bindings.
- Note what IP the container actually sees: user-mode forwarding may alter source IPs.

Never flush rootful iptables hoping to fix rootless port forwarding.

### 20.2. Docker Desktop

On Windows/macOS Docker Desktop, containers normally reside inside a separate VM/WSL/network backend. `docker0` inside the Linux VM is not an interface exposed directly on the host OS like rootful Linux. Published ports can be forwarded by Docker Desktop through multiple proxy/NAT layers.

Determine **which machine** actually listens on the host port, where the Docker context points, OS firewall rules, and Desktop port forwarding. Packet captures on a Windows host observe a different leg from captures inside the VM.

### 20.3. Host Networking on Linux

With `network_mode: host`, the container shares the host network namespace; the app listens directly on host IPs/ports. Publish flags may be ignored or inapplicable in this mode. Do not look for DNAT `host:8443 → container:8080` when the app actually listens directly on host port `8080`.

Analyze it as a host service: host `ss -lntp`, host `INPUT` firewall, TLS/app logs. Set aside the bridge model when the mode differs.

## 21. IPv6 and Dual-Stack Publishing

Never assume Docker IPv6 behaves identically to IPv4:

- The host may publish `[::]:8443` or a specific IPv6 address.
- The bridge may or may not have an IPv6 subnet/forwarding.
- The Docker daemon may use a userland proxy or IPv6 NAT/direct routing depending on config.
- An IPv4-only container with an IPv6 host bind can rely on a forwarder in some setups; do not guess from port listings alone.
- IPv6 security groups and `ip6tables`/`nftables` policies can differ from IPv4.
- Clients may prefer AAAA and take a different path from A due to Happy Eyeballs/connection logic.

Observation commands:

```bash
# Host IPv4/IPv6 addresses
ip -4 address show
ip -6 address show

# Routes and listening sockets
ip -6 route show
sudo ss -lntp

# Actual Docker published ports
docker port webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
```

If HTTPS works on A yet fails on AAAA, inspect the real remote IP, host IPv6 routes, published IPv6 bindings, v6 firewall, container v6 listener, and proxies rather than removing AAAA or disabling IPv6 host-wide without evidence and approval.

## 22. UDP Publishing Differs from TCP Publishing

A container running QUIC/HTTP3 on UDP/443 or a game server on UDP/27015 needs `/udp` mappings. A config showing:

```text
HostIP:8443 -> ContainerIP:8080/tcp
```

**does not** open `UDP/8443` or `UDP/8080`. Record the protocol when investigating:

```bash
# Inspect mappings by transport
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker port webapp
```

`nc -vz host 8443` normally tests **TCP**, not UDP forwarding. UDP has no TCP handshake; seeing no reply can stem from app protocol/timeout/response suppression, NAT/conntrack, policy, or an invalid test payload.

Never launch UDP floods or high-rate UDP tests without permission. For QUIC, use QUIC endpoint logs/`qlog` and bounded packets/counters rather than inferring from TCP health checks.

## 23. docker network inspect: Bridge, Subnet, and Options

To match the container IP to the exact bridge:

```bash
# List networks (read-only)
docker network ls

# View driver/subnet/containers/options; may contain sensitive config
docker network inspect app-net

# Select specific fields to reduce output
docker network inspect --format '{{.Driver}} {{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
```

Record:

- Network name/ID, driver, scope.
- Bridge name if configured or observed.
- IPAM subnet/gateway, container endpoint IP.
- Internal mode, IPv6 enabled.
- Gateway mode and direct routing options if present.
- Default bridge vs. user-defined bridge.
- Docker daemon firewall mode/IPv4 forwarding if authorized to check.

Do not rely on an old IP from a ticket once a container has been recreated with a new IP. On user-defined bridges, services on the same network normally use internal DNS/service discovery; host port publishing is a separate path.

### 23.1. Bridge Network Isolation Differs from a Cloud Firewall

Docker bridge separation normally prevents containers on different networks from freely talking per policy. Yet a public host port can deliberately expose an inbound entry point. Cloud security groups can still filter remote callers before packets hit the host NIC. Always inspect **both layers** when debugging, rather than claiming Docker isolation replaces external firewalls.

## 24. Reverse Proxies and Multi-Layer Port Forwarding

Systems often look like:

```text
Client HTTPS :443
       |
       v
Public Load Balancer / WAF
       |
       v
Nginx/Traefik/Caddy on Docker host :8443
       |
       v
Docker-published backend :8080 or internal service :8080
       |
       v
Application in container
```

If clients see HTTP 502, TCP/TLS to the proxy **may already succeed**, while the proxy fails reaching the backend container because:

- Proxy config mixes up host port and container port.
- Proxy sits on the same Docker network yet still points to `127.0.0.1:8080` (inside the **proxy's namespace**, not the backend).
- Container IP changed while the proxy hardcoded the old IP.
- App binds only loopback.
- Ingress firewall or container network isolation blocks it.
- HTTPS upstream uses the wrong SNI/CA.
- Backend returns 503 or is overloaded.

Separate **`client→proxy`** and **`proxy→container`** into two (or more) connections with separate IPs/ports and correlate request IDs end-to-end. Never equate HTTP 502 automatically with Docker NAT.

### 24.1. Whose `127.0.0.1` Is Inside the Proxy Container?

If reverse proxy and backend run in two separate containers:

```text
proxy container:   127.0.0.1 = proxy container itself
backend container: 127.0.0.1 = backend container itself
host:              127.0.0.1 = Docker host network namespace
```

These loopback addresses **do not point to the same place**. An Nginx upstream `http://127.0.0.1:8080` inside a proxy container will not automatically reach another container. Use the designed service/container network name when containers share a user-defined network, with matching listener port and firewall rules.

### 24.2. TLS Termination Changes What to Test

A proxy can terminate TLS on `:443` and speak plaintext HTTP/8080 upstream. If client HTTPS passes while backend HTTP fails, these are **two different protocol legs**. Never run `openssl s_client` against plaintext HTTP port 8080 and declare backend TLS broken when the backend is not configured for TLS.

## 25. Check DNS and Path to the Right Docker Host Before Tracing NAT

A hostname `api.internal.example` might return a load balancer, reverse proxy, Docker host, or CDN edge IP. Never assume the hostname points directly to `192.0.2.10` just because that host runs containers.

Questions:

1. Which hostname/URL/port is the client calling?
2. Does DNS return A or AAAA, and which IP does the real client pick?
3. Is there an upstream load balancer/WAF/VPN/NAT?
4. Is the public port `:443` or `:8443`? How many translation legs exist?
5. Do cloud SGs/edge ACLs block before the Docker host?
6. Which host does Docker context target, and which host holds the published binding?
7. Does the client have a mandatory proxy?
8. Does `curl` inherit an HTTPS proxy from environment variables?

If the hostname resolves to load balancer IP `198.51.100.10`, running `tcpdump -ni eth0 'dst host 198.51.100.10'` on the backend Docker host may **see no packets** because the LB already translated destination/source. Rely on LB target/translation logs and real backend host packets.

### 25.1. Bounded Client Request Probe

From an authorized test client:

```bash
# Example plaintext HTTP backend on hypothetical public port 8443
curl --verbose --connect-timeout 5 --max-time 15 \
  'http://192.0.2.10:8443/health'
```

Never substitute a plaintext HTTP example for a real HTTPS service. For HTTPS, use the real hostname URL to preserve SNI/Host and certificate validation:

```bash
# If public endpoint genuinely uses TLS and DNS/route are authorized
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

Inspect TCP connect, remote IP, proxy usage, TLS errors, HTTP status, and body response. Never use `-k` to hide certificate mismatches, and never bypass mandatory corporate proxies against policy.

## 26. Use Accurate Source and Destination Addresses on Both Sides of NAT

When checking firewall hit counters, distinguish tuples:

| Stage | Source | Destination |
|---|---|---|
| Client before any NAT | `198.51.100.25:52344` | `192.0.2.10:8443` |
| Host external NIC pre-Docker DNAT | May already be upstream-NATed source | Host IP:8443 |
| Host Docker bridge post-Docker DNAT | Original client source or proxy/hairpin source | ContainerIP:8080 |
| Container socket | NAT/proxy-dependent | Local listener :8080 |
| Reply before reverse NAT | ContainerIP:8080 | Client IP:52344 |
| Reply outside host | HostIP:8443 | Client IP:52344 |

If a **cloud load balancer or userland proxy** modifies source/destination at an earlier hop, assumptions about original client IP can fail. Record real captures and logs rather than matching on unverified sources.

### 26.1. When a `FORWARD` Rule Matches dport 8080 Instead of 8443

Because DNAT usually happens before the `FORWARD` filter, a rule matching `dport 8080` and the container IP matches the flow, whereas `dport 8443` at the same hook does not. That **does not mean the host isn't publishing 8443**. The host published port is the original destination pre-DNAT; the filter hook inspects the translated packet.

### 26.2. When Conntrack Lacks an Expected Entry

Check whether the connection was still alive at query time, whether a userland proxy handled the path, namespace/backend, and whether original-tuple filters matched. Never treat an absent entry in a single `conntrack -L` run as proof of a firewall DROP, especially with high table turnover/expiry or traffic never reaching the host.

## 27. Twelve-Step Diagnostic Workflow Without Editing Configurations

### Step 1 — Freeze One Specific Case

Record request timestamp, source client, hostname, URL/port/protocol, timeout/error, scope (one client or all), and request ID. Never investigate solely from “Docker port isn't working.”

### Step 2 — Identify Host and Network Mode

`docker context show`, `docker inspect ...NetworkMode`, and Docker network info. If rootless/Desktop/Swarm/host, switch to the matching path diagram instead of forcing rootful Linux bridge assumptions.

### Step 3 — Verify Actual Published Bindings

`docker ps`, `docker port webapp`, and `docker inspect .NetworkSettings.Ports`. Write **`hostIP:hostPort/protocol → containerIP:containerPort/protocol`**, never just “port 8080.”

### Step 4 — Verify Container IP and Listener

`docker inspect ...NetworkSettings.Networks`, `docker exec webapp ss -lnt` if available, app logs, and exact network namespace. Distinguish loopback `127.0.0.1` from `0.0.0.0` or container `eth0` IP.

### Step 5 — Probe Ring by Ring from Inside Out

Pick authorized probes: inside container `localhost:8080`, `host→containerIP:8080`, `host→published hostIP:8443`, `remote→hostIP:8443`. Never treat one PASS as guaranteeing other paths.

### Step 6 — Check Whether Inbound Packets Reach the Docker Host

Bounded capture at the external NIC on the **pre-DNAT** destination/port. If SYN does not arrive while the client sent it, investigate upstream routes, DNS, LB, SG, pre-host NAT, and capture accuracy.

### Step 7 — Verify DNAT/Port-Forward Implementation

Check Docker networking mode, NAT rules/port proxy. On rootful Linux iptables backend, inspect `nat` chains; on nft backend, read nft ruleset; on rootless, inspect port-forward helpers. Do not create or delete rules.

### Step 8 — Inspect `FORWARD`/Host Firewall at the Right Hook

If the path uses DNAT/forwarding, check forwarding filters, `DOCKER-USER` when the iptables backend uses that chain, nftables policies, UFW/firewalld, and Docker network isolation. Record counter deltas over the exact window rather than reading cumulative totals.

### Step 9 — Capture Post-DNAT on Bridge/veth

Confirm real bridge name; filter on `containerIP:containerPort`. If SYN arrives, check container listener/replies. If not, isolate the `NAT→FORWARD→bridge` boundary and check capture drops.

### Step 10 — Check Return Path and Conntrack

Does SYN-ACK leave the container? Does it reach the host external interface with translated source? Does it reach the client? Correlate tuples/seq/ack/timestamps, conntrack, and return routing.

### Step 11 — Separate Network from TLS/HTTP/gRPC

If TCP/QUIC transport succeeds, inspect SNI, certificates, HTTP `Host`, proxy upstreams, status codes, request IDs, and container logs. Never open ports when the backend returns authz 403.

### Step 12 — Conclude and Validate Post-Change

Report *observed / not observed / unable to test*, owner, proposed action, and rollback. After an approved change, verify both remote end-to-end TCP/TLS/HTTP and security exposure rather than checking `docker ps` and closing the ticket.

## 28. Symptom-Based Observation Questions

| Symptom | Hypothesis to test | Priority evidence |
|---|---|---|
| Inside container `curl localhost` PASSES, remote FAILS | Loopback-only listener; unpublished; firewall | Container `ss` + `docker port` + two captures |
| `docker ps` shows only `8080/tcp` | `EXPOSE` does not publish | `docker inspect .NetworkSettings.Ports` |
| Published `127.0.0.1:8443`, remote FAILS | Local-only binding | `docker port` and network security policy |
| Host `curl` published PASSES, remote FAILS | Host-local path differs from ingress; cloud SG | External NIC capture, upstream ACL |
| External NIC sees SYN, bridge does not | DNAT/`FORWARD`/bridge isolation | NAT/filter counters and bridge capture |
| Bridge sees SYN, no SYN-ACK | Container listener/namespace/app | Container sockets, logs, capture |
| Bridge sees SYN-ACK, absent at NIC | Return path/NAT/conntrack/filter | Conntrack, egress capture |
| Client TCP connects, HTTP 502 | Reverse proxy upstream/app error | Proxy access/upstream logs and backend socket |
| TCP `:8443` PASSES, UDP `:8443` FAILS | Protocol publish/ACL differs | TCP/UDP port mappings, UDP logs |
| Docker host `ss` shows no `LISTEN :8443` | Kernel DNAT may need no host listener | `docker port`, NAT rules, container listener |
| Multiple containers on subnet, only one fails | Different app listener/port bind/config | Per-container inspect/logs/capture |
| Only IPv6 FAILS | Different IPv6 binding/routing/filter | IP family, published ports, v6 capture |

This table guides **probe selection**, not guaranteed root-cause conclusions. One incident can combine DNS/IP, NAT, and TLS issues simultaneously.

## 29. Consolidated Read-Only Pass on the Host

Commands for a Linux Docker Engine environment (run only when authorized by the owner):

```bash
# Docker scope and port bindings
docker context show
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port webapp
docker inspect --format '{{.HostConfig.NetworkMode}}' webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# Identify Docker network attached to container
docker network ls
docker network inspect app-net

# Host interfaces/routes/sockets
ip -br addr
ip -4 route show
sudo ss -lntp

# Packet filtering backend varies by host; commands may not apply together
sudo iptables -t nat -S
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

Every command is **not required to succeed** across every platform; do not install missing tools by altering production images/daemons. If Docker metadata commands hit permission denied, coordinate scoped permissions with the owner rather than granting blanket root to all users.

### 29.1. Checking Signs of Container Version Drift

`docker inspect` and `docker logs --since` confirm whether a container recently recreated/restarted, changed port mappings, or runs a different image version than expected. A Compose file in a repo is not necessarily the **running** config. Always prioritize current Docker daemon inspect and owner-confirmed deploy history.

## 30. Counter Deltas: Reading Firewalls at the Right Moment

A cumulative rule counter of 100,000 hits **does not prove** the failing request just matched that rule; hits can span days and many flows.

Procedure:

1. Record timestamp T0 and read rule counters on the relevant chain/hook.
2. Send **one** authorized TCP/HTTP probe from the identified source client.
3. Record timestamp T1 and read counters a second time.
4. Compute the delta for that **specific rule** while accounting for background/cross traffic.
5. Correlate packet capture/conntrack to prevent confusing unrelated flows matching the same rule.
6. Never zero counters with state-changing flags because that erases baselines.

For iptables, read counters with read-only list commands:

```bash
# View counters only; NEVER add -Z (zero)
sudo iptables -t filter -L FORWARD -n -v -x

# DOCKER-USER only when that chain actually exists
sudo iptables -t filter -L DOCKER-USER -n -v -x
```

If Docker uses the nftables backend, read nft counters per the real ruleset; never assume every rule enables counters. **Counters not incrementing** can mean packets never reached the hook, matched a different tuple, hit fast-path/offload, or you inspected the wrong backend.

## 31. Docker Daemon May Manage `ip_forward` and `FORWARD` Policy

Rootful Linux Docker Engine configurations may require IPv4 forwarding for bridge networking, and on startup Docker/network setup may manage sysctls/firewall policies per version/backend. A default `FORWARD` policy of `DROP` does not automatically prove container networking fails; Docker may install explicit allow chains for specific traffic.

Inspection commands:

```bash
# Read-only kernel forwarding status
sysctl net.ipv4.ip_forward

# IPv6 forwarding, meaningful only when host uses IPv6
sysctl net.ipv6.conf.all.forwarding

# Read-only filter routes/rules
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

If `ip_forward=0` in a rootful bridge deployment requiring forwarding, flag it for the owner, yet still verify the real path/proxy before concluding. **Never toggle sysctl** directly during investigation; enabling forwarding carries security implications for other subnets.

## 32. MTU, MSS, and Large Packets on the Inbound Container Path

Symptom: small HTTP health checks PASS, while large POST bodies or TLS handshakes stall. The published port works, yet large data packets drop inside VPN/overlay/cloud networks.

Possibilities:

- Docker bridge MTU differs from host outer interface MTU.
- Tunnel/VXLAN/WireGuard/IPsec reduces Path MTU.
- Advertised TCP SYN MSS does not fit the path.
- IPv4 Fragmentation Needed / IPv6 Packet Too Big ICMP messages are filtered.
- PMTUD black holes raise TCP retransmissions.
- NIC TSO/GRO makes host captures show packet lengths larger than on-wire frames.

Observation commands:

```bash
# Interface MTUs, read-only
ip -d link show

# Container interface MTU, if image has ip
docker exec webapp ip link show

# Filter TCP flow; bounded ICMP capture may be added per scope
sudo tcpdump -ni eth0 -s 256 -c 200 \
  'host 198.51.100.25 and (tcp port 8443 or icmp or icmp6)'
```

Broad ICMP BPF filters can capture unrelated traffic; bound duration, storage, and permissions. Never change Docker daemon MTU or clamp MSS broadly just because a file upload failed; gather packet size, PTB, retransmission, and two-point evidence first.

## 33. Duplicate Ports, Dynamic Ports, and Container Changes

Port publishing can fail at deploy time due to:

- Host port already bound by another process.
- Two containers trying to publish the same `hostIP:hostPort/protocol`.
- Container recreate changing randomized host ports with `-P`.
- Container IP changing while a reverse proxy hardcodes the old address.
- Published host IP disappearing on interface failover.
- Userland proxy/port helper initialization failures.
- Container health failing while the mapping still displays.

**Observe:** `docker ps -a`, `docker inspect .State`, `docker port`, deployment logs, and host sockets. If the daemon reports “port is already allocated,” that is a deployment port-binding conflict—never claim a firewall blocked traffic reaching the app socket.

### 33.1. Never Fix Mappings by Carelessly Publishing to 0.0.0.0

Seeing remote FAIL on a `127.0.0.1` bind and immediately changing to `0.0.0.0` can expose databases or admin endpoints to the network. If remote access is needed, the owner must design the ingress path, firewall source allowlist, TLS/auth, load balancer, and audit before changing the publish binding.

## 34. Practical Case A — `EXPOSE 8080` Without Host Mapping

**Symptom:** Dockerfile declares `EXPOSE 8080`; `docker ps` displays `8080/tcp`, yet remote `host:8080` times out.

**Evidence:**

```text
docker port webapp: no published port
docker inspect .NetworkSettings.Ports:
  8080/tcp -> null
container ss:
  0.0.0.0:8080 LISTEN
```

**Analysis:** the app has a listener and the image has `EXPOSE`, yet Docker has not published a host port. There is no basis to conclude a firewall dropped DNAT packets since no mapping exists.

**Conclusion:** the deployment owner decides whether publishing is required; if it is internal-only, access by service name on the right Docker network may be intentional. Never open public ports blindly.

## 35. Practical Case B — Host 8443 Confused with Container 8080

**Data:**

```text
docker port webapp:
  8080/tcp -> 192.0.2.10:8443

App listener:
  0.0.0.0:8080 inside container
```

A technician sends requests to `192.0.2.10:8080` and reports the port mapping isn't working.

**Analysis:** Docker publishes host **8443**, not 8080. Probing `host:8080` asks a different question. Test `remote:8443` and record the TCP protocol. No firewall edit is needed when the initial probe hit the wrong port.

## 36. Practical Case C — Listener Only on `127.0.0.1` Inside Container

**Symptom:** `docker exec webapp curl http://127.0.0.1:8080/health` PASSES, Docker publishes `host:8443`, and remote FAILS. Container socket:

```text
LISTEN 127.0.0.1:8080
No 0.0.0.0:8080 or 172.18.0.5:8080 listener
```

Bridge capture sees SYN arriving at `172.18.0.5:8080` with no successful TCP accept.

**Analysis:** Docker DNAT does not rewrite the destination to container loopback. A loopback-only listener ignores packets arriving at the container's `eth0` address.

**Conclusion:** the owner must review the app bind address against security design; never open all interfaces without firewall/auth.

## 37. Practical Case D — Docker Publishes Localhost, External Machines Cannot Reach

**Data:** `docker port webapp` returns `8080/tcp -> 127.0.0.1:8443`. Host-local probe via `127.0.0.1:8443` PASSES; remote probe to `192.0.2.10:8443` FAILS.

**Analysis:** published binding targets local loopback, not the remote host IP. Subject to Docker version/network caveats, verify actual exposure against security policy; never alter the binding just to get a remote PASS.

**Conclusion:** if the app serves only a reverse proxy on the same host, this may be **proper configuration**. Remote clients should target the public proxy `:443`, not `:8443`.

## 38. Practical Case E — Host `curl` PASSES, Yet External NIC Sees No SYN

**Context:** `curl` from the Docker host to `192.0.2.10:8443` PASSES; remote requests time out and external `eth0` captures see no SYN from the verified client.

**Hypotheses:** cloud security group, upstream router/firewall, wrong DNS/LB, policy routing, proxy, or upstream-NATed source IP. Host-local paths do not exercise remote ingress.

**Probe:** correlate client captures with edge/firewall logs, right public IP/port, pre-host NAT, and BPF filters. Do not touch Docker NAT chains when packets never reached the Docker host.

## 39. Practical Case F — SYN Enters `eth0` Yet Does Not Appear on Bridge

**Data:**

```text
Host eth0:
  198.51.100.25:52344 -> 192.0.2.10:8443 SYN

Host bridge:
  no 198.51.100.25 -> 172.18.0.5:8080 SYN
```

**Remaining causes:** missing DNAT rule, wrong host IP in publish binding, `FORWARD` policy/`DOCKER-USER`/nft DROP, wrong route/bridge, or capture on the wrong bridge/veth.

**Probe:** inspect Docker port mappings, active backend NAT and forwarding counters; verify bridge name, engine version, and capture drops. Only when a matching DROP counter increments for that exact flow/timestamp is there evidence to blame a specific policy.

## 40. Practical Case G — `FORWARD` dport 8443 Misses Post-DNAT

**Context:** firewall owner added a `FORWARD` rule matching TCP destination 8443, yet inbound packets already underwent DNAT to container TCP/8080 before `FORWARD`.

**Analysis:** the rule sees translated destination TCP/8080, so `dport 8443` never matches. Host port 8443 may still be published properly.

**Investigation direction:** write out original and translated 5-tuples, check hook order and match fields; if policy requires matching original destination, work with the firewall owner on conntrack original matching or an appropriate ingress architecture. **Never insert rules manually** during troubleshooting.

## 41. Practical Case H — UFW Reports Deny, Yet Docker Port Remains Reachable

**Symptom:** UFW `INPUT` policy denies TCP/8443, yet remote clients can reach the published Docker service.

**Analysis:** Docker DNAT and `FORWARD`/chain ordering can cause traffic to bypass an operator's `INPUT` assumptions. This can be a security exposure, not a network outage.

**Evidence:** external NIC/bridge captures, effective iptables/nftables rules, exact published binding, engine backend, and current Docker version. The security owner must inspect ingress policy at the right hook/leg rather than treating UFW summary as enforcement proof.

## 42. Practical Case I — Host `ss` Shows No Listener, Yet Publish Works

**Symptom:** `sudo ss -lntp` on the host shows no TCP/8443, yet `docker port webapp` shows `192.0.2.10:8443->8080/tcp`. Remote clients receive HTTP 200.

**Analysis:** in kernel DNAT-based port publishing, the host needs no userspace socket on TCP/8443; packets forward straight to the container listener. Host `ss` omitting a listener **is not** proof the port isn't published.

**Probe:** inspect NAT/port bindings, container socket, and pre/post-DNAT captures. If `docker-proxy` runs on the host in another config, host `ss` will show the listener. Differences reflect **implementation**, not automatic errors.

## 43. Practical Case J — SYN-ACK Leaves Bridge Yet Never Reaches Client

**Simulated data:**

```text
External eth0:
  Client SYN -> host 192.0.2.10:8443

Bridge br-app:
  Translated SYN -> 172.18.0.5:8080
  Container SYN-ACK -> client

External eth0:
  No matching correctly translated SYN-ACK observed
```

**Hypotheses:** return routing, conntrack/NAT, `FORWARD` egress, host firewall, asymmetric path, or capture point/packet drops. Do not blame the app listener once it already sent SYN-ACK.

**Probe:** correlate TCP seq/ack, timestamps, original/reply conntrack tuples, routes, and outbound captures. If the external NIC emits SYN-ACK with exact source `192.0.2.10:8443` yet the client misses it, shift investigation to upstream/client paths.

## 44. Practical Case K — Backend Returns HTTP 502 via Reverse Proxy

**Context:** public client HTTPS to proxy `:443` succeeds yet returns HTTP `502 Bad Gateway`. The proxy shares a Docker network with the backend, while upstream config points to `127.0.0.1:8080`.

**Analysis:** `127.0.0.1` inside the **proxy container** is proxy loopback, not the backend. Docker port publishing may not even participate in `proxy→backend` if both containers share a network and talk by service name.

**Probe:** inspect proxy upstream config and logs, backend listener, internal Docker network DNS, and request IDs. Do not add a host firewall rule for `:8080` by guesswork; the proxy likely only needs to connect to the backend service on its internal port per design.

## 45. Practical Case L — UDP/8443 Fails While TCP/8443 Works

**Data:**

```text
docker port quic-service:
  8443/tcp -> 192.0.2.10:8443
  8443/udp -> (not published)

TCP Test-NetConnection/curl: PASS
QUIC/UDP client: no usable response
```

**Analysis:** TCP publishing does not create UDP publishing. Moreover, UDP has no TCP SYN/ACK, so a TCP reachability check does not test QUIC transport.

**Probe:** inspect `docker inspect ...Ports`, UDP network policy, app UDP listener, bounded UDP capture, and QUIC endpoint logs. The owner decides whether UDP should be published and how to secure it; never open UDP/8443 across the whole network out of habit.

## 46. Practical Case M — Rootless Docker Lacks Expected `DOCKER-USER`

**Context:** host runs rootless Docker with user-mode networking. Operator runs `iptables -S DOCKER-USER`, gets “chain not found,” and thinks port forwarding is broken.

**Analysis:** rootless mode may use RootlessKit/`slirp4netns`/`pasta`/port helpers rather than standard rootful iptables netfilter `FORWARD` paths. **Missing `DOCKER-USER` is not automatically an error.**

**Probe:** verify Docker context and rootless setup, Docker `port`/`inspect`, helper/host listeners, rootless logs, and real reachability. Follow the implementation-accurate diagram rather than editing rootful host iptables to fix a port helper issue.

## 47. Practical Case N — IPv4 PASSES Yet IPv6 FAILS

**Data:** Docker publishes `0.0.0.0:8443->8080/tcp`, hostname returns both A and AAAA, and IPv6 firewalls/cloud ACLs enforce different rules from IPv4.

**Analysis:** IPv4 wildcard binding does not guarantee an identical IPv6 published path. Clients may pick AAAA and time out while IPv4-literal tests pass.

**Probe:** `docker port`, host IPv6 addresses/routes, `ip6tables`/nft rules, IPv6 backend listener/proxy, and actual remote IP; separate IPv4 vs. v6. Never strip AAAA or disable IPv6 to mask a configuration issue.

## 48. Practical Case O — Only Large Requests Fail Over VPN and Docker Bridge

**Context:** small health GETs through the host-published port PASS. A 20 MiB upload stalls at a consistent payload size over VPN, while working cleanly over LAN. Packet captures show only TCP retransmissions; the TCP handshake completed.

**Hypotheses:** Path MTU/MSS, blocked ICMP PTB, tunnel fragmentation/overhead, or gateway/firewall buffers; also possibly proxy body limits or app disk write stalls.

**Probe:** inspect per-leg MSS/MTU, ICMP PTB, retransmissions, and two-point packet captures; compare proxy/app logs, HTTP status, body byte counts, and timeouts. Do not alter Docker bridge MTU immediately upon an upload failure before ruling out proxy/app limits.

## 49. Practical Case P — Localhost PASSES, Yet Public Host Publish Exposes Admin Port

**Context:** a database admin UI is designed for access only behind an authenticated reverse proxy. Deployment changed from `127.0.0.1:8443:8080` to `0.0.0.0:8443:8080`. The new mapping allows remote callers to reach the service directly, bypassing the proxy.

**Analysis:** this can be a **security exposure**, not a success to celebrate. Docker-managed DNAT/`FORWARD` can create an inbound path bypassing UFW `INPUT` expectations, so the security owner must inspect the effective ruleset and upstream firewalls.

**Proper recommendation:** record current bindings, reachability per source/destination, effective firewall enforcement, and owner/incident policy. Restore the designed ingress architecture under change control rather than leaving “wide listening” enabled after fixing an unrelated issue.

## 50. Self-Check Exercises with Answers

### Exercise 1 — Does `EXPOSE 8080` Open Host Port 8080?

**Answer:** No. `EXPOSE` is metadata; you need appropriate host port publishing/ingress, a container listener, and permitting policies. Same-network containers can reach internal ports without publishing.

### Exercise 2 — Meaning of `192.0.2.10:8443:8080/tcp`?

**Answer:** Docker host IP `192.0.2.10` accepts TCP/8443 and forwards it to container TCP/8080 per network mode/backend. It does not mean the container listens on 8443.

### Exercise 3 — `docker ps` Displays `8080/tcp` Without `->`?

**Answer:** It may only be an exposed port with no host mapping. Check `docker port` and `docker inspect .NetworkSettings.Ports`.

### Exercise 4 — `docker ps` Shows `127.0.0.1:8443->8080/tcp`, Remote Fails?

**Answer:** This can be right behavior when publishing only to local loopback; verify ingress design and security before changing to `0.0.0.0`. Remember version/implementation quirks and direct routing can create exceptions worth checking.

### Exercise 5 — Why Does Container-Local `curl 127.0.0.1:8080` PASS While Published Port FAILS?

**Answer:** The app may bind only loopback **inside the container**; DNAT typically targets the container's `eth0` IP rather than `127.0.0.1` inside the namespace. Inspect container sockets/listeners and bridge captures.

### Exercise 6 — A Firewall `FORWARD` Rule for TCP `dport 8443` Misses Flows DNATed to 8080—Why?

**Answer:** In a typical rootful kernel DNAT path, `FORWARD` sees the **translated destination**, container port 8080. Original host port 8443 sits in the original tuple/conntrack; rules must be placed at the right hook under firewall team ownership.

### Exercise 7 — How Does DNAT Differ from SNAT?

**Answer:** DNAT changes destination IP/port; SNAT changes source. Inbound publishing can use DNAT; outbound container traffic commonly uses MASQUERADE/SNAT. Reverse NAT for a connection is handled by conntrack tracking, not a separate standalone SNAT rule per reply.

### Exercise 8 — Host `ss` Not Listening on `:8443` Proves Unpublished?

**Answer:** No. Kernel DNAT needs no host userspace listener. If a userland proxy is used, a socket may appear. Always check `docker port`, rulesets, and container listeners.

### Exercise 9 — When Is Checking `DOCKER-USER` Appropriate?

**Answer:** When rootful Linux Docker's **iptables backend** actually uses that chain in the forwarding path. Nftables-native backends, rootless, or Desktop may lack `DOCKER-USER` with equivalent semantics. Verify the backend first.

### Exercise 10 — Does UFW `deny 8443` on `INPUT` Guarantee Blocking Published Containers?

**Answer:** Not yet. DNAT routes packets onto the forwarding path, which can bypass the `INPUT` filter an operator intended. Inspect effective netfilter rules/hooks, Docker chains, and external ACLs.

### Exercise 11 — Host `curl` Published Port PASSES, Remote Times Out; What Can You Conclude?

**Answer:** Conclude only that **the host-local path worked in that probe**. Remote traffic traverses the external NIC/upstream firewall and may differ. Capture at the host external NIC and check remote source/port before concluding.

### Exercise 12 — What Is Destination Pre-DNAT vs. Post-DNAT?

**Answer:** Pre-DNAT is `192.0.2.10:8443`, post-DNAT is `172.18.0.5:8080` in the example; source may stay unchanged or be altered by upstream/proxy/hairpin. Correlate 5-tuples and timestamps.

### Exercise 13 — SYN Appears on External `eth0`, Absent on Docker Bridge?

**Answer:** Suspect NAT mapping, `FORWARD` filter, bridge routing, wrong bridge capture, another backend, or capture drops. Read NAT/filter counters, `network inspect`, and boundary captures—**do not jump straight to blaming a firewall DROP**.

### Exercise 14 — SYN Reaches Container Yet No SYN-ACK?

**Answer:** Check listening socket, bind address, app state, container firewall, capture path, and potential RST. Never blindly raise TCP timeouts when no TCP listener may exist.

### Exercise 15 — SYN-ACK Seen at Bridge Yet Client Never Receives?

**Answer:** Check external egress capture, conntrack reverse tuple/NAT, return route, host/outbound firewall, and upstream/client paths. If replies leave the host properly yet the client misses them, the fault may lie outside the Docker host.

### Exercise 16 — `docker exec webapp ss` Says Executable Not Found—Network Broken?

**Answer:** No. The image may be minimal without `ss`. Use inspect, app logs, and authorized host-side namespace/captures rather than altering production images casually.

### Exercise 17 — TCP/8443 Working Proves UDP/8443 Works?

**Answer:** No. Docker publishing and firewalls normally separate protocols. UDP has no TCP handshake; verify UDP mapping, app listener, and protocol-aware probes.

### Exercise 18 — Rootless Docker Missing iptables `DOCKER-USER`?

**Answer:** Can be completely normal; rootless networking uses different helpers/proxies. Match the right implementation and logs instead of editing rootful firewalls.

### Exercise 19 — Does Docker Desktop on Windows Put `docker0` on the Windows Host?

**Answer:** Not by default. Docker Desktop typically uses a VM/WSL/separate network backend with layered host port forwarding. Separate host OS from VM context.

### Exercise 20 — Does a Container in Host Network Mode Need `-p`?

**Answer:** Host networking on Linux shares the host network namespace, and publish flags do not operate like bridge. The app binds host sockets/ports directly; debug host listeners and `INPUT` policy.

### Exercise 21 — Does a Reverse Proxy Container Pointing to `127.0.0.1:8080` Reach Another Backend Container?

**Answer:** Not by default. The proxy container's loopback is the proxy itself. Use the designed Docker network/service name/backend listener rather than opening host ports out of namespace confusion.

### Exercise 22 — Does Conntrack Count Near Max Prove a Specific SYN Was Dropped?

**Answer:** No. It indicates table-pressure risk; verify with counters/time alignment, kernel logs, and real captures. Never flush conntrack to test, as it disrupts live traffic.

### Exercise 23 — Does Docker Publishing `0.0.0.0` Mean Clients Connect to `0.0.0.0:8443`?

**Answer:** No. `0.0.0.0` is an IPv4 bind wildcard, not a remote destination address. Clients dial the routable IP/DNS of the Docker host or ingress, subject to firewalls.

### Exercise 24 — Only Large Requests Fail While Small Health Checks PASS: Is DNS Wrong?

**Answer:** Not necessarily. DNS/TCP may already work; inspect PMTU/MSS/ICMP PTB, retransmissions, proxy body limits, timeouts, and application I/O before changing Docker MTU without evidence.

### Exercise 25 — What Constitutes Sufficient Evidence That a Firewall Blocked a Published Flow?

**Answer:** Confirmed host/network mode and bind, packets arriving at the interface before the filter, verified DNAT mapping, rule/hook/counter or trace for that exact flow and timestamp showing drop/reject, capture after the boundary missing packets under reliable conditions, and exclusion of listener/app/return path issues. Until measured, write “suspect firewall,” never state it as proven root cause.

## 51. Container Inbound Incident Report Template

```text
Incident: HTTPS gateway reports upstream timeout
Time window: 2026-12-08T10:00:00+07:00 to 10:10:00+07:00
External client: 198.51.100.25:52344
Public URL: https://api.internal.example/health
DNS selected by client: 192.0.2.10 (illustrative)
Docker daemon/context: correct Linux rootful host verified
Network mode: bridge (iptables backend verified)
Container/service: webapp / app-net
Host publish: 192.0.2.10:8443/tcp -> 172.18.0.5:8080/tcp
App listener: 0.0.0.0:8080 in container namespace
Host firewall:
  NAT DNAT rule found
  FORWARD/DOCKER-USER inspected with timestamp
  Cloud SG status to be confirmed by owner
External NIC capture:
  Client SYN observed to 192.0.2.10:8443 at 10:03:05
Bridge capture:
  SYN to 172.18.0.5:8080 observed at 10:03:05
  Container SYN-ACK NOT observed in this capture window
Tool health:
  Capture drops checked; both points timestamps correlated
Conntrack:
  Matching flow entry observed; state/tuple recorded
App logs:
  No TCP accept for that attempt; app listener still active
Assessment:
  Packet reached container bridge; isolate container socket,
  namespace/filter/endpoint behavior before blaming ingress NAT
Unverified:
  Container-side drop, precise app/TCP behavior; remote TLS/HTTP
Recommended next evidence:
  Container socket state and veth capture synchronized to request
Changes:
  None to Docker, firewall, NAT, rp_filter or compose
Security:
  PCAP sanitized and stored with restricted access
Owner:
  Application and network on-call; remediation only after approval
```

All values are for teaching only. **Never fill in “capture drops checked” or “DNAT found”** without real evidence. When data is unavailable, mark clearly “not observed,” “not checked,” or “unknown” and explain why.

### 51.1. Phrasing an Evidence-Backed Conclusion

Example:

> “During the 10:03 window, SYN to `192.0.2.10:8443` was observed on the external NIC, and post-DNAT appeared on the Docker bridge targeting `172.18.0.5:8080`. No SYN-ACK appeared in the bridge capture; socket/backend firewall and capture completeness must be verified. There is no evidence an ingress firewall dropped it, nor sufficient basis yet to claim the container app isn't listening.”

This conclusion describes **the last verified observation point**, rather than guessing root cause.

## 52. Pre-Closure Ticket Checklist

- [ ] Recorded URL/hostname, real IP selected by client, source IP, timestamp, protocol, and host port.
- [ ] Confirmed right Docker context/daemon/host and actual networking mode.
- [ ] Distinguished Docker bridge, host, rootless, Desktop, overlay/Swarm, and direct routing.
- [ ] Read `docker port`/inspect to identify `hostIP:hostPort → containerIP:containerPort`.
- [ ] Did not confuse Dockerfile `EXPOSE` or Compose `expose` with published `ports`.
- [ ] Checked app listener inside container: loopback vs. all interfaces/`eth0` IP.
- [ ] Did not treat host `ss` alone as proof a published port does not exist.
- [ ] Distinguished `127.0.0.1` vs. `0.0.0.0` bind and exposure risks.
- [ ] Recorded Docker network driver, real bridge interface, subnet/gateway, and current container IP.
- [ ] Wrote out original and translated tuples, noting NAT/proxy points.
- [ ] Confirmed firewall backend: iptables, `iptables-nft`, nftables-native, or userland forwarding.
- [ ] Checked `DOCKER-USER` only when an iptables backend actually provides that chain.
- [ ] Did not treat UFW `INPUT` summary as full Docker `FORWARD` enforcement.
- [ ] Read counters via test-window deltas without zeroing counters.
- [ ] Inspected conntrack original/reply entries within bounds and never flushed.
- [ ] Tested container-local, host-local, and remote ingress separately where authorized.
- [ ] Captured on the right pre/post-DNAT interfaces, checked capture drops, and synchronized clocks.
- [ ] Correlated SYN, SYN-ACK, RST, seq/ack, reply NAT, and return routing.
- [ ] Checked both IPv4/IPv6 and TCP/UDP per published protocol.
- [ ] If behind a reverse proxy, separated each connection and loopback namespace.
- [ ] If TCP completed yet TLS/HTTP failed, inspected SNI/cert/status/proxy/app logs.
- [ ] If large requests failed, checked MSS/MTU/ICMP PTB, retransmissions, and app limits.
- [ ] Did not alter `ip_forward`/firewalls/Compose/bind or restart Docker by guesswork.
- [ ] Documented unverified items, permissions/owners, rollback, and security post-checks.
- [ ] After approved changes, verified end-to-end from remote client plus security exposure.

**Conclusion:** Analyzing the inbound path to a Docker container requires pinning down **four exact anchors**: the published host IP/port, the targeted container IP/port, the address the app actually listens on, and the boundary where firewall/NAT handles packets. On a rootful Linux bridge, packets typically pass through DNAT, routing/`FORWARD`, Docker bridge/veth, and return conntrack; yet host-local, userland proxy, rootless, Desktop, host networking, IPv6, or Swarm can differ. Only by combining `docker inspect`, actual rulesets, sockets, two-sided captures, and request logs can you prove whether failure stems from port binding, NAT, firewall, routing, listener, or TLS/HTTP. That is evidence-based troubleshooting in the spirit of `NETWORK_TROUBLESHOOTING`.
