# Building a Cloud Service Inventory

## Lesson Objectives

An organization may operate hundreds of cloud services across multiple accounts, projects, subscriptions, regions, and environments. Beyond virtual machines and networks, the system also includes API gateways, managed databases, object storage, queues, serverless functions, container platforms, identity services, encryption keys, and SaaS integrations. If you only inventory servers, many components receiving data, granting permissions, or opening connections will not appear in the asset catalog.

In this case study, learners build an inventory for a cloud-hosted e-commerce system. The exercise focuses on identifying services, deployed resources, owners, data, identities, entry points, connections, and verification evidence to support attack surface management.

After this lesson, learners can:

- Distinguish between a cloud service, a resource instance, and a service entry point.
- Gather inventory data from the control plane, IaC, CMDB, DNS, logs, and runtime observation.
- Design a record structure capable of linking assets with identities, data, networks, and dependencies.
- Detect resources with unclear owners, public endpoints, overly broad permissions, and configuration drift.
- Verify the inventory and maintain it across the service lifecycle.

## 1. Case Study Context

A fictional enterprise, **Orchid Commerce**, operates an online shopping platform. The system has production and staging environments deployed across two separate cloud accounts. Users access the website and APIs; operations teams manage the platform through a private access network; a shipping partner sends webhooks to update order statuses.

The architecture is described at a high level as follows:

```mermaid
flowchart TD
    U[Customer] --> CDN[CDN and WAF]
    CDN --> GW[API Gateway]
    GW --> AUTH[Identity service]
    GW --> ORD[Order service]
    ORD --> DB[(Orders database)]
    ORD --> Q[Order event queue]
    Q --> WORK[Order processing worker]
    WORK --> SHIP[Shipping partner]
    ORD --> OBJ[(Object storage)]
    ADMIN[Operations team via VPN] --> BASTION[Bastion or admin gateway]
    BASTION --> OBS[Logging and monitoring]
    KMS[KMS and secret store] -.-> DB
    KMS -.-> OBJ
```

This diagram is a business model to start the review. The actual inventory must be verified against cloud configurations and operational sources; this diagram must not be treated as proof that every component exists or is properly configured.

The security team received a review request because several teams created resources directly in the console for experimentation. The current CMDB primarily tracks VMs and databases, while IaC also includes queues, functions, and buckets. The goal is to build a unified inventory, find undeclared resources, and identify which items expand the attack surface.

## 2. Distinguishing Services, Resources, and Entry Points

These three concepts are related but represent different levels of description:

| Concept | Meaning | Example in Case Study |
|---|---|---|
| Cloud service | Capability or service component provided for applications to use | Managed database, object storage, API gateway, queue, key management |
| Resource instance | Concrete object created within an account, project, or region | Database `orders-prod`, bucket `orders-attachments-prod`, queue `order-events-prod` |
| Entry point | Interface or mechanism through which users, other systems, or data enter a component | API route, public bucket endpoint, webhook URL, queue publish permission, admin console |

A cloud service may have multiple instances across different environments. An instance may have multiple entry points or connection paths. For example, a managed database has a private network endpoint, IAM access permissions, provider management plane access, and backup paths. The inventory should capture these relationships instead of recording a single line with just the product name.

Inventory scope covers both cloud-provider managed services and components self-deployed by the organization on the cloud platform. SaaS services or third-party integrations should also be recorded when they process data, issue identities, or create connection paths into the system.

## 3. Defining Scope and Inventory Units

Before gathering data, the review team must agree on the scope. For Orchid Commerce, the scope includes:

- Two cloud accounts: production and staging.
- Regions in active use according to configuration and deployment records.
- Compute, network, storage, data, identity, integration, management, and security resources.
- Public endpoints, private endpoints, VPN connections, cross-account connections, and partner integrations.
- SaaS services with access to order data or the ability to deploy changes into the cloud environment.

Each record must specify the unit it represents. You can use one record for a logical service like `order-processing`, then link to multiple instances and resource IDs. This helps readers understand business roles while still tracing concrete configurations.

Do not merge instances from different environments into one record if they have different permissions, data, or reachability. Production and staging may share an IaC template yet differ in data, identities, endpoints, and access permissions. Those differences carry security significance.

