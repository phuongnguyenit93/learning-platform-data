# Distinguishing the Catalog from a CMDB and Live Operational State Sources

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles and scopes of a **software catalog**, a **Configuration Management Database (CMDB)**, and **live operational state systems** in an organization.
2. Distinguish **logical software entities**, **configuration items (CIs)**, **deployment targets**, and **time-series observed data**, avoiding conflating them during integration.
3. Select authoritative systems for each information type, such as owner, source code, business criticality, deployment state, configuration, and runtime health.
4. Design links across the catalog, CMDB, CI/CD, GitOps, Kubernetes, cloud inventory, and observability with clear identifiers, provenance, permissions, and freshness.
5. Use the right data source when developing services, handling incidents, assessing change impact, managing assets, and deploying via Internal Developer Platform (IDP) golden paths.
6. Set guardrails and metrics for data quality, discoverability, and developer effectiveness.

## 1. Why Does an Organization Have Multiple Places Holding Info About the Same Service?

Suppose the Checkout team operates **checkout-api**. When changing an API, a developer needs the repository, API contract, and owning team. During an incident, an SRE needs workload status, logs, traces, metrics, and runbooks. When preparing a change affecting a critical service, service management may need the CI code, criticality tier, dependencies, approvers, and change records.

This information typically comes from different systems:

- **Software catalog** describes `checkout-api` as a Component in the Commerce system owned by the Checkout team, which APIs it provides, what it depends on, and links to Git and docs.
- **CMDB** manages enterprise-scoped configuration items (CIs) and relationships involving services, applications, servers, resources, vendors, change workflows, or configuration control per organizational models.
- **Operational systems** such as Kubernetes, GitOps, cloud controllers, CI/CD, and observability reflect desired configurations, live workloads, versions, sync state, health, and metrics over specific intervals.

All three may contain the same name `checkout-api`, yet **the questions they are responsible for answering differ**. Treating them as interchangeable tables that freely overwrite one another yields a portal that looks consistent while actually being semantically wrong.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as an **internal product** so developers can self-create services, provision resources, deploy via golden paths, and use the service catalog, templates, self-service APIs, and guardrails. The IDP should give users a convenient entry point while preserving the provenance and execution authority of specialized systems.

## 2. Three Systems: Purpose, Data Units, and Cadence of Change

| Aspect | Software Catalog | CMDB | Live Operational State Systems |
|---|---|---|---|
| **Primary question** | "What components exist, what do they do, who owns them, and where to learn/act?" | "Which CIs must be governed, and what are their relationships and change impacts?" | "What objects are running, and what is the system observing right now?" |
| **Common objects** | Component, API, Resource, System, Group, Template | Business service, application service, software/hardware CIs, cloud resources, CMDB relations | Deployments, Pods, VMs, jobs, GitOps apps, images, metrics, logs, traces, alerts |
| **Focus** | Discovery, ownership, self-service, developer-facing information | Configuration control, asset/relationship management, changes, ITSM workflows | Operational control and visibility, diagnostics, state evaluation |
| **Update sources** | Git descriptors, catalog API/providers, data integrations | Configuration management processes, discovery, asset systems, ITSM links, integrations | Controllers, agents, runtime APIs, CI/CD, telemetry, releases |
| **Rate of change** | Usually tied to service lifecycle, ownership, and documentation | Varies by CI class; slow to continuous with automated discovery | Seconds to minutes; depends on source type and telemetry lag |
| **Typical actions** | Find owner, repo, API, template, dashboard, and run authorized workflows | View CIs, relations, assess change impact, process configuration requests | Query logs/traces, check desired/observed state, deploy or rollback via controller |
| **Limits if used alone** | May lack live runtime health or complete asset governance data | May poorly serve developer workflows or code links; depends on rollout scope | Cannot easily replace business context, long-term accountability, and org-wide maps |

This is a **typical functional distinction**, not an absolute wall. Modern CMDBs can receive automated near-real-time discovery; software catalogs can use plugins to show deployments; observability platforms can offer service maps and owners. When features overlap, **assign authoritative sources per field and use case** rather than declaring one system "master of all data."

### 2.1. "Software Catalog" and "Service Catalog" Can Also Differ

In an IDP, **software catalog** usually means the directory of software components and relationships, such as `checkout-api`, `checkout-public-api`, and `orders-db`.

In ITSM, **service catalog** usually describes services or requestable offerings for org users; in an IDP, the **self-service** catalog includes templates to create services, provision databases, spin up environments, or open access requests.

Therefore, the word "catalog" alone is ambiguous. When designing a portal, separate **existing entities** from **requestable products/workflows**.

## 3. Distinguishing Four Object Layers via a Checkout Example

A system can be viewed across multiple layers:

~~~mermaid
flowchart LR
    B["Business service: Order Placement"] -->|supported by| S["Application service / CI: Checkout"]
    S -->|maps to| C["Catalog Component: checkout-api"]
    C -->|provides| A["API: checkout-public-api"]
    C -->|logically depends on| R["Resource: orders-db"]
    C -->|deployed as| D["Deployment: checkout-api-prod"]
    D -->|runs on| K["Kubernetes / cloud target"]
    D -->|observed by| O["Metrics / Logs / Traces"]
