# Network Segmentation, Management Endpoints, and Access Restrictions in NoSQL

A NoSQL cluster with user authentication, TLS, and strong passwords can still suffer severe incidents if data or administrative endpoints are overly exposed. The database might be reachable from the Internet, from an untrusted internal workload, from an employee laptop that no longer holds administrative duties, or from a staging environment with direct connectivity to production.

**Network segmentation** shrinks the set of sources able to reach each service. **Securing management endpoints** stops sensitive actions—changing permissions, modifying cluster settings, deleting data, altering topology, or running backups/restores—from flowing over everyday access paths. **Access restriction** is a multi-layered policy uniting networking, identity, authentication, authorization, logging, and operational procedures.

This lesson belongs to the **Data Security** chapter of the **Database NoSQL** module. It focuses on building safe boundaries across Java applications, NoSQL nodes, cloud/Kubernetes infrastructure, operations staff, and integrated systems.

After this lesson, you should be able to:

- Enumerate **network planes**: application, replication, management, monitoring, backup, and infrastructure control.
- Design **default deny + explicit allow** policies for both ingress and egress.
- Read and explain connectivity matrices across subnets/VPCs, namespaces, workloads, ports, and identities.
- Restrict access to **MongoDB, Cassandra, Redis, OpenSearch/Elasticsearch, and managed NoSQL services** without breaking replication, failover, or backups.
- Distinguish **private endpoints** from **authentication**, **TLS** from **authorization**, and **VPNs** from **administrative privileges**.
- Design administrative access paths with strong authentication, **just-in-time access**, and auditing.
- Test firewall/NetworkPolicy changes during deployments, incident response, and disaster recovery.

> **Central principle:** A connection should exist only when there is a **specific actor**, a **specific destination**, a **valid business purpose**, **least privilege**, a **bounded duration**, and **monitoring evidence**. Two systems sharing an "internal network" does not automatically make them trustworthy.

---

## 1. Objectives of Network Segmentation

Network segmentation is not just "organizing subnets neatly." It serves at least five objectives:

1. **Shrink attack surface:** Avoid exposing unnecessary sockets and APIs.
2. **Limit lateral movement:** If one application is compromised, it cannot automatically connect to every other database.
3. **Contain blast radius:** A leaked secret or hijacked container affects only resources inside its permitted perimeter.
4. **Isolate privileged paths:** Separate administrative, replication, and backup traffic from application query paths.
5. **Provide audit signals:** Know who or what connected where, under which policy, and when.

### 1.1. Four Questions to Answer

For every network flow:

- **Who is the source?** A Java application, replica node, backup job, monitoring collector, or operator?
- **What is the destination?** A query listener, inter-node port, management API, metrics exporter, or object storage?
- **What scope is permitted?** Which tenant, environment, namespace, security group, or workload identity?
- **Under what conditions?** TLS/mTLS, authentication, RBAC, firewall allow rules, JIT approval, time window?

### 1.2. Not Equivalent to Encryption

Proper firewalls restrict who can **reach** a port. TLS secures the channel; authentication verifies identity; RBAC/ACLs enforce action privileges. All four layers work together and never substitute for one another.

---

## 2. An Illustrative Scenario

Suppose Rental App operates a vehicle-booking system:

```text
Booking API (Java)
    |
    v
MongoDB bookings
    |
    +----> Change stream / CDC worker
    |
    +----> Redis read cache
    |
    +----> OpenSearch availability index

Operations team
    |
    v
Secure admin access gateway
    |
    +----> DB administrative endpoints
```

The Booking API needs scoped booking reads and writes; the CDC worker consumes changes; monitoring collects metrics; operations occasionally inspect topology or run restores. **There is zero reason** for a web frontend to touch MongoDB directly, for an analytics job to invoke admin APIs, or for personal laptops to stay permanently connected to every production node.

### 2.1. Separation Targets

- Internet traffic reaches only the reverse proxy / API gateway.
- Booking API connects only to explicitly defined NoSQL endpoints.
- Database nodes accept application connections only from authorized workloads.
- Nodes exchange replication over dedicated permitted channels.
- Administration passes exclusively through a gateway or hardened operations environment.
- Metrics and backups hold separate identities rather than reusing API credentials.
- Dev and staging have zero unrestricted network paths or permissions into production.

---

## 3. Six Network Planes to Distinguish

| Plane | Traffic | Examples | Protection Approach |
| --- | --- | --- | --- |
| **Data plane** | Application queries and writes | Java → MongoDB/Cassandra | Private routing, TLS, app-specific roles |
| **Replication plane** | Synchronization among nodes | Replica ↔ replica | Node allowlists, inter-node auth/TLS |
| **Management plane** | Configuration, recovery, topology changes | Admin CLI/JMX/HTTP APIs | JIT access, MFA, RBAC, auditing |
| **Control plane** | Infrastructure / DB service orchestration | Cloud API, Kubernetes API | IAM, private/service endpoints where available |
| **Observability plane** | Metrics, traces, logs | Exporter → collector | Read-only auth, network/PII bounds |
| **Backup/restore plane** | Snapshots, archives, restores | DB node/job → backup store | Scoped credentials, encryption, isolation |

A single product may multiplex multiple operations over one physical port. Thus, **separating logical planes** does not always mean **each plane gets its own port**; separation often relies on database roles, API authorization, and dedicated management identities.

### 3.1. Segment by Risk, Not Just by Team Name

A microservice named `admin-service` does not automatically deserve database admin rights. Privileges must match **actual operations**: reading metrics, creating users, resharding, backing up, restoring, or updating schemas.

---

## 4. Minimum Threat Model

Consider hypothetical incidents:

1. A web container suffers remote code execution.
2. Integration credentials leak.
3. An employee uses a malware-infected laptop.
4. A pod in the same Kubernetes cluster is compromised.
5. A database node fails and must be replaced.
6. A developer accidentally exposes a NoSQL port behind a public load balancer.
7. A metrics exporter leaks topology details or sensitive data.
8. A backup job is abused to copy data to an unauthorized storage bucket.

For each scenario, answer: **which destination** can the attacker reach, **which identity** authenticates them, **which privileges** can they exercise, and **who detects it**?

### 4.1. "Internal" Is Not a Strong Trust Boundary

A pod sharing a VPC with the database is not automatically trustworthy. NAT gateways or VPNs can cause many unrelated sources to share IP addresses. Network location is a signal, not an identity or authorization grant.

### 4.2. Defense in Depth

Protect each flow with multiple independent layers:

```text
Source workload identity
        |
    Egress policy
        |
     Private route
        |
    Ingress firewall
        |
       TLS/mTLS
        |
    Database auth
        |
    Role/permission
        |
 Audit / anomaly detection
```

Each layer fails differently; the goal is preventing a single failure from granting total control.

---

## 5. Reference Architecture: Separating Access Layers

```mermaid
flowchart TD
    U[Internet users] --> W[WAF / public API gateway]
    W --> A[Application subnet / Java services]
    A -->|Approved DB client port + TLS| D[Private NoSQL data listeners]
    A -->|Approved cache port + TLS| R[Private Redis cache]
    D <-->|Authorized replication channels| P[Replica nodes]
    O[Operators with MFA] --> Z[Private access gateway / ZTNA]
    Z -->|JIT + authorized management session| M[Admin endpoints]
    M --> D
    S[Monitoring collectors] -->|Minimal metrics access| X[Metrics endpoints]
    B[Backup workers] -->|Scoped backup access| Q[Backup object storage]
    D -->|Authorized backup workflow| B
    D -.-> X
```

This diagram is a **reference model**, not a default configuration for MongoDB, Cassandra, or Redis. Exact ports and replication channels vary by engine and deployment.

### 5.1. Never Put Databases Behind Public Load Balancers Just for Convenience

Public endpoints heighten exposure to scanning, misconfigurations, and credential stuffing. For most internal application workloads, prefer private networking paired with strict identity and access controls.

### 5.2. Never Route Replication Traffic Through Public API Gateways

Database clusters need managed node-to-node channels. Routing replication through public gateways/NAT inflates attack surface, cost, latency, and infrastructure coupling.

---

## 6. Network Segmentation and Microsegmentation

**Segmentation** divides infrastructure into zones governed by distinct policies, for example:

```text
Public ingress zone
Application zone
Database/data zone
Operations/management zone
Backup zone
Monitoring zone
```

**Microsegmentation** applies finer policies per service, workload, or identity:

```text
booking-api  --> bookings-mongodb : query/write
search-sync  --> bookings-mongodb : read/CDC
search-sync  --> search-index    : index update
reporting    --> reporting-store : read
frontend     -X-> bookings-mongodb
reporting    -X-> admin-endpoints
```

`-X->` indicates a disallowed path.

### 6.1. Why Private Networks Alone Are Not Enough

In a flat network, one service can reach many databases without passing any policy gate. Once compromised, the attacker inherits that broad reach.

### 6.2. Avoid Over-Fragmented Networks Without Ownership

Hundreds of unowned firewall rules break deployments and pressure admins into opening rules broadly "just to keep ops moving." Every rule requires an owner, template, review, and tests.

---

## 7. Zero-Trust Principles in NoSQL Environments

Zero Trust is not a single vendor product; it is a design approach:

- Never trust a source merely because it shares a subnet or VPC.
- Authenticate every workload and operator.
- Grant least privilege per application and operation.
- Evaluate context, timing, and sensitivity.
- Monitor and revoke access continuously.
- Curb lateral movement between workloads.

### 7.1. "Connected to VPN" Does Not Mean "Allowed Any Command"

A VPN places a laptop onto a network segment. It does not grant `DROP`, `FLUSHALL`, auth config edits, or access to sensitive collections.

### 7.2. "Has TLS" Does Not Prove Client Authorization

One-way TLS may authenticate only the server. Database authentication and authorization are still required; mTLS authenticates client certificates where used, yet still requires mapping identity → role.

---

## 8. Default Deny: Foundation of Network Policy