## 4. Data Sources for Building the Inventory

No single source is sufficient to describe the entire attack surface. The review team must combine declarative sources, actual configuration sources, and observational sources.

| Source | Data Collectible | Limitations to Note |
|---|---|---|
| Cloud asset inventory and control plane APIs | Resource ID, service type, account, region, status, tags, configuration, and resource relationships | May miss resources outside read permissions or services not yet integrated into inventory |
| IaC and repositories | Intended configuration, modules, parameters, dependencies, versioned changes | Does not fully reflect manual actions or post-deployment drift |
| CMDB and service catalog | Service name, owner, environment, criticality, purpose | May be stale or track only certain asset types |
| DNS, certificates, and load balancers | Hostnames, listeners, public endpoints, domains, and routing relationships | One hostname may point to multiple backends; stale records may persist |
| IAM and policy inventory | Users, roles, service accounts, trust policies, permissions, and referenced credentials | Needs linking identities to the workloads or users actually consuming them |
| Network flow and audit logs | Connection flows, administrative activities, config changes, and resource access | Log retention, coverage, and clock skew may vary |
| Runtime, containers, and service mesh | Running workloads, images, routes, service-to-service traffic, and identities | Reflects only the state at the observation timestamp |
| Billing and usage reports | Services consuming resources, active regions or accounts | Cost does not prove a resource is publicly open or poses a specific risk |
| Cloud security posture and configuration scanners | Baseline violations, public permissions, encryption, and risky configurations | Results depend on tool scope, rules, and read permissions |

When combining sources, retain metadata on provenance, collection timestamp, account/region scope, and read permissions used. If two sources conflict, do not arbitrarily pick one value; record the discrepancy and verify from the control plane or owner.

## 5. Inventory Data Model

The inventory should help answer: which services exist, what purpose they serve, who is responsible, what data flows through, which identities have access, from where the service is reachable, and where verification evidence resides.

### 5.1 Core Field Groups

| Group | Suggested Fields |
|---|---|
| Identification | service_id, resource_id, provider, resource_type, display name |
| Cloud scope | organization, account/subscription/project, region, zone, environment |
| Business | purpose, business capability, service criticality, data classification |
| Accountability | owner team, technical contact, operational contact, risk owner |
| Status | lifecycle state, created_at, last_seen, last_verified, planned_retirement |
| Network & entry points | endpoint, exposure, protocol, port, source range, route, DNS name |
| Identity | attached role, service identity, trust relationship, access scope, secret reference |
| Data | data types, source, destination, encryption, retention, backup |
| Relationships | depends_on, called_by, publishes_to, reads_from, connected_to |
| Controls | logging, monitoring, network policy, access policy, encryption, backup |
| Evidence | source system, configuration reference, change ID, verification result, timestamp |

### 5.2 Separating Verified Data from Declared Data

A field such as `owner` might come from deployer-entered tags, from the service catalog, or from direct owner confirmation. These three sources do not carry equal confidence. Record the source and verification status so inventory consumers know which values are confirmed.

Similarly, `exposure: private` may be a declared IaC value. The review team needs to inspect public IPs, routes, load balancers, firewalls, DNS, and cross-account access paths to verify actual reachability.

### 5.3 Relationships Between Records

Use stable IDs to link logical services, resource instances, identities, data, and entry points. For example, `order-processing` may depend on `orders-prod-db`, read from `orders-attachments-prod`, and publish messages to `order-events-prod`. Role `order-worker-role` is attached to the worker, while the API gateway is the entry point for customer requests.

Relationships enable querying attack paths. If a public endpoint calls a service holding a role that reads the database, the inventory can trace the path from the Internet to order data and the controls along each hop.

## 6. Cloud Service Categories to Inventory

