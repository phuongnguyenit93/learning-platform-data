# Environment-Based Segmentation: Isolating Dev, Test, Staging, and Production

## 1. What Is Environment-Based Segmentation?

**Environment-based segmentation** is the practice of dividing systems into **operational environments with distinct access-control boundaries**: such as Development (Dev), Testing/QA, Staging/Pre-production, Production (Prod), Disaster Recovery (DR), and Shared Services. The goal is so that a device, account, workload, or mistake in one environment **does not implicitly gain a path** into another environment.

Within the **SECURITY_NETWORK_SECURITY** module, this design underpins combining **network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and cloud infrastructure**. When analyzing traffic or threat modeling, you need to know **which environment data is traveling from and to**, which trust boundary it crosses, and who authorized crossing that boundary.

**Example:** A developer tests a new service in Dev. If Dev shares the same network, credentials, and database connectivity as Prod, a compromised Dev machine can launch **lateral movement** toward real customer data. With effective segmentation, Dev reaches only approved development resources; paths to Prod are blocked or require an authenticated, explicitly authorized deployment workflow.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **environments**, **security zones**, **subnets/VLANs**, and **trust boundaries**.
2. Diagram data flows across Dev, Test, Staging, Prod, DR, and Shared Services; design a default-deny access matrix.
3. Choose segmentation mechanisms suited to on-premises, cloud, Kubernetes, and hybrid models.
4. Design exceptions for CI/CD, DNS, monitoring, backups, and administration without opening overly broad cross-environment paths.
5. Propose technical checks proving policies **ALLOW exact business needs** and **DENY exact boundaries**.
6. Recognize limitations of VLANs, firewalls, and NetworkPolicies and combine them with identity authentication, data protection, and secrets management.

## 2. How Environments Differ from VLANs and Security Zones

| Concept | Nature | Examples | Considerations |
| --- | --- | --- | --- |
| **Environment** | Deployment/operational scope with defined purpose and trust level | dev, qa, staging, prod | May span multiple subnets, cloud accounts, Kubernetes clusters, and services |
| **Security zone** | Asset group sharing a uniform traffic-control policy | untrusted, app, database, management | One environment may contain multiple zones; sharing a zone type doesn't mean same environment |
| **VLAN** | Separates Layer 2 (Ethernet) broadcast domains | VLAN 110 Dev, VLAN 310 Prod | VLANs **do not encrypt or block all L3 traffic**; inter-VLAN routing can bridge them |
| **Subnet** | IP address/routing scope | 10.10.0.0/16, 10.30.0.0/16 | Different subnets do not imply a firewall sits between them |
| **VPC/VNet** | Logical network boundary in cloud platforms | Dedicated VPC for Prod | Peering, gateways, transit routing, and shared resources can still open access paths |
| **Cluster/namespace** | Container workload organization scope | Prod Kubernetes cluster, staging namespace | A single namespace **is not** a complete network security boundary |
| **Trust boundary** | Point where assumptions on permissions, identity, and reachability change | Staging → Prod, user → admin API | May exist at the network layer, API gateway, IAM, secrets, or control plane |

Example: Prod may use **three zones** (Web, App, Database), each spanning multiple subnets. Meanwhile, Prod resources should operate with cloud permissions, service accounts, secret vaults, deployment systems, and network policies separated from Dev.

**Security implication:** "Dev and Prod are in different VLANs" describes a Layer 2 configuration. Stating "Dev cannot connect to the Prod database" is true only if **actual routing paths, firewalls/ACLs, cloud permissions, and indirect access paths** are all controlled.

## 3. Selecting Boundaries for Each Environment

| Environment | Purpose | Data Type to Use | Key Risks | Segmentation Expectations |
| --- | --- | --- | --- | --- |
| **Sandbox/Dev** | Rapid experimentation, development, debugging | Synthetic/mock data | Experimental tools, new dependencies, broad dev permissions | Isolate from Prod; restrict Internet egress and secrets |
| **Test/QA** | Functional, integration, automated testing | Test data, approved de-identified copies if authorized | Weak test accounts, over-privileged test scripts | Open only required test dependencies |
| **Staging/Pre-prod** | Verify releases and near-Prod behavior | Synthetic or policy-processed data | Easily mistaken for Prod; may enable admin/debug features | Mirror needed topology and policies, never share Prod secrets/DBs |
| **Production** | Serve real users and live business operations | Real classified data | Availability, confidentiality, and integrity loss | Strong boundaries, least privilege, full auditing |
| **DR/Backup** | Recover services and data | Sensitive Prod copies/backups | Ransomware spreading to backups, replication channel abuse | Restricted replication paths; independent accounts/rights per recovery model |
| **Shared Services** | DNS, NTP, identity, monitoring, artifact registry... | Service-dependent | Becomes a cross-environment bridge | Per-environment authorization, separate endpoints/tenants as needed |
| **Management** | Device admin, control plane, CI/CD, bastion | Secrets, logs, privileged access | One admin right can impact multiple environments | Strong identity access, dedicated management paths, monitoring |

