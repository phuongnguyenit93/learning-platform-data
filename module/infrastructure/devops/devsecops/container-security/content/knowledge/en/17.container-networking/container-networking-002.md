# Application Ports, EXPOSE, and Actually Published Ports

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Container Networking  
> **Topic:** Application Ports, EXPOSE, and Actually Published Ports  
>
> **Opening scenario:** An image contains `EXPOSE 8080`, the application listens on port 8080, yet the operations team does not pass `docker run -p`. The development team concludes "the application is completely unreachable from the outside". In another environment, the image has no `EXPOSE`, yet the operator runs `-p 0.0.0.0:8080:8080` and the host already has a public address. Who is right? **The answer depends on which address the process actually listens on, the network namespace/driver, host port mapping, routing paths, firewalls, IPv4/IPv6, and where the client actually stands.**

## 1. Learning Objectives and Safety Boundaries

This lesson clarifies three questions that **cannot substitute for one another**:

1. **What is the application actually listening on?** A process opens a TCP/UDP socket, binding to `127.0.0.1`, `0.0.0.0`, `::1`, `::`, or a specific IP inside a network namespace.
2. **What does the image declare?** The Dockerfile `EXPOSE` instruction describes intended ports for runtime/documentation and can affect `docker run -P`, yet does not start a listener or publish a host port by itself.
3. **What does the platform actually publish, and to whom?** Docker `-p`/Compose `ports`, Kubernetes Service/NodePort/LoadBalancer, Ingress/Gateway, host networking, port-forward, reverse proxies, firewalls, and cloud routing determine where connections can originate.

After this lesson, learners can:

- Distinguish application port, container port, host/published port, port/protocol pair, and bind address.
- Explain why `EXPOSE` does not start a server, create NAT, protect a port, or publish a port on its own.
- Analyze `-p HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL`, `-P`, `--expose`, and their impact on Docker bridges.
- Read `docker ps`, `docker port`, `docker inspect`, `docker image inspect`, and `ss` without confusing metadata with reachability.
- Identify the difference between `127.0.0.1` and `0.0.0.0` in **two distinct network namespaces**.
- Evaluate IPv4/IPv6, TCP/UDP, NAT, direct routing, bridge networks, host networking, and rootless/desktop variants.
- Distinguish Compose `expose` from `ports`; understand that service-to-service access does not require host publishing.
- Distinguish Kubernetes `containerPort`, `hostPort`, `hostNetwork`, Service `port`/`targetPort`/`nodePort`, and Ingress/Gateway.
- Trace verification paths from **process listener → container/pod IP → proxy/NAT/service → host/node/LB → client**.
- Perform positive/negative connectivity tests **from the proper vantage points**, avoiding conclusions based solely on `curl localhost`.
- Design least-exposure setups: internal-only backends, loopback or private access for admin ports, public frontends behind proxies with TLS/authentication.
- Connect port exposure to registry/image signing, SBOM, secrets, Kubernetes NetworkPolicy, runtime monitoring, and incident response.
- Practice eight safe labs, with tabletop alternatives when an authorized Docker/cluster environment is unavailable.

This lesson belongs to the **DEVSECOPS_CONTAINER_SECURITY** module, building container security thinking across build, distribution, and runtime. Port exposure is only one layer: an "unexposed" service can still have CVEs or be reachable from an internal network; a signed image can still be misdeployed with overly broad port mappings.

**Lab safety:** Commands creating containers or opening listeners must be run only on **authorized lab VMs/namespaces/registries**, never on Internet-facing or production hosts. Addresses in `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` (TEST-NET), along with `example.invalid`, are illustrative data. Do not run port scans against unauthorized networks; never use a real sensitive service as a test target.

## 2. Six Concepts Commonly Confused as "One Port"

| Concept | Example | What It Affirms | What It **Does Not** Affirm |
| --- | --- | --- | --- |
| **Process listening socket** | `0.0.0.0:8080/tcp` | Process binds/listens IPv4 on interfaces in the current namespace | That the host or Internet can reach it |
| **Dockerfile EXPOSE** | `EXPOSE 8080/tcp` | Metadata of intended port usage | That a process is listening or the port is published |
| **Docker container port** | `8080/tcp` | Service target inside the container namespace | That it equals the host port |
| **Docker published host port** | `127.0.0.1:18080->8080/tcp` | Mapping on host IP and port to container target (with default bridge NAT) | That clients from the Internet can enter |
| **Kubernetes containerPort** | `containerPort: 8080` | Port declaration in Pod spec for description and named ports | Creating a Service, host listener, or firewall rule |
| **Kubernetes Service port** | `port: 80, targetPort: 8080` | Virtual service in cluster/network implementation | Public Internet exposure if `ClusterIP` |
| **L7 route/proxy** | `https://api.example.invalid` → Service 80 | Routing by host/path/TLS policy of gateway/proxy | That backend listeners are directly public |

Saying "port 8080 is exposed" without stating **where, which protocol, and by what mechanism** is an incomplete description for security assessment.

### 2.1. A Port Number Only Has Meaning with a Protocol and Network Namespace

TCP/8080 and UDP/8080 are two distinct endpoints. `127.0.0.1:8080` inside a container is the loopback of the **container namespace**, not automatically the Docker host's localhost. In Kubernetes, containers within the same Pod typically share **one network namespace**, hence sharing the Pod's `127.0.0.1`; two separate Pods do not share loopback.

### 2.2. "Reachable" Requires an Access Source

A port may be reachable from:

- The process itself or the namespace containing it.
- Another container on the same Docker user-defined bridge network.
- The Docker host.
- Another Pod in the cluster.
- Another namespace/tenant.
- A node on an internal network.
- The Internet via host public IP/LoadBalancer/Ingress.

You must specify **source, destination, protocol, IP family, route, and policy**. "I cannot connect from my laptop" does not prove other sources cannot either.

## 3. Path of a TCP Connection: From Client to Process

```mermaid
flowchart LR
    CLIENT["Client / vantage point"] --> ROUTE["DNS + routing + IPv4/IPv6"]
    ROUTE --> EDGE["Edge firewall / cloud SG / load balancer"]
    EDGE --> HOST["Host IP:published port or node/LB entrypoint"]
    HOST --> MAP["NAT/proxy/service routing"]
    MAP --> CONTAINER["Container/Pod IP:target port"]
    CONTAINER --> LISTEN{"Process LISTEN on reachable address/protocol?"}
    LISTEN -->|"Yes, policy allows"| APP["Application accepts connection"]
    LISTEN -->|"No or blocked"| FAIL["Timeout / reset / refused / deny"]
```

This path is a **generalized model**: Docker bridge usually performs NAT/DNAT or proxying; Kubernetes has Service proxy/dataplanes (iptables/IPVS/eBPF depending on CNI); Gateway/Ingress adds an L7 proxy; host networking requires no bridge-style container→host mapping. Paths may traverse more or fewer layers.

### 3.1. Three Minimum Checks

1. **Listener exists?** Is a service in the container/Pod namespace bound to the right IP, port, and protocol?
2. **Reachability path exists?** Is there a corresponding mapping/Service/route/forwarding path and network policy?
3. **Client authorized?** Do host firewalls, cloud ACLs/SGs, Kubernetes NetworkPolicies, TLS/authn/authz, and application controls permit the connection/action?

### 3.2. One Successful Test Proves a Path Exists, Not That All Paths Are Open

If `curl http://127.0.0.1:18080` succeeds on the Docker host, we only know that host loopback to that published mapping works. It does not prove the port is reachable from the Internet. Assessing Internet exposure requires checking **the actual public IP, routing/firewalls, and testing from an authorized external source**.

### 3.3. One Failed Test Also Does Not Prove a Service Is Completely Closed

A timeout may be caused by routing, ACLs, host-based firewalls, proxies, DNS, an unaccepting app, IPv6 mismatches, or an unlistening target. One failed path does not rule out other paths (internal, node-local, VPN, or IPv6).

## 4. The Application Must Actually Bind and Listen

### 4.1. TCP Listening Socket

Python server example **for illustration only**:

```bash
# LAB-ONLY: run inside an isolated VM/namespace, not production.
python3 -m http.server 8080 --bind 127.0.0.1
```

The process attempts to listen on TCP/8080 on **the loopback of the namespace where Python is running**. When running inside a Docker bridge container, `127.0.0.1` is **container-internal** loopback; Docker publishing to the container IP typically **does not** deliver traffic to this loopback-only listener.

Change to `--bind 0.0.0.0` in a **lab container** so the listener accepts connections across IPv4 interfaces in that namespace, but only when safe host publishing is configured; **0.0.0.0 does not equal public Internet**—that still depends on the other layers.

### 4.2. Addresses to Understand

| Bind Address in Container/Pod | Meaning | Impact on Docker Bridge `-p` |
| --- | --- | --- |
| `127.0.0.1` | Namespace-internal IPv4 loopback | Typically does not receive traffic DNATed to the container IP |
| `0.0.0.0` | All IPv4 interfaces in the namespace | Can receive traffic from published mappings if policy allows |
| `<container-ip>` | Only a specific interface/IP | Can receive traffic if mapping targets that exact IP; fragile when IPs change |
| `::1` | Internal IPv6 loopback | Does not automatically receive IPv4 DNAT |
| `::` | IPv6 addresses in the namespace | IPv4-mapped behavior depends on `IPV6_V6ONLY`/OS/runtime |
| `<host-ip>` | IP belonging to Docker host, not container bridge | Typically cannot bind if the container does not own that IP |

`0.0.0.0` is a wildcard address used when **binding**; it is not a destination address for clients to connect to. Clients must use a real IP/hostname such as `127.0.0.1`, container IP, node IP, or LB DNS.

### 4.3. Application Configuration Matters More Than Dockerfile Metadata

Example application config:

```yaml
# application.yaml - application config example, not a Kubernetes manifest
server:
  port: 8080
  bindAddress: 127.0.0.1
```

Even if the Dockerfile includes `EXPOSE 8080`, if the app binds only loopback inside a bridge container, `docker run -p 18080:8080` typically cannot reach the process. Check logs/actual listeners and set the bind address appropriately for your threat model—do not widen host port publishing to "fix" it.

### 4.4. UDP Has No TCP LISTEN

UDP sockets bind/receive without a TCP `LISTEN` state in the same sense. `ss -lnt` observes only TCP listeners, so do not use it to conclude UDP/5353 is closed. For UDP, use `ss -lun` and inspect application behavior/packet policies separately.

### 4.5. TLS and HTTP Are a Different Layer

TCP/443 commonly serves HTTPS, yet the port number **does not prove** TLS is active or a valid certificate is used. TCP/80 can serve other protocols; TLS may terminate at a reverse proxy/LB while the container receives plaintext HTTP on TCP/8080 over an internal network. Endpoint audits must cover L7 config, not just mappings.

## 5. Dockerfile `EXPOSE`: Metadata, Not Host Publishing

### 5.1. Syntax

```dockerfile
# Illustrative Dockerfile, omitting other build instructions
EXPOSE 8080
EXPOSE 8443/tcp
EXPOSE 5353/udp
```

Per the Dockerfile reference, `EXPOSE <port> [<port>/<protocol>...]` only **informs** the runtime/consumer of intended ports. It does not make a process open a socket and does not act like `-p`. If no protocol is specified, the default is TCP.

### 5.2. `EXPOSE` Does Not Accept Host Mappings

Incorrect:

```dockerfile
EXPOSE 127.0.0.1:18080:8080
EXPOSE 18080:8080
```

Correct:

```dockerfile
EXPOSE 8080/tcp
```

Host binding belongs to **runtime orchestration** (Docker `-p`/Compose `ports`/K8s Service...), not the Dockerfile.

### 5.3. `EXPOSE` Is Not Required to Publish

Even when an image omits `EXPOSE 8080`, Docker still permits explicit mapping:

```bash
# LAB-ONLY: only on an authorized VM; the listener inside the container must actually run.
docker run --rm -p 127.0.0.1:18080:8080 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Docker creates the mapping; it **does not start a server** if the entrypoint does not do so. Do not run examples containing placeholder repositories/digests literally.

### 5.4. `EXPOSE` Is Also Not a Firewall Rule

A process at container IP:8080 may be reachable from the Docker host or peers on the same bridge network even without `EXPOSE`, provided listeners/routing/policies allow. `EXPOSE` creates no default-deny or allow security policy. To restrict access, you need network isolation, host firewalls, and application auth.

## 6. What Does `EXPOSE` Mean for `docker run -P`?

### 6.1. `-P` vs. `-p`

- `-P` / `--publish-all`: publishes **all exposed ports** from image metadata or `docker run --expose`, with Docker automatically picking available host ports.
- `-p` / `--publish`: publishes **explicitly specified target ports**, without requiring `EXPOSE` metadata.

For example, if an image declares:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

then running `docker run -P ...` can create two random host mappings, **with a separate mapping per protocol/port pair**. Never assume the host port will be 8080 or 5353.

### 6.2. `--expose` at Runtime

```bash
# LAB-ONLY: marks runtime port metadata; does not host-publish without -P/-p.
docker run --rm --expose 9090 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

`--expose` adds to the list of exposed ports in the container config without opening a host firewall mapping. Combined with `-P`, this metadata can be dynamically published.

### 6.3. Why `-P` Is Not a Good Choice for Production

Dynamic host ports complicate inventory management, firewall checks, change approval, and monitoring. It can also publish **multiple EXPOSEd ports unnecessarily** (admin/metrics/debug), depending on the image. In production, favor explicit declarations and verify all host bindings.

### 6.4. Do Not Infer Public Port Counts Only from EXPOSE Lines

An image might `EXPOSE 8080 9090` while runtime publishes only `127.0.0.1:18080:8080`; or an image might EXPOSE nothing while runtime publishes `0.0.0.0:18080:8080`. **Runtime mappings and routing paths** determine exposure, not the Dockerfile.

