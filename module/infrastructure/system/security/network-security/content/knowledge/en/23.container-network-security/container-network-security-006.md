# Limiting Exposed Ports in Images: From Dockerfile to Container Network Boundaries

An application image only needs to accept HTTPS through a reverse proxy, yet its Dockerfile declares multiple ports such as 8080, 9090, and 5005. When operations runs the image with automatic port publishing or deploys it into an overly permissive container network, administrative, metrics, or debug services can become accessible from unintended sources. Conversely, an application may **declare no `EXPOSE` at all** while still listening and getting published to the Internet via runtime configuration. Both situations highlight a core truth: **limiting exposed ports in an image is part of attack-surface governance, not a firewall mechanism**.

The topic **"Limiting Exposed Ports in Images"** requires understanding the role of **`EXPOSE` metadata in Docker/OCI images**, and the distinction between ports that are **declared**, **listening**, **mapped to the host**, and **actually reachable over the network**. Sound defense does not stop at deleting one Dockerfile line: it requires minimal image design, deliberate runtime configuration, trust-boundary network policies, eliminating debug/management listeners, and post-deployment verification.

Within the **SECURITY_NETWORK_SECURITY** module, this topic belongs to the **Container Network Security** chapter, connecting to network segmentation, firewalls, TLS/mTLS, VPNs, IDS/IPS, traffic monitoring, and cloud architecture. Commands use hypothetical image, container, and hostname values; practice only on **authorized lab machines or systems**. Never port-scan external assets or expose experimental containers on public networks just to test.

> **Core takeaway:** Dockerfile **`EXPOSE` does not open or publish ports**. Removing `EXPOSE` **does not stop a process from listening** and does not stop operators from publishing ports with **`-p`**. Real protection comes from **binding the right interfaces in the app, controlled runtime publishing, network segmentation, firewalls/network policies, authentication, and connectivity testing**.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **image metadata, process listening sockets, container ports, host published ports, and network reachability**.
2. Explain **Dockerfile `EXPOSE`**, **`docker run -p/-P`**, **Docker Compose `expose`/`ports`**, and the impact of each choice.
3. Identify when administrative, metrics, debug, or database ports **should not appear in the network contract** of a production image.
4. Analyze differences across **`127.0.0.1`, `0.0.0.0`, `::`, Pod IP, host IP**, and TLS termination points.
5. Understand the effects of **bridges, user-defined networks, host networking, rootless mode, port forwarding, and host firewalls**.
6. Distinguish Kubernetes **`containerPort`** metadata from actual access rights; identify the roles of **Services, Ingress/Gateway, `hostPort`, `hostNetwork`, NetworkPolicy, and cloud firewalls**.
7. Build a **port inventory**, **ALLOW/DENY** matrix, drift checks, and CI/CD or policy-as-code image/runtime controls.
8. Safely inspect with **`docker image inspect`, `docker ps`, `docker port`, `docker inspect`, Compose `config`, and `kubectl`** within authorized scope.
9. Investigate unexpected ports, missing port mappings, bind failures, or exposed internal services **without confusing `EXPOSE` metadata with reachability**.

## 2. Five Concepts That Must Never Be Equated

A port can be **declared**, **opened by a process**, **published**, **routable**, and **actually usable by a caller**—those are five distinct states.

| Concept | Who Controls It? | Does It Prove Internet Accessibility? |
|---|---|---|
| **Declared / `EXPOSE`** | Dockerfile or image config | **No**: contract/documentation metadata only |
| **Listening** | Process and socket bind in the network namespace | **No**: still depends on interface and policies |
| **Published** | Runtime/orchestrator configuring port forwarding/binding | **Not alone**: depends on host IP, routing/firewall |
| **Reachable** | Network path + ACL/SG/firewall + listener | Transport may connect, still unauthenticated |
| **Authorized** | TLS/mTLS, tokens, IAM, and application policies | Must be verified per user/workload |

~~~text
      Dockerfile image metadata
         EXPOSE 8080/tcp
                 |
                 v
       Container runtime process
       listen 0.0.0.0:8080
                 |
                 v
       Host port mapping (if any)
       127.0.0.1:18080 -> 8080
                 |
                 v
       Host firewall / SG / routing
                 |
                 v
         Client application
       authentication / authorization
~~~

The diagram shows **independent conditions**, not a mandatory sequence. An app can **listen without `EXPOSE`**, and the runtime can **publish even when the image omits `EXPOSE`**. Conversely, an image may declare `EXPOSE` with no process listening, leaving no service on that port.

### Quick Example

~~~text
Image metadata:  EXPOSE 8080/tcp
Process:         listens only on 127.0.0.1:8080 inside container
Docker publish:  -p 18080:8080
Host firewall:   allows TCP/18080 from test network

Likely outcome: host port is published, yet forwarded connections
fail to reach the app if it binds only container loopback.
~~~

The key detail is that **a container's `127.0.0.1` is not the host's `127.0.0.1`** in standard bridge mode.

## 3. What Does Dockerfile `EXPOSE` Actually Do?

A Dockerfile might state:

~~~dockerfile
FROM example-runtime:stable
WORKDIR /app
COPY app/ /app/
EXPOSE 8080/tcp
CMD ["./server"]
~~~

**`EXPOSE 8080/tcp`** declares that the image is expected to serve on TCP/8080. It **does not start a process**, force a process to bind TCP/8080, alter host firewalls, publish host ports automatically, or certify the application as secure.

### Common Syntax

~~~dockerfile
EXPOSE 8080
EXPOSE 8080/tcp
EXPOSE 8125/udp
EXPOSE 8080/tcp 8125/udp
~~~

When the protocol is omitted, standard Dockerfile `EXPOSE` defaults to **TCP**. **TCP and UDP on the same port number are distinct**; declaring TCP/53 does not declare UDP/53.

### `EXPOSE` Is Not a DENY Rule

| Image Metadata | What the Runtime Can Still Do |
|---|---|
| `EXPOSE 8080` | Run without publishing any port |
| `EXPOSE 8080` | Publish with **`-p 127.0.0.1:18080:8080`** |
| No `EXPOSE` | Still publish **`-p 18080:8080`** |
| `EXPOSE 8080, 9090` | Publish only 8080 if runtime is configured that way |
| `EXPOSE 8080` | Process may not listen at all; publishing creates no server |
| `EXPOSE 8080` | Containers on a permitted network can still hit the listening port without host publishing |

**Deleting `EXPOSE 9090` from a Dockerfile does not close a metrics endpoint if the process still listens on `0.0.0.0:9090` and peers can route to the container.** Control the actual listener, namespace, and network policy.

## 4. Why Still Limit `EXPOSE` Metadata?

Even though `EXPOSE` is not a firewall, accurate declarations remain valuable for security and operations:

1. **Documentation contract:** clearly communicates which ports an image is designed to serve.
2. **Preventing accidental auto-publishing:** certain invocations such as **`docker run -P`** rely on `EXPOSE` to choose which ports to publish.
3. **Reducing deployment confusion:** operators do not mistake debug/management ports for public APIs.
4. **Image provenance checks:** CI can flag unexpected `EXPOSE` additions in newly built images.
5. **Shrinking config surface:** keeps unnecessary ports out of Compose/Kubernetes/Helm templates.
6. **Owner review:** catches base images or dependencies bringing unwanted service metadata.

Still, evaluate the **security outcome** accurately:

~~~text
Removed EXPOSE 9090?
          |
          +-- Yes -> Less metadata
          |
          +-- Process still listens on 9090?
          |        |
          |        +-- Yes -> Surface still exists
          |
          +-- Host/pod/peer can still reach 9090?
                   |
                   +-- Yes -> Policy/runtime/app fix required
~~~

**The highest-value action** is removing unnecessary listening services, narrowing interfaces, omitting host publishing, blocking unauthorized network paths; `EXPOSE` is just the declaration layer.

## 5. Threat Model: Which Ports Introduce Risk?

Not every port carries equal risk; risk depends on **the listening service, network position, data served, authentication, process privileges, and exploitability**.

| Endpoint Type | Examples | Typical Threats |
|---|---|---|
| **Public application** | HTTP/gRPC on 8080, 8443 | AuthN/AuthZ bugs, WAF bypass, DDoS |
| **Admin UI/API** | Management HTTP on 9000/9090 | Unauthorized config changes or sensitive data access |
| **Debug agent** | Remote debugger 5005 | Process takeover or runtime inspection if unprotected |
| **Metrics** | Prometheus-style metrics on 9090 | Exposing topology, internal labels, workload state |
| **Health endpoint** | `/health` on app port or separate port | Dependency detail leakage or heavy-probe abuse |
| **Database/broker** | PostgreSQL 5432, Redis 6379, or custom service | Data access or abuse when auth/network policy is weak |
| **Service discovery/control plane** | Various TCP/UDP ports by system | Metadata exposure, control manipulation |
| **Sidecar/service mesh** | Inbound/outbound listeners, admin ports | Policy bypass or xDS/admin exposure if misconfigured |

