# Cloud asset discovery: discovering and inventorying cloud assets in reconnaissance

## 1. What is cloud asset discovery and why is it important?

**Cloud asset discovery** is the process of identifying, recognizing, correlating, and updating an organization's assets deployed on cloud infrastructure. Assets can include cloud accounts, virtual networks, virtual machines, load balancers, APIs, databases, storage buckets, domains, IP addresses, Kubernetes resources, serverless functions, machine identities, and the relationships among them.

In **reconnaissance** (information gathering/discovery), an actor learns about a system before deciding next steps. For security teams, it is the activity of **examining infrastructure both from an external observer's viewpoint and from authorized administrative data**, to know what the organization actually owns or operates and what surface is reachable.

An asset missing from inventory is usually also excluded from patch reviews, network configuration checks, access controls, logging, or ownership accountability. Because cloud environments allow rapid creation and deletion of resources, a manual inventory spreadsheet can go stale within the same day.

**Example:** a company's primary app runs behind a CDN and WAF, yet an old test environment has a public load balancer pointing straight to an application server. If operations inspects only the main production system, that test endpoint may be overlooked when reviewing Internet access, firewall controls, and monitoring.

Cloud asset discovery outputs must answer:

1. **What assets exist?** Resource type, canonical identifier, deployment location, and observation timestamp.
2. **Who owns them?** Organization, account/subscription/project, technical owner, business unit, and `prod`/`dev` environment.
3. **How are they connected?** DNS → CDN/load balancer → virtual network → service → data, including cross-region and cross-account relationships.
4. **Who can access them?** Internet, partner networks, VPN, internal networks, cloud identities, service accounts, or workload identities.
5. **What risks and monitoring gaps exist?** Unexpectedly exposed services, missing controls, unowned resources, disabled log sources.
6. **Is the inventory still accurate?** New assets, modified assets, deleted assets, access changes, and drift over time.

For the network security module, cloud asset discovery is the foundation for **network segmentation, configuring firewalls/security groups, managing VPNs, securing DNS, deploying IDS/IPS, traffic analysis, and threat modeling**. You cannot adequately protect a component if you do not know it exists or understand its connectivity paths.

## 2. Defining scope and authorization rules before collecting

Cloud discovery can be approached from two complementary perspectives:

- **Internal (authenticated inventory):** querying cloud management APIs with appropriately scoped read-only permissions, revealing private assets, configurations, relationships, and non-public metadata.
- **External (external attack surface discovery):** observing traces visible to the Internet such as DNS, public certificates, IPs, public web services, or third-party signals. This view shows what *appears* public without immediately proving ownership or actual configuration.

In defensive work, **owner-authorized scope** must be defined before checking. Scope should specify organizations, cloud accounts, subscriptions, projects, domains, IP ranges, environments, permitted collection methods, and approvers. Being able to view a domain on the Internet **does not equate** to permission to scan or attempt to exploit all associated servers.

| Scope component | Must specify | Why |
|---|---|---|
| Organizational boundary | Cloud organization/tenant, business units, operating partners | Avoid missing legitimate systems or collecting beyond authority |
| Administrative accounts | AWS accounts, Azure subscriptions, Google Cloud projects | Primary unit of inventory and authorization |
| Geographic locations | Regions, zones, global resources | Assets may reside outside default regions |
| Network space | VPC/VNet, subnets, CIDRs, public IPs, DNS zones | Understand access paths and segmentation |
| Inspection method | Read-only APIs, passive DNS/CT, authorized light endpoint verification | Minimize impact and comply with testing approvals |
| Outputs | Inventory, dependency graph, risk report, owners | Know who is accountable for acting on findings |

**Operational principles:** use least-privilege read identities, record query timestamps, respect API quotas, never embed access keys/tokens in documentation or logs, and avoid triggering config changes during discovery. Active verification checks require rate limits, maintenance windows, and contacts if impact occurs.

## 3. What types of assets are included in cloud assets?

Inventorying only virtual machines is insufficient. Many access paths in modern applications never pass through VMs directly managed by operations.

