# Cloud Network: Cloud Network Architecture and Security Assurance Evidence

## 1. Learning Objectives

After this lesson, learners can:

- Explain the role of the **cloud network** in the cloud security model and distinguish **existing network connectivity** from **effective reachability**.
- Identify key network components: VPC/VNet, subnets, route tables, internet gateways, NAT, load balancers, firewalls/security groups, private endpoints, DNS, VPNs, dedicated private connections, and Kubernetes networking.
- Design **trust boundaries**, network segmentation, **ingress/egress** controls, administrative flows, and cross-environment connections following the principle of least privilege.
- Build requirements, baselines, tests, and evidence for network security controls; identify limitations of each observation source.
- Perform architecture reviews, configuration checks, path analysis, controlled connectivity testing, and drift detection to establish continuous **cloud network assurance**.
- Handle specific scenarios: a publicly exposed database, uncontrolled egress, security group drift, DNS exfiltration/misrouting, and Kubernetes workload lateral movement.

This lesson belongs to the **Cloud assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The service's scope is building **evidence-based** assessments showing that a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. For cloud networks, evidence must reflect both **declared configurations** and **effective access paths** in the operating environment.

## 2. What Is a Cloud Network?

A **cloud network** is the collection of resources and policies governing how workloads, users, managed services, data resources, and external systems communicate with each other. Cloud networking spans both the **data plane** (actual traffic) and the **control plane** (APIs, configurations, and administrative rights to modify the network).

In traditional models, engineers configured physical routers, switches, and firewalls. In the cloud, many corresponding parts are delivered as services and APIs: subnets, virtual routing, security groups, network policies, cloud firewalls, private connectivity, DNS, and load balancing. This brings automation capabilities yet also enables misconfigurations to propagate rapidly via templates, API permissions, or deployment pipelines.

For example, a delivery application has the following architecture:

```mermaid
flowchart LR
    U["Customers on the Internet"] --> E["CDN / WAF / Public Load Balancer"]
    E --> A["Application private subnet"]
    A --> D["Database private subnet"]
    A --> P["Private endpoint: secrets / storage"]
    A --> F["Egress proxy / firewall"]
    F --> X["Approved external services"]
    O["Admin via identity-aware access / VPN"] --> A
```

In this architecture, public paths serving customers should reach only the edge component. The application and database do not need to accept direct connections from the Internet. However, labeling something a "private subnet" **is insufficient** to conclude the system is secure: you must still examine routes, ingress/egress rules, cross-VPC/VNet connections, peering, DNS, identity policies, and access rights through cloud administration.

### 2.1. Distinguishing Cloud Network Security from Cloud Network Assurance

| Aspect | Cloud network security | Cloud network assurance |
|---|---|---|
| Question | Which access paths must be protected and with which controls? | Is there evidence that controls are properly applied and currently effective? |
| Inputs | Threat model, network diagrams, segmentation policy, business requirements | Baselines, resource states, test results, audit logs, and asset data |
| Techniques | Security groups, firewalls, DNS controls, private endpoints, WAF, mTLS | Policy-as-code, configuration reconciliation, reachability analysis, authorized probing, drift monitoring |
| Outputs | Network architecture and protection rules | PASS/FAIL/UNKNOWN conclusions, evidence, exceptions, findings, and remediation actions |

A plausible-looking topology can still have an open administrative path via another security group, another ACL, an intermediate route, or unrestricted control-plane privileges. Assurance requires proving these assumptions through appropriate checks.

## 3. Cloud Network Components and Security Boundaries

### 3.1. Virtual Network Space, Subnets, and Routing

- **VPC / VNet:** a virtual network space managed within an account/project/subscription and deployment region scope; provides IP address foundations, subnets, routes, and network policies.
- **Subnet:** partitions address ranges for resource groups. Public versus private classification typically depends on **routing capability and resource configuration**, not merely the subnet name.
- **Route table:** determines the next hop for packets toward destination networks, such as local routes, gateways, NAT, or security appliances.
- **Internet gateway / public endpoint:** enables Internet connectivity when paired with appropriate conditions such as public addresses, routes, and allow rules.
- **NAT:** enables outbound connections under a specific network model; NAT does not guarantee only safe destinations are reached and does not replace an egress firewall.
- **Peering, transit/hub networks, VPNs, and private circuits:** link network domains, accounts, or on-premises environments. Each connection creates potential new paths and requires routing scope control.
- **Private endpoint / private service access:** provides private access paths to cloud services or resources; still requires checking DNS, IAM/resource policies, and other access conditions.

Not every service has subnets in the same way. PaaS/serverless services may use public service endpoints, private endpoints, or network integration depending on features and settings. Never infer that a PaaS service sits inside a "private subnet" merely because an application calls it from a private subnet.

### 3.2. Traffic Filtering Layers

