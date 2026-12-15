# Container network: attack surface of container and Kubernetes networking

**Container network** is the set of mechanisms for connectivity, name resolution, routing, and traffic control across containers, pods, nodes, services, workloads, and external systems. Container networking enables components to exchange data without tightly binding each application to a fixed IP address. In Kubernetes environments, pod networking, CNI, Services, Ingress/Gateway, DNS, and NetworkPolicy work together to route requests to the right workloads.

Container networking simultaneously introduces multiple access paths that can be abused. A compromised pod can probe internal services, call administrative APIs, access databases, or connect out to the Internet if egress is overly permissive. A container port can accidentally be published on every node interface; a Service or Ingress can expose an endpoint wider than intended; internal DNS can disclose topology; and a workload with `hostNetwork` or `hostPort` privileges can weaken the boundary between pod and node.

In attack surface management, it is necessary to inventory **ingress**, **egress**, and **east-west** traffic. Determine who can connect to a workload, which destinations the workload can call, where network policies are enforced, how peer identities are verified, and which paths can bypass gateways or segmentation layers. A private network or separate namespace does not automatically create a trust boundary; network controls, workload identity, authorization, encryption, and least privilege must be combined.

## How does container networking work?

Containers typically use a network namespace to get isolated network interfaces, IP addresses, routing tables, and ports. The runtime or container platform connects that namespace to the host network or a virtual network via veth pairs, bridges, overlays, routing, or cloud-provided mechanisms.

In Kubernetes, each pod has a network namespace shared by the containers inside the pod. Containers in the same pod can generally communicate over `localhost` and share the pod IP address. The CNI plugin establishes pod network connectivity and may provide routing, overlay, IPAM, `NetworkPolicy`, or extended capabilities. A Kubernetes Service provides a stable address/identifier to reach a group of backend pods; the cluster dataplane forwards traffic to eligible endpoints.

~~~mermaid
flowchart TB
    EXT[Client / Internet / partner] --> EDGE[Cloud LB / Ingress / Gateway]
    EDGE --> SVC[Kubernetes Service]
    SVC --> POD[Pod network namespace]
    POD --> APP[Application container]
    POD --> SIDE[Sidecar / proxy]
    APP --> DB[Database Service]
    APP --> API[Internal API]
    POD --> DNS[Cluster DNS]
    POD --> EGRESS[Egress gateway / NAT / firewall]
    EGRESS --> OUT[External service]
    CNI[CNI dataplane] -. connect and enforce .-> POD
    NP[NetworkPolicy] -. restrict traffic .-> CNI
    ID[Workload identity / mTLS] -. authenticate peer .-> SIDE
    OBS[Flow logs / network telemetry] -. observe .-> CNI
~~~

This diagram is a generalized model. Specific platforms may use bridges, native routing, VXLAN/Geneve overlays, cloud VPC-native networking, an eBPF dataplane, kube-proxy, or a service mesh. When assessing, verify the actual configuration and where policies are enforced rather than inferring solely from logical architecture.

## Network layers to inventory

| Layer | Function | Security questions |
|---|---|---|
| Container network namespace | Isolates container interfaces, routes, and ports | Does the container share a network namespace with the host or another container? |
| Pod network | Provides IPs and connectivity for containers in a pod | Which pods can call which pods? Are `hostNetwork` or `hostPort` used? |
| CNI plugin | Connects pods to the cluster network and can enforce policy | Which CNI is used, at what version, and does it support `NetworkPolicy`? |
| Node network | Connects workloads to node interfaces, routes, and firewalls | Can a pod reach host services or other nodes? |
| Kubernetes Service | Stable address and routing to backends | Are Service type, selector, and `EndpointSlice` accurate? |
| Ingress / Gateway | Receives traffic into the cluster and routes HTTP/TCP | Are host, path, TLS, authentication, and upstream overly broad? |
| Cluster DNS | Resolves Service names and endpoints | Who can query, alter records, or abuse DNS to map topology? |
| NetworkPolicy / firewall | Restricts ingress and egress | Is the policy enforced by CNI and can it be bypassed? |
| Service mesh | Proxy, mTLS, routing, and L7 authorization | Are there direct paths bypassing the sidecar or mesh gateway? |
| Cloud network | VPC/VNet, subnets, routes, security groups, and private endpoints | Does the cluster have paths to metadata, control plane, or other networks? |