**Staging mirrors Prod in behavior to be tested, not necessarily in privileges.** The goal is enough fidelity for pre-release verification while minimizing risk to live systems.

If real data is ever needed for testing, it must go through formal approval and data controls; prioritize **synthetic or properly de-identified data** rather than routinely copying Production databases into Dev.

## 4. Reference Architecture and Cross-Boundary Paths

A straightforward design separates environment domains alongside a managed shared-services group:

~~~mermaid
flowchart TB
    U["Internet Users"] --> W["Public ingress / WAF"]
    W --> P["Production: Web / API"]
    P --> PD[("Production DB")]
    DEV["Development"] --> DDB[("Simulated Dev DB")]
    STG["Staging"] --> SDB[("Test Staging DB")]
    CI["CI/CD control plane"] -->|"Authorized deployment"| P
    CI -->|"Test deployment"| STG
    SH["Shared: DNS / Metrics / Registry"]
    DEV -. "Only permitted services" .-> SH
    STG -. "Only permitted services" .-> SH
    P -. "Only permitted services" .-> SH
    DR["DR / Backup"] <-. "Controlled replication" .-> PD
~~~

Lines in the diagram **do not grant permissions automatically**; they represent needed flows in an illustrative design. **There is no Dev → Production DB or Staging → Production DB path** because there is no approved business need.

### 4.1. Three Flow Types to Analyze

**North–south:** Traffic entering/leaving a system, such as Internet users → Prod public API or Dev → Internet fetching dependencies. Inspect WAFs, firewalls, egress proxies, DNS, TLS, and public exposure policies.

**Intra-environment east–west:** Traffic between frontend → API → database within Prod or Dev. Separate zones by function, open only needed ports, and verify service authentication.

**Cross-environment:** Dev → Staging, Staging → Prod, CI/CD → Prod, Prod → Shared, or Prod → DR. These flows require **explicit justification** because they cross trust boundaries.

### 4.2. Multi-Layered Segmentation

~~~text
Organizational boundary / cloud account / cluster
                 ↓
Routing: VLAN / subnet / VPC / VNet / VRF
                 ↓
Policy: firewall / ACL / SG / NSG / NetworkPolicy
                 ↓
Identity: IAM / mTLS / workload identity / 802.1X
                 ↓
Application: authorization / scope / tenant / API policy
                 ↓
Data: secrets / encryption / backup / audit
~~~

The network layer **reduces where connections can reach**, while authentication and authorization govern **which party can perform which actions**. For instance, allowing Staging to call a controlled intermediate API **does not mean** granting Staging read access to every Production table.

## 5. Starting with Data Flows and an Access Matrix

Never deploy VLANs or Security Groups before knowing what data services must exchange. A design session should document:

1. **Assets and owners:** Workloads, databases, vaults, CI/CD runners, DNS, monitoring, backups, public endpoints.
2. **Classification:** Environment, data sensitivity, service identity, zone, and criticality.
3. **Required flows:** Who initiates, destination, protocol/port/API, frequency, and purpose.
4. **Actual paths:** DNS, route tables, peering/transit gateways, NAT, service meshes, load balancers, proxies, VPNs, or inter-site links.
5. **Policy enforcement points:** Firewalls, ACLs, security groups, network policies, gateways, identity policies; which source decides allow/deny?
6. **Verification:** How to prove approved flows keep working and unapproved flows are blocked.

### 5.1. Example Policy Matrix

Suppose an enterprise requires only the following flows:

| Source | Destination | Protocol / Function | Policy | Accompanying Conditions |
| --- | --- | --- | --- | --- |
| Internet | Prod public ingress | HTTPS/443 | **Conditional ALLOW** | Properly configured TLS, WAF/rate limits as appropriate |
| Prod frontend | Prod API | HTTPS/8443 | **ALLOW** | Workload auth, service scoping |
| Prod API | Prod DB | TCP/5432 | **ALLOW** | Required DB roles only; bar direct frontend access |
| Staging frontend | Staging API | HTTPS/8443 | **ALLOW** | Staging identities/ports only |
| Staging API | Staging DB | TCP/5432 | **ALLOW** | Staging accounts and data |
| Dev | Production DB | TCP/5432 | **DENY** | No direct access path |
| Staging | Production API/DB | Any port | **Default DENY** | Exceptions only via formal approval if truly needed |
| Prod/Dev/Staging | Shared DNS | UDP/TCP 53 or active DNS mechanism | **Restricted ALLOW** | Approved resolvers, block DNS bypass where needed |
| Prod workloads | Monitoring collector | Agent/HTTPS per design | **Restricted ALLOW** | Controlled identities, targets, and log payloads |
| Authenticated CI/CD | Prod deployment API | Specific HTTPS/API | **Conditional ALLOW** | Scoped deploy rights, approvals, and auditing |
| Prod DB/backup agent | Backup/DR store | Approved backup channel | **Restricted ALLOW** | Immutability, retention, isolation, and restore tests |
| All other flows | Outside allowlist | Any protocol | **Default DENY** | Monitor denied needs and update under change control |

