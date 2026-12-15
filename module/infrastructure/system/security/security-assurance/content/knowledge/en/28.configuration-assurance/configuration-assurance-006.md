# Network Configuration

A company operates a multi-tenant document management SaaS. The intended architecture is clear: the Internet may reach only the API Gateway over HTTPS; the application may connect only to the database, message queue, and required internal services; the database has no public IP address; and the export worker may reach only object storage and approved destinations. Infrastructure is largely managed via Infrastructure as Code (IaC), and the cloud dashboard shows firewall rules have been created.

During a pre-release check, the team discovers a temporary security group allowing database access from a broader network than intended; a Kubernetes namespace not enforcing NetworkPolicy because the network plugin does not support enforcement; and a worker still able to reach the Internet via NAT even though architecture docs state "no egress." The design diagram looks right and the IaC files look right, yet **actual connectivity paths** no longer satisfy security objectives.

This is the problem of **network configuration** in **configuration assurance**: proving that rules for traffic, trust zones, routing, and communication protection are **properly defined, applied, and operating**—not merely present in a configuration file.

Within the **SECURITY_SECURITY_ASSURANCE** module, network configuration is part of an evidence-backed assurance chain: **security objective → threat/risk → security requirement → network control → desired configuration → effective configuration → verification → evidence → finding/remediation → assurance decision**. This lesson focuses on evaluating application, cloud, and container networking from the perspectives of developers, operators, and security reviewers.

## 1. What is network configuration?

**Network configuration** is the set of settings determining **which components may communicate with which components, over what paths, on which protocols/ports, and under what protection conditions**. It may include IP addresses/CIDRs, subnets, VLANs, routes, ACLs, firewalls, security groups, NAT, load balancers, API gateways, proxies, DNS, TLS, Kubernetes NetworkPolicies, service meshes, and outbound connectivity policies.

**Network configuration assurance** is the process of establishing **well-founded confidence** that these configurations meet security objectives, are enforced across the protected scope, and are maintained as the system changes.

### 1.1. Distinguishing desired, applied, and observed configurations

| State | Question to answer | Example evidence | Limitations |
| --- | --- | --- | --- |
| **Intended / desired** | What do architecture and policy intend? | Threat model, network matrix, IaC | Does not prove the environment matches |
| **Declared** | What do the configuration files state? | Terraform, Kubernetes YAML, firewall policies | May be undeployed or overridden |
| **Applied / effective** | Which controls are actually in effect on resources? | Cloud APIs, cluster policies, route/firewall snapshots | May miss another layer in the datapath |
| **Observed** | What traffic is allowed/blocked in verified scenarios? | Connectivity tests, flow logs, metrics | Proves only tested paths and timestamps |
| **Assured** | Does the evidence set support the claim for the defined scope? | Evidence matrix, reviews, risk decisions | Assumptions and residual risks remain |

Having a `deny` rule in a YAML file does not mean packets are actually blocked. Check which mechanism enforces the rule, which targets are selected, whether another policy layer interferes, and whether bypass routes exist.

### 1.2. Related security objectives

- **Confidentiality:** prevent unauthorized components or actors from accessing services/data.
- **Integrity:** restrict control, management, and data-modification paths.
- **Availability:** limit blast radius, network dependencies, and service-disrupting changes.
- **Least privilege:** open only connections required for business purposes.
- **Segmentation:** reduce lateral propagation across trust zones.
- **Observability:** retain logs, signals, and audit trails when configs change.
- **Recoverability:** maintain change workflows, rollback/roll-forward, and post-fix verification.

Networking does not replace application authentication and authorization. For instance, allowing an API to connect to a database does not mean every query is authorized to read another tenant's data.

## 2. Layers to observe in a network architecture

A request path can traverse multiple control types.

```mermaid
flowchart LR
    U["Internet user"] --> DNS["DNS / CDN / WAF"]
    DNS --> LB["Load Balancer / Ingress"]
    LB --> API["API workload"]
    API --> DB[("Database")]
    API --> MQ[("Message queue")]
    MQ --> W["Export worker"]
    W --> OBJ[("Object storage")]
    API --> IDP["Identity provider"]
    API -. "Egress via NAT/proxy?" .-> EXT["External service"]
```

When evaluating, identify **which controls lie on the actual datapath**:

| Layer | Typical configuration elements | Common risks |
| --- | --- | --- |
| **Addressing and subnets** | IPs, CIDRs, subnets, VLANs, VPC/VNet | Overlapping ranges, mis-zoning, unintended access paths |
| **Routing** | Route tables, peering, VPN, transit gateway, BGP | Cross-zone reachability overlooked by the security model |
| **L3/L4 packet filtering** | Firewalls, ACLs, cloud security groups | Overly broad CIDRs/ports, missing outbound rules |
| **L7 / gateway** | Reverse proxies, WAFs, API gateways | Unintended public routes, gateway bypasses |
| **Naming and resolution** | Internal/public DNS, resolvers, split-horizon | Wrong addresses returned, shadow endpoints, rogue resolvers |
| **Communication protection** | TLS, mTLS, certificates, trust bundles | Missing peer validation, expired certs, plaintext hops |
| **Workload networking** | Kubernetes Services, NetworkPolicy, CNI, service mesh | Wrong namespace/pod selectors, unenforced policies |
| **Egress and external links** | NAT, proxies, endpoint policies, destination allowlists | SSRF, exfiltration, contacting unapproved endpoints |
| **Management and observability** | Bastions, VPNs, private endpoints, flow logs | Management plane exposed to Internet, missing audit trails |

**Defense in depth** means multiple controls reinforce each other. A security group may restrict the database port, yet database authentication, least-privilege queries, and logging remain necessary. Conversely, a WAF does not protect a direct internal path to a service if that route bypasses the WAF.

## 3. Network baseline and connectivity matrix

A **baseline** documents how the network *must* behave. Baselines must derive from business needs, security requirements, and trust boundaries—not by copying all currently observed connections and assuming they are valid.

### 3.1. Network connectivity matrix

| Source | Destination | Protocol/port | Purpose | Default decision |
| --- | --- | --- | --- | --- |
| Internet | Public gateway | HTTPS/TCP 443 | Users accessing API | Controlled ALLOW |
| Internet | Database | PostgreSQL/TCP 5432 | No direct justification | DENY |
| Gateway | Document API | HTTP/TCP 8080 inside trusted net or TLS per design | Forward requests | Workload-scoped ALLOW |
| Document API | Database | PostgreSQL/TCP 5432 | Metadata | Service/identity-scoped ALLOW |
| Document API | Message queue | Broker port per deployment | Enqueue export jobs | Conditional ALLOW |
| Export worker | Test object storage/private endpoint | HTTPS/TCP 443 | Read/write results | Destination-scoped ALLOW |
| Export worker | Any Internet | Any port | No approved need | DENY |
| Admin workstation | Management API | HTTPS/TCP 443 via VPN/ZTNA/bastion | Operations | Identity and admin-path ALLOW |
| Any workload | Approved DNS resolver | DNS UDP/TCP 53 or org protocol | Name resolution | Bounded ALLOW |

