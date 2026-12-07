# Prometheus Trust Model and Who Can Query Data

## 1. Opening Scenario: A Dashboard Only Shows One Service, Can Viewers Read Other Services?

A system has Prometheus collecting metrics from three product groups:

~~~text
Prometheus prod
├─ team="payments"   → payments, revenue, failed payments
├─ team="identity"   → authentication, login, accounts
└─ team="platform"   → nodes, containers, Kubernetes
~~~

The payments team receives a Grafana dashboard that only plots:

~~~promql
sum(rate(http_requests_total{team="payments"}[5m]))
~~~

The administrator restricts viewing permissions on that dashboard and assumes the payments team **cannot read** metrics belonging to identity. However, if users still have permission to query the same **Grafana data source** or call the **Prometheus HTTP API** directly, a different query can return:

~~~promql
http_requests_total{team="identity"}
~~~

The issue here is not that PromQL is malfunctioning. It is confusing the following:

- **Dashboard access:** who is allowed to open a page, panel, or dashboard?
- **Query access:** who is allowed to send arbitrary PromQL to the datasource/TSDB?
- **Data authorization:** does the backend actually allow a principal to read only the permitted set of time series?

**Early conclusion:** A basic Prometheus server **is not a multi-tenant data store with per-time-series RBAC**. Prometheus's *Security model* documentation assumes that anyone who can access the HTTP endpoint can view **all time series in the database** and a wide range of operational/debug information. Partitioning by dashboard name, `team` label, or ordinary PromQL filters **does not create a security boundary by itself**.

This lesson belongs to the **Security** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The module scope covers time series, scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. This lesson focuses throughout on **trust boundaries** and the question: **who can read which data, through which paths, and who can modify data sources or Prometheus behavior?**

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the official Prometheus trust model and distinguish **being able to query** from **being able to modify configuration**.
2. List what data can be exposed via `/api/v1/query`, `/api/v1/query_range`, `/api/v1/series`, `/api/v1/labels`, metadata/status APIs, and the UI.
3. Distinguish authentication (AuthN), authorization (AuthZ), transport encryption, network isolation, and query/data isolation.
4. Identify why **Grafana dashboard permissions** are not equivalent to **Prometheus datasource permissions**.
5. Understand that Prometheus's direct Basic Auth/TLS grants **full web server access** and does not provide per-series ACLs.
6. Design boundaries for multiple teams/tenants: separate instances/data sources, a query-controlling gateway, or a backend with verified multi-tenancy.
7. Analyze the trust level of scrape targets, service discovery, relabeling, `honor_labels`, Pushgateway, and remote write.
8. Lock down or isolate lifecycle/admin/ingest endpoints, avoiding the misconception that "read APIs" are harmless to resources.
9. Organize secret management, TLS, RBAC, and NetworkPolicy in Kubernetes.
10. Practice a **read-only, non-secret-exposing** lab to verify query permissions; build runbooks, checklists, and acceptance criteria.

## 2. Foundational Assumptions of the Trust Model

### 2.1. Prometheus Is an Observability System, Not a Secret Store

According to [Prometheus — Security model](https://prometheus.io/docs/operating/security/), the deployment and components carry clear assumptions:

- Untrusted actors who can access the HTTP endpoint/logs **are assumed to be able to read all time series and operational/debug information** exposed by the endpoint.
- Only **trusted administrators** are permitted to modify Prometheus's command line, configuration, rules, runtime, and environment.
- Operators of exporters/scrape targets **may be untrusted**; the system must limit a data source's ability to impersonate other targets.
- Service discovery and relabeling can extend influence over target selection to whoever controls discovery metadata.
- Prometheus/exporter/Alertmanager HTTP components **should not be exposed publicly on the Internet** without properly designed and implemented protections.
- Metric data and service discovery metadata **are not treated as secrets by Prometheus by default**.
- Too many series or resource-intensive queries can exhaust CPU/RAM/disk and cause loss of availability.

These are **design assumptions**, not guarantees that unauthenticated access is safe. If your data requires confidentiality, you must apply **external controls or data separation before unauthorized users can query**.

### 2.2. Three Layers to Distinguish

| Layer | Question | Mechanism Examples |
| --- | --- | --- |
| **Authentication** | Which user/tool did the request come from? | mTLS identity, OIDC proxy, Basic Auth, workload identity |
| **Authorization** | What is that identity allowed to do and which dataset can it view? | Gateway RBAC, datasource permission, tenant-aware backend, isolated instance |
| **Encryption** | Are data and credentials protected in transit? | HTTPS/TLS, mTLS |

A Prometheus instance using HTTPS and Basic Auth can authenticate users and protect transport. However, it **does not inherently know** that a member of the payments team may only query `{team="payments"}`; per-series restriction requirements must be enforced **at the boundary that permits queries**, typically using a dedicated data/authorization architecture.

### 2.3. Four Principal Groups

| Principal | Desired Access Scope | Risk if Over-Privileged |
| --- | --- | --- |
| Dashboard viewer | Only dashboards/data permitted by policy | Can query the entire TSDB if datasource is broad |
| Querying Grafana/service account | Query the appropriate datasources/tenants | One leaked token opens centralized data read access |
| Prometheus scrape client | Only fetch required `/metrics` endpoints | Reusing a powerful token accidentally accesses other systems |
| Platform/Prometheus administrator | Controlled changes to config, rules, endpoints, and storage | Can alter scrape targets, labels, data, and endpoints; large blast radius |

An **exporter** and a **service discovery controller** may not directly be query users, yet they still determine **what data** Prometheus writes into the TSDB. This is an **integrity** trust boundary, not just confidentiality.

### 2.4. Trust Boundaries Diagram

~~~mermaid
flowchart LR
    APPS["Services / exporters"] -->|"scrape HTTPS + auth"| P["Prometheus TSDB"]
    SD["Service discovery / labels"] -->|"target metadata"| P
    ADM["Trusted operators / GitOps"] -->|"config + rules + flags"| P
    P -->|"query HTTP API"| GATE["Authenticated query gateway"]
    GATE -->|"policy checks"| GF["Grafana / authorized clients"]
    P -->|"remote write / federation"| REM["External backend / upstream"]
    P -->|"alerts"| AM["Alertmanager"]
    U["Other users"] -. "DENY direct access" .-> P
~~~

The diagram depicts only **one possible architecture**. A gateway does not automatically become per-series authorization merely by sitting in front of Prometheus; the gateway must **enforce policy across every read path**, and how that is guaranteed must be designed and tested.

## 3. Who Can Query All Data? Scope by HTTP API

### 3.1. The Query API Is Actual Data Read Access, Not Just UI

Prometheus has expression endpoints:

~~~http
GET /api/v1/query?query=up
GET /api/v1/query_range?query=up&start=...&end=...&step=...
~~~

Per [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/), `query` executes an instant query and `query_range` evaluates an expression over a time range. If a principal is allowed to call the query endpoint of a Prometheus instance **without separated data or proper security filtering**, the principal can change the selector:

~~~promql
# Team A only (as intended by the dashboard author):
sum(rate(http_requests_total{team="a"}[5m]))

# Remove restriction:
sum(rate(http_requests_total[5m]))

# View another team specifically:
http_requests_total{team="b"}
~~~

Do not treat `team="a"` in a panel's query as an ACL. It is merely **an expression submitted by the user**.

### 3.2. Metadata and Series Discovery Are Also Sensitive Read Access

Besides sample values, the API provides ways to inspect names and labels:

~~~http
GET /api/v1/labels
GET /api/v1/label/__name__/values
GET /api/v1/series?match[]=up
GET /api/v1/metadata
~~~

When accessed on an instance without separated data boundaries, these can reveal **which systems are monitored**, labels such as `job`, `instance`, `namespace`, `pod`, `cluster`, `team`, and the metric families present. Even if metric values contain no PII, label names and values can expose topology/environments/internal details. Check parameter formatting per version; for example, `match[]` can be repeated and should be URL-encoded.

### 3.3. Status and Configuration

Other APIs:

~~~text
/api/v1/status/config
/api/v1/status/flags
/api/v1/targets
/api/v1/rules
/api/v1/alerts
/metrics
~~~

These can display configuration status, targets, labels, errors, runtime flags, or alert annotations. Prometheus has mechanisms to avoid exposing **configuration fields marked as secret** on some surfaces, but you must not infer that **all other fields are protected**. Never put passwords, tokens, or emails into label values, metric HELP text, target names, annotations, or fields not defined as secret.

### 3.4. Queries May Return Partial History Due to Retention

A user permitted to query a Prometheus instance can query **all series currently accessible by the engine**, which does not mean the engine has data from before it started scraping. Physical scope also depends on:

- TSDB retention and ingested samples.
- Service discovery, scraping/relabeling, and recording rules.
- Remote read/query integration or backends Prometheus is configured to use.
- Federated samples ingested into an aggregator.
- Policy/network/tenant boundaries if accessed through a protected query gateway/backend.

**Data scope** must not be confused with **time range**. A query failing because data is too old does not prove query authorization is correct.

### 3.5. Read-Only Does Not Mean Cheap or Harmless

A query, even without writing data, can load a huge number of series and samples into RAM, putting pressure on CPU/IO/query queues:

~~~promql
count({__name__=~".+"})
~~~

This expression is only to illustrate **broad scope**; **do not run it in production** as a load test. Many series or a range query with a small step can exceed available resources. Grant read access only to appropriate trusted identities, set budgets, and monitor resource usage.

### 3.6. Endpoint Permission Table

| HTTP route | Data/Capability | Recommended Permission Group |
| --- | --- | --- |
| `/api/v1/query` | Instant PromQL across the queryable dataset | People/applications authorized to view the dataset |
| `/api/v1/query_range` | Historical PromQL, potentially resource-intensive | Same as above, with cost/rate controls |
| `/api/v1/labels`, `/series`, `/metadata` | Enumerate metrics/topology | Same data boundary; do not treat metadata as public |
| `/api/v1/status/*`, `/targets`, `/rules` | Operations, config/labels/status | Operational role or reviewed policy |
| `/metrics` | Prometheus self-metrics | Properly authorized monitoring components |
| `/federate` | Expose selected series to upstream | Trusted aggregators only |
| `/api/v1/write` | Remote write receiver when enabled | Trusted senders with ingest policy |
| `/api/v1/admin/tsdb/*` | TSDB admin operations when enabled | Authenticated/strictly controlled admins only |
| `/-/reload`, `/-/quit` | Reload/stop when lifecycle is enabled | Dedicated automation/admins only |

This is a **recommended policy matrix**. Prometheus's direct Basic Auth **does not** provide this granular permission matrix; implementing it requires policies at the gateway/backend/network and verification of every actual path.

## 4. Why Dashboard Permissions Are Not Data Authorization

### 4.1. "Viewer Only Sees Dashboard A" Is a Dangerous Assumption

In Grafana, dashboard/folder viewing permissions control **dashboard UI resources**. A data source pointing to a Prometheus endpoint containing multiple teams is a different object. If a principal can execute arbitrary PromQL against the datasource, the dashboard defaulting to `{team="a"}` does not stop them from setting `{team="b"}`.

The [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) documentation describes data source query permissions, with advanced features depending on Grafana edition/Cloud. Under common defaults, users in the same organization can query datasources belonging to that organization; folder/dashboard restrictions must not be treated as a data access boundary.

### 4.2. What Permissions Does the Grafana Datasource Service Account Have?

~~~text
User → Grafana session → Grafana query service
                         → Prometheus datasource credential
                         → Prometheus /api/v1/query
~~~

If Grafana holds **a credential with full read access to Prometheus**, and the backend has no per-tenant filtering, any principal permitted to query that datasource can retrieve data up to the scope of that credential. The fact that the credential **does not appear in the browser** does not solve authorization: the Grafana server sends requests on behalf of the user.

### 4.3. Datasource Permissions Depend on Edition and Configuration

Grafana has permission levels and datasource management features; some **data source permissions** or **label-based access control (LBAC)** capabilities are provided in Enterprise/Cloud and depend on the datasource/config/version. Do not assume a default Grafana OSS installation includes full per-tenant LBAC or that every workaround query path is filtered.

If using LBAC or datasource policies, prove that they are enforced **across every permitted query path**, not just dashboards. Moreover, unauthorized users must be **unable** to call Prometheus directly to bypass Grafana.

### 4.4. Four Practical Partitioning Approaches

| Architecture | Boundary | When to Consider | Limitations |
| --- | --- | --- | --- |
| **Dedicated Prometheus per trust domain** | Separate TSDB + network/auth | Teams with strong security boundaries, few shared queries | Increases instance/management count |
| **Query gateway AuthN/AuthZ** | Policy in front of Prometheus | Want a single query authorization point | Only safe if policy covers all endpoints/queries with no direct bypass |
| **Multi-tenant metrics backend** | Tenant isolation at backend/query API | Many teams/clusters requiring per-tenant queries | Depends on product/version/config, ingest identity, and auth headers |
| **Grafana permissions/LBAC** | Edition-dependent datasource policy | Controlling users querying through Grafana | Does not block direct Prometheus/other API paths on its own |

**One rule:** the boundary must sit **where a principal cannot bypass it by changing PromQL, changing the URL, calling metadata APIs, or using a shared credential**.

### 4.5. Do Not Use `team` or `tenant` Labels as a Password

~~~text
payments_requests_total{team="payments",tenant="customer-a"} 15000
~~~

These labels describe data; they do not authenticate who sends a query. Likewise, an exporter self-declaring `tenant="customer-a"` does not prove the exporter operator belongs to customer-a. If the backend requires tenant identity, it must be applied from a **trusted source** per policy, not taken verbatim from labels emitted by an untrusted exporter.

## 5. Trust of Incoming Data: Exporters, Discovery, and Labels

### 5.1. An Exporter Can Corrupt Data Even Without Query API Access

Suppose a service owned by an intern team emits:

~~~text
service_requests_total{team="payments",environment="prod",status="200"} 500000
~~~

If Prometheus lacks a namespace/label ownership policy, an exporter operator can cause the TSDB to contain metrics that **look like** production payments, even though it is an experimental workload. Risks:

- Dashboards miscalculate traffic/error rates.
- Recording rules write incorrect KPIs.
- Alerting rules route to the wrong team/severity.
- A party creates unbounded labels causing cardinality explosion or fake business metrics.

This is an **integrity** issue. Someone reading the entire TSDB is a **confidentiality** issue; both must be designed for.

### 5.2. Scrape Label Collision Handling Rules

Prometheus attaches target labels such as `job`, `instance`, and labels generated by service discovery/relabeling. An exporter may emit a label with the same name in a sample. The default `honor_labels: false` on most scrape jobs ensures **target labels take precedence**; conflicting sample labels can be renamed to `exported_job`/`exported_instance`.

Example:

~~~text
Target labels (trusted):
  job="sandbox-app"
  instance="sandbox:8000"
  environment="staging"

Exporter output (untrusted):
  demo_requests_total{job="payments-prod",
                      instance="checkout-prod:8000",
                      environment="prod"} 100
~~~

With `honor_labels: false`, Prometheus prioritizes target labels:

~~~text
demo_requests_total{
  job="sandbox-app",
  instance="sandbox:8000",
  environment="staging",
  exported_job="payments-prod",
  exported_instance="checkout-prod:8000",
  exported_environment="prod"
} 100
~~~

With `honor_labels: true`, labels emitted by the exporter can **win** when colliding with target labels, removing that default protection. The *Security model* documentation warns that enabling `honor_labels` or using certain relabeling setups can allow a target to impersonate another target.

### 5.3. Why Does Federation Often Use `honor_labels: true` Yet Require Trust?

In federation, an upstream Prometheus receives samples from a **source Prometheus**, where `job`/`instance` are already the identity of the scraped workload. Here `honor_labels: true` is useful to preserve data provenance; however:

- Only federate from **governed and trusted sources**.
- Attach stable `cluster`/`source` labels before aggregating.
- Do not allow an unmanaged Prometheus to claim it is a production cluster.
- Avoid HA double-counting and do not treat a `replica` label as deduplication.

**There is no rule** stating "enable honor_labels on all scrape jobs because federation needs it." An untrusted application exporter and a trusted Prometheus federation source are **two different trust levels**.

### 5.4. Service Discovery Is a Control Input

In Kubernetes, cloud service discovery, or file SD, anyone who can edit metadata can influence which targets Prometheus scrapes. If a scrape config uses relabeling to promote `__meta_kubernetes_pod_label_team` to `team` or map roles into labels, permission to edit Pod labels can become permission to influence displayed data:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_team]
    target_label: team
    action: replace
