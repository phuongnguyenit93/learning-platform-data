# Preparing Searchable Architecture Diagrams and Dependency Maps

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

At 02:10, the monitoring system fires an alert for a sharp rise in login failures. The on-call engineer sees dozens of services on the dashboard, but does not know which identity provider the login app uses, which region's DNS it depends on, or which team owns the gateway layer. Searching through old chat threads, opening stale design files, and calling people one by one to ask about the architecture wastes investigation time before any mitigation begins.

An architecture diagram is useful in incident response only when responders can **find it fast, read it accurately, verify its freshness, and pivot from a component to owners, telemetry, runbooks, and related dependencies**. This lesson focuses on how to **prepare, publish, link, and maintain** searchable architecture/dependency maps under incident pressure.

After this lesson, learners will be able to:

1. Select diagram types and detail levels suited to investigation questions, rather than drawing one comprehensive but unwieldy chart.
2. Design consistent notation, arrow directions, identifiers, and metadata for unambiguous dependency reading.
3. Build maps linking services, infrastructure, data, async flows, third parties, and operational owners.
4. Organize storage, links from alerts/runbooks, searchability, and permissions for emergency access.
5. Cross-check diagrams against configs, telemetry, and deployment changes; manage versions, confidence levels, and staleness signals.
6. Use maps to estimate blast radius, assign Incident Command workstreams, and verify recovery.

## 1. How Do Response-Ready Diagrams Differ from Presentation Diagrams?

A polished architecture slide may work well for a system overview presentation, yet fail when you need to answer "who uses this database?", "which flows break if this certificate expires?", or "will disabling this feature break transactions?".

Response-ready diagrams must support **specific operational actions**:

| Question during an incident | Diagram / data needed | Action supported |
| --- | --- | --- |
| Where is the impact? | Product boundaries, journeys, deployment regions, and services | Estimate user scope, prioritize verification |
| Which component does an alert correspond to? | Stable service ID, workload aliases, and environment | Locate service profile, dashboards, logs, traces |
| What does the service depend on? | Sync call edges, queues, data stores, infrastructure, vendors | Form hypotheses and narrow investigation |
| If a dependency fails, who is affected? | Upstream and downstream relationships, optional/mandatory branches | Find blast radius and proactively alert teams |
| Who should be paged to handle it? | Owning team, on-call route, backup, escalation path | Route work to the right team; IC coordinates cross-team issues |
| How do we recover? | Runbooks and relevant end-to-end checkpoints | Choose safe mitigation, confirm service restoration |
| Is the diagram still accurate? | Evidence sources, verification date, commit/version, status | Distinguish reliable data from hypotheses |

**The desired deliverable is not just a PNG image.** You need readable diagrams, searchable and navigable nodes/edges, metadata showing confidence levels, and an update process. Visuals are the interface for understanding relationships; structured data and links are the foundation for search and automation.

## 2. Choose the View Before Drawing

No single diagram answers every question well. Use multiple views linked by **stable identifiers**.

| View | Scope | Primary audience | Questions it should answer |
| --- | --- | --- | --- |
| **System context** | Users, major systems, external partners | IC, product, comms | Who does this system serve, which external organizations does it rely on? |
| **Service / container** | Services, APIs, workers, queues, data stores | On-call, developer, SRE | Which services do data/requests pass through? |
| **Deployment / topology** | Regions, AZs, clusters, namespaces, load balancers, network | SRE, platform, network | How far does a regional or shared-component failure reach? |
| **Data / event flow** | Events, data stores, producers/consumers, background processing | Data teams, app operations | Where does data go, where does backlog sit, is there loss/duplication risk? |
| **Dependency / ownership map** | Dependency edges with owners, health metrics, and runbooks | On-call, IC | Who to call, what to check first, how to pivot investigation? |
| **Request / incident sequence** | Order of operations within a specific flow | Investigators | Which call failed and what is the transaction state? |

The **system context, container, component, deployment** views echo the layering of the C4 model. You can adopt this organization without forcing the whole company onto one specific diagramming tool. What matters is clearly stating **each diagram's goal and boundary**.

### 2.1. Match Detail Level to the Reader

- **IC or impact assessor:** Needs an overview showing affected services, blocked journeys, and accountable teams; little benefit from individual pod names.
- **Service on-call responder:** Needs that service's diagram, key dependencies, connection types, degradation signals, and dashboard/runbook links.
- **Platform engineer:** Needs namespace–cluster–zone relationships, networking, DNS, secrets, storage, IAM, and failover mechanisms.
- **Data correctness investigator:** Needs producers, event buses, consumers, commit states, replays, DLQs, event ordering, and reconciliation.

Do not cram every node onto a single canvas. Split into a **one-page overview and drill-down detail maps with links**. Keep boundaries crisp so the same diagram is not interpreted in conflicting ways.

### 2.2. Differences Between Static Diagrams and Runtime Topology