**This is a target matrix, not a directly deployable config.** Depending on the platform, one row may require multiple rules for ingress/egress, zones, return traffic, or DNS. On **stateful** firewalls, packets belonging to allowed sessions are handled by connection tracking; on **stateless** mechanisms, configure matching return rules and ephemeral port ranges.

### 5.2. Default Deny and Conditional Exceptions

First identify flows that are **truly required**. Then block all other cross-environment flows. Exception rules must record **rationale, owner, specific source/destination, service/port, expiration if temporary, permitted data, and retirement plan**.

Never write "Staging may access all of Prod because both environments match." Replace with "the authenticated test pipeline may call a **dedicated test endpoint** over HTTPS with limited read permissions and synthetic data," if that is genuinely required.

## 6. On-Premises Design: VLANs, VRFs, and Firewalls

### 6.1. Example Network Mapping

~~~text
VLAN 110  / 10.10.0.0/16  / DEV
VLAN 210  / 10.20.0.0/16  / STAGING
VLAN 310  / 10.30.0.0/16  / PROD
VLAN 410  / 10.40.0.0/16  / SHARED
VLAN 510  / 10.50.0.0/16  / MANAGEMENT
~~~

These are **illustrative addresses only**, not a recommendation to assign a /16 per VLAN in every network. Real designs must consider scale, IPAM, broadcast domains, routing, HA, and migration plans.

VLANs separate **Layer 2**. To control inter-VLAN flows, networks can traverse policy-enforcing firewalls or gateways. **VRFs** separate routing tables, yet route leaking, peering, or forwarding via a shared firewall can still allow traffic across established boundaries.

### 6.2. Common Pitfalls

**Mistake 1 – Dedicated VLANs on the switch mean it is safe by default.** If a Layer 3 switch performs direct inter-VLAN routing with overly broad ACLs, Dev still reaches Prod.

**Mistake 2 – An "allow internal networks" rule covering all environments.** This nullifies isolation whenever all environment CIDRs sit inside one shared address group.

**Mistake 3 – Checking only one-way paths.** VPNs, NAT, policy-based routing, failover links, and multi-location firewalls can create **bypass paths** left untested.

**Mistake 4 – Trusting source IP as identity.** IPs can be dynamic or rewritten by NAT. For administration, combine device checks, user authentication, service authorization, and auditing.

### 6.3. Role of NAC and Management Access

**802.1X/NAC** controls which devices join the network and assigns roles/VLANs per policy. However, a host admitted to a valid VLAN **does not automatically gain** Prod admin rights. Administrative tasks should flow through controlled entry points (bastions, VPN/ZTNA, privileged access workflows) with MFA, dedicated privileged accounts, recorded sessions, and least privilege.

## 7. Cloud Design: Accounts, VPCs/VNets, and Interconnects

In the cloud, a stronger pattern separates **accounts/subscriptions/projects per environment**, each with distinct networks, IAM, secrets, monitoring, and quotas. Example:

~~~text
Organization / Management Group
├── Account/Project: dev
│   ├── Dev VPC/VNet
│   ├── Dev identity + secrets
│   └── Dev workloads
├── Account/Project: staging
│   ├── Staging VPC/VNet
│   └── Staging workloads
├── Account/Project: prod
│   ├── Prod VPC/VNet
│   ├── Prod keys + secrets
│   └── Prod workloads
└── Account/Project: shared-security
    ├── Audit/monitoring
    └── DNS / approved shared services
~~~

Across AWS, Azure, and Google Cloud, **equivalent mechanisms do not behave identically**. Read the enforcement model for security groups, NSGs, firewall rules, network policies, IAM, and routing on your exact platform.

### 7.1. Network Paths and Permission Paths

- **VPC peering / VNet peering / transit hub:** A link can establish routes between environments. Route tables, attachments, route propagation, and correctly placed firewalls must jointly enforce isolation.
- **Private endpoints / PrivateLink and shared services:** Accessing a single service can expose less than linking whole CIDRs, yet still requires reviewing service permissions, endpoint policies, and DNS.
- **Security Groups / NSGs / firewalls:** Restrict IPs, ports, and destinations. On some platforms, **security groups only aggregate allows**, whereas ACLs/NSGs have priorities and denies; never assume identical shadowing semantics across policy engines.
- **IAM/workload identity:** A Dev workload may be network-blocked yet still hold rights to call **cloud control APIs** or read Prod secrets if misconfigured. Separate create, modify, read, deploy, and secret-retrieval permissions.
- **Egress:** NAT gateways and Internet egress provide outbound routing, not destination allowlists. Use egress policies, proxies, DNS policies, and monitoring when outbound data control is required.

