# Bridge, Host, Overlay, and Attack Surface Impact

> **Context:** This lesson belongs to the **Container Networking** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking from image building, distribution, CVE/SBOM checks, and registry protection to Linux privilege reduction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson dives deep into **bridge, host, and overlay networking**, analyzes how each model alters isolation boundaries and attack surfaces, and applies inspection, segmentation, exposure reduction, and traffic observability controls.

**Key takeaway:** Choosing a network driver is not merely a connectivity choice. It determines which network namespace a container uses, which bridge/host NIC/tunnel packets traverse, where service ports appear, who can communicate with whom, and which firewalls/policies are actually enforced. **Bridge does not automatically turn every container into a secure sandbox; host removes the network namespace isolation layer; overlay does not automatically encrypt or segment all traffic just because a tunnel is used.**

> **Testing scope:** Examples use authorized Linux/Docker Engine, Docker Swarm, or Kubernetes sandbox environments. Do not alter host firewalls, routes, CNIs, Docker daemons, or open ports on production machines for lab exercises. Docker Desktop, rootless mode, Windows containers, cloud CNIs, and different tool versions may vary in capabilities and implementation; consult the corresponding documentation before applying.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain `network namespace`, `veth pair`, Linux bridge, virtual interfaces, NAT, routing, port publishing, overlay tunnels, and VXLAN.
2. Compare Docker `bridge`, `host`, and `overlay` by connectivity model, host scope, network isolation, exposed ports, and threats.
3. Distinguish **default bridge** from **user-defined bridge**, and understand why creating a separate network alone is insufficient to protect east-west traffic.
4. Identify the impact of `-p`/`--publish`, `0.0.0.0` binding, loopback binding, and IPv6 on the north-south attack surface.
5. Explain why a `--network host` container shares the host network namespace without **automatically receiving all Linux capabilities**, while clearly stating the risks when processes and ports share the host.
6. Understand overlay for Docker Swarm: VXLAN, control/data plane, inter-node ports, service discovery, encrypted overlay, and protection limits.
7. Distinguish Docker overlay from Kubernetes Pod network/CNI architectures; understand `hostNetwork`, `hostPort`, Service/Ingress/Gateway, and the role of NetworkPolicy.
8. Threat-model ingress/egress/east-west paths, container compromise, lateral movement, DNS/metadata endpoints, port bindings, and host firewalls.
9. Design defense-in-depth controls: network segmentation, deny-by-default policies, TLS/mTLS, least-privilege Linux permissions, runtime observation, and deployment admission policies.
10. Practice inspecting `docker network inspect`, `docker port`, `ss`, Kubernetes YAML/NetworkPolicy, testing allowed/denied connections, and recording evidence.

## 2. Opening Scenario: An Internal-Only API Appears on the Internet

A development team has an `orders-api` application (port 8080) and PostgreSQL (port 5432). Goal: the API accepts requests through an approved ingress; PostgreSQL accepts connections only from the API. An operator runs:

~~~bash
# ANTI-PATTERN: risk example only; do not execute on a production host.
docker run -d --name orders-api -p 8080:8080 example/orders-api:demo
docker run -d --name orders-db -p 5432:5432 postgres:demo
~~~

With Docker Engine in common configurations, `-p 5432:5432` **does not just connect the API to the DB**: it publishes the database port across host interfaces according to default binding behavior. If host/firewall/cloud security groups permit, the database can be reached from unintended external networks. Without specifying a host IP in `-p`, Docker commonly binds all appropriate addresses, potentially including both IPv4 and IPv6 depending on configuration.

**A lower-exposure alternative** is to use a private backend network and **not publish the DB port**. The API is published only as required, ideally behind a reverse proxy/gateway with authentication/TLS:

~~~text
Internet / clients
        |
  Approved ingress / gateway
        |
  Published API endpoint
        |
  Application container --(private backend network)--> PostgreSQL
                                      no host port published
~~~

Yet even this approach leaves open questions: can other containers attached to the backend network reach the DB? Does the DB enforce authentication, TLS, and least-privilege schema permissions? Who administers the Docker daemon and can attach containers to that network? **No single network mode replaces the remaining controls.**

## 3. Foundations: What Boundary Is a Linux Network Namespace?

### 3.1. Isolated Network Resources

On Linux, a network namespace can isolate network objects such as interfaces, IP addresses, routing tables, port/socket spaces, and related network namespace settings. A standard container has its own network namespace; it sees `lo` and its assigned virtual interfaces rather than directly seeing all host NICs.

**Key point:** A network namespace is not a VM. Containers still **share the host kernel** and may share other resources depending on configuration. If a process has overly broad privileges/capabilities or a runtime/container escape occurs, the network namespace boundary is not the final line of defense.

### 3.2. Veth Pair and Bridge

~~~text
Host Linux namespace                         Container namespace
--------------------                         -------------------
                                  veth pair
  eth0 ---> LAN / Internet         |
                                   |
  [linux bridge br-demo] -- veth-host <====> eth0 (container, 172.x.y.z)
       |
       +-- veth-host2 <=====================> eth0 (container B)

  IP routing / NAT / firewall
~~~

One end of the `veth` pair sits in the host/bridge namespace, and the other sits in the container namespace. Containers on the same appropriate bridge can communicate directly across the bridge; outbound access can traverse host routing/NAT. **Routing/NAT does not equal a firewall policy**: connectivity changes depend on topology, Docker rules, and host/network policies.

### 3.3. Three Data Flow Directions

| Flow | Meaning | Risk Example |
| --- | --- | --- |
| **North-south ingress** | External network entering container/service | Debug/admin/DB port publicly published |
| **North-south egress** | Container reaching out to Internet/cloud endpoints | Exfiltration, command-and-control, payload download, metadata API |
| **East-west** | Internal container/service communication | Lateral movement to DB, secrets service, sidecars, control plane |

**Note:** Docker bridge, host, and overlay can all carry all three flow types; the driver name alone is insufficient to conclude whether traffic is filtered, logged, or encrypted.

## 4. Quick Definitions: Bridge, Host, and Overlay

| Criterion | **Bridge** (Docker local) | **Host** | **Overlay** (Docker Swarm) |
| --- | --- | --- | --- |
| Container network namespace | Separate in common setups | Shares host network namespace | Usually separate namespace per task/container |
| Connectivity scope | Typically single Docker host on a bridge | Same network stack as the host | Connects containers/services across multiple Swarm nodes |
| Container IP/port | Private IP; host publishing per configuration | Uses host namespace IP/port | Endpoint in overlay network, service discovery/VIP/DNS per Swarm |
| Exposure to host/public network | Via port publishing, routing, and firewall | Process binds directly on host namespace | Via service port publish/routing mesh/host publish or gateway, per service |
| Default network separation | Separate namespace; containers on same network can usually connect | **No network namespace isolation from host** | Overlay network membership; does not inherently microsegment within the same network |
| Cross-node | Not provided by local bridge alone | Does not provide cross-node container network | Yes, via overlay control/data plane |
| Internal traffic encryption | No automatic application TLS | No automatic TLS | Data plane not encrypted by default; optional encrypted overlay with limitations |
| Typical risks | Overly broad publishing, same-bridge lateral movement, unrestricted egress | Port collisions, host service exposure, reduced isolation | Exposed VXLAN/underlay, broad overlay, control plane and node compromise |

**Table scope:** Describes common Linux Docker Engine and Docker Swarm behavior. Kubernetes Pod networking uses CNIs per plugin; a CNI may use VXLAN/IP-in-IP/native routing/eBPF rather than the Docker `overlay` driver.

### 4.1. Do Not Confuse "Connectivity Model" with "Security Policy"

- `bridge` is a Layer-2 connectivity mechanism on a single host in Docker.
- `host` is a decision to share the host network namespace.
- `overlay` creates a multi-host virtual network, usually based on encapsulation.
- **NetworkPolicy/ACL/firewall** decides who is allowed to communicate.
- **TLS/mTLS** protects authentication and/or confidentiality at the transport/application layer.
- **Linux capabilities, seccomp, AppArmor/SELinux** reduce a process's ability to abuse the kernel/host.

No single technology among the layers above is a complete "anti-lateral-movement" solution on its own.

## 5. Docker Default Bridge and User-Defined Bridge

### 5.1. Default Bridge `bridge`

Docker Engine typically creates a default bridge network upon installation (commonly associated with `docker0` on Linux). Containers that do not specify a network may join the default bridge. In many configurations, containers on the same default bridge can connect by IP; DNS name-based service discovery is not as convenient as on a user-defined bridge (some legacy linking behaviors vary by version).

**Risks of sharing the default bridge:**

- Containers belonging to different applications/teams are lumped into the same broadcast/network segment unintentionally.
- If internal communication is permitted, a compromised container can scan/laterally move to peers.
- Hard to govern network lifecycles per application.
- Certain default IP/routing/firewall constraints may be altered by daemon configuration.

### 5.2. User-Defined Bridge

Create a dedicated bridge network for an application:

~~~bash
# Run only on an authorized lab Docker host; creates a network without modifying production hosts.
docker network create --driver bridge lab-app-net

# Inspect configuration and participating containers.
docker network inspect lab-app-net
~~~

A user-defined bridge supports DNS resolution by container names/network aliases, independent lifecycles, per-network container attachment/detachment, and reduces communication with containers on **other Docker bridge networks** in typical setups. However, containers **within the same** user-defined bridge can generally connect to listening ports unless blocked by firewalls/applications.

**Do not treat a user-defined bridge as an "only API can reach DB" firewall** if the API, DB, and untrusted containers all sit on the same network.

### 5.3. Multiple Bridge Networks to Separate Tiers

~~~text
           frontend bridge (lab-front)
                   |
         gateway / reverse proxy
                   |
            orders-api container
                   |
           backend bridge (lab-back)
                   |
               postgres

     billing-api (not attached to lab-back)  X  postgres
~~~

The API can have two network interfaces when attached to both `frontend` and `backend`. The DB attaches only to `backend`. The Gateway attaches only to `frontend` and the API-facing network. **This is topology segmentation**, not a replacement for DB authentication/TLS; principals with Docker daemon privileges can generally attach another container to a network, so Docker daemon/socket access must be protected.

### 5.4. `--internal` and Its Limits

Docker supports creating internal bridge networks:

~~~bash
docker network create --driver bridge --internal lab-db-internal
~~~

The `--internal` mode aims to restrict outbound connectivity outside the network via Docker-configured routing mechanisms. However, actual isolation depends on driver, daemon, version, and host networking. **Do not claim `--internal` prevents all access from the host, privileged containers, proxies/port publishing, or daemon administrators.** Egress/ingress must be tested against the specific topology and paired with host/application controls.