~~~

This is a simple example; there is **no ownership validation** on the Pod label `team`. If a team has permission to change Pod labels themselves, they could claim `team="security"`, unless admission policies/namespace labels from a trusted source are in place. For labels used in authorization, distinguish who can modify metadata and rely only on sources **that cannot be arbitrarily changed by someone outside the trust domain**.

### 5.5. Relabeling Is Not a Default Trust Firewall

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'private_.*'
    action: drop
~~~

Filtering metric names can reduce ingested samples, but:

- The regex only matches the name, not sensitive content inside labels/HELP/text.
- The exporter still transmits the metric in the HTTP body before metric relabeling filters it.
- A new metric family not matching the regex can slip through.
- Anyone permitted to edit scrape config can remove/modify the rule.
- Previously ingested samples remain in the TSDB according to retention/backups/remote write.

If data must strictly never leave a workload/trust domain, **blocking it at instrumentation, the exporter, and the network boundary** is better than relying solely on post-scrape filtering.

### 5.6. Pushgateway Is a Data-Write Boundary

Prometheus Pushgateway allows clients to push, modify, or delete metric groups through Pushgateway's HTTP API. If an untrusted client can reach the gateway, they can create metrics with arbitrary names/labels. When Prometheus scrapes the gateway (often with `honor_labels: true` to preserve pushed metric labels), those samples can enter the TSDB like logical data from other jobs.

Therefore:

- Do not expose Pushgateway publicly.
- Have AuthN/network policies/rate limits and job grouping rules.
- Do not use it as an uncontrolled "metrics ingestion API for all tenants."
- Monitor stale metrics and how groups are deleted.

Prometheus servers normally **pull scrape**; Pushgateway does not automatically replace the security design of a remote-write receiver.

### 5.7. Blackbox/Multi-Target Exporters Carry Request-Generation Risks

Exporters that accept a `target`/module via URL parameters (such as Blackbox Exporter) can **send network requests to caller-specified addresses**. If the exporter endpoint is unprotected, a caller can make the exporter probe internal services across networks it is permitted to reach, or incur cost/expose metadata. The Security model documentation warns about abusing exporters configured with authentication to access unintended targets.

Countermeasures:

- Only allow Prometheus scrape clients and authorized operators to call exporter probe endpoints.
- Allowlist destination networks/ranges and outbound egress controls.
- Do not let dashboard-querying accounts arbitrarily change exporter probe targets.
- Separate exporter credentials by target group; do not reuse a shared powerful token.

Do not assume `/probe` is harmless and read-only just because it returns metrics.

## 6. Where Should Query Scope Be Enforced? Data Partitioning Architectures

### 6.1. Separate Datasets Before Separating Query Permissions

A simpler and safer deployment for two trust domains:

~~~mermaid
flowchart TB
    PA["Team A exporters"] --> A["Prometheus A / TSDB A"]
    PB["Team B exporters"] --> B["Prometheus B / TSDB B"]
    UA["Team A users"] --> GA["Gateway/Data source A"]
    UB["Team B users"] --> GB["Gateway/Data source B"]
    GA --> A
    GB --> B
    AD["Authorized platform admins"] --> A
    AD --> B
~~~

Team A members **do not receive network access/query credentials** to B, even if they manually type the URL. Separating TSDBs also reduces the risk of labels from tenant A being read alongside dataset B. The cost is more processes/storage, and sharing global dashboards requires separate policy design.

### 6.2. When You Want to Share Aggregated Metrics Across Teams

For example, executives should only view:

~~~text
service:error_ratio5m{environment="prod"} 0.012
~~~

and must not view per-request/route/tenant details. One approach:

1. Each source Prometheus keeps raw metrics inside its trust domain.
2. The source creates recording metrics that have **hidden/stripped unauthorized labels**.
3. A dedicated aggregator collects **only the allowlist of recorded metrics**.
4. Business users only have access to the aggregator with a **separated dataset**.
5. Verify that aggregation does not leak details via group-bys with too small a population or sensitive identities.

Federation `match[]` can select recorded metrics; however, if the aggregator also federates all raw series, isolation is lost. Even recorded metrics **can be sensitive** (user counts, revenue, traffic) and still require classification.

### 6.3. Is a Query Gateway Enough?

A gateway can:

- Authenticate OIDC/service accounts.
- Decide which identity can call which route.
- Rate-limit, timeout, and audit per principal.
- Apply policies on tenant/cluster/data scope.
- Isolate the network: only the gateway can call Prometheus.

However, it is **not enough** if:

- The Prometheus backend still has an uncontrolled direct Service/NodePort/port-forward.
- The gateway only blocks `/api/v1/query` but misses `/api/v1/query_range`, `/series`, `/labels`, `/federate`, or other API paths.
- The gateway "appends `{team="a"}` as a string" to PromQL in a way easily bypassed with `or`, label matching, subqueries, or modifiers.
- The gateway holds credentials to a multi-tenant backend and users can send arbitrary URLs to the backend.
- Status/metadata APIs or alerts expose information not covered by the policy.

To enforce label-scoped authorization on a query language, you must **parse/evaluate the AST or rely on a query backend system with designed/tested enforcement**, rather than naive string concatenation. An even stronger direction is separating data by trust domains before it reaches the query engine.

### 6.4. Multi-Tenant Backends Require Verified Tenant Identity

Prometheus-compatible backends such as Mimir, Cortex, Thanos, or managed services **have varying levels of multi-tenancy/dedup support** depending on the product and version. If relying on multi-tenancy:

- Consult the official documentation for the **exact backend chosen**.
- Authenticate tenant identity at the gateway/ingest boundary.
- Do not let clients set arbitrary tenant headers from the Internet.
- Separate **read**, **write**, and **delete/admin** permissions by policy.
- Check metadata, labels, exemplars, histograms, rulers/recordings, and auditing on the query path.
- Check whether one tenant can cause noisy-neighbor DoS against another tenant.

Do not conclude "the backend supports PromQL" means it has per-tenant access control. API compatibility is a **different matter** from authorization capability.

### 6.5. Do Not Enforce Data Isolation Using PromQL Recording Rules Alone

A recording rule:

~~~promql
sum by (team) (rate(http_requests_total[5m]))
~~~

may be appropriate for publishing team totals **on a separate filtered TSDB**, but it does not restrict a user from querying the raw metric from the same Prometheus if the API still allows it.