### 7.2. Hub-and-Spoke Warning

A **hub-and-spoke** topology conveniently centralizes firewalls, DNS, WAN, or proxies, yet the hub can inadvertently become a **lateral bridge** between Dev and Prod. Verify isolation across **routing tables, pre/post-NAT firewalls, traffic selectors, route propagation, and rights to create new links**.

Dev → shared monitoring and Prod → shared monitoring may both be permitted, yet **that must not let shared monitoring connect arbitrarily from Dev to Prod**. Shared services must isolate tenants, roles, and data per environment.

## 8. Kubernetes: Namespaces Organize, NetworkPolicies Enforce One Layer

In Kubernetes, workloads across multiple **namespaces** share cluster infrastructure, the API server, node networking, and baseline services. Namespaces organize resources and scope RBAC/quotas, yet **do not automatically build a firewall between Pods**.

Standard **Kubernetes NetworkPolicy** defines L3/L4 ingress/egress conditions via pod/namespace selectors, IPBlocks, protocols, and ports. It requires a **CNI/network plugin that enforces it**; applying YAML when the plugin ignores it does not block traffic.

### 8.1. Default Deny Template in a Namespace

Suppose staging runs workloads labeled **`app=frontend`** and **`app=api`** in namespace **`staging`**. First default-deny ingress and egress for all pods in the namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: staging-default-deny
  namespace: staging
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy uses an empty selector to match **all Pods in namespace `staging`**. Under standard NetworkPolicy semantics, without matching allow rules from any applicable policy, new flows into/out of Pods are restricted in both selected directions.

Next, permit **frontend → API** over TCP/8443 on both required sides: ingress into API and egress from frontend.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: staging-api-from-frontend
  namespace: staging
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8443
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: staging-frontend-to-api
  namespace: staging
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8443
~~~

Because **`podSelector` inside ingress/egress appears without `namespaceSelector`**, both selectors match only Pods inside **the same `staging` namespace**. Thus, this policy does not open access to Prod Pods, nor does it open frontend connections to the Internet or databases.

### 8.2. Controlled DNS Allowance

With default-deny egress active, Pods may lose DNS resolution. The example below allows connections to DNS Pods labeled **`k8s-app=kube-dns`** in namespace **`kube-system`**. Verify **actual labels and DNS paths** on your cluster (e.g., NodeLocal DNSCache uses a different path):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: staging-allow-dns
  namespace: staging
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

Inside a single **`to`** entry, `namespaceSelector` and `podSelector` combine with **AND**: selecting only Pods matching the label inside the chosen namespace. Here DNS is opened for all staging Pods; narrow the sender scope further if desired.

**Limitations to remember:**

- NetworkPolicy operates at **L3/L4**; it does not verify JWTs, usernames, database query permissions, or HTTP payloads.
- NetworkPolicies are **additive allowlists**: multiple policies selecting the same Pod **union** permitted flows; standard semantics lack higher-priority deny overrides.
- NetworkPolicy behavior depends on network plugins, Service IP translation, DNS, node traffic, `hostNetwork`, and platform quirks; verify in live tests.
- When Dev and Prod differ greatly in trust, **separate clusters**, node pools, accounts, and admin privileges may be necessary. Same-cluster NetworkPolicies do not match infrastructure separation for control plane/host boundaries.
- These YAML snippets are **learning templates**—apply in lab/staging only after confirming Pod labels, CNI enforcement, and required flows; never deploy blindly to live systems.

## 9. Frequently Overlooked Exceptions

### 9.1. DNS, Time, and Baseline Services

Many systems depend on DNS, NTP, CA/certificate validation, metadata services, service discovery, load balancer health checks, or cloud control endpoints. When enabling default deny, **explicitly list** required baseline services. Never solve failures with **ALLOW 0.0.0.0/0 any port**, which creates overly broad outbound access.

For DNS, choose managed resolvers; if policy requires, block unapproved resolvers and govern DoH/DoT accordingly. Remember **blocking DNS does not block direct-IP connections**.

### 9.2. CI/CD, Artifact Registries, and Third-Party Vendors

A sound deployment workflow **builds and tests in lower-trust environments**, then **promotes verified artifacts** to Prod via an authorized pipeline. Dev Pods never need direct Prod database access just to "ship a release."

