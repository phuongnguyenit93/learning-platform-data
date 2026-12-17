# Diagnosing a Container Reachable by IP with Broken DNS or Published Port

A `web` application in Docker opens successfully when called at `http://172.20.0.5:8080` from another container. However, `http://web:8080` reports that the name cannot be found; on the host, `http://localhost:18080` reports `connection refused`. An engineer might assume “the container has no network” and restart Docker, disable the firewall, or publish all ports. Those actions usually fail to solve the actual problem and also alter the attack surface.

In fact, these three tests traverse **three different mechanisms**: name resolution inside a Docker network, TCP connection to the address/port the application is listening on, and **host → container** port mapping. A successful IP test only proves one specific flow at one point in time; **it does not prove that DNS, publishing, TLS, or the HTTP Host header are all correct**.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. The overarching mindset: define the symptom and scope, follow the chain DNS → IP/routing → TCP → TLS → HTTP, gather evidence from multiple network namespaces, logs, packets, and actual configuration, and only then propose an approved change. All steps below apply to Docker Engine on Linux, with specific notes where Docker Desktop, rootless Docker, Compose, or Kubernetes differ.

> **Hands-on safety:** Only interact with Docker daemons, containers, and networks that you are authorized to administer. Prioritize **read-only** commands such as `docker inspect`, `docker ps`, `docker network inspect`, `docker logs`, `ss`, `getent`, and a few safe HTTP GET requests. Commands that create containers, attach networks, publish ports, modify DNS/firewall/NAT, or restart services belong only in an **isolated lab or an approved change**; never run them on production workloads “just to see.” Do not publish administrative ports on `0.0.0.0`, disable TLS/hostname validation, or expose the Docker socket to unauthorized users. The Docker socket/`docker` group typically grants very high-privilege administrative access over the host. Names, IPs, ports, and logs below are examples; do not assume they are the real addresses of your environment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Diagram the **container A → container B**, **host → published port**, and **external machine → host** flows, distinguishing Docker embedded DNS from host DNS.
2. Explain network namespaces, the `eth0` interface, bridge, veth, default route, and **each container's separate loopback**.
3. Correctly read `-p [hostIP:]hostPort:containerPort`, `-P`, `EXPOSE`, and the `HostIp/HostPort` map in Docker inspect.
4. Explain why an IP is reachable while a name fails to resolve: different Docker networks, missing network alias, wrong service name, search domain, DNS forwarder, or application cache.
5. Understand Docker DNS `127.0.0.11` on **user-defined networks**, while distinguishing default `bridge` and Compose service discovery.
6. Distinguish a listener bound to `127.0.0.1` vs `0.0.0.0`/`::` **inside a container** and its impact on published ports.
7. Selectively use `docker ps`, `docker inspect`, `docker network inspect`, `docker port`, `ip`, `ss`, `getent`, `curl`, and `tcpdump`.
8. Distinguish DNS failure, TCP `connection refused`, connect timeout, TLS handshake error, HTTP 404/502/503, and container/app health state.
9. Isolate DNS faults, host firewall, Docker forwarding/NAT, proxy, port collision, IPv4/IPv6, custom networks, Docker Desktop/rootless, and Compose issues.
10. Execute a reproducible lab with success criteria, evidence matrix, negative tests, cleanup, and no unintended port exposure.
11. Analyze 16 failure scenarios A–P from simulated data, answer 40 exercises, and write a report with root cause/owner/rollback.
12. Verify that a fix **does not break inter-container connectivity, host security, or external connectivity**.

## 2. Flow Map Before Running a Single Command

```mermaid
flowchart LR
  CA["Container client<br/>netns A"] -->|"DNS service name + TCP"| CB["Container web<br/>netns B, :8080"]
  H["Docker host<br/>localhost:18080"] -->|"publish/NAT/proxy"| CB
  R["Remote client"] -->|"host-IP:18080 + firewall"| H
  CA -. "Docker embedded DNS<br/>on user-defined bridge" .-> DN["127.0.0.11<br/>within container"]
```

Note: this conceptual diagram assumes `web` has host port 18080 published to container port 8080 and `client` is on the same user-defined Docker network. On Docker Desktop, the Linux daemon runs inside a VM; host→container connections are forwarded by Docker Desktop through an additional layer. In rootless Docker, a user-space forwarding stack may exist instead of traditional host iptables mechanisms.

**Three locking questions:**

- *Who is calling?* An external machine, the Docker host, a client container, or the server container itself? Each side has a different network namespace/DNS/route.
- *Which name and port?* `web:8080` only has meaning inside the Docker network where the name `web` is registered; `localhost:18080` from the host is a different target.
- *At which point does it stop?* Failure to resolve the name (DNS), resolved to an IP but TCP fails, TCP succeeds but TLS fails, or HTTP returns an error.

If these three items are not locked down, **there is no basis yet to modify the firewall or Docker DNS**.

## 3. Symptom Triage and First-Evidence Table

| Observed symptom | Priority layer | Next read |
| --- | --- | --- |
| `Could not resolve host: web` | Resolver/Docker network alias | `getent hosts web` in **client container**, inspect networks |
| `Temporary failure in name resolution` | DNS timeout/SERVFAIL/resolver | `/etc/resolv.conf`, source DNS context, logs |
| `Name or service not known` | NXDOMAIN/lookup/search domain | Exact service name, network membership |
| `curl http://IP:8080` OK, `http://web:8080` fail | DNS/alias/name cache | Compare lookup via NSS/actual IP on the same client |
| `web` resolves to correct IP, TCP `Connection refused` | Port/listener/RST | `ss -lnt` in server namespace, service logs |
| `web` resolves to correct IP, TCP timeout | Route/ACL/drop/listener backlog | SYN/SYN-ACK, network inspect, firewall counters |
| `localhost:18080` from host refused | Publish/bind/listener/host network | `docker port`, inspect Ports, host `ss` |
| Host access OK, remote client timeout | HostIP bind, firewall/cloud ACL/route | Published HostIp, reachability from remote, logs |
| TCP OK but TLS `PKIX`/SAN error | Certificate/SNI/trust path | HTTPS endpoint/hostname, JSSE/OpenSSL evidence |
| HTTP 404 from gateway | HTTP Host/path routing | Request Host/URL, access log, upstream route |
| HTTP 502/503 after TCP/TLS | Reverse proxy/backend/readiness | Upstream logs, backend service/port |
| `docker ps` shows container `Up` | Process is running | **Does not** yet prove listener/health/port mapping is right |

**Do not conflate** `connection refused` with `timeout`: RST typically implies a device/host replied that the connection is not accepted; timeout can mean packet drop/routing/peer unreachable or the tool has not yet received a response. A DNS error cannot be fixed with `-p` if the client container has not yet determined the IP.

## 4. Network Namespace: `localhost` Has Multiple Meanings

In Linux, a standard container runs inside its **own network namespace** with:

- Its own loopback interface `lo` and `127.0.0.1`/`::1` IP.
- Its own `eth0` interface (usually connected via veth to a Docker bridge), IP, and routes.
- TCP/UDP listeners and ports independent of the host namespace.
- Its own resolver configuration (`/etc/resolv.conf`), hosts mapping (`/etc/hosts`), and NSS/app DNS cache.

```mermaid
flowchart LR
  HOST["Host namespace<br/>127.0.0.1"] --> V["Docker bridge / forwarding"]
  V --> C["web container namespace<br/>eth0 172.20.0.5"]
  C --> L["Container localhost<br/>127.0.0.1:8080"]
```

If an application **binds only to `127.0.0.1:8080` inside the container**, a process **inside that same container namespace** calling loopback may succeed, whereas another client container connecting to `172.20.0.5:8080` will not reach that listener. Publishing a port does not automatically convert a loopback listener into an `eth0` listener. Conversely, host `127.0.0.1:8080` is host loopback, **not** container loopback.

**Exception:** `--network host` on Linux places the process into the host network namespace; in that case `localhost` means something else and Docker `-p` is usually ignored or produces a warning. Host networking behavior on Docker Desktop/Windows/macOS depends on version/features; do not assume it matches Linux.

## 5. Listener Bind: `0.0.0.0` Differs from `127.0.0.1`

| App bind inside container | `localhost:8080` test from same container | `containerIP:8080` test from peer | Host publish 18080→8080 |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Usually OK | Usually refused / does not reach listener | Usually unreachable at listener via containerIP |
| `0.0.0.0:8080` | OK if app healthy | Can be OK if same network/ACL | Can be OK when publish/host path is correct |
| `172.20.0.5:8080` | Loopback may fail | OK on that IP if app running | Can be OK when publish is correct |
| `[::]:8080` | Depends on IPv6-only/dual-stack socket | Depends on IPv6 enabled/`IPV6_V6ONLY` | Depends on Docker/daemon IPv6/publish config |
| No listener | Refused/timeout per stack | Refused/timeout | Publishing cannot create an HTTP service |

For web frameworks inside containers, many services should listen on an appropriate interface (often `0.0.0.0` for IPv4) **after proper security controls are applied at the Docker network/gateway/firewall layer**. However, do not change a production bind address unilaterally: it can accidentally expose the service to other containers and break tenant isolation. Verify network policy and scope before making changes.

### 5.1. Commands to Determine the Actual Listener

```bash
# Only inside the exact server container, when ss exists; read-only:
docker exec web ss -lnt

# If a minimal image lacks ss, check logs/read process config;
# or diagnose in a lab using an appropriate tool container.
docker logs --since 10m --tail 100 web
```

Many minimal images do not include `ss`, `curl`, `bash`, or a package manager. Missing tools are **not** evidence that the application lacks a listener. Do not install debug tools into production containers without authorization; rely on host instrumentation or an approved disposable diagnostic container in a lab.

## 6. Docker Network Drivers: Default Bridge vs User-Defined Bridge

In standard Linux Docker Engine:

- **Default `bridge` network**: containers can communicate by IP on the bridge according to networking rules, but **automatic container-name DNS discovery is not equivalent to a user-defined bridge**. Legacy `--link` has specific behavior that is no longer a recommended design choice.
- **User-defined bridge**: Docker provides **embedded DNS** so containers on the same network resolve names/container aliases within that network scope; typically appears as resolver `127.0.0.11` inside the container.
- **Compose** usually creates a project-specific **user-defined network**; service names are registered so services on the same network can reach each other.
- **Overlay** (Swarm) has its own service discovery/virtual IP/DNS; do not equate it with standalone Docker bridge.
- **Host/macvlan/ipvlan/none** have different routing, discovery, and port-publishing characteristics; do not apply a “bridge + NAT” assumption across all drivers.

### 6.1. Sharing an IP Subnet Is Not Enough to Conclude Same Docker Network

Two containers can have IPs looking like the `172.x.x.x` range yet reside on **two different namespaces/bridges**. Check **network IDs** and membership rather than just looking at the first three octets of an IP. If a container has multiple network attachments, a name may resolve to an IP on a shared network, and which network an application/proxy selects depends on configuration.

```bash
# Read-only, only for containers/networks you are authorized to inspect:
docker network ls
docker inspect web --format '{{json .NetworkSettings.Networks}}'
docker inspect client --format '{{json .NetworkSettings.Networks}}'
docker network inspect app_net
```

Docker inspect output may contain network topology, container labels, environment metadata, or internal IPs. Restrict sharing/redact sensitive fields; do not dump the full output into public tickets.

## 7. Docker Embedded DNS `127.0.0.11`

On user-defined Docker networks, the container resolver usually points to `127.0.0.11`. Docker embedded DNS serves intra-network names/aliases and forwards out-of-scope queries according to daemon/host configuration.

```text
Inside a user-defined network container:
  /etc/resolv.conf:
    nameserver 127.0.0.11
    options ndots:0        # just an example; options vary

Client resolves "web":
  embedded DNS → IP of web on shared Docker network

Client resolves "example.org":
  embedded DNS → configured upstream resolver path
```

**Do not treat `127.0.0.11` as an external DNS server** or an address you must ping. It is a loopback/namespace interface serving the embedded DNS mechanism and may look different from host DNS. Resolver libraries may cache answers, consult `/etc/hosts`, or read `resolv.conf` differently.

### 7.1. Commands to Check from the Exact Client Container

```bash
docker exec client cat /etc/resolv.conf
docker exec client cat /etc/hosts
docker exec client getent hosts web

# When the image has nslookup:
docker exec client nslookup web
```

