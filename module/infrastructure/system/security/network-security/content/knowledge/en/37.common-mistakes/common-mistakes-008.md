# Sharing One Security Group Across All Workloads

In cloud network architectures, a **security group (SG)** is a traffic control mechanism attached to network resources or workloads according to the provider's model. When standing up an environment quickly, many teams create one shared SG, open enough ports for every component to work, and attach it to web servers, APIs, databases, bastions, batch workers, and even test environments. The system works immediately, yet this SG gradually accumulates the access permissions of **all workloads**.

This is a common mistake in the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module. It weakens **least privilege**, **network segmentation**, and the ability to verify trust boundaries. If one workload is compromised, overly permissive shared rules can facilitate lateral movement into data services and the management plane. This lesson's goal is to understand the mechanism, recognize the mistake, and replace it with rule designs aligned to **approved business flows** while keeping systems running normally.

> **Terminology scope:** detailed explanations of additive SG unioning, stateful rules, and SG references use the AWS VPC model as an example. Azure Network Security Groups (NSGs), Google Cloud VPC firewall rules, and microsegmentation platforms differ in policy attachment, rule precedence, traffic direction, and evaluation logic. Do not apply AWS-specific semantics verbatim to every platform.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a single shared SG across all workloads typically violates the principle of least privilege.
2. Describe the impact of shared allow rules on attack surface, dependency coupling, and lateral propagation incidents.
3. Distinguish **an SG shared across workloads with identical roles** from **an SG shared arbitrarily across distinct roles and trust zones**.
4. Design a source–destination–service–action matrix and map it to role- and environment-specific SGs.
5. Understand union semantics when attaching multiple SGs to a network interface in AWS, and SG limitations regarding identity, DNS, and L7 controls.
6. Plan a phased SG split with positive/negative flow tests, rollback, and monitoring.
7. Define owners, approval rationale, IaC workflows, and drift checks to prevent recurrence.

## 2. What Does a Security Group Control?

Broadly, an SG defines which inbound or outbound network connections are permitted for resources within its attachment scope. A rule typically describes:

| Component | Meaning | Example |
| --- | --- | --- |
| Direction | Inbound or outbound traffic | Ingress from application to database |
| Source / destination | Allowed CIDR, address, or SG per platform | App SG accessing DB SG |
| Protocol | TCP, UDP, or supported protocol | TCP |
| Port / port range | Service port of permitted flow | 443, 5432 |
| Scope | Target resource, interface, tenant/VPC, and environment | Production API fleet |
| Owner / purpose | Service owner and why the connection must exist | API needs to query PostgreSQL |

### 2.1. Common Characteristics of AWS VPC Security Groups

In **AWS VPC** SGs:

- SGs behave as **stateful** filters: return traffic for an already-allowed session is generally permitted via connection tracking without a separate matching rule in the reverse direction.
- SG rules are **allow rules**; SGs have no explicit deny rules. Without a matching allow rule, new traffic in that direction is blocked by default.
- When a network interface has **multiple SGs** attached, permissions across the SGs are **combined (union)**. A second tight SG cannot narrow a broad allow rule already granted by the first SG.
- SGs can reference another SG as source/destination where supported by the platform. Such references manage membership by role without manually maintaining individual IP addresses.
- Rules enforce at supported ENI/resource boundaries; attaching an SG to an instance does not restrict all control-plane interactions or traffic outside ENI scope.
- Default or newly created SGs may carry broad outbound rules depending on creation method and configuration. Always **inspect actual rules**, especially egress, rather than assuming from the SG name.

For example, an API host attaches two SGs:

~~~text
SG api-restricted:
  ALLOW inbound tcp/8443 from ALB-SG
  ALLOW outbound tcp/5432 to DB-SG

SG all-workloads:
  ALLOW inbound tcp/22 from USER-SUBNET
  ALLOW inbound tcp/5432 from VPC-CIDR
  ALLOW outbound all to 0.0.0.0/0

Effective permissions on API host = union of ALLOW rules from both SGs.
~~~

Even though **api-restricted** is tightly scoped, **all-workloads** still grants wide access. Attaching a stricter SG **does not override** permissions from an existing broad SG. This is crucial when migrating gradually from one shared group to dedicated groups.

### 2.2. What SGs Do Not Solve on Their Own

SGs are not user authentication systems, API authorization engines, web application firewalls, DLP, or IDS/IPS. Allowing TCP/5432 does not ensure PostgreSQL queries succeed; it only permits the network path per platform semantics. Protect upper layers with database auth, encryption, IAM, secret management, and logging.

SGs also do not typically evaluate **fully qualified domain names (FQDNs)** directly like a dedicated secure web gateway, inspect API routes, or replace application-layer egress controls. For Azure or GCP, consult platform-specific documentation rather than assuming similarly named constructs work identically.

## 3. How Does the "One SG for Everything" Mistake Emerge?

Hypothetical scenario: a project starts with three machines, so operations creates **shared-prod** for web, API, and database. Whenever connectivity fails, they add a rule. Later the system adds batch workers, a bastion, log forwarders, caches, CI runners, and test services. Each team hitting a connection error asks to open another port in **shared-prod**.