| Asset category | AWS examples | Azure examples | Google Cloud examples | Network security significance |
|---|---|---|---|---|
| Governance scope | Organization, account | Tenant, management group, subscription | Organization, folder, project | Management boundaries, policies, permissions |
| Compute | EC2, ECS/EKS, Lambda | Virtual Machines, AKS, Functions | Compute Engine, GKE, Cloud Run, Cloud Functions | Where requests are processed or workloads run |
| Networking & routing | VPC, subnet, route table, Internet/NAT gateway | VNet, subnet, route table, public IP | VPC, subnet, route, Cloud NAT | Connectivity flows and ingress/egress paths |
| Edge & delivery | ELB/ALB/NLB, CloudFront, API Gateway | Load Balancer, Front Door, Application Gateway, API Management | Cloud Load Balancing, Cloud CDN, API Gateway | Public exposure points and TLS termination |
| Network access control | Security Group, NACL | NSG, Azure Firewall | VPC firewall rules, Cloud Armor | Network rules actually enforced |
| Data & storage | S3, RDS, DynamoDB | Blob Storage, Azure SQL, Cosmos DB | Cloud Storage, Cloud SQL, Firestore | Sensitive data, endpoints, and sharing policies |
| Identity & secrets | IAM role, IAM policy, KMS, Secrets Manager | Microsoft Entra ID, managed identity, Key Vault | Cloud IAM, service account, Secret Manager | Permissions to use and access resources |
| DNS & certificates | Route 53, ACM | Azure DNS, Key Vault certificates | Cloud DNS, Certificate Manager | Service names, routing, and TLS authentication |
| Observability & security | CloudTrail, Config, VPC Flow Logs | Activity Log, Azure Policy, Network Watcher | Cloud Audit Logs, VPC Flow Logs, Security Command Center | Change detection and investigative visibility |

Assets **without public IP addresses** still matter: overly permissive service accounts, private databases holding customer data, queues receiving commands from public APIs, or roles workloads can use to read storage. That is why **relationships between assets** are needed alongside Internet endpoint lists.

Beyond resources inside cloud accounts, include **SaaS, third-party services, externally managed CDNs, and partner endpoints** when in scope. Never automatically attribute every IP of a CDN provider or a bucket bearing a company-like name to the company itself.

## 4. Information sources for asset discovery

### 4.1. Authenticated management sources

The **cloud control plane** is the primary source for resources declared or managed by the provider. From authorized accounts/tenants, inventory processes retrieve resource IDs, regions, tags, networks, endpoints, and configuration relationships.

Supporting inventory services:

- **AWS:** AWS Organizations for account structure; AWS Resource Explorer for finding indexed resources per configured scope; AWS Config for recording configuration and change history **for configured resource types**; AWS CloudTrail for API activity trails.
- **Azure:** Azure Resource Graph for querying resources across accessible subscriptions; Azure Policy for spotting non-compliant configs; Azure Activity Log for management events; Defender for Cloud for additional security views.
- **Google Cloud:** Cloud Resource Manager for organization/folder/project hierarchy; Cloud Asset Inventory for searching assets and tracking changes within supported scope; Cloud Audit Logs for activity logging depending on log type and config; Security Command Center for security findings when enabled.

**No single tool guarantees a 100% complete inventory.** Each differs in supported service/resource types, access permissions, regions, and indexing lag. Missing resources may stem from filters, insufficient permissions, brand-new resources, unsupported types, absent history, or assets sitting in another account.

### 4.2. Externally observable sources

| Source | Indicative information | Limitations |
|---|---|---|
| DNS records (A, AAAA, CNAME, MX, NS, TXT) | Service names, DNS targets, mail providers, and DNS zones | Records may be stale, point to external services, or no longer be live |
| Certificate Transparency (CT) | Domains appearing in public TLS certificates | Issued cert does not prove endpoint is running; wildcards do not list all hosts |
| Public IPs, ASNs, network allocation data | Carrier/provider registered for the IP range | Cloud IPs change/are shared; provider IP ownership does not prove workload ownership |
| Public service headers/traits | CDN, reverse proxy, gateway type, visible TLS settings | May be hidden, altered, or unrepresentative of the origin |
| Authorized docs, repos, IaC, CMDB | Expected endpoints, previously deployed resources, owners | Docs/IaC do not prove live resource existence |
| Provider billing and asset inventory | Cost-bearing resources, changes by account, service types | Misses free-tier, retired, or externally billed resources |

**Cross-checking sources** is mandatory. For instance, CNAME `api.example.com` pointing to a CDN hostname indicates the public access path, yet you cannot conclude all CDN IPs belong to your organization. Control-plane data, DNS configs, owners, and access logs confirm ownership.

### 4.3. Passive observation and active verification

In practice, **passive discovery** collects from existing APIs/datasets or public records without probing every endpoint directly. **Active verification** sends requests or direct checks to authorized in-scope targets to confirm current behavior.

Light verification steps include querying organization-managed DNS or sending an HTTP `HEAD` request to a confirmed hostname. Even `HEAD` can trigger server-side processing; limit request counts, avoid unknown endpoints, and never treat a `200` reply as proof a service is secure.