| Category | Items to Record | Attack Surface Questions |
|---|---|---|
| Compute | VMs, autoscaling groups, container clusters, nodes, serverless functions | What workloads are running? Which images and runtimes? Are there public IPs or metadata access permissions? |
| Network | VPCs/VNets, subnets, routes, firewalls, load balancers, NAT, VPN, peering | What ingress/egress paths exist? Which networks are connected? Is there flow between production and staging? |
| API & integration | API gateways, ingress, webhooks, event buses, queues, service mesh | Who can call, publish, or subscribe? How are payloads and authentication controlled? |
| Data & storage | Databases, caches, object storage, file shares, snapshots, backups | What data is stored? Who reads/writes? Is there public or cross-account sharing? |
| Identity | Human users, groups, roles, workload identities, service principals, OAuth apps | What permissions are granted? Whom do trust policies allow? Do credentials expire and rotate? |
| Secrets & cryptography | Secret stores, KMS keys, certificates, signing keys | Who can read or use them? Are rotation, auditing, and key policy constraints in place? |
| Observability | Audit logs, metrics, tracing, SIEM connectors, alert rules | Are critical events logged? Who can alter or delete logs? |
| Management | Console, bastions, CI/CD runners, deployment services, admin APIs | Who holds admin and deployment privileges? Are MFA, network restrictions, and audits enabled? |
| Third party | SaaS, managed integrations, vendor connectors, partner accounts | What data is shared? What privileges do tokens hold? Is there an access path into production? |

Shared services like KMS, logging, and CI/CD can impact many workloads. Mark their blast radius and administrative permissions, as an identity able to modify policies or pipelines can affect multiple assets simultaneously.

## 7. Inventory Workflow for Orchid Commerce

### Step 1: Confirm Account and Region Scope

Obtain the list of production and staging accounts from organizational governance sources. Confirm allowed regions, inventory reader roles, and service scope. Document any inaccessible accounts or regions to avoid falsely assuming the catalog is complete.

### Step 2: Collect Resources from the Control Plane

Query the resource catalog by account, region, and service type. Collect IDs, types, statuses, tags, creation times, addresses, policies, and provider-supplied relationships. Paginate completely and log API errors, permission limits, or unsupported resource types.

### Step 3: Reconcile with IaC and the Service Catalog

Compare resource IDs or equivalent identifiers against IaC configurations and the service catalog. Find resources present in the cloud but missing from IaC; resources in IaC not yet deployed; and CMDB records no longer seen in the control plane. Classify each case before concluding it is an orphaned resource or drift.

### Step 4: Enrich Owner and Purpose

Use tags, change records, and the service catalog to identify owners. If missing or conflicting, contact service leads through internal processes. Resources with unknown owners must be flagged `owner_unconfirmed` and routed for remediation by risk level.

### Step 5: Map Identities, Data, and Connections

Link roles and service identities to workloads; document access permissions to storage, databases, queues, and secrets. From network policies, routes, endpoints, and flow logs, identify connections. From data catalogs, schemas, and application configs, identify processed data types.

### Step 6: Inspect Exposure and Security Configuration

Assess public endpoints, open ports, public permissions, trust policies, administrative privileges, encryption, logging, and backups. Check both intended configuration and actual state. Prioritize verifying services holding sensitive data or broad-impact privileges.

### Step 7: Normalize, Deduplicate, and Attach Evidence

Standardize names, IDs, accounts, regions, and environments. Merge duplicate records only after confirming they represent the exact same instance. Keep instances with different permissions, data, or exposure separate. Each key finding must link to its evidence source and check timestamp.

### Step 8: Classify Discrepancies and Assign Remediation

Assign statuses to resources: verified, missing owner, undeclared, drift, inactive, exception, or under investigation. Assign owners and due dates. Findings involving public exposure, overly broad administrative privileges, or accessible secrets require high priority.

### Step 9: Establish Continuous Updates

Connect the inventory to resource create/modify/delete events; IaC pipelines; IAM changes; DNS; firewalls; and data-sharing configurations. Run periodic reconciliations to detect drift and new resources. Each change should update the verification timestamp and responsible person.

## 8. Illustrative Review Findings

After cross-checking sources, the team identified the following situations. This is synthetic data for the exercise, not results from an actual cloud account.

