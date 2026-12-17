# Restricting Listening Addresses and External Access

An application that only needs to answer requests from an internal reverse proxy nevertheless listens on `0.0.0.0:8080` and is published by Docker with `-p 8080:8080`. When the host has a public network address, the service can appear on more interfaces than expected. A dashboard using default credentials, an application debug port, or an unauthenticated metrics endpoint can become accessible from unauthorized locations. The reverse situation is also common: an application inside a container binds only `127.0.0.1`, so a Kubernetes Service cannot connect to the Pod IP; operators assume a firewall is blocking traffic and mistakenly widen network permissions in the wrong place.

The lesson **"Restricting Listening Addresses and External Access"** belongs to the **Container Networking** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Along the container security journey from images, vulnerability scanning, SBOM, registries, Linux privileges, and secrets to Pod/Kubernetes controls, runtime monitoring, and incident response, restricting **listening bind addresses** and **client-to-process paths** is a critical control for reducing the attack surface. The goal is not "closing every port", but **allowing only the right actors to reach the right services over approved paths, with verifiable evidence**.

> **Key takeaway:** The address a process binds **inside a container's network namespace** is not the same as the address the host publishes; Docker port publishing differs from Kubernetes Service/Ingress; and "no public Ingress" does not mean all other Pods in the cluster are blocked. Controls must be applied at the appropriate layers: **application listener → container/Pod network → host/node → firewall/Cloud LB → gateway → authentication/authorization**.

RFC 5737 addresses such as `192.0.2.10`, `198.51.100.20`, `203.0.113.5` and the domain `example.test` in this lesson serve as documentation examples and do not refer to real infrastructure. Run Docker/Kubernetes commands only on lab machines or authorized systems. Do not actively probe ports, scan the Internet, or test third-party endpoints without authorization; labs emphasize observing configurations and performing safe connectivity checks on self-created services.

## Learning Objectives

After this lesson, learners can:

1. Distinguish `127.0.0.1`, `0.0.0.0`, specific IP addresses, and `::1`/`::` when a process opens a TCP/UDP listener in a network namespace.
2. Explain why a process binding loopback **inside a container** can be unreachable via Docker `-p` or a Kubernetes Service, even when port mappings exist.
3. Separate Dockerfile `EXPOSE` metadata, Docker `--publish`, Compose `ports`/`expose`, `host network`, and container-to-container connectivity on user-defined networks.
4. Design loopback-only publishing for developer tools, internal-only setups for internal services, and public access **exclusively through approved reverse proxies/gateways**.
5. Identify IPv4/IPv6, bridge, NAT, NodePort, LoadBalancer, Ingress/Gateway, and `hostPort` paths that can expose services unexpectedly.
6. Distinguish Kubernetes `ClusterIP`, `NodePort`, `LoadBalancer`, Ingress/Gateway, and `NetworkPolicy`; author default-deny/allow policies with accurate selectors.
7. Account for multiple containers in the same Pod sharing loopback, `kubectl port-forward` opening sockets on operator machines, and SSRF/lateral movement risks.
8. Collect evidence of **intended exposure** and **effective exposure** using `ss`, Docker inspection, Kubernetes objects, firewall rules, and legitimate connection tests.
9. Execute safe labs, detect misconfigurations, propose policy-as-code, configure drift alerts, and follow incident response runbooks when an endpoint becomes exposed.

## 1. Mental Model: Where Does the Process Listen and Who Can Reach It?

### 1.1. A Listener Has at Least Four Attributes

A TCP/UDP socket is described by:

- **Network namespace** containing the socket (host, Docker bridge container, Kubernetes Pod, hostNetwork Pod...).
- **Local address** bound, such as `127.0.0.1`, `0.0.0.0`, `10.244.2.7`, `::1`.
- **Local port** and **transport protocol** (TCP or UDP; potentially UNIX sockets as well).
- **Application protocol** on top (HTTP, HTTPS, gRPC, DNS, debug protocol...), including authentication, TLS, and authorization if present.

Two listeners both on `127.0.0.1:8080` in **two different network namespaces** are not the same access point. An application binding `0.0.0.0` also **does not create Internet exposure on its own** without routes/publishing/firewalls letting external actors reach that namespace. Conversely, a listener bound to a specific address can still be exposed via routing, proxies, or permissive network policies.

### 1.2. IPv4 Address Meaning Table

| Address Bound by App | Meaning in **That Namespace** | What Must Not Be Inferred |
| --- | --- | --- |
| `127.0.0.1:8080` | Accepts connections only to the namespace's IPv4 loopback | That no proxy/port-forward forwards traffic to the app; this loopback is not host loopback if inside a container |
| `0.0.0.0:8080` | IPv4 wildcard: listener accepts connections via any suitable local IPv4 address in the namespace | That the port is published to the Internet |
| `172.18.0.4:8080` | Binds only that specific container address (if present in the namespace) | That the address stays stable across recreates or is reachable by all clients |
| `192.0.2.10:8080` | Binds a specific address if an interface/namespace owns it | That external clients have routes/firewalls to reach it |
| No TCP/8080 listener | No TCP server listening on that port at observation time | That no UDP service, UNIX socket, or later-starting server exists |

**Loopback is always per-namespace.** `127.0.0.1` inside a Docker bridge container typically refers to that container itself, not the Docker host's `127.0.0.1`. In Kubernetes, all containers **within the same Pod** typically share a network namespace and can use Pod-loopback to call each other.

### 1.3. Wildcard Is Not an IP Clients Can Connect To

`0.0.0.0` is server-side bind notation meaning "all IPv4 addresses"; clients should not use `http://0.0.0.0:8080` as a destination address to prove live traffic. Test using the appropriate address for each vantage point: `127.0.0.1` within the same namespace, container IP, host loopback, host private IP, load balancer DNS, or public domain.

### 1.4. An End-to-End Access Path

~~~mermaid
flowchart LR
    USER["External Internet client"]
    DNS["DNS + public endpoint"]
    FW["Cloud firewall / ACL / SG"]
    LB["Load Balancer / Gateway"]
    HOST["Host/node network + NAT/routing"]
    POD["Container/Pod network"]
    APP["Application listener"]
    USER --> DNS --> FW --> LB --> HOST --> POD --> APP
~~~

This diagram is illustrative—**not every deployment has every hop**: local Docker lacks an LB; managed Kubernetes CNIs have datapaths different from iptables NAT; service meshes insert sidecars/proxies. Exposure assessments must start from the **client/actor seeking access**, trace the path to the exact listener, and check authentication and allow/deny at each hop.

### 1.5. "Able to Open TCP" Differs from "Authorized to Call API"

A port may be reachable at the TCP level while the API uses mTLS, OAuth, and RBAC to reject unauthorized requests. This is useful defense-in-depth, yet **application authentication should not replace restricting public exposure** if a service was not designed for the Internet. Conversely, a NetworkPolicy blocking external connections does not fix an authorization flaw in the API if an attacker arrives from an allowed Pod or gateway.

## 2. Network Namespaces, Loopback, and Listening Addresses

### 2.1. Host Namespace and Container Namespace

With typical Docker bridge networking:

~~~text
Docker host network namespace:
  lo          127.0.0.1
  eth0        192.0.2.10 (example)
  bridge      172.18.0.1
          |
          | virtual ethernet / bridge / routing
          v
Container network namespace:
  lo          127.0.0.1
  eth0        172.18.0.4

Container app bind:
  127.0.0.1:8080  -> container loopback only
  0.0.0.0:8080    -> accepts on 127.0.0.1 and 172.18.0.4, if policy allows
~~~

If the host publishes `127.0.0.1:18080 → 172.18.0.4:8080`, the application must accept connections on **the forwarded destination address**; binding only container `127.0.0.1` is usually insufficient. This is a common pitfall when moving a dev server designed for localhost into Docker/Kubernetes.

### 2.2. Bind Address and Publish Address Are Independent Questions

| Question | Example | Where Configured |
| --- | --- | --- |
| **Which address does the process listen on?** | App `--host 0.0.0.0 --port 8080` | App/web server framework |
| **Which address does the host accept published ports on?** | Docker `-p 127.0.0.1:18080:8080` | Docker daemon / CLI |
| **Who can reach the host?** | Host firewall allowing only laptops/VPN | Host firewall / cloud security group |
| **Who can reach the Pod?** | `NetworkPolicy` allowing only gateway | CNI/network policy |
| **Is user identity verified?** | Gateway OAuth/mTLS | Proxy/application layer |

A common **correct setup for Docker bridge**: the app binds `0.0.0.0:8080` inside the container so Docker can forward to the container IP, while the host publishes **only** `127.0.0.1:18080` for dev tools. Security-wise, this differs fundamentally from host publishing `0.0.0.0:18080`, even though the in-container listener is identical.

### 2.3. Loopback Is Not a Boundary Between Processes in the Same Namespace

If multiple processes run in the same namespace, all of them can connect to loopback sockets; thus, a debug server bound to loopback only reduces **network exposure from other namespaces**, without isolating it from a malicious process **in the same namespace**.

In Kubernetes, a sidecar container can access an application container's listeners via `localhost` in the same Pod. If an untrusted sidecar is compromised, "service binds loopback only" does not protect against that sidecar; trust partitioning, process isolation, and secret restrictions must complement it.

### 2.4. Do Not Infer Live Listeners from Source Code Alone

A Dockerfile may set `ENV HOST=127.0.0.1` while Kubernetes overrides `HOST=0.0.0.0`; or a framework may use different default hosts in development vs. production. Configurations can also change via CLI flags, sidecars/meshes, systemd socket activation, and env injection. Verify the **effective listener** via runtime observation and legitimate connection tests per namespace.

## 3. Docker: `EXPOSE`, `--publish`, and Actually Reachable Ports

### 3.1. `EXPOSE` in Dockerfile Is Only Metadata

~~~dockerfile
FROM registry.example.test/base/runtime@sha256:<BASE_DIGEST>
WORKDIR /app
COPY app /app/app
EXPOSE 8080/tcp
USER 10001:10001
ENTRYPOINT ["/app/app"]
~~~

`EXPOSE 8080/tcp` documents a port the application might use; it **does not bind a socket, publish a port to the host, or open a firewall**. If the binary does not listen, `EXPOSE` will not conjure a server. A container can listen on a completely different port even if the Dockerfile only says `EXPOSE 8080`.

### 3.2. `docker run -p` Variants

| Sample Publish Flag | Typical Meaning with Docker Bridge | Risks / Conditions |
| --- | --- | --- |
| No `-p` | Creates no host published port | Containers on the same eligible network can still connect to each other |
| `-p 18080:8080` | Publishes host TCP port 18080 on **all host interfaces** in common default configs | May be reachable via private/public host IPs, depending on firewall/NAT/daemon |
| `-p 127.0.0.1:18080:8080` | Binds host-published TCP port to host IPv4 loopback | Useful for local dev; verify Docker version/daemon and IPv6 |
| `-p 192.0.2.10:18080:8080` | Binds to a specific IPv4 host address, if available | IP must belong to host; routes/firewalls still determine reachability |
| `-p 18053:53/udp` | Publishes UDP (not TCP) | DNS-like UDP services have distinct exposure traits |
| `-P` or `--publish-all` | Publishes **EXPOSEd ports** to automatically chosen host ports | Easily creates unexpected published ports; avoid arbitrary use |

These patterns assume Linux Docker bridge networking with publishing supported. Docker Desktop, rootless networking, daemon `default-address-pools`/port bindings, userland proxy, IPv6, direct routing, or firewall rules can alter details. Always verify on your live runtime/version.

### 3.3. Local Dev Pattern Preferring Loopback-Only

~~~sh
# LAB-ONLY, with an actual approved image.
# App inside image must listen on container IP or 0.0.0.0:8080.
docker run --rm \
  --name api-local-lab \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.test/lab/api@sha256:<DIGEST>
~~~

When successful, `http://127.0.0.1:18080` works from the Docker host itself; external machines should not be assumed able to connect. However, this is **not enough to claim absolute isolation**: check Docker daemon/version and network paths; Docker documentation notes that on older versions, localhost-published ports could still be reached by other hosts on the same L2 segment in certain configurations. Keep Docker updated and check host firewalls rather than trusting the string `127.0.0.1` alone.

### 3.4. Why `-p 18080:8080` Is Easily Misunderstood

Many assume this command only enables localhost access on the Docker machine. In common configurations, omitting a host IP binds all supported host interfaces, potentially including IPv6 depending on the daemon. If the host sits on an office or cloud network and firewalls permit, **other clients can reach it**. To protect dev tools, specify the host IP explicitly or skip publishing; never use the default wildcard out of convenience.

### 3.5. Port Mapping Does Not Protect Container-to-Container Paths

On the same user-defined bridge network, container A can reach container B's port by service name/container IP if routing/firewalls/policies allow, **even if B has no `-p`**. Publishing primarily exposes ports to the host; it is not a firewall between containers.

Therefore, for an internal database service, omitting host publishing is a good step, yet you still need separate Docker networks, minimal peer attachments, IAM/database authentication, and host/CNI network controls where needed to curb lateral movement.

## 4. Docker Compose: Limiting Published Ports by Environment

### 4.1. `ports` vs. `expose`

With Docker Compose:

- `ports` creates host-to-container mappings per supported syntax/driver.
- `expose` documents ports for related services; it **does not publish to the host** and is not an ACL blocking other services on the same network.
- Omitting `ports` is usually the right choice for databases/workers that only sibling services on the Docker network need to call.
- `networks` governs which networks a service joins; use separate networks to narrow connectivity scope.

### 4.2. Compose Lab: Public Reverse Proxy, Backend, and Internal DB

~~~yaml
# ILLUSTRATIVE; image refs and certificates are placeholders only.
services:
  gateway:
    image: registry.example.test/lab/gateway@sha256:<GATEWAY_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - frontend
    depends_on:
      - api

  api:
    image: registry.example.test/lab/api@sha256:<API_DIGEST>
    expose:
      - "8080"
    networks:
      - frontend
      - data
    environment:
      APP_LISTEN_ADDRESS: "0.0.0.0"
      APP_LISTEN_PORT: "8080"

  database:
    image: registry.example.test/lab/database@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - data

networks:
  frontend: {}
  data:
    internal: true
~~~

This is an architectural illustration, **not a complete runnable stack**: `gateway` needs forwarding config to `api:8080`; API and DB need authentication, secrets/volumes, readiness checks, and dedicated permissions. In this topology, `gateway` is only in `frontend`; `database` is only in `data`; `api` bridges both. `internal: true` affects external connectivity/routing of that network per implementation, yet **provides neither authentication nor an L7 firewall between services on the same network**. When a container has multiple network interfaces, egress/default-route behavior and network reachability must be verified on the live runtime.

In production, the gateway may be an Ingress Controller or external load balancer; do not blindly copy dev loopback mappings across every environment.

### 4.3. Compose Long Syntax for Explicit Host IPs

~~~yaml
services:
  gateway:
    image: registry.example.test/lab/gateway@sha256:<DIGEST>
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Long syntax displays host binds clearly. Support for `host_ip`/binding and engine translation depends on Compose implementation, version, and network mode; never infer from valid YAML parsing that the real firewall is closed. Check `docker compose config`, `docker compose ps`, `docker port`, and host listeners/netfilter as needed.

### 4.4. Anti-Pattern: Publishing a Database on All Host Interfaces

~~~yaml
# NOT RECOMMENDED for an internal-only database.
services:
  database:
    image: registry.example.test/lab/database@sha256:<DIGEST>
    ports:
      - "5432:5432"
~~~