| Component | Common role | Limitations to remember |
|---|---|---|
| Security group / virtual firewall | Controls source, destination, port, protocol for a resource or interface | Does not prove the application authenticates the caller properly |
| Subnet ACL / network ACL | Filters traffic by rules at the subnet or segment level | Some platforms are stateless, requiring consideration of return traffic |
| Managed network firewall | Controls routes, domains, stateful inspection depending on service | Effective only if traffic is guaranteed to traverse the inspection point |
| WAF | Filters HTTP(S) using application-layer signals | Does not replace authorization controls or block all attacks |
| Load balancer / reverse proxy | Entry point, routing, TLS termination, health checks | Does not inherently block all other paths into the backend |
| Kubernetes NetworkPolicy | Restricts traffic between Pods/namespaces and network targets per plugin | Enforced only when supported by the CNI; does not replace RBAC, service mesh, or cloud firewalls |
| Private endpoint | Reduces reliance on public paths to reach services | Must verify DNS, access policies, and whether the public endpoint remains allowed |

**Note on provider differences:** on AWS, security groups are stateful, while subnet-level network ACLs are stateless. Corresponding services on Azure and Google Cloud differ in structure, evaluation order, and behavior. Never copy technical conclusions across platforms simply because names sound similar.

### 3.3. DNS and the Identity Layer

DNS directly affects connection paths and destinations. An application intended to use a private endpoint yet still resolving domains to public addresses can send traffic over an unintended path. DNS can also be abused as a command-and-control or data-exfiltration channel, depending on visibility and egress policies.

The network limits *who can connect at the network layer*, whereas **IAM and service authentication** decide *who can do what*. For example, blocking public access to object storage is necessary yet insufficient if a workload identity can read all buckets. Conversely, tight IAM is no excuse to expose database ports unnecessarily to the Internet.

## 4. Threat Modeling for Cloud Networks

To design the right controls, first specify **assets, data flows, trust points, administrative privileges, and consequences of losing control**.

### 4.1. Flows to Include in the Threat Model

1. **North–south traffic:** traffic from the Internet/partners/on-premises to workloads and vice versa.
2. **East–west traffic:** traffic between services, pods, namespaces, subnets, VPCs/VNets, and accounts.
3. **Management plane:** administrative paths, cloud APIs, bastions, operations systems, CI/CD, and connections to the control plane.
4. **Data and secrets access:** paths from workloads to databases, object storage, KMS, secret managers, and sensitive services.
5. **DNS and external dependencies:** name resolution, software updates, telemetry, and third-party APIs.
6. **Disaster recovery / multi-region paths:** sync, backup, restore, and failover flows that may widen access zones.

### 4.2. From Threat Scenarios to Requirements

| Scenario | Risk | Architectural requirement | Assurance check |
|---|---|---|---|
| Database reachable from the Internet | Unauthorized access, service exploitation, data leakage | No public ingress; only approved app subnets/identities allowed | Check endpoints, routes, firewalls; test paths from allowed and blocked sources |
| Compromised app accesses other services | Lateral movement | Permit only required east–west flows | Analyze security groups/NetworkPolicies and test cross-zone connectivity |
| Workload sends data to arbitrary external targets | Exfiltration, C2 | Egress through inspection points, destination allowlist per need | Check routes, policies, egress logs, and test forbidden targets |
| Staff access admin endpoints from the Internet | Administrative takeover | Admin access via identity-aware channel or approved management network, strong auth | Check policies and test from management and public sources |
| Network rules modified outside IaC | Loss of control without detection | Change control, restricted edit rights, drift monitoring | Compare runtime to baseline, audit APIs, and tickets |
| Private endpoint resolves to public IP | Bypasses designed private path | Control DNS/private zones; restrict public access where available | DNS lookup from workload, routes, and service config checks |

In multi-tenant or multi-account environments, separately examine boundaries between customer groups or operations teams. "Residing in the same cloud" does not mean "permitted to access one another."

## 5. Designing Network Architecture on Security Principles

### 5.1. Zoning by Trust Level and Function

A reference architecture can be divided into:

- **Edge zone:** receives external connections via CDN/WAF/load balancers, with abuse protection and appropriate logging.
- **Application zone:** runs backends; receives traffic from edge components or authenticated services.
- **Data zone:** databases, object storage, secret access; accepts only narrow business-required flows.
- **Management zone:** strongly authenticated and logged operational access; avoid placing admin ports directly on the Internet when unnecessary.
- **Shared services zone:** DNS resolvers, logging collectors, artifact registries, service discovery, egress proxies, backups.
- **Partner / on-premises boundary:** routing and permissions per inter-organizational link, avoiding overly broad CIDR advertisements.

Choose zoning based on risk, environment, and real dependency flows. Creating multiple subnets without effective east–west policies or network boundaries does not establish security segmentation.