Sound policy principle:

```text
DENY all connections by default
ALLOW only documented communication paths
```

Apply to both **ingress** and **egress**.

**Ingress:** Who may connect to the NoSQL listener?

**Egress:** Where may NoSQL, API, or backup workloads initiate outbound connections?

### 8.1. Why Does Egress Matter?

If a service is compromised, unrestricted outbound access allows connecting to external servers or exfiltrating data outside policy.

### 8.2. Egress Cannot Be "Block Everything" Blindly

A NoSQL node may legitimately require:

- DNS, time synchronization, and internal dependencies.
- Replication channels to peers.
- Connections to KMS or key management services.
- Metrics/logging ingestion endpoints if push-based.
- Approved backup destinations.
- Cloud/service control planes for managed services.
- Package/certificate endpoints per operational policy.

**Inventory dependencies before enforcing deny egress**, then test failovers and maintenance workflows.

### 8.3. Default Deny Requires an Exception Process

Every allow rule needs a purpose, owner, expiry or review date, explicit source, and explicit destination. Never leave emergency rules open permanently after a short outage.

---

## 9. Stateful Firewalls, Security Groups, and Network ACLs

Three common mechanisms:

1. **Security groups / workload firewalls:** policy applied at instance, ENI, or service-identity level depending on platform, typically stateful.
2. **Network ACLs / subnet firewalls:** traffic filtering at subnet boundaries, often stateless depending on cloud.
3. **Host firewalls:** rules enforced directly on nodes, VMs, or container hosts.

### 9.1. Stateful Does Not Mean Egress-Free

Stateful firewalls automatically permit return packets for allowed connections without symmetric inbound/outbound rules. However, **new outbound connections initiated by a workload** still require explicit egress rules.

### 9.2. Stateless ACLs Require Return Paths

With stateless ACLs, evaluate both request and response flows, including ephemeral source/destination ports per network design. Allowing only the DB port in one direction breaks connections.

### 9.3. Layer Carefully Without Relying on One "Magic Layer"

Network ACLs protect subnets; security groups constrain individual apps; host firewalls guard processes. Clarify which layer acts as the primary control based on topology and manageability.

---

## 10. VPCs, Subnets, and Private Routing

A common layout:

```text
VPC production
  |
  +-- public subnets:
  |     ingress / controlled edge
  |
  +-- application private subnets:
  |     Java services
  |
  +-- data private subnets:
  |     NoSQL nodes
  |
  +-- operations private subnets:
        admin gateway, monitoring, backup
```

### 10.1. Private Subnets Are Necessary, Not Sufficient

Lacking an Internet gateway route does not constrain internal workloads. Security groups/firewalls, identities, and database ACLs remain mandatory.

### 10.2. Private IPs Do Not Block Cross-Access

A single VPC may host hundreds of services. If all of them can reach the data subnet, lateral movement remains wide open.

### 10.3. Choose Explicit Connectivity Paths

Depending on provider and product, use private endpoints, VPC endpoints, Private Service Connect, VNet Private Link, or private routing. Specify **exact service, region, DNS, and identity**, never assuming similar names imply identical semantics.

---

## 11. Private Endpoints vs. Public Endpoints

**Private endpoints** route service traffic over private networking instead of relying on public Internet endpoints as the primary path.

They help:

- Narrow network exposure.
- Control routing, DNS, and paths.
- Prevent certain Internet firewall misconfigurations.
- Satisfy data-residency and egress policies.

They do not guarantee:

- Database authentication.
- Per-service read/write permissions.
- End-to-end encryption if TLS is misconfigured.
- Protection against leaked credentials.
- Row/document-level tenant isolation.
- Availability across every AZ or failover unless topology is designed for it.

### 11.1. Private Endpoints Do Not Guarantee Private DNS Works

Clients can still resolve hostnames to public IPs if DNS or conditional forwarding is misconfigured. Verify resolution directly from actual workloads.

### 11.2. Many Managed Services Have a Separate Control Plane

Data APIs may sit on private networks while creating users, altering clusters, or running backups still uses cloud management APIs. Secure control-plane IAM independently.

---

## 12. DNS Is Also a Security Component

When an app uses `bookings-db.internal`, DNS determines where connections actually go.

Risks:

- Hostname resolving to a public IP by mistake.
- Broken split-horizon DNS between dev and prod.
- Uncontrolled edits to internal DNS zones.
- Resolvers blocked by egress policies.
- Stale TTLs or caches slowing failover transitions.
- Clients failing to resolve peer hostnames after replica-set changes.

### 12.1. DNS Does Not Replace Server Authentication

Even an expected DNS record can be spoofed elsewhere. Clients must validate TLS certificates/hostnames and credentials per policy.

### 12.2. Test From the Real Source

Verify name resolution from **application pods/VMs** and **management gateways** in authorized environments, not just from an operator's laptop.

### 12.3. Never Hardcode IPs for Dynamic Endpoints

Managed databases, failovers, and private endpoints can change IP addresses. Use provider-supported DNS or service identities and update allowlists via automation rather than pinning IPs that break failover.

---

## 13. IPv4 and IPv6: Avoid Unprotected Paths

A firewall rule blocking only IPv4 does not stop workloads from connecting over IPv6.

Check:

- Does the listener bind to `0.0.0.0`, specific private addresses, or `::`?
- Do host/network policies cover IPv6 completely?
- Which A and AAAA records do routes and DNS return?
- Do cloud security groups/ACLs enforce separate IPv6 rules?
- Which IP family do load balancers/proxies use at each hop?

### 13.1. Beware Wildcard Binds

`0.0.0.0` generally listens on all IPv4 interfaces on a host; `::` can listen on IPv6 and, depending on OS/socket settings, exhibit dual-stack behavior. Never assume closing IPv4 firewalls automatically closes IPv6.

### 13.2. Verify Across Every Layer

Align listeners, routes, firewalls, load balancers, DNS, and host policies.

---

## 14. TLS and mTLS Between Applications and NoSQL

**TLS** encrypts data in transit and typically authenticates the server via certificates.

**mTLS** adds client certificate verification, valuable for workload-to-workload or node-to-node links where supported by the engine and topology.

### 14.1. Settings That Must Be Right

- Allow only approved protocols and cipher suites.
- Clients verify the trust chain and server hostname/identity.
- Never set `trustAll` or disable certificate validation.
- Enforce certificate lifecycles, renewals, and revocation.
- Store private keys in secrets stores or hardware-backed services where appropriate.
- Enable TLS for both data planes and replication/management channels as required.

### 14.2. Encryption Does Not Solve Access Control

A client with a valid TLS connection still requires authentication and scoped data privileges. If all apps share an admin account, TLS restricts nothing about their actions.

### 14.3. Termination Points

If TLS terminates at a proxy/gateway and the proxy speaks plaintext to the database, assess the trust level of that inner hop. Never call a connection "end-to-end mTLS" if segments lack continuous identity guarantees by design.

---

## 15. Authentication, Authorization, and Network Policies

Every database request should pass three separate gates:

1. **Network admission:** May the source reach the listener?
2. **Authentication:** Which workload or user is the source?
3. **Authorization:** What actions on which data is that identity allowed?

| Layer | Question | Illustrative Mechanism |
| --- | --- | --- |
| Network | Can TCP/TLS connect? | SG/ACL/NetworkPolicy |
| Identity | Which app or operator is this? | X.509/SCRAM/OIDC/IAM/certs per engine |
| Permission | May it read, write, or edit config? | DB roles, resource policies |
| Audit | What happened? | Access, command, and audit logs |

### 15.1. Never Give APIs an Admin Credential

A booking service normally needs scoped CRUD only—not creating users, dropping databases, changing replication, or restoring backups.

### 15.2. Least Privilege Must Reach Resource Granularity

Where supported by the engine, scope to database, collection, keyspace, table, index, command, or tenant. Where the database lacks native tenant controls, the application must enforce and test them.

---

# Part II — Management Endpoints and Privileged Access Paths

## 16. What Counts as a Management Endpoint?

Components that must be treated as management endpoints include:

- Database admin commands in CLIs or drivers.
- HTTP management APIs.
- JMX/management agents or node status endpoints.
- Cluster reconfiguration, resharding, and failover APIs.
- User, role, key, and certificate management.
- Backup, restore, and snapshot APIs.
- Monitoring endpoints exposing topology or configuration.
- Shell/SSH access to database hosts or containers.
- Kubernetes APIs, container runtimes, and cloud control planes.
- Web-based admin dashboards.

**Some admin actions share the exact same port as data queries**; never assume "no dedicated admin port visible" means no administrative capabilities exist.

### 16.1. Management Endpoints Carry Huge Blast Radius

One bad command can drop an entire keyspace, alter consistency, change topology, or impact every tenant. Management paths must therefore be **stricter than application paths** in identity, approvals, and auditing.

---

## 17. Admin Access Principle: Never Leave It Permanently Open

A typical policy:

```text
Operator identity with MFA
          |
          v
Access request and approval
          |
          v
Short-lived authorization (JIT)
          |
          v
Audited secure access gateway
          |
          v
Approved target + operation
```

### 17.1. Just-in-Time (JIT)

Administrative rights are granted only for the time needed and expire automatically afterward. Avoid leaving VPN, firewall, or DB admin roles open 24/7 for every team member.

### 17.2. Just-Enough-Access (JEA)

Grant only the exact capability needed—viewing status, running a backup, altering an index, or restoring one collection—rather than full superuser for everything.

### 17.3. Break-Glass

When SSO or identity providers fail, maintain a prepared, protected, separately audited emergency path. Never treat break-glass as an excuse to store a shared root password on a wiki page.

---

## 18. Bastion Hosts, Access Proxies, VPNs, and ZTNA

Common access mechanisms:

- **Bastion/jump hosts:** managed intermediaries into administrative networks.
- **Identity-aware proxies / ZTNA:** grant specific identities access to specific apps/targets per policy.
- **VPNs:** provide protected network tunnels; still require strict firewalls and database roles.
- **Cloud control-plane session managers:** access hosts without opening public SSH ports where supported.
- **Ephemeral admin jobs/pods:** run controlled tasks inside management zones with short-lived roles/secrets.

### 18.1. Bastions Are Not Magic Shields

If a bastion stores long-lived credentials, shares accounts, or lets users pivot to every subnet, it becomes a concentrated point of risk.

### 18.2. Avoid "Open 0.0.0.0/0 for 30 Minutes"

Broad temporary rules get forgotten or exploited during the open window. Use scoped access gateways or JIT rules bound to identity, target, and expiry.

### 18.3. Session Recording

Capture metadata, commands/operations where appropriate, and approval tickets. Mask sensitive data and obey privacy and retention policies.

---

## 19. Admin CLIs Are Dangerous Even Over One Port

High-impact NoSQL commands:

| System | Privileged Command Examples | Risks |
| --- | --- | --- |
| MongoDB | Drop, user/role management, replica set config | Data loss, privilege changes, outages |
| Cassandra | Schema/keyspace edits, node maintenance/JMX | Availability loss, repair/compaction strain |
| Redis | ACL/CONFIG, flush, replication/cluster commands | Cache wipe or weakened security configs |
| OpenSearch/Elasticsearch | Cluster settings, snapshots, index deletes, security roles | Altered routing, lost indices, data exposure |
| Managed NoSQL | Table/network/IAM/backup policy updates | Altered service rights and environments |

Never dismiss CLIs like `mongosh`, `cqlsh`, `redis-cli`, or REST admin APIs as "just another client." They unlock commands applications should never touch.

### 19.1. Never Authorize by Binary Name

Any custom program can emit the same protocol frames as a CLI. Enforce controls in network and database authorization rather than trusting "official client tools."

---

## 20. Protecting Infrastructure Control Planes

Managed database services span two planes:

**Data plane:** applications operating on records.

**Control plane:** cloud APIs creating/deleting clusters, changing network rules, enabling public access, creating backups/exports, rotating credentials, or modifying IAM policies.

### 20.1. Require Two Separate Permission Sets

A service account reading DynamoDB items needs zero IAM rights to delete tables or edit VPCs. An operator adjusting throughput does not necessarily need to read items.

### 20.2. Console UIs Are Not the Only Boundary

Anyone holding API credentials can call the control plane directly. MFA, IAM boundaries, approvals/audits, and resource policies must be enforced on the cloud platform itself.

### 20.3. Restrict Automation Credentials

CI/CD pipelines should manage only database resources within their deployment scope. An org-wide IaC token widens blast radius dramatically if a pipeline is compromised.

---

## 21. Securing JMX, Admin HTTP, Exporters, and Debug Interfaces

Many engines expose specialized admin or introspection interfaces providing:

- Node topology and software versions.
- Connection and account metadata.
- Heap dumps, profiling, and process controls.
- Runtime configurations.
- Detailed metrics.
- Maintenance operations when permitted.

### 21.1. Metrics Are Not Automatically Public Data

Metrics endpoints can reveal instance IDs, collection names, tenant identifiers, topology, versions, or security errors. Restrict scrapers and enforce auth/TLS commensurate with risk.

### 21.2. JMX and Remote Management

JMX can open auxiliary ports and use its own authentication mechanisms. Never open "just one JMX port" to the entire network and call it safe. Prefer local agents or product-supported hardened management channels.

### 21.3. Temporary Debug Endpoints

Any debug endpoint enabled during an incident must carry an expiry, logging, and teardown step; never leave it open permanently on public interfaces.

---

## 22. Permitted Ports: Examples, Not Immutable Formulas

Some **common default ports**:

| Technology | Typical Data Port | Notes |
| --- | --- | --- |
| MongoDB | TCP 27017 | Varies with topology, proxy, TLS; admin commands may share this port |
| Cassandra CQL native transport | TCP 9042 | Inter-node/JMX use separate channels; verify version/config |
| Redis | TCP 6379 | TLS may use another port; Redis Cluster adds cluster bus traffic |
| Elasticsearch/OpenSearch REST | TCP 9200 | HTTP API mixes queries and admin; inter-node transport is separate |
| Neo4j Bolt | TCP 7687 | HTTP/admin interfaces vary with config |
| Couchbase | Multiple ports per service | Consult the port matrix for your deployment/version |
| Managed NoSQL | Provider endpoint/API | Never assume one fixed port across all VPCs |

**These ports are illustrative examples for building your matrix.** TLS, cluster buses, replication, monitoring, proxies, and versions can alter them.

### 22.1. Never Open 0–65535 "Just So the DB Works"

When deployments need multiple ports, document **each port's purpose, peer nodes, direction, and authority**.

### 22.2. Query Ports Are Not Inherently Read-Only

An application reaching 27017 or 9200 can send administrative commands if its credentials allow them. **Network rules and database RBAC** must work together.

---

## 23. The Connectivity Matrix: A Mandatory Artifact

Example for an internal NoSQL cluster:

| Source Identity/Zone | Destination | Operation | Network Scope | Permission | Owner |
| --- | --- | --- | --- | --- | --- |
| `booking-api` | MongoDB query listener | Read/write bookings | Private application → data | Scoped app role | Booking team |
| `booking-cdc` | MongoDB change stream | Consume committed changes | Private worker → data | Read/change-stream rights | Integration team |
| `mongo-node` | Replica peers | Replication/heartbeat | Data node ↔ data node | Node identity | Data platform |
| `ops-gateway` | DB admin listener | Maintenance | Approved management path | JIT admin role | SRE/DBA |
| `metrics-agent` | Exporter/metrics | Observe | Monitoring subnet | Read-only metrics | Observability |
| `backup-job` | Backup destination | Store encrypted snapshots | Backup egress only | Scoped object write | DR owner |
| `frontend` | MongoDB | None | DENY | None | Security |
| `staging-api` | Production MongoDB | None | DENY | None | Platform |

This is a **design specification**, not an automatically enforced firewall.

### 23.1. Owners and Expiries

Every allow rule must list an owner and review date. Not knowing why a rule exists is a trigger to investigate, not an excuse to widen access further.

### 23.2. Account for Return Traffic, DNS, and Discovery

The matrix must capture real dependencies: DNS resolution, peer discovery, and multiple managed DB endpoints after failover.

---

# Part III — Kubernetes, Containers, and Microservices

## 24. Kubernetes NetworkPolicy: Purpose and Scope

Kubernetes `NetworkPolicy` specifies allowed traffic to and from Pods when **the CNI/network plugin enforces NetworkPolicy**.

It can select:

- Target Pods via `podSelector`.
- Sources via `podSelector`, `namespaceSelector`, or IP blocks.
- Allowed ports and protocols.
- Policy types: `Ingress`, `Egress`.

### 24.1. Crucial Rules

`NetworkPolicy` provides zero protection if the CNI does not enforce it. Pods not selected by any policy allow traffic by default. Policies are **additive allows**: adding a broad policy widens access.

### 24.2. NetworkPolicy Is Not a Full Cloud Firewall

It does not replace VPC security groups, host firewalls, node-management safeguards, cloud IAM, or database authorization. Managed databases outside the cluster require policies at the target network.

---

## 25. Kubernetes: Default Deny Ingress and Egress

Example placed in the `data` namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This selects all Pods in namespace `data` with no allow rules. With an enforcing CNI, selected Pods have **inbound and outbound traffic** restricted per NetworkPolicy semantics.

### 25.1. Side Effects to Watch For

Applying this directly to a running database cluster can sever:

- Replication and heartbeats.
- DNS resolvers.
- KMS/backups.
- Monitoring/logging.
- Operator control loops.
- Kubernetes service discovery.

Treat this as an **educational policy template**, not a command to apply blindly to production.

### 25.2. Add Explicit Allows Flow by Flow

Pair default deny with policies for app traffic, node-to-node replication, and inventoried dependencies. Never fix outages with an allow-all rule.

---

## 26. Kubernetes: Allow Only Booking API to Connect to MongoDB

Assumptions:

- MongoDB Pods run in namespace `data`, labeled `app: mongodb`.
- Booking API Pods run in namespace `app`, labeled `app: booking-api`.
- The CNI enforces NetworkPolicy.
- MongoDB listens for clients on TCP 27017.
- Companion policies exist for replication, DNS, and backups.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-booking-api-to-mongodb
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: mongodb
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: app
          podSelector:
            matchLabels:
              app: booking-api
      ports:
        - protocol: TCP
          port: 27017
```

### 26.1. Why Are Both Selectors Under One `from` Item?

Here, `namespaceSelector` and `podSelector` **must both match** on the same peer (logical AND). That selects only `app=booking-api` Pods inside namespace `app`.

Splitting them into two separate list items turns the condition into **OR**, unintentionally widening allowed sources.

### 26.2. This Covers Only DB Ingress

If Booking API Pods are egress-isolated, you also need an **egress allow rule** from the `app` namespace to the DB per real policy. Never assume DB ingress allow automatically opens app egress.

### 26.3. What This Example Omits

- MongoDB node-to-node replication policy.
- DNS, KMS, backup, and monitoring policies.
- TLS, authentication, and RBAC.
- Governance over pod label trust; anyone allowed to edit pod labels can influence policy matching.
- Checks for `hostNetwork`, NodePorts, ingress proxies, or CNI quirks.

---

## 27. Kubernetes: Application Egress

Assuming the `app` namespace also enforces default-deny egress, allow Booking API to send traffic to MongoDB in namespace `data`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-booking-api-egress-db
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: booking-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: mongodb
      ports:
        - protocol: TCP
          port: 27017
```

### 27.1. DNS Is Not Included Automatically

If the app uses DNS to resolve Services/hosts, add a DNS egress policy targeting the real resolver endpoints (e.g., CoreDNS) with exact namespaces, labels, and ports. Never copy a generic DNS allow snippet without checking where DNS Pods actually run.