An inventory that lists only Services and Ingresses is incomplete. It must also capture node addresses, pod CIDRs, service CIDRs, routes, NAT, private endpoints, additional network attachments, host networking, and components capable of creating direct connections.

## Ingress, egress, and east-west model

Three traffic directions help categorize attack paths:

- **North-south ingress:** requests traveling from the Internet, partner networks, or internal users into the cluster/workload.
- **North-south egress:** requests leaving the workload toward the Internet, SaaS, partner APIs, or on-premises networks.
- **East-west:** requests between pods, services, namespaces, nodes, or clusters.

~~~mermaid
flowchart LR
    INTERNET[Internet / partner] -->|Ingress| EDGE[Load balancer / Gateway]
    EDGE --> FRONT[Frontend pods]
    FRONT -->|East-west| BACK[Backend pods]
    BACK -->|East-west| DATA[Database / cache]
    BACK -->|Egress| NAT[NAT / egress gateway]
    NAT --> SAAS[External SaaS / API]
    ADMIN[Admin network] -->|Restricted ingress| CONTROL[Management endpoints]
~~~

Each direction requires its own policy. Ingress policy defines who may send requests into a workload; egress policy defines which destinations a workload may call; east-west policy restricts service dependencies. Protecting only ingress does not prevent a compromised pod from calling sensitive internal data or services inside the cluster.

## Docker and container runtime networking

Container runtimes typically offer multiple network modes:

| Network type | Characteristics | Risks to consider |
|---|---|---|
| Bridge | Containers connect through a virtual bridge on the host | Containers on the same network can communicate; published ports can open on host interfaces |
| User-defined bridge | Dedicated bridge created by operators with runtime internal DNS | Network members can access each other; separate application groups |
| Host network | Container uses the host's network namespace | Network isolation weakens; host ports and interfaces can be affected |
| Overlay | Connects containers across multiple hosts | Must protect control plane, encryption, and inter-node policy |
| Macvlan / ipvlan | Containers have connectivity resembling physical network devices | Increases reachability to physical network/VLAN; control switch, IPAM, and ACLs |
| None | No standard network connectivity configured | Still check sockets, volumes, or other IPC channels |

### Port publishing and host exposure

In Docker, the `EXPOSE` instruction in an image is mainly metadata describing application ports; it does not create firewall rules or publish ports externally. Publishing ports with `-p` or equivalent configuration maps from the host to the container. If no bind address is specified, runtimes often publish on host interfaces by default. When access is needed only from the host machine, bind to loopback, for example:

~~~bash
docker run -p 127.0.0.1:8080:80 example/web
~~~

This is only a configuration example; verify behavior on the actual runtime version, firewall, IPv4/IPv6 stack, and deployment platform. Do not treat the absence of a public container IP as proof a port is unreachable: host ports, reverse proxies, port forwarding, or internal routes can still create an entry path.

### Host networking and host privileges

Containers using host networking can bypass several network namespace boundaries. Combined with privileged mode, `hostPath` mounts, or broad Linux capabilities, a workload can reach host resources to a far greater extent than standard designs. Restrict host networking/`hostPort` to explicit needs, isolate privileged workloads, and record exceptions in inventory.

## Kubernetes pod networking and CNI

Kubernetes requires pods to be able to communicate under the cluster networking model; implementation details are determined by the CNI plugin and cluster configuration. CNI is typically responsible for IP allocation, pod connectivity, routing, and potentially policy enforcement.

Questions to verify:

- Which CNI plugin and version are running?
- Are pod IPs allocated from a pod CIDR or directly integrated with VPC/VNet?
- Does pod-to-pod traffic traverse an overlay or native routing?
- How are node-to-pod and pod-to-node flows controlled?
- To what extent is `NetworkPolicy` supported and is it actually enforced?
- Are multiple network attachments, Multus, or secondary interfaces present?
- Are IPv4, IPv6, or dual-stack enabled?
- Can MTU, fragmentation, and routing affect TLS or tunnels?
- Does any traffic flow over host networks or interfaces outside normal policies?