## 7. One Sample Dockerfile and Three Different Ways to Run It

### 7.1. Simple Image

```dockerfile
# Assumes the base image provides /app/server binary and a non-root user.
FROM registry.example.invalid/base/minimal@sha256:<PINNED_BASE_DIGEST>
USER 10001
WORKDIR /app
COPY --chown=10001:10001 server /app/server
EXPOSE 8080/tcp
ENTRYPOINT ["/app/server"]
```

This is a **Dockerfile schematic**, not meant to be built verbatim due to placeholder digests/binaries; it serves metadata analysis. The `server` binary may use an `APP_BIND` variable or host flag depending on the app.

### 7.2. No Host Port Published

```bash
# Run only in a Docker lab, with a real approved image.
docker run --rm --network lab-backend \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Expected behavior on a standard Docker user-defined bridge:

- Reachable from containers on the same network if the app binds an appropriate IP.
- The Docker host can reach the container IP per standard bridge/host configuration.
- Without `-p`, no host-published mapping to the Internet is created.
- **Do not conclude absolute unreachability from elsewhere** if the daemon uses routed mode/direct routing, special networks, or non-default bridge/firewall rules configured by an administrator.

### 7.3. Published Only to Host Loopback

```bash
docker run --rm -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

On modern Docker Engine with standard bridge NAT, only clients on the **Docker host** using `127.0.0.1:18080` have this published path. Important caveat: **Docker Engine older than 28.0.0** had historical scenarios where hosts on the same L2 segment could reach ports published to localhost; update the engine and verify actual networks/firewalls before relying on loopback for secrets.

### 7.4. Published to All Host Interfaces

```bash
# DANGEROUS on a host with a public IP: analyze only, do not run in production.
docker run --rm -p 18080:8080 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

When omitting the host IP, Docker commonly binds **all host addresses** (IPv4 `0.0.0.0` and IPv6 depending on bridge/daemon config). This can expose the service to external networks depending on firewalls/routing/cloud ACLs; never use it for admin/debug/database ports.

### 7.5. Comparison

| Runtime | Host Mapping | Internal Reachability | External Exposure |
| --- | --- | --- | --- |
| No `-p` | No host published mapping | Same network/host per driver | Typically not external under default bridge; exceptions exist |
| `-p 127.0.0.1:18080:8080` | Host IPv4 loopback | Still directly reachable via internal container IP | Usually local-only published mapping; check version/routing |
| `-p 18080:8080` | All interfaces by default | Still internally accessible | Potentially public if host IP is routable and policy allows |
| `-P` | Dynamic host ports from exposed metadata | Still internally accessible | May expose multiple unintended ports publicly |

## 8. `docker run -p` Syntax and Bind Address Security

### 8.1. Common Forms

```bash
# IPv4 loopback: host 18080 -> container TCP 8080
-p 127.0.0.1:18080:8080/tcp

# Specific host private interface/IP: 192.0.2.10:18080 -> 8080
-p 192.0.2.10:18080:8080/tcp

# Omitting host IP (usually all interfaces)
-p 18080:8080

# UDP: host 15353 -> container UDP 5353
-p 127.0.0.1:15353:5353/udp

# Explicit IPv6 loopback, using brackets for the host address
-p '[::1]:18080:8080/tcp'
```

The lines above are **command option fragments**, not standalone runnable scripts. Use an actual IP owned by the host when applying and check IPv6 support. Bracket handling for IPv6 may vary across shells/CLIs, so verify with `docker run --help` on your runtime version.

### 8.2. Do Not Confuse the Order

`-p HOST_PORT:CONTAINER_PORT`, e.g., `-p 18080:8080` means host 18080 goes to container 8080 — **not** that the container switches its listener to port 18080. The app must still bind port 8080.

### 8.3. If the App Listens on TCP/8081 While Docker Publishes 8080

`-p 18080:8080` does not redirect traffic to 8081. If the actual backend listens on 8081, fix the mapping to `-p 127.0.0.1:18080:8081` or adjust the app listener config. Do not add `EXPOSE 8081` expecting `-p ...:8080` to fix itself.

### 8.4. Port Collisions

Two containers on a Docker bridge can both listen on 8080 **in their own namespaces**, but cannot simultaneously bind **the same host IP:host port:protocol** without an appropriate proxy/port allocation mechanism. Docker raises an error when a published host port is already taken. `EXPOSE 8080` causes no host port collision.

### 8.5. A Dedicated Host IP Does Not Always Strictly Isolate by NIC

Docker docs note that in `nat` mode, if the host has IP forwarding enabled, a port published to a specific host IP may still be reachable via another interface through routing to that host address. Do not rely **solely** on binding a private IP to isolate tenants; combine with firewalls/security groups and test from relevant network vantage points.

## 9. Reading Evidence: Image Metadata, Container Config, and Actual Sockets

### 9.1. Image `ExposedPorts`

```bash
# READ-ONLY for an authorized lab image.
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Example:

```json
{"8080/tcp":{}}
```

This is **image metadata**; it does not prove a process is listening or a host port is published.

### 9.2. Docker Container Port Bindings

```bash
# READ-ONLY, replace name with an existing lab container.
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port lab-api
docker inspect --format '{{json .HostConfig.PortBindings}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
```

You might observe:

```text
8080/tcp
127.0.0.1:18080->8080/tcp
0.0.0.0:18080->8080/tcp
[::]:18080->8080/tcp
```

- A standalone `8080/tcp` typically indicates an exposed port; **no host binding**.
- `127.0.0.1:18080->8080/tcp` is a host mapping.
- `0.0.0.0:18080->8080/tcp` must be treated as potentially reachable via IPv4 host interfaces.
- IPv6 bindings and NAT/proxy behavior must be checked separately.
- `NetworkSettings.Ports` may contain `null` for an exposed port that is not published.

### 9.3. Sockets Inside the Namespace

```bash
# LAB-ONLY: run only on a container where you are authorized to exec; requires ss installed.
docker exec lab-api ss -lntup
```

`ss` inside a container inspects listeners in that namespace; `ss` on the host inspects host sockets. Docker NAT can establish published mappings **without a userspace process listening on the host port**, so `ss -lnt` on the host is **insufficient** to rule out Docker `-p`. Combine with Docker inspect, dataplane rules, and connectivity tests.

### 9.4. Concluding an Audit Using Three Sources

```text
Image intended exposure:
  Config.ExposedPorts = {"8080/tcp":{}}

Runtime mapping:
  NetworkSettings.Ports = {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

Actual socket:
  app listens on 0.0.0.0:8080/tcp inside container namespace

Inference:
  Local host mapping is configured and listener exists.
  Verify with a local authorized connection; do not infer Internet reachability.
```

Fields are illustrative, not real measurements. Record Docker version/network driver/host IP families to support the assessment.

## 10. IPv4, IPv6, and the "I Only Opened Localhost" Mistake

### 10.1. IPv4 Loopback Differs from IPv6

`127.0.0.1` is IPv4 loopback; `::1` is IPv6 loopback. A mapping bound only to `127.0.0.1` does not automatically guarantee IPv6 is present or locked down. On dual-stack hosts, verify:

- `docker port` and `docker inspect` per protocol/address family.
- Whether the Docker bridge has IPv6 enabled/routed.
- Host IPv4 **and IPv6** firewalls.
- What `IPV6_V6ONLY` setting applications binding `::` use.
- Whether gateways/load balancers have AAAA DNS records or IPv6 listeners.

### 10.2. Default `-p 18080:8080` May Publish Both Families

Docker docs state that when host IP is omitted, Engine typically publishes across **all host addresses**, IPv4 `0.0.0.0` and IPv6 `[::]`, depending on network driver/daemon. With an IPv4-only bridge and `--userland-proxy=true`, connections arriving at the host's IPv6 address can be proxied to the container's IPv4 address. Checking only IPv4 `127.0.0.1` is therefore insufficient.

### 10.3. DNS Is Only One Discovery Path

A service without a public DNS record can still be reached via public IP and port if routing/firewalls allow. Conversely, DNS pointing to a public IP does not guarantee a listener/host mapping is active. Assess DNS A/AAAA records, IP bindings, LB listeners, and firewalls together.

### 10.4. When Must Both `127.0.0.1` and `::1` Be Published?

If the requirement is "localhost-only admin endpoint" on a dual-stack Docker host, you can explicitly declare two loopback bindings:

```bash
# LAB-ONLY, with a real image/port and a verified current Docker Engine.
docker run --rm \
  -p 127.0.0.1:18080:8080/tcp \
  -p '[::1]:18080:8080/tcp' \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Whether two mappings can target the same container port may depend on host IPv6/bridge/proxy support. If local IPv6 is unneeded, bind IPv4 only and **verify the absence of IPv6 publishing**; do not apply examples blindly.

### 10.5. Historical Localhost Leak Prior to Docker Engine 28.0.0

Docker docs note that in versions **older than 28.0.0**, hosts on the same L2 segment could in some scenarios reach ports published to `127.0.0.1`. Thus "host-only 127.0.0.1" carries version-dependent security caveats. When using loopback for sensitive admin/APIs:

1. Check Docker Engine version and upgrade to a safe release.
2. Verify host/kernel/NAT forwarding configuration.
3. Add authentication/authorization and appropriate TLS/reverse-proxy.
4. Where needed, use UNIX domain sockets or controlled private network paths instead of trusting loopback completely.
5. Test from an **authorized** peer device on the same L2 when required by security review.

## 11. Docker Bridge: Internal Access Still Exists Without Host Publishing

### 11.1. Docker Bridge Model

On Linux Docker Engine, a standard bridge network creates network namespaces for containers, virtual Ethernet interfaces, and a network bridge. Docker can configure NAT/firewall rules for host publishing and egress.

```mermaid
flowchart TD
    C1["Container API\n172.20.0.10:8080"] --> BR["User-defined bridge: backend-net"]
    C2["Container worker\n172.20.0.11"] --> BR
    BR --> HOST["Docker host"]
    HOST --> NAT["Optional -p 127.0.0.1:18080:8080"]
    NAT --> LOCAL["Host client 127.0.0.1:18080"]
    BR --> PEER["Bridge peer access without -p"]
    HOST --> ROUTE["Routing / firewall / direct-route policy"]
```

On a standard user-defined bridge, containers on the same network can reach listening services by container IP/alias/service name **without Dockerfile EXPOSE or `-p`**. This is why a database can remain internal-only yet still serve the API.

### 11.2. Docker Networks Are Not Absolute Tenant Boundaries by Default

If multiple unrelated workloads join the same bridge network, they can exchange traffic per driver policy even without host ports. Avoid one shared default network for all app tiers; create separate networks for frontend/backend and attach only containers that genuinely need access.

### 11.3. User-Defined Bridge vs. Default Bridge

A user-defined bridge provides built-in service-name DNS and other management features; the default `bridge` has different semantics. Never make security decisions based solely on network name: verify **membership, driver, isolation options, host routing, and firewalls**.

### 11.4. Internal Access Sources Must Be in the Threat Model

- A container suffering RCE on the same bridge can probe peer databases/metrics.
- A container with the Docker socket can manipulate the daemon and widen reachability.
- The host can reach container IPs on a Linux bridge by default.
- A container attached to multiple networks can bridge trust zones within its granted permissions.
- A proxy container can turn an internal port public even though the database has no direct `-p`.

### 11.5. Do Not Confuse "No Host Publishing" with "No Ingress"

"No host port published" eliminates only **one type of access path**. Service-to-service, host-to-container, overlay, VPN, direct route, reverse proxy, and host network paths remain. Check every relevant path.

## 12. Direct Routing, Gateway Modes, and Cases Outside Default NAT

### 12.1. Why You Need to Know This

Docker Engine supports bridge gateway modes such as `nat`, `routed`, `nat-unprotected`, and `isolated` in appropriate configurations. With direct routing, remote hosts may have a route straight to the **container IP** rather than a host-published IP/port.

### 12.2. General Meaning of Modes

| Mode / Setting | Core Meaning per Docker Docs | Risk if Misassumed |
| --- | --- | --- |
| `nat` (common) | NAT/masquerading for published ports, firewall rules | Host port may become public if bind IP is omitted |
| `routed` | No NAT for published ports; keeps firewall rules for published container ports | Remote routes reach container IP; host port mapping behaves differently |
| `nat-unprotected` | Allows direct routing even to **unpublished** ports in applicable networks | Unpublished ports can still be reachable via routing |
| `isolated` | Isolated internal network per gateway mode configuration | Does not mean the app is authenticated; verify network setup |
| `allow-direct-routing`/trusted interfaces | Per-network setting enabling direct routing | A port published to a restricted host IP may not be the final boundary |

**Do not** assume identical semantics across all Docker versions; inspect daemon configuration, network driver options, and actual routes/firewalls.

### 12.3. Example Reasoning Table

```text
Image:
  EXPOSE 8080
Application:
  LISTEN 0.0.0.0:8080 inside container
Docker:
  no -p on container
Network:
  gateway_mode_ipv4 = nat-unprotected
External:
  has route to container subnet; host firewall permits
```

Conclusion: **container IP:8080 can be reached directly** despite having no `-p`. That is why audits must check network driver/gateway mode/direct routing rather than only `docker port`.

### 12.4. In `routed` Mode, `HostPort` May Not Mean NAT

Port mappings may specify which container ports are permitted to be routed without traditional host-port NAT. When inspecting, do not automatically translate every entry into `HOST:PORT→CONTAINER:PORT`; understand the mode and routed addresses.

### 12.5. Do Not Configure Gateway Modes in Unauthorized Labs

Changing Docker daemon network settings or bridge gateway modes can affect all containers on the host. This lesson's labs use tabletop/read-only inspection; any daemon modifications must occur inside an administrator-controlled lab VM.

## 13. Docker Host Networking, `--network none`, and Rootless Variants

### 13.1. `--network host` Removes the Port Mapping Boundary

On Linux Docker Engine, when a container uses host networking, it shares the host's network namespace/stack and has no separate bridge container IP. An app binding `0.0.0.0:8080` directly uses the host interfaces/port 8080 subject to privileges/config. `-p` and `-P` are typically **ignored with a Docker warning** in host mode.

```bash
# Syntax illustration only; do not run on a public host:
docker run --rm --network host \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