`getent` follows NSS/system resolver rules and does not necessarily match `nslookup` (primarily DNS). Both also differ from **app-level caches**: Java can cache names inside the JVM, Node.js/Go/client libraries have their own resolver semantics, and an app may reuse TCP connections instead of re-looking up DNS. Do not conclude the DNS server is broken simply because an app still calls an old IP while holding a connection pool.

## 8. Compose Service Name, Container Name, Alias, and Project Scope

In a typical Compose project, service `web` is accessed by **service name `web` and container port** from another service on the same network—for instance, `http://web:8080` if `web` listens on 8080. Host publishing `18080:8080` **does not make `web:18080` valid** for internal calls.

Several realities to verify:

1. A Compose project usually has its own network such as `<project>_default`; running two separate projects by default **does not share a DNS scope**.
2. `container_name`, `hostname`, network `aliases`, and **service name** are distinct mechanisms; verify effective aliases via inspect rather than guessing.
3. A service with multiple replicas: the service name may return multiple endpoint IPs; container IPs change on recreate. **Do not hardcode IPs** for long-lived application config.
4. Network aliases only have meaning on the network where they are declared/attached; sharing the same alias across two networks can yield scope-dependent results.
5. Docker Compose `depends_on` by default coordinates startup order and **does not guarantee the app is ready to accept HTTP**; health/readiness must be checked separately depending on Compose syntax/version.
6. `links`, custom aliases, and `extra_hosts` can override or produce unexpected resolution. A stale `/etc/hosts` entry can make the name match while pointing to the wrong IP.

### 8.1. Lab Compose Model

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - app_net

  client:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
```

This is an **illustrative snippet** and does not require creating separate files unless running the lab. Nginx in the standard image normally listens on container port 80; `client` can use `wget -qO- http://web:80/`, while the host can try `curl http://127.0.0.1:18080/`. Image tags/availability/Compose versions vary across environments; do not treat examples as production contracts. If the Docker host is remote, `127.0.0.1` in that `curl` command must be run on the **actual Docker host**, not on the laptop where the CLI connects over SSH.

## 9. DNS Scope: The Name `web` Is Not Universal

`web` inside a user-defined container network is an internal name **scoped to that Docker network**. It does not automatically become a DNS record on the host, laptop, Internet, or corporate network. Likewise, `localhost` is not service discovery.

| Command origin | `web` resolution | Appropriate address when properly configured |
| --- | --- | --- |
| `client` on same user-defined `app_net` | Usually resolves | `http://web:80` |
| Container on a different network | Usually lacks `web` alias | Requires appropriate network architecture/policy |
| Docker host shell | Does not automatically have Docker DNS name `web` | `http://127.0.0.1:18080` if loopback-published |
| Remote laptop | Does not automatically know `web` | Corporate host IP/DNS + published port, firewall |
| Backend in same Kubernetes Pod | Does not use Compose names by default | Kubernetes Service DNS/`localhost` per Pod model |
| Container with `--network host` | Does not use embedded bridge DNS like bridge model | Host network resolver/sockets |

If `getent hosts web` fails on the host while `getent hosts web` succeeds inside the client container, that can be **intended design**, not a DNS failure.

## 10. `ports` vs `expose` vs `EXPOSE` vs `-P`

| Configuration | Meaning | Not equivalent to |
| --- | --- | --- |
| Dockerfile `EXPOSE 80` | Metadata/documentation about intended container port | Does not open a listener or publish to host |
| Compose `expose: ["80"]` | Declares container port for service/metadata; containers on shared network can already reach policy-allowed ports | Does not create a host mapping |
| Compose `ports: ["18080:80"]` | Host port 18080 → container port 80; default HostIP depends on daemon config | Does not change the container listener to 18080 |
| `docker run -p 127.0.0.1:18080:80` | Publishes host IPv4 loopback 18080 → container TCP/80 | Does not advertise DNS name `web` to host |
| `docker run -P` | Publishes exposed container ports to **Docker-allocated host ports** | Does not guarantee host port = container port |
| `--network host` | Container uses host network stack per platform | `-p` is usually ineffective |

**Warning:** When Host IP is omitted, Docker Engine may bind on all host interfaces (e.g., `0.0.0.0`/`::` depending on daemon/IPv6 config), exposing the service externally if the firewall permits. In labs, prefer `127.0.0.1:18080:80` and verify after publishing. Some older Docker versions have caveats regarding loopback publishing with hosts on the same L2 segment; do not rely solely on localhost binding as a security boundary without checking Docker version/firewall/host exposure.

## 11. Reading `HostIP:HostPort:ContainerPort` Mappings Accurately

For example, `-p 127.0.0.1:18080:80/tcp` has three coordinates:

```text
Docker host TCP destination: 127.0.0.1:18080
              |
              | Docker publish / forwarding
              v
Container destination: <container IP>:80/tcp
              |
              v
Process listening inside container on :80
```

- `18080` is the **port on the host**.
- `80` is the **container port forwarded to**.
- `127.0.0.1` is the **HostIP on the host**, not the container IP.
- `tcp` is the transport protocol; UDP requires an explicit `.../udp` declaration.
- Publishing a host port does not affect a client container calling `web` as `web:80` on the same network.

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Inspect may show:

```json
{
  "80/tcp": [
    { "HostIp": "127.0.0.1", "HostPort": "18080" }
  ]
}
```

If `"80/tcp": null`, that usually means Docker knows about the port yet **no host mapping exists**. If the mapping points to `8080/tcp` while Nginx listens only on `80`, the host forwards to a port **with no listener**. Read the **actual container port** from inspect; do not guess from “image exposed port” or the host URL port.

## 12. Docker Publishing Neither Fixes DNS Nor Changes the App Name

A configuration line `ports: ["18080:80"]` only creates the **host:18080 → web:80** path. Scenarios:

- `client` on the same `app_net` calling `http://web:80`: needs no host port publishing.
- `client` calling `http://web:18080`: usually wrong, because `18080` is the host port, not the container process listener.
- Host calling `http://localhost:18080`: requires the mapping to exist and a listener on container port 80.
- Host calling `http://web:80`: may fail to resolve `web` because the host resolver does not use Docker embedded DNS.
- External laptop calling `http://127.0.0.1:18080`: calls the **laptop's own loopback**, not the Docker host; requires an appropriate host address and authorized ingress exposure.

**Do not “fix DNS” by publishing a port**, and do not “fix a published port” by adding ad-hoc `/etc/hosts` entries. They are **two separate layers**; both may fail together, yet each requires distinct evidence.

## 13. Distinguishing Docker IPs from Host IPs and Service VIPs

An IP like `172.20.0.5` may be a **container interface** address on a Docker-created bridge. It is not a public host address. An IP like `192.0.2.10` in documentation may represent a host address; `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are reserved documentation ranges, not production networks.

| IP | Belongs to which component? | Reachable from where? |
| --- | --- | --- |
| Container `eth0` IPv4 | Endpoint inside Docker network | Containers on same network/permitted path; host varies by engine |
| Docker bridge/gateway IP | Host bridge side | Container→host bridge, subject to firewall |
| Host loopback `127.0.0.1` | Host namespace | Only clients in host namespace within loopback scope |
| Host LAN/public IP | Host NIC/VM/VPC | External machines with appropriate route, ACL, and published listener |
| Service VIP/Compose alias | DNS/service routing abstraction | Specific network/service discovery scope |
| Docker Desktop VM IP | Linux daemon VM | Not necessarily routable from host OS |
| Kubernetes ClusterIP | Virtual Service address | Primarily intra-cluster, not a native Docker publish |

Docker IPs can change on recreate. **Use intra-network DNS service names** rather than hardcoding container IPs for durable config, though during diagnostics you can test by IP as a **temporary control check**. Do not rely on static container IPs to “fix” DNS in production without checking addressing policy.

## 14. Container-to-Container HTTP: Correct Port and Correct Host

Suppose service `api` inside a container listens on TCP/8080 and publishes host port 19090:

```yaml
services:
  api:
    image: example/api:approved
    ports:
      - "127.0.0.1:19090:8080"
  worker:
    image: example/worker:approved
```

Two services on the same default Compose network:

- Worker calls `http://api:8080/health`, **not** `api:19090`.
- Host calls `http://127.0.0.1:19090/health`.
- If calling `http://api:8080` resolves to an IP and connects cleanly yet returns HTTP 404, inspect **Host header/path/router**. DNS and TCP are no longer the primary hypothesis.
- If the backend uses HTTPS, do not call by IP and disable hostname validation: certificate SAN and SNI may require the name `api.internal.example`. Use the proper DNS/hostname or a test that overrides only name resolution while preserving SNI where permitted.

**Do not confuse `localhost` inside `worker`** with `localhost` inside the `api` container. `worker` calling `http://localhost:8080` calls `worker`'s own network namespace.

## 15. Name Resolution Model: `getent`, `nslookup`, `dig`, and App Cache

These commands do not measure the same thing:

```bash
# From the exact client container:
docker exec client getent hosts web
docker exec client cat /etc/resolv.conf
docker exec client cat /etc/hosts

# When the tool exists:
docker exec client nslookup web
```

- `getent hosts` goes through NSS and can use `/etc/hosts` and other sources; **it is not DNS-only proof**.
- `nslookup`/`dig` usually query DNS directly or follow resolver configuration and may differ in search paths/NSS.
- Java, Node.js, Go, and `curl` have **distinct cache/resolver behaviors**; an app reusing TCP connections will not re-query DNS.
- `/etc/hosts` can map `web` to a stale IP, making `getent` “succeed” yet hit the **wrong peer**.
- Docker embedded DNS returns service aliases within network scope, whereas external domains require a working upstream resolver and network path.

**To isolate:** record UTC timestamp, source container, resolver config, `getent` result, DNS rcode/answer when needed, actual request `remote_ip`, and application stack/cache TTL. **Do not** force-flush all production DNS caches just to test.

## 16. Checking the Right Moment and Right Container Revision

An intermittent “only during deploy” error can happen because service `web` is not ready yet, the container was recreated with a new IP, the alias is not registered on the right network, or a proxy cached an old upstream.

Record:

1. Container name, short ID, image digest/version, Created/StartedAt, restart count.
2. Compose project label and network memberships.
3. Resolver config inside the **currently running client** and before/after recreate.
4. DNS answer + TTL and the app's actual peer IP.
5. Health status vs application listener readiness.
6. Proxy/backend upstream cache/reload events.
7. Connection pool/new vs old requests, retry/timeout settings.

```bash
docker ps --no-trunc --format 'table {{.Names}}\t{{.ID}}\t{{.Status}}\t{{.Ports}}'
docker inspect web --format '{{json .State}}'
docker inspect web --format '{{json .NetworkSettings.Networks}}'
docker logs --since 10m --tail 100 web
```

`docker ps` is a snapshot and does not prove state at the exact second of an error. Correlate timestamps/log events, and do not delete/recreate containers prematurely in ways that destroy evidence.

## 17. Procedure to Check DNS from the Failing Source

**Step A — Identify the exact caller:**

```text
Client=worker@project-a
Target=http://api:8080/health
Actual error=Could not resolve host: api
Time=2026-12-08T09:15:00Z
```

**Step B — Find a shared network:**

```bash
docker inspect worker --format '{{json .NetworkSettings.Networks}}'
docker inspect api --format '{{json .NetworkSettings.Networks}}'
```

If the two containers do not share a network with an appropriate service discovery alias, that is strong evidence; however, an external DNS server or `extra_hosts` could still resolve names. Do not assert “Docker DNS is broken” when the network topology does not support that name.

**Step C — Compare names and aliases:**

```bash
docker inspect api --format '{{json .NetworkSettings.Networks}}'
docker network inspect <approved-network-name>
```

Check network IDs, aliases/endpoint names, and attached containers. **Do not** assume the aliases field has identical formatting across every Docker Engine/driver/version.

**Step D — Test the resolver at the client:** `getent hosts api`, `/etc/resolv.conf`, `/etc/hosts`; if the actual DNS response is empty, distinguish NXDOMAIN, SERVFAIL, and timeout. If an IP is returned, proceed to TCP; if the IP differs from expected, compare source network attachments, alias conflicts, and app caches.

**Step E — Confirm the actual endpoint:** TCP to `api:8080` or resolved IP:8080; inspect the listener and logs on the server. If DNS already resolves accurately yet TCP fails, stop modifying DNS by guesswork.

## 18. Procedure to Check Host Published Ports

