# Microsegmentation: Granular Segmentation per Workload and Communication Flow

**Microsegmentation** is the practice of dividing an IT environment into small protection domains and enforcing access policies close to each application, virtual machine, container, or workload. Rather than assuming all machines in a VLAN or subnet can talk to one another, microsegmentation restricts **which workload may connect to which workload, over which protocol/port, and for what purpose**. The goal is to reduce *lateral movement* by attackers and shrink the impact if one point is compromised.

Within the **Segmentation** chapter of the **SECURITY_NETWORK_SECURITY** module, microsegmentation serves as a defense layer complementing traditional network segmentation, firewalls, VPNs, NAC/connection authentication, IDS/IPS, DNS protection, wireless networks, and cloud infrastructure. Secure network architecture must simultaneously account for network boundaries, workload identity, data in transit, traffic observability, and application-layer controls.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish traditional network segmentation from microsegmentation and explain impacts on **north–south** and **east–west traffic**.
2. Identify assets, trust boundaries, service dependencies, and policy enforcement points.
3. Design *default deny* policies with exceptions scoped by source, destination, identity, protocol, and port.
4. Compare enforcement across firewalls, hosts, hypervisors, cloud security groups, Kubernetes CNI/NetworkPolicy, and service meshes.
5. Read Kubernetes NetworkPolicy examples and recognize limitations when applying them to real environments.
6. Plan a phased rollout, test allowed/blocked flows, monitor, and troubleshoot incidents.

## 2. Why Is Microsegmentation Needed?

### 2.1. Limitations of Dividing Only by VLAN/Subnet

Suppose an enterprise places 100 application servers in network `10.30.0.0/24`, separated from the user network by a firewall. Firewall rules permit users to access only certain ports. That protects the **inter-network boundary**, yet does not necessarily control traffic **between two servers in the same subnet**: packets between two hosts in the same L2 domain can travel directly across a virtual or physical switch without ever hitting the inter-VLAN firewall.

If one application server is compromised, an attacker can probe the remaining servers if they are listening and lack additional lateral controls. Microsegmentation places policies where those flows can be blocked—such as host firewalls, virtual networking layers, CNIs, or suitable segmentation appliances.

### 2.2. North–South and East–West

| Traffic Type | Typical Direction | Primary Risk | Appropriate Controls |
| --- | --- | --- | --- |
| **North–south** | External devices/users ↔ edge applications | Internet-borne attacks, unauthorized guest access | Edge firewall, WAF, VPN/ZTNA, NAC, app authentication |
| **East–west** | Workload ↔ internal workload, across pods, VMs, services, or cloud zones | Lateral movement, privilege abuse, inter-service data access | Microsegmentation, host/CNI policies, workload identity, internal firewalls, mTLS |

The two directions are analytical models rather than rigid protocol classifications. An internal service calling a third-party API crosses out of the organizational boundary, while two pods on the same node can still represent distinct security domains if policy requires.

### 2.3. Comparing Segmentation and Microsegmentation

| Aspect | Traditional Segmentation | Microsegmentation |
| --- | --- | --- |
| Common unit of separation | VLAN, subnet, zone, VPC/VNet | VM, pod, application, process/workload, or small role group |
| Access rules | Flows between network zones | Specific relationships between workloads and services |
| Enforcement points | Routers, firewalls, gateways | Host firewalls, hypervisors/vSwitches, CNIs, cloud policies, distributed firewalls, gateways |
| Identification method | Primarily IP/subnet/zone | Can include labels, tags, security groups, service identities, and workload attributes |
| Impact when workloads move | Rules often break if tied to IPs | Can follow identity/labels if properly supported by platform |
| Focus | Reduce exposure between broad zones | Shrink lateral movement paths and per-workload blast radius |

**Microsegmentation does not replace segmentation:** coarse zoning simplifies architecture, routing, and guest/management isolation; microsegmentation applies granular policies within and across those zones.

## 3. Core Principles

### 3.1. Default Deny and Least Privilege

The design principle is to **block all unexplicitly permitted connection initiations**, then open only flows serving business needs. For example, Web API may call Orders API on TCP/8443, but must not directly reach the database or Orders API's management port.

A rule should specify at minimum:

- **Source**: which workload, service group, or identity needs to connect.
- **Destination**: the exact service/pod/VM, application group, or endpoint to protect.
- **Protocol and port**: TCP, UDP, ICMP/ICMPv6; destination port for TCP/UDP.
- **Direction**: ingress/egress relative to the enforcement point; identify the initiator.
- **Action**: allow/deny per the policy system's semantics.
- **Purpose, owner, and expiration**: business justification for reviews and exception expiration.
- **Verification**: test cases for both legitimate and prohibited flows.

