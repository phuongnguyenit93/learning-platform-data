# Route Tables, Next Hops, and Routing Flows in Alibaba Cloud VPC

> **Chapter:** VPC Networking Fundamentals  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Scope:** Understand how a Java/Spring Boot application on Alibaba Cloud sends and receives packets across vSwitches, ECS, RDS, OSS, the Internet, and other private networks—enabling secure, scalable, observable, and cost-controlled connectivity design.

## 1. Why Do Java Developers Need to Understand Routing?

When a Spring Boot application works normally on a local machine yet throws `ConnectException` or `SocketTimeoutException` after deploying to Alibaba Cloud, the root cause may lie in the network. A valid JDBC URL and correct MySQL password still do not guarantee packets reach RDS; conversely, a valid route table does not guarantee Security Groups, Network ACLs, or the database service permit access.

A **route table** is a set of rules directing IP traffic within a **Virtual Private Cloud (VPC)**. Each route entry specifies a destination address range (*destination CIDR*) and how packets are forwarded toward that destination (*next hop*). Route tables answer practical questions:

- Can ECS `10.20.1.12` reach RDS `10.20.10.20` in the same VPC over the internal path?
- Where does Spring Boot running in a private vSwitch send HTTPS traffic to an external Internet API?
- What forward and return routes does a service in VPC A need to reach a private IP in VPC B?
- If a connection fails, should you inspect routes, NAT, Security Groups, DNS, or Java configuration?
- What impact does a default route `0.0.0.0/0` have on security, availability, and egress costs?

After this lesson, learners can read a route table, explain **CIDRs and route selection**, distinguish **local/system routes** from **custom routes**, select next hops for different connectivity types, trace bidirectional flows, and design a lab for Spring Boot + RDS + Internet NAT Gateway.

Routing features and limits in Alibaba Cloud depend on route table type, service, Region, and configuration. Addresses and resource names in this lesson are illustrative; when applying in practice, verify next-hop types, route priorities, and supported capabilities in current Alibaba Cloud documentation.

## 2. How Do VPC, vSwitch, Route Table, and Next Hop Relate?

| Term | Meaning | Example |
| --- | --- | --- |
| **VPC** | Account or organization logical private network on Alibaba Cloud | `vpc-orders` with CIDR `10.20.0.0/16` |
| **vSwitch** | IP segment inside a VPC, belonging to one Zone | `vsw-app-a` with `10.20.1.0/24` |
| **Route table** | Set of route entries applied to traffic of associated vSwitches | `rt-app` |
| **Destination CIDR** | Destination IP range matched by a route | `10.60.0.0/16` or `0.0.0.0/0` |
| **Next hop** | Next forwarding target based on supported route types | NAT Gateway, VPC peering, Transit Router, VPN, or local |
| **System route** | Platform-managed route serving required network functions | Internal route corresponding to VPC CIDR |
| **Custom route** | Operator-created route for connectivity needs | `0.0.0.0/0 → NAT Gateway` |

A vSwitch is associated with **one route table at a time**. One route table can be associated with **multiple vSwitches**, so modifying that table can change traffic paths for all workloads in the associated vSwitches.

Typically, a VPC has a default route table, and a vSwitch is associated with the appropriate table unless switched to a custom route table. Alibaba Cloud manages certain system routes; you do not manually edit every system route the way you edit custom routes. Before creating new routes, inspect existing system routes and check which route table a vSwitch is actually associated with.

```mermaid
flowchart TB
    VPC["VPC 10.20.0.0/16"] --> A["vSwitch app A\n10.20.1.0/24"]
    VPC --> B["vSwitch app B\n10.20.2.0/24"]
    VPC --> C["vSwitch data\n10.20.10.0/24"]
    A --> RTA["RT-app"]
    B --> RTA
    C --> RTD["RT-data"]
    RTA --> NAT["NAT Gateway"]
    RTA --> WAN["VPN / Peering / CEN"]
    RTD --> LOCAL["Required internal paths"]
```

In the diagram above, the two application vSwitches share `RT-app`; the data vSwitch uses a separate table. Separating tables helps enforce distinct routing paths, **not create a firewall by itself**. You must still verify Security Groups, Network ACLs, RDS whitelists, and application permissions.

### 2.1. VPC Route Table vs. ECS Operating System Route Table

When running `ip route` on Linux ECS, you are inspecting the routing table **inside the virtual machine**. It describes network interfaces, the host's default gateway, and routes known to the OS. However, VPC route entries are managed in the **Alibaba Cloud network plane** and do not necessarily appear in `ip route` on the ECS instance.

Therefore:

- `ip route get 10.20.10.20` helps show which interface/gateway Linux intends to send traffic to.
- Alibaba Cloud VPC Console/API/IaC shows **which route table is attached to the vSwitch** and the VPC next hops.
- TCP checks and service logs confirm whether traffic actually reaches the destination and is accepted by the application.

Do not use a screenshot of `ip route` on ECS as sole proof that a VPC custom route table is correct.

## 3. Route Entry Structure and CIDR

Suppose `vsw-app-a` uses an illustrative route table:

| Destination CIDR | Next hop | Role |
| --- | --- | --- |
| `10.20.0.0/16` | Local/system route | Connects addresses belonging to the VPC network |
| `10.60.0.0/16` | VPN / appropriate private path | Connects to on-premises network |
| `172.16.0.0/16` | VPC peering or CEN/Transit Router | Connects to another VPC |
| `0.0.0.0/0` | Internet NAT Gateway | Outbound traffic not matching a more specific route |

This is a **conceptual table**, not a mandatory default configuration for every VPC. Alibaba Cloud has different route table and next-hop types; real tables may contain multiple system routes or automatically propagated routes depending on configuration.

A **CIDR** consists of a network address and prefix bit length:

- `10.20.0.0/16` represents `10.20.0.0` through `10.20.255.255`.
- `10.20.1.0/24` is a smaller network inside `10.20.0.0/16`.
- `10.60.8.0/24` is more specific than `10.60.0.0/16`.
- `0.0.0.0/0` matches all **IPv4** addresses and is a common default route.

When checking routes, matching uses the **destination IP**, not a URL or domain name. For `https://api.example.com`, DNS must resolve to an IP first; the network then selects the route based on that IP.

### 3.1. Longest Prefix Match

Under IP routing principles, when multiple valid routes match a destination, the route with the longer (more specific) prefix is chosen. For instance, a packet bound for `10.60.8.7` might match:

```text
10.60.0.0/16     → VPN connection
0.0.0.0/0        → NAT Gateway
```

`10.60.0.0/16` is more specific than `0.0.0.0/0`, so in principle the packet goes to the private network next hop. Meanwhile, `203.0.113.10` (an illustrative documentation address) only matches `0.0.0.0/0` in the example table.

```mermaid
flowchart TD
  D["Destination IP: 10.60.8.7"] --> M{"Matching routes"}
  M --> P1["0.0.0.0/0 → NAT"]
  M --> P2["10.60.0.0/16 → VPN"]
  P1 --> L["Select most specific prefix"]
  P2 --> L
  L --> VPN["Next hop: VPN"]
```

**Scope limitations:** in cloud products, duplicate destination routes, overlapping routes, system routes, automatically propagated routes, or priority order may have specific constraints. Do not assume any overlapping route can be created or that a user-created route overrides a system route. Check the route selection rules and route status for the service in use.

### 3.2. A Default Route Does Not Equal Internet Connectivity

Setting `0.0.0.0/0 → NAT Gateway` only defines the next hop for IPs that do not match a more specific route. An ECS instance can still lack Internet connectivity if:

- The NAT Gateway lacks an EIP or lacks an **SNAT** rule covering the source address.
- The route table is not attached to the correct source vSwitch.
- Security Groups or Network ACLs block the flow.
- The next hop is unhealthy or the target service refuses the connection.
- DNS resolution fails or the application uses a different proxy/endpoint.

A default route also does not turn a private ECS instance into a server that the Internet can proactively connect into. Outbound egress and inbound ingress are two separate problems.

### 3.3. IPv4 and IPv6

`0.0.0.0/0` is the **IPv4** default route. IPv6 uses a different format, such as `::/0`; IPv6 support and next-hop types depend on the product/Region. Do not assume IPv4 settings govern all IPv6 traffic.

## 4. Next-Hop Types and Use Cases

A next hop in a VPC can be a cloud-managed network resource, a connection, or an appropriate routing object—not necessarily a traditional router IP address.

| Next-Hop or Connection Type | When Needed | What to Verify |
| --- | --- | --- |
| **Local/system** | Packets within the same VPC | Active internal routes, SG/NACL on both ends |
| **Internet NAT Gateway** | Private ECS performing outbound HTTPS | EIP, SNAT entry, route table association, fees |
| **VPC peering** | Two VPCs exchanging private traffic | CIDRs, bidirectional routes, security policies |
| **Cloud Enterprise Network (CEN) / Transit Router** | Connecting multiple VPCs and on-prem systems | Attachment, Transit Router route table, propagation/association |
| **VPN Gateway or dedicated connection** | VPC ↔ office/data center | Tunnel/link, CIDRs, return routes, firewalls |
| **Forwarding appliance on ECS/ENI** (if supported) | Virtual firewall, specialized network appliance | IP forwarding, stateful NAT, HA, and product limits |