~~~

This diagram illustrates one possible scenario. In reality, a business service can encompass multiple application services; an application service can map to multiple Components; a Component can have multiple deployments; and a target can host many workloads. Edges like "maps to" and "supported by" need clear internal definitions.

| Layer | Example | Must Answer |
|---|---|---|
| **Business capability** | Order Placement service | Which business operations are impacted if checkout fails? |
| **CI in CMDB** | Application service Checkout, server or DB CI | Which unit falls under configuration and change management? |
| **Logical unit in software catalog** | Component `checkout-api`, API `checkout-public-api` | Where are the code and contracts, who owns them, and what logical relations exist? |
| **Runtime object** | Deployment, Pod, Argo CD Application, DB instance | Which version is desired/running, and is health data fresh? |

### 3.1. Identifiers Are Not One-to-One

For example, `checkout-api` has one canonical catalog reference, yet:

- Its source code lives in a **monorepo** alongside multiple services.
- It has **two regional production deployments** and one staging deployment.
- Both `checkout-api` and `order-worker` might be mapped by the CMDB into one larger `Checkout` application service.
- `orders-db` is a **logical Resource**, whereas the CMDB might also track database CIs, cluster CIs, or underlying hosts.

Integration designs must accommodate **one-to-many or many-to-many** relationships with matching mapping rules. Do not force "one repo = one Component = one CI = one Deployment = one Pod."

### 3.2. Not Every Observable Object Needs to Be a CI

An ephemeral Pod spawned and terminated by autoscaling is rarely worth tracking as an independent CI in a CMDB. Depending on policy and tooling, organizations can manage workloads, clusters, or application services at a durable granularity and let runtime tools supply instance details.

Conversely, critical infrastructure assets may need to be CIs even when they have no Git source code and are not developed as a Component.

## 4. Comparison by Usage Scenario

| User / Scenario | Question | Right Entry Point | Follow-On Sources to Open |
|---|---|---|---|
| Developer adding a feature | "Which repo holds Checkout API, and who reviews?" | Software catalog | SCM, API docs, pipeline |
| New developer | "Which service handles the shopping cart?" | Software catalog/search | Overview, system graph, docs |
| On-call SRE | "Which region of Checkout is failing?" | Catalog to navigate or ops portal | Tracing, metrics, logs, Kubernetes, controller |
| Release engineer | "What revision is production running?" | Deployment tab in IDP | GitOps/controller or verified runtime |
| Change manager | "Which business services does changing this DB affect?" | CMDB and verified dependency graph | Catalog, inventory, API registry, telemetry |
| Asset administrator | "Which servers/CIs are in maintenance scope?" | CMDB or asset system | Cloud/infrastructure inventory |
| Platform engineer | "Which services lack an owner or runbook?" | Catalog quality/scorecard | Directory, docs, CMDB if applicable |
| Developer provisioning DB | "Which database tiers am I allowed to create?" | IDP self-service catalog | Provisioning API, policy/quota, IaC |

**A single entry point does not mean one system holds the most accurate data for everything.** The IDP can route users to the right tool via links or plugins while displaying the source and timestamp of any aggregated data.

## 5. Concepts to Keep Separate During Integration

### 5.1. Declared, Desired, Observed, and Recorded

- **Declared:** intentional info set by the owner, e.g., `checkout-api` belongs to system Commerce, provides the checkout API, and depends on `orders-db`.
- **Desired:** target state sought by a control system, e.g., GitOps targets image digest A in production.
- **Observed:** state seen by a controller/agent at observation time, e.g., available replicas or image digest B.
- **Recorded:** log of an event/workflow, e.g., CI/CD logs a successful deploy job or CMDB logs an approved change history.

These carry different meanings. **A succeeded deploy job does not prove the workload is currently Healthy.** **The latest Git HEAD does not prove production deployed that commit.** **A registered CI in the CMDB does not prove the asset is currently running.**

### 5.2. Lifecycle Differs from Runtime Health

| Field | Example Values | Meaning |
|---|---|---|
| Catalog lifecycle | `production`, `experimental`, `deprecated` | Component management stage |
| CMDB CI lifecycle | `planned`, `in-use`, `retired` per org model | CI/asset management stage |
| Deployment environment | `dev`, `staging`, `production` | Deployment context |
| GitOps sync | `Synced`, `OutOfSync`, `Unknown` | Alignment between desired and observed per controller |
| Runtime health | `Healthy`, `Degraded`, `Unhealthy`, `Unknown` | Status measured by a tool at a point in time |
| Incident state | `Open`, `Mitigated`, `Resolved` | Incident handling lifecycle |

These value sets are **illustrative only**; systems use different enums. Never create a generic "status" field across all layers and display it as though all values mean the same thing.

