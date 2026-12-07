# Isolating Environments or User Audiences Based on Data Isolation Requirements

## 1. Opening Problem: Three Environments, Two User Groups, and One Shared Prometheus

A platform runs three environments—development, staging, and production:

~~~text
dev       → developers and CI tools testing metrics
staging   → integration testing, testing recording/alerting rules
prod      → real data, SLIs/SLOs, and operational alerts
~~~

To save cost, the operations team configures all three to send metrics into a single Prometheus server. A Grafana dashboard uses the selector:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="dev"}[5m])
)
~~~

A developer is only granted access to the dev dashboard, so the operations team assumes they cannot read production metrics. However, if the developer can send arbitrary queries to **the same datasource** or reach the **Prometheus HTTP API**, they can remove the matcher or edit it to:

~~~promql
http_requests_total{environment="prod"}
~~~

Without per-series authorization, Prometheus executes the query across **whatever dataset the engine can read**, regardless of which dashboards were shared with the user. The `environment` label merely describes the series; **it is not an authorization boundary**.

A second issue arises if a dev exporter emits:

~~~text
http_requests_total{environment="prod",service="checkout"} 100000
~~~

If label ingestion lacks source controls, the dev emitter can corrupt production metrics. This is an **integrity** incident, even if nobody reads unauthorized data.

This lesson belongs to the **Security** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, covering Prometheus operations from time series, scraping, discovery/relabeling, PromQL, recording/alerting rules, local TSDB, and Grafana to performance and cardinality. The focus here is **deciding how to separate environments, teams, and user audiences** when trust levels or data-protection requirements differ.

### Learning Objectives

After this lesson, learners can:

1. Properly define **isolation domain**, **trust boundary**, **tenant**, and **dataset** in a metrics system.
2. Distinguish logical grouping (labels, folders, views) from **enforced data isolation**.
3. Build a read/write/configuration permission matrix across dev, staging, prod, SREs, product teams, and external audiences.
4. Choose among separate Prometheus instances per environment/team, an enforced multi-tenant backend, or an aggregation layer for approved data.
5. Design permissions for **scrape sources, TSDBs, HTTP query APIs, Grafana datasources, recording/alerting rules, federation, and remote write**.
6. Explain why Kubernetes namespaces/labels, Grafana folders, and PromQL matchers **do not enforce per-series authorization by themselves**.
7. Maintain security when combining Prometheus Operator, `ServiceMonitor`/`PodMonitor`, Secrets/RBAC, NetworkPolicies, and Ingress.
8. Distinguish **HA replication**, **target sharding**, and **data isolation**, avoiding architecture choices applied for the wrong goal.
9. Complete a lab using two isolated Prometheus servers and one aggregator storing only **allowlisted aggregate metrics**, while recognizing the lab is not yet a complete AuthZ system.
10. Build a migration plan, verify negative access tests, check for under-populated queries, and write a data-leak response runbook.

## 2. Terminology to Align On Before Choosing an Architecture

### 2.1. Environment Is an Operational Label, Not Automatically a Security Zone

- **Development (dev):** synthetic or low-sensitivity data, fast churn, heavy experimentation.
- **Staging:** production-like data and workloads; may use copied or anonymized data requiring its own policy.
- **Production (prod):** serves live business operations, potentially containing sensitive statistics, topology details, and tenant/customer labels.

A metric carrying `environment="prod"` does not prove the sample originated from production. If the exporter or Kubernetes labels are controlled by a dev user, that value can be a **self-asserted claim**.

### 2.2. Tenant, Team, and User Audience

A **tenant** is an entity with relatively independent data policies and access rights. A tenant can be:

- An enterprise customer in a SaaS product.
- A business unit with distinct legal or compliance controls.
- A product group holding sensitive telemetry data.
- Prod vs. non-prod environments when accounts or trust boundaries differ.

A **team** is an organizational owner; a team does not always equal a tenant. For example, a platform team may operate infrastructure across many tenants while **not needing** read access to raw customer-identifying metrics. A **user** is a human or service account whose permissions must flow through a verifiable **authorization policy**.

### 2.3. Dataset and Data Completeness

A dataset is the collection of time series and queryable historical data present inside a query engine or backend. The same metric name `http_requests_total` can exist across multiple separate TSDBs; a local query sees only that TSDB's subset.

**Isolation** governs who may read, write, or modify data; **completeness** governs whether a query spans enough sources to represent a system-wide SLI. Splitting TSDBs too rigidly achieves strong security but can cause company-wide dashboards to undercount if no approved shared tier exists.

### 2.4. Four Security Properties to Balance Simultaneously

| Property | Question | Risk Example |
| --- | --- | --- |
| Confidentiality | Who can **read** metrics, metadata, or alerts? | Dev queries production business volume |
| Integrity | Who can **write or corrupt** data or rules? | Dev exporter spoofs `prod` labels |
| Availability | Can one user/tenant **overload** a shared tier? | Huge range query triggers OOM |
| Compliance/governance | Who owns retention, auditing, and deletion? | Raw telemetry copied into an unapproved region/backend |

TLS alone does not solve authorization. Network segmentation alone does not govern who holds valid credentials. Hiding a dashboard does not block HTTP API queries.

### 2.5. "Isolation" Has Multiple Levels

~~~text
Level 0  `environment`/`team` labels in the same TSDB
         → Logical grouping, no per-series AuthZ

Level 1  Grafana folders/dashboards + datasource permissions
         → Controls UI and datasource access per edition/configuration

Level 2  Query gateway enforcing AuthN/AuthZ on every API with bypass blocked
         → Enforcement on the query path, requires tight design

Level 3  Dedicated TSDB/Prometheus per trust domain + network/credentials
         → Raw data never shares the same queryable dataset

Level 4  Supported multi-tenant backend + tenant identity/quotas/audit
         → Logical partitioning inside one storage system, must be validated in deployment
~~~

Higher levels are not automatically "better" in every situation; they represent **different boundary models**. A misconfigured multi-tenant backend can be less secure than two separate TSDBs properly locked down at the network layer. Choose based on requirements, operational maturity, and testability.

## 3. Start with Data Requirements, Not Prometheus Instance Counts

### 3.1. Classify Data Before Writing Access Rules

| Illustrative Data Tier | Examples | Permitted Readers |
| --- | --- | --- |
| Public/approved aggregate | Approved global availability without revealing tenants | Designated public/internal audience |
| Internal operational | CPU, disk, pod counts, per-service 5xx | SREs and application owners |
| Confidential business | Revenue, transaction counts, per-customer queue depth | Owning team, select SREs |
| Restricted | Subject-specific metrics, sensitive identifiers | Minimal principals per policy |
| Secret — must never be a metric | Access tokens, passwords, API keys, raw emails | **Never ingest into metrics** |

Some organizations classify even per-customer request counts as confidential. Calling a metric "observability" never removes its data classification.

### 3.2. Permission Matrix for Three Environments and Four Roles

| Principal | Dev Raw | Staging Raw | Prod Raw | Shared Aggregates | Rules / TSDB Admin |
| --- | --- | --- | --- | --- | --- |
| Dev team | Yes for own team | When granted | **No by default** | Yes if approved | No |
| QA tester | When needed | Yes per project | No by default | Per policy | No |
| Service on-call | Yes for owned scope | Yes for owned scope | Yes for assigned services | Yes | Scoped rules, not TSDB admin |
| Platform SRE | Per duty | Per duty | Per incident scope / break-glass | Yes | Yes under change control |
| Executive / reporting | No | No | No | **Approved KPI subset only** | No |
| CI/CD service account | Write/manage dev namespace configs | Controlled deploys | Approved prod pipelines only | No raw query needed | Least privilege |

This matrix is a **requirements template**, not a built-in Prometheus mechanism. Every cell must map to real network paths, identities, backend AuthZ, and data flows.

### 3.3. Questions to Approve an Isolation Boundary

Before choosing an architecture, document:

1. Who is the **data owner** and data steward?
2. Who can create or modify exporters, `ServiceMonitor`s, and source labels?
3. Who can submit **arbitrary PromQL**, call `/series`/`/labels`, and view alerts and rules?
4. Must **cross-team/cross-customer** queries be blocked even if users know metric names?
5. Are **global SLIs** or cross-environment indicators needed? Could aggregates leak sensitive details via inference?
6. What RTO/RPO, HA, retention, data residency, and audit rules apply to each domain?
7. Could users run `kubectl port-forward`, reach Pod IPs, Services, or alternate Ingresses to bypass the gateway?
8. Where do remote write, federation, and backups send data, and under what identity?
9. Could one tenant running heavy queries or emitting high cardinality degrade another tenant?
10. If a user or tenant credential is revoked, how do you prove all read paths are closed?

Without answers to these questions, isolation cannot be verified regardless of how many colors or namespaces appear on the diagram.

## 4. Threat Model: Separating Whom from Whom, on Which Path?

### 4.1. Read Paths Must Be Treated as a Whole System

~~~mermaid
flowchart LR
    A["Human / Grafana user"] --> G["Grafana UI / datasource"]
    B["API client / service account"] --> Q["Query gateway"]
    G --> Q
    Q --> P["Prometheus / TSDB"]
    P --> F["Federation / shared aggregator"]
    P --> R["Remote storage"]
    P --> AM["Alertmanager / notifications"]
    K["Kubectl port-forward / direct network"] -. "bypass if misgranted" .-> P
    F --> C["Shared dashboards"]
    R --> C
~~~

An unauthorized caller can read data through:

- Prometheus `/api/v1/query` and `/api/v1/query_range`.
- Metadata endpoints: `/api/v1/labels`, `/api/v1/label/.../values`, `/api/v1/series`, `/api/v1/metadata`.
- `/federate`, remote-read-compatible endpoints, or another Grafana datasource.
- Alert annotations containing label values/URLs, Alertmanager APIs, and notification history.
- Snapshots, remote storage, logs, backups, or exported reports.

The design must block **every corresponding read path** for unauthorized principals. Blocking `/graph` or hiding a panel is never sufficient.

### 4.2. Write Paths Also Require Control

~~~text
Exporters /metrics
    ↓ scrape + service discovery + relabeling
Prometheus TSDB ← recording rules / remote-write receiver (if enabled)
    ↓ remote write / federation
Long-term backend / aggregates
~~~

Exporter owners can introduce new metric families or label values; someone editing service discovery/relabeling can make targets vanish or relabel them falsely; someone editing recording rules can skew SLIs/alerts. Separate permissions cleanly across `metrics.read`, `metrics.write`, `rules.manage`, `config.manage`, and `tsdb.admin`.

### 4.3. Three Classic Failure Cases

**Case A — Developer queries production.** A single Prometheus holds `environment=dev/prod` under shared query credentials. Editing the matcher immediately returns prod series. Solution: **server-side AuthZ on the query path** or separate TSDBs/auth scopes—not hardcoded dashboard matchers.

**Case B — Staging exporter spoofs prod.** Someone modifies an exporter or Kubernetes label to emit `environment=prod`, corrupting dashboards and recordings. Solution: **trusted source identity**, stamping environment from governed discovery/deployment pipelines and isolating scrape boundaries rather than trusting self-declared labels.

**Case C — Shared aggregator leaks raw data.** Regional Prometheus boundaries look clean, yet a federation `match[]` pulls every metric into a shared central TSDB. Solution: allowlist **reviewed recorded aggregates**, block users from hitting source `/federate` directly, and never ingest out-of-policy raw series.

## 5. When Labels Suffice vs. When Systems Must Be Separated

### 5.1. Labels Work Well When Everyone Shares the Same Trust Domain