**Intended architecture diagrams** describe reviewed designs and relationships. **Observed topology** is gathered from live systems via service discovery, traces, metrics, or infrastructure configs. They complement each other:

- Static diagrams show **intended** paths, including rarely triggered failover plans.
- Runtime topology reveals edges **actually observed** over a time window, useful for spotting drift.
- Runtime graphs may miss edges due to sampling, lack of traffic, rare code paths, DNS blocks, async queues, or startup-only dependencies.
- Static diagrams can go stale after deploys, feature-flag changes, or region migrations.

When conflicts appear, **log the discrepancy for investigation** rather than automatically declaring one side always right. For live service status, display the data timestamp clearly; "no errors seen" does not imply a dependency is healthy or a journey is succeeding.

## 3. Conventions So Others Read the Map Correctly

### 3.1. Assign Stable Identifiers to Nodes

Every service should share a consistent **service_id** across the catalog, alerts, traces, logs, dashboards, docs, and tickets—for example, **checkout-api**. Technical nodes can carry additional attributes:

| Node attribute | Illustrative example | Purpose |
| --- | --- | --- |
| **id** | checkout-api | Lookup, avoiding display-name collisions |
| **kind** | service / database / queue / provider / gateway | Know what kind of object you are looking at |
| **environment** | production | Avoid investigating the wrong environment |
| **region / zone** | ap-southeast-1 / specific AZ | Check regional incident scope |
| **owner_team** | commerce-reliability | Identify accountable team |
| **oncall_route** | commerce/checkout-primary | Point to current on-call rotation |
| **observability** | dashboards, logs, traces | Place to verify hypotheses |
| **runbook** | investigation/rollback docs | Move from awareness to action |
| **lifecycle** | active / deprecated / retired | Avoid investigating decommissioned systems |
| **verified_at** | Verification date and timestamp | Warn when information might be stale |

A node's ID may differ from workload or repository names. Record aliases/selectors to map an alert containing a Kubernetes deployment name to the right service_id. **Never use pod names as service IDs**: pods change on every rollout.

### 3.2. Set Unambiguous Arrow-Direction Rules

For **dependency relationships**, the consistent convention is:

> **A → B** means **A needs or uses B**; if B degrades, A is at risk of being affected.

For example, **checkout-api → payment-adapter** means Checkout depends on Payment Adapter. If Payment Adapter fails, finding affected parties requires walking **against the arrows** to its callers.

**Data-flow** graphs sometimes point arrows in the direction data travels, e.g., producer → event bus → consumer; that direction can differ from the dependency convention above. Do not mix both meanings in the same arrow style without annotation. Choose one of two approaches:

1. Separate **dependency graphs** and **data-flow graphs**, stating the convention at the top of each diagram.
2. Label edge types such as **calls**, **publishes-to**, **consumes-from**, **reads**, **writes**, **managed-by** and include a legend.

An edge saying "Service A connects to Service B" without direction or relationship type is hard to use during incident isolation. Also, a **call relationship** does not prove B is mandatory; include **required / optional / conditional** metadata per journey.

### 3.3. Record Incident-Valuable Metadata per Edge

| Edge attribute | Meaning and example |
| --- | --- |
| **source, target** | consumer and provider per dependency convention; e.g., checkout-api → inventory |
| **relation** | calls, reads-from, writes-to, consumes-from, uses-dns, depends-on |
| **mode** | sync, async, batch, startup-only, failover-only |
| **criticality_for_journey** | Mandatory / optional / conditional for a specific flow |
| **failure_mode** | Timeout, 5xx, lag, stale data, lost permissions, startup failure |
| **timeout / retry / fallback** | What the application actually does when the dependency fails; safe bounds |
| **owner / escalation** | Who to page when this edge becomes a suspect |
| **evidence** | Traces, deployment config, queue subscriptions, verified docs |
| **last_verified** | Confirmation date; optionally deployed version or applicable region |

You do not need to print all metadata on the diagram lines. To keep charts **readable**, show only edge-type labels and key warnings; allow expanding details or linking to an edge table.

### 3.4. Consistent Symbols and Legends

For instance, use **solid** lines for synchronous relationships, **dashed** lines for asynchronous ones, boxes marked **external** for vendors, and groupings by **deployment region**. These are illustrative internal conventions, not mandatory standards. Include a visible legend directly on the document; never rely on color alone since readers may print in monochrome or have color-vision deficiency.

Display names should be concise yet carry searchable IDs. Mark **verified / inferred / changing** status with text notes and timestamps, especially on diagrams generated from live telemetry.

## 4. Example Investigation-Ready Architecture Diagram

A hypothetical system includes Web, API Gateway, Checkout API, Identity, Inventory, Payment Adapter, Order Database, and asynchronous order-processing components.