**Rule:** data aggregation can **reduce exposed detail**, but it only becomes a boundary when users **cannot access another raw source**.

### 6.6. Trust Domains Must Account for Historical Data

If metrics containing `customer_email` were ingested last month and today you add `metric_relabel_configs` to drop them, last month's data may still exist in:

- Local Head/chunks/blocks within retention.
- Snapshots/backups/offline exports.
- Remote storage and replicas.
- Grafana query caches or alert annotations/logs.

Do not claim "the data is deleted" just because dashboards no longer show it or the exporter stopped emitting it. When handling a sensitive data incident, perform **retention/deletion/backup purge** according to approved procedures across all relevant systems, with a change log and impact assessment.

## 7. Protecting Prometheus HTTP with Network, TLS, and Authentication

### 7.1. Defense Layers in Order

A defense-in-depth architecture:

~~~text
Identity (human/workload)
    ↓
SSO/OIDC or mTLS + reverse proxy/gateway AuthN/AuthZ
    ↓
Network segmentation + source/destination allowlists
    ↓
Prometheus web TLS/Basic Auth or internal-only listener
    ↓
Query/runtime resource limits
    ↓
TSDB (containing only data appropriate for the trust domain)
~~~

Not every system needs both **direct Basic Auth and an OIDC proxy** simultaneously, but one layer must not be treated as sufficient for every risk. If there is a reverse proxy, ensure clients cannot bypass the proxy to reach Prometheus via Pod IP, ClusterIP, NodePort, another load balancer, or an uncontrolled port-forward.

### 7.2. Limiting Listener/Network Exposure

In a local lab, you can bind only to loopback:

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
~~~

This restricts the process listener to the current network namespace. On a Kubernetes Pod, `127.0.0.1` is the **Pod's loopback**, which does not automatically mean only an operator from a laptop can access it; inspect Pod networking, sidecars, and actual network boundaries.

Production must explicitly define the paths:

~~~text
Authorized Grafana/query gateway → Prometheus Service
Authorized Prometheus scrape      → exporter endpoint
Authorized Alertmanager          ← alerts from Prometheus
Unauthorized clients             ↛ none of the endpoints above
~~~

### 7.3. Prometheus Supports a Separate Web Config

The [HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) documentation describes the option:

~~~bash
prometheus --web.config.file=web.yml
~~~

The `web.yml` file is the **web listener** configuration: TLS server config, Basic Auth users (bcrypt hashes), and certain HTTP server options. It is separate from `prometheus.yml`, which configures scraping/rules/remote storage.

An **illustrative skeleton only**—you must supply real cert/key files and hashes from a secret store before use:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12

basic_auth_users:
  analyst: "$2b$12$REPLACE_WITH_BCRYPT_HASH_GENERATED_SECURELY"
~~~

The hash string here **is not a valid credential**; do not paste sample manifests verbatim for deployment. Never commit plaintext passwords, private keys, or tokens into repositories/documentation. In production, typically mount Secrets read-only, set file permissions, and automate certificate rotation/renewal.

### 7.4. Prometheus Basic Auth Is Not a Role System

Per the web config schema, `basic_auth_users` maps usernames to bcrypt hashes, and authenticated users have **full access to the web server** for whichever endpoints are enabled. There is no:

~~~yaml
roles:
  payments:
    allowed_matchers:
      - team=payments
~~~

as part of native Prometheus Basic Auth. Creating two usernames `payments-reader` and `platform-reader` in the same `web.yml` **does not separate** series by team; it only distinguishes login identities.

If different read permissions are needed:

- Do not grant direct shared web access to a combined TSDB.
- Use a query gateway/backend that enforces appropriate authorization, or separate Prometheus instances.
- Use network controls to block paths that bypass the gateway.

### 7.5. Basic Auth Without TLS Exposes Credentials on the Network

HTTP Basic Auth encodes `username:password` with Base64 in the HTTP header; it **does not encrypt secret contents**. If the HTTP connection is not protected by TLS, credentials can be read in transit. Therefore:

~~~text
http://prometheus:9090 + Basic Auth  → NOT sufficient transport security
https://prometheus:9090 + Basic Auth → Protects credentials when TLS is valid
~~~

For HTTPS, verify certificate chain/hostname/SAN, expiration, and CA trust; do not enable `insecure_skip_verify: true` as a permanent workaround. mTLS can authenticate clients when configured with a CA and `client_auth_type: RequireAndVerifyClientCert` at the listener/proxy, but **authorization** is still required for the authenticated client identity.

### 7.6. HTTPS Can Be Terminated at a Reverse Proxy

A common topology:

~~~text
User/Grafana ──HTTPS──> Identity-aware reverse proxy
                              │
                              └──HTTPS/mTLS or private transport──> Prometheus
~~~

The proxy can handle SSO, endpoint allowlists, rate limiting, and auditing. If the proxy → Prometheus path is HTTP, there must be a **trusted network boundary** and organizational policy approval for the internal hop; do not call it end-to-end encrypted.

**Avoid this configuration:** a proxy protects `metrics.example`, while the Prometheus backend still exposes another NodePort/LoadBalancer that any client can call. Such a bypass renders authorization at the proxy ineffective.

### 7.7. Proxy Route Policies Cannot Simply Whitelist `/graph`

If you allow `/graph` while blocking `/api/v1/query`, the UI may fail to work; conversely, blocking the UI while leaving `/api/v1/query` open still allows reading metric data. When building an allowlist:

- Identify all API endpoints needed for UI/Grafana/clients.
- Distinguish query/metadata/status/admin/ingest/remote-read/federation.
- Restrict both GET and POST by route; do not assume POST is only write or GET is only harmless.
- Check path normalization/rewrites and prefixes if using `--web.external-url`/`--web.route-prefix`.
- Test bypasses across all entrypoints, not just the main hostname.

Do not rely on guesswork path filters to achieve complex data scoping without understanding the API of the Prometheus version in operation.

### 7.8. Control Layer Selection Table

| Risk | Primary Layer | Not Solved Solely By |
| --- | --- | --- |
| External Internet users calling query API | Private network, ingress policy, auth proxy | Renaming dashboards |
| Stealing Basic Auth in transit | HTTPS/TLS with valid certificates | Base64 |
| Team A reading Team B's metrics in the same TSDB | Data isolation/per-tenant query authorization | `{team="a"}` in a panel |
| Users calling admin endpoints | Flag OFF, network/endpoint authorization, admin approval | A shared Basic Auth password |
| Expensive queries exhausting RAM | Query budgets, rate limits, quotas, capacity | SSO login |
| Exporters spoofing labels | Trusted target labels, relabel policy, source governance | Dashboard filters |
| Sensitive information being ingested | Instrumentation/collection policy, label governance | Hiding labels in Grafana |

## 8. Distinguishing Query Permissions from Admin/Lifecycle/Ingestion Capabilities

### 8.1. Flags That Can Change the Trust Boundary

Relevant flags in the [Prometheus command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/):

~~~text
--web.enable-admin-api
--web.enable-lifecycle
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
~~~

Depending on the version, these flags enable **HTTP endpoints with administrative or data-ingestion functions**. On common Prometheus 2.x/3.x releases:

- `--web.enable-admin-api`: enables TSDB administrative endpoints; default is typically **false**.
- `--web.enable-lifecycle`: allows HTTP reload/quit; default is typically **false**.
- `--web.enable-remote-write-receiver`: enables the remote write receiver; default is typically **false**.
- `--web.enable-otlp-receiver`: enables the OTLP receiver on supported versions; default per current documentation is **false**.

Check `prometheus --help` or `/api/v1/status/flags` on the **exact binary/version** rather than copying flags from an older lesson. Only enable an endpoint when there is a valid use case along with corresponding auth/authorization and network policies.

### 8.2. Admin API and Data Modification Risks

When the admin API is enabled, endpoints exist for snapshots/TSDB administrative operations, including the ability to mark series for deletion by matcher. This is a **data-modifying capability** and cannot be treated on par with read-only queries.

Never send admin requests from a lab exercise or from an account that only needs dashboard access. Govern administrative actions via approvals/change tickets, backup/retention policies, and audit trails. If the goal is "let Grafana query metrics," you **do not need to enable the admin API**.

### 8.3. Lifecycle Reload and Quit

~~~text
/-/reload
/-/quit
~~~

When the lifecycle API is enabled, these are not "status-only" URLs. An HTTP call can make Prometheus reload its configuration or shut down the process depending on version semantics. Access from ordinary web browsers/tools increases the risk of accidental or abusive triggering.

The Security model documentation also notes that mutating endpoints **have no built-in CSRF protection** because compatibility with tools like curl is required. Therefore, a reverse proxy must consider blocking them or requiring separate AuthN/AuthZ and CSRF protections at the outer layer itself.

### 8.4. CORS Is Not a Data Authorization Mechanism

`Access-Control-Allow-Origin` determines whether a browser allows JavaScript from another origin to **read** responses under CORS. It does not replace:

- Authentication.
- Network controls.
- Server-side authorization.
- CSRF protections for mutating operations.
- Access control for curl/non-browser clients.

Even if CORS prevents another website from reading responses, anyone with direct network access can still call the API using curl. Do not use `--web.cors.origin` as a multi-tenancy barrier.

### 8.5. Remote Write Receiver Is a **Write** Capability

If `--web.enable-remote-write-receiver` enables an endpoint like:

~~~text
POST /api/v1/write
~~~

and any uncontrolled client can call it, clients can send metrics/counterfeit labels/samples into the receiver (within protocol, validation, and ingestion rule limits). Consequences:

- Metrics get mixed between real and fake sources.
- Cardinality/TSDB churn increases.
- Alerting/recording rules operate on false inputs.
- Storage/WAL/ingest resources become overloaded.

Prometheus's built-in receiver is not designed to turn a scraping server into a multi-tenant high-throughput push database. For centralized metrics ingress, use a backend with authentication, per-tenant quotas, policies, and appropriate durability/HA semantics.

### 8.6. OTLP Receiver and Other Ingest Endpoints

If the deployed version supports the OTLP receiver, protect it with the same principles as remote write: workload sender AuthN, transport encryption, rate/cardinality limits, owner/team identity, and data scope controls. Do not enable the OTLP receiver solely because the organization uses OpenTelemetry without first defining the proper ingest path and trusted sources.

### 8.7. Do Not Confuse Remote Read with Safe Query-Only Access

Prometheus can be configured to remote-read/query data from other systems. Permission to send queries to a Prometheus instance with external backend integrations can **indirectly trigger queries/costs on that backend**. The official Security model warns of consequences if the query path ends in a system such as a relational database.

Do not assume "a local Prometheus only has 15 days of TSDB so it certainly cannot read data from the central store." Inspect actual remote read/query federation/backend integrations.

### 8.8. Capability-Based Access Control Model

| Capability | Example Principals | What Needs Protection |
| --- | --- | --- |
| `metrics.read` | Approved Grafana clients, on-call staff | Data and metadata by trust domain, query cost |
| `scrape.read` | Prometheus collectors | Exporter endpoints/TLS/client credentials |
| `ingest.write` | Trusted remote write/OTLP senders | Authentication, quotas, data integrity |
| `rules.manage` | Platform GitOps/Operator | Review, RBAC, injection/alert storms |
| `config.manage` | SRE/platform owners | Scrape targets, secrets, SD, relabel, flags |
| `admin.tsdb` | Approved maintenance | Destructive operations/backups/access logging |
| `lifecycle.control` | Approved deployment automation | Reload/shutdown and availability |