If all users are authorized to read the entire dataset, labels provide clean operational slicing:

~~~promql
# Dev as a convenient query filter.
sum by (service) (
  rate(http_requests_total{environment="dev"}[5m])
)

# Production.
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

In this scenario, one shared TSDB keeps operations simple with lower overhead. However, acknowledge upfront: **anyone allowed to submit arbitrary queries can alter the matcher**. Use this only when cross-environment reading is permitted or enforced at another boundary.

### 5.2. Stronger Isolation Is Mandatory When Trust Domains Differ

Signals requiring physical or backend separation:

- Dev/staging users **must not read** raw production metrics.
- Customer A must not read Customer B's metrics, even if they know the metric names.
- Data residency, retention, or regulatory controls differ.
- Teams operate independent exporters/metrics without mutual content trust.
- Rules, config, and alerting administration must stay separated.
- One tenant's cardinality spike or heavy query could take down another tenant's monitoring.
- Secret/credential scopes and incident blast radius must stay bounded.

Never mix datasets and hope dashboard permissions compensate for missing source isolation.

### 5.3. Multi-Dimensional Isolation

Architectures often separate **multiple dimensions simultaneously**:

| Dimension | Examples | Question |
| --- | --- | --- |
| Environment | dev/staging/prod | Can dev read from or write into prod? |
| Team/domain | payments, identity, platform | Can peer teams view raw business metrics? |
| Tenant/customer | customer-a/customer-b | Does the backend enforce genuine tenant AuthZ? |
| Region/residency | eu/asia/us | Which regions may receive or store the data? |
| Privilege | reader, on-call, admin | Who modifies labels, rules, retention, or TSDB? |
| Retention | 7/30/365 days | Do backups and long-term copies honor matching policies? |
| Operational capacity | small/large workloads | Can one group create noisy-neighbor outages? |

**One Prometheus per team** still fails if teams share an unauthenticated backend. **A multi-tenant backend** also fails if clients supply raw tenant headers unchecked by an identity proxy.

## 6. Architecture A: Dedicated Prometheus and TSDB per Trust Domain

### 6.1. Placing One TSDB Inside Each Environment

~~~mermaid
flowchart TB
    DEV["Dev exporters"] --> PD["Prometheus DEV"]
    STG["Staging exporters"] --> PS["Prometheus STAGING"]
    PROD["Production exporters"] --> PP["Prometheus PROD"]
    PD --> DD[("DEV TSDB")]
    PS --> DS[("STAGING TSDB")]
    PP --> DP[("PROD TSDB")]
    UD["Developers"] --> GD["Dev identity gateway"]
    US["QA testers"] --> GS["Staging identity gateway"]
    UP["Prod on-call"] --> GP["Prod identity gateway"]
    GD --> PD
    GS --> PS
    GP --> PP
~~~

Each Prometheus owns a **separate storage directory/volume**, scrapes targets per its policy, runs with its own ServiceAccount/credentials, and serves queries through a separate entrypoint. Dev readers query a dataset that **contains no production series at all**—a guarantee far stronger than carrying `env="dev"` on metric labels.

### 6.2. Separate Hosts, Clusters, or Namespaces?

| Boundary | Benefit | Insufficient By Itself |
| --- | --- | --- |
| Containers on one host, separate TSDBs | Easy for labs and local testing | Shares host/kernel/network; requires strict endpoint access limits |
| Pods in separate Kubernetes namespaces | Cleaner RBAC/secret management | Namespaces do not block Pod-to-Pod HTTP without NetworkPolicy |
| Separate node pools | Reduces compute noisy-neighbor effects | Not query authorization |
| Separate Kubernetes clusters | Strong isolation of control plane, discovery, and roles | Could still link to shared Grafana or remote backends |
| Separate cloud projects/accounts | Strong separation of IAM, networks, billing, secrets | Federation/cross-account links still need control |

Never claim "separate namespaces" means "developers cannot query prod Prometheus." **Every HTTP entrypoint** and Kubernetes API permission must be verified.

### 6.3. Minimal Scrape Configs Illustrating Separation

Prometheus dev:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: dev
    metrics_domain: team-web-dev

scrape_configs:
  - job_name: web-dev
    static_configs:
      - targets: ["web-dev-exporter.dev.svc.cluster.local:8080"]
~~~

Prometheus prod:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: prod
    metrics_domain: team-web-prod

scrape_configs:
  - job_name: web-prod
    static_configs:
      - targets: ["web-prod-exporter.prod.svc.cluster.local:8080"]
~~~

These configs **illustrate** source separation without full network auth or TLS. `external_labels` apply on specific external paths (federation/remote write/alerts) and **do not necessarily** appear on raw local Prometheus queries. Never use `external_labels.environment` as an ACL. Exporters themselves could also emit an `environment` label, requiring explicit conflict-handling rules and source authority.

### 6.4. Enforcing Read Permissions at Each Endpoint

~~~text
developer token   → dev.example.internal:443  → DEV Prometheus
developer token   → prod.example.internal:443 → DENY

oncall-prod token → prod.example.internal:443 → PROD Prometheus
oncall-prod token → dev.example.internal:443  → per policy
~~~

Authorization must be **server-side**: mTLS/OIDC/Basic Auth at the right boundary, network allowlists, IAM/Kubernetes RBAC, and data classification. A user holding only a dev token who tunnels into prod Prometheus via `kubectl port-forward` still breaks isolation if prod's dataset becomes readable.

### 6.5. Shared Workloads Do Not Imply Universal Static Credentials

SRE teams may need cross-cluster visibility during incidents, yet handing all developers a shared static credential violates least privilege. Design instead:

- Human access via an identity provider with explicit groups/roles.
- Per-application service accounts rather than shared global admin tokens.
- Temporary production elevation via incident-scoped or audited break-glass workflows.
- Identity-attributed query auditing at the gateway or backend (protecting query logs themselves).
- Rotatable/revocable tokens that do not require hand-editing dozens of dashboards.

### 6.6. Trade-Offs of Per-Domain Prometheus Isolation

Separating TSDBs is conceptually simple to reason about for security, at the cost of:

- Higher CPU, RAM, Head, WAL, disk, retention, and storage overhead.
- More scrape/rule configs and self-monitoring alerts to maintain.
- Added complexity for global SLIs, discovery, and cross-environment dashboards.
- Risk of rule/label drift across environments.
- More endpoints and secret rotations to secure.

Weigh overhead against data sensitivity. You rarely need **one Prometheus per user** if users belong to the same trust domain and backend AuthZ covers requirements.

## 7. Architecture B: Multi-Tenant Backend with Query and Write AuthZ

### 7.1. When to Consider It

With hundreds of tenants, multiple clusters, and centralized long-term retention/query requirements, dedicating a standalone Prometheus/TSDB per tenant can become prohibitively expensive or complex. Consider a **multi-tenant metrics backend** offering:

1. Authenticated identity on both **ingestion** and **query** paths.
2. Logical dataset separation per tenant.
3. Distinct permissions for read, write, delete/admin, and rule management.
4. Per-tenant quotas and resource limits to curb noisy neighbors.
5. Auditing, logs, retention, and data-residency controls.
6. Consistent enforcement across query, metadata, histogram/exemplar, rule/alert, and long-term block endpoints.

Systems such as Grafana Mimir/Cortex or managed metrics backends implement their own multi-tenancy models. **Never assume every PromQL-compatible engine shares the same semantics**, or that merely adding a tenant header makes it secure.

### 7.2. Identity Must Originate from a Trusted Source

~~~mermaid
flowchart LR
    U["Human/workload"] --> ID["Identity gateway (OIDC/mTLS)"]
    ID --> AUTH{"Policy: tenant + action + dataset"}
    AUTH -->|"Permit"| BACK["Tenant-aware metrics backend"]
    AUTH -->|"Deny"| DEN["403 / blocked"]
    BACK --> TA[("Tenant A")]
    BACK --> TB[("Tenant B")]
~~~

Critically, **tenant identity must be stamped by a trusted layer** from an authenticated principal. If Internet or internal clients can spoof `X-Scope-OrgID: tenant-b` (a header used by some backends) without an authenticating gateway overwriting it, callers can impersonate another tenant.

Never let a routing header act like a "password." Every request must bind cleanly to verified identity and verifiable policy.

### 7.3. Enforce AuthZ on Both Reads and Writes

A broken pattern:

~~~text
Client A ──(self-sets tenant=b)──> write receiver → tenant B dataset
                                           ↑
                            Query API tightly isolated
~~~

Even with strict query isolation, a misauthenticated writer injecting data into another tenant causes **data poisoning** and bogus alerts. Ensure:

- Authenticated senders mapped to allowlisted tenants.
- Source label validation and protection against spoofed metric families.
- Quotas on samples/s, active series, bytes, and request rates per backend capability.
- Monitoring on rejections/429s/remote-write backlogs to spot metric drops.
- Audit attribution anchored in verified identity, not self-reported labels.

### 7.4. Never Claim a Backend Is Secure Before Testing It

| Test | Expected Outcome |
| --- | --- |
| User A queries A's metrics | Allowed |
| User A queries a metric unique to B | Denied, or returns A's dataset excluding B |
| User A calls `/series`/`/labels` matching B | B's metadata never leaks |
| Sender A writes to tenant B | Rejected at write/auth boundary |
| User A alters the tenant header | Identity gateway overwrites or rejects |
| An admin token is compromised | Revocable, auditable, bounded blast radius |
| User A runs an expensive query | Quotas shield sibling tenants |
| User A queries via Grafana vs. direct backend | Identical policy enforcement |

Distinguish **HTTP 403** from **200 with an empty vector**: both can be valid depending on architecture, provided empty results stem from genuine **tenant partitioning** rather than missing samples or expired retention. Test using synthetic markers present exclusively inside tenant B.

### 7.5. Never Bundle Admin Permissions with Viewer Rights

A user allowed to query metrics must not implicitly be allowed to change tenant routing, read receiver tokens, edit rules/silences, delete another tenant's series, modify retention, or alter audit logs. Multi-tenant backends distinguish control-plane roles from data-plane roles—use product-specific IAM/RBAC rather than deriving admin privilege from a `tenant` sample label.

## 8. Architecture C: Sharing Only Approved Aggregate Data

### 8.1. The Problem

Teams A and B are barred from viewing each other's raw metrics. Yet an executive or coordination team needs overall availability and traffic across the **shared service**. Exposing both raw TSDBs would leak restricted details.

One pattern:

~~~mermaid
flowchart TB
    PA["Prometheus A: raw A"] --> RA["Approved recording metrics A"]
    PB["Prometheus B: raw B"] --> RB["Approved recording metrics B"]
    RA -->|"federation selector allowlist"| S["Shared aggregate Prometheus"]
    RB -->|"federation selector allowlist"| S
    S --> DS["Shared Grafana datasource"]
    UA["Team A users"] --> PA
    UB["Team B users"] --> PB
    UV["Approved viewers"] --> DS
~~~

Each source retains raw data privately; the aggregator ingests **only approved derived series**, and the broad audience only queries the aggregator.

### 8.2. Bounded-Label Recording Rules at the Source

Suppose raw metrics look like:

~~~text
http_requests_total{
  service="checkout",
  route="/api/orders/{id}",
  status="200",
  pod="checkout-7f9a",
  tenant="customer-a"
}
~~~

To share total service traffic (omitting `tenant`, `pod`, and `route`):

~~~yaml
groups:
  - name: approved-shared-kpis
    rules:
      - record: shared:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
      - record: shared:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
~~~

These recorded metrics are **Gauge rates (per second)**, not Counters to run `rate()` on a second time; they evaluate periodically into new series.