| Resource | Finding | Risk or Question to Address | Next Action |
|---|---|---|---|
| `orders-prod-db` | Present in cloud inventory and CMDB; owner confirmed | Need to verify private endpoint, access permissions, and backups | Check network policy, IAM, encryption, and restore evidence |
| `orders-attachments-prod` | Bucket has sharing policy broader than designed | Could expose order files or customer attachments | Verify effective permissions, restrict principals, and check access logs |
| `order-events-prod` | Present in IaC but missing owner in CMDB | Operating team and consumer purpose unclear | Identify publishers/consumers, owner, and retention |
| `test-export-function` | Present in production account but absent from service catalog | May be a leftover test function | Verify creator, triggers, role, data, and decide to keep or remove |
| `legacy-admin-role` | Trust policy allows principal from another account to assume role | Could create an unintended cross-account access path | Verify partner relationship, restrict trust, and check audit logs |
| `central-logging` | Shared service across both accounts | Permission to alter or delete logs has wide blast radius | Review administrative permissions, retention, and log integrity |

Do not automatically delete `test-export-function` or revoke `legacy-admin-role` based solely on their names. The team must determine owners, dependencies, and actual activity, then apply changes through an approved process. If there are signs of data exposure or unauthorized access, follow the appropriate incident response procedure.

## 9. Prioritization Assessment

An inventory may contain thousands of resources. To order verification work, combine reachability, data sensitivity, identity privileges, criticality, and observability.

| Factor | High Attention Needed When | Example |
|---|---|---|
| Exposure | Public or reachable from untrusted domains | Database with public endpoint; bucket allowing broad access |
| Data sensitivity | Processes customer data, secrets, or regulated data | Object storage holding order attachments |
| Privilege | Role can administer, grant permissions, or read many asset types | Role able to edit IAM policies and read secrets |
| Reachability | Has connection paths to many services or accounts | Workload permitted to access multiple subnets and storage |
| Criticality | Core component or single point of failure | API gateway, identity provider, central logging |
| Observability | Missing logs, alerts, or owner | Production function with unknown operator |
| Change activity | Newly created, recently changed policy, or experiencing drift | Security group widened outside IaC |

An internal scoring rubric can help order tasks, but scores should not replace expert judgment. A public configuration capable of exposing sensitive data needs immediate attention even if some metadata fields are still missing.

## 10. Cloud Service Record Template

The sample below illustrates how to describe a resource instance and link it to a logical service. Field names can be adapted to your organization's CMDB or inventory tool.

```yaml
service_id: commerce-order-processing
service_name: "Order processing"
resource_id: "orders-prod-db"
provider: "cloud-provider"
resource_type: "managed_database"
scope:
  account: "commerce-production"
  region: "region-a"
  environment: "production"
business:
  purpose: "Store orders and processing state"
  criticality: "high"
  data_classification: "confidential"
ownership:
  team: "commerce-platform"
  technical_owner: "orders-service-owner"
  risk_owner: "commerce-service-owner"
exposure:
  network: "private"
  endpoint_reference: "db-endpoint-record"
  allowed_sources:
    - "orders-service-security-group"
identity:
  workload_role: "orders-service-db-role"
  authentication: "short-lived workload credential"
data:
  types:
    - "order records"
  encryption_at_rest: true
  encryption_in_transit: true
dependencies:
  - "orders-service-prod"
  - "central-kms"
controls:
  audit_logging: "enabled"
  backup: "enabled"
  owner_verified: true
lifecycle:
  state: "active"
  last_verified: "2026-11-28"
evidence:
  - "cloud-inventory-snapshot"
  - "iac-change-reference"
  - "network-policy-review"
```

This is an illustrative structure. Values like `true` or `private` in a record should only be used when backed by corresponding verification evidence. Do not store passwords, access keys, tokens, or customer data payloads in the inventory; use reference IDs pointing to secret stores and access-controlled evidence systems.

## 11. Inventory Quality Checks

A useful inventory must be evaluated for coverage, accuracy, and traceability.