Service names, ports, and decisions above are illustrative. In real applications, never assume `8080` is safe merely because it is internal; if the path requires encryption/authentication under the threat model, apply TLS or equivalent protection.

### 3.2. Fields recommended for each flow

An assurance-ready connectivity record typically contains:

- immutable flow ID;
- source/destination by **service identity**, subnet/CIDR, and environment where needed;
- direction (ingress/egress), protocol/port, and connection type;
- business justification and security requirement;
- owners of both ends, approver, and expiration if temporary;
- implementing rule or policy (ID, repository path, version);
- positive/negative verification criteria;
- data classification traversing the path, encryption/authentication requirements;
- logging/monitoring and reassessment conditions;
- exceptions and residual risk.

Do not rely solely on IPs to identify workloads in dynamic systems: pods, instances, and services change IPs. Use labels, security group references, workload identities, or service discovery where supported, while also controlling who may modify those labels/identities.

### 3.3. Baselines must be scoped

A production policy does not automatically apply to staging, and vice versa. Baselines must specify the environment, region, cloud account, cluster, namespace, or physical network they govern. Across multiple regions, check each deployment or provide sound justification for inference.

## 4. Network segmentation and trust boundaries

**Network segmentation** divides a system into zones with different trust levels and access rights. The objective is to shrink the attack surface and **limit lateral movement** if a component is compromised.

Example zones:

- **Public edge:** CDN/WAF/gateway accepting Internet traffic.
- **Application:** API/business services, exposing only required ports.
- **Data:** databases, caches, object storage/private endpoints.
- **Management:** control plane, bastions, monitoring, CI/CD administrative access.
- **Build/CI:** runners, registries, signing systems; separated from runtime.
- **Third-party integrations:** approved destinations with egress controls.
- **Tenant isolation:** usually requires additional application/data-layer authorization; never assume each tenant has a separate network.

### 4.1. Default deny and controlled allowlists

At each boundary, a common strategy is **deny by default, allow explicit required flows**. Yet specify which control is under discussion:

- Traditional firewalls may use chain default policies;
- Cloud security groups typically allow via rules and behave statefully per provider;
- Network ACLs may be stateless, requiring return-traffic rules;
- Kubernetes NetworkPolicy uses a **directional isolation and additive allow-rule model**;
- Service meshes may enforce L7 policies beyond NetworkPolicy.

Thus, saying "default deny is enabled" is **insufficient** without stating **which targets and traffic directions** are actually isolated, whether the engine enforces it, and whether other layers create bypasses.

### 4.2. Microsegmentation

Microsegmentation restricts connectivity down to individual workload groups or services rather than trusting entire subnets. For example, two services in the same namespace can be restricted based on labels and policies, provided the network stack supports it.

Effectiveness depends on workload identity integrity, policy enforcement mechanisms, and label governance. If any pod can self-assign `role=trusted` and policies permit all pods with that label, the boundary weakens.

### 4.3. Zero Trust is more than "adding subnets"

Zero Trust emphasizes **never granting trust based solely on network location**, instead combining identity authentication, conditional checks, least privilege, and monitoring. Segmentation helps reduce blast radius, yet does not replace:
- service-to-service authentication;
- resource/tenant authorization;
- protection of sessions, secrets, and data;
- device or workload posture evaluation where required;
- logging and anomaly detection.

## 5. Ingress configuration: controlling inbound paths

**Ingress** covers traffic entering a network or workload. In web/API architectures, the path commonly flows Internet → DNS/CDN/WAF → load balancer/ingress → service → pod/process.

### 5.1. Principles to verify

1. Expose only genuinely required endpoints.
2. Admin, metrics, debug, and database ports are not accidentally exposed.
3. Routes to internal services do not bypass mandatory gateways/proxies.
4. TLS is configured and verified where needed; redirect HTTP to HTTPS if required by policy.
5. Client IP/header trust chains are defined; do not blindly trust `X-Forwarded-*` from the Internet.
6. Backend services accept connections only from defined upstream gateways/sources.
7. Health checks disclose minimal information and hold appropriate privileges.
8. IPv6 listeners, secondary addresses, backup regions, and alternate ports are also evaluated.
9. Endpoint authentication/authorization remains enforced by the service or designated control, not solely the gateway.

### 5.2. Common mistake: public origin bypassing WAF

A deployment team believes all requests traverse the CDN/WAF. Yet the origin load balancer or backend host retains a public IP accepting direct Internet connections. If WAF is a mandatory control, this is a **bypass** even if the CDN is configured properly.

Check routes, origin-accepted sources, DNS aliases, host headers, and backend policies. If using a secret header or service identity between CDN and origin, evaluate spoofing risk and rotation; a single static secret header may be insufficient.

### 5.3. L7 authorization differs from L3/L4 filtering

A firewall permitting TCP 443 from users to the gateway does not govern which documents a user can view. Even if an API is reachable only from an internal subnet, a compromised workload in that subnet can still call the API. Service authentication and policy-driven authorization at the application layer remain essential.

## 6. Egress configuration: controlling outbound paths

**Egress** is traffic leaving a workload/network toward external or other destinations. It is often overlooked because teams focus on blocking inbound Internet requests.

### 6.1. Why egress matters

If a worker processing untrusted data can open outbound connections to arbitrary addresses, an SSRF flaw or compromise enables connections to unintended services, metadata endpoints, or attacker-controlled exfiltration targets.

Egress controls should examine:
- destinations/services genuinely needed for business logic;
- DNS resolvers and how hostnames resolve to IPs;
- proxies, NAT, private endpoints, and bypass routes;
- workload permissions and outbound data sensitivity;
- dynamic endpoints/CDNs spanning multiple IPs;
- outbound traffic telemetry and violation alerts.

### 6.2. "Deny all Internet" does not mean zero egress

A worker may still connect via a NAT gateway, HTTP proxy, service mesh egress gateway, VPN, or private route. Conversely, a service without a public IP can still reach the Internet through NAT.

**Do not equate "private subnet" with "no egress path."** Inspect route tables, NAT/proxies, security rules, DNS, and effective behavior across each layer.

### 6.3. Egress allowlists and destination-identity restrictions

For fixed destinations, subnet/security group references or private endpoints work well. For external services using dynamic hostnames, plain IP allowlists are fragile; use FQDN-aware proxies or policies, mTLS, or identity-based controls where supported.

Not every standard Kubernetes NetworkPolicy implementation supports FQDN allowlists. Avoid writing configs as if `toFQDNs` were part of standard NetworkPolicy when it is a CNI-specific extension.

### 6.4. DNS is part of egress policy

Allowing DNS solely to an approved resolver does not prove all subsequent connections are valid. An endpoint might connect directly by IP, tunnel through a proxy, or use DNS-over-HTTPS if permitted. Document the full policy rather than treating "block UDP 53" as complete destination control.

### 6.5. Protecting cloud metadata and sensitive internal targets

In the cloud, metadata services or internal management endpoints can hold sensitive data depending on settings and permissions. Apply platform-supported protections (such as metadata configuration, least privilege, workload identity, and appropriate network restrictions) rather than placing one IP on a denylist and assuming all paths are blocked.

## 7. Cloud networking: security groups, ACLs, routes, and private endpoints