**Warning:** dropping the `tenant` label alone does not guarantee privacy. If a service serves a single customer, or total service volume is confidential, the aggregate can still leak sensitive details by inference. Verify data classification and enforce minimum-population disclosure policies where required.

### 8.3. Allowlisting via Federation

On the trusted aggregator:

~~~yaml
scrape_configs:
  - job_name: approved-federation
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="shared:http_requests:rate5m"}'
        - '{__name__="shared:http_errors:rate5m"}'
    static_configs:
      - targets:
          - team-a-prometheus.internal:9090
          - team-b-prometheus.internal:9090
~~~

`match[]` is a list of **metric selectors**, not PromQL expressions; multiple `match[]` entries form a union. `honor_labels: true` preserves upstream source labels on label conflict, assuming the source Prometheus sits inside a trusted boundary.

This acts as a **collection filter on the aggregator**, not an ACL locking down `/federate` on the source. If unauthorized callers can reach source `/federate`, they can pass broader selectors. Lock down source APIs via network/AuthN/AuthZ so only the approved aggregator scrape client can reach `/federate`.

### 8.4. Double-Counting Risk When Sources Have HA Replicas

If each domain runs two HA replicas ingesting identical data and the aggregator federates both:

~~~text
HA replica a: shared:http_requests:rate5m = 200
HA replica b: shared:http_requests:rate5m = 200
~~~

a naive `sum(shared:http_requests:rate5m)` returns 400 instead of 200. `sum without(replica)` **does not deduplicate**. You need an HA-aware query/backend layer, logical failover source selection, or an approved deduplicating aggregate publisher.

**Federation does not deduplicate HA samples automatically.** Never expand raw coverage simply by adding every HA replica to `targets` without solving identity and deduplication.

### 8.5. Compute SLIs from Summed Numerators and Denominators, Not Unweighted Ratio Averages

Suppose:

| Domain | Requests | 5xx | Error Ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 10 | 10% |
| B | 900 | 1 | 0.111% |
| Total | 1,000 | 11 | **1.1%** |

Averaging the two ratios \((10\% + 0.111\%)/2 \approx 5.06\%\) is **wrong** because traffic volumes differ.

At the shared layer (once each logical source is counted exactly once):

~~~promql
sum(shared:http_errors:rate5m)
/
sum(shared:http_requests:rate5m)
~~~

Ratios also require per-source completeness checks. If B vanishes from federation leaving only A's metrics, the formula returns **10%** rather than the fleet's true pre-outage 1.1%. Depending on which domain drops out, missing sources make SLIs look artificially healthy or artificially terrible. Raise an **observability degraded** signal rather than substituting 0 for missing sources.

### 8.6. Protecting Outbound Paths

Before adding any new federation link or remote write:

1. Verify whether prod metrics are ever permitted to flow toward dev or cross-region targets.
2. Verify TLS/mTLS and credentials for scrape clients and receivers.
3. Validate the recipient's endpoint, IP, trust domain, and data retention policy.
4. Audit label policies across raw, recorded, and alert outputs.
5. Check whether shared aggregates allow re-identification or violate privacy rules.
6. Verify HA deduplication, resolution/cadence, completeness, capacity, and query cost.
7. Document a cutoff/rollback procedure and deletion plan for propagated copies.

Never treat `shared` in a metric name as proof of approval—approval comes from the data owner and enforceable policy.

## 9. Grafana: Dashboard Viewers Differ from Datasource Query Callers

### 9.1. Three Permissions That Must Not Be Merged

~~~text
Folder/Dashboard permission: who can open this dashboard?
Datasource permission:       who can query this endpoint/datasource?
Backend data authorization:  does the endpoint scope datasets by principal/tenant?
~~~

Giving each team its own dashboard is merely a **presentation convention**. Anyone permitted to run arbitrary PromQL against a datasource pointing to a shared Prometheus can alter or strip label matchers. In Grafana, datasource permissions and label-based access control capabilities depend on edition, version, plan, and configuration. Never treat folder permissions as per-series security.

### 9.2. Permitted Datasource Matrix

| User | Dev Datasource | Staging Datasource | Prod Datasource | Aggregate Datasource |
| --- | --- | --- | --- | --- |
| Developer | Query own dev team | As needed | Deny | Approved |
| Tester | As needed | Query staging | Deny | Approved |
| Product on-call | Per owner | Per owner | Query approved prod scope | Approved |
| Executive | Deny | Deny | Deny | Query approved aggregates |
| Platform SRE | Per duty | Per duty | Break-glass / audit | Approved |

**Critical test:** log in using the lowest-privilege account, try **switching datasources**, and query a synthetic marker present exclusively in prod. Never use sensitive live production metrics as unauthorized probes. A user blocked from seeing a datasource in the UI might still hit the backend HTTP API directly—test the backend too.

### 9.3. Credentials Stored in Grafana Often Hold Broader Privileges Than the User

~~~text
User → Grafana session → Grafana backend
                            ↓ datasource secret
                         Prometheus API
~~~

If Grafana authenticates to Prometheus using a read-everything credential, user queries execute under the **datasource credential's scope**, not the user's narrower privileges. Restrict **who can query which datasource** alongside **backend dataset policies**. Never share one universal admin token across all teams expecting dashboard filters to enforce boundaries.

### 9.4. Grafana Organizations and Folders

Separating Grafana organizations or folders helps:

- Organize users, teams, and datasource inventories.
- Separate dashboards, alerts, and provisioned objects.
- Reduce accidental dev vs. prod dashboard edits.
- Enforce owner review workflows.

However, it **does not physically isolate** Prometheus TSDBs, remote storage, or backend URLs. If two organizations share the same backend credential and users hold direct backend network paths, cross-reading remains possible.

### 9.5. Direct URLs and Queries Outside Grafana

Never treat "disabling the Explore button" as a security boundary. Always check:

- Direct Prometheus HTTP API access from VPNs, clusters, or laptops.
- Grafana query API calls via issued user sessions or API tokens.
- Datasource URLs stored in application configurations.
- Query APIs on reused aggregators or remote backends.
- Kubernetes `port-forward`, `exec`, and Secrets RBAC.

The real test is that **unauthorized requests get rejected or the backend holds only permitted datasets**, regardless of which UI or client sends the call.

### 9.6. Datasource Provisioning Must Be Reviewed Like Security Config

If CI/Helm provisioning outputs:

~~~yaml
apiVersion: 1
datasources:
  - name: prod-metrics
    type: prometheus
    access: proxy
    url: https://prod-prometheus.internal.example
    isDefault: false
    editable: false
~~~

treat this as an illustrative **skeleton** without complete authentication. `editable: false` may stop UI users from modifying settings depending on roles, yet it never restricts who can query the datasource. Supply credentials via secret provisioning (never committed to Git), verify datasource permissions, and lock down backend networks.

## 10. Kubernetes and Prometheus Operator: Clarifying Selected Boundaries

### 10.1. Kubernetes Namespaces Are Not Prometheus Query Authorization

Kubernetes namespaces isolate objects, RBAC, quotas, and policies. Yet if Prometheus sits in `monitoring` with a Service/Ingress open cluster-wide, Pods in `dev` can hit its API unless blocked by NetworkPolicy and authorization.

~~~text
Kubernetes RBAC → governs reading/editing objects via the Kubernetes API
Prometheus HTTP → governs querying metrics via a web server
~~~

These are **two separate authorization systems**. A user barred from `kubectl get secret -n prod` can still read `prod_secret_related_metric` if it was ingested into Prometheus's queryable dataset over an open HTTP endpoint.

### 10.2. Example Prometheus CR for Production Sources

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: prod-prometheus
  namespace: observability-prod
spec:
  replicas: 2
  serviceAccountName: prometheus-prod
  serviceMonitorSelector:
    matchLabels:
      observability-scope: prod
  serviceMonitorNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
  podMonitorSelector:
    matchLabels:
      observability-scope: prod
  podMonitorNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
  ruleSelector:
    matchLabels:
      observability-scope: prod
  ruleNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
~~~

**This is a selector policy skeleton**, not a full deployment manifest; storage, retention, limits, images, Operator version, RBAC, TLS, and rules must be supplied by the platform. It illustrates how prod Prometheus selects **only CRs matching defined labels and namespaces** (assuming matching Operator watch permissions).

**Security point:** using Kubernetes labels as selectors does not make those labels immutable. Anyone allowed to edit **namespace labels or `metadata.labels` on `ServiceMonitor`/`PodMonitor`** can shift which CRs get picked up. Protect `metrics-boundary` and `observability-scope` labels with RBAC, admission policies, and strict ownership.

### 10.3. Example ServiceMonitor in an Approved Prod Namespace

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-prod
  namespace: checkout-prod
  labels:
    observability-scope: prod
spec:
  namespaceSelector:
    matchNames:
      - checkout-prod
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Suppose Kubernetes Namespace `checkout-prod` carries `metrics-boundary=prod`. The Prometheus CR selects this `ServiceMonitor` in **two layers**:

1. Prometheus's `serviceMonitorNamespaceSelector` selects namespaces holding `ServiceMonitor`s.
2. Prometheus's `serviceMonitorSelector` matches `metadata.labels` on the `ServiceMonitor` itself.

Next, **`ServiceMonitor.spec.namespaceSelector`** and `spec.selector` match **Kubernetes Services**—completely separate from selectors on the Prometheus CR. Confusing these layers can leave prod Prometheus missing targets or pulling unintended scopes; allowing unprivileged edits to broad `ServiceMonitor.spec.namespaceSelector` widens the blast radius.

### 10.4. `PrometheusRule` Also Carries Cross-Environment Risks

Suppose prod Prometheus uses:

~~~yaml
ruleSelector:
  matchLabels:
    observability-scope: prod
ruleNamespaceSelector:
  matchLabels:
    metrics-boundary: prod
~~~

A dev team permitted to create `PrometheusRule` objects—but unauthorized to stamp `observability-scope=prod`—**must be blocked** by admission/RBAC controls whenever that label defines trust. Kubernetes metadata labels do not verify whether the author truly represents production. A picked-up CR can inject fake alerts, duplicate recorded metrics, or heavy queries.

Never set `ruleSelector: {}` or `ruleNamespaceSelector: {}` in production just to "make a missing rule show up" without inspecting full scope; empty selectors can open selection cluster-wide under Operator semantics.

### 10.5. NetworkPolicy Restricting Access to Production Endpoints

Illustrative ingress policy—must be tailored to real cluster labels and CNI support:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-prod-query-gateway
  namespace: observability-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: prod-query-gateway
      ports:
        - protocol: TCP
          port: 9090
~~~

**Do not paste this policy blindly into production.** Verify that your CNI enforces `NetworkPolicy`, `podSelector` matches live Pods, legitimate traffic from Operator/config-reloader/probes/federation works, Ingress/LoadBalancer/port-forward paths are controlled, and matching egress rules exist.

`NetworkPolicy` filters network packets; it does not authenticate callers arriving through the gateway or enforce per-series AuthZ for authorized gateway users.

### 10.6. Kubernetes API RBAC

Audit permissions including:

~~~text
pods/get,list,watch
pods/portforward
pods/exec
services/get,list
secrets/get,list
servicemonitors/create,patch,update
podmonitors/create,patch,update
prometheusrules/create,patch,update
prometheuses/patch,update
~~~

Holders of `pods/portforward` or `pods/exec` in a production namespace may **reach HTTP endpoints or read mounted Secrets** directly, bypassing ingress policies. Audit those subresources—not merely Pod read access.

For service discovery, grant Prometheus ServiceAccounts **least-privilege** read access within permitted namespaces rather than `cluster-admin`. Operator permissions and Prometheus server runtime permissions differ; audit both.