### 5.2. Ingress Controls

**Ingress** is traffic entering the component or network under consideration. Good rules state clearly: *which source → which destination → which protocol/port → why allowed*. Prefer identifying by security group or service identity where supported by the platform, reducing broad address ranges and hard-to-maintain rules.

Examples:

| Destination | Source | Port | Design conclusion |
|---|---|---|---|
| Public load balancer | Internet | TCP/443 | May be valid if public API, TLS, and edge controls are sound |
| Application | Load balancer security group | TCP/8080 | Permitted per dependency |
| Database | Application security group | TCP/5432 | Permitted for exact caller |
| Database | `0.0.0.0/0` | TCP/5432 | Fails private database baseline |
| Admin SSH/RDP | Internet | TCP/22 or TCP/3389 | Requires strict scrutiny; typically violates private admin baseline |

A `0.0.0.0/0` rule means allowing **all IPv4 addresses** within the rule's scope, which alone does not prove the resource is reachable from the Internet. Public addresses, routes, other policies, and transmission paths must be checked. Also check `::/0` if IPv6 is used in the environment.

### 5.3. Egress Controls

**Egress** matters because compromised workloads often attempt to reach attackers or exfiltrate data. "Private subnet with NAT" does not mean "egress is controlled."

Common measures:

- Restrict egress by default and allow only destinations/protocols needed per workload.
- Use egress proxies, cloud firewalls, DNS policies, FQDN/domain filtering, or private endpoints per platform capabilities; verify traffic actually traverses the inspection point.
- Restrict access to metadata endpoints/credential sources for workloads that do not need them, and protect machine-identity issuance mechanisms.
- Protect DNS resolvers and control use of alternate resolvers; understand that domain allowlists can be affected by dynamic DNS, CDNs, encrypted DNS, and IP changes.
- Monitor outbound behavior, anomalous data volumes, and connections to unapproved regions or targets.

In Kubernetes, restricting egress with NetworkPolicy requires accounting for DNS, time synchronization, telemetry, and flows to cloud services; blocking everything inadvertently can break applications. True safety requires regression-tested allowlists.

### 5.4. Zero Trust and Defense in Depth

Zero Trust does not implicitly trust a connection merely because it originates from an "internal network." Sensitive APIs should combine:

1. Narrow network-path rules.
2. Workload/service identity and end-to-end authentication.
3. Application- or data-layer authorization.
4. Appropriate transport encryption and certificate/key management.
5. Logging and monitoring of both policy changes and access behavior.

mTLS or a service mesh authenticates and encrypts services yet does not replace VPC segmentation, firewalls, and Kubernetes NetworkPolicy. Conversely, network ACLs do not ensure a caller is authorized to perform business actions.

## 6. Responsibility Model and Assessment Scope

In the cloud, providers protect the infrastructure within their service scope, while customers remain responsible for much of network configuration, access permissions, workloads, and data. Exact boundaries depend on IaaS, PaaS, or SaaS models and service agreements.

| Model | What the customer typically needs to assess | Typical evidence |
|---|---|---|
| IaaS VM | VPC/VNet, routes, security groups, firewalls/ACLs, public IPs, OS, and workloads | API snapshots, IaC, logs, reachability tests |
| Container / Kubernetes | NetworkPolicy, ingress gateway, identities, service discovery, network plugins, cloud networking | Manifests, policy evaluations, pod/network observations, audits |
| PaaS database | Public/private accessibility, private endpoints, allowed networks, TLS, identities/policies | Service config APIs, connection test results, access audits |
| Serverless | Function ingress/auth, VPC connectors/egress, service identities, API gateway policies | Service configs, connectors, network tests, service logs |
| SaaS | Tenant network restrictions, IP allowlists, SSO, integrations, audit logs per service | Admin settings, tenant evidence, service assurance reports |

One cannot infer from a provider certification that all customer configurations comply. Provider assurance reports can serve as **supporting evidence** for provider-managed parts; inspecting actual tenant configuration still requires independent organization verification.

## 7. Building Baselines and Acceptance Criteria for Cloud Networks

A **cloud network baseline** needs a version, owner, and applicability conditions. Criteria should avoid vague statements like "firewall configured" and instead specify what traffic is permitted and what constitutes a violation.

Illustrative baseline template:

```yaml
baseline_id: CLOUD-NET-2026-01
asset_class: production-api
owner: platform-security
rules:
  - id: NET-ING-001
    requirement: "Backend accepts requests only from approved load balancer"
    expected:
      source: "sg-public-load-balancer"
      destination: "sg-backend-api"
      protocol: tcp
      port: 8080
    evaluate: "Check rules and effective reachability"

  - id: NET-DATA-002
    requirement: "Production database has no public ingress"
    expected:
      public_endpoint: false
      ingress_only_from: "sg-backend-api"
    evaluate: "Config API, routes/firewalls, access path test"

  - id: NET-EGR-003
    requirement: "Workload outbound follows only approved routes"
    expected:
      allowed_destinations:
        - "private-database"
        - "private-secrets-endpoint"
        - "approved-egress-proxy"
    evaluate: "Policies, routing, egress telemetry, testing"

  - id: NET-MGMT-004
    requirement: "No management ports open directly to the Internet"
    expected:
      forbidden_sources: ["0.0.0.0/0", "::/0"]
      ports: [22, 3389]
    evaluate: "Effective ingress rules, IPv4/IPv6, network path"
```

This is an **illustrative baseline document**, not a schema for a specific cloud tool. For real software, each rule must define normalized fields, data sources, evaluation operators, `NOT_APPLICABLE` cases, severity levels, and exception handling.

### 7.1. Linking Requirements to Risks and Security Controls

A record can connect as follows:

```text
Risk: unauthorized access to production database
    ↓
Objective: no public access path exists to DB
    ↓
Control: data zone segmentation, ingress/route/public endpoint controls
    ↓
Baseline: NET-DATA-002, v2026-01
    ↓
Check: cloud API config + path analysis + authorized connection test
    ↓
Evidence: result at time T, account/region/asset ID
    ↓
Conclusion: PASS / FAIL / UNKNOWN / EXCEPTION
    ↓
Finding + owner + action + re-verification
```

Map against NIST SP 800-53 control groups such as **SC-7** (Boundary Protection), **AC-4** (Information Flow Enforcement), **CM-6** (Configuration Settings), **AU-12** (Audit Record Generation), and sector/cloud benchmarks fitting the product. Mapping helps trace requirements; it does not replace verifying control effectiveness.

## 8. Assessing Cloud Networks Across Multiple Evidence Layers

An assessment that only reads firewall rules cannot capture the full state. Combine:

### 8.1. Design and Architecture Documentation

Verify actual flow diagrams, trust boundaries, zoning, multi-account/on-premises links, failover operations, and responsible components. Confirm permitted flows have owners, business justifications, data zones, and risk levels. Use the threat model to prioritize critical tests.

**Limitation:** design diagrams prove intent, not runtime reality.

### 8.2. IaC / Policy-as-Code

Inspect pull requests, Terraform/Bicep/CloudFormation, or relevant manifests to catch unapproved broad rules, unintended public IPs, wide routes, misconfigured DNS, or misattached policies. CI gates can block certain violations before deployment.

**Limitation:** IaC may be undeployed, deployed to the wrong account, or overridden directly via console/API.

### 8.3. Actual Control Plane Inspection

Query network configuration via cloud APIs: route tables, security groups, NACLs/firewalls, public IPs, endpoint access, load balancer listeners, DNS zones, peering/transit attachments, VPNs, and IAM permissions to alter networking. Reconcile against inventory, environment, and effective baseline.

**Limitation:** configuration does not always reflect full reachability due to overlapping policies, runtime behavior, or un-converged changes.

### 8.4. Path Analysis and Data Plane Testing

- **Reachability / path analysis:** graph-based network and policy analysis answering whether packets from a source have a *feasible path* to a destination/port. Some clouds provide native tools; understand their scope and modeled elements.
- **Connection testing:** from predetermined control positions, test permitted flows and flows that should be blocked. Include IPv4/IPv6 where applicable.
- **Application-level verification:** if requirements include TLS/mTLS, authorization, or API controls, assess at those layers as well.
- **Flow logs / traffic telemetry:** confirm observed traffic, anomalous trends, and egress choke points.

**Limitation:** a failed connection test at one point in time does not prove all sources are blocked; a successful test must confirm whether the source is authorized. Flow logs usually provide metadata rather than packet payloads and have limitations in configuration scope, latency, and service format.

### 8.5. Change History and Continuous Assurance

Link current configuration to commits, change tickets, API actors, change timestamps, and post-release test evidence. Monitor configuration drift and out-of-band changes to routes, public endpoints, and network policies.

A strong assessment answers two separate questions: **does configuration match the baseline?** and **does the effective state satisfy threat model assumptions?**

## 9. Practical Example 1: Assurance for a Production Database

**Context:** application `orders-api` runs in a private application subnet; the production PostgreSQL database must accept TCP/5432 connections only from the application and administrators via an approved management path. No direct public inbound path exists to the database.

### 9.1. Control Checklist