Not all CNIs implement all features identically. The Kubernetes `NetworkPolicy` API defines a standard set of behaviors, but enforcement depends on the plugin. Some CNIs add policies for FQDNs, nodes, host endpoints, or L7; those are implementation-specific capabilities and should be explicitly documented.

## Kubernetes Services and publication types

A Service provides a stable access point to a group of pods. Inventory Service types, selectors, ports, `targetPort`, endpoints, and reachable sources.

| Service type / mechanism | Purpose | Risks to control |
|---|---|---|
| ClusterIP | Internal cluster access via virtual IP/DNS | Many pods in the cluster can access if no policy exists |
| NodePort | Opens a port on nodes to forward traffic to the Service | Reachable from the node network or externally if permitted by firewall |
| LoadBalancer | Provisions an external or internal cloud load balancer | Can create unintended public exposure |
| ExternalName | Maps Service name to an external DNS hostname | Can create paths to external targets or cause trust boundary confusion |
| Headless Service | Returns DNS records for endpoints instead of a virtual IP | Exposes pod endpoints and alters topology as pods scale |
| Ingress / Gateway | Routes HTTP(S) or supported protocols to services | Host/path rules, TLS, auth, default backend, and controller exposure |

`ClusterIP` does not mean only authorized workloads can connect; by default, pod networking can be quite open without policy. `NodePort` or `LoadBalancer` is not necessarily public in every configuration, so verify actual bind addresses, firewalls, subnets, and load balancer schemes.

### Selectors and EndpointSlices

Service selectors determine backend pods; `EndpointSlice` reflects routed endpoints. Overly broad selectors can pull unrelated pods into the pool; misconfigured selectors or modified labels can redirect traffic to another workload. Control permissions to modify labels, Services, `EndpointSlice`, and admission policies; monitor for anomalous endpoints or ownerless endpoints.

## Ingress, Gateway, and TLS termination

An Ingress controller or Gateway API is typically the HTTP(S) front door of a cluster. It can perform TLS termination, host/path routing, authentication integration, rate limiting, and forwarding to Services. Inventory:

- Front-end load balancers and public/internal scheme.
- `IngressClass`/`GatewayClass`, controllers, and managing namespaces.
- Hostnames, wildcard hosts, path rules, listeners, and backend services.
- TLS certificates, secret references, SNI, and rotation procedures.
- Authentication, authorization, rate limits, and request size limits.
- Redirects, rewrites, forwarded headers, and trusted proxy configurations.
- Default backends, status endpoints, admin ports, and metrics endpoints.
- Direct connection paths to Services or pods bypassing ingress.

Do not trust headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, or identity headers from arbitrary clients. Accept headers only as reset by trusted proxies, and ensure backends cannot be called directly to spoof headers. TLS termination at the load balancer does not automatically protect the leg from load balancer to ingress or backend; evaluate encryption at every hop.

## Kubernetes NetworkPolicy

`NetworkPolicy` restricts traffic to and from pods based on selectors, namespaces, IP blocks, and ports/protocols. Policies are declared through the Kubernetes API, but take effect only if the CNI supports and enforces them.

### Default deny

A policy selecting all pods in a namespace and allowing no ingress/egress rules isolates both directions:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Applying default deny can disrupt DNS, metrics, service discovery, or business connections if corresponding allow rules are not yet in place. Roll out per namespace/workload, observe traffic, and add needed flows before expanding in production.

### Allowing ingress only from gateway

The following example allows pods labeled `app: orders` to receive TCP port 8080 from gateway pods in namespace `edge`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-edge-only
  namespace: business
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Within a single peer entry, `namespaceSelector` and `podSelector` combine with an AND condition: the pod must belong to the selected namespace and have the selected label. Placing them as two separate peer entries in the list creates OR options. Namespace labels and pod labels must be governed so callers cannot self-assign labels to bypass policy.

### Allowing egress only to DNS and database