In the cloud, multiple controls interact to form the actual connectivity path. Understand **layer-by-layer semantics** for the specific provider and deployment environment.

### 7.1. Cloud security groups

Security groups filter traffic to/from attached resources. On **stateful** platforms, return traffic for an allowed session may be handled differently from a new inbound rule. Always consult provider documentation and actual configs; never assume all firewalls are stateful.

A rule like:

`Ingress TCP 5432 from 0.0.0.0/0`

is a high-risk signal when attached to a production database, even if the host has no public IP at review time. Because routes or addresses can change, evaluate against **intent and least privilege**, not just present reachability.

### 7.2. Network ACLs may be stateless

With stateless ACLs, evaluate both directions of communication and appropriate ephemeral return ports. Never copy stateful security group logic into an ACL and expect the application to work.

For example, restricting egress to a database port while omitting the required return-path rule causes confusing connection failures. Opening "all return ports" indiscriminately also requires architectural evaluation rather than ad hoc edits.

### 7.3. Route tables, peering, transit, and NAT

Routes are not application-layer permissions, yet they dictate **reachable paths**. A new route to a peered network can expand the reach of an overly broad firewall rule. Check:
- bidirectional routes between source and destination where needed;
- which assets peering/transit/VPN connects to;
- whether NAT/proxies permit unexpected outbound traffic;
- local/blackhole/overlapping CIDRs;
- whether tested network paths match actual production paths;
- dynamic or provider-managed routes.

### 7.4. Private endpoints

Private endpoints can avoid traversing the public Internet to reach a cloud service. Still inspect DNS, routes, endpoint policies, service permissions, and actual egress. **"Private" does not mean "application-authorized"**: if a principal holds broad rights or routes to another endpoint remain open, data can still be accessed improperly.

## 8. Kubernetes NetworkPolicy: understand semantics before writing YAML

**Kubernetes NetworkPolicy** is an API for describing traffic policies between pods and network destinations. It requires a **network plugin/CNI that actually supports and enforces NetworkPolicy**. Creating a YAML object successfully **does not guarantee traffic is blocked**.

### 8.1. Commonly misunderstood rules

- NetworkPolicies apply to **pods selected by `podSelector`** within the policy's namespace.
- Policies **allow** traffic via rules; allow rules from multiple policies combine additively. Standard NetworkPolicy has no "explicit deny" rule with traditional firewall precedence.
- **Ingress isolation** and **egress isolation** are evaluated independently based on `policyTypes` and policies selecting the pod.
- For pod-to-pod traffic, when both source egress and destination ingress are isolated, the flow must be permitted on both sides.
- Empty selectors, namespace selectors, and pod selectors have distinct meanings; YAML indentation errors can drastically alter scope.
- Service IPs, NAT, hostNetwork, node-originating traffic, and egress to external endpoints vary by CNI/cluster; inspect the actual datapath.
- NetworkPolicy does not provide mTLS, service authentication, or application-layer authorization.

### 8.2. Example: default deny ingress/egress in a test namespace

Suppose a dedicated test namespace is `docs-test` and CNI enforcement has been confirmed:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: docs-test
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy **isolates pods in the namespace for both ingress and egress under NetworkPolicy semantics**, except for traffic allowed by other policies or datapath/CNI exceptions. Applying it can break DNS, health checks, metric scraping, or service flows unless required allow rules are added.

**Never apply a default-deny sample directly to production without a flow inventory, testing, a change plan, and a recovery path.**

### 8.3. Example: allowing API ingress only from gateway and egress to DB/DNS

The following NetworkPolicy selects pods `app: document-api` in namespace `docs-test`. It illustrates:
- ingress TCP 8080 only from labeled gateway pods in namespace `edge-test`;
- egress TCP 5432 to labeled DB pods in namespace `data-test`;
- egress DNS UDP/TCP 53 to labeled resolver pods as defined.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-allow-required
  namespace: docs-test
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-test
          podSelector:
            matchLabels:
              app: edge-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data-test
          podSelector:
            matchLabels:
              app: documents-db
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

This is a **conditional illustration**, not a complete production manifest. Verify actual namespace/pod labels; `k8s-app: kube-dns` does not exist in every cluster, and DNS may run on node-local resolvers or use another architecture. The API may also require message queues, IdP, object storage, telemetry, and health check paths. Where those flows are required, design and test rules per requirements prior to rollout.

If the DB namespace has **ingress isolation**, the DB side also needs a policy permitting the appropriate API source. Do not assume an API egress rule alone opens bidirectional connectivity under all setups.

### 8.4. Selector mistakes can drastically change scope

In NetworkPolicy, the structure:

```yaml
# Illustrates SEMANTIC DIFFERENCE; not a complete policy.
# One peer item containing both namespaceSelector and podSelector:
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: edge-test
    podSelector:
      matchLabels:
        app: edge-gateway

# Two separate peer items act as logical OR and are typically broader:
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: edge-test
  - podSelector:
      matchLabels:
        app: edge-gateway
```

The first intends to select gateway pods **within the specific namespace**; the second may allow **all pods in namespace edge-test** OR gateway-labeled pods in the policy's own namespace, depending on selector semantics. This is why both YAML structure review and live connectivity testing are essential.

### 8.5. Negative testing is mandatory

After applying policies in an authorized environment, verify:
- approved gateway **can connect** to API 8080;
- pods outside approved sources **cannot connect** to API 8080;
- API **can connect** to DB on the right port;
- an API pod **cannot connect** to unneeded DB management ports;
- API **cannot reach** Internet destinations outside the baseline;
- DNS and permitted business dependencies continue working;
- errors/timeouts are interpreted accurately: could be service down, DNS failure, policy, or route—never assume every timeout is a security deny.

**Positive controls and negative controls must go together.** If the target service is down, both allowed and forbidden requests fail; never claim the network policy properly protected the target.

## 9. Terraform and Infrastructure as Code

IaC enables review and repeatability of network baselines, yet **valid source code does not prove running state matches**. Network assurance requires comparing declared config against effective configuration and network behavior.

### 9.1. Example: tightly scoped Terraform security group

The AWS snippet below illustrates only how to express rules with bounded sources/destinations. It **omits full Terraform providers, VPC, subnets, database security groups, and variable provisioning**:

```hcl
# Illustrative only; do not apply directly without reviewing IaC/architecture.
resource "aws_security_group" "document_api" {
  name        = "document-api-restricted"
  description = "Permit only approved API inbound traffic"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "from_gateway" {
  security_group_id            = aws_security_group.document_api.id
  referenced_security_group_id = var.gateway_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  description                  = "API inbound from approved gateway SG"
}

resource "aws_vpc_security_group_egress_rule" "to_database" {
  security_group_id            = aws_security_group.document_api.id
  referenced_security_group_id = var.database_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Approved DB connection"
}
```

**Important:** verify default/out-of-band rules, provider version, SG reference permissions, database-side ingress, routes, DNS, and other actual egress paths. If Terraform resources or modules attach additional egress rules—such as a default allow-all or rules from another module—the outcome may be broader than the snippet. Inspect full effective security groups/ENI associations rather than a single HCL excerpt.

### 9.2. Policy-as-code to prevent dangerous rules

