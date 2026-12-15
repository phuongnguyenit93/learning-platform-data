# Ingress, egress, and east-west traffic

In a system with multiple network zones, **inbound flows**, **outbound flows**, and **flows exchanged between internal components** have different security characteristics. The three concepts *ingress*, *egress*, and *east-west traffic* help describe those flows, select control points, and detect anomalous behavior. They form the foundation for designing network segmentation, firewalls, VPNs, IDS/IPS, connection controls, and secure network architectures across enterprise infrastructure, data centers, Kubernetes, and the cloud.

After this lesson, you will be able to:

- Classify traffic based on the **boundary under consideration** and connection initiation direction.
- Identify policy enforcement points for ingress, egress, and east-west traffic.
- Read service communication diagrams, propose allow/deny rules, and understand the limits of each control layer.
- Use flow data, logs, and connection indicators to analyze threats such as intrusion, lateral movement, and data exfiltration.

## 1. Three concepts and one core principle

**Ingress traffic** is traffic **entering** an object or network zone under consideration, such as from the Internet to a public application or from another subnet to a server. At the Internet perimeter, ingress typically falls under *north-south* traffic.

**Egress traffic** is traffic **leaving** the object or network zone under consideration, such as an application calling a partner API, a server downloading patches, or a workload querying a DNS resolver outside that network zone. At the Internet perimeter, egress also typically falls under *north-south* traffic.

**East-west traffic** is traffic **between internal servers, services, or zones** within the same operating environment: frontend calling backend, backend querying database, service calling service, or systems communicating over private networks between clusters/infrastructures. These flows can cross multiple subnets, VLANs, VPCs, or clusters; "internal" does not mean safe by default.

> **Principle:** ingress and egress are always defined **relative to a boundary** (pod, server, subnet, VPC, corporate network, trust zone, etc.). A single packet can be egress relative to the source workload and ingress relative to the destination workload, while being considered east-west from the perspective of the overall architecture.

For example, service A in the application subnet connects to database B in the data subnet: this is **egress from A**, **ingress to B**, and **east-west between two internal subnets**. Avoid attaching a single label to the entire journey while ignoring the boundary where policy is enforced.

### Quick-identification table

| Communication flow | Relative to which boundary? | Appropriate label | What needs protection |
|---|---|---|---|
| Internet user → public API gateway | System perimeter | Ingress / north-south | Public service, authentication, WAF, rate limiting |
| Backend → external payment API | System perimeter | Egress / north-south | Allowed destinations, outbound data, DNS, proxy |
| Frontend → backend | Between internal services | East-west | Service identity, destination port, segmentation |
| Backend → internal database | Between app zone and data zone | East-west | Data access permissions, source restrictions, encryption |
| Server → internal DNS in another subnet | Individual server/subnet | Egress at source, ingress at destination; usually system-wide east-west | Allow only managed resolvers |
| Database → Internet with no business need | System perimeter | Anomalous egress | Block connection and investigate |

## 2. Illustrating a path with all three traffic types

```mermaid
flowchart LR
    U["Internet<br/>users"] -->|"Ingress"| EDGE["WAF / Load Balancer<br/>Network perimeter"]
    subgraph APP["Application network / private zone"]
        FE["Frontend"] -->|"East-west"| API["Backend API"]
        API -->|"East-west"| DB[("Database")]
    end
    EDGE --> FE
    API -->|"Egress"| OUT["Egress gateway / proxy<br/>or NAT + firewall"]
    OUT --> EXT["Partner service<br/>Internet"]
```

Read flows according to the **direction of connection initiation**:

1. The browser opens an HTTPS connection to the public address: ingress at the perimeter.
2. Frontend calls API and API queries database: east-west between internal services.
3. API calls an external service through a managed egress path: egress at the perimeter.
4. Return packets traveling in the opposite direction belong to an **established connection**; they do not automatically become a new access request. With a *stateful* firewall, connection state normally permits valid return traffic. With *stateless* filters, rules must account for both directions.

The diagram uses logical gateways for clarity. In practice, ingress may traverse a CDN, WAF, load balancer, reverse proxy, and multiple firewall layers; egress may pass through a proxy, gateway, firewall, or dedicated link. An accurate network diagram should show **TLS termination points**, trust boundaries, and where policies are actually enforced.

## 3. Ingress: managing the externally exposed surface

Ingress determines **who can connect to which resource**, over which protocol, port, and path. Opening port 443 to an API does not mean every path, identity, and operation of that API should be allowed.

Defense layers usually work together:

| Layer | Control examples | Role |
|---|---|---|
| Network L3/L4 | Firewall, security group, ACL, source CIDR/port restrictions | Narrow connection paths to the resource |
| Protocol and application L7 | Reverse proxy, WAF, API gateway, rate limiting | Detect/block anomalous HTTP requests and abuse |
| Identity | TLS, mTLS, OAuth/OIDC, user or service authentication | Verify the caller and permitted operations |
| Detection | IDS/IPS, access logs, auth failure alerts | Detect scanning, exploitation, or abuse |
| Availability | Load balancing, traffic shaping, DDoS protection | Reduce risk of congestion or service disruption |

**Scenario:** a website must expose HTTPS publicly, but the database must not be reachable directly from the Internet. The architecture should route HTTPS into a load balancer/gateway, allow only the gateway to reach the application on defined ports, and allow only the application tier to reach the database. Never assign a public address to the database just to make operations more convenient.

**Distinction:** *ingress traffic* is traffic direction; *Ingress* in Kubernetes is a configuration resource that routes HTTP/HTTPS to a Service via an Ingress controller. Creating an Ingress object does not automatically replace firewalls, authentication, NetworkPolicies, or application-level protections.

## 4. Egress: controlling outbound data and connections

Egress is often overlooked because many networks permit outbound connections by default. However, malware or compromised accounts can use outbound paths to contact command-and-control servers, download tools, or exfiltrate data (*exfiltration*).

Egress policies should be grounded in **actual connectivity requirements**:

- **Source identity:** which workloads, service accounts, namespaces, subnets, or host groups are permitted outbound access.
- **Destination:** internal systems, partner endpoints, DNS resolvers, update servers; specify domains/IPs and how they may change.
- **Protocol and port:** e.g., HTTPS/TCP 443, DNS/UDP or TCP 53, along with mechanisms ensuring traffic reaches the intended destination.
- **Inspectability:** connection logs, DNS resolution logs, proxies, traffic analysis, and anomaly detection rules.
- **Least privilege:** databases or strictly internal services usually need no direct Internet egress.

**NAT is not an access-allow policy.** NAT modifies address/port fields when forwarding packets; it does not authenticate callers, restrict valid endpoints, or prevent sending sensitive data. Controlling egress requires a firewall, gateway/proxy, identity policies, and appropriate monitoring.

Domain filtering via DNS is helpful but **insufficient alone**: clients may connect directly to IPs, use another resolver, or use DNS-over-HTTPS if the environment permits. Similarly, allowing any destination on port 443 is not an allowlist because many unrelated services also run over HTTPS.

**Scenario:** a payment backend only needs to call one external API and query internal DNS. You can allow the backend to reach an egress proxy, let the proxy enforce the approved destination list and log requests, and block direct Internet connections from the backend. Account for partner IP/domain updates and certificate changes to avoid service outages.

## 5. East-west: protecting internal communication and limiting lateral movement

East-west traffic typically accounts for most connections in multi-service systems. A single compromised machine can become a launchpad for scanning other hosts, probing admin ports, accessing databases, or abusing trust relationships between services (*lateral movement*).

Three design principles:

1. **Segment by role or trust level:** separate web, application, database, management, monitoring, development, and production environments as needed.
2. **Restrict communication paths:** allow only approved sources to the exact required destinations and ports. "On the private network" is not a reason to open every port.
3. **Authenticate critical connections:** verify service identity, enforce business-level authorization, and encrypt channels (typically TLS/mTLS), even when packets travel over internal networks.

Example rules for a three-tier application:

| Source | Destination | Allow | Reason |
|---|---|---|---|
| Frontend | Backend API | TCP 8080 | Business logic calls |
| Backend API | PostgreSQL | TCP 5432 | Data access |
| Frontend | PostgreSQL | No | Frontend has no business connecting directly to DB |
| Database | Management ports of other hosts | No | Prevent non-business lateral access |
| Workloads | Managed DNS resolver | UDP/TCP 53 when needed | Service name resolution |

Note that these rules are a **design pattern**, not a drop-in configuration for every system. Rules must be verified against actual dependencies, listening ports, and requirements for updates, backups, monitoring, or operations.

**Common mechanisms:** VLAN/subnet with inter-zone firewalls; security groups on NICs/VMs; Kubernetes NetworkPolicy; service meshes with identity policy and mTLS; host firewalls; ACLs across network layers. Each mechanism has different scope and awareness. Basic NetworkPolicies control primarily at L3/L4, while business rules such as "only allow this role to invoke the payment operation" must be enforced in the application or an appropriate policy gateway.