Illustrative policy for the orders workload allowing only DNS in namespace `kube-system` and TCP port 5432 to database pods in namespace `data`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-limited
  namespace: business
spec:
  podSelector:
    matchLabels:
      app: orders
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
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

Adjust this example to match actual cluster DNS/CNI labels and architecture. CoreDNS may use different labels, run multiple replicas, or have different access paths. Standard `NetworkPolicy` does not provide a portable FQDN allowlist; IP-based rules can be hard to maintain when destination addresses change. If domain-based egress control is needed, use an egress proxy/gateway or a verified CNI-specific feature.

### How NetworkPolicies combine

For a pod isolated in a given direction, allowed traffic is the union of allow rules from all policies selecting that pod in that direction. An additional policy can open more traffic; it does not necessarily override a previous policy. Ingress and egress are evaluated independently. Review all policies applying to a pod, namespace labels, pod labels, and IP block rules.

Standard `NetworkPolicy` primarily controls L3/L4. It does not replace authentication, TLS, application-layer authorization, or L7 policies. Behavior with `hostNetwork`, node traffic, service NAT, external IPs, and proxied traffic depends on implementation; test with the actual CNI.

## DNS and service discovery

Cluster DNS lets workloads locate Services by name. It can also disclose namespace names, services, endpoints, or environment structure to workloads permitted to query it. DNS is part of the network surface and must be managed as an infrastructure service.

Points to consider:

- Who can query cluster DNS and internal zones?
- From which Services, `EndpointSlice`s, or external integrations are DNS records generated?
- Who has permission to create `Service`/`ExternalName` or modify endpoints?
- Can workloads send DNS queries to external resolvers?
- Is DNS egress restricted and monitored?
- Could DNS tunneling or anomalous queries be used to exfiltrate data?
- Are split-horizon DNS and private zones separated by environment?
- Are DNS responses adequately protected on sensitive connection paths?

Not every internal DNS query should be treated as suspicious. Establish per-workload baselines and detect anomalous volume, domains, entropy, or patterns. Avoid logging full queries containing personal data or tokens; apply retention and access control to DNS telemetry.

## Egress control and protecting cloud metadata

Workloads often need to call external APIs, but wide-open egress can allow malware to fetch payloads, exfiltrate data, or reach sensitive endpoints. Egress policies should reflect actual dependencies:

- Allow only functionally required domains/IPs/services.
- Use an egress gateway or proxy to control and log destinations.
- Restrict protocols and ports; avoid allowing arbitrary outbound connections for unneeded workloads.
- Block loopback, link-local, private networks, or metadata endpoints when unneeded.
- Validate redirects and DNS resolution in URL-fetching applications to mitigate SSRF.
- Separate workloads requiring Internet access from workloads processing sensitive data.
- Monitor DNS, flow logs, proxy logs, and anomalous connections.

Cloud metadata services can provide credentials or configuration information to VMs/nodes. If a pod suffers SSRF or has a network path to the node's metadata endpoint, an attacker may attempt to retrieve sensitive data depending on platform and configuration. Use workload identity instead of shared node credentials where supported; restrict node role privileges; configure metadata protection per provider guidance; and block unneeded pods from accessing metadata addresses via CNI, host firewall, or egress proxy. Verify actual interactions among pod networks, host networks, and metadata endpoints rather than assuming standard `NetworkPolicy` always blocks node/host traffic.

## Service mesh and mTLS

A service mesh can provide sidecar proxies or an ambient dataplane to manage mTLS, identity, routing, retries, telemetry, and authorization between services. A mesh helps apply east-west policy consistently, but does not automatically eliminate all network paths.

Inventory:

- Mesh control plane, data plane, gateways, and trust domains.
- How workloads obtain identities and certificates.
- Peer authentication and authorization policies.
- TLS modes across sidecars, gateways, and backends.
- Are there un-injected workloads or proxy bypasses?
- Are proxy admin/metrics/debug ports exposed?
- Do policies apply to traffic from `hostNetwork`, nodes, or outside the mesh?
- How are certificate rotation, CA trust, and identity revocation operated?

mTLS authenticates peers and encrypts the channel; authorization policies decide which operations a peer may invoke. If backends can be reached directly bypassing the proxy, backend or network controls are needed so mesh policies are not undermined.