**Especially dangerous** if the host has a public IP and the app accidentally binds all interfaces; Dockerfile `EXPOSE` decides nothing here.

### 13.2. Docker Desktop Host Networking Differs from Native Linux

Docker Desktop provides host networking support in specific versions/configurations with platform-specific layer/feature limits. Docker Desktop also runs a Linux VM and forwarding layer, so never extrapolate host socket behavior directly from a bare-metal Linux Engine. When assessing, record the platform (native Linux / Desktop / rootless), version, and network mode.

### 13.3. `--network none` Does Not Disable All Process Activity

`--network none` leaves the container without external network attachments in that Docker mode, though a loopback network namespace can still exist. It does not prevent data exchange via mounted volumes, host IPC, files, or other granted mechanisms.

### 13.4. Rootless Docker/Podman

Rootless networking may traverse user-space forwarders such as RootlessKit/pasta/slirp4netns depending on runtime. Host port semantics, privileged ports, rootless network backends, and IPv6 support differ from rootful Engine. Do not use the exact same `iptables` command to prove rootless publish mappings; inspect runtime metadata and test from proper vantage points.

### 13.5. Docker-in-Docker and Sidecars

Nested containers/daemon forwarding add at least one more network layer. A mapping published inside a Docker-in-Docker service may not exist on the real host; a sidecar sharing a network namespace can open listeners on the same IPs/ports invisibly to an application team inspecting only the main image.

## 14. Firewalls, Docker NAT, and Cloud Security Controls

### 14.1. Host Firewall Is Not the Sole Evidence

Docker manages its own networking rules (typically iptables/nftables backend or equivalent). In many configurations, Docker-published ports can bypass expectations set by `ufw` host rules due to packet paths/NAT/filter chains. Docker docs warn against relying on UFW rules alone to block published ports.

### 14.2. Layers Determining Reachability

- Listener/protocol inside the container namespace.
- Docker bridge/host network mode.
- Docker publish rules/DNAT/userland proxy/direct routing.
- Host packet filters and `FORWARD` chains/`DOCKER-USER` or nftables equivalents.
- Node routing/IP forwarding.
- Cloud security groups/firewall ACLs.
- Perimeter/LB/ingress/controller policies.
- VPC/VPN/peering/overlay paths.
- Application TLS/authn/authz.

A deny rule on a cloud firewall may block the Internet while still allowing same-host or same-bridge access. Never use "cloud security group closed" as an excuse to drop auth on internal admin endpoints.

### 14.3. `DOCKER-USER` and Packet Translation

With Docker's iptables backend, the `DOCKER-USER` chain is typically reserved for user-defined filtering prior to Docker's forward rules. Packets to published ports may already be DNATed, so rules must examine **post-NAT addresses/ports** or conntrack original destination if policy relies on the original host port. If Docker uses the nftables backend or another version, apply rules per the **exact backend documentation**—never blindly copy `iptables -I DOCKER-USER ...`.

### 14.4. Do Not Modify Host iptables/nftables During This Lesson

Labs perform read-only checks only when authorized by the host admin. Modifying rules can sever cluster connectivity, break Docker networking, or introduce vulnerabilities. This lesson emphasizes **reproducing in a lab VM first**, with change management and rollback.

### 14.5. Cloud LoadBalancer and "Actually Public Ports"

Verify end-to-end:

```text
Public internet → cloud LB:443/TCP
  → security group allows only expected sources
  → reverse proxy:443 with TLS
  → backend Docker host/pod:8080
  → application 0.0.0.0:8080
```

In this model, app port 8080 **may not be directly public**, yet the application service **is still public via LB:443**. "No host `-p 8080`" does not mean the application is private.

### 14.6. Negative Tests Must Not Rely on the Words "Firewall Enabled"

Record IP address family, source network, destination, protocol/port, expected allow/deny, and actual result. Testing from an authorized external source is what matters for public exposure; testing from localhost is no substitute.

## 15. Docker Compose: `expose` and `ports` Are Two Distinct Declarations

### 15.1. `expose` Describes Internal Ports

```yaml
services:
  db:
    image: registry.example.invalid/lab/db@sha256:<APPROVED_DIGEST>
    expose:
      - "5432"
    networks:
      - backend
networks:
  backend: {}
```

In Compose, `expose` documents container ports intended to serve networked services, **without publishing to the host**. Containers on the same network can generally reach service ports **even without `expose`**; it is neither an allowlist nor a firewall. Dockerfile `EXPOSE` metadata may also still be present when Compose omits `expose`.

### 15.2. `ports` Creates Host Mappings

```yaml
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
```

This maps host IPv4 loopback 18080 → container 8080/tcp in common Docker bridge setups. Writing `"18080:8080"` without specifying a host IP typically defaults to all host interfaces.

### 15.3. Long Syntax Is Easier to Review

```yaml
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
        name: api-loopback
```

This YAML is illustrative and cannot run verbatim due to the placeholder image digest. Long syntax clearly spells out target/published/host_ip/protocol. Depending on Compose engine/network settings, `host_ip`/binding support may vary; Compose may reject mappings unsupported by the engine.

### 15.4. When Can `ports` Expose a Database?

```yaml
services:
  database:
    image: registry.example.invalid/lab/db@sha256:<APPROVED_DIGEST>
    ports:
      - "5432:5432"
```

On a host with an external interface, this config can make TCP/5432 unintentionally reachable depending on firewalls/routing. An API on the same network can connect to `database:5432` **without** database `ports`. Thus most internal backends **should not publish host ports**.

### 15.5. Quote Strings to Avoid YAML Parsing Pitfalls

Use `"127.0.0.1:18080:8080"` or long syntax, especially with colons and ranges. `ports` and `expose` declare only network behavior; they do not configure TLS/authn for the app.

## 16. Compose Network Segmentation: Frontend and Backend

### 16.1. Safer Pattern Example

```yaml
name: lab-stack
services:
  gateway:
    image: registry.example.invalid/lab/gateway@sha256:<GW_DIGEST>
    ports:
      - "127.0.0.1:18443:8443"
    networks:
      - frontend
      - backend

  api:
    image: registry.example.invalid/lab/api@sha256:<API_DIGEST>
    expose:
      - "8080"
    networks:
      - backend

  database:
    image: registry.example.invalid/lab/database@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

This is a **lab review sample, not a full production spec**. `internal: true` helps create an externally isolated network per Compose/network driver semantics, yet `gateway` also belongs to `backend` and could forward traffic to `api`/`database` if misconfigured. Docker networks **do not filter L7 traffic between members**, and `expose` does not restrict service-to-service access.

### 16.2. Path Analysis

```mermaid
flowchart LR
    HOST["Docker host local client"] --> PUBLISH["127.0.0.1:18443 → gateway:8443"]
    PUBLISH --> GW["gateway container"]
    GW --> API["api:8080 on backend network"]
    API --> DB["database:5432 on backend network"]
    PEER["Compromised container on backend"] --> API
    PEER --> DB
    INTERNET["Internet client"] -.-> BLOCK["No intended direct gateway host mapping"]
```

The dashed line "No intended direct gateway host mapping" refers only to the mapping declared in the example; it **does not prove the Internet cannot reach it via other routing/proxies/firewalls**. Security requirements demand empirical verification.

### 16.3. Tier Separation Tip

If `gateway` needs only `api` and not `database`, design networks so **gateway does not directly share a network with database**—for instance `edge`, `api-net`, `data-net`, with only `api` joining `data-net`. Separated networks only add value if container memberships do not create overly broad shortcuts.

### 16.4. Inspecting Compose Runtime

```bash
# READ-ONLY on Compose LAB; read access to the Docker daemon is still privileged.
docker compose ps
docker compose port gateway 8443
docker compose config --services
docker network inspect lab-stack_backend
```

Full `docker compose config` can expose environment values/secrets in the configuration; prefer `--services` and specific needed fields. `docker compose port` reports configured mappings rather than replacing positive/negative reachability tests.

### 16.5. An Internal Network Does Not Block Host Access in Every Case

Network driver/daemon rules, direct routing, host mode, and connected gateways affect exposure; never call `internal: true` a replacement for TLS/auth or threat modeling.

## 17. TCP and UDP: Check Twice for One Port Number

### 17.1. `EXPOSE` Defaults to TCP

```dockerfile
EXPOSE 53
EXPOSE 53/udp
```

Corresponding to TCP/53 (default) and UDP/53. If an app accepts only UDP/53, `EXPOSE 53` alone misstates the protocol.

### 17.2. Publishing a Specific Protocol in Docker

```bash
# LAB-ONLY: only when a real service has a UDP listener on 5353.
docker run --rm -p 127.0.0.1:15353:5353/udp \
  registry.example.invalid/lab/udp-service@sha256:<APPROVED_DIGEST>
```

You cannot use a TCP `curl` to verify a UDP service. If the same port number uses both TCP and UDP, two mappings are needed.

### 17.3. Some Ports Do Not Reflect the Application Protocol

TCP/443 can be HTTPS, gRPC over TLS, or a custom protocol. UDP/443 often relates to QUIC/HTTP3, yet nothing is guaranteed by port number alone. Audit L7/TLS termination, public endpoints, and auth separately.

### 17.4. UDP Scans/Tests Are Hard to Interpret

UDP establishes no handshake like TCP. A packet without a response does not prove a port is closed: the app may stay silent on invalid payloads, a firewall may drop packets, or ICMP may be filtered. Labs favor valid, internal, authorized server/packet-generator tests.

## 18. Diagnosing Failed Connections in Evidence Order

### 18.1. Decision Tree

```mermaid
flowchart TD
    TEST["Client cannot reach expected service"] --> SRC["Record source, dst IP, port, protocol, IPv4/IPv6"]
    SRC --> APP{"Actual listener in target namespace?"}
    APP -->|"No"| FIXAPP["Check app startup/bind address/port"]
    APP -->|"Yes"| MAP{"Expected mapping/Service/route exists?"}
    MAP -->|"No"| FIXMAP["Review Docker -p / Compose ports / K8s Service"]
    MAP -->|"Yes"| ACL{"Firewall/SG/NetworkPolicy/proxy permits?"}
    ACL -->|"No"| REVIEW["Review rule minimally; do not open 0.0.0.0 blindly"]
    ACL -->|"Yes"| L7{"TLS/auth/protocol/health correct?"}
    L7 -->|"No"| APPFIX["Debug application/proxy config"]
    L7 -->|"Yes"| OBS["Capture evidence, inspect NAT/route/conntrack as authorized"]
```

### 18.2. Failure Modes

| Symptom | Possible Cause | Safe Check |
| --- | --- | --- |
| `Connection refused` | No listener/route at IP:port, actively rejected | `ss` in namespace, app logs |
| `Connection timed out` | Firewall drop, no route, LB health, protocol mismatch | Source/destination/path, ACL/SG |
| Host `localhost` OK, remote FAIL | Host loopback bind or upstream ACL | Inspect `HostIp` and remote firewall |
| Remote OK but expected host FAIL | Client uses wrong port/IP family; different DNS | Inspect actual mapping/route |
| Docker `-p` present but app unreachable | App binds `127.0.0.1` inside container | `ss -lntup` inside container |
| `docker ps` shows `8080/tcp`, host fails | No host publishing configured | `docker port`/inspect |
| Docker `-P` changes port after restart | Dynamic host binding | `docker port` instead of hardcoding |
| IPv4 works, IPv6 fails | Bind/AAAA/bridge/IPv6 routing mismatch | Check both families |
| TCP works, UDP fails | UDP not published or app not bound to UDP | `-p .../udp` + app UDP tests |
| Same-bridge peer works, Internet fails | No host publication or ingress ACL | Avoid concluding "app down" |
| Port unintentionally published on all interfaces | Omitted `127.0.0.1`/explicit host IP | Fix Compose/Engine config and audit |

### 18.3. `ss`, `docker port`, and `curl` Provide Different Evidence

- `ss`: listening sockets in the observed namespace.
- `docker port`: runtime host mappings.
- `curl`: one HTTP(S) connection from a specific source, not representative of TCP/UDP in general.
- `traceroute`/`ip route`: routing indicators, not validating app responses.
- Firewall/LB audit logs: dataplane allow/block records, which may have coverage gaps.

### 18.4. Do Not Run `nmap` on the Internet to "Verify"

A broad port scan can violate scope and disrupt services. In this lesson, use **instructor-authorized endpoints/vantage points** or tabletop exercises. For production verification, require change approval, defined targets/rate/time windows, and safe logging.

## 19. Kubernetes `containerPort` Is a Declaration, Not a Socket-Opening Command

### 19.1. Pod Network Namespace

In the standard Kubernetes networking model, each Pod gets a Pod IP and its own network namespace; containers in the same Pod share localhost/the network namespace. Other Pods must use Pod IPs or Services and are subject to CNI/network policy controls.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-review
  namespace: networking-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-review
  template:
    metadata:
      labels:
        app: api-review
    spec:
      containers:
        - name: api
          image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
```

`containerPort: 8080` is descriptive port metadata and can serve as a named target port. It **does not make the app listen, open a host port, create a Service, or restrict other ports**.

### 19.2. A Pod Can Still Listen on an Undeclared Port

If a process actually binds `0.0.0.0:9090` inside the Pod without declaring `containerPort: 9090`, Pod IP:9090 can still be reachable from other Pods when routing/CNI policies allow. Thus `containerPort` is neither an allowed-port list nor a firewall.

### 19.3. Named Ports Help Service Mapping

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