Many assume a public port is safe if nobody knows the DB password. In practice, network exposure invites brute-force attacks, DB vulnerability exploits, protocol parsing attacks, or DoS. The standard solution is omitting `ports`; allow only the API on the `data` network to connect, with proper DB user/password/TLS and least-privilege permissions.

If administrators genuinely need DB access from a laptop, prefer an **approved VPN/bastion/SSH tunnel** with auditing and expiration, or loopback publishing in labs. Never open `0.0.0.0:5432` just for debugging convenience.

### 4.5. Override Files Across Dev/Staging/Prod

A governance pattern:

~~~text
compose.yaml              # Services/networks, backend unpublished
compose.dev.yaml          # Binds gateway debug on host 127.0.0.1
compose.staging.yaml      # Routes via controlled shared gateway/trust network
compose.production.yaml   # No debug ports; TLS + reverse proxy
~~~

When merging multiple Compose files, `ports` values have merge/override semantics per spec; do not assume adding an override automatically erases every mapping in the base file. Inspect the **rendered config** of the final environment and engine state. If files interpolate secrets via env vars, avoid printing `docker compose config` into public logs.

### 4.6. Compose `network_mode: host` Completely Changes the Model

In host networking mode (where supported by runtime/platform), the container shares the host network namespace; `-p`/`ports` no longer create bridge NAT mappings. Apps binding `0.0.0.0` can listen directly on host interfaces; binding `127.0.0.1` uses host loopback. This is not a "quick fix" when bridge port forwarding fails: review firewalls, port collisions, privileges, rootless/Desktop behaviors, and blast radius.

## 5. Separating Docker Networks and Lateral Movement Paths

### 5.1. Host Publishing Is One Direction; Container-to-Container Is Another

Diagram three actors:

~~~text
External client ---> Docker host published port ---> gateway container
                                                    |
                                                    v
                                               api container
                                                    |
                                                    v
                                               database container

Other container on same Docker network ---?-------> api/database
~~~

Questions for each edge:

1. Are the two containers on the same network or do they have an allowed route?
2. Is the service actually listening on the interface receiving that traffic?
3. What firewalls/iptables/nftables, bridge isolation, or network driver policies apply?
4. Does the application enforce authentication, TLS/mTLS, authorization, and input validation?
5. Are there direct host routes, overlay networks, or VPNs providing another path?

Never say "safe because there is no `-p`" if an attacker can launch another container in the same namespace/network or compromise a frontend service.

### 5.2. User-Defined Bridges and Isolation

Docker user-defined bridges let containers on the same network communicate and resolve names via internal DNS. Separating `frontend` and `data` restricts containers not attached to `data`. Yet if a container attaches to both, it becomes a potential pivot if the application/proxy has flaws. Attach only services that genuinely need both sides.

An account authorized to control the Docker daemon typically holds vast privileges over the host/containers and can attach containers to networks or inspect data. Network separation **creates no security boundary against an adversary who already holds Docker daemon administrative rights**.

### 5.3. An `internal` Network Does Not Automatically Mean "No Internet Exit in All Cases"

For supporting Docker network drivers, `internal: true` aims to isolate the network from external routing. However, a container attached to an extra network, host networking, a proxy, a sidecar, or a different runtime config can still create an outbound path. Applications must verify DNS, egress, and actual routes rather than checking a single flag. Specifically, `internal` does not restrict L7 requests between services on that network.

### 5.4. Port Publishing Differs from Host Firewalls

The Docker daemon can configure NAT/filtering rules when publishing ports. If the host firewall is misconfigured or policies omit Docker-generated forwarding chains, a port can remain reachable even when admins think the firewall closed it. Conversely, a host firewall can block a published port that Docker still reports as existing.

Therefore:

- Inspect effective Docker bindings and daemon behavior.
- Inspect host firewall/CNI/nftables/iptables policies on authorized hosts.
- Inspect cloud security groups/NACLs and load balancer rules.
- Test connectivity **from an appropriate authorized client location**, not just a dashboard.
- Verify policies remain enforced after Docker/firewall restarts.

Do not use `ufw status` or a single rule listing to draw definitive conclusions when traffic may traverse other forwarding/NAT chains. How Docker interacts with host firewalls varies by platform, version, and backend.

### 5.5. Overlays, Swarm, and Plugin Networking

With overlay networks or Docker Swarm services, routing mesh and publishing semantics differ from local bridges; service port publishing can appear across multiple nodes depending on publish/ingress mode. Do not apply local Docker bridge `127.0.0.1:...` assumptions directly to Swarm without inspecting host-level routing and modes. Each network driver/plugin requires evaluating its own capabilities, routing, encryption, and segmentation.

## 6. IPv6 and Dual-Stack: Do Not Check Only `127.0.0.1`

### 6.1. Three Important IPv6 Addresses

| Address | Meaning | Verification Example |
| --- | --- | --- |
| `::1` | Namespace IPv6 loopback | `http://[::1]:8080` from that namespace |
| `::` | IPv6 wildcard: all suitable local IPv6 addresses | A `[::]:8080` listener can accept IPv6 across multiple interfaces |
| Specific IPv6 | Binds an assigned interface/address | Verify routes/firewalls/Cloud IPv6 reachability |

**Dual-stack nuance:** An IPv6 wildcard socket `::` can accept IPv4-mapped connections if `IPV6_V6ONLY` is disabled and the app/runtime allows it; some frameworks/OSes default to v6-only. Do not conclude "IPv6-only" or "IPv4-only" from a `[::]:8080` line without inspecting socket options and testing both families.

### 6.2. Publishing Host IPv4 Loopback Does Not Describe IPv6

When using `-p 127.0.0.1:18080:8080`, the goal is binding host IPv4 loopback. Yet if **another published binding or reverse proxy** listens on `[::]:18080`, IPv6 clients have a separate path. Check all bindings for the corresponding port; do not rely on testing `curl 127.0.0.1` to declare all remote paths closed.

Depending on Docker daemon `userland-proxy` and IPv6 bridge settings, a mapping omitting host IP can create IPv6 exposure with distinct semantics. Inspect live host results and both IPv4 **and IPv6** firewalls.

### 6.3. IPv4-Only Loopback vs. IPv6 Loopback Example

In a lab, if both loopback families are genuinely needed, the application and container/host publishing must be configured accordingly. Some applications open two listeners:

~~~text
127.0.0.1:18080  # host IPv4 loopback
[::1]:18080      # host IPv6 loopback
~~~

This is an **inspection target**, not a guarantee Docker `-p` automatically configures both sockets on every version. Verify using `ss -lnt`, Docker mappings, and `curl -4`/`curl -6` along the actual path.

### 6.4. Public IPv6 Can Bypass an IPv4 NAT Layer Mistaken for "Protection"

A workload/host with routable IPv6 can be reached directly if routing/firewalls/cloud policies allow, even if IPv4 is private/NATed. NAT is not a security control replacing a stateful firewall; IPv6 requires explicit ingress/egress policies just like IPv4. Exposure plans must list AAAA records, IPv6 load balancer listeners, node IPv6 addresses, and dual-stack Services if present.

### 6.5. Inspecting Listeners with the Right Tools

~~~sh
# READ-ONLY, only on a lab host/VM or system you administer.
ss -lnt
ss -lnu

# If curl is available and the local lab service is authorized:
curl --ipv4 --max-time 3 -I http://127.0.0.1:18080/
curl --ipv6 --max-time 3 -I http://[::1]:18080/
~~~

`ss -lnt` shows local addresses of TCP listeners in **the namespace running the command**; it does not show listeners in other network namespaces unless entering them with appropriate privileges. `-I` sends an HTTP HEAD request, which an app may not support; HTTP status 405 signals the app received the request, not that the port is closed. `curl` can also be affected by proxy environment variables; investigations should verify no-proxy behavior to avoid misreading paths.

Never run connect/scan commands against unauthorized public IPs.

## 7. Host Network, `hostPort`, and Same-Host Communication

### 7.1. Docker `--network host`

With host networking on supported platforms:

~~~sh
# SYNTAX ILLUSTRATION ONLY — DO NOT RUN ON SHARED/PROD HOSTS.
docker run --rm --network host \
  registry.example.test/lab/server@sha256:<DIGEST>
~~~

The container uses the host's network namespace with no bridge NAT mapping. An app binding `0.0.0.0:8080` can accept requests on host IPv4 interfaces per firewall/routing; binding `127.0.0.1:8080` binds host loopback. The absence of `-p` does not prove non-exposure; evaluate the listener itself.

Host networking also removes a layer of network isolation, risks port collisions, and widens the blast radius if a service is compromised. Docker Desktop/rootless platforms have version-specific support and semantics; do not assume identical behavior to native Linux.

### 7.2. Docker Host Gateway Is Not Host Loopback

From a bridge container, `localhost` does not normally point to the host. A mechanism such as `host.docker.internal` may be supported by the environment, or a host gateway configured, yet this is **not a security mechanism**; it gives containers a path to host services when routing/firewalls permit. If the host runs an admin API bound to the gateway IP or wildcard, containers can reach it.

Do not expose admin databases/SSH or the Docker daemon API on the host gateway just for container convenience; use endpoints with authentication, network ACLs, and least privilege.

### 7.3. Kubernetes `hostNetwork` and `hostPort`

Two mechanisms:

- `hostNetwork: true`: the Pod shares the node's network namespace; wildcard listeners become node listeners, and `localhost` is node loopback.
- `hostPort`: runtime/CNI can provide binding/forwarding for a container port to a host port, depending on cluster support and scheduling constraints. It is a separate exposure path from Service/Ingress and requires review.

Do not assume a workload with `ClusterIP` opens no host port if the Pod also enables `hostNetwork` or `hostPort`.

### 7.4. Config Pattern Requiring Review Before Approval

~~~yaml
# ANTI-PATTERN FOR REGULAR APIS — use only to recognize risk.
apiVersion: v1
kind: Pod
metadata:
  name: debug-api
  namespace: lab
spec:
  hostNetwork: true
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<DIGEST>
      ports:
        - containerPort: 8080
          hostPort: 8080
~~~

Do not deploy this manifest in production. If host networking is genuinely required for CNI/monitoring/ingress controllers, require an exception, node placement controls, firewalls, process privilege limits, port conflict checks, and auditing. Never use `hostNetwork` as a workaround for misbound probes/Services.

## 8. Kubernetes: `containerPort`, Pod IP, and Pod Network Namespaces

### 8.1. `containerPort` Is Informative, Does Not Open Ports

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: internal-api
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: internal-api
  template:
    metadata:
      labels:
        app: internal-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

`containerPort: 8080` aids metadata, named ports, and some tools/controllers, yet it **does not make the app listen** and **does not create a Service/Ingress/hostPort**. If the app listens only on `127.0.0.1:8080` inside the Pod, a Service forwarding to the Pod IP generally cannot connect. The app must bind the corresponding Pod IP or `0.0.0.0:8080` inside the Pod (while restricting callers via Service + NetworkPolicy + gateway/auth).

### 8.2. One Pod Has One Shared Network Namespace

~~~text
Kubernetes Pod network namespace:
  lo      127.0.0.1
  eth0    10.244.2.7 (example)

  app container:
    server -> 127.0.0.1:9000  (only within Pod namespace)
    server -> 0.0.0.0:8080

  sidecar container:
    can call 127.0.0.1:9000
    can call 127.0.0.1:8080
~~~

**Pod-local loopback is shared space among containers in the same Pod**, not a private socket for a single container. A service mesh/proxy/agent sidecar can use localhost to communicate with the app; this is a common design, yet sidecar trust, tokens/mounts, and internal listeners must be examined. If a sidecar is compromised, localhost will not stop it from calling the app's debug/metrics APIs.

### 8.3. Drawbacks of Binding a Specific Pod IP

Some apps allow binding `10.244.2.7`, yet Pod IPs change on recreation, may be IPv4/IPv6/dual-stack, or the app may start before IP config is injected. For workloads receiving traffic via a Service, the standard practice is binding wildcard **inside the Pod** and using external network policies/admission/gateways to restrict sources. A server runtime can bind both IPv4 and IPv6 appropriately if the Pod is dual-stack.

**Do not confuse "wildcard bind inside a Pod" with "open to the entire Internet"** when the Pod lacks a public route; equally, do not assume it is automatically safe if the cluster has default-allow NetworkPolicies or other NodePorts/Ingresses.

### 8.4. Probes and Local Listeners

An `httpGet` probe typically targets the container's Pod IP per kubelet/probe semantics rather than entering the container's loopback like a co-located process. Thus an app binding only `127.0.0.1` can cause HTTP readiness/liveness probes to fail, whereas an `exec` probe can check localhost inside the container if appropriate binaries exist.

**Do not use `host: 127.0.0.1` in `httpGet` as a universal fix**: the `host` field changes the destination address kubelet calls depending on environment, potentially hitting node loopback instead of the Pod. Understand your cluster's exact probe and routing behavior.

### 8.5. Pod IPs Are Not Inherently Unreachable from the Internet

Pod IPs are typically cluster-internal addresses per CNI, yet topologies vary with routed networks, publicly addressed nodes, or host networking. Security should rely on verified firewalls, CNI policies, and cluster design, rather than assuming every Pod CIDR is "invisible to the Internet" across all networks.

## 9. Kubernetes Services: `ClusterIP`, `NodePort`, `LoadBalancer`

### 9.1. Services Route to Pod Endpoints

A Kubernetes Service provides an endpoint/service discovery abstraction and a routing mechanism to selected Pods/endpoints (via controllers, kube-proxy/eBPF, or other implementations). Services create paths **per cluster networking**, without adding application authentication.

Sample `ClusterIP` Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: internal-api
  namespace: lab
spec:
  type: ClusterIP
  selector:
    app: internal-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

`targetPort: http` references the named container port on endpoints (where applicable). Service `port: 80` is the service port, while `targetPort` points to the backend port in the Pod. **The app must listen on the right port/address in the Pod**; declaring a Service creates no socket.

### 9.2. Comparing Service Types

| Type | Typical Access Path | Security Assessment |
| --- | --- | --- |
| **ClusterIP** | Cluster-internal Service IP/DNS | Not a firewall between Pods; many internal workloads can call it if NetworkPolicy/authorization allows |
| **NodePort** | Node IP + nodePort, usually in the cluster-configured port range | Can open access from networks that can reach nodes; check node firewalls, kube-proxy NodePort addresses, and CNI |
| **LoadBalancer** | Cloud/on-prem LB provisions address/route to Service | Can create a public LB unless scheme/internal annotations/policies dictate otherwise; provider-dependent |
| **ExternalName** | DNS alias (CNAME) to external name, no default TCP proxy | Does not indicate auth/firewalls or encrypted traffic |
| **Headless Service** | Direct DNS/endpoint discovery to Pod IPs | Does not block connections; clients can reach Pods if routing/policies allow |

Kubernetes is not "private by default" across all Service types. `LoadBalancer` internal annotations are **provider-specific**, requiring verification of effective cloud LB schemes/subnets/firewalls and reachable paths. A `NodePort` may be blocked from the Internet by node firewalls yet remain reachable from other networks.

### 9.3. NodePort: An Entry Path Often Forgotten

NodePorts fall within an API-server-configured range (commonly `30000–32767` by default, though configurable). A Service can accept traffic on `nodeIP:nodePort`; depending on kube-proxy/implementation, node address limits and firewalls determine real ingress. If Ingress/Gateway already exists while a NodePort is left open accidentally, clients can **bypass WAF/auth** straight to the backend.

Inspect:

- Service type, `nodePort`, and `externalIPs` if any.
- Node interfaces/public/private addresses and routing.
- Cloud SG/NACL/firewalls and nodePort address restrictions.
- LB health check paths and `externalTrafficPolicy`/SNAT behavior.
- Whether CNI/NetworkPolicy enforces on traffic arriving from nodes or via the LB.

### 9.4. `LoadBalancer` Is Not a Security Category

Cloud controllers usually provision LBs and listeners per Service fields/annotations. Some providers default to Internet-facing, while others require subnet/scheme settings or default to private. Avoid blanket policies like "all `type: LoadBalancer` are public" or "having an internal annotation guarantees private"; inspect the **actual LB object, IPs/subnets, network ACLs, DNS, routes, and cloud audits**.

Sample Service solely for risk analysis:

~~~yaml
# REQUIRES CLOUD/NETWORK REVIEW BEFORE APPLYING.
apiVersion: v1
kind: Service
metadata:
  name: example-edge
  namespace: lab
spec:
  type: LoadBalancer
  selector:
    app: internal-api
  ports:
    - protocol: TCP
      port: 443
      targetPort: 8080
~~~

If the backend API does not speak TLS while the Service exposes TCP/443, port number 443 **does not create TLS termination by itself**. TLS may terminate at the LB/Ingress/proxy if properly configured; verify which layer actually handles the handshake and the backend path. Authentication is still required at the gateway/app.

### 9.5. `loadBalancerSourceRanges` Has Limitations

A Service can specify `loadBalancerSourceRanges` to request CIDR filtering via cloud/provider mechanisms. This is useful when implemented, yet:

- Not all load balancers or CNIs handle it identically.
- It may not apply to NodePort/direct node IP paths or certain traffic flows.
- If a reverse proxy/NAT changes the source IP, CIDRs must account for the actual IP the LB sees.
- It does not replace application auth, mTLS, or NetworkPolicy.

Verify via cloud network policies and test from **organization-controlled** sources inside/outside the allowlist rather than just reading the YAML field.

### 9.6. `externalTrafficPolicy` Is Not a Firewall

`externalTrafficPolicy: Local` or `Cluster` affects how traffic routes to endpoints and whether source IPs/scheduling are preserved, depending on dataplane. Do not treat `Local` as an "internal-only" ACL or NetworkPolicy replacement. With `Local`, nodes without local endpoints behave differently; check health checks and availability.

## 10. Ingress, Gateway API, and Reverse Proxies: Intentional Exposure

### 10.1. One Managed Public Edge Beats Dozens of Individual Ports

Common pattern:

~~~mermaid
flowchart LR
    PUBLIC["External clients"]
    EDGE["Public LB: only TCP 443"]
    GW["Ingress/Gateway: TLS, auth, rate limits"]
    SVC["Internal ClusterIP service"]
    APP["Backend Pod app"]
    PUBLIC --> EDGE --> GW --> SVC --> APP
~~~

The backend app can listen on `0.0.0.0:8080` inside the Pod to accept connections from the gateway; **no separate public NodePort** is needed for the app. NetworkPolicy and app auth restrict other actors. The goal is reducing the number of entry points requiring audit, not assuming a gateway replaces all security controls.

### 10.2. Ingress Objects Are Desired Config, Not Self-Deploying Controllers

A Kubernetes `Ingress` resource describes HTTP(S) routes, yet requires an Ingress controller and appropriate load balancer/network implementation. A cluster may run multiple controllers, ingress classes, or Gateway API resources; assessing exposure requires seeing **which controller enforces the rule, which public address is used, and which TLS/auth policies are truly active**.

**Incomplete** entry path configuration example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-edge
  namespace: lab
spec:
  ingressClassName: public-gateway
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: internal-api
                port:
                  number: 80
~~~

This manifest **does not configure TLS** in `spec.tls` and provides no evidence of authentication/rate limiting; do not treat it as a complete production template. Policies for TLS certificates, HSTS, backend protocols, auth, authorization, trusted forwarded headers, WAF, and network restrictions are required per implementation. In Gateway API, listener/route attachment, `allowedRoutes`, and `ReferenceGrant`s must also be checked for the exact versions.

### 10.3. `Host` / `X-Forwarded-*` Headers Do Not Create Network Boundaries

Proxies can send `X-Forwarded-For`, `X-Forwarded-Proto`, `Host`, and similar headers. If the backend trusts client-supplied headers without restricting **trusted proxy hops**, an attacker can spoof source IPs or schemes to bypass authorization/redirect logic.

Verify:

1. Which proxies are trusted and which proxies strip/rewrite incoming forwarded headers?
2. Is the backend path protected against direct access bypassing the proxy?
3. Does the API validate `Host`/`Origin`, mTLS/JWT/sessions, and tenant authorization?
4. Do logs capture trustworthy **client identities and proxy hop chains**?
5. When using source-IP filtering, is the filtered IP the real client or the LB/proxy IP?

### 10.4. Expose Publicly Only Endpoints That Truly Must Be Public

Endpoints that should generally not be exposed directly to the Internet:

- Debuggers, profiling/tracing, admin consoles.
- Databases, caches, message brokers, search indexes.
- Internal metrics/health dashboards containing sensitive info.
- Docker/CRI APIs, Kubernetes API proxies, kubelet debug APIs.
- Feature flag/control plane APIs or development hot-reload services.

A health endpoint may be polled by an LB over a private route without being public to clients. Even an unauthenticated `/health` endpoint can leak versions/configs and become a DoS target; consider what data it returns and apply rate limiting.

### 10.5. TLS, mTLS, and Application Authentication

Restricting network sources does not protect request payloads by itself:

- TLS protects the connection given a valid trust chain/termination.
- mTLS can mutually authenticate both parties for service-to-service or sensitive APIs.
- OAuth/OIDC/JWT/sessions authenticate clients at the application layer and require per-action authorization.
- Rate limiting, body size/timeouts, and WAF mitigate DoS/exploit exposure.
- RBAC/Kubernetes ServiceAccounts are distinct from application identity and do not automatically authenticate HTTP APIs.

**Defense-in-depth:** expose only necessary endpoints at the edge, restrict who calls backends at the network layer, and still enforce L7 authentication/authorization. If the gateway is bypassed, the backend should never trust all requests by default.

## 11. Kubernetes NetworkPolicy: Default-Deny and Allow by Real Source

### 11.1. No Policy by Default Usually Means Traffic Is Permitted

In Kubernetes, if the CNI supports NetworkPolicy and no policy selects a Pod to isolate a given traffic direction, traffic in that direction is usually not blocked by NetworkPolicy. `ClusterIP` does not create default-deny. To restrict traffic:

1. Identify Pods that must be protected.
2. Enable intentional deny-by-default policies for ingress/egress.
3. Declare allowed sources/destinations using **exact label selectors and ports**.
4. Verify the CNI/dataplane actually enforces them, including traffic from hosts/LBs/meshes.
5. Test allowed and denied paths using **authorized** actors.

**Important:** Kubernetes NetworkPolicies are **additive allow-lists**, with no ordered `deny` priority like traditional firewall ACLs. A new NetworkPolicy allowing traffic adds permissions to other policies selecting the same Pod; a default-deny policy cannot "override" another allow. To be certain a path is blocked, review **all policies** in the namespace and the dataplane.

### 11.2. Default-Deny Ingress/Egress for a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

When supported by the CNI, this policy selects every Pod in namespace `lab` and isolates both ingress and egress, except traffic allowed by other NetworkPolicies or outside implementation scope. **Do not apply directly to production without knowing dependencies**, as DNS, DB calls, metrics, probes, and service meshes can be disrupted. Deploy in a lab first, capture baselines, define necessary allow rules, and prepare a rollback.

### 11.3. Allow Only the Gateway from the Right Labeled Namespace to the API

Suppose the `edge` namespace is platform-labeled `network-role: gateway`, gateway Pods carry `app: ingress-gateway`, and API Pods in `lab` carry `app: internal-api`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-gateway
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: gateway
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Within the **same item** under `from`, `namespaceSelector` and `podSelector` combine with **AND**: selecting Pods labeled `app=ingress-gateway` residing in namespaces labeled `network-role=gateway`. Written as **two separate items** in the list, they are evaluated as **OR**, widening scope considerably.

This template provides neither HTTP authorization nor `/admin` path checks—it filters connections at its layer. To stop Internet users from calling the backend directly, also check NodePort/LoadBalancer/hostNetwork and routing; if a proxy/mesh alters source identity, evaluate the actual packet path.

### 11.4. Egress Example for DNS and Database

~~~yaml
# TEMPLATE: DNS Pod labels vary by cluster/CNI/NodeLocal DNS.
# Use actual selectors from your lab cluster and test network paths before applying.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-minimal
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Explanation:

- The DNS item selects Pods labeled `k8s-app=kube-dns` in `kube-system` — **only if** labels and dataplane match that assumption. Some clusters use other CoreDNS labels, NodeLocal DNSCache, host IPs, or external resolvers; adjust the policy accordingly.
- The database item selects Pods labeled `app=database` **within the same `lab` namespace** because there is no `namespaceSelector`.
- Rules allow egress to matching destination IPs/ports, though DNS/SNAT or Service translation egress may require checking CNI-specific policy handling.
- If the API needs cloud metadata, object storage, or external APIs, define which connections are truly legitimate and their risks; never open `0.0.0.0/0` for all traffic by default.

### 11.5. Answer: Does Policy Block Traffic from Host/Node?

**There is no universal answer across all CNIs and network modes.** Standard Kubernetes NetworkPolicy scopes Pod traffic and treats certain node-originated/hostNetwork cases specially. On some dataplanes, traffic from host to Pod may not be blocked the same way as Pod-to-Pod traffic; on CNIs offering host-level policies, separate rules can be configured.

Therefore, when evaluating external endpoints:

- Check cloud firewalls/LBs/node firewalls **and** NetworkPolicy.
- Check packet source post-NAT/proxy and whether policy applies pre- or post-translation.
- Check `hostNetwork: true` Pods, `hostPort`, and node-level ingress.
- Never use NetworkPolicy as the sole barrier against traffic from nodes/routers/hosts.
- Verify plugin enforcement capabilities, cluster version, and specialized CRDs (if used).

### 11.6. Does a Service Mesh Make NetworkPolicy Unnecessary?

No. A service mesh can provide mTLS, L7 policies, identity-based authorization, and observability, yet:

- Some traffic bypasses the mesh (init containers, `hostNetwork`, excluded ports, direct Pod paths).
- AuthorizationPolicy behavior depends on mesh implementation and mode.
- Sidecar vs. ambient dataplanes differ in source identities and traffic flows.
- NetworkPolicy/host firewalls still block paths unmanaged by applications/meshes.

Inspect both **mesh config and actual network paths**, especially ports excluded from interception.

## 12. Controlling Egress and SSRF Even When Focusing on Ingress

### 12.1. Why Outbound Paths Relate to Exposure

A non-public service reading data from externally controlled queues/object storage can receive malicious input and request attacker-specified URLs, leading to **server-side request forgery (SSRF)**. With unrestricted egress, an attacker can force the app to call internal admin endpoints, metadata services, or other services unreachable directly by external clients.

Thus, even for a listener protected behind a proxy, ask:

- Who controls inputs reaching the app via HTTP/queues/files?
- Does the app make outbound URL requests based on input?
- Which host gateways, metadata IPs, Kubernetes APIs, or databases can it reach?
- Do egress NetworkPolicies/cloud firewalls restrict destinations?
- Are URL resolution/redirects/DNS rebinding and proxy env vars controlled?

**Do not treat an egress allowlist as a complete SSRF fix**: input validation, URL allowlists, unsafe-redirect prevention, auth, and least-privilege identities remain necessary.

### 12.2. Default-Deny Egress Must Have Minimal Exceptions

Blocking egress without accounting for DNS/certificates/time sync/telemetry/DBs can cause outages. Dependencies should be inventoried prior to applying policies:

| Dependency | Channel | Verification |
| --- | --- | --- |
| DNS resolver | UDP/TCP 53 or other mechanism | DNS config, resolver IP/Pod identity, NodeLocalDNS if used |
| Internal database | TCP to namespace/service/backend | NetworkPolicy selects right Pods, DB authentication |
| Cloud/object storage | HTTPS to specific endpoint | VPC endpoints, FQDN policies if CNI supports, IAM |
| Metrics/telemetry collector | TCP/UDP per exporter | Separate collector namespace and auth |
| Identity provider | HTTPS/OIDC and JWKS refresh | TLS, scopes, and retry logic |
| External partner API | HTTPS via approved route | Egress proxy, DNS/redirect safety, rate limits |

Not every standard NetworkPolicy supports **FQDN-based allowlisting**; `ipBlock` relies on IP CIDRs, which can shift for cloud services. When FQDN policies are needed, use approved CNI/egress proxy capabilities and verify their semantics.

### 12.3. Metadata and Management APIs

Cloud environments often expose metadata endpoints and workload identities; SSRF becomes critical if an app can call sensitive endpoints backed by overly broad credentials. Even when an app binds only `127.0.0.1`, SSRF triggered **from inside the process** can still call internal networks/loopback. Design least-privilege cloud identities, metadata controls, egress policies, and input handling—not just inbound port closures.

### 12.4. Egress Policy Does Not Create Inbound Auth

An egress NetworkPolicy does not stop the Internet from calling a published NodePort or public LB. Conversely, default-deny ingress does not stop a compromised Pod from exfiltrating data when egress remains open. Verify **both directions** independently per threat model.

## 13. Bypass Access Paths: `port-forward`, Proxies, Tunnels, and API Server

### 13.1. `kubectl port-forward` Opens a Listener on the Command-Running Machine

Authorized example:

~~~sh
# Local-only port-forward from the practitioner's own machine.
kubectl -n lab port-forward \
  --address 127.0.0.1 \
  svc/internal-api 18080:80
~~~

`kubectl port-forward` establishes a path via the Kubernetes API server/kubelet to the target Pod/Service per implementation. It **differs** from creating a public Service, yet is an access path triggered by anyone holding RBAC permission. Some network dataplanes/NetworkPolicies may not inspect/block `port-forward` like normal Pod-to-Pod traffic. Audit `pods/portforward` permissions and API server access.

`--address 127.0.0.1` restricts binding on the client machine; using `--address 0.0.0.0` can expose the local listener across other laptop/host interfaces depending on firewalls. That poses a high risk when forwarding to an unauthenticated database/admin console.

### 13.2. RBAC for `port-forward` Is a Sensitive Privilege

An account allowed to port-forward to Pods can reach network services inside Pods even without permission to alter Services/Ingress. Never grant wildcard `pods/portforward` to all developers in production without business need, auditing, MFA/SSO, and namespace separation. Depending on command and target resource, RBAC verbs/subresources vary; review effective permissions and `kubectl auth can-i` outputs in authorized environments.

### 13.3. SSH Tunnels, VPNs, and Bastions

An admin API bound only to host loopback can still be reached through an **SSH local/remote tunnel** opened by an authorized user. This can be a safer access option than opening a public port if the tunnel is authenticated, source-restricted, key-managed, audited, and time-bound. However, do not view loopback as unreachable externally when tunnels/proxies exist; audit these tools per organizational policy.

### 13.4. Reverse Proxies on the Same Host/Pod

An app binding `127.0.0.1:9000` with an Nginx sidecar/proxy binding `0.0.0.0:443` is a valid pattern. Yet real exposure sits at the **proxy**. If the proxy forwards `/debug` or unauthenticated routes, app loopback binding will not stop public clients from using the proxy as a bridge.

When reporting exposure, list **both public entrypoints and backend targets**. Never inspect only the main app while overlooking gateway, service mesh, monitoring, or debug agent listeners.