### 27.2. Egress to Managed DBs Outside the Cluster

`podSelector` cannot target a managed database outside Kubernetes. Use VPC routes/security groups, CNI egress policies, egress gateways/proxies, or governed IP/CIDR rules supported by your platform.

### 27.3. NAT and Service IPs

NetworkPolicy plugins may evaluate policies before or after NAT differently. Test connectivity **from a real Pod** to the Service and backing endpoints rather than relying on YAML inspection alone.

---

## 28. Kubernetes: Replication and Operators Need Dedicated Paths

A Cassandra or MongoDB StatefulSet does more than answer client queries. Pods may need to:

- Connect to peers for replication and cluster membership.
- Exchange heartbeats and elections.
- Resolve peer DNS via headless Services.
- Receive probes or operator actions.
- Send/receive backup streams.

### 28.1. Never Open Replication Ports to Every App

Replication belongs exclusively between **node identities** in the same cluster or authorized peer clusters. Across AZs/regions, network policies must cover failure-domain routing without opening the entire VPC.

### 28.2. Liveness/Readiness Probes

Probes originate from nodes/kubelets and follow CNI-specific policy behavior. Measure real probe paths before enforcing deny rules instead of assuming probes behave like Pod-to-Pod traffic.

### 28.3. Operator Service Accounts

Kubernetes operators managing clusters require Kubernetes API permissions. NetworkPolicy does not replace Kubernetes API RBAC or the DB admin roles an operator uses.

---

## 29. Service Meshes, Sidecars, and Their Limits

Service meshes can provide:

- Workload identities.
- mTLS between managed services.
- Traffic policies, retries, and observability.
- Proxy-level authorization policies depending on product capabilities.

However:

- Not every binary NoSQL protocol receives HTTP-level mesh support.
- Node-to-node replication may bypass the mesh.
- Sidecars do not automatically secure host-level, JMX, or private management interfaces.
- Policies can be bypassed via non-mesh traffic unless blocked at the network layer.
- Automatic mesh retries can break non-idempotent writes.

### 29.1. Mesh Identity vs. DB Roles

A service authenticated by the mesh as Booking API still needs matching database credentials and roles. mTLS does not turn into collection access rights automatically.

---

## 30. Containers, Local Development, and Docker Ports

In a lab setup, a config like:

```yaml
services:
  mongo:
    image: mongo
    ports:
      - "27017:27017"
```

may publish the container port onto host interfaces depending on Docker/network platform behavior. Never copy this verbatim onto machines reachable from broader networks without understanding host binding semantics.

### 30.1. Local-Only Binding in Labs

Some environments restrict host listeners to loopback:

```yaml
ports:
  - "127.0.0.1:27017:27017"
```

This is a **local development** example; still verify Docker, OS, and network firewall behavior. Binding to host loopback does not mean the container itself has authentication or TLS enabled.

### 30.2. Production

Prefer service-to-service private networking and avoid publishing database ports onto hosts or public networks unnecessarily. Exposure must be governed by network policies and deployment architecture.

### 30.3. Never Treat Docker Network Names as Sole Security Boundaries

Containers sharing a Docker network can reach each other at the network layer. Dedicated service identities, credentials, and permissions remain necessary.

---

# Part IV — NoSQL Engine Specifics

## 31. MongoDB: Data Connections and Administration

MongoDB exposes a client listener used by applications and tools like `mongosh`. Many administrative commands travel over that same protocol listener.

### 31.1. Required Layers

- Appropriate bind interfaces and private networking.
- TLS per policy with certificate validation.
- Authentication enabled and properly managed.
- Separate users/roles for apps, CDC, backups, and DBAs.
- Network allowlists restricted to valid sources.
- Protected replica-set and shard-node links matching topology.
- Auditing and command visibility where supported by product/version.

### 31.2. Closing an "Admin Port" Is Not Enough

When admin commands share the same listener as `find()`, **database RBAC** must prevent app accounts from running `dropDatabase` or altering users.

### 31.3. Change Streams

CDC services need change-stream read access and matching network paths, not full-DB admin rights. Exact privileges depend on deployment, database, and collection watch scope.

### 31.4. MongoDB Sharded Clusters

Sharded deployments include routers, config servers, and shard replica sets with internal traffic. Base firewall rules on the **actual deployment's port matrix and topology**, never applying standalone MongoDB rules to a sharded cluster.

---

## 32. Cassandra: CQL, Inter-Node, and JMX

Cassandra separates traffic by purpose:

- CQL client transport (e.g., TCP 9042 in many setups).
- Node-to-node communication and replication.
- Management/monitoring such as JMX or agents/exporters.
- Backups, repairs, and streaming per topology.

### 32.1. CQL Listeners

Only authorized application clients may reach CQL. Each service holds database identities/roles scoped to needed keyspaces/tables; enable TLS and authentication per policy.

### 32.2. Inter-Node Is Not Client Access

Never open inter-node ports to arbitrary application workloads. Allow and authenticate peers, seed nodes, and DC links, including bootstrap paths for node replacement.

### 32.3. JMX and `nodetool`

Many maintenance tasks use management interfaces or agents. Since those paths hold broad power, allow them only from the management zone with authentication and protected channels. Remote JMX may require multiple sockets/ports; check your exact version.

### 32.4. Multi-DC Considerations

When Cassandra spans datacenters, permit proper inter-node paths between DCs per topology without opening unrestricted access. Test replication, repairs, and failovers before finalizing firewall rollouts.

---

## 33. Redis: Data, Cluster Bus, and Admin Privileges

Basic Redis uses a data listener, while Redis Cluster adds a cluster bus channel between nodes. Exact ports depend on configuration and version.

### 33.1. Never Treat `GET` and `CONFIG` as Equal Risk

Cache-reading apps may need `GET` and selective writes; they must not hold `CONFIG`, `ACL`, `FLUSHALL`, or unneeded cluster management commands.

Redis ACL command and key-pattern policies (where supported) restrict commands and keyspaces per identity.

### 33.2. Protected Mode Does Not Replace Production Security

A helpful default safeguard does not excuse omitting proper bind addresses, TLS, network rules, and authentication/ACLs.

### 33.3. Caches Are Not Public Data by Default

Redis can hold user sessions, tokens, PII, or pricing. Exposing a cache on the network can be just as severe as exposing the primary database.

### 33.4. Replica Reads

If scaling reads via replicas, design client permissions, network routes, and freshness contracts explicitly. Never open the inter-node cluster bus to APIs just because they read replicas.

---

## 34. OpenSearch / Elasticsearch: HTTP APIs and Administration

A search REST endpoint often serves both **queries** and numerous **administrative APIs**.

That imposes two simultaneous requirements:

1. Network rules allow only needed services and management gateways.
2. API-level roles and security policies permit only exact indices and actions.

### 34.1. Search Reader Roles Differ From Cluster Admin

A vehicle-search app only queries permitted indices—it needs no rights to alter cluster settings, snapshot repositories, or delete indices.

### 34.2. Transport Between Search Nodes

Search clusters use dedicated node-to-node transport channels. Permit them solely between topology peers; never expose them to public edges.

### 34.3. Dashboard UIs

OpenSearch Dashboards, Kibana, or similar tools expose queries, logs, and topology. Enforce SSO, MFA, RBAC, restricted network access, and auditing—never assume "read-only dashboards" are harmless.

### 34.4. Snapshot Repositories

Snapshot/export permissions can push entire indices to object storage. Control destinations, IAM, encryption, and restore rights tightly.

---

## 35. DynamoDB and Managed NoSQL: Service Endpoints Are Not Enough

With managed NoSQL services, traffic flows through provider APIs rather than self-managed TCP listeners on VMs.

### 35.1. Core Layers

- Private service endpoints/routes where supported by the provider.
- IAM / workload identities.
- Resource policies or service-specific permissions.
- TLS for API transport.
- Access logging and auditing.
- Application network egress policies.
- Separate KMS, encryption, and backup privileges.

### 35.2. Private Service Endpoints Do Not Replace IAM

Requests over a private route carrying overly broad credentials remain dangerous. Conversely, tight IAM does not make unrestricted outbound egress safe.

### 35.3. IAM Resource Restrictions

An app reading one table/index needs no rights to list or delete every table in the account. Scope effective rights to exact resources, actions, and provider-supported condition keys.

### 35.4. Exports and Backups

An identity permitted to export an entire table poses far higher exfiltration risk than one reading individual items. Restrict destination buckets, encryption keys, and copy targets.

---

## 36. Neo4j, Couchbase, and Other NoSQL Engines

Not all NoSQL engines share the same topology:

- Neo4j exposes Bolt/client endpoints plus admin/cluster channels varying by edition and topology.
- Couchbase splits services (data, query, index, search, analytics, eventing, management), producing a richer port matrix.
- Managed graph, search, and document databases separate control planes and data planes per cloud provider.
- Embedded/local stores may expose no network listeners, making host, process, and file permissions paramount.

### 36.1. Universal Approach

Never force one fixed port list onto every engine. Instead, determine:

1. Which network interfaces are listening?
2. What are the client/query APIs?
3. Which channels handle node replication and coordination?
4. What are the admin, metrics, and backup endpoints?
5. How do those APIs enforce authentication and roles?
6. Which extra paths are needed during failover or upgrades?

---

# Part V — Backups, Monitoring, Secrets, and Egress

## 37. Backups Are a Privileged Data Path

A backup job can read **the entire database**, including records the Booking API is forbidden to see. Backup paths therefore need dedicated policies.

### 37.1. Protect at Least Four Points

- The backup job's identity.
- Network source and destination.
- Storage buckets/repositories and write/read/delete rights.
- Encryption keys and decryption permissions.

### 37.2. Never Run Backups Using App Credentials

An app account only reads/writes orders; backup services often need distinct snapshot permissions. Separating roles limits blast radius if an app secret leaks.