~~~mermaid
flowchart LR
    USER["Buyer"] --> WEB["Web / Mobile"]
    WEB --> EDGE["API Gateway"]

    subgraph CORE["Application Zone"]
        CHECKOUT["Checkout API"]
        ID["Identity"]
        INVENTORY["Inventory"]
        PAYMENT["Payment Adapter"]
        DB[("Order Database")]
        BUS[("Order Event Bus")]
        WORKER["Notification Worker"]
    end

    EDGE --> CHECKOUT
    CHECKOUT -->|"calls: sync"| ID
    CHECKOUT -->|"calls: sync"| INVENTORY
    CHECKOUT -->|"calls: sync"| PAYMENT
    CHECKOUT -->|"writes"| DB
    CHECKOUT -.->|"publishes: async"| BUS
    WORKER -.->|"consumes: async"| BUS

    PAYMENT -->|"calls: external"| PSP["Payment Provider"]
    WORKER -->|"calls: external"| EMAIL["Email Provider"]
~~~

**How to read responsibly:**

- **User → Web → Gateway → Checkout** represents user access flow; arrows from Checkout to other services represent calls/dependencies.
- **Checkout → Event Bus** and **Notification Worker → Event Bus** are producer/consumer relationships with the bus; dashed lines here denote asynchronicity and **do not** imply the bus is required to return success to the buyer.
- Each edge may be mandatory or optional depending on the business branch. For example, guest checkout may follow different auth rules than logged-in checkout.
- To determine **blast radius** when Identity fails, do not just inspect the arrow from Checkout to Identity; trace **all upstreams of Identity**, the journeys using them, and affected regions/tenants.
- This is a **conceptual diagram**; timeout values, isolation boundaries, and rollback steps cannot be inferred from it and must be documented in detail maps/runbooks.

### 4.1. A Deployment Map for Handling Regional Failures

~~~mermaid
flowchart TB
    DNS["DNS / Traffic Routing"]
    subgraph REGION_A["Region A"]
        LBA["Load Balancer A"]
        APPA["Checkout A"]
        DBA[("Order DB Primary")]
        LBA --> APPA
        APPA --> DBA
    end
    subgraph REGION_B["Region B"]
        LBB["Load Balancer B"]
        APPB["Checkout B"]
        DBB[("Order DB Replica")]
        LBB --> APPB
        APPB --> DBB
    end
    DNS --> LBA
    DNS --> LBB
    DBA -. "Replication" .-> DBB
~~~

This second diagram is **illustrative only** and does not claim Region B can immediately accept writes if Region A fails. In reality, you must specify primary/replica roles, replication lag, write permissions, promotion mechanics, consistency constraints, failover testing, and approvers. A replication arrow **is not proof of a safe multi-region strategy**.

### 4.2. When Sequence Diagrams Are Needed

For "money deducted but no order ID" incidents, static graphs are not enough. Use a sequence diagram to clarify interaction order:

~~~mermaid
sequenceDiagram
    participant U as Buyer
    participant C as Checkout
    participant P as Payment Adapter
    participant D as Order Database
    U->>C: Create prepaid order
    C->>P: Authorize (idempotency key)
    P-->>C: Success
    C->>D: Persist order and payment state
    alt Commit succeeds
        D-->>C: Saved
        C-->>U: Order ID
    else Commit fails or outcome unknown
        D--xC: Error / timeout
        Note over C,P: Reconcile state before retrying
        C-->>U: Unable to confirm outcome yet
    end
~~~

Step names are an **explanatory model**, not a complete transaction algorithm. The sequence must link to a reconciliation runbook; **never blindly retry payments** when status is unknown, as it can cause duplicate charges.

## 5. Dependencies Easily Overlooked

Diagrams showing only HTTP calls are usually insufficient for investigating major incidents. Check at least these categories:

| Dependency | Symptoms it can cause | How to include in the map |
| --- | --- | --- |
| **DNS / certificates / TLS** | Connection errors by region/device, inability to issue/renew certs | Shared platform node, domain scope, and owner |
| **Identity, IAM, secrets** | Auth failures or new workloads failing to start | Mark runtime and startup dependencies separately |
| **Database, cache, storage** | Write errors, stale reads, lost consistency, pool exhaustion | Operation types read/write, primary/replica, shard/region |
| **Message broker, queue, scheduler** | 202 Accepted yet tasks finish late or drop | Producers/consumers, backlog, queue age, DLQ, schedules |
| **Gateway, load balancer, network, NAT** | 5xx/timeouts across multiple services simultaneously | Regional topology, routing, and shared groups |
| **Cloud control plane / CI/CD** | Deploys, autoscale, node provisioning, or rollbacks fail | Dependencies triggered only during change or recovery |
| **Feature flags / config service** | Traffic branching by cohort, changes without deploys | Scope of regions/cohorts, config owner |
| **Third-party providers** | Payment, email, SMS, anti-fraud, or SSO failures | Support contract, endpoints, and internal contact |
| **Human operational elements** | No one has rollback rights, missing change approvers | Owners, decision authority, on-call and escalation routes |

Explicitly distinguish **request-handling dependencies** from **initialization, config-change, deploy, or failover dependencies**. A service may keep serving traffic even if the secret manager is temporarily down, yet fail to scale once old instances are replaced. Observing live request flows alone easily misses such edges.