A Service can use `targetPort: http` to map to a named port. If a Service uses a numeric `targetPort: 8080`, declaring `containerPort` is not required for traffic to reach the listening app.

### 19.4. Bind Address Remains the Primary Issue

If a process in a Pod listens only on `127.0.0.1:8080`, a sidecar in the same Pod can connect via localhost, whereas a Service from another Pod targeting Pod IP:8080 typically fails. `containerPort` does not change a listener to `0.0.0.0`.

### 19.5. Pod IPs Are Not Automatically Public on the Internet

By default, Pod IPs serve cluster networking; external routing to Pod CIDRs depends on VPC/VPN/direct routes, CNI, node firewalls, and other policies. Do not conclude a Pod IP is completely private merely because it lacks public DNS.

## 20. Kubernetes Services: ClusterIP, NodePort, LoadBalancer

### 20.1. What Does a Service Do?

A Service exposes a stable endpoint and routes to backend Pods based on selectors/EndpointSlices. It does not start processes or alter which port an app binds. The Service model is not identical to Docker `-p`.

| Service Type | Client-Facing Address/Port | Public Exposure |
| --- | --- | --- |
| `ClusterIP` (default) | Cluster virtual IP / Service DNS + port | Not public Internet by itself; reachable in-cluster per network policy |
| `NodePort` | Node IP + nodePort | Reachable from networks that can reach Node IPs when ACLs/firewalls permit |
| `LoadBalancer` | IP/hostname of an LB provisioned by cloud/provider/controller | Public or internal depends on LB scheme/routing/SGs |
| `ExternalName` | DNS CNAME to another name | Creates no proxy/host port mapping |
| Headless Service | Backend endpoints via DNS, no virtual ClusterIP | Creates no Internet route by itself |

### 20.2. ClusterIP Is Not an Authentication Boundary

A ClusterIP Service operates within the cluster network, where other Pods can attempt access unless NetworkPolicy or other restrictions exist. An attacker with execution inside another Pod can target internal endpoints. Define tenant/namespace trust boundaries; never treat `type: ClusterIP` as a firewall.

### 20.3. NodePort Creates an Entry Point via Node IPs

NodePort allocates ports from a default range typically `30000–32767`; clusters may configure a different range. It opens entry points on Node IPs via the service dataplane, while actual reachability depends on node addresses, routes, kube-proxy/eBPF, host firewalls, cloud ACLs, and Service health. A NodePort does not automatically mean accessible from every Internet IP, yet it is **exposure requiring review**.

### 20.4. LoadBalancer Can Be Public or Private

There are internet-facing LBs, internal LBs, and diverse controller implementations. Even when a Service shows a hostname in status, verify listeners, schemes, subnets, SGs, targets, TLS, and routes. An internal LB may still be reachable via VPN/peering even if not on the public Internet.

### 20.5. An LB Might Not Have a NodePort

Many LB Services allocate a NodePort by default; Kubernetes supports `allocateLoadBalancerNodePorts: false` for implementations routing directly to Pods where supported. Never assume every `LoadBalancer` has a NodePort. Inspect configuration, actual dataplane, and status.

## 21. Three Ports of a Kubernetes Service: `port`, `targetPort`, `nodePort`

### 21.1. ClusterIP Maps Ports in Two Places

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-service
  namespace: networking-lab
spec:
  type: ClusterIP
  selector:
    app: api-review
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Explanation:

- In-cluster clients call `api-service:80/TCP`.
- `port: 80` is the Service frontend port.
- `targetPort: 8080` is the backend Pod IP port.
- The real process must listen on a reachable Pod IP/port.
- This does not publish TCP/80 on the host or Internet.

### 21.2. NodePort Adds One More Port

```yaml
spec:
  type: NodePort
  selector:
    app: api-review
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 31080
      protocol: TCP
```

```text
Authorized client -> NodeIP:31080/TCP
  -> Service frontend:80/TCP
  -> PodIP:8080/TCP
  -> Process listening on reachable Pod address:8080
```

Do not call `31080` a "containerPort", or change `containerPort` to `31080` just because NodePort uses that number.

### 21.3. Named `targetPort` Requires a Named Container Port

```yaml
# Service ports fragment:
ports:
  - port: 80
    targetPort: http
    protocol: TCP
```

When using `targetPort: http`, backing Pods must declare a port named `http` pointing to the right port. If a backend Pod lacks the matching named port, Service lookup may fail to route as expected.

### 21.4. Service Without Ready Endpoints

Service YAML may be valid, with a ClusterIP and NodePort, yet have no ready backends due to a mismatched Pod selector, unready Pods, or missing EndpointSlices. Check `kubectl get endpointslice`/`get pods -l ...` rather than rushing to open an all-interfaces host firewall.

### 21.5. Port 443 Does Not Automatically Enable TLS

A Service `port: 443` may forward plaintext HTTP from a proxy to a backend if TLS terminates at the LB. Distinguish TLS termination, hop-by-hop mTLS, and application auth; never infer security from port numbers.

## 22. Ingress/Gateway: Public Entrypoints Are Not Necessarily Backend Ports

### 22.1. Common L7 Model

```mermaid
flowchart LR
    USER["External client"] --> DNS["api.example.invalid DNS"]
    DNS --> LB["Public LoadBalancer:443"]
    LB --> GATEWAY["Ingress/Gateway proxy\nTLS/auth/rate limits"]
    GATEWAY --> SVC["ClusterIP Service:80"]
    SVC --> POD["Pod IP:8080"]
    POD --> PROCESS["Process listening 0.0.0.0:8080"]
```

The application is still exposed externally **via LB:443**, even though backend `8080` has no direct NodePort/public host port. An accurate inventory must record both external entrypoints and internal target mappings.

### 22.2. Ingress Resources Need a Controller

An Ingress YAML does not run a reverse proxy on its own. An active Ingress controller and matching routes/status are required. Gateway API requires a GatewayClass/controller, Gateway listeners, and accepted/attached Routes. Inspect actual LB/proxy configs, not just specs.

### 22.3. TLS Can Terminate at the Proxy

If TLS terminates at the edge, proxy→backend traffic may be plaintext by design. Security review must determine whether internal trust boundaries require TLS/mTLS, NetworkPolicy, or a service mesh. HTTPS on a public domain does not guarantee every hop is encrypted.

### 22.4. Indirectly Exposed Metrics/Admin Ports

A backend debug/metrics port 9090 that is not host-published can still become public through an unintended Ingress path or Gateway route. Another public path can bypass gateway policies if a NodePort/hostPort remains open.

### 22.5. Application Authorization Cannot Be Skipped

Proxy WAF/TLS/rate limiting reduces risk, yet application code still needs authn/authz, secret management, and CVE remediation; cluster-internal clients may have paths that bypass the proxy.

## 23. `hostPort` and `hostNetwork`: Ports Can Appear on Node IPs

### 23.1. `hostPort` Is Not `NodePort`

```yaml
# Container spec fragment
ports:
  - name: metrics
    containerPort: 9090
    hostPort: 19090
    protocol: TCP
```

`hostPort` configures a host port mapping for a container via CNI/runtime port mapping, tied to Pod placement/node; it differs from Service NodePort managed by the Kubernetes service dataplane. Multiple Pods on the same node requesting the same hostPort/protocol encounter collisions or scheduling constraints.

### 23.2. `hostNetwork` Uses the Node's Network Namespace

```yaml
# Pod spec fragment, do not deploy verbatim
spec:
  hostNetwork: true
  containers:
    - name: agent
      image: registry.example.invalid/lab/agent@sha256:<APPROVED_DIGEST>
      ports:
        - containerPort: 9100
```

When `hostNetwork` is enabled, the app can bind directly to Node IP:9100 subject to privileges/runtime. `containerPort` is metadata and does not stop a process from binding extra ports. An agent accidentally listening on `0.0.0.0:9100` can expose an endpoint on the host's public IP even without a Service.

### 23.3. NetworkPolicy and `hostNetwork`

Kubernetes docs note that NetworkPolicy behavior for `hostNetwork` Pods is implementation-dependent; many CNIs cannot classify `hostNetwork` Pod traffic by `podSelector` the way they do normal Pod networks. Never trust NetworkPolicy as the sole safeguard for `hostNetwork` workloads; use host firewalls, node isolation, and authentication.

### 23.4. Why `hostNetwork`/`hostPort` Should Usually Be Exceptions

- Can expose ports on public node interfaces.
- Port collisions and scheduling placement constraints.
- Hard to review multi-node routing.
- Differences between dev and production environments.
- Potential traffic bypass past gateways/meshes.
- Node agents carry higher privileges than web services need.

Enable only with a reviewed technical requirement for a daemon/network agent, complete with owner, source ACLs, and runtime port inventory.

## 24. `kubectl port-forward`: Temporary Access Paths Can Create Exposure

### 24.1. How It Works

`kubectl port-forward` opens a local listening port on **the machine running kubectl** and tunnels traffic through the Kubernetes API/kubelet to a Pod or Pod-backed object. kubectl documentation specifies `--address localhost` by default; it attempts to bind IPv4/IPv6 loopback where applicable.

```bash
# LAB-ONLY: requires RBAC permissions and only on authorized clusters/namespaces.
# Opens a local listener; do not run arbitrarily from production/shared bastions.
kubectl -n networking-lab port-forward \
  service/api-service 18080:80
```

In this example, `127.0.0.1:18080` is **localhost on the machine running kubectl**, not node or Pod localhost. `service/api-service` can map to the selected backing Pod's targetPort.

### 24.2. `--address 0.0.0.0` Can Open a Path from Off-Host

```bash
# DO NOT RUN on laptops/public/shared CI hosts; risk illustration only:
kubectl -n networking-lab port-forward \
  --address 0.0.0.0 service/api-service 18080:80
```

When host interfaces/firewalls allow, clients from other networks can connect to the port-forward port and reach a Service that only has a ClusterIP. This is a **new publishing path** outside the Service type.

### 24.3. RBAC for `port-forward`

Permission to start a port-forward session involves the Kubernetes API subresource `pods/portforward`, subject to cluster RBAC/authorization. Audit who holds this permission, kubeconfig access, audit events, bastion access, session lifecycles, and scope of use. Never cite `ClusterIP` to claim no user can forward traffic outward.

### 24.4. Do Not Use `port-forward` as Production Ingress

It depends on the kubectl session and Pod lifecycle; when the selected Pod stops or the API connection drops, forwarding terminates. It provides no TLS/auth, rate limiting, HA, WAF, or route governance like a production gateway.

### 24.5. Safe Debugging Checklist

- Use `--address localhost`/`127.0.0.1` and a high, unused local port.
- Never choose `0.0.0.0` without an approved, isolated network.
- Do not forward admin/database/metrics without a business need.
- Record requestor, source machine, namespace, target service/port, and duration.
- Terminate `port-forward` immediately when done.
- Never use multi-tenant shared runners to open listeners to internal services.

## 25. NetworkPolicy: Controls Traffic, Does Not Create Listeners or Services

### 25.1. A Pod Can Still Be Called on an Undeclared Port

Kubernetes NetworkPolicy defines ingress/egress isolation based on selectors/IP blocks/ports. It **creates neither listening processes nor public IPs**; it only restricts traffic according to the CNI implementation. If an app listens on TCP/8080 even without `containerPort` declared, policies can allow/deny based on the actual destination port.

### 25.2. Default Is Typically Non-Isolated

Without an ingress NetworkPolicy selecting a Pod, the Pod is typically non-isolated for ingress by default. Another Pod in a different namespace can connect internally to API/DB if routing/CNI allows. A CNI that enforces NetworkPolicy is required; creating YAML objects when the CNI lacks support yields no filtering.

### 25.3. Default-Deny Ingress Example

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: networking-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

This is a **review file only**. Running `kubectl apply` on a live namespace can break legitimate ingress and cause outages. In labs, apply only in an authorized isolated namespace with rollback ready. It does not block egress by itself.

### 25.4. Allow Only Frontend Pods into API TCP/8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: networking-lab
spec:
  podSelector:
    matchLabels:
      app: api-review
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: frontend
      ports:
        - protocol: TCP
          port: 8080
```

This policy grants TCP/8080 ingress from selected peers in the same namespace per `podSelector` semantics here; it **does not authenticate users** and creates no LoadBalancer. If other NetworkPolicies also select the API, allow rules add up, potentially widening scope beyond expectations.

### 25.5. Egress Must Also Be Considered

If the client Pod has egress isolation and the API has ingress isolation, both directions must permit the connection. NetworkPolicy enforcement may not take effect instantaneously upon object creation depending on the CNI, and existing connections have implementation-specific behavior. Never treat `kubectl get networkpolicy` showing YAML as sufficient evidence; run positive/negative connectivity tests.

### 25.6. Limitations to Remember

- Does not replace application authn/authz.
- Does not protect `hostNetwork`/node-local traffic identically to Pod traffic by default.
- Does not directly block loopback inside the same Pod.
- Does not replace TLS/mTLS or L7 route filtering.
- Can be affected by source NAT/LB implementations.
- Should not be used as proof an admin endpoint is unreachable everywhere if a `port-forward` or `NodePort` still exists.

## 26. An Application Can Have Multiple Public and Internal Paths

### 26.1. Common Paths

```text
Public:
  Internet -> LB:443 -> Gateway -> Service:80 -> PodIP:8080

Internal:
  Worker Pod -> Service:80 -> PodIP:8080
  Sidecar in same Pod -> 127.0.0.1:8080

Administrative:
  Operator laptop -> port-forward local:18080 -> PodIP:8080
  Node IP:31080 -> NodePort -> PodIP:8080

Unexpected:
  Pod hostNetwork 0.0.0.0:9090 on public Node IP
  Proxy wildcard route -> metrics PodIP:9090