- Use controlled artifact registries, signing artifacts or verifying provenance where appropriate.
- Separate **deploy credentials, secrets, and roles** per environment; prefer short-lived credentials where supported.
- Scope Prod pipeline privileges by service and action; require approvals for sensitive changes.
- Never let build runners executing untrusted pull requests hold Prod deployment rights.
- Govern flows to package registries, container registries, and third-party APIs via egress controls or proxies.

### 9.3. Observability, Backups, and Disaster Recovery

Central logging/monitoring ingests data from multiple environments. Separate tenants, indices, read access, retention, and alerts so Dev users cannot freely read Prod logs. If a collector can connect back to all agents, assess lateral movement risk there too.

Backup/DR paths require **target-specific** permissions. Immutable backups unmodifiable by Prod credentials, retention locks, independent restore rights, and restore drills limit ransomware damage. Network segmentation does not replace those backup controls.

### 9.4. Data Moving Between Environments

Copying Prod data to Staging/Dev is a **cross-environment data flow**, even if performed offline via backups/snapshots rather than live network links. Classify and check:

1. Is real data actually approved for testing?
2. Are appropriate **masking, tokenization, and data minimization** applied?
3. Are secrets, access tokens, private keys, and credentials stripped from snapshots?
4. Who can download and decrypt data in lower environments?
5. Are logs, secondary backups, and retention in Staging properly controlled?

A network-isolated environment containing a **full copy of Prod data with weak access controls** still creates severe risk.

## 10. Cross-Environment Threat Modeling

Segmentation should derive from **plausible attack paths**, not merely subnet diagrams.

| Threat Scenario | Initial Condition | Propagation / Impact | Recommended Defenses |
| --- | --- | --- | --- |
| **Compromised Dev → Prod DB** | Dev has routes and open ACLs/SGs to Prod | Reads/modifies live data | Block cross-env by default, separate nets and DB roles, verify deny evidence |
| **Staging shares secrets with Prod** | Secrets or service accounts reused across envs | Credential leaked in Staging calls Prod API/DB | Per-env secret stores, workload identities, and permissions; rotate keys |
| **CI/CD pipeline abused** | Untrusted runner/build holds Prod deploy rights | Deploys malicious artifacts or alters configs | Separate build/deploy rights, artifact provenance, approvals, audits |
| **Shared service acts as bridge** | Shared monitor/proxy has bidirectional links and rights across envs | Compromised shared account reaches multiple envs | Split roles/tenants, restrict connection direction, egress and admin controls |
| **Hub routing opens by mistake** | Transit gateway/VRF route leak exposes Prod to Dev | Bypasses segmentation despite distinct subnets | Audit effective routes, choke-point policies, regression tests |
| **Uncontrolled public Staging** | Test endpoint exposed to Internet with weak auth | Exploited as pivot toward shared services | Restrict public exposure, strong auth, egress policy, asset inventory |
| **Prod to unisolated backup store** | Prod credentials can delete/modify backups | Ransomware destroys backup copies too | Separate backup rights, immutable versions, restore tests, MFA/workflows |
| **Overlooked IPv6 or VPN paths** | IPv4-only firewalls or testing only internal paths | Uncontrolled paths remain open | Inventory dual-stack, VPNs, routes, endpoints; test both address families |

### 10.1. Trust Boundaries Mark Shifting Capabilities

When threat modeling each **Dev → Shared** or **Staging → Prod** flow, document:

~~~text
Asset to protect:      Production data / deployment API / secrets
Potentially exposed:   Developer workstation / CI runner / test Pod
Boundary point:        Dev VPC -> Transit firewall -> Prod VPC
Permitted functions:   None, except approved exceptions
Network controls:      Routing + firewall/SG/ACL + egress policy
Identity controls:     IAM/mTLS/service authorization
Alternate paths:       Cloud APIs, shared services, VPN, NAT, IPv6
Required evidence:     Policy export + route inspection + denied-flow test
Residual risk:         Compromised admin rights, control plane, or secrets
~~~

**Network segmentation shrinks reachability**, yet cannot stop a Dev service **misgranted IAM rights** from modifying Prod resources via cloud APIs. Inspect **both the data plane and control plane**.

## 11. Case Study: Staging Accidentally Reads the Production Database

**Hypothetical lab context:** A company separates three networks:

~~~text
Dev       10.10.0.0/16
Staging   10.20.0.0/16
Prod      10.30.0.0/16
Shared    10.40.0.0/16

Staging API:    10.20.20.10
Staging DB:     10.20.30.10:5432
Production DB:  10.30.30.10:5432
~~~

A developer discovers the Staging application successfully connects to **10.30.30.10:5432**, and the database account used in Staging is also accepted by Prod.

### 11.1. Root-Cause Analysis

