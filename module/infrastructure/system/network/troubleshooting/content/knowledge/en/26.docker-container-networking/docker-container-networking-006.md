# Comparing Connectivity from a Container, a Same-Network Container, and the Host

An application running inside Docker can reach an external API, yet fails to reach a database in the container next door. Or the reverse: container A calls container B by service name, while a user running **`curl localhost:8080`** on the host gets “connection refused.” One person suggests opening the firewall or changing DNS; another wants to restart Docker. Before intervening, you must determine **which network namespace the command ran in, what the target name/address resolves to, which interface or NAT the packets traverse, and which IP:port the application is actually listening on**.

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module. It trains an evidence-based diagnostic workflow from symptoms to DNS, IP, routing, TCP, TLS, and HTTP/gRPC, focusing on **comparing results of the same probe across three vantage points: the source container, a container on the same Docker network, and the Docker host**. Learners use Docker CLI, network namespace data, routes, DNS, sockets, and packets/logs to locate the failing boundary instead of modifying Docker networks, firewalls, or applications by guesswork.

**Scope:** examples prioritize **Docker Engine on Linux with a user-defined bridge network** and Docker Compose; differences on **Docker Desktop (Windows/macOS)**, rootless Docker, host networking, overlay/Swarm, and IPv6 are called out separately. The names **app**, **api**, **db**, network **lab-net**, ports, MACs, container IDs, and IPs in **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **2001:db8::/32** are illustrative only. **Never use these documentation ranges for real Docker network deployments.** Never touch or capture traffic on workloads outside your authorized scope.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain why a container's **localhost** differs from the host's **localhost** and another container's.
2. Compare **container → Internet**, **container A → container B on the same network**, **host → container**, **container → host**, and **external client → host published port**.
3. Distinguish **container port** from **published host port**, **bound IP** from **client target IP**, and internal Docker DNS from external DNS.
4. Read **docker ps**, **docker inspect**, **docker network inspect**, **docker port**, **docker exec**, routes/sockets, and logs at the right layer.
5. Identify impacts of **bridge, NAT, firewall, network namespace, Docker Desktop VM, service DNS, `127.0.0.1` bind, IPv4/IPv6, proxy, and TLS**.
6. Build a control matrix of probes to isolate faults without running **`docker network prune`**, restarting containers, or disabling firewalls.
7. Write a complete evidence report and verify fixes from the exact origin that experienced the error.

## 2. Mental Model: Every Container Has Its Own Network View

In typical **bridge** mode on Linux, a container has its own network namespace with its own interfaces, IPs, routing table, sockets, and **`127.0.0.1`**. The host running Docker has a separate network namespace; a Docker network links endpoints via virtual Ethernet/bridges and can use NAT or forwarding depending on configuration.

~~~mermaid
flowchart LR
    OUT["External client"] -->|TCP host:8080| HOST["Docker host / port publishing"]
    HOST -->|forward/NAT| APP["Container app:80"]
    APP -->|DNS api:8080| API["Container api:8080"]
    APP -->|public DNS & route| NET["Upstream / Internet"]
    HOST -->|host routes / access| NET
    API -->|app response| APP
~~~

This is a logical diagram; exact packet paths vary by Docker Engine, Desktop VM, rootless, userland proxy, firewall, and network plugins.

**Identification rules:**

- **`127.0.0.1` inside container `app`** points to container `app`, **not** the host and **not** container `api`.
- **`127.0.0.1` inside container `api`** points to container `api`.
- **`127.0.0.1` on the host** points to the host; it can reach a container **via a published port** if Docker configures the matching binding/forwarding.
- Two containers on the same **user-defined Docker network** normally connect via **service name/alias and container port**, without needing a host-published port.
- A container calling a **service running on the host** needs an appropriate host address/gateway and the host service must bind an address reachable from the container; never assume **`localhost`** works.

## 3. Five Access Directions to Measure Separately

| Command origin | Test target | Address/port to test | Primary conditions |
| --- | --- | --- | --- |
| **A: container app** | Public API | Public FQDN/IP and service port | Container DNS, route, SNAT/egress, proxy, TLS |
| **B: container app** | Container `api` on same user-defined network | **api:8080** (container port) | Both endpoints share network, service DNS, listener bind |
| **C: Docker host** | Container `api` | **127.0.0.1:18080** if published as in example | Host published port, host binding, NAT/proxy |
| **D: Container app** | Real service on host | Host gateway/IP and **host service port** | Recognized host address, host bind, firewall |
| **E: External client** | Service inside container | **Host IP:published port** | Firewall/network reachability, host binding, DNAT/forwarding |

**Do not compare B and C using the same port 18080.** In this example B needs **container port 8080**, whereas C needs **host published port 18080**. A probe failing because two port numbers were mixed up does not prove the app or bridge is broken.

### A Consistent Illustrative Configuration

~~~yaml
services:
  app:
    image: example/app:demo
    networks: [lab-net]
  api:
    image: example/api:demo
    networks: [lab-net]
    ports:
      - "127.0.0.1:18080:8080"

networks:
  lab-net:
    driver: bridge
~~~

**This is an illustrative config, not a file you are asked to create or run.** `example/app:demo` and `example/api:demo` are not guaranteed existing images. Assuming `api` **listens on `0.0.0.0:8080` inside container `api`**:

- From `app`: **http://api:8080/health**.
- From Docker host: **http://127.0.0.1:18080/health**.
- From another host: with binding **127.0.0.1:18080**, **do not expect** direct access via `host_LAN_IP:18080`.

In Compose, the real network name may carry a project prefix rather than literally **`lab-net`**. Verify via **`docker compose ps`** and **`docker network ls/inspect`** rather than assuming the network name from the example.

## 4. Three Different Port Types Easily Confused

| Port type | Where is it? | Example | When used? |
| --- | --- | --- | --- |
| **Container listening port** | Socket inside container `api` | TCP 8080 | A calls B on same network: `api:8080` |
| **Published host port** | Port on host forwarded by Docker into container | TCP 18080 → 8080 | Host/remote enters container via `hostIP:18080` |
| **Client source port** | Client-side socket originating request | TCP 53120 | Session identifier, usually not the service port |

Docker flag **`-p 18080:8080`** means the left side is the **host port** and the right side is the **container port**. Setting **`-p 127.0.0.1:18080:8080`** further restricts the host bind address per Docker mode/version. Syntax can specify TCP/UDP, e.g. **`18080:8080/tcp`**.