### 5.1. Tracking Conditional Dependencies

Not every branch runs for all users: payment providers may vary by country, canary releases may call new APIs, or feature flags may be enabled only for specific customer cohorts. Record scopes such as **region, environment, traffic cohort, version, and tenant class** on critical edges.

During an incident, the team needs to know **which branch is active**, not just "the system connects to B". For high-risk journeys, a "journey → mandatory step → service → fallback" table translates technical graphs into business impact.

### 5.2. Direct and Indirect Dependencies

For example, Checkout uses Payment Adapter, and Payment Adapter uses DNS and a payment provider. Checkout **does not explicitly call DNS in its API diagram**, yet can still be broken by DNS failures. Trace multiple dependency hops to identify **common points** among concurrently failing services.

However, "a path exists in the graph" is only **potential impact**, not proof of root cause. Cross-check error timestamps, error codes, metrics, traces, and pre/post-change scope to test hypotheses.

## 6. Turning Diagrams into Searchable Maps

### 6.1. Must Be Searchable by Multiple Keys

Responders often start from an alert without a clear product name. The map should support lookup by:

- **service_id** and aliases for deployments, jobs, queues, or databases;
- environment codes, regions, clusters, namespaces, endpoint names, or domains;
- owning team names, on-call routes, business journey IDs;
- external vendor names and shared dependency IDs;
- alert labels, metric names, dashboards, or runbooks;
- lifecycle state and last verified date.

Example alert payload:

~~~yaml
# Illustrative alert labels, not a specific monitoring tool config
alertname: CheckoutHighErrorRate
service_id: checkout-api
environment: production
region: ap-southeast-1
severity_hint: page
runbook_ref: docs://runbooks/checkout/high-error-rate
service_map_ref: catalog://services/checkout-api/dependencies
~~~

The two fields **runbook_ref** and **service_map_ref** here are symbolic paths; in implementation, replace them with real working links inside the alerting tool. **severity_hint** is only a routing label, not a substitute for deciding incident severity from impact.

### 6.2. Designing the Navigation Chain from Signal to Action

A useful workflow looks like this:

~~~mermaid
flowchart LR
    ALERT["Alert / Incident ticket"] --> SERVICE["Service profile"]
    SERVICE --> MAP["Dependency map"]
    MAP --> NODE["Suspect node"]
    NODE --> OBS["Dashboards / Logs / Traces"]
    NODE --> OWNER["Owner / On-call"]
    NODE --> RUNBOOK["Runbook / Recovery"]
    MAP --> JOURNEY["Affected journeys"]
~~~

Each selected node needs direct links to related items; avoid forcing responders to memorize URLs or hunt in chat. From a shared database, there must be a way to **view upstreams** to see which services could be affected; from an alerting service, there must be a way to **view downstreams** to investigate dependencies.

**Sample workflow when an alert fires at 02:10:**

1. Open the map link from the alert, confirm the right **production/region** and when the diagram was last verified.
2. Open the alerting service node; check owner, active on-call route, dashboards, and runbook.
3. Based on error signals, inspect relevant downstreams (e.g., payment, identity, DNS) while checking upstreams to estimate blast radius.
4. Page relevant owners via existing routes; share a **versioned link or snapshot** in the incident timeline.
5. Cross-check live telemetry rather than taking diagram lines as sole proof.
6. After mitigation, check journeys and data state; update the diagram if new or changed edges were discovered.

Teams may set a drill target like **opening the right map and on-call route within 2 minutes**. This is a **suggested internal goal**, not a universal SLA/standard; calibrate it to system scale and actual support capacity.

### 6.3. Organizing Indexes and Durable Links

A typical lookup hierarchy:

**System index page → service profile → overview diagram → detail views → runbook/dashboard/owner.**

Naming conventions should align with service_id and access zones. For instance, documentation systems may use logical URIs:

~~~text
catalog://services/checkout-api
catalog://services/checkout-api/dependencies
catalog://services/checkout-api/deployment?region=ap-southeast-1
docs://runbooks/checkout-api/high-error-rate
observability://services/checkout-api
~~~

These URIs are **illustrative**, not live working links. In practice, replace them with URLs openable from on-call devices and accounts; define redirects/aliases when moving documents so old links do not break.

If no dedicated catalog application exists, a set of Markdown docs with an index generated automatically from metadata can suffice, provided it is **easy to search, change-managed, and actively maintained**.

### 6.4. Access Permissions in Emergencies

- Diagrams for response teams must be accessible under **roles appropriate to the data**; do not require full admin rights just to view maps.
- Newly onboarded on-call responders must be able to open links from alerts on supported devices and networks, including after hours.
- Sensitive details like tokens, secret keys, connection strings with passwords, customer data, and privileged access paths **must never appear in public diagrams or metadata**.
- For sensitive network-topology diagrams, provide a **redacted overview** for the IC and link to detailed versions restricted to authorized teams.
- If the documentation platform itself goes down, maintain a controlled **break-glass** plan or backup lookup copy with at least enough info to page people, identify dependencies, and open runbooks. Backup procedures must be tested and kept updated.
- Watch out for SSO login dependencies: during an identity-provider outage, responders may **lose access to read the diagrams themselves**. Establish an approved, audited, least-privilege emergency access mechanism.

