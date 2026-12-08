# Building a Resource Inventory and Dependency Map

> **Chapter:** Operations and Change Management  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — building and operating applications on Alibaba Cloud, from accounts, RAM permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration; designing secure, scalable infrastructure with monitoring and cost control.  
> **Lesson scope:** Building a resource catalog (resource inventory/CMDB) and a relationship graph across resources, applications, data, and responsible teams. Using Resource Directory, Resource Center, Resource Group, Tags, Cloud Config, ActionTrail, ARMS, and specialized sources; illustrated with a sales system. All identifiers and configurations below are examples.

When a request asks "Will changing this Security Group affect the ordering system?", knowing only the Security Group's name and IP rules is not enough. You must know which instances/Pods/ALBs use it, which services depend on those components, who owns them, and which critical transactions will be impacted. Conversely, when costs increase, a raw resource list without assigned owners makes it difficult to tell which resources serve business workloads and which have been left idle.

**Resource inventory** answers "Which resources exist, where are they, who owns them, and what are their status and cost?". **Dependency map** answers "Who does this resource or service connect to, what does it depend on, and how far does impact propagate?". Combining both views with change evidence creates the foundation for configuration management (CMDB), risk analysis, incident handling, and resource replacement/decommissioning plans.

## 1. Learning objectives and real-world scenario

After this lesson, learners can:

1. Distinguish **cloud resource**, **configuration item (CI)**, **business service**, **application component**, **logical resource**, **physical resource**, and **dependency edge**.
2. Design an inventory schema with unique identifiers by account/region/type/resource ID, minimal metadata, owner, environment, tags, source, observation timestamp, and lifecycle state.
3. Collect resources using **Resource Center**, group them with **Resource Directory/Resource Group/Tag**, and enrich history/relationships with **Cloud Config** and **ActionTrail**.
4. Combine infrastructure relationships with application topology from **ARMS/tracing**, ACK manifests, ALB, RDS, and OSS configurations, and business logic descriptions.
5. Build a directed graph with relation types, confidence levels, evidence, and validity windows; answer upstream/downstream, single point of failure, and blast radius questions.
6. Establish synchronization workflows to detect added/missing resources, configuration drift, missing owners, and resources incurring cost without active consumer services; manage changes and auditing.
7. Practice building an inventory and dependency map for a service on Alibaba Cloud, verify accuracy, and present the impact of a planned change.

**End-to-end scenario:** `orders-api` is a Java/Spring Boot application receiving orders through ALB and running in ACK. The application stores data in ApsaraDB RDS, stores invoices in OSS, and publishes events via a message queue service. Resources are separated into `commerce-prod` and `commerce-staging` accounts with multiple VPCs/vSwitches and security groups. The team needs a map explaining what happens if a route is changed, a Security Group is modified, RDS is upgraded, a region is switched, or a resource that "nobody seems to use" is deleted.

## 2. Data model: do not equate a resource list with a dependency map

### 2.1. Five layers to distinguish

| Layer | Objects | Examples | Question |
| --- | --- | --- | --- |
| **Organization/permissions** | Account, Resource Directory folder, RAM role, resource group | `commerce-prod`, `platform-team` | Who has permissions and who is accountable? |
| **Cloud resources** | VPC, vSwitch, ALB, ACK cluster, ECS, RDS, OSS, NAT Gateway | `vpc-prod`, `rds-orders` | What infrastructure configurations and relationships exist? |
| **Workload/application** | Kubernetes Deployment/Service, Java service, consumer, Function Compute | `orders-api`, `invoice-worker` | Which service runs on which resource? |
| **Data/dependencies** | DB/schema, bucket/prefix, message topic, external API | `orders_db`, `invoice-archive` | Which component reads/writes or calls which service? |
| **Business/SLO** | Journey, business capability, owner, SLA/SLO, criticality | "Place order", "Issue invoice" | Which users are affected by an incident and to what degree? |

An **ECS** instance or **Pod** is a technical object; "Payment" or "Order placement" is a business capability. A **configuration item (CI)** can be either, provided it has a governed identity, owner, lifecycle, and relationships. You should not ingest only cloud-provided resources into a CMDB and omit service logic, because customer impact resides in the upper layers.

### 2.2. Comparing inventory and dependency graph

| Attribute | Resource inventory | Dependency map |
| --- | --- | --- |
| Unit | Resource/CI record | Nodes and edges (relationships) |
| Typical question | "How many prod RDS instances are in this region?" | "If this RDS stops, which APIs lose functionality?" |
| Identifier | Account + region + type + resource ID | Two node identifiers + relation type + context |
| Sources | Resource Center, Cloud Config, service APIs, tags | Cloud relationships, application topology, IaC, telemetry, ownership declarations |
| Time | Timestamp when the resource was observed | Validity window of the relationship and when evidence was updated |
| Risks | Resources missing owners, stale inventory, deleted resources | Missing/inverted edges, temporary relationships, miscalculated blast radius |

**A complete resource list is still not enough to conclude dependency.** For example, an RDS instance existing in the same VPC as an ECS instance does not necessarily mean the ECS uses that RDS. You need connection details, application configuration, query/tracing evidence, or owner confirmation to create a grounded `DEPENDS_ON` edge.

## 3. Inventory collection architecture on Alibaba Cloud

### 3.1. Data sources and responsibilities

| Source | Primary value | Points to verify |
| --- | --- | --- |
| **Resource Center** | Search resources by product, region, resource type, ID, name, tags; view related resources within supported scope | Supported resource/relationship types, cross-account permissions, and sync latency |
| **Resource Directory** | Multi-account/folder hierarchy, governance boundary, permission and cost control | Management account/delegated administrator, account ID, and owning unit |
| **Resource Group** | Group resources within an account by application, team, or project | Not every resource type supports resource groups; grouping does not equal application dependency |
| **Tags and Tag Policies** | Labels for owner/service/environment/cost center, attribute standardization and compliance governance | Tags may be missing, misspelled, or changed; policies apply only within supported scope |
| **Cloud Config** | Configuration inventory, configuration/relationship changes, compliance, related resources | Only resource types/relationships in monitoring scope; history starts from enablement time |
| **ActionTrail** | Audit history of who created/modified/deleted via console/OpenAPI/SDK | Used to investigate actors/changes, does not automatically describe all runtime dependencies |
| **ARMS Application Monitoring** | Call topology across instrumented services, latency/errors, and external dependencies | Depends on probe instrumentation, traffic, and observation window; misses edges with zero traffic |
| **ACK/Kubernetes API** | Namespace, Deployment, Service, Ingress, Pod, PVC, ownerReferences, config | Pod IDs are ephemeral; model logical workloads instead of treating Pods as owners |
| **ALB/ECS/VPC/RDS/OSS APIs** | Actual backend/server group configs, ENI/routes, DB endpoints, bucket policies | Requires read permissions, pagination, region filtering, and design-level dependency awareness |
| **ROS/Terraform/CI-CD** | Declared resources, outputs, commits, planned deployments | "Declared" differs from "Observed"; drift or resources outside IaC may exist |
| **Billing/Cost Management** | Costs and allocation by account, product, tag, and time | Cost data has delay and does not map 1:1 to traffic volume or dependency |
| **Architecture docs/owners** | Business capability, data criticality, RTO/RPO, dependencies not visible in logs | Requires periodic review and human confirmation |