Never use broad rules like "allow any inside VPC" as a default merely because two workloads are in production.

### 3.2. Identity and Deployment Location

In traditional systems, rules are often tied to IPs like `10.30.20.12/32`. When containers autoscale or VMs change addresses, IP ceases to be a stable identifier. Policies based on **labels, tags, security groups, namespaces, service accounts, or workload identities** can be more resilient.

However, **labels do not prove identity by themselves**. If an account can modify labels to place a workload into a trusted group, label-based policies can be bypassed. Protect metadata modification rights with RBAC/IAM/admission policies and manage identity lifecycles.

### 3.3. Blocking Connections Does Not Mean Full Data Protection

Microsegmentation primarily manages **connection paths**. If an API is allowed to receive TCP/443 yet has an authorization flaw letting users read others' orders, microsegmentation cannot fix that bug. TLS/mTLS is still needed to protect and authenticate appropriate connections, IAM and app authorization to govern actions, and monitoring to detect anomalous behavior.

## 4. Modeling Data Flows and Trust Boundaries

Consider a hypothetical sales system with a gateway, Web API, Orders API, Payments API, and a database:

~~~mermaid
flowchart LR
    U["Users"] -->|HTTPS 443| G["API Gateway"]
    G -->|HTTPS 8443| W["Web API"]
    W -->|HTTPS 8443| O["Orders API"]
    O -->|TCP 5432| D[("Orders DB")]
    O -->|HTTPS 8443| P["Payments API"]
    W -->|Policy-governed DNS| R["DNS Resolver"]
    O -->|Policy-governed DNS| R
    P -->|Policy-governed DNS| R
    subgraph Edge["Edge Zone"]
      G
    end
    subgraph App["Application Zone"]
      W
      O
      P
    end
    subgraph Data["Data Zone"]
      D
    end
    subgraph Platform["Platform Services"]
      R
    end
~~~

Arrows show **intended connection initiation flows**, not proof that other flows are blocked. The diagram also omits operational flows such as logs, metrics, health checks, time synchronization, and system updates; those must be inventoried before enabling default deny.

### 4.1. Allow and Deny Matrix

| ID | Source | Destination | Protocol / Dest Port | Desired | Rationale |
| --- | --- | --- | --- | --- | --- |
| F01 | Users via edge | API Gateway | TCP/443 | ALLOW | Public web entry point |
| F02 | API Gateway | Web API | TCP/8443 | ALLOW | Forward valid requests |
| F03 | Web API | Orders API | TCP/8443 | ALLOW | Query and create orders |
| F04 | Orders API | Orders DB | TCP/5432 | ALLOW | Read/write orders with least-privilege DB account |
| F05 | Orders API | Payments API | TCP/8443 | ALLOW | Process payments via authenticated API |
| F06 | Authorized workloads | DNS Resolver | UDP/TCP 53 | ALLOW | Name resolution for traditional DNS |
| F07 | Web API | Orders DB | Any | DENY | Must not bypass the Orders API tier |
| F08 | Payments API | Orders DB | Any | DENY | No business need to access orders DB |
| F09 | User network | Workload admin ports | TCP/22, TCP/3389 | DENY | No direct administration from clients |
| F10 | Unauthorized workloads | Other services | Any | Default DENY | Prevent lateral movement |

Ports are **lab assumptions**. In real systems, the same service may use different ports, DNS over DoT/DoH, or special cloud endpoints. The table must be translated into **per-enforcement-point policies**, accounting for ingress and egress, plus test cases for denied behaviors.

### 4.2. STRIDE Thinking and Residual Risk

If Web API is compromised, rule F07 prevents it from opening direct connections to Orders DB at the enforcement point protecting the DB. However, Web API is still permitted to call Orders API via F03; if Orders API trusts every request from Web API without verifying caller identity/business authorization, that indirect path can still be abused.

Therefore, a threat record should state **asset**, **reachability**, **allowed vs. blocked paths**, **supplementary controls**, and **residual risk**:

| Field | Example |
| --- | --- |
| Asset | Order data in Orders DB |
| Threat actor / condition | Compromised Web API; retains connectivity to Orders API |
| Threat | Lateral movement to DB or abusing legitimate API to read data |
| Microsegmentation policy | Only Orders API connects to DB:5432; Web API → DB blocked |
| Supplementary controls | Service authentication, mTLS where appropriate, authorization at Orders API, DB account least privilege |
| Verification | Web API → DB probe blocked; Orders API → DB succeeds; unauthorized request to Orders API rejected |
| Residual risk | If Orders API is compromised, rely on DB privilege limits, auditing, and monitoring |

## 5. Enforcement Points and Implementation Technologies

### 5.1. Host Firewalls and Distributed Firewalls

On physical hosts/VMs, host firewalls filter inbound and outbound connections by address, port, interface, or other attributes depending on the OS. Distributed firewalls at the hypervisor or virtual infrastructure layer can control **VM-to-VM communication even within the same subnet**, avoiding reliance on traffic crossing a central firewall appliance.

These controls must be centrally managed and monitored for tampering. Someone with high OS privileges can alter host rules; enforcement running outside the guest or protected by endpoint management can improve tamper resistance depending on architecture.

### 5.2. Cloud Security Groups, Subnet ACLs, and Cloud-Native Policies

In the cloud, distinguish **workload/network-interface policies** from **subnet-boundary policies**:

| Platform / Mechanism | Behavior to Note | Microsegmentation Application |
| --- | --- | --- |
| AWS Security Group | Stateful; attached to supported network interfaces/resources; allow rules only, no explicit deny inside SGs | Group by service role and allow traffic only between required groups |
| AWS VPC Network ACL | Stateless; attached to subnets; numbered rules evaluated in order for inbound and outbound | Subnet-level defense; insufficient alone for per-workload separation |
| Azure Network Security Group | Filters traffic by subnet or NIC using prioritized, stateful rules | Limits connection paths; requires clear priority and default rule design |
| Google Cloud VPC firewall | Rules scoped to supported resources using targets/tags/service accounts; stateful processing | Narrows traffic between workloads via targets and scoped policies |
| Kubernetes NetworkPolicy | Selects pods/namespaces, can declare ingress and egress; requires CNI support | Pod-level microsegmentation; standard L3/L4 policy does not inspect HTTP paths |

Names and scopes differ: **never copy rules from one provider to another** without checking priority order, defaults, return traffic rules, NAT, ingress/egress, and IPv6.

### 5.3. Containers, CNIs, and Pod Policies

In Kubernetes, standard **NetworkPolicy** uses selectors to target pods, alongside source/destination conditions and TCP/UDP/SCTP ports. Allow policies are typically **additive**: if multiple policies select the same pod, permitted flows are the union of allow rules rather than first-match router ACL order.

A **default-deny policy** typically selects all pods in a namespace and declares both Ingress and Egress with no allow rules. However, actual blocking depends on whether the CNI/network plugin enforces NetworkPolicy; creating a NetworkPolicy YAML alone does not filter packets on an unsupported cluster.

Using namespaces and labels makes policies easier to maintain than pod IPs, which change frequently. Control who can edit labels, create pods, grant namespace roles, and deploy policies.

### 5.4. Service Mesh and Application-Layer Policies

A service mesh can use **mTLS** to authenticate and encrypt workload-to-workload traffic while enforcing policies by service identity or L7 request attributes if supported. For instance, it can allow one identity to call an API while denying another.

**mTLS encryption does not automatically replace NetworkPolicy or host firewalls.** If workloads can connect directly over a path bypassing the proxy, define how to prevent enforcement bypass. Test both L3/L4 and L7 policies along actual traffic paths, especially with service mesh sidecars, ambient mode, `hostNetwork`, or external endpoints.

## 6. Kubernetes NetworkPolicy Examples

The following examples illustrate standard **Kubernetes NetworkPolicy** syntax. Assume:

- Namespace **orders** contains pods labeled **app: orders-api**.
- Namespace **web** contains pods labeled **app: web-api**.
- Namespace **data** contains pods labeled **app: orders-db**.
- Namespaces carry the **kubernetes.io/metadata.name** label matching their names, as on Kubernetes versions supporting this namespace label.
- The cluster CNI enforces NetworkPolicy; pod-to-pod network paths traverse the appropriate enforcement point.

### 6.1. Default Deny Ingress and Egress in Namespace orders

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy selects **all pods in the `orders` namespace**, isolating both ingress and egress if CNI supports it. For isolated pods, a newly initiated connection must be explicitly permitted by a matching policy in its direction; return traffic for permitted connections is generally handled statefully by the datapath. Do not mechanically apply a stateless ACL model requiring explicit ephemeral return ports for every CNI.

