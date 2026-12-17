# Distinguishing Grafana OSS, Enterprise, and Grafana Cloud

## 1. Lesson Objectives

When building an observability platform, choosing the right Grafana offering directly affects deployment topology, access control, operational overhead, and incident response speed. After this lesson, learners will be able to:

- Explain the differences among **Grafana OSS**, **Grafana Enterprise**, and **Grafana Cloud**, while separating the visualization software from where metrics, logs, and traces are actually stored.
- Identify which capabilities are shared and which depend on commercial licensing, service plans, or user permissions.
- Compare self-managing Grafana against using a managed observability platform, choosing appropriately based on security, scale, and budget requirements.
- Apply these concepts to an incident investigation workflow using **Explore, dashboard panels, variables, transformations**, and links across Prometheus, Loki, and Tempo.
- Propose access control practices, configuration-as-code (*provisioning*), and verification steps for a platform selection decision.

Within the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to design dashboards, query, and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on **selecting the edition and operating model**; hands-on panel building, advanced querying, and detailed RBAC setup are covered in their dedicated topics.

## 2. First, Separate Three Often-Confused Concepts

**Grafana** is the layer that connects to, queries, presents, and interacts with data. A **data source** is a connection to a system holding data such as Prometheus, Loki, Tempo, PostgreSQL, or a cloud service. An **observability backend** is the system that ingests and stores data—for example, Prometheus/Mimir for metrics, Loki for logs, and Tempo for traces. Installing Grafana OSS or Grafana Enterprise **does not automatically create** a full storage backend for metrics, logs, and traces.

The three offerings compared here sit along **two decision axes**:

1. **Edition and feature entitlements:** OSS provides the open-source core; Enterprise adds commercial governance/features and official support when paired with a valid license.
2. **Operating model:** OSS and Enterprise are typically self-deployed by your team; Grafana Cloud is a managed service operated by Grafana Labs that combines Grafana UI with managed observability backends.

> **Important note:** Grafana Enterprise has an **Enterprise binary/distribution** that can run for free with the OSS core feature set. Using paid Enterprise features requires activating a **valid Enterprise license**. Seeing the "Enterprise" binary label does not imply the instance has advanced RBAC, PDF reporting, or premium plugins enabled.

### Two Typical Architectural Flows

```mermaid
flowchart TB
    A[Applications / Kubernetes / infrastructure] --> B[Instrumentation and collectors<br/>Prometheus, Grafana Alloy, OpenTelemetry]
    B --> C1[Metrics: self-managed Prometheus / Mimir]
    B --> C2[Logs: self-managed Loki]
    B --> C3[Traces: self-managed Tempo]
    C1 --> D[Self-managed Grafana OSS or Enterprise]
    C2 --> D
    C3 --> D
    B --> E[Grafana Cloud: ingest endpoints and managed<br/>metrics / logs / traces services]
    E --> F[Grafana UI on Cloud]
```

The diagram shows **two deployment options**, not something you must run simultaneously: on the self-managed branch, your team owns infrastructure and storage; on the Cloud branch, the organization still configures instrumentation, collectors, credentials, and network paths to ship telemetry. Grafana Cloud can also connect to data sources hosted outside Cloud; not every source must be migrated to Cloud.

## 3. Quick Comparison Table