~~~text
Initially:
  Web + API + DB -> shared-prod: tcp/443, tcp/5432

After many changes:
  Web + API + DB + Batch + Bastion + CI + Cache -> shared-prod
  Inbound: 22, 443, 5432, 6379, 8080, ...
  Outbound: ALL
  Sources: VPC CIDR, VPN CIDR, partner CIDR, ...
~~~

Initially, a rule might genuinely serve only the API. Yet as new workloads attach the same SG, **new workloads inherit permissions from legacy rules**, even without needing those ports. Conversely, each rule added for a new workload expands permissions for **every existing workload in the group**.

This sprawl creates **policy coupling**: a change to support one system can affect dozens of others. The SG becomes an unstructured bag of permissions that no longer reflects application architecture.

### 3.1. Warning Signs

- Generic group names like `all`, `common`, `shared`, `default`, or `universal` attached across distinct roles.
- Rules with wide port ranges or all protocols; sources containing VPC-wide CIDRs, large subnets, or unjustified `0.0.0.0/0` and `::/0`.
- One SG attached to public web, private application, database, and management resources.
- Database or SSH rules added to debug one workload's connectivity error, yet applied environment-wide.
- The same SG pattern reused across production and non-production through messy governance; although an AWS SG belongs to one VPC, copying broad rule sets across environments reproduces governance coupling.
- No flow owners; nobody knows which app each rule serves.
- Removing an "unused" rule unexpectedly breaks another system.
- In IaC, a variable like `global_security_group_id` passed into most modules regardless of workload role.

## 4. Security and Operational Consequences

| Impact | Causal Chain | Consequence |
| --- | --- | --- |
| Lateral movement | Low-trust host permitted to connect to internal ports of many hosts | Compromised workload gains paths to other services |
| Expanded attack surface | All workloads accept traffic on ports only one service needs | Admin, cache, and database ports exposed to probing from wrong zones |
| Large blast radius | Editing shared SG affects every attached interface | Bad rule can expose or break numerous workloads at once |
| No least privilege | Permissions reflect the union of the entire project's needs | Impossible to justify why a workload holds specific access |
| Hard-to-manage drift and exceptions | Temporary rules mixed inside shared group | Difficult to set expirations and revoke per application |
| Slow investigations | One rule covers many workloads without clear ownership | SOC struggles to trace origins and judge valid traffic |
| Poor environment isolation | Web, API, DB, or staging/prod share broad rule templates | Architectural flaws repeat as the project scales |
| Deployment risk | Adding or deleting rules on a heavily shared group | Small edits can impact large numbers of systems |

**Blast radius** here is the set of workloads affected if the SG is misconfigured, misattached, or one permitted workload is compromised. Blast radius depends on **routing, listening services, IAM, and upper-layer controls**; you cannot assert all hosts are compromised simply because they share an SG.

## 5. Example: How Far Can a Compromised Workload Reach?

Suppose an environment has four groups:

| Workload | Function | Access Paths Actually Needed |
| --- | --- | --- |
| ALB/public entry | Receives HTTPS from users | Internet → ALB TCP/443 |
| API service | Processes app requests | ALB → API TCP/8443; API → DB TCP/5432 |
| Database | Stores business data | Only API → DB TCP/5432; separate backup flow |
| Bastion/management | Controlled admin access | VPN → Bastion SSH; Bastion → managed hosts on exact ports |

If all four workloads use **shared-prod** with inbound 22, 443, 5432, 8443 from all app subnets and wide outbound, a web/API host suffering remote code execution can **probe and connect** to internal endpoints it should never even reach.

Distinguish clearly:

- **Network reachability:** SG and routing allow packets to reach the port.
- **Service exposure:** a service is actually listening on that port.
- **Authentication/authorization:** credentials allow logging in or executing actions.
- **Compromise:** actual takeover or data access occurred.

Sharing an SG widens the first two layers; it does not prove the latter two were breached. Reports should accurately state **"out-of-policy flows are reachable at the network layer"** when that is what was verified.

## 6. When Is Sharing an SG Reasonable?

**Not every case where one SG attaches to multiple resources is wrong.** The mistake is lumping together resources with **different access needs and trust levels**.

Sharing an SG makes sense across multiple instances or pod nodes belonging to the **same service role, same environment, same policy, and same lifecycle**. For example, 20 API workers running the same deployment and needing identical flows (ALB → API, API → DB, API → DNS). Sharing one SG across that API fleet reduces policy bloat and preserves consistency.

Conversely, attaching one SG to bastions, DBs, public web tiers, and batch workers signals broken boundaries. Even two workloads listening on TCP/443 should not automatically share an SG: one faces the Internet while the other handles only internal API calls; their traffic directions and trusted peers differ.

### 6.1. Assessment Criteria Before Sharing

1. Do the workloads share the same trust zone, environment, purpose, and data sensitivity?
2. Are their **minimum required** inbound and outbound flows identical?
3. Do they share the same owner, approval workflow, and change cadence?
4. When a rule is added, do all workloads attached to that SG truly need it?
5. If one workload is compromised, does the policy block unnecessary lateral paths?
6. Can the team migrate workloads or revoke rules without impacting unrelated services?