Avoid assessing exposure via a single check from one network vantage point: regional firewalls, split-horizon DNS, CDNs, VPNs, and identity policies can yield different answers across observation points.

## 5. Step-by-step asset discovery workflow

### Step 1 — Identify organizational root and governance units

Start from the **organization/tenant** or approved list of accounts/subscriptions/projects. For each unit, record owner, environment, business service, operational status, and active regions.

This is often where **shadow cloud** surfaces: test accounts under personal names, subscriptions created outside formal channels, unowned projects, or environments detached from the main organization. If the input list omits those accounts, scanning a few production VPCs will never find them.

### Step 2 — Collect resources from the control plane

For each account/subscription/project and each regional/global scope, query resource lists and metadata. Minimum categories:

- Compute, containers, serverless, storage, databases, queues, and dependent services.
- VPC/VNet, subnets, routes, public IPs, NAT, peering, VPN, private endpoints, and hybrid links.
- Load balancers, API gateways, ingress, CDNs, DNS, and certificates.
- Security groups/NSGs/firewall policies, IAM roles/principals, service accounts, and access relationships.
- Logging, monitoring, backups, encryption, and related security configurations.

Collect both **global** and **regional** resources; never assume the current CLI region covers all infrastructure. Paginate APIs properly, handle rate limits, and log errors/permission denials so empty results are never mistaken for "zero assets."

### Step 3 — Link DNS, endpoints, and public addresses

Build mappings from **domain/hostname → DNS record → CDN/load balancer/public IP → backend service**. Combine certificates, gateway configs, and internal service discovery. When traversing a CDN or reverse proxy, clearly distinguish the **public termination point** from the **origin**.

Do not infer origins by randomly probing provider IP addresses. In defensive workflows, use authorized info from CDN/load balancer configs, IaC, or cloud APIs.

### Step 4 — Verify access permissions and exposure level

Classify assets by **reachability from specific sources**, rather than just "public/private" labels:

- Publicly reachable on the Internet and *intentional*: customer websites, API portals.
- Publicly reachable yet *unapproved*: admin consoles, test environments, misconfigured internal endpoints.
- Reachable only via VPN, partner networks, or authorized subnets.
- No direct ingress, yet indirectly callable via an API or worker.
- Data resources with sharing policies allowing unexpected identities access.

Evaluate the **entire access path**: an inbound-permissive security group does not guarantee an Internet route exists; conversely, a system without a public IP can still be reached through a public load balancer or proxy. For buckets/storage, access evaluation must consider policies, ACLs, sharing settings, block-public-access, and organizational controls depending on the provider.

### Step 5 — Normalize identifiers, assign owners, and reconcile

Store records by **provider canonical identifier**, not just collision-prone display names:

- AWS: account ID, region, resource type, ARN, or service ID.
- Azure: tenant/subscription and full resource ID.
- Google Cloud: organization/folder/project, resource name, and asset type.

Attach **owner**, environment, data sensitivity, business criticality, and discovery source. If tags are missing, consult account/project mappings, IaC, or service catalogs to locate accountable owners; **never assign owners by guesswork**.

### Step 6 — Analyze risk and remediate discrepancies

Prioritize assets combining **unintended exposure + data sensitivity + impact potential + missing controls or owner**. Send findings to owning teams for confirmation before requesting system changes.

A hostname remaining in DNS after its target resource was deleted signals a **dangling DNS record**. This condition can create subdomain takeover risk if the target service type allows another party to re-register that identifier; verify behavior per provider rather than assuming every unresponsive CNAME is hijackable.

### Step 7 — Monitor changes and keep inventory fresh

Run scheduled inventories combined with resource create/modify/delete events from the control plane or admin audit logs. Records need `first_seen`, `last_seen`, observation source, and status. Flag "no longer seen" assets for verification instead of deleting history immediately: missing permissions or API errors can also cause assets to vanish from outputs.

Overall workflow:

```mermaid
flowchart TD
    A[Approved organizational scope] --> B[Account / subscription / project]
    B --> C[Cloud APIs and asset inventory]
    A --> D[DNS / CT / public info]
    C --> E[Normalize resource IDs and relationships]
    D --> E
    E --> F[Cross-check owners and access levels]
    F --> G[Assess exposure / risk]
    G --> H[Remediation tickets and verification]
    H --> I[Periodic inventory + drift tracking]
    I --> E
```

## 6. AWS inventory examples within authorized scope

On AWS, a system may span multiple **accounts**, multiple **regions**, and several **global** services. The approach is listing authorized accounts from the organization or approved list, verifying read-only role assumption, collecting resources per service/region, and reconciling with AWS Config or Resource Explorer when enabled.