### 37.3. Protect Backups Against Attacker Deletion

Immutable or retention-locked backups and isolated permissions mitigate ransomware depending on the platform. Network segmentation alone cannot stop an attacker holding cloud control-plane permissions.

### 37.4. Restores Are Riskier Than Reading Backups

Restores can overwrite live data. Require approvals, JIT privileges, isolated test targets, runbooks, and auditing.

---

## 38. Monitoring, Exporters, and Log Pipelines

Observability needs diagnostic visibility without authority to alter database state.

### 38.1. Pull vs. Push

- **Pull metrics:** collectors connect to exporters; allow ingress from collectors to exporters.
- **Push logs/metrics:** agents connect to ingestion services; allow egress from nodes/agents.

Never open both directions "just in case" when operating one model.

### 38.2. Read-Only Credentials

If an exporter must query the database, grant read-only/monitoring roles. Never reuse superuser accounts for deployment convenience.

### 38.3. Logs Can Contain Secrets

Query logs, slow logs, and audit logs can hold parameters, IDs, and network addresses. Restrict readers, redact sensitive fields, and enforce retention.

### 38.4. Monitoring Must Not Become a Backdoor Admin Channel

If an agent can execute arbitrary commands, it belongs to the management risk tier regardless of being labeled "monitoring."

---

## 39. Secrets Management and Credential Rotation

Secrets stored in environment variables, config files, or Kubernetes Secrets still demand strict read controls and rotation plans.

### 39.1. Core Principles

- Never hardcode passwords or tokens in Git.
- Isolate credentials by environment and service.
- Use short-lived credentials or workload identities where supported.
- Never share DB admin credentials with runtime applications.
- Rotate with zero or minimal downtime.
- Restrict secrets access via IAM/RBAC and network controls.
- Never log connection strings containing passwords.

### 39.2. Paths to Secret Stores Are Dependencies Too

If an app needs KMS or a secrets manager at startup, default-deny egress must permit **exact endpoints and identities**. Define clearly whether temporary secret-store outages use cached credentials or fail closed.

### 39.3. Rotation Must Account for Connection Pools

A Java service with long-lived connection pools may keep using old credentials until connections recycle. Test rolling rotation and revocation against your driver and engine.

---

## 40. Egress Controls and Preventing Data Exfiltration

A workload authorized to read a database while free to reach the open Internet becomes an exfiltration vector if compromised.

Defensive layers:

- Default-deny egress, allowing only purposeful destinations.
- Private endpoints for approved cloud services.
- Object storage resource policies constraining destinations.
- Policy-enforced DNS/HTTP egress proxies.
- DLP and data classification where available.
- Network flow auditing and byte-volume anomaly detection.
- Minimal service identities.
- Rate and concurrency caps on bulk exports.

### 40.1. NAT Gateways Are Not Destination Controls

A NAT gateway enabling outbound traffic does not verify which domain or bucket an app sends data to. Enforce explicit destination policies.

### 40.2. Limits of DNS Allowlists

Domain names alone suffer from DNS changes, shared hosting, redirects, and IP reuse. For sensitive data, combine identities, private service endpoints, and destination policies.

### 40.3. Never Pull Production Data Into Personal Debug Tools

Admin sessions should export data only under approved workflows. Avoid copying raw dumps into laptops, chats, or uncontrolled ticket systems.

---

## 41. Securing Node-to-Node Replication Channels

Replication keeps systems available and durable while carrying highly sensitive payloads.

### 41.1. What to Control

- Allow only known cluster peers to connect.
- Enforce mutual authentication / inter-node TLS where supported and required.
- Provision proper paths across racks, AZs, and regions.
- Lock down exact version-specific ports and protocols.
- Manage node identities, certificates, and rotation.
- Monitor network latency, packet loss, and bandwidth.
- Follow controlled path-opening procedures during node replacement, bootstrapping, and repair.

### 41.2. Avoid Overly Narrow Rules That Break Failover

An allowlist naming only the current leader's IP locks out followers upon promotion or replacement nodes. Design for the **valid peer set across failure scenarios**.

### 41.3. Avoid Overly Broad Rules for Failover

The fix is not opening inter-node ports to the whole VPC or Internet. Use identity groups, private subnet groups, or automation updating policies with topology.

---

## 42. Managing Administrative Endpoints Across Their Lifecycle

Admin endpoints evolve with:

- Database upgrades.
- Cluster topology changes.
- Node replacements.
- TLS and certificate rotations.
- Kubernetes operator upgrades.
- Managed cloud maintenance.
- Network migrations.
- Disaster recovery activations.

### 42.1. Automated Inventory

Maintain an inventory tracking:

```text
service / environment
endpoint / hostname
resolved IP or service identity
listener port and protocol
purpose
allowed sources
authentication and role
owner
last reviewed
expiration or change ticket
```

### 42.2. Shadow Endpoints

A sidecar or operator can spin up a metrics, exporter, or debug listener missing from architecture diagrams. Inspect live listening sockets at runtime.

### 42.3. IPv6 and Secondary Interfaces

Inventory IPv4, IPv6, loopback, `hostNetwork`, load balancers, and private/public network interfaces.

---

# Part VI — Java Code, IaC, and Network Path Testing

## 43. Java: Connecting to MongoDB Over TLS with Protected Endpoints

Example using the MongoDB Java Sync Driver, assuming deployment authentication, a valid certificate chain, and a **private endpoint** URI supplied via secrets/config management:

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

public final class PrivateMongoConnection {
    public static MongoClient createClient() {
        String uri = System.getenv("BOOKINGS_MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Missing database connection configuration"
            );
        }

        ConnectionString connectionString =
            new ConnectionString(uri);

        MongoClientSettings settings =
            MongoClientSettings.builder()
                .applyConnectionString(connectionString)
                .applyToSslSettings(ssl -> ssl.enabled(true))
                .build();

        return MongoClients.create(settings);
    }
}
```

### 43.1. This Example Is Not a Complete Production Setup

- The URI must point to a valid hostname/private endpoint.
- Never log or print URIs containing credentials.
- Truststores and certificate validation must be properly configured.
- Configure database authentication and the app's role.
- Never create/close a new `MongoClient` per request; manage lifecycle via DI/application scope.
- Configure timeouts, pool bounds, driver monitoring, and retry policies.
- TLS does not stop app accounts from reading out-of-scope collections: RBAC is still mandatory.

### 43.2. Never Use Application Code to Patch Overexposed Networks

A Java driver connecting to the right hostname does not stop attackers or rogue processes from hitting a public listener. Firewalls and security groups belong to infrastructure, not an `if` statement in a repository.

---

## 44. Java: Separating Application and Administrative Connection Profiles

Never share one URI or identity across every operational role:

```text
Application:
  identity: booking-api
  target: private bookings data endpoint
  allowed: read/write scoped collections
  denied: user admin, cluster config, drop

CDC worker:
  identity: booking-cdc
  target: private change-stream endpoint
  allowed: read/CDC scope
  denied: cluster config, data deletion

DB operator:
  identity: operator via JIT access
  target: management path
  allowed: approved maintenance actions
  denied by default: all else
```

### 44.1. Constrain Both Roles and Network Paths

Even if an app identity accidentally receives excessive rights, its network path should not reach dedicated management endpoints where architecture permits separation.

### 44.2. Shared Listeners Still Require Separate Roles

When an engine multiplexes data and admin commands on one port, the network layer cannot distinguish commands. Enforce database RBAC and command/audit controls.

---

## 45. Infrastructure-as-Code: Turning Matrices Into Governed Policies

Sound workflow:

1. Manage network rules in IaC/GitOps.
2. Tag every rule with owner, ticket, purpose, and environment.
3. Run CI policy linters catching anti-patterns.
4. Require security/platform owner reviews for admin or public routes.
5. Execute positive and negative connectivity tests.
6. Use canaries and rollbacks on production changes.
7. Continuously detect drift between live rules and IaC.

### 45.1. Anti-Patterns to Catch Early

- Public ingress `0.0.0.0/0` or `::/0` to DB/admin ports.
- App subnets allowed to reach unneeded management ports.
- Staging/dev sources permitted to reach production data.
- Monitoring credentials holding admin rights.
- Security group rules with overly broad port ranges.
- Unjustified outbound allow-all on workloads reading sensitive data.
- Shared database accounts across multiple services.
- Unenforced NetworkPolicies or overly broad label selectors.
- Plaintext connections caused by disabled TLS verification.

### 45.2. Do Not Treat One Policy Test as Exhaustive Proof

A single `curl` timeout proves only one source/path at one instant. Review topology and coverage across multiple sources, IP families, and failure states.

---

## 46. Inspecting Listeners and Network Paths

In authorized environments, diagnostic tools help verify live state:

```bash
# Inspect TCP listeners on a Linux host:
ss -lnt

# Verify DNS resolution from the app host/pod itself:
getent hosts bookings-db.internal