## Host, node, and pod isolation

Boundaries between containers and nodes must be evaluated alongside network configuration:

- `hostNetwork: true` puts the pod in the node's network namespace.
- `hostPort` opens ports on the node forwarding traffic to the pod.
- `hostPath` can grant containers access to config files or sockets on the host.
- Privileged containers and broad Linux capabilities can weaken isolation.
- DaemonSets running on many nodes can open network listeners or broad access.
- Node-local agents, CNI agents, and kubelet expose management endpoints needing dedicated protection.

Reduce risk by avoiding `hostNetwork`/`hostPort` when unnecessary, avoiding arbitrary privileged containers, restricting capabilities, not mounting sensitive host sockets or `hostPath`, using Pod Security Standards/admission control, and separating system workloads from application workloads. Network policies do not replace runtime controls and node permissions.

## Cloud network integration

Container networks typically connect to cloud networks via VPC/VNet, subnets, route tables, security groups, firewalls, NAT, private endpoints, and load balancers. These layers can complement or introduce bypasses to in-cluster policies.

Inventory questions:

- Are pod IPs mapped directly into the VPC/VNet or routed over an overlay?
- To which databases, management planes, or on-premises networks do node subnets have routes?
- Which security groups apply to nodes, pods, or network interfaces?
- Are load balancers public or internal, and do unnecessary listeners exist?
- Does the NAT gateway allow unrestricted egress?
- Which private endpoints are accessible to workloads?
- Do peering, transit gateways, or VPNs connect to other accounts/networks?
- Do firewalls and cloud flow logs cover relevant traffic?
- Does IPv6 have different public or egress paths than IPv4?

Do not rely solely on Kubernetes YAML. Reconcile IaC against live cloud state, because security groups, routes, load balancers, or endpoints may have been created outside the declarative workflow.

## Common attack paths via container networking

| Attack path | Risk-increasing conditions | Controls |
|---|---|---|
| Exposed container port | Publishing ports on all interfaces or unintended public LB | Inventory ports/listeners, bindings, and firewalls |
| East-west lateral movement | Pod-to-pod open by default, no segmentation | `NetworkPolicy`/CNI policy and workload authorization |
| SSRF to internal service | URL-fetching workload has broad egress; internal API trusts network | URL allowlists, egress control, and internal authentication |
| Metadata access | Pod can reach metadata endpoint or use node credentials | Workload identity, metadata protection, and node role limits |
| DNS discovery / tunneling | DNS unrestricted or unmonitored | DNS egress policy, controlled resolvers, and anomaly detection |
| Host network exposure | Pod uses `hostNetwork`/`hostPort` or broad host privileges | Admission control, least privilege, and host firewall |
| Ingress bypass | Direct paths to backend Service/NodePort/`hostPort` | Restrict listeners and enforce auth at backend |
| Mesh bypass | Backend reachable outside sidecar/proxy | Network restrictions and application-layer authentication |
| Namespace trust confusion | Relying on namespace labels or names without governing edit rights | RBAC/admission policy and dedicated identities |
| Service selector manipulation | Users able to edit labels/Services redirect traffic to other pods | RBAC, admission policy, and endpoint auditing |
| Public LoadBalancer | Service type or annotation creates a public LB | Exposure control policies, reviews, and cloud inventory |
| Egress data exfiltration | Pods can connect arbitrarily to the Internet | Egress allowlists, proxies, flow logs, and data controls |

## Designing a Container network inventory

Every critical workload or connection flow should be recorded in an inventory identifying source, destination, policy, and owner.