Example **metadata-read** commands using AWS CLI, executed with an authorized profile and in-scope region:

```bash
# Confirm active AWS identity before collecting
aws sts get-caller-identity --profile inventory-read

# List selected EC2 instance fields in an approved region
aws ec2 describe-instances \
  --profile inventory-read \
  --region ap-southeast-1 \
  --query 'Reservations[].Instances[].{Id:InstanceId,Vpc:VpcId,PrivateIp:PrivateIpAddress,PublicIp:PublicIpAddress,State:State.Name}' \
  --output table

# List load balancers and network scope
aws elbv2 describe-load-balancers \
  --profile inventory-read \
  --region ap-southeast-1 \
  --query 'LoadBalancers[].{Name:LoadBalancerName,Scheme:Scheme,DNS:DNSName,Vpc:VpcId}' \
  --output table
```

These commands **neither create nor modify resources**, yet require appropriate read permissions; `inventory-read` and `ap-southeast-1` are illustrative placeholders, not verified configurations of any real system. AWS CLI supports pagination in many operations, though individual APIs and aggregators have their own rules; ensure full retrieval when building inventory pipelines.

For a load balancer with `Scheme=internet-facing`, further check listeners, target groups, routes, security groups, and TLS termination. **`internet-facing` is a design-level public signal**, not a substitute for verifying actual reachability or upstream protections.

For S3, listing buckets shows only that buckets exist within credential scope. Evaluating public access requires checking bucket policies, ACLs, access points, account/bucket Block Public Access, and related controls. Never conclude a "bucket is private" merely because it lacks a public IP; object storage is accessed via endpoints and dedicated identity mechanisms.

### AWS sources to cross-check

| Source | Contribution to the inventory |
|---|---|
| AWS Organizations | Account list and organizational structure within authorized scope |
| AWS Config (if enabled) | Configuration snapshots/history for recorded resource types |
| AWS Resource Explorer | Search indexed resources across configured scope/regions |
| AWS CloudTrail | API event history to trace create/modify/delete actions within log retention |
| VPC Flow Logs | Traffic flow metadata on logged network interfaces/subnets/VPCs |
| IAM / Access Analyzer | Policy info and certain external-access findings, depending on configuration |

**Note:** "CloudTrail has a resource-creation event" shows a change occurred, **not that the resource still exists today**. Conversely, resources may predate log retention. Combine current snapshots with change logs for a more reliable view.

## 7. Azure inventory examples within authorized scope

On Azure, understand the hierarchy **tenant → management group → subscription → resource group → resource**. Azure Resource Graph queries resources across subscriptions accessible to the identity, yet will not infer all subscriptions in the organization if permissions are incomplete.

Example metadata-read queries using Azure CLI:

```bash
# Confirm active subscription
az account show --query '{subscription:id,tenant:tenantId,name:name}' --output json

# Resource Graph example: list resources and governance scope
az graph query \
  -q "Resources | project id, name, type, location, resourceGroup, subscriptionId | limit 50" \
  --output table
```

`az graph` requires the Azure Resource Graph extension/support and appropriate permissions. `limit 50` **samples only**; full inventory workflows must handle pagination/result limits and select the right subscriptions. Never treat 50 returned rows as proof the entire organization has only 50 resources.

When evaluating external Internet access, link **public IPs, load balancers, Application Gateway/Front Door, NSGs, Azure Firewall, Private Endpoints, VNet peering, route tables**, and application endpoints. A resource named "private" does not guarantee every access path is blocked; verify both configuration and traffic at the right points.

**Azure Policy** adds non-compliance configuration data; **Defender for Cloud** provides security findings; **Activity Log** cross-checks changes within log retention. Output from these sources depends on permissions, configuration, and enabled features.

## 8. Google Cloud inventory examples within authorized scope

Google Cloud organizes resources by **organization → folder → project** with service-specific resources. **Cloud Asset Inventory** lets authorized identities query assets within their permitted scope.

Example with Google Cloud CLI:

```bash
# Check default project; does not replace iterating all projects
gcloud config get-value project

# Search asset metadata in an approved project
gcloud asset search-all-resources \
  --scope=projects/PROJECT_ID \
  --limit=50 \
  --format='table(name,assetType,location)'
```

`PROJECT_ID` is a placeholder for an in-scope project. Appropriate Cloud Asset Inventory permissions are required. `--limit=50` is an illustrative cap; full inventory must remove or paginate limits cleanly. Returned resource types and metadata depend on APIs, scope, permissions, and service support.