If answers are unclear, split SGs along **security role/service boundaries** before adding new permissions.

## 7. Right Design Model: Role-Based Policy Sets

A clean model for a three-tier application:

~~~mermaid
flowchart LR
    Internet["Internet users"] -->|"HTTPS 443"| ALB["ALB - SG edge"]
    ALB -->|"HTTPS 8443"| API["API - SG api"]
    API -->|"PostgreSQL 5432"| DB["DB - SG database"]
    VPN["Admin VPN"] -->|"SSH 22"| BA["Bastion - SG bastion"]
    BA -.->|"Approved admin ports only"| API
    BA -.->|"Only when needed"| DB
    DB -.->|"Approved backup flow"| BK["Backup service"]
~~~

This model separates flows cleanly:

| Source | Destination | Protocol | Decision | Owner/Rationale |
| --- | --- | --- | --- | --- |
| Internet | ALB | TCP/443 | ALLOW | Public HTTPS per application design |
| ALB SG | API SG | TCP/8443 | ALLOW | App receives requests from ALB |
| API SG | DB SG | TCP/5432 | ALLOW | API queries PostgreSQL |
| Internet | DB SG | TCP/5432 | DENY by default | No public DB access |
| Web/guest subnet | Bastion SG | TCP/22 | DENY by default | Only admin VPN reaches bastion |
| Admin VPN | Bastion SG | TCP/22 | Conditional ALLOW | Requires IAM/MFA, monitoring, and approval |
| API SG | Any Internet target | ALL | Not allowed by default | Define egress requirements explicitly |
| Batch SG | DB SG | TCP/5432 | Only if business requires | Independent flow with owner and review |

This table is a **logical flow matrix**, not a provider deployment file. AWS SGs use allow rules plus implicit deny; in the AWS model, DENY rows typically mean **creating no corresponding ALLOW**, while still verifying other attached SGs, routes, and additional controls.

### 7.1. Name by Role Instead of Generic Project Names

Suggested names:

~~~text
prod-public-alb
prod-orders-api
prod-orders-db
prod-batch-reconcile
prod-admin-bastion
nonprod-orders-api
nonprod-orders-db
~~~

Naming aids governance, yet **is not proof of security**. Always inspect actual rules, attached network interfaces, and referenced source/destination objects.

### 7.2. Boundaries Matter More Than SG Count

Do not mechanically enforce "one SG per VM," which causes policy sprawl, duplication, and management pain. Aim for **one clear, easily justified, owner-backed policy per workload set sharing equivalent access needs**. A large application may need multiple role-based SGs; many identical instances can share one.

## 8. What Do SG References Accomplish?

In AWS, rules can reference source/destination SGs where supported. For **API → DB**, the DB's inbound rule can specify **source SG = api**, rather than hard-coding individual API instance IPs.

Benefits:

- Scale API instance count without manually updating IP lists.
- Bind permissions to role membership, reducing IP-reuse risks.
- Easier to read: "DB accepts PostgreSQL from `api-sg`" instead of the entire VPC CIDR.
- Separation of duties: API owner requests the flow, DB owner approves, network team deploys.

**Warning:** SG references **do not turn SGs into absolute trusted user identities**. Attaching another ENI to `api-sg` expands the allowed source set. Attaching/detaching SGs, editing rules, changing tags, or launching workloads requires IAM governance, IaC reviews, and monitoring. References also carry limits across VPCs/peering/interconnects, so verify actual platform support.

Do not assume an SG-referenced inbound rule automatically creates the outbound rule on the source. Under restricted-egress designs, ensure **both source outbound and target inbound** allow new sessions. Return packets for permitted sessions follow stateful tracking.

## 9. Illustrative Configuration Example (AWS Terraform)

The HCL example below illustrates only the **PostgreSQL flow between the API SG and DB SG**. Other SGs, VPCs, egress rules, and infrastructure resources must be defined in a real deployment. Do not treat this snippet as a complete production-ready module.

~~~hcl
# AWS provider example using dedicated rule resources.
# Do not mix inline rules and dedicated rule resources
# on the same security group when doing so creates management conflicts.

resource "aws_security_group" "api" {
  name        = "prod-orders-api"
  description = "Application tier for Orders API"
  vpc_id      = var.vpc_id

  tags = {
    Application = "orders"
    Environment = "prod"
    Owner       = "orders-platform"
  }
}

resource "aws_security_group" "db" {
  name        = "prod-orders-db"
  description = "Database tier for Orders API"
  vpc_id      = var.vpc_id

  tags = {
    Application = "orders"
    Environment = "prod"
    Owner       = "orders-data"
  }
}

# DB accepts connections only from ENIs belonging to the API SG,
# strictly on the PostgreSQL port.
resource "aws_vpc_security_group_ingress_rule" "db_from_api" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.api.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Approved API to DB access"
}

# Include when API design restricts egress.
# Even when DB ingress is permitted, API outbound must still be evaluated.
resource "aws_vpc_security_group_egress_rule" "api_to_db" {
  security_group_id            = aws_security_group.api.id
  referenced_security_group_id = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "API outbound to PostgreSQL"
}
~~~