| Field | Details to record |
|---|---|
| Network flow ID | Flow or publication point identifier |
| Cluster / environment | Cluster, account/project, region, and environment |
| Namespace / workload | Namespace, deployment, pod selector, and owner |
| Source | Client, pod, namespace, node, partner, or external range |
| Destination | Service, pod, node, endpoint, hostname, port, and protocol |
| Direction | Ingress, egress, or east-west |
| Exposure | Cluster-only, private, VPN/peering, or public |
| Network layer | CNI, bridge/overlay, Service, Ingress/Gateway, mesh, or cloud |
| Policy | `NetworkPolicy`, CNI policy, firewall, security group, and routes |
| Identity | Workload identity, mTLS peer, token audience, and caller |
| Authorization | API/operation/object/tenant permissions |
| TLS / certificate | TLS hops, termination point, CA, and rotation |
| DNS / discovery | Resolver, service name, record owner, and external mapping |
| Host privileges | `hostNetwork`, `hostPort`, capabilities, `hostPath`, and `privileged` flag |
| Egress destinations | Domains, IP ranges, private endpoints, and justification |
| Data classification | Types of data crossing the flow and sensitivity level |
| Owner / evidence | Responsible team, IaC, flow logs, tests, and verification date |

Do not record tokens, private keys, secrets, or sensitive payloads in the inventory. For broad rules, document business justification, owner, and review date rather than only policy names.

## Container network discovery and assessment process

### 1. Define scope

List cloud accounts/projects, clusters, node pools, namespaces, VPCs/VNets, subnets, environments, and owners. Identify in-scope workloads, services, ingresses, egress gateways, brokers, databases, and partner endpoints. Separate production from test environments.

### 2. Collect network configuration

Reconcile CNI, pod/service CIDRs, Services, `EndpointSlice`s, Ingress/Gateway, `NetworkPolicy`, service mesh, DNS, security groups, routes, firewalls, NAT, and load balancers. Use IaC and API inventories under granted permissions; record source and timestamp.

### 3. Observe actual traffic

Combine cloud flow logs, CNI/mesh telemetry, DNS logs, gateway access logs, and application traces to determine source, destination, port, protocol, volume, and timing. Compare with declared dependencies to uncover undocumented connections.

### 4. Map ingress

For each workload, identify public/private listeners, Service types, Ingress/Gateway routes, `hostPort`, `nodePort`, published ports, and direct access paths. Check TLS, authentication, rate limits, and header trust. Verify no backend paths bypass the gateway.

### 5. Map east-west and egress

Document dependencies among pods/services/namespaces, databases, DNS, metadata, cloud endpoints, and external APIs. Determine which flows are necessary, which are overly broad, and which workloads can reach the Internet or management networks. Verify actual enforcement at CNI, host, and cloud layers.

### 6. Assess identity and policy

Verify workload identities, mTLS, token audiences, application authorization, `NetworkPolicy`, and firewalls. Check namespace/pod selectors, label-editing permissions, `hostNetwork`/`hostPort`, and potential bypasses. Distinguish network reachability from permission to call operations.

### 7. Scoped testing

Use test namespaces, workloads, and endpoints. Verify allowed/blocked connections, DNS, ingress, egress, cross-namespace flows, TLS, service mesh, and direct paths. Do not scan entire networks or probe resources outside the approved list.

### 8. Document, prioritize, and update inventory

Record flows, sources/destinations, exposure, policies, identities, owners, evidence, and priorities. Track remediation, verify live cloud/cluster state, and update whenever workloads, services, routes, network attachments, or CIDRs change.

## Example: segmenting frontend, orders, and database

An application running in Kubernetes has three workload groups:

- Gateway in namespace `edge` receiving HTTPS from a load balancer.
- Orders API in namespace `business` handling business logic.
- PostgreSQL in namespace `data` storing orders.

The intended design allows only gateway to call orders on TCP 8080 and orders to call PostgreSQL on TCP 5432. The database accepts no connections from the gateway or other workloads. Orders may query DNS only and has no arbitrary Internet egress.

| Flow | Decision |
|---|---|
| Load balancer → Gateway | Allow HTTPS; TLS and auth policies at edge |
| Gateway → Orders | Allow from verified gateway identity/selector to port 8080 |
| Orders → PostgreSQL | Allow TCP 5432 from orders workload |
| Gateway → PostgreSQL | Deny |
| Unrelated pod → Orders | Deny |
| Orders → Arbitrary Internet | Deny; open only via egress gateway if a dependency exists |
| Orders → Cluster DNS | Allow DNS to managed resolvers |

