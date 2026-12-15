# Workload-Based Segmentation: Segmenting Networks by Application, Service, and Data Flow

## 1. Why Segment by Workload?

A **workload** is an execution unit carrying out a business function or data-processing task: a VM running an app, a server process, a container, a Kubernetes pod, a database service, a batch-processing server, or a cloud function. A system can consist of many workloads interacting over the network.

**Workload-based segmentation** defines and enforces communication boundaries based on each workload's **role, application, environment, sensitivity level, and dependencies**. This approach implements policies around what is allowed to talk to what, rather than relying entirely on which subnet or VLAN a host happens to occupy.

Within the **Segmentation** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to network segmentation, firewalls, connection authentication, VPNs, IDS/IPS, flow monitoring, threat modeling, and cloud security architecture. Workload-based segmentation is especially valuable when infrastructure changes constantly: autoscaling spins up instances, schedulers relocate pods, IPs get reassigned, and multiple applications share a cluster.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish network-based segmentation (VLAN/subnet) from workload-based segmentation and **microsegmentation**.
2. Translate a multi-tier application diagram into an **allowed flow matrix** by source, destination, port, and purpose.
3. Identify enforcement points: host firewalls, agents/eBPF, hypervisors, cloud security groups, Kubernetes NetworkPolicy, and gateways.
4. Explain how labels, dynamic groups, and workload identities work, along with their trust limitations.
5. Design a monitored rollout plan that tests allowed and blocked traffic without breaking applications.

## 2. From Network Segmentation to Workload Segmentation

### 2.1. Traditional Segmentation by Address and Location

In traditional designs, machine groups are divided by **VLANs**, **subnets**, DMZs, or VRFs. Firewalls/ACLs allow traffic across boundaries between zones—for instance, permitting the web subnet to call the app subnet on TCP/8080.

This remains important, yet has clear limitations:

- If multiple distinct services occupy the **same subnet**, subnet-boundary rules cannot distinguish between individual services inside that subnet when traffic bypasses the filter.
- Broad rules from an entire source subnet to an entire destination subnet often permit far more connections than actually needed.
- When workloads change IPs, nodes, or deployment zones, IP-hardcoded rules go stale or require constant updates.
- **East–west** traffic among internal workloads may bypass perimeter firewalls focused on **north–south** Internet or user flows.

### 2.2. Segmentation by Role and Application Relationships

With workload-based segmentation, an ideal allow decision expresses:

> Workloads in **frontend/production** may call only **api/production** on TCP/8080; **api/production** may connect only to **database/production** on TCP/5432 and approved infrastructure services.

System-managed workload labels or identities enable applying the same policy to new instances automatically, provided labeling and identification are controlled. **Network addresses still route packets**, yet need not be the sole criterion for managing rules.

| Feature | VLAN/Subnet Segmentation | Workload-Based Segmentation |
| --- | --- | --- |
| Primary management unit | Network ranges, zones, interfaces | Applications, services, pod/VM groups, roles |
| Address volatility | Often requires updating subnets/IPs or address groups | Can use managed dynamic labels/groups |
| Intra-subnet internal traffic | May bypass filtering points | Can be filtered at host, hypervisor, node, or workload |
| Granularity | Usually by zone and subnet | Can reach service group or endpoint level |
| Technical dependencies | Switching/routing, VRFs, firewalls | Platform-dependent: agents, host firewalls, cloud rules, CNIs, etc. |
| Role in defense | Establishes foundational network boundaries | Constrains connection relationships inside and across zones |

Both approaches **complement each other**. Workload segmentation does not eliminate the need to manage routing, VLANs, VRFs, management networks, site-to-site links, or firewalls across major trust boundaries.

### 2.3. Segmentation and Microsegmentation

**Microsegmentation** usually refers to applying segmentation policies at fine granularity close to individual workloads or workload groups, rather than dividing the network into only a few broad zones. The term does not mandate one specific implementation: platforms may filter at the host, hypervisor, virtual NIC, Kubernetes node, or another network component.