**Searchable** encompasses **accessible, findable, understandable, and trustworthy**; merely saving a file on a wiki does not guarantee these four qualities.

## 7. Metadata and Record Templates for Managing Maps

Store machine-readable metadata alongside diagrams for search, linking, and automated checks. The example below uses an **illustrative** schema, not a standard format for any specific tool:

~~~yaml
map_id: checkout-api-dependencies
title: Dependencies of Checkout API
scope:
  service_id: checkout-api
  environment: production
  regions:
    - ap-southeast-1
view_type: dependency
edge_direction: consumer_to_provider
legend:
  solid: synchronous_or_direct_dependency
  dashed: asynchronous_dependency
owner_team: commerce-reliability
reviewers:
  - platform-runtime
source_of_truth: catalog://maps/checkout-api-dependencies
diagram: docs://architecture/checkout-api/dependencies
status: verified
version: "2026.11.20"
verified_at: "2026-11-20T09:00:00+07:00"
verification_sources:
  - deployment-config
  - distributed-tracing
  - team-review
links:
  service_catalog: catalog://services/checkout-api
  dashboard: observability://services/checkout-api
  runbook: docs://runbooks/checkout-api
nodes:
  - id: checkout-api
    kind: service
    owner_team: commerce-reliability
    oncall_route: commerce/checkout-primary
  - id: payment-adapter
    kind: service
    owner_team: payments-reliability
    oncall_route: payments/primary
  - id: inventory
    kind: service
    owner_team: fulfillment-platform
    oncall_route: fulfillment/primary
edges:
  - source: checkout-api
    target: payment-adapter
    relation: calls
    mode: sync
    required_for: paid-checkout
    failure_signals:
      - payment_timeout
      - payment_5xx
    verified_by:
      - trace-prod
      - owner-review
  - source: checkout-api
    target: inventory
    relation: calls
    mode: sync
    required_for: stocked-items
    failure_signals:
      - inventory_timeout
    verified_by:
      - tracing
open_questions:
  - Verify canary dependency when enabling new-payment-provider
review_policy:
  on_change: true
  after_relevant_incident: true
  scheduled_review_days: 90
~~~

In live systems, **source_of_truth** must identify the editable source, while HTML, PNG, and auto-generated graphs are published outputs. If owner metadata already lives in the catalog, **reference** the catalog instead of maintaining two copies that drift out of sync. Since on-call rotations change by shift, link to the live on-call source rather than hardcoding individual names in YAML.

### 7.1. Clarifying "Verified" Levels

These statuses can be applied:

| Status | Meaning | How to display |
| --- | --- | --- |
| **verified** | Confirmed by owner, cross-checked against relevant technical sources, timestamped | Use as primary reference during incidents, still check telemetry |
| **partially-verified** | Only some edges/branches cross-checked | Flag unverified edges and assumptions |
| **inferred** | Derived from traces/logs/code or interviews, not yet owner-confirmed | Label as hypothesis, not sole basis for risky changes |
| **stale** | Past review cycle or un-updated after architecture changes | Display prominent warning, prioritize verification |
| **retired** | Architecture decommissioned | Retain for historical investigation, avoid showing as active prod |

**A review date alone does not prove a diagram is accurate.** Reviews must specify what was checked, which evidence sources were used, and which regions/traffic branches were covered.

## 8. Data Collection and Map Verification

### 8.1. Collection Sources

| Source | What it verifies | Limitations to note |
| --- | --- | --- |
| **Infrastructure as Code / cloud config** | VPCs, subnets, load balancers, databases, queues, regional setup | Does not fully reflect app-level calls; manual drift may exist |
| **Kubernetes / service discovery** | Existing namespaces, workloads, services, endpoints | Technical names change; lacks business semantics |
| **Distributed tracing** | Instrumented sync calls, latency, per-trace errors | Sampling, missing instrumentation, and rare paths |
| **Metrics / logs / service mesh** | Observed traffic, errors, saturation, connections | Misses zero-traffic paths; data can be noisy |
| **Queues and event brokers** | Subscriptions, backlogs, consumer lag, DLQs | Does not define end-to-end completion criteria |
| **Code/config review** | Client SDKs, retries, timeouts, feature flags, fallbacks | Undeployed or dead code branches can mislead |
| **Owner interviews & incident history** | Business meaning, failure behavior, operational dependencies | May rely on subjective memory or outdated architecture |

An effective verification method is **two-way reconciliation**: look for system evidence backing the diagram, and inspect production telemetry for edges missing from the diagram. For rare dependencies, run controlled game days to validate fallbacks and real impact.

### 8.2. Detecting Architecture Drift