### 6.2. Allowing Only Web API to Call Orders API and Orders API to Call Orders DB

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-required-flows
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: web-api
      ports:
        - protocol: TCP
          port: 8443
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Notice how **`namespaceSelector` and `podSelector` appear inside the same list item**: both conditions must match simultaneously (a pod in the chosen namespace). Placing them as two separate list items accidentally creates an **OR**, widening allowed sources beyond intent.

This example is only **part** of the matrix: egress from Web API also needs permission in namespace `web` if source pods are isolated; ingress to Orders DB also needs permission in namespace `data` if DB ingress is isolated. Where clusters rely on DNS, telemetry, or supporting services, corresponding flows must be permitted. Do not treat this YAML as a complete production configuration.

### 6.3. Controlled DNS Allowance

When pods face default-deny egress, DNS can fail and cause applications to report name resolution errors instead of connection errors. One illustrative approach is opening egress to specific DNS pods in the system namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: orders
spec:
  podSelector: {}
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

This example must be **adapted to reality**: CoreDNS may use different labels, clusters may use NodeLocal DNSCache, or DNS egress may traverse a different IP/path; NAT, Service IPs, and CNIs also affect what destination the policy observes. Inspect your cluster's actual DNS manifests, resolution path, and CNI docs before applying. DoH/DoT queries or proxied lookups must be modeled separately.

### 6.4. Key Limitations to Know

| Issue | Explanation |
| --- | --- |
| Standard allow-only model | Standard L3/L4 Kubernetes NetworkPolicy lacks priority deny rules or standalone log actions like some firewalls |
| Additive evaluation | Another overly broad allow policy can re-open flows to selected pods; review full effective policy |
| CNI dependency | Requires a NetworkPolicy-enforcing plugin; advanced features like L7, logging, or FQDN policies depend on vendor |
| Selectors/labels | Weak RBAC or admission controls may allow label tampering to cross boundaries |
| Host/network edge cases | `hostNetwork`, node traffic, some NAT paths, or special datapaths behave differently depending on plugin |
| Does not decrypt payloads | Allowing TCP/8443 does not verify TLS/mTLS or proper authorization at the endpoint |
| IPv4/IPv6 | Ensure policies and filters cover active address families; do not assume IPv4 rules govern IPv6 |

Treat policy changes like source code changes: review YAML structure, namespaces, selectors, ports, interacting policies, and break-glass access during incidents.

## 7. Safe Microsegmentation Rollout Process

Applying default deny everywhere without inventorying dependencies breaks DNS, internal APIs, monitoring, or sign-in flows. A practical rollout separates **observing traffic**, **understanding dependencies**, **defining policy**, **testing**, **enforcing**, and **maintaining**.

### Step 1 — Identify Assets, Scope, and Owners

List workloads, environments, sensitivity levels, and business roles. Assign an **owner** to each application. Clearly mark public systems, workloads handling sensitive data, platform services, and admin tools.

Example:

| Workload | Zone | Owner | Sensitivity | Key Dependencies |
| --- | --- | --- | --- | --- |
| Web API | Web | Web team | Medium | Gateway, Orders API, DNS |
| Orders API | Application | Orders team | High | Orders DB, Payments API, DNS, logging |
| Orders DB | Data | Data team | Very high | Orders API, backups, monitoring |
| Payments API | Application | Payments team | High | Partner payment gateway, DNS, secret store |
| DNS/metrics/identity | Platform | Infrastructure team | Critical infrastructure | Authorized workloads |

Note: multiple components in the same namespace/subnet may require **different privilege levels**. Also define which sources may use management paths or edit policies.

### Step 2 — Observe Traffic and Build a Dependency Map

Collect flows from flow logs, firewall logs, CNI telemetry, service meshes, tracing, or authorized monitoring. Observe at least major business scenarios: login, data read/write, app deployment, scheduled jobs, backup/restore, error handling, scale-out, and failover.

Each record should capture enough fields to explain the flow:

~~~text
timestamp, environment, source_workload, source_identity,
destination_workload, destination_identity, protocol, destination_port,
direction, observed_action, purpose, owner
~~~

Do not copy payloads, tokens, or personal data into dependency maps unnecessarily. For services with dynamic addresses, prefer **service/identity** identification rather than assuming an observed IP is permanent.