| Criterion | Grafana OSS | Grafana Enterprise (Licensed) | Grafana Cloud |
|---|---|---|---|
| Delivery model | Open-source software, self-deployed | Self-deployed software extended via commercial license | Managed SaaS platform; offers Free, Pro, and Enterprise **Cloud service plans** |
| Who operates the Grafana UI? | Your team | Your team | Grafana Labs operates the managed service; customers administer configs and permissions within plan scope |
| Dashboards, panels, Explore, variables, transformations | Yes | Yes | Yes |
| Prometheus / Loki / Tempo data sources | Yes; manually configured | Yes; manually configured | Yes; managed counterparts are pre-integrated/provisioned |
| Where telemetry is stored | Self-managed backends or external services | Self-managed backends or external services | Option to store telemetry in Cloud managed backends; also supports external sources |
| Basic alerting and dashboard provisioning | Yes | Yes | Yes, though automation methods/quotas depend on service and plan |
| Viewer / Editor / Admin roles, folder/dashboard permissions | Yes | Yes | Yes |
| Fine-grained RBAC, per-data-source query permissions | No equivalent Enterprise feature set | Yes | Available depending on plan and service terms |
| SAML, team sync with identity providers | No equivalent Enterprise extensions | Yes | Available depending on plan and service terms |
| Audit logs, scheduled PDF reports, premium data source plugins | Not in the OSS feature set | Available under license | Many Enterprise capabilities exist on Cloud; verify availability and limits per plan |
| Grafana upgrades, backups, HA, scaling | Customer responsibility | Customer responsibility | Provider manages the managed service layer; customer still manages data, permissions, and configs |
| Support | Community or third-party contracts | Official vendor support under contract | Support and SLAs vary by plan |
| Primary cost drivers | Infrastructure, storage, engineering time, related services | OSS costs + Enterprise license/contract + operations | Ingestion volume, storage/retention, usage, active users, and product plan terms |

**How to read this table:** "Yes" indicates the edition provides that *capability*, not that the feature is enabled or granted to every account by default. Cloud plans, quotas, retention policies, and feature lists change over time; verify current pricing pages and feature docs before budgeting or locking in an architecture.

## 4. Grafana OSS: Full Control Over the Open-Source Core

Grafana OSS (*Open Source Software*) fits teams needing flexible visualization software that they can self-host and fully control where it runs. Core Grafana OSS is distributed under **AGPLv3**; when running or modifying the software, comply with applicable license terms.

### 4.1. What Can It Do?

- Build **dashboards** with many **panel** types such as time series, stat, table, and logs; use **variables** to pick environment, namespace, or service, and **transformations** to reshape query outputs before rendering.
- Use **Explore** to step through data, run PromQL, LogQL, or TraceQL queries when supported by the data source, and configure dashboard links and cross-signal navigation when properly set up.
- Configure **Grafana Alerting** and supported notification channels; manage users, teams, organizations, basic roles, and folder/dashboard permissions.
- Connect to numerous open-source data sources and compatible community plugins; manage portions of configuration via YAML, dashboard JSON, APIs, or Infrastructure as Code tools.

For example, an internal Kubernetes cluster runs Prometheus for request rates, Loki for application logs, and Tempo for traces. Grafana OSS can build dashboards showing p95 latency, error rates, log queries, and trace drill-downs once the infrastructure collects the data and links are configured.

### 4.2. What Must You Still Handle Yourself?

The operations team handles deployment, upgrades, TLS, security hardening, secrets, high availability, backing up Grafana's configuration database, monitoring Grafana itself, and connectivity to data sources. If you also self-host Prometheus, Loki, and Tempo, you must run those backends, size storage and retention, and scale query capacity.

**Permission limits:** Basic **Viewer, Editor, Admin** roles and folder/dashboard permissions are useful, but **they are not equivalent** to Enterprise's fine-grained RBAC or data source query permissions. Within the same organization, users with Grafana access can often query data sources configured in that organization unless the backend enforces independent isolation. **Hiding a dashboard is not a source-data security boundary.** For multi-tenant systems or sensitive data, enforce backend controls, separate organizations/instances, or adopt stronger access control mechanisms.

### 4.3. When Should You Choose OSS?

Consider OSS for learning environments, labs, small engineering teams, internal platforms with dedicated infrastructure teams, or setups where access boundaries can be enforced by existing backend architecture. OSS **does not mean zero cost**: engineering hours, compute, databases, log storage, and ongoing maintenance are real expenses.

## 5. Grafana Enterprise: Added Governance and Support, Still Self-Managed

Grafana Enterprise **inherits all core capabilities** of OSS. The main difference lies in enterprise governance features and commercial support agreements—**not** a different dashboard paradigm or query language. Enterprise connects to Prometheus, Loki, Tempo, and other compatible sources just like OSS.