Organizations can run IaC plan checks to detect:
- DB resources exposing administrative ports to the Internet;
- security groups with `0.0.0.0/0` or `::/0` on prohibited ports;
- public load balancers for services in the data zone;
- missing default NetworkPolicies in mandatory namespaces;
- unjustified egress routes/NAT;
- disabled logging or missing flow logs on sensitive networks;
- expired exceptions still present in declarations.

**Pseudocode** policy example:

```text
for each proposed_network_change:
    identify asset, environment, owner and data classification
    compare desired connectivity against approved flow matrix

    if public_access_to_sensitive_database_port:
        BLOCK

    if added_ingress_or_egress_broadens_a_trust_boundary:
        REQUIRE_SECURITY_REVIEW_AND_EXPLICIT_APPROVAL

    if policy_will_remove_last_approved_business_path:
        REQUIRE_AVAILABILITY_IMPACT_REVIEW

    if mandatory_network_logging_or_identity_control_is_disabled:
        BLOCK_OR_REQUIRE_AUTHORIZED_EXCEPTION

    record policy_version, change_ref, evaluated_rules and decision
```

This describes control architecture, not executable OPA/Terraform code. A policy-as-code rule is trustworthy only if reviewed, tested, and protected from being disabled by the very PR under evaluation.

## 10. DNS assurance: do service names resolve to the right targets?

DNS directly affects name-based routing, egress controls, and the ability to detect unintended paths.

### 10.1. Points to check

- Public/internal DNS zones have clear owners and restricted edit rights.
- Records for admin/debug services do not point to unintended public IPs.
- Split-horizon DNS returns appropriate results per network.
- Workload resolvers are approved resolvers, with logging where policy requires.
- DNS search suffixes, wildcard records, and CNAMEs do not inadvertently broaden scope.
- TTLs and caches are accounted for during emergency endpoint switches or revocations.
- DNS changes are reconciled with routes, TLS certificates, and destination policies.
- In-cluster service discovery reflects accurate endpoints and namespaces.

**Never assume a successful DNS lookup means the destination service is legitimate or secure.** Verify certificates/peer identities and authorization where required.

### 10.2. DNS rebinding and destination validation

For applications accepting user-supplied URLs, checking hostname resolution before connecting may be insufficient if resolution changes, redirects are followed, or proxy bypasses exist. Safeguards must span frameworks and network boundaries: connect-time destination checks, redirect controls, egress policies, and workload permissions.

Do not treat a DNS allowlist as the sole substitute for SSRF-safe design or internal resource authorization.

## 11. TLS, mTLS, and protecting traffic across hops

Network configuration also encompasses **authenticity and confidentiality of communication channels**.

### 11.1. Key questions

1. Is TLS used on every path required by security requirements?
2. Are server certificates validated for chain of trust, hostname, and expiration?
3. Are there plaintext segments after TLS termination, and are they inside an approved trust model?
4. Does internal service-to-service traffic require mTLS or another service authentication mechanism?
5. Who issues, rotates, and revokes certificates/trust roots?
6. Is certificate validation disabled anywhere in production?
7. Do protocol/cipher suite policies match organizational standards at assessment time?
8. Do replicas in other regions, workers, or batch paths enforce the same policies?
9. Is key material protected and kept out of logs or public configs?
10. Does monitoring catch expiring certificates and downgraded connections?

### 11.2. TLS termination does not prove end-to-end confidentiality

If TLS terminates at the gateway and forwards plaintext HTTP to the backend, evaluate whether that segment is protected by a trusted network and appropriate controls. When the threat model requires hop-by-hop encryption, add internal TLS/mTLS.

Conversely, mTLS between services does not protect an API against IDOR/BOLA. Certificates authenticate **service identity**; authorization must still evaluate principal, action, resource, and tenant.

### 11.3. Service meshes help, within limits

A service mesh can support mTLS, traffic policies, and telemetry. However, understand deployment modes, proxy bypasses, uninjected workloads, egress exceptions, and runtime modifiability. A service mesh policy does not replace firewalls or NetworkPolicies at every layer; trace traffic that bypasses sidecars/gateways.

## 12. IPv4, IPv6, and overlooked paths

A common mistake is inspecting only IPv4 while a service simultaneously listens on IPv6.

### 12.1. Dual-stack questions

- Which IPv6 listeners and addresses are assigned?
- Do firewalls/security groups have separate rules for `::/0` or specific IPv6 ranges?
- Do DNS AAAA records expose an unintended path?
- Do routes, load balancers, WAF/CDN, and policies cover both protocols?
- Do DNS/API allowlists and egress controls handle IPv6 addresses?
- Does the pod/network CNI support dual-stack with matching NetworkPolicy enforcement?
- Are management endpoints exposed over IPv6 even when IPv4 is locked down?

A rule blocking `0.0.0.0/0` describes only IPv4 addresses; it does not represent IPv6. Reviews must explicitly cover both address families and effective runtime listeners.

### 12.2. Do not infer absence of IPv6 from missing tests

If testing tools use IPv4 only, reports must state **IPv6 not assessed** wherever the environment may support it. Seeing no AAAA record for a host does not prove all internal/alternative paths lack IPv6.

## 13. Network configuration and tenant authorization

In multi-tenant SaaS, network segmentation supports access control yet **does not replace data authorization**.

For example, the API and export worker sit in the same application zone and both connect to the database. A worker bug fetching objects by ID without tenant checks can still read the wrong tenant's data even when every firewall rule is right.

### 13.1. A layered control model

| Security boundary | Required controls | What it does not prove on its own |
| --- | --- | --- |
| Internet → Gateway | HTTPS, WAF, rate limits, public exposure rules | User is authorized for specific documents |
| Gateway → API | Network allowlist, service authentication | API enforces authorization on every endpoint |
| API → DB | SG/NetworkPolicy, DB authentication, least privilege | Every query enforces tenant constraints |
| API → Queue | Broker access policy and network restrictions | Job metadata is untampered |
| Worker → Storage | Egress/destination control, workload identity | Worker fetches only objects belonging to valid jobs |
| Admin → Control plane | VPN/ZTNA/bastion, MFA, RBAC | Every admin action follows policy |

**Network isolation** and **logical tenant isolation** are separate objectives. Network assurance should link with access-control/identity assurance so reviewers do not overstate the scope of conclusions.

## 14. Verifying effective network configuration

A credible review combines **configuration inspection** with **behavioral verification**.

### 14.1. Four complementary evidence sources

1. **IaC/design evidence:** desired rules, review rights, and approved changes.
2. **Runtime configuration evidence:** actual security groups, routes, NetworkPolicy objects, firewall configs, and resource attachments.
3. **Connectivity evidence:** positive/negative tests from representative sources and destinations, tied to specific versions/environments.
4. **Telemetry/audit evidence:** flow logs, firewall counters, denied events, change logs, and alerts.

No single source proves everything alone. IaC can drift; runtime snapshots may look clean while tests use the wrong path; logs may be disabled or sampled; connectivity tests may fail because a service is down rather than blocked by a firewall.

### 14.2. Positive and negative test matrix