This is a **capability taxonomy for design**, not a list of built-in RBAC roles available in vanilla Prometheus.

## 9. Sensitive Data: Treat Metrics and Metadata as Readable Assets

### 9.1. Types of Information That Should Not Be Put in Labels

| Data Type | Bad Label Example | Consequence |
| --- | --- | --- |
| Authentication secrets | `api_token`, `password`, `session_cookie` | Readable via query API, logs, backups |
| PII | Email, phone number, street address | Privacy violation and increased cardinality |
| Request identifier | Per-request UUID, arbitrary raw trace ID | Huge series churn/Head/WAL growth |
| Parameterized URLs | `path="/pay?token=..."` | May expose PII/tokens; nearly unbounded values |
| Internal topology | Sensitive hostnames, IPs, namespaces | May help unauthorized actors map the system |
| Sensitive business data | Per-customer revenue/transaction amount | Metric value alone is enough to leak information |
| Error details/raw SQL | Exception messages containing data strings | Sensitive information leaks into metric labels |

**Not every IP/host is secret**, but classification must follow organizational policy. Prometheus does not evaluate classification on its own. In multi-team systems, even the count of series per customer/namespace can reveal activity.

### 9.2. How to Design Clean Instrumentation

Instead of:

~~~text
http_requests_total{
  path="/api/customer/981234/payment?token=abc",
  user_email="person@example.test",
  request_id="a-unique-value-per-request"
} 1
~~~

use:

~~~text
http_requests_total{
  route="/api/customer/{id}/payment",
  method="POST",
  status_class="2xx",
  service="payments"
} 12000
~~~

The number of route templates, methods, and status classes is bounded; place IDs in logs/traces with appropriate access controls. Do not put a secret as a **hashed value** into a metric label and assume it is safe: hashes of values from a small domain can be guessed, and they still create cardinality per identity.

### 9.3. Labels in Alert Annotations Can Also Leak

Alertmanager can forward annotations via email/chat/pager:

~~~yaml
annotations:
  summary: "Checkout error"
  description: "service={{ $labels.service }}, cluster={{ $labels.cluster }}"
~~~

Keep data minimal; **never** embed user IDs/emails/tokens/raw exceptions. Notification copies can persist in systems outside Prometheus longer than TSDB retention.

### 9.4. Exemplars and Trace Linkage

Prometheus supports **exemplars** in appropriate metric types/versions, which can contain trace IDs or labels used to link to a tracing system. A trace ID is not necessarily a secret, but it can become a key that opens sensitive trace data if the tracing system has weak access control.

When surfacing exemplars in Grafana or query APIs:

- Ensure the query/tracing datasource also has independent AuthZ.
- Do not treat the link from metric to trace as automatically granted access.
- Do not put PII into exemplar labels.
- Verify retention/tenant identity in both the metrics backend and the tracing backend.

### 9.5. Do Not Log Queries and Sensitive Data Indiscriminately

Query logs can be useful for measuring query cost and auditing, but PromQL strings themselves can contain tenant IDs, label values, or mistakenly attached tokens. If collecting query logs, apply retention and access policies to the logs themselves, and scrub sensitive data where appropriate.

## 10. Kubernetes: RBAC, NetworkPolicy, and Prometheus Operator

### 10.1. Kubernetes RBAC Controls the **Kubernetes API**, Not the Prometheus Query API

A ServiceAccount Role/ClusterRole for Prometheus might look like:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-target-discovery
  namespace: app-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
~~~

This is an **RBAC example for discovery in a single namespace**, not a complete configuration for all Kubernetes SD roles. In production, discovery permissions may require namespaces/nodes/EndpointSlices depending on `kubernetes_sd_configs`.

This RBAC controls **which Kubernetes objects Prometheus can see** via the Kubernetes API; it **does not** prevent someone from calling `http://prometheus:9090/api/v1/query` if the network/API remains open. Never treat `kubectl auth can-i get pods` as a test of per-series authorization.

### 10.2. Prometheus Operator: Anyone Who Can Edit CRDs Can Alter the Data Plane

In a cluster using Prometheus Operator, anyone permitted to update:

~~~text
Prometheus CR
ServiceMonitor / PodMonitor / ScrapeConfig
PrometheusRule
Secrets / ConfigMaps / additionalScrapeConfigs
~~~

can affect targets, scrape credentials, queried/recorded metrics, or alerting rules. A team allowed to create a `ServiceMonitor` selected by a Prometheus CR across multiple namespaces can increase target counts, CPU/ingest, or cause Prometheus to access unintended endpoints if selectors/egress are unrestricted.

Design following least privilege:

- Restrict ServiceMonitor creators to appropriate namespaces/targets.
- Review Operator selectors and namespace selectors; do not blindly select all CRDs.
- Manage CRD/Helm values changes via GitOps, policy/admission, and review.
- Keep secret/TLS credential sources read-only for only the required ServiceAccounts.
- Do not grant permissions to modify lifecycle/admin flags to people who only need to view dashboards.

### 10.3. NetworkPolicy: Blocking Bypass Paths on the Pod Network

An **illustrative sample** NetworkPolicy for the `monitoring` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prom-query-from-gateway-only
  namespace: monitoring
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
              kubernetes.io/metadata.name: observability-gateway
      ports:
        - protocol: TCP
          port: 9090
~~~

**Conditions:** The CNI must properly support/enforce NetworkPolicy; `podSelector` must match actual pods; the namespace label `kubernetes.io/metadata.name` must exist and be accurate; other workflows such as self-scrape, operator/config reload, health probes, remote read, or Alertmanager may require separate paths. This **is not a production-ready manifest to copy directly**.

If the policy blocks all callers except the gateway, that only protects network ingress to the selected pods. It **does not segregate data** among users going through the gateway if the gateway does not enforce AuthZ. Furthermore, Kubernetes NetworkPolicy primarily governs Pod traffic and does not automatically protect a Prometheus exposed outside the cluster via a path not subject to that policy.

### 10.4. Kubernetes Services and Port-Forwarding

Users with `kubectl port-forward` permission to a Pod/Service in an allowed namespace can create a tunnel to the Prometheus endpoint unseen by the ingress/reverse proxy. Therefore, when enforcing proxy-only access:

- Audit RBAC for `pods/portforward` and `pods/exec` permissions.
- Restrict who can reach the Pod network directly or read ServiceAccounts/Secrets.
- Put break-glass access under audit/approval.
- Verify all Service/Ingress/NodePort/LoadBalancer/port-forward paths.

NetworkPolicy + proxy does not replace reviewing Kubernetes API permissions.

### 10.5. Scrape Credentials and ServiceAccounts

When Prometheus scrapes Kubelet, exporters, or endpoints requiring a Bearer token, do not use a token with Kubernetes cluster-admin privileges. Use minimal ServiceAccounts/workload identities, separate credentials by trust domain, and rotate them. If mounting a `Secret` into the Prometheus Pod, review Secret read permissions for the Operator, Pod spec, backups/snapshots, and anyone able to `exec` into the container.

### 10.6. HA Replicas Must Share the Same Security Policy

A Prometheus HA pair A/B may scrape the same targets and send alerts/remote write together. If only A receives the new CA/token, B hits `up=0`, breaking proper HA. If A/B share an overly broad credential, compromising one replica can expose all targets.

Checklist when rotating:

1. Create/deliver the new credential to all replicas via a supported mechanism.
2. Verify trust chains, cert SANs, and credential mount permissions.
3. Test scrape/remote write/query on both A and B after reload.
4. Revoke the old credential in the right order without causing an outage.
5. Verify dashboards/alerts and backend authentication remain operational.

## 11. Preventing DoS from Queries, Cardinality, and Samples

### 11.1. Read Queries Also Consume Significant Resources

Suppose:

~~~text
Active series: 2,000,000
Query range: 30 days
Step: 5 seconds
~~~

Number of evaluation timestamps:

\[
\frac{30\times24\times3600}{5}+1=518{,}401.
\]

If each evaluation scans many series and samples, the query can consume substantial CPU/RAM/IO; **do not** infer that every time step scans all 2 million series in full, as the query engine has optimizations/behaviors depending on the expression. The number above simply illustrates the **requested resolution**, highlighting that allowing extremely small steps over long ranges can be very expensive.

### 11.2. Prometheus Limits

Version-dependent flags/settings include:

~~~text
--query.timeout
--query.max-concurrency
--query.max-samples
~~~

Per [Prometheus CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/), these limit execution time, concurrent queries, and the number of samples a query can load into memory. Newer versions may include additional **query cost** features/flags; check your version because not every option is enabled by default.

However:

- `timeout` does not stop a query from causing CPU/RAM spikes before timing out.
- `max-samples` does not replace HTTP rate limiting or per-user quotas.
- `max-concurrency` is a server-level limit and does not automatically enforce per-team fair-share.
- The returned query `limit` only caps the number of series in the **response**, not necessarily the engine's work across execution.

### 11.3. Per-User/Tenant Quotas Require a Separate Layer

For example, an organization with a query gateway:

| Tenant | Illustrative Requests/Minute | Illustrative Concurrency | Dataset |
| --- | ---: | ---: | --- |
| SRE on-call | 60 | 3 | Approved platform metrics |
| Payments dashboards | 30 | 2 | Payments data only |
| Batch report | 6 | 1 | Approved aggregates |

These numbers are **allocation examples**, not product benchmarks. A system with 2 million active series may need different policies. Quotas should be based on execution cost and access permissions, monitored, and tested under realistic load.

### 11.4. Dynamic Labels Cause Storage DoS

A metric:

~~~text
http_requests_total{request_id="<unique-id-per-request>"} 1
~~~

can create a new series per request. At 1,000 requests/s with a new label value per request, there can be **60,000 new series identities/minute** from that metric alone, before counting replicas/federation. This drives up Head series churn, WAL/compaction load, and query metadata, even if query access is well protected.

Do not treat `sample_limit` as a complete cure for broken instrumentation; remove dynamic labels at the source, use route templates, and restrict tenants/scrape targets.

### 11.5. Monitoring the Query Tier

~~~promql
# Sample self-metrics to verify against your version.
prometheus_engine_queries
prometheus_engine_queries_concurrent_max
prometheus_tsdb_head_series
rate(process_cpu_seconds_total[5m])
process_resident_memory_bytes
~~~

Metric names and semantics may vary by version and exporter process; verify the actual `/metrics` output before adding them to recording/alerting rules. Also observe query duration distribution, timeout/error rates, active queries, HTTP 4xx/5xx, CPU throttling, memory OOM, disk IOPS, and remote write/federation backlogs.

If query pressure increases, do not simply block a user manually without evidence. Collect audits per policy, identify expensive queries, optimize recording rules/metric design, isolate query workloads, and apply quotas.

## 12. Docker Compose Lab: Basic Auth Succeeds Without Per-Metric ACLs

### 12.1. Purpose, Safety, and Conditions

This lab proves a key point **without needing access to any production system**:

> A Prometheus server with two synthetic time series; a valid Basic Auth account can query **both**, even when a dashboard assumes only one is visible.

The lab uses local Docker Compose, **creates no customer data**, and enables no admin/lifecycle/remote-write receiver flags. Host ports bind only to `127.0.0.1`. The lab's Basic Auth runs over HTTP **only on the loopback host**, which is **not a production configuration**; do not use real accounts/passwords and do not expose it on a network. Production requires TLS or equivalent approved transport protection.