### 10.7. Environment-Specific Secrets and Credentials

~~~text
dev scrape token       ≠ prod scrape token
dev Grafana credential ≠ prod Grafana credential
dev remote write key   ≠ prod remote write key
admin token            ≠ read-only query token
~~~

Store credentials in Kubernetes Secrets or an approved secret manager, mount read-only with strict file permissions/ownership, and support rotation and revocation. Never place tokens in metric labels, `external_labels`, Git Helm values, or alert annotations.

With two HA replicas, credential rotation must update **both replicas** cleanly; seeing two Pods in Ready state does not guarantee both are scraping successfully.

### 10.8. `ResourceQuota` Is Not Data Access Control

Namespace `ResourceQuota`/`LimitRange` and CPU/memory limits curb resource contention, yet **do not prevent** dev callers from querying prod if HTTP routes remain exposed. Conversely, strong data AuthZ does not stop an authorized user from issuing overly expensive queries—you still need query budgets, rate limits, and TSDB sizing.

### 10.9. Separating Clusters Fails If Remote Destinations Merge Data Together

You can isolate dev and prod Kubernetes clusters completely, yet configure both to remote-write into the same backend under one shared tenant identity or key. The backend then mixes **both datasets into a single query scope**, undoing upstream isolation.

Trace the full chain:

~~~text
Source cluster → ServiceAccount → scrape TSDB
              → remote write sender identity → receiver tenant
              → long-term storage → query/auth scope → Grafana
~~~

One weak link reopens cross-boundary data access.

## 11. HA and Sharding Do Not Equal Data Isolation

### 11.1. HA Replicas Hold the Same Dataset

~~~mermaid
flowchart LR
    T["Production targets"] --> A["prod-prometheus-a"]
    T --> B["prod-prometheus-b"]
    A --> TA[("TSDB A")]
    B --> TB[("TSDB B")]
    TA --> Q["HA-aware query"]
    TB --> Q
~~~

Both replicas **hold identical production data**. If developers can query either one, HA **does not improve read confidentiality**. HA improves availability while multiplying storage footprints (two volumes, remote copies).

### 11.2. Sharding Splits Targets for Capacity

~~~text
shard0 → production targets subset A
shard1 → production targets subset B
~~~

Anyone authorized across both shards sees the **union** of datasets. Even if someone only reached shard0 without seeing shard1, that is an accidental topology artifact—not a **durable authorization policy** when targets automatically rebalance between shards. Sharding shifts during scaling/migrations, so never equate shard IDs with tenant boundaries.

### 11.3. Topology of \(S\) Shards × \(R\) Replicas

With \(S=3\) shards and \(R=2\) replicas per shard:

\[
N_{\text{Prometheus}} = S \cdot R = 6.
\]

Each logical target maps to one shard while two replicas scrape it simultaneously. Stored metric copies scale with \(R\), requiring HA deduplication at query time. **Never assume running six Prometheus processes automatically establishes per-tenant isolation.**

### 11.4. Combining Isolation with HA and Sharding Correctly

Example:

~~~text
Trust domain PROD
  ├─ Shard 0: replica a + replica b
  └─ Shard 1: replica a + replica b

Trust domain DEV
  ├─ Shard 0: replica a + replica b
  └─ Shard 1: replica a + replica b
~~~

Separate **prod and dev at the trust-domain boundary first**. Inside each domain, choose shard and replica counts for capacity and availability. If a global tier spans both, grant it strictly to authorized principals with HA deduplication and completeness checks.

### 11.5. Alertmanager and Rulers Also Need Boundaries

Risks of sharing one Alertmanager:

- Alert labels/annotations expose internal services, tenants, or cluster identifiers.
- Alertmanager UI/API users can view alerts across teams.
- Users authorized to create silences or edit routes can suppress or misroute sibling teams' incidents.
- Misconfigured routing labels can deliver alerts to unauthorized chat channels or emails.

Depending on requirements, separate Alertmanager per trust domain or adopt a platform with enforced tenant/role isolation and guarded endpoints. Keep `PrometheusRule`/ThanosRuler operating within verified query scopes rather than running global rules across partial or unauthorized datasets.

## 12. Capacity, Noisy Neighbors, and Operational Cost of Isolation

### 12.1. One Shared Backend May Not Suit Every Tenant

Even with airtight AuthZ, a single tenant can:

- Push high sample rates or exploding label cardinality.
- Run multi-day `query_range` calls with tiny steps.
- Author expensive recording rules causing missed evaluations.
- Saturate remote-write receiver queues, compaction, or disk I/O.

True isolation therefore demands **resource quotas** or separate capacity pools. If your backend lacks per-tenant quotas, heavy workloads may require dedicated shards/instances or gateway rate limits.

### 12.2. Key Telemetry Signals to Monitor per Source

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_tsdb_head_series_created_total[5m])

rate(process_cpu_seconds_total[5m])

process_resident_memory_bytes

scrape_duration_seconds

scrape_samples_scraped
~~~

Self-metric names and labels depend on version; check live `/metrics` before writing rules. On a single Prometheus blending multiple environments, process-level metrics reflect **aggregate load** without isolating per-tenant share automatically—rely on metadata or ingest accounting in a multi-tenant backend for chargeback and quotas.

### 12.3. Forecasting Total Data Copies

Suppose 2 environments hold 500,000 logical active series each, with 2 HA replicas per domain:

~~~text
DEV:   500,000 × 2 = 1,000,000 series copies across two TSDBs
PROD:  500,000 × 2 = 1,000,000 series copies across two TSDBs
Total: 2,000,000 series copies (before aggregators/remote backends)
~~~

This counts **copies across TSDBs**, not deduplicated unique series. RAM, disk, and CPU do not scale purely linearly due to Go runtime overhead, WAL, compaction, query patterns, label lengths, retention, and load variance.

### 12.4. Capacity Admission Criteria

Before onboarding a new group onto a shared backend:

1. Estimate active series, samples/s, and churn from metric schemas.
2. Bound cardinality upstream (exclude raw user/request IDs).
3. Estimate query QPS/range/step and rule evaluation budgets.
4. Confirm backend quotas/limits for your running version.
5. Budget disk retention plus HA/remote replication costs.
6. Fault-inject an overloaded source in staging to verify sibling tenants keep their SLOs.

Never generate unbounded labels or heavy queries on production to "test isolation"—use bounded synthetic load in sandboxes.

## 13. Docker Compose Lab: Two Independent TSDBs Sharing Only One Aggregated Metric

### 13.1. Objectives and Limitations of the Lab

This lab demonstrates that **physical data boundaries** and **query access boundaries** are separate concepts:

- `dev-prom` holds a private metric residing solely in the dev TSDB.
- `prod-prom` holds a private metric residing solely in the prod TSDB.
- Both record an example approved `shared:health:score` metric.
- `shared-prom` scrapes **only the allowlisted aggregate metric** via `/federate`.
- Querying `shared-prom` reveals neither private metric.
- Because local host users can still curl the **dev/prod URLs directly**, the lab **does not provide** production AuthN/AuthZ on its own.

All numbers are **synthetic constants**, using zero secrets or customer data and scraping no real applications. Admin, lifecycle, and remote-write receiver APIs stay disabled. Run on a test host with Docker Compose and enough CPU/RAM for three Prometheus containers.

~~~mermaid
flowchart TB
    DR["dev rules: private-dev + approved KPI"] --> D["dev-prom / TSDB dev"]
    PR["prod rules: private-prod + approved KPI"] --> P["prod-prom / TSDB prod"]
    D -->|"federate allowlist shared metric"| S["shared-prom / TSDB shared"]
    P -->|"federate allowlist shared metric"| S
    S --> U["Shared query: approved KPI only"]
    H["Local host tester"] -->|"Sandbox only"| D
    H -->|"Sandbox only"| P
~~~

**Important:** host access to both dev and prod is intentional in the lab so learners can inspect datasets. Production must replace those direct open ports with real AuthN/AuthZ, network/tenant policies, or separate trust-domain endpoints.

### 13.2. Six-File Structure

~~~text
isolation-lab/
  compose.yaml
  dev.yml
  dev-rules.yml
  prod.yml
  prod-rules.yml
  shared.yml
~~~

No Python exporter, Go binary, OpenTelemetry Collector, or external app is needed. All recorded metrics are generated from `vector()` to avoid external data dependencies.

### 13.3. File `dev.yml`

~~~yaml
global:
  evaluation_interval: 10s
  scrape_interval: 15s
  external_labels:
    environment: dev
    source: dev-prom

rule_files:
  - /etc/prometheus/dev-rules.yml

scrape_configs: []
~~~

Dev Prometheus evaluates recording rules only into its own TSDB. `external_labels.environment`/`source` travel along with federated samples under standard semantics so the aggregator distinguishes sources; local queries on raw recordings will not necessarily show those labels.

### 13.4. File `dev-rules.yml`

~~~yaml
groups:
  - name: dev-private-and-approved
    interval: 10s
    rules:
      - record: lab_dev_private_jobs
        expr: vector(7)
        labels:
          classification: internal
          owner: dev-team
      - record: shared:health:score
        expr: vector(1)
        labels:
          service: sample-web
~~~

`lab_dev_private_jobs=7` is a synthetic Gauge representing neither real customers nor traffic. `shared:health:score=1` stands in as an **assumed approved** KPI for demonstration, not a production SLI. `shared:health:score` keeps sources distinct via external labels upon federation.

### 13.5. File `prod.yml`

~~~yaml
global:
  evaluation_interval: 10s
  scrape_interval: 15s
  external_labels:
    environment: prod
    source: prod-prom

rule_files:
  - /etc/prometheus/prod-rules.yml

scrape_configs: []
~~~

### 13.6. File `prod-rules.yml`

~~~yaml
groups:
  - name: prod-private-and-approved
    interval: 10s
    rules:
      - record: lab_prod_private_jobs
        expr: vector(99)
        labels:
          classification: restricted
          owner: prod-team
      - record: shared:health:score
        expr: vector(1)
        labels:
          service: sample-web
~~~

On prod, `lab_prod_private_jobs=99` serves as the private series. Both sources emit the same approved KPI name differentiated by `environment` and `source` external labels. Real infrastructure must review privacy even for aggregated metrics rather than relying on the `shared` prefix.

### 13.7. File `shared.yml`

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: approved-federation
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="shared:health:score"}'
    static_configs:
      - targets: ["dev-prom:9090", "prod-prom:9090"]
~~~

Shared Prometheus **does not** match `lab_dev_private_jobs` or `lab_prod_private_jobs`. Widening `match[]` to a wildcard would defeat the shared dataset's isolation goal; never deploy broader selectors in production without explicit approval.

`honor_labels: true` is used here because the sources are trusted Prometheus servers, keeping source `environment`, `source`, and business labels intact instead of letting federation scrape target `job`/`instance` labels rename them. It **provides zero** sample authentication, tenant isolation, or HA deduplication.

### 13.8. File `compose.yaml`

~~~yaml
services:
  dev-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/dev.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./dev.yml:/etc/prometheus/dev.yml:ro
      - ./dev-rules.yml:/etc/prometheus/dev-rules.yml:ro
      - tsdb-dev:/prometheus
    networks: [dev-net]
    ports:
      - "127.0.0.1:19090:9090"

  prod-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prod.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prod.yml:/etc/prometheus/prod.yml:ro
      - ./prod-rules.yml:/etc/prometheus/prod-rules.yml:ro
      - tsdb-prod:/prometheus
    networks: [prod-net]
    ports:
      - "127.0.0.1:19091:9090"

  shared-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shared.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shared.yml:/etc/prometheus/shared.yml:ro
      - tsdb-shared:/prometheus
    networks:
      - dev-net
      - prod-net
    ports:
      - "127.0.0.1:19092:9090"
    depends_on:
      - dev-prom
      - prod-prom