This list shows **routing architecture examples**. Not all items appear in the **Next Hop Type** field of every Alibaba Cloud route table type. For instance, a VPC route table and a Transit Router route table are two different configuration layers. When creating a route, check the next-hop types supported in documentation and the Console for the specific table being edited.

### 4.1. NAT Gateway: Route, SNAT, and EIP Are Three Separate Parts

For an ECS without its own EIP to reach the Internet, a typical architecture includes:

1. An **Internet NAT Gateway** attached to the right VPC.
2. Suitable public EIP(s) for NAT.
3. An **SNAT entry** covering the appropriate source address/vSwitch/ECS.
4. A route from the source vSwitch to the NAT Gateway, typically targeting `0.0.0.0/0`.
5. Network security rules allowing required outbound traffic and return traffic.

```mermaid
flowchart LR
  A["Private ECS\n10.20.1.12"] --> R["Route 0.0.0.0/0"]
  R --> N["NAT Gateway\nSNAT + EIP"]
  N --> I["External HTTPS API"]
  I --> N
  N --> A
```

NAT translates addresses; routes direct traffic. If there is a route but no matching SNAT entry, the application can still time out. If NAT/SNAT exists but the vSwitch route table points to a different next hop, traffic will not take the right path either. Traffic through NAT/EIP may incur charges under current billing rules.

### 4.2. VPC Peering and Transit Router Connectivity

Suppose:

- VPC A: `10.20.0.0/16`, hosting `order-service`.
- VPC B: `172.16.0.0/16`, hosting a reporting API.
- Application A calls `172.16.2.8:8443` over the private network.

You must confirm the A–B connection is active and a route exists from vSwitch A to B's CIDR. **In the reverse direction**, there must be a route back to network A, or appropriate route distribution mechanisms; both sides must permit communication. With **CEN Transit Router**, inspect both VPC route tables and Transit Router route tables/attachments/propagation. Do not treat Transit Router as merely a single IP gateway.

If the two VPCs have overlapping CIDRs, many peering or private routing models cannot route directly as desired. Early address planning is critical, especially when dev, staging, production, and on-prem environments must remain interconnected long term.

### 4.3. VPN and On-Premises Network Connectivity

For example, a data center has CIDR `10.60.0.0/16`. The application VPC may need a route to the gateway/attachment configured for VPN or a dedicated connection. However, adding a route on Alibaba Cloud alone does not create connectivity: there must be an active tunnel/link, security settings, routes on the on-prem side, and a return path.

In environments using BGP or automatic route propagation, inspect the **effective active route table** rather than assuming all routes are manually created. A dropped VPN tunnel or unhealthy next hop can make a route unusable even when the CIDR looks right in the design doc.

## 5. Routing Flows of a Java Application

Place a Spring Boot `order-service` on ECS `10.20.1.12` inside VPC `10.20.0.0/16`. The application serves HTTPS via ALB, uses a private RDS MySQL database, stores files in OSS, and calls a public API when sending notifications.

```mermaid
flowchart TB
  User["Internet Client"] -->|HTTPS 443| ALB["Public ALB"]
  subgraph VPC["VPC 10.20.0.0/16"]
    App["Spring Boot ECS\n10.20.1.12"]
    DB[("Private RDS\n10.20.10.20")]
    RT["RT-app"]
    NAT["Internet NAT\nEIP + SNAT"]
    ALB -->|Backend TCP 8080| App
    App -->|MySQL 3306| DB
    App -. "Select route by dst IP" .-> RT
    RT -->|0.0.0.0/0| NAT
  end
  NAT -->|HTTPS 443| PublicAPI["External API"]
  App -->|Appropriate endpoint| OSS["OSS"]
```

This diagram is a logical model, not an infrastructure configuration ready to deploy verbatim. ALB, ECS, RDS, OSS, and NAT have additional requirements regarding Region, endpoints, listeners, backend server groups, security rules, and accounts. In particular, OSS access can go over an appropriate **internal endpoint** if supported by the service; do not assume OSS traffic must go through NAT.

### 5.1. Inbound Flow: Internet → ALB → ECS

1. The client sends an HTTPS request to the ALB's public DNS/IP.
2. The ALB receives traffic on the listener and selects a healthy target.
3. The ALB connects to the Spring Boot backend port inside the VPC.
4. Security Groups/NACLs permit ALB to reach the backend; the application processes the request.
5. The response returns through the ALB connection according to the service's mechanism.