**Step A — Observe the mapping:**

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port api
docker inspect api --format '{{json .NetworkSettings.Ports}}'
```

**Step B — Identify the exact Docker host:** hostname/IP of the daemon, not confused with the machine running the CLI. `docker context ls` shows the active context, though output includes endpoints and metadata so share only authorized parts.

**Step C — Identify the HostIp bind:** `127.0.0.1` is strictly for host-local tests; if remote access is required, HostIp/host firewall/ACL require design and approval. **Do not unilaterally change it to `0.0.0.0`** “to see if it works.”

**Step D — Identify the containerPort listener:** is the application listening on the container port? Bound to loopback or any interface? Does `docker inspect` show the right mapping? If host port 18080 forwards to container port 8080 while the app listens only on 80, the issue is a **mapping target mismatch**.

**Step E — Test along boundaries:** same container → container IP from peer → host loopback:HostPort → remote hostIP:HostPort (only when permitted). Observe the first boundary that fails.

```bash
# From the actual Docker host, after confirming published HostIp 127.0.0.1:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -sS -o /dev/null -w 'http=%{http_code} peer=%{remote_ip} total=%{time_total}\n' \
  http://127.0.0.1:18080/
```

An HTTP status other than 200 does not necessarily indicate a network error: it could be auth/redirect/Host. A `curl` exit code of 0 does not mean the application considers the HTTP status a success.

## 19. Reading `docker port` and `docker ps` Correctly

Both commands show the **configured/active port mapping**, without proving the listener is healthy.

```text
docker ps:
web   Up 2 minutes   127.0.0.1:18080->80/tcp

docker port web:
80/tcp -> 127.0.0.1:18080
```

You can conclude: Docker is publishing container TCP/80 via host loopback 18080. You cannot yet conclude:

- Nginx/app is listening on TCP/80.
- TLS/certificate/HTTP Host are all valid.
- Remote clients can reach host 18080.
- Host firewall/iptables/nftables forwarding has no drop policy.
- Docker Desktop/VM forwarding chain is intact.

**Appropriate test:** read the listener inside the container, GET from host, then from an allowed remote source; correlate logs/packets to isolate the hop if it fails.

## 20. Wrong Protocol Type: HTTP, HTTPS, and UDP Publishing

- `http://host:18080` speaks plaintext HTTP; `https://host:18080` requires TLS. If the app speaks HTTP only, a TLS client may report `wrong version number` or reset.
- A reverse proxy container listening on HTTPS/443 with a host mapping 18443→80 does not create a TLS server on 80; check the **actual listener protocol**.
- `-p 5353:53/udp` publishes UDP/53; `-p 5353:53` defaults to TCP and does not substitute for UDP (and vice versa).
- HTTP/2 gRPC requires TLS/ALPN `h2` or `h2c` per configuration; a successful TCP connect does not prove gRPC status=OK.
- Redis/PostgreSQL/MySQL speak their own protocols: `curl` against their ports is not a valid application test.

```bash
# Read-only inspection of protocol mappings for an authorized container:
docker inspect dns_service --format '{{json .NetworkSettings.Ports}}'
```

Do not “test switching” from HTTPS to HTTP to skip TLS validation in production. If a controlled lab contrast is needed, document the protocol and verification scope used.

## 21. Host Port Already Allocated

The symptom when launching a container in a lab can look like:

```text
Error response from daemon:
  driver failed programming external connectivity on endpoint web ...
  Bind for 127.0.0.1:18080 failed: port is already allocated
```

This is a **host port allocation failure**, not Docker DNS or container app port 80. Another listener may already use the same HostIP:port/transport, or the Docker daemon/proxy still holds a mapping.

```bash
# Read-only on the actual Linux host:
ss -lnt
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Check both IPv4/IPv6 bindings, the host namespace, and the daemon instance. **Do not kill** processes whose ownership is unknown, and do not pick a new port and expose it publicly without owner/policy approval. If the owner agrees to change the host port, document the update across deployment, clients, and firewall; the host port **does not need to match the container port**.

## 22. Host Firewall, Docker Forwarding, and NAT

In Linux Docker Engine bridge mode, port publishing commonly uses netfilter NAT/forwarding rules and/or a userland proxy depending on daemon/version/config. A packet from an external machine to host:18080 may follow:

```mermaid
flowchart TD
  R["Remote SYN<br/>hostIP:18080"] --> H["Host NIC / ingress firewall"]
  H --> N["Docker port publishing<br/>DNAT / proxy"]
  N --> B["Bridge / veth / containerIP:80"]
  B --> L{"Container app listens?"}
  L -->|Yes| A["TCP established → HTTP"]
  L -->|No| E["RST / timeout depending path"]
```

Linux firewalls may use iptables (legacy/nft backend), nftables rules, cloud security groups, host firewalld, or CNI policies. **Do not assume all published-port traffic traverses the INPUT chain**; forwarded traffic often follows a different path. Docker-managed chains such as `DOCKER-USER` exist on certain iptables-backend configurations, though specifics depend on Docker Engine version/firewall backend. **Do not delete Docker chains**, flush iptables/nftables, or turn off UFW/firewalld as a test.

### 22.1. Read-Only Host Observations

```bash
ip -s link
ip route
ss -lnt

# Only when the owner authorizes reading rulesets; output may be sensitive:
sudo -n iptables -S
sudo -n iptables -t nat -S
# If the host uses nftables:
sudo -n nft list ruleset
```

**Limitations:** rule listings are long, sensitive, and do not directly prove which rule a specific packet matched. You need the connection tuple, interface, mark/VRF, rule counters/flow logs, and two-point captures. Do not read or copy full rulesets of other tenants into public tickets.

## 23. Loopback Publishing and Remote Access

If the mapping is `127.0.0.1:18080->80/tcp`:

- From the Docker host, `curl http://127.0.0.1:18080` can succeed.
- From another laptop, `curl http://127.0.0.1:18080` calls **that laptop itself**, not the Docker host.
- From the laptop calling `http://<docker-host-lan-ip>:18080` may timeout/refuse because the host **is not bound** to the LAN IP.
- Changing the binding to `0.0.0.0:18080` may open the port across multiple interfaces and requires security review, host firewall, cloud ingress ACLs, and TLS/reverse proxy if the service is sensitive.

**Do not “fix remote access” by disabling the firewall** or removing HostIp scoping. A proper solution may be a **managed reverse proxy** with TLS/auth, or disallowing remote access if the service is strictly host-local. Before modifying anything, confirm whether the product requirement is **host-local** or **remote-reachable**.

## 24. `host.docker.internal` and Container-to-Host Access

When a container needs to call a service on the **Docker host**, the container's `localhost` is **not** the host. Some platforms provide a special hostname:

- Docker Desktop typically provides `host.docker.internal` for containers to reach the host via Desktop's networking backend.
- Docker Engine on Linux can use `--add-host host.docker.internal:host-gateway` or Compose `extra_hosts` with `host-gateway` on supported versions, **when architecture/owner permits**.
- The bridge host gateway IP may be reachable from containers in some configurations, yet **it is not a universal API/contract** across all platforms, rootless setups, or Docker Desktop.
- If the host service binds only to `127.0.0.1` in the host namespace, calling via the bridge gateway IP will not necessarily reach that listener; still check the host service bind address.

**Do not add `extra_hosts` in production unilaterally** to dodge fixing DNS, as it can mask broken service discovery and hardcode host addressing across platform shifts.

## 25. Docker Desktop, Rootless Docker, and Remote Daemons

| Environment | Key differences vs native Linux |
| --- | --- |
| Docker Engine Linux rootful | Bridge/veth, host firewall, iptables/nftables typically directly on host |
| Docker Desktop macOS/Windows | Docker daemon and bridge run inside a Linux VM/backend; host OS ↔ VM has separate forwarding |
| Rootless Docker Linux | User namespace/user-space networking can alter publishing, especially low ports/forwarding |
| Remote Docker context | `docker` CLI runs on laptop while containers/host ports live on the remote daemon machine |
| WSL2 | Linux/Windows localhost port forwarding and firewall paths depend on WSL/Docker version |
| Container in Kubernetes Pod | Does not use `docker -p` like NodePort/Service; involves CNI/Ingress/Service layers |

When running `docker inspect` via a remote context, the container IP lives on the **remote Docker host/VM** network and is not routed from your laptop by default. **Do not paste that container IP into your personal browser** and conclude Docker DNS is broken when your browser cannot route to it.

## 26. IPv6 and Dual-Stack: Two Separate Paths

A DNS name can have both A and AAAA records. A container/app or Docker daemon may not have IPv6 enabled on the network, and host published ports may support only one IP family. Common faults:

- `web` resolves to IPv4 and IPv6 depending on config; the app prefers IPv6, but the network lacks routing/ACLs.
- The app binds only IPv4 `0.0.0.0:80`, while the client attempts IPv6 `[::]:80` or vice versa.
- Host-published `127.0.0.1:18080` is not automatically equivalent to `[::1]:18080`.
- Dual-stack socket behavior `IPV6_V6ONLY` and daemon proxying vary by OS/config.
- Docker network IPv6 DNS/routing differs from host DNS/routing.

```bash
# Read-only example inside container when tools exist:
docker exec client getent ahosts web
docker exec client cat /etc/resolv.conf

# On host, inspect IPv4/IPv6 listeners:
ss -lnt
```

Do not disable IPv6 system-wide to “fix” a URL timeout by guesswork. If the application contract is IPv4-only, state that clearly. If dual-stack is the goal, test both families independently from the same source/conditions and record the actual peer.

## 27. DNS Succeeds Yet Still Hits the Wrong Container: Duplicate Aliases and Stale IPs

A name `api` returning an IP does not guarantee it is the **right service instance**:

- Alias `api` is assigned to two containers on the same network; DNS may return multiple addresses, with selection depending on backend implementation/IP choice.
- Client's `/etc/hosts` maps `api=oldIP`, overriding Docker DNS.
- Reverse proxy/app caches the old IP after container recreate/redeploy.
- Container joins a newly created network while the client sits on another network with the same alias name.
- An application uses `localhost` due to environment config instead of the service name.
- Client uses an unexpected DNS search domain/NSS order or custom resolver.

**Verification test:** compare `getent hosts api` against the app's actual `remote_ip` and `docker inspect api` network addresses within the same UTC window. If the name returns a different IP, ask **who supplied that mapping** rather than assuming embedded DNS is broken. After approved alias/deployment changes, verify both fresh lookups and **long-lived pooled connections**.

## 28. Right Name, Wrong Port: Application Listens on a Different Port Than Image Metadata

A Dockerfile says `EXPOSE 80`, yet the application actually runs with `APP_PORT=8080`. Or Compose overrides `command`, or Spring Boot `server.port`/Node `PORT` changes at deploy time.

```text
Inspect:
  ExposedPorts: 80/tcp
  PortBindings: 127.0.0.1:18080 → 80/tcp

Actual server logs:
  Started HTTP server at 0.0.0.0:8080

Client inside same network:
  http://api:8080/health → HTTP 200
  http://api:80/health   → Connection refused

Host:
  http://127.0.0.1:18080/health → Connection refused
```

**Conclusion:** host publishing is forwarding to container port 80 while the listener is on 8080. Do not add a DNS alias to “cure” a port mismatch. Update `ports`/app config through an owner/deployment change and verify security exposure afterwards; healthchecks, reverse proxy upstream targets, and docs may also need updates.

## 29. When the Application Listens Only on Loopback Inside the Container

Example server log:

```text
2026-12-08T09:10:00Z server listening on 127.0.0.1:8080
```

Tests:

```text
Inside web container: http://127.0.0.1:8080 → HTTP 200
From peer:           http://172.20.0.5:8080   → TCP refused
Host publish:        127.0.0.1:18080→8080    → TCP refused
```

This matches a **listener not open on the container interface**, not a wrong IP subnet. Inspect `ss -lnt`/app config and network mode. If approved by the owner, the app typically needs to bind `0.0.0.0:8080` to accept connections from other containers in allowed networks. However, changing the bind address **widens listener scope inside the network**, so check Docker network isolation/ACL/TLS/auth first.

**Exception:** A reverse proxy in the same container network namespace may listen on `0.0.0.0:80` and proxy to the app at `127.0.0.1:8080`; in that case, app loopback binding is **intended design**. Verify which component is supposed to be published.

## 30. HTTP Host Header and HTTPS SNI: IP Test Succeeds While Name Returns 404

A reverse proxy may route by `Host` or TLS SNI:

```text
Client requests http://172.20.0.5:80/   with Host: default
  → default site, HTTP 200
Client requests http://web.internal.example:80/ with Host: web.internal.example
  → route not configured, HTTP 404
```

This is **not necessarily a DNS error**. Once the name resolves and TCP/HTTP responds, move to checking HTTP routing/certificates:

```bash
# HTTP only, lab/approved endpoint. Host header override for controlled comparison:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -H 'Host: web.internal.example' \
  'http://172.20.0.5:80/health'
```

For HTTPS, do not use `curl -k` to force an IP certificate mismatch to “succeed.” To test a specific IP while **keeping the hostname for SNI and certificate validation**, use `--resolve` (matching tool/version) in a lab:

```bash
curl --resolve web.internal.example:443:172.20.0.5 \
  --connect-timeout 2 --max-time 5 --retry 0 \
  'https://web.internal.example/health'
```

Conditions: the certificate must be valid for `web.internal.example`, the CA must be trusted by the client, and the route/source must be authorized. `--resolve` overrides resolution only for `curl`, **does not alter system-wide DNS**, and does not prove a Java app uses the same truststore/proxy. When HTTP Host and TLS SNI differ, verify both.

## 31. `docker exec` Probe vs Disposable Diagnostic Container

It is best to run tests **inside the network namespace and DNS context of the real caller**. However, production containers may lack tools. Distinguish the available options:

| Method | Pros | Limitations/risks |
| --- | --- | --- |
| `docker exec client getent hosts api` | Same container resolver/fs/process environment if tool present | Does not guarantee app DNS cache matches NSS |
| `docker exec client curl ...` | Same netns/cgroup, usually close to app path | Minimal image lacks curl; auth/proxy may differ from app process |
| Disposable debug container on **same Docker network** | Tools included, does not modify app image | Different IP/MAC/iptables/app DNS cache; **a different source** |
| Debug container with `--network container:<id>` | Shares netns/socket perspective | DNS files, env, process identity may still differ; carries security risk |
| Host probe | Inspects host publish/NAT | Does not represent container-to-container DNS |
| Remote source probe | Verifies real exposure | Must not generate traffic outside approved scope |

Do not run `docker run --privileged ...` in production for inspection: privileged mode, `--net host`, and mounting the Docker socket carry major security risks. Work with the platform owner using a pre-approved debug image or ephemeral lab environment; if unauthorized, mark **NOT OBSERVED** and ask the owner for read-only logs/traces.

## 32. Packet Capture: Distinguishing DNS Query, TCP SYN, and HTTP

If resolver tools and app logs are insufficient, bounded captures can show:

```mermaid
flowchart LR
  A["Client name lookup"] --> B{"DNS answer?"}
  B -->|No| C["NXDOMAIN/SERVFAIL/timeout<br/>DNS layer"]
  B -->|Yes| D["TCP SYN to resolved IP:port"]
  D --> E{"SYN-ACK?"}
  E -->|No| F["Routing/ACL/drop/refused<br/>Need both ends"]
  E -->|Yes| G["TLS handshake if HTTPS"]
  G --> H["HTTP request/response<br/>if TLS accepted"]
```

Capture on the right interface/namespace with bounded duration, packet count, and snaplen to protect data:

```bash
# Use only on a host/network namespace approved by the owner.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 80'

# Capture DNS separately using an authorized path filter:
sudo timeout -s INT 10s tcpdump -i eth0 -nn -s 160 -c 50 \
  '(udp port 53 or tcp port 53)'
```

**Important warning:** Docker embedded DNS `127.0.0.11` and container loopback traffic may not appear on host `eth0`; a host capture on `udp port 53` showing no lookups **does not prove DNS queries never happened**. DNS may travel via namespace loopback, runtime cache, a local resolver, or DoH/DoT. Capture metadata on the correct interface/namespace under authorization. TLS 1.3 encrypts Certificate/HTTP payloads; packet captures cannot directly confirm truststore or app status.

### 32.1. What Does SYN Without SYN-ACK Mean?

There are multiple possibilities: packet never sent, wrong route, ACL blocking outbound or return direction, unresponsive backend, TCP listen backlog/conntrack, wrong capture interface/filter, or collector drops. You need two-point captures with timestamps/5-tuples or firewall flow logs. `tcpdump ... dropped by kernel` is a metric of **capture loss**, not automatic proof of network loss.

## 33. Isolating with the “Last Verified Point” Model

The table below orders checks sequentially without requiring you to run every single one:

| Stage | PASS evidence | If FAIL, what to investigate? |
| --- | --- | --- |
| A. Source caller identity | Exact client/netns/Pod/daemon | Wrong test source/remote context |
| B. Resolver | Name returns expected endpoint IP | Shared network/alias/hosts/resolver |
| C. Route/adjacency | Valid route/neighbor from source | Bridge membership, PBR, VRF, IPv6 |
| D. TCP to containerIP:port | Connect completed | Listener bind/port, ACL/bridge |
| E. TLS | Host/SNI/cert verification completed | Trust/SAN/proxy/listener protocol |
| F. HTTP/gRPC | Expected contract result | Host/path/backend/auth/readiness |
| G. Host published mapping | HostIp:hostPort→containerPort valid | Missing/wrong mapping, host conflict |
| H. Host local request | Host → published port OK | NAT/proxy/host firewall |
| I. Remote request | Remote → hostIP:hostPort OK when permitted | Host bind, cloud ACL/route/edge proxy |
| J. Repetition/rollout | Same behavior after restart/recreate | DNS cache, dynamic IP/aliases, timing |

**The first point differing from expectation** is the priority boundary. For instance, if A–F PASS yet G has the wrong port: fix the publish layer, not Docker DNS. If B fails yet IP test D is OK: fix the name/network alias or resolver, not extra host ports.

## 34. 12-Step Bounded Production Diagnostic Workflow

1. **Define the symptom:** exact error text, UTC time, caller identity, URL (redact tokens), port/protocol, source/destination.
2. **Identify the architecture:** Docker Engine/Desktop/rootless, remote daemon, network driver, Compose project, proxy/ingress.
3. **Collect read-only snapshots:** `docker ps`, container/network inspect, service logs, health, exposed vs published ports.
4. **Lock down the control test** on the same caller: name vs IP with identical protocol/port, preserving Host/SNI where needed.
5. **Inspect resolver** `getent`/`/etc/hosts`/`resolv.conf`, network aliases/membership, and actual peer IP.
6. **Inspect server listener** (exact container port, bind address, process readiness) via `ss`/logs/config.
7. **Check container-to-container flow** on the same Docker network, distinguishing refusal vs timeout/HTTP errors.
8. **Inspect host publish** via `docker port`/`.NetworkSettings.Ports`, HostIP/hostPort/containerPort/protocol.
9. **Test host→publish** from the actual Docker host/daemon; Docker Desktop/remote contexts have different forwarding.
10. **If remote access is required**, verify host firewall/ACL/route/port exposure from an approved source without opening all interfaces.
11. **Correlate logs/packets/metrics** to locate the first failing hop; cross-check proxy, TLS/Host, connection reuse, and recreate timelines.
12. **Propose an owner-scoped change** with expected outcome, negative security tests, and rollback; verify both internal DNS/TCP and host publishing per scope afterwards.

Each failing step should record **observation + hypothesis + falsifying test**. Never write “Docker network failed” without specifying whether lookup, TCP, or HTTP failed and at which stage.

## 35. Name vs IP Testing Is a Control Check, Not Automatic Root-Cause Proof

If `curl http://172.20.0.5:80` succeeds while `curl http://web:80` fails, there are at least several distinct layers:

- `web` fails to resolve → DNS/service discovery issue.
- `web` resolves to a **different IP** (stale endpoint/alias collision/hosts override) → lookup works but answer is wrong.
- `web` resolves to the right IP yet the client sends **Host header `web`**, hitting a different backend vhost config → HTTP 404/421.
- HTTPS by IP vs by name has **different SNI/SAN/trust verification**, so a test bypassing identity is non-equivalent.
- IP test ran in the client container while name test ran on the host or laptop → **different source network**, not an A/B test.

**Rule:** to confirm DNS is the failing stage, run from the **same source**, **same scheme/port/path**, log `getent`/actual peer, preserve appropriate Host/SNI, and disable automatic retries if the test permits. Do not “close the incident” simply because the IP URL works.

## 36. Evidence Matrix: What Is Proven vs Not Yet Proven

| Evidence | Valid conclusion | Not yet proven |
| --- | --- | --- |
| `docker ps` shows `Up` | Container process is running | Application is ready and listening on the right port |
| `docker port web` shows `18080->80` | Publish mapping is configured | Host/remote TCP requests succeed |
| `getent hosts web` returns `172.20.0.5` | Caller's NSS resolver resolves IP | Java app cache uses the same IP |
| Peer `curl IP:80` returns 200 | TCP/HTTP endpoint at that IP works | Docker DNS alias is valid |
| Host `curl 127.0.0.1:18080` returns 200 | Host-local publish flow works | Remote access is permitted/healthy |
| Remote `curl hostIP:18080` refused | Active refusal exists on path | Whether cause is firewall or listener |
| `ss` shows `127.0.0.1:8080` in container | Process binds IPv4 loopback only | Peer containers can reach `containerIP:8080` |
| Host firewall logs no deny | No deny observed in scoped logs | All packets cleared the firewall |
| Container returns HTTP 404 | An HTTP responder exists | Right backend/Host/path was selected |
| TCP SYN to bridge shows no reply | Reply not observed at capture point | Backend never replied, if capture has gaps |

To avoid overstating conclusions, report confidence levels: **confirmed**, **strongly supported**, **suspected**, **unknown**. A missing log entry does not automatically prove “the request never arrived” if log sampling or retention is incomplete.

## 37. Scenario A — Two Containers Not on the Same Docker Network

**Symptom:** From `client`, `curl http://172.20.0.5:80` works over a permitted routed path, yet `curl http://web:80` reports unable to resolve `web`. `docker inspect` shows:

```text
client networks: integration_net
web networks:    app_net
web IP observed: 172.20.0.5 (on app_net)
client /etc/resolv.conf: nameserver 127.0.0.11
getent hosts web: no result
```

**Hypothesis:** `web` has no alias in the **DNS scope of the network the client is using**. The successful IP test may rely on custom routing/bridge interconnection, so do not use it as proof the two containers share a Docker network.

**Checks:** read network IDs and aliases/endpoint members on the right daemon, inspect client source netns and `getent hosts web`, and compare against network design. Ask the owner whether the two services **are allowed** to share a network.

**Remediation after approval:** place client/server onto an approved shared network, fix Compose network attachments, or create valid DNS/service discovery; do not run ad-hoc `docker network connect` in production as it may open lateral paths across tenant boundaries.

**Conclusion:** **service discovery scope/network membership** issue, not host port publishing.

## 38. Scenario B — Legacy Default `bridge` Lacks Automatic Name Discovery

**Symptom:** Two containers run on the default Docker `bridge`; each can reach the other by IP, yet `http://db:5432` does not resolve the name. Someone adds `-p 5432:5432` to `db`, and DNS still fails.

```text
docker inspect:
  client NetworkMode: bridge
  db NetworkMode: bridge
  no shared user-defined network alias registration
client: getent hosts db → no record
client: TCP to db containerIP:5432 → connected
```

**Hypothesis:** on the default bridge, **automatic name-to-IP discovery is not equivalent to a user-defined bridge**. Host publishing does not automatically register the container name into default bridge internal DNS.

**Checks:** `docker network inspect bridge` and app DB URL/port, verifying whether legacy links/hosts mechanisms are in use; do not guess from name strings.

**Proper remediation:** the owner migrates them onto a user-defined bridge/Compose network or appropriate DNS architecture; re-verify authentication and database exposure. Never expose the host DB port publicly just so two containers can reach each other.

## 39. Scenario C — Separate Compose Projects Using the Same `api` Name

**Symptom:** Project `shop-a` has service `api`; project `worker-b` has service `client`. `client` cannot resolve `api` even though both run on the same Docker host. Another container inside `shop-a` reaches `api` fine.

```text
shop-a API network: shop-a_default
worker-b client network: worker-b_default
client /etc/resolv.conf: 127.0.0.11
client lookup api: NXDOMAIN / no record
```

**Hypothesis:** Compose default networks are isolated per **project**; service names are not global across projects.

**Control check:** from the same client run `getent hosts api`, inspect `NetworkSettings.Networks` on both; test from a caller inside `shop-a` (if permitted) to establish DNS scope.