Port numbers are **conventions**, not proof of function. An HTTP server can run on 5432, and PostgreSQL can bind any configured port. Assessment requires inspecting **real processes, socket binds, and permitted network flows**, not guessing by port number.

### Design Questions

- Should this endpoint accept connections from **the Internet, host, same Pod, cluster, VPN, private services, or monitoring**?
- Who handles **authentication and authorization**?
- Is a separate listener needed, or can a **sidecar/Unix domain socket/reverse proxy** inside the trust boundary handle it?
- If metrics are strictly internal, should they **bind loopback** and use a trusted collector rather than opening to the subnet?
- When scaling replicas, do **auto port-mapping, `NodePort`, `hostPort`, or `hostNetwork`** alter access scope?

## 6. Build a Port Inventory Before Editing Images

Do not start from "just `EXPOSE 8080`." First inventory every listener and its consumers.

| Field | Meaning |
|---|---|
| Image name + immutable digest | Pinpoints exact image version |
| Dockerfile/build context owner | Team accountable for image changes |
| Image **`ExposedPorts`** | Declared metadata including protocol |
| Runtime command/process | What actually starts up |
| Listen IP:port/protocol | `127.0.0.1`, `0.0.0.0`, `::`, or specific IP socket |
| Publish host IP:port → container port | External-to-container host surface |
| Network namespace/mode | `bridge`, `host`, `overlay`, Kubernetes Pod network |
| Service/Ingress/LB mapping | Orchestrator access paths |
| Caller/service owner | Which apps/tenants/systems need access |
| Authentication/TLS policy | Higher-layer protection beyond the port |
| Intended exposure | `public`, `private`, `same-host`, `same-pod`, or `none` |
| Evidence timestamp | Verification time and data source |

### Consolidated Inventory Example

| Port/Proto | Component | Image `EXPOSE` | Process Listen | Publish/Service | Intended Scope |
|---|---|---|---|---|---|
| TCP/8080 | Web API | Yes | `0.0.0.0:8080` | Private ingress → API | Private via gateway |
| TCP/9090 | Metrics | Unneeded | `127.0.0.1:9090` | Unpublished | Approved collector only |
| TCP/5005 | Debug | No | None in production | Unpublished | DENY in production |
| TCP/5432 | Database | Not in API image | None | Dedicated DB service | App → DB only |
| UDP/8125 | Telemetry | Only if required by design | Per agent | Private network | Collector/agent only |

Port numbers and protocols in the table are **examples**, not a real image's port list. Record clearly when a port belongs to a **sidecar** or separate process; never attribute every listener in a Pod to the main app.

## 7. Designing Minimal, Purpose-Built Dockerfiles

### Production Image with One API Listener

~~~dockerfile
# Illustrative example; in real systems use an approved base image,
# pin by digest, and scan vulnerabilities per pipeline policy.
FROM example-runtime:stable

WORKDIR /app
COPY app/ /app/

# Metadata: this is the port the application is designed to serve.
EXPOSE 8080/tcp

USER 10001
CMD ["./server"]
~~~

**`EXPOSE` is a declarative contract**; the app must still bind the right interface so intended clients can connect. Running with a **non-root `USER`** reduces certain post-exploitation risks, but does not replace network policies, app authorization, or Linux capability management.

### Never Accidentally Leave Debug Listeners Enabled in Production

~~~dockerfile
# Do NOT include in production images if debug is unused:
EXPOSE 5005/tcp
~~~

More important than removing that line:

- Never launch runtimes with **remote debugging enabled** in production unless under an isolated, approved exception.
- Never bind a debug agent to **`0.0.0.0`** unless remote debugging is explicitly needed.
- Never publish debug ports via Docker, Kubernetes Services, Ingress, or `hostPort`.
- Treat remote debugging as **full process-control capability**, not merely a TCP port.
- Use staging or controlled debug procedures instead of keeping debugging permanently on in production.

**Never remove `EXPOSE` and assume debugging is blocked** if JVM/runtime flags still launch the listener.

## 8. Base Images and Multi-Stage Builds: Inherited Metadata

When using **`FROM base-image`**, the final image can inherit image configuration from the base—including **`ExposedPorts`**—depending on the final stage and build setup. Thus, **omitting `EXPOSE` in the final Dockerfile** does not guarantee the built image has empty `ExposedPorts` metadata.

~~~dockerfile
# Illustrative build stage
FROM example-builder:stable AS build
WORKDIR /src
COPY src/ /src/
RUN ./build.sh

# Runtime stage is a minimal independent image reviewed separately.
FROM example-minimal-runtime:stable
WORKDIR /app
COPY --from=build /src/out/server /app/server
USER 10001
EXPOSE 8080/tcp
CMD ["/app/server"]
~~~

This example assumes those base images and build scripts exist in your organization's lab; it is **not a directly buildable complete Dockerfile**.

### What to Check

1. What base image does the **final stage `FROM`** use, and what ports did it already declare?
2. What **`ExposedPorts`** metadata does the final image carry after building?
3. Does the base image introduce extra runtime processes or entrypoints?
4. Do runtime flags, env vars, or sidecars open additional ports?
5. To strip inherited metadata, do you need to **switch the runtime base/build strategy** rather than just deleting `EXPOSE` in your Dockerfile?

Never assume a new **`EXPOSE` instruction overwrites or erases prior `EXPOSE` entries** from a base image. Only inspecting the built image artifact gives accurate metadata.

## 9. `docker run -p`, `-P`: Publishing Differs from `EXPOSE`

### No Publishing

~~~bash
docker run --name api-lab --rm demo-api:lab
~~~

Even if the image declares **`EXPOSE 8080`**, running this **does not automatically publish TCP/8080 to the host** via Docker port mapping. However, other containers on the same Docker network **can reach the listener** depending on isolation/firewalls, and non-bridge network modes behave differently.

### Publishing on a Specific Host Interface

~~~bash
docker run --name api-lab --rm \
  -p 127.0.0.1:18080:8080 \
  demo-api:lab
~~~

This illustrates mapping **host loopback TCP/18080 → container TCP/8080** on supported Docker Engine setups. It narrows host binding compared to publishing on all interfaces, yet you must check **Engine version, network driver, host firewall, and actual reachability**; do not treat loopback binding as complete security if proxies, tunnels, or special platform configs exist.

### Broad Publishing

~~~bash
docker run --name api-lab --rm \
  -p 18080:8080 \
  demo-api:lab
~~~

When host IP is omitted, Docker bridge port publishing typically binds **all default host addresses per Docker network configuration**, making the service reachable from networks outside the host if routes and firewalls allow. On dual-stack hosts, verify both IPv4 and IPv6. Never assume "a port on my machine" means `localhost` only.

### Publishing All Declared Ports with `-P`

~~~bash
docker run --name api-lab --rm -P demo-api:lab
~~~

**`-P` / `--publish-all`** instructs Docker to publish every port declared in `EXPOSE` (or exposed config) to dynamically assigned host ports per runtime mechanics. If an image carries leftover `EXPOSE` metadata such as a debug port, `-P` can **publish that port unintentionally**. That is a key reason to **minimize `EXPOSE` metadata** and avoid uncontrolled `-P` in production.

| Mechanism | Depends on `EXPOSE`? | Can Open a Host Port? |
|---|---|---|
| **`EXPOSE 8080`** in Dockerfile | Is the metadata itself | Does not open automatically |
| **`docker run`** without `-p`/`-P` | Does not publish via `EXPOSE` | No Docker port mapping |
| **`docker run -p 18080:8080`** | **Does not require** `EXPOSE` | Yes |
| **`docker run -P`** | Relies on image/container exposed ports | Yes, picks host ports automatically |
| **Host network mode** | No bridge-style port mapping | Process uses host netns directly; protect separately |

**`-p` can publish a port absent from `EXPOSE`**, though if no process listens inside the container, connections will not be served.

## 10. App Bind Address vs Host Published Address

In bridge mode, these are two decisions in **two separate network namespaces**:

~~~text
Within container:
  app listens 127.0.0.1:8080  -> container loopback only
  app listens 0.0.0.0:8080    -> all container IPv4 interfaces

On host:
  -p 127.0.0.1:18080:8080     -> requests host localhost bind
  -p 18080:8080               -> typically broad host bind unless default changed
~~~

### Common Combinations