No single automated service returns the **entire** infrastructure structure and business dependency flow. Resource Center and Cloud Config serve as discovery foundations, while application and business edges must be supplemented from runtime telemetry, manifests, and service owners.

### 3.2. Recommended data flow

~~~mermaid
flowchart TD
    RD["Resource Directory: account/folder"] --> INV["Resource inventory / CMDB"]
    RC["Resource Center: IDs, tags, related resources"] --> INV
    CC["Cloud Config: configuration + relationship history"] --> INV
    API["ACK/ALB/VPC/RDS/OSS APIs"] --> INV
    IAC["ROS/Terraform + Git manifests"] --> INV
    AT["ActionTrail: management events"] --> ENR["Change enrichment"]
    ARMS["ARMS traces + application topology"] --> ENR
    INV --> G["Normalized resource nodes + typed edges"]
    ENR --> G
    G --> MAP["Dependency map + impact queries"]
    MAP --> CAB["Change review / incident triage"]
    MAP --> COST["Owner, idle resources, costs"]
    CAB --> QA["Verify and correct inventory"]
    QA --> INV
~~~

The diagram depicts a **logical architecture**. Pulling data from each source requires dedicated APIs/SDKs, RAM permissions, and pipelines; arrows do not imply services automatically push into one CMDB. For a small system, you can start with exports + versioned CSV/JSON files and upgrade to a database/graph store once resource volume grows.

## 4. How to use Resource Center, Resource Directory, and Cloud Config

### 4.1. Resource Directory: defining account scope

**Resource Directory (RD)** organizes multiple Alibaba Cloud accounts into a folder/account hierarchy for centralized permission, billing, and resource governance. Before building an inventory, lock down the list of active accounts, each account's purpose, and allowed deployment regions.

Example:

~~~text
Commerce Resource Directory
  |- platform-shared
  |    |- networking-account
  |    |- audit-logging-account
  |- commerce-production
  |    |- orders-prod-account
  |    |- payments-prod-account
  |- commerce-nonproduction
       |- commerce-staging-account
       |- commerce-dev-account
~~~

This is an **illustrative structure**, not an actual configuration declared via ROS. With multiple accounts, Resource Center only displays current resources according to permissions within an account; to perform **cross-account resource search**, you must enable this feature in the management/delegated administrator account and configure the documented service-linked roles/permissions. Never assume a RAM user in a member account can automatically see every resource in the organization.

### 4.2. Resource Center: discovering and exporting lists

In **Resource Management → Resource Center → Resource Search**, you can filter by product, region, resource type, ID, name, or tags. When managing multiple accounts, use **Cross-account Resource Search** if enabled and authorized. Resource Center also provides a **Related Resources** tab on supported resource types.

Operational steps:

1. Define the **snapshot scope**: accounts/folders, regions, resource types, and read permissions.
2. Search all resources within scope; use filters/tags for segmentation, but **do not collect only tagged resources**, because untagged resources often need the most attention.
3. Record resource ID, name, type, account, region, resource group, tags, and status (if available) along with `discovered_at`.
4. Open resource details and inspect **Related Resources**; record edges with provenance rather than inferring them from similar names.
5. Export the list or retrieve data via API/SDK once the pipeline matures; handle pagination, rate limits, and verify whether the scan completed.
6. Reconcile against the target service's native resource list, since some resource types or relationships may not yet be supported or synced in Resource Center.

**Resource Center only provides resource search and visibility**, not a direct delete button for every resource. When cleaning up unused resources, open the owning service (ECS, RDS, etc.), verify dependencies, backups, and approval permissions first.

### 4.3. Cloud Config: configuration and relationship history

**Cloud Config** records resource information and configuration/relationship changes for supported resource types. After enablement and monitoring scope selection, Cloud Config provides **Global Resources**, resource detail pages, **Related Resources**, **Historical Configuration Changes**, and compliance rule evaluations.

According to current Cloud Config documentation, configuration and relationship checks run on an interval of roughly **10 minutes**; configuration history is retained for **10 years by default** within feature scope. Two limits to remember:

- Resources that existed before Cloud Config was enabled: their history starts **from the enablement time** and does not retroactively reconstruct the entire past.
- Changes made and reverted within the same check window may **not create a history node**; ActionTrail can supplement audit records for management actions within recorded event scope.

In **Cloud Config → Resources → Global Resources**, search for the resource ID, open **Related Resources** to view supported relationships, and check **Historical Configuration Changes** for before/after comparisons and corresponding ActionTrail links.

Do not assume a resource marked `NOT_CHECKED` or showing no relationships has no dependencies. **"Unsupported/not collected" is an observability gap**, not evidence of "no relationships".

### 4.4. Tags and tag policies: attaching operational context

Recommended minimum tag set with consistent casing and values:

| Tag | Example | Purpose | Rule |
| --- | --- | --- | --- |
| `environment` | `production` | Distinguish production/staging/dev | Controlled enum, never mix `prod`/`prd` |
| `application` | `orders-api` | Associate resource with an application system | Match canonical service name in CMDB |
| `owner_team` | `commerce-platform` | Technically accountable team | Active team code with contact channel |
| `business_service` | `order-processing` | Link to business capability | One service may span multiple resources/teams |
| `cost_center` | `commerce-ops` | Cost allocation | Defined by finance |
| `data_class` | `confidential` | Govern access and retention | Enum per internal data classification |
| `criticality` | `tier-1` | Prioritize incident/change handling | Do not use as a substitute for SLO |
| `managed_by` | `ros` or `terraform` | Identify the proper change path | Link stack/state reference in CMDB |
| `lifecycle` | `active` / `decommissioning` | Manage lifecycle and cleanup | Change via approved workflow |

This is a **recommended tagging convention**, not mandatory Alibaba Cloud tag names. Not every resource type supports the same tag set; for runtime objects that do not support cloud tags, map them via Kubernetes labels or CMDB metadata.

**Tag Policy** helps standardize tag keys/values within supported scope and can include blocking non-compliant resource creation when enabled and configured appropriately. Do not treat tag policies as proof that every resource already has a valid owner: measure missing tags and verify real ownership.

## 5. Designing an inventory schema that unifies data sources

### 5.1. Resource identity must not rely on names

The name `orders-db` can appear across multiple accounts, regions, and environments. For cloud resources, use a **composite key**:

~~~text
cloud = alibaba
account_id + region_id + resource_type + physical_resource_id
~~~

Example:

~~~text
alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01
~~~