~~~mermaid
flowchart TB
    USER["Local lab tester"] -->|"HTTP localhost + Basic Auth"| P["Local sandbox Prometheus"]
    P --> T[("Local TSDB")]
    R["Recording rule lab_payments_visibility_score"] --> T
    S["Recording rule lab_identity_visibility_score"] --> T
    T --> Q["HTTP API /api/v1/query"]
    Q --> RES["One reader gets both series"]
~~~

Do not run this lab against a Prometheus serving real workloads. Do not run heavy queries, test admin APIs, or expose it to the Internet.

### 12.2. Directory and Four Lab Files

~~~text
prometheus-security-lab/
  prometheus.yml
  rules.yml
  generate-web.py
  compose.yaml
  web.yml                # generated later by script; contains bcrypt hash
~~~

Here `web.yml` is **generated** so no plaintext password needs to be stored in Git.

### 12.3. File `prometheus.yml`

~~~yaml
global:
  evaluation_interval: 10s

rule_files:
  - /etc/prometheus/rules.yml

# The lab does not scrape external endpoints; it only evaluates constant recording rules.
scrape_configs: []
~~~

No exporter/ServiceMonitor is needed. `vector(1)` and `vector(2)` are vector literals; recording rules run every 10 seconds to create synthetic samples in the TSDB.

### 12.4. File `rules.yml`

~~~yaml
groups:
  - name: security-lab.visibility
    interval: 10s
    rules:
      - record: lab_payments_visibility_score
        expr: vector(1)
        labels:
          team: payments
          classification: internal
      - record: lab_identity_visibility_score
        expr: vector(2)
        labels:
          team: identity
          classification: restricted
~~~

The `_score` metric name is a synthetic Gauge, **not a real business Counter or sensitive information**. `classification="restricted"` is merely a data label; it does not cause Prometheus to deny readers.

### 12.5. File `generate-web.py`: Generate a Bcrypt Hash via Prompt

~~~python
from getpass import getpass
from pathlib import Path

import bcrypt

password = getpass("Create a throwaway lab password: ")
if not password:
    raise ValueError("Password must not be empty")
if len(password.encode("utf-8")) > 72:
    raise ValueError("Use a lab password shorter than 73 UTF-8 bytes")