### 5.3. Relationships Differ Even When Drawn as Lines

`Component dependsOn Resource` is a logical software dependency. `Business Service supportedBy Application Service` expresses business impact. `Deployment runsOn Cluster` expresses operational placement. `CI connectedTo CI` in a CMDB carries semantics specific to its class or configuration model.

When linking graphs, **preserve every edge's type, direction, and provenance**. Never collapse every edge into `dependsOn`; doing so will produce severely misleading blast-radius queries.

## 6. Authoritative Source per Data Field

Sustainable integration starts with a **data ownership matrix**: who owns each field, which tool may write it, and where data is read-only or linked.

| Information | Candidate Authoritative Source | Display in Catalog | Additional Checks |
|---|---|---|---|
| Component name and description | Owner-reviewed descriptor in Git | Indexed record/fields | Repo and schema validation |
| Repository URL, default branch | SCM provider | Link to source code | Repo ID, rename/redirect |
| Component owner | Service ownership workflow + descriptor | Group reference | Directory confirms group active |
| Group name/membership | Identity provider/directory | Group entity or link | Privacy rules on personal data |
| Business service, service tier | CMDB/ITSM if org-mandated | Reference and summary fields | Business owner approval |
| CI ID, CI class, managed asset | CMDB/asset system | CI reference or link | Verified mapping |
| API contract | OpenAPI/AsyncAPI/API registry | API entity and links | Version/compatibility |
| Declared resources | IaC/provisioning | Resource relation or link | Inventory cross-check |
| Desired deployment revision | GitOps/deployment definition | Desired state + source | Controller/application ID |
| Observed revision/replicas | Deployment controller/runtime | Observed state + timestamp | Target/namespace mapping |
| Metrics, errors, latency | Observability | Sourced summary or link | Time window, sampling, SLO |
| Current on-call | Incident/on-call system | Timestamped on-call contact | Do not equate with service owner |
| Change/incident record | ITSM or incident platform | Link to record | Viewer permissions |

For example, the CMDB may be authoritative for a service's **business criticality**. The catalog can display this tier, yet the service owner may not have authority to alter business criticality solely via a descriptor PR. Conversely, a Component's technical description and API contract are best maintained in the repository, without needing manual re-entry into the CMDB.

### 6.1. Reconciling Sources When Two Systems Differ

Suppose the CMDB records the owner of application service `Checkout` as **commerce-operations**, while the software catalog records the owner of Component `checkout-api` as **checkout-team**. This can be a completely valid distinction:

- `commerce-operations` holds overall accountability for the application service and business change management.
- `checkout-team` owns the source code and technical operations of `checkout-api`.

Verify **which object's owner and under which accountability definition** before treating a difference as a conflict. If two records genuinely claim the same ownership type with different values, resolve via authoritative source, evidence, and confirmation workflow.

### 6.2. Absence in One Source Does Not Mean Non-Existence

If the CMDB has no CI for `checkout-api`, it may be because the CMDB only tracks high-level application services. When the catalog sees no Pods, the integration may lack cluster read permissions. When tracing shows no API calls, sampling or lack of traffic during the window may explain it.

Display **not mapped, unavailable, not observed, unknown** accurately. Never convert missing data into a claim that the object disappeared.

## 7. Designing Links Between the Catalog and CMDB

Three common integration patterns:

1. **Links / federated navigation:** the catalog holds the CI reference and a link to the CMDB record, fetching selected fields on demand. Easy to implement and keeps ownership in the source system.
2. **Selective synchronization:** a provider ingests selected CIs/relationships useful for search or graphing. Requires canonical ID mapping, versioning, and deduplication rules.
3. **Controlled unified model:** a shared data layer joins Components, CIs, business services, deployments, and resources; suited to complex impact analysis but incurs schema governance, operational, and security costs.

Avoid unrestricted bidirectional syncing, because editing a field in both systems can trigger **update loops** and overwrite changes. Define explicit field-level write direction, conflict rules, and where edits must happen.

### 7.1. Reference Mapping Table

| Canonical Catalog Ref | External System | External ID | Mapping Kind |
|---|---|---|---|
| `component:default/checkout-api` | SCM | `repository-415` + `services/checkout` | Component source code |
| `component:default/checkout-api` | CMDB | `ci-application-883` | Component contributes to application service/CI |
| `component:default/checkout-api` | GitOps | `app:prod-region-a/checkout` | Production region A deployment |
| `component:default/checkout-api` | GitOps | `app:prod-region-b/checkout` | Production region B deployment |
| `resource:default/orders-db` | CMDB | `ci-database-271` | Logical resource mapped to database CI |

IDs are **placeholder examples**. This table is not necessarily one-to-one. Store the **namespace/provider/tenant** of external IDs so different systems do not collide on identical IDs.

### 7.2. Mapping Semantics Matter More Than Name Matching

If one CMDB CI represents the entire Checkout application comprising `checkout-api` and `pricing-worker`, never auto-merge the two Components because they reference the same CI. That is a **many-Components-contribute-to-one-application-service** relation, not proof that the two Components are identical.