A complete configuration must also cover ALB → API, DNS/NTP/observability, backups, health checks, and legitimate app dependencies, and remove overly broad default egress if policy restricts outbound, aligned with provider version semantics. Inspect any other SGs attached to the ENI. This snippet **does not configure DB auth**, IAM, KMS, secret rotation, or backups.

### 9.1. Verification Conditions for the Example

- API instances/ENIs attach only designed SGs; no `all-workloads` SG widens access.
- DB ENIs do not concurrently attach an SG opening PostgreSQL to the entire VPC or Internet.
- API can connect to DB on TCP/5432; web/guest sources cannot reach DB on that port unless authorized.
- Other API dependencies are accounted for without breaking DNS, health checks, or valid secret retrieval.
- Rules are managed in one clear IaC source rather than mixing tools and causing drift.

## 10. Both Ingress and Egress Must Be Designed

Many projects tighten inbound while leaving outbound as **ALLOW all**. That may be an approved temporary choice, yet rarely meets least privilege for databases, secret stores, workloads handling sensitive data, or environments with DLP/egress mandates.

Document **legitimate outbound targets** per role:

| Workload | Outbound to Verify | Approach |
| --- | --- | --- |
| Public ALB | To target API/health checks on exact ports | Restrict to API SG/approved targets |
| API | DB, cache, DNS, identity/secrets, and business services | Allow per real dependencies; add proxies/endpoints where needed |
| DB | Backups, logging, replication, and ops services | Do not open full Internet without justification |
| Batch worker | Queues, DBs, or object storage per job | Separate from API privileges; assign owner per flow |
| Bastion | Only approved management endpoints and logs/audit | Avoid turning bastions into unrestricted bridges |
| Telemetry agent | Log collector/metrics endpoint | Preserve monitoring paths across protected zones |

When restricting egress, survey less-visible connections like DHCP/DNS, NTP, package mirrors, certificate revocation, metadata services, secret managers, container registries, and private cloud endpoints per platform. Every dependency needs justification and proper controls.

**SGs do not replace application firewalls/egress gateways for managing domains or outbound content.** Coordinate cloud private endpoints, endpoint policies, DNS policies, and monitoring services so wide IPs are not opened merely to call one API.

## 11. Distinguishing Security Groups from Subnets, Routes, and NACLs

Secure network design layers multiple controls:

- **Subnets/routes:** govern reachability paths and routing scope; resources in the same subnet do not automatically share the same SG access permissions.
- **Security groups:** control connectivity at resource/ENI level, generally stateful in AWS.
- **Network ACLs:** control at the subnet boundary per platform mechanics, supporting explicit deny and stateless processing in AWS.
- **Firewalls/proxies/IDS/IPS:** enforce additional policy at boundaries, payload inspection, or behavioral anomalies.
- **IAM, workload identity, and applications:** verify who/what is calling and which operations are allowed.

Splitting subnets while keeping one broad SG fails to enforce least privilege. Splitting SGs while routing allows traffic through a VPN or TGW without matching policies can still leave unintended reachability. Evaluate the **entire end-to-end path**, including VPC peering, Transit Gateway, cloud load balancers, NAT, and network virtual appliances.

## 12. Key Differences Across Platforms

| Platform / Mechanism | Key Distinction | Design Consequence |
| --- | --- | --- |
| AWS VPC SG | Stateful, allow rules, ENI/resource attached; multiple SGs union | Adding one broad SG nullifies restrictions of another SG |
| Azure NSG | Prioritized allow/deny rules attachable to subnets and NICs; has default rules | Analyze priority, direction, and subnet/NIC interaction; do not apply AWS union logic |
| Google Cloud VPC firewall | Directional/prioritized rules targeting network tags/service accounts or newer equivalents | Check target membership and rule precedence on GCP architecture |
| Kubernetes NetworkPolicy | Pod/namespace selectors; behavior varies by CNI and ingress/egress declarations | Do not equate pod selectors to AWS SGs; understand default isolation and policy engine |
| Other SDN/microsegmentation | Rules built on workload identity, labels, zones, or services | Keep least-privilege goal while verifying exact engine semantics |

Differences lie in **rule binding, precedence, allow/deny, attachment scope, state tracking, and default rules**. Never copy commands or rule syntax across clouds; maintain one logical flow matrix and translate accurately to each platform's native model.

## 13. Inventory Workflow to Locate Misused Shared SGs

Before splitting groups, determine **which workloads use each SG** and **which rules create unintended access**.

### 13.1. Minimum Data Collection

| Data | Question to Answer |
| --- | --- |
| SG ID, name, VPC, owner, environment | Who manages the SG, and where does it live? |
| ENIs and attached resources | Is the SG attached to API, DB, bastion, cache, serverless, or other resources? |
| Ingress/egress and SG references | Which rules grant permissions, exact sources/destinations, and ports? |
| Source/destination objects, prefix lists | Does access expand via dynamic objects or large CIDRs? |
| App, role, owner tags | Which workloads have distinct responsibilities/lifecycles? |
| Snapshots and IaC versions | Does deployed config match declarative source? |
| Flow logs, service telemetry | Which flows are actually used? What measurement limits exist? |
| Tickets/changes and expiration | Why was the rule opened, and is it a temporary exception? |