digest = bcrypt.hashpw(
    password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")

content = "basic_auth_users:\n  sandbox_reader: '" + digest + "'\n"
web_file = Path("web.yml")
web_file.write_text(content, encoding="utf-8")
print("Generated web.yml with bcrypt hash (no plaintext password saved)")
~~~

**Sandbox use only:** the script does not write the plaintext password to disk; `web.yml` contains a hash but must still be treated as authentication material requiring protection. In production, deliver hashes/secrets via secret management with minimal read permissions. In the lab, the Prometheus container image typically runs as a user other than the file owner, so before mounting you must ensure the container can read `web.yml`; **do not** apply a `chmod 600` recommendation and then loosen the entire container to root when hitting Permission denied.

To generate the file:

~~~bash
# Inside the lab directory, on a machine with Python 3 and package install permissions.
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install bcrypt
python3 generate-web.py

# Check schema only if needed; do not put hashes into logs/chat.
promtool check web-config web.yml
~~~

On Windows PowerShell, the virtualenv activation command differs; you can invoke the Python interpreter directly inside `.venv`. `promtool check web-config` requires promtool to be installed at a compatible version; if unavailable, use the validator bundled with the container via an approved environment method. **The worker does not execute these commands**; they are lab instructions for the learner.

### 12.6. File `compose.yaml`

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --web.config.file=/etc/prometheus/web.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - ./web.yml:/etc/prometheus/web.yml:ro
      - prometheus-lab-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"

volumes:
  prometheus-lab-data:
~~~

**Four safety points:**

1. The container only publishes HTTP on host loopback `127.0.0.1:19090`.
2. No `--web.enable-admin-api`, `--web.enable-lifecycle`, or `--web.enable-remote-write-receiver`.
3. Does not scrape real exporters or remote-read/write to external backends.
4. Config files/`web.yml` are mounted read-only and the TSDB has a dedicated named volume.

**Differences from production:** uses the `latest` image and Basic Auth over loopback HTTP for educational purposes; real deployments need pinned image digests/versions, HTTPS/certificates, a secret manager, an AuthZ gateway, and auditing.

### 12.7. Launching After Creating `web.yml`

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
~~~

Expected Prometheus listening address:

~~~text
http://127.0.0.1:19090/
~~~

If the container fails to start:

- `web.yml` does not exist or is unreadable inside the container.
- `web.yml` is malformed or the bcrypt hash is invalid.
- Port 19090 is already occupied by another process.
- Docker Desktop/daemon is not ready.

Do not fix permissions by running the container as root or deleting all storage before identifying the cause.

### 12.8. Step A — Unauthenticated Requests Must Be Rejected

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_payments_visibility_score'
~~~

Expected:

~~~text
401
~~~

HTTP 401 is an **authentication failure**, not "metric does not exist." If 200 is returned, verify that `--web.config.file` is actually enabled, which container owns the port, and whether another proxy is responding.

### 12.9. Step B — Authenticated User Queries the "Public" Metric

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_payments_visibility_score'
~~~

`--user sandbox_reader` makes curl **prompt for the password** interactively; never put the password directly after `:` on the command line, as it can be saved in shell history/process listings. Expected JSON response contains a vector series with `team=payments`, `classification=internal`, value **1** after the first rule evaluation.

### 12.10. Step C — Same Reader Views the "Restricted" Metric

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_identity_visibility_score'
~~~

Expected JSON response has `team=identity`, `classification=restricted`, value **2**.

This is the **result to prove**: Basic Auth authenticates `sandbox_reader`, but the server does not check "this reader only belongs to the payments team." Even though the second metric has `classification=restricted`, it resides in the **same queryable TSDB**.

Prometheus is not being attacked; this is expected behavior matching the trust model and capabilities of Basic Auth.

### 12.11. Step D — Label Discovery Also Sees the Dataset

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/labels'

curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/label/team/values'
~~~

Expect `team` in label names and `payments`, `identity` in label values once the rules produce series. In production, label discovery can reveal topology or tenant names even if the user has not read specific metric values.

### 12.12. Step E — Read Flags Read-Only, Do Not Call Admin Endpoints

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/status/flags'
~~~

Look for flags such as:

~~~text
web.enable-admin-api
web.enable-lifecycle
web.enable-remote-write-receiver
~~~

In the lab, they are **not enabled**. **Do not call** `/api/v1/admin/tsdb/delete_series` or `/-/quit` to test; there is no need to issue dangerous requests to prove a flag is currently false.

### 12.13. Step F — A Second Account Still Has the Same Query Scope

If you add `sandbox_reader_2` with a valid bcrypt hash to `web.yml` per the instructions, both usernames still have **full web server access** across enabled routes. There are no label-based permissions between the two users in `basic_auth_users`.

Only test this in the lab, never using production passwords. Web configuration is re-read per HTTP request in current versions per documentation, though verify the implementation/version and that the updated config is properly mounted in the container if you change hashes. This step is **optional**; Steps B/C already suffice to prove the authorization limitation.

### 12.14. Step G — Stopping and Retaining/Cleaning Data Properly

~~~bash
docker compose down
~~~

This command normally **preserves the named volume** containing the synthetic TSDB. When completely removing the lab, you may delete disposable resources after confirming the right Compose project and that no data needs to be kept. Never run volume/block/WAL deletion commands on any production Prometheus.

Note that `web.yml` containing the bcrypt hash remains in the directory after stopping; delete/rotate lab credentials per environment policy and avoid committing that file.

### 12.15. Results to Record on the Assessment Sheet

| Test | Expected | Meaning |
| --- | --- | --- |
| Query without credentials | 401 | Authentication boundary works |
| Query payments with valid user | 200, value 1 | Authenticated user can read series |
| Query identity with **same** valid user | 200, value 2 | Basic Auth has no per-metric ACL |
| Label `team` values | Shows `payments` and `identity` | Metadata also requires a data boundary |
| Admin/lifecycle flags | Disabled | Lab does not grant mutating capabilities |
| Container port | Host loopback only | Reduces network exposure in lab |

**This lab does not prove** that a query gateway provides tenant isolation, nor does it prove HTTPS. It proves a narrow but critical point: **AuthN in vanilla Prometheus does not equal per-series AuthZ**.

## 13. Design Lab — Choosing an Architecture for Three Trust Domains

### 13.1. Hypothetical Requirements

A company operates:

~~~text
Team A: internal web analytics
Team B: sensitive payments metrics
Platform: node/Kubernetes health + service-wide aggregates
~~~

Desired permissions:

- Team A reads A's raw series; does not read B's raw payments.
- Team B reads B's raw series; does not read A's raw data without permission.
- Platform on-call reads approved health metrics and aggregate KPIs.
- Certain business executives read aggregate KPIs, with **no** access to raw per-tenant details.
- Nobody outside approved operators may modify rules/config/admin APIs.

### 13.2. Option A — One Shared Prometheus + Separate Grafana Dashboards

~~~text
All exporters → One Prometheus → Grafana dashboards Team A/B
~~~

**Fails** the requirements if users have permission to query the shared datasource or access the Prometheus API directly without data AuthZ. Dashboard folder permissions only hide dashboards; they do not enforce row/series-level access.

### 13.3. Option B — Two Separate Raw Prometheuses + One Shared Aggregate Prometheus

~~~mermaid
flowchart LR
    A["A exporters"] --> PA["Prometheus A"]
    B["B exporters"] --> PB["Prometheus B"]
    PA --> RA["Approved recorded aggregate A"]
    PB --> RB["Approved recorded aggregate B"]
    RA --> G["Shared aggregate Prometheus"]
    RB --> G
    UA["Users A"] --> PA
    UB["Users B"] --> PB
    UP["Platform/executive approved users"] --> G
~~~

This is **one viable option** provided that:

1. Network/AuthN/AuthZ prevent A from calling B or the raw backends.
2. The shared aggregator ingests **allowlisted aggregates only**, never federating raw metrics.
3. Aggregate outputs contain no sensitive data under classification policy.
4. Admin/GitOps access and Alertmanager routing are separated appropriately.
5. Remote storage/backups do not merge data in ways that break boundaries.

### 13.4. Option C — Managed Multi-Tenant Backend

A dedicated backend can provide isolation via tenant credentials and policy, provided you verify:

- Ingest path: senders cannot spoof another tenant.
- Query path: query/series/labels/metadata APIs all enforce tenant scope.
- Rule/alert path: a tenant's ruler/Alertmanager cannot read/route another tenant's data.
- Admin path: deletion/retention/snapshot access is separated.
- Grafana datasources: do not reuse an overly broad credential.

Do not use `tenant=...` in a sample label as a boundary if the header/workload identity is unauthenticated.

### 13.5. Decision Matrix

| Criterion | One Prometheus + dashboards | Separate TSDBs + shared aggregates | Tenant-aware backend |
| --- | --- | --- | --- |
| Native raw query isolation | **No** | **Possible**, via separated data and network | Depends on product/config |
| Sharing global KPIs | Easy, but risks reading raw data | Via allowlisted aggregate dataset | Via tenant-aware query/public aggregate |
| Operations/cost | Simplest | More Prometheus instances/resources | More complex backend |
| Bypass risk | High if datasource is shared | Must protect direct backends | Must protect identity/headers/gateway |
| Production suitability | Only when everyone shares the same trust domain | Fits distinct trust domains | Requires product-specific security evaluation |

**Exercise:** Draw the trust boundaries and annotate each arrow with who authenticates, who authorizes, what data can traverse it, how to detect direct API bypasses, and the consequences if a credential leaks.

## 14. Access Management, Auditing, and Incident Response

### 14.1. Minimum Inventory for Every Prometheus Endpoint

An asset inventory table for security reviews:

| Field | Example | Why Needed |
| --- | --- | --- |
| Server name/cluster | `prometheus-payments-prod` | Identify owner and blast radius |
| URL/listener | `https://metrics-payments.internal` | Know query ingress paths |
| Data classification | Internal/confidential | Select policy |
| TSDB scope | Payments production only | Know maximum readable dataset |
| HTTP auth mechanism | mTLS + OIDC gateway | Verify AuthN |
| Authorization source | Policy gateway/tenant backend | Verify AuthZ |
| API entrypoints | Ingress/Service/port-forward | Find bypasses |
| Enabled mutating flags | Admin/lifecycle/ingest | Control capabilities |
| Data egress | Remote write, federation, backups | Track where data goes |
| Secret owners/rotation | Vault/platform team | Credential recovery capability |
| Access logs/audit | Gateway/Kubernetes/IDP | Incident investigation |

Goal: an on-call engineer must be able to answer **who can read this entire TSDB and through which doors?** Without an access-path inventory, trust boundaries cannot be fully evaluated.

### 14.2. Distinguishing HTTP Gateway Logs from Prometheus Query Logs

- **Gateway access logs** can record principal, route, timestamp, status, and request cost/latency—well suited for access control when properly implemented.
- **Prometheus query log** mainly helps analyze queries/performance; it may not identify the end user directly, since requests arrive through a shared Grafana credential.
- **Kubernetes audit logs** reveal who modified Prometheus CR/ServiceMonitor/Secret/Role objects, not every HTTP query to Prometheus.
- **Identity provider logs** show login/SSO events, not which series a user viewed.

To investigate an unauthorized query, correlate these log streams **using request/correlation IDs and authenticated identities**, limit storing sensitive PromQL/label values, and apply appropriate retention.

### 14.3. Break-Glass Access Provisioning

When an SRE needs to read sensitive data during an incident:

1. Specify the data scope and justification.
2. Grant **time-bounded** access via the appropriate identity/gateway, without distributing shared passwords.
3. Audit principal, time, and actions per policy.
4. Revoke access and invalidate cached sessions/credentials.
5. Evaluate whether runbooks can be improved to reduce future scope expansion.

Never create a permanent bypass `https://prometheus-unauthenticated.internal` just because one incident needed fast access.

### 14.4. Data Retention and Access Revocation

Revoking a user's Grafana permission **does not remove data** from the TSDB or places where it was copied. When revoking access:

- Check whether the user/team holds other service accounts/tokens.
- Check direct backend URLs or shared credentials.
- Check access to backups/snapshots/remote backends.
- Do not assume cached Grafana panels/reports have disappeared.
- Restrict access at both network and API policy levels, not just UI roles.

### 14.5. Protecting the Supply Chain and Runtime Configuration

Only trusted operators should manage binaries/images/flags, `prometheus.yml`, rule files, and web config. With GitOps:

- Pin artifact versions/digests where needed.
- Review PRs modifying targets, credentials, query/admin flags, rule selectors, and external labels.
- Run validation/linting/promtool in CI.
- Use a secrets manager; never print tokens into logs.
- Enforce resource limits, runtime securityContext, read-only mounts, and file ownership.
- Inspect container image upgrades for new capabilities/endpoints.

Permission to change configuration can be more dangerous than query access because it allows scraping different data, leaking secrets, or affecting metric sources.

## 15. Troubleshooting: "Able to View Data That Should Be Restricted" Errors

### 15.1. 20-Symptom Matrix

| Symptom | Likely Cause | Non-Destructive Check |
| --- | --- | --- |
| User only has dashboard A but queries metric B | Broad datasource query permissions | Grafana datasource policy + API token scopes |
| 401 when calling Prometheus directly | Missing/invalid AuthN credential | Proxy auth logs, client config, TLS |
| 403 via gateway but 200 directly on PodIP | Query gateway bypass | NetworkPolicy/Service exposure/port-forward RBAC |
| HTTPS TLS failed | CA/SAN/expired cert | Certificate chain, SNI, client trust |
| Basic Auth returns 200 for all metrics | No per-series ACL in vanilla Prometheus | Data isolation architecture; do not uselessly tweak passwords |
| Team B's metadata names leaked | `/labels`, `/series` still open | API route policy and backend isolation |
| PromQL text leaked in logs | Unscrubbed query logging or reverse proxy logging | Log collection/access retention |
| Grafana query returns 403, direct query returns 200 | Proxy/Grafana-only policy, open backend | Endpoint inventory, network |
| Basic Auth sent over network HTTP | Credential unprotected in transport | TLS endpoints; do not sniff real credentials |
| Query engine frequently OOMs | Heavy queries/cardinality/missing limits | Query metrics, Head, CPU/RAM/timeout |
| Fake team labels appear | Exporter/misconfigured relabel/`honor_labels` | Source identity/target labels |
| Prometheus scrapes "unknown" source | SD metadata/relabeling modified | Config PR, SD owners, target list |
| Pushgateway contains unknown metrics | Untrusted clients allowed to push | Gateway access logs/permissions |
| Blackbox exporter sends unwanted requests | Public/unrestricted probe target endpoint | Egress/probe configs |
| Remote-write receiver has strange data | Overly broad write ingest endpoint | Receiver policy, sender identity, samples |
| `/api/v1/admin` active unexpectedly | Admin flag enabled | Status flags, deployment config |
| Reload/quit exposed | Lifecycle flag enabled | Status flags, gateway paths |
| Alertmanager has silences from unknown source | Broad API access, missing audit | Alertmanager state, auth/roles |
| Team access revoked but still readable | Cached token, service account, direct URL | End-to-end revoke & bypass tests |
| Secret appears inside a label | Instrumentation or exporter bug | Metric schema audit and purge plan |

### 15.2. Runbook When Over-Privileged Query Access Is Discovered

1. **Identify the data:** metric names/time ranges, classification, affected tenants, and whether PII/secrets are present.
2. **Identify the entry path:** Grafana datasource, direct Prometheus API, gateway, port-forward, federation, or backup.
3. **Scope the principal:** account/token/service account, AuthN/gateway logs, and related clients.
4. **Stop further access:** narrow network access or revoke credentials per incident procedure; avoid blindly disrupting production monitoring without a plan.
5. **Preserve evidence:** retain logs, config state, query timestamps, and identities per retention/security policy.
6. **Check for no bypass:** test from different network/trust domains using authorized test identities.
7. **Analyze exposure:** what data was actually accessible, whether downloads/caches/exports occurred; do not claim exfiltration without evidence.
8. **Fix root cause:** enforce per-tenant query boundary or isolate TSDBs, not merely changing dashboard label matchers.
9. **Execute data handling:** assess retention, backups, remote storage, notification copies, and obligations per policy.
10. **Post-check:** regression tests, ownership, and preventing unauthorized access paths from reappearing.

### 15.3. Runbook When Viewers Overload the Query API

1. Detect symptoms: high CPU/RAM, query timeouts/503, concurrent queries, sample limits.
2. Identify queries/time windows/datasources/principals using protected logs.
3. Check whether dashboards auto-select overly wide ranges or tiny `query_range` steps.
4. Apply rate limits/timeouts/query budgets at the right gateway/backend; consider temporarily blocking harmful workloads.
5. Optimize queries/recordings, cardinality/labels, and isolate queries if needed.
6. Verify scraping/recording/alerting still meet SLOs.
7. Record thresholds and regression tests; do not assume every DoS is an attacker, as it may be a trusted user misconfiguring a panel.

### 15.4. Runbook When Fake Labels/Samples Appear

Suppose `service_requests_total{team="payments",cluster="prod"}` appears from an abnormal source:

1. Locate the TSDB series/labels and the scrape target job/instance/source with evidence.
2. Inspect config/relabeling/SD metadata and exporter ownership.
3. Check `honor_labels`, external labels, Pushgateway, or the remote-write receiver.
4. Isolate the source emitting wrong metrics/change policy, preserving evidence before deletion.
5. Assess which recording/alerting rules consumed wrong samples and whether reports need correction.
6. Review ingest credentials, cardinality monitoring, alert routing, and query results.
7. If data deletion is required, follow the approved backup/admin maintenance procedure; do not send ad-hoc admin deletes.

### 15.5. Runbook When an Admin Flag Is Enabled by Mistake

- Read flags/runtime config **non-destructively** via allowed APIs or deployment manifests.
- Determine why the flag was enabled: Helm values, Operator CR, command line, image upgrade.
- Restrict network/route access without breaking all Prometheus monitoring.
- Reset the flag to default OFF in approved GitOps/config and perform a planned rollout.
- Verify post-rollout that unnecessary admin/lifecycle/ingest endpoints are no longer active.
- Audit whether any destructive operations occurred; do not assume "none" simply because data still exists in the TSDB.

## 16. Pre-Go-Live Trust Model Review Checklist

### 16.1. Data Classification and Scope

- [ ] Inventory exists of Prometheus instances, owners, clusters, trust domains, and queryable datasets.
- [ ] All metric labels/HELP/annotations have been evaluated for PII/secrets/cardinality.
- [ ] No customer emails, raw URL queries, tokens, or dynamic request IDs exist in labels.
- [ ] Downstream copies across federation/remote storage/backups/alerts/queries are known.
- [ ] Data retention/deletion/caching policies are clear; historical data is not assumed deleted when an exporter stops.
- [ ] Published aggregate KPIs have been checked for sensitivity thresholds and re-identification risk.

### 16.2. AuthN/AuthZ and Query Scope

- [ ] Only approved users/workloads have paths to call HTTP APIs.
- [ ] HTTPS/TLS/mTLS is enabled at appropriate layers without skipping certificate verification.
- [ ] Basic Auth (if used) uses bcrypt hashes with no plaintext stored in config/Git.
- [ ] Prometheus Basic Auth is not mistaken for per-series/per-tenant ACLs.
- [ ] Grafana dashboard permissions and datasource query permissions are evaluated separately.
- [ ] Unauthorized users cannot query metadata/labels/series or direct backends.
- [ ] If using LBAC/gateway/tenant backend, tested across **all** query/metadata API paths.
- [ ] Tenant identity is derived from trusted authentication policy, not just sample labels.
- [ ] All bypass paths via Service/Ingress/PodIP/port-forward have been reviewed.

### 16.3. Configuration and Write Permissions

- [ ] Admin/lifecycle/remote-write/OTLP receiver flags are enabled only when genuinely needed.
- [ ] Admin endpoints are blocked for users who only need to query metrics.
- [ ] Scrape/SD/relabeling changes have GitOps review/RBAC and source ownership.
- [ ] `honor_labels: true` is not enabled for untrusted exporters without justification/controls.
- [ ] Pushgateway/probe exporters have network ACLs/egress policies.
- [ ] ServiceMonitor/PodMonitor/ScrapeConfig/PrometheusRule permissions have trust boundaries.
- [ ] Alertmanager API/silences/receiver routing are protected by principal.

### 16.4. Availability, Auditing, and Operations

- [ ] Query timeout/concurrency/sample budgets, rate limits, and peak load benchmarks are in place.
- [ ] Query/gateway access logs include identity, protect PII, and have clear retention.
- [ ] Monitoring for resource pressure, query errors/timeouts/HTTP 4xx/5xx is active.
- [ ] Secret rotation/revocation is rehearsed; HA replicas always hold valid credentials.
- [ ] Runbooks exist for unauthorized access, fake metrics, TSDB leaks, and admin endpoint exposure.
- [ ] Negative access control tests have been executed (401/403, cross-team query denied).
- [ ] Time-bounded break-glass access exists, is audited, and is revoked.
- [ ] Post-upgrade reviews cover endpoint/flag/TLS/version compatibility changes.

### 16.5. When Not to Go Live

Do not go live if any of the following lack controls:

- A Grafana user in trust domain A can query raw series from domain B through the same datasource.
- Prometheus holds sensitive metrics while its direct HTTP API is public or uses uncontrolled shared credentials.
- A gateway applies matchers in dashboards but fails to enforce per-tenant queries at the backend or permits bypasses.
- It is unknown who has permission to enable admin/lifecycle endpoints.
- An untrusted exporter can impersonate an important metric/cluster/tenant.
- Label values contain unhandled secrets/PII.
- Query/rule/metadata endpoints overload the server under realistic workloads.
- There is no audit/revocation capability when a credential needs to be revoked.

## 17. Extending Least Privilege to Scrape and Remote Storage Paths

### 17.1. Scraping with a Token Scoped Only to Reading `/metrics`

A Prometheus instance needing to read an authenticated exporter:

~~~yaml
scrape_configs:
  - job_name: payments-secure-exporter
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/payments-scrape-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: metrics.payments.svc.cluster.local
    static_configs:
      - targets:
          - metrics.payments.svc.cluster.local:8443
~~~

**This is an illustrative configuration**, requiring the exporter/gateway to actually accept the Bearer token and present a matching DNS/SAN certificate. The token in `credentials_file` should **only have read permission for the endpoint being scraped**, not Kubernetes cluster-admin or an application token used for transactions. The [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) documentation defines `authorization`, `tls_config`, and other HTTP client options.

### 17.2. Do Not Share Credentials Across Trust Domains

If the same secret is used to:

~~~text
Scrape exporter A
Scrape exporter B
Remote write to backend C
Query Grafana datasource D
~~~

then leaking the token via one Pod or config file can grant unintended access to the other systems. Separate credentials by:

- Sender/receiver identity.
- Service/tenant/namespace trust domain.
- Read/write/admin permissions.
- Purpose and expiration.

Never place client tokens into `external_labels` or `instance`. Labels can be returned via the HTTP API.

### 17.3. Watch Out for Redirects When Calling Endpoints with Credentials

Scrape paths may pass through reverse proxies and HTTP redirects. Verify final domains/paths, Authorization header forwarding rules, and `follow_redirects` per version. Do not assume configuring `scheme: https` prevents redirects to an untrusted destination.

Check certificate/hostname/egress allowlists, especially for multi-target exporter endpoints, so credentials only go to authenticated and approved sources.

### 17.4. Remote Write Needs a Dedicated **Write Identity**

A skeleton:

~~~yaml
remote_write:
  - url: https://remote-metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-ca.pem
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'public_service_.*'
        action: keep
~~~

This example only illustrates **TLS, a dedicated token, and a metric family allowlist**; it does not guarantee privacy policy compliance because labels on `public_service_*` could still contain sensitive data. Applying overly broad or SLO-mismatched `write_relabel_configs` can starve the remote backend of numerators/denominators. With multi-tenant backends, tenant identity must be verified on the receiving side.

### 17.5. The Federation Layer Also Needs a Trust Boundary

If an upstream Prometheus uses:

~~~yaml
scrape_configs:
  - job_name: federate-payments
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"approved:.*"}'
    static_configs:
      - targets: ["payments-prometheus.internal.example:9090"]