**EXPOSE** in an image or Compose **`expose`** describes/declares ports for internal/documentation use; **it does not automatically publish ports to the host**. Even without `EXPOSE`, an app can still listen and accept connections from other containers when policy allows. For host/remote access via a host port, **`ports`**/**`-p`** or an architectural proxy/forwarder is normally required.

## 5. The Application Must Listen on the Right Address Inside the Container

Suppose the API process runs inside container **`api`** on TCP/8080:

~~~text
Case 1: LISTEN 127.0.0.1:8080 inside api
  - curl http://127.0.0.1:8080 from api itself: may succeed
  - app -> http://api:8080: usually unreachable
  - host published port -> api container IP:8080: usually unreachable

Case 2: LISTEN 0.0.0.0:8080 inside api
  - curl localhost:8080 from api itself: may succeed
  - app -> api:8080: may succeed if on shared network
  - host published port -> api:8080: may succeed
~~~

**`0.0.0.0` binds all IPv4 interfaces in the current namespace**, not a destination IP for clients to dial. **`127.0.0.1`** is only that namespace's loopback. With IPv6, a listener on **`::`** has dual-stack/`IPv6Only` behavior depending on runtime and socket settings; test IPv4/IPv6 separately rather than assuming `::` covers everything.

Common log symptoms when an app binds wrongly include **connection refused** when packets hit an IP:port with no listener, or startup errors from trying to bind an address that does not exist inside the container. **Publishing a port does not fix an app listening only on `127.0.0.1`.**

## 6. User-Defined Bridge, Default Bridge, and Service-Name DNS

| Property | Default bridge (`bridge`) | User-defined bridge |
| --- | --- | --- |
| Reachability via container IP when allowed | Usually yes | Yes |
| Automatic container-name resolution via Docker DNS | **Not by default like user-defined networks** | Usually yes by name/alias/network |
| Grouping containers onto an isolated network | Less isolated | Easy to restrict membership and segment networks |
| Docker embedded DNS | Do not assume `127.0.0.11` works identically | Typically uses `127.0.0.11` as resolver inside namespace |
| Port publishing for host/remote ingress | Per container publish config | Per container publish config |

In **Docker Compose**, services on the default project network normally resolve each other by **service name**, e.g. **`api`**, without knowing container IPs. Container IPs can change on recreate; therefore use network-scoped names/aliases rather than hardcoding old IPs.

**Key point:** if both containers share a user-defined network and service DNS works, call **`api:8080`**; do not call **`localhost:8080`**, do not call **`host:18080`** unnecessarily, and do not use a public IP just to hairpin back to the same host.

## 7. Same Docker Network Means Same Endpoint Network, Not Just Same Host

“Two containers on the same host” **does not guarantee** they belong to the same Docker network. They may sit on separate user-defined bridges isolated by policy. Conversely, one container can attach to multiple networks; **DNS aliases and routes apply only within the scope of the network each endpoint joins**.

Check membership:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Networks}}\t{{.Ports}}'
docker network ls
docker network inspect lab-net
~~~

Network name **`lab-net`** is illustrative. **`docker network inspect`** output can list endpoints, drivers, subnets, options, and environment-sensitive configs; **never copy full JSON into public tickets**. To view networks of an **authorized container** concisely:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' app
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

These inspect commands do not alter networks. The **`Networks`** map must share at least one suitable network to expect service-name DNS/container-to-container traffic in that scope. If calling a service name duplicated across multiple networks, inspect aliases/scope to avoid resolving to an unintended endpoint.

## 8. Docker Desktop and Linux Engine Do Not Have the Same Host View

On **native Linux Docker Engine**, user-defined bridges and veths usually appear in the Linux host network namespace; the host may have routes to the container subnet, though **reaching container IPs directly is not portable** across all deployments.

On **Docker Desktop for Windows/macOS**, Linux containers usually run inside a **VM or virtualization backend**; paths from the desktop OS to container bridges pass through a forwarding mechanism. Therefore:

- Do not expect a Windows/macOS host to always ping or curl **private container IPs** directly.
- **Published ports** are normally the intended access point from the host.
- **`host.docker.internal`** usually supports `container → host` on Docker Desktop, yet still verify resolution and actual binding.
- Commands like **`ip route`**, **`tcpdump -i docker0`**, or **`iptables`** on a Windows/macOS host do not directly reflect the Linux VM's network namespace.
- Firewalls, VPNs, proxies, and forwarding vary by version/platform; record **Docker Desktop/Engine version, OS, Linux/Windows container mode, and rootless status**.

**Do not conclude the Docker bridge is broken because a Desktop host lacks a `docker0` interface.** That may simply be the product's normal architecture.

## 9. Host Networking and Exception Principles

With **`--network host`** on a compatible Linux Docker Engine, the container usually **shares the host network namespace**, changing localhost semantics and port isolation from bridge mode:

- There is no separate bridge container IPv4 to target as above.
- **Port publishing `-p`/`-P` has no bridge-style effect**; do not compare `hostPort`/`containerPort` the same way.
- Two processes binding the same host IP:port will genuinely collide.
- User-defined bridge DNS/network isolation rules do not apply verbatim.

**Host networking on Docker Desktop** depends on version, opt-in configuration, and limitations; never assume it mirrors native Linux across every OS/container mode. Whenever a container is not on bridge, identify the network mode first before interpreting IP, DNS, and listeners.

## 10. Preparing Controlled Control-Comparison Probes

Before using `docker exec`, document:

1. **Symptom:** URL/endpoint, DNS error, timeout, refused, TLS or HTTP; timestamp and blast radius.
2. **Command origin:** host, container `app`, container `api`, or external client; which network namespace.
3. **Transport:** TCP, UDP/QUIC, HTTP/1.1, HTTP/2/gRPC, or TLS.
4. **Actual target:** FQDN/IP, **container port** or **host published port** depending on vantage.
5. **Network membership:** do both share a user-defined network, aliases, gateway, subnet?
6. **Process IP binding:** `127.0.0.1`, `0.0.0.0`, IPv6 `::`, or specific IP.
7. **Deployment context:** Compose, Engine/Desktop, Linux/Windows host, rootless, proxy, VPN, NAT, IPv6.
8. **Control evidence:** one succeeding request from another source and one failing request to the same service/time window.

**Safety conditions:** use read-only commands and small probes to authorized services. **`docker exec`** runs inside the container; never assume `bash`, `curl`, `ping`, `dig`, `ip`, `ss`, or root exist. If an image is minimal, use logs/health endpoints or a debug container from an **organization-trusted and approved image**; never install packages, edit DNS, or launch privileged containers on production just to run tools.

## 11. Confirming Containers, Networks, and Published Ports on the Host

On the **Docker host or a machine whose Docker CLI connects to the right daemon**, start with:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}\t{{.Networks}}'
docker compose ps
docker port api
docker inspect --format '{{.HostConfig.NetworkMode}}' app
docker inspect --format '{{.HostConfig.NetworkMode}}' api
~~~

**`docker compose ps`** is meaningful when inside the right Compose project and authorized to view it. If Docker CLI points to a **remote context**, the “host” running the engine **is not** the machine where you type commands:

~~~bash
docker context show
docker info --format '{{.OSType}}'
docker version
~~~

These commands only verify context—do not switch Docker contexts or change endpoints. Record **Docker context, daemon OS, and network mode** before attributing a port to your local machine.

### How to Read `docker port`

Example output:

~~~text
8080/tcp -> 127.0.0.1:18080
~~~

This reports container port **8080/tcp** is published to **host address `127.0.0.1`, host port `18080`** per the recorded binding. It **does not prove** the inner app is listening, the firewall allows it, HTTP returns 200, or a Desktop host's public LAN has access.

If **`docker port api`** prints nothing, the container can still serve **other containers on the same network** over 8080. Never call that “the container didn't open the port” when testing internal path B.

## 12. Reading Network Membership and Container Addresses Accurately

Read-only commands:

~~~bash
docker network ls
docker network inspect lab-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

For a user-defined bridge, gather:

| Property | Why it matters |
| --- | --- |
| **Network ID/Name** | Confirms both containers actually share a network, not just similar names |
| **Driver** | Bridge, host, overlay, macvlan, or other plugins have different semantics |
| **Container endpoint IP/subnet** | Used to cross-check routes and TCP/ICMP traffic |
| **Network aliases/service names** | Shows which names container A can resolve to reach B |
| **Gateway** | Next hop for egress/host depending on topology |
| **Internal** | Network may be designed to block egress/external traffic |
| **IPv6 enabled / IPAM** | IPv4/IPv6 behavior and routing |
| **Driver options/policy** | May enforce isolation, inter-container comm settings, or custom routing |

**Network inspect is a point-in-time snapshot.** When a container recreates, endpoint IP, aliases, network ID, publish bindings, or labels can change. During an incident, record container ID/name and timestamp to separate old and new containers.

If a container attaches to multiple Docker networks, **never guess from intuition which network owns the default route/gateway and DNS answer**. Record actual route output inside the container and the network scope of the queried name.

## 13. From Container A to the Internet: Check DNS Before TCP

Suppose container **`app`** needs **`https://api.example.test:443/health`**. If the image has suitable commands:

~~~bash
docker exec app sh -c 'cat /etc/resolv.conf'
docker exec app sh -c 'getent hosts api.example.test'
docker exec app sh -c 'ip route'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 15 https://api.example.test/health'
~~~

Lacking **`getent`**, **`ip`**, or **`curl`** inside the image is a **missing measurement tool**, not proof of broken networking. With a shell lacking DNS tools, app logs may reveal the resolved IP, or use an approved debug image in the same network context.

When measuring:

1. **DNS:** which A/AAAA does the FQDN resolve to, which DNS server does the container use, are search domains or proxy env vars set?
2. **Route:** does a default gateway exist, and does the container interface have an appropriate address and state?
3. **TCP:** does connecting to the real IP:port succeed, time out, or get refused?
4. **TLS:** do SNI/certificate/trust match or throw an alert/mismatch?
5. **HTTP:** do status and headers come from the expected upstream?

If DNS already succeeded yet TCP connect times out, **do not alter `resolv.conf`** to fix an unisolated TCP error. If TCP connect succeeds and TLS fails, check URL hostname, SNI, certificate chain/trust, and proxy rather than blaming the bridge just because the overall request failed.

### Container DNS Resolver 127.0.0.11

On a Docker Engine **user-defined network**, containers typically have **`nameserver 127.0.0.11`** for embedded DNS, resolving container/service names on the network and forwarding external queries per daemon/host config. **`127.0.0.11` is a DNS server inside the container network namespace**, not a public DNS IP. Seeing `127.0.0.11` in `resolv.conf` is not “DNS misconfigured to loopback.”

Do not assume Docker Desktop, rootless, host network mode, Windows containers, or custom network plugins operate identically. For DNS errors, check network mode/driver and how Docker actually forwards DNS.

## 14. From Container A to B on the Same Network: Test Service Name and Container Port

In the Compose example, both **`app`** and **`api`** join the same user-defined bridge; API listens on port **8080**:

~~~bash
docker exec app sh -c 'getent hosts api'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 10 http://api:8080/health'
docker exec api sh -c 'curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:8080/health'
~~~

Three distinct questions:

- **Does `app` resolve `api`?** If not, inspect network membership, aliases, DNS scope, and container DNS.
- **Can `api` call its own `localhost:8080`?** If not, prioritize process/listener/config/app health inside `api`.
- **Is `api` local OK while `app→api:8080` fails?** Check bind **`127.0.0.1` vs `0.0.0.0`**, the destination IP returned by DNS, bridge isolation, endpoint IP, firewall, and two-way traffic.

**Do not test `app→localhost:8080` to check `api`.** That tests processes inside **`app`**, not `api`. **Do not use host published port 18080** for `app→api` unless intentionally hairpinning through host/NAT; the direct internal path on container port 8080 is cleaner.

### Comparing DNS Name vs. IP to Separate Fault Groups

If you have verified the active container IP from `inspect` and are authorized to probe:

~~~text
app -> http://api:8080/health
app -> http://<container-api-ip>:8080/health
~~~

**These are two conceptual tests**, not literal commands to type with angle brackets. If **IP** succeeds while **name** fails, prioritize DNS/aliases/scope. If both fail while `api` localhost works, prioritize **bind/interface/policy** or the container-to-container path. For HTTPS, dialing an IP directly changes SNI/certificate validation, so never blame DNS from an IP-literal TLS error; keep the hostname using a tool supporting IP overrides when needed.

## 15. From Host to Container: Prioritize Host Published Port

If **`docker port api`** shows **`8080/tcp → 127.0.0.1:18080`**, test from **the machine actually running Docker Engine or the Desktop host**:

~~~bash
curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:18080/health
~~~

From the host, **`localhost:18080`** hits the host-published port binding; **`localhost:8080`** works only if a process on the host actually listens on 8080 or another forwarder exists. Those two ports are not interchangeable.

If the host cannot reach 18080:

1. Check container is running, **`docker port api`**, and exact Docker context.
2. Check `api` has a **`0.0.0.0:8080`** listener inside the container and local health passes.
3. Check host port binding: right IP/port/protocol?
4. Check host firewall, Docker-managed NAT/proxy, Docker Desktop VM forwarding.
5. Correlate SYN/RST and logs if needed; do not rush to **`docker restart`**.

**A host on Linux Engine may reach the container IP directly in some topologies**, yet that differs from the published port, is non-portable on Desktop, and bypasses the user-facing path. When the question is “does the host published port work?”, test **`host_address:published_port`**, never substituting the private container IP and claiming the inbound route works.

## 16. From Another Machine to Docker Host: Host Bind Address Decides

Two configurations:

~~~text
Case A: -p 127.0.0.1:18080:8080
  Docker host curl 127.0.0.1:18080: may succeed
  Remote client curl 192.0.2.10:18080: should NOT be expected to work

Case B: -p 18080:8080
  Docker host curl 127.0.0.1:18080: may succeed
  Remote client curl 192.0.2.10:18080: may succeed if policy allows
~~~

**Case B may bind all host interfaces (`0.0.0.0`/`::` depending on settings) by default**, expanding exposure. Docker versions and daemon gateway modes have exceptions; **inspect `docker port`/inspect output and test from remote sources** rather than relying solely on syntax.

**Warning:** on older Docker Engine versions, ports published to `127.0.0.1` could still be reached by L2-adjacent machines under certain conditions; never treat localhost binding alone as your sole security policy. Check Docker version, host firewall/network policy, and real platform behavior.

Never switch publishing from **`127.0.0.1:18080`** to **`0.0.0.0:18080`** just to test; that widens exposure and can publish an API onto the LAN/Internet. If design requires a public endpoint, obtain approval and use least-privilege rules.

## 17. From Container to a Service Running on the Host

This is the exact opposite direction of **host→container**. A backend on the host may listen on **`127.0.0.1:9000`**, allowing host commands to reach it, whereas a bridge container calling **`127.0.0.1:9000`** hits **only that container**, not the host.

### On Docker Desktop

Many setups provide **`host.docker.internal`** inside containers to reach the host. Conceptual example:

~~~bash
docker exec app sh -c 'getent hosts host.docker.internal'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 10 http://host.docker.internal:9000/health'
~~~

**Resolving the name does not prove the host service can accept the connection.** The host process must bind an IP/interface reachable by the host gateway/forwarding path, and firewalls must allow container/VM sources. If the host service binds only **`127.0.0.1:9000`**, container access depends on specific Desktop forwarding mechanics; **never assume every platform proxies host loopback automatically**.

### On Linux Engine

`host.docker.internal` **is not always added by default**. On compatible Docker Engine setups, you can map it via **`host-gateway`** at container creation time, for illustration:

~~~text
--add-host=host.docker.internal:host-gateway
~~~

This is a **container-creation option**, not a command to run on existing workloads. Compose has `extra_hosts` where supported by design. When using it, verify the actual resolved IP, network gateway, and rootless/remote-daemon topology. **`host-gateway` does not guarantee access to a service listening solely on `127.0.0.1` on a Linux host**; the host service normally needs to bind an address routable from the container with properly scoped firewall rules.

Never assume **`172.17.0.1`** is always “the host IP”: subnets/gateways vary, multiple networks use different gateways, and Desktop/VM, rootless, and custom IPAM have distinct topologies.

## 18. Compare Probes by Direction, Not Just Port

| Probe | Expected result assuming API listens `0.0.0.0:8080`, published `127.0.0.1:18080` | What it proves |
| --- | --- | --- |
| **api→127.0.0.1:8080** | Usually succeeds | App local listener is healthy inside `api` |
| **app→api:8080** | Usually succeeds if shared network | Service DNS and container-to-container path |
| **app→127.0.0.1:8080** | Usually fails if app doesn't listen there | Says nothing about `api` |
| **host→127.0.0.1:18080** | Usually succeeds | Host port publication/forwarding works |
| **host→127.0.0.1:8080** | Not guaranteed | Tests if host has another listener/forwarder |
| **remote→hostLAN:18080** | Not expected with loopback bind | Host bind scope from remote source |
| **app→host.docker.internal:9000** | Depends on host service and platform | `container→host` path, not `app→api` |
| **host→containerIP:8080** | Native Linux may work; non-portable on Desktop | Route to private container IP, differs from host published path |

**Results above are expectations under one set of assumptions, not current-state evidence.** When any path fails, record actual name resolution, source/destination IP:port, connection error, latency, and logs from that exact test.

## 19. Interpreting “Connection Refused” and “Timeout” by Origin

| Symptom | Candidate issues to inspect | Next evidence |
| --- | --- | --- |
| **Name not resolved** in `app→api` | Different network, wrong alias, embedded DNS | `docker network inspect`, `resolv.conf`, DNS answer |
| **Connection refused** to `api:8080` | Wrong port, `api` binds loopback only, process not running, active reject | `api` listener, SYN/RST, app logs |
| **Timeout** `app→api` | Policy/isolation/route/packet drop, return path | IP route, two-sided capture, firewall |
| **Host `localhost:18080` refused** | Port unpublished, wrong mapping, proxy/forwarder down, backend not listening | `docker port`, app listener, host capture |
| **Remote `hostIP:18080` timeout; host localhost OK** | Loopback-only bind, host firewall, network ACL, route | `docker port` bind, remote SYN, host firewall |
| **Container→Internet DNS OK, TCP timeout** | Egress firewall/NAT/route/VPN/proxy, destination down | Route, NAT counters, SYN/ACK, path evidence |
| **TCP connect OK, TLS error** | SNI/SAN/CA/trust, intercepted TLS, app TLS config | TLS output, real cert, proxy logs |
| **HTTP 502/503 after TCP OK** | Reverse proxy upstream/backend failure | Upstream logs, request ID, container health |

**Refused does not guarantee the target app sent RST**; a firewall/proxy can reject too. **Timeout does not mean DNS** once resolution succeeded. **A healthy container** also does not guarantee connectivity between two containers or over the host-published path.

## 20. Controlled Comparison and Matrix Logging

Measurement template:

~~~text
Timestamp UTC: 2026-12-08T10:00:00Z (illustrative)
Docker context / Engine/Desktop/OS:
Container app ID, api ID, network mode / common network:
Expected API listen: 0.0.0.0:8080 inside container api
Published mapping: 127.0.0.1:18080 -> api:8080/tcp
Per-source tests:
  A api -> 127.0.0.1:8080      DNS N/A | TCP ? | HTTP ?
  B app -> api:8080            DNS ?   | TCP ? | HTTP ?
  C host -> 127.0.0.1:18080    DNS N/A | TCP ? | HTTP ?
  D remote -> hostIP:18080     DNS N/A | TCP ? | HTTP ?
  E app -> host gateway:9000   DNS ?   | TCP ? | HTTP ?
  F app -> externalFQDN:443    DNS ?   | TCP ? | TLS ? | HTTP ?
For failures: actual IP, port, route, error, timeout, counters
~~~

When comparing, keep **API path, method, source network, time, and app state** consistent where possible. If one probe uses HTTPS while another uses HTTP, or one traverses a proxy while another goes direct, the difference does not prove a Docker network fault.

## 21. Reading Routes, Sockets, and IPs Inside the Exact Container

Run only if the image contains the tools:

~~~bash
docker exec app sh -c 'ip -br address; ip route; ip -6 route'
docker exec api sh -c 'ip -br address; ip route; ss -lnt'
docker exec api sh -c 'curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:8080/health'
~~~

If **`ss`** is absent, **`/proc/net/tcp`** can help, though data is hex-encoded and requires understanding the exact network namespace/socket; prefer app logs, Docker inspect, or authorized debug tools. Never install **`net-tools`** into production images just to run `netstat`.

When reading **`ip route`**:

- Bridge containers usually have a local connected route for the subnet and a default route via an appropriate gateway.
- Containers on the same bridge subnet normally send directly over virtual interfaces/bridge without passing through host published ports.
- If the route to container B's internal IP points out an unexpected interface/source, check multi-network attachments and routing.
- A network configured as **`internal`** may restrict default egress; that may be sound security design, not an error.
- If the container uses **`network_mode: host/none/container:...`** or a plugin, normal bridge assumptions fail.

**The socket listener in container `api`** is separate evidence from **port publication on the host**. Combine both rather than substituting one for the other. A container lacking **`ss`** does not mean the process isn't listening; which namespace **`ss`** runs in is what matters.

## 22. Host Sockets Do Not Always Show Published Ports

On Linux Engine, you can check:

~~~bash
ss -lntp
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

**Trap:** Docker published ports can operate via **NAT/firewall forwarding** without any user-space process `LISTEN`ing on that host port in **`ss -lntp`**. Some setups run **`docker-proxy`/userland proxy** and show a visible listener; others do not.

Therefore:

1. **`docker port`/inspect** shows which mappings Docker declared.
2. **`ss`** shows host sockets observable by that tool; it does not represent all DNAT rules.
3. **TCP/HTTP probes from the host** verify the publication path to the app.
4. **Remote probes** verify host binding/firewall/routing from the failing source.
5. Captures and firewall counters distinguish which packets enter the host, forward to the container, and return replies.

**Do not conclude “Docker failed to open the port” just because host `ss` omits 18080**, if Docker-managed DNAT serves the traffic. Conversely, a host process `LISTEN`ing on 18080 does not guarantee it belongs to Docker API: verify owner and NAT mapping.

## 23. Bridge/NAT/Firewall: Where Packet Paths Change

~~~text
Remote client: 198.51.100.25:53120 -> 192.0.2.10:18080
                    |
             Docker host/NAT
                    |
                    v
Container api: <container-ip>:8080
                    |
             API response path
                    |
                    v
Remote client receives TCP/HTTP response
~~~

With a typical Linux Engine bridge NAT published port, packets at **host ingress** carry destination `hostIP:hostPort`, whereas packets on the **container side** carry destination `containerIP:containerPort`. Source IP may also change via SNAT/hairpin/proxy; **never match two-sided PCAPs solely on an unchanged 5-tuple**.

Layers to distinguish:

| Layer | Possible issue | How to measure |
| --- | --- | --- |
| Host ingress | SYN never reached host | Capture host NIC, upstream route/LB/firewall |
| Docker published mapping | Wrong host port/IP, forwarding broken | `docker port`, inspect, NAT rules/counters |
| Bridge/veth | Frame never reaches container endpoint | Capture near host bridge/veth or inside namespace |
| Container listener | App binds loopback only / wrong port | `ss` inside container, app logs |
| Return path | SYN-ACK/response fails to reach client | Two-way capture, conntrack, NAT state |
| L7 reverse proxy | Frontend TCP OK, upstream fails | Proxy logs, request ID, backend listener |

**Docker can modify firewall chains and NAT rules.** On Linux, exact tools/chains depend on the iptables vs. nftables backend, Docker version, rootless mode, network driver, and Linux distro. In deployments using the **iptables backend**, **`DOCKER-USER`** is typically where admin policy filters forwarded traffic, yet **do not assume this chain applies to every Docker mode or host `INPUT`**. On an nftables backend, hook/chain layouts differ.

For **bounded read-only checks** on a Linux host when authorized:

~~~bash
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
~~~

These commands can print extensive rules and sensitive system details; pick the tool matching the active backend and **never dump the whole ruleset into tickets**. Use only when genuinely needed. **Never run `iptables -F`, `nft flush ruleset`, or disable firewalls** to “test connectivity.”

## 24. Checking Container Internal DNS vs. Internet DNS Are Two Separate Problems

| Probe | Who answers? | If it fails, investigate |
| --- | --- | --- |
| **`app → resolve api`** | Docker network-scoped DNS or configured DNS | Shared network, aliases, DNS socket, service exists |
| **`app → resolve api.example.test`** | Upstream/forwarded DNS per daemon/container config | Resolver, cache, VPN DNS, proxy/DoH, upstream reachability |
| **`host → resolve api`** | Host OS DNS | Usually lacks Docker service DNS; not an automatic bug |
| **`host → resolve api.example.test`** | Host DNS resolver | Does not replace container resolver results |
| **`app → resolve host.docker.internal`** | Platform feature/config | Docker Desktop vs. Linux Engine, `extra_hosts` |

A confusing example:

~~~text
Inside container app: getent hosts api -> 172.x.y.z
On Linux host:        getent hosts api -> not found
app -> api:8080 -> HTTP 200
~~~

This **can be completely normal**: Docker embedded DNS inside a user-defined network serves service names to containers without exporting those names to the host OS DNS.

Conversely:

~~~text
Inside container app: api.example.test resolves OK
app -> api.example.test:443 times out
~~~

That is a **post-resolution failure** (route/tunnel/policy/service), not solved by changing DNS servers. Identify which A/AAAA IP is attempted and trace the TCP path.

## 25. Proxy Env Vars and TLS Send Probes Down Different Paths

A container may inherit **`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`** or app-specific proxy configs. When calling **`api:8080`**, an HTTP client may route the request through a proxy if `NO_PROXY` omits internal names, whereas **`curl` from the host** uses no such proxy.

Details to record:

- Actual URL, **`http`/`https`** scheme, hostname, and port.
- Whether the client uses an HTTP proxy, CONNECT, SOCKS, or an egress gateway.
- Whether **`NO_PROXY`** covers the container name, domain, and port; `NO_PROXY` parsing varies by client library.
- Whether DNS resolves at the client or the proxy; an HTTP proxy can resolve the remote origin itself.
- TLS hostname/SNI, actual certificate, and CA trust inside the container image vs. on the host.

**Never print the entire container environment into public logs**: variables can hold credentials. When checking proxy config, extract only authorized variable names/values and redact secrets.

Example:

~~~text
Host curl http://127.0.0.1:18080/health -> 200
app curl http://api:8080/health -> proxy returns 502
app has HTTPS_PROXY/HTTP_PROXY and NO_PROXY omits api
~~~

The candidate mechanism here is **the HTTP client routing via an external proxy**, not the Docker bridge dropping packets. Verify whether requests actually reach the proxy and app before altering configurations.

## 26. IPv4/IPv6 and Dual-Stack: Never Test Only One Family

A container may have IPv4 on a user-defined bridge with no IPv6, or the network may have IPv6 enabled via IPAM. A public FQDN with both A and AAAA causes runtimes to try IPv6/IPv4 per OS/library/Happy Eyeballs and policy.

If the image/`curl` supports it and it is authorized:

~~~bash
docker exec app sh -c 'curl -4 -v --connect-timeout 5 --max-time 10 https://api.example.test/health'
docker exec app sh -c 'curl -6 -v --connect-timeout 5 --max-time 10 https://api.example.test/health'
~~~

Outcomes:

- **`-4` succeeds, `-6` finds no route**: check IPv6 network/route/daemon support rather than blaming TLS.
- **IPv6 TCP succeeds, TLS hostname mismatches**: different TLS endpoint/cert/SNI, not an IPv6 ND bug itself.
- **Only DNS AAAA returns while container lacks IPv6 egress**: resolver/client fallback policy can cause timeouts; check actual IP/client behavior.
- **`api` listens only IPv4 `0.0.0.0:8080`**, while container B tries an IPv6 alias: separate DNS answer, IPv6 listener, and routing.

**Never delete AAAA records, disable IPv6, or blindly enable bridge IPv6** to mask symptoms. Decide per dual-stack design, DNS policy, firewall, and security.

## 27. MTU, Tunnels, VPN: Small Requests Work, Large Payloads Hang

A service may answer small health GETs over a container bridge/overlay while large request/response bodies hang due to **Path MTU Discovery** or tunnel overhead (VPN, VXLAN, WireGuard...). Symptoms:

~~~text
app -> api:8080/health (small response): HTTP 200
app -> api:8080/download (large response): timeout
TCP handshake completes, retransmissions of the same byte range
Interface/tunnel MTU or ICMP PTB filtered along path
~~~

Do not conclude “Docker DNS breaks randomly” when DNS resolved, TCP established, and only large payloads stall. Compare **IP path/MTU**, TCP MSS, IP DF/ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big, and packet captures at tunnel ingress/egress.

**Docker bridge MTU and underlay/tunnel MTU can differ.** If network, veth, daemon MTU, or MSS clamping needs adjustment, involve the owner, check all workloads on the network, get change approval, and prepare rollback. Arbitrarily lowering MTU can fix one path while hurting performance or other traffic.

## 28. Healthcheck, Container Status, and Real Serviceability

**`docker ps`** showing **`Up`** means the process/container is running. **`Healthy`** is the outcome of a configured healthcheck—which may test only localhost or skip DNS/port forwarding from user sources.

Read status selectively:

~~~bash
docker ps --filter name=api
docker inspect --format '{{.State.Status}}' api
docker inspect --format '{{.State.Health.Status}}' api
docker logs --tail 100 api
~~~

**`State.Health.Status`** may not exist if no healthcheck is defined; tools may return empty values or formatting errors. Logs can contain tokens and personal data; gather only relevant slices and restrict sharing.

A healthcheck running **`curl localhost:8080`** inside `api` can PASS even when the process **binds only `127.0.0.1`**, leaving **`app→api:8080` broken**. Therefore verify from the **consumer's perspective** using service DNS/container IP when that matches the real SLO.

With Docker Compose **`depends_on`**, container start order does not guarantee the peer service is ready for traffic; depending on Compose config it can wait on health conditions, yet `Running`/`Healthy` still does not replace end-to-end TCP/HTTP probes.

## 29. Scenario A — Container `app` Calls `localhost` Instead of Container `api`

**Context:** `app` and `api` share Compose network **`lab-net`**; `api` listens on `0.0.0.0:8080` and `api` localhost health succeeds. Yet `app` configures:

~~~text
API_URL=http://127.0.0.1:8080
app log: connect ECONNREFUSED 127.0.0.1:8080
~~~

**Direct mechanism:** `app` connects to **`app`'s own loopback**, not `api`'s. Docker DNS, bridge, and firewall are not the culprits. Test **`app→http://api:8080/health`** from the exact namespace and inspect logs.

**Design-aligned fix:** use service name/network alias and container port, e.g. **`http://api:8080`**; update config via change procedure without creating a host-published port just for two internal services to talk.

## 30. Scenario B — Same Host, Yet Two Containers on Two Bridges

**Context:** Docker host runs `app` and `api`, yet:

~~~text
app NetworkSettings.Networks: frontend-net
api NetworkSettings.Networks: backend-net
No shared Docker network
app getent hosts api: not found
api curl localhost:8080: HTTP 200
~~~

**Assessment:** there is no basis to expect **`api`** DNS inside `app` because they share no Docker network membership. Running on the same daemon does not create automatic cross-network service DNS. The architecture may **intentionally separate frontend/backend**: `app` may need to go through a reverse proxy or an approved network, rather than attaching both containers everywhere.

**Fix if approved:** update Compose network attachments or place the designed proxy; never run **`docker network connect`** casually since it opens lateral reachability.

## 31. Scenario C — Legacy Default Bridge Does Not Resolve Names Like Compose

**Context:** two containers share the default **`bridge`**; they can ping/curl container IPs when allowed, yet **`getent hosts api`** fails.

**Explanation:** the default bridge lacks the same automatic container-alias name resolution as user-defined bridges in standard Docker setups. Legacy link/hosts-file behavior has exceptions, yet **never treat Docker Compose user-defined network behavior as the baseline expectation for the default bridge**.

**Next steps:** run `docker network inspect bridge`, inspect endpoints, `/etc/resolv.conf`, and alias config; if design requires service discovery, use a user-defined network per policy rather than hardcoding dynamic container IPs.

## 32. Scenario D — App Binds Only `127.0.0.1`, Host Publish Still Fails

**Context:** API inside container `api` listens on **`127.0.0.1:8080`**:

~~~text
api -> localhost:8080/health: HTTP 200
app -> api:8080/health: Connection refused
host -> 127.0.0.1:18080/health: Connection refused or timeout
docker port api: 8080/tcp -> 127.0.0.1:18080
~~~

**Direct mechanism:** host port publishing and internal DNS may both be fine, yet API is not listening on the container bridge IP. An internal **`localhost`** healthcheck alone is insufficient validation.

**Conditional fix:** configure the app to listen on **`0.0.0.0:8080`** inside `api`'s namespace or a specific interface per design, keeping host publish restricted to loopback if public access is unwanted. Never change host binding to `0.0.0.0` trying to “fix” the listener inside the container.

## 33. Scenario E — Host Reaches It, Remote Cannot Due to Loopback Publish

**Context:** API listens normally, and `docker port api` shows **`127.0.0.1:18080`**:

~~~text
api localhost:8080             HTTP 200
app api:8080                   HTTP 200
Docker host localhost:18080    HTTP 200
Remote 192.0.2.10:18080        timeout/refused
~~~

**Accurate conclusion:** the host port is published with a **loopback bind**, so remote clients should not expect access via the host LAN IP in a typical setup. This may be intentional security design, not an incident.

If a public endpoint is truly needed, design an approved **reverse proxy / load balancer / published binding / firewall**. Never change to `-p 18080:8080` in production without an exposure review.

## 34. Scenario F — Docker Desktop Host Cannot Reach Container IP

**Context:** Windows/macOS laptop using Docker Desktop; inside `app`, **`api:8080`** works, and host **`localhost:18080`** works, yet host ping/curl to **private container IP** fails.

**Assessment:** no evidence the Docker bridge is broken. Linux container networking sits inside a VM/separate backend, and the Desktop host connects via published ports/forwarding. **The host not routing directly to container IPs can be normal behavior.**

Never add static routes to `172.x` on the host just to make an unintended test pass; it can collide with VPNs/subnets. Use the published host endpoint to test `host→container`.

## 35. Scenario G — Container Cannot Use `localhost` to Call a Host Service

**Context:** a Linux host runs an admin app listening on **`127.0.0.1:9000`**, and commands on the host reach `localhost:9000`; from the container:

~~~text
app -> http://127.0.0.1:9000: refused
app -> host.docker.internal:9000: name not resolved or refused
~~~

**Analysis:** `127.0.0.1` inside `app` points to `app`, not the host. On Linux Engine, `host.docker.internal` may not be configured; even if resolved via `host-gateway`, if the host service listens only on **`127.0.0.1`**, Docker bridge traffic may still be unable to reach it.

**Verification:** DNS answer, `ip route`, host bind **`127.0.0.1` vs. host gateway IP**, firewall, and logs. If container access is genuinely required, bind the host service to a controlled interface or use an approved proxy/socket endpoint. Never open an admin port on `0.0.0.0` just to get past the error.

## 36. Scenario H — `app→api` Routed Out Through HTTP Proxy

**Context:** container `app` has `HTTP_PROXY` pointing to a corporate proxy, `NO_PROXY` omits **`api`**, and `app` calling **`http://api:8080`** receives HTTP 502; local API and direct `app→api` succeed when tested with another HTTP client.

**Hypothesis:** the HTTP client forwards the request through the proxy, which cannot resolve internal Docker names or reach the bridge. Do not say “Docker DNS failed” just because the app got a 502.

**Evidence needed:** proxy access logs, effective app proxy config, request ID, actual remote socket destination. If confirmed, update `NO_PROXY`/app egress policy per standards and re-verify. Never log proxy tokens or full environments containing secrets.

## 37. Scenario I — Host Published Port Is Right, Yet Ingress Firewall Blocks

**Context:** API listens on `0.0.0.0:8080`, `docker port api` shows **`0.0.0.0:18080`**, and host `localhost:18080` succeeds. Remote clients time out.

**Possibilities:** host firewall/forwarding policy, cloud security group, upstream ACL/LB, return routing, VPN, Docker NAT, or missed capture. **`0.0.0.0` binding never guarantees Internet reachability.**

**Isolation:** capture **SYN at remote client**, **SYN at host ingress**, **forwarded packet to `api`**, and **return SYN-ACK** using pre/post-NAT IPs/ports; compare rule counters at the exact time/flow. Never declare a host firewall DROP if SYN never reached the host.

## 38. Scenario J — API Is Healthy, Yet Consumers Still Time Out

**Context:** `api` has an internal healthcheck calling **`localhost:8080/health`**, `docker ps` reports **`healthy`**, yet `app` calling `api:8080` times out due to an inter-endpoint ACL or wrong network route/scope.

**Assessment:** healthcheck measures **container-local app readiness**, not the consumer path. Add **`app→api:8080`** probes from the real source, and check network membership, DNS answer, container listener, and packet path.

**Do not fix** by deleting the healthcheck or restarting `api` to toggle “healthy.” Fix endpoint reachability/ACL per design, keeping both the local healthcheck and integration path probes.

## 39. Scenario K — Container Resolves Internet Names, Yet Fails TCP/443

**Context:** from the host, HTTPS to `api.example.test` works. Inside `app`:

~~~text
getent hosts api.example.test: returns IP
curl https://api.example.test/health: connect timeout
app->api:8080 internal: HTTP 200
~~~

**Evidence:** Docker DNS and internal container paths work at least for those tests. The failure lies on **container egress** or target TCP/443; candidates include default route, masquerade/SNAT, egress firewall, **`internal`** Docker network, proxy/VPN, asymmetric return path, or destination filter.

**What to check:** route from `app`, network inspect `internal`/driver/gateway, host uplink/NAT, actual IP:port, SYN/ACK pre/post egress NAT, proxy logs, and app errors. Do not swap nameservers to fix a TCP timeout once resolution already succeeded.

## 40. Scenario L — Internal DNS Works, Large Transfers Over Tunnel Stall

**Context:** `app→api:8080` returns `GET /health` 200 immediately, yet large file downloads over an overlay/tunnel stall. Wireshark shows TCP retransmissions over the same byte range; the link/tunnel MTU is smaller than the sender expects.

**Strong hypothesis:** Path MTU/ICMP PTB filtered, encapsulation overhead, or part of the real path dropping large packets. Some Docker overlay networks add headers reducing effective MTU, though never infer from HTTP file size alone.

**Control check:** same endpoint with small vs. large bodies, TCP MSS, DF/PTB counters, captures at container namespace, VTEP/tunnel/host uplink, and firewall. If a PMTU black hole is proven, plan an approved network/tunnel MTU or ICMP policy adjustment rather than changing MTU on every bridge blindly.

## 41. Scenario M — Only External IPv6 API Fails

**Context:** inside `app`, `curl -4` to `api.example.test` succeeds, while `curl -6` reports “Network is unreachable.” DNS AAAA exists, yet the Docker network has only IPv4 routes.

**Direct mechanism:** missing IPv6 path in the container context being tested, not a server certificate or port 443 bug. Check daemon/network IPv6 support, default IPv6 route, platform/egress policy, and client fallback; compare on the host to pinpoint differences.

**Do not fix** by stripping AAAA from system-wide DNS if dual-stack is needed; nor should you enable IPv6 across all networks before understanding firewalls, ND, and address management.

## 42. Scenario N — Public TCP Succeeds, Yet Reverse Proxy Returns 502

**Context:** remote client connects to **`host:443`**, proxy container returns HTTP 502; backend `api` sits in another container, on a different network or listening only on `127.0.0.1:8080`.

**Assessment:** host published port `:443` and TLS frontend **may already be working**, while **`proxy→api`** fails. Do not edit public `:443` firewall rules if frontend TCP/TLS works.

**Measure:** proxy listener, upstream name/port, network membership, DNS answer inside proxy, app bind inside `api`, proxy/backend logs by request ID, TCP connect, and response status per leg. If the proxy uses an HTTP client honoring proxy env vars, check `NO_PROXY`.

## 43. Scenario O — Rootless Docker Alters Host Route/NAT Expectations

**Context:** deployment runs **rootless** Docker. An operator looks for Docker bridge/veth/iptables inside the host root network namespace as on rootful Engine, yet actual publish/egress traffic traverses user-mode networking or forwarding components.

**Cautious conclusion:** the chosen tool/namespace may not observe the real datapath of rootless Docker; never treat absent rootful chains as “Docker isn't NATing.” Record `docker info`/context, rootless mode, and runtime networking backend, then compare host published bindings with real TCP probes.

Never switch to rootful or grant container privileges just to test without approval; the security impact outweighs the bug under investigation.

## 44. Scenario P — Two Containers on Two Docker Hosts

**Context:** two Docker hosts both have a user-defined bridge named **`lab-net`**. `app` on host H1 tries to resolve **`api`** attached to the identically named network on host H2 and fails.

**Explanation:** **identical bridge network names on two Docker daemons do not make them one broadcast domain or a shared service DNS.** Local bridges normally scope to a single host. Cross-host networking requires an explicit architecture such as routable IPs + published ports, reverse proxy/service discovery, Docker Swarm overlay, or a managed plugin/fabric.

If the service actually uses **overlay/Swarm**, verify service DNS/VIP/task routing, overlay VNI/VTEP, node membership, and designed firewall ports. **Never open all overlay control/data ports** just to “make ping work,” as security zones and encryption requirements apply.

## 45. Misconceptions to Avoid

| Hasty claim | Correct understanding and check |
| --- | --- |
| “`localhost` in `app` is the host's localhost.” | `127.0.0.1` belongs to the executing network namespace |
| “Two containers on the same Docker host can resolve each other by name.” | Check whether they share a user-defined network/alias |
| “Compose port `18080:8080` means `app` calls `api:18080`.” | Internally call **`api:8080`**; host calls **`hostIP:18080`** |
| “`EXPOSE 8080` publishes the host port.” | `EXPOSE` is metadata; use `ports`/`-p` or proxy per design |
| “`docker ps` `Up` means the endpoint is reachable everywhere.” | `Up` confirms only that the container process is running |
| “`Healthy` proves `consumer→service` works.” | Healthcheck may run only against `localhost` inside the service |
| “No `docker-proxy` in `ss` means no publish.” | Port may forward via DNAT without a host listener |
| “Docker Desktop host must be able to ping container IP.” | Private bridge lives inside VM/backend; non-portable |
| “Docker bridge is always `172.17.0.1`.” | Gateway/IPAM depend on network, driver, rootless/Desktop |
| “Docker DNS `127.0.0.11` is misconfigured DNS.” | Embedded DNS in user-defined network containers can be valid |
| “Docker host must resolve service name `api`.” | Service-name DNS is scoped to the Docker network |
| “Without a published port, two containers cannot communicate.” | Same-network containers use the container port directly |
| “`-p 18080:8080` ensures the app listens inside the container.” | Docker mapping differs from process socket bind |
| “Publishing `0.0.0.0` is fine just to test.” | Can widen exposure; requires approval/security rules |
| “A passing TCP/443 connect proves TLS/HTTP works.” | Verify SNI/cert/Host/status and backend |
| “DNS resolution OK means TCP path is definitely good.” | Egress NAT, route, firewall, and backend can still fail |
| “Host `curl` OK means external clients are OK.” | Bindings, ACLs, NAT, routes, and sources differ |
| “Only IPv6 fails, so disable IPv6.” | Check family, routes, firewalls, and fallback per design |
| “Container has `HTTP_PROXY`, yet all calls go direct.” | Proxy env vars and `NO_PROXY` can alter request routing |
| “Every Docker firewall uses the same `DOCKER-USER` chain.” | Backends/drivers/rootless/Desktop differ |
| “Two bridges with the same name on two hosts are the same network.” | Local bridges belong to individual daemons; cross-host design needed |
| “Just run `docker network prune`/restart to fix it.” | Can delete networks, break workloads, and destroy evidence |

## 46. Three-Vantage Diagnostic Decision Workflow

~~~mermaid
flowchart TD
    A["Container / host / client cannot reach service"] --> B["Record source namespace, destination FQDN/IP:port, TCP/UDP"]
    B --> C["Read Docker context, network mode, membership, publish"]
    C --> D["Test from service itself: localhost:containerPort"]
    D --> E{"Service local OK?"}
    E -->|No| F["App process, bind IP, port, startup logs"]
    E -->|Yes| G["Test consumer container -> serviceName:containerPort"]
    G --> H{"Internal consumer OK?"}
    H -->|No| I["DNS alias, shared network, route, bind, firewall"]
    H -->|Yes| J["Test host -> hostBind:publishedPort"]
    J --> K{"Host publication OK?"}
    K -->|No| L["docker port, Docker forwarding/NAT, host policy"]
    K -->|Yes| M["Test remote -> hostIP:publishedPort if policy allows"]
    M --> N{"Remote OK?"}
    N -->|No| O["Host bind, source ACL/firewall, LB/NAT, and return path"]
    N -->|Yes| P["Compare TLS/HTTP/gRPC, body size, latency, logs"]
    F --> Q["Correlate evidence/timeline and root cause"]
    I --> Q
    L --> Q
    O --> Q
    P --> Q
    Q --> R["Approved mitigation, rollback, acceptance"]
~~~

**Note:** the flow above models an API container having both consumer containers and host publishing. If the system **does not publish** or forbids remote access, skip those host/remote branches; **never treat lack of remote reachability as a bug** when policy intentionally blocks it.

### 14-Step Checklist

1. **State error and scope:** real request, origin/target, timestamp, DNS/TCP/TLS/HTTP/error code, frequency.
2. **Identify daemon:** Docker context, Engine/Desktop/rootless, host OS, Compose project, container IDs.
3. **Check design:** which consumers are allowed, which port/protocol, public or private?
4. **Read Docker topology:** network mode, common network, aliases, subnet/gateway/IPAM, publish binding.
5. **Check service socket:** live process, `127`/`0.0.0.0`/IPv6 bind, container port/health, startup errors.
6. **Test service locally:** `api→localhost:8080`, record status and logs.
7. **Test consumer container:** `app→api:8080`, record DNS answer, actual IP, TCP error, HTTP status.
8. **Test host publication:** `host→127.0.0.1:18080` or exact host bind IP, without substituting private IPs arbitrarily.
9. **Test remote client if policy allows:** `hostLAN:publishedPort` from the failing source; check host binding/ACL.
10. **Test egress separately:** `app→external FQDN/IP`; DNS, route, proxy, SNAT/egress firewall, TLS.
11. **Separate transport/family:** TCP vs. UDP/QUIC, IPv4 vs. IPv6, HTTP vs. HTTPS/SNI.
12. **Read packet evidence when needed:** pre/post-NAT source/destination, SYN/SYN-ACK/RST, TCP SEQ/ACK, capture drops, routes, and timestamps.
13. **Correlate logs:** frontend proxy, service backend, firewall, Docker network driver, and change history.
14. **Conclusion/remediation:** direct mechanism, root cause if evidenced, approval, rollback, and validation from the failing origin.

## 47. Report Template Comparing Container, Same-Network, and Host Connectivity

~~~text
Incident ID / owner / UTC timestamp:
User action, URL, method, status/error/timeout, request ID:
Expected topology and security policy:
Docker context, Engine/Desktop version, host OS, rootless:
Compose project and app/api container IDs, network mode:
Container app IPs, routes, DNS/resolv.conf, proxy config:
Container api IPs, actual listener IP:port, process state:
Common Docker network Name/ID/Driver, aliases, IPAM:
Host published binding hostIP:hostPort -> containerPort:
External FQDN A/AAAA, DNS answer, and client address family:
Test A api->localhost:containerPort, result:
Test B app->serviceName:containerPort, result:
Test C host->hostBind:hostPort, result:
Test D remote->hostIP:hostPort if permitted, result:
Test E app->host gateway:hostServicePort if relevant:
Test F app->externalFQDN:443, result:
Firewall/NAT/bridge/veth/overlay/host route evidence:
PCAP locations, pre/post-NAT IP/port, SYN/ACK/RST:
TCP retrans/PMTU/ICMP, IPv4/IPv6, and proxy observations:
Capture drops, timestamps/clock uncertainty, and sample quality:
Frontend proxy, backend, and service health/startup logs:
Control case: same endpoint from a working source:
Hypotheses, disconfirming tests, and confidence:
Direct mechanism proven vs. root cause still unresolved:
Approved change/owner/rollback and verification:
User-visible outcome, error rate, and follow-up:
~~~

### Example Conclusion with Insufficient Evidence

> “Container `app` cannot call **`http://api:8080/health`**, while container `api` calling `localhost:8080` returns HTTP 200. We lack outputs confirming both containers share a user-defined network, whether `api` resolves to the right IP, or whether API binds the bridge interface. Insufficient basis to blame Docker firewall; gather membership, DNS answer, socket bind, and source-matched captures before changing config.”

### Example Conclusion Confirming Wrong Bind Address

> “In the same measurement window, `app` and `api` belong to user-defined network X; `app` resolves `api` to `api`'s exact IP on X. API listens on **`127.0.0.1:8080`** inside `api`'s namespace and local health succeeds, with no listener on `container_IP:8080`. TCP SYN from `app` to `container_IP:8080` receives RST in captures at `api`. Direct mechanism is **the app binds only loopback**; update bind to the designed interface after approval, then re-verify `app→api:8080` and host published port.”

### Example Conclusion When Publication Is Localhost-Only

> “`docker port api` reports **`8080/tcp → 127.0.0.1:18080`**, host `curl 127.0.0.1:18080` succeeds, while remote clients calling `hostLAN:18080` fail. This is the expected consequence of loopback-only published binding and may reflect intended security design; do not treat as a firewall/network incident. Any public access requirement must be reviewed for reverse proxy/firewall/port exposure with approval.”

## 48. Safety When Gathering Evidence and Proposing Fixes

Certain actions can **impact production directly**:

| Action | Risk | Replace with which observation step? |
| --- | --- | --- |
| **`docker network prune`** | Deletes networks with no attached containers, breaking future workflows | `docker network ls/inspect`, verify ownership |
| **`docker network rm/connect/disconnect`** | Alters connectivity, opens/closes lateral paths | Read membership, scoped change request |
| **`docker restart` / `compose down`** | Drops sessions, wipes incident state | `docker ps/inspect/logs`, health/readiness timeline |
| **`-p 0.0.0.0:port:port`** to test | Can expose internal services to LAN/Internet | Keep loopback bind, test from host or via approved proxy |
| **`--privileged` / `--network host`** to debug | Escalates privileges and breaks isolation semantics | Least-privilege debug method, scoped logs/captures |
| **`iptables -F` / `nft flush ruleset`** | Can strip protections and disrupt workloads | Read rules/counters, packet traces |
| **Changing MTU/daemon DNS globally** | Affects all containers and tunnels | Per-flow tests/telemetry, verify scope |
| **Posting raw `docker inspect`/env dumps** | Leaks tokens, passwords, internal IP inventory | Extract only needed network fields, redact |
| **Installing packages in production containers** | Mutates image/runtime, loses reproducibility | Use logs or approved debug container |

**Acceptance** must cover every required path:

- **`app→api:8080`** succeeds by service name if that is the main consumer path.
- **`Host→publishedPort`** succeeds if publishing is required.
- **`Remote→host bind IP:port`** succeeds only for authorized sources/networks; unauthorized sources remain blocked.
- If the service needs **`container→Internet`** or **`container→host`**, verify the exact FQDN/IP, proxy, TLS/HTTP, and source IP separately.
- TCP handshake, TLS certificate/trust, HTTP/gRPC status, response body, and latency match expectations.
- Container recreate/redeploy preserves DNS aliases, publish bindings, and routes; no hardcoded old container IPs.
- Error rate and application logs for the affected group improve; rollback is ready on regression.

## 49. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Whose `localhost`?

Container `app` calls **`http://127.0.0.1:8080`** while the API runs in another container `api`. Which namespace does that address belong to?

**Hint:** `127.0.0.1` of **container `app`**, not `api` or the Docker host. Use **`api:8080`** if both containers share a user-defined network and API listens on the right IP/port.

### Exercise 2 — Pick the Right Port from Compose

`api` configures **`ports: ["127.0.0.1:18080:8080"]`**. Which port should container `app` on the same network call? Which port should the host call?

**Hint:** `app→`**`api:8080`**; `host→`**`127.0.0.1:18080`**. Never swap the two numbers.

### Exercise 3 — Does Not Publishing Mean No Internal Connectivity?

`api` has no **`ports`** in Compose yet listens on `0.0.0.0:8080`. Can `app` on the same network call `api:8080`?

**Hint:** Yes. Published ports serve host/remote access, not communication between two containers on the same network.

### Exercise 4 — Does `EXPOSE` Open a Host Port?

`api`'s Dockerfile has **`EXPOSE 8080`**, yet `docker port api` is empty. Should the host be able to reach `localhost:8080`?

**Hint:** No. `EXPOSE` is metadata, not automatic port publishing. A mapping or reverse proxy is needed per architecture.

### Exercise 5 — Same Host, Different Network

`app` is on `frontend-net`, `api` is on `backend-net`, same Docker daemon. `app` fails to resolve **`api`**. Does that prove public DNS is broken?

**Hint:** No. Service DNS is scoped per Docker network; check shared membership, aliases, and isolation design. Never connect networks arbitrarily.

### Exercise 6 — Default Bridge

Two containers use the default **`bridge`**; connecting by container IP succeeds yet resolving container names fails. Is this abnormal?

**Hint:** It can be normal on the default bridge (no automatic container-name DNS like user-defined networks). Legacy links are an exception. Check network mode before editing.

### Exercise 7 — App Listens Only on Loopback

`api` local `curl 127.0.0.1:8080` returns 200; `app→api:8080` is refused; `inspect` shows `api` has a valid IP. Which command helps verify the listener?

**Hint:** Use **`ss -lnt`** or app logs inside `api`. If bound only to **`127.0.0.1`**, the bridge endpoint IP has no listener; host publishing won't fix that either.

### Exercise 8 — Why Can't the Host Call the Container IP on Desktop?

Docker Desktop Windows host reaches `localhost:18080` fine, yet calling the private container IP fails. Can you conclude the container is dead?

**Hint:** No. Container networks typically reside inside the VM/backend; the host-published port is the supported, portable access path.

### Exercise 9 — Service Name on the Host

Linux host running **`getent hosts api`** fails, while container `app` resolves `api` successfully. Is there a contradiction?

**Hint:** No. Docker embedded DNS name resolution on user-defined networks is scoped to containers, not host OS DNS by default.

### Exercise 10 — Container Calls Host Service

Linux host runs an app listening on **`127.0.0.1:9000`**. Container calls **`127.0.0.1:9000`** and gets refused. Can this be called a Docker NAT bug?

**Hint:** Not yet. Container localhost is not the host; you need an appropriate route/host gateway/IP and host service binding/access policy. Never open `0.0.0.0` carelessly.

### Exercise 11 — `host.docker.internal`

On Linux Docker Engine, a container cannot resolve `host.docker.internal`. Must this name automatically exist as on Docker Desktop?

**Hint:** No. On Linux Engine it may require configuring `host-gateway`/`extra_hosts` depending on version/design; also verify the real host IP, routes, and host listener once resolved.

### Exercise 12 — Remote Cannot Reach Host Publish

`docker port api` shows **`127.0.0.1:18080`**, host `curl` succeeds, yet remote calling `hostLAN:18080` fails. Is a firewall definitely causing the failure?

**Hint:** Not yet. Loopback-only published binding already explains why remote clients have no normal path to the port. Check intentional policy and security before changing publish settings.

### Exercise 13 — Host Socket Empty Yet Docker Port Exists

`docker port api` shows **`0.0.0.0:18080`**, host **`ss -lntp`** shows no listener on 18080, yet clients connect. Is that contradictory?

**Hint:** Not necessarily. Published ports can use DNAT/forwarding without a `docker-proxy` user-space listener. Inspect Docker NAT/packet paths rather than concluding the port isn't open.

### Exercise 14 — DNS OK, TCP Timeout

`app` resolves `api.example.test` to an IP yet `curl` TCP/443 times out. Should you immediately change nameserver `127.0.0.11`?

**Hint:** No. Name resolution already returned an IP; investigate routing, NAT/egress ACL, proxy, SYN/SYN-ACK, and the destination service.

### Exercise 15 — `HTTP_PROXY` and `NO_PROXY`

`app→http://api:8080` returns 502 from an external proxy, while `api` locally returns 200 and `app` sets `HTTP_PROXY`. What should you cross-check?

**Hint:** Actual request route, proxy logs, `NO_PROXY` policy for `api`, and TCP destination. Do not assume bridge drops when traffic actually goes via a proxy.

### Exercise 16 — TLS Over Direct IP

`app` calling HTTPS by FQDN fails; putting the container IP directly in the URL gives certificate mismatch. Does this prove DNS is wrong?

**Hint:** No. Using an IP URL changes hostname/SNI and certificate validation; keep the hostname while overriding destination IP, or use logs/appropriate TLS tests.

### Exercise 17 — IPv6 Only Without Route

`curl -4` from the container to a public API works, `curl -6` says network unreachable, and the container has no default IPv6 route. Direct mechanism?

**Hint:** Missing IPv6 path inside the container network/namespace. Do not disable IPv6 or edit CA/TLS to fix a missing route.

### Exercise 18 — Container Healthy Yet Consumer Fails

`api` localhost healthcheck passes; `app→api:8080` times out. Is the healthcheck completely wrong?

**Hint:** The healthcheck may accurately verify **internal** readiness without testing the **consumer network path**. Add probes from `app` and inspect topology/policy.

### Exercise 19 — External Client Blocked While Host Succeeds

`Host→localhost:18080` returns HTTP 200; `remote→hostIP:18080` times out. Where would you place captures?

**Hint:** Remote client NIC, host ingress NIC, Docker forwarding/container endpoint, and return path; correlate pre/post-NAT tuples and check host bind/ACL. Do not conclude which firewall drops based only on a host test.

### Exercise 20 — Tunnel MTU

Small `app→api` requests over overlay work; large responses stall with TCP retransmissions over the same byte range and a router has ICMP PTB blocked. Which mechanism do you suspect?

**Hint:** Suspect a **Path MTU black hole** caused by tunnel overhead and ICMP PTB filtering; gather counters/captures at sender, tunnel, and receiver. Do not edit Docker DNS.

### Exercise 21 — Two Bridges with Identical Names on Two Hosts

Hosts H1 and H2 both have a user-defined bridge named `lab-net`; `app` on H1 fails to resolve `api` on H2. Why?

**Hint:** Local bridges belong to **two separate Docker daemons**, sharing neither DNS nor cross-host L2. You need an overlay/routable service discovery or proxy design.

### Exercise 22 — `--network host`

A container uses host networking on Linux Engine. Should you expect `-p 18080:8080` to create bridge-style port forwarding as usual?

**Hint:** No. The container shares the host network namespace, `-p`/`-P` publishing flags are ignored in host network mode, and the app binds real host IPs/ports, risking collisions with host processes.

### Exercise 23 — Rootless Docker

On rootless Docker, host iptables chains look different from rootful and host packet captures miss expected traffic. Is that enough to say Docker isn't NATing?

**Hint:** Not yet. Rootless can use user-mode networking/forwarding; inspect `docker info`/backend and pick the right observation point.

### Exercise 24 — Writing an Evidence-Bounded Conclusion

You observed: `api` local health OK, `app→api:8080` refused, `docker inspect` confirms `app`/`api` share a network, `app` resolves `api` to the right IP, yet you have not checked `api`'s socket bind. Write a cautious conclusion.

**Hint:** “Container `api` serves loopback requests successfully; `app` resolves the right container IP yet TCP to `IP:8080` is refused. Candidate mechanisms are `api` binding only loopback or an endpoint/ACL actively rejecting; read the listener and captures at `api` before declaring root cause or altering the network.”

## 50. Takeaways

**To diagnose Docker networking accurately, always record whether a probe ran on the host or inside which specific container.** On a user-defined bridge, container A normally calls container B via **`serviceName:containerPort`**; the host calls the container via **`hostBindIP:publishedHostPort`** if published; and containers call the host via an **appropriate host address/gateway**, not `127.0.0.1`. **Each network namespace has its own `localhost`.** Docker Desktop/VM, rootless, host networking, overlay, IPv6, and Docker-managed NAT have distinct packet paths; never force the Linux bridge model onto every platform.

When a probe fails, follow **exact target → DNS → IP/route → listener bind → TCP/NAT/firewall → TLS → HTTP/gRPC**, comparing from the API itself, the consumer container, the host, and remote clients per design. **`Healthy`, `EXPOSE`, `docker port`, and a passing TCP connect each prove only one individual condition** and never replace end-to-end tests. Preserve logs and packet evidence, and never delete networks, restart workloads, disable firewalls, or publish wide ports by guesswork. Fix only the verified mechanism with approval, rollback, and validation at **the exact origin that failed**.