**Layer distinction:** route tables forward IP packets by destination, whereas ALB selects backends at the load-balancing/proxy layer. A correct route does not automatically create a `443` listener or target group port `8080`. If ALB reports backends as unhealthy, check listener settings, health check path, Security Groups, ECS processes, and internal connectivity.

### 5.2. Internal Flow: ECS → RDS

The application at `10.20.1.12` calls private RDS `10.20.10.20`. The DB address belongs to VPC `10.20.0.0/16`, so the VPC's internal route typically handles it; there is no need to route through a NAT Gateway to reach RDS in the same VPC.

For access to actually succeed, verify:

- ECS and RDS have valid internal network connectivity, either in the same VPC or over a supported private connection.
- The RDS DNS endpoint resolves accurately and the database port is listening.
- The RDS Security Group/allowlist permits the source IP.
- Network ACLs (if configured) do not block the flow or response ports.
- JDBC parameters, TLS, database name, username, password, and connection pool work properly.

Illustrative Spring Boot configuration:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
spring.datasource.hikari.connection-timeout=30000
spring.datasource.hikari.maximum-pool-size=10
management.endpoints.web.exposure.include=health,info
```

This uses environment variables and contains no real secrets. If TCP connects to RDS yet JDBC returns an SQL authentication error, routing has already done its job; resolve database permissions instead of widening routes.

### 5.3. Outbound Flow: Private ECS → Internet

Suppose Spring Boot calls `https://api.example.com`; DNS returns a public IP outside private route ranges. The VPC selects the default route to the Internet NAT Gateway when configured properly.

```mermaid
sequenceDiagram
  participant APP as Spring Boot ECS
  participant RT as VPC route table
  participant NAT as NAT Gateway
  participant API as Internet API
  APP->>RT: Packet to public dst IP:443
  Note over RT: Route 0.0.0.0/0
  RT->>NAT: Forward to next hop
  NAT->>API: Translate source via SNAT/EIP
  API-->>NAT: HTTPS response
  NAT-->>APP: Return via NAT state
```

If `curl`/`WebClient` times out, check DNS, route association, next hop, SNAT/EIP, Security Group/NACL, TLS, and the external endpoint in sequence. A longer HTTP timeout will not fix a missing route or missing SNAT entry.

## 6. Reading Flows by Destination IP

Consider an illustrative table:

```text
Route table of application vSwitch:
  10.20.0.0/16    -> Local/system
  10.60.0.0/16    -> VPN / private interconnect
  172.16.0.0/16   -> VPC peering / Transit Router
  0.0.0.0/0       -> NAT Gateway
```

| Destination | Best-Matching Route in Example | Conclusion |
| --- | --- | --- |
| `10.20.10.20:3306` | `10.20.0.0/16` | Travels within VPC to RDS |
| `10.60.8.7:443` | `10.60.0.0/16` | Travels over private network interconnect |
| `172.16.2.8:8443` | `172.16.0.0/16` | Travels to another VPC |
| `203.0.113.10:443` | `0.0.0.0/0` | Goes to NAT next hop per sample table |
| `10.80.1.2:443` | `0.0.0.0/0` if no more specific route exists | A private IP outside the VPC **does not automatically have a private path** |

`203.0.113.0/24` is a documentation-reserved address range; use it for CIDR reasoning, not as a live Internet test endpoint.

Note the last entry: `10.80.1.2` is a private address, yet without a specific route to that network, a default route can still match it. An Internet NAT Gateway does not automatically build a path into another organization's private network. A dedicated interconnect or proper route is required.

### 6.1. A More Specific Route Can Change the Path

Suppose there is a `10.60.8.0/24` route through a dedicated next hop alongside `10.60.0.0/16`. If Alibaba Cloud allows that configuration and both routes are active, traffic to `10.60.8.7` prefers the `/24` route by IP routing rules. However, route conflict rules and precedence among system/user/propagated routes can constrain this behavior: read the product's route selection documentation before designing around it.

### 6.2. Traffic Paths Can Change When Associations Change

If `vsw-app-a` was previously attached to `RT-app` and is switched to `RT-data` without a NAT default route, ECS instances running in it can lose outbound HTTPS access to the Internet even though their private IPs stay unchanged. Therefore, **route table association** is a high-impact configuration item that must be monitored and reviewed.

## 7. Return Paths, Asymmetry, and Middlebox State

In a TCP connection, packets must travel from source to destination and responses must return to the right place. When connecting VPC A and VPC B, configuring only the A → B route may not suffice.

```mermaid
flowchart LR
  A["VPC A\n10.20.0.0/16"] -->|"Route to 172.16.0.0/16"| LINK["Peering / CEN"]
  LINK --> B["VPC B\n172.16.0.0/16"]
  B -->|"Route back to 10.20.0.0/16"| LINK
  LINK --> A
```