~~~

then the `match[]` selector is a **series selection mechanism**, not source access control. Another client calling `/federate` directly with a broad `match[]` without authorization/route policy enforcement can receive data outside the aggregator's allowlist.

Do not cite "federation filters down to `approved:*`" as proof that nobody else can access raw data at the source.

### 17.6. Permission Scope Across the Data Pipeline — Summary Table

| Step | Who Initiates the Connection? | Required Permission | How Data Can Leak/Corrupt |
| --- | --- | --- | --- |
| Exporter `/metrics` | Prometheus scrape client | Read metric source | Source emits PII/forged labels |
| Prometheus query API | User/Grafana/gateway | Query appropriate trust domain | Reads entire TSDB if backend lacks AuthZ |
| Federation `/federate` | Aggregator | Read approved source metrics | Caller alters `match[]`, broad scope |
| Remote write | Sender → receiver | Write allowed metric/tenant | Spoofed labels, high-cardinality ingest |
| Remote read | Query process → backend | Query allowed backend data | Query scope spills into external backend |
| PrometheusRule/config | Trusted GitOps/Operator | Manage rules/config | Expose/transform data, alert storms |
| Alertmanager API | Prometheus + admin/automation | Send alerts, manage routing/silences | Notification/silence tampering |
| TSDB admin/lifecycle | Approved platform operators | Restricted admin/control | Data deletion, reload, shutdown |

**The most critical boundary is what whoever controls a connection can request**, not just an endpoint name or HTTP method type.

## 18. Case Studies — Incident Analysis by Trust Boundary

### 18.1. Case A — Viewer Assigned a Dedicated Folder Can Query Another Service

**Context:** The payments Grafana folder only contains dashboards with `{team="payments"}`. A team still queries `team="identity"` from the same Prometheus datasource.

**Analysis:** Folder/dashboard permissions and datasource query permissions are different; the backend TSDB holds both teams and has no per-series AuthZ.

**Resolution:** Establish data classification; restrict datasource access if supported by edition/product, while **still locking down the direct API**; for strong isolation, place raw data in trust-domain TSDBs/tenant-aware backends and expose only approved aggregates.

**Avoid:** Merely hiding the Explore button, renaming panels, or adding matchers in each dashboard and claiming the data is protected.

### 18.2. Case B — An Untrusted Scrape Job Impersonates Prod

**Context:** A sandbox exporter returns `job="payments-prod"` and `environment="prod"`; after enabling `honor_labels: true`, prod dashboards display anomalous metrics.

**Analysis:** Target labels were not prioritized on collision, and the scrape source crossed the data integrity trust boundary.

**Resolution:** Inspect `honor_labels`/target relabeling, preserve target identity from trusted sources, separate sandbox scrape jobs and source auth, and assess impact on recording rules/alerts. Do not manually edit metrics to cover up the incident.

### 18.3. Case C — Local Grafana Loses Data While Exporter Still Works

**Context:** After the proxy begins requiring Basic Auth, Grafana receives 401 and dashboards show No data.

**Analysis:** There is insufficient evidence to conclude the exporter/Prometheus TSDB lost data. Check TLS trust, datasource credentials, web config version, and network/proxy logs; then verify raw metrics using an authorized principal.

**Resolution:** Restore proper AuthN wiring rather than disabling auth in production for a quick fix; if break-glass is needed, grant temporary access.

### 18.4. Case D — Query API Blocked, Yet Metadata Still Leaks

**Context:** The proxy blocks `/api/v1/query` for non-admin users but allows `/api/v1/labels` and `/series`. Users enumerate service/cluster/tenant IDs.

**Analysis:** Metadata is potentially sensitive data, and the gateway only blocked one route.

**Resolution:** Inventory all HTTP API endpoints/versions, apply consistent policy across the read scope, block direct backend paths, and test with synthetic datasets. Do not call CORS authorization.

### 18.5. Case E — SLO Suddenly Changes When a Region Loses Scraping

**Context:** The global error ratio looks better even though the west region lost metrics; the query only includes the east region.

**Analysis:** Losing numerator/denominator population makes KPIs wrong/misleading; this is not solely query AuthZ, but **data integrity/completeness**.

**Resolution:** Coverage checks against expected source inventory, "observability degraded" alerts, and distinguishing missing data from zero traffic; the query backend must have complete shards and HA dedup before aggregating.

### 18.6. Case F — Remote Write Receiver Left Open on a Shared Network

**Context:** The receiver was enabled to ingest metrics from an internal collector, but the endpoint is routable across the entire cluster without source identity checks.

**Analysis:** Other clients can write out-of-contract metric series, causing spoofing, cardinality growth, or logical corruption (not necessarily physical TSDB corruption).

**Resolution:** Restrict the network, authenticate senders, grant tenant-scoped write permissions, enforce quotas/cardinality policing, and alert on ingest anomalies. For large multi-tenant ingestion, evaluate backends built for that purpose.

### 18.7. Case G — Authorized User's Query Cost Slows Down Alerts

**Context:** A dashboard runs a long `query_range` with a tiny step across hundreds of thousands of series at peak. Rule evaluations slow down and monitoring misses latency targets.

**Analysis:** Read access is a resource-consuming privilege; Prometheus does not provide per-user CPU fair-sharing by itself.

**Resolution:** Query cost/timeout/concurrency/response budgets, per-principal gateway rate limits, rule recording/preaggregation, high-cardinality instrumentation fixes, and query isolation. Do not label an accidental panel misconfiguration as an "attack."

### 18.8. Case H — Retention Expired on Prometheus, Yet Data Remains in Backups

**Context:** A team removed a token from labels, waited for local TSDB retention to age out the samples, and declared the token completely erased.

**Analysis:** Federation, remote storage, snapshots/backups, query logs, and alert notifications may still retain old values.

**Resolution:** Inventory every copy and apply appropriate purge policies, assess incident/privacy obligations, and rotate the compromised secret rather than relying solely on local retention. Report accurately on the verified scope.

## 19. Self-Check Questions and Exercises