What matters is whether the **enforcement point sees and controls actual flows**, whether rules match business granularity, and whether policies persist across deployment shifts.

## 3. Three-Tier Application Model

Consider an application composed of:

- **Frontend**: receives user requests via ingress/reverse proxy.
- **API**: executes business logic and queries the database.
- **Database**: stores business data; does not need direct connections from frontend.
- **DNS/telemetry**: baseline services certain workloads need for name resolution and monitoring.

~~~mermaid
flowchart LR
    U[Users] -->|HTTPS 443| G[Ingress / Reverse Proxy]
    G -->|Internal HTTPS or HTTP| F[Frontend]
    F -->|TCP 8080| A[API]
    A -->|TCP 5432| D[(Database)]
    F -. No DB permission .-> D
    A -->|DNS 53| DNS[Resolver]
    A -->|Policy-governed telemetry| O[Collector]
~~~

The diagram depicts **intended application flows**; the port between ingress and frontend depends on actual deployment. Dashed arrows denote **unpermitted** relationships, not active connections.

### 3.1. Connectivity Matrix as the Source of Truth

Before writing rules, document **why each flow must exist**:

| Source Workload | Destination Workload | Protocol / Dest Port | Purpose | Policy |
| --- | --- | --- | --- | --- |
| Ingress | Frontend | TCP/443 or actual internal port | Forward web requests | Allow |
| Frontend | API | TCP/8080 | Business calls | Allow |
| API | Database | TCP/5432 | Data queries | Allow |
| Workloads needing DNS | Internal resolver | UDP/TCP 53 | Name resolution | Restricted allow |
| Workloads with monitoring agent | Collector | TCP/configured port | Telemetry | Restricted allow |
| Frontend | Database | TCP/5432 | No business relationship | Deny |
| Development | Production database | Any port | No direct connection need | Deny |
| Any other source | Workload admin ports | SSH/RDP/management API | Outside approved admin channel | Deny |

**Default deny** requires additional allow rules for health checks, DNS, time synchronization, certificate retrieval, service discovery, monitoring, backups, management, and return flows where needed. Never guess these from application names—cross-check logs and architecture.

### 3.2. Controlling Both Forward and Return Directions

If frontend is allowed to call API, you typically need:

1. A rule for new flows from frontend to API.
2. Outbound controls at frontend and inbound controls at API, if both sides enforce policies.
3. Return traffic permitted via **stateful** tracking or matching bidirectional rules if filters are stateless.
4. Verification of network paths and NAT/proxies so rules match **addresses and identities observed at the enforcement point**.

Never assume all firewalls, Kubernetes NetworkPolicies, and ACLs handle state or rule order identically. Check the semantics of the deployed platform.

## 4. Identifying and Grouping Workloads

### 4.1. Attribute Set for Organizing Policy

A helpful inventory records:

| Attribute | Example Value | Why Needed |
| --- | --- | --- |
| Application | order-service | Links components serving the same business function |
| Role | frontend / api / database | Defines connectivity relationships |
| Environment | dev / staging / prod | Prevents cross-environment flows |
| Data classification | public / internal / restricted | Anchors data-protection boundaries |
| Owner | Service operations team | Approves and takes accountability |
| Deployment | VM / Pod / managed database | Determines appropriate enforcement point |
| Location | VPC, subnet, namespace, cluster | Clarifies routing and control scope |
| Criticality | low / medium / high | Prioritizes governance and monitoring |

**Principle:** labels help organize policy, yet **are not authentication proof on their own**. Someone permitted to edit labels or metadata could attempt to shift a workload into a privileged group. Restrict permissions to create/edit labels, namespaces, service accounts, and agent configs via governance and auditing.

### 4.2. Static Groups, Dynamic Groups, and Workload Identities