# Check TCP reachability to an allowed hostname/port:
nc -vz bookings-db.internal 27017
```

These commands are **observational examples**; exact output depends on OS and installed tools. They do not verify authentication, TLS, or RBAC.

### 46.1. Positive Test

From `booking-api`, connect cleanly to the right private DB listener and run an **authorized** operation.

### 46.2. Negative Test

From `frontend` or an unauthorized test pod, connections must be blocked at the expected layer. Never use production credentials in unsafe tests.

### 46.3. TLS Test

Verify server identity and certificate validation using the exact driver/client setup. An open TCP socket proves only port reachability.

### 46.4. Admin Test

Approved operators reach admin paths via the JIT gateway; application identities cannot invoke admin commands. Once the JIT window expires, retries must fail.

---

## 47. Testing Kubernetes NetworkPolicy Properly

A policy test matrix might include:

| Source | Destination | Expected | Purpose |
| --- | --- | --- | --- |
| Booking API Pod | MongoDB data port | ALLOW | Valid queries |
| Frontend Pod | MongoDB data port | DENY | Block lateral access |
| Reporting Pod | MongoDB data port | DENY unless approved | Least privilege |
| MongoDB peer | MongoDB replication port | ALLOW | Cluster health |
| Arbitrary Pod | Replication port | DENY | Isolate inter-node traffic |
| Metrics collector | Metrics endpoint | ALLOW | Observability |
| Arbitrary Pod | Metrics endpoint | DENY | Protect metadata |
| JIT admin session | Management path | ALLOW within window | Operations |
| Expired admin session | Management path | DENY | Time-bound access |
| Staging workload | Production DB | DENY | Environment isolation |

### 47.1. Test Both Services and Direct Pod IPs

Depending on your connectivity model, test both Service routing and any direct pod/host paths. CNIs and NAT may handle them differently.

### 47.2. Test During Node Failover

Switch leaders, reschedule pods across nodes, restart nodes, rotate endpoints, and verify replication and health. Network rules must cover legitimate members without opening wildly.

### 47.3. Test DNS and Node-Level Paths

Test DNS, KMS, backups, and kubelet/operator dependencies; avoid policies that pass a quick `GET` test yet prevent nodes from joining the cluster.

---

## 48. Test Firewalls and IAM in Both Directions

A flow may pass DB ingress yet fail app egress, or vice versa. Never inspect only destination rules.

### 48.1. Matrix-Based Positive/Negative Testing

For every rule:

- Expected sources connect cleanly.
- Unexpected sources cannot connect.
- Right app identities authenticate.
- Unauthorized roles cannot run admin commands.
- Invalid TLS certificates are rejected.
- Denied attempts emit audit/flow signals where appropriate.

### 48.2. Never Confuse Timeouts with Explicit Denials

`Connection timeout` can reflect firewalls, routes, DNS, down services, or packet loss. Use logs, traces, and firewall counters to pinpoint the exact blocking layer. `Connection refused` and auth failures also mean different things.

### 48.3. Never Run Data-Destroying Negative Tests

To verify RBAC, pick a **non-destructive administrative operation** or a safe authorization check. Never run `DROP` in production hoping it gets denied.

---

# Part VII — Deployment, Incidents, and Resilience

## 49. Safe Rule-Change Rollout Procedure

A faulty security group or NetworkPolicy update can cost a database its quorum or trigger mass API timeouts.

Recommended flow:

1. Inventory existing traffic and legitimate dependencies.
2. Author the target connectivity matrix.
3. Replicate topology in staging/lab.
4. Execute positive and negative connectivity tests.
5. Canary on a small group of workloads/nodes where possible.
6. Monitor connection errors, auth failures, replication lag, and p99.
7. Prepare a tested rollback.
8. Roll out zone by zone / node by node, verifying at each step.
9. Record policy owner, approval, and review date.
10. Post-change, rescan exposed listeners and drift.

### 49.1. Policy Rollout Ordering

Enabling deny before deploying required allow rules isolates the database. Deploy allowlists with canaries first, then activate default deny on a tested schedule—without leaving an unnecessarily wide transitional window.

### 49.2. Keep Out-of-Band Recovery Paths

If a firewall rule accidentally severs management access, keep an approved out-of-band/control-plane recovery path. Never depend solely on one SSH session that could drop.

---

## 50. Failover, Node Replacement, and Rolling Upgrades

Rules pinning only current cluster IPs can block newly added nodes or promoted replicas.

### 50.1. Scenarios to Test

- Replica failover.
- Leader/primary switchover.
- Rolling restarts/upgrades.
- Node replacement and bootstrapping.
- Shard moves/resharding.
- Restoring backups to another environment.
- DR region activation.
- Secret and certificate rotation.
- DNS endpoint changes.

### 50.2. Temporary Access Still Needs Governance

If bootstrapping needs a short-lived connection path, use automation/JIT with strict expiry. Never open a wide CIDR and forget to close it.

### 50.3. Health Checks Do Not Tell the Whole Story

A cluster can report `healthy` while backups, repairs, CDC, or metrics silently fail under a new policy. Monitor every dependency individually.

---

## 51. Multi-Region and Disaster Recovery

A DR topology typically spans Production Region A, Secondary Region B, and backup stores.

Specify:

- Replication/backup paths A → B.
- Identities and encryption across regions.
- DNS and routing cutovers.
- Firewalls and private endpoints in DR.
- KMS keys and decryption grants.
- Admin access paths if Region A fails.
- Data residency and compliance rules.
- Bandwidth and capacity for catch-up.
- RPO/RTO testing.

### 51.1. DR Policies Must Not Create Standing Shortcuts

An account or network tunnel left wide open between regions "just in case" expands blast radius. Enforce explicit access matched to required flows.

### 51.2. Test Real Restores

Succeeding at backups does not prove you can restore into a firewall-hardened DR zone. Run drills in authorized environments to verify networking, credentials, and recovery order.

---

## 52. Incident: Exposed Database Endpoint Discovered

Suppose monitoring detects a MongoDB/Redis listener reachable from an unintended source.

### Phase A — Verify and Contain

1. Identify resource, listener, environment, and owner.
2. Locate the rule, route, or load balancer causing exposure.
3. Assess potentially affected data, credentials, and privileges.
4. Restrict access using approved policies without breaking replication.
5. Preserve logs and network flow records for investigation.

### Phase B — Assess Impact

6. Review authentication and audit attempts for anomalies.
7. Check for account, role, or configuration changes.
8. Evaluate possible data reads/exports and backup repository access.
9. Identify credentials and certificates requiring rotation or revocation.
10. Check other workloads sharing the same network path.

### Phase C — Recover

11. Restore private-only routes and minimal ingress/egress allowlists.
12. Rotate secrets and revoke sessions per runbook.
13. Test applications, replication, backups, and monitoring.
14. Update the incident report, policy-as-code, and detection rules.

### 52.1. Never Just "Close the Port and Move On"

If credentials leaked and the attacker holds another entry path, closing one port is insufficient. Audit identities, secrets, logs, and potentially accessed data.

---

## 53. Incident: App Cannot Connect After a Policy Change

Symptoms:

```text
Java API error: connection timeout
MongoDB nodes: healthy
Change: new default-deny egress policy
```

Triage steps:

1. From the app pod/host, verify DNS resolution.
2. Verify exact target IP, hostname, and port.
3. Inspect routes and source egress policies.
4. Inspect DB ingress / security groups.
5. Trace load balancer / service NAT paths.
6. Check firewall flow logs or CNI metrics.
7. Check TLS/auth once TCP connects.
8. Cross-check failed source identity against the connectivity matrix.
9. Apply a rollback or targeted fix—never allow-all.
10. Retest apps, replication, and backups.

### 53.1. Classify Failure Symptoms

| Symptom | Likely Cause Category |
| --- | --- |
| DNS lookup failure | Resolver, DNS egress, zone config |
| TCP timeout | Firewall drop, routing, service down, packet loss |
| Connection refused | Listener closed, host policy rejection |
| TLS handshake failure | Cert chain/hostname/protocol, proxy mismatch |
| Authentication failed | Credentials or auth mechanism |
| Authorization denied | DB IAM/RBAC/ACL |
| Post-connect query timeout | Database overload, query cost, or replica lag |

A single error rarely identifies the root cause alone; collect evidence at the right layer.

---

## 54. Network Observability and Alerting for NoSQL

| Indicator | Question |
| --- | --- |
| Public exposure findings | Is any DB or admin listener exposed publicly? |
| Allowed connection attempts | Who connects and to which destinations? |
| Denied flow counts | Are rogue connections probing, or is an app misblocked? |
| Unusual egress destinations | Are workloads reaching unexpected external hosts? |
| TLS handshake failures | Are cert rotations, hostnames, or protocols failing? |
| Database auth failures | Credential errors or brute-force attempts? |
| Admin access events | Who, when, under which approval, and which actions? |
| Credential age/revocation status | Are secrets lingering too long? |
| Replica connectivity/lag | Are node-to-node links degraded? |
| CDC/backup/metrics lag | Did policies block non-data-plane flows? |
| Network RTT and retransmits | Are network faults inflating p99? |
| Firewall/NetworkPolicy drift | Do live rules diverge from IaC? |
| Production-to-staging connection attempts | Are environment boundaries crossed? |
| Large outbound data transfers | Potential data exfiltration or bulk export? |

### 54.1. Logs Must Aid Investigation Without Leaking Data

Never record raw connection strings, passwords, tokens, or private customer data in flow logs or traces. Protect audit logs with strict access controls and retention.

### 54.2. Alert by Risk Severity

A failed connection from staging to prod signals config drift; a public admin listener or anomalous bulk export is high risk. Avoid paging on-call as high severity for every minor deny or teams will suffer alert fatigue.

---

# Part VIII — Design Scenarios and Trade-Offs

## 55. Scenario: Java Booking API and MongoDB

Requirements:

- Java API runs across three AZs.
- Dedicated MongoDB replica set in private data subnets.
- Booking API reads/writes `bookings`.
- CDC worker watches changes.
- SREs administer via approval.
- Backup job sends snapshots to separate storage.

### 55.1. Proposed Policy

1. Internet reaches only the API gateway.
2. App SG/identity reaches only the valid MongoDB query listener.
3. MongoDB ingress accepts only app, CDC, approved admin sources, and replica peers on respective channels.
4. Replica links enforce node identities and encryption.
5. App role lacks user admin, drop, and cluster reconfig permissions.
6. CDC identity holds capture rights only within its scope.
7. SREs connect through a JIT management gateway.
8. Backups use dedicated destinations and permissions.
9. Monitoring is read-only.
10. Zero unrestricted routes from staging or laptops to the data subnet.
11. Test failovers, credential rotations, and DR.
12. Alert on public exposure and policy drift.

### 55.2. Read-Your-Writes Does Not Come From Networking

Even with private TLS connections, configure MongoDB read concern, read preference, and write concern to match business guarantees. Network security never guarantees data consistency.

---

## 56. Scenario: Multi-Datacenter Cassandra

Assumptions:

```text
DC1: three Cassandra nodes
DC2: three Cassandra nodes
Java API in DC1
Backup and operations isolated
```

A sound firewall plan specifies:

- Java API CQL connections permitted to valid contact points.
- Node-to-node traffic within and between DCs per topology.
- Seed discovery, repair, bootstrap, and streaming paths.
- Separate management/JMX access.
- TLS, authentication, and database roles.
- Dedicated monitoring and backup paths.
- API failover and cross-DC routing if DC1 goes down.

### 56.1. Never Open All Inter-Node Traffic to Every App

Replicas need peer links; apps need only CQL. Applications have zero reason to reach JMX or maintenance endpoints.

### 56.2. Never Pin CQL Rules Too Narrowly to One Node

Drivers discover and connect to additional nodes; policies must match topology and driver load balancing, not just one initial contact point.

---

## 57. Scenario: Multi-Tenant Redis Cluster Cache

Redis is shared across multiple Java services. Risks include:

- App A reading or overwriting App B's keys.
- An app holding `FLUSHALL` privileges.
- A hot key saturating a primary shard.
- Exposed cluster bus ports.
- Dev/staging accessing production Redis.
- Redis exporters leaking key names or topology.

### 57.1. Design Approach

- Split clusters when strong isolation is required.
- Use workload identities and Redis ACLs with command/key-pattern scopes where appropriate.
- Restrict network ingress to approved app services.
- Restrict cluster bus solely to peers.
- Enforce TLS and credentials per policy.
- Never expose public Redis endpoints.
- Apply rate limits, quotas, client pooling, and anti-stampede controls.
- Consider Redis read replicas or L1 caches for hot keys per freshness contracts.
- Never cache secrets or PII without protections matching the source.

### 57.2. Prefixes Do Not Isolate Tenants by Themselves

`tenant-a:key` is merely a naming convention. If a client can read every key, prefixes protect nothing. Pair ACLs/service isolation with application authorization.

---

## 58. Common Misconceptions

### 58.1. "Putting the Database in a Private Subnet Is Enough"

No. Other internal workloads can still connect; allowlists, identities, and DB authorization remain necessary.

### 58.2. "With a VPN, Every Admin Is Safe"

VPNs only establish network tunnels; they do not replace MFA, JIT, RBAC, and auditing.

### 58.3. "With TLS, Strangers Cannot Read Anything"

TLS protects transit, yet attackers with leaked credentials or anonymous listeners can still read data.

### 58.4. "Closing Admin Ports Stops All Admin Commands"

Many DBs accept admin commands on the main query/data listener. Enforce database permissions.

### 58.5. "Default-Deny Egress Does Not Affect Databases"

It can break replication, DNS, KMS, backups, metrics, or control-plane dependencies.

### 58.6. "Allowing DB Ingress Automatically Opens App Egress"

Not when apps enforce egress isolation; both sides must permit the flow.

### 58.7. "Having NetworkPolicy YAML Means the CNI Enforces It"

No. Verify the network plugin and test live traffic.

### 58.8. "Namespaces Are Default Security Boundaries"

Namespaces organize resources; they do not block Pod-to-Pod traffic automatically. Add policies and permissions.

### 58.9. "Allowing the Right Namespace Is Enough"

If every Pod in that namespace gains access, unrelated helper apps can reach the DB. Scope to pod/workload identities and govern label permissions.

### 58.10. "`ipBlock` Is Always Stable for Managed Services"

Managed endpoints change IPs; use DNS/service endpoints. IP-based policies need automated updates and testing.

### 58.11. "Blocking IPv4 Automatically Blocks IPv6"

No. Listeners, routes, and rules can differ across IP families.

### 58.12. "One NoSQL Port Always Serves One Purpose"

No. Queries and admin commands often share a listener.

### 58.13. "Replicas Only Need to Reach the Current Leader"

Failovers and node replacements change leaders and peers. Design topology-aware policies.

### 58.14. "A Bastion With a Shared Admin Password Is Safe Enough"

No. Require individual identities, MFA, JIT, least privilege, and auditing.

### 58.15. "Metrics Endpoints Need No Auth"

They can expose topology, versions, and sensitive metadata.

### 58.16. "Backups Are Read-Only So They Are Low Risk"

Backups can exfiltrate whole datasets, and restores can overwrite live sources.

### 58.17. "Source IP Is Strong Enough Identity"

NAT, proxies, shared nodes, and IP reuse prevent IPs from uniquely identifying actors. Pair with workload/user identities.

### 58.18. "Admin Tools Work Only From Corporate Laptops"

Insufficient if a laptop is compromised or access stays permanent. Use identity-aware gateways and JIT.

### 58.19. "Control Planes Need No Protection If Data Ports Are Private"

Cloud APIs can delete clusters, alter ACLs, export data, or reopen network rules.

### 58.20. "One Passing Policy Test Means All Environments Are Good"

Tests must cover staging/prod, IPv4/IPv6, AZs, failovers, replacements, and negative cases.

### 58.21. "Just Add Temporary Firewall Rules to Stop Timeouts"

Unowned rules without expiries widen attack surface permanently; fix against a verified matrix.

### 58.22. "Subnet Migrations Don't Affect Clusters"

Changing routes, IPs, or DNS affects replication, read preferences, certificates, backups, and monitoring.

### 58.23. "Logging Every Admin Command Has Zero Risk"

Logs can capture credentials or PII; enforce redaction and reader restrictions.

### 58.24. "One Admin Account in CI/CD Simplifies Everything"

It gives pipelines sweeping power, magnifying blast radius if secrets or builds are compromised.

### 58.25. "Caches Don't Hold Critical Data"

Caches hold PII, sessions, inventory/pricing, and tokens; protect them proportionally.

### 58.26. "No Public IP Means Zero Exfiltration Risk"

Workloads may reach outbound Internet/NAT, proxies, or object storage. Enforce egress and destination controls.

### 58.27. "Failover Has Nothing to Do With Network Policies"

Broken policies stop new replicas from joining, apps from reaching new leaders, or backups/CDC from resuming.

### 58.28. "Blocking External Scanners Stops Lateral Movement"

Compromised internal workloads can still probe DBs across flat internal networks.

### 58.29. "Private Endpoints Replace All IAM Rights"

They narrow network paths, not API or resource authorization.

### 58.30. "Security Groups Need No Drift Monitoring"

Manual emergency rules persist outside IaC; detect and reconcile them continuously.

---

## 59. Hands-On Exercises

### Exercise 1 — Identifying Planes

List the data, replication, management, observability, backup, and control-plane paths of a three-replica MongoDB cluster with a Java API.

**Hint:** Never collapse query traffic and node-to-node heartbeats into one rule.

### Exercise 2 — Private Subnets

A MongoDB node sits in a private subnet, yet its security group allows every workload in the VPC to connect.

**Question:** Is this sufficient least privilege?

**Hint:** No. Require explicit source identities/security groups and database RBAC.

### Exercise 3 — Admin Commands Sharing a Port

Both Booking API and DBAs connect to MongoDB TCP 27017.

**Question:** How do you prevent the API from running admin commands?

**Hint:** Database roles and identity/action policies; route admin work through a JIT gateway.

### Exercise 4 — Internal Networks

A compromised `reporting` pod shares a namespace with `booking-api`.

**Question:** Does relying solely on namespaces stop `reporting` from reaching the DB?

**Hint:** No. Use CNI-enforced NetworkPolicy/microsegmentation and distinct identities.

### Exercise 5 — Default Deny

You apply deny ingress + egress in the `data` namespace. The Cassandra cluster loses quorum.

**Question:** Which allow paths are missing?

**Hint:** Inter-node/replication/heartbeats, DNS, and cluster dependencies.

### Exercise 6 — Kubernetes Selectors

Why does placing `namespaceSelector` and `podSelector` under the same `from` peer behave differently from two separate peer items?

**Hint:** Same peer is AND; separate list items combine as OR.

### Exercise 7 — Egress

Booking API is allowed on MongoDB ingress, yet queries time out after enabling deny egress in the `app` namespace.

**Question:** What should you investigate?

**Hint:** App egress rules, DNS/routing, and DB ingress simultaneously.

### Exercise 8 — IPv6

A firewall blocks `0.0.0.0/0` to the DB, while the host runs an IPv6 listener.

**Question:** What exposure remains?

**Hint:** IPv6 exposure via `::/0`, AAAA records, and dual-stack sockets if policies omit IPv6.

### Exercise 9 — TLS

An app enables TLS yet disables hostname and certificate validation for convenience.

**Question:** Why does it fail server authentication goals?

**Hint:** Encrypting without verifying the peer leaves server identity unproven.

### Exercise 10 — mTLS

Two workloads hold valid certificates, yet one workload is forbidden from reading the billing database.

**Question:** Does mTLS stop it automatically?

**Hint:** No. You need identity mapping plus DB authorization and network scoping.

### Exercise 11 — VPNs

An SRE connects to the VPN and uses a shared root DB password.

**Question:** Which controls are missing?

**Hint:** Individual identities, MFA, JIT, RBAC, rotation, and auditing.

### Exercise 12 — Bastions

A bastion can SSH to every production subnet and stores long-lived credentials.

**Question:** What is the concentration risk?

**Hint:** Compromising the bastion exposes many systems; narrow scope and credential lifetimes.

### Exercise 13 — Redis Cluster

Booking API only needs `GET/SET`, yet can reach the cluster bus and run `FLUSHALL`.

**Question:** How should you fix the design?

**Hint:** Restrict network to data endpoints, enforce Redis ACL command/key scopes, and limit cluster bus to peers.

### Exercise 14 — Cassandra JMX

A monitoring tool uses JMX with full admin privileges from any office IP.

**Question:** How should you adjust it?

**Hint:** Read-only exporters/metrics, management gateways, source restrictions, and authentication.

### Exercise 15 — Managed NoSQL

A DynamoDB app uses a private service endpoint while its IAM role allows deleting tables.

**Question:** Is the private endpoint enough protection?

**Hint:** No; IAM least privilege is an independent layer.

### Exercise 16 — Data Egress

A service can read all of MongoDB and reach the open Internet without limits.

**Question:** Does inbound segmentation alone stop data exfiltration?

**Hint:** No. Add egress/destination controls, scoped identities, and auditing.

### Exercise 17 — DNS

An application resolves `bookings-db.internal` to a public IP after a DNS change.

**Question:** Which evidence must you check?

**Hint:** DNS A/AAAA records, split-horizon configs, private endpoint routes, TLS hostnames, and firewall flows.

### Exercise 18 — Metrics

An exporter exposes collection names, host topology, and errors without authentication.

**Question:** Why is this an attack surface?

**Hint:** Metadata aids reconnaissance and can leak sensitive details; restrict scrapers.

### Exercise 19 — Backups

A backup worker can write to any bucket in the cloud account.

**Question:** How do you apply least privilege?

**Hint:** Restrict to approved destinations, KMS keys, encryption, logging, and drop unneeded delete permissions.

### Exercise 20 — Failover

A firewall lets the app reach only the current primary's IP.

**Question:** What happens if a follower becomes primary at another address?

**Hint:** The app loses connectivity; policies must follow topology, DNS, and service identities.

### Exercise 21 — Node Replacement

A Cassandra cluster adds a new node that fails to join.

**Question:** Which network checks are needed?

**Hint:** Peer routing, inter-node ports, DNS, cert identities, and bootstrap/streaming paths.

### Exercise 22 — Admin JIT

Describe a 30-minute emergency privilege grant that revokes automatically.

**Hint:** MFA, approval, named target, scoped role, expiry, session audit, and break-glass governance.

### Exercise 23 — Network Tests

`nc -vz db.internal 27017` succeeds.

**Question:** What does this prove and what does it not prove?

**Hint:** Proves TCP reachability; does not prove TLS, authentication, RBAC, or query correctness.

### Exercise 24 — NetworkPolicy Enforcement

A deny-all YAML was applied, yet `frontend` still reaches MongoDB.

**Question:** What are the possible causes?

**Hint:** Unenforcing CNI, policy not selecting the Pod, another additive allow policy, `hostNetwork`, or an alternate network path.

### Exercise 25 — IaC Drift

An engineer adds a temporary public ingress rule and forgets to remove it.

**Question:** What organizational and technical controls prevent this?

**Hint:** Drift detection, automatic expiry, explicit owners, approvals, and public-exposure alerts.

### Exercise 26 — Search Management

A Java app only calls the OpenSearch Query API, yet its account can edit cluster settings and delete indices.

**Question:** What must be separated?

**Hint:** App search role vs. admin role, private management paths, and auditing.

### Exercise 27 — Credential Revocation

A DB credential leaked while its network port remains private.

**Question:** What actions are required beyond keeping the firewall up?

**Hint:** Rotate/revoke the identity, review logs, sessions, authorization, lateral paths, and data access.

### Exercise 28 — Egress and Backup Recovery

After enabling deny egress, queries still succeed while backups fail.

**Question:** Why didn't application health checks catch this?

**Hint:** Backup destinations and secret stores are separate dependency paths from data queries.

### Exercise 29 — Comprehensive Scenario

A Java system runs MongoDB, Redis, and OpenSearch in Kubernetes, Cassandra on separate VMs, and cloud backups. Write a **connectivity matrix** covering:

1. All source workloads.
2. Data, replication, management, metrics, and backup destinations.
3. Network paths and ports/protocols per deployment.
4. Identities and permissions.
5. Default deny + specific allows.
6. DNS, IPv4, and IPv6 considerations.
7. Failover and DR cases.
8. Positive and negative connectivity tests.
9. Owners, reviews, and expiries.
10. Audits and alerts.

**Hint:** The matrix must tell operators "who may reach where to do what," not just list port numbers.

### Exercise 30 — Capstone Security Design

You own a vehicle-rental platform with a Booking API, Payment API, Search API, MongoDB bookings, Redis cache, OpenSearch, and a backup service. It runs multi-AZ with an isolated staging environment and on-call SREs.

Design an architecture covering:

1. Trust-zone diagram.
2. Table of data, replication, management, and control-plane endpoints.
3. Private routing and sources/destinations of ingress/egress rules.
4. K8s NetworkPolicy, cloud firewalls, and host-level controls.
5. Database RBAC/ACLs per service.
6. TLS/mTLS, certificate lifecycles, and secret rotation.
7. JIT admin access, MFA, break-glass, and auditing.
8. Backup/restore isolation and KMS permissions.
9. Egress and destination restrictions against exfiltration.
10. DNS, IPv6, proxies/NAT, and dependency inventory.
11. Failover, bootstrapping, rolling upgrades, and DR drills.
12. Incident response for public exposure or credential leaks.
13. CI/IaC policy tests and drift monitoring.
14. Positive/negative access test matrix.
15. Expected outcomes for SLOs, data security, and business correctness.

**Hint:** A diagram saying "database in private subnet" is not enough. Prove that legitimate users, apps, nodes, and operators all traverse **the exact right paths**, while unauthorized sources are blocked across multiple independent layers.

---

## 60. NoSQL Network Segmentation Checklist

### A. Inventory and Classification

1. All query/data listeners identified.
2. Inter-node/replication endpoints listed.
3. Admin, JMX, HTTP, CLI, metrics, and debug interfaces listed.
4. Cloud/Kubernetes control-plane dependencies listed.
5. Backup/restore and KMS/secrets store paths listed.
6. Every endpoint carries an owner, sensitivity, hostname/IP/port, and purpose.

### B. Network Boundaries

7. No NoSQL data or admin listener exposed publicly without exceptional need and approved design.
8. VPCs, subnets, and private endpoints aligned with architecture.
9. Default deny ingress/egress with explicit allows per approved flow.
10. Security groups, ACLs, and host firewalls configured intentionally.
11. Dev/staging/production, tenants, and management zones isolated.
12. IPv4, IPv6, and DNS routing verified.
13. Peer nodes, failover, backups, and monitoring granted required paths.
14. Admin and replication ports kept closed to application workloads.
15. CNI-enforced NetworkPolicies verified with live traffic tests.
16. Egress controls and destination restrictions enforced for sensitive data.

### C. Identity and Permissions

17. TLS certificate and hostname verification active.
18. Inter-node/mTLS configured where supported and required.
19. Database authentication enabled; zero anonymous access outside policy.
20. App, CDC, metrics, backup, and admin use distinct identities and roles.
21. Application identities lack drop, admin, and config rights.
22. Admins use MFA, JIT, JEA, and session auditing.
23. Break-glass protected and audited.
24. Credentials/secrets never hardcoded and governed by rotation plans.
25. Cloud IAM/control-plane rights separated from data-plane rights.

### D. Deployment and Operations

26. Connectivity matrix reviewed and managed via IaC/GitOps.
27. Drift detection and public-exposure alerts active.
28. Positive/negative access tests run across sources and destinations.
29. Live listeners verified, not just diagrams.
30. Canaries and rollbacks prepared for firewall/NetworkPolicy edits.
31. Replica promotion, node replacement, and rolling upgrades tested.
32. DR/restore drills exercised over real network and IAM paths.
33. Firewall denies and TLS/auth/admin events logged per policy.
34. Replication, CDC, backups, and metrics monitored post-change.
35. Quotas, rate limits, and egress monitoring guard against misuse.
36. Incident response runbooks cover credential leaks and exposed endpoints.

### Quick Decision Table

| Situation | Core Defensive Layers | Do Not Forget |
| --- | --- | --- |
| Java app querying NoSQL | Private routing + SG/NetworkPolicy + TLS + app DB role | Tenant scope and query permissions |
| Replica set / cluster DB | Peer allowlists + inter-node auth | Failover and node replacement |
| DBA emergency action | JIT access gateway + MFA + audit | Time-limited roles and break-glass |
| MongoDB sharing query/admin port | Database RBAC + source network restrictions | Never rely on ports alone |
| Cassandra with JMX/nodetool | Management-zone only + auth | Never open remote JMX to whole VPC |
| Redis Cluster bus ports | Peer-only internal networking | Apps need only client endpoints |
| OpenSearch REST admin APIs | Index/action RBAC + private endpoints | Search users lack cluster-admin |
| DynamoDB via private endpoint | IAM least privilege + endpoint policies where supported | Private paths do not replace IAM |
| K8s Pods to DB | Default deny + exact allow ingress/egress | CNI enforcement, DNS, replication |
| Backups / exports | Backup identity, destination, and KMS policies | Exfiltration and restore risks |
| Metrics / debug | Scoped scraping + read-only roles | Metadata/PII in logs |
| Multi-region DR | Private routes, certs, IAM, failover tests | Data residency, RPO/RTO |
| Public listener found | Contain + assess + rotate + audit | Never just close the port |
| App timeout after firewall edit | DNS → route → egress → ingress → TLS → auth | Never fix with allow-all |
| IaC rule drift | Detect, reconcile, owner, expiry | Manual edits expand attack surface |

**Conclusion:** Network security for NoSQL does not stop at "putting the database in a private subnet." Clearly separate **data, replication, management, control, monitoring, and backup planes**; restrict **both ingress and egress** to genuinely needed flows; and use **TLS, workload identities, database RBAC, and IAM** to govern operations sharing a listener. Administrative paths demand **MFA, JIT, least privilege, auditing, and incident recovery readiness**. NetworkPolicies, security groups, private endpoints, and VPNs are individual layers—never complete guarantees on their own. A secure design must be **tested from both allowed and denied sources**, keep working across **replica failovers, node replacements, secret rotations, and DR**, and stay governed by **connectivity matrices, IaC, and drift monitoring** so policies never erode into "everything reaches everything."