**Pitfall to avoid:** treating every observed flow as legitimate. An anomalous session during observation could be a misconfiguration or unauthorized activity. Every flow to be permitted needs a business rationale and an accountable owner.

### Step 3 — Classify and Design Policies

Categorize observed traffic into:

1. **Required**: necessary for approved business or operations; create an allow rule.
2. **Unnecessary**: no valid requirement; target for deny.
3. **Unknown**: unclear purpose; investigate with owner before deciding.
4. **Temporary**: migration or incident workaround for a limited time; specify conditions, expiration, and approver.

Design policies around **source identity → destination identity → protocol/port**, optionally adding environment, namespace, tags, or L7 requirements. Define enforcement boundaries so traffic cannot bypass policy via alternate paths.

### Step 4 — Evaluate Policies Before Blocking

If the platform offers **simulation, audit-only, or policy recommendation**, use them to preview impact. Do not assume standard Kubernetes NetworkPolicy provides a dry-run mode for **actual packet behavior**: validating YAML schema does not prove connections will work once enforced.

In a representative test environment, verify against the matrix:

- Permitted flows connect and complete business operations.
- Unauthorized flows are rejected at the expected enforcement point.
- DNS, telemetry, health checks, certificates, backups, cron jobs, and admin flows operate as designed.
- Bidirectional connections, return traffic, and TCP/UDP/ICMP flows work appropriately.
- New pods, new IPs, scale-out, rolling updates, and failover continue adhering to policy.

### Step 5 — Gradual Rollout, Monitoring, and Rollback Readiness

Start with one service or workload group having clear dependencies. Enable granular policies, monitor connection errors and business metrics, and expand group by group. Prepare config snapshots, out-of-band admin access if available, a rollback plan, and rollback criteria before applying impactful changes.

Rollback is a **targeted recovery of a specific change**, not permanent deletion of all policies. After rolling back, pinpoint the missing flow, add a narrowly scoped rule, and retest.

### Step 6 — Maintain, Review, and Update

Microsegmentation is a **living** policy set. Review triggers include splitting services, cloud migrations, CNI changes, new namespaces, service mesh rollouts, DNS changes, observability updates, new APIs, and partner-shared workloads.

Track unused rules, expired exceptions, overly broad policies, label drift, and divergence between desired and effective configurations. Version changes via Git/IaC or equivalent configuration management.

## 8. Verification via Network and Application Tests

A successful test **is more than just a ping or TCP handshake**. Verify the exact source–destination pair, protocol/port, business intent, and protected boundary.

### 8.1. Reference Test Suite

For the architecture in Section 4, build a test suite:

| Test | Source → Destination | Properties | Expected | Verification Method |
| --- | --- | --- | --- | --- |
| T01 | Gateway → Web API | TCP/8443 | ALLOW | TCP/TLS succeeds, valid request processed |
| T02 | Web API → Orders API | TCP/8443 | ALLOW | Permitted endpoint accessed; no unexpected drops |
| T03 | Orders API → Orders DB | TCP/5432 | ALLOW | DB connects with proper identity/permissions |
| T04 | Web API → Orders DB | TCP/5432 | DENY | Connection fails per policy |
| T05 | Payments API → Orders DB | TCP/5432 | DENY | No direct connection path |
| T06 | Web API → Payments API | TCP/8443 | DENY | Only Orders API calls Payments API by design |
| T07 | Orders API → DNS Resolver | UDP/TCP 53 | ALLOW if needed | DNS lookup succeeds via approved resolver |
| T08 | Workload → other workload's admin port | TCP/22 | DENY | No lateral pivot to admin interface |
| T09 | New Orders API after scale-out → Orders DB | TCP/5432 | ALLOW | New identity/label matched properly by policy |
| T10 | Guest network → Orders API | TCP/8443 | DENY | Cannot bypass edge and access boundaries |

For auditability, record **origin**, **destination**, **identity/pod/VM**, **timestamp**, **observed result**, **rule/flow log**, and **tester**. A timeout alone does not prove policy blocked the flow: it could be bad routing, no listener, DNS failure, or TLS error.

### 8.2. Observation Tools in a Lab Environment

With authorized read access to a Kubernetes cluster, inspect existing policies:

~~~bash
kubectl get networkpolicy -A
kubectl describe networkpolicy default-deny -n orders
kubectl describe networkpolicy orders-api-allow-required-flows -n orders
kubectl get pods -n orders --show-labels
kubectl get namespaces --show-labels
~~~