| Container Listen | Host Publish | Result / Conclusion |
|---|---|---|
| `0.0.0.0:8080` | `127.0.0.1:18080:8080` | Reachable from host loopback per policy |
| `0.0.0.0:8080` | `0.0.0.0:18080:8080` | Potentially reachable from external networks; firewall/auth needed |
| `127.0.0.1:8080` | `0.0.0.0:18080:8080` | Mapping exists, yet bridge traffic usually fails to reach container-loopback-only listener |
| `0.0.0.0:8080` | Not published | Reachable by peers on permitted container networks |
| Not listening on 8080 | Publish `18080:8080` | Publishing does not create a running server |

**Binding `0.0.0.0` inside a container does not equal Internet exposure.** It accepts connections on the container's IPv4 interfaces; Internet reachability still depends on runtime publishing, networks, routing, and firewalls. Conversely, binding `localhost` can break legitimate access from another reverse-proxy container or Pod.

### IPv6 Binding

**`::`** is the IPv6 unspecified address. Depending on OS, socket options, and runtime, binding IPv6 may accept IPv6 only or behave dual-stack. **`0.0.0.0` and `::` are not strictly interchangeable.** When IPv6 is enabled on host or container, inspect **effective listeners, published addresses, and IPv6 firewalls** rather than checking IPv4 alone.

## 11. Auditing Images and Runtimes with Read-Only Docker CLI

In an authorized lab or administered machine, inspect metadata and port publishing without modifying container state.

### 11.1. Inspect Image `EXPOSE` Metadata

~~~bash
docker image inspect demo-api:lab \
  --format '{{json .Config.ExposedPorts}}'
~~~

Example output:

~~~json
{"8080/tcp":{}}
~~~

This is image metadata. An empty or null value **proves neither that the image lacks listening services** nor that the runtime blocks connections.

### 11.2. Inspect How a Container Is Published

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port api-lab
docker inspect api-lab --format '{{json .NetworkSettings.Ports}}'
~~~

Depending on runtime/state, output may look like:

~~~text
8080/tcp -> 127.0.0.1:18080
~~~

**`docker ps`/`port`/`inspect` show configured/observed mappings**, not live network reachability from a given source. A mapping can exist even when no process listens or when host firewalls/network policies drop packets.

### 11.3. Inspect Live Listeners Inside the Container When Authorized

~~~bash
# Requires running container, exec permission, and the ss utility.
docker exec api-lab sh -c 'ss -lntup'
~~~

This only reads sockets; **not every minimal image includes a shell or `ss`**. When absent, use host/container telemetry, runtime introspection, or an organization-approved debugging workflow; **never install tools into production images just to check ports**.

### Sequence for Drawing Conclusions

1. **Image inspect** → declared `EXPOSE` metadata.
2. **Runtime inspect** → host/container published mappings and network mode.
3. **Process/socket observation** → actual listening sockets.
4. **Network policy/firewall/routing** → where traffic can reach from.
5. **Authorized test** → whether the service accepts connections and enforces permissions.

A **`docker ps` `PORTS` column showing `8080/tcp` without a host mapping arrow** does not prove the service is public.

## 12. Docker Compose: `expose` vs `ports`

In Docker Compose, two keys are frequently confused:

~~~yaml
services:
  api:
    image: demo-api:lab
    expose:
      - "8080"
    networks:
      - app_net

  frontend:
    image: demo-frontend:lab
    networks:
      - app_net

networks:
  app_net: {}
~~~

**`expose`** documents ports a service intends to accept from other services on compatible networks; **it does not publish ports to the host**. However, **on the same user-defined Docker network**, containers can connect to any active listening port **even if omitted from `expose`**, governed by current network isolation/firewalls. Thus **`expose` is not an inter-container security allowlist**.

### Compose `ports`: Host Publishing Configuration

~~~yaml
services:
  api:
    image: demo-api:lab
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - app_net

networks:
  app_net: {}
~~~

**`ports`** instructs Docker to publish host TCP/18080 on localhost to container TCP/8080. Syntax, host bind scope, and outcomes vary by runtime/network driver; inspect the resolved config and test from intended sources.

### Quick Comparison

| Compose / Runtime | Characteristic | Makes Service Public? |
|---|---|---|
| **Image `EXPOSE`** | Declares metadata | Not by itself |
| **Compose `expose`** | Declares service ports without host publishing | Not by itself; routed peers can still reach listeners |
| **Compose `ports`** | Requests host–container publishing | Potentially, depending on host IP/routing/firewall |
| **`expose` + network isolation** | Documents intent and narrows network peers | Must be verified via network topology and policy |
| **Compose `internal` network** | Restricts external network connectivity per Engine semantics | Does not replace auth or host policy |

### Validate Compose Config Before Deploying

~~~bash
docker compose config
docker compose ps
~~~

**`docker compose config`** prints the merged/resolved Compose file per CLI capabilities and may include sensitive configuration values if present. **Inspect and redact before sharing.** **`docker compose ps`** shows current services and published ports at inspection time, rather than replacing network tests.

If an API only needs to serve a reverse proxy on the same network, avoid publishing the app port to the host; **the proxy/gateway is the authorized ingress point**. Still, ensure untrusted containers/workloads are never attached to that network with unauthenticated API access.

## 13. Docker Bridges, Network Segmentation, and Internal Access Paths

In Docker bridge networking, containers receive network addresses and communicate with peers per network config, routes, and firewalls. **Not host-publishing** removes one host-port access vector, yet does **not isolate a container from every peer**.

~~~text
                         Host
   +-----------------------------------------------+
   | Reverse proxy (published 443)                 |
   |        |                                      |
   |        v                                      |
   |   app_net: API:8080                           |
   |        |                                      |
   |        v                                      |
   |   data_net: DB:5432                           |
   |                                               |
   | Guest container: not attached to app_net      |
   +-----------------------------------------------+
~~~

### Segmentation Principles

- Separate **public-facing gateways** from backend/data services using role-based network groups.
- Attach containers only to networks they **strictly need**, rather than placing all workloads on one broad shared network.
- Databases never need host publishing simply because the API calls them.
- Never treat **service names or aliases** as identity authentication; in-network DNS only locates targets.
- When using **`internal`** networks, verify exact external connectivity, host access, and gateway semantics on your running Docker version.
- Inspect **host firewalls and cloud security groups** outside Docker, not container network config alone.

### How `network_mode` Changes Assumptions

| Network Mode (Overview) | Impact |
|---|---|
| **`bridge`** | Container gets isolated namespace/network; port mapping is a runtime choice |
| **`none`** | Container network connectivity restricted by runtime, typically loopback only |
| **`host`** | Container uses the host network namespace; **`-p` loses normal bridge-mapping meaning** |
| **`container:...` / shared namespace** | Container shares another container's network namespace per runtime choice |
| **`overlay`/other drivers** | Scope and connectivity vary by orchestrator and driver |

**Host networking is especially risky:** a process binding `0.0.0.0` on the host network listens directly on host interfaces even when the image has **no `EXPOSE`** and the operator passed no **`-p`**.

## 14. Host Networking, Privileged Mode, and Host Privileges

~~~text
Bridge mode:
  app binds container-IP:8080
  host publish is an independent mapping decision

Host mode:
  app binds host-network:8080
  container/host share network namespace
~~~

### Why Does Host Networking Require Explicit Approval?

1. It discards the assumption that a container has a **network namespace isolated from the host**.
2. Port bind collisions with host processes or other host-network containers can occur.
3. Host firewalls and host network interfaces become critical boundaries.
4. A process accidentally binding all interfaces exposes the service more broadly than intended.
5. Pod/container-level NetworkPolicies have CNI/platform-dependent limitations on host-network workloads.

**Privileged containers** and networking capabilities introduce another risk tier. Running an ordinary HTTP application never requires privileged mode. A root or high-capability process can modify network settings or escalate impact if compromised, regardless of how few `EXPOSE` ports exist.

### Rootless Containers and Low Ports

Rootless Docker and non-root processes face different rules for binding privileged ports (such as certain ports below 1024) depending on OS/sysctl/runtime and port-forwarding implementation. **Never weaken system-wide privileges/capabilities just so an image can bind TCP/80** when it can serve on an unprivileged port like 8080 internally behind an edge proxy/LB terminating HTTPS on TCP/443.

## 15. One Kubernetes Pod Shares a Network Namespace

In Kubernetes, **containers in the same Pod share a network namespace**, including the **Pod IP and TCP/UDP port space**. Consequently:

- Two containers in the same Pod cannot bind the same address/protocol/port simultaneously if the socket is already held.
- A sidecar can normally call processes on **`localhost`** inside the same Pod when the listener matches.
- A Pod container without `EXPOSE` can still listen and accept traffic from in-Pod or external peers per policy.
- **Pod network policies evaluate at the Pod scope** rather than separating co-located containers by internal ports as independent trust boundaries.