Suppose the catalog states Checkout calls only the old Payment Adapter version, but production traces show 10% canary traffic calling a new endpoint. Automated checks can flag **a new unmapped edge**. However, do not automatically promote it to canonical truth; verify feature-flag conditions, regions, owners, and rollback steps first.

A practical drift-handling workflow:

1. Detect differences between **declared topology** and **observed topology**.
2. Classify: valid new edge, removed old edge, wrong name/alias, missing instrumentation, or anomalous traffic.
3. Assign owner to verify, recording evidence source and scope (environment, version, region).
4. Update map/metadata and review changes before publishing if they affect incident coordination.
5. Ensure backlinks from alerts, runbooks, and the catalog still work.

Never use auto-generated graphs as an excuse to skip human review for **critical dependencies, failover authority, and data correctness**.

### 8.3. Targeted Accuracy Checks

Prioritize validating nodes/edges capable of causing severe harm:

- Shared services with many upstreams;
- Primary databases, data-writing, or payment systems;
- Identity, secrets, DNS, certificates, and critical network routes;
- Cross-region, multi-tenant, read-replica, and failover relationships;
- Queues holding exactly-once or time-bound transactions;
- External providers and emergency support contact lines;
- Any edge whose mitigation alters data or access permissions.

Less critical edges can be reviewed on a slower cadence. Cycles like **30/60/90 days** are customizable governance choices; teams should pick based on rate of change and risk, as there is no single universal timeframe.

## 9. Embedding Map Updates into the Change Lifecycle

Diagrams decay fastest when owners only update them during periodic audits. Tie map updates to changes that can alter dependencies.

| Change trigger | Questions to review | Completion evidence |
| --- | --- | --- |
| **Create / split / merge service** | What are the new ID, owner, on-call, and downstreams? | Reviewed map and service profile |
| **Add API / queue / data store** | Which flows call it, sync or async, what are the failure paths? | Updated new edge and monitoring |
| **Change cloud region / network / cluster** | How do blast radius, routing, data, and failover change? | New deployment topology, tested recovery plan |
| **Add vendor / switch provider** | Impact, provider-switch authority, support channels, data constraints? | External node / internal owner, runbook, and SLIs |
| **Enable feature flag / canary** | Which edges exist only for a subset of traffic? | Condition branch documented with rollback plan |
| **Post-incident** | Which edges were missing/wrong, what slowed investigation? | Action items with owners, due dates, and tests |
| **Retire service** | Who might still depend on it? Any lingering alerts/links? | Confirmed zero traffic, marked retired, history archived |

### 9.1. Ownership and Review

For each view, clearly define:

- **Content maintainer:** Usually the owner of the service or platform depicted.
- **Cross-verifier:** Owners of key dependencies, especially databases, networking, security, or vendors.
- **Publishing platform operator:** Ensures links, permissions, search, and publishing work.
- **Incident consumers:** On-call responders and ICs are empowered to report gaps/errors and file update requests.

One person does not have to draw every system. Use **clear contribution rules** and composable data structures to avoid turning a single "chief architect" into an update bottleneck.

### 9.2. Versioning for Postmortems

Every published update should record:

- map ID and version;
- approver person/team;
- effective timestamp of the change;
- description of changed nodes/edges;
- links to deployment changes or related tickets;
- ability to view **the version at the time of an incident**.

For example, after an incident on December 1, the team needs to know whether the service depended on the old or new endpoint at that moment. The live diagram may already have been patched post-recovery. Preserving snapshots/versions in incident records supports **blameless** investigation grounded in historical facts rather than memory.

## 10. Using Maps in the Incident Workflow

Diagrams are **decision-support tools**, not substitutes for investigators or Incident Command policies.

### 10.1. During Detection and Triage

1. Start from **user-impact symptoms** and the service_id in the alert.
2. Open the map for the right environment/region, locate the service and its upstreams.
3. Estimate potentially affected journeys; check via SLIs, customer tickets, and traffic segments.
4. Assess severity by **ongoing impact** and policy, never inferring it merely because a node is tagged "critical".
5. When an incident spans teams, the IC assigns investigators per region/dependency and a communications lead.

A map showing "A depends on B" does not prove B caused the outage. In communications, use measured language: **"Investigating potential impact from B"** until metrics, traces, or tests confirm.

### 10.2. During Investigation and Mitigation

Investigators can traverse both directions:

- **Traverse downstream:** Checkout may be failing due to Identity, Inventory, Payment Adapter, DNS, or Order Database. Prioritize by actual symptoms, config-change timestamps, and dependency signals.
- **Traverse upstream:** If a database or network issue is confirmed, check which other services also depend on it, anticipate upcoming alerts, and mobilize owners.

When choosing mitigations, **never rely solely on the diagram** to disable, bypass, or fail over. Open the runbook containing safety preconditions, decision authority, rollback steps, and verification checks. For instance, bypassing inventory checks to complete checkout can cause overselling; promoting a database replica to primary requires evaluating consistency.