networks:
  dev-net: {}
  prod-net: {}

volumes:
  tsdb-dev: {}
  tsdb-prod: {}
  tsdb-shared: {}
~~~

**Three independent TSDB volumes**, sharing no writable WAL/Head. Two Docker networks illustrate separation: dev and prod sources do not share a single bridge network, while `shared-prom` attaches to both to scrape them. Still, all containers and loopback ports live on **one Docker host**, so host users can reach all three endpoints—**do not mistake this Docker network layout for complete security isolation**.

In production, pin image versions/digests, add AuthN/TLS, enforce network ingress/egress policies, and govern secrets cleanly; `latest` here is solely for readability.

### 13.9. Startup and Configuration Checks

~~~bash
docker compose up -d
docker compose ps

docker compose exec dev-prom \
  promtool check config /etc/prometheus/dev.yml
docker compose exec prod-prom \
  promtool check config /etc/prometheus/prod.yml
docker compose exec shared-prom \
  promtool check config /etc/prometheus/shared.yml

docker compose logs --tail=60 dev-prom
docker compose logs --tail=60 prod-prom
docker compose logs --tail=60 shared-prom
~~~

Port mapping:

~~~text
DEV:    http://127.0.0.1:19090
PROD:   http://127.0.0.1:19091
SHARED: http://127.0.0.1:19092
~~~

`depends_on` controls startup ordering only, not whether source Prometheus instances are Ready or have completed their first recording evaluations. If federation briefly shows `up=0` initially, inspect logs/targets and wait a couple of scrape intervals before jumping to conclusions.

### 13.10. Step A — Confirm Dev TSDB Contains Only Dev Data

At http://127.0.0.1:19090, query:

~~~promql
lab_dev_private_jobs

lab_prod_private_jobs

shared:health:score
~~~

Expect **7**, **empty vector**, and **1** once evaluated. On the dev server, querying `lab_prod_private_jobs` returns empty **because the dev TSDB does not contain that metric**, not because an AuthZ ACL blocked access.

### 13.11. Step B — Confirm Prod TSDB Contains Only Prod Data

At http://127.0.0.1:19091:

~~~promql
lab_prod_private_jobs

lab_dev_private_jobs

shared:health:score
~~~

Expect **99**, **empty vector**, and **1**, for the exact same dataset reason: prod TSDB lacks the dev metric. From the lab host, you can still reach **both URLs**; this does not prove dev users are blocked from prod.

### 13.12. Step C — Shared Sees Only Allowlisted Metrics

At http://127.0.0.1:19092:

~~~promql
shared:health:score
~~~

Expect **two series**, such as:

~~~text
{environment="dev",source="dev-prom",service="sample-web"} 1
{environment="prod",source="prod-prom",service="sample-web"} 1
~~~

Additional `job`/`instance` labels may appear per federation scrape semantics; do not insist on only those three labels. Verify source identity:

~~~promql
count by (environment, source) (
  shared:health:score
)
~~~

Expect **1 series** for dev and **1 series** for prod.

Next:

~~~promql
lab_dev_private_jobs

lab_prod_private_jobs
~~~

Both **must return empty** on Shared. Because `match[]` selects **only** `shared:health:score`, private metrics are never ingested into the aggregator TSDB. Inspect other rules/scrape jobs if modifying the lab.

### 13.13. Step D — Federation Health Differs from Privacy

On Shared:

~~~promql
up{job="approved-federation"}

sum(up{job="approved-federation"})
~~~

Expect **2** federation targets UP when both sources are reachable. Note:

- `up=1` does not prove every source raw metric is accurate.
- `up=1` does not prove the allowlisted aggregate passed privacy review.
- `up=1` does not prove users cannot bypass and hit dev/prod directly; host ports are still open.
- `up=1` confirms only that the latest scrape HTTP request succeeded.

Never equate **source health**, **coverage**, and **authorization**.

### 13.14. Step E — Prove Dataset Separation Is Not Identity Authorization

From the lab host, run:

~~~bash
# All three endpoints listen on loopback for verification convenience.
curl --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_dev_private_jobs'

curl --get 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=lab_prod_private_jobs'

curl --get 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=lab_prod_private_jobs'
~~~

Expected:

~~~text
DEV URL:    query dev private  → value 7
PROD URL:   query prod private → value 99
SHARED URL: query prod private → empty vector
~~~

**Accurate interpretation:** Shared TSDB **restricted ingested data**. However, the unauthenticated host user can still reach both upstream sources. Proving dev users **cannot** query prod requires configuring and testing **AuthN/AuthZ/network boundaries**. Never write "dev user received 403 denied" in lab notes when no gateway exists.

### 13.15. Step F — Simulate Losing One Source Without Calling It a Privacy Event

In the isolated lab:

~~~bash
docker compose stop prod-prom
~~~

After a few scrapes, on Shared:

~~~promql
up{job="approved-federation"}

count by (environment) (
  shared:health:score
)
~~~

`up{instance="prod-prom:9090"}` drops to 0; `environment="prod"` samples stop updating and vanish from instant vectors once lookback/staleness expires, while `environment="dev"` stays visible.

**Takeaway:** losing one source leaves Shared with partial population; seeing valid dev data does not mean a cross-environment SLI is complete. Never fill missing prod values with 0 when actual state is No Data. Restart prod:

~~~bash
docker compose start prod-prom
~~~

Because its named volume persists, `prod-prom` retains earlier local history with a gap during downtime. Federation does not automatically backfill missed samples.

### 13.16. Step G — Clean Up the Lab

~~~bash
docker compose down
~~~

By default this **preserves named volumes**. If you want to delete synthetic lab data, confirm the Compose project/volumes are strictly disposable and follow internal rules; never mix production TSDB/WAL deletion commands into lab guides.

### 13.17. Summary Results Table to Record

| Test | Dev TSDB | Prod TSDB | Shared TSDB |
| --- | --- | --- | --- |
| `lab_dev_private_jobs` | 7 | Empty | Empty |
| `lab_prod_private_jobs` | Empty | 99 | Empty |
| `shared:health:score` | 1 | 1 | Two series with distinct labels |
| Prod source stopped | Local dev unaffected | Stops recording new samples | Prod aggregate ages out |
| Host local user can query? | Yes | Yes | Yes |
| Per-user AuthZ enforced? | **No** | **No** | **No** |

**Lab conclusion:** three independent Prometheus servers cleanly separate raw datasets and expose only allowlisted aggregates. Achieving true **user audience isolation**, however, demands identity, authorization, and network boundaries—this lab verifies where data lives, not multi-tenant AuthZ enforcement.

## 14. Migration: Moving from One Shared Prometheus to Protected Data Domains

### 14.1. Starting State and Target State

Suppose:

~~~text
Current:
  Single Prometheus TSDB
    ├── env=dev
    ├── env=staging
    └── env=prod

Target:
  DEV Prometheus/TSDB      → dev callers, dev data
  STAGING Prometheus/TSDB  → QA callers, staging data
  PROD Prometheus/TSDB     → prod on-call, prod data
  SHARED aggregates        → approved users/data only
~~~

Switching a Grafana datasource URL **neither moves historical data** to the new TSDB nor revokes old access paths on the shared legacy Prometheus. During migrations, major exposure risks often lurk on **both the legacy store and historical copies**, not just the new architecture.

### 14.2. Phase 0 — Inventories and Data Mapping

Before making changes:

1. Inventory potentially sensitive metric families and labels; **avoid exporting bulk raw values** unnecessarily.
2. Map each scrape target to its true trust domain using trusted ownership rather than self-reported labels.
3. List all `ServiceMonitor`/`PodMonitor`/SD definitions and who has write permissions on them.
4. Identify recording/alerting rules reading inputs across multiple environments.
5. Map Grafana datasources, dashboards, Alertmanager routes, and Query API clients.
6. Inventory federation links, remote write/read endpoints, backups/snapshots, query caches, and long-term stores.
7. Lock down classification, residency, retention, access matrices, and RTO/RPO targets.
8. Capture baseline series/s, scrape sample counts, CPU/RAM/IOPS, and query/alert SLOs.

The output of this phase must be a **data flow and authorization map**, not just a Pod inventory.

### 14.3. Phase 1 — Stand Up Isolated Targets

- Deploy dedicated Prometheus TSDBs and retention settings for dev, staging, and prod.
- Bind dedicated ServiceAccounts, Secrets, query endpoints, and network policies.
- Restrict each instance to scrape targets solely within its approved domain.
- Separate remote-write receiver tenant identities, destinations, and credentials.
- Create per-domain recording/alerting rules with explicit owners.
- Restrict modification rights on `ServiceMonitor`/`PrometheusRule`/`Prometheus` CRs.
- Add independent self-monitoring to catch collector or gateway outages.

**Never** share one writable TSDB volume across multiple Prometheus instances to "keep history"; each Prometheus needs its own WAL, Head, and blocks.

### 14.4. Phase 2 — Controlled Dual Run

Run legacy and new instances in parallel to compare:

~~~text
Old: single Prometheus   ← dev+staging+prod targets
New: dev/staging/prod    ← partitioned targets per domain
~~~

Risks:

- Exporters receive doubled scrape HTTP traffic.
- If old and new both remote-write into the same backend without distinguishing labels, duplicate samples corrupt KPIs.
- If both fire identical alert rules, notifications duplicate.
- Queries spanning both old and new double-count totals.
- Legacy Prometheus remains a **shared raw store** that must stay locked down even as users migrate to new dashboards.

Define source identities, alert routing, and cutover rules clearly. Never compute global SLIs across overlapping old and new datasets without deduplication.

### 14.5. Phase 3 — Cut Over Query Permissions and Dashboards

1. Create distinct dev, staging, and prod datasources with separate credentials/tenant identities.
2. Re-point dashboards to the matching datasource per owner and environment.
3. Point shared dashboards strictly to the aggregate-only datasource.
4. Execute **negative tests**: confirm developers cannot query prod and executives cannot query raw metrics.
5. Audit all read surfaces: UI, HTTP API, port-forward, federation, and remote backends.
6. Confirm CI/job service accounts drop legacy privileges.
7. Revoke query access to the shared legacy Prometheus for everyone no longer requiring it.
8. Never declare migration finished solely because dashboards render green charts.

### 14.6. Phase 4 — Policy-Compliant Historical Retention

New Prometheus instances record samples starting from turn-up; they do not automatically import history from the legacy Prometheus. Strategies:

- Keep legacy Prometheus in **quarantined read-only mode** until retention expires, restricted solely to authorized historical readers.
- Query historical long-term storage via **enforced tenant/environment policies**, avoiding shared all-access credentials.
- If migrating TSDB blocks via supported tools, preserve ownership and provenance—never leak prod blocks into dev storage.
- Reconcile timestamps, labels, Counter resets, and schema shifts across cutover.
- Govern snapshots, backups, and exports of legacy TSDB with policy-aligned purging and retention.

**Changing `environment` or `tenant` labels changes time-series identity** when stamped as sample labels, splitting historical graphs at the cutover point. Never hand-edit live TSDB blocks or WAL files to rewrite labels.

### 14.7. Phase 5 — Decommission Legacy and Plan Rollback

An approved rollback plan must document:

- Exactly who would regain legacy query access if triggered?
- Would rolling back recreate an out-of-policy shared dataset?
- Can samples already pushed to the new backend be revoked or cleaned up?
- Would recordings or alerts go blind or double-count during rollback?
- Does traffic/sample coverage remain intact if one source turns off?

If rollback requires reopening raw prod visibility to developers, that is not a "harmless technical rollback"—it demands **explicit security sign-off**.

### 14.8. Illustrative Migration Timeline

| Milestone | Activity | Exit Gate |
| --- | --- | --- |
| T0 | Inventory and data classification | Owners, permissions, and retention approved |
| T1 | Provision isolated stores, ingress, and auth | AuthN, network, and policies verified pre-ingest |
| T2 | Isolated dual run | Raw scrapes accurate without double-counting |
| T3 | Canary queries and alerts | Positive and negative tests PASS |
| T4 | Cut over dashboards and API callers | Legacy and direct bypass paths closed |
| T5 | Lock down legacy permissions | Audits and credential revocations PASS |
| T6 | Complete retention and cleanup | Data-copy inventory and deletion confirmed |

This is an **ordered sequence**, not a fixed schedule transferable unchanged to every organization.

## 15. Security Verification: Both Permitted and Denied Tests Are Mandatory

### 15.1. Build a Synthetic Fixture Set

In an authorized test environment with real AuthZ enforced, seed three metrics containing **no real business data**:

~~~text
lab_dev_only_marker{scope="dev"}      11
lab_prod_only_marker{scope="prod"}    22
lab_shared_approved_marker            33
~~~

Place them inside their respective stores/tenants. Querying a non-existent metric proves only absence at that moment—**never** policy enforcement if bypass routes remain open. Always send denial checks against **the exact endpoint/store actually holding the series**.

### 15.2. Positive / Negative Test Matrix

| Identity + Entrypoint | Query | Expected Outcome |
| --- | --- | --- |
| Dev credential → dev query | `lab_dev_only_marker` | Returns 11 |
| Dev credential → prod query | `lab_prod_only_marker` | **Denied** |
| Prod on-call → prod query | `lab_prod_only_marker` | Returns 22 |
| Executive → shared query | `lab_shared_approved_marker` | Returns 33 |
| Executive → prod query | `lab_prod_only_marker` | **Denied** |
| Dev → prod `/series` | `match[]=lab_prod_only_marker` | **Denied**, zero metadata leakage |
| Dev → prod `/labels` | No PromQL expression | **Denied** per policy |
| Dev sender → prod write endpoint | Synthetic dev series | **Denied** |
| Admin → approved maintenance API | Under change ticket | Permitted with audit log |
| Unauthenticated → any protected query | — | 401/403 per gateway |

If a multi-tenant backend returns **HTTP 200 with an empty vector** for out-of-tenant series, that may be correct behavior **when tenant A's query engine genuinely cannot view tenant B**. Against a prod-specific endpoint holding the marker, however, a dev credential must still be rejected or locked to dev scope—never assert purely on "empty response."

### 15.3. Bypass Paths to Test

In an authorized sandbox, inspect:

- Public Ingress/FQDN and internal Service URLs.
- Pod IPs, NodePorts, or LoadBalancers bypassing the gateway.
- Direct Prometheus HTTP APIs vs. Grafana query APIs.
- `/api/v1/query`, `/api/v1/query_range`, `/series`, `/labels`, `/metadata`, and `/federate`.
- Long-term/remote-read APIs and Alertmanager APIs.
- Kubernetes `pods/portforward`, `pods/exec`, RBAC, and Secrets.
- Remote-write/OTLP receivers tested with a mismatched tenant sender identity.
- Proxy URL rewrites, alternate ingress hosts, and client-forged headers.

Never perform unauthorized penetration testing in production—run approved test accounts and synthetic markers inside planned test windows.

### 15.4. Record Observed Evidence Faithfully—Never Assume 403

Sample evidence record:

~~~text
Test ID: DATA-ISO-07
Principal: dev-test-user
Entrypoint: prod-query.example.internal (approved sandbox)
Method: GET /api/v1/query
Query: lab_prod_only_marker
Expected: 403 (gateway policy for wrong environment)
Observed: 403
Timestamp: 2026-xx-xxT...
Policy version: <commit-id>
Backend: prod-prometheus-test
Reviewer: <approved-owner>
~~~

This is a **report template**, not output from the Docker Compose lab above (which has no auth gateway). If observed returns 200 with value 22, record **FAIL / isolation breach**—never tweak a dashboard filter to cover it up.

### 15.5. Verify Directly Against Stored History

A series with older samples might drop out of instant vectors while remaining inside local TSDB retention. Always test:

- Instant queries.
- Range queries spanning the marker timestamps.
- `/series` and `/label/.../values`.
- Remote backend and historical queries.
- Query caches and exports where applicable.

Never cite an empty instant query as proof no historical samples remain.

### 15.6. Test Integrity, Not Only Confidentiality

If a dev client can inject series into the prod dataset, integrity fails even if dev cannot read prod back. Test:

- Remote-write receiver tenant identity enforcement.
- Collector/exporter source attribution and allowed labels.
- `ServiceMonitor`/`PodMonitor` ownership and namespace selectors.
- `PrometheusRule` write permissions and alert routing.
- Restrictions on admin and delete endpoints.
- Cardinality quotas.

Never send synthetic test writes into production receivers; test against isolated receivers with small quotas and clean up per procedure.

### 15.7. Verify Availability and Noisy-Neighbor Resistance

A multi-tenant backend may isolate reads strictly while still sharing query schedulers or ingesters. Run bounded benchmarks:

~~~text
Tenant A: agreed peak query QPS
Tenant B: latency SLO stays within error budget
Receiver: quota/rejection counters increment as expected
Query:    timeout/concurrency/sample caps enforce cleanly
Rules:    no significant missed evaluations
~~~

Targets must reflect real system benchmarks. Never issue `{__name__=~".+"}` against large production TSDBs just to test limits.

## 16. Case Studies: What Happens When Isolation Is Half-Built?

### 16.1. Case 1 — Right Dev Dashboard, Wrong Datasource

**Observed:** the dev dashboard filters strictly on `environment="dev"`, yet a developer opens Explore and queries `environment="prod"`.

**Root cause:** Grafana folder permissions differ from datasource/backend authorization. A single shared Prometheus stores dev + prod with no per-env query AuthZ.

**Fix:** separate TSDBs or enforce proxy identity policy / tenant-aware backends; block direct bypass paths and verify with negative tests. Never rely on hiding Explore.

### 16.2. Case 2 — Separate Clusters Sharing One Remote Tenant

**Observed:** dev and prod run in separate Kubernetes clusters, yet the remote backend datasource returns both environments together.

**Root cause:** shared remote-write credentials or identical tenant identity merged both streams at the receiver.

**Fix:** assign distinct receiver tenants/identities, strip client-supplied tenant headers at the gateway, and assess historical blocks already mixing data plus exposed query access.

### 16.3. Case 3 — Modified Namespace Label Lets Prod Scrape Dev Targets

**Observed:** production target counts jump unexpectedly after a dev deployment.

**Root cause:** users with edit rights on Namespace/`ServiceMonitor` metadata added labels matching `serviceMonitorNamespaceSelector` and `serviceMonitorSelector`.

**Fix:** protect trust-boundary labels with admission controllers/RBAC, audit Operator target selection, and isolate scrape credentials and egress. Seeing `up=1` does not verify a target sits in the right trust domain.

### 16.4. Case 4 — Shared Aggregator Ingests Unapproved Raw Metrics

**Observed:** an executive datasource can query `http_requests_total{tenant="customer-a"}`.

**Root cause:** federation `match[]` was widened to a broad selector or remote write routed raw streams into the shared tenant.

**Fix:** quarantine the aggregator, revert the allowlist, audit approvals, inspect retention/remote copies and access logs, and reopen only after synthetic negative tests PASS.

### 16.5. Case 5 — Two HA Replicas Double Shared KPIs

**Observed:** global RPS doubles after enabling HA on a source cluster.

**Root cause:** the aggregator or query layer sums both A/B replicas; `sum without(replica)` does not deduplicate values.

**Fix:** implement HA-aware deduplication or failover selection, verify identity labels, numerators, denominators, and full global SLIs. Never hardcode division by 2—one replica can fail at any time.

### 16.6. Case 6 — Lost Shard Makes Global SLI Look Artificially Healthy

**Observed:** a regional production outage causes the global 5xx ratio to drop abnormally low.

**Root cause:** surviving shards continue reporting without flagging missing expected population. Missing data ≠ zero traffic.

**Fix:** build coverage/inventory alerts per logical region/shard, surface an observability-degraded state, require complete sources for ratios, and mark SLIs invalid when mandatory contributors disappear.

### 16.7. Case 7 — Shared Aggregate Still Reveals a Single Tenant

**Observed:** a service serves only one enterprise customer, and shared dashboards publish total requests/revenue for that service without a `tenant` label—yet outsiders know which customer owns it.

**Root cause:** dropping direct labels for minimization failed to account for single-cohort inference risk.

**Fix:** require data-owner approval on grouping granularity, minimum-population thresholds, time coarsening, or rounding/suppression; keep the metric private if policy forbids disclosure.

### 16.8. Case 8 — Query Path Has AuthZ, Yet `port-forward` Bypasses It

**Observed:** dev gets HTTP 403 at the gateway, yet holds `pods/portforward` in `monitoring-prod` and tunnels straight into Prometheus.

**Root cause:** control-plane Kubernetes RBAC left bypass routes around the gateway policy.

**Fix:** audit RBAC subresources (`pods/portforward`, `pods/exec`), restrict Operator break-glass rights, enforce NetworkPolicy + backend HTTP AuthN, and audit Kubernetes events. A 403 at the gateway proves nothing if tunnels bypass it.

### 16.9. Case 9 — Historical Data Lingers in Backups After Splitting Access

**Observed:** the legacy Prometheus stops scraping prod, yet old snapshots still hold raw prod labels.

**Root cause:** new source isolation does not retroactively clean historical copies.

**Fix:** build a data-copy inventory, apply retention/purge policies, revoke legacy credentials, audit remote backends/Grafana exports/logs, and record verified scope cleanly—never corrupt live WAL/blocks with unapproved manual deletes.

### 16.10. Case 10 — One Tenant Starves Another's Queries

**Observed:** user A runs a legitimate massive query and user B's dashboards time out, even though zero data leaked across tenants.

**Root cause:** confidentiality isolation does not guarantee capacity isolation.

**Fix:** enforce per-principal/tenant budgets at the gateway/backend, separate compute/I/O query pools, benchmark, and optimize recording rules/cardinality rather than labeling every heavy query an attack.

## 17. Runbook: Handling Data-Isolation Breaches or Rollout Errors

### 17.1. When a User Reads Out-of-Scope Metrics

**Goal:** halt further exposure, preserve evidence, and fix root causes without wrecking live monitoring.

1. **Log the facts:** principal, endpoint, query, affected metric identity, timestamp, and data classification.
2. **Scope active read paths:** Grafana proxy, direct Prometheus, Service/Ingress, `kubectl port-forward`, federation, remote backends, backups/exports.
3. **Verify real access:** reproduce using a test account with matching role and a synthetic marker; never ask reporters to paste live sensitive data into chat.
4. **Contain exposure:** tighten network ACLs, revoke tokens, and close unauthorized query paths under incident change control while preserving essential monitoring.
5. **Preserve logs:** gateway/IAM, Grafana API, Kubernetes audit, Prometheus configs, and backend logs—protecting query logs themselves if they captured PII.
6. **Assess affected scope:** exposed series, time ranges, and tenants; do not claim external exfiltration without evidence.
7. **Fix root cause:** isolate datasets or enforce server-side AuthZ rather than hiding dashboard panels.
8. **Audit every bypass:** `/query`, `/query_range`, `/series`, `/labels`, `/federate`, `port-forward`, remote storage, and shared credentials.
9. **Handle historical copies:** snapshots, caches, exports, and policy deletion/retention; rotate any exposed secrets.
10. **Follow up:** convert negative checks into CI/staging tests with owners and review deadlines.