In real systems, `account_id` is typically an assigned numeric/symbolic identifier; `commerce-prod` here is merely an alias for readability. Some **global** resource types or resources without a standard region ID should use a `global` convention rather than guessing a region. If using official service ARNs/CRNs, store the raw source identifier and map it to the internal CMDB key.

Never use **resource name** as the unique key. When a name changes, preserve the resource identity; when a resource is replaced with a new physical ID, create a new node linked via `REPLACED_BY`/change event instead of overwriting the old ID and losing history.

### 5.2. Sample inventory record

~~~json
{
  "schema_version": 1,
  "asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01",
  "cloud": "alibaba",
  "account_alias": "commerce-prod",
  "account_id": "example-account-id",
  "region_id": "ap-southeast-1",
  "resource_type": "ALIYUN::RDS::DBInstance",
  "resource_id": "rm-example-01",
  "resource_name": "orders-db",
  "environment": "production",
  "resource_group_id": "rg-example-01",
  "tags": {
    "application": "orders-api",
    "owner_team": "commerce-platform",
    "cost_center": "commerce-ops",
    "data_class": "confidential",
    "managed_by": "ros"
  },
  "lifecycle_state": "active",
  "provider_status": "Running",
  "criticality": "tier-1",
  "technical_owner": "commerce-platform",
  "business_owner": "order-operations",
  "iac_ref": "ros-stack/shop-prod-data@revision-18",
  "source_systems": ["resource-center", "cloud-config", "rds-api"],
  "first_seen_at": "2026-11-01T00:00:00Z",
  "last_seen_at": "2026-11-29T06:00:00Z",
  "last_reconciled_at": "2026-11-29T06:10:00Z",
  "inventory_state": "observed",
  "confidence": "high"
}
~~~

This is an **internal JSON schema**, not the raw response format of Resource Center or Cloud Config. All IDs are simulated. Additional fields may include `availability_zone`, `billing_model`, `created_at`, `deleted_at`, `quota_class`, `public_exposure`, `backup_policy`, `rto_minutes`, and `rpo_minutes` where appropriate.

Separate at least three state fields:

- **`provider_status`:** Status returned by the cloud service, such as Running, Stopped, Available. Each product has different enums.
- **`lifecycle_state`:** Internal management state: planned, active, decommissioning, retired.
- **`inventory_state`:** Observation state: observed, missing, stale, deleted-confirmed, unsupported.

Do not equate "not found today" with "deleted". APIs can return incomplete lists due to permissions, pagination, outages, or sync lag.

### 5.3. Ownership fields matter as much as CPU and ID

A standard record should include:

- `technical_owner`: team responsible for fixing bugs and changing configurations.
- `business_owner`: person/unit accepting business risk and cost.
- `oncall_route`: incident escalation channel, not a single individual.
- `service_tier` or `criticality`: impact level and change review requirements.
- `source_of_truth`: authoritative location for valid changes (ROS Git, Terraform state, ACK GitOps, operational docs).
- `approval_policy`: who can approve update/delete/replace in the corresponding environment.
- `last_verified_by` and `last_verified_at` for attributes that cannot be collected automatically.

For resources without a clear owner, assign an **unowned** state, route to the governance team for triage, and set an SLA for owner assignment. Avoid automatically assuming every resource without an owner tag is "unused".

## 6. Designing a directed, evidence-backed dependency graph

### 6.1. Different relationships carry different meanings

| Proposed relation type | Direction | Example | Infer immediate failure propagation? |
| --- | --- | --- | --- |
| `RESIDES_IN` | Resource lives inside another scope | vSwitch → VPC, ECS → vSwitch | Infrastructure link exists, but failure mechanics still need analysis |
| `ATTACHED_TO` | Resource attaches to another resource | ENI → ECS, disk → ECS | Can cause impact when detached/replaced |
| `ROUTES_TO` | Router forwards traffic to target | ALB server group → backend | Yes, according to actual configured backends |
| `CALLS` | One application calls another service | orders-api → inventory-api | Runtime dependency; may have retries/fallbacks |
| `READS_FROM` / `WRITES_TO` | Service accesses a data store | orders-api → orders RDS | Usually impacts data; evaluate degradation modes |
| `PUBLISHES_TO` / `CONSUMES_FROM` | Workload uses a topic/queue | orders-api → order-events | May be asynchronous with delayed impact |
| `MANAGED_BY` | Resource is managed by control plane/IaC | ACK Deployment → Argo CD Application | Used to locate the right change path, not a traffic dependency |
| `OWNED_BY` | Resource/service belongs to team | orders-api → commerce-platform | Accountability relationship, not network path |
| `IMPLEMENTS` | Application serves business capability | orders-api → order-processing | Used for business impact mapping |
| `REPLACED_BY` | Old resource physically replaced | Old vSwitch → new vSwitch | Historical edge; no live traffic once cutover completes |

**Edge direction is a contract that must stay consistent.** In this lesson, `A DEPENDS_ON B` means **A is impacted if B is unavailable** (unless fallback/redundancy exists). When an RDS instance fails, traverse **backward** along `DEPENDS_ON` edges to find potentially impacted services. For `ROUTES_TO` edges, you must know routing weights, backend health, and validity windows.

### 6.2. Edge record with provenance and validity window

~~~json
{
  "schema_version": 1,
  "edge_id": "edge-orders-to-db-001",
  "from_asset_key": "service/commerce-prod/orders-api",
  "to_asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01",
  "relation_type": "DEPENDS_ON",
  "dependency_mode": "synchronous",
  "criticality": "critical",
  "failure_behavior": "requests-fail",
  "source": "arms-trace-and-owner-review",
  "evidence_ref": "trace-sample/2026-11-29/orders-db",
  "confidence": "high",
  "first_observed_at": "2026-11-15T02:00:00Z",
  "last_observed_at": "2026-11-29T06:00:00Z",
  "valid_from": "2026-11-15T02:00:00Z",
  "valid_to": null,
  "reviewed_by": "commerce-platform"
}
~~~

This is an internal schema to illustrate the concept. **`last_observed_at` differs from `valid_to`:** having no traces for 30 minutes does not mean a dependency has ended. A monthly scheduled event dependency may stay silent most of the time yet remain critical.

### 6.3. Example application dependency map

~~~mermaid
flowchart LR
    User["Customer"] --> ALB["ALB: commerce-public"]
    ALB --> Ingress["ACK Ingress/Service"]
    Ingress --> Orders["orders-api Deployment (Java)"]
    Orders --> DB["RDS: orders-db"]
    Orders --> OSS["OSS: invoice-bucket"]
    Orders --> MQ["Message queue: order-events"]
    Orders --> Auth["auth-api"]
    Orders -. "runs on" .-> ACK["ACK cluster"]
    ACK -. "network" .-> VSW["vSwitch / VPC"]
    DB -. "network" .-> VSW
    ALB -. "network" .-> VSW
    Orders -. "owned by" .-> Team["commerce-platform"]
    Orders -. "implements" .-> Business["Place order"]