Read-only AWS API/CLI queries can inspect SGs and ENIs with appropriate permissions. Symbolic IDs below must be replaced with authorized account IDs:

~~~bash
# View rules and metadata for target SG.
aws ec2 describe-security-groups --group-ids sg-EXAMPLE

# Find ENIs currently attached to that SG.
aws ec2 describe-network-interfaces \
  --filters Name=group-id,Values=sg-EXAMPLE
~~~

These commands **do not** verify all dependent services or prove a permitted flow is actively used. In large accounts, handle pagination, multiple regions/accounts, and changes over time. Never probe or modify out-of-scope resources.

### 13.2. Spotting Concerning Patterns

- An SG attached to diverse resource types lacking a shared role/owner/trust zone.
- An SG permitting ingress from `0.0.0.0/0` or `::/0` to management or DB ports without clear justification.
- An overly broad self-referencing SG containing mixed workload types as members.
- Rules open to entire subnet/VPC CIDRs instead of the required source set.
- Full outbound open on workloads holding sensitive data without an explicit risk decision.
- Rules and attachments missing from IaC or diverging from declarative code.
- Broadly copied rule templates shared between production and lower environments.
- An SG attached to an ENI outside architecture without a change record.

**Self-referencing SGs are not automatically wrong.** Some clusters or peer-role fleets need intra-tier communication. Yet if an SG combines DB and web, self-referencing lets those tiers talk beyond need. Verify exact ports and necessary internal flows.

## 14. Do Not Delete Rules Based Solely on Hit Counts

In AWS, VPC Flow Logs capture traffic metadata at ENI/subnet/VPC levels per configuration: addresses, ports, protocols, byte/packet counts, time windows, and ACCEPT/REJECT verdicts. However:

- Flow logs do not capture full payloads; they do not replace packet captures or app logs.
- ACCEPT does not specify **which exact SG rule** permitted the packet.
- REJECT may originate from other filters or conditions; cross-check remaining config.
- Logs can be incomplete or limited by service/traffic type and capture window.
- Rules reserved for disaster recovery, quarter-end jobs, or batch runs may show zero hits in short windows.

Do not assume "30 days with zero TCP/5432 connections" means DB access can be deleted immediately. Check schedules, owners, failover flows, application logs, and rollback readiness first. In high-risk cases, use canary or staging tests.

## 15. Risk Classification of Shared SGs

Not every shared SG poses equal severity. Assess by:

1. **Collapsed trust boundaries:** public/private, guest/management, dev/prod, partner/internal.
2. **Rule breadth:** ANY protocol, large CIDRs, management ports, databases/caches, full Internet outbound.
3. **Data sensitivity:** whether workloads hold PII, payment assets, system secrets, or application keys.
4. **Affected resource count and diversity:** identical role vs. disparate roles, count of ENIs and apps.
5. **Actual paths:** routes, NACLs, listening services, additional firewalls, IAM, and upper-layer auth remaining.
6. **Observability:** owner, flow telemetry, logs, detection, and change control.
7. **Recoverability:** staging, canary, backup policy, and rollback readiness.

| Illustrative Finding | Reference Priority | Rationale |
| --- | --- | --- |
| Shared SG for public web, DB, and bastion; SSH/DB open to Internet | Critical | Multiple trust boundaries and privileged services exposed |
| API and DB share SG with full TCP self-reference across VPC | High | Easy lateral path and hard to prove least privilege |
| Identical production API workers share app-only SG | Reasonable | Confirm operational needs are truly uniform |
| Shared "shared-egress" SG across roles, outbound all; forced through proxy | Needs analysis | Inspect proxy/routing, owner, and data policies |
| Rule tagged with Owner whose team disbanded while policy expanded | Priority investigation | Ownership stale; high privilege-creep risk |

Levels are qualitative examples; do not assign CVSS scores or claim exploitability without evidence of reachable paths and specific conditions.

## 16. Plan to Split SGs Without Disrupting Applications

Modifying an SG used by hundreds of ENIs can sever connectivity. Specifically, attaching a tight SG while leaving the broad SG attached **keeps permissions broad**; detaching the broad SG too early can break an uninventoried dependency.

Deploy in phased, verifiable, reversible stages.

### Phase A — Establish Baseline

1. Snapshot active SG configurations and attachments with timestamps and revisions/commits.
2. List every affected workload, app owner, security owner, and operator.
3. Document legitimate inbound/outbound flows: API, DB, DNS, authentication, metrics, backup, deployment, health checks.
4. Record baseline metrics: request success rates, latency, TCP errors, flow log ACCEPT/REJECT, and alerts.
5. Confirm scope, maintenance window, rollback method, and management access if connectivity drops.

### Phase B — Design New Rules