### 17.2. When Dev Data Gets Labeled as Prod

1. Trace true source identity via scrape configs, SD metadata, Pod IP, namespace, and service owners.
2. Inspect `honor_labels` settings and label-conflict precedence.
3. Check whether dev users can modify Kubernetes labels, charts, or `ServiceMonitor` metadata to spoof `prod`.
4. Quarantine the offending emitter and preserve evidence.
5. Identify affected recording rules, alerts, dashboards, and SLOs calculated from the poisoned samples.
6. Enforce trusted environment labeling via admission policies and separate scrape boundaries.
7. Watch series churn across both raw and derived historical metrics rather than checking only current samples.
8. Add regression tests proving sandbox targets cannot be scraped under prod ownership.

### 17.3. When the Shared Aggregator Holds Non-Allowlisted Raw Data

1. Restrict unauthorized audience access or pause ingestion per incident plan.
2. Inspect federation `match[]`, `remote_write` `write_relabel_configs`, and recording rule outputs.
3. Check whether source raw endpoints are directly reachable.
4. Catalog all raw metric families, labels, and timeframes ingested into the shared TSDB.
5. Trace downstream copies across Grafana, remote stores, backups, and notifications.
6. Restore the allowlist and approved aggregate schemas in GitOps.
7. Confirm shared query/labels/series APIs expose no new raw data; remediate history per retention/deletion policy.
8. Obtain fresh data-owner sign-off before reopening query access.

### 17.4. When a Migration Cuts Dashboard Numbers in Half

Separate intentional policy blocking from broken **data completeness**:

~~~promql
# A query local to one shard or environment sees only its slice.
sum(rate(http_requests_total[5m]))
~~~

Check:

- Is the Grafana datasource pointing to dev, prod, or shared?
- Did an expected shard or environment drop out of this metric?
- Did federation/remote-write filters drop the numerator or denominator?
- Did old + new sources or HA replicas double-count previously?
- Did adding `environment="prod"` intentionally narrow an old global KPI?
- Is history split across legacy vs. new TSDB around the cutover timestamp?

Never reopen raw prod access to everyone just to "fix" an aggregate graph—restore proper population coverage under an approved aggregate query and role scope.

### 17.5. When Merging Tenants Overloads the Query Engine

1. Measure pressure: Head series, series churn, samples/s, query latency, CPU/RAM/IOPS, and missed rule evaluations.
2. Attribute heavy workloads via tenant quotas/cost logs cleanly under privacy rules.
3. Bound query ranges/steps, timeouts, and concurrency per SLO without dropping critical monitoring.
4. Separate query tiers or ingest shards **within** tenant boundaries if needed.
5. Move outlier large tenants onto dedicated resource pools or instances.
6. Verify tenant B keeps SLOs while tenant A runs at approved peak load.
7. Update capacity forecasts and review high-cardinality instrumentation approvals.

### 17.6. When a Team Requests Temporary Out-of-Scope Access

Break-glass workflow:

~~~text
Request (purpose, scope, expiration)
   ↓
Approval by data owner / security
   ↓
Identity-bound temporary permission
   ↓
Audit logging, minimal dataset/query path
   ↓
Automatic expiry / revocation
   ↓
Post-incident review & evidence
~~~

Never paste shared prod Prometheus passwords into docs or chat. Never leave a permanent "temporary" admin datasource behind after an incident. Provide **anonymized/approved aggregates** instead of raw TSDB access whenever that meets the need.

### 17.7. Quick Troubleshooting Matrix

| Symptom | Hypothesis | Verification Action |
| --- | --- | --- |
| Dev queries prod through Grafana | Shared datasource / overly broad permissions | Inspect user roles, datasource AuthZ, direct URLs |
| Gateway returns 403 for dev, Pod IP returns 200 | Backend bypass | Audit NetworkPolicy, RBAC, Ingress, `port-forward` |
| Raw prod appears on Shared | Overly wide federation/write selectors | Inspect `match[]`, `remote_write`, source metrics |
| Prod Prometheus scrapes dev targets | SD/label/`ServiceMonitor` scope leak | Check Operator selectors and Namespace metadata |
| Tenant A writes metrics under Tenant B | Weak receiver / spoofed identity | Check authenticated tenant mapping and quota logs |
| Team B queries show No Data post-split | Partial dataset or missing rules | Check scrape targets, rule evaluation, query scope |
| Global RPS doubles (2×) | HA or dual-run double counting | Query grouped by `replica`/`source` |
| Global SLI improves suddenly when a shard dies | Missing population | Check source coverage and missing-shard alerts |
| Shared aggregate too granular | Failed privacy review | Check group sizes, cardinality, suppression rules |
| Prod credentials still work from dev | Reused shared token | Secret inventory, rotation, IAM bindings |
| User removed from Grafana still reads prod | Direct query token or `port-forward` | Negative tests across every entrypoint |
| Legacy Prometheus still serves raw prod | Legacy TSDB/datasource unquarantined | Review migration phase, retention, backups |
| One tenant times out everyone's queries | Noisy neighbor | Per-tenant budgets and compute isolation |
| Read-only users can hit Admin API | Missing privilege separation | Inspect CLI flags and gateway route rules |
| Alertmanager leaks cross-team annotations | Shared alert scope/routing | Check viewer permissions and notification routing |

### 17.8. Mandatory Stop Gates

Do not go live if:

- Negative tests from dev user → prod backend fail to deny or scope tightly.
- Nobody can explain exactly which Prometheus selects a given `ServiceMonitor`/`PodMonitor`.
- Someone altering Kubernetes namespace labels can hijack tenant ownership.
- The shared aggregate dataset still contains unapproved raw metrics.
- Uncontrolled bypass paths exist around the query gateway.
- Legacy Prometheus access or old backend tokens cannot be cleanly revoked.
- No policy governs cross-copied historical data or backups.
- Global SLIs compute silently over partial datasets without an `observability degraded` alert.
- Shared Prometheus resources lack required noisy-neighbor protections.

## 18. Implementation and Verification Checklist

### 18.1. Data Governance and Ownership Goals

- [ ] Trust domains documented by environment, team, tenant, and region.
- [ ] Explicit data owners and classification assigned for raw, recorded, and aggregate metrics.
- [ ] Read/write/config/admin permission matrix defined across human and workload identities.
- [ ] `environment` and `tenant` labels treated purely as metadata, never credentials.
- [ ] Secrets, PII, and dynamic request IDs excluded from labels and annotations.
- [ ] Retention, data residency, and backup policies set per trust domain.
- [ ] Shared aggregates passed privacy and business owner approval.

### 18.2. Collection and Write Permissions

- [ ] Dev Prometheus cannot scrape out-of-scope prod targets.
- [ ] Authoritative source controls govern `job`/`instance`/`environment` labels.
- [ ] `ServiceMonitor`/`PodMonitor` selectors, namespace selectors, and discovery rules audited.
- [ ] Permissions to edit namespace metadata labels restricted via RBAC/admission control.
- [ ] Scrape ServiceAccounts and tokens kept minimal and domain-specific.
- [ ] `honor_labels` enabled only on trusted sources with clear justification.
- [ ] Remote-write/OTLP receivers authenticate senders and enforce tenant mappings.
- [ ] Quotas, cardinality caps, and unexpected-ingest alerts configured.

### 18.3. Query / API / Metadata Access

- [ ] Dev credentials blocked from querying prod across every entrypoint.
- [ ] Executives query only approved aggregates, never raw series.
- [ ] Grafana datasource permissions audited separately from folder permissions.
- [ ] Query gateway/AuthZ covers instant, range, `/series`, `/labels`, and `/metadata`.
- [ ] NetworkPolicy, Ingress, Service, and `port-forward` bypasses tested and blocked.
- [ ] Clients cannot forge or self-assert tenant headers.
- [ ] HTTP TLS certificates, identity proxies, and secret rotation verified active.
- [ ] Admin, lifecycle, and write endpoints separated from read-only roles.
- [ ] Positive and negative synthetic tests executed with recorded evidence.

### 18.4. Operational Isolation and Data Accuracy

- [ ] HA replicas never double-count KPIs; alerts deduplicate properly.
- [ ] Sharding is never relied upon as an implicit tenant boundary across dynamic target assignments.
- [ ] Global SLI numerators and denominators verify full expected source population.
- [ ] Shared aggregators ingest strictly allowlisted approved recording rules.
- [ ] High-load tenants have resource isolation or quotas protecting sibling SLOs.
- [ ] Recording and alerting rules match exact query scopes with bounded labels/cardinality.
- [ ] Collector, query, and remote-write failures trigger independent alerts without coercing No Data to 0.
- [ ] Query/audit logs record principals while shielding secrets/PII per policy.
- [ ] Remote backends, backups, and caches uphold matching authorization boundaries.

### 18.5. Migration and Rollback

- [ ] Legacy Prometheus and all downstream copies inventoried.
- [ ] Dual runs isolated to prevent double-counting old + new series.
- [ ] Cutover timing and change authority captured in GitOps/tickets.
- [ ] Dashboards and alerts re-pointed cleanly to scoped datasources.
- [ ] Legacy tokens revoked or quarantined cleanly.
- [ ] Historical queries routed properly without exposing prod data to dev.
- [ ] Rollback procedures avoid opening raw prod permissions arbitrarily.
- [ ] Post-cutover integrity, coverage, and alert routing verified.

## 19. Self-Check Questions and Exercises

### 19.1. Concept and Scenario Questions