~~~

This graph is an **illustrative map**. An ACK service may traverse Ingress, Service, EndpointSlice, Pod, and node; the actual path from ALB to Pod also depends on backend type and the ACK/ALB controller. OSS resources do not "reside in a vSwitch" in the same sense as ECS; OSS access may go over a private endpoint or the Internet, so actual network configurations must be separated during failure analysis.

### 6.4. Not every edge is a hard dependency

A relationship should also record:

- **Mandatory or optional?** Orders can continue accepting requests even if the email notification system fails.
- **Synchronous or asynchronous?** Queue backlog may delay processing without causing immediate HTTP errors.
- **Redundancy:** Service calls two DB replicas, multi-zone RDS, or ALB with multiple backends; one node failing does not equate to full service failure.
- **Fallback/circuit breaker present?** A dependency exists, yet an outage may only disable a single feature.
- **Read or write dependency?** A read cache failure may fall back to the DB, while a DB write failure may block order creation.
- **Validity period:** Traffic splitting, canary releases, and cutovers can alter edges over short periods.

Do not create a strong `depends_on` edge merely because two resources share a resource group or tag. Those attributes indicate **organizational association**, not proven failure propagation.

## 7. Collecting dependency maps from infrastructure and applications

### 7.1. Infrastructure edges from Resource Center/Cloud Config

Start with links provided directly by services:

1. In Resource Center, inspect resource details → **Related Resources** for supported resource types.
2. In Cloud Config, open **Related Resources** and relationship change history to see when edges appeared or disappeared.
3. Supplement with product APIs: ALB server groups/backends, ECS ENIs/vSwitches, RDS connections/networks, VPC routes, and ACK objects.
4. Attach `source=cloud-config` or `source=service-api`, record timestamps/scope, and assign `confidence` based on source quality.
5. If Cloud Config does not support a relationship, do not fill it with a guessed edge; open a task to collect from a specialized source or owner confirmation.

For example, the **ECS belongs to vSwitch** relationship is a verifiable technical edge. **ACK Deployment calls RDS** usually requires config, trace, or owner input, because "same VPC" is insufficient proof.

### 7.2. Application edges from ARMS and OpenTelemetry

**ARMS Application Monitoring** provides **Application Topology** to display call relationships among instrumented services over a selected time window. You can view request count, latency, errors, and dependencies such as databases, message queues, and external services. For Java/Spring Boot, appropriate agents/tracing expose client/server spans.

Steps:

1. Install a supported probe/SDK and configure sampling rates and data protection.
2. Select the region/application and a time window with representative traffic.
3. Inspect Application Topology and dependencies; extract service→service pairs, call types, request counts, and error rates.
4. Normalize service names into canonical CMDB IDs; align environments and namespaces to avoid confusing staging and prod `orders-api`.
5. Link database hosts/endpoints to cloud resource IDs using verified mappings; do not rely solely on hostnames that may be reused.
6. Add owner-declared edges for nightly jobs, cold paths, disaster-recovery links, or flows with no current traffic.

**Observability gaps:** Traces will not appear when traffic is low, sampling drops requests, an application is uninstrumented, or asynchronous communication breaks trace propagation. Mark edges as `observed` or `declared` and review them instead of deleting older edges simply because no recent span appeared.

### 7.3. Kubernetes is dynamic, so anchor dependencies at stable layers

In ACK, Pods are frequently created and destroyed during rolling updates, autoscaling, or node replacements. For a long-lived CMDB, primary nodes should be:

- Cluster/namespace and logical Workloads (Deployment, StatefulSet, DaemonSet, Job/CronJob).
- Service/Ingress/Gateway and key routes.
- PersistentVolumeClaim/PV or storage dependencies.
- Namespace/team owner, image digest/release, and external services.
- Pod/Node/EndpointSnapshot as **time-bounded runtime evidence**, not primary owners.

For example, `orders-api Deployment` remains a stable logical CI, whereas Pods like `orders-api-abc123-...` are ephemeral instances; they belong to the Deployment via ownerReferences/selectors and cycle continuously.

### 7.4. From IaC/GitOps to dependency maps

**ROS templates**, Terraform state, and GitOps manifests describe the **desired state**: planned resources and declared dependencies. Actual state may differ due to drift, out-of-band console edits, or failed rollouts.

Store these views side by side:

~~~text
desired: resource/edge from ROS, Terraform, GitOps
observed: resource/edge from Resource Center, Cloud Config, ARMS, service APIs
effective: reconciled and verified edge with source and confidence
~~~

When `desired` exists but `observed` is missing, the cause may be an unfinished deployment, unsupported API, permission error, or deleted resource. That alone is not enough evidence to automatically recreate or delete configurations.

## 8. Synchronization and data reconciliation pipelines

A living inventory system must know when to **add**, **update**, **flag missing**, **confirm deletion**, and **replace** nodes. A one-time export saved into Excel quickly becomes stale.

### 8.1. Two complementary streams

- **Full snapshot** on a schedule (e.g., daily or every few hours): paginate through the full scope, sync resource IDs, baseline configurations, tags, and sources; recovers from missed events.
- **Change/event stream**: use ActionTrail/Cloud Config/EventBridge events to mark a resource as "needs refresh" and query the source API. Events can arrive late, duplicated, or missing; avoid relying on events as the sole source of current state.

Per documentation, Resource Center has sync latency and Cloud Config evaluates periodically; **do not claim an inventory is strictly real-time** without measuring end-to-end latency in the actual system.

### 8.2. Reconciliation workflow

~~~mermaid
flowchart TD
    T["Schedule / change event"] --> F["Fetch sources with scoped read permissions"]
    F --> V{"Fetch complete? pagination/quota/regions"}
    V -- "No" --> X["Mark scan incomplete; retry with limit"]
    V -- "Yes" --> N["Normalize IDs, tags, lifecycle"]
    N --> D["Deduplicate + source priority"]
    D --> E["Update nodes and edges"]
    E --> C{"Resource missing from full scan?"}
    C -- "Yes" --> Q["Mark missing; verify with provider API"]
    Q --> Z{"Deleted confirmed?"}
    Z -- "Yes" --> R["Retire node + close edges, preserve history"]
    Z -- "No" --> K["Keep stale + raise coverage/permission issue"]
    C -- "No" --> M["Compare desired vs observed"]
    R --> M
    K --> M
    M --> A["Publish inventory freshness/quality metrics"]
~~~

The workflow must be **idempotent**: reprocessing the same snapshot or event must not duplicate nodes or edges. When a source uses pagination cursors, exhaust every page; record `scan_id`, page count, record count, time window, API errors, and incomplete scopes.

### 8.3. Resolving conflicts across sources

For example, the cloud tag `owner_team` says `legacy-team`, while the deployment repo and on-call roster say `commerce-platform`. You need a **field-level source priority** policy rather than taking whichever record arrived last:

| Field | Typically appropriate primary source | On conflict |
| --- | --- | --- |
| Resource ID, type, region | Resource API/Resource Center | Keep authoritative source identity; verify account/scope |
| Current cloud configuration | Service API and Cloud Config by timestamp | Store both snapshot and observation timestamp |
| Git desired config | ROS/Terraform/Argo CD repo | Flag drift if live resource differs |
| Technical owner | Service catalog/approved CMDB + owner review | Create verification task; do not silently overwrite owner |
| Business owner/criticality | Approved business/service catalog | Do not infer from request count or cost |
| Application call edge | ARMS/tracing + config + owner | Attach confidence/evidence and note first/last seen |
| Network relation | Resource Center/Cloud Config/service API | Only create the proven edge type |
| Cost center | Official tags + billing data | Audit unallocated costs |

Applying "last write wins" to all fields easily erases valid owners or hides manual configuration edits. Store `source` and `observed_at` on key fields and edges to arbitrate conflicts.

### 8.4. Never delete historical data when a resource disappears

When a resource is truly deleted:

1. Mark `deleted-confirmed` and `deleted_at`, preserving the historical resource key.
2. Close the validity window of edges attached to that resource, **without wiping the event/relationship timeline**.
3. Link the ActionTrail event (if available), change ticket, and actor.
4. Check if a new physical resource replaced it and record `REPLACED_BY`.
5. Assign an owner to investigate lingering costs, retained data/backups, DNS/secrets, or workloads still referencing the old ID.

This is essential for **post-change impact review**: if you only see the current graph, it is difficult to tell which backend or route changed right before an incident started.

## 9. Change impact analysis

A useful dependency map must answer: **"If I modify, replace, or delete resource X, which systems could be affected, and what must be tested?"**. This step is critical before running ROS/Terraform, updating an ACK Deployment, changing a Security Group, or reconfiguring ALB/RDS.

### 9.1. From a resource to business journeys

For example, a request to upgrade `orders-db`:

~~~mermaid
flowchart RL
    DB["RDS orders-db"] --> O["orders-api"]
    O --> Checkout["Place order"]
    O --> History["Order history"]
    O --> Billing["Issue invoice"]
    DB --> Report["reporting-job"]
    Report --> Finance["Financial reporting"]
~~~

Arrows in this diagram mean **"the changed resource may impact"**, representing a **reverse traversal** of `DEPENDS_ON` edges in the data model. The diagram does not imply every downstream path suffers total outage: components with caches, replicas, or graceful degradation may experience reduced impact.

Recommended analysis:

1. Retrieve the exact `asset_key`/resource ID of the change target.
2. Find nodes that directly `DEPENDS_ON` it, including verified workloads, network paths, and data flows.
3. Traverse outward to business capabilities with a depth limit, cycle handling, and without traversing `OWNED_BY`/`MANAGED_BY` edges as runtime dependencies.
4. Annotate impact attributes: read/write, synchronous/asynchronous, redundancy, traffic share, tier, and RTO/RPO.
5. Flag low-confidence edges, stale data, or areas outside Cloud Config/ARMS monitoring coverage.
6. Check prior changes and live configs: owner, maintenance windows, SLOs, alerts, backups, and rollback strategy.
7. Select a rollout plan and smoke test list covering **actually impacted services**, not just the target resource.

### 9.2. Illustrative graph query

If the team stores dependencies in a graph database supporting **Cypher**, a conceptual query might look like:

~~~cypher
// Direction: A -[:DEPENDS_ON]-> B means A depends on B.
// Replace ASSET_KEY_THAT_WILL_CHANGE with the real resource CMDB key.
MATCH path = (upstream)-[:DEPENDS_ON*1..5]->
             (changed {asset_key: "ASSET_KEY_THAT_WILL_CHANGE"})
RETURN DISTINCT upstream.asset_key, length(path) AS dependency_hops
ORDER BY dependency_hops
~~~

This is a **sample query for a team-built graph model**, not built-in SQL/CLI syntax in Resource Center, Cloud Config, or ARMS. Syntax varies by graph store and Cypher version; in production, constrain cycles, depth, edge types, validity windows, and confidence. If a node has multiple paths to the target resource, surface the highest-risk path or display all meaningful paths.

Tool-agnostic pseudocode:

~~~text
impact(change_resource):
    impacted = []
    queue = [change_resource]
    visited = set()

    while queue not empty:
        current = pop(queue)
        if current in visited: continue
        add current to visited

        for edge in edges where edge.to == current:
            if edge.type not in FAILURE_DEPENDENCY_TYPES:
                continue
            if edge.expired_or_unverified:
                mark_for_review(edge)
            add edge.from to impacted
            push edge.from to queue

    enrich impacted with owner, criticality, SLO, fallback
    return impacted, evidence_gaps
~~~

In production, the algorithm must distinguish edge severity: one ALB backend out of 10 backends does not carry the same risk as a single RDS instance; an SLS Logstore used for auditing differs from a synchronous component on the checkout path. **The graph outputs candidate impacted nodes**, not an automated change decision without human review.

### 9.3. Common change matrix

| Planned change target | Map path to traverse | Risks/checks | Post-change smoke test |
| --- | --- | --- | --- |
| **Security Group** | Rule → ENI/ECS/ACK node or backend → application | Broken connectivity between ALB, Pod, RDS, egress; altered access scope | API health via ALB; DB connections; critical endpoints |
| **vSwitch/VPC route** | Route → subnet/vSwitch → instances/ENIs → workloads | Lost path to RDS, OSS private endpoint, partners, NAT | Network reachability and real user flows |
| **ALB server group** | ALB listener → rules → targets → ACK/ECS workload | Missing backends, wrong weights, connection draining | 2xx/5xx, latency, backend traffic distribution |
| **ACK cluster/nodes** | Cluster → node pools → workloads/PVC → services | Insufficient capacity, pod eviction, zone failure | Ready/Available replicas, ingress, and synthetic tests |
| **RDS** | DB → Java services, reporting jobs, batches/consumers | Schema/connection failure, failover, lag, data/backup | Sample transaction read/write, migration checks, RPO/RTO |
| **OSS bucket/policy** | Bucket → uploaders, downloaders, backups, CDN/app links | Access denied or public exposure, missing objects | Authorized upload/download, permission verification |
| **RAM role/permission** | Role → service/workload/API actions | Permission denied on CI/CD or application runtime paths | STS/SDK calls to required APIs; audit events |
| **Message topic/queue** | Producer/consumer → topic → downstream | Backlog, lost events, incompatible consumer schema | Publish/consume, DLQ, lag, idempotency |
| **EIP/NAT** | Public egress → VPC/subnets → jobs/services | Lost egress or changed source IP rejected by partners | Partner connectivity, DNS/HTTPS, and quotas |

For every change ticket, add uninstrumented edges such as "vendor whitelists only one egress IP" and tag them as **manual dependency**. Never omit these relationships just because Resource Center/ARMS cannot auto-discover them.

