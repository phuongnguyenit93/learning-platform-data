# Network Segmentation

## Learning Objectives

After this lesson, you will be able to:

- Explain **network segmentation** and its role in restricting access paths, reducing attack surface, and limiting **blast radius** when a component is compromised.
- Distinguish **network zones, subnets, VLANs, routing, firewalls, security groups, network ACLs, Kubernetes NetworkPolicy, service mesh, and application authorization**; understand what traffic each layer controls.
- Build a segmentation model based on **trust boundaries, data flows, workload identities, sensitivity levels, and threat scenarios**, rather than splitting networks merely by org chart.
- Design **default deny, least connectivity, ingress/egress controls, and east-west segmentation** rules for Java/Spring Boot systems on cloud or Kubernetes infrastructure.
- Evaluate secondary access paths such as DNS, management planes, node/host networks, load balancers, observability, backups, and remote support.
- Write security requirements, test cases, and **Claim – Argument – Evidence** to verify that segmentation design is actually enforced in configurations and at runtime.
- Organize change workflows, rule reviews, exception handling, drift detection, and continuous segmentation effectiveness measurement.

## 1. What is Network Segmentation?

**Network segmentation** is the practice of dividing network infrastructure into zones or resource groups with distinct trust boundaries and **controlling which traffic is permitted to cross between zones** according to business needs and risk. Its goal is to eliminate unnecessary connectivity, prevent a compromised component from freely reaching other components, and establish control points that can be monitored, tested, and audited.

For example, a learning platform includes a web frontend, an API, a database, a grade-export worker, and an administrative system. If all components sit on one flat network able to connect freely, compromising a web server can open a path straight to the database or admin systems. With segmentation, the frontend reaches the API only on approved ports; the API reaches the database only on the required DB port; the worker reaches only the queue and object storage needed for its job; and infrastructure administration flows over a dedicated management path with strong authentication and auditing.

Network segmentation is **not merely creating subnets or VLANs**. A subnet may still allow every host to talk freely; a firewall may carry overly broad rules; a Kubernetes cluster may fail to enforce `NetworkPolicy` if the CNI lacks support; a service mesh may authenticate service-to-service calls without blocking lower-layer network flows. The value of segmentation comes from **boundary modeling, specific policies, actual enforcement, and evidence that out-of-policy traffic is blocked**.

In the **SECURITY_SECURITY_ASSURANCE** module, segmentation is a security control evaluated across the chain:

```text
Assets and trust boundaries
  → Threat scenarios and required communications
  → Network zones and allowed flows
  → Firewall / routing / workload policy
  → Positive and negative connectivity tests
  → Runtime logs, rule review and drift detection
  → Findings, remediation and residual risk
```

### 1.1. How does segmentation reduce risk?

- **Limits lateral movement:** a compromised host cannot freely scan and connect to every workload.
- **Protects critical assets:** databases, secrets services, backups, and management planes accept connections only from approved sources.
- **Reduces blast radius:** an incident on the frontend does not inherently yield direct access to databases or control planes.
- **Creates control boundaries:** traffic crossing zone borders can be filtered, logged, alerted, and reviewed.
- **Supports compliance and assurance:** demonstrates which access paths are allowed and why they exist.
- **Reduces operational mistakes:** unnecessary connections are removed, lowering the chance of misrouted or accidental access.

Segmentation does not guarantee a system cannot be compromised. An attacker who compromises a workload permitted to reach the database can still abuse that permitted connection; thus **identity, authorization, encryption, secure configuration, monitoring, and response** remain necessary.

## 2. Terminology and Control Layers

| Concept | Role | Example |
| --- | --- | --- |
| **Network zone** | Group of systems sharing similar trust levels, purpose, and communication rules. | Public edge, application, data, management, monitoring. |
| **Subnet** | IP address partitioning and routing scope. | Dedicated subnet for private application workloads. |
| **VLAN** | Separates Layer 2 Ethernet broadcast domains. | Admin workstation VLAN vs. server VLAN. |
| **Routing** | Determines paths between networks. | Route table allowing app subnet to database subnet via controlled path. |
| **Firewall** | Filters traffic by address, protocol, port, state, and sometimes application. | Allowing only API subnet to reach DB on approved TCP port. |
| **Network ACL** | Filters traffic at subnet/network boundaries per platform capabilities. | Ingress/egress rules for a subnet. |
| **Security group** | Rule set bound to network interfaces/resources in cloud models. | API security group accepts HTTPS only from load balancer. |
| **Kubernetes NetworkPolicy** | Restricts Pod ingress/egress by selectors and ports. | Only API Pods may reach database Pods on app port. |
| **Service mesh policy** | Controls service-to-service identity and protocols at app/proxy layer. | Only the API service identity may call the grades service. |
| **Application authorization** | Controls which users/services may perform which business actions on which resources. | Instructors view grades only for assigned classes. |

These mechanisms work together, yet **do not replace one another**. A firewall can allow the API to reach the database, but cannot tell which instructor may view which learner. Spring Security can block unauthorized users, yet cannot stop a compromised container from opening outbound connections to unknown endpoints.

### 2.1. North-south and east-west traffic

- **North-south traffic:** traffic entering the environment from outside or leaving to external destinations. Examples: learners accessing the frontend, API calling an email service, worker sending data to a partner.
- **East-west traffic:** traffic between workloads inside the environment. Examples: API calling the database, microservice calling another service, worker reading a queue.

Many architectures focus firewalls on the Internet edge while leaving **east-west traffic overly permissive**. Once an attacker compromises one internal workload, unrestricted internal paths facilitate lateral movement. Inspect both directions as well as **both ingress and egress** for each zone.

### 2.2. Segmentation vs. total isolation

Segmentation permits **defined and approved flows** to cross boundaries; total isolation would block all communication. A database needs API connections to serve business needs, so you cannot simply isolate networks and break valid traffic. Good design specifies:

- Which sources may connect?
- Which destinations may be reached?
- Which protocols/ports are required?
- What is the business purpose and flow owner?
- Are workload authentication, encryption, and extra authorization required?
- Which rules need logging, review, or automatic expiration?

## 3. Designing Zones from Assets and Trust Boundaries

### 3.1. Example learning platform architecture

Suppose a system consists of:

- **Public edge:** CDN, WAF, and load balancers receiving Internet traffic.
- **Application zone:** frontend backend/APIs and business services.
- **Data zone:** databases, caches, and message brokers holding learner data.
- **Worker/integration zone:** export workers, notification workers, and partner connectors.
- **Management zone:** CI/CD controllers, bastions or admin gateways, KMS and infrastructure administration.
- **Monitoring zone:** log collectors, metrics, tracing, and security monitoring.

A reference model:

```mermaid
flowchart TB
    Internet["Internet / Users"]
    subgraph EDGE["Public edge zone"]
      WAF["WAF / Load balancer"]
    end
    subgraph APP["Application zone"]
      API["Learning API"]
      AUTH["Identity / authorization service"]
    end
    subgraph DATA["Data zone"]
      DB[("Academic database")]
      CACHE[("Cache / Queue")]
    end
    subgraph WORK["Worker and integration zone"]
      EXPORT["Export worker"]
      NOTIFY["Notification worker"]
      EXT["Approved external endpoints"]
    end
    subgraph MGMT["Management zone"]
      CI["CI/CD"]
      ADMIN["Admin access gateway"]
    end
    subgraph OBS["Monitoring zone"]
      LOG["Log / SIEM"]
    end
    Internet -->|"HTTPS only"| WAF
    WAF -->|"Approved API route"| API
    API -->|"Required data port"| DB
    API -->|"Queue access"| CACHE
    CACHE --> EXPORT
    CACHE --> NOTIFY
    EXPORT -->|"Scoped object access"| EXT
    NOTIFY -->|"Approved notification API"| EXT
    CI -.->|"Deployment path"| API
    ADMIN -.->|"Privileged, audited path"| DB
    API -.-> LOG
    EXPORT -.-> LOG
```

This is a logical diagram, not a real cloud configuration. **Dashed paths** must also be controlled and verified; management and logging are never trusted merely for sitting inside the internal network.

### 3.2. Zone by risk, not solely by machine type

A zone should be derived from:

1. **Asset sensitivity:** public content, personal information, gradebooks, identity-proofing documents, secrets.
2. **Role and responsibility:** APIs handling user requests, workers running batch jobs, management plane altering infrastructure.
3. **Trust level and threats:** Internet-facing components carry larger attack surfaces than restricted internal workloads.
4. **Communication requirements:** source, destination, port, protocol, direction, and when connectivity is needed.
5. **Enforcement capability:** subnets, firewalls, security groups, NetworkPolicies, host firewalls, or service meshes.
6. **Observability:** flow logs, alerts, owners, reviews, and deviation handling.

Do not create a separate zone for every single Pod if management overhead outweighs the benefit; equally, do not lump databases, CI/CD, public APIs, and backups into one giant zone just to reduce rule count. **Boundaries must reflect differences in trust and compromise consequences.**

### 3.3. Network flow matrix

Before writing firewall rules, build a **flow matrix**:

| Source | Destination | Protocol/port | Purpose | Illustrative decision |
| --- | --- | --- | --- | --- |
| Internet | WAF/load balancer | TCP 443 | User HTTPS access | Allow per edge policy, rate limit, and WAF. |
| WAF/load balancer | Learning API | TCP 8443 | Forward requests to API | Allow from specific edge sources. |
| Learning API | Academic DB | TCP 5432 | Business reads/writes | Allow from approved API workload identity/network group. |
| Learning API | Queue | TCP 5671 or platform port | Enqueue jobs | Allow per broker endpoint and TLS. |
| Export worker | Object storage | HTTPS 443 | Read/write job objects | Allow to approved storage endpoint with narrow IAM scope. |
| Export worker | Academic DB | Not by default | Only if architecture requires direct reads | Prefer via service/data access boundary; if needed, require justification and scope. |
| CI/CD | Workload management API | Platform port | Deploy releases | Only from managed runners/identities. |
| Admin gateway | Database/cluster management | Required admin port | Controlled maintenance | JIT, MFA, approval, and session audit. |
| Workloads | Log collector | Approved endpoint/port | Send audit/telemetry | Egress allowlist, payload minimization. |
| Any workload | Arbitrary Internet | Any | No approved purpose | Deny by default; exceptions require owner and expiry. |

Ports in this table are **common examples** and must be verified against actual deployment configs. Never open a port merely because “the app usually uses it”; check protocol, TLS, source/destination, and specific endpoints.

## 4. Default Deny and Least Connectivity

### 4.1. Default deny

**Default deny** means traffic lacking an explicit allow rule is rejected. This reduces the risk of a new workload automatically gaining network access to all other components.

A foundational policy may state:

- Block inter-zone traffic by default.
- Open only flows with an owner, purpose, and specific source/destination.
- Restrict workload ingress, including traffic from internal subnets.
- Restrict egress to the Internet and sensitive cloud services.
- Prohibit broad `0.0.0.0/0` or `::/0` rules on administrative ports without an approved design.
- Temporary rules must have expiry, an accountable owner, and a review schedule.

**Default deny must be verified at the actual enforcement point.** Creating a `NetworkPolicy` when the CNI does not enforce it leaves YAML manifests in place while failing to block packets. If another route or security group on a subnet permits traffic, flows can still slip through.

### 4.2. Least connectivity

**Least connectivity** parallels least privilege for communication paths: allow only necessary sources, destinations, protocols, and directions. A sound rule specifies:

- Specific source (subnet, security group, workload selector, or identity).
- Specific destination.
- Required protocol and port.
- Direction: ingress, egress, or both.
- Purpose, owner, ticket/decision, and environment.
- Expiration or review trigger.
- Logging/monitoring and rule verification method.