Verify in order:

1. **Forward path:** route from source vSwitch to destination CIDR.
2. **Return path:** route from destination network back to source network, accounting for post-NAT IPs if used.
3. **Filtering:** Security Groups, NACLs, and firewalls on both ends.
4. **NAT state:** does a middlebox running NAT or stateful firewall see the corresponding return flow?
5. **Application:** is the server listening on the right IP/port, and are TLS and authentication valid?

**Asymmetric routing** means forward and return paths traverse different components. This can break stateful firewalls or NAT even when each side appears to have a route. When using multiple VPN links, multiple middleboxes, or hybrid networks, account for this in the design.

### 7.1. Route Pointing to an Unavailable Next Hop

A route table may show the right destination while its next hop has been deleted, disconnected, failed, or entered an invalid state. The symptom is that flows to that CIDR fail. Check the **actual status of the connection/route/attachment**, not just the CIDR row in a design spreadsheet.

## 8. Routing vs. Filtering, NAT, DNS, and Cloud Permissions

| Component | Question It Answers | What It Does Not Solve Automatically |
| --- | --- | --- |
| **VPC route table** | Which next hop do IP packets follow? | API/data access permissions |
| **Security Group** | Which traffic may an instance/ENI receive/send? | Creating cross-network routes |
| **Network ACL** | Is traffic permitted at the vSwitch boundary? | Connecting to another VPC |
| **NAT Gateway** | How are packet addresses translated? | Automatically creating SNAT/EIP/routes |
| **ALB** | Which backend receives an HTTP(S) request? | Fixing broken routes or unhealthy backends |
| **DNS** | Which IP does a hostname map to? | Making that IP reachable |
| **RDS allowlist + DB account** | Who can connect and log in to the database? | Fixing routes from ECS |
| **RAM policy** | Which identity can call Alibaba Cloud APIs? | Granting MySQL SQL privileges |
| **OSS bucket policy** | Who can operate on objects/buckets? | Fixing endpoints, NAT, or DNS |

Security Groups control connectivity at the instance/ENI level; connection state tracking can affect return traffic handling. Network ACLs typically apply stateless rules at the vSwitch level, so both forward and return directions must be accounted for in the design. Never assume policy at one layer automatically satisfies another layer.

### 8.1. "Public Subnet" Cannot Be Copied Mechanically

Other clouds may implement Internet Gateways and public subnets differently from Alibaba Cloud. In Alibaba Cloud:

- An ECS with public connectivity/EIP can reach or be reached over the public network per service configuration and policies.
- An ECS using private IPs can egress via an Internet NAT Gateway with declared EIP and SNAT rules.
- Applications behind an ALB can keep private IPs and accept traffic solely from ALB backend routing.
- A vSwitch with a `0.0.0.0/0` route does not automatically make ECS instances inside it publicly reachable from the Internet.

Design around **actual Alibaba Cloud capabilities** instead of renaming components from another provider's diagram.

### 8.2. OSS and Managed Services Do Not Necessarily Reside Inside the VPC CIDR

Applications can use the OSS SDK through public or internal endpoints suitable for the Region and product. Do not assume OSS addresses always lie inside `10.20.0.0/16` or that all OSS access must exit through NAT. Verify endpoints, DNS, VPC connectivity, and published billing rules.

## 9. Designing Route Tables for Workload Groups

A system with backends, workers, and databases has varying network needs:

| Resource Group | Required Flows | Suggested Route Plan |
| --- | --- | --- |
| **Spring Boot API** | Private RDS, appropriate OSS endpoint, approved Internet APIs | System local + NAT egress when needed + private routes if any |
| **Internal worker** | DB, queue, and internal services | Prefer internal routes; add Internet egress only with clear requirement |
| **Data tier** | App connections, backups, monitoring per service | Do not add default egress if no use case requires it |
| **Hybrid network** | Internal APIs to on-prem/other VPCs | Routes by destination CIDR and return paths via VPN/CEN |

**Design principles:**

- **Group by actual traffic flows:** vSwitches sharing identical routing can share a table; differing requirements should use separate tables to limit change blast radius.
- **Keep CIDRs non-overlapping:** when multiple VPCs/on-prem networks will connect, a consistent address plan avoids complex overlapping-NAT setups.
- **Defense in depth:** lacking an Internet route reduces some egress paths, but does not replace SGs/NACLs, RAM, or Spring Security authorization.
- **Next-hop availability:** two application Zones may still depend on a single next hop; evaluate HA of NAT/routers/firewalls and Zone-specific limits.
- **Cost control:** NAT, EIPs, data transfer, ALB, gateways, logging, and inter-network/inter-Region traffic can incur separate charges.
- **Change tracking:** attach owners and purposes to custom routes, check affected vSwitch counts, and prepare rollback plans before modifying configurations.