## 6. Stateful, stateless, and return traffic

When reading a rule, determine whether it applies to **new connections** or **every packet**.

- A **stateful firewall** tracks connection state. If a connection from backend to database is permitted and established properly, return packets are generally accepted based on known state.
- A **stateless ACL** evaluates each packet against configured criteria. The return path may require explicit rules for the reverse direction, including source/destination ports and *ephemeral port* ranges.
- **Application-layer policy** must also evaluate identity, request content, and business permissions; a successful TCP handshake does not prove an API call is authorized.

*Stateful/stateless* behavior varies by product and enforcement location. For example, many clouds provide stateful security groups alongside stateless subnet network ACLs. Never infer return-packet behavior solely from the word "ingress" or "egress" in a configuration.

## 7. Enforcement example with Kubernetes NetworkPolicy

Suppose namespace `app` has pods `app=frontend`, `app=backend`, and `app=postgres`. Backend must accept traffic from frontend on TCP 8080, access PostgreSQL on TCP 5432, and call cluster DNS.

The policy below **selects only backend pods**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allowed-flows
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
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
```

Explanation and limitations:

- The ingress rule for backend accepts **matching new connections** only from pods labeled `app=frontend` in the same namespace on port 8080. The egress rule allows traffic to `app=postgres` pods in the same namespace on port 5432.
- The DNS egress block illustrates DNS pods labeled `k8s-app=kube-dns` in `kube-system`. **DNS labels and paths vary across clusters** (CoreDNS, NodeLocal DNSCache, Service IPs, CNI mechanisms, etc.). Verify actual topology and labels before applying.
- Backend pods are isolated in both directions by this NetworkPolicy; **frontend, database, and other pods are not protected** by this rule alone. Equivalent policies must be built for each group.
- NetworkPolicies take effect only when the **network plugin (CNI) supports enforcement**; multiple NetworkPolicies selecting the same pod have their allow rules **combined additively**. Another broad allow policy can open additional paths.
- For communication between two pods, both egress at the source and ingress at the destination (if isolated) must allow it; replies on an allowed connection are handled by the system's connection tracking rather than declaring a separate new connection for each response packet.

In cloud VMs, the same thinking translates into security group rules attached to workloads, firewalls at subnet/VPC boundaries, and egress gateways. On-premises, zone-based firewalls, microsegmentation, or host firewalls can be used. What matters is the **same connectivity matrix**, enforced wherever control can actually be applied.

## 8. Observing network flows and spotting anomalies

To analyze traffic, first gather the connection **5-tuple**: source IP, source port, destination IP, destination port, and protocol. Combine that with timestamp, direction, allow/deny action, bytes transferred, workload identity, and DNS mappings to understand the connection's purpose.

Example of a simplified record:

```text
time=10:15:28Z
src=10.20.1.15:50314  dst=10.20.2.8:5432
protocol=TCP  action=ALLOW  bytes_out=1820  bytes_in=10422
src_workload=orders-api  dst_workload=postgres
```

Explanation: the `orders-api` service initiates a connection to PostgreSQL. If both workloads reside in the private application zone, this is east-west; to the source pod it is egress and to the database pod it is ingress. Source port `50314` is the client's ephemeral port in this example, not a "port that must be opened on the database."

**Useful data sources:** VPC/subnet/NIC flow logs, firewall logs, DNS query logs, WAF/API gateway access logs, service mesh telemetry, IDS/IPS, NetFlow/IPFIX, and packet captures when deep investigation is needed. Flow logs generally record **metadata**, not full payloads; encrypted TLS traffic cannot have its application content read from flow records alone.

In an authorized Linux environment, the following observation commands can be used:

```bash
# List active TCP/UDP sockets
ss -tuna