When a repo renames, the catalog Component can keep its ref. When a CMDB application service changes CI IDs during migration, update the mapping and keep audit/aliases if supported. Handle inbound/outbound references so historical lookup stays intact.

### 7.3. Choosing Useful Granularity

CMDBs sometimes track service-level CIs alongside infrastructure like clusters, VMs, and databases; catalogs usually prioritize Components, APIs, and Resources with development owners and roles. A guiding rule:

> Model an entity when the organization needs to search for it, contact its owner, enforce policies on it, analyze its impact, or manage its lifecycle independently.

Do not turn every Pod or log event into a catalog entity. When ultra-fine runtime detail is needed, the portal should query the specialized tool.

## 8. Designing Links to Live Operational State Sources

### 8.1. State Does Not Come from One Single Tool

- **GitOps controllers** supply desired revisions, sync status, and controller-defined health.
- **Kubernetes** supplies workloads, replicas, conditions, and instance details via the API server.
- **CI/CD** logs builds, tests, deploy jobs, and releases.
- **Cloud service APIs** reflect provider-managed resource states.
- **Observability** supplies metrics, logs, traces, SLOs, and time-windowed alerts.
- **Incident platforms** record incident timelines and responder actions.

These sources can return seemingly inconsistent views because they **measure different events/attributes**, not necessarily due to sync bugs. For example, GitOps reports `Synced` while HTTP error rates climb; that means deployed manifests match desired config, not that end users are error-free.

### 8.2. Separating Snapshots from Live Data

A portal often displays the latest cached record updated by polling or events. That data **is no longer strictly "live"** once copied. Show:

- **observedAt:** when the source observed the state.
- **syncedAt:** when the record reached the catalog.
- **source:** which controller/cluster/datasource reported it.
- **target:** which environment, cluster, namespace, application ID, or region.
- **quality:** whether within freshness budget, stale, or unknown.

For active incidents, provide links to **live runtime views** or query the source when users are authorized and need fine-grained detail.

### 8.3. Deployment Display Table Model

| Environment | Target | Desired Revision | Observed Revision | Sync | Health | Last Observed |
|---|---|---|---|---|---|---|
| staging | `cluster-stg/commerce` | `a1b2c3` | `a1b2c3` | Synced | Healthy | 08:00 UTC |
| production | `prod-a/commerce` | `a1b2c3` | `9f8e7d` | OutOfSync | Healthy | 08:00 UTC |
| production | `prod-b/commerce` | `a1b2c3` | unknown | Unknown | Unknown | 06:00 UTC |

**This table illustrates a snapshot**, not live status when a reader opens the lesson. Once data expires, the portal must mark it Stale/Unknown per policy even if the last record was Healthy. Never collapse production into one "OK" badge when regions differ in health or revision.

### 8.4. "Observed" Has Evidentiary Limits

Tracing can be sampled, logs can lag ingestion, metrics aggregate over windows, and health checks only probe partial behavior. A service with Ready Pods can still return user errors due to downstream failures or bad data.

Therefore, the catalog should support **triangulation**: linking desired/observed revisions, health, golden signals, traces, logs, and incident context. Never rely on one signal alone to assert overall service health.

## 9. Integration Architecture: "Unified Entry Point, Clear Data Provenance"

An architectural pattern:

~~~mermaid
flowchart LR
    G["Git / API specs / Group directory"] --> I["Catalog ingestion & normalization"]
    M["CMDB / ITSM CI relationships"] --> MAP["Verified mapping & selected fields"]
    I --> C["Software catalog entities & graph"]
    MAP --> C
    C --> S["Search / Portal / Self-service"]
    D["CI/CD / GitOps / Cloud / Kubernetes"] --> A["Deployment integration"]
    O["Metrics / Logs / Traces / On-call"] --> A
    A --> S
    S -->|Open authoritative source| M
    S -->|Open live state| D
    S -->|Open investigation| O
~~~

Arrows illustrate **data/navigation flows**, not a requirement that every tool proxy calls through the catalog. Some info is persisted in a controlled way; some is fetched on demand; some is simply linked. Real designs must balance latency, source load, authorization, API quotas, and retention policies.

### 9.1. Separating Three Data Tiers

**Relatively stable info:** canonical ID, owner, system, description, repo. Can be synced and indexed for search, remaining readable during source outages with appropriate warnings.

**Governed relationships/CIs:** business criticality, application service mappings, policies, CI classes. Selectively synced or linked to the CMDB; requires authoritative sources and reviews.

**Dynamic info:** deployment status, active incidents, latency, error rates, replicas. Requires timestamps and freshness thresholds; can be fetched on demand to avoid misleading users with caches.

### 9.2. Read-Through vs. Scheduled Sync