**Remediation:** the owner decides whether an external shared network/service gateway is needed and applies proper access controls. Do not edit `container_name` to match or attach every container onto a global network.

## 40. Scenario D — `/etc/hosts` Overrides Name and Points to Stale IP

**Symptom:** After recreating `api`, the new Docker network IP is `172.20.0.9`. `client` still calls `api` at `172.20.0.5` and times out, whereas `nslookup api` returns the new IP. From `client`, new IP:8080 returns 200.

```text
client /etc/hosts:
  172.20.0.5 api

client getent hosts api:
  172.20.0.5

client nslookup api:
  172.20.0.9

docker inspect api:
  IPAddress=172.20.0.9
```

**Inference:** NSS prioritizes `/etc/hosts` per config, while the DNS query returns the new IP. **It is not** necessarily a broken Docker DNS cache; verify the source of `extra_hosts`/static host overrides.

**Remediation:** the owner removes stale mappings from deployment manifests or updates them via managed configuration, avoiding hardcoded ephemeral container IPs. **Control check:** check the actual peer from the application, since the app may use a JVM cache or pool different from `getent`.

## 41. Scenario E — Internal Resolver Works, External DNS Blocked

**Symptom:** Inside a user-defined network, `getent hosts web` returns `172.20.0.5` accurately and internal HTTP returns 200. However, the API container cannot resolve external `auth.company.example`:

```text
/etc/resolv.conf: nameserver 127.0.0.11
lookup web: 172.20.0.5
lookup auth.company.example: timeout / SERVFAIL
host resolver: upstream DNS configured on enterprise interface
firewall flow log: DNS egress to approved resolver denied
```

**Hypothesis:** Docker embedded DNS handles internal names, yet **upstream DNS forwarding** or the egress/resolver path fails. Seeing `127.0.0.11` does not prove upstream DNS is allowed.

**Checks:** actual source namespace, DNS query rcode, upstream resolver selection, network route/firewall, DoH/custom app resolvers, and IPv4/IPv6. Do not manually edit `/etc/resolv.conf` inside a live production container, as Docker may regenerate it and security/network boundaries would shift.

**Handoff:** network/DNS platform owner; do not tweak `-p` or arbitrarily switch to `8.8.8.8` in violation of enterprise DNS policy.

## 42. Scenario F — App Caches Old IP Even Though `getent` Is Right

**Symptom:** After a deployment changes a container's IP, `getent hosts api` inside `client` returns the new IP, yet the Java service still logs timeouts to the old address; restarting the lab test app makes the error vanish.

**Simulated evidence:**

```text
09:00Z old api endpoint=172.20.0.5
09:10Z new api endpoint=172.20.0.9
09:11Z getent api=172.20.0.9
09:12Z client Java pooled socket peer=172.20.0.5
09:12Z request failure=connect timeout / closed pooled socket
```

**Hypothesis:** **application DNS cache/connection pool** holds the stale endpoint. `getent` and the app differ in resolver path/timing. This does not prove DNS returned the wrong IP at 09:12.

**Checks:** client stack/JVM DNS TTL, connection pool age, actual peer IP per attempt, and server drain/readiness/connection-close semantics. Adjust cache/pool/dynamic discovery via the owner rather than restarting all of production as a blunt test; restarting can mask races without fixing root cause.

## 43. Scenario G — App Binds Only Loopback Inside Container

**Symptom:** Inside `web`, `curl localhost:8080/health` returns 200. Container `client` resolves `web` to the right IP, yet `curl web:8080` is refused. Host publish `127.0.0.1:18080→8080` is also refused.

```text
web ss -lnt:
  LISTEN 127.0.0.1:8080

web container IP:
  172.20.0.5

client getent hosts web:
  172.20.0.5
```

**Strong conclusion:** the listener binds only to **the web namespace loopback**, not listening on `eth0`. DNS is working; forwarding to `containerIP` cannot reach a loopback socket.

**Controlled action:** if design requires direct peer access, the owner changes the bind to the appropriate interface and verifies network ACL/TLS/authz. If a proxy in the same namespace listens on another port, publish the proxy listener instead of exposing the internal app.

## 44. Scenario H — Publishing the Wrong Container Port

**Symptom:** Client container `http://api:8080/health` returns 200; host `http://localhost:19090/health` is refused. Inspect:

```text
docker port api:
  80/tcp -> 127.0.0.1:19090

api logs:
  HTTP listener started on 0.0.0.0:8080
api ss -lnt:
  LISTEN 0.0.0.0:8080
```

**Inference:** host 19090 forwards to **container port 80 with no listener**, while the real service listens on 8080. Do not edit `/etc/resolv.conf` or arbitrarily publish host 8080.

**Verification:** test direct `IP:8080` from an allowed peer, inspect exact `.NetworkSettings.Ports` and listener, and note container version/config. The owner updates the mapping to host 19090→container 8080 (if intended by design) via a change rollout, then verifies host-local, internal DNS, and security exposure.

## 45. Scenario I — Dockerfile `EXPOSE` Without Any Host Port Publish

**Symptom:** From container `worker` on the same network, `http://api:80` returns HTTP 200. Host `curl 127.0.0.1:18080` is refused. An operator reads `EXPOSE 80` in the Dockerfile and thinks Docker should automatically open 18080.

```text
docker inspect api:
  ExposedPorts: {"80/tcp": {}}
  NetworkSettings.Ports: {"80/tcp": null}

docker ps PORTS:
  80/tcp
  (no 127.0.0.1:18080->80/tcp mapping)
```

**Conclusion:** the port in the Dockerfile is **metadata**; no host port publishing exists. Internal container-to-container connectivity can still work normally.

**Handling:** first determine whether **host access is actually required**. If the API is internal-only, leaving it unpublished is **secure design**. If host-local access is needed, the owner configures a deployment-managed scoped mapping like `127.0.0.1:18080:80`, rather than reflexively opening an internet-facing port.

## 46. Scenario J — Host-Local Publish Works, External Machine Cannot Connect

**Symptom:** Docker host `curl http://127.0.0.1:18080` returns 200; laptop `http://192.0.2.10:18080` times out, while internal app calls remain OK.

```text
docker port api:
  80/tcp -> 127.0.0.1:18080

Host-local:
  TCP connected, HTTP 200

Remote:
  TCP connect timeout to dockerHostLAN:18080
```

**Inference:** host bind is **loopback-only**, not intended for remote connections. Also, if the Docker host is remote, `localhost` on the laptop is the laptop, not the server.

**Do not change `127.0.0.1` to `0.0.0.0` unilaterally**: that can expose a sensitive API. The owner decides whether public/enterprise ingress is required; if so, design a reverse proxy, TLS/auth, source CIDR/firewall/cloud ACLs, rollback, and verification from an approved remote source. If intended to be host-local only, remote timeout is not a bug.

## 47. Scenario K — Host Port Collision Prevents Container Clean Start

**Symptom:** Compose deploy reports:

```text
Bind for 127.0.0.1:18080 failed:
  port is already allocated
```

Another process or old container already occupies TCP/18080 on the relevant HostIP. `docker ps` shows `api` is not `Up` or lacks the expected mapping.

**Inference:** Docker failed to allocate the host binding; this is not a `127.0.0.11` resolver issue. Running `ss -lnt`/`docker ps` on the **actual Docker host** identifies the port owner under authorization. IPv6 wildcard/IPv4 reuse rules can make port conflicts subtle; avoid looking at just a single line.

**Handling:** the owner resolves the collision via stack port configuration or service lifecycle cleanup **after verifying ownership**. Never kill/stop another container by guesswork; never switch to a random port and publish a public IP unilaterally.

## 48. Scenario L — TCP Published While Client Sends UDP

**Symptom:** A DNS service inside a container listens on UDP/53; host mapping shows `1053:53/tcp`. A host client sends UDP DNS to host port 1053 and times out, whereas a TCP test can connect.

```json
{
  "53/tcp": [
    { "HostIp": "127.0.0.1", "HostPort": "1053" }
  ],
  "53/udp": null
}
```

**Inference:** Publishing **TCP** does not open **UDP**. DNS normally uses UDP and may fall back to TCP depending on responses/transport; QUIC and other UDP applications have distinct requirements.

**Verification:** inspect protocol-specific bindings, separate UDP/53 vs TCP/53 listeners/packet captures, and app config. If the owner confirms host UDP access is required, configure a `.../udp` mapping with appropriate source ACLs; do not expose both TCP/UDP/53 publicly by default.

## 49. Scenario M — Docker CLI on Laptop, Daemon on Remote Server

**Symptom:** `docker inspect web` on the laptop shows container IP `172.20.0.5` and mapping `127.0.0.1:18080:80`. The laptop calls `http://127.0.0.1:18080` and fails; the engineer assumes Docker NAT is broken.

```text
Docker CLI host: laptop
Docker context endpoint: remote-linux-daemon
Container IP: 172.20.0.5 (on remote Docker host)
Host published: 127.0.0.1:18080 (on remote Docker host)
```

**Inference:** The mapping's host loopback belongs to the **remote Docker server**, not the laptop. Container IPs on the remote bridge are also not automatically routable from the laptop.

**Checks:** inspect `docker context ls`/redacted daemon endpoint, sign into the authorized Docker host to run a host-local probe, or use an approved tunnel/authenticated reverse proxy path. Do not change HostIp to public just for a laptop browser when host-local scope is intentional. Docker Desktop/WSL2 have separate VM forwarding layers requiring version-specific platform docs/runbooks.

## 50. Scenario N — IP Returns 200, Name Returns HTTP 404 Due to Virtual Host

**Symptom:** Inside `client`, `curl http://172.20.0.5:80/` returns a default 200 welcome page. `getent hosts web.internal.example` returns the same IP, yet `curl http://web.internal.example/` returns 404.

```text
Client resolved IP (both requests): 172.20.0.5
TCP established: yes
HTTP Host for IP URL: 172.20.0.5
HTTP Host for DNS URL: web.internal.example
Reverse proxy vhost table: no route for web.internal.example
```

**Inference:** DNS and TCP **both work**; the fault lies in **HTTP Host-based routing**. Under HTTPS, SNI/cert SAN add another layer; an IP URL requires distinct testing so verification is not bypassed.

**Checks:** HTTP access logs, route/vhost config, Host header; with TLS, check exact URL hostname, SNI, and leaf SAN/trust chain. The action is for the owner to fix the virtual-host route or endpoint contract name, not randomly modify Docker embedded DNS/host publishing.

## 51. Scenario O — IPv4 Works, IPv6 and Published HostIp Differ

**Symptom:** From the host, `curl -4 http://localhost:18080` succeeds, while `curl -6 http://localhost:18080` is refused. From the client container, `web` resolves/connects via IPv4 and works; another app prefers IPv6 and becomes slow/fails.

```text
Published binding:
  HostIp=127.0.0.1, HostPort=18080
  no confirmed ::1 binding

App inside container:
  LISTEN 0.0.0.0:80
  no observed [::]:80 listener

Client dual-stack:
  retries/fallback may occur
```

**Inference:** IPv4/IPv6 mismatch. `localhost` can resolve to both `127.0.0.1` and `::1`, and client/address family selection differs. Do not blame Docker DNS for an IPv6 failure when the target is not configured for IPv6 by contract.

**Checks:** resolved A/AAAA, HostIp bindings, listener address families, per-family routes/ACLs, and same-source `curl -4`/`-6` in an authorized environment. If dual-stack is required, the owner adds IPv6 publishing/listening per security baseline; do not enable global `::` casually.

## 52. Scenario P — Port Published Yet Firewall/Return Path Blocks Remote Source

**Symptom:** A service on the Docker host binds `0.0.0.0:18443→443/tcp` under an approved change; host-local HTTPS with proper hostname/SNI is OK, while a remote client at an allowed site times out:

```text
Host-local:
  HostIP 127.0.0.1:18443 → TLS verified, HTTP 200

Remote site-A:
  DNS resolves docker-host.internal.example → 192.0.2.10
  SYN sent to 192.0.2.10:18443
  client has no SYN-ACK
Host ingress capture:
  SYN observed
Host forwarded/container-side capture:
  no matching SYN observed during bounded window
Firewall flow log:
  one matching policy drop on ingress/forwarding path
```

**Inference:** evidence shows packets reaching the host yet not reaching the container during the capture window, pointing primarily toward **host forwarding/firewall/security group/NAT policy**. Still check interface/filter/capture drops and NAT tuple transformations; absence alone is not proof. Also inspect return routing/conntrack if SYN actually reached the container while SYN-ACK was lost.