~~~text
              Kubernetes Pod
      +-----------------------------+
      | Pod IP: 10.244.1.20         |
      |                             |
      | app container               |
      |   listen 0.0.0.0:8080       |
      |                             |
      | sidecar container           |
      |   listen 127.0.0.1:15000    |
      |                             |
      | Shared localhost/ports      |
      +-----------------------------+
~~~

If metrics listen on **`127.0.0.1:15000`**, containers in the **same Pod** can reach that `localhost` port if permitted, while other Pods **cannot reach it directly via the Pod IP** as they would a Pod-IP-bound socket. Never use loopback as a security boundary between containers in the **same Pod**.

## 16. Kubernetes `containerPort` Is Also Declarative, Not a Firewall

A Pod spec may declare:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: app-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.test/catalog-api@sha256:EXAMPLE_DIGEST
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
~~~

**Note:** The digest here is a placeholder, not for live deployment. This is an **illustrative manifest**; real deployments also need a valid registry, image, namespace, probes, resource limits, and other controls.

**`containerPort: 8080` does not publish TCP/8080 to the node or Internet** and **does not block** undeclared ports. Connections to a Pod IP can succeed **even without declaring `containerPort`**, provided a process listens and networks/policies allow. Declaring `containerPort` is useful for **naming ports, referencing them in Services/probes, and documenting the app**.

### Image `EXPOSE` vs Pod `containerPort`

| Item | Scope | Actually Enforces Network Access? |
|---|---|---|
| **Dockerfile `EXPOSE`** | Image metadata | No |
| **Kubernetes `containerPort`** | Pod/container spec metadata | No |
| **Kubernetes Service** | Routes service traffic to Pods | Creates an access path per type/config |
| **Kubernetes NetworkPolicy** | Pod ingress/egress policy when supported by CNI | Can enforce traffic filtering per policy |
| **Cloud firewall/security group** | Node/LB/cluster network boundary | Yes, per policy and architecture |
| **Process bind** | Live socket inside Pod network namespace | Determines which interfaces have listeners |

### Probes Differ from Public Ingress

**`livenessProbe`, `readinessProbe`, and `startupProbe`** target application ports, yet **do not make those ports public**. A passing TCP liveness probe proves only basic socket reachability, not identity/auth or business readiness. Ensure probes neither leak sensitive data nor impose excessive load.

## 17. Kubernetes Service: `ClusterIP`, `NodePort`, `LoadBalancer`

A Kubernetes Service abstracts access to selected Pods based on **`type`, `selector`, `ports`, `targetPort`, and network implementation**.

~~~text
Client outside cluster
         |
      Ingress / Gateway / LB
         |
       Service
     port: 80
       |
       v
 Pod targetPort: 8080
       |
       v
 Process listens on Pod IP:8080
~~~

### Common Service Types

| Service Type | General Access Path | Risks to Evaluate |
|---|---|---|
| **`ClusterIP`** | Virtual IP/service inside cluster per routing/network | Does not mean only one namespace is allowed to call it |
| **`NodePort`** | Port allocated on nodes per Service mechanics | Reachable from outside nodes if routing/firewalls allow |
| **`LoadBalancer`** | Integrates external/internal LB per provider/config | Can spin up a public LB if internal/private is not specified |
| **`ExternalName`** | DNS alias to an external name per Service model | Not a proxy or TLS enforcement boundary |

### Private Service Example

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: app-prod
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

A **`ClusterIP`** Service provides in-cluster discovery/routing; it **does not guarantee callers are trusted** and performs no caller authentication. Enforce **NetworkPolicy, mTLS, authentication, and authorization** to restrict access.

**A Service using numeric `targetPort` such as `8080` can route traffic to a Pod listener even if `containerPort` is omitted.** Removing `EXPOSE` or `containerPort` therefore never guarantees a Service stops forwarding traffic.

## 18. Ingress, Gateway API, `hostPort`, and `hostNetwork`

### Ingress/Gateway

An Ingress controller or Gateway API implementation creates routes from public/private LBs to Services. Exposure depends on **controller class, listeners, hostnames, TLS, routes, LB annotations/parameters, cloud firewalls, and gateway policies**—not the image alone.

~~~text
Public Internet
      |
  Cloud LB:443
      |
  Ingress/Gateway controller
      |
  ClusterIP service:80
      |
  Pod:8080
~~~

If external access is unwanted, explicitly configure **internal/private gateways/LBs per platform** and verify externally. Never conclude "the Service is `ClusterIP`, so the architecture is private" if a public Ingress or LoadBalancer routes to that Service.

### `hostPort`

Kubernetes **`hostPort`** maps a node port directly to a container port via runtime/CNI mechanics, creating node-level surface that requires review.

~~~yaml
ports:
  - name: http
    containerPort: 8080
    hostPort: 18080
    protocol: TCP
~~~

Avoid `hostPort` whenever standard Service/Ingress suffices, because it couples workloads to node ports, causes scheduling contention, and alters network exposure.

### `hostNetwork`

~~~yaml
spec:
  hostNetwork: true
~~~

With **`hostNetwork`**, the Pod shares the node's network namespace per Kubernetes semantics, removing standard Pod IP isolation. Listeners binding all interfaces represent **node-level attack surface**, requiring cloud SG, node firewall, service account, capability, and CNI/NetworkPolicy coverage audits.

**Never treat image `EXPOSE` or `containerPort` as controls limiting `hostPort` or `hostNetwork`.**

## 19. Kubernetes NetworkPolicy: Controlling Access via CNI Enforcement

In Kubernetes, restricting ingress/egress by **Pod/namespace source, IP, and port** can be enforced via **NetworkPolicy** when the cluster uses a policy-capable CNI.

### Example: Allow Only Selected Gateway to Call TCP/8080

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-allow-gateway
  namespace: app-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: trusted-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Meaning:** Inside namespace **`app-prod`**, the policy selects Pods labeled **`app: catalog-api`** and permits TCP/8080 ingress from Pods labeled **`app: trusted-gateway`** in the namespace labeled **`kubernetes.io/metadata.name: ingress-system`**. Placing both `namespaceSelector` and `podSelector` in a single **`from`** list item combines them with **AND**; splitting them into two list items makes them **OR**, widening access beyond intent.

### Verification Checklist

1. Does the active CNI **actually enforce NetworkPolicy**, or does the API resource sit unenforced?
2. Do Pods carry the **exact labels** and namespaces carry the expected selector labels?
3. Do other NetworkPolicies also select the Pod? **Allowed flows are the union of applicable policies**, rather than later policies overriding earlier ones.
4. **Ingress isolation** does not create egress isolation unless a policy also selects the Pod for egress per Kubernetes semantics.
5. Traffic from nodes/`hostNetwork` and special flows has **CNI-specific exceptions**; test live in staging.
6. When default-denying egress, have required paths for **DNS, CA/PKI, logging, auth services, and databases** been added?
7. Can traffic arrive from a service-mesh sidecar or ingress node under a different source identity/IP than expected? Trace the actual flow path.

**NetworkPolicy does not replace authentication.** A Pod permitted to reach TCP/8080 is not automatically authorized to invoke every API; the backend must still verify caller identity, tokens/mTLS, and resource authorization.

### Directional Default Deny

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-default-deny-ingress
  namespace: app-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress: []
~~~

A dedicated **default-deny ingress** policy provides a solid baseline alongside explicit allow policies. Never apply it to production before inventorying legitimate callers; doing so can sever readiness paths, gateway traffic, or service-to-service calls.

## 20. Restricting Egress: Unpublished Ports Still Pose Risk

Threats are not limited to **who connects into a container**. A poisoned image or exploited process can initiate outbound calls to internal services, external APIs, DNS resolvers, or management hosts unless egress is restricted.

| Egress Flow | Risk If Overly Broad | Appropriate Controls |
|---|---|---|
| API → Database | Accessing unauthorized databases | NetworkPolicy/SG, DB auth, mTLS |
| API → Internet | Exfiltrating data to unintended endpoints | Egress gateway/proxy, policy-driven destination allowlists |
| API → Metadata/management service | Reading workload credentials/secrets depending on setup | Minimal IAM, metadata protections, network policy where applicable |
| API → DNS | DNS tunneling or anomalous queries | Resolver policy, logging, architecture-aligned egress limits |
| Metrics collector → Pod | Scraping excessive endpoints | Access control, service identity, dedicated monitoring network |

**Omitting `EXPOSE` does not restrict egress.** Pair egress policies with **least-privilege service accounts/IAM, DNS policies, TLS, and application outbound allowlists** where required.

### A Rule Never to Misunderstand

**NetworkPolicy is an L3/L4 model based on Pods, namespaces, IPs, and ports**, and does not guarantee consistent FQDN filtering across every CNI. When domain/HTTP-host/URL governance is required, use supported gateways, proxies, or CNI extensions and test DNS caching/IP churn instead of assuming native Kubernetes NetworkPolicy handles it alone.