| Pattern | Best For | Controls Needed |
|---|---|---|
| **Direct link** | Deep tools, sensitive data, or low lookup frequency | Access rights, valid URLs, smooth context switching |
| **Cached snapshot** | Directories, search, overviews, lag-tolerant analysis | Provenance, `lastSyncedAt`, stale policies, refresh |
| **Query-on-demand** | High-freshness health/revisions, low traffic, or expensive to cache | Timeouts, rate limits, source auth, graceful degradation |
| **Event + reconcile** | Git changes, CI/CD events, CMDB updates, discovery | Idempotency, lost/duplicate/out-of-order events, full snapshot checks |

A portal can blend patterns. For instance: description and owner from catalog cache; business criticality synced from CMDB; deployment table from a plugin querying GitOps with timestamps; logs/traces opened in the observability tool.

## 10. Example Component Representation in a Software Catalog

The snippet below uses the **Backstage** entity model. URLs and team names are placeholders; configure matching ingestion/plugins before use.

~~~yaml
# catalog-info.yaml - logical Component example
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Accepts shopping carts, validates, and creates orders
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
    example.org/cmdb-ci-id: ci-application-883
  links:
    - url: https://example.org/docs/checkout-api
      title: checkout-api Documentation
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
    - url: https://example.org/cmdb/ci-application-883
      title: Related CMDB Record
    - url: https://example.org/deployments/checkout-api
      title: Live Deployment Page
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

**Explanation:**

- **Component `checkout-api`** is the logical software entity. It does not equal a single CI or a Deployment.
- **`spec.owner`** points to a Group; a directory and ownership confirmation process are needed to ensure the group is real and accountable.
- **`github.com/project-slug`** is a common GitHub integration annotation, while **`example.org/cmdb-ci-id`** is an **illustrative custom annotation**, not a built-in Backstage/CMDB standard.
- **`metadata.links`** navigates to the CMDB and runtime tools. Links do not sync CIs or verify deployment states on their own.
- **`spec.lifecycle: production`** reflects the Component's lifecycle stage, not whether production is currently Healthy.
- Refs to APIs and Resources are declared relationships; targets must exist or be created by providers, with data sources validated.

### 10.1. Example CMDB Mapping Contract

If an internal integration service is needed, a mapping record might look like:

~~~json
{
  "catalogRef": "component:default/checkout-api",
  "cmdbLink": {
    "sourceSystem": "enterprise-cmdb",
    "tenant": "internal",
    "ciId": "ci-application-883",
    "ciClass": "application-service",
    "relationshipType": "contributes-to"
  },
  "verifiedBy": "group:default/platform-integration",
  "verifiedAt": "2026-12-01T08:00:00Z",
  "lastSyncedAt": "2026-12-01T08:05:00Z"
}
~~~

**This is an illustrative JSON contract defined by a platform team**, not a standard CMDB, Backstage, or vendor API. Store composite foreign keys (`provider/tenant/CI ID`), relationship types, and verification sources. If a CI class changes, mapping logic must recheck before keeping the link's meaning intact.

### 10.2. Example Runtime State Contract

~~~json
{
  "catalogRef": "component:default/checkout-api",
  "runtimeObservations": [
    {
      "environment": "production",
      "target": "prod-region-a/commerce",
      "controller": "gitops-controller",
      "applicationId": "checkout-api-prod-a",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-9f8e7d",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "observedAt": "2026-12-01T08:00:00Z",
      "syncedAt": "2026-12-01T08:00:20Z",
      "sourceUrl": "https://example.org/deployments/prod-a/checkout-api"
    }
  ]
}
~~~

This contract is likewise a **custom example**, not a default API. The state is a snapshot for **production region A**; it cannot be extrapolated to all of production or later timestamps. The UI must show timestamps and enforce stale policies.

## 11. An Incident Case: Triangulating Three Sources to Decide

**Scenario:** An SRE is alerted to rising checkout error rates at 10:15 UTC. The portal shows `checkout-api` owned by `Checkout Team`, the CMDB lists application service `Checkout` under `Commerce Operations`, and the deployment table from a 09:55 UTC sync reads `Healthy`.

### Step 1. Locate the Right Component in the Catalog

Search "order placement" or `checkout-api` to open the **canonical Component ref**, checking description, runbook, owner, and relationships to `pricing-api` and `orders-db`. The catalog identifies the right system and technical contacts.

### Step 2. Open Current Timestamped Runtime State

A `Healthy` record from 09:55 UTC is insufficient evidence for a 10:15 UTC incident. The SRE opens the deployment controller, metrics, logs/traces, and alerts:

- Compare desired revision, observed revision, rollouts, and replicas.
- Inspect error rate, latency, traffic, and saturation for the **specific region and time window**.
- Verify declared and observed dependencies at the relevant time.
- Use live runtime data to decide whether to investigate pricing, database, a deployment, or another cause.

### Step 3. Check the CMDB for Business Blast Radius

Via the verified CI link, the responder checks which business services the `Checkout` application service supports, governance dependencies, and who must be notified under incident/change protocols. Business impact supplements the software graph, but never replaces metrics for determining live health.