```

**All of these paths can coexist simultaneously.** A ClusterIP Service does not stop another proxy/Gateway/port-forward/hostNetwork from exposing the application.

### 26.2. Inventory by Entrypoint, Not Just Port Metadata

Each endpoint should record:

| Field | Example |
| --- | --- |
| Business service | payments-api |
| Public/internal/admin classification | Public via Gateway only |
| Entry point IP/DNS/port/protocol | `api.example.invalid:443/TCP` |
| Client source zones | Internet with WAF/auth |
| Frontend proxy/LB | Gateway listener HTTPS |
| Kubernetes Service | `payments:80/TCP` |
| Actual Pod listener | `0.0.0.0:8080/TCP` |
| Side channel | Debug port 9090 disabled |
| Security control | TLS, auth, NetworkPolicy, no NodePort |
| Evidence time | UTC test timestamp |
| Owner + change approval | Product/Platform Security |

### 26.3. Watch Out for TLS Termination

An HTTPS/443 Gateway may forward plaintext HTTP/8080 internally. If the threat model requires encryption across every hop, use mTLS/service mesh/backend HTTPS with proper policies. Port 443 **does not automatically prove** the backend is secured.

### 26.4. Public IP Does Not Equal Public Access, and Vice Versa

A LoadBalancer may have an external hostname yet have Internet access blocked by a security group; a host may lack a public IPv4 address yet have routable IPv6 or a reverse proxy/port-forward exposed outward. To conclude accurately, cross-check **all address families and paths**, testing from authorized sources.

### 26.5. Monitoring to Detect New Public Exposure

Track changes to Docker `PortBindings`, Compose `ports`, Kubernetes Service types/NodePorts, Ingress/Gateway routes, LB listeners, Pod `hostPort`/`hostNetwork`, `port-forward` audit events, and firewall/security-group rules. Controls should alert whenever admin/metrics/db surfaces appear at the public edge.

## 27. Designing Ports by Least-Exposure Principles

### 27.1. Deciding "Who Needs to Connect?"

| Port Role | Example | Where Should It Be Reachable From? | Additional Protections |
| --- | --- | --- | --- |
| Public frontend | Gateway HTTPS/443 | Internet if required by business | TLS, auth, rate limit/WAF, audit |
| Backend API | TCP/8080 | Gateway and authorized service callers | NetworkPolicy/mTLS/auth |
| Database | TCP/5432 | Authorized apps/backup operators via private network | DB auth/TLS, no host publishing |
| Metrics | TCP/9090 | Prometheus/monitoring only | Auth, network isolation |
| Debug/admin | TCP/9229, 5005, 6060 | Disabled in prod or approved bastion loopback | Strong auth, short lifetime, audit |
| Health | TCP/8081 | Kubelet/proxy and authorized monitoring | Never disclose secrets/stack traces |
| System agent | TCP/9100 or custom UDP | Controlled node/monitoring network | Host firewall, LSM/capabilities |
| DNS | UDP/TCP 53 | Trusted resolvers/clients only | Never run as an open resolver |

### 27.2. Decision Tree

```mermaid
flowchart TD
    INVENTORY["Detected process listener / port metadata"] --> NEED{"External client needs it?"}
    NEED -->|"No"| PRIVATE["Use internal bridge/Service network"]
    NEED -->|"Yes"| CONTROLLED["Public via reviewed LB/Gateway"]
    PRIVATE --> ISOLATE["Segment networks + app auth + policies"]
    CONTROLLED --> EDGE["TLS/auth/allowlist/rate limit"]
    ISOLATE --> CHECK["Verify actual listener + route + allowed/denied sources"]
    EDGE --> CHECK
    CHECK --> RISK{"Unintended path reachable?"}
    RISK -->|"Yes"| REM["Remove mapping/route, assess incident, retest"]
    RISK -->|"No"| MONITOR["Monitor drift + revalidate on changes"]
```

### 27.3. Fix Errors at the Right Layer

- App binds wrong IP/port → fix the application.
- Docker `-p` missing host IP → pin host IP or remove publishing.
- Compose `ports` on unneeded DB → remove mapping, keep service-to-service network.
- Docker `-P` publishes debug → explicitly publish only needed ports.
- Unneeded Kubernetes NodePort → use ClusterIP and approved Gateway.
- Ingress/HTTPRoute exposes admin path → remove route or enforce policy.
- Port-forward opened on `0.0.0.0` → terminate, switch to local-only.
- Host firewall fails to block Docker NAT as expected → fix per Docker backend docs.
- IPv6 overlooked → evaluate that family separately.

### 27.4. Avoid Disrupting Live Systems by Mistake

Before removing a DB host port or NodePort, inventory legitimate clients (backups/monitoring/ops) and migrate them to controlled private paths. Use canaries, keep rollback plans, and monitor connectivity errors; never delete a production mapping just to "test who is still calling" without a plan.

### 27.5. Clear Definition of Done

A public exposure cleanup is complete only when:

1. Excess mappings/routes are removed from desired state.
2. Runtime has rolled out and no unintended listeners/mappings remain.
3. Positive tests from approved clients still PASS.
4. Negative tests from unauthorized zones FAIL as expected.
5. IPv4, IPv6, and relevant TCP/UDP protocols are verified.
6. Actual firewall/SG/NetworkPolicy/proxy state is reconciled.
7. Audit evidence, owner, and follow-up monitoring are recorded.

## 28. Lab 1 — Inspecting a Dockerfile and Predicting Which Ports Are Truly Reachable

### 28.1. Objective

Distinguish **EXPOSE metadata**, listeners, Docker host publishing, and network peers without running containers. This tabletop exercise works when a Docker VM lab is unavailable.

### 28.2. Simulated Image and Processes

```dockerfile
FROM registry.example.invalid/lab/base@sha256:<APPROVED_DIGEST>
EXPOSE 8080/tcp
EXPOSE 9090/tcp
ENTRYPOINT ["/app/server"]
```

```text
Process sockets:
  API:    0.0.0.0:8080/tcp
  Admin:  127.0.0.1:9090/tcp
Docker: user-defined bridge, default nat mode
```

Four run options:

- A: no `-p`.
- B: `-p 127.0.0.1:18080:8080/tcp`.
- C: `-p 18080:8080/tcp`.
- D: `-P`.

### 28.3. Matrix Completion Exercise

| Source → Destination | A | B | C | D |
| --- | --- | --- | --- | --- |
| Process inside container → loopback:8080 | ? | ? | ? | ? |
| Docker peer on same bridge → ContainerIP:8080 | ? | ? | ? | ? |
| Docker host → `127.0.0.1:18080` | ? | ? | ? | ? |
| Remote external → HostPublicIP:18080 | ? | ? | ? | ? |
| Remote external → host port mapped to admin:9090 | ? | ? | ? | ? |
| A UDP-only client → 8080/udp | ? | ? | ? | ? |

### 28.4. Guided Solution

- A: no host published mapping; app can still be reachable from peers/host via container IP per network driver.
- B: host loopback TCP/18080 maps to API TCP/8080; unreachable from the Internet under default bridge/NAT and modern Docker versions.
- C: Docker may publish 18080 across all host addresses; if routes/firewalls allow, external reachability is real.
- D: `-P` reads exposed metadata and allocates **dynamic host ports**; it can create mappings for both API and admin even though admin listens only on loopback and does not currently receive DNAT traffic. If admin later changes its bind, the existing mapping creates risk.
- UDP is not automatically published by TCP `EXPOSE`.
- Document caveats: Docker Engine version, IPv6, direct routes, gateway mode, firewalls, and actual listeners.

### 28.5. Critical Thinking Questions

1. If `EXPOSE 9090` is removed, will `-P` still pick a mapping for admin? No, unless other metadata/runtime `--expose` exists.
2. Without `EXPOSE 8080`, if explicit `-p 18080:8080` is used, does Docker publish it? Yes.
3. If the container binds only `127.0.0.1:8080`, does `-p` guarantee the app is reachable? No.
4. If the network switches to `nat-unprotected` and remote hosts have a route to the container subnet, could A have an external path? Yes.
5. If the host is dual-stack, is checking IPv4 alone enough? No.

**Deliverable:** a `source/destination/protocol/expected/evidence` table stating assumptions. **Pass criteria:** never conclude public/private solely from a Dockerfile.

## 29. Lab 2 — Proving Container Localhost Differs from Docker Host Localhost

### 29.1. Prerequisites

Optional lab only on an **authorized Linux Docker VM**, using an approved test Python image pinned by digest. Never run on Internet-facing/shared CI/production hosts. Publish only to host IPv4 loopback using an unused TCP port.

### 29.2. Test A: Python Binds Loopback Inside the Container

Terminal A in the lab VM:

```bash
# LAB-ONLY, command holds the terminal; image and digest must be real.
docker run --rm --name lab-loopback \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/python@sha256:<APPROVED_DIGEST> \
  python3 -m http.server 8080 --bind 127.0.0.1
```

Terminal B, same Docker host VM:

```bash
curl --connect-timeout 3 -v http://127.0.0.1:18080/
```

On default bridge/NAT, traffic published to container IP:8080 typically does not reach a listener bound only to container loopback; connecting to the host published port may fail. Do not assume results before checking the actual Docker network/daemon and logs.

### 29.3. Test B: Python Binds All IPv4 Interfaces Inside the Container

Safely stop container A, then:

```bash
# LAB-ONLY: still publishes only to host loopback, not all public interfaces.
docker run --rm --name lab-wildcard \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/python@sha256:<APPROVED_DIGEST> \
  python3 -m http.server 8080 --bind 0.0.0.0
```

Terminal B:

```bash
curl --connect-timeout 3 -I http://127.0.0.1:18080/
docker port lab-wildcard
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-wildcard
```

Test B typically returns an HTTP response if the image, app, and mapping work. If it fails, check container logs/port bindings/firewalls—do not hastily switch host binding to all interfaces to fix it.

### 29.4. Negative Cases

| Case | Expected |
| --- | --- |
| `EXPOSE 8080` but server not started | No server response |
| App binds container loopback, host DNATs to container IP | Usually does not reach process |
| App binds `0.0.0.0`, host publishes loopback | Local Docker host can connect |
| Host publishes `18080:8081`, app listens on 8080 | Backend port mismatch |
| Same-bridge peer calls ContainerIP:8080 | Depends on app bind and network policy; needs no host `-p` |
| Remote Internet calls HostPublicIP:18080 when `-p` is loopback | No default path in modern Docker |

### 29.5. Answers and Reporting

Record Docker version, native Linux/desktop/rootless, application bind, `docker port` output, TCP/HTTP results, and caveats. **Pass criteria:** distinguish loopback across the two namespaces, and know to adjust the app bind address rather than widening host interfaces.

## 30. Lab 3 — `-P`, ExposedPorts, Dynamic Host Ports, and Admin Ports

### 30.1. Prompt

Image metadata:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 9090/tcp
EXPOSE 5353/udp
```

Running app:

```text
API TCP/8080 binds 0.0.0.0
Admin TCP/9090 binds 0.0.0.0
DNS-like service UDP/5353 is enabled in some environments
```

A CI job used `docker run -P`. Security review asks which ports could become public if the host has a public IP.

### 30.2. Read-Only Observation on an Existing Lab Container

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port lab-api
docker inspect --format '{{json .Config.ExposedPorts}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
```

Simulated sample output:

```text
8080/tcp -> 0.0.0.0:49180
9090/tcp -> 0.0.0.0:49181
5353/udp -> 0.0.0.0:49182
```

Host port numbers are illustrative; Docker may select different numbers and include IPv6 mappings.

### 30.3. Tasks

1. List metadata exposed port/protocol pairs.
2. List actual host bindings and source zones that can connect.
3. What risk does admin port 9090/TCP pose if bound to all interfaces?
4. Does removing `EXPOSE 9090` fix an explicit `-p ...:9090` mapping? No.
5. Does `EXPOSE 5353/udp` automatically create a TCP 5353 publish? No.
6. What does `docker ps` showing only `8080/tcp` mean? Metadata only; no host binding.
7. Is `-P` always public by default? Must check host binding defaults/network mode/cloud ACLs.
8. If local-only API access is needed, what should replace `-P`? Explicit `-p 127.0.0.1:18080:8080` in the lab.

### 30.4. Submission

| Container Port/Protocol | EXPOSE? | App LISTEN? | HostIp:HostPort | Risk | Proposed Control |
| --- | --- | --- | --- | --- | --- |
| 8080/tcp | Yes | Yes | Fill in | Fill in | Fill in |
| 9090/tcp | Yes | Yes | Fill in | High if public admin | Do not publish directly |
| 5353/udp | Yes | Depends | Fill in | DoS/open service | Only where legitimate |

**Pass criteria:** do not infer host ports from EXPOSE, do not overlook UDP, and establish explicit policy for admin ports.

## 31. Lab 4 — Compose `expose` vs. `ports` and Backend Segmentation

### 31.1. Context

An application has API, database, and metrics. API serves local development, DB is needed only by API, and metrics are only for monitoring. Do not expose DB/metrics to the Docker host.

### 31.2. Sample Compose for Review

```yaml
name: security-lab
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<API_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - app-net
      - metrics-net
  db:
    image: registry.example.invalid/lab/db@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - app-net
  metrics:
    image: registry.example.invalid/lab/metrics@sha256:<METRICS_DIGEST>
    expose:
      - "9090"
    networks:
      - metrics-net
networks:
  app-net:
    internal: true
  metrics-net:
    internal: true