- **Static groups** list specific IPs or hosts: easy to inspect at small scale, yet stale quickly under autoscaling.
- **Dynamic groups** rely on system-managed tags/labels/metadata: suited for frequent instance churn, requiring lifecycle governance and tight metadata-edit permissions.
- **Workload identities** can bind to service accounts, short-lived certificates, runtime identities, or equivalents. Cryptographic identities support service authentication, yet only help when policy enforcement **verifies that identity**.

An L3/L4 rule matching Kubernetes pod labels **does not cryptographically authenticate** a session peer. Where you must guarantee the target or caller is truly a verified workload, add TLS/mTLS, service-to-service authentication, and identity controls.

## 5. Segmentation Enforcement Points

| Enforcement Point | Application Model | Advantages | Limitations to Evaluate |
| --- | --- | --- | --- |
| Host firewall | Rules inside VM/server OS | Close to processes, protects right on the host | Hard to manage at scale if configured manually |
| Agent or eBPF | Policies at kernel/host/node | Can control and observe traffic at endpoints | Verify agent privileges, compatibility, host boundaries |
| Hypervisor / virtual switch | Filters traffic between VMs | Less dependent on guest OS | Tied to virtualization platform and management model |
| Cloud security group | Attached to VMs/NICs/resource groups per provider | Integrates with cloud lifecycle | Granularity and semantics vary across providers |
| Kubernetes CNI / NetworkPolicy | Selects pods and declares ingress/egress flows | Fits scheduler and pod lifecycle | Requires CNI support; standard NetworkPolicy has narrow scope |
| Inter-zone Firewall/Gateway | Controls traffic crossing network segments | Suits trust perimeters, centralized monitoring | May miss intra-zone traffic bypassing the gateway |
| Service mesh | Identity and protocol policy between services | Adds mTLS and L7 controls | Does not replace L3/L4 controls or traffic outside the mesh |

**Watch ordering:** a host allow is insufficient if an upstream security group or ACL blocks first; a cloud allow does not guarantee a host has a listening socket. Traffic crossing multiple enforcement points must satisfy all active policies.

### 5.1. Network Policy and Service Identity Are Two Distinct Layers

Suppose API may only talk to DB over TCP/5432. Network rules enforce that boundary, yet you still need:

- The DB to authenticate the exact client account or identity and grant only minimal data privileges.
- Connections protected by TLS per policy, with managed and verified certificates.
- Access secrets stored securely and rotated on schedule.
- Logging capturing both **network connections** and **critical application queries/operations**.

The **Zero Trust** model stresses continuous, context-aware verification rather than implicit trust from sharing a subnet or cluster. Workload-based segmentation narrows communication scope, yet does not deliver complete Zero Trust alone.

## 6. Example with Kubernetes NetworkPolicy

Kubernetes NetworkPolicy describes **which traffic is allowed to/from selected pods**. Enforcement relies on a **CNI plugin supporting NetworkPolicy**. Without an enforcing plugin, creating NetworkPolicy objects may produce no blocking effect.

### 6.1. Key Concepts to Know

- **`podSelector`:** selects affected pods inside the NetworkPolicy's namespace.
- **`namespaceSelector`:** selects source or destination namespaces depending on placement.
- **`ingress / egress`:** describes inbound and outbound access for selected pods.
- **`policyTypes`:** specifies policy directions applied to the pod (`Ingress`, `Egress`).
- **`ports`:** constrains protocol and destination port when supported.
- **`ipBlock`:** selects CIDRs to describe IP ranges; check NAT, pod IPs, and network semantics before relying on it.

**Standard policies are additive:** if multiple NetworkPolicies select a pod for the same direction, traffic is allowed when **at least one matching allow rule** across those policies permits it. Standard NetworkPolicy **lacks explicit prioritized deny rules** like traditional firewalls. When a pod is isolated for both ingress and egress, a connection needs permission on both relevant sides.

### 6.2. Step 1: Establish Default Deny in a Test Namespace