Exposure review must examine **Cloud Load Balancing, Cloud Armor, VPC firewall rules, external IPs, Cloud Run/Cloud Functions ingress, API Gateway, Cloud Storage IAM**, and cross-project links. For Cloud Storage, `allUsers`/`allAuthenticatedUsers` grants are signals requiring review under IAM rules, cross-checked against public-access prevention policies and actual configuration before drawing conclusions.

**Cloud Audit Logs, VPC Flow Logs, and Security Command Center** supplement inventories provided relevant logs/services are enabled with adequate retention. Some container-level or application-created assets do not surface as standalone cloud resources as users expect; supplement from the orchestration platform.

## 9. Normalizing data in a multi-cloud inventory

The three providers use different naming and identifier conventions. A shared inventory must preserve the **native resource ID** for traceability while exposing normalized fields for search and risk evaluation.

Illustrative JSON record template:

```json
{
  "provider": "aws",
  "scope": {
    "organization": "org-placeholder",
    "account": "account-placeholder",
    "region": "ap-southeast-1"
  },
  "resource_id": "native-resource-id-placeholder",
  "resource_type": "load_balancer",
  "display_name": "example-public-api",
  "environment": "staging",
  "owner": "team-example",
  "business_service": "customer-api",
  "network": {
    "public_endpoint": "api.example.com",
    "exposure": "needs-verification",
    "origin_protected": "unknown"
  },
  "sensitivity": "internal",
  "discovery_source": ["cloud-api", "managed-dns"],
  "first_seen": "2026-11-01T00:00:00Z",
  "last_seen": "2026-11-28T00:00:00Z",
  "verification_status": "pending",
  "confidence": "medium"
}
```

All values are **hypothetical**; `first_seen` and `last_seen` reflect inventory observation times, not necessarily resource creation or deletion times. `exposure` can start as `needs-verification` to prevent hasty conclusions from DNS names or diagrams.

### Key normalization rules

1. **Primary key:** combine provider + account/subscription/project + native resource ID; include region if service IDs are not globally unique.
2. **Separate state from judgment:** `is_publicly_addressed`, `is_internet_reachable`, and `is_approved_public` are three distinct questions. An endpoint with a public address may be unreachable; an Internet-reachable endpoint may be intentionally approved.
3. **Record evidence provenance:** every exposure claim should cite method and timestamp, e.g., policy inspection, network config check, authorized HTTP check.
4. **Maintain relationships:** `resolves_to`, `routes_to`, `attached_to`, `assumes_role`, `reads_from`, `managed_by` enable dependency graphing.
5. **Context-aware deduplication:** a hostname can change IPs; a cloud IP can be reused; many records can point to a CDN. Never equate "same IP" with "same asset" or "same owner."
6. **Track confidence:** e.g., `confirmed` with control plane + owner confirmation; `probable` with DNS/CT evidence; `unknown` when unlinked to a managed account.
7. **Preserve history:** never overwrite important history of tags, network rules, owners, or public/private state.

An effective asset inventory is a **time-aware graph**, not merely a flat table. It answers queries like: "Which public endpoints connect to databases storing customer info?" or "Which newly appeared resources lack an owner and logging?"

## 10. Verifying the external attack surface

**External Attack Surface Management (EASM)** continuously views the system from the Internet and reconciles it with ownership accountability. Cloud asset discovery provides essential inputs for EASM.

### 10.1. Public DNS and certificates

Suppose the organization manages `example.com`. From official DNS systems, defenders can list:

```text
www.example.com   → CDN / website
api.example.com   → API gateway
vpn.example.com   → VPN gateway
dev.example.com   → test endpoint (needs verification)
```

This mapping is an example, not real lookup output. Additional domains from certificates logged in Certificate Transparency can be added, then cross-checked against DNS and control-plane configs. A domain appearing in CT does not prove it is active or belongs to a current cloud account.

**Dangling DNS** warrants attention when records still point to released services. Identify the target provider, ownership state, and name-binding rules to evaluate **subdomain takeover** risk. Defensive verification should stop at confirming config/ownership and reporting; never register or claim external resources yourself.

### 10.2. Public endpoints and TLS boundaries

For HTTPS, defenders must identify the **TLS termination point**, certificates, authentication policies, WAF/CDN layers, and path to the origin. If the origin is directly reachable bypassing the CDN, security policies enforced at the CDN may not apply along that direct path.

Example diagram:

```mermaid
flowchart LR
    U[Internet client] --> D[Public DNS]
    D --> C[CDN / WAF]
    C --> L[Public load balancer]
    L --> A[Application]
    A --> B[(Private database)]
    X[Unexpected direct path] -. "needs verification" .-> L
```