### 9.4. Multi-dependency change scenario

Request: "Revoke a Security Group rule currently allowing TCP port 3306 between application and database".

- Inventory identifies the exact `sg-...`, account, region, last modified date, and owning team.
- Cloud relationships show which ECS/ENIs attach to the Security Group; check **inbound/outbound direction**, protocol, CIDR, and effective network policy.
- The dependency map shows `orders-api` requires JDBC connectivity to RDS, though it may not confirm whether the targeted rule is the exact rule permitting traffic; verify in reality.
- If it is the sole rule permitting legitimate traffic, deleting it can break checkout. Reviewers verify alternative connections and create a least-privilege replacement rule before removing the old one.
- After deployment, verify synthetic orders, JDBC connection pools, ALB 5xx, and logs. If degradation appears, execute the network rollback per the change ticket and authorized access procedure.

Here, impact is not inferred from "the Security Group shares a resource group with RDS", but from **resource attachment + effective network policy + application dependency**.

## 10. Using inventory to investigate incidents

### 10.1. From symptom to upstream dependency

Suppose at 13:05 `orders-api` sees a spike in HTTP 5xx and timeouts. Procedure:

1. Extract `service=orders-api`, environment, account/region, and release ID from the alert.
2. Locate the service node in CMDB and traverse `DEPENDS_ON` edges to RDS, message queue, auth-api, and network routes.
3. Cross-check ARMS Application Topology/traces: are timeouts on DB calls, external APIs, or internal logic?
4. Search `CHANGE_EVENT`/ActionTrail/Cloud Config timelines in the 30 minutes preceding the errors: did any RDS parameter, Security Group, deployment, or ALB route change?
5. Check blast radius: are other applications sharing the same dependency failing, and do they share the same account/zone/network path?
6. Open an incident with hypotheses and evidence; prioritize restoring customer traffic, without equating "close in time" with causation.
7. After the incident, update the dependency map if an undocumented connection was found or an existing edge proved stale.

### 10.2. Change timeline to store

~~~json
{
  "change_id": "CHG-20261129-042",
  "changed_asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::ECS::SecurityGroup/sg-example",
  "change_type": "security_group_rule_update",
  "planned_start": "2026-11-29T06:00:00Z",
  "executed_at": "2026-11-29T06:03:12Z",
  "requester_team": "platform-networking",
  "approval_ref": "INTERNAL_APPROVAL_REF",
  "delivery_ref": "ros-stack/network-prod/operation-102",
  "audit_event_ref": "actiontrail-event-example",
  "impacted_services": ["orders-api", "invoice-worker"],
  "verification": {
    "synthetic_order": "passed",
    "db_connectivity": "passed",
    "error_rate_after": "within_slo"
  },
  "rollback_ref": "runbook/network-change-rollback",
  "status": "verified"
}
~~~

This is an **internal standardized change record**, not raw ActionTrail or ROS API JSON. For replaced resources, record both before/after IDs and link `REPLACED_BY`. For out-of-band changes, still create a post-discovery change record to preserve investigation history.

### 10.3. Runbook: "find the owner when a resource fails"

- Look up the exact asset key from the ID in the alert/log.
- Look up the owner from the canonical CMDB service; if missing, use tags, resource groups, ROS/Terraform state, the latest ActionTrail actor, and cost center as **hints**, rather than treating the most recent operator as the permanent owner.
- Follow `MANAGED_BY` edges to find the authorized stack/IaC repository for changes.
- Follow `IMPLEMENTS` edges to identify impacted business services and internal communication channels.
- If `owner_team` is missing or conflicting, assign a central governance group and open a confirmation task. Never delay P0 response because an owner tag is missing.

## 11. Using the dependency map for cost and resource lifecycle

An inventory forms the foundation of FinOps when connecting resource identity to accounts, tags, cost centers, and service usage. However, **zero requests in 24 hours does not prove a resource can be deleted**: backups, DR, monthly batches, standby capacity, and compliance archives naturally see sparse traffic.

### 11.1. Signals of resources needing review

| Signal | Additional data needed | Appropriate action |
| --- | --- | --- |
| EIP unattached for an extended period | Resource Center/Service API, contracts, reserved use | Owner confirms before releasing |
| ECS stopped long-term | Billing, disk snapshots, DR purpose, IAM | Note storage still incurs cost; review lifecycle |
| Unattached disk | Owner, backups, sensitive data, detach date | Snapshot/archive then handle per policy |
| ALB with unhealthy or zero-traffic backends | Listener rules, blue/green plans, failover | Locate service owner and evaluate each rule |
| OSS bucket with old data | Retention/legal hold, data class, batch consumers | Apply lifecycle/storage class; do not delete hastily |
| RDS with low connections | Periodic jobs, standby, RTO/RPO, reporting systems | Verify business value, backups, and access schedule |
| Pod/Service receiving no requests | CronJob, asynchronous consumer, staging preview | Verify workload purpose and expected traffic |
| Resource missing owner tag | IaC repo, history, service graph, business catalog | Create ticket to assign owner and cost center |

### 11.2. Approved lifecycle review

1. Mark `candidate_for_review`; attach cost/usage/graph evidence and candidate owner.
2. Owner confirms the resource has no remaining dependencies or provides a migration/replacement plan.
3. Traverse **reverse dependencies** to business services, including dependencies invisible in daily request traffic.
4. Prepare backups/exports, preserve retention, and plan recovery, IAM, and DNS/route/secret updates if needed.
5. Transition `active → decommissioning` with a notification/observation window.
6. Safely disable or cut traffic where appropriate and monitor for reactions.
7. Release/delete the resource in the **owning service** or via the IaC source of truth, verify billing stops, and close graph history.
8. Update CMDB to `retired/deleted-confirmed`; retain events and cost records per policy.

Never bulk-delete from a "zero-edge" table before measuring graph coverage. A resource showing zero edges due to missing ARMS/Cloud Config permissions is far more dangerous than one genuinely lacking consumers.

## 12. Inventory quality and graph reliability

### 12.1. Defining measurable metrics

| Metric | Formula/definition | Usage |
| --- | --- | --- |
| **Discovery coverage** | In-scope discovered resources / total resources from trusted reference sources | Detect omitted APIs, resource types, or regions |
| **Ownership coverage** | Active CIs with verified owner / total active CIs | Track owner assignment backlog |
| **Tag compliance** | Compliant tagged resources of supported types / total in-scope resources | Evaluate Tag Policy effectiveness |
| **Freshness** | Time since last successful observation | Monitor source/pipeline lag |
| **Edge provenance coverage** | Edges with source+evidence+timestamp / total edges | Prevent graphs built on guesswork |
| **Critical dependency coverage** | Tier-1 services with reviewed dependencies / total Tier-1 services | Prioritize high-impact dependency reviews |
| **Change-link coverage** | Changes linked to asset keys / total valid changes | Measure CMDB adoption in change management |
| **Orphan candidate review rate** | Suspected unused resources reviewed by owners / total suspected unused | Prevent suspicion from turning into auto-deletion |
| **False dependency rate** | Incorrect edges found during review / total reviewed edges | Evaluate correlation algorithm quality |
| **Incident impact accuracy** | % of incidents where predicted impacted services matched reality | Calibrate reverse traversal and context |