Avoid rules such as:

```text
ALLOW  10.0.0.0/8  ->  10.0.0.0/8  ANY
ALLOW  0.0.0.0/0  ->  DATABASE   TCP/5432
ALLOW  ALL_WORKLOADS -> INTERNET ANY
```

These rules open scopes far wider than needed. If a service genuinely needs multiple destinations, identify them via managed destination groups, service tags, proxies, or endpoint catalogs and review periodically.

### 4.3. Both ingress and egress require control

- **Ingress:** who may connect into the workload? For instance, the database accepts connections only from the API service group.
- **Egress:** where may the workload connect outbound? For instance, the export worker calls only approved queue, KMS, and object storage endpoints.

Egress is frequently overlooked, yet it is a primary path for attackers to **exfiltrate data**, download payloads, contact command-and-control servers, or abuse cloud metadata services. Check DNS, proxies, IPv6, direct IPs, service endpoints, host networks, and non-HTTP protocols.

## 5. Segmentation Implementation Layers

### 5.1. Physical and virtual networks

**Physical segmentation** uses switches, routers, VLANs, firewalls, and dedicated hardware. **Virtual/cloud segmentation** uses subnets, route tables, security groups, network ACLs, firewall services, VPC/VNet peering, and private endpoints.

| Mechanism | Suitability | Points to verify |
| --- | --- | --- |
| VLAN/subnet | Separates network domains and addressing. | Inter-VLAN/subnet routing, trunking, route propagation, and router/firewall rules. |
| Firewall | Enforcement at zone or application boundaries. | Rule order, stateful/stateless behavior, shadow rules, logging, and failover. |
| Security group | Attaches policies to network interfaces/resources. | Effective ingress/egress rules, group references, edit permissions, and platform inheritance. |
| Network ACL | Filters at subnet boundaries per cloud capabilities. | Stateful/stateless behavior, rule order, ephemeral ports, and return traffic paths. |
| Private/service endpoint | Access cloud services over controlled private paths. | DNS resolution, endpoint policy, routes, and IAM permissions still require verification. |
| Host firewall | Filters connections on individual machines/VMs. | Actual config per node, drift, process bindings, and central management. |

**A separate subnet does not create a security boundary** if routes and firewalls permit all traffic. Likewise, never assume a private IP is trustworthy; a compromised internal workload can attack peer services.

### 5.2. Cloud security groups and network policies

A cloud design may enforce:

- Only the load balancer is public; APIs and databases have no public IPs.
- API security group accepts traffic only from the load balancer security group.
- Database security group accepts traffic only from the API group on the required port.
- Worker group may reach only approved queue/storage/KMS endpoints.
- Management plane accepts connections only from managed admin gateways/runners.
- Internet egress routes through controlled proxies/NAT; metadata endpoints and admin services are restricted.

Security group naming and semantics vary by platform. Inspect **effective network policy** on live resources, rather than relying solely on a single IaC file or console screenshot.

## 6. Kubernetes NetworkPolicy and Microsegmentation

### 6.1. Why apply policies at the workload tier?

In Kubernetes, Pods share a cluster network and can communicate freely unless blocked by policy. **Kubernetes NetworkPolicy** selects Pods by label and restricts ingress/egress by namespace, Pod selector, IP block, and port per API/CNI capabilities.

Microsegmentation enforces finer boundaries, typically by workload or service identity, aiming to restrict **Pod-to-Pod** connections by function. However, standard `NetworkPolicy` operates at the network layer; it does not authenticate business users or inspect HTTP request contents.

### 6.2. Example default deny in a namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all Pods in the namespace and declares both ingress and egress. With a `NetworkPolicy`-capable CNI, it establishes a **default-deny** baseline for those traffic types; explicit allow policies must be added for DNS and legitimate business flows. Actual behavior must be verified against the cluster’s CNI, version, and configuration.

### 6.3. Allowing only the API to reach the database

The next example assumes the database runs in the same namespace with label `app: academic-db`, the API has label `app: learning-api`, and the DB listens on TCP 5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-academic-db
  namespace: learning-prod
spec:
  podSelector:
    matchLabels:
      app: academic-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: learning-api
      ports:
        - protocol: TCP
          port: 5432