| Item | Expectation | Evidence to collect |
|---|---|---|
| Public endpoint | Database is not public when baseline requires private | Managed DB API metadata, public IP/endpoint |
| Route | Data subnet has no feasible public inbound route | Route tables, peering/transit/VPN connections |
| Ingress | Only app tier and approved admin flow can reach TCP/5432 | Effective SG/firewall rules, source identity |
| Egress from database | Restricted to truly needed services | Effective routes/firewalls, dependency map |
| DNS | Database hostname resolves to private endpoint from app | DNS query from application, private zone config |
| TLS & identity | Client verifies server and authenticates with least privilege | Driver/TLS config, database access policy, and tests |
| Audit | Endpoint/rule changes and critical access sessions logged | Cloud audit events, DB logs, log viewing rights |

### 9.2. Deviation Scenario

During inspection, security finds:

- IaC configuration still marks the database private.
- Managed database API reports the public endpoint is enabled.
- Security group permits TCP/5432 from `0.0.0.0/0`.
- No corresponding change ticket exists.

This is a **critical configuration finding**, requiring rapid verification of effective reachability. Having a public endpoint and broad rule does not automatically prove every Internet source can connect; other layers may still block it. Yet violating the baseline is sufficient to open a finding and execute playbook remediation.

Remediation should include: checking for anomalous traffic, narrowing/reverting to private access, reviewing the modifying actor, verifying from valid and invalid sources, updating preventive controls against recurrence, and saving new evidence. If signs of abuse exist, escalate to incident response.

### 9.3. Post-Fix Acceptance Criteria

A finding should close only when:

1. Cloud API shows public access disabled per baseline.
2. Effective network rules and routes contain no unauthorized public paths.
3. `orders-api` still connects legitimately using the required protocol and identity.
4. Test connections from unauthorized sources are denied within defined test scope.
5. Audit/change records and retest evidence are linked to the finding.

Never treat editing a Terraform file as sole proof that runtime changed successfully.

## 10. Practical Example 2: NetworkPolicy for Kubernetes

Kubernetes is a classic example of **east–west segmentation**. If Pods lack network path controls, a compromised application can attempt to reach other services inside the cluster.

Suppose namespace `payments` hosts three workloads: `gateway`, `api`, and `database`. Requirement: `api` accepts TCP/8080 only from `gateway` and opens outbound TCP/5432 only to `database`. Part of the baseline can be expressed via Kubernetes NetworkPolicy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-traffic
  namespace: payments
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
              app: gateway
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
```

Meaning:

- Only Pods labeled `app: api` in namespace `payments` are governed by this policy.
- `podSelector` under `from` and `to` in this example selects Pods in the **same namespace** as the NetworkPolicy.
- The policy restricts specified TCP flows, yet does not automatically permit DNS egress, telemetry, or other flows. If the app needs those, approved rules must be added.
- This is not *whole-namespace* network isolation; other Pods require appropriate policies of their own.
- Whether NetworkPolicy takes effect depends on a CNI/network plugin supporting enforcement. Traffic via host networks, nodes, or gateways may behave differently depending on the platform.
- Policies control L3/L4 networking within API limits, not replacing service authentication or database authorization.

### 10.1. Evidence for Assessing Kubernetes Networking

```bash
kubectl -n payments get networkpolicy payments-api-traffic -o yaml
kubectl -n payments get pods --show-labels
kubectl -n payments get services
```

These are read-only commands run against an authorized cluster. Use outputs to verify actual label selectors and present network policies. Inspect CNI policies, other policies that might grant extra traffic, and running workload states.

For network policies, multiple rules combine additively (union of allowed flows); one restrictive policy does not guarantee another policy does not open extra traffic. Assessments must evaluate the **effective policy set** for a Pod, not a single file.

Then, from an authorized test source, check these cases:

| Test case | Source → Destination | Expected |
|---|---|---|
| NP-01 | Gateway → API:8080 | Allowed |
| NP-02 | Unauthorized Pod → API:8080 | Blocked |
| NP-03 | API → Database:5432 | Allowed |
| NP-04 | API → Other Pod:5432 | Blocked unless another rule allows |
| NP-05 | API → DNS resolver | Depends on additional DNS rules and cluster architecture |

Test only approved addresses/targets in test environments or under appropriate production procedures; log test source, timestamp, outcome, and scope to avoid extrapolating "the entire cluster is locked down."

## 11. Practical Example 3: Detecting Cloud Firewall Drift

A team manages network rules via versioned IaC. The baseline rule specifies "port 22 allowed only from the organization's VPN range." The runtime API reveals an additional rule permitting TCP/22 from `0.0.0.0/0`.

A detector can compare two normalized rule sets:

```json
{
  "asset": "production-admin-security-group",
  "baseline_version": "CLOUD-NET-2026-01",
  "expected": [
    {"direction": "ingress", "protocol": "tcp", "port": 22, "source": "10.8.0.0/16"}
  ],
  "observed": [
    {"direction": "ingress", "protocol": "tcp", "port": 22, "source": "10.8.0.0/16"},
    {"direction": "ingress", "protocol": "tcp", "port": 22, "source": "0.0.0.0/0"}
  ]
}
```

A minimal evaluation model:

```python
import ipaddress
import json
from pathlib import Path