## 21. Separating Ports for API, Metrics, Debug, and Health

A multi-function image might expose:

~~~text
api-server:
  :8080  main HTTP/gRPC API
  :9090  metrics/management
  :5005  remote debug
  :8081  health
~~~

### Attack-Surface Reduction Strategy

| Type | Recommended Practice |
|---|---|
| **Main API** | Single ingress path behind TLS/gateway/auth and tight policies |
| **Metrics** | Approved collectors only; bind loopback/Pod-local or use private monitoring path |
| **Debug** | Disabled in production absent time-bound, controlled, audited exceptions |
| **Health** | Never leak stack traces, secrets, or dependency inventories externally; lightweight probes |
| **Admin** | Strong identity, dedicated network, VPN/Zero Trust/mTLS, and audit if required |

### Should Everything Share One Port?

A single listener reduces socket/public-route overhead, yet can **blur trust boundaries** if `/admin` and `/metrics` share a public hostname/API without strict routing and auth. Separating ports helps enforce distinct network policies, yet increases config complexity and exposure risk if accidentally published.

**There is no universal rule that "fewer ports is always safer":** aim for **minimal unauthorized access surface**, proper authentication layers, auditability, and zero bypasses.

## 22. TLS Termination and Container Port Access Control

A common architecture places a reverse proxy/gateway in front:

~~~text
User
  |
  | TLS 1.3 HTTPS :443
  v
Public LB / Reverse Proxy
  |
  | Dedicated TLS or internal transport
  v
Private container :8080
  |
  v
Application authorization
~~~

### What You Cannot Infer from `EXPOSE`

- Image `EXPOSE 8080` does not show **whether TLS is enabled on the container**.
- A container listening on cleartext HTTP behind an LB may fail security requirements on the **LB → backend** hop, especially across hosts, subnets, or clusters.
- Client → LB TLS does not protect **LB → App**; threat-model and verify that hop.
- Loopback-only host publishing does not prove callers hold valid identities; local host processes or proxies could still call it.
- Metrics/debug on separate ports still need **network policies and auth** if reachable outside the trust boundary.

**Verify every TLS hop, certificate/trust chain, service identity, and authorization rule** across the architecture. Never cite "internal only" as an excuse to skip mTLS or access control for sensitive data.

## 23. Port Scanning and Image Analysis: Prioritize Low-Impact Methods

To detect unintended listeners in an image, prioritize:

1. **Inspect Dockerfile/final image config** (`EXPOSE`, `ENTRYPOINT`, `CMD`) on authorized artifacts.
2. **Inspect runtime config** (publishing, network namespace/mode, Service/Ingress/`hostPort`) via management APIs.
3. **Observe process/socket telemetry** on managed containers where available.
4. **Cross-check network policies/SGs/firewalls** and permitted source identities.
5. **Run bounded connectivity tests** from approved representative sources.

### Why Scanners Looking Only at `EXPOSE` Are Insufficient

- They may report "port 9090 exposed" even when the runtime never publishes it and nothing listens.
- They may miss "port 5005" because `EXPOSE` omitted it, even though remote debugging is active.
- They may mark an image "safe" in CI while runtime adds **`hostNetwork`/`NodePort`/`LoadBalancer`**.
- They may test IPv4 only, missing IPv6 or overlay/hybrid routes.
- They cannot inspect **TLS or authorization** from port numbers alone.

**Never scan the Internet to verify an image is safe.** Bound measurements by **asset owner, lab/staging environment, approved source network, and stop conditions**, prioritizing read-only APIs to minimize impact.

## 24. Creating a Port Contract for Images and Runtimes

A **port contract** explicitly states which ports **may be declared in the image**, **may listen**, **may be published**, and which **callers** are approved. This prevents mismatches where the image team assumes the platform restricts access while the platform assumes the image only serves one port because `EXPOSE` says `8080`.

### Machine-Readable Contract Example (Illustrative Schema)

~~~yaml
workload: catalog-api
owner: catalog-platform
environment: production
image:
  allowed_exposed_ports:
    - "8080/tcp"
runtime:
  allowed_listeners:
    - "0.0.0.0:8080/tcp"
    - "127.0.0.1:9090/tcp"
  forbidden_ports:
    - "5005/tcp"
  forbid_host_network: true
  forbid_privileged: true
  forbid_host_port: true
  host_published_ports: []
network:
  ingress:
    - from: trusted-ingress-gateway
      protocol: tcp
      destination_port: 8080
  egress:
    - to: catalog-database
      protocol: tcp
      destination_port: 5432
    - to: approved-dns
      protocol: udp
      destination_port: 53
security:
  require_authenticated_api: true
  require_approved_tls_hops: true
~~~

This is an **intent specification**, not Kubernetes NetworkPolicy, Docker Compose, or native tool syntax. Each field must translate into **admission checks, deployment validations, CNI/SG policies, and application controls**. If metrics port 9090 is unused, **disable the listener** rather than leaving it active because documentation mentioned it.

### Port Classification Rules

| Category | Governance |
|---|---|
| **`REQUIRED`** | Assigned owner, purpose, source/destination, protocol, TLS/auth, and tests |
| **`INTERNAL_ONLY`** | Never host-published; approved peers only via private network/policy |
| **`LOCAL_ONLY`** | Bound to loopback in its namespace with access to that namespace controlled |
| **`TEMPORARY`** | Ticketed, time-bound expiration, approver, and audit trail |
| **`FORBIDDEN`** | Never listening or published in production; verified in CI and runtime |
| **`UNKNOWN`** | Denied by default; investigate before deploying |

**A port contract is declared policy**, not proof of enforcement. It becomes trustworthy only when **reconciled against built image artifacts and live runtime topology**.

## 25. Pre-Flight CI/CD and Admission Checks

A pipeline can enforce port changes across images and workload manifests:

~~~text
     Developer commits Dockerfile/manifests
                     |
            Build final image
                     |
       Inspect image Config.ExposedPorts
                     |
       Compare with approved port contract
                     |
       Scan app config/entrypoint for debug flags
                     |
         Validate Compose/K8s runtime spec
                     |
       Check hostPort / hostNetwork / Service types
                     |
          Policy review + security tests
                     |
             Deploy into staging
                     |
        Observe real listeners and reachability
                     |
           Promote with owner approval
~~~

### Checks Worth Automating

| Check | Risk Mitigated |
|---|---|
| **Image `Config.ExposedPorts` allowlist** | Prevents new metadata introducing debug/management ports |
| **Entrypoint/runtime flags review** | Catches debug listeners enabled without `EXPOSE` |
| **Final image digest validation** | Prevents tags shifting away from the reviewed artifact |
| **Docker/Compose published port diff** | Catches extra host ports or broad host binds |
| **`hostNetwork`/`hostPort` deny policy** | Prevents unapproved node-level exposure |
| **Service type and ingress audit** | Catches unreviewed `NodePort`/`LoadBalancer`/public Ingress |
| **NetworkPolicy coverage** | Prevents unisolated Pods or overly broad allow rules |
| **Dual-stack coverage** | Prevents IPv6 bypasses when checking IPv4 only |
| **Runtime listener comparison** | Detects undeclared open sockets |
| **Authorized positive/negative tests** | Verifies both permitted paths and unauthorized rejections |

### Why Static Linting Alone Is Insufficient

- `EXPOSE` can be **inherited** from the final base image.
- Processes can open listeners from **env vars, feature flags, plugins, sidecars, or remote agents** active only at runtime.
- Helm/Kustomize or deployment templates can **transform manifests** per environment.
- Cloud LoadBalancers may default to public or private depending on annotations/provider settings.
- Security policies may grant **exceptions** invisible in a single YAML file.
- CI cannot observe live **runtime DNS/routing/firewalls** without running live tests.

**Strong governance pairs build-time and runtime evidence**, with clear ownership to resolve discrepancies.

## 26. Monitoring and Detection for Unintended Ports

Useful telemetry spans **image metadata, runtime socket inventories, orchestrator APIs, cloud network configs, flow logs, host firewall logs, and application access logs**. Select observation points carefully across container namespaces and proxies.

| Source | What It Observes | What It Does Not Prove Alone |
|---|---|---|
| **Image inspect** | `EXPOSE` metadata | Process is listening or service is public |
| **`docker ps`/`port`/`inspect`** | Published port mappings and network mode | App accepts requests or callers are authorized |
| **Container socket inventory** | Addresses/protocols/ports processes bind | Reachable from the Internet |
| **Compose/Kubernetes spec** | Deployed desired configuration | CNI/iptables/eBPF/cloud routes enforce accurately |
| **Cloud LB/SG/flow logs** | Permitted/denied paths within scope | Tokens, tenants, and business authorization |
| **Ingress/API gateway logs** | Requests by route/host, TLS, policy decision | Direct bypasses hitting Pods/nodes |
| **Runtime/EDR/eBPF telemetry** | Processes opening sockets, network events | Often lacks business-layer context |
| **Synthetic probes** | Single connection from representative source works | Does not cover every source, region, or IPv6 |