```

Placeholder digests make this file non-deployable. `internal: true` carries network driver semantics, without replacing application authorization/secret policies.

### 31.3. Inspecting Without Creating Containers

If the file exists in an isolated lab workspace:

```bash
docker compose -f compose.lab.yaml config --services
docker compose -f compose.lab.yaml config --networks
```

This is a configuration analysis step. Do not print full `docker compose config` to public logs since it can contain environment/secret values; do not run `up` on unauthorized hosts.

### 31.4. Expected Access Matrix

| Source | Destination | Expected |
| --- | --- | --- |
| Docker host localhost | API:18080 | Allow in lab |
| Remote public host | API HostPublicIP:18080 | Deny per loopback publish with proper Docker version/network |
| API | DB:5432 | Allow via `app-net` |
| API | Metrics:9090 | Allow via `metrics-net` |
| DB | Metrics:9090 | No direct shared network by design |
| Host external interface | DB:5432 | No host mapping |
| Host external interface | Metrics:9090 | No host mapping |

### 31.5. Anti-Pattern to Fix

```yaml
services:
  db:
    ports:
      - "5432:5432"
  metrics:
    ports:
      - "9090:9090"
```

Adding these two settings to Compose can open host/all-interface ports for DB/metrics **even though `expose` elsewhere remains unchanged**. The fix is removing public host mappings, ensuring service-to-service networks, and reviewing auth/TLS/ingress paths.

### 31.6. Questions and Criteria

If the API is compromised, can it call the DB over `app-net`? **Yes**—network segmentation does not replace DB auth. If a gateway proxy wildcard-routes to metrics, could metrics become public? **Yes**—L7 route controls are needed. If the Dockerfile lacks `EXPOSE 5432`, can the API call a listening DB? **Yes**, on the same network if routing/policies allow.

**Pass criteria:** distinguish internal reachability, host publication, and network membership, with positive and negative source/destination tests.

## 32. Lab 5 — IPv4/IPv6, Loopback, and Public Exposure from the Right Vantage Point

### 32.1. Objective

Do not conclude "port closed" after testing only `curl localhost` or checking only an IPv4 security group. This lab is **tabletop + read commands**; no real network scanning is needed.

### 32.2. Hypothetical Scenario

```text
Host Docker Engine: version >=28.0.0
Public IPv4: 203.0.113.10
Public IPv6: 2001:db8::10
Container app: TCP 8080 binds 0.0.0.0
Docker mapping: -p 18080:8080
Cloud IPv4 SG: inbound TCP 18080 denied except from VPN
Cloud IPv6 SG: inbound TCP 18080 allowed from ::/0
DNS A: 203.0.113.10
DNS AAAA: 2001:db8::10
```

Addresses/vulnerability scenario are **simulated data only** (TEST-NET and documentation IPv6). Do not access or scan these addresses.

### 32.3. Tasks

1. Which IPv4/IPv6 host interfaces can Docker `-p 18080:8080` bind?
2. Is a cloud IPv4 SG deny sufficient to declare the port non-public?
3. Which connection path does the DNS AAAA record reveal?
4. If the app binds only `0.0.0.0` while the host IPv6 proxy forwards to container IPv4, what can happen?
5. If changed to `-p 127.0.0.1:18080:8080`, is remote IPv6 exposure automatically eliminated? Must **verify actual bindings**.
6. What issue did Docker Engine older than 28.0.0 have with localhost publishing? Same-L2 reachability caveat.
7. Under `nat-unprotected`, why does a direct route to the container IP still matter?
8. What does a successful TCP test say about the same-numbered UDP port? Proves nothing for UDP.

### 32.4. IPv4/IPv6 Checklist Table

| Client Source | Destination | Expected per Scenario |
| --- | --- | --- |
| Docker host | IPv4 loopback:18080 | Can connect if host mapped/app running |
| External unauthorized IPv4 | 203.0.113.10:18080 | SG deny |
| External unauthorized IPv6 | [2001:db8::10]:18080 | Path may exist if Docker IPv6 publish/route allows |
| VPN approved IPv4 | 203.0.113.10:18080 | SG may allow |
| Same-bridge peer | ContainerIP:8080 | Can connect, independent of Internet SG |
| External direct route to container subnet | ContainerIP:8080 | Only in matching route/driver/firewall configurations |

### 32.5. Read Commands If Using a Real Lab VM

```bash
# READ-ONLY: do not alter ports; inspect config and listeners only.
docker port lab-api
docker inspect --format '{{json .HostConfig.PortBindings}}' lab-api
docker network inspect lab-backend
ss -lntup
ip -4 route
ip -6 route
```

`ss` on the host is not the sole proof of NAT-published ports; inspect daemon mappings and the dataplane. Do not run `nmap -sS` or `nmap -sU` against unauthorized public IPs just to complete the lab.

### 32.6. Pass Criteria

Learners draw separate conclusions for **IPv4/IPv6, internal/external sources, TCP/UDP, and Docker network mode**, rather than relying on one local test. Clearly cite evidence sources and uncertainties.

## 33. Lab 6 — Pod `containerPort`, Service `port`, `targetPort`, and `NodePort`

### 33.1. Objective

Predict traffic paths without mixing up ports 8080, 80, and 31080. This exercise prioritizes **reading YAML**, optionally using `kubectl get` in an authorized lab namespace.

### 33.2. Pod and Service Manifests

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: networking-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: api
          image: registry.example.invalid/lab/catalog@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: networking-lab
spec:
  type: NodePort
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      nodePort: 31080
      protocol: TCP
```

Review-only file; do not apply verbatim because image digest is a placeholder and `NodePort` could expose publicly if deployed live.

### 33.3. Describe Three Paths

```text
Client Pod -> catalog.networking-lab.svc:80
  -> EndpointSlice -> PodIP:8080 -> app listener

Internal Node/IP client -> NodeIP:31080
  -> Service dataplane -> PodIP:8080

External Internet client -> NodePublicIP:31080
  -> only if route, firewall/SG and backend allow
```

### 33.4. Negative Tests

| Change | Expected |
| --- | --- |
| `containerPort` set to 8080, actual app listens on 9090 | Service target 8080 receives no HTTP |
| Remove `containerPort` name `http` while Service `targetPort` is `http` | Named `targetPort` fails to resolve properly |
| Service selector changed to `app: other` | Likely no backend Endpoints |
| Service changed to `type: ClusterIP` | Removes NodePort entrypoint per Service type |
| App binds `127.0.0.1:8080` inside Pod | Pod-to-Pod Service path usually fails |
| Firewall blocks NodePort from Internet | NodePort not public on Internet, though Service still exists |
| CNI does not support NetworkPolicy | Policy object does not provide expected isolation |
| Ingress points to Service:80 | App can be public via gateway even though Service is ClusterIP |

### 33.5. Read Commands on an Authorized Lab Cluster

```bash
kubectl config current-context
kubectl -n networking-lab get deploy catalog
kubectl -n networking-lab get svc catalog -o wide
kubectl -n networking-lab get pods -l app=catalog -o wide
kubectl -n networking-lab get endpointslice -l kubernetes.io/service-name=catalog
```

Commands read metadata only. Do not read Kubernetes Secrets or create production NodePorts/LoadBalancers for testing. Note that named `targetPort` in Service requires Pods to declare the named port.

### 33.6. Submission Table

| Field | Value | Scope |
| --- | --- | --- |
| `containerPort` | 8080 | Pod metadata/named port |
| `Service port` | 80 | ClusterIP Service frontend |
| `targetPort` | http → 8080 | Endpoint backing Pod |
| `nodePort` | 31080 | Node entrypoint |
| Actual listener | Fill in at runtime | Process in Pod namespace |
| External exposure | Unknown from YAML alone | Depends on route/ACL/SG/Pod health |

**Pass criteria:** accurately trace paths and know to check runtime listeners/EndpointSlices before blaming the firewall.

## 34. Lab 7 — NetworkPolicy, `port-forward`, and Unintended ClusterIP Access

### 34.1. Scenario

Service `admin-api` has only `ClusterIP:443`, app listens on PodIP:8443, and NetworkPolicy allows frontend Pods to call the backend. An operator uses `port-forward` on a laptop with multiple interfaces.

Evaluate three commands (simulated):

```bash
# Case A: lab-only local listener, defaults to localhost.
kubectl -n networking-lab port-forward service/admin-api 18443:443

# Case B: risky, DO NOT run on public/shared hosts.
kubectl -n networking-lab port-forward --address 0.0.0.0 service/admin-api 18443:443

# Case C: lacking permissions, do not attempt bypass.
kubectl -n networking-lab auth can-i create pods/portforward
```

`kubectl auth can-i` is a read-only authorization query for the current identity. A real `port-forward` command opens a local socket, so use it only on authorized lab clusters/hosts.

### 34.2. Analysis

1. Where does Case A open a listener? Local machine loopback.
2. Where does Case B open a listener? All IPv4 host interfaces on the kubectl machine per policy/stack; **potential remote reachability**.
3. Did the ClusterIP Service become public on the Internet by itself? No; Case B creates a separate path.
4. Does NetworkPolicy reliably block Case B? Depends on the API/kubelet port-forward path and CNI behavior; **never assume NetworkPolicy blocks `kubectl` forwarding**.
5. Who has permission to open `port-forward`? Kubernetes RBAC on the relevant subresource, plus kubeconfig/API access.
6. Must host firewall/laptop Wi-Fi/VPN be checked? Yes.
7. Can a compromised developer workstation turn into a proxy to ClusterIP? Yes, if RBAC/forwarding permission and local binding allow.
8. What production fix is needed? Restrict RBAC, enforce loopback host binding, use approved bastions/audits, and close sessions after debugging.

### 34.3. Hypothetical NetworkPolicy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: admin-api-only-frontend
  namespace: networking-lab
spec:
  podSelector:
    matchLabels:
      app: admin-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: frontend
      ports:
        - protocol: TCP
          port: 8443
```

This policy is not a firewall on the operator's laptop. If the CNI implements NetworkPolicy, it governs selected Pod ingress on the cluster dataplane, whereas `port-forward` requires separate RBAC/session controls.

### 34.4. Negative-Test Cases

| Scenario | Expected |
| --- | --- |
| Unauthorized Pod to PodIP:8443 | Deny if NetworkPolicy/CNI enforced properly |
| Authorized frontend Pod to Service:443 | Allow if ingress/egress policies permit |
| Laptop local `127.0.0.1:18443` with approved port-forward | May allow |
| Remote client to laptop public IP:18443 in Case A | Does not traverse loopback mapping |
| Remote client to laptop public IP:18443 in Case B | May allow depending on firewall/routing |
| Identity lacking `pods/portforward` permission | Command must be rejected by RBAC |
| App binds only Pod localhost | Pod Service path may fail, while port-forward implementation may differ |
| Policy changes while connection is active | Implementation-dependent behavior; must test |

### 34.5. Report

Record `kube context/namespace/service/RBAC/port-forward bind IP/host interface/external client source/policy` and expected/observed results. Do not expose admin API contents or tokens in logs.

**Pass criteria:** understand ClusterIP does not prevent privileged `port-forward` and never pass `--address 0.0.0.0` casually.

## 35. Lab 8 — Tabletop Incident: Debug Port Exposed by Configuration Change

### 35.1. Timeline

```text
09:00 Image D1 built with:
      EXPOSE 8080/tcp
      EXPOSE 9090/tcp
      server: API 0.0.0.0:8080
      debug: 0.0.0.0:9090

09:15 Compose intended: ports "127.0.0.1:18080:8080" only
10:00 Deployment mistake: docker run -P on public host
10:05 Runtime mappings: 0.0.0.0:49180 -> 8080/tcp
                         0.0.0.0:49181 -> 9090/tcp
10:10 External monitoring notices debug TCP/9090 backend through 49181
10:15 Security opens incident
```

Timestamps/ports are illustrative examples; **no Internet scanning is requested**.

### 35.2. Investigation Flowchart

```mermaid
flowchart TD
    ALERT["Unexpected public host port"] --> INVENTORY["Map host port to container IP/port/protocol"]
    INVENTORY --> LISTENER["Check actual process bind/listen"]
    LISTENER --> SOURCE["Find Docker -P / Compose ports / orchestrator change"]
    SOURCE --> SCOPE{"Who could reach and access sensitive endpoint?"}
    SCOPE --> CONTAIN["Contain mapping/source ACL per IR approval"]
    CONTAIN --> EVID["Preserve registry/image digest, daemon and proxy logs"]
    EVID --> FIX["Replace -P with explicit minimum mapping"]
    FIX --> TEST["Authorized allow + unauthorized deny tests"]
    TEST --> MONITOR["Monitor Docker/Compose/K8s/LB drift"]