## 14. Cloud Firewalls, VPNs, NAT, and Infrastructure-Layer Paths

### 14.1. Security Groups Do Not Replace Localhost Binds

In the cloud, network ACLs/security groups/firewall rules dictate which sources can reach instances/LBs. A host listener on `0.0.0.0:18080` may be unreachable from the Internet due to an SG deny, yet still reachable from the VPC/peered network/VPN or via a jump host. If the SG is later opened, exposure changes immediately.

To keep an admin service local, **binding loopback on the host** and **keeping SG denies** are two independent control layers. For production backends, prefer placement behind private LBs/gateways with restricted node ingress.

### 14.2. Define Network Sources by Actor, Not Just CIDR

| Actor | Example Access Path | Restrictions Needed |
| --- | --- | --- |
| Anonymous Internet | Public IP/LB/Ingress | Only 443 and public-required routes; auth/L7 |
| Employee VPN | Private LB/bastion | Identity MFA, group ACLs, time-bound access |
| Cluster gateway Pod | Backend Service/Pod IP | NetworkPolicy selector, mTLS/app auth |
| Other compromised namespace | Direct Pod IP/ClusterIP | Default-deny NetworkPolicy + egress |
| Node/host admin | Host network, kubelet, port-forward | OS firewall, RBAC, audit, hardening |
| CI runner | Registry/API/integration env | Trusted build identity, private test network, no prod creds |
| Cloud service event | Queue/webhook/object storage | Source identity verification, payload validation, bounded retries |

IP addresses can change across NAT, proxies, mobile networks, meshes, and LBs. Use source-IP allowlists only when appropriate for the threat model and never skip application identity.

### 14.3. A DNS Record Is Not an Open Path by Itself

A public domain pointing to an IP does not mean a TCP port is open, and conversely a public listener can be reachable by IP without any DNS record. Verify **listener + routing + firewall + authorized connectivity**. Deleting DNS while leaving a public LB/NodePort intact still lets attackers discover the IP by other means.

### 14.4. IPv4 NAT Does Not Block IPv6 by Default

A host lacking a direct public IPv4 address can still have routable IPv6; cloud SGs often maintain separate rules per address family. Every exposure assessment needs both IPv4/IPv6 columns unless the live environment demonstrably supports only one family.

### 14.5. Host Firewalls and Container-Managed Chains

Docker/CNIs can insert rules into iptables/nftables/eBPF dataplanes, with FORWARD/NAT hooks/chains distinct from INPUT. A policy blocking only `INPUT` may fail to stop container port publishing traversing DNAT/FORWARD. Depending on Docker backend, the `DOCKER-USER` chain may hook forward filtering on Linux iptables, though NAT/stateful connection tracking and Docker version must be understood before making changes.

**Do not modify production node firewalls just to test this lesson.** Perform read-only reviews or ask the platform team to export effective policies and run controlled connectivity tests in a sandbox.

## 15. Exposure Verification Workflow: From Intent to Live Connectivity

### 15.1. Ask Testable Questions

Instead of vaguely asking "Is port 8080 open?", ask:

> "From a client with identity **A** at network location **N**, can a **TCP/HTTPS** connection to endpoint **E** reach container/Pod **W** via path **R** at time **T**, and how is it authenticated/authorized?"

A strong report distinguishes at minimum:

1. **Intended exposure:** who the architecture intends to allow.
2. **Declared exposure:** what Docker/Compose/Kubernetes/cloud configs specify.
3. **Observed listener:** which addresses/ports live processes bind.
4. **Effective routing/ACL:** whether packets have a path across host/LB/CNI/firewalls.
5. **Observed reachability:** safe tests from legitimate vantage points.
6. **Application access:** actual enforcement of TLS/auth/authorization.

If evidence is missing at any layer, mark it `UNKNOWN` with an investigator assigned rather than assuming `DENY`.

### 15.2. Vantage Point Matrix

| Vantage Point | Path It Tests | What It Does Not Prove |
| --- | --- | --- |
| **Same process namespace** | `127.0.0.1` and IPs inside that namespace | Whether the Internet can reach it |
| **Other container on same Docker network** | Peer communication via container IP/name | Whether a container on another network is blocked |
| **Docker host** | Host `127.0.0.1`, private host IP, published mappings | Whether remote clients via cloud firewall can reach it |
| **Authorized internal test host** | LAN/VPN path to host/private LB | Whether anonymous Internet is blocked |
| **Organization-controlled Internet client** | Public DNS/LB/firewall/Ingress path | Whether Pod-to-Pod or node-originated traffic is blocked |
| **Authorized source Pod** | ClusterIP/Pod IP/NetworkPolicy allow | Whether out-of-allowlist sources are denied |
| **Controlled denied source Pod** | NetworkPolicy negative test | That all host ingress or other protocols are denied |
| **Production gateway** | Backend routing, TLS/auth, health | That direct bypasses to NodePort/Pod IP do not exist |

Assessments require at least **one positive test** for an allowed path and **one negative test** for a prohibited path when an authorized test environment is available. Never scan wide ranges of IPs/ports; tests should target **known hosts and ports** with benign requests.

### 15.3. Inventory Table per Listener

| Field | Data to Record |
| --- | --- |
| Asset | Host/Pod/Deployment/container, owner, environment |
| Artifact | Image digest/platform, config revision, deployment timestamp |
| Listener | TCP/UDP, bind IPv4/IPv6 address, port, namespace |
| Publish | Docker host binding or Kubernetes hostPort/Service/Ingress/Gateway |
| Public edge | Public/private LB, DNS, IPv4/IPv6, firewall, source CIDRs |
| Internal traffic | Docker networks, Pod selectors, namespaces, CNI NetworkPolicies |
| Auth | TLS/mTLS, OIDC/session, app RBAC, trusted proxies |
| Intended actors | Internet/VPN/cluster/internal/job/admin |
| Effective actors | Who can actually connect based on current evidence |
| Monitoring | Access logs, flow records, policy denies, runtime listeners |
| Owner & risk | Change approver, residual exposure, next review trigger |

Logs and dashboards can reveal private IPs/internal topology; store them in access-controlled systems and never log secrets or tokens.

### 15.4. Do Not Test Only "TCP Connect Succeeded"

A SYN/SYN-ACK or HTTP 401 shows a network path reaches a listener; it **does not mean authentication was bypassed**. An HTTP 200 on `/health` also does not establish whether `/admin` enforces auth. Separate findings clearly:

~~~text
Network: TCP connect succeeded
TLS: handshake verified with expected certificate/SNI
Auth: anonymous GET /admin returned 401 (expected)
Authorization: low-privilege user denied sensitive action (expected)
Origin: request reached via approved gateway, no direct bypass observed
Scope: this vantage point, endpoint, time and protocol only
~~~

Never use exploit code, credential brute-forcing, or destructive payloads in exposure labs.

## 16. Safe Verification in Docker

### 16.1. Read Host-Published Bindings First

With Docker read permissions and a lab container:

~~~sh
# Inspect only the chosen lab container.
docker ps --filter name=api-local-lab
docker port api-local-lab

# Read port mappings without dumping full Config.Env.
docker inspect --format '{{json .NetworkSettings.Ports}}' \
  api-local-lab

# Read network mode and attached networks.
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}' \
  api-local-lab
~~~

`docker port` lists mappings Docker knows about; it does not prove the app is listening, that firewalls block remote traffic, or that no other proxy exists. `docker inspect` reveals internal metadata about container IPs/networks; do not share publicly if restricted by organizational policy.

### 16.2. Inspect Host Listeners by Namespace

~~~sh
# On a Linux lab host where the learner holds admin permissions.
ss -lnt
ss -lnu
~~~

Adding `-p` to inspect process ownership may require elevated privileges and expose sensitive info, so restrict it to lab scope. With Docker NAT forwarding, some environments do not show published ports as process listeners in `ss` because kernel rules handle NAT; never conclude "Docker did not publish" simply because a line is absent from `ss`.

### 16.3. Inspect Container Listeners Without Raising Privileges

If the image includes `ss`/`cat` and policy allows `exec`:

~~~sh
# Only your managed lab container; never add --privileged.
docker exec api-local-lab ss -lnt
~~~

If a distroless image lacks `ss` or a shell, rely on telemetry/application logs, runtime inspection, or a platform-provided controlled debug workflow. **Never swap production images or mount the host Docker socket** just to run `ss`.

### 16.4. Test from the Host Itself

~~~sh
# Connect only to the localhost lab endpoint; never scan other machines.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18080/
~~~

Possible outcomes:

- HTTP 200/204: service replied to HEAD (if route supports it).
- HTTP 401/403: port is reachable, yet auth/authorization blocks access.
- HTTP 404/405: service or proxy received the request, though path/method did not match.
- Connection refused: no listener at that target/hop or an element actively rejected it.
- Timeout: may be due to firewall, routing, hung service, or other network errors.
- TLS error: protocol/certificate/SNI mismatch, not proof the port is closed.

**Do not infer Internet exposure from a host-local test.** Test from an authorized client outside the segment/cloud boundary if required and approved by the organization.

### 16.5. Check Proxy Environment Variables

`curl` can honor `HTTP_PROXY`/`HTTPS_PROXY` and `NO_PROXY` per configuration. A request appearing direct might actually traverse a proxy. `--noproxy '*'` instructs a direct test (depending on syntax/shell); if corporate policy mandates a proxy in that environment, do not bypass policy. Record the actual path in evidence.

### 16.6. Do Not Use `docker inspect` to Conclude the Host Firewall Is Safe

Inspection reveals only configured mappings. To state "unreachable remotely", compare against firewalls/NAT, host addresses, daemon versions, IPv6 bindings, and a **negative test** from a controlled location. If Docker uses direct routing/overlays, traffic may take paths bypassing host-published ports.

## 17. Read-Only Verification in Kubernetes

### 17.1. Inspect Service/Ingress/Gateway Inventory in an Assigned Namespace

~~~sh
# Only in namespaces with read permissions; do not modify objects.
kubectl -n lab get deployments
kubectl -n lab get pods -o wide
kubectl -n lab get services -o wide
kubectl -n lab get ingress
kubectl -n lab get networkpolicy
~~~

If the cluster has Gateway API installed and the learner has read access, inspect separately:

~~~sh
# Applies only when CRDs exist and the account is authorized to read.
kubectl -n lab get gateways.gateway.networking.k8s.io
kubectl -n lab get httproutes.gateway.networking.k8s.io
~~~

A `NotFound`/`the server doesn't have a resource type` response does not mean the environment lacks public access: the cluster may use an Ingress controller, cloud LoadBalancer, NodePort, service mesh, or another setup.

### 17.2. Check Selectors and Endpoints

~~~sh
kubectl -n lab get service internal-api -o yaml
kubectl -n lab get endpointslices \
  -l kubernetes.io/service-name=internal-api

# Read Pod specs only; do not fetch Secret values.
kubectl -n lab get pods -l app=internal-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\t"}{.spec.hostNetwork}{"\t"}{range .spec.containers[*]}{.name}:{.ports}{" "}{end}{"\n"}{end}'
~~~

Service selectors may not match Pod labels, unready Pods drop from endpoints, named `targetPort`s may be wrong, or apps binding loopback cause TCP forwarding failures. `EndpointSlice` shows target addresses/ports advertised by the control plane, yet **does not prove the app is accepting connections**.

### 17.3. Inspect NetworkPolicies as a **Set**

~~~sh
kubectl -n lab get networkpolicies -o yaml
kubectl -n lab describe networkpolicy default-deny
kubectl -n lab describe networkpolicy api-ingress-from-gateway
~~~

To determine whether ingress is allowed, inspect every NetworkPolicy selecting the target Pod: **allow rules are additive**, verify selector labels, ports/protocols, CNI enforcement, host/LB routes, and network modes. The mere presence of a `default-deny` object is insufficient to prove all paths are blocked.

### 17.4. Inspect Namespace Labels and Relabeling Permissions

~~~sh
# Read namespace metadata only as permitted.
kubectl get namespace --show-labels
kubectl -n lab get pods --show-labels
~~~

With `namespaceSelector`, labels form part of the trust boundary. If an untrusted tenant holds permission to relabel a namespace to `network-role=gateway`, label-based allow policies can be abused. Thus **RBAC/admission must control who can add/modify protected labels**, not just NetworkPolicy YAML.

### 17.5. Check `port-forward` Permissions

~~~sh
# Queries RBAC for the current account only; opens no tunnel.
kubectl auth can-i create pods/portforward -n lab
~~~

This is an RBAC check by verb/subresource; it opens no ports. Also review `pods/exec`, `pods/proxy`, `services/proxy`, and other API access permissions per workflow; avoid granting broad permissions to users who only need logs.

### 17.6. Runtime Listeners Do Not Appear Directly from `containerPort`

Kubernetes API objects do not list the live sockets opened by processes. To inspect listeners, use approved runtime telemetry or debug workflows; if a lab Pod has a shell/tool and RBAC allows, run read-only `ss -lnt`. **Do not run `kubectl exec` in production just because a tutorial says so**: some organizations disable it, and spawning shells may violate policy. Approved application metrics/startup logs/netflows can be used instead.

### 17.7. Defining Scoped Verification Results

Hypothetical example:

~~~text
Target: lab/internal-api, Pod IP 10.244.2.7:8080
Desired actor:
  edge namespace Pod app=ingress-gateway -> allow
  unrelated namespace Pod -> deny
Evidence:
  NetworkPolicy CNI-supported/enforced; selectors resolved
  positive request from approved gateway returned expected HTTP status
  negative request from controlled unrelated Pod timed out/denied as expected
  TLS/auth tested at public gateway
Scope:
  IPv4/TCP/8080; this cluster and config revision
Not covered:
  direct hostNetwork/NodePort/IPv6 routes until verified
~~~

State **untested paths** explicitly; avoid claiming "there is no way from the Internet to the API" from one internal negative test.

## 18. Integrating Listener and Exposure Limits into CI/CD, Admission, and Audits

### 18.1. A Good Policy Checks Both Artifacts and Deployments

Dockerfile `EXPOSE` cannot serve as the source of truth for network exposure because deployers can publish other ports. Two control categories are needed:

- **Build-time checks:** images contain no unexpected debug servers, no secrets baked into `ENV`, and applications specify clear, safe-by-default listener configurations.
- **Deploy-time checks:** rendered Docker Compose configs, Kubernetes Services/Ingress/Gateway, `hostNetwork`/`hostPort`, cloud LBs, NetworkPolicy, and TLS/auth policies target the right actors; image digests and runtime configs are verified.

A release passing signature/provenance checks can still be misdeployed if `type: LoadBalancer` provisions a public LB for an admin API. Conversely, a Deployment protected by NetworkPolicy can still run vulnerable code needing patches.

### 18.2. Security Rule Templates by Environment

| Environment | Expected Entry Path | Recommended Policy |
| --- | --- | --- |
| Developer laptop | Local browser to dev tool | Docker publishes `127.0.0.1`; no public wildcard, verify IPv6 |
| PR CI test | Authorized runners/test clients | Ephemeral networks; no public ports published; short TTL |
| Integration/staging | Authenticated QA/VPN/gateway | Private ingress/LB, allowlists, and logging |
| Public production API | Internet only via primary gateway | Edge TLS/identity/L7 controls; backend ClusterIP + NetworkPolicy |
| Production admin UI | Staff VPN/bastion/identity proxy | No public Service/NodePort; MFA/audit and time-bound access |
| Production DB/cache | Authorized applications only | No host/public LB publishing; pod/network segmentation and DB auth |
| Metrics/debug endpoints | Specific monitoring/ops actors | Private network/localhost in right scope, auth or approved port-forward |
| Kubernetes control plane | Platform admins/cluster components | Provider/network ACLs, RBAC, TLS/audit; no exposed debug APIs |