1. Build flow matrices per role/trust zone and environment.
2. Map to new SGs with owners, purposes, and tickets.
3. Prefer role-based SG references where the platform supports the network path; avoid broad CIDRs.
4. Define required outbound flows, especially on DBs, batch workers, and sensitive workloads.
5. Verify other security controls: NACLs, routes, NAT, VPN/TGW, WAF, IDS/IPS, and app auth.
6. Use IaC reviews and static policy checks to catch accidental broad permissions.

### Phase C — Canary and Phased Rollout

1. Pick one representative, easily recoverable workload—not the most critical production database.
2. Attach the new SG; confirm valid flows while the legacy SG remains attached. This step **only checks that app permissions are sufficient**; it does not prove prohibited flows are blocked.
3. Within an approved window, **detach the shared SG** from the canary ENI, retaining only the dedicated SG within platform limits and operational conditions.
4. Run positive tests (must ALLOW) and negative tests (must DENY) from exact source zones.
5. Monitor app errors, existing connection states, flow logs, alerts, and owner confirmation.
6. On failure, restore the saved SG configuration cleanly and verify service. Do not reflexively add temporary allow-all rules.
7. Expand across workload batches once canary passes, then retire legacy rules/SGs.

### Phase D — Close the Change

- Reconcile final ENI attachments against targets; zero workloads needing isolation remain on the shared SG.
- Reconcile SG rules with tickets/IaC and service-owner reviews.
- Check IPv4/IPv6, VPNs, DR environments, HA/failover, and scheduled jobs.
- Delete unused SGs **via approved change**, only after confirming zero attachments or references remain.
- Update inventory, owners, flow diagrams, test results, and drift monitoring.

**Key point:** every stage must distinguish "app still works" from "unauthorized paths are actually blocked." Both goals need separate tests.

## 17. Sample Pre- and Post-Split Test Matrix

Suppose owners confirmed a three-tier system needs only the flows below:

| Test Source | Destination | Test | Hypothetical Before Fix | Expected After Fix |
| --- | --- | --- | --- | --- |
| Internet | ALB TCP/443 | HTTPS to application | ALLOW | ALLOW |
| ALB | API TCP/8443 | Functional request | ALLOW | ALLOW |
| API | DB TCP/5432 | Authenticated DB connection | ALLOW | ALLOW |
| Public test host | DB TCP/5432 | Bounded TCP connect | Potentially reachable via shared SG | DENY at network boundary |
| User VLAN | Bastion TCP/22 | TCP connect | Potentially reachable | DENY per policy |
| Admin VPN | Bastion TCP/22 | Valid SSH with test account | ALLOW | ALLOW with proper MFA and audit |
| Batch | DB TCP/5432 | Approved job if present | Unevaluated | ALLOW strictly per need |
| API | Unapproved Internet target | Bounded egress TCP probe | Potentially ALLOW | DENY per policy |

"Before" results are hypothetical illustrations for analysis, **not proof on a live system**. Network tests should touch only authorized hosts, ports, windows, and loads. Never brute-force passwords or exploit services just to prove segmentation.

### 17.1. Interpreting Results

- TCP open proves reachability at the measurement point; it does not prove weak auth or service vulnerabilities.
- TCP filtered/timeout from one source does not prove every source is blocked.
- An ACCEPT log paired with an app error may reflect TLS, IAM, DB credentials, or secondary routing; separate network and app layers.
- Adding a new SG without detaching the old SG renders DENY acceptance tests meaningless.
- If another firewall/NACL already blocks traffic, proving the new SG blocked it on its own is harder; check the effective path and enforcement evidence per criteria.

## 18. Managing Ownership and SG Lifecycle

Every SG requires an accountable owner and creation/maintenance rationale. Suggested fields:

~~~yaml
# Illustrative inventory metadata, not a cloud policy file.
security_group_id: sg-EXAMPLE-API
name: prod-orders-api
environment: prod
service: orders-api
role: application
owner_team: orders-platform
security_policy_owner: cloud-network-security
business_purpose: "ALB to API; API to Orders DB"
approved_flows:
  - "alb-sg -> api-sg tcp/8443"
  - "api-sg -> db-sg tcp/5432"
change_reference: CHG-EXAMPLE-021
last_reviewed_at: "2026-11-28"
next_review_due: "2027-02-28"
status: VERIFIED
~~~

In live systems, manage this metadata in IaC repositories, resource tags, and controlled inventories; detailed flow lists or approval records fit CMDB/tickets better than short tags.

Clarify responsibilities:

- **Application owner:** confirms connectivity needs.
- **Cloud/network security owner:** validates policy and boundaries.
- **Platform operator:** deploys configurations and handles incidents.
- **Approver/risk owner:** approves exceptions and accepts residual risk.

When a new workload attaches to an SG, evaluate **all effective permissions**, not merely the Owner tag. When an application decommissions, check its rules and references across other SGs before deleting.

## 19. Preventing Anti-Pattern Recurrence with IaC and Policy-as-Code

Pipeline guardrails should enforce:

- **Role/service modules:** ALB, API, DB, and bastion modules carry distinct default SGs.
- **Privilege change reviews:** every new rule requires source, destination, service, purpose, owner, and ticket.
- **No default allow-all:** require time-bounded exceptions and risk approval when widening scope.
- **Environment separation:** production, staging, and development maintain separately reviewed policy variants.
- **Association checks:** detect shared SGs unexpectedly attached to ENIs of another role, or DBs receiving public SGs.
- **Risky CIDR and port checks:** alert on `0.0.0.0/0`, `::/0`, exposed 22/3389/5432/6379, and ANY outbound in sensitive zones.
- **Policy drift detection:** compare live rules/attachments against IaC and tickets, including direct console edits.
- **Exception workflow:** owner, reason, TTL, rollback plan, and re-evaluation date.

A policy check in **pseudocode**:

~~~text
FOR every workload W:
    groups = effective_associated_security_groups(W)
    rules  = union_of_effective_allow_rules(groups)

    REQUIRE W.role and W.owner are known
    REQUIRE each allow rule maps to an approved flow
    FLAG any rule that crosses a trust boundary without approval
    FLAG public management/database ports
    FLAG shared-group membership across incompatible roles
    FLAG broad egress without a documented exception

    DO NOT automatically delete on a flag:
        open review, verify dependencies, approve change, retest
~~~

Write engines matching each cloud's exact semantics. Specifically, **union** here reflects how AWS combines multiple SGs; do not apply that algorithm unchanged to Azure NSGs, GCP firewalls, or Kubernetes NetworkPolicies.

## 20. Monitoring and Responding to SG-Related Incidents

Splitting SGs shrinks connectivity surfaces without eliminating attacks. Coordinate:

- Cloud audit logs: who created/edited rules or attached SGs to resources, and from where.
- Network flow logs: whether inter-zone communications appear outside the approved matrix.
- IDS/IPS/NDR: internal scanning, anomalous traffic, and lateral movement signals.
- EDR and app audits: processes opening connections, auth failures, service edits.
- IAM/SIEM: SG-edit permissions, out-of-pipeline policy edits, and change-ticket correlation.
- Dashboards: SGs shared across multiple roles, workloads still on legacy SGs, broad rules, unconfirmed owners, and open drift.

If a database SG unexpectedly shows inbound from `0.0.0.0/0`, verify **effective reachability** across routes, public addresses, NACLs, and other firewalls—but do not wait for unauthorized access before fixing a misdesigned rule. Follow incident management or emergency change procedures per risk and authority.

### 20.1. Metrics Worth Tracking

| Metric | Meaning | Interpretation Limits |
| --- | --- | --- |
| Count of SGs spanning distinct roles | Detects shared groups lacking isolation | Verify whether access requirements truly differ |
| ENIs attached to broad SGs | Measures blast radius of wide groups | Does not itself prove exploitable vulnerabilities |
| Public-to-management/database rules | Tracks high-risk surface | Classify endpoints and compensating controls |
| % SGs with owner and approved flows | Measures governance quality | Owners must be verified, not merely tagged |
| SGs/attachments outside IaC | Detects drift | Distinguish valid emergency changes |
| Canary migration positive/negative pass rate | Measures migration quality | Requires exact vantage points and test locations |
| Overdue egress exceptions | Tracks lingering permissions | Account for dependencies and revocation workflows |

## 21. Mistakes Made When Fixing the Mistake

| Flawed Fix | Why Insufficient | Proper Adjustment |
| --- | --- | --- |
| Just rename `shared-prod` to `api-sg` | Permissions and members stay unchanged | Split attachments and rules by actual role |
| Add a tighter SG while keeping the broad SG | AWS unions ALLOW rules across SGs | Detach the broad SG via tested migration |
| One SG per instance regardless of role | SG sprawl, duplicate rules, unmaintainable | Share one SG across workloads with identical permissions |
| Block all outbound abruptly | Breaks DNS, secrets, updates, logging, backups | Inventory dependencies and migrate in phases |
| Delete rule after 7 days of zero hits | Can break batch/DR/rare flows | Check owner, history, canary, and rollback |
| Use VPC-wide CIDR instead of SG references | Over-expands allowed membership | Prefer role-based references where supported |
| Use SG references while anyone can attach the source SG | Source membership can grow unchecked | Govern SG-attach IAM rights and IaC changes |
| Test only valid connections | Fails to confirm unauthorized paths are blocked | Add DENY tests from exact sources |
| Split SGs while forgetting NAT/VPN/IPv6 | Alternate paths may remain open | Audit all associated routes and address families |
| Ignore SG quota/limits | Migration may hit attachment limits | Check platform quotas and ENI migration plan |
| SG rules tight while app uses default passwords | Upper-layer attack surface remains | Pair with IAM, auth, secrets, patching, and monitoring |
| Skip updating docs and owners | Within months rules widen again arbitrarily | Inventory, attestation, policy-as-code, continuous review |

## 22. Operational Scenarios for Analysis

### Scenario A — Adding a Redis Port Opens Access to the DB Too

A batch worker fleet needs Redis TCP/6379, so an engineer adds inbound to the shared SG attached to API, DB, and bastion. After the edit, those other workloads receive the same network permission.

**Assessment:** the rule solves one dependency while exposing far too many resources. **Fix:** create dedicated role-based SGs for Redis and batch; use exact group/target references, assign owners, and verify unauthorized sources cannot reach Redis.