### 5.5. `EXPOSE` Is Not `-p`

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` declares/records metadata for ports the application intends to use in the image; it **does not automatically publish ports to the host**. By contrast:

~~~bash
docker run --publish 8080:8080 ...
~~~

instructs Docker to publish a host port. Do not evaluate exposure solely from `EXPOSE` in a Dockerfile; inspect the runtime configuration.

## 6. Port Publishing: A Commonly Overlooked Exposure Point

### 6.1. Three Ways to Publish and What They Mean

~~~bash
# No host IP specified: usually publishes on all corresponding host interfaces.
docker run --publish 8080:8080 ...

# Requests binding only IPv4 loopback on the Docker host.
docker run --publish 127.0.0.1:18080:8080 ...

# Intentionally publish a UDP port (does not imply the same protection as TCP).
docker run --publish 127.0.0.1:15353:5353/udp ...
~~~

Commands containing `...` are **illustrative** and cannot be run verbatim. For production, check Docker Engine/Desktop version, IPv6, firewalls, and network routing; loopback binding should not be treated as proof of absolute isolation if reverse proxies/tunnels or unusual host configurations exist.

### 6.2. Relationship with NAT/Firewall

~~~text
External client -> host eth0:8080
  -> Docker port publishing/NAT/routing rules
  -> container IP:8080 on bridge
  -> application listener
~~~

Traffic entering a Docker-published port can be forwarded by host firewall/NAT rules. Rules inserted by Docker can affect how the host firewall handles forwarding; **a host `INPUT` rule for TCP 8080 is unlikely to be the sole filtering point for DNATed and forwarded traffic**.

### 6.3. `0.0.0.0` Does Not Mean "Accessible Only from Containers"

A process binding `0.0.0.0:8080` inside **a bridge container's network namespace** means listening on IPv4 interfaces inside that namespace. It **does not by itself** publish a host port. However, if `-p 0.0.0.0:8080:8080` or appropriate routing policies exist, the host can accept connections from external networks.

Conversely, a process binding `127.0.0.1` **inside the container** accepts traffic only from container loopback, so publishing a host port to the container IP may **not** reach this listener. Distinguish *bind address inside container* from *host publish bind address*.

### 6.4. IPv6 Changes the Assessment

- Hosts can have both IPv4 and IPv6 interfaces.
- Published ports without an explicit IP may bind IPv6 too in supporting configurations.
- Host v4 and v6 firewalls have separate policies.
- Containers/networks may enable IPv6 and direct routing depending on driver/daemon.

**Do not conclude "IPv4-only" just from checking `ss -lnt4` or one `curl -4` command.** Verify listeners/routing/firewalls for both protocol stacks when the environment supports them.

### 6.5. Published Ports Can Also Be Forwarded Elsewhere

A port bound only to loopback on the host can still be exposed externally by a reverse proxy, SSH tunnel, or port forwarding. During triage, map the **entire ingress path from client to container**; do not look solely at `docker port` output.

## 7. Host Networking: Fewer Network Layers, Less Isolation

### 7.1. Meaning of `--network host`

On Linux Docker Engine, a container in host network mode shares the host's network namespace. Processes use the host's interfaces, routing tables, and port space; the container does not get a separate bridge IP for its application interface in this model.

~~~text
                  Linux host network namespace
        +--------------------------------------------+
        | eth0, lo, routes, listening TCP/UDP ports  |
        | host services                              |
        | process from container --network host      |
        +--------------------------------------------+
~~~

### 7.2. Direct Security Impacts

1. Processes can bind host ports directly subject to capabilities/permissions and host policy.
2. Port conflicts with host services or other host-network containers.
3. Application listeners can be exposed across all host interfaces if bound to `0.0.0.0`/`::`.
4. The network namespace boundary between containers and the host is lost; `localhost` for the process points to host loopback, potentially reaching host-local listeners not intended for containers.
5. Host traffic observation, firewall/routing behavior, and ability to modify network config depend on the actual capabilities granted to the process.

**Important:** Host mode **does not automatically grant** `CAP_NET_ADMIN`, `CAP_NET_RAW`, or UID 0. However, when combined with `--privileged`/elevated capabilities, risk rises sharply. Even when running non-root with dropped capabilities, sharing the network namespace still removes a layer of separation.

### 7.3. `-p` Has No Bridge-Like Port Mapping Meaning

On Docker Engine, `--publish`/`-p` used with `--network host` does not create NAT port mappings like bridge mode and is typically ignored with a warning. The port bound by the process is the port in the host namespace itself. Therefore, do not use `-p 127.0.0.1:18080:8080` expecting to restrict a host-network app listening on `0.0.0.0:8080`.

### 7.4. Host Mode Is Not the Default Choice for Performance

Host networking can reduce some bridge/NAT overhead or support applications requiring the host network stack. Yet the cost includes losing network namespace isolation, port collisions, host service exposure risks, and firewall/observability complexity. Choose it only with clear measured/architectural justification and compensating controls.

### 7.5. Distinguishing Linux Docker Engine and Docker Desktop

Host networking on Docker Desktop has specific support/options depending on version (e.g., Docker Desktop 4.34+ documents opt-in host networking support), yet it is not completely identical to using the Linux host network namespace of a bare-metal Docker Engine. Windows containers, rootless Docker, and other platforms also have their own limitations. **Do not extrapolate Linux host-mode lab results to every OS without checking the documentation.**

## 8. Docker Overlay: Connecting Multiple Nodes with a Virtual Network

### 8.1. How an Overlay Network Works

In Docker Swarm, overlay networking lets services/tasks on different nodes within the same network communicate. A common implementation uses **VXLAN (Virtual Extensible LAN)** to encapsulate Layer-2 frames over an underlay IP network.

~~~text
Swarm node A                                  Swarm node B
--------------------                          --------------------
Container A                                   Container B
  eth0 (overlay IP)                              eth0 (overlay IP)
       |                                               |
    local endpoint                                  local endpoint
       |                                               |
    VXLAN encapsulation  ===== UDP underlay =====  VXLAN decapsulation
       |                                               |
    host physical NIC ---- routers / switches ---- host physical NIC
~~~

VXLAN is a transport mechanism, **not proof of end-to-end encryption or application authorization**.

### 8.2. Docker Swarm Control Plane and Data Plane

When deploying Swarm overlay, Docker documentation typically requires the following ports between participating nodes:

| Port/protocol | Common Role | Control |
| --- | --- | --- |
| **TCP 2377** | Swarm cluster management/control (manager) | Only approved Swarm nodes/management paths |
| **TCP/UDP 7946** | Node discovery/communication | Restrict to trusted node network |
| **UDP 4789** | Default VXLAN overlay data path | **Do not expose to untrusted networks/Internet** |

These numbers are common Docker Swarm defaults; network topologies or data-path ports may be customized. **Do not open these ports to 0.0.0.0/0** on the Internet just to let nodes connect. Use a private underlay network/VPN or equivalent protection and host/cloud firewall allowlists by node addresses.

### 8.3. Overlay Membership Does Not Automatically Microsegment

If multiple services join one overlay network, they can communicate at the network layer subject to policies and app listeners. Creating "one production-wide overlay" for every team enables wide lateral movement if a single service is compromised.

Design networks by trust zone:

~~~text
overlay-edge     : reverse proxy -> API
overlay-app-db   : API -> database
overlay-metrics  : approved metrics agents -> application endpoints

Unrelated worker: not attached to overlay-app-db.
~~~

**Protect Docker daemon/Swarm roles:** Principals authorized to create services/attach workloads to overlays can alter connectivity, so overlay membership is only one part of access control.

### 8.4. Swarm Routing Mesh and Published Ports

With Docker Swarm services, default `--publish` ingress mode can use the **routing mesh**: a node receiving a connection on a published port forwards it to a task on another node. Consequently, **a service running only on node B can still have a published port on node A**. When auditing attack surfaces, check Swarm service port publishing, not just container ports or nodes running tasks.

Swarm also supports `mode=host` for service port publishing per configuration, meaning the exposed port depends on nodes hosting tasks; do not confuse this with `--network host` on a Docker container. Read both the service port mode and network attachment configuration.

### 8.5. Overlay Encryption and Its Limits

Docker Swarm offers an option to create an **encrypted overlay network** on supported platforms (for example, `--opt encrypted`) to protect traffic between overlay endpoints/nodes using IPsec per Docker's implementation. **All overlay traffic** is not encrypted by default simply by using `--driver overlay`.

Limitations:

- Control-plane TLS does not mean the overlay application data plane is encrypted.
- Encrypted overlay has requirements/platform caveats and performance costs.
- Encryption configuration does not protect data if an endpoint/application is compromised.
- Workloads outside the overlay (hostNetwork, published ports, external clients) may take other paths.
- Workload-to-workload mTLS remains valuable for **service identity, mutual authentication, and authorization**, especially in zero-trust architectures.

### 8.6. `--attachable` Is Not Purely a Convenience Attribute

An `--attachable` Swarm overlay allows standalone containers to attach subject to Docker permissions and platform capabilities. If Docker daemon privileges are overly broad, an operator/attacker can spin up a container into another service's network. Restrict daemon/API access, network creation, and membership operations.

## 9. Docker Overlay vs. Kubernetes CNI: Do Not Equate Them

Kubernetes defines a Pod network model and uses a **CNI plugin** or networking solution to implement connectivity. Plugins may use bridge/veth, VXLAN, Geneve, IP-in-IP, native routing, eBPF, or cloud VPC mechanisms; they do not default to the **Docker Swarm overlay driver**.

| Aspect | Docker Swarm overlay | Kubernetes Pod networking |
| --- | --- | --- |
| Control plane | Swarm cluster management/services | Kubernetes API/control plane + CNI management |
| Data plane | Docker overlay/VXLAN per config | CNI-dependent: VXLAN, IPIP, native routing, eBPF... |
| Service discovery | Swarm DNS/VIP/tasks | Kubernetes Services/DNS, kube-proxy or eBPF equivalents |
| Workload segmentation | Docker networks, service attachments, firewalls | Namespaces + NetworkPolicy (if enforced by CNI) + additional policies |
| Host namespace | Docker `--network host` | Pod `hostNetwork: true` |
| Encryption | Docker overlay `--opt encrypted` on supported platforms | CNI/platform-specific WireGuard/IPsec/mTLS; **not on by default** |
| Policy portability | Docker-specific | Common Kubernetes NetworkPolicy API, enforcement CNI-dependent |

A Kubernetes Service with ClusterIP **is not a firewall**, and a Pod in its own namespace **is not automatically network-isolated** without a NetworkPolicy or dedicated product enforcing it.

### 9.1. Pod Namespace Differs from a Single-Container Namespace

Standard containers **within the same Kubernetes Pod** share a network namespace and IP/port space; they can communicate over `localhost`. This differs from separate Docker bridge containers. When threat-modeling sidecars, treat a Pod as one trust unit at the network layer.

### 9.2. CNI Overlays Do Not Automatically Require Swarm Ports

Flannel VXLAN, Calico VXLAN/IP-in-IP, Cilium Geneve/VXLAN, or cloud VPC implementations have different underlay ports/protocols and firewall requirements. **Do not open TCP 2377, TCP/UDP 7946, or UDP 4789 just because a cluster is Kubernetes.** Consult your actual CNI version and mode documentation to determine required underlay ACLs.

## 10. Kubernetes Pod Network, `hostNetwork`, and Cluster-External Ports

### 10.1. Pod Network Model

Kubernetes typically assigns an IP per Pod; containers within the same Pod share a network namespace and `localhost`. Pods on different nodes can communicate according to the cluster networking model implemented by the CNI (subject to policy/network). That **does not** mean they share an actual physical Ethernet broadcast domain or a single Docker bridge.

~~~text
Node A                                Node B
  Pod orders-api (10.244.x.y)           Pod orders-db (10.244.a.b)
        |                                      |
    CNI veth/routing                    CNI veth/routing
        |                                      |
      node NIC ===== underlay / tunnel ===== node NIC
~~~

### 10.2. `hostNetwork: true`

~~~yaml
# Pseudocode Pod fragment, do not deploy directly in production.
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: node-agent
      image: registry.example.invalid/team/node-agent@sha256:REPLACE_WITH_DIGEST
~~~

A Pod with `hostNetwork: true` uses the node's network namespace rather than a standard Pod network namespace. It may be needed for certain node agents or networking components, but carries risks:

- Processes can listen directly on node IPs/interfaces.
- Shares the host port space, causing port collisions.
- Traffic to host services/loopback differs from the Pod bridge model.
- NetworkPolicy evaluation no longer applies identically to normal Pods; depending on the CNI, `hostNetwork` traffic may **not** be isolated by standard Kubernetes NetworkPolicy.
- Requires appropriate Linux permissions, Pod Security Standards, and runtime security context; `hostNetwork` does not equal `privileged`, yet expands the attack surface.

**Do not assume:** A default-deny NetworkPolicy for Pods always blocks a `hostNetwork` Pod with full semantics. Check CNI documentation and use host firewalls/host endpoint policies if supported.

### 10.3. `hostPort` vs. `NodePort`

- `containerPort`: declares metadata about a container port; does not open the node by itself.
- `hostPort`: maps a Pod/container port to a specific port on the node via runtime/CNI port-mapping mechanisms; increases exposure and risks port contention.
- `Service type: NodePort`: instructs Kubernetes to expose a service via a port on the node network per cluster config; not limited to the node running the Pod.
- `Service type: LoadBalancer`: may provision an external load balancer per cloud/controller; reachability depends on provider/firewalls.
- `Ingress/Gateway`: HTTP/TCP/UDP routing per controller, usually the application entry point; does not replace backend policies.

**Audit the end-to-end path**: DNS/public LB → node/ingress/gateway → Service/Pod IP → app listener. Never look solely at `containerPort` and declare a service unexposed.

### 10.4. Pod Security Standards

Kubernetes Pod Security Standards (PSS) enforce constraints around `hostNetwork`, `hostPort`, and host namespaces in security profiles (e.g., Baseline/Restricted forbid host namespaces). Enforce via Pod Security Admission or an equivalent policy engine, with audited exceptions per approved namespace/workload. Do not rely on NetworkPolicy alone to stop a team from creating a `hostNetwork` Pod if they have workload creation rights and admission control does not restrict it.

## 11. NetworkPolicy: Microsegmentation at the Pod Layer

### 11.1. NetworkPolicy Does Nothing Without CNI Support

The Kubernetes NetworkPolicy API describes ingress/egress intent for Pods, while enforcement belongs to the CNI/network policy provider. A cluster can accept and store a `NetworkPolicy` object in the API without the dataplane **enforcing** it if the plugin lacks support or the feature is disabled.

**Mandatory verification with real traffic:** After creating a policy, a connection from an out-of-scope Pod must be denied while permitted paths continue working. `kubectl get networkpolicy` is insufficient proof of enforcement.

### 11.2. Default Behavior Without Policies

Under the Kubernetes NetworkPolicy model, Pods not selected by ingress/egress isolation policies can send/receive traffic per default network reachability. Creating a separate namespace **does not automatically apply default-deny**.

### 11.3. Sample Default-Deny

~~~yaml
# Deploy only in a sandbox demo namespace, as it can block all communication.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy selects Pods in namespace `demo` and enables isolation for both ingress and egress per the NetworkPolicy model; having no allow rules, it denies traffic within policy scope **except for implemented CNI/host traffic exceptions**.

**Danger in production testing:** A default-deny egress can break DNS, DB connections, metrics, external APIs, readiness probes, or special node/system flows depending on the platform. Prepare allow rules and roll out per namespace/canary.

### 11.4. Ingress: Only API Allowed into PostgreSQL

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-from-orders-api
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

This rule allows **ingress to `app=orders-db` Pods in namespace `demo` only from `app=orders-api` Pods in the same namespace** on TCP/5432 per NetworkPolicy semantics. If the client has default-deny egress, **corresponding egress must also be granted**; a one-sided ingress allow does not guarantee connectivity succeeds.

### 11.5. Egress: Only API to DB on TCP/5432

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress-to-db
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

With `default-deny-all` already in `demo`, combining the two ingress/egress rules above permits the API→DB flow; other connections remain blocked. Return traffic for permitted connections is generally handled by dataplane/CNI connection tracking; exact execution details should be checked when debugging.

### 11.6. DNS Is Often Forgotten After Default-Deny

In many clusters, DNS runs in `kube-system` via CoreDNS Pods. Example DNS egress:

~~~yaml
# SAMPLE for clusters with CoreDNS pods labeled k8s-app=kube-dns in kube-system.
# Adjust if using NodeLocal DNSCache, external DNS, or different labels.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress-dns
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
~~~

Here **namespaceSelector and podSelector within the same `to` element** mean the intersection of both conditions (AND). Separate `to` elements are alternatives (OR). A single YAML indentation error can accidentally allow DNS to every Pod in a namespace or every namespace containing a matching Pod label.

**Technical note:** NodeLocal DNSCache, hostNetwork DNS, NAT before/after NetworkPolicy, and Service VIPs can make this policy insufficient or behave unexpectedly. Check your CNI mode and test both UDP and TCP DNS in a lab.

### 11.7. NetworkPolicy Is an Additive Set of Allow Rules

If multiple NetworkPolicies select a Pod, allowed flows in each direction are **unioned (additive)**. Standard NetworkPolicy has no dedicated `DENY` rule that takes precedence over all allows. Therefore:

- A default-deny combined with an overly broad allow rule can open unintended traffic.
- Every Pod/namespace label used as a security selector must be governed.
- Some CNI policy extensions support priorities/deny/FQDN/L7, yet those are **not** standard NetworkPolicy API semantics.
- For traffic between two Pods to succeed, both the source's egress **and** the destination's ingress must not be blocked by policy.

### 11.8. Namespace Label and Selector Risks

If permission to edit namespace labels is granted broadly, someone can change a label to slip into a `namespaceSelector` allowlist. Protect labels used for security policies via RBAC/admission. Even with the standard `kubernetes.io/metadata.name` label, verify platform/Kubernetes version consistency and do not equate a namespace name with the trust level of all Pods inside it.

## 12. NetworkPolicy Is Not a Firewall for Every Corner

### 12.1. Cases Requiring Attention

| Case | Important Limitation |
| --- | --- |
| `hostNetwork` Pods | Enforcement may differ or fall outside standard CNI pod policies |
| Traffic from host/node to Pod | Has special exceptions/semantics; do not assume NetworkPolicy blocks all of it |
| NodeLocal DNSCache | DNS may go via node-local IP, not matching CoreDNS Pod selectors |
| Service VIP/NAT | Address seen by the policy engine may differ from client destination IP, depending on dataplane |
| Ingress controller | Traffic to Pod may carry gateway/node source IP or be SNATed |
| Pod→cloud metadata endpoint | Requires host/cloud metadata protections beyond NetworkPolicy |
| L7 identity/auth | Standard NetworkPolicy filters network/port, unaware of user/JWT/HTTP path |
| TLS certificate verification | Not provided by NetworkPolicy |
| Network traffic within same Pod | Containers share network namespace and localhost |
| Privileged attacker/host compromise | Can alter netfilter/eBPF/routes and bypass many network policy layers |

### 12.2. NetworkPolicy Does Not Encrypt

A policy allowing TCP/5432 does not automatically enable TLS for PostgreSQL. If traffic crosses node boundaries or multi-tenant environments, configure **proper endpoint TLS/mTLS**, validate certificates/identities, and restrict database user privileges; or use CNI encryption where appropriate without replacing application authentication.

### 12.3. CNI-Specific Policies

Some CNIs support extensions such as global network policies, host endpoint policies, L7-aware eBPF policies, FQDN-based egress, or policy tiers. These help address standard NetworkPolicy limits **when configured and tested properly**, though they are not portable across all CNIs. Document versions, kernel prerequisites, and policy verdict observability before relying on them.

## 13. Host Firewalls, Docker Firewall Backends, and Packet Processing Order

### 13.1. Do Not Look Only at the Host `INPUT` Chain

An external packet arriving at a Docker-published port can be DNATed/forwarded, so its path through Linux forwarding/firewall chains can differ from a packet destined for a local host process. Docker creates its own firewall/NAT rules per backend to implement networking. Outcomes also depend on host/cloud CNI rules, iptables/nftables backends, rootless/Desktop modes, and versions.

### 13.2. `DOCKER-USER` Is Not the Answer for Every Host

On Docker Engine configured with the **iptables firewall backend**, `DOCKER-USER` is a chain commonly documented by Docker for administering custom rules on forwarded traffic prior to Docker's own forwarding rules. However, **do not assume this chain exists or carries identical semantics when Docker uses the nftables backend**, as the nftables backend differs in hooks/chains and integration.

**Practice:** Check the Docker Engine version/firewall backend, host firewall framework, and actual packet path; coordinate with platform/security owners before writing rules. Do not paste flush/nftables/iptables commands from blog posts onto production hosts.

### 13.3. Example Debugging Questions

- Which chain does a request arriving at host `eth0:8080` hit before DNAT and after DNAT?
- Does a cloud security group or provider firewall block ingress outside the host?
- Does the Docker container listen on `0.0.0.0` inside its namespace or only `127.0.0.1`?
- Does `docker port` show `0.0.0.0`, `127.0.0.1`, or an IPv6 bind?
- Is the overlay task exposed via Swarm routing mesh across other nodes?
- Does a proxy, load balancer, SSH tunnel, or ingress change the source IP?

### 13.4. Full Conditions for a Port to Be Exposed

~~~text
Exposure = listener exists
           AND path exists (routing / publish / proxy / service)
           AND network/firewall allow
           AND peer can reach protocol/address
           AND application accepts connection
~~~

Factors can differ between IPv4/IPv6 and across nodes. **Do not use a single "port published" checkmark as the sole conclusion; yet unnecessary publishing remains a risk that must be eliminated.**

## 14. DNS, Service Discovery, and Lateral Movement

### 14.1. DNS Is Both a Convenience and an Attack Vector

In user-defined Docker bridges and overlay/Swarm, DNS/service discovery lets containers find each other by name. Kubernetes likewise uses DNS for Services/Pods per configuration. If a container is compromised and has network reachability, looking up `orders-db`, `vault`, `metrics`, or service names reduces reconnaissance effort.

**Controls:** Network segmentation, DNS egress controls where appropriate, authentication/mTLS at destination services, logging DNS/connection anomalies, and protecting credentials and applications. Do not merely rename services to "hide" a database.

### 14.2. An IP Is Not a Service Identity

A container/Pod IP can change after restart/rescheduling. Static-IP firewalls are hard to maintain and can grant permissions to the wrong workload when IPs are reused. Use managed workload identity/policy selectors, ServiceAccounts, mTLS identities, and release provenance where supported.

### 14.3. Network Exposure Does Not Equal Application Authorization

Even when only the API can reach DB port 5432, if the DB does not require strong accounts or the application has overly broad database privileges, compromising the API still causes data loss. **NetworkPolicy reduces lateral movement paths; it does not replace least-privilege DB credentials, TLS, secret rotation, and safe queries.**

## 15. Egress: Data Exfiltration Paths from a Compromised Container

### 15.1. Bridge/NAT Often Allows Outbound in Common Configurations

A container might publish zero ports yet still have network egress through host NAT/routing; an attacker can call an external C2/HTTP endpoint or access internal metadata/secret systems if policy permits.

### 15.2. Egress Threat Model

~~~text
Compromised app container
       |
       +--> external HTTPS endpoint: data exfiltration
       +--> registry/package manager: download payload or rogue image
       +--> internal database: lateral movement
       +--> cloud metadata endpoint: credential theft (cloud/policy dependent)
       +--> DNS: domain resolution or DNS-based exfil
~~~

### 15.3. Recommended Controls

1. Egress allowlist for **only required services/ports**.
2. Route through an approved proxy/gateway when domain/TLS/HTTP control is needed.
3. Host/cloud metadata protection (e.g., restricting metadata identity per workload and cloud mode).
4. Policy-enforced and monitored DNS controls.
5. Least-privilege secret injection; never bake long-lived credentials into images.
6. Runtime alerts for unusual destinations/ports.
7. Prevent out-of-scope Pods/service accounts from editing NetworkPolicies or routes.

**Warning:** IP-based policies do not enforce FQDNs in standard Kubernetes NetworkPolicy; DNS records can change and CDNs have many IPs. When FQDN-aware egress policies are required, use a supporting CNI/proxy and verify behavior when DNS changes.

## 16. Encryption: VXLAN, IPsec, WireGuard, and TLS Are Not the Same

| Mechanism | Typical Expected Protection | Does Not Automatically Protect Against |
| --- | --- | --- |
| VXLAN encapsulation | Layer-2 overlay connectivity over Layer-3 underlay | Data confidentiality, application authentication |
| Docker encrypted overlay | Can protect overlay data plane via IPsec on supporting platforms | Traffic outside the overlay, endpoint compromise |
| CNI WireGuard/IPsec mode | Node/pod dataplane encryption depending on plugin/config | Client/service identity/application auth |
| Service-to-service TLS/mTLS | Transport security and peer authentication when properly configured | Malicious/compromised endpoints, app CVEs |
| Kubernetes NetworkPolicy | Limits reachability by Pod/port/peer | Encryption and user-level authorization |
| Host firewall | Filtering by address/port/state/routing | Image trust, secret protection, and code vulnerabilities |

**Do not assume encryption solely from the interface name "overlay".** Verify actual configuration, traffic paths, key management, certificate verification, performance, and authorized packet observation tests. If transport encryption exists while an attacker controls an endpoint, data can still be read at that endpoint.

### 16.1. Encrypted Overlay Is an Operational Option

In a Docker Swarm lab you can create:

~~~bash
# Only in a prepared Swarm sandbox; do not run in production.
docker network create --driver overlay --attachable --opt encrypted lab-overlay-secure
~~~

Prerequisites: Swarm is properly initialized/joined, underlay ports are allowed within the **node trust zone**, the daemon/OS supports the feature, and the learner has network creation permissions. If the environment lacks Swarm or policies restrict it, analyze the configuration on paper instead of initializing a cluster.

### 16.2. Internal Encryption Can Pair with mTLS

An overlay/tunnel may encrypt between nodes without necessarily identifying that app A is connecting to app B. For zero-trust service-to-service communication, mTLS/certificate identity and app authorization constrain trust at the service layer. Avoid the mistake of letting "every workload reach the DB just because they share an overlay".

## 17. Kernel/Network Privileges and Reducing Network Abuse Capabilities

### 17.1. `CAP_NET_ADMIN` and `CAP_NET_RAW`

A container with `CAP_NET_ADMIN` can perform network administration operations in its applicable namespace (such as interfaces/routes/firewalls per kernel permissions). `CAP_NET_RAW` can permit raw/packet sockets and must be carefully reviewed for workloads without a valid need. Do not grant capabilities by default just so `ping`/`tcpdump` tools work.

### 17.2. Example Least-Privilege Docker Configuration

~~~bash
# Run in lab; image must be organization-approved and verified.
# Bridge network created beforehand; app needs no network management privileges.
docker run --rm --network lab-app-net \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  busybox:1.36.1 sh -c 'id; cat /proc/net/dev'
~~~

The command may fail if an image/application needs filesystem writes or specific capabilities. This is a **privilege-reduction illustration**, not a guarantee every app runs with only these options.

### 17.3. Rootless and User Namespaces

Rootless Docker/Podman may use user-space networking such as `slirp4netns`/`pasta` or equivalents; traffic paths, port publishing, host exposure, and performance may differ from rootful Linux bridges. Rootless **reduces daemon/process privileges**, yet does not eliminate egress, secret leaks, or port exposure risks. When using rootless, re-test every assumption rather than copying rootful Docker firewall/topology notes verbatim.

### 17.4. `--privileged` to Fix Network Errors Is an Anti-Pattern

If an application reports missing bind or network access permissions, do not grant `--privileged` or full `CAP_NET_ADMIN` just to "make it work" before determining:

- Which port and interface is the process binding?
- Does it truly need `hostNetwork`, or just a specific published port?
- Is there a genuine raw-socket requirement, or a debugging error?
- Can an approved sidecar/gateway/proxy be used instead of granting privileges?
- Which operation is Kubernetes Pod Security/SELinux/AppArmor/seccomp blocking?

## 18. Observing the Network in the Right Place Without Causing Harm

### 18.1. Evidence from Docker

~~~bash
# Read-only in Docker lab.
docker network ls
docker network inspect lab-app-net
docker ps --format 'table {{.Names}}\t{{.Networks}}\t{{.Ports}}'
docker port lab-web
docker inspect -f '{{.HostConfig.NetworkMode}}' lab-web
~~~

`docker port` shows published port mappings, not all listeners inside the container. `docker network inspect` describes membership/config, without proving egress is blocked or TLS is enabled.

### 18.2. Evidence from the Host

~~~bash
# Read-only; commands depend on Linux tool availability.
ss -lntu
ip address show
ip route show
~~~

`ss` on the host observes the host network namespace; it generally does not list sockets inside isolated container namespaces. Inspecting listeners inside containers requires appropriate tools/debug workflows and authorization; avoid escalating capabilities in production just for debugging.

### 18.3. Evidence from Kubernetes

~~~bash
# Scoped to a namespace where the learner has permission; do not apply to production policies.
kubectl -n demo get pods -o wide
kubectl -n demo get services
kubectl -n demo get networkpolicies
kubectl -n demo describe networkpolicy default-deny-all
~~~

These commands reveal resources/policy objects, yet **do not by themselves prove dataplane enforcement**. Combine them with connection tests/flow logs/CNI observability to verify.

### 18.4. Safe Packet Capture

Packet capture on the host/overlay can expose sensitive unencrypted application data. It typically requires high privileges and can affect performance and data privacy. In labs, use sandbox captures on dummy traffic, retaining only necessary headers/metadata; **never run `tcpdump -i any` on a production host for practice**.

### 18.5. Questions a Network Audit Must Answer

- Which network namespace does the container/Pod use?
- Which ports does the host listen on/publish (IPv4/IPv6)?
- Which services are allowed to call the backend DB?
- Does ingress arrive via the gateway or directly via the node/host?
- Is egress to the Internet/metadata/other namespaces restricted?
- Are VXLAN/Swarm underlay ports exposed to the Internet?
- Is the overlay data plane encrypted?
- Are NetworkPolicies enforced by the CNI?
- For what measured/approved reason does any workload require `hostNetwork`/`hostPort`?
- Is log/flow metadata sufficient to investigate lateral movement?

## 19. Reference Architecture: Separating Frontend, API, and Database

### 19.1. Security Objectives

A three-tier application has:

- Gateway as the single entry point for authorized HTTP/HTTPS.
- API accepting traffic only from the gateway and calling the database with dedicated credentials.
- Database with no host-published port or cloud public IP.
- Images pinned by digest, with scan/SBOM/signature checks in the release pipeline.
- CI/network/security owners granted necessary permissions without **by default** controlling the entire Docker daemon or cluster.

~~~mermaid
flowchart LR
    U["Allowed clients"] --> G["Gateway"]
    G -->|"TCP 8080 / TLS or mTLS"| A["orders-api"]
    A -->|"TCP 5432 + DB auth/TLS"| D["orders-db"]
    X["Unrelated container"] -. "DENY by topology/policy" .-> D
    A -->|"restricted DNS/approved APIs"| E["Egress gateway/DNS"]
~~~

### 19.2. Illustrative Compose Network Attachment

~~~yaml
# DESIGN DOCUMENT, not a production deployment stack.
# Placeholder image digests and gateway configs must be replaced with real artifacts.
services:
  gateway:
    image: registry.example.invalid/team/gateway@sha256:REPLACE_GATEWAY_DIGEST
    ports:
      - "127.0.0.1:18080:8080"  # lab localhost; production uses an approved LB/ingress
    networks:
      - edge
      - app

  orders-api:
    image: registry.example.invalid/team/orders-api@sha256:REPLACE_API_DIGEST
    networks:
      - app
      - backend
    # Do not publish 8080 directly to the host.

  orders-db:
    image: registry.example.invalid/team/orders-db@sha256:REPLACE_DB_DIGEST
    networks:
      - backend
    # Do not publish 5432 to the host.

networks:
  edge:
    driver: bridge
  app:
    driver: bridge
  backend:
    driver: bridge
    internal: true
~~~

**Example limitations:** This Compose file describes **topology** rather than actual gateway routing, credentials, DB volumes, readiness/health checks, TLS certs, or production secret stores. Do not assume the gateway automatically forwards to the right API; configure routes and protect ingress. With `backend.internal: true`, the API still needs `app`/`edge` networks to receive requests and perform policy-governed egress. An internal network does not stop the API from reaching elsewhere over another interface.

### 19.3. Additional Conditions

| Layer | Required Controls |
| --- | --- |
| Gateway | TLS, authentication, rate limits, request validation, access logs |
| API | Non-root, read-only filesystem where feasible, dropped capabilities, secrets outside image |
| DB | No public port published, least-privilege user permissions, TLS/password policy, network restricted |
| Runtime | Signature/provenance verification, digest pinning, CVE triage, seccomp/AppArmor/SELinux |
| Network | No unnecessary host mode, explicit ports, egress policy, host firewall and IPv6 review |
| Operations | Auditable network membership changes, port publish changes, runtime anomalies |

### 19.4. Do Not Let the Docker Socket Break Topology

A process authorized to control the Docker daemon on a host can create new containers, attach to backend networks, bind-mount host paths, or alter network configurations. Therefore, **Docker daemon/API control paths** must be strictly restricted, and `/var/run/docker.sock` must never be mounted into untrusted workloads merely for service discovery.

## 20. When to Choose Bridge, Host, or Overlay

### 20.1. Decision Matrix

| Scenario | Typically Reasonable Choice | Protection Plan |
| --- | --- | --- |
| Single Docker host, a few internal services | User-defined bridges per trust zone | Publish only gateway, never publish DB, review network membership |
| Application needs to call another service on same host | Bridge and host-published port **only if truly required** | Bind loopback/approved interface + firewall + authentication |
| Node agent needing native host networking | Host mode per specific requirement | PSS/approval, cap drop, non-root, host firewall, audit |
| Multiple nodes in Docker Swarm | Overlay networks per service trust zone | Underlay ACLs, encrypted overlay if suitable, mTLS, and port publish review |
| Kubernetes cluster | Platform CNI networking, NetworkPolicy, and admission | Do not pick Docker Swarm overlay driver over CNI |
| Multi-tenant/trust-zone environment | Separate namespaces/projects/networks and IAM, possibly separate clusters/hosts | Genuine microsegmentation and policy enforcement, not bridge names alone |
| Sensitive cross-node traffic | Overlay/routed CNI + verified encryption | Service TLS/mTLS, CNI/underlay encryption when needed |
| Performance-critical application | Benchmark across supported network options | Measure before choosing host mode, monitor security tradeoffs |

### 20.2. Bridge Alone Is Insufficient Against Same-Trust-Domain Attackers

If another container on the same network is compromised, it can send traffic directly to a DB without a host-published port. Database authentication and separating unrelated workloads are required; in Kubernetes, pod-level NetworkPolicy is required.

### 20.3. Overlay Does Not Solve Node Compromise Threats

If an attacker gains admin privileges on a node/daemon or Swarm manager, they can manipulate workloads/network membership and observe traffic before/after encryption. Overlay encryption protects data-in-transit between nodes within implementation scope, yet does not replace node hardening, mTLS/app authorization, and compromise detection.

### 20.4. Choose Host Mode Only When Risk Is Approved

A workload requiring `hostNetwork` for multicast/low-level protocols or host networking performance should not be granted `privileged` merely because it uses host mode. Document application requirements, listener bindings, expected ports, capability budgets, PSS exceptions, host firewalls, and rollback plans.

## 21. Scenario 1: Bridge Container Exposes Database Port

**Simulation:** Someone runs a PostgreSQL container on a user-defined bridge and publishes:

~~~text
Container: orders-db, separate namespace, 172.20.0.3:5432
Host published: 0.0.0.0:5432 -> 172.20.0.3:5432
Cloud firewall: TCP/5432 allowed from an overly broad CIDR
App owner thinks: "the database is only inside a bridge, so it's safe"
~~~

### 21.1. Investigation

1. `docker port orders-db` shows host binding `0.0.0.0`.
2. Docker daemon and cloud firewall permit a path from the Internet to the host.
3. Are PostgreSQL listeners/database auth open to that source?
4. Is there another IPv6 binding/forwarding path?
5. Are proxies/load balancers or host firewall rules altering the path?

### 21.2. Risk Reduction

- Narrow or remove DB `ports`/`--publish`; **do not just change `EXPOSE`**.
- Allow only the API and approved admin paths to reach the DB; use a backend-only network or policy.
- Check credentials/auth/TLS and rotate if signs of unauthorized access exist.
- Document changes; test allowed API→DB and denied external client→DB.
- Reconcile image/runtime state after redeploys, ensuring Compose/service configs do not recreate the port.

**Lesson:** A bridge network namespace does not prevent a published port from being exposed on a host interface.

## 22. Scenario 2: Host Mode Bypasses Network Segmentation Assumptions

**Simulation:** A monitoring agent is configured with `--network host`, while the team assumes it is isolated by a `monitoring` bridge network. The agent has a debug listener bound to `0.0.0.0:6060`.

### 22.1. Issues

- The agent has no separate bridge IP for its service port.
- The debug listener can appear directly on node interfaces.
- Host port 6060 can be scanned externally if network/firewall rules permit.
- The agent can reach host-local sockets/services via `127.0.0.1` that would not be reachable from an isolated bridge.
- Standard K8s Pod NetworkPolicies or Docker bridge ACLs do not necessarily control host-mode traffic.

### 22.2. Actions

1. Confirm `HostConfig.NetworkMode` or `spec.hostNetwork`.
2. List listeners/host interface binds in a sandbox; cross-check `ss -lntu`.
3. Restrict the debug listener to a specific interface/loopback or disable it entirely.
4. Apply host firewalls/underlay ACLs and app authentication.
5. Reduce Linux capabilities; avoid running privileged unless required.
6. Evaluate moving the agent into its own network namespace if host mode is not truly required.

**Lesson:** Host networking is a decision to **share the network namespace**, not just a convenient shortcut for ports.

## 23. Scenario 3: Swarm Overlay with an Unprotected Data Plane

**Simulation:** A 4-node Swarm spans cloud/public networks; UDP/4789 was opened from all sources "so the overlay works". Services share a single overlay; neither encryption nor application mTLS is enabled.

### 23.1. Risks

- The VXLAN data plane traversing a network outside the trust boundary can be observed or tampered with depending on threat model and underlay topology.
- Broadly opening underlay UDP ports increases the attack surface of node/encapsulation implementations.
- Multiple services on the same overlay increase potential lateral movement.
- Swarm routing mesh service ports can appear on multiple nodes, expanding ingress.
- Control-plane TLS, if present, does not replace encryption/data authorization between workloads.

### 23.2. Mitigation

- Move Swarm node traffic onto a controlled private/segmented underlay; allowlist node CIDRs/peers.
- Protect TCP/2377, TCP/UDP 7946, and UDP/4789 by roles and actual addresses used.
- Separate overlays by trust zone; do not place all services on one global overlay.
- Enable encrypted overlay on supported platforms after testing performance/compatibility.
- Use mTLS between services needing strong identity.
- Audit `docker service inspect`/network membership/port publishing and protect manager/daemon access.

**Lesson:** Overlay is a multi-node connectivity mechanism; underlay ACLs and app-layer authentication must still be designed.

## 24. Scenario 4: Kubernetes Default-Deny Blocks API-to-DB Calls

A team deploys `default-deny-all` and creates only an ingress policy for PostgreSQL. Result: API calls to the DB still time out.

**Likely cause:** The API is denied egress by default-deny; DB ingress allow **is insufficient on its own**. Additionally, DNS lookup for `orders-db` may fail without a DNS egress rule.

### 24.1. Inspection Order

1. Do Pod labels/namespaces match the selectors?
2. Does API source egress allow the DB destination on TCP/5432?
3. Does DB destination ingress allow the API source?
4. Is DNS resolution working? NodeLocal DNS or CoreDNS?
5. Is the CNI actually enforcing policies?
6. Are app DB listeners and credentials correct?
7. Does traffic via Service VIP/NAT have CNI-specific behavior?

### 24.2. Proper Fix

- Create an egress allow policy from API to DB and an ingress allow from API into DB.
- Allow DNS UDP/TCP 53 matching the cluster's actual DNS topology.
- Run explicit allowed and denied connection tests with clear results.
- Keep default-deny intact; do not open `egress: - {}` to all destinations just to stop timeouts.
- If the policy engine does not enforce, fix the CNI/admission platform instead of claiming segmentation succeeded.

## 25. Runbook for Investigating Network Exposure / Lateral Movement Incidents

### 25.1. Indicators

- A container is listening on an unapproved host/public port.
- DNS/flow logs show a Pod/Container scanning many ports on peer services.
- Unexpected egress from a container to the Internet or cloud metadata endpoint.
- VXLAN/Swarm underlay traffic arriving at a node from an address outside the allowlist.
- A workload uses host network despite policies/architecture requiring an isolated Pod network.
- NetworkPolicy objects exist, yet denied traffic still connects.

### 25.2. Response Plan

1. **Declare scope:** Host, container/Pod, network namespace, OCI image digest, cluster/node/network ID, owner.
2. **Preserve evidence:** Read-only Docker/Kubernetes/network configs, ports, flow logs, timestamps, CNI version; do not delete containers or flush firewalls hastily.
3. **Map packet path:** Client → underlay/host/publish/routing/NAT → namespace/Pod IP → listener.
4. **Assess exposure:** IPv4/IPv6, public/private LBs, reverse proxies, Swarm routing mesh, hostNetwork/hostPort/NodePort.
5. **Assess lateral movement:** Reachable peer networks/Pods/services, authentication/secrets, DB privileges, egress destinations.
6. **Contain carefully:** Block ingress/egress or quarantine workloads per incident decision; avoid disrupting critical services or destroying forensics.
7. **Fix configuration:** Remove unnecessary publishing, switch host mode to bridge/Pod network where appropriate, separate bridges/overlays, and add NetworkPolicy and host firewall rules.
8. **Hardening:** Reduce capabilities, rootless/non-root, secrets, mTLS, image verification/vulnerability gates.
9. **Verify:** Allowed + denied connection tests, port bindings/flow logs, runtime imageIDs/policy versions.
10. **Postmortem:** Infrastructure-as-code drift, who created the network, why policies/tests missed it, alert gaps, and owners/deadlines.

### 25.3. Sample Evidence Record

~~~text
incident_id:     <internal-ID>
timestamp:       <RFC3339 with timezone>
host/node:       <host or node ID>
runtime:         Docker / containerd / CRI-O
network_mode:    bridge / host / overlay / CNI-specific
network_names:   <Docker networks / Kubernetes namespace>
image_digest:    sha256:<actual-image-manifest-or-index>
container_or_pod: <stable workload reference>
listener:        <TCP/UDP local and advertised ports>
publish_path:    <hostIP:port, LB, NodePort, ingress, mesh>
underlay_path:   <VXLAN/cross-node path if any>
policy_version:  <host firewall/CNI/admission revision>
observed_flow:   <source/destination/action, sanitized>
scope:           <reachable victims and external endpoints>
containment:     <action, owner, approval>
verification:    <allow/deny tests and time>
~~~

Do not store bearer tokens, DB passwords, packet payloads containing sensitive data, or private keys in reports. Record **unknowns** as `UNKNOWN` rather than inferring them from topology diagrams.

## 26. Configuration Standards and Network Governance

### 26.1. Changes That Should Be Treated as Security Changes

- Adding `--network host` or `hostNetwork: true`.
- Adding `--publish` or opening `hostPort`/`NodePort`/LoadBalancer.
- Switching from loopback bind to `0.0.0.0`/`::`.
- Attaching a workload to a backend bridge/overlay or another Kubernetes namespace trust zone.
- Adding static routes, enabling IP forwarding, or changing gateways.
- Opening VXLAN/gossip/control-plane ports between nodes.
- Disabling overlay encryption or NetworkPolicy enforcement.
- Adding Linux network capabilities, `privileged`, or Docker socket mounts.
- Changing CNI dataplane mode between VXLAN/native/eBPF or host firewall backends.

### 26.2. IaC and Admission Controls

Use code review, policy-as-code, and sandbox testing to catch these changes:

~~~yaml
# INTENT policy template for review, not a real Kubernetes/CNI API.
workloadNetworkRequirements:
  defaultMode: isolated-pod-or-bridge
  allowHostNetwork:
    onlyFor:
      - approved-node-agents
    requireSecurityReview: true
  forbidUnexpectedPublishedPorts: true
  requireDeclaredIngressPath: true
  requireDeclaredEgressDestinations: true
  preferDefaultDenyNetworkPolicy: true
  prohibitPrivilegedNetworkDebugInProduction: true
  verifyIPv4AndIPv6: true
  requireEncryptionForSensitiveCrossNodeTraffic: true
  auditNetworkAttachmentChanges: true
~~~

If a policy engine lacks support for a field (e.g., "forbid all host network" depending on admission controller), translate it into enforceable rules and test them; **an intent YAML file does not create security on its own**.

### 26.3. Controlling Who Can Modify the Network

| System | Permissions to Protect |
| --- | --- |
| Docker Engine | Docker daemon/socket access, `docker network create/connect`, `docker run -p` |
| Swarm | Manager/API permissions, create service/network, publish ports, attachable overlay |
| Kubernetes | Create/update Pods/Deployments, `hostNetwork/hostPort`, NodePort/LB Services, NetworkPolicy edits |
| CNI | Operator/CRD/global policies, node agent access, host firewalls and routing |
| Cloud | Security groups, load balancers, VPC routing/firewall/metadata policies |
| Host | Root/network capabilities, nftables/iptables, kernel sysctls |

Principals with administrative control over underlying layers can bypass many network controls, so RBAC, credential TTLs, GitOps approvals, logging, and separation of duties matter just as much as topology.

## 27. Guided Hands-On Labs and Verification Criteria

> **General safety rules:** Use only **Docker/Swarm/Kubernetes sandbox hosts** or tabletop exercises; runtime usage must be authorized by policy. `docker run` commands below require organization-approved images (which may be pre-pulled); in production, pin images by verified digest. Do not execute commands deleting containers, networks, or firewalls on shared hosts. Names `lab-sec-*` distinguish lab artifacts; if a name is already in use on another system, **do not delete that object**. Do not open database ports to the Internet to "test", and do not capture sensitive data.

### Lab A — Classifying Bridge, Host, and Overlay from Requirements

Three workloads:

~~~text
W1: orders-api and orders-db on a single Docker host; DB only needs calls from API.
W2: network telemetry agent needs to read host traffic; application has been reviewed.
W3: frontend/backend services across three Docker Swarm nodes.
~~~

**Tasks:**

1. Choose a network mode for each workload and justify via namespace boundaries.
2. Point out where unintended port publishing risks exist.
3. State corresponding egress/lateral movement controls.
4. For W2, explain why `host` mode does not automatically require `--privileged`.
5. For W3, distinguish VXLAN from encryption.

**Guided answer:** W1 should use user-defined bridges, backend unpublished, DB auth/TLS; W2 may need host mode **if** it genuinely requires the host namespace, while limiting capabilities, listener ports, and host firewalls; W3 uses Swarm overlays by trust zones, protects underlay ports, and considers encrypted overlay + mTLS. Do not conclude W3 is encrypted merely because it uses VXLAN.

### Lab B — Creating Bridges and Proving Network Membership

On an isolated Docker lab, create two bridge networks and dedicated lab containers:

~~~bash
# Precondition: lab-sec-* names do not exist, host port 18080 is unused.
docker network create --driver bridge lab-sec-front
docker network create --driver bridge --internal lab-sec-back

# Sample web service in frontend, published to host loopback.
docker run -d --rm --name lab-sec-web \
  --network lab-sec-front \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

# Client in frontend.
docker run -d --rm --name lab-sec-client \
  --network lab-sec-front \
  busybox:1.36.1 sleep 1800

# Sample backend service running HTTP/80 (NOT PostgreSQL).
docker run -d --rm --name lab-sec-backend \
  --network lab-sec-back \
  nginx:alpine

# Only web is additionally attached to the backend network.
docker network connect lab-sec-back lab-sec-web
~~~

**Observe topology:**

~~~bash
docker network inspect lab-sec-front
docker network inspect lab-sec-back
docker ps --filter name=lab-sec --format 'table {{.Names}}\t{{.Networks}}\t{{.Ports}}'
docker port lab-sec-web
~~~

**Test connectivity:**

~~~bash
# Client and web are on the same frontend network -> HTTP expected to succeed.
docker exec lab-sec-client wget -T 3 -qO- http://lab-sec-web/

# Client is not on backend -> backend name does not resolve via frontend DNS,
# and no network path is granted via lab topology. Expected to fail.
docker exec lab-sec-client wget -T 3 -qO- http://lab-sec-backend/

# Web is on backend -> expected to succeed.
docker exec lab-sec-web wget -T 3 -qO- http://lab-sec-backend/

# Only frontend web is published to host loopback.
curl --max-time 3 -I http://127.0.0.1:18080/
~~~

**PASS criteria:** Client→web is allowed; client→backend is unreachable by DNS/topology; web→backend is allowed; backend **has no `docker port` published mapping**. If a test fails because an image lacks `wget`, DNS, or container readiness, record the cause rather than treating it as a policy failure. A denied connection only proves the current topology, not protection against a Docker daemon admin.

**Clean up exact lab names only when confirmed created by you:**

~~~bash
docker stop lab-sec-web lab-sec-client lab-sec-backend
docker network rm lab-sec-front lab-sec-back
~~~

Do not run this cleanup on names colliding with others' workloads or in production.

### Lab C — Distinguishing Host Loopback Bind vs. Container-Internal Bind

Given three states:

~~~text
A: Container app binds 0.0.0.0:8080, Docker publishes 127.0.0.1:18080:8080.
B: Container app binds 127.0.0.1:8080, Docker publishes 0.0.0.0:18080:8080.
C: Container app binds 0.0.0.0:8080, Docker publishes 0.0.0.0:18080:8080.
~~~

**Questions:**

1. Which case is expected to provide **host-local ingress only** in a supporting Linux Docker configuration, excluding proxies/tunnels?
2. Which case may result in the app receiving no traffic through the published port because the listener binds only container loopback?
3. Which case exposes the host interface to external networks if firewalls allow?
4. Regarding IPv6 and reverse proxies, what else must be checked?

**Guided answer:** A enforces host loopback binding; B may fail to reach the listener because Docker forwards to the container IP, not internal `lo`; C risks public exposure. Check Docker version, IPv4/IPv6, and indirect paths. Do not assume "having `-p`" means the app responds without a proper listener.

### Lab D — Docker `EXPOSE` and Runtime `--publish`

Given:

~~~dockerfile
FROM nginx:alpine
EXPOSE 80
~~~

**Tasks:**

- Explain why `EXPOSE 80` alone does not make the host listen on port 80 for a new image.
- In Lab B, read `docker port lab-sec-web` to view the published host port.
- If a container has multiple listening ports, which ones appear automatically on the host when unpublished?
- Compare Compose `expose` and `ports` per your current version's docs.

**Answer:** `EXPOSE` is metadata/intent; `--publish`/Compose `ports` create host mappings per network mode. Service peers on the same bridge can access container listeners **without `-p`**; this is why internal segmentation is needed.

### Lab E — Network Namespace: How Host Differs from Bridge

On a **Linux Docker lab**, compare namespaces of the host and two containers without creating listeners:

~~~bash
# Command to read namespace inode on the host.
readlink /proc/self/ns/net

# Bridge container has a separate network namespace.
docker run --rm --network bridge busybox:1.36.1 \
  readlink /proc/self/ns/net

# Container shares the host network namespace per Linux Docker Engine.
docker run --rm --network host busybox:1.36.1 \
  readlink /proc/self/ns/net
~~~

**Tasks:**

1. Record the inode/netns IDs and explain the expected difference.
2. Explain why host mode causes port collisions.
3. On Docker Desktop/rootless, how might observed results differ?
4. Why does the host network namespace not automatically grant all Linux capabilities?

**Guided answer:** In typical rootful Linux Docker Engine, the host-mode process shares the host network namespace, while the bridge container has a distinct namespace. Namespace identity does not equal UID/capability identity. If the platform uses a VM/rootless network, explain the difference and check the docs; do not force Desktop to yield the exact same host inode.

### Lab F — Threat Modeling IPv4/IPv6 and Ingress Paths

A deployment has:

~~~text
Docker published port: 0.0.0.0:8443 -> container:443
Host eth0: private IPv4, public IPv6
Cloud firewall IPv4: restrict to office CIDR
Cloud firewall IPv6: no explicit restriction
Reverse proxy: terminates TLS and forwards HTTP to app
~~~

**Task:** Map client paths for both IPv4/IPv6, identify potential exposure, pose four verification questions on listener/proxy/Docker firewall, and propose actions.

**Guided answer:** Do not rely on an IPv4 firewall to conclude IPv6 is blocked. Check Docker binding `[::]`, IPv6 routing, host/cloud v6 firewalls, and proxy upstreams. Open only required interfaces/protocols, ensuring TLS/backend trust and policy logs.

### Lab G — Docker Swarm Overlay: Designing Node ACLs

Given a 3-node Swarm lab:

~~~text
manager-a: 10.20.0.10
worker-b : 10.20.0.11
worker-c : 10.20.0.12
underlay: private VPC subnet 10.20.0.0/24
workload: API on worker-b, DB on worker-c
~~~

**Tasks:**

1. List default Docker Swarm control/data ports to evaluate (TCP 2377, TCP/UDP 7946, UDP 4789).
2. Propose an inter-node allowlist instead of Internet-wide ingress.
3. Explain on which nodes the routing mesh can open the API published port.
4. Explain the meaning and limits of `--opt encrypted`.
5. State the risks of attachable overlays and Docker daemon compromise.

**Hint:** Adjust firewalls per actual node role/topology, check custom data-path ports, and use a private underlay. Overlay encryption is platform-dependent and does not replace DB auth/mTLS. **Do not run `docker swarm init` in production** to test.

### Lab H — Docker Swarm Network Inspect (Pre-Built Lab Only)

If the instructor has provided a Swarm sandbox:

~~~bash
# Run only inside an authorized Swarm sandbox.
docker network ls
docker network inspect <swarm-overlay-network-name>
docker service ls
docker service inspect <service-name>
~~~

**Tasks:** Find the network driver, member services/containers, published ports, and ingress/host mode. If no Swarm sandbox is available, analyze simulated metadata and record `NOT_EXECUTED_NO_SWARM`.

**Expected result:** Report service port publishing and overlay membership; do not confuse service publish `mode=host` with the `--network host` network driver/container mode.

### Lab I — Writing Kubernetes Default-Deny in a Sandbox Namespace

The instructor has created namespace `demo` and verified CNI enforcement capability. Use the policy in Section 11.3.

**Tasks:**

1. Identify which Pods are selected by `podSelector: {}`.
2. Why does default-deny ingress not imply default-deny egress?
3. If Pods previously accessed DNS/DB, what might break after applying `default-deny-all`?
4. Why is testing traffic necessary instead of checking only the API object?

You can validate the manifest in the lab:

~~~bash
# File created from the reviewed template, in your sandbox namespace.
kubectl apply --dry-run=client -f ./default-deny-all.yaml
kubectl -n demo get networkpolicy
~~~

**Only users authorized to manage the sandbox should actually apply**; client dry-run checks syntax/formatting at a supported level, **not policy enforcement**. When applying in a real sandbox, record before/after allowed/denied connections along with CNI/version.

### Lab J — Allowing API→DB Under Default-Deny

Given namespace `demo` with labels:

~~~text
Pod orders-api: app=orders-api
Pod orders-db : app=orders-db
orders-db listens TCP 5432.
default-deny-all selects every Pod in demo.
~~~

**Tasks:**

1. Use the policies in Sections 11.4 and 11.5 to allow API egress to DB and DB ingress from API.
2. Explain why a single ingress policy is insufficient.
3. Add DNS egress needed for service name resolution.
4. Design a negative test from `unrelated-client` to DB.
5. Investigate if the API still times out: CNI, endpoints, database auth, DNS, Service VIP/NAT.

**Answer:** Connectivity requires bidirectional policy allowance (source egress, destination ingress) per model. Policies are additive; the DB still requires auth and TLS. Negative tests must be authorized in the sandbox—never brute-force a DB.

### Lab K — NamespaceSelector and PodSelector: AND vs. OR

Two snippets:

~~~yaml
# A: namespace AND pod label in the same network peer item.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
    podSelector:
      matchLabels:
        role: gateway
~~~

~~~yaml
# B: namespaceSelector and podSelector in two peer items => OR.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
  - podSelector:
      matchLabels:
        role: gateway
~~~

**Question:** Whom do A and B permit? In B, which namespace's Pods does a `podSelector` without a `namespaceSelector` select? What is the risk if namespace labels are used for authorization yet users can edit them freely?

**Answer:** A permits only `role=gateway` Pods in namespace `frontend`; B permits **all Pods from namespace `frontend`** OR **Pods with `role=gateway` in the current namespace** (where the NetworkPolicy lives). B can be dramatically broader. Govern labels/RBAC and review YAML indentation before applying.

### Lab L — DNS and NodeLocal DNSCache

After applying default-deny egress, a client running `nslookup orders-db.demo.svc.cluster.local` times out. The operator adds a policy allowing only `kube-system` CoreDNS Pods, yet it still times out.

**Tasks:**

1. Inspect `/etc/resolv.conf` of an authorized test Pod.
2. Determine whether the nameserver is the CoreDNS Service IP, NodeLocal DNSCache IP, or upstream DNS.
3. Check CNI enforcement before/after Service NAT.
4. Check both UDP and TCP/53 where applicable.
5. Do not open egress to the entire Internet just to get DNS working.

**Hint:** A cluster using NodeLocal DNSCache on a node-local address may not match a policy targeting CoreDNS Pods. Specific policy/plugin mechanisms and DNS flow logs are needed. When a hostname fails to resolve, first verify that the DNS failure **is not** a DB connection denial.

### Lab M — Attack Surface Assessment Without Unauthorized Network Scanning

Learners are given Docker/Pod/Kubernetes inventory logs and summaries:

~~~text
Container A: bridge, -p 127.0.0.1:18080:80, service web
Container B: bridge, -p 0.0.0.0:5432:5432, service DB
Container C: host, bind 0.0.0.0:9090, metrics endpoint
Container D: user bridge private, no host port, can access C via host route
Swarm S: API published ingress-mode port 8443, task only on worker-b
K8s P: hostNetwork=true, privileged=false, binds node port 9100
~~~

**Tasks:**

1. Prioritize exposure checks by threat model (not merely port numbers).
2. Map possible external/internal paths for B, C, S, and P.
3. Identify missing facts: host firewall, IPv6, cloud ACLs, auth, TLS, image digests, node roles.
4. Propose controls that reduce the attack surface without unplanned downtime.
5. Propose read-only evidence to verify without running `nmap` on unauthorized networks.

**Hint:** B has DB port `0.0.0.0` on host, C and P share host networking, and Swarm S has routing mesh across multiple nodes. Firewalls and applications must be checked before concluding Internet reachability; high risk lies in unnecessarily exposed sensitive services.

### Lab N — Tabletop Incident: Lateral Movement from Bridge to DB

**Simulated scenario:**

~~~text
08:00 orders-api container compromised via application vulnerability.
08:05 Attacker discovers Docker service DNS and orders-db reachable.
08:10 orders-api holds overly broad DB credentials; anomalous queries appear.
08:20 Egress to an external HTTPS endpoint spikes sharply.
08:30 SOC fires alert; runtime inventory confirms image digest A.
09:00 SRE wants to shut down every Docker bridge network on the host.
~~~

**Team tasks:**

1. Identify root causes/blast radius and unknowns.
2. Distinguish internal bridge traffic paths from host-published ports; was the DB exposed to the Internet?
3. Propose containment reducing egress/lateral movement while preserving evidence and availability per incident commander.
4. Describe how to rotate DB secrets, narrow privileges, and patch the application.
5. Define new network topology/policies, allowed/denied tests, image B, and rollout.
6. Why is "deleting all bridge networks" not the right default response?
7. Design SLIs: detection lag, exposed port count, denied-flow rate, compromised-digest workloads, egress anomalies.

**Deliverables:** Timeline, packet-path diagram, list of impacted services/credentials, owner/approval log, remediation evidence, runtime imageID verification, and postmortem. Do not disclose DB data or secrets in the report.

### Lab O — Production Architecture Decision Synthesis

Given two deployment options for `payments-api` handling sensitive data:

~~~text
Option 1: Host networking, app binds 0.0.0.0:8443, no NetworkPolicy.
Option 2: Kubernetes Pod networking, ingress gateway + default-deny policy,
          allow gateway->API, API->DB; mTLS for cross-node service traffic.
~~~

**Task:** Do not pick by slogan; compare isolation, port collisions, underlay encryption, CNI enforcement, latency, operability, credentials, observability, and rollback. If Option 1 is mandatory due to networking requirements, design host firewalls/PSS exceptions/least privilege/monitoring. If Option 2 is chosen, prove policies are enforced, DNS still works, and `hostNetwork` workloads do not break the boundary.

**Guided answer:** Option 2 generally delivers clearer segmentation for typical applications **when CNI policies enforce properly**, though it requires full operational discipline. Option 1 requires justification and strong compensating controls; never assume Host mode is "faster so better".

## 28. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Bridge containers cannot be accessed from outside the host." | Port publishing, routing, proxies, and host firewalls can allow external ingress. |
| "Creating a user-defined bridge equals zero-trust." | Containers on the same bridge usually reach each other; segmentation/app auth are still needed. |
| "Containers on the default bridge are always blocked from talking to each other." | Depending on config, they can connect by IP and move laterally. |
| "A container on a different bridge can automatically access the DB because DNS knows the name." | DNS resolution and actual routing/reachability are separate; isolation depends on daemon/network rules. |
| "`EXPOSE 5432` in Dockerfile makes the DB public." | `EXPOSE` declares metadata; it does not publish a host port by itself. |
| "Without `-p`, no container can call that service." | Peers on the same network can use IPs/container ports without host publishing. |
| "App binding `0.0.0.0` inside bridge means listening on all host interfaces." | It binds inside the **container namespace**; host exposure requires another publish/routing path. |
| "App binding `127.0.0.1` in a container definitely works via `-p`." | Docker forwards to the container IP; a listener on container loopback may not receive traffic. |
| "`-p 8080:8080` opens only to host localhost." | Omitting host IP usually binds all interfaces, per IPv4/IPv6 config. |
| "`127.0.0.1:18080` always guarantees nobody off-host can reach it." | Proxies/tunnels/firewalls and version differences can create indirect paths; verify empirically. |
| "An IPv4 cloud firewall block is enough." | IPv6 may have a separate ingress path. |
| "`docker port` lists every application listener." | It shows only published port mappings, not all sockets in the namespace. |
| "Host mode creates a separate container IP like bridge." | On Linux Docker Engine, it shares the host network namespace/IP/port space. |
| "`--network host -p 127.0.0.1:18080:80` NATs in host mode." | `-p` does not work like bridge in host mode; listeners bind directly in the host namespace. |
| "Host mode automatically grants root and `CAP_NET_ADMIN`." | Host namespace and Linux credentials/capabilities are separate; network risks remain even with dropped caps. |
| "Host mode is always better for performance." | Must be benchmarked and weighed against isolation, firewall, port collision, and portability costs. |
| "Docker Desktop host networking is identical to bare-metal Linux." | It has virtualization/feature support and version-specific limits. |
| "`--internal` is a perfect firewall blocking all host access." | Scope depends on Docker network mode/backend and host admin; test empirically. |
| "VXLAN means traffic is encrypted." | VXLAN is encapsulation, not content encryption by default. |
| "Docker Swarm mTLS control plane encrypts overlay data traffic." | Control and data planes are separate; encrypted overlay/app TLS is needed as required. |
| "An overlay network isolates every service even on the same network." | Members of the same overlay can still reach each other without additional policies. |
| "Docker Swarm overlay uses the same underlay ports as every Kubernetes CNI." | CNI modes/ports vary; do not copy Swarm ACLs onto Kubernetes. |
| "Only nodes running a task have the Swarm published port." | Routing mesh ingress publishing can accept traffic on multiple nodes. |
| "Swarm service publish `mode=host` is identical to `--network host`." | Publish mode and network driver/namespace are two different settings. |
| "Enabling encrypted overlay replaces TLS and DB authentication." | Inter-node encryption does not provide application mutual auth/authorization. |
| "A Kubernetes namespace creates a default-deny network." | Namespaces do not isolate networks automatically; CNI-enforced NetworkPolicy is needed. |
| "Creating a NetworkPolicy object guarantees traffic is blocked." | The plugin must support/enforce it; connectivity tests and flow evidence are needed. |
| "A Kubernetes ClusterIP Service allows only one app to call it." | A Service is a connectivity abstraction, not a default firewall/allowlist. |
| "An ingress allow Policy suffices if the source Pod has default-deny egress." | Both source egress and destination ingress must be permitted. |
| "Default-deny affects only apps, not DNS." | DNS egress can be blocked; NodeLocal DNS needs matching policies. |
| "NetworkPolicy has a DENY rule overriding all ALLOWs." | Standard NetworkPolicy uses additive allow rules; extended deny depends on specific CNIs. |
| "Two YAML entries `namespaceSelector` and `podSelector` are always AND." | Within the same peer item is AND; split into two items is usually OR. |
| "`hostNetwork` Pods are always isolated by the same NetworkPolicy as regular Pods." | `hostNetwork`/host endpoint enforcement depends on CNI; host policies are needed. |
| "A multi-container Pod gives each container its own IP." | Containers in the same Pod typically share a network namespace/IP/loopback/port space. |
| "`hostPort`, `NodePort`, and `containerPort` are the same thing." | These fields impact exposure differently; trace the packet path. |
| "With deny egress, a container cannot call the cloud metadata endpoint." | Verify node/cloud metadata paths and CNI semantics. |
| "A NetworkPolicy selecting a Pod ensures the app uses TLS." | NetworkPolicy mainly governs reachability, not application encryption. |
| "A non-root container cannot call host-local services in `hostNetwork`." | Non-root does not isolate the namespace; connections still depend on host listeners/policies. |
| "Debugging networking requires `--privileged`." | Many read-only tools exist; raising capabilities requires justification and approval. |
| "Docker's `DOCKER-USER` chain always exists in every firewall backend." | It is specific to the iptables backend; nftables backend differs. |
| "Opening UDP 4789 from the Internet keeps Swarm overlay stable." | Increases exposure; allow only trusted underlay node peers. |
| "Scanning a host port from the Internet is the only way to verify security." | Use authorized inventory, firewall audits, and sandbox connectivity tests; do not scan out of scope. |
| "Network segmentation replaces secrets and database privileges." | A compromised API can still abuse credentials; defense-in-depth is required. |
| "Shutting down all bridges/overlays after an incident is always safe." | Can cause outages, destroy evidence, and fail to fix root causes/compromised images. |

## 29. Network Security Implementation and Verification Checklist

### 29.1. Architecture and Network Modes

- [ ] Every service has a documented network mode; `bridge`/`host`/`overlay`/CNI is chosen based on technical requirements and risk review.
- [ ] Standard applications do not use host networking when user-defined bridges/Pod networks meet requirements.
- [ ] Host-network workloads/agents have lists of ports, capabilities, owners, change approvals, and monitoring plans.
- [ ] Docker default bridge does not hold unrelated apps/trust zones when better segmentation options exist.
- [ ] User-defined bridges separate frontend/backend; databases are not attached to unnecessary networks.
- [ ] Swarm overlay networks are divided by service trust boundaries; `attachable` is reviewed.
- [ ] Kubernetes CNI mode and dataplane (VXLAN/IPIP/Geneve/native/eBPF/cloud) are verified from the real platform, not inferred from diagrams.
- [ ] Containers within the same Pod are treated as sharing a network trust boundary.
- [ ] Docker socket/privileged network controls are never granted to unapproved workloads.

### 29.2. Ports and Ingress Paths

- [ ] Inventory all published TCP/UDP ports across Docker, Compose, Swarm, and Kubernetes.
- [ ] Inspect `docker port`, container listeners, and host `ss`; do not look solely at Dockerfile `EXPOSE`.
- [ ] Never publish database/admin/debug ports unless approved and protected.
- [ ] Host bind IPs are intentional (`127.0.0.1`/specific interface) and tested per version/platform.
- [ ] Both IPv4 and IPv6 exposure are verified.
- [ ] Proxies/load balancers/ingresses/NodePorts/hostPorts/routing meshes are mapped, not just one intended path.
- [ ] Host/cloud firewall filters align with the actual Docker firewall backend and DNAT/forward paths.
- [ ] Do not assume `-p` restricts ports when a container uses host mode.
- [ ] Swarm ingress port publishing is checked across nodes per actual mode.
- [ ] Apps/DBs still enforce TLS/auth/least privilege even when ports are not public.

### 29.3. Overlay, Underlay, and Encryption

- [ ] For Docker Swarm: TCP 2377, TCP/UDP 7946, and UDP 4789 are evaluated and restricted to trusted peers by role.
- [ ] VXLAN/data-plane or cluster management ports are never exposed to the uncontrolled Internet.
- [ ] Actual underlay ACLs/segmentation are verified in cloud/host network rules.
- [ ] Overlay data encryption is enabled **only where supported, required, and tested for compatibility/performance**.
- [ ] Encrypted overlay is not confused with application mTLS.
- [ ] Kubernetes CNI tunnel ports and encryption are assessed per actual plugin/mode, not Swarm defaults.
- [ ] A plan exists for node/daemon/Swarm manager compromise; overlay is not an absolute boundary.
- [ ] Registry/image artifacts are verified; network encryption does not replace image trust.

### 29.4. Kubernetes NetworkPolicy

- [ ] Cluster CNI supports and enforces Kubernetes NetworkPolicy or an approved policy extension.
- [ ] Namespaces/prod workloads have a controlled default-deny strategy rolled out.
- [ ] Every allow rule has an owner, source, destination, protocol, port, and business purpose.
- [ ] Ingress and egress policies are verified **at both source and destination when both are isolated**.
- [ ] DNS UDP/TCP 53, NodeLocal DNSCache, and Service NAT behaviors are verified on the actual cluster.
- [ ] Rules using `namespaceSelector`/`podSelector` are reviewed for AND/OR, indentation, and label trust.
- [ ] Rules do not accidentally open egress to the entire Internet.
- [ ] HostNetwork/hostPort/NodePort/LoadBalancer exceptions have PSS/admission/security review.
- [ ] Policies are tested with **allowed and denied connections**, not just `kubectl get`.
- [ ] Labels/RBAC used to select Pods/namespaces in security policies are protected.
- [ ] NetworkPolicy is treated as one layer; TLS/mTLS, auth, and runtime protections remain in place.

### 29.5. Least Privilege and Egress

- [ ] Container processes run non-root with minimal capabilities, never using `--privileged` to fix network errors.
- [ ] `CAP_NET_ADMIN`/`CAP_NET_RAW` are granted only with a valid use case and risk approval.
- [ ] Network management APIs, Docker daemon, CNI controllers, and host firewalls are restricted via IAM/RBAC.
- [ ] Egress destinations/ports are allowlisted; DNS/proxy controls exist where needed.
- [ ] Cloud metadata identity/endpoints are protected so apps cannot read credentials outside their role.
- [ ] Secrets are absent from images, rotated, and minimally scoped.
- [ ] Runtime flow logs/alerts exist for unusual east-west scans, egress spikes, and unexpected listener exposure.
- [ ] Packet captures/debugging are authorized with privacy/retention limits; never capture real traffic payloads for training.

### 29.6. Testing, Operations, and Incidents

- [ ] An inventory table maps service → network mode → ports → source/destination trust zones.
- [ ] Allowed/denied test plans exist for bridge/overlay/NetworkPolicy.
- [ ] Regression tests cover IPv6, DNS, host networking, published ports, and Swarm routing mesh.
- [ ] Change reviews are required when opening ports or changing CNI/host firewall backends.
- [ ] Network tests run in sandboxes/CI without scanning or modifying out-of-scope firewalls.
- [ ] Troubleshooting workflows distinguish application `401/403` from network timeouts, DNS failures, and TCP resets.
- [ ] Each incident records image digest, Pod/container ID, listener bind, network path, policy version, and evidence.
- [ ] During containment, prioritize reducing blast radius while preserving logs and availability plans.
- [ ] Remediation does not stop at policy changes: patch images/deps, rotate secrets, and verify runtime imageIDs as needed.
- [ ] Owners can prove no out-of-scope exposed ports/workloads remain or approved exceptions exist.
- [ ] Postmortems update IaC/CI gates to prevent recreating risky network configurations.

## 30. Summary

**Bridge, host, and overlay alter how packets traverse containers, hosts, and multiple nodes—thereby altering the attack surface.** Key distinctions:

1. **Bridge:** Provides a separate network namespace and local connectivity over a Linux bridge, yet host-published ports can expose services externally; containers on the same network still have east-west paths and egress depending on policy. Use user-defined bridges by trust zones, minimize publishing, and protect the daemon.
2. **Host:** Shares the host's network namespace. Appropriate for certain agents or networking use cases, yet removes an isolation layer and lets listeners claim host port space directly. Never grant `hostNetwork` and `privileged` out of habit.
3. **Overlay:** Connects multiple nodes, often using VXLAN. The overlay data plane **is not encrypted by default**, underlay ports must be protected, and overlay-wide membership does not replace microsegmentation.
4. **Kubernetes CNI:** Not identical to Docker Swarm overlay. The CNI determines the actual dataplane, and standard NetworkPolicy matters only when the plugin enforces it. Default-deny + precise allow rules + DNS/egress tests must be verified with live traffic.
5. **Defense in depth:** Network segmentation only reduces reachability; authentication, TLS/mTLS, secret management, image verification, least-privilege capabilities, and runtime monitoring remain mandatory.
6. **Verification:** Reading config is not enough. Inspect network namespaces, published ports, IPv4/IPv6, CNI policy enforcement, allowed and denied paths, image/runtime identity, audit logs, and egress behavior.

In **DEVSECOPS_CONTAINER_SECURITY**, the question to answer is not merely *"Is the container on bridge, host, or overlay?"* but rather: **"From which source can packets reach which process, across which host/namespace/encapsulation/firewall, under whose privileges, is it encrypted/authenticated, and have we proven unauthorized paths are actually blocked?"**

## Official References

1. [Docker Engine — Networking overview](https://docs.docker.com/engine/network/): network drivers, isolation, published ports, and container network configuration.
2. [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): default/user-defined bridges, DNS, and network options.
3. [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/): Linux host networking and `--publish` behavior.
4. [Docker — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): Swarm overlay, inter-node ports, encrypted/attachable options.
5. [Docker — Publishing and exposing ports](https://docs.docker.com/engine/network/port-publishing/): host bind addresses, NAT, and IPv4/IPv6 considerations.
6. [Docker — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker firewall/NAT interaction.
7. [Docker — Docker with iptables](https://docs.docker.com/engine/network/firewall-iptables/): `DOCKER-USER` and iptables backend.
8. [Docker — Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/): differences in nftables firewall backend and chain handling.
9. [Docker — Swarm networking](https://docs.docker.com/engine/swarm/networking/): routing mesh, publish modes, control/data planes.
10. [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): Compose networks, service discovery, and publishing ports.
11. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): constraints/privileges when running rootless daemon.
12. [Linux — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): network namespaces and kernel network resource isolation.
13. [Linux — veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): virtual Ethernet pair semantics.
14. [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/): Pod/network model, networking components.
15. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): policy selectors, ingress/egress isolation, and CNI enforcement.
16. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP/NodePort/LoadBalancer and exposure.
17. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS/service discovery and Pod resolv.conf.
18. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): host namespace, host port, and workload privilege constraints.
19. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): admission enforcement and namespace policies.
20. [Kubernetes — NetworkPolicy API](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/): API fields to verify against the running Kubernetes version.
21. [CNI — Container Network Interface Specification](https://github.com/containernetworking/cni): Pod network interfaces, plugins, and lifecycle.
22. [Calico — Networking](https://docs.tigera.io/calico/latest/networking/): routing/encapsulation and mode-specific policies.
23. [Cilium — Network Policy](https://docs.cilium.io/en/stable/security/policy/): eBPF/Cilium policy, host/network identity, and version-specific observability.
24. [Flannel](https://github.com/flannel-io/flannel): Kubernetes pod networking and backend modes.
25. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container host/network/registry runtime risk controls.

> **Limitations and applicability:** Docker Engine/Swarm, Docker Desktop, rootless container runtimes, Kubernetes versions, CNI vendors, firewall backends, and cloud underlays have many differences. The example hostnames/image digests/CIDRs, ports, lab network names, and YAML policies in this lesson are educational data, not the learner's live operating topology. Before deploying, verify documentation for your actual versions, TLS/IPv6 configs, network namespaces, publish paths, CNI NetworkPolicy enforcement, and administrative permissions. **Do not expose host/overlay ports publicly, enable privileged containers, or modify production networks/firewalls solely to test lab exercises.**