The example below applies only within a managed **`lab-segmentation`** namespace with a verified CNI plugin. It selects all pods in the namespace and isolates both inbound and outbound traffic until matching allow policies are added.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: lab-segmentation
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This rule **can cut off DNS, health checks, service discovery, ingress controllers, monitoring, and app connections** if allow policies are not prepared. It also does not automatically protect node host networking or every special CNI traffic type. Test only in a recoverable lab with a clear flow matrix.

### 6.3. Step 2: API Receives Only from Frontend, Calls Only DB and DNS

Assume frontend, API, and database live in the same **`lab-segmentation`** namespace, labeled **`app: frontend`**, **`app: api`**, and **`app: database`**. Cluster DNS sits in **`kube-system`** with pod label **`k8s-app: kube-dns`**. These are **illustrative assumptions**: actual names, labels, and DNS paths must be verified on your cluster.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allowed-flows
  namespace: lab-segmentation
spec:
  podSelector:
    matchLabels:
      app: api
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
              app: database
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
~~~

**Reading the policy:**

1. Only pods labeled **`app: api`** in that namespace are selected.
2. The ingress rule allows pods labeled **`app: frontend`** **in the same namespace** to reach the API's TCP/8080 port.
3. The egress rule allows the API to call **`app: database`** pods in the same namespace on TCP/5432.
4. The DNS egress rule combines **`namespaceSelector` and `podSelector` in a single list item** to target DNS pods in `kube-system`, permitting UDP/TCP 53.
5. Other connections to/from API pods are isolated in their respective directions unless **another NetworkPolicy also permits them**.

**Important:** the configuration above describes only the **API's** rules. Because the namespace has default deny, frontend still needs egress to API, database still needs ingress from API, and the ingress controller needs valid flows to frontend. For the app to work, each isolated workload needs policies matching the **actual path**. Kubernetes NetworkPolicy also does not control Kubernetes API permissions, label-editing rights, or DB authentication.

### 6.4. Inspecting YAML and Actual Policies

**Read-only** commands (requires lab cluster access):

~~~bash
# View NetworkPolicies and selected pods
kubectl -n lab-segmentation get networkpolicy
kubectl -n lab-segmentation get pods --show-labels

# Inspect deployed rules and selectors
kubectl -n lab-segmentation describe networkpolicy api-allowed-flows

# Inspect actual DNS pods and cluster labels
kubectl -n kube-system get pods --show-labels
~~~

**Traffic testing** should run from admin-created test pods/hosts following the allowed/denied matrix. For instance, only once both sides have matching rules should frontend connect to API:8080, API connect to DB:5432, and frontend be blocked from DB:5432. Test DNS, monitoring, and other baseline dependencies as well.

Never conclude a NetworkPolicy is enforced merely because the Kubernetes API accepted the YAML. Confirm the CNI enforces policies and run **allow and deny tests** from multiple sources.

### 6.5. Important Limitations of Standard NetworkPolicy

- Standard NetworkPolicy describes primarily **L3/L4**; policies by URL, HTTP method, FQDN, or mTLS identity are outside standard API guarantees.
- Interactions between NAT and ClusterIP, NodePort, LoadBalancer, ingress, and node-level forwarding can alter observed source/destination IPs depending on CNI and enforcement point.
- Node traffic, **`hostNetwork` pods**, service mesh paths, DNS proxies, or tunnels may need extra controls.
- Never assume an **`ipBlock`** rule applies uniformly to pod IPs across all CNIs.
- Changing pod or namespace labels alters permitted sets. Protect metadata modification with RBAC, admission policies, and deployment governance.
- For IPv6 or dual-stack clusters, verify how the CNI enforces both address families rather than extrapolating from IPv4 tests.

## 7. Workload-Based Segmentation on VMs and Cloud

### 7.1. Grouping by Role Instead of Individual Machine IPs

In VM environments, a manual design might state "VM A may access VM B's IP." Under autoscaling, this multiplies rules and causes omissions.

A better platform-supported pattern is:

- Group **`frontend-prod`** containing production frontend VMs.
- Group **`api-prod`** containing production API VMs.
- Group **`db-prod`** containing production DB servers.
- Rules permit `frontend-prod` to `api-prod` on the service port, and `api-prod` to `db-prod` on the DB port.