# Capture packets on an appropriate interface (requires privileges and authorization)
sudo tcpdump -ni eth0 'tcp port 5432 or udp port 53'
```

Select the right interface and capture scope; container/pod traffic may traverse virtual interfaces or be handled by a CNI datapath. Capturing at a single point does not guarantee visibility into the entire path. Do not store sensitive payloads in uncontrolled environments.

Signals worth investigating:

| Indicator | Hypothesis to check | Additional evidence |
|---|---|---|
| Many connections to multiple internal IPs/ports in a short period | Scanning or lateral movement | Firewall denies, source identity, host logs |
| Database starts initiating Internet connections when it previously did not | Egress violating business need, potentially data exfiltration | Deployment changes, DNS/proxy logs, data volume |
| Spike in denied ingress or HTTP 401/403 | Scanning, credential stuffing, misconfigured client | WAF, access logs, authentication logs |
| Service calling a destination outside approved dependencies | Misconfiguration, application change, or compromise | Release info, inventory, DNS logs |
| East-west connection taking an unexpected path | Incomplete segmentation, different route, or bypassed policy | Route tables, policies, CNI details, network path |

Do not conclude "an attack is occurring" from a single unfamiliar connection. Compare against deployment schedules, traffic baselines, network rules, and authenticated identities before classifying an event.

## 9. Threat modeling by traffic direction

Consider an e-commerce system with **users → frontend → orders API → database**, plus an external payment API. Ask questions for each path:

1. **Ingress:** which components have public addresses; who may connect; are inputs authenticated, validated, and rate-limited? If the gateway is exploited, can an attacker reach the management network?
2. **East-west:** once the frontend is compromised, can it connect directly to the database, Redis, management systems, or other services? Do required connections enforce authentication/mTLS and authorization at the destination?
3. **Egress:** can the orders API call any arbitrary Internet address? If service credentials leak, could data be sent to an arbitrary destination? Are logs and alerts triggered when a new destination appears?

From there, prioritize actions: restrict ingress to public resources, enforce the east-west matrix according to real dependencies, limit egress to approved destinations, manage identities/secrets, and collect logs at key boundaries. This is one way to apply **Zero Trust** thinking: verify connections based on identity and context rather than trusting "same internal network" as inherently trustworthy.

## 10. Practical policy design workflow

1. **Draw boundaries:** list the Internet, VPN/private links, DMZ, application, data, and management subnets, clusters, and cloud resources. Mark flow directions at each edge.
2. **Build a connectivity matrix:** for each flow, record source, destination, protocol/port, business purpose, owner, identity, and sensitivity level.
3. **Classify:** ingress/egress relative to the respective boundary and east-west between internal components. Label "established connection replies" where appropriate.
4. **Choose enforcement points:** firewalls and security groups for L3/L4; WAF, proxies, and API gateways for L7; NetworkPolicies, service meshes, and application auth for service-to-service connections.
5. **Apply least privilege:** base rules on verified dependencies; consider default deny in sensitive zones and allow necessary exceptions such as DNS, monitoring, or updates.
6. **Verify:** test permitted flows and flows that must be blocked in both directions; check logs, return paths, DNS, load balancing, and route changes. Alert on connections deviating from baseline.
7. **Maintain:** track service changes, partner IP ranges, workload labels, deployment versions, and stale rules that are no longer used.

### Common misconceptions

- **"East-west doesn't need protection because it's internal."** False: east-west paths are precisely what enable lateral movement after an initial compromise.
- **"Having NAT already blocks exfiltration."** False: NAT mainly handles addressing; destination policies, identity, and visibility are still required.
- **"Ingress/egress always means the Internet."** False: both terms can describe inbound/outbound directions of a pod, NIC, or internal subnet.
- **"Opening TCP 443 allows only trusted services."** False: the port only identifies part of the transport protocol, not the destination or business authorization.
- **"Having a NetworkPolicy means all pods are protected."** False: you must verify which pods are selected, CNI enforcement capability, and any additive allow policies.
- **"Collecting flow logs lets you read HTTPS contents."** False: connection metadata is not equivalent to encrypted payload content.

## 11. Self-check exercise

A system consists of: Internet, public load balancer, frontend, backend, PostgreSQL, internal DNS, and an external shipping API.

**Task:** classify the following connections and pick one primary control: (a) user to load balancer; (b) frontend calling backend; (c) backend querying PostgreSQL; (d) backend calling the shipping API; (e) PostgreSQL attempting to connect to an unknown Internet IP.

**Suggested answer:** (a) perimeter ingress: WAF/firewall and application authentication; (b), (c) east-west: segmentation/NetworkPolicy or security groups, paired with service authentication and data authorization; (d) egress: allowlist via gateway/proxy and logging; (e) anomalous egress: block by default if no business need exists and investigate logs. For (b) and (c), still account for egress at the source and ingress at the destination when configuring concrete rules.

## Key takeaways

Ingress and egress describe **direction across a specific boundary**; east-west describes **communication between internal components**. Secure design combines all three perspectives with a connectivity matrix, segmentation, authentication, least privilege, and monitoring. Every permitted connection must have a clear purpose, an effective control point, and sufficient observational evidence to detect when behavior changes.