### 10.3. During Recovery Verification

Even when the failing node's metrics return to normal, upstreams may still suffer backlogs, retry storms, poisoned caches, or unreconciled data. Use the map to:

1. List journeys and dependencies that were **actually affected**.
2. Check end-to-end SLIs for each journey: login success, consistent orders, no duplicate payments.
3. Inspect queue age, DLQs, pending tasks, replica states, and data needing compensation.
4. Verify previously failing regions/tenants/feature-flag branches have recovered.
5. Note unclear or stale edges that slowed conclusions so they are fixed after the incident.

### 10.4. During Postmortems and Runbook Updates

Versioned diagrams help answer: **"At that moment, how was the system expected to behave, what actually happened, and why didn't the team spot this relationship sooner?"**

In a blameless postmortem, separate **observed facts**, **hypotheses held during the incident**, and **evidenced conclusions**. Improvement actions may include instrumenting an edge, adding topology links to alerts, creating an IC overview view, or drilling an unused failover branch.

## 11. Drill Lookup Usability, Not Just Drawing Ability

**Illustrative scenario:** At 03:00, an alert fires for rising 5xx on Checkout in one region. Simultaneously, Identity and Search emit several timeout alerts. The new on-call engineer was not involved in designing the system; one team suspects Payment Provider, another suspects DNS.

**Participant tasks:**

1. From the alert, find the correct production diagram, version, verification timestamp, and Checkout owning team.
2. Identify Checkout's downstream dependencies, which services **share DNS**, and which branch applies only to prepaid payments.
3. Find the on-call routes for DNS/network, Payment Adapter, and potentially affected upstream teams.
4. Open dashboards/logs/traces to check whether errors share timestamps, regions, or DNS resolution error codes.
5. State at least two hypotheses and what data refutes/confirms each, avoiding conclusions based purely on simultaneous alerts.
6. If considering shifting traffic to another region, point out the runbook, safety limits, and dependencies that must be verified beforehand.
7. Describe the evidence proving Checkout has recovered end-to-end along with remaining reconciliation tasks.

**Results to record:** Time to locate the map, count of broken links or missing permissions, unfound nodes/edges, whether owners answered pages, count of stale items, and dangerous assumptions. If participants succeeded only because the diagram's author was in the room, self-service lookup is not yet proven.

### Drill Evaluation Rubric

| Criterion | Pass condition | Remediation if failed |
| --- | --- | --- |
| Find the right map | Opened from alert and selected right environment/region | Add labels, index, and deep links |
| Read relationship direction | Correctly identified upstream/downstream and arrow meaning | Fix legend, separate dependency from data flow |
| Reach owners | Valid active primary/backup routes | Fix catalog and on-call schedule, re-test paging |
| Verify hypotheses | Found relevant dashboards/traces | Add links and telemetry |
| Spot risks | Identified shared dependencies, conditional paths, data correctness | Add views/metadata and runbooks |
| Verify recovery | Cited journey SLIs, backlog, and data state | Improve recovery criteria and checks |
| Access during major outage | Opened emergency view with right permissions | Test break-glass and backup docs |

## 12. Quality and Maintainability Metrics

Instead of counting diagrams, measure operational effectiveness:

| Metric | Calculation / test | Meaning |
| --- | --- | --- |
| **Critical service coverage** | Priority services with reviewed maps / total priority services | Where preparation is missing |
| **Critical edge coverage** | Critical edges with type, direction, owner, and evidence / total known critical edges | Is the graph sufficient for investigation? |
| **Accessibility** | Percentage of on-call responders able to open maps, runbooks, and routes successfully | Usable in real emergencies? |
| **Lookup time** | Time from alert to correct map and owner in drills | Are search and links effective? |
| **Freshness and drift** | Overdue maps; unexplained runtime edges | Where divergence is growing |
| **Link quality** | Broken URL rate, unexpected permission denials | Practical investigation bottlenecks |
| **Post-incident discrepancies** | Missing/wrong dependencies that slowed response, with impact level | Where to prioritize fixes |
| **Historical reconstruction** | Ability to view map version corresponding to incident time | Do postmortems have adequate facts? |

Targets may vary by organization. Metrics **measured with proper denominators, consistent drill conditions, and follow-up actions** are far more useful than claiming "100% of diagrams completed" with no verification.

## 13. Common Mistakes