Clouds can use security groups or resource groups as source/destination references. Group referencing, rule evaluation, statefulness, and directionality vary by provider; never copy syntax or behavior verbatim across clouds.

**Lifecycle management:** VM provisioning should attach exact role/environment tags/groups at creation, clean them up on termination, and log modifications. If a workload gets placed in the wrong group, segmentation can grant unintended access even when group rules are syntactically sound.

### 7.2. Multi-Zone Networks and Hybrid Links

Workloads may span on-premises, multiple VPCs/VNets, multiple clouds, or site-to-site VPNs. You must understand:

1. Routing and name resolution across environments.
2. Where sources/destinations are rewritten by NAT or proxies.
3. Which host, cloud firewall, gateway, and tunnel rules apply simultaneously.
4. Which monitoring points capture full connections vs. encryption blind spots.
5. How workloads bind to policy groups when moving between environments.

A VPN only creates a protected transport link per configuration; it does not grant workloads at both ends mutual access. Combine network segmentation with service authentication.

## 8. Threat Analysis and Lateral Movement Potential

In **threat modeling**, a useful assumption is that a given workload can be compromised. Segmentation aims to constrain which other systems an attacker can reach next.

~~~mermaid
flowchart LR
    Attacker[Threat Actor] -->|Compromises frontend| FE[Frontend]
    FE -->|Permitted business flow| API[API]
    FE -. Blocked TCP 5432 .-> DB[(Database)]
    API -->|Permitted DB flow| DB
    FE -. Blocked admin .-> ADM[Admin Machine]
~~~

**Key takeaway:** segmentation restricts lateral movement paths, yet does not eliminate all risk. If frontend is allowed to call API and the API has authentication/authorization flaws, an attacker can still exploit the **permitted path**. That is why API protection, workload identity, connection secrets, input validation, and DB permissions remain essential.

| Risk Scenario | How Segmentation Helps | Supplementary Controls |
| --- | --- | --- |
| Compromised frontend tries direct DB access | Blocks frontend → DB connections | DB authentication, API privilege limits |
| Dev host attempts to query production data | Separates environment groups, denies cross-env | IAM, provisioning workflows, auditing |
| Newly deployed workload accidentally exposes admin port | Default-deny inbound, open only from management net | Config governance, key/certificate management |
| Pod self-labels to join an allowed group | Restricts who can edit labels or create pods | RBAC, admission control, auditing |
| Control agent disabled/broken | Alerts on host losing policy enforcement | Endpoint management, pre-designed fail-safe behavior |
| Proxy flow obscures original source identity | Segments real paths to proxy and backend | Hop authentication, log correlation, proxy policy |

**East–west visibility** from flow logs, agents, eBPF, or IDS/NDR helps confirm no out-of-matrix relationships exist. However, encrypted traffic can obscure application payloads, and traffic metadata alone does not prove malicious intent.

## 9. Deployment Workflow from Observation to Enforcement

Changing segmentation can break applications if blocking begins before real flows are understood. A practical process breaks down into clear steps.

### Step 1. Inventory Workloads and Trust Boundaries

Map each workload to its application, owner, environment, role, data handled, deployment location, IP/hostname, authentication method, and dependencies. Watch out for ephemeral workloads, scheduled jobs, backups, managed databases, admin hosts, and partner integrations.

### Step 2. Collect Scoped Flow Data

Gather host/network firewall logs, NetFlow/IPFIX, cloud flow logs, CNI/agent telemetry, application logs, and service inventories. Record **source → destination → protocol/port → timestamp → volume → owner**. Observe across a window long enough to capture batch jobs, backups, monthly reports, and infrequent flows.

**Do not convert every observed flow into permanent permission.** Live traffic may include scans, misconfigurations, or anomalies. Each flow should be validated by its owner as having a business purpose.

### Step 3. Model the Allow Matrix