| Criterion | How to Check | Signs Improvement Is Needed |
|---|---|---|
| Account/region coverage | Compare approved scope list against query results | Accounts or regions unscanned; permission errors unlogged |
| Service type coverage | Compare supported resource types against existing types | Missing serverless, queues, identities, storage, or managed services |
| Identification | Check resource ID, provider, and scope | Duplicate records or inability to trace back to source resource |
| Owner | Measure ratio of resources with confirmed owners | Empty owners, invalid tags, or owners no longer responsible |
| Exposure | Compare endpoint, route, policy, and flow configs | Private/public status based only on declared tags |
| Relationships | Query service-to-resource, identity-to-resource, and data flows | Cannot tell which workload calls a database or reads a bucket |
| Evidence | Check source, timestamp, and verifier | Values lack sources or have expired verifications |
| Lifecycle | Compare created, last_seen, last_verified, and retirement | Retired resources still hold permissions, endpoints, or data |

Coverage metrics must state the denominator clearly. For example, "95% of resources have an owner" must specify the total number of resources in the account and any excluded resource types. If read permissions are limited, the report must explicitly note the gaps rather than presenting the percentage as full coverage.

## 12. Managing Drift and Lifecycle

The inventory must be updated when resources change. Key changes include creating or deleting endpoints, opening ports, modifying routes, granting roles, changing trust policies, altering bucket policies, enabling public sharing, rotating/changing encryption keys, taking snapshots, and disabling logging.

A maintenance workflow can include:

1. Ingest change events from cloud audit logs, pipelines, and change management systems.
2. Link events to resource ID, initiating human or workload, and change ID.
3. Compare actual state against IaC, baselines, and the approved inventory.
4. Assess how changes impact exposure, identity, data flows, and service dependencies.
5. Assign remediation to the owner; re-verify after fixes and store evidence.
6. Upon service retirement, revoke credentials, roles, DNS, routes, public IPs, and integrations; handle data, snapshots, and backups per policy.

Stopping a compute workload does not eliminate risk. Buckets, keys, DNS records, roles, or snapshots may remain and provide independent access paths. Decommission procedures must verify that auxiliary components have been addressed.

## 13. Common Mistakes

- **Inventorying only virtual machines:** misses API gateways, functions, queues, buckets, roles, keys, and shared services.
- **Equating service with instance:** merging production and staging despite differing permissions, data, and exposure.
- **Trusting tags blindly:** declared owner or environment tags may be wrong or outdated.
- **Relying solely on IaC:** misses manual changes and resources created via console or API.
- **Relying solely on cloud inventory:** lacks business context, data flows, application relationships, and criticality.
- **Ignoring identities:** listing databases and buckets without knowing which roles can read them or alter policies.
- **Not retaining data provenance:** unable to tell whether a field came from the control plane, CMDB, or owner confirmation.
- **Neglecting lifecycle management:** test resources, old roles, endpoints, and snapshots persist after a project ends.
- **Overreporting coverage:** failing to state accounts, regions, service types, or read permissions not inspected.

## 14. Case Study Completion Checklist

- [ ] Account, region, environment, and third-party service scope are defined.
- [ ] Cloud services are distinguished from resource instances and entry points.
- [ ] Data is gathered from control plane, IaC, CMDB, DNS, IAM, logs, and runtime.
- [ ] Each resource has an ID, provider, type, scope, purpose, and lifecycle state.
- [ ] Technical and risk owners are confirmed or marked unverified.
- [ ] Endpoints, network exposure, routes, and cross-account connections are documented.
- [ ] Roles, service identities, trust policies, and data access permissions are linked.
- [ ] Data classification, encryption, backups, retention, and data flows are documented.
- [ ] Shared and third-party services have clear blast-radius scopes.
- [ ] Resources outside IaC, lacking owners, or exhibiting drift are classified and assigned.
- [ ] Records carry sources, timestamps, evidence, and verification status.
- [ ] Processes exist to update the inventory on resource creation, modification, permission change, and retirement.
- [ ] Reports clearly state unscanned accounts, regions, service types, and permission limits.

## 15. Conclusion

A cloud service inventory must describe logical services, resource instances, and entry points while linking them to owners, identities, data, networks, and dependencies. Combining control plane, IaC, CMDB, DNS, IAM, logs, and runtime uncovers missed resources and verifies actual configurations. When kept up to date with changes and backed by clear evidence, security teams can understand the attack surface, prioritize remediation, and track risk across the cloud service lifecycle.