These commands only read **configuration and labels**; they do not prove packets are blocked. To test enforcement, use an authorized test pod in the lab environment, initiate protocol-accurate connections to target hosts/ports per the matrix, and compare CNI or flow logs:

~~~text
Source:       web-api in namespace web
Destination:  orders-api in namespace orders
Protocol:     TCP
Dest port:    8443
Expected:     ALLOW

Source:       web-api in namespace web
Destination:  orders-db in namespace data
Protocol:     TCP
Dest port:    5432
Expected:     DENY
~~~

Never use a test pod with special privileges, `hostNetwork`, or policy exemptions and treat its result as representative of normal workloads. In Kubernetes, **both source pod egress and destination pod ingress must be considered**, depending on which policies isolate each side.

### 8.3. Testing the Network Layer vs. the Application Layer

Suppose a client successfully connects over TCP/8443 to Orders API. Separate three questions:

1. **Network:** Did the filter allow the right source to call the right destination?
2. **Transport/security:** Did TLS verify the certificate, hostname, and peer identity properly?
3. **Application:** Was the request authenticated and authorized for that specific order?

A successful TCP connection does not prove application authorization is sound. Conversely, HTTP 403 proves the request reached the application and was evaluated at an upper-layer authorization check; do not automatically conclude microsegmentation failed.

## 9. Detecting Misconfigurations and Troubleshooting

### 9.1. Common Causes

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| API errors calling dependencies after default deny | Missing egress/ingress to dependent API | Flow matrix, source/dest selectors, actual ports |
| DNS fails to resolve after blocking egress | Missing UDP/TCP 53 or alternate DNS path | DNS resolver, NodeLocal DNSCache, CNI, flow logs |
| One pod allowed while another pod of same app blocked | Different labels, namespace, or wrong policy selector | Pod labels, namespace labels, selectors, deployment templates |
| Rule works in one environment but not another | Different CNI or cloud policy, NAT/routing differences | Effective policy, plugin, source/dest seen at enforcement point |
| Connectivity lost after rolling update | IP changed while rule relied on static IP | Use proper identity/label/group; verify new endpoints |
| Request succeeds despite default-deny | CNI not enforcing; another allow policy; off-path traffic | Effective policies, datapath, hostNetwork, flow logs |
| Only IPv4 blocked | IPv6 still has an open connection path | Inspect dual-stack and IPv6 policies |
| App slow or timing out | Auxiliary flow blocked, state table/timeout, or DNS | Trace secondary flows, forward/return packets, and metrics |
| Log overload after increasing monitoring | Flow logs too verbose, missing retention/sampling | Right-size collection, restrict access, filter sensitive fields |

### 9.2. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Flow misses expectation"] --> B{"Correct source/destination identity?"}
    B -- "No" --> B1["Check labels, namespace, tags, workload"]
    B -- "Yes" --> C{"Route and DNS correct?"}
    C -- "No" --> C1["Check DNS, routes, NAT, service endpoints"]
    C -- "Yes" --> D{"Every enforcement point allows?"}
    D -- "No" --> D1["Inspect ingress, egress, CNI, SG, host firewall"]
    D -- "Yes" --> E{"Transport/TLS working?"}
    E -- "No" --> E1["Check listener, certificates, return connectivity"]
    E -- "Yes" --> F{"Authorization and app logic correct?"}
    F -- "No" --> F1["Check identity and API permissions"]
    F -- "Yes" --> G["Correlate logs, traces, and test cases"]
~~~

Always trace along the **actual traffic path**. A packet may traverse cloud security groups, host firewalls, CNI policies, and proxies; an allow at one layer does not override blocks at other layers. For cross-node connections, inspect overlay/underlay, NAT, load balancer paths, and platform system services.

### 9.3. Useful Metrics

- **Expected blocked flows**: demonstrates isolation per test cases—more drops is not inherently better.
- **Failed legitimate business flows**: top priority because they impact customers and operations.
- **Overly broad rules**: e.g., allow-all inside data zones, admin ports open from many sources.
- **Rules without owner/expiration**: risk of unreviewed policy sprawl.
- **Unused rules or selectors**: candidates for removal after confirming no scheduled jobs or failovers depend on them.
- **Unexpected changes**: modified policies, altered workload labels, or expanded policy-editing rights.
- **Residual risk**: count of direct/indirect paths able to reach sensitive data, paired with application protections.

Statistics are meaningful only when gathered from the right points over representative operational windows. Protect telemetry via access controls, redaction of sensitive fields, and appropriate retention.