```

### 35.3. What Must Be Verified?

- D1 image digest and actual running container ID/image ID.
- `EXPOSE` metadata and both actual process listeners.
- Docker `-P`/`PortBindings`/`NetworkSettings.Ports`.
- Docker host IP families, public interfaces, Engine version, bridge gateway mode.
- Host firewalls, cloud SGs, direct routing/IPv6 rules.
- Does any reverse proxy/gateway also expose debug?
- Does the debug endpoint have authentication/TLS/privileged operations?
- Access logs, actor identities, time ranges, and potential data exposure.
- Are other sidecars/services on the same host/network also exposing ports?
- Whose permissions changed the deployment command from explicit `-p` to `-P`?

### 35.4. Remediation Sequence

1. Triage scope; preserve relevant logs and artifact digests.
2. If exploitation is possible, contain per IR runbook and security owner.
3. Remove the host-published admin mapping via an approved deployment change—**do not just delete the `EXPOSE` line**.
4. If the endpoint is unnecessary in production, disable the debug listener in app configuration immediately.
5. Ensure the frontend API passes through an approved ingress/proxy with TLS/auth.
6. Keep internal-only metrics/admin behind private networks/bastions.
7. Verify IPv4/IPv6, Docker NAT/direct routes, and cloud SGs.
8. Run a positive test on the frontend path from an allowed client.
9. Run a negative test on the admin endpoint from an unauthorized zone (only against authorized endpoints/VMs).
10. If secrets/tokens were potentially exposed, perform secret rotation/revocation per IR scope.
11. Audit other instances/hosts/Compose stacks/Kubernetes routes running the same image D1.
12. Add CI linting/admission controls blocking `-P` and unapproved all-interface admin bindings.

### 35.5. Do Not Confuse Image Signatures with Runtime Network Posture

Image D1 may be signed with Cosign and pass vulnerability scans, yet deploying with `-P` altered exposure. Closing an incident merely because "D1 is an approved image" is insufficient. **Runtime networking** must be fixed and verified.

### 35.6. Report Submission

```text
Incident ID / UTC timeline:
Affected host(s), Docker Engine and network driver:
Image digest / container IDs:
Image EXPOSE metadata:
Actual sockets and bind addresses:
HostIp:HostPort -> container/protocol mapping:
IPv4/IPv6 and direct-route exposure:
Cloud/host firewall source rules:
Observed authorized/unauthorized access:
Potentially exposed sensitive data:
Containment / rollback / approval:
Fixed deployment command and service config:
Positive & negative test results:
Monitoring/rule changes, owner and due date:
```

**Pass criteria:** accurately distinguish metadata, listeners, published ports, routing, and access-control evidence; remediate at runtime rather than deleting `EXPOSE`, maintain an audit trail, and avoid unauthorized scans.

## 36. Pre-Production Port Verification Checklist

### 36.1. Application and Image

- [ ] Service owner, environment (dev/staging/prod), and business need for each port are known.
- [ ] Image repository and **immutable digest** are identified, not just a mutable tag.
- [ ] Dockerfile `EXPOSE` reviewed for TCP/UDP ports, not confused with publishing.
- [ ] Image config `ExposedPorts` reviewed, noting debug/admin/metrics ports.
- [ ] Confirmed which IP/port/protocol real processes listen on **within the exact namespace**.
- [ ] IPv4 loopback, IPv4 wildcard, IPv6 loopback/wildcard, and dual-stack behavior checked.
- [ ] No unexpected processes/new listening sockets appear at runtime.
- [ ] No debug agents/JVM debug servers/Node inspectors/pprof listening on all interfaces outside policy.
- [ ] ENTRYPOINT/CMD/environment variables controlling bind addresses reviewed.
- [ ] Apps bind only `127.0.0.1` if only namespace-local loopback is needed.
- [ ] Apps receiving traffic from peers/Services bind a reachable address **with policy restrictions**.
- [ ] `EXPOSE` is not relied upon as a firewall or proof a service is running.
- [ ] Authn/authz and TLS match the actual access path, not inferred from port 443.

### 36.2. Docker Engine and Host Port Publishing

- [ ] `docker ps`, `docker port`, and `docker inspect` read for the **currently running container**.
- [ ] `Config.ExposedPorts` compared against `HostConfig.PortBindings` and `NetworkSettings.Ports`.
- [ ] `-P`/`--publish-all` avoided in production unless governed by explicit policy.
- [ ] Every `-p` has justification and specifies exact host IP/port/protocol.
- [ ] DB/metrics/admin/debug ports are not published to all interfaces unnecessarily.
- [ ] Host ports distinguished from container app ports; order verified.
- [ ] Checked that `-p` can publish ports **not listed in EXPOSE**.
- [ ] Verified binding `127.0.0.1` vs. `0.0.0.0` vs. `::1`/`::`.
- [ ] Docker Engine version recorded; pre-28.0.0 localhost binding caveat accounted for.
- [ ] Docker network driver/gateway mode/`allow-direct-routing` checked.
- [ ] Did not assume "no `-p` == no reachable path" under `routed`/`nat-unprotected` or proxies.
- [ ] All containers sharing bridges/user-defined networks and trust boundaries identified.
- [ ] `--network host` avoided for routine web/backend apps unless approved by exception.
- [ ] Under host mode, `-p` is not assumed to restrict ingress—it does not apply like bridge mode.
- [ ] Rootless/desktop/remote daemon variations documented.
- [ ] Host port collisions/ephemeral port assignments checked when using `-P`.
- [ ] Docker backend network rules verified against actual iptables/nftables/other dataplanes.
- [ ] Did not rely solely on UFW host rules to block Docker-published ports.
- [ ] No firewall/daemon configs modified in production merely for lab testing.

### 36.3. Compose

- [ ] `expose` used for metadata/internal ports, never confused with host publishing.
- [ ] `ports` across all services reviewed for host IP/protocol/bind scope.
- [ ] Long syntax or clearly quoted strings used.
- [ ] DB/queue/cache/metrics services not published beyond business need.
- [ ] Frontend/backend/data networks separated by trust boundary.
- [ ] Network membership does not grant a gateway/sidecar access to all resources unnecessarily.
- [ ] `internal: true` understood at the network-driver level, not replacing DB/app auth.
- [ ] `docker compose port` inspected for runtime mappings rather than inferring from Compose files.
- [ ] `docker compose config` containing secrets is not printed to shared CI logs.
- [ ] Policy prevents developers from adding `"0.0.0.0:5432:5432"` to production stacks.
- [ ] Dynamic host ports/replicas tracked properly when scaling services.
- [ ] Runtime mappings re-verified after restarts/recreations.

### 36.4. Kubernetes

- [ ] `containerPort` treated as declarative metadata, not a firewall rule.
- [ ] Actual process listeners and Pod IP/ports verified, not inferred from PodSpec.
- [ ] Named `targetPort` points to the right named `containerPort`, or numeric `targetPort` is used.
- [ ] Service selectors/EndpointSlices/ready endpoints match workloads.
- [ ] `ClusterIP`/`NodePort`/`LoadBalancer` types and actual reachability distinguished.
- [ ] Every NodePort has an owner, source ACL, approval, and lifecycle.
- [ ] Node IPs checked: public/internal IPv4, IPv6, overlay/VPN.
- [ ] LoadBalancer scheme, listeners, SG/firewall/subnet/routes verified.
- [ ] `port`, `targetPort`, and `nodePort` distinguished in Services.
- [ ] Ingress has an active controller/IngressClass routing exact hostnames/paths.
- [ ] Gateway has an active GatewayClass/controller, listeners, and approved attached Routes.
- [ ] No wildcard routes exposing admin/metrics/health diagnostics publicly.
- [ ] TLS termination/mTLS/backend protocols/auth documented per hop.
- [ ] `hostPort` checked for host exposure and scheduling/collisions.
- [ ] `hostNetwork` used only when necessary, with node firewalls and runtime audits.
- [ ] NetworkPolicy enforced by CNI, verified with positive and negative tests from appropriate Pods.
- [ ] NetworkPolicies cover ingress/egress and DNS/metrics dependencies as required.
- [ ] NetworkPolicy not relied upon as the sole control for `hostNetwork` traffic.
- [ ] `pods/portforward` RBAC restricted and port-forward sessions audited.
- [ ] `kubectl port-forward --address 0.0.0.0` never opened on shared/public hosts.
- [ ] Verified whether ClusterIP Services become externally reachable via Ingress/Gateway/port-forward.

### 36.5. Verification and Observation

- [ ] Every test records **source zone, destination IP/port/protocol, address family, and time**.
- [ ] Listeners verified via `ss`/runtime evidence in the proper namespace where authorized.
- [ ] Docker mappings checked via `docker port`/`inspect`, not host `ss` alone.
- [ ] Actual states and policies of Services/EndpointSlices/Ingress/LBs verified.
- [ ] Tests from approved clients PASS.
- [ ] Tests from unauthorized vantage points FAIL per policy.
- [ ] IPv4 and IPv6 tested separately on dual-stack hosts.
- [ ] TCP and UDP tested separately if services use both.
- [ ] Internet exposure never concluded from `curl localhost` alone.
- [ ] No unauthorized network scanning performed.
- [ ] Connection refused/timeout errors classified across listener, route, ACL, and L7.
- [ ] Logs and firewall/SG changes retained with proper access controls/retention.
- [ ] Drift monitoring active for `PortBindings`, Compose `ports`, NodePort, LB, Gateway, and `port-forward`.
- [ ] Incident runbooks exist for unintended public admin/debug exposure.
- [ ] Rollback/canary and dependency maps prepared before removing production host ports.
- [ ] Runtime network posture checked independently of image signing/SBOM/CVE findings.

## 37. Common Misconceptions

| False Statement | Fact to Remember |
| --- | --- |
| "`EXPOSE 8080` opens port 8080 on the host." | `EXPOSE` is metadata only; host mappings usually require `-p`/`-P` or another mechanism. |
| "EXPOSE starts the server automatically." | No; the application must bind/listen. |
| "Without EXPOSE, Docker cannot publish a port." | `-p` can publish ports not declared in EXPOSE. |
| "Deleting EXPOSE prevents access to the service." | Not if the app listener and route/mapping still exist. |
| "EXPOSE is a firewall allowlist." | No; network peers can still call other ports. |
| "`EXPOSE 8080/udp` enables TCP too." | No; TCP and UDP are distinct protocols. |
| "`EXPOSE 8080` defaults to UDP." | Dockerfile default is TCP. |
| "With EXPOSE, Docker `-P` picks host port 8080." | `-P` picks a dynamic host port. |
| "`-P` and `-p` are the same." | `-P` publishes metadata-declared ports; `-p` maps explicit targets. |
| "`-p 18080:8080` makes the app listen on 18080 inside the container." | The app must still listen on container port 8080. |
| "Having `-p` guarantees the app is reachable." | The app may not be listening or may bind only container loopback. |
| "Container `127.0.0.1` is Docker host `127.0.0.1`." | The two network namespaces usually differ. |
| "`0.0.0.0` is a public IP for clients to call." | It is a wildcard bind address, not a destination. |
| "App binding `0.0.0.0` guarantees public Internet exposure." | A route/publish/firewall path is still required. |
| "App binding `127.0.0.1` is always safe even with host network." | In host network mode, loopback is the host's; risk and exposure models differ. |
| "`docker ps` showing `8080/tcp` means host published." | It may only be exposed metadata. |
| "Nothing on host `ss` means Docker did not publish." | NAT rules may forward without a userspace listening process. |
| "`docker port` proves Internet reachability." | It confirms only the mapping; routes/ACLs/tests are needed. |
| "`docker image inspect .Config.ExposedPorts` shows runtime mappings." | Image metadata only. |
| "Non-null `NetworkSettings.Ports` means the app is listening." | Mapping exists, yet the process may be down or bound wrong. |
| "No `-p` means no container can call it." | Peers on the same bridge can call directly. |
| "No `-p` means the Internet can never route to the container." | Direct routing/gateway modes create exceptions. |
| "Docker `nat-unprotected` protects unpublished ports." | It can allow direct routing to unpublished ports. |
| "Docker `routed` mode uses host-port NAT like `nat`." | Routing and host-port semantics differ. |
| "UFW deny means Docker `-p` is denied." | Docker networking rules can bypass UFW expectations. |
| "Binding a private host IP always blocks access via other NICs." | IP forwarding/direct routing can provide other paths. |
| "Older Docker localhost publishing is strictly local." | Versions prior to 28.0.0 have same-L2 reachability caveats. |
| "Checking IPv4 alone is sufficient." | IPv6 routes/binds/AAAA/SGs can expose differently. |
| "An IPv6 host port requires the container to have an IPv6 address." | Userland proxy can forward host IPv6 to container IPv4 in some configs. |
| "TCP 53 and UDP 53 are one port." | Two separate protocol endpoints. |
| "A failed TCP curl proves UDP is closed." | No; UDP needs separate testing. |
| "Port 443 always uses valid TLS." | Port numbers do not prove protocol/cert/auth. |
| "Public host IP with cloud SG deny means unreachable from anywhere." | Internal/host/bridge/VPN paths still exist. |
| "Without public DNS, nobody can reach it." | Direct IP/routing still exists. |
| "Docker host networking still applies `-p` NAT." | `-p`/`-P` are usually ignored in host mode. |
| "Rootless Docker has identical networking to rootful." | Forwarding backends and permissions differ. |
| "Compose `expose` is a firewall." | Metadata/internal declaration only. |
| "Compose `ports` and `expose` are equivalent." | `ports` host-publishes; `expose` does not. |
| "A Compose DB needs `ports: 5432:5432` for the API to call it." | An API on the same network can call DB:5432 without host publishing. |
| "Compose `internal: true` provides authentication." | No; network semantics do not replace auth. |
| "Every container in a Compose project has least-privilege network access." | Network membership must be designed; default networks can be shared broadly. |
| "Kubernetes `containerPort: 8080` opens a host port." | No; Pod metadata/named port only. |
| "Without `containerPort`, a Pod cannot receive traffic." | Process listener + Pod IP route can still receive traffic. |
| "Kubernetes `containerPort` is a CNI-enforced allowlist." | No; NetworkPolicy is required. |
| "ClusterIP means same-namespace access only." | Pods in other namespaces may have routes/policies allowing access. |
| "ClusterIP equals request authentication." | No; a virtual network endpoint is not auth. |
| "NodePort is containerPort." | NodePort is on the Node IP; the backend still uses `targetPort`. |
| "NodePort is unreachable from the Internet by default." | Depends on Node IP/routing/firewalls; can be public. |
| "A LoadBalancer Service is always public Internet." | Internal LBs, private routes, and SG restrictions exist. |
| "LoadBalancer always allocates a nodePort." | Options exist not to allocate one in supporting implementations. |
| "Service `port: 80` is the port the app must bind." | The app binds `targetPort`, which may differ. |
| "Right port number works even if Pod omits the named port." | A named `targetPort` must resolve to a matching named port. |
| "A Service with a ClusterIP means healthy backends exist." | Endpoints/Readiness/selectors can be wrong. |
| "Ingress YAML creates a reverse proxy automatically." | A controller and active class/routes are needed. |
| "Ingress only exposes declared `containerPort`s." | Controllers/Services route to backend configs, independent of Docker EXPOSE. |
| "Gateway HTTPS/443 means the backend uses TLS." | TLS may terminate at the edge. |
| "Not publicly exposing 8080 means the app is not public." | The app can be public via Gateway:443. |
| "`hostPort` and `NodePort` are the same." | Two distinct mechanisms in lifecycle/routing/scheduling. |
| "A `hostNetwork` Pod needs a Service to listen on the host." | Processes bind the host network directly without needing a Service. |
| "NetworkPolicy always isolates `hostNetwork` Pods." | Implementation-dependent; separate host controls are usually needed. |
| "Kubernetes denies Pod-to-Pod ingress by default." | Pods without selecting policies are generally non-isolated. |
| "Creating NetworkPolicy YAML ensures enforcement." | Requires CNI support and dataplane readiness. |
| "NetworkPolicies are ordered so the last deny rule wins." | Standard policies sum allow rules, not an ordered deny list. |
| "`port-forward` works only inside the cluster." | It opens a local listener on the kubectl machine; can expose to networks if bound to all interfaces. |
| "With ClusterIP, `kubectl port-forward --address 0.0.0.0` is safe." | Can open an external path via the operator's machine. |
| "RBAC pod view permission implies `port-forward`." | `port-forward` requires its own subresource permission. |
| "A signed image means runtime port mappings are safe." | Signing and exposure policies are independent. |
| "No external alerts means no exposed ports." | Monitoring has blind spots; verify mappings and run negative tests. |
| "One `curl localhost` proves Internet exposure." | Proves only the path from localhost. |
| "One timeout proves the port is closed globally." | Only the tested source/route may be blocked. |
| "Checking exposure requires scanning every IP on the Internet." | No; run tightly scoped/approved tests using inventory/metadata. |
| "Fixing exposure only requires deleting Dockerfile EXPOSE." | Must remove runtime bindings/routes or disable appropriate listeners. |

## 38. Review Questions and Suggested Answers

1. **What is Dockerfile EXPOSE?** Metadata communicating intended runtime ports.
2. **Does EXPOSE publish a host port?** No.
3. **Does EXPOSE start a process listener?** No.
4. **Can `-p` still be used without EXPOSE?** Yes.
5. **Does `EXPOSE 8080` default to TCP or UDP?** TCP.
6. **What is needed if both TCP and UDP use the same port number?** Declare both protocol ports explicitly.
7. **How do `-P` and `-p` differ?** `-P` uses exposed ports and assigns dynamic host ports; `-p` maps explicitly.
8. **What input does `-P` use?** Dockerfile EXPOSE/`docker run --expose` metadata.
9. **Must host port and container port match?** No.
10. **What does `-p 18080:8080` map?** Host TCP/18080 → container TCP/8080 unless specified otherwise.
11. **What is `-p 127.0.0.1:18080:8080` for?** Binding host IPv4 loopback to restrict the host-published path.
12. **Is `-p` alone enough to make an app reachable?** No; the app must listen on the right IP/port/protocol.
13. **Whose `127.0.0.1` is inside a container?** The container network namespace's.
14. **What does binding `0.0.0.0` mean?** All IPv4 addresses in the namespace.
15. **Can `0.0.0.0` be used as a client destination?** No; use a real IP/hostname.
16. **What is `::1`?** IPv6 loopback.
17. **What is `::` when binding?** IPv6 wildcard; IPv4 mapping depends on OS/socket options.
18. **Which Docker Engine version fixed the localhost L2 caveat noted in the docs?** 28.0.0 and later.
19. **Can a host mapping exist without host `ss` showing a listener?** Yes, a NAT dataplane may not use a userspace listener.
20. **What does `docker ps` showing `8080/tcp` tell you?** Likely metadata only, no host publishing.
21. **Which commands read Docker host mappings?** `docker port` and `docker inspect`.
22. **Where are image ExposedPorts viewed?** `docker image inspect .Config.ExposedPorts`.
23. **Do Docker bridge peers need host `-p` to call each other?** Usually not.
24. **Can a container without `-p` face external direct routing?** Yes, in specific network configurations.
25. **What is the risk of `nat-unprotected`?** Direct routes to unpublished container ports.
26. **Does Docker host networking retain `-p` mappings?** `-p`/`-P` are usually ignored.
27. **Is rootless Docker 100% identical to rootful?** No, forwarding/network backends differ.
28. **Does UFW blocking a host port automatically block Docker DNAT?** Not guaranteed.
29. **Is binding a private host IP an absolute access control?** No, IP forwarding/routing can differ.
30. **Do TCP/53 and UDP/53 differ?** Yes.
31. **How do DNS A and AAAA records differ?** A is IPv4, AAAA is IPv6.
32. **Does `curl localhost` prove Internet reachability?** No.
33. **Does Compose `expose` create a host mapping?** No.
34. **What is Compose `ports` for?** Publishing host-to-container mappings.
35. **Does a DB in Compose need `ports` for the API to call it?** No, if on the same network and listening.
36. **Is Compose `internal: true` application authentication?** No.
37. **What can wrong network membership cause?** Unauthorized peers can call DBs/internal APIs.
38. **Does Kubernetes `containerPort` open a listener?** No.
39. **Without declaring `containerPort`, can PodIP:port still be called?** Yes, if the app listens and policies allow.
40. **Do two containers in the same Pod share localhost?** Yes, in a normal Pod network namespace.
41. **What is a `ClusterIP` Service?** A cluster-internal virtual service endpoint.
42. **Is ClusterIP RBAC/auth?** No.
43. **What path does `NodePort` create?** Node IP:nodePort to the Service/backends.
44. **What is the common default NodePort range?** 30000–32767, configurable otherwise.
45. **Is a LoadBalancer Service always public Internet?** No; internal LBs exist.
46. **How do `port` and `targetPort` differ?** Service frontend vs. Pod backend port.
47. **Is `nodePort` the app listener port?** No.
48. **What does a named `targetPort` require?** Backing Pods declaring a matching named `containerPort`.
49. **Does a Service without ready Endpoints serve traffic cleanly?** Usually not; check selectors/readiness.
50. **What does an Ingress object need to route traffic?** An Ingress controller/IngressClass and actual proxy/LB.
51. **What does Gateway API require?** GatewayClass/controller/listeners/routes.
52. **Can an app not expose TCP/8080 directly yet be public on HTTPS/443?** Yes, via Gateway/Ingress.
53. **How does `hostPort` differ from `NodePort`?** Pod/node-bound mapping vs. Service dataplane port.
54. **What can `hostNetwork: true` expose?** Process listeners directly on Node network interfaces.
55. **Does NetworkPolicy deny all ingress by default?** No; without a policy selecting a Pod, ingress is typically non-isolated.
56. **Is NetworkPolicy effective if the CNI does not implement it?** Not as expected.
57. **Where does `kubectl port-forward` open its listener?** On the machine running `kubectl`.
58. **What is the default `kubectl port-forward --address`?** localhost.
59. **Why is `--address 0.0.0.0` dangerous?** It can open paths from remote clients to internal Services.
60. **What tests are needed to prove least-exposure?** Positive/negative connectivity from exact source zones, IPv4/IPv6, TCP/UDP, and verification of actual runtime mappings.

## 39. Official Documentation and Reference Guides

The links below are sources for checking **your exact live Docker/Kubernetes/CNI/cloud provider versions**. Network behavior can change by network driver, daemon options, kube-proxy/eBPF dataplane, OS, Docker Desktop/rootless, and CNI. Before running live commands, verify tool versions/`--help` and read your environment's security policies.

### 39.1. Docker Engine and Dockerfile

- [Dockerfile reference — EXPOSE](https://docs.docker.com/reference/dockerfile/#expose) — metadata semantics, TCP/UDP, and `-P`.
- [Docker build check — EXPOSE Invalid Format](https://docs.docker.com/reference/build-checks/expose-invalid-format/) — `EXPOSE` does not accept host-port mappings.
- [Docker — Running containers: Exposed Ports](https://docs.docker.com/engine/containers/run/) — `-p`, `-P`, and host/container ports.
- [Docker — Port Publishing and Mapping](https://docs.docker.com/engine/network/port-publishing/) — host bindings, IPv4/IPv6, direct routing, gateway modes, and localhost security caveats.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/) — isolation and peer reachability.
- [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/) — host networking and ignoring `-p`.
- [Docker — Packet Filtering and Firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/) — Docker iptables/nftables semantics and `DOCKER-USER`.
- [Docker — Docker container run CLI](https://docs.docker.com/reference/cli/docker/container/run/) — `--publish`, `--expose`, network options.
- [Docker — Inspect object metadata](https://docs.docker.com/reference/cli/docker/inspect/) — `docker inspect` and runtime fields.
- [Docker — Network drivers overview](https://docs.docker.com/engine/network/drivers/) — bridge/host/none/overlay modes.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/) — rootless constraints and network behavior.

### 39.2. Docker Compose

- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — default networks, service discovery, host vs. container ports, `docker compose port`.
- [Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/) — `expose`, `ports`, long syntax, `network_mode`.
- [Compose file reference — Networks](https://docs.docker.com/reference/compose-file/networks/) — network membership and `internal`.
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspect parsed Compose model; watch out for secret values.
- [Docker Compose CLI — port](https://docs.docker.com/reference/cli/docker/compose/port/) — determine actual published ports.

### 39.3. Kubernetes

- [Kubernetes — Connecting Applications with Services](https://kubernetes.io/docs/tutorials/services/connect-applications-service/) — Pod IPs, ports, networking.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, ExternalName, targetPort.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — L7 routing via controllers.
- [Gateway API — API Overview](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway, and Routes.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress isolation and CNI caveats.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — shared network namespace within a Pod.
- [kubectl port-forward reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/) — `--address` and port-forward behavior.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS discovery, not an access control by itself.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — privilege controls do not replace networking.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — restricting `hostNetwork`/`hostPort` in security policies per version.

### 39.4. Overall Container Security

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — threat modeling and runtime security.
- [Sigstore — Cosign verify](https://docs.sigstore.dev/cosign/verifying/verify/) — image digest/signature verification, independent of runtime host publishing.
- [CISA — SBOM resources](https://www.cisa.gov/sbom) — inventory of software components, not a port inventory.

## 40. Summary: Verify Ports at Three Layers, Then Test the Exact Access Path

### 40.1. End-of-Lesson Mind Map

```mermaid
flowchart TD
    CODE["Application process"] --> LISTEN["Actual TCP/UDP socket\naddress + port + protocol"]
    IMAGE["Dockerfile EXPOSE metadata"] --> DISC["Runtime discoverability and -P"]
    LISTEN --> NET["Container/Pod namespace and network driver"]
    DISC --> PUBLISH["Optional Docker -p/-P or Compose ports"]
    NET --> PUBLISH
    NET --> SVC["K8s Service targetPort / EndpointSlices"]
    PUBLISH --> HOST["Host IP:published port"]
    SVC --> NODE["ClusterIP / NodePort / LB / Ingress / Gateway"]
    HOST --> ROUTE["Routing/IPv4/IPv6/firewall/SG"]
    NODE --> ROUTE
    ROUTE --> CLIENT["Authorized and unauthorized clients"]
    CLIENT --> EVID["Positive/negative connectivity tests"]
    EVID --> POLICY["Least exposure + auth/TLS + monitoring"]