Do not force every production service into the same public gateway pattern; an internal gRPC service or queue worker has a different attack surface. Policies must reflect **actual actors and applications**.

### 18.3. Policy-as-Code: What Automation Can Catch

CI/admission can flag or block when:

1. Compose `ports` omits `host_ip` in local-only profiles or uses wildcards for DB/admin.
2. Kubernetes Pods enable `hostNetwork`/`hostPort` without an approved exception.
3. Unapproved Services specify `type: NodePort`/`LoadBalancer` or `externalIPs`.
4. Public Ingress/Gateway lacks organizational TLS/auth/rate-limit policies.
5. Production namespaces lack baseline NetworkPolicies, or gateway selectors reference unprotected labels.
6. App/sidecar Pods open debug/metrics listeners on wildcards outside network protection.
7. Public endpoints lack owners/asset inventory entries/exception expirations.
8. Images/manifests inject secrets into exposed admin services or overly broad cloud metadata access.

Some checks cannot rely purely on YAML (CNI enforcement, cloud LB public/private schemes, runtime listeners, IPv6 routes). Thus **runtime audits + cloud policy validation + controlled connectivity tests** are needed alongside linters.

### 18.4. Exposure Verification Pseudocode

~~~text
INPUT:
  asset_id, environment, owner
  Docker/Compose/Kubernetes desired manifests
  runtime listener inventory
  host/node/cloud firewall and LB configuration
  network policy and gateway policy
  allowed actor/source matrix

require asset has owner and approved exposure purpose
enumerate all protocol families: IPv4, IPv6; TCP, UDP if relevant
enumerate all app/sidecar/mesh/hostNetwork listeners

for each listener:
  resolve effective network namespace and bind address/port
  discover Docker host publishing OR Kubernetes Service/hostPort paths
  resolve external DNS/LB/Ingress/Gateway/NodePort/direct routing
  identify actual source identities after NAT/proxy
  verify authentication, TLS and app authorization requirements
  compare each reachable actor with approved actor matrix

  if unapproved public/debug/admin path:
      fail deployment or require time-limited approved exception
  if path evidence incomplete:
      mark UNKNOWN with owner and review deadline

record exact image digest, config revisions and test vantage points
re-evaluate when listener, Service, Ingress, firewall or CNI changes
~~~

Never treat `UNKNOWN` as `PASS`. Still, a fail-closed policy needs a change/rollback plan so missing telemetry or unsupported CNI features do not cause outages. Policy rollout can proceed in phases: audit → warn → enforce for reliably measurable layers.

### 18.5. Admission Rules and Exceptions

Controllers such as Pod Security Admission, Kyverno, Gatekeeper, or other admission webhooks can restrict `hostNetwork`/`hostPort`, unsafe capabilities, registry sources, and networking resource patterns per their capabilities. However:

- `audit`/`warn` does not equal `enforce`.
- Admission on new resource creation does not automatically alter existing objects.
- Resource-specific policies must account for cluster-admin bypasses and other webhooks.
- Policies selecting namespaces by label must restrict who can edit labels.
- Ingress auth/TLS annotations and Gateway policies are implementation-specific.

When granting an exception for an ingress controller or monitoring daemon, scope it **by principal/namespace/resource/port/digest and expiration** rather than enabling wildcard exceptions for all workloads.

### 18.6. Tracking Post-Release Drift

An approved exposure posture can become invalidated when:

- An app changes its bind from `127.0.0.1` to `0.0.0.0` or `::`.
- A Compose override adds `ports`/`-P`.
- A Service switches from ClusterIP to NodePort/LoadBalancer.
- A cloud LB scheme, security group, or DNS record changes.
- A new Ingress/Gateway route forwards to a debug/admin endpoint.
- A NetworkPolicy is deleted, selects wrong Pod labels, or the CNI stops enforcing.
- Namespace labels/roles change, widening allowed sources.
- A mesh/sidecar changes intercepted/excluded ports, or an app adds a new gRPC port.
- An operator opens `kubectl port-forward --address 0.0.0.0` while debugging.

Monitoring should compare **desired vs. actual** and alert per allowed actor/port. Never equate "no Git changes" with "no effective exposure changes": cloud consoles, runtime commands, and platform controllers can also modify infrastructure.

## 19. Nine Misconfiguration Scenarios: Same Port, Different Risk

All examples are hypothetical and solely for defensive evaluation; do not exploit or scan unauthorized systems.

### 19.1. Scenario A — Developer Web Server Accidentally Public from Host

**Context:** A developer runs `docker run -p 3000:3000` on a VM with a public IP; the app binds `0.0.0.0:3000` and the framework runs in debug mode.

**Risk:** Docker can publish across all host interfaces; if the cloud firewall allows, external clients can hit a debug server loaded with features unhardened for public use.

**Fix:** Switch to `-p 127.0.0.1:3000:3000` for local labs or stop publishing; disable debug mode, and place behind an authenticated gateway if remote access is truly required. Check IPv6, daemon version, and host firewall; never declare it safe solely from the host loopback string.

### 19.2. Scenario B — Container App Binds Loopback, Kubernetes Service Repeatedly Times Out

**Context:** Pod IP `10.244.2.7`, app binds only `127.0.0.1:8080`, Service `targetPort: 8080`. `curl` from inside the app container to localhost succeeds, yet Service-to-Pod traffic times out/is refused.

**Cause:** Services typically forward to the Pod IP, not Pod loopback. The listener does not accept that address.

**Fix:** Bind the app to `0.0.0.0:8080` or the appropriate Pod IP; simultaneously add NetworkPolicies allowing only the gateway/required peers, keeping the Service ClusterIP and auth. Never fix by enabling `hostNetwork: true` or a public NodePort unnecessarily.

### 19.3. Scenario C — Admin API Has Only ClusterIP Yet Is Called by Another Pod

**Context:** Service `admin-api` is `ClusterIP` with no public Ingress. Namespace NetworkPolicy remains default-allow; another workload in the cluster is compromised and has a route to `admin-api`.

**Risk:** Internal lateral movement to the endpoint; if the API lacks auth out of "cluster trust", data leaks.

**Fix:** Apply default-deny ingress, allow only exact source namespaces/Pods, enforce mTLS and app authorization, and scope ServiceAccounts. Never treat ClusterIP as an authentication boundary.

### 19.4. Scenario D — Public Ingress Has WAF Yet NodePort Bypasses It

**Context:** Public Ingress enforces gateway auth/rate limiting; the backend Service still has a NodePort open on private/public node interfaces reachable directly by a VPC/VPN actor.

**Risk:** Gateway controls bypassed by connecting straight to `nodePort`, depending on routing/firewalls/backend app.

**Fix:** Switch the backend Service to ClusterIP if NodePort is unneeded, block unintended node ingress, enforce NetworkPolicy and backend auth. Verify NodePort reachability from authorized clients rather than testing only the Ingress URL.

### 19.5. Scenario E — IPv4 Loopback Verified, IPv6 Wildcard Still Open

**Context:** Host monitoring shows IPv4 `127.0.0.1:9100`, yet another process or the same app also binds `[::]:9100`. The cloud has open IPv6 routes/firewalls.

**Risk:** Remote IPv6 clients can connect even though remote IPv4 is denied.

**Fix:** Inventory both IPv4/IPv6 listeners, `IPV6_V6ONLY`/app bind configs, host/cloud firewalls, AAAA records, and positive/negative IPv6 tests from authorized sources. Never use `curl -4` to validate both families.

### 19.6. Scenario F — `kubectl port-forward` Exposes Admin UI on Operator Workstation

**Context:** An engineer runs `kubectl port-forward --address 0.0.0.0 svc/admin-api 18080:80` on a laptop connected to multiple networks for debugging; the service has no auth because it was meant for internal tooling.

**Risk:** The host listener can be reached by machines on other LAN/VPN segments; cluster network policies may not apply as they do to Pod-to-Pod traffic.

**Fix:** Stop unneeded `port-forward`, bind `127.0.0.1`, use approved admin auth/VPN/bastion, restrict `pods/portforward` RBAC, and audit. Never treat `port-forward` as a harmless access path.

### 19.7. Scenario G — Wrong NetworkPolicy Selector Opens Access to an Entire Namespace

**Context:** A policy intends to allow gateway Pods labeled `app=ingress-gateway` in namespace `edge`, yet writes two separate `from` elements: one `namespaceSelector` for `edge` and one `podSelector` for `app=ingress-gateway`.

**Risk:** Because entries are ORed, the policy can allow **all Pods in the `edge` namespace** or **matching-labeled Pods in the current namespace**, instead of requiring both namespace and Pod simultaneously. If attackers can edit labels, risk rises further.

**Fix:** Place both selectors inside the **same `from` item**, protect namespace labels via RBAC/admission, test allowed/denied sources, and review all additive policies.

### 19.8. Scenario H — Production Service Uses `hostNetwork` Without Host Firewall Controls

**Context:** A team switches a Pod to `hostNetwork: true` to "fix latency", while the application binds `0.0.0.0:7070` and nodes have public/private interfaces.

**Risk:** The port can appear directly on nodes; previous Service/NetworkPolicy assumptions no longer hold. Address port collisions, host service access, and node-level firewalls.

**Fix:** Roll back to Pod networking unless genuinely justified, or build an exception with dedicated node pools, host firewalls, runtime policies, labels/taints, and audits. Never downgrade risk merely because the Service remains ClusterIP.

### 19.9. Scenario I — Reverse Proxy Trusts `X-Forwarded-For` from Any Client

**Context:** An API relies on `X-Forwarded-For` to allowlist an admin IP range. The gateway does not strip incoming headers before forwarding, and the backend also has a direct path bypassing the gateway.

**Risk:** Clients can supply spoofed headers (and direct routes bypass the proxy) so application logic acts on forged IPs; auth bypass can occur if app trust is misconfigured.

**Fix:** Configure trusted proxies and header rewriting, block direct backend ingress, use application identity/authorization for admin APIs, and audit paths. Never treat untrusted headers as proof of client location.

### 19.10. Lessons from the Scenarios

| Scenario | Confused Layers | Must Verify |
| --- | --- | --- |
| A | Docker publish vs. host firewall | Host bindings, IPv4/IPv6, firewalls |
| B | Pod loopback vs. Pod IP | App listen address and Service target |
| C | ClusterIP vs. Pod-to-Pod isolation | CNI NetworkPolicy + app auth |
| D | Gateway WAF vs. NodePort direct path | All NodePort/LB/node routes |
| E | IPv4 vs. IPv6 exposure | Dual-stack listeners + firewalls |
| F | Operator laptop port-forward vs. cluster exposure | Local bind, host security, RBAC |
| G | Selector semantics vs. intended identity | AND/OR, label integrity, allowed/denied tests |
| H | Host network vs. Pod network | Host listeners/ACLs and namespaces |
| I | Proxy headers vs. trusted identity | Header normalization and direct-path protection |

A "good policy" must match **actual traffic paths**. On a diagram, two systems both show port 8080; yet app bindings, host publishing, CNI, LB, IPv6, identity, and namespaces can produce completely different risks.

## 20. Lab A — Docker: Container Loopback Bind Differs from Host Loopback

### 20.1. Objective and Safety Conditions

You will prove two points **in an isolated Docker lab**:

1. An app binding `127.0.0.1` **inside a container** typically does not receive host connections forwarded to the container IP.
2. An app binding `0.0.0.0` inside a container can serve via a Docker port mapping, while host-published address `127.0.0.1` restricts the local channel on the Docker host per runtime semantics.

Prerequisites: an authorized Linux Docker lab or Docker Desktop dev machine, no production hosts, not attached to organizational networks. An organization-vetted/digest-pinned Python image, e.g., `LAB_IMAGE` provided by the instructor:

~~~sh
# Lab preparation step; do not run with placeholder values.
LAB_IMAGE="registry.example.test/lab/python@sha256:<APPROVED_DIGEST>"
~~~

If no authorized Docker lab is available, use the prediction table in section 20.5 and describe verification steps—**do not test on live infrastructure**.

### 20.2. Create a Dedicated Lab Network

~~~sh
# Create network only in your own Docker lab.
docker network create training-bind-net
~~~

This network separates names to avoid colliding with other containers, yet **is not a sandbox against all attacks**: the Docker daemon still holds host privileges, so use only approved lab images and code.

### 20.3. Case 1: App Binds Only Container Loopback

~~~sh
# Harmless server serving only index/test files in the lab image.
docker run -d --rm \
  --name training-loopback \
  --network training-bind-net \
  -p 127.0.0.1:18081:8080/tcp \
  "$LAB_IMAGE" \
  python3 -m http.server 8080 --bind 127.0.0.1

# Test connecting only from the Docker lab host itself.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18081/
~~~

**Typical prediction on Docker bridge:** Docker forwards to the container network IP, yet the app listens only on container loopback; requests to the host-published port can fail. This does not prove the host firewall is wrong. Check `docker logs training-loopback` and listeners inside the container to confirm the server started.

If your environment has different userland proxy/desktop networking behavior, **record the observed output and runtime version** without forcing results to match predictions. Do not switch `-p` to `0.0.0.0` to "test the Internet"; keep the lab loopback-only.

### 20.4. Case 2: App Binds Wildcard Inside Container, Host Remains Loopback-Only

~~~sh
docker run -d --rm \
  --name training-wildcard \
  --network training-bind-net \
  -p 127.0.0.1:18082:8080/tcp \
  "$LAB_IMAGE" \
  python3 -m http.server 8080 --bind 0.0.0.0

# From the Docker lab host itself.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18082/

# Verify which host binding Docker reports.
docker port training-wildcard
docker inspect --format '{{json .NetworkSettings.Ports}}' \
  training-wildcard
~~~

**Prediction:** Host localhost receives a response (assuming the server started and the port was free). The container listens wildcard **within its own namespace**, which does not mean the public Internet can reach it. Evaluating remote reachability requires reviewing host IPv4/IPv6, firewalls, and authorized tests from a lab client; never scan unauthorized addresses.

### 20.5. Results Recording Table

| Check | `training-loopback` | `training-wildcard` |
| --- | --- | --- |
| App bind inside container | `127.0.0.1:8080` | `0.0.0.0:8080` |
| Host publish | `127.0.0.1:18081 → 8080` | `127.0.0.1:18082 → 8080` |
| Host localhost curl | Typically fails with bridge forwarding | Typically succeeds |
| Docker `port` | Mapping present | Mapping present |
| Remote Internet proven blocked? | **No** | **No** |
| What additional data is needed? | Daemon/network mode, actual listener, IPv6 | Firewall, daemon, remote lab test |

Explanation: `docker port` cannot tell you what the app actually listens on; `curl localhost` cannot conclude Internet exposure. **Verification requires multiple layers.**

### 20.6. Clean Up the Lab

~~~sh
# Clean up only the two containers and network you just created.
docker rm -f training-loopback training-wildcard
docker network rm training-bind-net
~~~

**Warning:** `docker rm -f` stops containers and may discard logs/state. Use only on your own training containers after recording evidence. If the lab network contains others' containers, do not delete it; ask the owner to clean up per procedure.

### 20.7. Reasoning Questions