| Test ID | Source | Destination | Expected | Explanatory basis |
| --- | --- | --- | --- | --- |
| `NET-01` | Approved gateway | API TCP 8080 | ALLOW | Mandatory business flow |
| `NET-02` | Untrusted test pod | API TCP 8080 | DENY | Ingress segmentation |
| `NET-03` | Document API | DB TCP 5432 | ALLOW | Database flow |
| `NET-04` | Document API | DB management port | DENY | No business need |
| `NET-05` | Export worker | Approved object storage | ALLOW | Export flow |
| `NET-06` | Export worker | Unapproved test destination | DENY | Egress restriction |
| `NET-07` | Internet test client | Database port | DENY | Private database |
| `NET-08` | Admin via approved access path | Management endpoint | ALLOW with authentication | Admin path check |
| `NET-09` | Untrusted external client | Management endpoint | DENY | Control plane non-public |

Tests must be **approved and target owned test destinations**, never bulk-scanning third-party systems. For "unauthorized" targets, ideally use an organization-controlled canary endpoint rather than sending traffic to arbitrary external hosts.

### 14.3. Separating connection failures from blocking evidence

A failed connection may result from:
- DNS resolution failure;
- service not started;
- missing network route;
- port not listening;
- TLS handshake failure;
- L7 authentication denial;
- firewall/NetworkPolicy deny;
- timeout or test runner error.

When testing **network filtering**, gather enough evidence to attribute root cause: a concurrent positive control to the same target/port from an authorized source, effective rules, counters/flow logs if available, and verified test setup. An HTTP `403` from the application proves the request reached the application layer—not that L3/L4 firewalls blocked it.

### 14.4. Tool-based connectivity checks in authorized environments

Examples in an **organization-controlled test namespace/host**, not a public network scanning script:

```bash
# Illustrative: test access to an approved test API health endpoint.
curl --fail --silent --show-error \
  --max-time 5 \
  "http://document-api.docs-test.svc.cluster.local:8080/health"

# Check whether a test service is reachable on a predefined port.
# 'nc' is available only if installed in the test environment.
nc -vz -w 3 documents-db.data-test.svc.cluster.local 5432

# Inspect network policy objects in an authorized namespace.
kubectl -n docs-test get networkpolicy
kubectl -n docs-test describe networkpolicy document-api-allow-required
```

These commands merely **illustrate tooling**; they were not executed while authoring this lesson and do not prove an entire policy. Running from a pod with an appropriate identity must occur inside an authorized test harness; avoid running from a host node if host datapaths differ from pods and would yield unrepresentative tests.

### 14.5. Path-based verification

```mermaid
flowchart TD
    R["Requirement + flow matrix"] --> D["Read intended policy / IaC"]
    D --> A["Collect effective config + attachments"]
    A --> P["Select representative test sources/destinations"]
    P --> T["Positive and negative connectivity tests"]
    T --> F{"Results match policy?"}
    F -->|"Yes"| E["Evidence + scope + timestamp"]
    F -->|"No / unclear"| I["Investigate route, DNS, listener, firewall, CNI, TLS"]
    I --> C["Fix / exception / retest"]
    C --> A
    E --> M["Continuous monitoring and drift detection"]
```

### 14.6. A single snapshot cannot prove continuous compliance

Network configs can change immediately after a scan. Therefore, tie assurance results to **timestamps, releases, change IDs, and clusters/regions**, supplemented with monitoring/drift detection. Limit claims to a time window/scope rather than declaring "the network is always secure."

## 15. Change control and configuration drift

**Configuration drift** is the divergence between the approved baseline and existing configuration. It can arise from manual edits, incident mitigations, provider defaults, auto-scaling, chart upgrades, label changes, or policy updates outside IaC.

### 15.1. Common drift sources

- Cloud console security group edits for "quick debugging."
- Temporary port-opening rules left behind post-incident.
- New Helm chart dropping NetworkPolicy or changing labels.
- A new namespace provisioned without applying the baseline.
- NAT/routes added for an external dependency and never removed.
- Security groups attached to the wrong ENI/instance.
- Ingress provisioned with a public load balancer instead of internal.
- Certificate validation disabled while troubleshooting an integration.
- IPv6 enabled by default in a new environment while policies cover only IPv4.

### 15.2. Never auto-remediate drift without assessing impact

A drift detection job may flag an unusually broad rule. Some changes need immediate action; others may relate to incident response or an approved cutover. Establish:
1. Drift classification and owner;
2. Comparison against change records/exceptions;
3. Security and availability impact assessment;
4. Remediation via IaC or audited emergency workflow;
5. Retesting effective behavior;
6. Recording timestamps, scope, and results;
7. Blocking recurrence via pipeline gates.

Blindly rolling back a firewall rule during an incident can sever recovery connectivity. **Drift correction needs guardrails**, especially for control planes and critical services.

### 15.3. Ephemeral resources also require baselines

Ephemeral pods, preview environments, CI runners, and autoscaling instances may exist briefly yet still hold network privileges. Monthly periodic scans miss them. Enforce controls at admission/provisioning, on templates, and via appropriate change logs.

## 16. Configuration assurance workflow in CI/CD

Recommended control flow:

1. **Design:** update connectivity matrix and threat model when network changes occur.
2. **Implement:** modify Terraform/Kubernetes manifests or policies under source control.
3. **Review:** owners and security reviewers evaluate trust boundary changes.
4. **Static/policy checks:** validate syntax, policy-as-code, secret/permission checks.
5. **Plan/diff:** review which resources/rules will change.
6. **Controlled deploy:** use appropriate identities and permissions with auditing.
7. **Read back effective state:** reconcile resource attachments, rules, routes, labels, and policy enforcement.
8. **Connectivity verification:** run allowed/denied tests in an authorized environment.
9. **Release gate/assurance decision:** aggregate evidence, findings, and residual risk.
10. **Monitor:** detect drift, expired rules, new egress paths, certificates, and changes.

```mermaid
flowchart TD
    A["Architecture / requirement change"] --> B["Connectivity matrix and IaC update"]
    B --> C["Peer/security review + policy-as-code"]
    C --> D{"Violation or missing owner?"}
    D -->|"Yes"| X["Block / request risk review"]
    D -->|"No"| E["Plan + approval + deploy"]
    E --> F["Readback effective config"]
    F --> G["Test allowed/denied paths"]
    G --> H{"Passes within scope?"}
    H -->|"No"| I["Remediate / time-bound exception"]
    I --> B
    H -->|"Yes"| J["Evidence + release decision"]
    J --> K["Drift + telemetry monitoring"]
    K --> B
```

### 16.1. Release gates are more than YAML linting

A syntactically valid manifest does not mean the policy is right. Gates can require:
- configs have owners and flow justifications;
- no sensitive ports exposed outside the baseline;
- IaC plans reviewed for risk impact;
- policy engine/admission enforcement active;
- network policies accurately select target workloads;
- no other routes/SG attachments widen paths;
- mandatory connectivity tests executed;
- no unresolved findings above threshold;
- artifacts/configs/evidence match the release target.

If a scanner or policy check errors out, never default to PASS. **NOT_RUN/ERROR** must be a distinct status.

### 16.2. Exceptions cannot become permanent permissions