You cannot conclude "origin bypassed" merely because a load balancer has a public hostname; verify source-allow policies, authentication methods, and approved access routes.

### 10.3. Avoid confusing clues with proof

| Clue | Reasonable candidate conclusion | What remains unproven |
|---|---|---|
| Hostname appears in CT | Name was placed in a public certificate | Host is running or belongs to the organization |
| IP sits in public cloud range | IP allocated/managed by the provider | Organization owns the workload at that IP |
| CNAME points to a CDN | Name routes through the CDN | Entire origin stack is protected |
| Bucket/object storage has a URL | Storage service access endpoint exists | Unauthenticated users can read data |
| Cloud resource tagged `public` | Likely intended for external access | No firewall or authentication exists |
| Endpoint unreachable from one vantage point | Unreachable from that test location | Service vanished or no other path exists |

## 11. Combining asset discovery with network threat modeling

An inventory holds security value when it clarifies **which threats affect which assets and data paths**. Under STRIDE, discovery supplies context across risk categories:

| Risk category | Questions raised by the inventory |
|---|---|
| **Spoofing** | Which services/APIs authenticate each other? Who owns certificates and workload identities? |
| **Tampering** | Which config paths, storage, or pipelines could be altered without authorization? |
| **Repudiation** | Which assets lack audit logs showing who modified policies? |
| **Information Disclosure** | Which buckets, databases, endpoints, backups, or secrets risk unintended access? |
| **Denial of Service** | Which public endpoints depend on a single gateway/region or capacity-limited backend? |
| **Elevation of Privilege** | Which roles/service accounts hold overly broad permissions or unclear cross-account trust? |

Hypothetical example of a payment application:

```text
app.example.com (public DNS)
    ↓
CDN / WAF
    ↓
public API gateway (TLS)
    ↓
private payment service (workload identity)
    ↓
private DB + object storage (data sensitivity: high)
```

Discovering **public DNS** is only the starting point. Threat modeling must clarify how the gateway authenticates, how the payment service reaches the DB, which cloud roles are used, which security groups/firewalls guard each hop, and whether logs capture anomalous access.

### Trust boundaries to mark

- **Internet → edge:** public ingress, DNS, CDN/WAF, bot/DDoS controls.
- **Edge → application:** is the origin directly reachable; is TLS maintained and upstream authenticated?
- **Application → data:** subnets, firewalls, private endpoints, service identities, least privilege, and monitoring.
- **Account/project → another account/project:** peering, IAM trust, shared services, VPN, or private connectivity.
- **Cloud → on-premises/SaaS:** routing via VPN/leased lines, hybrid DNS, access rights, and third-party dependencies.

Relying solely on an **IP list** obscures paths traversing IAM, private endpoints, gateways, or cloud-managed services. Network flows must be combined with **identity and permission flows**.

## 12. Evaluating and prioritizing findings

A "public" asset is **not inherently a vulnerability**: websites, customer APIs, and authoritative DNS must be on the Internet to function. Risk rises when reachability mismatches intent, data is sensitive, privileges are broad, protections are missing, or accountability is absent.

| Example finding | Risk to verify | Appropriate handling |
|---|---|---|
| Staging admin endpoint has public DNS | Outsiders could reach admin functionality | Verify owner, public need, VPN/SSO/allowlist, and logging |
| S3/Blob/Cloud Storage unexpectedly shared publicly | Data exposure if effective policy permits reads | Evaluate effective policy and data scope, then fix via workflow |
| API origin allows access bypassing CDN/WAF | Path bypasses edge protections | Inspect security policies and redesign ingress |
| Unowned account/project | Lacks accountability for patching, monitoring, cost | Reconcile billing, tags, IaC, and management units |
| DNS record points to unowned resource | Potential dangling record/takeover depending on provider | Confirm resource state and clean DNS via change management |
| Missing logs on a critical network | Hard to detect and investigate abnormal access | Verify need, privacy, and enable appropriate logging |
| Role/service account has broad trust | Blast radius widens if a workload is compromised | Review least privilege, trust conditions, lifetimes, and users |

A scoring table using **Exposure (E)**, **Business Impact (I)**, and **Control Gap (G)** on an internal 1–3 scale—such as `priority = E × I × G`—serves solely as a **triage score**, not an attack probability or mandatory standard. Specialists must review outputs before blocking services or modifying permissions.

High-priority findings should include **evidence, impact scope, owner, mitigation, due date, re-verification, and residual risk**. Never convert an unverified list of IPs/domains into bulk "vulnerability" tickets.

## 13. Automating inventory and drift detection