### 5.1. Typical Enterprise Capabilities

| Capability Area | Practical Value |
|---|---|
| **Fine-grained RBAC** | Assign scoped actions to users, teams, and service accounts; create custom roles, e.g., edit one team's dashboards without managing data sources |
| **Data source permissions** | Restrict who has `query`, `edit`, or `admin` rights per data source, reducing out-of-scope access risks |
| **SAML, team sync, extended LDAP** | Integrate with identity providers and sync groups so access lifecycle mirrors org structure |
| **Audit logs** | Record administrative and configuration changes for investigations, governance, and compliance |
| **Reporting / PDF** | Export dashboards as PDFs and schedule report delivery to stakeholders |
| **Enterprise data source plugins** | Connect to supported commercial systems using premium plugins not included in OSS |
| **Query caching, usage insights** | Reduce repeated queries on supported data sources; analyze dashboard usage patterns |
| **Commercial support** | Official support channels, training, and contractual SLAs |

Exact feature availability varies by Grafana version, license, and plugin. Capabilities such as **query caching** do not necessarily cache every data source identically; verify support scope before relying on it in production.

### 5.2. Typical Access-Control Scenario

Suppose three teams—`payments`, `checkout`, and `platform`—share a single Grafana instance. The `payments` team needs to view payment dashboards, but must not query logs containing internal `platform` data.

- **OSS:** You can set folder/dashboard permissions and enforce access limits inside Loki/backends, or separate data sources and instances/organizations. Setting folder view rights alone does not prevent ad-hoc queries outside the dashboard.
- **Enterprise:** Beyond folder permissions, administrators can apply **data source permissions** and **RBAC** for tighter operational role boundaries.
- **Caveat for both:** Grafana permissions **do not replace** backend tenant isolation, data labeling, credential hygiene, and direct backend access controls. If a single shared data source holds multi-tenant data, restricting access per *data source* alone may not isolate tenants **inside** that source.

### 5.3. Licensing and Operational Responsibility

You can download the Enterprise binary, run core OSS features for free, and later apply a commercial license when advanced features are needed. Paid Enterprise features require both the Enterprise build and a valid license; verify RBAC/reporting/plugins behavior after activation. An expired license can disable or restrict premium features, so renewal tracking is essential.

Enterprise **does not transfer infrastructure operations** to Grafana Labs: your internal team still manages servers/containers, the config database, upgrades, HA, backups, data source reachability, and all self-hosted observability backends. It fits organizations with strict governance or vendor-support requirements that still need to host and run the platform internally.

## 6. Grafana Cloud: Managed Observability Platform

Grafana Cloud delivers both the Grafana UI and managed services for ingesting, storing, and querying observability data. Rather than operating the entire stack yourself, your organization ships telemetry to services operated by Grafana Labs. The platform builds on familiar technologies and protocols: **PromQL** for Prometheus-style metrics, **LogQL** for Loki, **TraceQL** for Tempo, **OpenTelemetry/OTLP**, and many integrations.

### 6.1. Which Responsibilities Shift to the Provider?

Grafana Labs manages operations, upgrades, and scaling for **managed Cloud components**. Customers remain responsible for:

- Deploying instrumentation/exporters or collectors like **Grafana Alloy**, and configuring pipelines (`remote_write`, OTLP, etc.) to ship data.
- Managing API tokens, permission policies, user groups, network access, external data sources, and telemetry quality.
- Controlling cardinality, log/trace ingestion volumes, sensitive labels, sampling, retention, and billable resource consumption.
- Designing dashboards, alerts, SLOs, and incident workflows tailored to organizational operations.

A common mistake is creating a Cloud account and expecting application data to show up **without instrumentation or shipping pipelines**. Cloud can only query data that has been successfully ingested, connected, and authorized.

### 6.2. Distinguishing "Grafana Enterprise" and "Grafana Cloud Enterprise"