1. **Network:** A route exists from Staging to Prod across a transit hub; the firewall allows **10.0.0.0/8 → TCP/5432**, unintentionally encompassing Prod DB.
2. **Identity:** Database credentials were reused across environments; subnet separation alone cannot stop logins once the network permits traffic.
3. **Data:** Staging gained read access to live data, violating the rule to use synthetic data.
4. **Monitoring:** No cross-env alerts existed; flow logs recorded accepted connections without flagging them as anomalous.

### 11.2. Target Design

- Allow only **Staging API → Staging DB** on TCP/5432.
- Allow only **Prod API → Prod DB** on TCP/5432.
- Deny **Staging → Prod DB** and **Dev → Prod DB** at the right control point; remove the overly broad **10.0.0.0/8** source allow.
- Separate credentials, database roles, and secrets per environment; audit cloud control-plane permissions too.
- Update inventory and alert on any Prod access originating from unlisted source environments.

### 11.3. Verification

| Test ID | Source → Destination | Expected Outcome |
| --- | --- | --- |
| ENV-01 | Staging API → Staging DB TCP/5432 | **ALLOW** per policy and valid DB role |
| ENV-02 | Staging API → Prod DB TCP/5432 | **DENY** at network layer |
| ENV-03 | Dev workload → Prod DB TCP/5432 | **DENY** at network layer |
| ENV-04 | Prod API → Prod DB TCP/5432 | **ALLOW** per policy and valid DB role |
| ENV-05 | Staging → Shared DNS via approved resolver | **ALLOW** |
| ENV-06 | Staging → unapproved Internet DNS server | **DENY** if policy forbids DNS bypass |
| ENV-07 | Dev CI/CD identity → Prod secrets API | **DENY** via IAM |
| ENV-08 | Prod deploy identity → approved deploy endpoint | **Conditional ALLOW**, audited |

**Note:** A successful TCP handshake **does not mean** database query rights are valid. Conversely, connection failure can stem from routes, firewalls, stopped services, DNS, or TLS; verification requires correlating enforcement-point and application logs.

## 12. Practice: Analyzing Policy with Simulated Data

The Python snippet below models a **source, destination, and port allowlist** across environments. It **does not touch the network**, replace a firewall, or simulate NAT, routing, or identity. Its purpose is turning a control matrix into explicit test cases.

~~~python
# Illustrative policy set: allowed tuples of (source, destination, TCP port)
allowed = {
    ("staging-api", "staging-db", 5432),
    ("prod-api", "prod-db", 5432),
    ("staging-api", "shared-dns-tcp", 53),
    ("prod-api", "shared-monitor", 443),
}


def permitted(source: str, destination: str, tcp_port: int) -> bool:
    # Unlisted flows are DENY in this simplified model.
    return (source, destination, tcp_port) in allowed


tests = [
    ("staging-api", "staging-db", 5432, True),
    ("staging-api", "prod-db", 5432, False),
    ("dev-api", "prod-db", 5432, False),
    ("prod-api", "prod-db", 5432, True),
    ("staging-api", "shared-dns-tcp", 53, True),
    ("prod-api", "shared-monitor", 443, True),
    ("dev-api", "shared-monitor", 443, False),
]

for source, destination, port, expected in tests:
    actual = permitted(source, destination, port)
    assert actual == expected, (source, destination, port)
    print(f"{source} -> {destination}:{port}: "
          f"{'ALLOW' if actual else 'DENY'}")
~~~

Sample output:

~~~text
staging-api -> staging-db:5432: ALLOW
staging-api -> prod-db:5432: DENY
dev-api -> prod-db:5432: DENY
prod-api -> prod-db:5432: ALLOW
staging-api -> shared-dns-tcp:53: ALLOW
prod-api -> shared-monitor:443: ALLOW
dev-api -> shared-monitor:443: DENY
~~~

**Meaning and limits:** This test validates the **logic of a sample policy**, not live infrastructure compliance. Real verification requires reconciling the service inventory against IPs/CIDRs, labels, VPCs/VRFs, policy engines, security groups, network policies, forward/return paths, IAM, and deployed configs. If a source can spoof identity or mislabel itself, the string `"staging-api"` alone is untrustworthy.

## 13. Phased Segmentation Rollout

Existing environments often harbor implicit connections. Flipping default deny on immediately without discovery can break DNS, monitoring, health checks, or apps. Progress gradually from **observation → policy modeling → testing → controlled enforcement**.

### Step 1. Inventory Assets and Standardize Labels

Attach metadata to every critical resource:

~~~text
environment:  prod | staging | dev | ...
application:  billing-service
owner:        team-payments
data-class:   confidential
criticality:  high
network-zone: app
exposure:     internal
~~~

Prevent workloads from self-attaching `"prod-trusted"` labels to gain elevated rights. Labels/tags are **policy condition inputs**, so permission to modify them is part of the security model.

### Step 2. Observe Active Connections