### Useful Alert Format

~~~text
ALERT: CONTAINER_UNAPPROVED_LISTENER
Workload: catalog-api
Environment: production
Image digest: [approved digest]
Container/Pod: [resource ID]
Declared exposed ports: 8080/tcp
Observed listener: 0.0.0.0:5005/tcp
Host/Service publish: [not observed / observed / unknown]
Caller reachability: [not tested]
Owner: catalog-platform
Severity: [based on network exposure and debug capability]
Next action: review runtime debug flags and network policies
~~~

This alert distinguishes **observed listener** from **verified reachability**: do not immediately claim 5005 "was exposed to the Internet" from a socket alone. Still, an unintended debug listener in production demands urgent remediation based on risk even before external access is confirmed.

### Monitor Changes Over Time, Not Only One Snapshot

- Image digest changed → did `EXPOSE` metadata change?
- Deployment updated → were **`hostPort`, `hostNetwork`, or port publishing** added?
- New Service/Ingress → which external endpoints appeared?
- Running process opened a new socket after deploy/feature toggle?
- Cloud security group/LB listener or NetworkPolicy edited?
- IPv6/dual-stack enabled → were policies updated in lockstep?
- Has a **temporary/debug** port expired per its ticket?

## 27. Response Workflow When a Suspicious Port Is Found

### Phase 1 — Collect Non-Destructive Evidence

1. Identify **cluster/host, namespace/network, container, image digest, version, and owner**.
2. Inspect **`Config.ExposedPorts`** and distinguish it from **running listeners**.
3. Check the exact **IP:port/protocol** bound by the process and in which network namespace.
4. Inspect **host publish mappings**, Service/Ingress/NodePort/LoadBalancer, `hostNetwork`, and network policies.
5. Identify which **source networks** can reach it via routing, firewalls, LBs, or VPNs.
6. Review **change history, CI artifacts, access logs**, and listener-creation events.

### Phase 2 — Classify Impact

| Situation | Initial Assessment |
|---|---|
| `EXPOSE 5005` with no listener or publish | Metadata drift; strip extra config and audit `-P` usage |
| Listening `127.0.0.1:5005` in Pod | Pod-loopback directly, though co-located sidecars in Pod can reach it |
| Listening `0.0.0.0:5005` in Pod | Reachable by network peers if policy permits |
| Docker host publish `0.0.0.0:5005` | Potentially reachable via host interfaces; inspect cloud FW/routing |
| Kubernetes Service/Ingress points to debug port | New access path potentially exposing administrative functions |
| Unapproved `hostNetwork` enabled | Listener represents node-level exposure |
| No `EXPOSE`, yet Service routes to it | Metadata does not enforce security; fix runtime/policy |

### Phase 3 — Contain at the Right Layer

- If only extra `EXPOSE` metadata exists, fix the image build, audit **final image config**, and forbid uncontrolled **`-P`**.
- If an unneeded process listens, **disable the runtime feature/debug agent** in app configuration rather than just removing `EXPOSE`.
- If a port is published wrongly, fix **`ports`/Service/Ingress/NodePort/`hostPort`/LB** with rollback readiness.
- If unauthorized peers can reach it, update **network segmentation, CNI NetworkPolicy, SG/host firewalls, or proxy authorization**.
- If unauthorized access is suspected, trigger incident response, preserve logs/evidence, and assess data exposure.
- Never push blanket deny-all to production without knowing legitimate dependencies; use canary rollouts with stop conditions for network changes.

### Phase 4 — Post-Fix Verification

1. No **unapproved listeners** remain, or they are isolated behind approved exceptions.
2. Unapproved ports are **no longer published/reachable** from sources in test scope.
3. Primary APIs continue working via gateways/TLS for authorized clients.
4. Unauthorized clients remain **denied** at the proper network or application layer.
5. Health checks, metrics collection, DNS, egress, and service-to-service traffic meet SLOs.
6. CI, admission, and monitoring rules prevent recurrence.

## 28. Case Study 1: Using `-P` Publishes a Debug Port

**Hypothetical scenario:** A legacy development Java image carries metadata:

~~~dockerfile
EXPOSE 8080/tcp
EXPOSE 5005/tcp
~~~

Operations assumes `EXPOSE` never opens ports by itself, ignores it, and runs:

~~~bash
# Mistake illustration only; NEVER run an image with a remote debugger
# on production or public hosts.
docker run -P legacy-api:lab
~~~

Because **`-P`** publishes all exposed ports, Docker allocates **host ports** for both 8080 and 5005 depending on runtime and network conditions. If the JVM starts with remote debugging enabled and binds reachably, this creates a severe attack surface.

### Evidence to Gather

- Which ports appear in final image **`ExposedPorts`**?
- Is remote debugging **actually enabled**, and on which IP:port does it listen?
- Which host IP:port did Docker publish for 5005?
- Do firewalls, SGs, or routing allow unauthorized sources to reach it?
- Are there signs of unauthorized debug connections/sessions?

### Remediation Plan

1. Stop using **`-P`** in uncontrolled deployments; explicitly publish **only required ports**.
2. Remove **debug `EXPOSE`** from production images and ensure no unintended metadata is inherited.
3. **Disable the remote debugger** in production via runtime settings verified post-deployment.
4. Separate dev/staging profiles from production and enforce runtime network policies.
5. Verify from relevant sources that the debug port is rejected while the API keeps working.

**Lesson:** `EXPOSE` is metadata only, yet still drives **automation built around that metadata**—most notably **`-P`**.

## 29. Case Study 2: No `EXPOSE`, Yet Kubernetes Exposes the API

**Hypothetical scenario:** A team builds a Go image with no **`EXPOSE`** line. The app listens on **`0.0.0.0:8080`**. In Kubernetes, a **`LoadBalancer`** Service targets TCP/8080, and the cloud provider assigns a public address per configuration.

~~~text
Dockerfile:          no EXPOSE declared
Application:         listens on 0.0.0.0:8080
Pod:                 Pod IP:8080
Service:             type LoadBalancer
Service targetPort:  8080
Cloud:               public LB per assumed configuration
External access:     depends on cloud firewalls/routes
~~~

### Flaw in Reasoning

A reviewer checked only the Dockerfile, saw **no `EXPOSE`**, and concluded the image could never be reached from the Internet. However, the **Service/`LoadBalancer`** creates an independent path to the **listening process**, regardless of metadata.

### Remediation

- Determine whether this API **should be public or private**.
- If internal-only, configure an **internal/private Service/Ingress/LB** per provider and restrict sources via network policy.
- If genuinely public, enforce **TLS, gateway, authentication, WAF/rate limiting**, and cloud network controls.
- Review Service annotations, selectors, `targetPort`s, namespace, and owner.
- Verify **authorized users succeed** and **unauthorized sources are denied**.

**Lesson:** Access risk must be audited at **runtime/orchestration and cloud boundaries**, never deduced from `EXPOSE` lines.

## 30. Case Study 3: Metrics Intended for Internal Use Are Readable by Other Pods

**Hypothetical scenario:** A microservice serves an API on TCP/8080 and metrics on TCP/9090. No host publish and no Ingress exist for metrics. Engineers assume metrics are private. However, the app binds metrics on **`0.0.0.0:9090`**, and other Pods in the cluster can reach the Pod IP because **no ingress NetworkPolicy isolation exists**.

### Actual Access Path

~~~text
Pod A:
  10.244.1.20:8080   API
  10.244.1.20:9090   Metrics

Pod B in cluster:
  Has route to 10.244.1.20:9090

Docker image EXPOSE: 8080/tcp
Public Service: API only

Metrics remain reachable from Pod B if network policy permits.
~~~

### Remediation Based on Need

1. If the collector runs in the **same Pod**, consider binding metrics on **`127.0.0.1:9090`** inside the shared Pod network namespace.
2. If the monitoring collector runs in **another Pod**, keep the metrics listener on the needed Pod IP but enforce a **NetworkPolicy permitting only the collector**, paired with auth/mTLS where appropriate.
3. Verify the policy is **enforced by the CNI**, not merely present as a manifest.
4. Never put tokens, keys, or sensitive data into metric labels or payloads.
5. Test that the authorized collector succeeds and an unauthorized Pod is denied.

**Lesson:** "Not public to the Internet" differs from "unreachable by untrusted workloads inside the cluster." Secure the **actual trust boundary**, not solely host publishing.