def canonical_rule(rule):
    return (
        rule["direction"].lower(),
        rule["protocol"].lower(),
        int(rule["port"]),
        str(ipaddress.ip_network(rule["source"], strict=False)),
    )


snapshot = json.loads(
    Path("network-snapshot.json").read_text(encoding="utf-8")
)
expected = {canonical_rule(rule) for rule in snapshot["expected"]}
observed = {canonical_rule(rule) for rule in snapshot["observed"]}

unexpected = sorted(observed - expected)
missing = sorted(expected - observed)

print("Unexpected rules:", unexpected)
print("Missing rules:", missing)
print("Policy match:", not unexpected and not missing)
```

With the illustrative snapshot, `unexpected` contains the public SSH rule. That is a **drift signal**. Real-world checks also need to handle IPv6, port ranges, source security-group rules, inherited rules, egress, data-source health, and read-permission failures. The snippet above only reads a JSON file; it does not touch cloud APIs or modify firewalls.

### 11.1. Result Semantics

- `PASS`: the applicable rule is verified with sufficiently trustworthy data within the measured scope.
- `FAIL`: a baseline violation confirmed from an appropriate source.
- `UNKNOWN`: configuration could not be collected or effective permissions/paths could not be evaluated.
- `NOT_APPLICABLE`: rule does not apply to that asset class/environment.
- `EXCEPTION_APPROVED`: deviation exists yet risk has been accepted for a limited time; never recorded as PASS.
- `PENDING_ROLLOUT`: within an approved change window; must recheck upon expiry.

Never treat a collector losing query permissions as "no violations found." For a production security group, `UNKNOWN` must trigger coverage or telemetry remediation.

## 12. DNS, Private Endpoints, and Hard-to-See Paths

### 12.1. Verifying Domains and Private Endpoints

An application is configured to use a managed database or object storage via a private endpoint. Verify:

1. DNS resolution from **the actual workload or source subnet** returns the designed address/target.
2. Private endpoint/route is attached to the right network and permitted by policies.
3. Target resource has appropriate IAM/resource policies.
4. If "private only" is required, the public endpoint and alternate public paths are restricted per service capabilities.
5. Traffic flow is verifiable via logs or authorized connection tests.

A hostname returning a private IP does not prove the connection is secure if access identities are overly broad or the resource still has an open public path.

### 12.2. Egress DNS and Metadata Services

DNS policies require separate inspection because applications may resolve names via multiple resolvers or encrypted DNS mechanisms. Domain filtering is effective only for traffic passing through the corresponding inspection system. For cloud metadata endpoints, restrict unnecessary access, follow provider metadata protection mechanisms, and minimize workload identity permissions.

### 12.3. Cross-Account, Cross-Region, and On-Premises Connectivity

When using peering, transit gateways/hubs, VPNs, or private circuits, verification questions include:

- Are overly broad routes advertised or do transitive paths expose the data zone?
- Do overlapping CIDRs cause unintended NAT or routing?
- Does routing policy bypass egress inspection zones?
- Is partner access still appropriate after contract/permission changes?
- Does cross-region failover preserve equivalent protection levels?

A connection that is physically or provider-private does not automatically ensure data is encrypted or callers are properly authenticated. Clarify each assurance layer per the threat model.

## 13. Observation, Logging, and Network Data Verification

### 13.1. Telemetry Groups to Combine

| Source | What it proves | Limitations |
|---|---|---|
| Cloud config snapshot | Objects and rules configured at collection time | Does not reflect full effective state |
| Cloud audit log | Who/which API altered networking, when, and change details | Does not confirm traffic traversed |
| VPC/VNet flow log | Connection metadata observed where logging is enabled | Lacks full payloads; subject to latency and limits |
| Firewall/WAF log | Filtering decisions at a specific checkpoint | If traffic bypasses it, no logs exist |
| DNS query log | Domains queried at the observed resolver | Not all connections use that resolver |
| Application access log | Requests, app identities, and business outcomes | Does not describe full L3/L4 flows |
| Network test evidence | Path test results from one source to one target | Proves only that case, time, and test condition |

Avoid interpreting "no traffic seen in flow logs" as "no access path exists." There may simply have been no requests, logging was not enabled in scope, or telemetry collection was incomplete.

### 13.2. Protecting Observation Data

Network telemetry can contain internal IPs, domains, paths, service identifiers, and operational metadata. Apply viewing permissions, retention periods, data classification, and avoid exposing sensitive details on public dashboards. For packet capture or TLS inspection, assess necessity alongside privacy, performance, and key-security impacts.

### 13.3. Combining Active and Passive Checks

- **Passive:** API queries, audit/flow log analysis, drift monitoring.
- **Active:** path analysis, connection tests, and authorized TLS/authorization checks.
- **Design:** reviewing threat models, baseline docs, diagrams, and approvals.

These three evidence sources reinforce each other and surface contradictions. For example, baseline states the data zone has no public ingress, config API shows a broad ingress rule, yet testing from an Internet source times out. The appropriate conclusion is "configuration violation exists; reachability from the tested source is unconfirmed"; never change it to PASS.

## 14. Organizing Cloud Network Assurance Across the Lifecycle

```mermaid
flowchart TD
    A["Inventory + data classification + threat model"] --> B["Network baseline + trust boundaries"]
    B --> C["IaC / policies + code review"]
    C --> D["Static checks + release approval"]
    D --> E["Deploy + collect runtime configuration"]
    E --> F["Path analysis + authorized tests"]
    F --> G["Evidence + findings + risk decision"]
    G --> H["Remediation / approved exception"]
    H --> I["Recheck + drift monitoring"]
    I --> B