1. **One giant chart containing everything.** Too many nodes prevent newcomers from seeing critical paths. Fix: multi-level hierarchy with indexes and drill-down links.
2. **Arrows without clear meaning.** Responders confuse data flow with dependency direction. Fix: label edge types, direction, and legend; split graphs if needed.
3. **Static images lacking node IDs or owners.** Impossible to pivot from failure to accountable team. Fix: structured metadata and deep links.
4. **Relying solely on trace-generated dependency graphs.** Misses queues, data stores, DNS, startup, failover, and low-traffic paths. Fix: reconcile telemetry with configs and owner reviews.
5. **Drawing only "normal" production.** Fails during canary issues, region failover, or feature-flag changes. Fix: capture key variants, regions, and versions.
6. **Storing diagrams behind the same SSO prone to outages.** When identity breaks, teams lose lookup access. Fix: prepare controlled emergency access and drill it.
7. **Letting links and owners rot.** Coordinators page the wrong team despite a pretty drawing. Fix: link to live on-call tools as source of truth and audit links periodically.
8. **Updating diagrams without version history.** Cannot reconstruct system state at incident time. Fix: version maps and attach snapshots to incident tickets.
9. **Treating graph edges as proof of causality.** Misdirects investigation or creates overconfident comms. Fix: verify using telemetry, timing, and hypothesis tests.
10. **Using diagrams to authorize sensitive changes without reading runbooks.** Risks data loss or safety failures. Fix: link runbooks, decision authority, and pre/post-action checks.

## 14. Practical Exercise: Map for an Appointment Booking System

**Context:** A booking platform has Web/Mobile, API Gateway, Identity, Appointment API, Slot Database, Payment Adapter, payment provider, Event Bus, Notification Worker, and SMS Provider. It runs in two regions; only one region has primary write authority for bookings. The **prepaid booking** journey requires Identity, slot check, payment confirmation, and saving the appointment. The **pay-at-clinic booking** journey skips Payment Adapter. SMS is sent asynchronously after booking confirmation.

The on-call engineer receives an alert "Appointment API 5xx increased" in Region A, while Notification Worker shows queue backlog; support reports some users had payments approved without seeing an appointment code.

**Tasks:**

1. Draw **system context** and **service/dependency views** using Mermaid or equivalent; clearly indicate **arrow direction, sync/async labels**, mandatory call paths, and conditional branches.
2. Draw a **deployment view** for two regions, identify primary/replica database roles, and point out **unknowns** to check before deciding on failover.
3. Create a minimal table with **node ID, environment, region, owner, on-call route, dashboard, and runbook** for Appointment API, Slot Database, and Payment Adapter; use illustrative data and flag items needing verification.
4. Document at least six edges with **source, target, type, condition, failure consequence, and evidence source**. Add DNS, secrets, or networking as an easily forgotten shared dependency.
5. Design a lookup path from alert to **production map → node → owner → dashboard → runbook**. Propose access options if SSO is down.
6. Explain how to use the graph to avoid falsely assuming SMS backlog directly caused booking failures.
7. Define recovery criteria: prepaid/pay-at-clinic bookings succeed, no duplicate bookings or double charges, backlog drains per commitment, and pending transactions are reconciled.
8. Plan a tabletop session: hand the map to an unfamiliar responder, measure lookup ability, and log at least three improvements with owners/due dates.

**Self-check hints:**

- "Mandatory" must be tied to **prepaid vs. pay-at-clinic branches**, not permanently attached to all of Appointment API.
- Event Bus and SMS may be post-processing steps that **do not block booking confirmation** in this prompt; SMS backlog remains a separate issue to monitor and resolve.
- When payment is approved without an appointment, **reconcile and check idempotency**; do not blindly retry transactions.
- The two-region map must clarify **write path, replication lag, and promotion authority**. Never assume Region B is write-ready just because a replica exists.
- If evidence is missing for an edge or failover procedure, mark it **unverified** instead of drawing it as confirmed configuration.

## 15. Acceptance Checklist for a Searchable Map

- [ ] Has a properly scoped **overview diagram** and detail diagrams for key services, deployments, and data/event flows.
- [ ] Nodes have **stable identifiers**, environment, region, and lifecycle state; searchable from alert labels.
- [ ] Arrows follow **direction and relationship-type conventions**, with a color-independent legend.
- [ ] Critical dependencies cover **sync, async, data, infrastructure, control plane, vendors**, and activation conditions.
- [ ] Supports **viewing upstreams/downstreams**, and regional, version, or feature-flag variants where needed.
- [ ] Lists **owners, on-call routes, and escalations** via active data sources.
- [ ] Links to service **dashboards, logs/traces, runbooks, and recovery checks**.
- [ ] Records **authoritative source, version, review timestamp, verification status**, and how to reconstruct the map at incident time.
- [ ] Has update workflows for **architecture changes, deployments, and post-incidents**; uncertain edges are flagged.
- [ ] Access permissions are appropriate with an **emergency access** plan, exposing no secrets or customer data.
- [ ] Responders uninvolved in drawing the diagram have **successfully drilled finding maps, owners, downstreams, and runbooks**.
- [ ] Using the map for impact assessment, investigation, and recovery confirmation relies on **actual evidence**, not just guesses from diagram lines.

**Core point:** A response-ready map lets responders move rapidly from **symptom → right service and region → potentially related dependencies → owner/on-call → verification source → runbook → recovery evidence**. Only when diagrams are searchable, verified, and updated through changes and postmortems do they genuinely support Incident Command, shorten diagnosis time, and help teams coordinate effectively during incidents.