## 31. Controlled Lab: Inspecting `EXPOSE`, Publishing, and Listeners

The goal of this lab is **observing the distinction between metadata and runtime configuration**, not penetration testing or scanning unauthorized systems. Perform only on a **lab machine or authorized staging environment**, never using images containing debug consoles, secrets, or real data.

### 31.1. Preparation

- Authorized Docker Engine/Desktop host, Docker CLI, and `curl`.
- Dedicated host port, such as **`127.0.0.1:18080`**, confirmed free.
- An organization-approved HTTP test image, e.g., **`nginx:alpine`** in a lab. In real pipelines, **pin by digest**, verify provenance, and scan vulnerabilities per standards; tags here are illustrative only.
- Permissions to create/remove a **lab container** and verify results.
- Never alter Docker daemon networking defaults, system firewalls, or cloud SGs just for the lab.

### 31.2. Read Metadata Before Running

~~~bash
docker image inspect nginx:alpine \
  --format '{{json .Config.ExposedPorts}}'
~~~

Expected result depending on image version: **`80/tcp`** appears as a declared port. **No running container is needed** to read metadata; if the image is absent locally or pulls are blocked, use an existing approved lab image.

### 31.3. Test with Loopback Host Publishing

~~~bash
# Run only on a lab host using an approved host port.
docker run --rm -d --name port-lab \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port port-lab

curl --fail --show-error --silent --head \
  http://127.0.0.1:18080/
~~~

**Explanation:** In a lab, cleartext HTTP on **`localhost`** suffices to observe host port mapping; **this is not a public production deployment pattern**. A successful HTTP response proves **host loopback** connectivity works—it **does not prove** the port is unreachable from all other networks or verify application authorization.

### 31.4. Read the Runtime Mapping

~~~bash
docker inspect port-lab \
  --format '{{json .NetworkSettings.Ports}}'
~~~

Compare with **image `Config.ExposedPorts`**. Both fields answer distinct questions:

- Image: "Which ports did the image **declare**?"
- Runtime: "Which ports are **published/mapped** to the host in observed container config?"

### 31.5. Clean Up Lab Resources

~~~bash
docker rm -f port-lab
~~~

Run deletion strictly on the **lab container you created**. If working near other containers or data environments, never guess names.

### 31.6. Analysis Exercise Without Generating Traffic

Suppose image B declares:

~~~text
EXPOSE 8080/tcp
EXPOSE 9090/tcp

Actual listeners:
  0.0.0.0:8080
  0.0.0.0:9090

Desired:
  Gateway calls API 8080
  Collector scrapes metrics 9090
  Guest workload must not call 9090
~~~

Answer:

1. If launched without **`-p`/`-P`**, does image B automatically publish ports to the host?
2. If launched with **`-P`**, which host mappings must be checked?
3. If a peer on the same Docker network hits 9090, does **removing `EXPOSE 9090`** block it?
4. If metrics are needed only within the same Pod, how can the **listen address** change?
5. If the collector lives in another Pod, what **NetworkPolicy/identity** design is needed?
6. Once the policy blocks unknown guests, what evidence proves the **authorized collector still scrapes metrics**?

### 31.7. Reading Kubernetes Metadata (Only with a Lab Cluster)

~~~bash
# Use only a context/namespace under your authority.
kubectl -n app-prod get deployment catalog-api
kubectl -n app-prod get svc
kubectl -n app-prod get ingress
kubectl -n app-prod get networkpolicy
~~~

Not every cluster uses **`Ingress`** objects; some use Gateway API or platform-specific resources. **`get`** commands report resource definitions at inspection time; they **do not guarantee CNI enforcement of NetworkPolicy**, nor replace checking public/private LBs, node firewalls, or live connectivity from authorized sources.

### Recording Template

~~~text
Lab ID:                    CONTAINER-PORT-001
Timestamp/timezone:        [value]
Host / cluster / namespace:[approved environment]
Image reference + digest:  [immutable version]
Image ExposedPorts:        [port/protocol list]
Observed listeners:       [IP:port/protocol, source]
Runtime mode:             [bridge/host/pod/other]
Host published mapping:   [host IP:port -> container IP:port]
Service/Ingress mapping:  [if applicable]
Network controls:         [SG/host FW/NetworkPolicy]
Approved caller:          [principal/zone]
Unapproved caller:        [principal/zone]
Expected access:          [ALLOW and DENY cases]
Observed access:          [evidence]
TLS/auth status:          [verified or not tested]
Result:                   [PASS / FAIL / INCONCLUSIVE]
Owner / next action:      [responsible team]
~~~

## 32. Verification Matrix for Limiting Exposed Ports

Run this matrix within **authorized environments and scope**, prioritizing static analysis, runtime configuration, and **low-impact connectivity tests**. You do not need to scan whole hosts or the Internet to verify policy-enforced designs.

| Test ID | Condition to Verify | Expected Outcome |
|---|---|---|
| **PORT-01** | Final image declares only API 8080/tcp per contract | `ExposedPorts` holds no out-of-contract ports |
| **PORT-02** | Final base image has extra `EXPOSE` | CI flags inherited metadata and owner resolves |
| **PORT-03** | Image omits `EXPOSE`, yet process listens on 8080 | Inventory catches listener; no `EXPOSE` is not treated as deny |
| **PORT-04** | Image has `EXPOSE 9090`, no process listens | Classified as metadata drift, not flagged as reachable service |
| **PORT-05** | Docker runs without `-p`/`-P` on bridge | Not host-published by `EXPOSE` |
| **PORT-06** | Docker `-p` publishes an un-`EXPOSE`d port | Mapping created; security policy catches it |
| **PORT-07** | Docker `-P` on image declaring 8080 and 5005 | CI/runbook flags risk of publishing debug metadata |
| **PORT-08** | Host loopback `127.0.0.1` publish | Approved host binding verified alongside full path |
| **PORT-09** | Unintended runtime publish on all interfaces | Policy catches and blocks/remediates deployment |
| **PORT-10** | App binds container loopback with bridge host mapping | Correctly diagnosed as reachability/listen-address issue |
| **PORT-11** | App binds `0.0.0.0` without host publish | Peer isolation controls access; not mislabeled public |
| **PORT-12** | Compose `expose` without `ports` | Creates no host publish from `expose` alone |
| **PORT-13** | Same-network Docker peer calls port omitted from `expose` | Confirms `expose` is not a firewall allowlist |
| **PORT-14** | Container enables host networking | Node-level port exposure flagged and sent for review |
| **PORT-15** | `hostPort`/`privileged` forbidden for normal APIs | Admission policy blocks or requires time-bound exception |
| **PORT-16** | Kubernetes Pod declares `containerPort` | Does not create NodePort/LB or public endpoint |
| **PORT-17** | Kubernetes Service uses numeric `targetPort` without Pod `containerPort` | Confirmed missing metadata does not block traffic |
| **PORT-18** | `ClusterIP` Service handles internal traffic | Only policy/mTLS-authorized callers succeed |
| **PORT-19** | Unplanned `NodePort` Service appears | Detects node port, firewall impact, and owner review |
| **PORT-20** | `LoadBalancer` Service provisioned | Confirmed true public vs internal scope per provider/config |
| **PORT-21** | Public Ingress/Gateway routes to `ClusterIP` | Both edge and Pod trust boundaries assessed |
| **PORT-22** | NetworkPolicy allows only trusted gateway to TCP/8080 | Gateway ALLOW, other Pods DENY per CNI semantics |
| **PORT-23** | Another NetworkPolicy also selects the Pod | Evaluated additive union of allow rules without false overrides |
| **PORT-24** | Default-deny egress enabled | Legitimate DNS/PKI/DB/logging permitted under control |
| **PORT-25** | Metrics 9090 restricted to collector | Unprivileged callers fail to scrape metrics |
| **PORT-26** | Remote debug 5005 in production | Not listening/published; runtime debug disabled |
| **PORT-27** | Health endpoint deployed | Readiness/health works without leaking internal diagnostics |
| **PORT-28** | IPv4 and IPv6 active | Equivalent exposure policy across both address families |
| **PORT-29** | API TLS terminates at gateway | Backend hop protected per policy; auth not bypassed |
| **PORT-30** | Image digest updated after build | Deployed artifact matches audited image |
| **PORT-31** | Compose/Helm manifest alters ports | CI generates diff; owner approves with rollback |
| **PORT-32** | NetworkPolicy manifest exists while CNI lacks enforcement | Test catches blind spot rather than marking false PASS |
| **PORT-33** | API runs while client lacks permissions | Application rejects despite network reachability |
| **PORT-34** | Simulated compromised container in lab | Egress policy blocks unapproved external destinations |
| **PORT-35** | Standby node/region has differing config | Drift detected; consistent ALLOW/DENY enforced |
| **PORT-36** | Post-remediation of port exposure | No unauthorized paths remain; legitimate functions meet SLO |