### Step 4. Execute and Record Actions in the Right Place

If a rollback is needed, authorized users act through CI/CD/GitOps or an org-approved deployment mechanism. To open incident/change records, use ITSM or the incident platform. The catalog is the **navigation and context hub**; action policies and audits live in authoritative execution systems.

**Expected outcome:** Users know which source to open when, never mistaking stale catalog or CMDB records for live runtime health.

## 12. A Change Case: Assessing Impact Before Modifying a Resource

**Scenario:** The database team plans to upgrade `orders-db` in production. The change may impact `checkout-api` and other components.

A coordinated workflow:

1. **CMDB/ITSM:** check the database CI, criticality tier, affected business services, maintenance windows, and applicable change-management process.
2. **Software catalog:** find Components declaring `dependsOn orders-db`, APIs those Components provide, owners, and compatibility docs.
3. **Inventory and telemetry:** verify which workloads are **actually accessing** the database in the target environment; spot undeclared dependencies or rare batch jobs.
4. **Owner review:** impacted teams confirm impact scope, migration strategy, backups/rollbacks, and needed tests.
5. **Execution:** run via policy-enforced database/automation tooling, monitoring post-change behavior.
6. **Sync:** update CI records if needed, adjust catalog resources/dependencies if architecture changed, and log operational outcomes.

The catalog identifies **design-time dependency candidates**. The CMDB provides **configuration management and business context**. Runtime verifies **live status and actual usage**. No single source alone justifies claiming zero risk.

### Risk of Incorrectly Merging Graphs

If the CMDB records **Application Service Checkout → Database CI**, while the catalog records **Component `checkout-api` → Resource `orders-db`**, the system must not blindly convert every application-service relation into a runtime `dependsOn`. A change-management relation can be broader than direct database calls. Preserve **direction, type, source, environment scope, and verification state** on every edge.

## 13. Freshness Policies: When Is Information Trustworthy Enough to View or Act On?

Avoid applying a single expiration limit across all data.

| Data | Characteristics | Example Usage Rule |
|---|---|---|
| Component description | Changes rarely, needs accurate semantics | Owner review on functional changes and periodically |
| Owner group active | Depends on org changes | Directory sync; alert on invalid refs |
| Business criticality / CI mapping | Governed by CMDB/ITSM workflows | Sync per data SLA; cross-check on change assessment |
| Repository link | Subject to renames, transfers, permission shifts | SCM sync and link checks |
| Declared dependencies | Can drift when architecture evolves | Review alongside PRs/ADRs; cross-check IaC/telemetry |
| Desired/observed revision | Changes per deployment | Display controller source, timestamp, and environment |
| Runtime health/metrics | Fluctuates rapidly | Use only within tight freshness bounds; show Unknown if stale |
| Incident/change status | Evolves with workflow | Link ITSM/incident source; show latest timestamp |

Suppose runtime policy requires health updates within 5 minutes. A record with **`observedAt` 30 minutes ago** must be flagged **STALE** and never presented as live confirmation of `Healthy`, even if its last recorded value was `Healthy`.

~~~text
age = now - observedAt
if dataSourceUnavailable:
    display = "Unknown — source unreachable"
else if age > freshnessLimit:
    display = "Stale — last observed: observedAt"
else:
    display = "Source-reported status at observedAt"
~~~

This is conceptual pseudocode; real implementations must account for timezones, clock skew, ingest failures, status types, and controller cadences. Never automatically mark `Unhealthy` solely because a connector dropped: **stale means missing current data, not proof the system is failing**.

### 13.1. Freshness Differs from Accuracy

A CMDB can sync every minute while a CI mapping remains wrong because it was misassigned at origin. Architecture docs may go unedited for long stretches yet stay accurate as verified by the owner. Therefore separate:

- **sourceUpdatedAt / revision:** when the origin changed.
- **syncedAt:** when the copy refreshed.
- **observedAt:** when runtime was observed.
- **verifiedAt:** when a person/process confirmed accuracy.

Never collapse these into one generic `updatedAt` field.

### 13.2. When Sources Are Unavailable

Suppose a CMDB scan returns partial CIs due to pagination bugs, or a cloud connector loses permissions. Never treat missing CIs/workloads as deleted:

1. Log source failure, scan scope, and last successful snapshot timestamp.
2. Retain existing data where appropriate, displaying a stale-source warning.
3. Retry safely with backoff; check credentials/quotas/pagination.
4. Execute retirement only when the source confirms deletion, scans are complete, and dependencies are checked.
5. Route mapping conflicts into a verification queue, especially for production CIs.

## 14. Security, Access Control, and Execution Boundaries

When a portal connects the catalog, CMDB, and runtime, permissions across systems **are not automatically equivalent**.

### 14.1. Data Requiring Restriction

- **Catalog:** service names, owners, APIs, and doc paths can expose internal architecture.
- **CMDB:** assets, network topology, vendor details, criticality tiers, business relations, and change records.
- **Runtime:** clusters, namespaces, endpoints, and log/trace links that may expose sensitive payloads.
- **Directory:** member lists, emails, account info, and user roles.