1. Why does `-p` still appear in Docker inspect when the app binds container loopback?
2. Why is the right fix changing the app listener or proxy path, **not necessarily changing host publishing**?
3. When a host also opens an IPv6 listener, what must you check besides `curl -4`?
4. If the server uses `--network host`, how does the meaning of `127.0.0.1` change?
5. If another container attaches to the same bridge network, can it call `training-wildcard:8080` without knowing the host mapping?
6. Why does an HTTP 401 response prove the port is reachable without proving auth bypass?

## 21. Lab B — Compose: Publish Only Gateway, Never Publish Backend/DB

### 21.1. Objective

Design a simulated stack with:

- Gateway as the **sole entry point** from the Docker host, bound to `127.0.0.1:18080`.
- API on `frontend` and `data` networks, listening on `0.0.0.0:8080` **inside the container**.
- Database only on the `data` network, **with no `ports` mapped to the host**.
- No privileged containers and no real database credentials in the Compose file.

### 21.2. Compose Template with `ports` and `expose`

Use the `gateway`/`api`/`database` template from section 4.2, substituting lab image digests and real gateway/API configs. When standing up the lab, add readiness probes, data volumes, and **dummy** credentials as appropriate (never commit secrets to repos).

Read and validate configuration:

~~~sh
# In the assigned Compose lab directory, never production.
docker compose -f compose.yaml config

# Only when authorized to create Docker resources and images are vetted.
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
~~~

`docker compose config` can display interpolated variables, including sensitive data; never copy raw output into public tickets. `docker compose up` creates resources and may pull images—run only when authorized.

### 21.3. Checking Intended vs. Actual

| Actor / Path | Expected | Evidence |
| --- | --- | --- |
| Docker host → `127.0.0.1:18080` | Allowed to gateway | `docker compose ps`, host curl |
| Docker host → `127.0.0.1:5432` | No published DB mapping | `docker port`, inspect, and listener check |
| Gateway → internal API | Allowed on `frontend` | Proxy config, service DNS, and lab request |
| API → Database | Allowed on `data` | App connectivity with test credentials |
| Gateway → Database | No direct shared network | Compose effective networks, routing check |
| Unknown container on default bridge → DB | No automatic attachment/connect rights | Network attachments, Docker access controls |
| Internet → gateway/DB | Not a goal of this lab | Host/cloud firewall and authorized external vantage test if needed |

**Important:** omitting `ports` on the DB **does not prove** the host has no path to the container IP in every routing mode; it is one piece of exposure reduction paired with network isolation and host policies.

### 21.4. Three Flaws to Catch During YAML Review

1. `ports: ["5432:5432"]` unexpectedly appears in the DB service: exposes host mapping with default binding.
2. `network_mode: host` added to API: breaks bridge isolation/port-mapping assumptions.
3. Production Compose override adds `ports` to API yet nobody inspects the rendered config.

For each flaw, document newly enabled actors, impact, preventive policy, and verification via readback/CI.

### 21.5. Cleanup and PASS Criteria

~~~sh
# Only inside the lab directory; omit --volumes/-v unless data deletion is approved.
docker compose -f compose.yaml down
~~~

PASS when evidence confirms the gateway publishes only to host loopback, backend/DB do not publish, networks match design, valid connection tests succeed, and prohibited paths are verified within lab scope. Never PASS solely because the YAML contains `expose`.

## 22. Lab C — Kubernetes: Default-Deny and Authorized Ingress Sources

### 22.1. Context

In an assigned sandbox cluster:

- Namespace `lab` contains app Pod `internal-api` listening on `0.0.0.0:8080`.
- Namespace `edge-lab` contains gateway Pod labeled `app=ingress-gateway`.
- Namespace `outsider-lab` contains an **organization-managed** test client.
- CNI supports and genuinely enforces Kubernetes NetworkPolicy.
- No `hostNetwork`/`hostPort`, public NodePort, or public LB exists in the sandbox for this API.

All names/images/labels here are design illustrations. Do not create namespaces or alter policies without RBAC/approval.

### 22.2. Main Tasks

1. Design `default-deny` for namespace `lab`.
2. Write a NetworkPolicy allowing TCP/8080 ingress **only from the gateway Pod** in namespace `edge-lab` carrying a trusted namespace label.
3. Identify egress policies needed for DNS and databases if used by the API.
4. Check Service `type: ClusterIP` and `targetPort` match the app port.
5. Design a positive test from the gateway and a negative test from the outsider client.
6. Verify why gateway tests can fail if the app binds only `127.0.0.1` even when NetworkPolicy allows.
7. Check permissions to edit namespace labels and NetworkPolicy to prevent privilege escalation.

### 22.3. Illustrative Lab NetworkPolicy

Apply label `network-role=edge-lab` to `edge-lab` per platform permissions. Then sample policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-edge-lab-to-api
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: edge-lab
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

This policy must be **combined** with default-deny from section 11.2, with no other allow policies broadening sources. Remember two selectors in the same list item mean AND, unlike two separate items which mean OR.

### 22.4. Read-Only Configuration Verification Without Changing Cluster State

~~~sh
# Read-only, authorized namespaces only.
kubectl -n lab get service internal-api -o yaml
kubectl -n lab get networkpolicy
kubectl -n lab describe networkpolicy only-edge-lab-to-api
kubectl get namespaces --show-labels
kubectl -n edge-lab get pods --show-labels
kubectl -n outsider-lab get pods --show-labels
~~~

When authorized and platform-created lab clients exist, issue **benign requests** to the Service from the gateway client and outsider client; never use port scans or exploit payloads. The allowed path should return an app-appropriate HTTP status (such as 200/401/404), while the prohibited path must fail to connect per test methodology. Record test source Pod, namespace labels, CNI version, dest port, time, and result.

### 22.5. Sample Results Table

| Test | Expected Result | Investigate If Different |
| --- | --- | --- |
| Gateway Pod → API TCP/8080 | Allowed | Labels, selectors, Service endpoints, app bind, CNI |
| Outsider Pod → API TCP/8080 | Denied | Other allow policies, label spoofing, CNI enforcement |
| App in same Pod → localhost:8080 | Allowed if app binds wildcard | App startup, port, network namespace |
| Gateway → Service when app binds loopback-only | Usually fails despite allow | Listener does not accept Pod IP; does not prove deny |
| Internet client → API | No public path per lab design | Check cloud/LB/NodePort/hostNetwork; never infer from ClusterIP |

### 22.6. Negative Testing Is Insufficient If CNI Does Not Enforce

If a denied test unexpectedly succeeds, check whether the CNI supports NetworkPolicy, whether other policies allow it, whether labels match, or whether host-traffic exceptions/CNI-specific semantics apply. Never "fix" it by adding broader allow rules. If the CNI **lacks NetworkPolicy support**, objects can exist unenforced; replace with an appropriate dataplane/policy solution rather than marking PASS.

### 22.7. Lab C Rubric

| Criterion | Points |
| --- | ---: |
| Accurately distinguishes Pod IP vs. loopback/Service target | 2 |
| Default-deny and exact source/port allow | 3 |
| AND/OR selectors, protected namespace labels | 2 |
| CNI enforcement + positive/negative tests | 2 |
| Explicitly notes untested host/NodePort/IPv6 limits | 1 |
| **Total** | **10** |

## 23. Lab D — Tabletop: Finding Every Entry Path into an "Internal" Service

### 23.1. Model and Hypothetical Data

An organization runs `report-api` in production Kubernetes:

~~~text
Internet
  |
  v
Public LB: TCP 443
  |
  v
Ingress/Gateway: JWT auth + rate limit
  |
  v
Service report-api ClusterIP:80 -> Pod:8080
  |
  v
report-api Pod (10.244.4.9)
  app:       0.0.0.0:8080
  metrics:   127.0.0.1:9100

Additionally (discovered during audit):
  Service report-api-admin: NodePort 31080 -> Pod:8080
  Node private IPv4: 10.20.0.7
  Node global IPv6: 2001:db8:abcd::7  # documentation-only
  Cloud SG: allow TCP 31080 from corporate VPN CIDR
  NetworkPolicy: default allow in namespace
  One operator has access to pods/portforward
~~~

This is hypothetical data representing no real system. It is designed to show learners multiple paths to a Pod that the primary Ingress diagram hides.

### 23.2. Roles and Prompts

Split into groups: Application owner, SRE/platform, cloud network engineer, and security reviewer.

Answer:

1. What is the primary path for an anonymous Internet client to `report-api`? Does the gateway authenticate?
2. Can a corporate VPN user bypass the gateway via NodePort? What evidence is needed rather than guessing?
3. Can another Pod in the cluster call the ClusterIP/Pod IP when NetworkPolicy is default-allow?
4. Is the metrics listener `127.0.0.1:9100` reachable from a sidecar in the same Pod? Does a NodePort targeting 8080 automatically expose metrics?
5. If the Pod uses `hostNetwork: true`, how does the exposure analysis change?
6. If the IPv4 firewall blocks NodePort yet IPv6 has a different route, what must be inspected?
7. If an engineer runs `kubectl port-forward --address 0.0.0.0` to `report-api`, where does the company gain a new entry path?
8. Distinguish network reachability from JWT auth: does the NodePort path execute the same JWT middleware, or does only the gateway verify JWTs?
9. How do you restrict metrics/admin APIs while preserving valid health checks and telemetry?
10. If the cloud SG is modified, which owner and triggers must re-evaluate exposure?

### 23.3. Sample Risk Register

| Entry Path | Assumed Actor | Current Control Layer | Unknowns to Verify | Decision |
| --- | --- | --- | --- | --- |
| Public LB → Gateway → API | Internet clients | TLS/JWT/rate limit | Auth effectiveness, gateway routes | Keep approved path |
| VPN → NodePort → API | VPN members | SG/NodePort/Backend auth? | Node routing, app JWT | Consider removing NodePort or blocking |
| Peer Pod → ClusterIP | Cluster workloads | Default allow | App auth, labels | NetworkPolicy + auth |
| Same-Pod sidecar → metrics loopback | Sidecar process | Pod-local namespace | Sidecar trust, endpoint contents | Protect metric data |
| Operator laptop → port-forward | RBAC-authorized user | Kubernetes API RBAC, laptop bind | Scope/audit/host firewall | Restrict and log |
| IPv6 direct path | Authorized test source client | IPv6 firewall/routing | Network and node listeners | Verify before concluding |

### 23.4. Guided Solution

The gateway is one **entry path**, not the only one. NodePort may let VPN clients call the backend directly if routing/SG/kube-proxy allow; remove if unnecessary or restrict it while ensuring the backend does not rely solely on gateway authentication. Default-allow between Pods enables lateral connectivity per CNI routing; add NetworkPolicy and app auth. Metrics loopback is shared inside the Pod yet not exposed via NodePort 8080. `port-forward` opens a socket on the operator's machine and needs RBAC/auditing. IPv6 must be checked independently. All conclusions must cite evidence and scope.

### 23.5. PASS Criteria

Learners do not just say "switch to ClusterIP and done"—they enumerate **all ingress paths**, propose host/cloud/network/application controls at the right layers, note unknowns and safe tests, and specify owners and remediation order.

## 24. Diagnostic Table: When an Endpoint Is Unreachable or Overly Exposed

### 24.1. Symptoms, Common Causes, and Safe Next Steps

| Symptom | Common Cause | Safe Verification Step |
| --- | --- | --- |
| Host curl to localhost published port fails | Container app binds only `127.0.0.1`, app not started, wrong mapping | Docker port/inspect, app logs, container listener |
| App curl to localhost inside Pod succeeds, Service times out | App binds loopback only; wrong endpoints/targetPort or policy | Pod IP listener, Service/EndpointSlice, NetworkPolicy |
| `kubectl port-forward` succeeds yet ClusterIP fails | `port-forward` uses a separate path, possibly bypassing dataplane checks | Service endpoints, NetworkPolicy, app bind, CNI |
| ClusterIP works, external Ingress returns 404 | Wrong host/path/IngressClass/route config | Controller status, Host header, TLS/SNI, and Gateway matches |
| Public LB returns 502/503 | Backend endpoints not Ready, protocol/TLS mismatch, probe/auth error | Gateway logs, readiness, targetPort, backend reachability |
| NodePort reachable despite "gateway-only" claim | Node firewall/NetworkPolicy/host routing differs from assumption | Service type, SG, controlled direct connectivity test |
| App local IPv4 is localhost-only, public IPv6 still open | Wildcard IPv6 listener/other proxy, SG v6 allow | `ss` families, IPv6 firewall, and authorized test |
| Pod A reachable, Pod B unexpectedly denied | NetworkPolicy selectors, label drift, CNI routing, readiness | Compare effective labels/policies/endpoints |
| Default-deny NetworkPolicy present yet traffic flows | Other allow policies, host exceptions, CNI not enforcing | Read all policies, verify CNI and packet source |
| New NetworkPolicy causes DNS timeouts | Egress policy fails to allow DNS path | Resolver IP/NodeLocal DNS, UDP/TCP 53, CNI behavior |
| HTTP 401/403 after opening route | App/gateway auth working; wrong credentials or user permissions | Identity/claims and auth policy; do not open public firewall |
| Port published on `127.0.0.1` reachable by another laptop | Docker runtime/version, L2/forwarding, other tunnel/proxy | Verify daemon, IPv6, firewall, exact packet path |
| `hostNetwork` app suffers port conflict | Node listener already using port, bind conflict | Node `ss`/process inventory and Pod scheduling |
| Port missing in host `ss` yet Docker reports published | NAT/kernel forwarding instead of userspace listener | Docker inspect/port, netfilter rules, controlled request |
| Added `EXPOSE 8080` yet no external port opens | `EXPOSE` is metadata, does not publish | Inspect Docker `-p` or Kubernetes Service/Ingress |
| Private DNS only, yet service reachable by IP | DNS is not a firewall | Check public/private IPs, routes, and SGs |
| WAF logs show no requests reaching API | Bypass route via NodePort/hostPort or logging gap | Trace LB/NodePort paths, backend access logs, audit |

### 24.2. "Inside-Out" Diagnostic Order

1. **Application:** is the process running? which TCP/UDP sockets listen? bound to right IPv4/IPv6?
2. **Container/Pod namespace:** local/cross-container route? right target port/protocol?
3. **Bridge/CNI:** container/Pod IP reachable from authorized peer? policies enforcing?
4. **Host/node:** Docker publishing, host network/ports, NAT, firewalls/IPv6.
5. **Service/edge:** Service selectors/endpoints, NodePort/LB, Ingress/Gateway routes and TLS.
6. **External network:** DNS, public/private IPs, cloud SGs, VPN, ISP routes, WAF.
7. **Application identity:** authentication, authorization, client certs, forwarded headers.
8. **Operations:** config revisions, audit logs, runtime inventory, change approvals.

Evaluating inside-out prevents fixing the wrong layer: e.g., never open a cloud SG when the bug is an app binding Pod loopback; never change an app bind when the problem is gateway TLS SNI.

### 24.3. Framing a Failed Connection Test Accurately

Example:

> "From Pod `outsider-lab/client`, TCP connection to Service `lab/internal-api:80` timed out at 10:15 UTC. NetworkPolicies `default-deny` and `only-edge-lab-to-api` are active as confirmed by the CNI. This is evidence that this **vantage point/protocol/port** path was blocked at test time; direct NodePort, hostNetwork, IPv6, and port-forward paths remain unverified."

This is far more accurate than "the API cannot be reached from the outside". If testing from a host with proxy env vars or a different VPN route, record that context in the evidence.

## 25. Runbook When a Container Service Is Unexpectedly Exposed

### 25.1. Trigger Conditions