Specifically, a default egress path is not a domain filter. If you want an application to call only a few external APIs, add appropriate controls via firewalls/proxies/ACLs/application logic rather than relying solely on `0.0.0.0/0`.

## 10. Lab: Spring Boot on Private ECS, Internal RDS, and Outbound HTTPS

### 10.1. Goals and Design

Use a lab account/Region with a capped budget. The goal is to demonstrate three distinct paths:

1. Client → ALB → Spring Boot ECS.
2. Spring Boot ECS → Private RDS over VPC.
3. Spring Boot ECS → Public HTTPS API via NAT.

Address design table:

```text
VPC:                10.20.0.0/16
vSwitch-app:        10.20.1.0/24
vSwitch-data:       10.20.10.0/24
ECS Spring Boot:    10.20.1.x (actual IP assigned by platform)
RDS MySQL:          private endpoint in matching network

RT-app:
  local VPC CIDR    -> system local route
  0.0.0.0/0         -> NAT Gateway (when Internet egress is needed)

RT-data:
  local VPC CIDR    -> system local route
  do not add default Internet route if there is no use case
```

This layout is a suggestion, not a strict address requirement. Choose CIDRs that do not conflict with existing environments and provision resources only in Regions/services whose pricing has been verified.

### 10.2. Practice Steps

1. Create the **VPC**, application vSwitch, and data vSwitch with valid CIDRs.
2. Inspect the **default route table** and the system routes provided by the platform.
3. Create a **custom route table** for the application and associate it with `vSwitch-app`. Record table ID, vSwitch ID, and CIDR.
4. Create an ECS instance in `vSwitch-app` and deploy a Spring Boot app exposing `/actuator/health`. Allow administrative traffic only from approved sources; do not open SSH to the entire Internet for lab convenience.
5. Create an RDS MySQL instance with an appropriate private endpoint and restrict its allowlist/SG to only required traffic from the app.
6. Test RDS connectivity and create a dummy table to verify JDBC works.
7. Only when ready to test Internet egress, create an Internet NAT Gateway, EIP, and SNAT entry for the app IP range.
8. Add the default route to the NAT Gateway on **RT-app** and verify vSwitch association.
9. Call HTTPS to a trusted test endpoint; record the output, route, and timestamp.
10. Test backend traffic through ALB or a controlled internal access channel.
11. Capture the topology, route tables, test results, and cost estimate, then **delete unused lab resources** in dependency order.

Do not expose a public RDS endpoint solely to debug; test connectivity from an ECS inside the permitted network.

### 10.3. Linux Diagnostic Commands from ECS

```bash
# IPs/interfaces and routes inside ECS
ip -br addr
ip route

# Path from the OS perspective to a sample IP
ip route get 10.20.10.20

# Check DNS and RDS port; replace DB_HOST with real endpoint
getent hosts "$DB_HOST"
nc -vz "$DB_HOST" 3306

# Check outbound HTTPS to the Internet from ECS
curl -v --connect-timeout 5 --max-time 15 https://example.com/

# Internal Spring Boot health check
curl -fsS http://127.0.0.1:8080/actuator/health
```

Tools such as `nc` may require installation depending on the ECS image. Never put real access tokens/secrets into test commands or logs. When using `traceroute`/`mtr`, remember cloud network devices may not respond to diagnostic probes like traditional physical networks.

**Evidence distinction:** `ip route`/`ip route get` only describe the Linux host. To prove the custom route `0.0.0.0/0 → NAT`, you must inspect the route table attached to the vSwitch in Alibaba Cloud and the actual SNAT/EIP components.

### 10.4. Failure Drills in the Lab

| Change or Simulated Fault | Expected Observation | Conclusion |
| --- | --- | --- |
| Remove default NAT route from RT-app | Outbound to Internet loses valid route | Routes determine packet forwarding path |
| Keep route but disable lab source SNAT entry | Outbound fails | Route and SNAT are two separate requirements |
| Block TCP connection to RDS from app source | JDBC errors/timeouts per block type | SG/allowlist is distinct from routing |
| Use wrong RDS DNS endpoint | Resolves wrong IP / fails resolution | Routes do not replace DNS |
| Use wrong database password | TCP may connect, but SQL authentication fails | Separates network layer from database layer |
| Associate vSwitch-app with a table lacking egress | Traffic follows the new association | Route table association affects the whole vSwitch |