Cloud environments evolve continuously: CI/CD deploys new workloads, autoscaling adds instances, ephemeral containers come and go, IPs rotate, policies change, and new domains appear.

An inventory pipeline design may include:

1. **Scheduled discovery:** capture asset snapshots per account/subscription/project; ensure pagination and error visibility.
2. **Change event tracking:** use audit events or event buses to capture create/modify/delete actions while keeping periodic snapshots to recover missed events.
3. **Normalization:** unify native IDs and attach scope, owner, environment, and tags.
4. **Enrichment:** join DNS, certificates, IPs, security policies, load balancers, network flows, and data classification.
5. **Reconciliation:** compare against approved sources of truth like IaC, CMDB, and service registries.
6. **Drift alerting:** new public assets, ingress changes, ownerless resources, disabled logging, notable IAM trust shifts.
7. **Verification and loop closure:** responsible teams confirm, update configs, or record time-bound exceptions.

Pseudocode:

```text
for each approved_cloud_scope:
    current = list_resources_read_only(scope, all_relevant_regions)
    assert_collection_quality(current)  # check errors/permissions/pagination
    normalized = normalize_ids_and_metadata(current)
    enrich_with_dns_network_iam_and_owner(normalized)
    compare_to_previous_snapshot(normalized)
    publish_reviewable_changes_and_risk_findings()
```

**Data quality is a security control.** If an API returns `AccessDenied` or fails pagination, the pipeline must mark `inventory_incomplete` and alert operators rather than silently treating prior assets as deleted.

When alerting on new assets, distinguish **intentionally ephemeral assets** (CI/CD, autoscaling) from **unapproved assets**. Attribute accountability by account/project, namespace, IaC module, or workload identity to cut false alarms when VMs/containers churn.

### KPIs reflecting completeness

| KPI | Meaning | Interpretation |
|---|---|---|
| Account/project coverage | Percentage of governance units inventoried | Denominator must come from a trusted organizational source |
| Region/service coverage | Coverage of in-scope regions and resource types | Do not treat "API returned 200" as covering all services |
| Owner coverage | Percentage of assets with verified owners | Free-form tags may be wrong; verify against ownership workflows |
| Discovery lag | Time from asset appearance to identification | Short-lived assets need event-driven supplementation |
| Public-exposure review time | Time to verify new public endpoints | Stratify by criticality |
| Drift remediation time | Time to resolve confirmed deviations | Measure alongside impact and valid exceptions |
| False-positive rate | Rate of inaccurate or already-approved findings | Helps prevent operator alert fatigue |

## 14. Common challenges

### 14.1. Unowned assets or shadow IT environments

An account outside the central organization may not show up in Organizations/Resource Graph/Cloud Asset Inventory for the current tenant. Reconcile legitimate operational sources: billing, cloud contract lists, corporate account registrations, DNS zones, and identity systems. Never assume a host bearing a brand-like name is necessarily owned by the business.

### 14.2. Ephemeral workloads and Kubernetes

Serverless instances, jobs, pods, and IPs may exist only briefly. Daily snapshots miss them. For Kubernetes, supplement with **cluster → namespace → service/ingress → workload → identity → policy** inventory from the authorized orchestration platform, rather than looking solely at VMs/nodes in the cloud control plane.

### 14.3. Private, hybrid networks, and multi-layer proxies

Private IPs do not mean a service is reachable only by a small group. VPNs, Direct Connect/ExpressRoute/Cloud Interconnect, peering, private endpoints, transit gateways, service meshes, and proxies create paths across multiple trust boundaries. Build a **routing and permission graph** instead of trusting a subnet named "private."

### 14.4. Permissions and quotas of inventory APIs

Even read-only permissions can be sensitive: metadata holds internal hostnames, tags hold business context, or humans misplace sensitive strings. Store inventories under access control and avoid collecting secrets for inventory purposes. If APIs rate-limit, use backoff, pagination, caching, and scheduled spreads instead of hammering endpoints.

### 14.5. Public exposure is contextual

A public bucket holding approved marketing images carries different risk than one holding private data. A strongly authenticated API can still face DoS; a public website may need a WAF without IP restrictions. Governance decisions must rest on **intended purpose, data sensitivity, and compensating controls**.

## 15. Practice scenario: finding overlooked cloud assets

**Hypothetical context:** the security team is reviewing a multi-cloud customer app. The CMDB lists the production website and API, yet Certificate Transparency contains `old-api.example.com` missing from records. DNS still returns a CNAME to a cloud-managed service.

**Defensive approach:**