- An authorized security scanner/asset discovery detects an admin/debug port reachable outside its intended actor scope.
- A registry/deploy change adds Compose `ports` or Kubernetes NodePort/LoadBalancer.
- Cloud firewall/Ingress/Gateway opens a route without change approval.
- A NetworkPolicy is deleted or CNI enforcement fails.
- An operator laptop runs a wildcard `port-forward` to a sensitive service.
- A new runtime listener appears without a corresponding app release/change.
- Security telemetry shows requests hitting a backend while bypassing the gateway.

### 25.2. Phase 1 — Confirm Scope Without Jumping to Compromise Conclusions

1. Confirm asset/workload owner, environment, image digest, and process listener.
2. Record host/node/Pod/namespace, IPv4/IPv6, transport, port, and publishing path.
3. Identify which actors/sources could reach it per logs/firewalls/routes; separate empirically verified facts from hypotheses.
4. Check application auth/TLS, presence of debug endpoints, secrets/service accounts, and data classification.
5. Check recent changes to Docker/Compose/Helm/Service/Ingress/NetworkPolicy/cloud SGs or `port-forward`.
6. Determine the time window during which the route may have been open.
7. Escalate to a security incident if signs of actual abuse exist—never infer compromise solely from a single open port.

### 25.3. Phase 2 — Contain Exposure with Minimal Impact

Depending on asset and situation:

| Exposure | Controlled Containment Action |
| --- | --- |
| Wildcard host-published dev server | Stop dev workload or switch host publish to loopback; tighten host firewall |
| Unnecessary NodePort | Change Service to ClusterIP via change pipeline; verify backend paths |
| Unintended public LoadBalancer | Change LB scheme/source rules, block SG, switch to private LB if appropriate |
| Direct backend bypassing Gateway | Firewall/CNI policy blocks direct path; enforce auth at backend |
| Default-allow NetworkPolicy | Apply tested default-deny + precise allows; avoid cutting dependencies |
| Out-of-scope IPv6 ingress | Add v6 firewall/listener constraints; test dual-stack |
| Wildcard port-forward on laptop | Terminate tunnel; enforce localhost-only bind and narrow RBAC |
| Out-of-policy hostNetwork/hostPort | Roll back via protected deployment; review node firewall |
| Suspicious runtime listener | Preserve evidence, verify image/process identity, isolate per IR policy |

**Never run mass delete/shutdown commands in production without an owner and rollback plan.** Abrupt changes can break legitimate health checks, monitoring, webhooks, or data sync. If an active attack is underway, the incident commander balances containment with availability and evidence preservation.

### 25.4. Phase 3 — Preserve Evidence and Analyze Impact

- Registry image digest/source/provenance and deployment config revision.
- Docker events/port mappings or Kubernetes objects/events/Gateway policies.
- Cloud SG/LB/firewall/audit logs, network flow logs, and ingress access logs.
- Runtime process/listener metadata, auth failures/successes, and relevant HTTP paths.
- API credentials/workload identity scope, mounted secrets, and volumes if the endpoint could execute code or read data.
- Timestamp when the public endpoint was created and actors using it during that window.

Never copy Secret values or raw private data into reports; cite evidence IDs and restricted repositories. If credential access is suspected, coordinate rotation/revocation and investigation per policy.

### 25.5. Phase 4 — Fix Root Causes

| Root Cause | Long-Term Improvement |
| --- | --- |
| Dev `-p` without host IP | Compose/Docker linting requiring explicit loopback for local tools |
| Wrong Kubernetes app loopback bind | App config tests, proper Pod listener + CNI isolation |
| ClusterIP mistaken for a firewall | Baseline NetworkPolicy + app auth and network inventory |
| NodePort bypass | Restrict Service types/`hostPort` via admission, node/firewall controls |
| Forgotten IPv6 | Dual-stack listener/SG audits, v4+v6 test cases |
| Overbroad namespace selectors | Review AND/OR policies, protect labels, negative tests |
| Overly broad port-forward RBAC | Least-privilege access, temporary approval, auditing, and local binds |
| Unowned public LB | IaC ownership, approval, cloud config drift monitoring |
| Production debug endpoint | Disable at build/runtime or protect with trusted gateway/mTLS |
| Reverse proxy header spoofing | Trusted proxies/header normalization, block direct backend routes |

### 25.6. Closure and Review Criteria

An issue should be considered technically remediated only when:

1. Exposure path and out-of-scope actors are identified.
2. Config is updated via controlled pipeline with full auditability.
3. Positive tests on **allowed** paths still PASS.
4. Negative tests from **unauthorized** sources PASS (blocked) within a specific scope and timestamp.
5. IPv4/IPv6, TCP/UDP if relevant, NodePort/hostPort/port-forward, and direct backend paths are verified.
6. Application TLS/auth/authorization remain intact with no new bypasses.
7. Runtime listeners/Services/Ingress/NetworkPolicies/firewalls match target design.
8. Credential/data impact is assessed if the endpoint was public with notable access logs.
9. Owner, exception expiration (if any), CI/admission drift alerts, and review triggers are recorded.

**Never treat "deleted DNS" or "renamed the service to internal" as sufficient to close an issue.** Direct IP, IPv6, port-forward, or other routes may persist.

## 26. Misconceptions to Avoid When Restricting Listening Addresses

| Misconception | Correct Understanding |
| --- | --- |
| "`127.0.0.1` is always the physical machine's localhost." | Loopback belongs to the **network namespace**: container bridge, Pod, and host can differ. |
| "If the app binds `127.0.0.1` inside a container, host `-p` will always reach it." | Docker bridge typically forwards to the container IP, not container loopback. |
| "App binding `0.0.0.0` means the service is public on the Internet." | Wildcard binding in a namespace does not create host publishing, routes, LBs, or firewall allows. |
| "Dockerfile `EXPOSE 8080` opens the firewall and publishes the port." | EXPOSE is metadata; it creates neither a listener nor a host mapping. |
| "`-p 8080:8080` opens only localhost on the Docker host." | Under typical default bridges, it may publish across multiple host interfaces; specify host IP if needed. |
| "`-p 127.0.0.1:8080:8080` is always strictly unreachable from other machines." | Check Docker daemon/version, historic L2 corner cases, IPv6, routing/tunnels, and host firewalls. |
| "Without `-p`, a container can receive no traffic." | Peers on eligible networks can still call the container IP/port directly if paths permit. |
| "Compose `expose` is a firewall blocking other containers." | It creates no ACL/segmentation; networks, auth, and policies are needed. |
| "Compose `ports` only needs numbers; host binding doesn't matter." | Host IP, protocol, and runtime mapping define scope; defaults can be wide. |
| "Using `network_mode: host` is a safe fix for failed port forwarding." | It removes network namespace isolation and can bind services directly to host interfaces. |
| "`localhost` in a bridge container points to the Docker host." | It usually points to container loopback; the host gateway is a separate path needing protection. |
| "Docker `internal: true` blocks all Internet paths in every model." | If a container has another network/proxy or different driver, inspect routes and egress. |
| "A user-defined bridge isolates every container even on the same network." | Peers on the same network can usually communicate unless blocked by another policy. |
| "A Docker daemon admin cannot bypass Docker network isolation." | Daemon control is a high host privilege capable of manipulating containers/networks. |
| "`::` is IPv6 wildcard only and definitely rejects IPv4." | Depending on `IPV6_V6ONLY`, framework, and kernel, IPv4-mapped traffic may be handled. |
| "Testing IPv4 is enough; IPv6 defaults similarly." | IPv4/IPv6 have separate sockets, routes, firewalls, and LB rules. |
| "If a host lacks public IPv4, no port can be public." | The host may have routable IPv6 or be published via LB/reverse proxy. |
| "No public DNS means no public endpoint." | Endpoints remain reachable directly by IP. |
| "`containerPort: 8080` in a Pod opens a port automatically." | Only declarative metadata; the app must listen and a Service/route is needed for external access. |
| "Inside the same Pod, each container has its own localhost." | Standard containers share the Pod network namespace/loopback. |
| "Kubernetes Service creates a listener inside the app." | It routes to endpoints; the app must listen on the right Pod address/port. |
| "A ClusterIP Service means only the app owner can access it." | ClusterIP provides neither auth nor default-deny between Pods. |
| "NodePort is always safe because nodes sit in a VPC." | VPN/peering/LBs/direct routes and node firewalls can let other actors reach it. |
| "All LoadBalancer Services are Internet-facing." | Internal LBs, provider-specific schemes, firewalls, and subnet configs exist; verify live state. |
| "`loadBalancerSourceRanges` always blocks NodePort across all providers." | Enforcement varies by provider/dataplane; inspect other paths. |
| "`externalTrafficPolicy: Local` is a source-IP firewall." | It adjusts traffic routing/source-IP preservation per mode, not an ACL. |
| "An existing Ingress YAML means the controller exposed the route." | Active controller/Gateway, LB, class, and policies must be enforcing. |
| "If the Gateway uses TLS, the backend needs no auth." | Direct backend paths or compromised internal clients still require authorization and suitable mTLS. |
| "Port 443 guarantees proper TLS termination." | TLS requires real configuration at LB/gateway/app; port number is just a convention. |
| "`X-Forwarded-For` always reflects the real client address." | Client-sent headers can be spoofed if proxy chains/normalization are misconfigured. |
| "A NetworkPolicy object guarantees the CNI is blocking." | Requires plugin support/enforcement and verified allowed/denied paths. |
| "No NetworkPolicy means default-deny." | In most Kubernetes semantics, Pods unselected by policy are permitted traffic. |
| "Later NetworkPolicies override earlier ones." | NetworkPolicy allow rules are **additive**, not ordered deny/allow ACLs. |
| "Two `from` items with `namespaceSelector` and `podSelector` equal one item with both." | Two items are OR; same item is AND—dramatically different breadth. |
| "Namespace labels used as security identity need no protection." | Actors able to relabel can subvert policies; RBAC/admission is required. |
| "Ingress NetworkPolicy replaces HTTP path/role authorization." | NetworkPolicy is primarily L3/L4, unaware of tenant JWTs or standard path semantics. |
| "Default-deny ingress also blocks all egress." | Both directions must be defined and verified independently. |
| "NetworkPolicy treats host, `hostNetwork`, and NodePort traffic like Pod-to-Pod." | Dataplane/NAT/host traffic semantics differ; host/cloud firewalls and CNI-specific checks are needed. |
| "One negative test proves no other path exists." | Tests are scoped to vantage point, family, port, time; bypass paths must still be checked. |
| "`kubectl port-forward` opens no port on the operator machine." | It opens a listener on the calling machine; local default can be overridden to wildcard. |
| "`port-forward` is always blocked by NetworkPolicy like Pod-to-Pod." | It traverses API server/kubelet paths that may bypass dataplanes; RBAC/auditing are needed. |
| "Blocking inbound ports solves all SSRF." | SSRF executes outbound from inside the process; input, egress, and identity controls are required. |
| "A non-public service means queue/file inputs are trustworthy." | External actors can inject data via APIs, queues, object storage, or compromised peers. |
| "A 401 response means the port is unreachable." | HTTP 401 shows L7 responded and auth denied it; the network path reached an endpoint. |
| "Successful localhost `curl` means remote clients can connect." | Local tests do not check host/cloud firewalls or LB routes. |
| "Port absent in host `ss` means Docker did not publish." | NAT/filter rules can forward without a userland listener process. |
| "Closing public DNS closes the endpoint." | Direct IP/NodePort/routing paths still exist unless network paths are fixed. |
| "Switching Service to ClusterIP fixes listener code and auth." | It changes one routing path, not listeners/authorization/other paths. |
| "If a debug endpoint leaks, delete logs immediately to eliminate risk." | Preserve evidence per IR policy prior to cleanup, balancing containment. |

## 27. Review Questions and Suggested Explanations

**Question 1. Where does `127.0.0.1` inside a Docker bridge container point?**  
To the loopback of that container's network namespace, not the Docker host by default. Host forwarding to the container IP usually fails to connect if the server listens only on container loopback.

**Question 2. Is `0.0.0.0` on a server an address clients should connect to?**  
No. It is a server-side wildcard bind inside the IPv4 namespace; clients must use a specific routable address.

**Question 3. Is a container app binding `0.0.0.0:8080` automatically public on the Internet?**  
No. Host publishing/CNI/LB/routing and firewall paths are required. However, it can be reachable by network peers if policies permit.

**Question 4. Why is `EXPOSE 8080` insufficient for accessing an application?**  
It only declares metadata; the app must listen and an appropriate network/publishing path must exist.

**Question 5. How do `-p 8080:8080` and `-p 127.0.0.1:8080:8080` differ?**  
The first typically publishes across default host interfaces; the second requests IPv4 host-loopback only. Check runtime/version/IPv6/firewalls to confirm.

**Question 6. Why can a Docker port mapping exist while `curl` still fails?**  
App not started, listener bound only to container loopback, wrong target port, protocol mismatch, or firewall/network runtime issues. Port mapping does not create an app listener.

**Question 7. Does omitting `ports` for a database in Compose stop the API container from calling the DB?**  
No. If API and DB share a network with proper routing and DB listener/auth, the API can connect via container name/IP.

**Question 8. Can `expose` in Compose serve as an ACL?**  
No. It does not replace network separation, DB authentication, or firewall policies.

**Question 9. What does `internal: true` in a Docker network protect?**  
It requests internal network isolation per driver/runtime, restricting external routing, yet is not authentication and does not block same-network peers or paths from a second network.

**Question 10. How does Docker host networking change `127.0.0.1`?**  
The container shares the host namespace where supported, so loopback is host loopback; wildcard listeners bind host interfaces, and bridge `-p` mappings no longer apply the same way.

**Question 11. What are `::1` and `::`?**  
`::1` is IPv6 loopback; `::` is IPv6 wildcard. Check `IPV6_V6ONLY` to determine whether IPv4-mapped connections are accepted.

**Question 12. Why is testing `curl -4` insufficient for dual-stack?**  
Because IPv6 sockets, routes, firewalls, and LB rules can behave independently; check `-6` and IPv6 public/loopback paths within authorized scope.

**Question 13. Is `containerPort` in a Deployment a firewall rule?**  
No. It is a port declaration used by metadata/controllers, opening neither sockets nor external exposure.

**Question 14. Why does a Service reaching a Pod IP fail to reach an app binding only Pod loopback?**  
Services typically forward to the Pod IP address; a `127.0.0.1` listener accepts only local traffic inside the Pod namespace. Bind Pod IP/wildcard appropriately and use NetworkPolicy to restrict callers.

**Question 15. Can two containers in the same Pod call each other via localhost?**  
Normally yes, because they share the Pod network namespace. That is not a boundary between sidecar and app.

**Question 16. Does ClusterIP block all other Pods from reaching a Service?**  
No. If routing exists and neither NetworkPolicy nor app auth blocks it, cluster-internal peers can connect.

**Question 17. Can a NodePort bypass a public gateway?**  
Potentially yes if `nodePort` is reachable and the backend lacks identical auth; inspect firewalls, routing, policies, and app auth rather than inferring from Service type alone.

**Question 18. Is a LoadBalancer always public?**  
No. Providers offer internal schemes/subnets, though effective LB addresses/firewalls/routes must be verified rather than trusting annotations.

**Question 19. Does `externalTrafficPolicy: Local` block the Internet?**  
No. It is a routing policy for external traffic, not an ACL/auth rule.

**Question 20. Does an Ingress resource need a controller?**  
Yes. The resource expresses intent; an implementing controller/Gateway and LB must exist with matching classes/rules.

**Question 21. Why is gateway TLS insufficient for admin endpoints?**  
Direct backend paths or internal attackers can bypass the gateway; admin still needs authorization, least-privilege identities, and network restrictions.