```

This policy allows ingress to database Pods from selected API Pods. **It does not guarantee only the genuine API can connect** if an attacker can create Pods bearing that label or modify workloads/policies. Pair with Kubernetes RBAC restricting Pod creation/modification, admission controls, namespace boundaries, workload identities, and database authentication.

### 6.4. Restricting export worker egress

An egress policy can restrict the worker to call only DNS and an internal queue selected by Pod selector:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: export-worker-egress
  namespace: learning-prod
spec:
  podSelector:
    matchLabels:
      app: grade-export-worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-system
          podSelector:
            matchLabels:
              app: approved-queue
      ports:
        - protocol: TCP
          port: 5671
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

This is an illustrative example; DNS and queue labels must match the real cluster. **Standard `NetworkPolicy` cannot always filter by domain/FQDN**, and the policy above does not permit the worker to reach an external object storage endpoint. For cloud storage, you may need private endpoints, egress gateways/firewalls, capable CNIs, or allowlisting proxies.

### 6.5. Limitations that must be verified

- Does the CNI/network plugin actually enforce `NetworkPolicy`? Behavior varies across environments and modes.
- Policies apply to the **Pod network**, while traffic using `hostNetwork`, nodes, control planes, or special paths may fall outside their scope.
- Blocking DNS can break workloads; leaving DNS wide open can enable exfiltration via DNS tunneling.
- Label-based selectors are trustworthy only if RBAC/admission control who may apply labels.
- `NetworkPolicy` allow rules are additive across matching policies; another broad allow policy can open extra traffic.
- Traffic to external services, LoadBalancers, NodePorts, ingress controllers, and metadata services requires separate verification.
- `NetworkPolicy` does not replace mTLS, service identity, authorization, or database credentials.

## 7. Service Mesh and Zero Trust

### 7.1. What does a service mesh add?

A service mesh can provide mTLS, workload identity, authorization policies, telemetry, and traffic management across services. This helps east-west traffic, especially when many microservices must verify **which service calls which service**.

However, a service mesh may miss:

- Traffic bypassing sidecars/proxies or workloads not onboarded.
- Node-to-node, host networking, control-plane traffic, or external services.
- Network-layer flows outside mesh-managed service-to-service calls.
- Access to databases/object storage if outside the mesh.
- User/resource-level authorization when policies check only service identity.

### 7.2. Zero Trust does not mean dropping segmentation

**Zero Trust** mandates never trusting an entity or workload merely because it sits inside the internal network. Access decisions must depend on identity, state, context, resource, and policy. Segmentation narrows network paths; identity-aware policies and application authorization govern deeper access.

A system can layer:

1. **Network layer:** subnets/firewalls/`NetworkPolicy` restrict connectivity paths.
2. **Workload identity:** mTLS or workload credentials verify the calling service.
3. **Service policy:** permits the service identity to call specific APIs.
4. **Application authorization:** checks whether the user has permission for the specific class/learner.
5. **Data layer:** DB roles, row-level security, or storage IAM enforce final boundaries.

Do not deploy a service mesh and delete firewalls/`NetworkPolicy` if other trust boundaries still need protection.

## 8. Segmenting the Management Plane and Administrative Paths

The management plane holds immense power: deploying code, changing firewalls, administering clusters, accessing KMS, modifying databases, or reading secrets. If the administrative path is compromised, an attacker can dismantle the segmentation controls themselves.

### 8.1. Design principles

- Never expose SSH, RDP, Kubernetes APIs, or database admin interfaces broadly to the Internet.
- Use **admin gateways/bastions** or managed access methods with strong authentication and auditing.
- Restrict sources, duration, identities, and resources; apply JIT/JEA or ephemeral access where platform capabilities allow.
- Separate CI/CD runners from production workloads; permit runners to reach only necessary deploy endpoints.
- Restrict who may edit firewalls/security groups/`NetworkPolicy` and who approves changes.
- Protect KMS/HSM, secrets managers, and backup management in separate zones/privileges.
- Monitor changes to rules, route tables, security groups, cluster RBAC, and admission policies.

### 8.2. Do not overlook monitoring and backup zones

Monitoring must ingest telemetry from workloads, yet that does not mean every workload should send **arbitrary payloads** to any endpoint. Open flows only to required collectors, minimize sensitive data in logs, and protect sinks.

Backup/restore is also a sensitive network flow: backup sources, destinations, service identities, ports, regions, read/delete privileges, and recovery paths must be segmented. Backup accounts should not simultaneously hold permissions to wipe all copies without compensating controls.

## 9. Java/Spring Boot: Application Architecture Must Support Segmentation

### 9.1. Distinguishing network policy and application policy

A Spring Boot API listens on port 8443. Network policies can restrict **which sources may open a TCP connection** to the Pod. Once a request reaches the application, Spring Security must authenticate and authorize by endpoint/resource.

Example:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfiguration {}

@Service
class GradeService {
    private final GradeRepository grades;

    GradeService(GradeRepository grades) {
        this.grades = grades;
    }

    @PreAuthorize("@courseAccess.canRead(authentication, #courseId)")
    public List<GradeView> getGrades(long courseId) {
        return grades.findViewsByCourseId(courseId);
    }
}
```

`courseAccess` is an illustrative policy bean that must verify the instructor–course relationship, tenant, and action against a trusted source. The snippet illustrates **application authorization**; it creates no firewall rules, restricts no Pod egress, and does not replace database IAM.

### 9.2. Separating connections by workload

Do not share a single service account or credential set across the API, export worker, and CI/CD when their duties differ. A clean design:

- The API reaches only the database and queue required for requests.
- The export worker consumes only assigned jobs, reads scoped datasets, and writes objects to approved buckets/prefixes.
- The notification worker calls only the notification provider.
- The CI/CD runner reaches only the required Kubernetes deployment API or registry.
- The monitoring agent ships telemetry only to the collector and holds no permissions to read gradebooks.

Service accounts and network source identities must be managed separately. **Plain IP allowlists** can fall short when workloads share nodes or NAT; combine workload identity, mTLS, or platform security groups for stronger assurance.

### 9.3. Testing application and network separately