### Scenario B — New API SG Is Tight Yet Scanners Still See Open SSH

Operations creates `api-restricted` allowing only TCP/8443 from ALB and attaches it to the API. Testing still sees TCP/22 from the user VLAN to the API.

**Assessment:** inspect all SGs attached to the ENI. If `shared-prod` still allows SSH from the user VLAN, the new SG cannot narrow permissions in AWS. **Fix:** plan detaching the shared SG, verify legitimate admin paths, and re-run DENY tests.

### Scenario C — Removing the Shared Group Breaks API DNS

Security splits SGs declaring only ALB → API and API → DB, overlooking DNS and secret manager dependencies. When detaching the old SG, the app cannot resolve the DB hostname or fetch credentials.

**Assessment:** failure stemmed from incomplete dependency inventory, not infeasibility of least privilege. **Fix:** restore via rollback plan, add minimal flows to the proper resolver/endpoint, test in staging/canary, and retry.

### Scenario D — Production and Staging Reuse an "Allow Internal All" Template

Both environments have separate VPCs yet copy a template permitting all traffic inside internal CIDRs. Staging workloads gain full east-west reachability just like production despite having no need.

**Assessment:** even without sharing the **same SG ID**, this is still **reusing an overly broad policy**. **Fix:** design role- and environment-specific matrices, parameterize IaC modules with exact sources/targets, and add policy checks blocking blanket internal access.

### Scenario E — Shared SG Used Strictly for API Replicas

A service runs 15 identical API replicas with identical security needs and owner, all attached to `prod-orders-api`. Neither DBs nor bastions attach this SG. Rules accept requests only from the ALB SG and connect only to approved dependencies.

**Assessment:** sharing the SG is appropriate because workloads share an identical role and requirements. Maintain ownership, audit attachments, and govern rule changes.

### Scenario F — An SG Allows `0.0.0.0/0` Yet the DB Lacks a Public IP

External Internet scanners cannot reach the DB, so the project team deems the rule safe.

**Assessment:** Internet unreachability at test time is only one data point; an overly broad SG rule still widens access from internal routed sources or if topology later shifts. Assess reachability from actual zones and narrow to authorized source SGs rather than relying solely on lacking a public IP.

## 23. Pre-Deployment Design Checklist

- [ ] Every workload has role, environment, owner, and data sensitivity classified.
- [ ] A source–destination–protocol–port matrix exists for real application flows.
- [ ] Same-named/shared SGs are shared only among workloads with equivalent privileges.
- [ ] Shared SGs are not reused across DBs, public entries, bastions, and user workloads across distinct trust boundaries.
- [ ] All SGs attached to each ENI were inspected to determine effective ALLOW permissions in AWS.
- [ ] Management, database/cache, and Internet-exposed rules are restricted to required sources.
- [ ] Egress, IPv6, and DNS/identity/logging/backup dependencies were reviewed.
- [ ] SG references are used where suitable and permissions to attach source-SG membership are controlled.
- [ ] Critical rules carry owners, tickets, business purpose, and review schedules.
- [ ] IaC includes code review, policy-as-code, and drift detection.
- [ ] Canary/migration workflows have rollback and incident responders.
- [ ] Positive/negative tests ran after **the shared SG was actually detached**.
- [ ] SGs across DR, HA, and secondary network paths were verified.
- [ ] Results include evidence: ENI attachments, rule IDs, logs, timestamps, and verifiers.

## 24. Self-Check Questions

1. Why does an `api-restricted` SG fail to block TCP/22 if another SG on the same ENI allows TCP/22 in AWS?
2. When is sharing one SG across multiple instances actually good design?
3. Why is splitting SGs *per host* not necessarily better than splitting by *role and trust boundary*?
4. What advantages does a DB inbound rule referencing the `api` source SG offer over allowing the entire VPC CIDR? What membership governance risk remains?
5. Why is inspecting only inbound rules insufficient for workloads holding sensitive data?
6. If the API keeps working after attaching a new SG while leaving the shared SG attached, what was proven and what was not?
7. Which dependencies are commonly forgotten when narrowing egress?
8. Why are zero hits over a short interval insufficient proof that a rule can be deleted?
9. What is a key difference between AWS VPC SGs and Azure NSGs when analyzing overlapping rules?
10. After detaching a shared SG, which ALLOW and DENY flows should be verified to ensure both availability and segmentation?
11. How do you detect when a new workload attaches to `api-sg` despite not belonging to that service?
12. What evidence proves a migration is complete rather than merely renaming or adding a new SG?

**Key Takeaway:** The mistake of **sharing one security group across all workloads** arises from granting permissions equal to the union of many systems' needs instead of scoping by **role, environment, and trust boundary**. An SG should be shared only when workloads share truly equivalent access requirements. In AWS, multiple SGs attached to one ENI union their ALLOW rules, meaning a broad group cannot be neutralized by a tighter one. Proper design and remediation require clear flow matrices, role-based SGs, membership governance, tailored egress, positive/negative tests after detaching legacy SGs, and rule governance via owners, IaC, and change control.