1. According to the official trust model, what scope of time series can a user with HTTP access to Prometheus read?
2. Why is vanilla Prometheus not considered a multi-tenant TSDB with per-series RBAC?
3. Distinguish dashboard access, datasource query access, and dataset authorization.
4. If a Grafana dashboard only contains `{team="payments"}`, what prevents a user from querying `{team="identity"}`?
5. Does Prometheus Basic Auth restrict `payments-reader` to only reading metrics with `team=payments`?
6. What mechanism does Basic Auth use to protect username/password in transit over plain HTTP?
7. Why is TLS required when using Basic Auth over a network?
8. Which flag loads Prometheus's web config for TLS/Basic Auth?
9. How do `prometheus.yml` and `web.yml` differ in configuration scope?
10. Why do two usernames in the same `basic_auth_users` not imply two separate query scopes?
11. Distinguish AuthN, AuthZ, and transport encryption in one sentence each.
12. Does a reverse proxy with SSO solve multi-tenancy if it does not enforce per-series data policy?
13. If a proxy blocks `/api/v1/query` but leaves `/api/v1/query_range` open, can data still leak?
14. If a proxy blocks both query routes but leaves `/api/v1/labels` open, what information can leak?
15. Why does blocking only the UI route not stop curl from calling the HTTP API?
16. Do Grafana dashboard permissions replace datasource query permissions?
17. Are Grafana's datasource control/LBAC features identical across all editions?
18. When someone is permitted to query a shared Grafana datasource, do credentials sent to Prometheus typically represent the user or the Grafana service account?
19. Which bypass paths must be checked when relying on a query gateway?
20. Why can a gateway that appends matchers via string concatenation be unsafe?
21. Does the label `tenant=customer-a` in a series prove the tenant identity of the writer/reader?
22. If multiple tenants share one TSDB without server-side query filtering, can a valid user modify PromQL to read another tenant?
23. Does a recording rule aggregated by team automatically block users from querying raw series on the same TSDB?
24. If Prometheus A and B are separated, yet all users have network access to both, is data isolation complete?
25. In a shared aggregate architecture, why must only allowlisted aggregates be ingested?
26. What are the benefits and costs of separating Prometheus instances by trust domain?
27. What do `job` and `instance` attached by a scrape target usually signify?
28. With `honor_labels: false` and a colliding `job` from the exporter, which label takes precedence?
29. With `honor_labels: true`, what risk arises if an exporter is untrusted?
30. Why does enabling `honor_labels: true` for a trusted federation source have a different rationale from enabling it for every application exporter?
31. How can someone permitted to modify service discovery metadata affect Prometheus data/labels?
32. Does dropping a metric in `metric_relabel_configs` stop the exporter from sending it in the HTTP scrape body?
33. After adding a metric relabel drop rule, is previously ingested data automatically deleted?
34. Why must Pushgateway be treated as a write surface even though Prometheus normally pull-scrapes?
35. What risky type of request can multi-target exporters like Blackbox generate?
36. What is the difference between `/api/v1/query` and `/api/v1/query_range`?
37. Besides sample values, which APIs can expose metric names/labels/topology?
38. Is `/api/v1/status/config` a safe excuse to put any secret into arbitrary config fields?
39. Which flag enables the Prometheus TSDB admin API, and what is its usual default state?
4. Which flag permits HTTP reload/quit, and why shouldn't dashboard viewers be granted it?
41. Which endpoint does the remote-write receiver use, and does it require read or write permission?
42. Can the OTLP receiver create risks similar to the remote-write receiver?
43. Why is CORS not an authorization mechanism for curl/non-browser clients?
44. When mutating endpoints are enabled, is CSRF protection handled automatically by vanilla Prometheus?
45. Why does a read-only query still pose a DoS risk?
46. Does `--query.max-concurrency` automatically enforce per-user fair sharing?
47. Does `limit` in an HTTP API response guarantee the query engine spent little resources beforehand?
48. Suppose a query range covers 30 days with a 5s step; how many evaluation timestamps are there (inclusive of both endpoints)?
49. If a label generates a new ID for every request at 1,000 RPS, how many new series identities per minute can be created?
50. Why does Kubernetes RBAC `get/list/watch pods` not automatically authorize `/api/v1/query`?
51. When using NetworkPolicy, what technical conditions are needed for the policy to actually take effect?
52. Why must `kubectl port-forward` be included in the threat model?
53. When rotating scrape credentials in an HA pair, what must be verified on both replicas?
54. When an alert is FIRING without notifications, which part of the pipeline needs checking?
55. Can a hashed `user_email` metric label be considered safe by default?
56. In the lab, why does `sandbox_reader` receive 200 for both payments and identity metrics?
57. In the lab, what does 401 without credentials prove, and what does it not prove?
58. If a user changes an expression to `vector(1)` and gets 200, does that prove they have permission to read all metrics?
59. What is the difference between data scope defined by TSDB retention and data scope defined by AuthZ?
60. Why might a snapshot or backup still contain data even after a metric is dropped on the exporter?
61. When a Prometheus instance uses remote read or federation, how far can a user's read capability extend?
62. What principles should be verified if a Prometheus-compatible backend advertises multi-tenancy?
63. When the admin API is enabled, should you test `delete_series` in production to verify permissions?
64. Why should an exporter's service account not be granted Kubernetes cluster-admin?
65. If a Prometheus read-only endpoint is exposed without leaking credentials, what security incidents can still occur?
66. When a cluster/shard loses telemetry yet the error ratio stays low, what should be done before reporting a healthy SLO?
67. What must be logged at the gateway if you need to audit who queried the backend?
68. How can query/audit logs themselves be protected from leaking labels/PII?
69. State the conditions that prove a data isolation boundary **cannot be bypassed**.
70. Design a runbook for handling a case where a Team A user can query Team B's raw metrics.

### Answers and Grading Guide

- **1–5.** (1) All queryable time series on the Prometheus endpoint (and much operational data), per the security model. (2) No native per-series RBAC on the basic TSDB. (3) Dashboard resource vs. permission to query a datasource vs. backend data policy. (4) Only actual AuthZ/data isolation mechanisms, not matchers in a dashboard. (5) No.
- **6–10.** (6) Basic Auth only Base64-encodes credentials; it does not encrypt transport. (7) TLS protects credentials and content. (8) `--web.config.file`. (9) Web listener TLS/auth vs. scrape/rules/storage configuration. (10) Basic users get full web-server access across enabled routes.
- **11–15.** (11) AuthN verifies identity; AuthZ decides permitted actions/datasets; TLS encrypts and authenticates the channel. (12) No, if all users still query the entire TSDB. (13) Yes, `query_range` also reads data. (14) Metric names, label keys/values, topology. (15) HTTP APIs have separate routes.
- **16–20.** (16) No. (17) No, they depend on edition/version/config. (18) Often a backend datasource credential used by Grafana; verify the specific authentication setup. (19) Direct PodIP/Service/NodePort/port-forward, metadata/series/federation routes. (20) Bypassable via PromQL syntax/vector operators or failing to cover all query forms.
- **21–25.** (21) No; labels are data. (22) Yes, if the query API allows all series in the TSDB. (23) No. (24) No, network/auth boundaries are still missing. (25) Ingesting raw data turns the shared aggregator into a shared sensitive data store.
- **26–30.** (26) Separates TSDB query scope at the cost of process/retention/administration overhead. (27) Target scrape job/instance. (28) Target labels win; colliding exporter labels become `exported_*`. (29) Source spoofing target identity. (30) Trusting a managed federation source vs. an untrusted exporter.
- **31–35.** (31) Target selection/scrape labels and integrity. (32) No, the scrape payload is already received before filtering. (33) No, retention/backups remain. (34) Clients push/modify/delete metric groups. (35) Sending outbound probe requests to caller-chosen destinations, creating SSRF-like risks.
- **36–40.** (36) Instant query vs. range/time-series evaluations. (37) `/labels`, `/label/.../values`, `/series`, `/metadata`, status APIs. (38) No; secrets must go in designated secret fields with protected file/HTTP access. (39) `--web.enable-admin-api`; default off. (40) `--web.enable-lifecycle`; provides reload/quit mutating operations.
- **41–45.** (41) `/api/v1/write` when receiver is enabled; write/ingest. (42) Yes, needs AuthN/quotas/ownership. (43) CORS is a browser origin policy. (44) No, the Prometheus security model states there is no built-in CSRF protection on mutating endpoints. (45) Queries can exhaust CPU/RAM/IO or overload downstream backends.
- **46–50.** (46) No, it is a server-level limit. (47) No, a result limit does not equal an execution cost budget. (48) 518,401. (49) 60,000/minute assuming each request creates a new series. (50) Kubernetes API RBAC is independent of the Prometheus HTTP query API.
- **51–55.** (51) CNI enforcement, selectors actually matching, proper ingress/egress, no bypasses. (52) It can tunnel access to the backend bypassing the proxy. (53) Both A and B read valid credentials, verify TLS, and keep scraping/remote write healthy. (54) Alertmanager network/routing/silences/inhibitions/delivery. (55) No; hashes can be guessed and still create series identities.
- **56–60.** (56) Same TSDB and Basic Auth lacks per-series ACLs. (57) AuthN works, does not prove dataset-level AuthZ. (58) No, only proves the query engine evaluates a simple expression. (59) One limits available data history; the other limits which identity may read. (60) Old data is copied/stored independently.
- **61–65.** (61) Up to any series/remote datasets the query engine can reach via integrations. (62) Tenant identity AuthN, read/write/admin scopes, metadata paths, bypasses, quotas, audit. (63) No, check flags/read-only config and use sandboxes/approved maintenance. (64) Permissions far exceed reading metrics, increasing blast radius. (65) Leaking metric values/topology/metadata or DoS via queries.
- **66–70.** (66) Check source coverage/expected inventory, mark observability degraded. (67) Identity, route, timestamp, status, cost/latency, and correlation ID per policy. (68) Scrub/retention/access control and protect storage/log channels. (69) Block all direct paths, enforce AuthZ across all query/metadata endpoints, avoid overly broad shared credentials, run negative tests. (70) Identify scope and access path, block access and preserve evidence, fix data boundary, test bypasses, audit/purge per policy.

### Three Applied Exercises

**Exercise 1 — Access Control on a Single Prometheus:** A team proposes creating two Basic Auth users on the same instance and writing `team` onto every time series. Using the Section 12 lab scenario, prove why this **does not** restrict each user's read permissions, then propose at least two alternative architectures.

**Exercise 2 — Query Resources:** A team allows `query_range` up to 90 days with a 1-second step and no per-user rate limiting. Create a plan to control the query workload **without running dangerous benchmark queries in production**, covering rule evaluation SLOs, memory ceilings, gateway quotas, and monitoring.

**Exercise 3 — Data Paths Outside the TSDB:** A system removes a PII-containing label from an exporter. List every place that must be checked (local TSDB, remote storage, federation, snapshots, query logs, alerts/notifications, exports) and write an honest incident notice about the verified scope of remediation.

## 20. Official Documentation, References, and Conclusion

Prometheus/Grafana and Kubernetes documentation evolves across versions. Cross-check against the **exact deployed version**, especially when using HTTP web config, query cost features, remote-write/OTLP receivers, and Grafana data source permissions/LBAC:

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — trust assumptions, HTTP access to all time series, admin/lifecycle, exporters/Pushgateway, secrets, DoS, API/CSRF, and Grafana.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — `--web.config.file`, TLS server/client, bcrypt Basic Auth users, and HTTP response headers.
- [Prometheus — Guide: Securing API and UI using Basic Auth](https://prometheus.io/docs/guides/basic-auth/) — generating bcrypt hashes, `web.yml`, testing 401/200.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, `series`, `labels`, status APIs, and admin operations.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `--web.enable-admin-api`, `--web.enable-lifecycle`, receivers, query timeout/concurrency/sample limits.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `authorization`, `basic_auth`, `tls_config`, `remote_write`, `metric_relabel_configs`, `honor_labels`.
- [Prometheus — promtool commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check web-config` and configuration validation.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, and source identity.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local/remote TSDB/retention, requirements for protecting data copies.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queues, durability, and remote write impact.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — bounded labels, metric naming, and avoiding high cardinality.
- [Prometheus — Alertmanager security and concepts](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, silences/inhibitions, and notification endpoints.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — datasource permissions, edition-specific controls, and LBAC.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/) — AuthN/TLS/credential management for datasources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress policies and CNI enforcement.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Kubernetes API permissions, Role/ClusterRole, and ServiceAccounts.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — managing sensitive information in workloads.

**Conclusion:** Prometheus's trust model centers on the distinction between **who is permitted to alter configuration/runtime** and **who can read data via the HTTP API**. Whenever a user or tool can reach the query endpoint without proper data isolation/AuthZ, assume they can query **all time series available to the query engine**, including series absent from their dashboards. **Basic Auth and TLS protect identity/transport; they do not create per-metric RBAC. Grafana dashboard permissions, `team`/`tenant` labels, CORS, and panel PromQL filters do not replace server-side authorization**. To protect data across trust domains, you must **separate TSDBs/tenants or deploy an unbypassable query boundary with AuthN/AuthZ and negative tests**, while governing exporters/SD/relabeling, admin/ingest endpoints, secrets, cardinality/DoS, remote copies, and auditing. A secure observability system does not merely answer "Is Prometheus UP?"—it must prove "**who can see what, through which path, and who can alter that data?**"