**Question 22. Why must `X-Forwarded-For` never be trusted blindly?**  
Headers can be forged by clients; restrict trusted proxy hops and strip/rewrite incoming headers at the edge.

**Question 23. If no NetworkPolicy is declared in a namespace, is traffic denied by default?**  
Usually not. With a supporting CNI, a Pod not selected by a directional isolation policy generally permits traffic.

**Question 24. What does a policy with `podSelector: {}` and `policyTypes: [Ingress, Egress]` without rules mean?**  
Within the policy's namespace, it isolates both ingress and egress for all selected Pods, except traffic permitted by other allow policies or dataplane exceptions.

**Question 25. Why are NetworkPolicies with allow rules not evaluated in priority order?**  
Kubernetes NetworkPolicy allow semantics are additive; there is no standard deny precedence where a later policy overrides an earlier one.

**Question 26. What do two selectors in the same `from` list item mean?**  
`namespaceSelector` and `podSelector` in the same item are ANDed; two separate list items form a broader OR set.

**Question 27. Why must gateway namespace labels be protected?**  
An actor changing a namespace label to a trusted value can make their Pods match allow policies. RBAC/admission is needed to govern protected labels.

**Question 28. Does NetworkPolicy protect against all traffic from nodes?**  
Not by default. `hostNetwork`/node-originated/NAT semantics depend on the dataplane; host/cloud firewalls and CNI-specific validation are needed.

**Question 29. Does NetworkPolicy replace JWT/role authorization?**  
No. It filters primarily L3/L4 by IPs/selectors/ports, without verifying user/tenant identities or HTTP actions.

**Question 30. What is the risk of `kubectl port-forward --address 0.0.0.0`?**  
It can bind port-forwarding across all IPv4 interfaces on the operator's machine, exposing an access path to other machines depending on firewalls; `port-forward` RBAC/auditing also matters.

**Question 31. Why might `port-forward` succeed while Pod-to-Pod is blocked by NetworkPolicy?**  
`port-forward` uses the API server/kubelet path per implementation, potentially bypassing Pod-to-Pod dataplane rules; that is not proof NetworkPolicy is broken.

**Question 32. Why does blocking ingress fail to prevent SSRF?**  
SSRF causes the application itself to initiate outbound requests to internal/metadata endpoints, requiring input, egress, cloud IAM, and target validation controls.

**Question 33. In labs, is HTTP 401/403 a "closed port" or an "HTTP response received"?**  
It indicates an HTTP server/gateway answered and auth/authorization denied access, not an unreachable port.

**Question 34. Why does `ss -lnt` on the host not show container listeners?**  
Because the socket resides in the container namespace and Docker forwarding can use NAT instead of a host listener process.

**Question 35. Is checking `docker port` enough to conclude a server is public?**  
No. It shows mapping intent/runtime; host/IPv6/firewalls/routes, app listeners, and client vantage points are needed.

**Question 36. If a DNS record is deleted, does a public NodePort close automatically?**  
No. Direct IP/routing paths can persist. Fix the actual Service/firewall/LB path.

**Question 37. Why does a single negative Pod test fail to prove the whole cluster is isolated?**  
It checks only one source/namespace/protocol/timestamp; host traffic, other policies, IPv6, and alternate paths may remain open.

**Question 38. When a Pod Service times out, which layers should be checked before opening a security group?**  
App listener on Pod IP/port, EndpointSlice, readiness, Service `targetPort`, NetworkPolicy, and CNI. Opening an SG will not fix an app bound to Pod loopback.

**Question 39. Can metrics/debug endpoints be made public if password-protected?**  
Only under strict risk assessment and policy. Better to keep them private and restrict access via VPN/gateway/mTLS; passwords do not replace network controls, auditing, and rate limiting.

**Question 40. What is the difference between "network reachable" and "authorized access"?**  
Network reachable proves a path reaches a listener; authorized access requires identity, authentication, and application authorization to perform actions.

**Question 41. Why might host firewall `INPUT` fail to block Docker-published ports?**  
Published traffic can traverse DNAT/`FORWARD` chains or eBPF dataplanes depending on implementation. Inspect effective packet paths rather than a single chain.

**Question 42. If a Kubernetes `hostNetwork` Pod binds wildcard, what changes?**  
The listener uses the node namespace and can become reachable on node interfaces; Pod-network Service/NetworkPolicy assumptions usually no longer suffice.

**Question 43. When can a conclusion that "listening addresses are restricted" become invalid?**  
When app listeners/configs, Docker bindings, Service types, Ingress/Gateway, firewalls, IPv6, CNI, namespace labels, operator tunnels, or image revisions change.

**Question 44. What is the minimum methodology to close an exposure finding?**  
Assign asset/owner, map effective paths, remediate per policy, run positive tests for allowed paths and negative tests for denied paths from valid vantage points, check dual-stack/bypasses, and save evidence.

**Question 45. Why can a signed image with zero Critical CVEs still be misexposed?**  
Artifact trust is separate from deployment network exposure. A clean image can still run a debug route publicly via NodePort or a misconfigured proxy; both supply chain and runtime networking must be checked.

## 28. Checklist for Implementing and Verifying Listening Address Restrictions

### 28.1. Application and Container Listeners

- [ ] Complete inventory of application, sidecar, metrics, debug, and admin listeners, including TCP/UDP.
- [ ] Recorded whether each socket belongs to **host, Docker container, or Kubernetes Pod network namespace**.
- [ ] Each listener has an owner, business purpose, intended actors, and authentication policy.
- [ ] Listeners not requiring remote access bind loopback **in the right namespace**; never confuse container loopback with host loopback.
- [ ] Backends accepting Service/proxy traffic bind proper Pod/container interfaces, using firewalls/NetworkPolicy to restrict sources.
- [ ] Do not assume `EXPOSE`, `containerPort`, or an "internal" label opens/closes network access on its own.
- [ ] IPv4 `127.0.0.1`/`0.0.0.0` and IPv6 `::1`/`::` evaluated independently.
- [ ] Checked `IPV6_V6ONLY` and IPv4-mapped connections when using IPv6 wildcards.
- [ ] Debuggers, profilers, and metrics/admin APIs enforce authentication/trusted channels or are disabled in production.
- [ ] Application Host/Origin, trusted proxy headers, TLS/mTLS, and authorization configured appropriately.
- [ ] Secret values never printed on metrics/debug endpoints or exposed logs.
- [ ] Image digests/config revisions/runtime listener evidence logged for post-release re-evaluation.

### 28.2. Docker, Compose, and Host

- [ ] Docker `-p` mappings explicitly list host IP, port, and protocol; avoid default wildcards for dev/admin tools.
- [ ] `-P`/`--publish-all` restricted or reviewed where it could open unintended ports.
- [ ] Compose `ports` vs. `expose` properly understood; databases/caches/workers generally need no host publishing.
- [ ] Final rendered Compose config verified, not just individual override files.
- [ ] Dev/local-only ports published to host loopback with verified Docker/daemon versions.
- [ ] Docker bridge peers/network attachments reviewed, not just published ports.
- [ ] Services split across frontend/data networks, attached only to required networks.
- [ ] `internal: true` verified per driver, not treated as auth or guaranteed blocker of all egress.
- [ ] No `--network host` outside approved scope; where present, host listeners/firewalls verified.
- [ ] Host gateway/`host.docker.internal`/direct routing do not accidentally expose admin APIs.
- [ ] Host IPv4/IPv6 interfaces, firewall/NAT forwarding, and Docker-generated rules verified active.
- [ ] Docker rootless/Desktop/Swarm/overlay network differences accounted for per live runtime.
- [ ] Docker daemon/socket never granted to untrusted containers that could bypass segmentation.

### 28.3. Kubernetes Pods and Services

- [ ] Pod app listeners accept connections on the Pod IP with right protocol/port.
- [ ] Same-Pod sidecars treated as actors capable of accessing Pod-local loopback.
- [ ] `containerPort`, Service `port`, `targetPort`, and EndpointSlices match properly.
- [ ] `ClusterIP` never treated as authentication or a Pod-to-Pod firewall.
- [ ] `NodePort`/`LoadBalancer`/`externalIPs` inventoried with clear owners and approvals.
- [ ] Backends have no direct NodePort/LB bypass when intended to be accessed solely via gateway.
- [ ] `hostNetwork` and `hostPort` forbidden by baseline or covered by narrow exceptions.
- [ ] Cloud LBs genuinely internal/public as required; provider-specific annotations verified.
- [ ] `loadBalancerSourceRanges`/cloud security groups/node firewalls verified with live traffic.
- [ ] NodePort address ranges, node interfaces, IPv4/IPv6 routes, and firewalls checked.
- [ ] Active Ingress/Gateway controllers enforce routes, not just YAML resources.
- [ ] Edge TLS/SNI certificates, backend protocols, and auth policies verified.
- [ ] Client-supplied `X-Forwarded-*` headers never trusted outside the trusted proxy chain.
- [ ] Health/metrics endpoints reachable only by required actors.

### 28.4. NetworkPolicy and Trust Boundaries

- [ ] CNI supports/enforces NetworkPolicy, with version/dataplane documented.
- [ ] Default-deny ingress/egress exists per policy scope, with dependencies intentionally allowed.
- [ ] NetworkPolicies evaluated as an **additive set of allow rules**.
- [ ] `namespaceSelector` + `podSelector` in the same peer item follow AND logic; peer lists do not widen unintentionally.
- [ ] Namespace/Pod labels used as trust boundaries have edit permissions governed by RBAC/admission.
- [ ] DNS/NodeLocal DNS, cloud endpoints, telemetry, and DB egress accounted for per architecture.
- [ ] Ingress from hosts, `hostNetwork`, NodePort/LB, and CNI-specific exceptions evaluated separately.
- [ ] Positive paths tested from gateway/approved Pods and negative paths tested from controlled outsider Pods.
- [ ] Source identity checked post-NAT/proxy; never assume NetworkPolicy sees original client source IP.
- [ ] NetworkPolicy does not replace required application auth, tenant authorization, or mTLS.
- [ ] Service mesh bypass/excluded ports and sidecar behaviors reviewed if deployed.
- [ ] SSRF egress paths to metadata/internal APIs restricted via network + input + IAM.

### 28.5. Tunneling, Testing, and Monitoring

- [ ] `pods/portforward`, `pods/exec`, and proxy subresource RBAC restricted with active auditing.
- [ ] `kubectl port-forward` defaults to/remains local-only; wildcard host binds require justification and expiration.
- [ ] SSH tunnels/VPNs/bastions enforce identity, MFA, approval, logging, and proper scope.
- [ ] `ss`, Docker mappings, Kubernetes Service/NetworkPolicy, and cloud firewalls cross-checked rather than relying on one source.
- [ ] IPv4/IPv6 and TCP/UDP tested per actual ports; never infer from a single test.
- [ ] Positive tests for allowed actors and negative tests for denied actors run against authorized targets/vantage points.
- [ ] TCP reachability, TLS, HTTP status, and app authorization distinguished clearly.
- [ ] Logs/flow records/Ingress metrics can map requests back to exact listeners/workloads.
- [ ] Drift alerts enabled for app listeners, Docker port mappings, Service types, LBs/SGs, Ingress/Gateway, NetworkPolicies, and labels.
- [ ] Incident response includes owners, evidence preservation, credential rotation, and rollback plans.
- [ ] Exceptions specify exact asset/actor/port/protocol/time scopes and expiration dates.
- [ ] Zero critical unknown exposures lack an owner or deadline.

### 28.6. Copyable Exposure Assessment Form

~~~text
NETWORK EXPOSURE ASSESSMENT
Assessment ID / UTC timestamp:
Service / owner / environment:
Image digest / deployment revision:
Host / node / namespace / Pod / container:

Application listeners:
  TCP/UDP and protocol:
  Network namespace:
  IPv4 bind address + port:
  IPv6 bind address + port:
  Runtime listener evidence ID:

Docker or Kubernetes publishing:
  Docker -p / Compose rendered ports (if applicable):
  Docker networks / network_mode / host gateway:
  Pod hostNetwork / hostPort:
  Service type / ports / EndpointSlices:
  Ingress / Gateway / LB / DNS:
  Public/private IPv4 and IPv6 paths:

Network controls:
  Host or node firewall and cloud SG/NACL:
  Namespace / Pod labels and NetworkPolicies:
  CNI and enforcement mode:
  Auth / TLS / mTLS / L7 authorization:
  Egress and SSRF restrictions:
  Operator tunnels and port-forward RBAC:

Intended actors:
  Allowed source identities / addresses:
  Denied actors / addresses:

Verification:
  Positive test source / destination / time / result:
  Negative test source / destination / time / result:
  IPv4/IPv6 and TCP/UDP coverage:
  Direct backend bypass checked?:
  Limitations / unverified paths:

Decision:
  PASS / FAIL / UNKNOWN:
  Reason and supporting evidence:
  Remediation / owner / approver / deadline:
  Exception scope and expiry, if any:
  Re-review triggers and monitoring:
~~~

Never put passwords, private keys, Secret values, personal data, or raw sensitive payloads into the form. Reference authorized audit/telemetry sources instead.

### 28.7. PASS Conditions Must Be Scoped

Acceptable statement example:

> "In sandbox cluster X, config revision R, and image digest D, the backend API listens on TCP/8080 on the Pod IPv4 address, selected by a ClusterIP Service. CNI policies were verified: the gateway Pod from the protected namespace can call the API; a controlled outsider Pod fails to connect. Public Ingress exposes only HTTPS/443 via the gateway with auth; no NodePort/hostPort/hostNetwork was found for the API within checked scope. **Direct IPv6 paths and operator tunnels have not yet been verified**, so those two items remain UNKNOWN with an owner and deadline."

Unacceptable statement:

> "The app listens on 0.0.0.0, yet it is definitely safe because it uses ClusterIP and we tested localhost."

Flaw in the second statement: it ignores Pod-to-Pod traffic, CNI policies, public gateways, NodePorts, firewalls, IPv6, and TLS/auth. Security requires **path-based evidence**, not an isolated attribute.

## 29. Conclusion: Close Unnecessary Paths, Keep Authorized Paths

Restricting listening addresses is not simply changing every listener to `127.0.0.1`. On a Docker bridge, the server must accept on the container IP or wildcard for host port forwarding to work; host publishing should then be constrained to `127.0.0.1` for local tools. In Kubernetes, backends generally need to listen on Pod IP/wildcard so Services can reach them; external paths are governed by **Service types, NetworkPolicy/CNI, node/cloud firewalls, Ingress/Gateway, and application authentication**. Pod-local loopback is shared among containers in a Pod, and IPv6/`hostNetwork`/`port-forward` can create distinct paths easily overlooked.

The strongest approach traces **actor → network path → listener → auth/authorization → asset**; records intended exposure, reads effective configs, observes runtime state, and tests both positive and negative connections from authorized vantage points. Use policy-as-code/admission to prevent overly broad configs; monitor drift and keep runbooks ready when endpoints unexpectedly become public. Above all, **never treat ClusterIP, EXPOSE, an "internal" tag, missing DNS, or a single localhost curl as proof of isolation**.

In DevSecOps container security, managing network surface is a defense layer operating alongside **image provenance, vulnerability scanning, secrets, Linux least privilege, runtime monitoring, and incident response**. Lower-exposure endpoints reduce attack opportunities, yet code vulnerabilities still require patching and authorized actors still require authentication, authorization, and monitoring. The ultimate goal is **the right service, the right callers, the right ports, and the right boundaries — with repeatable verification whenever the environment changes**.