Occasionally operations must open a temporary connection for data migration or incident recovery. If policy allows, exceptions must record:
- specific rule/asset and source/destination;
- business justification, threat/risk, and impact level;
- compensating controls, logging, and verification;
- authorized approver;
- start/expiration timestamps and cleanup plan;
- reassessment triggers;
- change audit trail and closure date.

Never write "temporary" in a description without an expiry and owner.

## 17. Scenario example: Multi-tenant SaaS with network drift

### 17.1. Desired architecture

Assume a system where:
- `document-gateway` serves public HTTPS;
- `document-api` has no public listener;
- `documents-db` accepts connections only from the API;
- `export-worker` pulls jobs from queue and accesses object storage via private endpoint;
- `idp-adapter` connects to an approved identity provider;
- admins connect via a dedicated strongly authenticated access path;
- tenants A/B are logically isolated in the application/DB.

### 17.2. Audit findings

| Finding | Observation | Risk | What to verify |
| --- | --- | --- | --- |
| `FIND-NET-01` | DB security group opens TCP 5432 to an overly broad CIDR | Expands data access surface | SG attachments, routes, listeners, source tests |
| `FIND-NET-02` | Namespace `export` has default deny, yet CNI does not enforce | Policy exists without intended effect | CNI capabilities and negative tests |
| `FIND-NET-03` | Worker has outbound NAT route to any destination | Egress outside baseline, increases exfiltration risk | Effective SG/routes/proxies and canary tests |
| `FIND-NET-04` | Internal API ingress has a public IP from chart defaults | Possible gateway/WAF bypass | Endpoint exposure, listeners, and access policies |
| `FIND-NET-05` | Certificate check disabled in staging HTTP client | Channel lacks peer authenticity per policy | Running config, cert validation tests |
| `FIND-NET-06` | Test API call from user B reads tenant A document | Authorization logic flaw | Security regression; cannot solve via SG alone |

### 17.3. Risk-based prioritization

Do not simply count six findings and fix them in discovery order. Examine:
- Are any production assets public with exploitable routes?
- Does the database hold sensitive data, and what are account privileges?
- Does the worker handle untrusted input, and what permissions/secrets does it hold?
- Is the unenforced CNI in staging or production?
- Are there signs of exploitation or an active incident?
- Are safe containment steps available before altering configurations?
- Could changes cause outages or break essential dependencies?

**Configuration severity** and **service risk** do not always align. An "overly broad allow" rule on a routeless subnet differs from the same rule on a public database. Still, lacking a current route is no excuse to retain overly broad rules when the security baseline mandates least privilege.

### 17.4. Verifiable remediation plan

For `FIND-NET-01`:
1. Confirm valid sources in the connectivity matrix.
2. Update IaC/SG to permit only necessary API sources.
3. Inspect database-side ingress and any co-attached SGs.
4. Deploy with review and recovery plan.
5. Test that API connects to DB successfully.
6. Test that unauthorized sources are blocked (with positive control).
7. Verify effective rules/routes and change logs.
8. Close finding once evidence proves the relevant scope.

For `FIND-NET-02`, editing YAML is insufficient: ensure the CNI enforces NetworkPolicy or deploy an equivalently evaluated network control, then test in practice. For `FIND-NET-06`, fix authorization in the API/worker and run negative regression tests; network segmentation cannot be used to claim logic flaws are resolved.

## 18. Claim – Argument – Evidence for network configuration

Security assurance requires **scoped claims**, sound arguments, and direct supporting evidence.

### 18.1. Example claim

> **CLM-NET-01:** For the specified release and production environment, connectivity paths to in-scope services and data stores are restricted per the approved connectivity baseline; mandatory network controls are enforced, with verification evidence covering representative allowed and denied flows.

This claim **does not imply** the network has zero novel attack paths, zero unknown misconfigurations, or fully bug-free application authorization.

### 18.2. Argument

1. Asset inventory, dataflows, and trust boundaries are sufficiently accurate.
2. Connectivity baseline is approved against security requirements.
3. IaC/rulesets are version-controlled and reviewed prior to deployment.
4. Effective network controls are read back from operational sources.
5. NetworkPolicy/CNI, SGs, firewalls, routes, and service attachments are reviewed across relevant layers.
6. Positive and negative connectivity tests are safely executed.
7. Untested critical flows, inactive controls, or exceptions are explicitly disclosed.
8. Findings have owners, remediation plans, retests, and closure evidence.
9. Monitoring/drift detection triggers re-evaluation upon config changes.

### 18.3. Evidence matrix

| Evidence ID | Artifact | Claim supported | Limitations |
| --- | --- | --- | --- |
| `EV-NET-01` | Approved network topology and connectivity matrix | Which flows are permitted | Does not prove applied |
| `EV-NET-02` | IaC commits, plans, reviews | Desired configuration approved | May miss manual changes |
| `EV-NET-03` | Effective SG/ACL/firewall, route, and attachment snapshots | Controls actually bound to resources | Point-in-time snapshot only |
| `EV-NET-04` | Kubernetes NetworkPolicy/CNI enforcement records | Policies selected with active enforcement | Requires datapath and exclusion tests |
| `EV-NET-05` | Positive connectivity results | Required business flows work | Does not prove forbidden paths blocked |
| `EV-NET-06` | Negative connectivity results + diagnostics | Unauthorized flows blocked in test | Possible false conclusions if service down |
| `EV-NET-07` | TLS/certificate/mTLS validation | Tested paths meet channel protection | Does not cover untested hops |
| `EV-NET-08` | DNS/ingress/egress and IPv6 checks | Alternate paths examined | Does not guarantee complete discovery |
| `EV-NET-09` | Flow logs, config-change events, drift alerts | Monitoring and change history | Possible sampling/retention gaps |
| `EV-NET-10` | Findings, risk exceptions, remediation/retests | Discrepancies handled | Does not imply all findings closed |

### 18.4. Sample assurance record

```yaml
network_configuration_assurance:
  claim_id: "CLM-NET-01"
  service: "document-api"
  environment: "production"
  evaluated_at: "<UTC-timestamp>"
  scope:
    cloud_account_or_project: "<account-or-project-id>"
    region: "<region>"
    cluster: "<cluster-id>"
    namespaces: ["<namespace>"]
    release_or_config_ref: "<release-config-version>"
    exclusions: ["<out-of-scope-network-path>"]

  requirements:
    - id: "SR-NET-01"
      objective: "Only approved ingress paths are reachable"
    - id: "SR-NET-02"
      objective: "Database and egress are least-privilege"
    - id: "SR-NET-03"
      objective: "Required traffic is authenticated and protected"

  baseline:
    connectivity_matrix_ref: "<approved-flow-matrix>"
    topology_ref: "<trust-boundary-diagram>"
    policy_version: "<version>"
    approved_by: "<authorized-owner>"

  intended_configuration:
    iac_commit: "<commit-sha>"
    terraform_plan_ref: "<plan-review-id>"
    kubernetes_manifests_ref: "<manifest-digest>"

  effective_configuration:
    cloud_rules_snapshot: "<cloud-api-snapshot>"
    route_table_snapshot: "<route-snapshot>"
    workload_policy_snapshot: "<k8s-networkpolicy-snapshot>"
    enforcement_verification: "<cni-and-policy-verification>"

  behavioral_verification:
    test_plan_ref: "<approved-test-plan>"
    allowed_flow_tests: ["NET-01", "NET-03", "NET-05"]
    denied_flow_tests: ["NET-02", "NET-04", "NET-06"]
    results_ref: "<redacted-test-results>"
    ipv6_scope: "<tested|not-applicable-with-reason|not-tested>"
    tls_validation_ref: "<certificate-test-evidence>"

  monitoring:
    flow_log_ref: "<flow-logs-location>"
    drift_alert_ref: "<configuration-drift-monitoring>"
    last_reviewed_at: "<UTC-timestamp>"

  findings:
    open: ["<finding-id>"]
    remediated_and_retested: ["<finding-id>"]
    approved_exceptions: ["<exception-id>"]

  decision:
    status: "<pass|block|needs-review|conditional>"
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    residual_risk: "<description>"
    limitations: ["<unknowns-and-coverage-gaps>"]
```