```

The diagram combines technologies for learning clarity; **a real deployment does not pass through both Docker `-p` and Kubernetes Service simultaneously**. Each branch represents an architectural choice, not a mandatory chain.

### 40.2. Five Questions Before Assessing "Is the Port Open?"

1. **Where is the app actually listening?** Check the `IP:port/protocol` socket in the exact container/Pod namespace and process.
2. **What does the image merely declare?** `EXPOSE` opens neither a listener nor a host port; `containerPort` in Kubernetes creates no Service either.
3. **What is the runtime publishing/routing?** Docker `-p/-P`, Compose `ports`, Kubernetes Service/NodePort/LB/Ingress/Gateway, `hostNetwork`/`port-forward`.
4. **Who actually has a reachable path?** Same bridge/Pod, same node, another namespace, VPN, Internet IPv4/IPv6; factor in firewalls/CNI/SGs/ACLs, TCP/UDP, and proxies.
5. **How is it proven?** Runtime inspect + listener state + positive tests from approved clients + negative tests from unauthorized sources + logs/config hashes.

### 40.3. Minimum Principles

**One — Never treat `EXPOSE` as a security boundary.** It carries image intent for documentation/`-P`, with no authority over app listeners or public ports.

**Two — Host publishing must be intentional and explicit.** Avoid `-P` and all-interface mappings for DB/metrics/admin/debug. Bind only host loopback/private interfaces where appropriate, and verify Docker Engine version, IPv6/direct routing, and firewall rules.

**Three — Internal does not mean trusted.** Services on the same Docker bridge/Compose network or Kubernetes ClusterIP can be reached by compromised peers. Use segmentation, CNI-enforced NetworkPolicy, and application authentication.

**Four — A public entrypoint does not necessarily use the same port as the app.** An HTTPS Gateway:443 can route to Service:80 → Pod:8080; the app is public even without host-published TCP/8080. Conversely, NodePort/hostNetwork/port-forward can create unintended public paths.

**Five — Verify risk via real connection paths, not one YAML line.** Record source, destination, address family, protocol, process, runtime mapping, route/ACL, and positive/negative results. When remediating, remove **the exact mapping/route/listener** while maintaining rollout/rollback/audit controls.

### 40.4. Conclusion

**Container port security begins by clearly separating three layers: what the process listens on, what the image declares, and what the runtime/network actually publishes.** In DEVSECOPS_CONTAINER_SECURITY, a trustworthy decision connects **Dockerfile/EXPOSE → process socket → Docker/Compose/Kubernetes mapping → IPv4/IPv6 routing and firewalls → client source → evidence-based verification**, without neglecting image trust, SBOM/CVE, secrets, Pod security, monitoring, and incident response.

**Rule of thumb:** *Do not ask only "What is EXPOSEd?". Ask "Who, from where, using which protocol, can reach which process over which path — and what evidence confirms it?".*