Classify data prior to ingestion, sync only necessary fields, and enforce access control **in backend APIs, search queries, graphs, facet counts, and plugins**, not just UI hiding. Never put tokens, secrets, private keys, or connection strings into catalog descriptors or mapping records.

### 14.2. Read Access Does Not Grant Change Authority

A user may view the `orders-db` Resource page without having permission to alter the database. They may view a GitOps deployment without permission to rollback. Someone authorized to view a CI may still lack permission to edit CIs or approve changes.

Each execution system must enforce its own IAM/RBAC/ABAC or approval workflow. A "Deploy" button in the IDP is just an entry point; **workflow backends and controllers must verify authorization** at execution time.

### 14.3. Integrations Must Not Create Write Loops

Bidirectional sync without field ownership causes bugs: the catalog pulls business criticality from the CMDB, then pushes the same field back and accidentally overwrites a newer CMDB update. Remedies:

- Publish **per-field ownership** and prefer unidirectional sync wherever possible.
- Use source revisions/ETags or versioning to prevent overwriting newer updates.
- Audit source, actor or service account, and outcomes.
- Require human/workflow review for critical data conflicts.
- Distinguish **read-only projections** from data genuinely owned by the IDP.

## 15. Operating the Integration as an Internal Product

The platform team owns the developer experience, while domain owners retain responsibility for their specialized data.

| Role | Responsibility |
|---|---|
| **Platform team** | Source integrations, canonical mappings, search, portal UX, telemetry, and error-reporting flows |
| **Service owner** | Component descriptions, APIs, docs, design dependencies, and ownership confirmation |
| **CMDB/ITSM owner** | CI model, change workflows, business services, and authoritative CMDB data |
| **SRE/operations** | Runtime observability, deployment mappings, incidents/runbooks, status feedback |
| **Identity/security** | Group identities, access control, data classification, and security policies |
| **Developer** | Consuming info, reporting errors, and proposing metadata fixes via authorized flows |

### 15.1. Connector Operating Contracts

Every integration should have:

1. **Scope:** which tenants, orgs, clusters, CI classes, and fields are read.
2. **Identity map:** how external IDs link to catalog refs, deduplication, and rename rules.
3. **Refresh contract:** webhooks, polling, on-demand cadence.
4. **Freshness contract:** when data turns stale, UI behavior on source failure.
5. **Failure contract:** retries/backoff, rate limits, timeouts, quarantine, alerts.
6. **Security contract:** credentials, caller-scoped auth, retention, audits.
7. **Ownership contract:** who fixes data at which source and who resolves conflicts.

Skipping these contracts produces integrations that demo nicely yet break on repo renames, org restructures, cluster migrations, or vendor outages.

### 15.2. Sensible Rollout Roadmap

1. **Pick supported tasks:** find service/owner, view related CI, check production deployment, analyze change impact.
2. **Define canonical entities and CI mappings:** pilot on one system with a confirmed owner; never assume one-to-one.
3. **Select authoritative sources per field:** SCM, directory, CMDB/ITSM, and runtime/controllers.
4. **Launch catalog entry point:** descriptions, owners, repos, docs, and permissioned CMDB/runtime links.
5. **Add selective sync:** business criticality, CI mappings, and metadata needed for filtering/impact analysis; display provenance.
6. **Connect dynamic state as needed:** deployment table showing environment, target, desired/observed revisions, timestamps, and runtime links.
7. **Embed guardrails in golden paths:** new services register Component, owner, repo, and source mappings post-provisioning; enforce backend auth.
8. **Operationalize:** alert on stale/invalid mappings, owner issues, broken links, and permission errors; offer report/fix flows.
9. **Measure task success and iterate:** verify developers/SREs locate the right places; avoid adding fields that add no value.

## 16. Measuring Effectiveness and Trustworthiness

Measure **data linkage quality** separately from **task-completion experience**.

| Metric | Suggested Measurement | Meaning |
|---|---|---|
| **Catalog-to-CMDB mapping coverage** | In-scope Components needing mapping with verified CI ref / total Components needing mapping | Are systems linked at the needed level? |
| **Mapping accuracy** | Correct mappings per owner review / inspected mappings | Are Components mislinked to CIs? |
| **Owner resolution rate** | Components with valid, confirmed Group / total Components needing owner | Can users reach the right technical contact? |
| **Runtime mapping coverage** | Workloads mapped to right Component / total workloads in independent inventory | Can users jump from catalog to the right deployment? |
| **Freshness by source** | In-scope records meeting freshness policy / total checked records | Is data fresh enough for its purpose? |
| **Broken link/reference rate** | Failed URLs/refs / total checked links/refs | Is navigation trustworthy? |
| **Conflict backlog** | Unverified mapping/field conflicts by age | Is there data quality debt? |
| **Time to find owner/CI/runtime** | Median time from question to opening right source or identifying contact | Does the portal reduce friction? |
| **Incident/change task success** | Share of dependency, business impact, deployment tasks completed accurately | Does the graph serve real work? |
| **Authorization correctness** | Tests covering read access, filters, APIs, and actions | Are metadata leaks or privilege escalations prevented? |