1. Why is `environment="prod"` a label rather than an ACL?
2. Does a developer seeing only a dev dashboard guarantee they cannot query prod metrics? Why or why not?
3. Contrast dataset isolation against query authorization.
4. Does an isolation domain always correspond to one Kubernetes namespace?
5. Does "tenant" always mean "team"?
6. When is a `team` label sufficient for reporting without separating TSDBs?
7. Give three situations demanding stronger raw-metric isolation than dashboard filters.
8. How does authentication differ from authorization and TLS?
9. Does Prometheus's built-in Basic Auth provide native per-series RBAC?
10. Which endpoints besides `/api/v1/query` expose metric metadata?
11. Is `/federate` a read access surface that needs restriction?
12. Does an aggregator's federation `match[]` stop other callers from querying raw source metrics directly?
13. Why can a recorded metric omitting the `tenant` label still be sensitive?
14. If two TSDBs are separate yet share one full-access token, are user audiences actually isolated?
15. What happens if dev and prod run in separate Kubernetes clusters yet remote-write under a shared tenant ID?
16. Why must clients never supply unvalidated tenant headers without an authenticating gateway?
17. Does every PromQL-compatible backend support multi-tenant AuthZ automatically?
18. Why does enforcing permissions on write paths matter?
19. How does backend data break if a dev exporter emits `environment=prod`?
20. How does `honor_labels: false` resolve conflicts between target and sample labels?
21. What risk arises from enabling `honor_labels: true` against an untrusted exporter?
22. What two selector tiers in Prometheus Operator determine which `ServiceMonitor` gets selected?
23. Does `ServiceMonitor.spec.namespaceSelector` match `ServiceMonitor` namespaces or Service target namespaces?
24. What can anyone able to edit the Kubernetes Namespace label `metrics-boundary=prod` disrupt?
25. Why doesn't `NetworkPolicy` enforce per-series authorization for users already past the gateway?
26. How should `pods/portforward` be evaluated inside the threat model?
27. Does denying Kubernetes RBAC `get/list/watch` on Pods automatically block Prometheus's HTTP Query API?
28. Do Grafana folder permissions automatically govern datasource permissions?
29. Whose query scope gets widened when a Grafana datasource uses a shared broad credential?
30. Why does disabling the Explore UI fail to prove a boundary is secure?
31. What problem does HA replication solve that data isolation does not?
32. Is target sharding safe to use as a tenant boundary when targets rebalance?
33. With 3 shards × 2 replicas, how many Prometheus processes run?
34. Why doesn't `sum without(replica)` perform HA deduplication?
35. What information leaks can arise from a shared Alertmanager?
36. If a new prod datasource lacks historical data right after cutover, where might it reside?
37. Why can dual-run migrations double-count metrics?
38. If the legacy Prometheus still holds raw data, is revoking Grafana permissions enough?
39. When does a query returning an empty vector fail to prove authorization?
40. What response should a dev → prod query test produce when policy requires denial?
41. Why must verification test `/series` and `/labels` alongside instant/range queries?
42. In the lab, what are the name and value of dev's private metric?
43. In the lab, what are the name and value of prod's private metric?
44. In the lab, which metric is shared between both sources?
45. In the lab, what does querying Shared for prod's private metric return, and why?
46. From the lab host, can someone query both upstream sources, and what does that prove?
47. What role does `honor_labels` play in the lab's global federation job?
48. Stopping `prod-prom` in the lab lowers which `up` metric?
49. When one source drops out of federation, why can global SLIs become inaccurate?
50. Why shouldn't error rates A = 10% (on 100 requests) and B ≈ 0.111% (on 900 requests) be averaged unweighted?
51. What is the true total error ratio across 1,000 requests with 11 errors?
52. If a service serves a single customer, does aggregating by `service` anonymize that customer?
53. With 500,000 active series per source and 2 HA replicas across two environments, how many local TSDB series copies exist in total?
54. Do per-tenant query quotas primarily solve confidentiality or availability?
55. Can one user's heavy query slow down another tenant even without cross-tenant data reads?
56. When should legacy Prometheus remain quarantined instead of being wiped immediately?
57. Why does changing a metric's `environment` label split its time-series graph?
58. Should read-only dashboard viewers ever get access to TSDB Admin APIs?
59. What minimum evidence must a negative access test record?
60. Name five verification steps after pointing dashboards to isolated datasources.

### 19.2. Answer Key

- **1–5.** (1) A label is a series attribute a caller can change in a matcher; it provides no server-side AuthZ. (2) No—datasource and direct HTTP API paths may remain open. (3) One governs where data resides; the other governs what each identity may read. (4) No—Kubernetes namespaces merely group API objects. (5) No—teams, tenants, and environments can map many-to-many.
- **6–10.** (6) When all users in the trust domain may view the whole dataset or backend AuthZ already enforces boundaries. (7) Dev barred from prod; customer A barred from customer B; differing retention, residency, or classification. (8) AuthN verifies identity; AuthZ enforces access rules; TLS secures the transport channel. (9) No. (10) `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/.../values`, plus metadata/status APIs.
- **11–15.** (11) Yes, it exports series matching arbitrary selectors. (12) No, it limits only what the aggregator requests. (13) Small cohorts allow inference, and aggregate metrics themselves may stay confidential. (14) No—one shared credential opens both endpoints. (15) Streams mix together inside the shared remote tenant.
- **16–20.** (16) Clients can spoof tenants; a trusted gateway must map verified identities. (17) No—check specific product versions and verify empirically. (18) Prevents data poisoning, spoofed metrics, false ownership, and cardinality abuse. (19) Untrusted source claims poison prod queries and alerts. (20) Target labels win; colliding sample labels become `exported_*`.
- **21–25.** (21) Exporter labels can overwrite target labels and spoof identity. (22) `serviceMonitorNamespaceSelector` picks `ServiceMonitor` namespaces; `serviceMonitorSelector` picks `ServiceMonitor` metadata labels. (23) The namespaces holding target Kubernetes Services. (24) It can bring unauthorized `ServiceMonitor`s or rules into prod Prometheus scope. (25) It filters network traffic, unaware of PromQL series permissions.
- **26–30.** (26) It creates an HTTP tunnel bypassing ingress/gateway controls whenever RBAC allows it. (27) No—Kubernetes API and Prometheus HTTP API have separate boundaries. (28) No. (29) Any user allowed to query that datasource inherits the backend credential's broad scope. (30) Direct HTTP/query APIs remain callable outside the UI.
- **31–35.** (31) Scrape/process redundancy; does not restrict read access. (32) No—rebalancing reassigns targets dynamically. (33) \(3 \times 2 = 6\). (34) `sum` still adds duplicate values; dropping a label never deduplicates. (35) Alert labels/annotations, service/tenant names, silences, and routing metadata.
- **36–40.** (36) In legacy TSDB, remote backends, or backups under retention. (37) Overlapping old/new ingestion, remote writes, or un-deduplicated queries. (38) No—direct URLs, tokens, or legacy endpoints may stay reachable. (39) When metrics are absent, out of retention, or mis-selected rather than blocked by policy. (40) HTTP 403/deny or strict confinement to dev's partition in a tested tenant-aware architecture—never returning prod series.
- **41–45.** (41) Metadata endpoints leak metric names, labels, and topology. (42) `lab_dev_private_jobs` = 7. (43) `lab_prod_private_jobs` = 99. (44) `shared:health:score`. (45) Empty, because Shared ingests only allowlisted metrics.
- **46–50.** (46) Yes, loopback ports stay open; this proves the lab does not implement identity-based AuthZ. (47) Preserves source labels over target labels inside a governed trusted federation boundary. (48) `up{job="approved-federation",instance="prod-prom:9090"}` drops to 0. (49) Missing numerator/denominator population skews the ratio. (50) Traffic volumes differ, requiring a volume-weighted total.
- **51–55.** (51) \(11/1000 = 1.1\%\). (52) Not necessarily, since the service itself identifies the tenant. (53) \(500{,}000 \times 2 \times 2 = 2{,}000{,}000\) series copies. (54) Primarily availability and resource fairness; AuthZ is still separate. (55) Yes—shared CPU, RAM, and query queues allow noisy-neighbor interference.
- **56–60.** (56) While historical retention, rollback, or cutover needs persist, under tightly locked-down access. (57) Labels belong to series identity, creating brand-new series. (58) No. (59) Principal, endpoint, query, expected/observed, timestamp, policy version, and reviewer (redacting real data). (60) Verify datasource URLs/credentials; run positive own-data tests; run negative cross-domain tests; test API/metadata/direct bypasses; check alerts/SLIs/coverage and revoke legacy tokens.

### 19.3. Design Exercise 1 — Three-Environment Partitioning

**Prompt:** A company runs 40 services with 300,000 active series in dev, 500,000 in staging, and 2 million in production. Developers need dev/staging access; prod on-call should read only owned services; executives need aggregated KPIs only.

Submit:

1. Architecture diagram covering scraping, TSDBs, queries, remote storage, and Grafana.
2. Permission matrix across developers, on-call, executives, and GitOps.
3. Environment separation design plus per-service prod scoping where needed.
4. Synthetic markers and positive/negative access test cases.
5. Dual-run, legacy retention, and rollback plan.

**Pass criteria:** developers cannot query raw prod via any API, executives never see raw tenant-specific series, critical global KPIs preserve full numerators/denominators, and credentials are never shared across boundaries.

### 19.4. Design Exercise 2 — Multi-Tenant Backend with One Central Receiver

**Prompt:** 50 customers push metrics via remote write into a central backend relying on a gateway-supplied tenant header. An infrastructure team proposes letting clients send the header themselves to simplify config.

Analyze:

- How could Client A impersonate Tenant B without header validation?
- Which mechanisms cleanly bind identity → tenant (mTLS, OIDC, service accounts, gateway)?
- Which read/write/admin endpoints must be protected?
- Which quotas prevent one tenant from overloading others?
- How will you verify source attribution, label rules, and data-owner approvals?

**Pass criteria:** tenant identity never relies on client-asserted headers or sample labels, every read/metadata/write path enforces consistent policy, and regression tests verify it.

### 19.5. Design Exercise 3 — Fixing a Broken Shared Aggregation

**Prompt:** A shared Prometheus federates all of `http_requests_total`, including `tenant` and `pod` labels. Viewers only need fleet-wide RPS and error ratios; sources run two HA replicas.

Propose:

1. Source recording rules `shared:http_requests:rate5m` and `shared:http_errors:rate5m` within approved scope.
2. How to federate strictly the recorded outputs.
3. Checks proving raw metrics are unqueryable on Shared or directly from sources.
4. HA deduplication preventing doubled numerators/denominators.
5. Missing shard/source coverage alerts.
6. Privacy classification review ensuring small cohorts cannot be inferred from aggregates.

**Pass criteria:** never rely on `sum without(replica)` as deduplication, never compute unweighted ratio averages, and never treat federation `up=1` as proof every exporter/tenant is reporting complete data.

## 20. Official References and Conclusion

Verify every capability below against the **exact versions of Prometheus, Prometheus Operator, Grafana, and multi-tenant backends you run**. Many flags, features, and RBAC models change across releases and editions; configurations here illustrate architecture patterns and do not substitute for dedicated security and operational reviews:

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — trust assumptions on HTTP endpoints, runtime admin scopes, exporters/Pushgateway, DoS risks, and data-access impact.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — web config, TLS, Basic Auth, and HTTP authentication limits.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — instant/range queries, `/series`/`/labels`/metadata/status, federation, and administrative endpoints.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape jobs, relabeling, external labels, federation matchers, remote write, and auth/TLS settings.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, and preserving upstream labels with `honor_labels`.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — throughput, queues, samples, storage, and resource protection.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB retention and long-term storage implications.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — bounded labels and avoiding cardinality explosions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — aggregate outputs, rule dependencies, and evaluations.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert state, labels/annotations, and evaluation accuracy.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule` CRDs, selectors, and options.
- [Prometheus Operator — Security / Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — reconciliation, selected resources, and diagnosing missing rules/targets.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — datasource administration, permissions per edition, and setup.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — querying PromQL via Grafana and datasource configuration.
- [Grafana Mimir — Multi-tenancy](https://grafana.com/docs/mimir/latest/manage/secure/multi-tenancy/) — tenant identity and authorization model in a specific backend; check matching release docs.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Kubernetes API permissions, Pod subresources, and ServiceAccounts.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — traffic isolation via Pod selectors and CNI requirements.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — credential storage/mounting, access rights, and security caveats.

**Conclusion:** Isolating environments or user audiences in Prometheus begins with **data ownership and trust boundaries**, never merely stamping `environment`/`team` labels or hiding a dashboard. Whenever principals must not read each other's raw data, enforce **separate TSDB/query datasets or a backend/gateway with unbypassable server-side authorization**, while securing scraping, remote writes, Kubernetes selectors, secrets, alerting, and historical copies. When sharing metrics across boundaries, export strictly **data-owner-approved aggregates** to the shared tier, avoiding sensitive raw labels, HA double-counting, and SLIs calculated over partial sources. **HA replication** solves redundancy, **sharding** solves horizontal scale, and **isolation** governs who may read, write, or impact whose data. An architecture is truly isolated only when **positive tests pass, negative tests block cross-domain access, bypass paths are closed, and access revocation is verifiable**.