## 10. Example: Evaluating Lateral Movement Scope Reduction

Imagine 5 workloads A, B, C, D, and DB in the same subnet. Before segmentation, every workload could open direct connections to every other listening workload. After segmentation:

~~~mermaid
flowchart LR
    A["Gateway"] --> B["Web"]
    B --> C["Orders"]
    C --> D["Payments"]
    C --> DB[("Orders DB")]
~~~

Desired policy retains only **edges with a business rationale**. If Web is compromised, filtering blocks direct connections to DB and Payments. Yet Web retains a legitimate path to Orders, and Orders has paths to Payments/DB. Hence, **fewer network edges do not automatically prove zero indirect attack paths**.

Blast-radius evaluation should examine:

1. **Direct reachability**: which services can a compromised workload connect to?
2. **Reachability via intermediary services**: do intermediate workloads expose APIs permitting over-privileged actions?
3. **Identity and permissions**: what privileges do tokens, service accounts, IAM roles, and database accounts hold?
4. **Readable data/keys**: even without direct DB connectivity, can a legitimate API return sensitive content?
5. **Monitoring points**: can unusual call chains, data exports, or policy changes be detected?

Microsegmentation shrinks the attack surface and raises the cost of lateral movement, but **per-service authorization** is required to truly contain the impact of a compromised workload.

## 11. Combining Microsegmentation with Other Defense Layers

| Defense Layer | Specific Goal | How They Work Together |
| --- | --- | --- |
| VLAN/VPC/subnet and zone firewalls | Separate major networks, route, filter perimeters | Microsegmentation further restricts flows between same-zone workloads |
| NAC/802.1X, VPN, ZTNA | Control device/user network entry or service access | Prevent admitted sessions from implicitly reaching all workloads |
| TLS/mTLS, workload identity | Encrypt and authenticate connection endpoints | Protect contents over flows already allowed by network policy |
| IAM/RBAC, API authorization | Decide what an identity can do to a resource | Prevent API abuse over legitimately open network ports |
| DNS security, egress policy | Restrict/observe queries and outbound connections | Prevent workloads from arbitrarily contacting unapproved resolvers or endpoints |
| IDS/IPS, EDR, WAF | Detect/block anomalous behaviors and exploits | Supply telemetry on permitted paths whose payloads network policy cannot inspect |
| Secrets management, logging, DLP | Guard secrets, detect leaks, protect data | Limit damage if a service retains legitimate data access |
| Cloud IAM and config governance | Protect rights to edit tags/policies, logs, cloud assets | Prevent unauthorized widening of segmentation boundaries |

Never rely on one technology for everything. For instance, **mTLS provides peer identity and encryption**, yet network policies are still needed to cut unnecessary reachability. **NetworkPolicy permits TCP connections**, yet does not decide whether a user may read another customer's invoice.

### 11.1. Protecting Policy Management Points

Policy controllers, cloud management APIs, and the Kubernetes control plane are critical assets. If an account can edit policies or workload labels, an attacker can relax segmentation. You should:

- Restrict permissions to edit policies, namespace labels, pod labels, and security groups.
- Apply review/change control to data-zone and admin-port modifications.
- Audit changes to policies, identities, IAM, and admission rules.
- Store versioned policies to detect drift and restore when needed.
- Separate duties between the requester of connectivity and the approver widening access per organizational workflow.

### 11.2. Wireless Networks, IoT, and Legacy Systems

Not every device supports agents, CNIs, or mTLS. For **guest Wi-Fi, IoT, OT, and legacy apps**, combine VLAN/zone segmentation with internal firewalls and protocol-aware gateways, restricting management ports and mandatory connections. Agentless assets must still appear in dependency maps and threat models.

## 12. Decision-Making Scenarios

### Scenario A — Default Deny Applied, Orders Cannot Be Saved

After applying policies in namespace `orders`, Orders API still receives requests but logs failures reaching the database.

**Analysis:** verify namespaces/labels of Orders API and DB, Orders API egress rules, DB ingress rules, port TCP/5432, and the CNI path. If DNS or a secret store sits in between, check those auxiliary flows. Do not fix with allow-all; add a precise allowlist from Orders API to Orders DB and retest.

### Scenario B — New Pod Reaches DB While Old Pod Is Blocked

A new deployment was labeled `app: orders-api` and gained DB reachability, even though the owner intended that label only for approved workloads.