### 16.1. Coverage Example

Suppose an independent inventory and configuration policy identify **80 production Components requiring CMDB mapping**. Of these, **60 Components have verified CI mappings**:

~~~text
CMDB mapping coverage = 60 / 80 × 100% = 75%
~~~

Never compute the denominator solely from already-mapped Components, as that always reads 100% and hides un-onboarded assets. Likewise, do not demand CIs for every experimental Component or library unless CMDB policy requires it.

### 16.2. Coverage Does Not Guarantee Accuracy

If 80/80 mappings exist yet 20 point to the wrong application service, coverage hits 100% while data quality fails. Use owner reviews, source IDs, relationships, and scenario tests to measure **accuracy**, not just populated field counts.

For runtime, regularly synced status can still misrepresent context if a connector accidentally maps production region A as staging. Freshness, accuracy, and environment alignment must be validated independently.

## 17. Hands-On Exercise: Building a Unified Service Page

**Context:** A company has the Commerce system, application service "Checkout" in its CMDB, and three Components: `checkout-api`, `pricing-worker`, and `web-checkout`. The CMDB holds the Checkout application service CI plus database/cluster CIs; the catalog models Components and APIs. `checkout-api` currently has two production deployments across two regions and one staging deployment. CI/CD reports the latest deploy succeeded, yet the controller in region B has not synced the revision and its latest health snapshot is stale.

**Requirements:**

1. Diagram the relationships among business service, application service CI, the three Components, Resource `orders-db`, and the deployments. Highlight edges with distinct semantics.
2. Specify where to look up technical owner, application service owner, repository, API contract, business criticality, desired revision, and observed health.
3. Decide which fields to **sync into the software catalog** vs. **only link or query on demand**. Justify your choices.
4. Design the mapping between `checkout-api` and the Checkout CI in the CMDB when one CI spans multiple Components.
5. Describe what the portal should display if region B has stale health and is `OutOfSync`, while region A is `Healthy`/`Synced`.
6. Explain why "CI/CD deploy job succeeded" is insufficient to report "production Healthy."
7. State guardrails for CI visibility, deploy permissions, and log/trace access.
8. Select at least three data KPIs and two developer experience KPIs for a pilot.

**Suggested Solution:** The catalog owns canonical Components, APIs, owner refs, descriptions, and repo/doc links; the CMDB supplies CI references, application/business services, and policy-governed criticality; GitOps/runtime supplies desired/observed revisions and health per environment, region, and observation time. One Checkout CI can map to both `checkout-api` and `web-checkout` without merging the two Components. Region B must show `OutOfSync` and `Unknown/Stale` individually if health is expired; never display a single "Production Healthy" flag. Metadata visibility and execution permissions must be enforced at APIs and source systems. Measure mapping coverage/accuracy, owner resolution, freshness, time-to-find, and task completion.

## 18. Self-Check Questions

1. Which questions does a software catalog answer better than a configuration-management CMDB?
2. Why can a CMDB hold near-real-time data yet still not fully replace observability/controllers?
3. Do Components, CIs, repositories, and Kubernetes Deployments always map one-to-one? Give a counterexample.
4. Distinguish declared, desired, observed, and recorded using an example deployment.
5. If the catalog marks `lifecycle: production`, can you conclude the service is currently Healthy?
6. Why does one CI pointing to multiple Components not imply those Components are duplicates?
7. When assessing a change to `orders-db`, what distinct evidence do the catalog, CMDB, and telemetry contribute?
8. Why store relationship type, direction, and provenance rather than converting every edge to `dependsOn`?
9. When GitOps health is older than policy thresholds, what should the UI display?
10. When a CMDB omits a CI during a failed snapshot, can you treat the CI as deleted?
11. If CMDB and catalog use two different owner concepts, what should you check before editing metadata?
12. Does permission to view a Component equal permission to rollback deployments or approve change records?
13. Why can bidirectional sync without field ownership cause write loops?
14. Which KPIs detect high catalog-to-CMDB coverage paired with inaccurate mappings?
15. When designing a service-creation golden path, which identifiers should be recorded to connect the catalog, CIs, and deployments later?

## Conclusion

The **software catalog**, **CMDB**, and **live operational state sources** describe the same systems from distinct perspectives. The catalog serves developers discovering components, owners, APIs, and self-service journeys. The CMDB serves CI governance, relationships, and organizational configuration/change workflows. Controllers and observability tools supply deployment state, behavior, and timestamped health signals.

In an **Internal Developer Platform**, value comes from **connecting these perspectives through precise identifiers, relationship types, provenance, and semantics**. A convenient portal serves as a shared starting point while respecting source-system permissions, displaying clear freshness, and guiding users to the right tools to decide and act safely.