**Note:** the record above is an **illustrative template**, not a live tool schema or existing evidence. Placeholders must link to real artifacts/logs/records protected for integrity and access control per policy.

## 19. Traceability from requirements to network controls

```mermaid
flowchart LR
    O["Security objective"] --> R["Risk / trust boundary"]
    R --> S["Security requirement"]
    S --> B["Connectivity baseline"]
    B --> C["IaC + SG / ACL / NetworkPolicy"]
    C --> E["Effective config / enforcement"]
    E --> T["Positive & negative tests"]
    T --> V["Evidence / findings"]
    V --> D["Remediation / risk decision"]
    D --> A["Assurance claim"]
```

One requirement may demand **multiple controls** and **multiple tests**. For instance, "the database is unreachable from the Internet" requires reviewing public addressing, routes, security groups, firewalls, and connectivity tests. If the environment uses both IPv4 and IPv6, IPv4-only testing cannot support a dual-stack claim.

## 20. Roles and responsibilities

| Role | Primary responsibility | Example evidence |
| --- | --- | --- |
| **System / architecture owner** | Define trust boundaries and connectivity requirements | Threat model, flow matrix |
| **Network / cloud engineer** | Design and maintain routes, firewalls, SGs, private endpoints | IaC, cloud snapshots, plan reviews |
| **Platform/Kubernetes engineer** | CNI, NetworkPolicy, ingress, service networking | Manifests, enforcement checks |
| **Application developer** | Define dependencies/service ports, authentication, and authorization | API diagrams, configs, integration tests |
| **Security engineer** | Review exposure, egress, exceptions, and test sufficiency | Risk assessments, findings, policy checks |
| **SRE/Operations** | Deploy, monitor, respond to drift, and recover | Runtime evidence, telemetry |
| **Risk owner** | Approve residual risk within authority | Exceptions/approvals |
| **Assurance/audit reviewer** | Evaluate claims, evidence, and coverage gaps | Assurance case, audit findings |

In small teams roles may overlap, yet **authority to open a critical boundary and authority to approve exceptions** should be governed so that the person making a change does not automatically self-approve all risk decisions.

## 21. Metrics for a network configuration assurance program

| Metric | Question answered | Caveats to keep in mind |
| --- | --- | --- |
| **Baseline coverage** | How many critical environments/assets have a connectivity matrix? | Having a matrix does not prove enforcement |
| **Effective policy coverage** | How many workloads have properly functioning controls? | Resource object existence does not mean enforcement |
| **Denied-path verification coverage** | How many critical boundaries have negative tests? | Negative tests require positive controls |
| **Unjustified open rules** | How many broad rules lack business justification? | Weigh actual routes and exposure |
| **Egress visibility** | Which outbound flows are measured/controlled? | Flow logs may lack L7 detail |
| **Configuration drift age** | How long does drift persist before handling? | Must know initial detection timestamp |
| **Temporary rule expiration compliance** | Are temporary exceptions/rules revoked on time? | Track overdue instances as well |
| **Network change failure rate** | How many changes cause outages or security regressions? | Separate design/test/deploy errors |
| **Time to remediate exposed path** | How long to fix an unintended exposed path? | Closure must rely on effective verification |
| **IPv6 / secondary path coverage** | Are dual-stack and bypass paths checked? | Counting IPv4 rules cannot substitute |
| **Control-plane exposure incidents** | Were any admin/debug endpoints exposed? | May reflect monitoring quality |

A dashboard reading "0 public databases" is insufficient if inventory omits a cloud account or region. **Coverage/freshness** must be presented alongside finding counts.

## 22. Common pitfalls

| Mistake | Why dangerous | Improvement |
| --- | --- | --- |
| Reading only network diagrams | Unknown effective state | Runtime readbacks + tests |
| Assuming NetworkPolicy YAML blocks traffic | CNI might not enforce | Verify CNI and negative tests |
| Using allow-all SGs because "it's a private subnet" | Routes/NAT/peering can change | Least privilege and scoped source/destination |
| Checking only ingress | Outbound enables exfiltration/SSRF | Egress baseline and verification |
| Opening `0.0.0.0/0` and forgetting `::/0` | Dual-stack inconsistency | IPv4/IPv6 review |
| Copying policies across namespaces without checking labels | Selectors may be too broad or narrow | Validate selectors and pod selection |
| Opening DNS to all targets to fix errors | Loses resolver/destination control | Design approved resolvers |
| Treating private endpoints as having auth | Network path is not resource authorization | Workload identity + IAM + authz |
| Testing only denied connections | Service down also fails the test | Concurrent positive controls |
| Testing only allowed connections | Does not prove forbidden paths blocked | Bounded negative tests |
| Checking only IPv4 | IPv6 may open another path | Dual-stack evidence |
| Ignoring routes, proxies, NAT | SG looks right, yet datapath differs | Effective path review |
| Missing direct origin paths | Gateway/WAF can be bypassed | Origin restrictions and exposure checks |
| Assuming gateway TLS encrypts every hop | Backend may use plaintext | Hop-by-hop TLS requirements |
| Thinking mTLS fixes IDOR | Service identity ≠ data rights | Additional authorization tests |
| Green Terraform plan means secure | Effective state has drift/overrides | Runtime readbacks and tests |
| Auto-fixing drift without impact review | Can sever needed incident/business paths | Review and safe rollout |
| Disabling logging to cut costs without review | Loses investigative capability | Monitoring policy and retention |
| Unmanaged temporary rules | Debug exceptions persist indefinitely | Owners, expiry, alerts |
| Closing findings upon editing YAML | Policy might be unapplied or untested | Verify deployment and effective behavior |

## 23. Network configuration assessment checklist