Application integration tests can verify endpoints and business permissions:

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanReadGrades() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void unassignedTeacherCannotReadGrades() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isForbidden());
    }
}
```

Fixtures must ensure `teacher-a` is assigned to course 42 while `teacher-b` is not. Tests must traverse real Spring Security filters/method security; a bare `403` can stem from routing, CSRF, or misconfigured test setup.

However, **MockMvc does not prove network segmentation**. To test networking, run tests from real network sources/workloads:

- API Pods can connect to the database endpoint on the required port.
- Non-API Pods cannot connect to the database.
- The export worker can connect only to required queue/storage/KMS endpoints.
- Workloads cannot open outbound connections to unapproved destinations.
- Admin APIs are reachable only via permitted management paths.
- DNS, IPv4/IPv6, load balancers, and node-level paths are evaluated.

Network tests must run in authorized environments during approved change windows without disrupting production. Results must bind to **cluster/region, policy version, source Pod identity, and timestamp**.

## 10. IaC, Deployment, and Policy Lifecycle

### 10.1. Managing segmentation as code

Firewall rules, security groups, route tables, Kubernetes `NetworkPolicy`, and service mesh policies should be versioned, reviewed, and tested. Each change needs:

1. Flow request with owner, purpose, source/destination, port/protocol, and duration.
2. Threat/risk review, particularly when opening inbound/egress, management, or data zones.
3. Independent review of IaC/policy changes commensurate with risk.
4. Static checks flagging overly broad rules, public admin ports, `0.0.0.0/0`, `::/0`, wildcards, or ownerless rules.
5. Staged environment deployment with a rollback plan.
6. Runtime verification reconciling effective rules against approved policy.
7. Rule cleanup when a service retires or the business need ends.

### 10.2. Rules should not live forever

A temporary rule created for a migration can turn into a permanent opening if left without expiration. Each rule should record:

- ID, owner, purpose, and ticket/approval.
- Source, destination, protocol, port, and direction.
- Environment, start date, expiry, or review trigger.
- Logging/monitoring and verification tests.
- Status: active, temporary, expired, revoked, or exception.

**Comments in IaC files do not prove an owner remains accountable.** Run periodic reconciliations of live rules, detect orphaned rules, and require justified renewals.

### 10.3. Rule ordering and effective configuration

Policies may contain overlapping allows and denies; outcomes depend on ordering, statefulness, and platform semantics. Check:

- Which rule evaluates first?
- Are there implicit allows or default behaviors?
- Does another policy add permissions?
- How do security groups reference one another?
- Which Pods does a `NetworkPolicy` select after label changes?
- Have new rules propagated across all zones/nodes?
- Can rollback restore prior policy without accidentally opening paths?

Reviewing YAML/IaC files is necessary but insufficient; verify **effective policies and real packet paths**.

## 11. Verifying Segmentation: Design and Operating Effectiveness

### 11.1. Design effectiveness

Questions:

- Do zones reflect trust boundaries and data classifications?
- Does every flow have a business owner and justification?
- Do databases, secrets, management, backups, and monitoring have proper boundaries?
- Are both ingress and egress evaluated?
- Is default deny defined alongside legitimate allow paths?
- Are bypass paths such as nodes, `hostNetwork`, IPv6, load balancers, and external services addressed?

Evidence: architecture diagrams, asset inventory, flow matrix, threat model, approved network standards, firewall design, and review records.

### 11.2. Implementation effectiveness

Questions:

- Are IaC/policies deployed at the right version?
- Are cloud security groups, route tables, firewalls, CNI, and service mesh configured accordingly?
- Are workload selectors/labels and namespaces protected?
- Are public endpoints, management access, and egress rules properly scoped?
- Are permissions to modify network policies restricted?

Evidence: IaC commits/builds, deployment records, effective rule exports, cloud config snapshots, cluster policy inventories, and IAM/RBAC.

### 11.3. Operating effectiveness

Questions:

- Do legitimate connections operate reliably?
- Is out-of-policy traffic genuinely denied?
- Are rule drift and anomalous connections detected?
- Do owners review temporary and unused rules?
- Can incident response isolate a zone/workload without breaking recovery?

Evidence: positive/negative connectivity tests, firewall/flow logs, network telemetry, alert drills, rule reviews, change history, and incident exercises.

### 11.4. Testing against a matrix

| Source | Destination | Positive test | Negative test |
| --- | --- | --- | --- |
| WAF/load balancer | API | HTTPS to permitted route succeeds. | Direct connection from Internet to Pod/private IP blocked. |
| API workload | Database | TCP to required DB endpoint/port succeeds with valid DB auth. | Connection to admin ports or other DBs blocked. |
| Unrelated Pod | Database | No valid business flow. | Connection denied with appropriate evidence. |
| Export worker | Queue/storage | Approved endpoints succeed. | Unapproved Internet/endpoints blocked. |
| Application workload | Management API | No direct access needed. | Connection blocked; only approved runner/admin paths allowed. |
| Admin gateway | Management target | Access with JIT/approval succeeds. | Unapproved sources/users blocked. |
| Workload | Monitoring collector | Sends telemetry per allowed schema. | Sending to unknown sinks or out-of-policy payloads restricted/detected. |

Test results must specify **actual source, destination, protocol/port, timestamp, policy version, and observation method**. A timeout alone does not prove a firewall blocked traffic; it could be DNS failure, a down service, or misrouting. Pair positive controls with firewall/flow logs to confirm the cause.

### 11.5. Segmentation verification loop

```mermaid
flowchart TD
    A["Inventory assets and trust boundaries"]
    B["Approve required source-destination flows"]
    C["Implement default-deny and allow policies"]
    D["Deploy to firewall, cloud and cluster"]
    E["Positive connectivity tests"]
    F["Negative connectivity and bypass tests"]
    G["Correlate effective rules and flow logs"]
    H{"Coverage and enforcement verified?"}
    I["Record PASS in defined scope"]
    J["Finding: block, drift or insufficient evidence"]
    K["Remediate and repeat targeted tests"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No| J --> K --> D
```

This loop separates **declared configuration**, **deployed configuration**, and **actual packet behavior**. Without a flow inventory or negative tests from out-of-scope sources, you cannot claim full coverage.

## 12. Threat Modeling and Bypass Paths

### 12.1. Threat scenarios

| Threat ID | Scenario | Impact | Controls/verification |
| --- | --- | --- | --- |
| `SEG-01` | Web/API compromised and attacker moves laterally to database. | Read/modify learner data, gradebooks. | App/data zone boundary, DB ingress allowlist, negative connectivity test. |
| `SEG-02` | Export worker compromised and exfiltrates data to C2/external endpoint. | Exfiltration, malware download. | Egress deny/allowlist, workload identity, flow monitoring, and egress test. |
| `SEG-03` | `ANY-ANY` rule added temporarily and forgotten. | Long-term attack surface expansion. | Approval/expiry, IaC checks, orphaned rule review. |
| `SEG-04` | Pod spoofs API label to match `NetworkPolicy`. | Bypasses workload segmentation. | Kubernetes RBAC, admission policy, signed/declarative deployment, runtime identity. |
| `SEG-05` | Attacker uses IPv6 or `hostNetwork` to bypass IPv4/Pod policies. | Out-of-scope connectivity. | Check dual-stack/host networking, node firewalls, and runtime tests. |
| `SEG-06` | Management plane accessed via public endpoint or compromised runner. | Alter policies, deploy malware, steal secrets. | Dedicated management zone, JIT/MFA, runner isolation, audit. |
| `SEG-07` | DNS/metadata endpoint becomes an exfiltration or credential-theft channel. | Data/cloud credential leakage. | DNS egress control, metadata protections, resolver logs, and tests. |
| `SEG-08` | Firewall/`NetworkPolicy` declared but CNI/provider fails to enforce. | False sense of segmentation. | Capability validation, effective runtime policy, and packet-level tests. |
| `SEG-09` | Observability agent holds overly broad connectivity/read permissions. | Sensitive log exposure or pivot point. | Monitoring zone, scoped credentials, payload minimization, and access review. |
| `SEG-10` | Peering/VPN route opens new path between environments. | Dev/staging reaches production. | Route inventory, environment separation, network path test, and change approval. |

### 12.2. Frequently overlooked paths

- **DNS:** resolvers, DNS over HTTPS, DNS tunneling, wildcard records, and split-horizon.
- **IPv6:** policies cover IPv4 only while workloads carry IPv6 addresses or dual-stack routes.
- **Cloud metadata service:** workloads querying metadata endpoints to steal credentials if unprotected.
- **HostNetwork/host ports:** Pods sharing the node’s network namespace or opening host ports.
- **NodePort/LoadBalancer/Ingress:** entry paths differing from Pod-to-Pod policies.
- **VPN/peering/transit gateways:** connecting environments/organizations outside the primary diagram.
- **CI/CD and artifact registries:** runners holding broad permissions or direct management-plane connectivity.
- **Backup/restore:** backup workloads reaching data planes and cross-zone storage.
- **Support/monitoring agents:** operational tools introducing privileged network paths.
- **External dependencies:** email, analytics, telemetry, package repositories, and KMS endpoints.

A network diagram shows only paths the architecture team already knows; assurance must reconcile against **routing, cloud resources, flow logs, runtime discovery, and live service lists**.

## 13. Control Statements and Evidence

### 13.1. Verifiable control statements

| Control ID | Control statement | Verification |
| --- | --- | --- |
| `SEG-NET-01` | Production zones enforce default deny and open only approved flows with explicit source/destination/port. | Effective firewall/SG/ACL review and positive/negative connectivity tests. |
| `SEG-DATA-02` | Database and secrets endpoints accept connections only from approved workload/management identities. | DB ingress tests, IAM, source networks, and flow logs. |
| `SEG-EGR-03` | Workloads egress only to required endpoints; anomalous outbound traffic is blocked or alerted per policy. | Egress policy, proxy/firewall logs, denied connection tests. |
| `SEG-K8S-04` | Namespace/workload segmentation is enforced by a `NetworkPolicy`-capable CNI and unauthorized Pods cannot alter labels/policies. | CNI capability, policy inventory, RBAC/admission review, runtime tests. |
| `SEG-MGMT-05` | Management plane is accessible only via authenticated, restricted, and audited administrative paths. | External reachability tests, JIT/MFA/session logs, IAM review. |
| `SEG-CHG-06` | Network rules carry owner, purpose, approval, expiry/review trigger, and are reconciled with runtime. | IaC review, rule inventory, orphan/expired rule report. |
| `SEG-OBS-07` | Monitoring/backup flows are appropriately scoped and privileged without creating uncontrolled bypass paths. | Flow matrix, service identity, backup/telemetry connectivity tests. |

### 13.2. Network flow record

A flow record can follow this structure:

```yaml
flow_id: "FLOW-API-TO-ACADEMIC-DB"
environment: "production"
source:
  zone: "application"
  workload: "learning-api"
  identity_ref: "<trusted-workload-identity>"
destination:
  zone: "data"
  resource: "academic-db"
  identity_or_resource_ref: "<managed-db-resource>"
network:
  direction: "egress-from-api-and-ingress-to-db"
  protocol: "TCP"
  port: 5432
purpose: "Read and write authorized learning records"
data_classification: "CONFIDENTIAL"
owner_role: "learning-service-owner"
approval_ref: "<approved-flow-decision>"
enforcement:
  - "cloud-security-group"
  - "kubernetes-network-policy"
  - "database-authentication"
verification:
  allowed_flow_test: "<actual-positive-test>"
  denied_flow_test: "<actual-negative-test>"
  runtime_policy_ref: "<actual-effective-policy-snapshot>"
assurance:
  status: "INSUFFICIENT_EVIDENCE"
  last_reviewed: "<verified-review-time>"
  findings: []
reassess_on:
  - "Workload identity or port change"
  - "New database endpoint or network route"
  - "Environment, CNI or cloud policy change"
```

This is an **illustrative template**, not a deployed or approved flow. Evidence references must point to real artifacts with source, timestamp, environment, and scope; never place passwords, tokens, private keys, or learner data into this record.

### 13.3. Claim – Argument – Evidence

**Claim:** “Within the inventoried production scope of the learning platform, application workloads can connect only to database, queue, storage, and management endpoints needed for approved tasks; out-of-policy connections from unrelated workloads and egress to unapproved destinations are blocked or detected per control.”

**Argument:**

1. Asset/zone inventory and flow matrix cover in-scope workloads, endpoints, environments, routes, and trust boundaries.
2. Default deny and allow rules are implemented at appropriate enforcement points; rules carry owner, purpose, approval, and scope.
3. Positive tests confirm valid business flows operate; negative tests confirm out-of-policy sources/destinations cannot connect.
4. Effective policies and flow logs confirm running config matches approved versions.
5. Management, backup, DNS, IPv6, observability, and cloud metadata paths are assessed or explicitly noted as limitations.
6. Drift, exceptions, and findings are detected, remediated, and retested.

**Evidence matrix:**

| What must be proven | Evidence | Limitations to state |
| --- | --- | --- |
| Zone/flow coverage | Asset inventory, architecture/DFD, flow matrix, cloud/cluster inventory. | Undiscovered systems or endpoints may be missed. |
| Deployed policy | IaC commits, pipeline results, cloud SG/firewall exports, NetworkPolicy/CNI evidence. | Source config does not prove runtime enforcement. |
| Allowed flows | Positive connectivity tests and application/service health evidence. | Service up does not prove only authorized sources can connect. |
| Blocked flows | Negative connectivity tests, firewall deny/flow logs, source/destination evidence. | Timeout alone does not identify the block reason. |
| Protected management plane | External reachability, admin gateway/JIT, IAM and session audit. | May not cover all break-glass paths if population is incomplete. |
| Egress/telemetry | Egress policy, proxy/flow logs, endpoint inventory, alert drills. | Absence of logs may result from collector data loss. |
| Change/drift control | Change approvals, runtime drift scans, rule expiry/reviews, and retests. | Review checklists do not replace reconciling effective rules. |

**Claim limitations:** if IPv6, backup networks, or a VPN/peering link have not been checked, you cannot claim all lateral movement paths are blocked. Narrow the conclusion to verified zones/flows and mark remaining items `INSUFFICIENT_EVIDENCE`.

## 14. Audits, Findings, and Exception Handling

### 14.1. Assessment statuses

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS within scope** | Policy, implementation, and runtime evidence satisfy requirements for defined zones/flows. | Record scope, time, version; continue monitoring and reviews. |
| **FAIL** | Evidence shows out-of-policy connectivity, overly broad rules, or non-enforced controls. | Create finding, assess impact, narrow/close flow, retest, and escalate as needed. |
| **INSUFFICIENT_EVIDENCE** | CNI, routes, effective policies, egress, or population unverified. | Gather missing evidence; never infer PASS. |
| **EXCEPTION_APPLIED** | Internal exception approved by proper authority with scope and expiry. | Track residual risk and compensating controls; never hide control status. |

### 14.2. Handling findings

When discovering the database accepts traffic from any Pod in the cluster:

1. Record source, destination, port, policy/rule version, timestamp, and evidence.
2. Determine whether the rule is enforced or unapplied config; verify the traversable network path.
3. Assess reachable assets, data, and workloads; inspect logs for actual connections.
4. Under proper authority, narrow scope or block the risky rule without breaking unrelated business flows.
5. Fix IaC/policy sources and verify runtime config across all nodes/zones.
6. Run positive and negative tests to confirm unauthorized paths are closed while required paths remain open.
7. Reviewer verifies new evidence before closing the finding; document residual risk if dependencies remain.

**An overly broad rule is a control FAIL within proven scope**, yet does not itself prove an attacker exploited it or read data. Distinguish **reachability**, **actual connections**, **access behavior**, and **impact**.

### 14.3. Network exceptions

An exception should specify only:

- Specific purpose and service owner.
- Exact source/destination/port/protocol.
- Risk assessment and why the standard path cannot be used.
- Compensating controls, monitoring, and stop conditions.
- Authorized approver, expiry, and review schedule.
- Tests and evidence verifying the exception does not expand beyond scope.

Never leave an `ANY-ANY` rule open just for “debugging convenience.” When temporary access is needed, use managed admin paths with JIT, session auditing, and post-task revocation.

## 15. Metrics and Continuous Assurance

### 15.1. Useful metrics

| KPI/KRI | Governance question | Avoiding misinterpretation |
| --- | --- | --- |
| % workloads/zones with owner and flow inventory | Do we know which systems need to talk? | Unreliable if asset discovery is incomplete. |
| Number of broad, wildcard, or public management rules | Are rules expanding attack surface? | Distinguish false positives from valid bounded exceptions. |
| Number of out-of-policy flows blocked/detected | Are enforcement/monitoring working? | Zero may reflect missing coverage or no tests. |
| % flows with positive/negative tests | Have both connectivity and denial been tested? | Old tests do not apply if policy/CNI/runtime changed. |
| Number of ownerless or expired rules | Are there orphaned rules? | Auto-deleting without checking dependencies can cause outages. |
| % NetworkPolicies enforced by CNI and verified | Do Kubernetes configs actually work? | Existing YAML does not mean packets are blocked. |
| Number of unreviewed egress/route changes | Are there out-of-scope outbound/peering paths? | Pull data from cloud/network runtime, not just Git. |
| Time to remediate segmentation findings | How quickly is exposure reduced post-discovery? | Closed tickets do not replace post-fix tests. |
| % management access with JIT/audit | Are privileged paths controlled? | Also check break-glass and service accounts. |
| % restore/monitoring flows checked | Do operational paths create bypasses? | Check by data flow and privileges, not just service status. |

### 15.2. Review triggers

Reassess segmentation when:

- Adding a service, namespace, node pool, VPC/VNet, subnet, or peering.
- Changing CNI, cluster version, service mesh, load balancer, or ingress controller.
- Adding a SaaS endpoint, partner API, telemetry exporter, storage region, or DNS resolver.
- Changing routes, firewalls, security groups, `NetworkPolicy`, host firewalls, or egress proxies.
- Experiencing lateral movement, credential compromise, or rule bypass incidents.
- Changing data classification or protection requirements for databases, secrets, or backups.
- Provisioning a new environment or moving workloads between staging and production.
- Changing CI/CD runners, admin gateways, remote support, or administrative privileges.

Each trigger needs an owner and a process to decide **which flows require re-review**. Minor changes do not require re-running every test, yet changes affecting trust boundaries or enforcement need targeted testing.

## 16. Common Mistakes

| Mistake | Consequence | Correct practice |
| --- | --- | --- |
| “Splitting subnets means we have segmentation.” | Routes/firewalls may still permit all traffic. | Inspect effective packet paths and inter-zone rules. |
| “Internal networks are trustworthy.” | Compromised workloads can move laterally. | Default deny, identity-aware controls, and least connectivity. |
| “We only need a firewall at the Internet edge.” | East-west and egress traffic stay overly broad. | Segment ingress, egress, and service-to-service traffic. |
| “Private IPs don’t need auth.” | Any workload on the network can attempt connections. | TLS/mTLS, workload identity, app authz, and DB auth. |
| “NetworkPolicy YAML exists so it’s enforced.” | CNI may lack support or selectors may be wrong. | Verify capabilities and runtime negative packet tests. |
| “Service mesh replaces all network controls.” | Non-mesh, node/host, and external paths remain open. | Pair mesh with firewalls/`NetworkPolicy` per trust boundary. |
| “Only ingress matters; egress can stay open.” | Exfiltration/C2 and metadata access go unchecked. | Egress allowlists, proxies, DNS/metadata protections, and logs. |
| “Allowing a whole namespace is narrow enough.” | Unrelated Pods in the namespace gain access. | Selectors/workload identities, RBAC, and admission controls. |
| “Port 5432 is only PostgreSQL so widening it is safe.” | The source could be an attacker; ports do not authenticate callers. | Restrict sources, DB identities, TLS, and data permissions. |
| “MockMvc passing proves network segmentation.” | MockMvc tests HTTP/app, bypassing packet enforcement. | Combine application tests with network connectivity tests. |
| “No denied logs means no bad connections.” | Logging may be disabled or dropping events. | Alert drills, packet/flow evidence, and independent tests. |
| “Leave temporary rules for convenience.” | Exposure lingers after owners forget. | Expiry, owner, approval, and orphaned rule reviews. |
| “Staging has segmentation so production does too.” | Configs, routes, labels, and CNIs differ. | Post-deploy runtime verification per environment. |
| “Blocking everything is safest.” | Workloads invent workarounds or lose recoverability. | Allow justified flows, test, and manage scoped exceptions. |

## 17. Scenario Exercise: Lateral Movement in a Learning Platform

**Context:** a learning platform runs on Kubernetes and a cloud network:

1. A public load balancer forwards HTTPS to the API Pod.
2. The API and export worker run in the same namespace; there is no default-deny `NetworkPolicy`.
3. The database has a private IP, yet its security group allows TCP 5432 from every subnet in the VPC.
4. The export worker can egress to the entire Internet to fetch dependencies and upload reports.
5. CI/CD runners and admin workstations share a subnet; the Kubernetes API permits connections from that entire subnet.
6. An ops team added a temporary `0.0.0.0/0 -> TCP/22` rule for debugging and forgot to revoke it.
7. A monitoring collector ingests logs from all workloads and can view payloads and tokens.
8. A dashboard reports “segmentation enabled” based on multiple subnets and a few `NetworkPolicy` manifests in Git.

An attacker exploits a vulnerability in the API Pod, scans the database, queries the metadata endpoint, and tries to exfiltrate a file containing learner data.

### 17.1. Practical tasks

1. Draw a new **zone diagram and flow matrix** identifying edge, application, data, worker, management, and monitoring boundaries.
2. List at least **six lateral movement or exfiltration paths** an attacker could attempt in the current architecture.
3. Write default-deny policies and required allow flows for the API, worker, database, DNS, KMS, storage, monitoring, and management.
4. Propose how to separate the API and worker and restrict DB ingress, egress, metadata services, and Internet access.
5. Write illustrative Kubernetes `NetworkPolicy` manifests for API-to-database and worker-to-queue; note CNI, label, and host-networking limitations.
6. Design CI/CD and admin access controls: allowed sources, identities, JIT, MFA, session auditing, and network policy modification permissions.
7. Build a **positive/negative connectivity test** table. Explain why a timeout alone cannot prove a firewall blocked traffic.
8. Write control statements for default deny, egress, management plane, and rule expiry.
9. Build a **Claim – Argument – Evidence** case for “a compromised API cannot directly connect to every database or management endpoint.”
10. Propose how to remediate the public SSH rule while preserving controlled debugging; define required evidence before closing the finding.
11. Which population is missing from the current “segmentation enabled” dashboard? Propose metrics covering effective policies and runtime flows.

### 17.2. Self-check guidance

- A private IP does not stop other VPC workloads from connecting if security groups/routes allow it.
- Separate **API, worker, database, and management** by communication requirements; the worker should not have default full-Internet egress.
- Protect metadata endpoints at both network and workload identity layers; broad egress rules can expose cloud credentials.
- Monitoring must ingest minimal telemetry without becoming a widely readable store of tokens/PII.
- `NetworkPolicy` must be enforced by the CNI; protect labels/namespaces via RBAC so Pods cannot spoof selectors.
- Positive tests confirm valid flows; negative tests confirm out-of-policy flows are blocked; flow/firewall logs distinguish genuine blocks from down services.
- Public SSH is a **FAIL** within policy scope; revoke/restrict it, audit access history, and preserve before/after evidence.
- Subnets or Git manifests do not prove runtime segmentation; reconcile **cloud routes/security groups, CNI, Pods, nodes, IPv6, load balancers, and egress**.

## Summary

**Network segmentation** establishes boundaries between zones and workloads, permitting only required flows across them. Effectiveness depends on **asset/trust-boundary inventory, flow matrices, default deny, ingress/egress policies, actual enforcement, identity, and observability**. Subnets, firewalls, security groups, Kubernetes `NetworkPolicy`, and service meshes are complementary layers; they neither replace business authorization nor protect every bypass path automatically.

In **security assurance**, link **risk/threat model → approved zones and flows → deployed rules/policies → positive/negative connectivity tests → runtime/flow evidence → drift and exception reviews → remediation/retest**. Only when populations and enforcement points are defined, effective configurations verified, and key secondary paths assessed can an organization make bounded, trustworthy segmentation claims.