**Action:** the firewall/network owner checks the rule ID, matching flow tuple/epoch, and adjusts the **exact CIDR/port/path** per approval if remote access is permitted; never flush Docker chains, disable the firewall, or add wildcard accept-all rules.

### 52.1. Summary of All 16 Scenarios A–P

| Case | Symptom | Primary isolation point |
| --- | --- | --- |
| A | IP OK, name fails across different networks | Docker DNS scope/network membership |
| B | Default bridge IP OK, name fails | Missing user-defined service discovery |
| C | Separate Compose projects | Project-isolated DNS scope |
| D | `getent` wrong, `nslookup` right | Stale `/etc/hosts`/NSS override |
| E | Docker service name OK, external DNS fails | Embedded DNS upstream/egress |
| F | App uses stale IP after recreate | App DNS cache/connection pooling |
| G | Container localhost OK, peer refused | Listener bound to loopback only |
| H | Internal :8080 OK, host publish refused | Wrong `containerPort` mapping |
| I | `EXPOSE` exists yet unpublished | Missing host port mapping / intended isolation |
| J | Host-local OK, remote fails | Loopback-only HostIp / security design |
| K | `port is already allocated` | Host port collision |
| L | UDP client fails against TCP mapping | Transport-specific publish |
| M | Docker daemon on remote host | Host/daemon namespace confusion |
| N | IP 200, name 404 | HTTP Host/SNI virtual-host routing |
| O | IPv4 OK, IPv6 fails | Family-specific bind/publish/route |
| P | Host-local OK, remote SYN dropped | Host ingress/forward firewall/return path |

**General pattern:** Only prioritize DNS when you prove the **name fails to resolve or resolves wrongly** from the actual caller. Only prioritize port publishing/NAT when the container listener and internal path are healthy while the **host mapping or external path** fails to meet requirements. Otherwise inspect TCP/TLS/HTTP or resource/readiness rather than “changing both DNS and firewall.”

## 53. Capstone Lab: Container Reachable by IP with Wrong DNS or Publish

### 53.1. Objectives, Scope, and Safety Conditions

**All steps below must be practiced only on the learner's own Docker Engine/Compose LAB or an environment designated by the owner.** Never apply `docker compose up`, `network connect`, port publishing, restarts/recreates, or app bind edits to production just to reproduce an error.

Lab objectives:

1. Distinguish **DNS name resolution**, **container TCP listener**, **Docker publish**, and **remote reachability** using independent checks.
2. Record run ID, caller namespace, network ID, source/destination IP, URL Host/SNI, and UTC timestamps.
3. Prove the exact meaning of `web:80` from a container and `127.0.0.1:18080` from the host.
4. Read `docker inspect`/`docker port`, distinguishing `EXPOSE`, internal port, and host mapped port.
5. Solve four distinct fault datasets without guesswork restarts.
6. Propose a minimal change sufficient to resolve the cause, complete with **security negative checks** and cleanup.

### 53.2. Lab Topology

```mermaid
flowchart LR
    C["client<br/>busybox<br/>app_net"] -->|"web:80<br/>embedded DNS"| W["web<br/>nginx port 80<br/>app_net"]
    H["Docker host<br/>127.0.0.1:18080"] -->|"published TCP/80"| W
    R["Remote machine<br/>not authorized by default"] -. "should not access loopback-only publish" .-> H
```

Choose a **dedicated lab project name** to avoid colliding with real containers/networks. To avoid global configuration, Compose uses a project-managed network and loopback-only publishing. The sample Nginx web service uses plaintext HTTP and is not a pattern for deploying sensitive public apps.

### 53.3. Example Compose YAML

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - app_net

  client:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
```

If the image tag, proxy, Docker Compose version, or port 18080 conflicts, **stop and ask the lab owner** rather than stopping another process yourself. Do not attach persistent volumes or bind-mount the Docker socket for this lab.

### 53.4. Baseline Launch in an Isolated Lab

The commands below are **examples for the learner to run intentionally in an authorized lab**, not against live production workers:

```bash
# Inside a lab directory containing only the compose.yaml above, not a production stack.
docker compose -p netdiag-lab config
docker compose -p netdiag-lab up -d
docker compose -p netdiag-lab ps

# Just a few read-only verification calls, without heavy traffic volume.
docker compose -p netdiag-lab exec client nslookup web
docker compose -p netdiag-lab exec client wget -qO- http://web:80/

# On the actual Docker host when published to IPv4 localhost:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -sS -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  http://127.0.0.1:18080/
```

**Expected outcome** under standard Linux Engine/Compose networking: `web` resolves from `client`, `web:80` returns the Nginx page, and host GET to `127.0.0.1:18080` returns HTTP 200. Learners are not expected to connect externally; with loopback HostIP, remote reachability is **not a PASS condition**.

### 53.5. Snapshot Verifying Network and Mapping

```bash
# Project-generated container names may vary; fetch IDs via Compose.
docker compose -p netdiag-lab ps -q web
docker compose -p netdiag-lab ps -q client

# Example: replace <ID> with actual lab IDs.
docker inspect <web-container-id> --format '{{json .NetworkSettings.Networks}}'
docker inspect <client-container-id> --format '{{json .NetworkSettings.Networks}}'
docker inspect <web-container-id> --format '{{json .NetworkSettings.Ports}}'
docker port <web-container-id>
```

Gather IPs/aliases from **actual runtime values** rather than hardcoding `172.20.0.5` as proof. If Docker Desktop uses a VM, test host `127.0.0.1` from the OS running Desktop through port forwarding; record Docker version and platform when differing from Linux Engine.

### 53.6. Standard Result Matrix: Do Not Mix Source and Destination

| Test | Source | Name/URL | Verified stage | Expectation |
| --- | --- | --- | --- | --- |
| T1 | `client` container | `getent/nslookup web` | Service discovery in `app_net` | Usable IP/answer |
| T2 | `client` container | `http://web:80/` | DNS + container TCP/HTTP | HTTP 200 |
| T3 | `client` container | `http://web:18080/` | Intentional wrong internal port | Usually refused |
| T4 | Docker host | `http://127.0.0.1:18080/` | Host publish mapping | HTTP 200 |
| T5 | Docker host | `http://web:80/` | Host resolver outside Docker DNS | Lookup may fail |
| T6 | Remote machine | `hostLAN:18080` | Remote access | **Not expected** for loopback-only |
| T7 | Docker host | `docker port web` | HostIP/HostPort/ContainerPort | `127.0.0.1:18080→80/tcp` |
| T8 | `client` | `/etc/resolv.conf` | Embedded DNS config | May show `127.0.0.11` |

Do not label T3, T5, or T6 “Docker broken”: they are **expected negative tests** by design. Record actual errors per version/network architecture.

### 53.7. Dataset A — Wrong DNS Scope, IP Occasionally Reachable

```text
RUN=LAB-A
client NetworkID: 2b...a / network=client_net
web NetworkID:    7f...9 / network=web_net
client getent hosts web: no result
client curl http://172.20.0.5:80/: HTTP 200 via approved inter-network route
host docker port web: 80/tcp -> 127.0.0.1:18080
host curl localhost:18080: HTTP 200
```

**Question:** does a working published port negate the DNS failure? **Answer:** no. Host publishing can be healthy while the container resolver has no `web` alias due to differing network scope. Why does IP work? The simulated data includes an authorized inter-network route/ACL for direct IP. Inspect shared network IDs, service aliases, and caller context rather than using `-p` to “fix” a container name.

**Conclusion:** primary fault is **service discovery scope**, with high confidence once effective network membership/aliases are verified.

### 53.8. Dataset B — DNS Accurate, Listener Only on Loopback

```text
RUN=LAB-B
client getent hosts web: 172.20.0.5
web IP: 172.20.0.5
web ss -lnt: LISTEN 127.0.0.1:8080
web curl 127.0.0.1:8080: HTTP 200
client curl web:8080: Connection refused
host port: 18080 -> container 8080/tcp
host curl localhost:18080: Connection refused
```

**Answer:** Docker DNS returned the right IP. The server binds solely to the web namespace loopback; host publishing cannot reach a loopback listener. If the app has no internal reverse proxy, the owner evaluates binding the appropriate interface while keeping isolation/TLS/auth. If `web` expects another proxy fronting port 80, host publishing must point to that proxy service; there is **not yet enough** basis to demand `0.0.0.0` binding across every design.

### 53.9. Dataset C — Wrong Target Container Port Published

```text
RUN=LAB-C
client getent hosts api: 172.20.0.9
client curl api:8080/health: HTTP 200
api ss -lnt: LISTEN 0.0.0.0:8080
docker port api: 80/tcp -> 127.0.0.1:19090
host curl localhost:19090/health: Connection refused
api image metadata: EXPOSE 80
```

**Answer:** the app listens on 8080 yet the publish mapping forwards to 80; `EXPOSE 80` is stale metadata that does not reflect the runtime listener. **Published containerPort configuration error**, not DNS. Cross-check startup logs and app config rather than blindly switching HostPort to 8080. The owner updates the mapping 19090→8080 via change control, then checks internal `api:8080`, host `localhost:19090`, and negative remote exposure.

### 53.10. Dataset D — Host-Local Healthy, Remote Unauthorized

```text
RUN=LAB-D
docker port web: 80/tcp -> 127.0.0.1:18080
host curl 127.0.0.1:18080: HTTP 200
laptop curl 127.0.0.1:18080: Connection refused (laptop itself)
laptop curl docker-host-LAN:18080: timeout
Policy: web test endpoint is host-local only
```

**Answer:** no incident exists if policy intends host-local only. The remote laptop's `localhost` is the laptop itself, and HostIP publish is not LAN. **Do not switch to wildcard bind/disable firewall** just to make T6 pass. If the business requires remote access, a new ingress/TLS/authz/approved-CIDR architecture is needed; that is a separate scoped change.

### 53.11. Dataset E — DNS/TCP Healthy Yet HTTP Host Incorrect

```text
RUN=LAB-E
getent hosts web.internal.example: 172.20.0.5
curl http://172.20.0.5:80/: HTTP 200 (default vhost)
curl http://web.internal.example:80/: HTTP 404
both remote_ip: 172.20.0.5
both TCP connections: established
reverse proxy log: no route for Host web.internal.example
```

**Answer:** **do not alter Docker DNS or publishing**. Both URLs reach the identical IP and port; they differ in HTTP `Host`, so vhost/router policy has no matching route. The application gateway owner adjusts the host mapping per the service contract. With HTTPS, add TLS SNI/SAN/trust checks; never bypass TLS with `-k`.

### 53.12. Learner Submission Worksheet

```text
RUN_ID / UTC window / Docker version / platform:
Docker daemon host and CLI location/context:
Client container ID, image revision, network namespace:
Server container ID, image revision, effective networks:
Expected service DNS name/alias, actual NSS and DNS answers:
Source network IP/family, actual peer IP and listener:
URL scheme, Host, SNI (if TLS), expected application path:
Dockerfile EXPOSE vs actual application listener port:
Server bind address (127.0.0.1 / 0.0.0.0 / :: / specific IP):
Publish mapping HostIp:HostPort:ContainerPort/protocol:
Client to IP test: exact command/result/time:
Client to name test: exact command/result/time:
Host-local published port test result:
Remote test required by policy? If yes, approved source/path:
DNS vs TCP vs TLS vs HTTP last known successful stage:
Evidence: docker inspect/port/logs/ss/packet counters:
Observations vs hypotheses vs unknowns:
Smallest proposed change, owner, security impact and rollback:
Post-change positive and negative validations:
Cleanup/retention of test artifacts:
```

### 53.13. Ending the Lab and Safe Cleanup

Only remove resources **created by the lab itself** and verify the Compose project `netdiag-lab` targets the intended Docker daemon/context:

```bash
# Lab only: verify context/project and target resources first.
docker context ls
docker compose -p netdiag-lab ps

# Stop only the lab project you created.
docker compose -p netdiag-lab down
```

**Do not add `-v`** unless requested since it can delete data volumes; never run `docker system prune` or `docker network prune` as a “quick cleanup” because they impact unrelated workloads. Stopping lab containers can also remove logs/traces, so save authorized evidence before cleanup.

### 53.14. Lab PASS Criteria

A submission passes when:

1. It accurately distinguishes **in-container service name** from **published host port**.
2. Every test lists source, network ID, actual IP/port, and actual response/error.
3. It neither calls `127.0.0.11` external DNS nor treats `EXPOSE` as publishing.
4. It verifies the listener binds in the right namespace, right `containerPort`, and right protocol.
5. When IP succeeds yet name fails, it inspects lookup/aliases/Host/SNI before touching NAT.
6. When intra-network succeeds yet host-local fails, it inspects mapping/HostIP/daemon and listener before modifying DNS.
7. When remote fails under a host-only policy, it recognizes the expected negative outcome.
8. It clearly states missing evidence and owners without restarting/recreating “just to try.”
9. It avoids opening wildcard ports, disabling firewalls, or bypassing TLS verification without approval.
10. It verifies internal DNS, properly scoped host publishing, HTTP application outcome, and absence of unintended port exposure afterwards.

## 54. Self-Check Exercises with Answers

### Exercise 1 — Container A reaches B's IP yet fails to resolve B's name; fix `-p` right away?

**Answer:** no. `-p` publishes a container port to the host and does not register inter-container DNS service names. Check source A, shared user-defined network, aliases, `/etc/hosts`, actual lookup, and app cache.

### Exercise 2 — Why is `localhost` inside a container not the Docker host?

**Answer:** every standard bridge container has its own network namespace and loopback. `127.0.0.1`/`::1` points to the caller's own namespace. `--network host` is a platform-dependent exception.

### Exercise 3 — What does `0.0.0.0:8080` inside container `ss` mean?

**Answer:** the listener binds across all IPv4 local interfaces **inside the container namespace**; it does not automatically expose TCP/8080 on the Docker host or the Internet. Network reachability/publish/security policy are still separate.

### Exercise 4 — App listens on `127.0.0.1:8080`, peer calls `containerIP:8080` and gets refused

**Answer:** likely the listener binds loopback only; inspect server `ss`/logs and network architecture. Only change the bind address if peers are authorized to connect, without skipping ACL/TLS/auth.

### Exercise 5 — Does Dockerfile `EXPOSE 80` create a host port?

**Answer:** no. `EXPOSE` is metadata/documentation; host publishing requires `-p`/Compose `ports`, or `-P` when exposed ports are declared.

### Exercise 6 — What does `-P` do?

**Answer:** publishes declared exposed container ports to Docker-assigned host ports per configuration. Use `docker port` to determine the actual `HostPort`; do not guess it matches the container port.

### Exercise 7 — Meaning of `-p 127.0.0.1:18080:80/tcp`?

**Answer:** Docker host IPv4 loopback TCP/18080 forwards to TCP/80 inside the container. Client containers on the same network normally call `web:80`, not `web:18080`.

### Exercise 8 — Is a Compose container calling service `api` via its host port right?

**Answer:** usually wrong. Services on the same Compose network call `api:<containerPort>`; host ports are for host/remote access per published HostIP.

### Exercise 9 — Host cannot resolve service name `api` yet peer container can

**Answer:** completely normal under DNS scoping. Docker embedded DNS serves containers on relevant networks; host resolvers do not automatically learn Compose service names.

### Exercise 10 — Is `127.0.0.11` a public DNS server?

**Answer:** no. It is typically Docker's embedded resolver inside a user-defined network container; external queries may forward to upstream DNS per config. Do not treat pinging `127.0.0.11` as availability proof.

### Exercise 11 — Does default `bridge` provide automatic service-name DNS like a user-defined bridge?

**Answer:** do not assume so; user-defined bridges provide Docker embedded DNS/container names/aliases. Default bridge legacy discovery behaves differently; check the actual driver and config.

### Exercise 12 — Two Compose projects share service names on the same Docker host

**Answer:** project networks are isolated by default. Service names from project A do not automatically appear in project B's DNS scope. Inspect network IDs/attachments and design a shared network if owner-approved.

### Exercise 13 — `docker network inspect` shows client and server on different networks

**Answer:** prioritize service discovery/network membership. An IP route may still exist via custom rules, yet automatic per-network DNS aliases do not apply across networks.

### Exercise 14 — `getent hosts api` returns old IP, `nslookup api` returns new IP

**Answer:** check `/etc/hosts`, NSS order, `extra_hosts`, and app cache. `getent` and `nslookup` measure different resolver paths; do not assume Docker embedded DNS returned the old IP.

### Exercise 15 — `getent` shows new IP yet Java still sends requests to old IP

**Answer:** likely Java DNS cache, connection pool/keepalive, or app-level address registry. Record the actual connection peer, JVM/client config, and timestamps; do not flush production DNS casually.

### Exercise 16 — Container service `api` has multiple replicas/IPs

**Answer:** IPs can change on recreate/scale; inspect service discovery/aliases/endpoint selection and app retries. Never hardcode a single container IP long-term or assume one IP represents all replicas.

### Exercise 17 — `docker ps` reports `Up`; does that prove HTTP is ready?

**Answer:** no. A running process differs from listener/health/readiness. Check `docker inspect .State.Health` if present, logs, and actual TCP/HTTP contract tests.

### Exercise 18 — `docker port api` shows `80/tcp→127.0.0.1:19090`, app listens on 8080

**Answer:** wrong target container port in mapping. `api` DNS may be completely healthy; the owner fixes the mapping to the port the app actually listens on and checks security/exposure.

### Exercise 19 — `docker inspect Ports` shows `"80/tcp": null`

**Answer:** there is no `HostPort` mapping for `80/tcp` in this object. The image may expose the port without publishing it; do not conclude the process is not listening on port 80.

### Exercise 20 — Internal container HTTP returns 200, host `localhost:18080` refused

**Answer:** inspect HostIP/hostPort/containerPort/protocol, Docker daemon host, container listener bind, publish state, port conflicts, and host firewall/NAT. Do not jump immediately to editing DNS.

### Exercise 21 — Host `localhost:18080` OK, laptop `localhost:18080` fails

**Answer:** every host has its own loopback; the laptop is calling the laptop itself. Valid remote access needs host LAN/DNS and an approved ingress design, not a wildcard port by default.

### Exercise 22 — Does publishing `127.0.0.1:18080` guarantee remote clients can never enter?

**Answer:** host-loopback binding primarily targets host-local access; still verify Docker/daemon version and firewall, as historical caveats exist. Do not treat it as the sole security control for sensitive services.

### Exercise 23 — Host port 18080 is already taken by another process

**Answer:** Docker may fail to bind with `port is already allocated`. Check host `ss` and publishing containers; the owner resolves the conflict rather than killing someone else's process or exposing a random public port.

### Exercise 24 — TCP/53 published while client sends DNS over UDP

**Answer:** publishing TCP does not open UDP. Inspect `53/tcp` and `53/udp` separately; configure matching protocol mappings only if approved.

### Exercise 25 — Plain HTTP URL sent to HTTPS listener returns protocol error

**Answer:** check URL scheme and TLS/plaintext listener; TCP connect OK does not mean HTTP/TLS protocols align. Never disable cert verification to force a pass.

### Exercise 26 — IP URL returns HTTP 200 yet DNS URL returns 404 on same peer IP

**Answer:** likely HTTP Host-based routing/vhost differences. DNS and TCP may be healthy; check Host header, virtual host config, and HTTP logs.

### Exercise 27 — HTTPS by IP fails certificate while hostname succeeds

**Answer:** certificate SAN/SNI/hostname verification requires the proper name; do not blame DNS or use `-k` as a workaround. Use the real hostname or controlled `curl --resolve` keeping SNI/validation in labs.

### Exercise 28 — What is `curl --resolve name:443:IP` used for?

**Answer:** overrides address resolution for `curl` alone while preserving the URL hostname so TLS SNI and hostname validation work properly. It does not change real DNS or Java app cache, and still needs a valid CA chain.

### Exercise 29 — Can Docker Desktop call a container bridge IP directly from the host OS?

**Answer:** do not assume so. The bridge lives inside the Linux VM/backend with separate port forwarding; verify per Docker Desktop/version. Host→published port is usually the intended API, not host OS routing into the container subnet.

### Exercise 30 — Laptop Docker CLI controls a remote daemon; where is `localhost`?

**Answer:** with `docker -p 127.0.0.1:18080:80`, the host-local binding belongs to the **remote daemon host**, not the laptop running the CLI. Test from the proper Docker context/host.

### Exercise 31 — Container calls `host.docker.internal` and Linux Engine fails to resolve it

**Answer:** it is not universally enabled by default on all engines. Docker Desktop commonly provides it; Linux Engine may support `host-gateway` mapping on compatible versions with approval. Check host service bind/route/policy.

### Exercise 32 — IPv4 `curl -4` OK, IPv6 `curl -6` refused

**Answer:** verify IPv6 contract, AAAA, `[::]` listeners, HostIP `::1`/`127.0.0.1` publish, route/ACL, and dual-stack behavior. Do not disable IPv6 across production by guesswork.

### Exercise 33 — Why doesn't `ss -lnt` on the host always provide full proof of publishing?

**Answer:** Docker publishing may be implemented by NAT/forwarding rules, a userland proxy, or Desktop/VM backends; seeing no host listener in `ss` does not prove a port is unpublished. Check inspect/`docker port` and an actual TCP test.

### Exercise 34 — No DNS queries observed on host `eth0`

**Answer:** Docker embedded DNS can use container loopback `127.0.0.11`, cache, or another interface. Check the right netns/capture point and DNS/tool semantics before claiming DNS was never sent.

### Exercise 35 — TCP SYN seen on host yet missing at container

**Answer:** could be host firewall/NAT/forwarding, wrong capture point/filter, altered DNAT tuple, or collector drops. Correlate two-point captures/flow logs and counter epochs without flushing the firewall.

### Exercise 36 — Increasing `tcpdump dropped by kernel` means WAN packet loss?

**Answer:** not necessarily. It usually reflects capture-subsystem drops. Narrow scope/overhead and cross-check independent packet evidence at both ends.

### Exercise 37 — `docker exec web curl localhost:8080` OK, peer refused

**Answer:** check `web` loopback binding, port/sidecar proxy, and namespace. Do not assume peer DNS failed if the peer resolved the right IP and got TCP RST.

### Exercise 38 — When should a service be exposed remotely on the host?

**Answer:** only with clear product/policy requirement, ingress TLS/auth/source controls, security review, published HostIP, firewall/route, and rollback. If host-only by design, remote failure is expected.

### Exercise 39 — After fixing a port mapping, is one host HTTP 200 enough?

**Answer:** no. Verify internal service-name DNS/port, selected backend, HTTPS/mTLS/Host, IPv4/IPv6 as required, remote exposure stays within scope, app logs, and connection behavior after recreate.

### Exercise 40 — Write a conclusion when lacking permission to read firewall rules

**Answer:** “Verified intra-network DNS→TCP and host-local published mapping; remote SYN arrived at host yet was not seen forwarded to container in bounded capture. Specific firewall rule unconfirmed due to missing permissions. Requesting network/security owner to inspect matching flow logs/rule counters by 5-tuple/time; do not disable the firewall.” State limitations rather than claiming absolute cause.

## 55. Frequently Asked Questions in Container Networking Operations

### 55.1. Should I start with `docker network inspect` or `docker port`?

It depends on the **symptom**. When a container calling `web` by name fails to resolve it, prioritize **caller DNS context/network membership/aliases**. When internal container IP/port works yet host-local port fails, prioritize `docker port`, actual server listener, and host/daemon path. Never begin with rule changes merely because you see the word “network.”

### 55.2. Why is the IP reachable while the name fails?

The caller may not share a user-defined Docker network, an alias may be unregistered, default bridge may be in use, Compose projects may be isolated, `/etc/hosts` may be stale, external DNS forwarding may fail, or an app cache/connection pool may hold an old IP. Also, the name may resolve to the **right IP** yet send a different HTTP Host/SNI, triggering an app-level error.

### 55.3. Does seeing `127.0.0.11` mean Docker DNS is healthy?

No. It is simply the container's embedded DNS resolver address; it does not prove the forwarder/upstream DNS works or that every alias exists. Check actual query answers/timeouts and network scope; if the app uses cached addresses, inspect the actual peer too.

### 55.4. Why does `docker run -p 8080:80` still fail to serve HTTP?

The app might not listen on port 80, might bind only `127.0.0.1` inside the container, image/config might override the port, the app might not be ready yet, or there could be a host port conflict, host forwarding/firewall block, Docker Desktop forwarding issue, or HTTP/TLS scheme mismatch. Publishing does not start a process listener.

### 55.5. Do microservices need published host ports to call each other?