Group by function, data classification, environment, and access direction; document time-bound exceptions. Rules should reflect exact intent—for example, API accessing production DB, rather than letting the entire app subnet hit every port on the DB subnet.

### Step 4. Choose Enforcement Points and Prepare Recovery

Determine whether each flow traverses a host firewall, CNI, security group, gateway, service mesh, or combination. Verify coverage across VMs/containers/pods, IPv6, NAT, overlays, host networking, and unmanaged endpoints. Prepare rollback and out-of-band management consoles before blocking active flows.

### Step 5. Test in Observation Mode Where Supported

Some products provide monitor/simulate policy modes; standard Kubernetes NetworkPolicy **does not define an audit/dry-run mode for live packet behavior**. Where platforms offer change-preview tools, pair them with lab/staging tests.

### Step 6. Roll Out in Small Waves

Begin with a low-risk workload group or an application with a well-mapped matrix, deploy rules, check service health, and expand gradually. Avoid altering policies across multiple environments simultaneously. Have owners confirm business functions remain intact after changes.

### Step 7. Positive and Negative Testing

**Positive tests:** frontend → API succeeds; API → DB succeeds; DNS, metrics, health probes, and backups continue operating.

**Negative tests:** frontend → DB is denied; development → production DB is denied; unrelated workloads cannot reach management ports. Record **test origin**, endpoint, timestamp, expected policy, and result.

### Step 8. Monitor Drift and Manage Exceptions

Watch for ungrouped workloads, unusual tag changes, overly broad allow rules, expired rules, spikes in denies, post-deploy app errors, and newly appearing paths. Assign owners, reasons, and expiration dates to exceptions; periodically tighten unneeded rules.

## 10. Troubleshooting When Workloads Cannot Communicate

Following a structured order avoids blindly opening all rules as a quick fix:

~~~mermaid
flowchart TD
    A[Workload connection failure] --> B{Destination running and listening?}
    B -->|No| C[Check workload, readiness, socket]
    B -->|Yes| D{DNS, service discovery, route valid?}
    D -->|No| E[Check DNS, service, endpoints, network]
    D -->|Yes| F{Selectors and policies match?}
    F -->|No| G[Check labels, namespaces, IPs, two-way rules]
    F -->|Yes| H{Enforcement point blocking?}
    H -->|Yes| I[Inspect host, CNI, cloud, gateway logs]
    H -->|No| J[Check TLS, certs, authentication, application]
~~~

Common mistakes:

- **Forgotten DNS:** pod/VM cannot resolve names even though app ports are open. Check actual resolvers and both UDP and TCP 53 where used.
- **Wrong label or namespace:** policy selects the wrong pod group or matches nothing; `namespaceSelector` combined with `podSelector` behaves differently than intended.
- **Opened only one side:** frontend has egress allowed, yet API blocks ingress; consider statefulness and return flows on different enforcement engines.
- **Wrong destination port:** Kubernetes Service translates `port` to a different `targetPort`; know which port the CNI matches against.
- **Source rewritten by NAT/proxy:** IP observed at enforcement is no longer the original client IP.
- **New workloads added:** autoscaling creates pods/VMs missing required tags or labels, altering effective permissions unexpectedly.
- **Health/monitoring blocked:** policy covers only primary business paths, omitting probes, telemetry, or backups.
- **Containers/`hostNetwork`:** traffic follows node networking rather than standard pod rules.
- **IPv4 works, IPv6 fails:** policies/routes or enforcement points lack dual-stack parity.

During investigation, always verify **actual source, actual destination, protocol/port, timestamp, enforcement point, and effective policy**. Seeing no deny log does not prove traffic wasn't blocked—logging may be disabled or stored elsewhere.

## 11. Operational Metrics

A workload segmentation program should be measured by control outcomes, not merely rule counts:

| Metric | How Used | What to Watch Out For |
| --- | --- | --- |
| Percentage of workloads properly grouped | Measures inventory and metadata completeness | Complete labels aren't automatically trustworthy |
| Percentage of flows approved by owners | Reconciles matrix with observed traffic | Never assume every observed flow is legitimate |
| Overly broad rules count | Finds broad allows, any-to-any, expired exceptions | Fewer rules aren't automatically safer |
| Allow/deny test results | Proves policies work for tested sources and destinations | Do not extrapolate beyond tested scope |
| Post-deploy drift | Catches IP, label, or topology shifts altering policy | Reconcile against CI/CD and inventory |
| Policy-induced operational incidents | Tracks downtime, rollbacks, DNS/health breaks | Tightening too fast can cause outages |
| Log/telemetry coverage | Ensures investigative evidence exists | Encryption and sensor placement can create blind spots |

View metrics per application, environment, and time window rather than treating them as proof that attack risk is zero.

## 12. Policy Design Exercise

**Scenario:** A system places three workload groups—**web-prod**, **api-prod**, and **db-prod**—in a production environment. Web calls API on TCP/8080; API calls DB on TCP/5432. Dev teams work in a separate environment and must not reach production DB. API needs DNS and ships logs to an internal collector.

Draft policies along these lines:

| Flow | Expected | Rationale |
| --- | --- | --- |
| web-prod → api-prod:8080 | Allow | Business communication |
| api-prod → db-prod:5432 | Allow | Role-based data access |
| web-prod → db-prod:5432 | Deny | No direct relationship |
| dev → db-prod:5432 | Deny | Separate dev and production |
| api-prod → internal DNS:53 | Allow as needed | Name resolution |
| api-prod → collector:approved port | Allow | Monitoring collection |
| unknown workload → management ports | Deny | Block unauthorized admin access |

### Self-Check Questions

1. Why can a rule "entire web subnet may access entire DB subnet" be overly broad?
2. When workloads change IPs during autoscaling, how do label/tag-based policy groups help? What condition makes tags trustworthy?
3. Why can Kubernetes default-deny without a DNS policy break applications even if business ports are open?
4. If the API pod allows egress to DB, yet DB lacks an allow ingress rule, what happens when both pods are isolated?
5. An attacker compromises frontend yet cannot reach DB directly: what risk did segmentation reduce, and what risk path remains?
6. How do you verify a policy is actually enforced, rather than merely seeing the rule object in the management plane?

**Hints:** (1) Grants access even to hosts lacking a business relationship. (2) Policies follow workload groups when IPs shift, provided label-modification rights are controlled. (3) DNS queries are blocked. (4) Connection is blocked at DB ingress unless another policy permits it. (5) Eliminates direct lateral path, yet attacker can still abuse the permitted frontend → API flow. (6) Run allow/deny tests from true sources and check enforcement logs and app health.

## 13. Summary

**Workload-based segmentation** uses business roles and relationships to restrict connections between components while maintaining continuity as workloads move or change addresses. Proper execution requires **inventory**, **an approved flow matrix**, **enforcement points that actually see traffic**, **identity/metadata controls**, allow/deny testing, and drift monitoring.

In **SECURITY_NETWORK_SECURITY**, this forms one layer of defense in depth: segmentation constrains lateral movement, firewalls govern network flows, VPNs protect transport links per configuration, authentication and authorization govern service usage, and IDS/IPS plus telemetry provide anomaly visibility. Effective defense emerges when these layers operate consistently across on-premises, container, and cloud systems.

### Reference Documentation

- **NIST SP 800-207 — Zero Trust Architecture**: thinking about trust boundaries, resources, and access requests.
- **NIST SP 800-125B — Secure Virtual Network Configuration for Virtual Machine (VM) Protection**: securing virtualized VM networking.
- **Kubernetes Documentation — Network Policies**: `policyTypes`, `podSelector`, `namespaceSelector`, ingress/egress, and limitations of the standard API.
- **Kubernetes Documentation — Services, Networking, DNS**: Service paths, discovery, and related network components.
- **NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy**: principles for building and governing firewall rules.