```

### 14.1. Pre-Deployment

Design from dependency maps, opening connections strictly per specific business flow. Every impactful change to ingress/egress, routing, or identity needs a change record, accountable owner, and impact analysis. Use reviews and policy-as-code in pipelines to block obvious violations like public databases or Internet-open admin ports.

### 14.2. Post-Deployment

Collect live configurations and compare against the asset's applicable baseline. Use network path analysis, controlled testing, and telemetry to confirm critical paths. Report coverage, not just rule PASS rates. If collection permissions are lacking or assets are uninventoried, record `UNKNOWN` and resolve.

### 14.3. On Change

Ingest events from audit APIs, IaC applies, or management systems to immediately evaluate affected assets; combine with periodic full scans to catch missed drift. All fixes should flow back into managed configuration sources, be retested post-fix, and add guardrails against recurrence.

### 14.4. During Network Incidents

When unauthorized access is suspected, inspect both **network flows** and **IAM/control-plane permissions**. Attackers may alter security groups or routes via cloud APIs. Temporarily blocking a route reduces impact yet is insufficient if the credentials used to alter rules remain valid. Remediation must coordinate with incident response, revoke permissions/tokens where needed, and preserve forensic evidence.

## 15. Assessment Evidence and Result Reporting

A result record must include: asset, network scope, baseline and rule versions, expected/observed, check method, source, timestamp, result, exceptions, findings, and accountable owner.

Illustrative record, **not an actual measurement**:

```yaml
assessment_id: CLOUD-NET-ASMT-2026-011
asset_id: orders-db-prod
cloud_scope: "account-prod / region-a / vpc-app"
environment: production
baseline_id: CLOUD-NET-2026-01
rule_id: NET-DATA-002
expected: "No public inbound to PostgreSQL"
observed: "Public endpoint enabled; TCP/5432 from 0.0.0.0/0"
status: FAIL
checked_at: "2026-11-28T03:40:00Z"
collector: "cloud-network-auditor/1.3"
evidence_refs:
  - "evidence://cloud-network/assessment-011/config"
  - "evidence://cloud-network/assessment-011/path-analysis"