1. Confirm `example.com` is in organizational scope and DNS/metadata lookups are approved.
2. From authorized control-plane accounts/subscriptions/projects, search DNS configs, gateways, load balancers, and related services; correlate native resource IDs and billing.
3. Based on evidence, distinguish three possibilities: an active approved service, uncleaned legacy config, or a CNAME pointing to an unowned resource.
4. If an owner is found, ask about operational purpose, processed data, and ingress policy. If unfound, classify as **ownership unknown** and ask admins to verify rather than trying to claim the target resource.
5. Assess whether the path bypasses CDN/WAF or standard authentication; use authorized config reviews and light in-scope verification checks.
6. Record the finding with evidence, owner/assignee, risk, decision, and post-change re-verification date.

Output table template:

| Field | Illustrative value |
|---|---|
| Asset | `old-api.example.com` |
| Discovery source | DNS + CT |
| Ownership | Unconfirmed |
| Cloud linkage | CNAME to cloud service hostname, resource ID not yet reconciled |
| Exposure | Public name exists; actual reachability pending verification |
| Risk hypothesis | Dangling DNS or unmanaged legacy environment |
| Next action | DNS/cloud teams verify service and owner before changing |
| Status | Needs verification |

**Desired outcome** is turning an ambiguous trace into a verifiable record with an accountable owner and remediation plan. There is no need to seize an endpoint or attempt exploitation to prove an inventory gap.

## 16. Misconceptions to avoid

1. **"Cloud inventory is just listing VMs and IPs."** Serverless workloads, DNS, storage, IAM, policies, and dependencies can matter more than a single VM.
2. **"An asset with a public IP means data is leaked."** A public IP is a network condition; examine access paths, auth, authorization, and actual data.
3. **"Running Resource Graph/Asset Inventory once shows the entire cloud."** Outputs depend on scope, permissions, regions, resource types, and timing.
4. **"A domain in CT means that hostname is still active."** CT logs certificate issuance/inclusion, not live service state.
5. **"Not visible from the Internet means safe."** Private services still face risks from IAM, hybrid links, internal networks, and dependency chains.
6. **"Matching IP means matching owner."** Cloud/CDNs share infrastructure and reuse IPs.
7. **"Today's inventory will hold next year."** Clouds change constantly; record history, automate, and verify coverage.
8. **"Enabling logs finds every asset."** Logs observe only recorded activity within scope and retention; pair with configuration snapshots.

## 17. Self-check questions and applied exercise

**Q1.** Why are a hostname in Certificate Transparency or an IP in a cloud range insufficient to conclude the company owns that asset?

**Q2.** Explain the difference between `public IP`, `internet reachable`, and `approved public service`, with one example for each.

**Q3.** An inventory pipeline returns an empty list after API permissions are revoked. Why should it not mark every asset "deleted"? Name two data-quality checks to add.

**Q4.** In an `Internet → CDN → load balancer → API → DB` model, which paths and defensive layers must be inspected before concluding the origin is protected from direct access?

**Q5.** List at least five fields needed in an inventory record to support threat modeling, remediation assignment, and drift tracking.

**Design exercise:** assume an organization owns two AWS accounts, one Azure subscription, and one Google Cloud project. Create an **authorized, read-only** plan to:

- Identify governance units and regions to inventory.
- Collect at least one compute group, one network/ingress group, one data group, and one IAM group per cloud.
- Reconcile DNS with public endpoints without guessing ownership from shared provider IPs.
- Attach native resource IDs, owners, environments, `first_seen`/`last_seen`, and evidence sources.
- Prioritize three potential findings and write verification/remediation criteria for each.
- Propose how to detect new public resources or ingress changes via config events and periodic snapshots.

## 18. Summary

**Cloud asset discovery** is the continuous capability to answer **what assets the organization has, where they live, what they connect to, who manages them, and who can reach them**. In defensive reconnaissance, combine the **authorized control plane** with **external traces** (DNS, certificates, endpoints), then **normalize, reconcile, and verify** before assessing risk.

A reliable inventory uncovers overlooked assets, clarifies network and identity boundaries, spots unintended exposure, protects DNS/CDN/origins, informs firewall rules, guides IDS/IPS visibility, and anchors **network threat models** to real assets. The greatest value of inventorying lies in **tracking changes, assigning owners, and closing the remediation loop**, not merely counting IP addresses.

**Recommended further reading:** AWS Well-Architected Framework – Security Pillar; AWS Resource Explorer and AWS Config documentation; Microsoft Azure Resource Graph documentation; Google Cloud Asset Inventory documentation; NIST SP 800-53 CM-8 (*System Component Inventory*); CIS Benchmarks for AWS, Azure, and Google Cloud; OWASP Attack Surface Analysis.