Change **one factor at a time**, record initial state, observe the failure, and restore immediately before testing the next scenario. Never run disconnection drills in production.

## 11. Troubleshooting Along Forward and Return Paths

When receiving errors from Spring Boot, investigate in network-layer order:

1. **Actual source:** did the request originate from ECS, container/pod, or Function Compute? What are the source IP and vSwitch/VPC?
2. **Actual destination:** what is the hostname, what IP does DNS return, and what port/protocol is used?
3. **Source route table:** is there a route for the destination IP, and what is the most specific prefix?
4. **Next hop:** are NAT/peering/Transit Router/VPN of the right type and healthy?
5. **Return path:** is there a valid return route, NAT state, or return path?
6. **Security filtering:** SGs, NACLs, RDS allowlist, firewalls on both ends?
7. **Service:** are listener/target healthy, and are DNS/TLS, database auth, RAM, or OSS bucket policies valid?
8. **Evidence:** error code, request ID, timestamp, recent configuration changes, service metrics, and logs.

```mermaid
flowchart TD
  A["Java connection fails"] --> DNS{"DNS returns right IP?"}
  DNS -->|No| F1["Fix endpoint / resolver"]
  DNS -->|Yes| RT{"VPC has matching route?"}
  RT -->|No| F2["Check route table / association"]
  RT -->|Yes| NH{"Next hop + return path valid?"}
  NH -->|No| F3["Check gateway status / SNAT / return route"]
  NH -->|Yes| SEC{"SG / NACL / allowlist allows?"}
  SEC -->|No| F4["Fix rule in proper scope"]
  SEC -->|Yes| APP{"TLS / listener / auth valid?"}
  APP -->|No| F5["Investigate app / DB / API"]
  APP -->|Yes| OK["Compare metrics and retry"]
```

### 11.1. Common Error Matrix

| Symptom | Causes to Check | Evidence |
| --- | --- | --- |
| ECS calling RDS in same VPC times out | SG/allowlist, endpoint, NACL, DB health | TCP test, RDS logs, DB config |
| Private ECS cannot reach Internet | `0/0` route, NAT/SNAT/EIP, egress rule | RT-vSwitch, SNAT entries, curl |
| VPC A does not reply to VPC B | Reverse route, firewall, transit config | Routes on both sides, CEN attachment |
| Fails only after switching vSwitch | Different association, CIDR, new SG | Route table before/after and vSwitch ID |
| Fails only in one Zone | Zone-specific next hop, vSwitch, or config | Compare routes, target status |
| OSS returns HTTP 403 AccessDenied | IAM/RAM, bucket policy, credentials, object | Request ID, action, and principal |
| Java reports `UnknownHostException` | DNS, hostname, resolver | `getent hosts` and endpoint name |
| ALB returns 502 | Backend unhealthy, wrong port, or app crash | Health check / ECS logs |
| Egress cost spikes | NAT/EIP/bandwidth or traffic pattern change | Per-service cost breakdown |

`HTTP 403` usually shows a response was received at the application/API layer, whereas `SocketTimeoutException` can result from network issues, an unresponsive server, or overload. Do not deduce root cause from the exception alone; verify destination IP, route, and response path.

### 11.2. Observability and Change Tracking

Useful data sources depending on Region and service:

- **VPC Flow Logs:** flow metadata when supported and enabled; does not replace full packet capture.
- **CloudMonitor:** metrics for ECS, NAT, ALB, and integrated products per provided capabilities.
- **Simple Log Service (SLS):** Spring Boot application logs and logs from supported services.
- **ActionTrail:** audit history of administrative operations and cloud configuration changes per product capabilities.

Record timestamps, resource IDs, source/destination IPs, ports, request IDs/trace IDs, and relevant configurations. Never include passwords, access keys, or sensitive payloads in reports.

## 12. Operating and Changing Route Tables Safely

A shared route table can impact many vSwitches and instances. Before modifying production routes, answer:

- **Which vSwitches** is this route table currently attached to?
- Is the route entry to change a **system route** or a **custom route**?
- Do RDS flows, ALB health checks, secure admin SSH, OSS, or on-prem links depend on it?
- How does the new route affect both forward and return paths?
- Does the new next hop meet Zone availability and performance requirements?
- Will NAT/EIP, inter-region transfer, VPN/CEN, or flow log fees change?
- Are configuration backups and a clear rollback plan in place?

When using Terraform or **Infrastructure as Code**, version-control route and association configurations, review plans before applying, test on staging first, and run connectivity smoke tests. Terraform resource schemas may change across Alibaba Cloud provider versions; consult current provider docs rather than copying old examples.