Usually **no** if both services share a Docker network and use the right container port, discovery, and network policy. Host port publishing is for **host or remote** access into a container, not a prerequisite for service-to-service communication. Opening extra ports enlarges the attack surface.

### 55.6. Should I change `0.0.0.0` to fix it right away?

Not yet. Clarify whether `0.0.0.0` refers to the **host binding** or the **in-container app binding**. In-container bind on any IPv4 may be required for peers, whereas host `0.0.0.0:HostPort` may expose the port across all interfaces. Both require appropriate scope/security approval.

### 55.7. Why do Compose service names work in one project but not another?

Each project gets its own default network; service DNS aliases are scoped to networks shared by service and client. Use a shared network/gateway only per approved architecture rather than dumping every project onto one network for “easy DNS.”

### 55.8. Should I call `web:80` or `web:18080`?

If `web` listens on container port 80 and `18080` is the published HostPort, internal callers normally call `web:80`. Call `web:18080` only if the **application itself listens on 18080 inside the container** or a specific proxy sits on that port.

### 55.9. Is `EXPOSE` a firewall allow rule?

No. `EXPOSE` is metadata; it creates neither a listener nor a host firewall rule. Network connectivity still depends on the Docker driver, shared networks, actual listening process, and security controls.

### 55.10. Why won't Docker Desktop let the host call a `172.x` container IP?

Because the bridge usually lives inside the Linux VM/daemon backend. The host OS may lack routes to that subnet, while Docker Desktop maintains separate port forwarding. Distinguish the **Docker host Linux VM**, the host OS running Desktop, and remote machines.

### 55.11. Does `--network host` solve DNS/publishing?

Do not use it as a workaround. Host networking alters namespaces, isolation, port collisions, and security models, and `-p` may be ignored. A Docker network alias issue should be solved through proper service discovery/architecture rather than swapping network modes blindly.

### 55.12. `getent` returns the right IP yet `curl` gets 404

DNS and TCP may both be healthy while HTTP virtual host/Host header/path is wrong or a proxy returns 404. Compare actual peer, HTTP response origin, Host/SNI, and access logs; do not touch DNS once resolution is proven correct.

### 55.13. Does Docker's resolver always run at `127.0.0.11`?

In user-defined networks on Docker Engine that address is common, yet network drivers, daemons, platforms, and client configs vary. Do not hardcode `127.0.0.11` in applications or assume it is reachable from the host.

### 55.14. Can I test a port with `ping`?

No. `ping` uses ICMP and does not check TCP listeners, TLS certificates, or HTTP routing. A host can drop ICMP while serving TCP/443 fine, or respond to ping while the HTTP app refuses connections. Match your probe to the transport and endpoint.

### 55.15. When is `tcpdump` needed?

When caller/peer, DNS/port/listener have been checked and it is still unclear where packets stop, or when cross-checking firewall/NAT/return routes. Bound the capture by duration/packet count on the exact namespace/interface; never capture full payloads/credentials or run unbounded monitoring.

### 55.16. Does a test from my laptop represent a test from a container?

Not necessarily. A laptop has different resolvers, routes, proxies, CA stores, IPv4/IPv6 policies, and Docker context. To test Docker service DNS, run probes from the **actual client container** or an equivalent lab source; note differences if only host tests exist.

### 55.17. Should I restart Docker when a name fails to resolve?

Not as a first step. Restarting the daemon disrupts multiple containers and wipes evidence. Check network membership, effective aliases, `/etc/hosts`, resolver responses, and app caches first. If a real daemon bug appears, hand off to the platform owner with change/rollback plans.

### 55.18. When can we conclude it is fixed?

When tests from the **actual caller** resolve the name to the intended endpoint, the TCP/TLS/HTTP contract succeeds, host publishing works **strictly within the approved HostIP/HostPort scope** if needed, and negative security checks still hold. If only one container was smoke-tested, document the source/network/platform/time limitations.

## 56. Investigation and Handoff Report Template

A good engineering report never stops at “Docker DNS failed”—it states the **last successful observation point**, failure evidence, and the minimal change requiring owner confirmation.

```text
INCIDENT_ID / RUN_ID / UTC WINDOW:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Reported symptom and affected applications/users:
Exact caller container/process and client network namespace:
Docker daemon host/context, engine/version/platform:
Docker Compose project/network driver if applicable:
Server container ID/name/image/config revision:
Target logical DNS name/URL, scheme, port, path:
Source resolver (/etc/hosts, resolv.conf, NSS, app cache):
NSS/DNS query result, rcode, answer, expected alias:
Client effective networks and network IDs:
Server effective networks, IPs, aliases, gateway:
Actual remote IP of failed and successful attempts:
Container listener bind IP/port/protocol (ss/log evidence):
Docker EXPOSE metadata vs actual listener:
Host publishing HostIp:HostPort:ContainerPort/protocol:
Test A: same-container loopback result:
Test B: peer container to server IP:containerPort result:
Test C: peer container to name:containerPort result:
Test D: host-local HostIp:HostPort result:
Test E: approved remote source to Docker host result:
HTTP Host and HTTPS SNI, cert validation if relevant:
Proxy/service mesh/ingress origin and upstream host:
DNS → TCP → TLS → HTTP first failing stage:
Firewall/NAT/route flow logs and capture scope:
Attempt timestamps, TTL/cache/recreate event timeline:
Observed facts / hypotheses / counterexamples:
Missing data/permissions and confidence level:
Proposed minimal remediation and owning team:
Security exposure, approval/change ID and rollback:
Post-change positive checks and negative security checks:
Cleanup and data retention:
```

### 56.1. Good Conclusion Example: Name Fails Across Separate Compose Networks

> “At `2026-12-08T09:15:00Z`, the client container in project `worker-b` called `http://api:8080/health` and received a name lookup error. `getent hosts api` inside the exact client returned no result; `/etc/resolv.conf` uses Docker embedded resolver. `docker inspect` shows `client` attached to `worker-b_default` and `api` attached to `shop-a_default`, with **no shared network/alias**. A custom routed IP path to `api` occasionally returns HTTP 200 and the host published port works too, neither of which creates a DNS alias inside the client's network. Strongly supported hypothesis: service discovery scope differs from expected architecture. Recommend the platform owner confirm cross-project connectivity needs and implement an approved shared network/service gateway rather than exposing DB/API ports on all interfaces. Post-change, re-verify service-name lookup, container TCP/HTTP, unchanged host publishing, and tenant isolation.”

### 56.2. Good Conclusion Example: Wrong Published Port

> “Server app logs and `ss` show `0.0.0.0:8080`; a client on the same network reaches `api:8080` with HTTP 200. Docker inspect shows HostPort 19090 forwarded to **container TCP/80**, where no listener exists. Consequently, host-local `127.0.0.1:19090` is refused while intra-network DNS is healthy. Recommend the owner update the mapping to container TCP/8080 under change control. Verify host-local HTTP, internal alias, and security-negative remote access afterwards. No need to alter resolvers or disable the firewall.”

### 56.3. Inadequate Conclusion Example

> “IP works, DNS failed. Turn on `--network host`, `-p 0.0.0.0:80:80`, turn off the firewall, then restart Docker.”

Wrong because it failed to identify the **caller**, network driver/aliases, container listener, host mapping, app routing, and policy. Those changes can expose ports and disrupt services without solving DNS, Host header, or wrong port mapping issues.

### 56.4. Boundary-Based Owner Handoff

| Evidenced fault boundary | Owner | Data to hand off |
| --- | --- | --- |
| Embedded DNS/alias/network scope | Docker/Compose platform | Client/server network IDs, effective aliases, getent/NS results |
| Stale hosts/NSS/cache | App/platform | `/etc/hosts`, app DNS cache/peer IP, recreate timeline |
| App listener bind/port | Application owner | Logs, actual listener IP:port, runtime config |
| Docker HostPort publish | Deployment/platform | `docker port`, `NetworkSettings.Ports`, expected mapping |
| Host port collision | Host platform | Host listener/process owner, mapping, and error event |
| Host firewall/NAT/ACL | Network security | Source/dest tuple, interface, HostIP, forward rules, capture |
| Docker Desktop/rootless/remote | Container platform | Docker context/version, VM forwarding path |
| TLS SNI/cert/HTTP Host | API gateway/PKI | Host/SNI/SAN, upstream route, and TLS validation logs |
| IPv4/IPv6 family mismatch | Network/platform | A/AAAA, listener families, publish bindings, family route |
| Readiness/deploy/recreate race | App release/SRE | Health, restarts, Endpoint/alias timelines, new connections |

If you lack permission to read a data source, record **unknown** and ask the appropriate owner for redacted evidence. Never escalate privileges yourself or open the Docker socket just to complete a checklist.

## 57. Closing Checklist: DNS and Published Port Isolated at the Right Layer

A **“container reachable by IP with broken DNS or published port”** scenario should only be closed when:

1. **Exact caller identified:** which container/client, namespace, Docker daemon/context, and source node/host; never substitute a laptop for the client container without noting differences.
2. **Exact target defined:** hostname, HTTP/HTTPS scheme, Host/SNI, path, container port, and host published port; never mix URLs with different semantics.
3. **Verbatim errors with timestamps collected:** name lookup error, refused, timeout, TLS alert, HTTP 404/502/503—never lump everything together as “network broken.”
4. **Network driver/topology verified:** default bridge, user-defined bridge, Compose project, overlay, host, Docker Desktop/rootless, or CNI; never apply bridge assumptions blindly.
5. **Network IDs and aliases compared:** whether client/server share an appropriate network and which service names are actually registered on which network.
6. **Resolver checked at caller:** `/etc/resolv.conf`, `/etc/hosts`, `getent`/DNS query when authorized, actual A/AAAA answers, and application cache.
7. **`127.0.0.11` not confused with host DNS:** distinguish embedded Docker DNS from upstream resolver/outbound DNS reachability.
8. **Actual IP cross-checked:** whether the name resolves to the right peer, whether container IP changed on recreate, and whether pool/retries still hold an old IP.
9. **Actual listener verified:** whether the process binds `127.0.0.1`, `0.0.0.0`, `::`, or a specific interface in the **container namespace**, on the right container port and transport protocol.
10. **`EXPOSE`/`expose`/`-p`/`-P` distinguished:** metadata does not open a HostPort; the host port is not the container port.
11. **Three-part mapping confirmed:** `HostIP:HostPort→ContainerPort` and `tcp`/`udp` per Docker inspect/port, not guessed from image name.
12. **Tested at exact boundaries:** same-container loopback → peer container name/IP→containerPort → Docker host published port → approved remote source when contract requires.
13. **HostIP and remote exposure checked:** host loopback means host-local intended; never open `0.0.0.0` or disable firewall to make remote tests “green.”
14. **HTTP/TLS checked after TCP:** Host routing, proxy upstream, SNI/SAN, certificate/truststore/mTLS, gRPC status; never mistake HTTP 404 or TLS alerts for DNS errors.
15. **Routing/firewall/NAT verified with evidence:** source/dest/5-tuple, host forwarding, bridge/veth, two-ended packet checks, capture scope/counters; never flush Docker chains.
16. **Platform differences noted:** remote Docker context, Docker Desktop VM, rootless port forwarding, host networking, and IPv4/IPv6 dual-stack.
17. **Intermittent faults separated:** health/readiness, deployment/recreate, DNS cache/TTL, connection reuse, LB replicas, proxy config propagation.
18. **Impact minimized:** read-only probes with bounded timeouts/counts; never launch privileged debug containers or scan out-of-scope ports/networks.
19. **Scoped root cause presented:** observation → hypothesis → falsifying test → last known good boundary → correct owner, with unknowns and confidence.
20. **Two-way post-change & security verification:** internal DNS valid, listener/port publish valid, HTTP/TLS contract valid, unauthorized remote access stays blocked, rollback/cleanup and artifact retention per approval.

**Core takeaway:** Reachability by IP **does not prove** the service name is right; resolving a name **does not prove** the app listens on the right port; `docker -p` being present **does not prove** `HostIp/HostPort→ContainerPort` reaches a healthy HTTP listener; and host-local HTTP 200 **does not prove** remote access is allowed. Measure within the **exact caller namespace and each flow's path**, from Docker DNS → IP/route → TCP listener → publish/NAT → TLS → HTTP, log the evidence, and fix only the proven faulty component after verification. That is the essence of **NETWORK_TROUBLESHOOTING**: **separate what was observed from what is inferred, preserve security boundaries, and verify within approved scope.**