Denominators must clearly state **scope and reference sources**. You cannot report "100% coverage" if unpermitted accounts/regions/subscriptions or unsupported resource types are omitted from the gap catalog. For short-lived cloud resources, measure ownership at the **workload level** or via periodic snapshots rather than requiring manual owners per Pod.

### 12.2. Testing the graph

**Structural checks:**

- No two active nodes share the same asset key.
- Every edge references two valid nodes, or carries an `unresolved_external_endpoint` state with an explanation.
- No production node lacks critical account/region/type/owner fields unless an SLA-tracked finding is open.
- No active edge points to a deleted resource without `valid_to` or an explicit legacy dependency rule.
- Relation types follow agreed directionality; `DEPENDS_ON` is never conflated with `OWNED_BY`.
- Critical edges carry source, timestamp, and reviewer.

**Business checks:**

- The orders team confirms the checkout path includes ALB, ACK, RDS, and expected dependencies.
- In a simulated DB outage, reverse traversal accurately identifies all consuming services.
- Changing one low-traffic ALB backend is not scored identically to changing a single RDS instance when redundancy exists.
- A newly deployed service with live traffic appears in the graph within the freshness SLO.
- A genuinely deleted resource is marked deleted without disappearing from audit history.

### 12.3. Cataloging missing sources and latency

A `coverage gaps` record should capture:

~~~yaml
# Example governance metadata; not native Alibaba Cloud configuration.
scope: commerce-production
snapshot_at: "2026-11-29T06:00:00Z"
sources:
  - name: resource-center
    state: healthy
    last_success_at: "2026-11-29T05:58:00Z"
  - name: cloud-config
    state: partially_supported
    missing_types: ["example-custom-dependency"]
  - name: arms-tracing
    state: partial
    uncovered_services: ["invoice-worker"]
  - name: account-commerce-legacy
    state: permission_denied
    owner: platform-security
completeness: incomplete
do_not_auto_delete_missing_resources: true
~~~

This is an internal descriptive file used in practice, not a Resource Center/Cloud Config API format. **An incomplete scan must retain the coverage gap warning** and must never treat unobserved resources as "deleted".

## 13. Security, access control, and cost of inventory/CMDB

A centralized inventory can expose VPC layouts, internal endpoints, RAM permissions, application host groups, owners, and sensitive metadata. The dependency map therefore requires protection controls.

1. **Least privilege:** Use RAM roles/STS and read-only permissions for inventory APIs; scope by account, region, and resource type. Separate collectors, metadata editors, deletion approvers, and security viewers.
2. **Sensitive data:** Never store passwords, AccessKeys, connection strings containing credentials, secret values, private keys, or raw request bodies in the graph. Store resource references and links to secret management systems.
3. **Visibility controls:** App teams view their owned service scope, SREs view topology needed for incidents, security inspects exposed paths, and Finance views cost centers. Cross-account access requires approval and auditing.
4. **Source trust:** Trust official resource APIs under authorized permissions; validate JSON schemas, pagination, and rate limits. Never allow an owner-contributed file to overwrite sensitive fields such as actual RAM policies.
5. **CMDB change auditing:** Edits to owner, criticality, relation type, confidence, or "safe to delete" decisions require audit history and appropriate approval.
6. **Retention:** Retain node/edge history long enough for change investigations, while setting TTLs on raw telemetry/traces containing personal data or unnecessary payload details.
7. **Collection costs:** Resource Center/Cloud Config/ARMS, API calls, SLS, graph stores, snapshots, and sync tooling each have different pricing models. Estimate ingestion volume and storage retention beforehand.
8. **Load limits:** Full scans need pagination, concurrency/rate limits, exponential backoff, and bounded retries; avoid self-inflicted API throttling or inflated observability costs.
9. **Prevent accidental impact:** Run inventory pipelines in **read-only** mode; resource delete/modify operations must pass through separate change workflows rather than attaching direct delete buttons to graph viewers.
10. **CMDB outage resilience:** If the graph store goes down, responders must still be able to query Resource Center/Cloud Config/ActionTrail consoles; maintain data backups and recent exports instead of relying solely on the CMDB during incidents.

## 14. Phased inventory rollout roadmap for an engineering team

You do not need to buy or deploy a graph database on day one. A phased, verifiable plan works well:

| Phase | Scope | Output | Verification gate |
| --- | --- | --- | --- |
| **1. Scope & ownership** | Accounts/regions, tier-1 services, owners, tag standards | Scope list and service catalog | No critical account omitted |
| **2. Resource discovery** | Resource Center, Cloud Config, read-only APIs | Normalized inventory snapshot | Accurate IDs, tags/owners populated, freshness tracked |
| **3. Cloud relationships** | VPC/vSwitch/ECS/ACK/ALB/RDS/OSS | Evidence-backed infrastructure edges | Relationships match source console/APIs |
| **4. Application dependencies** | ARMS tracing, GitOps/IaC, owner reviews | `CALLS`/`READS`/`WRITES`/`IMPLEMENTS` edges | Order placement and reporting paths verified |
| **5. Change & incident integration** | ActionTrail, change tickets, alerts | Impact preview and incident context | DB/SG change drills identify true business impact |
| **6. Continuous governance** | Scan schedules, tag policies, quality dashboard | SLAs for freshness, ownership, and edge coverage | Zero deletion false positives from missing sources |

Within each phase, **prioritize critical services first**, then expand. An accurate graph covering checkout, payments, and databases is far more valuable than a pretty diagram spanning the entire cloud with edges guessed from resource names.

## 15. Hands-on exercise: inventory and dependency map for orders-api

**Prompt:** In an Alibaba Cloud sandbox account or with simulated datasets, build an inventory for a system containing a VPC, vSwitches, Security Group, ACK/ECS, ALB, RDS, and OSS. Add a Java service `orders-api` and a business flow "Place order". If cloud access is unavailable, use sample JSON, diagrams, and simulated data, clearly noting which steps could not be verified on the live platform.

### 15.1. Preparation

1. Define scope `environment=staging`, one account, and one region; record the snapshot timestamp.
2. List components: VPC, 2 vSwitches, Security Group, 1 ALB, ACK cluster and Deployment, RDS, OSS bucket, 1 business service, and 1 owning team.
3. Define 8–10 required node fields and 6–8 edge fields: identity, relation type, source, last seen, confidence, owner.
4. State network and application assumptions; separate "observed in cloud" from "declared by owner".

### 15.2. Execution

**Step A — Collect the list.** Open Resource Center, search by account/region/resource type, and export results; check Cloud Config Global Resources if enabled. Flag unsupported or unfound resource types. For simulated data, create a CSV/JSON containing 10–20 nodes with source and timestamp.