**Analysis:** inspect RBAC rights to create/edit pods and labels, admission controls, and deployment sources. If anyone can attach labels to inherit network privileges, label-based policy loses much of its security value. Require verified identities and controlled deployment pipelines.

### Scenario C — Kubernetes Policies Are Correct, Yet a VM Still Reaches DB

Namespace `data`'s NetworkPolicy blocked other pods, yet a VM outside the cluster still connects directly to the DB IP/port.

**Analysis:** pod NetworkPolicy does not govern all external networks. Evaluate cloud security groups, host firewalls, routes, subnet policies, and where the DB actually runs. Check every path to data, including VPN networks, backup systems, and operations tools.

### Scenario D — Observability Stops After Tightening Egress

The application operates normally, yet metrics and traces stop arriving at the monitoring system.

**Analysis:** pinpoint the exact collector endpoint, protocol, port, and identity. Add an allow rule only for the approved monitoring service; confirm telemetry payloads do not unnecessarily leak tokens or personal data.

## 13. Comprehensive Practice Exercise

Model a hypothetical system consisting of **Gateway**, **Web API**, **Orders API**, **Payments API**, **Orders DB**, **DNS Resolver**, **Metrics Collector**, an **admin bastion**, and a **third-party cloud service**.

Requirements:

1. Draw a DFD separating edge, application, data, management, and cloud; mark trust boundaries, protocols, and TLS termination points.
2. Build a matrix of at least **10 flows**, including core business flows, DNS/telemetry, management, Internet egress, and flows that must be blocked.
3. Write default-deny policies at the workload/namespace level and justified allow rules. If using Kubernetes, specify **both source egress and destination ingress** when both sides are isolated.
4. Design **5 allow tests and 5 deny tests** with source location, port, identity, expected outcome, and evidence sources.
5. Simulate Web API compromise: what can it connect to directly? Is there still an indirect path through Orders API? What cases must Orders API authorization reject?
6. Propose a rollout plan for an environment with live data: observation, testing, limited rollout, rollback, and post-change review.

**Self-assessment criteria:** no unjustified allow-all rules; every path to the database evaluated; policies have owners; DNS/metrics/backups addressed; each flow has a concrete test; residual application and service-account risks documented.

## 14. Review Questions

**Question 1.** Why might placing Web API and Orders DB in two different subnets still fail to protect the DB?

*Hint:* If the inter-subnet firewall allows an overly broad source range, or another host/route provides a path, the DB remains reachable. Accurate destination policies and data-tier protections are required.

**Question 2.** Can a NetworkPolicy block requests from the entire Internet to a service running outside Kubernetes?

*Hint:* No. Standard NetworkPolicy governs pod traffic within CNI scope; it does not replace perimeter firewalls or cloud policies for external cluster resources.

**Question 3.** With default-deny in place in namespace `orders`, can a new broad allow policy increase network permissions?

*Hint:* Yes. NetworkPolicy rules are additive; evaluate the effective outcome of **all** policies selecting a pod.

**Question 4.** Does mTLS guarantee Web API cannot read unauthorized order data?

*Hint:* No. mTLS authenticates/encrypts the connection; Orders API must still check business authorization on each request.

**Question 5.** Why shouldn't policies rely solely on pod IPs?

*Hint:* Pods change IPs during deployments or scaling; grouping workloads via managed identities/labels/tags improves maintainability, provided metadata modification rights are protected.

**Question 6.** After applying microsegmentation, an API request returns HTTP 403. Can we conclude the CNI blocked the connection?

*Hint:* No. HTTP 403 typically indicates the request reached an HTTP component and was rejected by an upper-layer authorization policy. Check the network path, response source, and application logs.

## 15. Takeaways

- **Microsegmentation** separates connection rights by workload/service, focusing on curbing lateral movement and blast radius in east–west traffic.
- **Subnet/zone segmentation** and **workload microsegmentation** complement each other; verify that real traffic actually passes through the chosen enforcement points.
- **Default deny + need-based allowlists** require a dependency map, trustworthy workload identification, and review of baseline flows like DNS, metrics, backups, and management.
- Standard **Kubernetes NetworkPolicy** is an L3/L4 model for pods with additive allow rules requiring CNI support; it lacks built-in priority deny rules or L7 authorization.
- **TLS/mTLS, IAM, authorization, IDS/IPS, and logging** address risks network policies cannot solve, especially abuse of permitted flows.
- **Testing both allows and denies**, checking label/policy drift, reviewing exceptions, and preparing rollbacks are ongoing operational requirements so segmentation stays both secure and reliable.