Collect flow logs/NetFlow/VPC flow logs, proxy logs, firewall counters, DNS logs, and app traces under approved authorization. Classify flows by owner, need, and sensitivity—specifically looking for **Staging ↔ Prod**, **Dev ↔ Prod**, shared-services paths, and Internet egress.

Connection logs do not prove a flow should be permitted: observed connections may reflect misconfigurations or unauthorized activity.

### Step 3. Finalize the Requirements Matrix and Trust Boundaries

Identify asset owners and approve needed flows. Select enforcement mechanisms matching actual routes; never rely solely on a boundary firewall when **alternate paths** exist via private endpoints, service meshes, transit gateways, or cloud APIs.

### Step 4. Design Mechanisms and Configuration as Code

Prefer policy-as-code/IaC with peer review, syntax checks, linting, broad-allow checks, and version control. Avoid letting Dev and Prod share service accounts or vault policies due to copy-pasted IaC templates.

### Step 5. Simulate and Deploy in Waves

Where supported, use **report-only/dry-run/audit mode** or static policy analysis against proposed configs. Then test in lower-risk environments, representative paths, and small batches before full enforcement. Not every firewall or NetworkPolicy engine has an audit-only mode: match your plan to platform capabilities.

### Step 6. Verify Both ALLOW and DENY

Test business flows, blocked flows, DNS/service-name resolution, NAT, IPv6, and return traffic. Distinguish **policy decisions** from **application functionality**. Record rule IDs, sources/destinations, environments, timestamps, config versions, and evidence.

### Step 7. Monitor and Tune

Alert when cross-environment policies expand unexpectedly, Dev → Prod traffic appears, a Dev service account receives Prod rights, or routes/peering change. Maintain an exception workflow with expirations, owners, and periodic reviews.

### Step 8. Prepare Rollback

Before deploying, save a verified configuration snapshot, define stop criteria, assign owners, and document rollback steps; ensure rollback does not accidentally restore overly broad allows that caused the original risk.

## 14. Monitoring and Troubleshooting Segmentation Incidents

| Signal | Observation Source | Interpretation |
| --- | --- | --- |
| Dev/Staging → Prod connections denied by firewall | Firewall/NSG/flow logs | Could be policy working, app misconfiguration, or probing |
| Unexpected cross-env flow permitted | Firewall/session logs, flow logs | Inspect routes, rules, NAT, identities, and business rationale |
| Route/peering/SG/ACL/NetworkPolicy modified | Cloud audit, IaC diff, config repo | Verify change approval, enforcement scope, and drift |
| Prod service outage after rollout | App logs, traces, policy hits, DNS/health checks | Identify blocked legitimate flow and root cause |
| Staging secret/token used against Prod | IAM logs, vault audit, service authorization | Prioritize investigating privilege separation and credential leak |
| Unusual egress volume spike | Proxy/egress firewall/NDR | Check for out-of-allowlist Internet connections or exfiltration |
| Pod DNS resolution errors | CoreDNS logs, CNI/policy logs, authorized probes | Check resolver allow rules, labels, namespaces, DNS Service path |
| Backup/replication stops running | Backup controller, DR health | Identify exact needed ports/targets/identities without opening all traffic |

### Short Investigation Workflow

1. **Locate the flow:** who initiated, from which environment/identity, to which service/port, and when?
2. **Verify the path:** routes, DNS, NAT, firewalls, security groups, CNI, and private endpoints potentially involved.
3. **Verify the policy:** which rule decided, where policy is attached, and how sources/destinations are translated?
4. **Compare against requirements:** is the flow approved and necessary? Is this a false block or privilege leak?
5. **Remediate under control:** apply the smallest rule fix needed via change control and retest both allowed and denied flows.
6. **Preserve evidence:** never write secrets, credentials, or personal data into investigation logs; keep required technical fields for review.

**IDS/IPS/NDR** can detect anomalous cross-environment behavior, yet do not prove segmentation policies are sound by themselves. Combine **static policy audits, runtime observation, and authorized testing**.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Dev and Prod have different IPs, so they are isolated." | If routing and rules permit, two IP ranges can still connect. |
| "Separate VLANs mean no lateral movement." | Inter-VLAN routing, trunks, and bad policies can bridge VLANs. |
| "All traffic from internal networks is trustworthy." | Internal networks can still host compromised endpoints; require identity and authorization. |
| "Having NetworkPolicy means all Pods are isolated." | Requires an enforcing plugin and policies actually matching Pods/directions; standard rules are additive allowlists. |
| "Prod and dev namespaces replace separate clusters." | Namespaces do not fully isolate the control plane, nodes, runtime, or admin permissions. |
| "Separate networks mean separate secrets aren't needed." | Misconfigured secrets and IAM can cross network boundaries via APIs or permitted paths. |
| "Staging must use Prod data to resemble Prod." | Structure and load can be simulated with synthetic or properly de-identified data. |
| "Central monitoring can read all data across all envs." | Shared services must enforce per-environment authorization and data isolation. |
| "Default DENY means the app is guaranteed secure." | Still verify bypass paths, IAM, apps, misconfigurations, and data exposure. |
| "Blocked TCP proves zero data leakage risk." | Paths may exist via cloud APIs, object storage, snapshots, queues, or shared accounts. |
| "Prod cannot be affected by Dev if deploys go via pipeline." | A compromised pipeline or flawed artifact-promotion rights can still impact Prod. |
| "No denied logs means policies are accurate." | Logging may be missing or sampled; run policy inspection and active verification tests. |