**Step B — Assign owners and tags.** Reconcile `environment`, `application`, `owner_team`, and `cost_center`; intentionally seed two resources missing owner tags and one resource with conflicting owners to test the triage workflow.

**Step C — Create infrastructure edges.** From Resource Center/Cloud Config Related Resources or service APIs, link vSwitch→VPC, workload→cluster, and ALB→backend per confirmed configuration. Record `source` and `confidence`.

**Step D — Create application edges.** Use ARMS Application Topology/traces or application docs to connect `orders-api`→RDS/OSS/message queue; mark `declared` if live traffic has not been observed.

**Step E — Draw the dependency map.** Use Mermaid or a team-chosen graph tool. Distinguish "calls/depends on" arrows from "runs on/owned by" via relation types; ensure clicking or inspecting node IDs resolves back to the inventory.

**Step F — Assess a change.** Simulate updating the database Security Group or replacing the RDS instance. Traverse **reverse dependencies** from the target resource to `orders-api` and "Place order", listing teams to notify, tests to run, and the rollback plan.

**Step G — Check drift.** Simulate an out-of-IaC route/SG rule change; compare Cloud Config timeline or before/after JSON snapshots, list affected edges, and reconcile the source of truth after review.

**Step H — Check quality.** Remove one source from the input dataset to simulate a permission error and run sync; verify the pipeline reports `incomplete` and **does not** mark live resources as deleted.

**Step I — Cost/lifecycle.** Add an "apparently unused" EIP/disk; analyze dependencies and ownership before proposing cleanup. Never delete live resources without approval.

### 15.3. Test matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Two resources share the same name across two accounts | Two distinct asset keys |
| T02 | Resource is renamed while ID stays unchanged | No duplicate node created |
| T03 | Resource is replaced and physical ID changes | New node created with historical `REPLACED_BY` edge |
| T04 | A vSwitch attaches to a VPC | Properly directed infrastructure edge with evidence |
| T05 | orders-api calls RDS | `DEPENDS_ON` edge; reverse traversal reaches business service |
| T06 | ARMS sees zero traffic for one hour | Edge is not deleted without verification |
| T07 | Resource missing owner/cost center | Owner assignment task created; not auto-marked unused |
| T08 | API scan misses one region due to permissions | Scan marked incomplete; resources not retired |
| T09 | RDS changes | Impact list includes orders-api and "Place order" |
| T10 | Resource outside Cloud Config scope | Coverage gap recorded; not reported as drift-free |
| T11 | Security Group changes | Linked to ActionTrail/change ticket and smoke tests |
| T12 | Cleanup candidate resource | Owner approval and backup/retention checks before deletion |

### 15.4. Acceptance criteria

- At least **10 resource/CI nodes** and **8 typed edges**, each record carrying ID, account/region/scope, source, and observation timestamp.
- Zero active nodes with duplicate keys; identical names across accounts remain properly separated.
- Owner, service tier, and business capability defined for the "Place order" path; missing fields and accountable owners explicitly documented.
- Dependency map shows infrastructure, runtime, and business layers with clear dependency direction and reverse impact.
- Two impact queries executed: changing RDS and changing Security Group, with appropriate verification checks and rollback plans.
- At least one **coverage gap** and one **stale edge** detected without causing accidental deletion.
- Quality report covers freshness, ownership coverage, edges with evidence, and scan status.
- Resource cleanup plan includes business owner approval, retention verification, and cost estimate.

## 16. Common pitfalls

1. **Using resource name as unique ID:** Duplicate names across accounts/regions cause overwrites.
2. **Exporting a list only once:** After a few autoscaling events or rollouts, the inventory goes stale.
3. **Treating Resource Center as a complete business map:** Application and consumer relationships remain unverified.
4. **Inferring dependencies from tags or shared VPCs:** Produces false edges and inaccurate impact assessments.
5. **Using ephemeral Pods as long-term owning CIs:** Pods churn continuously; map them to logical workloads/services.
6. **Ignoring unpermitted accounts/regions:** Dashboards report "full inventory" while missing entire scopes.
7. **Deleting nodes on the first miss:** APIs can time out, lack permissions, or lag behind sync.
8. **Omitting source/timestamp on edges:** Makes it impossible to know who verified them or if they remain valid.
9. **Treating missing traces as zero dependency:** Uninstrumented or low-traffic paths may not appear.
10. **Equating `MANAGED_BY` with `DEPENDS_ON`:** IaC ownership is not a runtime request path.
11. **Ignoring read vs. write risk:** A write-critical dependency differs sharply from a cache with fallback.
12. **Failing to model shared dependencies:** Changes to VPC, shared RDS, NAT, or central auth can hit multiple services.
13. **Assuming Cloud Config stores history prior to enablement:** Resource timelines have scope and time boundaries.
14. **Auto-deleting "zero-edge resources":** They may be backups, DR capacity, batch jobs, or blind spots.
15. **Storing secrets in the CMDB:** Unnecessarily expands the security blast radius.
16. **Checking only technical impact and ignoring business impact:** Leaves teams blind to affected customers and owners.
17. **Not recording replaced/deleted resource history:** Prevents pre/post-change investigation.
18. **Lacking an owner review workflow:** Data continuously conflicts across tags, IaC, and operators.

## 17. Alibaba Cloud reference documentation

The pages below describe features as of the time of writing; verify edition, permissions, region, and supported resource types in your target account:

- [Resource Center — Overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview): cross-product/region/account resource search and basic metadata.
- [Resource Center — Search resources](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/search-for-resources-3): exporting and filtering resources within an account.
- [Resource Center — Enable cross-account resource search](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/enable-cross-account-resource-search): permissions and service-linked roles across multiple accounts.
- [Resource Center — View related resources](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/view-related-resources): viewing links for supported resource types.
- [Resource Directory — Overview](https://www.alibabacloud.com/help/en/resource-management/resource-directory/product-overview/resource-directory-overview): account/folder structure and centralized governance.
- [Resource Management — Tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview): standardizing tags, cost allocation, and enforcement.
- [Cloud Config — Global resources](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-overview): cross-region inventory within monitoring scope.
- [Cloud Config — View associated resources](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-resources-that-are-associated-with-a-resource): viewing relationships and associated resources.
- [Cloud Config — View configuration change history](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource): configuration and relationship changes, polling interval limits.
- [Cloud Config — Configuration history sample](https://www.alibabacloud.com/help/en/cloud-config/latest/resource-snapshots-examples-of-resource-change-logs): structure of `relationship`/`relationshipDiff`/`configurationDiff`.
- [ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): auditing management operations, event history, and trails.
- [ARMS — Application topology](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-topology): call graphs across instrumented services, latency, and errors.
- [ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/): application dependencies, databases, message queues, and traces.
- [Resource Center — API overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/developer-reference/api-resourcecenter-2022-12-01-overview): SDK/API options for automating discovery.