**Grafana Enterprise** is the commercial self-hosted software edition. **Grafana Cloud Enterprise** is **a commercial service tier of the managed Cloud offering** with its own contract terms and deployment/support scope. The two names are not interchangeable; buying a Cloud plan does not automatically grant licenses to run self-managed Enterprise everywhere, nor vice versa. Always review contract terms and usage entitlements carefully.

Cloud typically offers **Free, Pro, and Enterprise** tiers with different quotas, retention periods, support, and billing models. Free suits learning and evaluation; Pro suits self-service usage-based billing; Cloud Enterprise fits larger governance, contractual, and scale requirements. **Do not hardcode GB quotas, user seats, retention days, or prices** into long-term architecture docs because those figures change; check the [official pricing page](https://grafana.com/pricing/) when making decisions.

### 6.3. Data Scope and Hybrid Connectivity

Cloud **does not require** replacing all existing data sources. For example, you can use Grafana Cloud UI to query a self-hosted Prometheus or SQL database if networking and authentication permit, or run self-hosted OSS/Enterprise to query a Cloud-managed backend where service endpoints and permissions allow.

Before sending logs or traces to a managed service, evaluate data residency, regional isolation, private connectivity, PII/secrets protection, and egress costs. Choosing Cloud does not automatically satisfy every compliance or data sovereignty rule: verify regions, terms, and specific contract capabilities.

## 7. Same Incident Investigation Workflow Across All Three Options

The `checkout` service sees a spike in HTTP 5xx errors. The on-call team wants to go from dashboard metrics to error logs and then inspect an affected request trace.

### Step 1: Metrics Detect the Problem

A dashboard panel runs an illustrative PromQL query:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
```

This returns the error **ratio** (0–1), which can be rendered as a percentage via panel configuration. `http_requests_total`, `job`, and `code` are placeholder names: replace them with real metrics and labels. In low-traffic windows or when the denominator is zero, handle missing data/zero division explicitly to avoid misreading results. Variables such as `$environment` or `$service` let one dashboard serve many teams, though variables only parameterize queries and **are not** access controls.

### Step 2: Open Logs from Loki

In **Explore**, select the Loki data source and test LogQL, e.g.:

```logql
{service_name="checkout"} |= "ERROR"
```

You can filter by time range, namespace, or pod if those labels exist. `service_name` and the string `ERROR` must match how the application actually logs. If logs include `trace_id`, configure **derived fields** or **correlations** so investigators can click from a log line to its trace.

### Step 3: Follow the Request in Tempo

From `trace_id`, open the trace in Tempo; inspect failed spans, inter-service latency, and request attributes. Use TraceQL to search traces by criteria where the Tempo source supports it. For metric → trace or log → trace jumps to work, configure **data links/correlations, exemplars, or trace-to-logs**, and make sure services propagate and log the same trace context. **Merely having three data sources present does not link them automatically.**

### Step 4: Comparing Workflow and Administration

| Task | OSS | Enterprise | Cloud |
|---|---|---|---|
| Open dashboards, switch variables, query in Explore | Supported with suitable data sources and roles | Same | Same |
| View metrics/logs/traces and navigate across signals | Depends on data, plugins, and link config | Same; adds commercial governance features | Same; managed/integrated sources can reduce backend setup |
| Restrict checkout team to querying only `checkout` Loki logs | Enforce at backend or separate sources/tenants | Data source permissions available; backend isolation still needed when sharing backends | Plan-dependent permission features available; tenant/data controls still required |
| Who handles Grafana infrastructure downtime? | Your operations team | Your operations team, with vendor support under contract | Provider handles managed layer per SLA; customer handles own pipelines/external sources |

All three options share **the same data investigation mechanics**. Commercial differentiation lies mainly in *governance, support, and/or managed operations*, not in PromQL or dashboards working under completely different paradigms.

## 8. Provisioning and Automation by Deployment Model

When dashboards and data sources must stay consistent across dev, staging, and production, manage them as code with review workflows.

### 8.1. Self-Managed OSS/Enterprise: Data Source Provisioning Example

A YAML file placed in the **Grafana server's** data source provisioning directory can declare Prometheus, Loki, and Tempo as follows:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true

  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: http://loki:3100

  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: http://tempo:3200
```

This example assumes those service hostnames resolve over an internal container/cluster network; these **are not** universal URLs for every environment. Inside Docker, `localhost` from Grafana's container refers only to that container itself. After mounting the file to the provisioning path and starting Grafana, verify via **Save & test**, the API, or Explore. When using authentication, inject secrets via a secret manager or secure environment variables—never commit passwords or tokens to Git.

Dashboards can also be provisioned from JSON using a provider configuration, for example:

```yaml
apiVersion: 1

providers:
  - name: operations
    orgId: 1
    folder: Operations
    type: file
    options:
      path: /var/lib/grafana/dashboards
```

Across multiple instances, keep config versions and sync mechanisms consistent. File provisioning is one common method; HTTP API, Terraform, and other as-code approaches can be chosen based on deployment and version.

### 8.2. Grafana Cloud: Managing via API/Terraform and Service Configs

In Cloud, you cannot mount YAML files directly onto the provider-managed Grafana server filesystem as in self-hosted setups. Instead, administrators typically use the Cloud UI, **Grafana HTTP API**, **Terraform provider**, or platform-supported as-code workflows to manage data sources, dashboards, alerting, and permissions. Telemetry collection pipelines (Grafana Alloy/OTLP/Prometheus `remote_write`) are still managed separately, usually on customer infrastructure.

**General principles:** codify and version-control dashboards, data sources, and alert rules; keep secrets out of Git; apply least privilege to service accounts; and verify real data in Explore before considering a dashboard production-ready.

## 9. Choosing an Edition Based on Real Requirements

### 9.1. Short Decision Tree

```mermaid
flowchart TD
    A[Want Grafana without self-operating the platform?] -->|Yes| B[Evaluate Grafana Cloud]
    A -->|No| C{Need fine-grained RBAC, SAML/team sync,<br/>premium plugins, audit, or commercial support?}
    C -->|Yes| D[Evaluate Grafana Enterprise + license]
    C -->|No| E[Evaluate Grafana OSS]
    B --> F[Verify data residency, networking,<br/>retention, pricing, and plan quotas]
    D --> G[Verify license, contract,<br/>capacity, and data sources]
    E --> H[Verify ops capacity,<br/>tenant isolation, and backend security]
```

This is a starting point, not an absolute rule. For example, an organization with strict on-premises residency requirements but a small ops team must carefully weigh architecture, operational capacity, and support contracts before deciding. Hybrid combinations across projects or environments are also possible.

### 9.2. Four Reference Scenarios

| Scenario | Recommended Starting Candidate | Rationale and What to Verify |
|---|---|---|
| Lab, coursework, dev/test with local Prometheus and Loki | **OSS** | Covers dashboards, Explore, and basic alerting without commercial contracts; still requires upkeep and data cleanup |
| Self-hosted enterprise, many teams, needing SAML/RBAC, audit, PDF reports | **Enterprise** | Adds governance and vendor support; factor in licensing, DB, HA, backups, and upgrades |
| Startup needing fast application observability without a dedicated backend ops team | **Cloud Free/Pro** | Reduces backend ops toil; monitor ingestion, retention, cardinality, and cost growth under load |
| Multi-team, multi-env organization requiring contractual Cloud support/policies | **Cloud Enterprise** | Evaluate features, data residency regions, security controls, SLAs, and contract terms |

### 9.3. Pre-Decision Checklist

1. **Data:** Where do metrics/logs/traces live? Which existing stores must remain? What are the ingestion volume, growth rate, retention, and geographic residency rules?
2. **Connectivity:** Over what network paths can collectors ship telemetry? Are private networking, firewalls, proxies, egress rules, or OTLP/`remote_write` restrictions involved?
3. **Permissions:** Are Viewer/Editor/Admin and folder permissions enough? Do you need per-data-source query limits, tenant isolation, SSO, audit trails, or strict least privilege?
4. **Operations:** Who is on call for Grafana and backends? What are the plans for HA, backups, upgrades, disaster recovery, and pipeline monitoring?
5. **Cost:** Compare total infrastructure + staffing + license costs against Cloud tiers + ingestion/retention/queries + data transfer; model peak load growth.
6. **Change management:** Are workflows clear for version-controlling dashboards, data source configs, alert rules, and promoting changes across environments?

## 10. Common Misconceptions

| Misconception | Accurate Interpretation |
|---|---|
| "Grafana OSS only draws basic charts." | OSS includes dashboards, diverse panels, Explore, variables, transformations, alerting, plugins/data sources, and configurable signal links. |
| "Installing the Enterprise binary unlocks paid RBAC." | The Enterprise binary runs core OSS features for free; commercial features require activating a valid license. |
| "Cloud only hosts the Grafana UI." | Cloud also offers managed observability backends for metrics, logs, traces, and related products. |
| "Cloud is always more expensive than OSS because OSS is free." | OSS incurs compute, storage, engineering, and incident costs; Cloud bills by tier/usage. Compare **total cost of ownership** for your actual workload. |
| "Restricting dashboard permissions blocks reading sensitive data." | Dashboard permissions and data source/backend query permissions are separate layers; enforce controls at the source and tenant level when needed. |
| "Having Loki and Tempo lets you click logs to open traces right away." | Trace context must be recorded in telemetry, derived fields/correlations configured, and connectivity/permissions verified. |
| "Cloud means all data must leave my environment." | Cloud offers managed services, yet also connects to external sources; actual data paths and storage depend on architecture. |

## 11. Post-Lesson Self-Check

**Scenario A:** Three engineers use existing Prometheus and Loki servers to build CPU/request-rate dashboards and inspect logs in an internal lab. No SAML, audit logs, or PDF reporting are needed. **Where should you start?**

**Hint:** OSS covers the needed features; still verify user permissions and maintenance responsibility.

**Scenario B:** A financial firm runs all backends inside a private network. They require IdP team sync, fine-grained RBAC roles, query restrictions per data source, and have a dedicated platform team. **What changes the decision?**

**Hint:** Governance requirements make licensed Enterprise the candidate to evaluate; backend tenant and source permissions are still necessary.

**Scenario C:** A product team needs metrics/logs/traces quickly without managing backends, while telemetry volume spikes sharply during campaigns. **Which option fits and what must be monitored?**

**Hint:** Cloud is a strong candidate; watch plan limits, retention, ingestion volume, cardinality, sampling, data region, and cost projections.

**Scenario D:** A team uses Grafana OSS and grants Viewer access only to the `checkout` dashboard folder. They believe those users cannot query the data source containing other teams' logs. **Is this assumption safe?**

**Hint:** No. Folder permissions do not automatically block all queries against data sources; check Grafana permissions, backend controls, and tenant isolation architecture.

## 12. Official Reference Documentation

- [Grafana Enterprise: features and support scope](https://grafana.com/docs/grafana/latest/introduction/grafana-enterprise/).
- [Grafana Enterprise license: activation and usage terms](https://grafana.com/docs/grafana/latest/administration/enterprise-licensing/).
- [Grafana RBAC: Enterprise and Cloud](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Data source management: query/edit/admin permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Grafana Cloud: introduction to the managed platform](https://grafana.com/docs/grafana-cloud/learn-and-build/get-started/learn/).
- [Grafana provisioning: data sources and dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana data sources: Prometheus, Loki, Tempo, and external sources](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana Cloud pricing: current plans and limits](https://grafana.com/pricing/).

**Lesson conclusion:** The same core skills—building dashboards, using Explore, and linking metrics–logs–traces—apply across all three offerings. Choose **OSS** when you want an open-source core and full operational control; **Enterprise** when you need commercial governance/support while self-hosting; and **Cloud** when you want a managed observability platform. Always verify data source/backend access controls and realistic total cost of ownership before finalizing architecture.