## 16. Self-Check Questions and Architecture Exercise

1. **What does environment-based segmentation protect?** Reduces the chance of lower-trust environments affecting data, workloads, and privileges in higher-sensitivity environments; limits blast radius.
2. **Are VLAN, subnet, and trust boundary synonyms?** No. VLANs are L2 separation; subnets are L3 structure; trust boundaries are where privilege and trust assumptions shift.
3. **Why shouldn't Dev connect directly to Prod DB?** Dev undergoes frequent changes and holds broad debugging rights; direct links elevate compromise, leakage, and live data tampering risks.
4. **In what ways should Staging mirror Prod?** Behavior, configuration, and topology under test; not Prod data, secrets, and production privileges.
5. **How does default deny impact DNS?** Blocking egress without a resolver rule breaks name resolution for Pods/workloads. Open DNS only for exact sources/targets/ports.
6. **Do Kubernetes namespaces block Pods in other namespaces by default?** No. Inspect NetworkPolicies, CNI enforcement, and other controls.
7. **Why can a shared service become a risk point?** It connects to and processes data across multiple environments; an over-privileged identity or connection can propagate impact.
8. **A Prod VPC is separated, yet a Dev IAM role can read Prod secrets. Is the design secure?** No. Control plane/IAM represents an open cross-boundary path that must be closed.
9. **If a connection test to Prod DB fails, does that prove a firewall DENY?** No. Correlate rule decision/flow logs with service, routing, and DNS status.
10. **What evidence proves segmentation meets requirements?** Inventory, data flows, approved matrix, effective policies/routes, ALLOW/DENY test outcomes, IAM/secret checks, and monitoring logs.

### Scenario Exercise

An organization operates **Dev, Staging, Prod**, and a **Shared Services** cluster. Staging needs to call a payment testing service, CI/CD needs to deploy releases to Prod, Prod needs to ship logs to Shared, and Dev needs to download packages from the Internet.

Tasks:

1. Draw a DFD and mark at least **four trust boundaries**.
2. Build a matrix of source → destination → protocol/port → purpose → owner → action.
3. Propose policy enforcement points at cloud/VPC, Kubernetes, and service identity layers.
4. Describe how to prevent Staging from using Prod credentials or data while still testing API compatibility.
5. Design at least **six tests**, comprising three ALLOW flows and three DENY flows, with observable evidence.
6. Outline how to fix DNS or health checks failing after enabling default deny without opening all egress.

**Hints:** Use a dedicated sandbox/test payment service or mock; separate Prod deployment pipeline rights from Dev build rights; ship logs to the collector with scoped identities and scrubbed data; route package downloads through an egress proxy or approved sources.

## 17. Checklist for Reviewing a Segmentation Design

- [ ] Asset inventory and owners map accurately to each environment?
- [ ] Flow maps cover **north–south, east–west, and cross-environment** traffic?
- [ ] Approved matrix specifies source/destination/identity/service/port?
- [ ] Cross-environment traffic is blocked by default outside needed exceptions?
- [ ] Checked for bypass paths via transit hubs, peering, VPNs, NAT, IPv6, private endpoints, or shared services?
- [ ] Accounts/projects, IAM, secrets, and control-plane rights separated per environment?
- [ ] DBs, backups, object storage, logs, and test data enforce separated permissions?
- [ ] DNS, NTP, registries, monitoring, health checks, and DR have narrow working rules?
- [ ] Actual enforcement verified for firewalls/SGs/NSGs/ACLs/CNI NetworkPolicies?
- [ ] Both ALLOW **and** DENY tests run, covering API, IAM, and data paths?
- [ ] Every exception has an owner, rationale, review date, and retirement path?
- [ ] Policy/route drift monitoring, anomaly alerts, and rollback procedures exist?

**Conclusion:** Environment-based segmentation succeeds when **each environment holds only the connections and permissions it truly needs**, boundaries are enforced across **network, identity, application, and data**, and test evidence proves both permitted and prohibited flows. VLAN/VPC/namespace structures are only the starting point; **accurate policies and ongoing operations** determine real-world isolation.