`NetworkPolicy` can express part of this segmentation. Complement it with TLS/mTLS and authorization in the Orders API, database authentication, cloud firewalls, and CNI-supported egress policies. If a pod uses `hostNetwork` or traffic crosses host endpoints, verify whether policies cover that path.

### Scenarios to verify

| Scenario | Expected result |
|---|---|
| Valid Gateway calls Orders | Connection permitted and request authenticated |
| Non-gateway pod calls Orders | Network policy blocks or application identity rejects |
| Orders calls PostgreSQL | Connects only on proper port and database identity |
| Gateway calls PostgreSQL directly | Blocked |
| Orders calls an unrelated pod | Blocked unless a dependency exists |
| Orders resolves a valid service name | DNS works through authorized resolvers |
| Orders connects to an unlisted Internet target | Blocked or routed via egress gateway per design |
| Service created as public LoadBalancer without approval | Admission/policy detects and prevents or alerts |

## Container network risk prioritization

Factors to use when ranking risks:

- Workloads with public listeners or direct paths bypassing gateways.
- Broad east-west traffic across multiple namespaces or the entire cluster.
- Pods processing sensitive data with broad Internet egress.
- Workloads able to reach metadata endpoints, node APIs, or management networks.
- `NetworkPolicy` declared but not enforced by CNI or unverified.
- Widespread use of `hostNetwork`, `hostPort`, `privileged`, or `hostPath`.
- Bypassable service mesh or shared certificates/identities.
- `LoadBalancer`, `NodePort`, or ingress routes without owners.
- Insufficient DNS, flow logs, or telemetry for investigation.
- Cloud routes, peering, or IPv6 creating unintended connectivity paths.

| Priority | Indicative signals | Action |
|---|---|---|
| Critical | Untrusted workload can reach metadata, management APIs, or sensitive data; unintended public exposure | Restrict access path per incident procedure, verify identity and impact scope |
| High | Overly broad east-west or egress traffic, backend gateway bypass, or unenforced policies | Enforce segmentation, workload identity, and egress controls |
| Medium | Incomplete inventory, DNS telemetry, TLS, or policy reviews | Add controls and verify within deadline |
| Low | Flows have owners, clear exposure, minimal policies, and sufficient monitoring | Maintain periodic reviews |

This is a reference framework; actual priority depends on data sensitivity, reachability, workload privileges, network architecture, and evidence.

## Testing container networking within approved scope

Testing must define allowed clusters, namespaces, workloads, services, node ranges, endpoints, ports/protocols, and time windows. Use test workloads and synthetic data. Do not scan out-of-scope production networks or attempt to reach another system's nodes/metadata.

Test cases:

- Only approved listeners are reachable from corresponding network zones.
- `ClusterIP` Services cannot be reached by unauthorized workloads under policy.
- `NodePort`, `LoadBalancer`, and `hostPort` do not create unintended public exposure.
- Ingress/Gateway routes, TLS, and default backends behave correctly.
- Backends cannot be called directly to bypass gateway authentication/authorization.
- `NetworkPolicy` is enforced by CNI for both ingress and egress.
- Default-deny rules are not inadvertently widened by other policies.
- DNS works only via approved resolvers with appropriate observability.
- Egress to the Internet, metadata, and private networks is restricted per requirements.
- mTLS verifies workload peers; backends reject connections lacking required identities.
- Pods cannot use `hostNetwork`/`hostPort` outside approved exceptions.
- IPv4/IPv6, dual-stack, and cloud routes share the expected protection level.
- Flow logs, DNS logs, and mesh telemetry record critical connections without exposing secrets.
- CNI, ingress controllers, and service meshes do not have unintended public management ports.

Record expected result, actual result, source workload, destination, port, policy, request ID, minimal evidence, and limitations. If a disallowed flow still connects successfully, halt further testing against that target and report per organizational procedure.

## Maintaining inventory over the lifecycle

Container networks change frequently as workloads scale, services are split, new namespaces are created, CNI is upgraded, or cloud networks are modified. Update inventory when:

- Namespaces, deployments, pod labels, or network attachments are added or removed.
- CNI, pod CIDR, service CIDR, MTU, overlay, or routing changes.
- Services, `NodePort`, `LoadBalancer`, Ingress, Gateway, or `hostPort` are added.
- DNS, service discovery, egress gateways, NAT, or external dependencies change.
- `NetworkPolicy`, CNI policies, firewalls, or security groups are added or modified.
- Service mesh, mTLS, trust domains, or certificate authorities change.
- Cloud routes, peering, private endpoints, or IPv6 change.
- Workload privileges, `hostNetwork`, privileged mode, or node pools change.
- Anomalous traffic, policy bypasses, or unintended exposures are discovered.

Incorporate network exposure checks into code reviews, admission control, IaC reviews, and release pipelines. Rules can detect `LoadBalancer` Services, `hostNetwork`, `hostPort`, privileged pods, or missing `NetworkPolicy`, but should be evaluated against context and approved exceptions. When retiring workloads, delete old listeners, routes, DNS records, security group rules, and policies; verify no valid traffic remains before revoking.

Useful metrics include percentage of namespaces with appropriate default-deny, percentage of workloads with egress policies, count of ownerless public listeners, count of `hostNetwork`/`hostPort` workloads, count of policies unverified at the CNI, count of backend paths bypassing gateways, count of workloads able to reach metadata, and time to resolve ownerless flows.

## Common misconceptions

- **Pods have private IPs so they are isolated.** Private IPs are only addressing; pods can still connect to many workloads without policies.
- **ClusterIP is private so authorization is unnecessary.** `ClusterIP` restricts publication, not which workloads may call the Service.
- **EXPOSE opens a firewall for the container.** `EXPOSE` is primarily metadata; port publishing and firewalls are separate configurations.
- **Declaring a NetworkPolicy guarantees it is active.** The CNI must support and enforce it; test the actual dataplane.
- **Default-deny ingress also blocks egress.** Both directions are isolated independently; declare policies for both when the goal is to block both.
- **One allow policy overrides all deny policies.** Standard `NetworkPolicy` uses an additive union model for allow rules on pods isolated in that direction; review all applicable policies.
- **Namespaces are absolute security boundaries.** Namespaces aid organization and selectors; RBAC, admission, network policies, and workload identities provide the actual controls.
- **Service meshes replace NetworkPolicy.** A mesh protects identity/L7 on mesh-managed paths; network segmentation remains necessary and bypasses may exist.
- **Private subnets do not need egress controls.** NAT, peering, and routes can allow workloads to reach many destinations.
- **TLS termination at ingress is enough.** The ingress-to-service or service-to-service legs still require evaluation based on data and threat model.
- **DNS is only for locating services.** DNS can also disclose topology, create egress paths, and carry exfiltration signals.
- **HostNetwork is merely a performance optimization.** It alters the network namespace boundary and can broaden host access capabilities.

## Self-check

1. Distinguish ingress, egress, and east-west traffic inside a cluster.
2. How do network namespaces, pod networking, and CNI work together?
3. Why does `ClusterIP` not equate to authorization?
4. Distinguish `ClusterIP`, `NodePort`, `LoadBalancer`, Ingress/Gateway, and `ExternalName`.
5. What conditions are required for `NetworkPolicy` to actually be enforced?
6. How are default-deny ingress and egress applied independently?
7. Why must `hostNetwork`, `hostPort`, and metadata endpoints be checked?
8. What do a service mesh and mTLS protect, and which paths can bypass them?
9. Which fields should be recorded in a Container network inventory?
10. Which changes should trigger a re-review of container networking?

## Conclusion

Container networking is the connectivity surface linking containers, pods, nodes, services, clusters, and cloud networks. Secure management requires mapping ingress, egress, and east-west traffic; understanding CNI, Services, Ingress/Gateway, DNS, `NetworkPolicy`, service meshes, and cloud routing; and verifying identity and permissions at every hop. Network segmentation, egress controls, TLS/mTLS, workload identity, limiting host networking, and telemetry shrink access paths and reduce lateral movement. When the network inventory is reconciled against cluster configuration, cloud state, and live traffic, organizations can spot unintended listeners, policy bypasses, and obsolete dependencies before they become attack paths.