**After making changes**, test from the exact source network: Spring Boot health, JDBC queries to RDS, connections to dependent APIs, private flows to VPC/on-prem, and outbound via NAT if applicable. Successfully reading route JSON does not prove real data travels the intended path.

## 13. Scenario Exercises and Self-Check Questions

### Scenario A — RDS Timeout Despite Valid Local Route

`order-service` on ECS `10.20.1.12` cannot reach RDS `10.20.10.20:3306`; the route table has a system local route for `10.20.0.0/16`. Should you add `0.0.0.0/0` to NAT to fix it?

**Resolution:** there is no reason to use NAT to fix a connection to a private IP in the same VPC. Check the private endpoint, SG/RDS allowlist/NACL, port/listener, database health, and SQL account. If TCP succeeds yet SQL auth fails, fix it at the database layer.

### Scenario B — Default Route Exists, Yet Egress Fails

A private ECS has `0.0.0.0/0 → NAT Gateway` but cannot call external HTTPS.

**Resolution:** check vSwitch association, EIP and SNAT rules covering the source IP, SG/NACL, DNS, next-hop status, destination requirements, and NAT return path. A valid route is necessary, not sufficient.

### Scenario C — One-Way Connectivity Between Two VPCs

VPC A `10.20.0.0/16` has a route to VPC B `172.16.0.0/16`, but B has no route back to A.

**Resolution:** traffic may reach one direction, yet TCP cannot complete because responses lack a route; check the return path and firewalls in both VPCs. With CEN, also check Transit Router route tables, attachments, and route propagation.

### Self-Practice Questions

1. How many route tables can a vSwitch be associated with at one time?
2. Why does the default route `0.0.0.0/0` not override `10.20.0.0/16` in the example?
3. How does a route table differ functionally from a Security Group and a NAT Gateway?
4. When is it necessary to create a separate custom route table instead of sharing one?
5. Why can an ECS with a private IP not automatically reach every other private IP?
6. What happens if there is a route to another VPC, yet the target network has no return route?
7. Does `ip route get` on ECS prove the VPC's custom route table is correct?
8. Why does `HTTP 403` when calling OSS require checking RAM/bucket policies instead of only routes?
9. When changing the `0.0.0.0/0` route, how should costs and blast radius be evaluated?
10. Does a multi-Zone design guarantee HA if all egress shares a single next hop?

## 14. Capstone Project and Completion Criteria

**Prompt:** Design an `order-service` system with two Spring Boot replicas across two vSwitches, private RDS, OSS, and an approved outbound HTTPS path. The system is expected to connect to another VPC or on-prem network in the future. Build the route tables, flow descriptions, and test plan.

**Deliverables:**

1. Diagram of VPC/vSwitch/route tables/next hops for each workload group and non-overlapping CIDR ranges.
2. Matrix of `source IP → destination IP:port → route table → route entry → next hop → return path`.
3. Evidence of Spring Boot connecting to RDS and outbound HTTPS; explain why each flow selects its route.
4. Fault table covering route/SNAT/SG/DNS with methods to prove and recover each in the lab.
5. Assessment of Security Groups/NACLs, Internet egress, next-hop availability, and expected costs.
6. Documentation of route owners, change-review workflow, and lab resource cleanup steps.

**Pass criteria:** learner correctly identifies the source vSwitch's route table, derives next hops from destination CIDRs, verifies both forward and return directions, distinguishes routing from permissions/filtering, diagnoses network faults at the appropriate layer, and explains operational impacts.

## 15. Guide to Reading Official Documentation

When configuring in production, cross-reference these Alibaba Cloud documentation groups:

- **VPC — Route tables / Manage route entries:** default and custom tables, system routes, vSwitch associations, next-hop status, and limits.
- **VPC — Route priority / Route selection:** longest-prefix match, route conflicts, automatically propagated routes, and connection-type rules.
- **Internet NAT Gateway — SNAT / EIP / Route:** configuring egress paths for private ECS instances.
- **VPC Peering / CEN Transit Router / VPN Gateway:** bidirectional routes, attachments, and propagation mechanisms.
- **Security Groups / Network ACLs / ALB:** source/destination controls, ports, health checks, and boundaries with routing.
- **RDS private connectivity / OSS endpoints:** selecting proper endpoints by VPC, Region, and Java SDK usage.
- **VPC Flow Logs / CloudMonitor / ActionTrail:** observability and configuration-change auditing tools.

Whenever a Java request fails to reach its target, follow a fixed chain of questions: **What is the destination IP → which route table is attached to the source vSwitch → which entry matches → what is the next hop → does the return path exist → which layer could still be blocking it?** Tracing in this order pinpoints root causes before modifying routes, increasing timeouts, or opening broader permissions.