owner: database-platform-team
finding_id: "NET-FINDING-2026-044"
remediation_status: OPEN
```

Protect evidence with proper access controls, and record tool versions, data sources, query parameters, test scopes, and timestamps. If data contains sensitive information, extract needed fields and reference the secure evidence store rather than attaching raw outputs for unauthorized viewers.

### 15.1. Evidence Quality

| Attribute | Assessment question |
|---|---|
| Exact asset | Are resource ID, tenant/account, region, VPC/subnet/namespace present? |
| Exact baseline | Are rule version, applicability conditions, and approval present? |
| Sufficient coverage | Were ingress, egress, IPv4/IPv6, alternate paths, and multi-account checked? |
| Timely | Does evidence still reflect current runtime state? |
| Exact semantics | Does it prove configuration or effective reachability? |
| Reproducible | Are method, source, tool version, and test parameters recorded? |
| Trustworthy | Is evidence protected against tampering with proper audit trails? |
| Tracked remediation | Are finding, owner, SLA, exception, and post-fix recheck present? |

### 15.2. Closing Findings and Managing Exceptions

An unremediated finding kept for business reasons must have an asset owner, authorized risk approver, rationale, compensating measures, expiration date, and remediation plan. If time-bound acceptance is granted, record `EXCEPTION_APPROVED`, never PASS. Reassess upon expiration. For fixed findings, store reconcilable **before and after** evidence proving the control was restored.

## 16. Metrics and Common Assessment Errors

### 16.1. Operational Metrics

| Metric | Meaning |
|---|---|
| Network asset coverage | Percentage of in-scope assets identified with owners and appropriate baselines |
| Assessment coverage | Percentage of target objects successfully inspected during the cycle |
| Public exposure findings | Count of assets/services publicly exposed outside baseline, grouped by risk level |
| Excessive-rule rate | Percentage of source/destination/network rules broader than approved needs |
| Drift detection latency | Time from out-of-band change to detection |
| Remediation time | Time from detection → fix completion and verification |
| Exception aging | Count of active, expiring-soon, and overdue exceptions |
| Evidence freshness | Age of config/flow data relative to reporting time |

Example: 200 assets require inspection; the tool succeeds on 160, of which 12 have findings. Report **80% assessment coverage** and **12/160 inspected assets have findings**; never claim 94% of all assets are secure. Uninspected assets are an assurance gap to resolve.

### 16.2. Common Mistakes

1. **Equating private subnets with security:** ignores peering, routes, endpoints, management access, and IAM.
2. **Checking only IPv4:** misses IPv6 `::/0` or other public addresses.
3. **Assuming no open ingress means no risk:** broad egress can still allow C2 or data exfiltration.
4. **Looking at only one security group:** forgets other rules, other NetworkPolicies, or cloud firewall layers.
5. **Equating WAF with firewall and authorization:** controls at different layers do not replace one another.
6. **Trusting IaC files without checking runtime:** console/API edits can cause drift from baseline.
7. **Ignoring DNS / private endpoints:** misconfigured DNS sends applications over unintended paths.
8. **Assuming no logs means no access:** telemetry may be missing, no requests occurred during measurement, or log scope is incomplete.
9. **Ignoring control-plane edit rights:** principals able to modify networking can disable policies even if current rules look right.
10. **Auto-removing rules without impact analysis:** may break valid backup or emergency paths.
11. **Reporting FAIL without owner and evidence:** creates alert volume without actionable verification or remediation.
12. **Reporting PASS for unscanned assets:** distorts assurance rates and hides blind spots.

## 17. Exercise: Assessing a Commercial Application's Cloud Network

A system has the following architecture:

- Public load balancer serving HTTPS to users.
- Two groups of application instances running in private subnets.
- Managed PostgreSQL in the data zone.
- Storage and secret manager accessed via private endpoints where available.
- On-premises connection via VPN.
- Centralized collection of network logs.

During review, five observations arise:

| Code | Observation |
|---|---|
| A | Database has an inbound security group rule for TCP/5432 from `0.0.0.0/0` |
| B | Application permits outbound TCP to all Internet addresses, without a dependency list |
| C | DNS from the application resolves the object storage name to a public endpoint |
| D | A service account holds permissions to modify all security groups and route tables without administrative need |
| E | Flow logs are not enabled in a new VPC, yet the dashboard shows 100% "network secure" |

**Requirements:**

1. Classify the risk of each observation; state what information is missing before concluding effective reachability.
2. For A, design verification using configuration + path analysis + connection tests from permitted and unpermitted sources.
3. For B and C, determine a dependency map and how to control egress/DNS while preserving application operation.
4. For D, propose IAM boundaries and audit trails to restrict modification of security controls.
5. For E, design assessment coverage calculation and `UNKNOWN` representation so reports are not misleading.
6. Create three baseline rules with `rule_id`, scope, expected value, check method, priority, owner, and finding closure criteria.
7. Specify what before- and after-remediation evidence must be retained.

**Self-assessment guidance:**

- **A:** baseline-violating ingress rule requires priority handling; check public endpoints/routes to determine actual reachability. Do not wait to prove successful exploitation before fixing weak configs.
- **B:** overly broad egress is a risk; inventory dependencies, route outbound traffic through appropriate inspection points, and test changes.
- **C:** likely a DNS/private-endpoint issue; check hostname resolution, routes, access policies, and public access settings.
- **D:** a control-plane risk; network modification rights must follow job duties and be subject to approvals/monitoring.
- **E:** incomplete coverage; assign `UNKNOWN` to scopes missing telemetry and fix the reporting pipeline.
- Findings should close only after **runtime evidence** matches the baseline and legitimate business flows continue operating.

## 18. Summary

Protecting a cloud network requires understanding both **packet paths** and **configuration change permissions**. Baselines must cover ingress, egress, trust boundaries, DNS, private connectivity, administration, IPv4/IPv6, and multi-account/region cases. Network security is genuinely assured only with **point-in-time evidence**: approved configurations, runtime data sources, feasible-path analysis, authorized tests, appropriate logs, and change traceability.

In the `SECURITY_SECURITY_ASSURANCE` program, the goal is not counting how many firewall rules are configured, but **proving the system meets defined security requirements, knowing clearly what remains unassessed, and remediating impactful deviations**. Every assessment should end by asking: **which flows were tested, on which assets, against which baseline, by what method, at what timestamp, and what risks remain to handle?**