- [ ] Security objectives, threat scenarios, and trust boundaries defined.
- [ ] Asset/network inventory accurate across cloud accounts, regions, clusters, and environments.
- [ ] Connectivity matrix covers source, destination, direction, protocol, port, owner, and justification.
- [ ] Intended, declared, effective, and observed states distinguished.
- [ ] Internet ingress opens only approved endpoints; origin/backend has no unintended bypasses.
- [ ] DBs, secrets, and management/control planes have no unintended exposure.
- [ ] SGs/firewalls/ACLs enforce least privilege; platform stateful/stateless semantics understood.
- [ ] Routes, NAT, peering, VPN, transit, and proxies evaluated alongside security rules.
- [ ] Egress governed, including DNS, external destinations, private endpoints, and metadata.
- [ ] DNS, hostnames, resolvers, and public/internal aliases checked.
- [ ] TLS/mTLS/certificate validation meets requirements on protected hops.
- [ ] IPv4/IPv6 and secondary endpoints evaluated per real scope.
- [ ] Kubernetes NetworkPolicy selectors accurate; CNI enforcement verified.
- [ ] Ingress and egress isolation verified per direction.
- [ ] Positive controls exist for required business flows.
- [ ] Negative tests exist for dangerous paths that must be blocked.
- [ ] Test results used only after verifying source/destination and service readiness.
- [ ] Policy-as-code/IaC checks versioned, reviewed, with fail-safe conditions.
- [ ] Effective config readbacks carry timestamps, resource IDs, and release/config versions.
- [ ] Tests stay within authorized load and impact limits.
- [ ] Flow logs/audit/change events protected and properly scoped.
- [ ] Drift detection has owners, escalation, and controlled remediation workflows.
- [ ] Temporary rules/exceptions carry expiration dates, residual risks, and revocation plans.
- [ ] Network isolation never substituted for application/tenant authorization.
- [ ] Findings have owners, priorities, remediation, and retests.
- [ ] Evidence supports claims accurately, disclosing unknowns and exclusions.
- [ ] Release gates distinguish PASS, BLOCK, INCOMPLETE, and approved conditional.
- [ ] Post-deploy verification and re-evaluation on architecture/network changes established.

## 24. Scenario questions and answers

### Scenario A: NetworkPolicy created yet pods still communicate

A namespace has `default-deny-all`; two pods outside the flow matrix still connect. Can we blame a "Kubernetes bug"?

**Insufficient basis.** Check whether the CNI enforces policies, whether policies select the right pods/directions, whether another policy permits the flow, host/node traffic, NAT/service paths, and whether test cases reflect the datapath. Policy object existence does not prove deny enforcement.

### Scenario B: No public IP guarantees DB is unexposed

A database lacks a public IP, yet its security group allows 5432 from an overly broad range and the VPC peers with another network. Can it be considered secure?

**Not automatically.** Lacking a public IP reduces exposure, yet peering/private connectivity can carry traffic from other zones. Restrict sources per baseline and check routes, SG attachments, authentication, and allowed/denied paths.

### Scenario C: Denied test fails because service is stopped

A tester attempts to reach the DB from an unauthorized pod and gets a timeout; the DB is down for maintenance. Can the policy be marked as blocking properly?

**No.** Without a positive control while the DB is running, policy denial cannot be distinguished from service unavailability. Re-run in an appropriate environment and window, or gather sufficient supplementary evidence per the evaluation methodology.

### Scenario D: Ingress secured yet egress unrestricted

An application has no public IP and receives requests only via the gateway, yet its export worker can call any external IP via NAT. Does this meet network least privilege?

**Not yet.** Egress is a distinct boundary. Identify genuinely needed destinations, apply proxy/private endpoint/destination controls, and run appropriate negative tests. Secure ingress does not prove restricted outbound paths.

### Scenario E: HTTPS at gateway, HTTP to backend

All clients use HTTPS, while the gateway talks to the API over HTTP. Is this always wrong?

**Depends on requirements and threat model.** If policy mandates hop-by-hop encryption, the setup fails. If design permits a controlled trust boundary, provide evidence of internal segment protection and acceptance rationale. Never claim "end-to-end TLS" when terminating at the gateway.

### Scenario F: IPv4 blocked, IPv6 open

An IPv4 cloud rule permits only VPN into an admin endpoint, while an IPv6 rule allows `::/0`. An IPv4-only scan reports pass. Can that result prove the admin endpoint is non-public?

**No.** Dual-stack claims require inspecting IPv6 policies, listeners, routes, and DNS AAAA records; IPv4 scans do not test IPv6 paths.

### Scenario G: Terraform plan shows no changes

IaC checks show no-op, yet a security group was manually edited in the cloud console. Should assurance rely on the IaC result?

**Never rely on plan alone.** Reconcile effective rules, cloud audit logs, and drift. After confirming, fix through the workflow, re-verify, and investigate why manual edits were not caught earlier.

### Scenario H: API and worker share a private namespace

Both workloads share a namespace, and the worker can read another tenant's data via an internal API. Separating them into two namespaces with a NetworkPolicy completely solves the issue—true?

**No.** Network segmentation can reduce reachability, yet data-privilege flaws must be fixed via principal/workload authorization and tenant/object checks. Add integration/negative regression tests for unauthorized actions.

### Scenario I: IP-based egress allowlist causes an outage

A SaaS provider uses dynamic IPs; the team pinned one IP, and the service broke when the IP changed. Should they open outbound to all addresses to restore service?

**Not by default.** Evaluate a DNS-aware egress proxy, private endpoint, or identity-based control where supported, with logging and time-bound exceptions. Opening all-egress trades away major security and may violate the baseline.

### Scenario J: New namespace created without default deny

A preview namespace is auto-created for a PR without a NetworkPolicy. The team argues it lives only a few hours so no control is needed. Is that valid?

**No.** Temporary namespaces may process source code, CI tokens, or test data. Apply baseline/admission/provisioning rules to protect resources upon creation with environment-appropriate policies.

### Scenario K: Security group clean yet public origin exposed

The WAF blocks a class of requests, yet the backend host has a public IP accepting direct traffic on another port. Can we conclude the WAF protects all ingress?

**No.** Restrict direct origin access, inspect routes/SGs/ingress listeners, and verify bypass paths; a WAF protects only traffic actually traversing it.

### Scenario L: Network policy breaks application post-deploy

Applying default deny directly in production breaks API DNS and halts job processing. Should the team delete the policy and abandon segmentation?

**Not necessarily.** Execute safe recovery procedures, identify required DNS/job flows, update the flow matrix, add narrow allow rules, test in an authorized environment, and roll out via canary. A policy breaking business functionality proves insufficient design/verification—not that segmentation itself is misguided.

## 25. Conclusion

**Network configuration** is a security control layer determining which paths are allowed, prohibited, and protected among users, services, data, and management systems. In cloud/container environments, network assurance must go beyond reading a firewall or IaC file: it requires understanding **trust boundaries, effective routes and resource attachments, ingress/egress, DNS, IPv4/IPv6, TLS/mTLS, workload identities, and actual NetworkPolicy enforcement**.

A trustworthy program maintains a **connectivity baseline**, uses reviewed IaC/policy-as-code, tests **positive and negative paths**, detects drift, governs time-bound exceptions, and links findings to remediation/retesting. Results are bound to exact assets, environments, configurations, and timestamps, with untested areas disclosed openly.

In **SECURITY_SECURITY_ASSURANCE**, the goal is not "having many firewall rules" but **proving that required flows work, unauthorized flows are properly restricted, network protection controls are effective, and risk decisions rest on verifiable evidence**.

**A network configuration holds security assurance value only when desired configuration, enforced configuration, and observed network behavior align closely enough to support the exact security claim within the defined scope.**