**PASS** requires recording **source, destination, protocol/port, image digest, network namespace, runtime policy, and timestamp**. Mark **INCONCLUSIVE** if reachability from real sources, CNI enforcement status, or public/standby paths remain unverified.

## 33. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| "`EXPOSE` opens ports to the Internet." | `EXPOSE` is metadata only | Inspect `-p`/`-P`, Service/LB, routes/firewalls |
| "Removing `EXPOSE` closes the port." | Processes can still listen | Disable listener or block via runtime/network policy |
| "`-p` works only on `EXPOSE`d ports." | Docker publishes any specified container port without `EXPOSE` | Audit runtime mappings independently |
| "`-P` has nothing to do with `EXPOSE`." | `-P` reads exposed ports | Avoid uncontrolled `-P` |
| "`EXPOSE 53` covers both TCP and UDP." | Omitting protocol normally defaults to TCP | Declare every required protocol explicitly |
| "`docker ps` showing `8080/tcp` means it is public." | That can reflect declared metadata only | Look for host mappings and verify paths |
| "Binding `0.0.0.0` in a container means public Internet." | Applies to container interfaces only | Check host publish, routes, SGs, network policies |
| "Binding `127.0.0.1` in a container lets the host reach it via `-p`." | Loopback is scoped to the container's netns | Understand namespaces and interfaces accurately |
| "Docker host loopback publishing guarantees absolute safety." | Proxies, forwarding, config, or version quirks may expose it | Inspect effective exposure and host firewalls |
| "Compose `expose` acts as a firewall between services." | Same-network peers can call other listening ports | Segment networks and enforce auth |
| "No publish means all other containers are blocked." | Peers with routes on the container network can reach it | Apply network isolation/microsegmentation |
| "One Pod equals one container." | Pods often run sidecars sharing the netns | Inspect all listeners across the Pod |
| "Pod `containerPort` is a public port." | Metadata only | Inspect Service/Ingress/`hostPort`/`hostNetwork` |
| "Omitting `containerPort` makes a Pod uncallable." | Listeners and network paths can still serve | Policies and routes govern reachability |
| "`ClusterIP` allows calls only from the same namespace." | Not a default namespace isolation boundary | Use NetworkPolicy and identity |
| "A newer ALLOW NetworkPolicy overrides older ones." | Permissions are the union of applicable policies | Inspect effective policy set and test |
| "Having a NetworkPolicy YAML means it is enforced." | Depends on CNI support and traffic paths | Verify on the live cluster |
| "`LoadBalancer` Services are always private." | Provider/config may provision a public LB | Specify internal/public explicitly and verify |
| "`hostNetwork` has no effect on ports." | Pod shares the node's network namespace | Creates node-level exposure needing host firewalls |
| "Metrics without Ingress are safe." | In-cluster peers can reach the Pod IP | Restrict collectors and verify identity |
| "An open API port grants full permissions." | Transport reachability does not authenticate users | Enforce TLS/mTLS, IAM, object authorization |
| "TCP open proves HTTP/gRPC works." | TLS or application auth can reject | Run end-to-end authorized tests |
| "Blocking ingress is enough; ignore egress." | Processes can initiate outbound connections | Apply egress allowlists/policies per threat model |
| "Scanning `EXPOSE` reveals the full attack surface." | Listeners may be undeclared or runtime-enabled | Combine artifact, socket, and network-path checks |
| "IPv4 policies automatically protect IPv6." | Dual-stack follows distinct paths and rules | Test both IPv4 and IPv6 |
| "Port restriction replaces firewalls/WAFs." | Port rules do not inspect apps, tokens, DDoS, or identities | Defense in depth |
| "Fixing the Dockerfile closes the incident." | Existing deployments or LBs/Services may remain live | Read back runtime state and re-test ALLOW/DENY |

## 34. Self-Check Questions

1. Explain why **`EXPOSE 8080`** does not automatically make a TCP service reachable from the host or Internet.
2. Distinguish **declared, listening, published, reachable, and authorized** using a concrete example.
3. Can an image with no `EXPOSE` become reachable via **`docker run -p 18080:8080`**? What additional conditions are required?
4. How does **`docker run -P`** differ from **`-p`**, and why does metadata inherited from base images matter?
5. Which protocol does Dockerfile **`EXPOSE 53`** describe by default? How do you declare UDP/53?
6. Why is seeing a port in **`docker ps`** insufficient to conclude it is public?
7. When a process inside a container binds **`127.0.0.1:8080`**, what problem occurs with a bridge host mapping forwarding to `container IP:8080`?
8. Is container **`127.0.0.1`** the same as host `localhost`? When is a namespace shared?
9. In Compose, how do **`expose`** and **`ports`** behave differently?
10. If two services share a user-defined Docker network, does deleting **`expose 9090`** stop a peer from calling a listener on 9090?
11. Why is separating networks for public gateways, backends, and DBs safer than attaching all containers to one network?
12. What assumptions about port publishing change when using **host network mode**?
13. Why must `privileged`/capabilities be restricted even when only a single API port is opened?
14. Do an app and sidecar in the same Pod share `localhost` and port space?
15. Does Kubernetes **`containerPort`** metadata automatically create a Service or NodePort?
16. How do **`ClusterIP`, `NodePort`, and `LoadBalancer`** Services differ in access paths?
17. Why is **`ClusterIP`** insufficient to protect an API from untrusted Pods in the same cluster?
18. Can a Service with a numeric `targetPort` route to a Pod even if the Pod omits `containerPort`?
19. Can a public **Ingress** route to a `ClusterIP` Service? What does that imply for security boundaries?
20. Does a Kubernetes **NetworkPolicy** permitting only a gateway require CNI enforcement? How do you verify it?
21. In NetworkPolicy **`from`**, how does placing `namespaceSelector` and `podSelector` in one item differ from placing them in two separate items?
22. Why do **two NetworkPolicies selecting the same Pod** not exhibit deny-overrides-allow precedence?
23. When default-deny egress is enabled, which network dependencies must be inventoried beforehand?
24. When metrics are consumed only by a co-located sidecar in the same Pod, how should bind address and trust boundary be handled?
25. Why is removing a debug port from **`EXPOSE`** insufficient if the JVM still enables remote debugging?
26. What different blind spots do image scanning and runtime listener inspection each have?
27. How can adding a `NodePort` or `hostPort` in a deployment alter network exposure?
28. If an LB exposes a public IP while the image declares no `EXPOSE`, which resources must be audited?
29. When IPv6 is enabled, why can IPv4-only testing miss unauthorized access paths?
30. What minimum evidence proves a port is blocked from **unauthorized sources** while still serving an **approved collector or gateway**?
31. Why does minimizing port counts not replace authentication and object-level authorization?
32. Design a **port contract** for API 8080, metrics 9090, and debug 5005 in production.
33. Outline a response runbook when a newly deployed container is caught listening on **`0.0.0.0:5005`**.
34. Why must you record the **image digest**, not just the image tag, when verifying `EXPOSE` changes?

## 35. Key Takeaways

**`EXPOSE` is image declaration metadata—not a firewall, not port publishing, and not a block preventing apps from binding other ports.** Distinguish the five states: **declared → listening → published → reachable → authorized**. In Docker, **`-p`** publishes any chosen container port even without `EXPOSE`, whereas **`-P`** reads exposed ports and can unintentionally publish debug/metrics ports. Compose **`expose`** is not an inter-container allowlist; **`ports`** requests host publishing.

In Kubernetes, **`containerPort`** is declarative only. Actual exposure depends on **Pod listeners, Service type, Ingress/Gateway, `hostPort`/`hostNetwork`, CNI NetworkPolicy, cloud LBs, firewalls, and identity policies**. A Pod can hold multiple containers sharing a network namespace; a loopback-bound port may be callable by a sidecar in the same Pod while remaining unreachable over the Pod IP. **`ClusterIP` does not authorize callers**; mTLS, tokens, and object authorization remain essential.

To shrink the attack surface, **never start unnecessary debug/admin listeners**, declare minimal image ports, separate runtime profiles, constrain host binds and network memberships, enforce **caller-scoped ingress/egress policies**, and verify IPv4/IPv6 and cloud boundaries. A trustworthy workflow reconciles **final image digest/`ExposedPorts`, runtime mappings, live listening sockets, Service/Ingress/NetworkPolicy, and authorized ALLOW/DENY tests**, backed by CI/CD guardrails, telemetry, runbooks, and rollback. **An image with no `EXPOSE` is not automatically safe; an unpublished port is not automatically safe from internal network peers.**
