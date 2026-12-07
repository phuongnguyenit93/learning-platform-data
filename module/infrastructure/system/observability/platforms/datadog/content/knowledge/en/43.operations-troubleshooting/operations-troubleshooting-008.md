# Investigating missing Kubernetes, cloud, and database data

A single dashboard can display node CPU, cloud resource status, and database query performance side by side. When one panel goes blank, pinpoint where that specific data comes from. A Node Agent reporting metrics does not prove the Cluster Agent is collecting Deployment states; a cloud integration discovering a database instance does not prove Database Monitoring connected to its engine.

Missing-data investigations should trace **expected data → data source → collector → delivery path → identity and query**. Each step finds the first checkpoint lacking evidence. That lets operations fix the right collector, permission, or filter instead of restarting every Agent or granting overly broad admin rights just to test.

This lesson uses Kubernetes, AWS, and PostgreSQL as primary examples, with notes for Azure and Google Cloud. Resource names and scenario outputs are hypothetical. For other database engines, cloud providers, or deployment modes, consult the corresponding Datadog setup and troubleshooting docs.

## 1. Define "missing data" precisely

Before editing configuration, write a testable sentence:

> In the active organization, the available replicas metric for Deployment `checkout-api` in cluster `shop-prod` has no new points after 09:20 UTC, even though Kubernetes still shows the Deployment active.

That statement is far more actionable than "Datadog isn't getting Kubernetes." It specifies signal, target, identity, and the last known timestamp with data.

| Missing-data pattern | Example | Initial investigation path |
| --- | --- | --- |
| Total loss from one collector | Zero metrics from one Agent | Process, delivery config, site/key, and egress |
| Missing one signal family | Node CPU present, state metrics absent | Collector/check owning that family |
| Missing one resource group | Old region present, new region absent | Collection scope, discovery, and permissions |
| Missing field or tag | Metric exists, filtering by service returns empty | Metadata, tag mapping, and schema |
| Only newest points missing | Older window present, latest minutes empty | Cadence, source lag, and collector |
| Zeros suspected as missing | A measurement drops to 0 | Did source emit 0 or is the chart filling gaps? |
| Missing deep telemetry | RDS CPU present, query samples absent | Distinguish cloud metrics from DBM |

Never replace missing data with 0 just to make dashboards look continuous. "No data point" and "measured value of 0" carry distinct operational meanings.

### 1.1. Create a short source profile

```text
Exact signal or metric name:
Resource to observe:
Site / organization / environment:
Responsible collector or cloud integration:
Time range and timezone:
Last timestamp with data:
Current query, tags, and group-by:
Evidence source currently holds data:
Changes near failure timestamp:
```

If you do not yet know which collector owns the signal, settle that first. Panels on one dashboard do not necessarily share a pipeline.

## 2. Map the collection path for the right signal

```mermaid
flowchart TD
    A[Missing signal] --> B{Responsible source}
    B --> K[Kubernetes]
    K --> K1[Kubelet / runtime / Kubernetes API / application]
    K1 --> K2[Node Agent or Cluster Agent / check runner]
    B --> C[Cloud]
    C --> C1[Provider metrics API or forwarding stream]
    C1 --> C2[Cloud integration / stream / forwarder]
    B --> D[Database]
    D --> D1[Engine and statistics views]
    D1 --> D2[Database integration / DBM on Agent]
    K2 --> E[Delivery path to Datadog]
    C2 --> E
    D2 --> E
    E --> F[Metrics, events, or deep telemetry]
    F --> G[Scope, tags, time range, and view permissions]
```

This diagram is an investigative framework; fill in your actual active components. For a cloud-hosted database called by a Kubernetes app, all three branches may coexist while collecting different signals.

### 2.1. Check four checkpoints

1. **Does the source have data?** The resource, endpoint, or statistics view must exist and emit expected signals.
2. **Can the collector read it?** Check discovery, permissions, network, and instance config.
3. **Is data delivered?** Check send errors, retries, and Datadog destination for that path.
4. **Is the user querying the right data?** Check metric name, tags, time range, aggregation, and read permissions.

Succeeding at one checkpoint confirms only that checkpoint. A DBA account querying views successfully does not prove the monitoring user can read them; a command succeeding from a laptop does not prove an in-cluster check runner shares the same network path.

### 2.2. Rule out query errors via deliberate narrowing

Open the exact metric or dataset, removing filters not yet confirmed at the source one by one. Once points appear, inspect actual tags, then re-add filters sequentially.

Keep enough scope to avoid mixing identically named resources. For example, Deployment `checkout-api` may exist in both staging and production; filtering solely by Deployment name will not confirm production cluster recovery.

Compare resource names and stable IDs rather than display names alone. If a failover or rollout spawns a new identity, data may still arrive under a different series.

## 3. Kubernetes: separate node metrics, state metrics, events, and applications

| Signal | Source to check | What remains unproven while node CPU exists |
| --- | --- | --- |
| Node or container CPU/memory | Node Agent, runtime, Kubelet, and matching checks | That cluster state is collected |
| Replicas, Kubernetes resource conditions | State collection and Kubernetes API | That cluster-level collectors have permissions |
| Kubernetes events | Event collector and matching leader/RBAC | That events are being watched |
| Application metrics | App endpoints, Autodiscovery/checks | That app integrations are configured |
| Container logs | Logs path, container selection, and metadata | That logs collection is enabled and sources selected |
| HPA external metrics | External Metrics Provider path if used | That any visible metric feeds HPA |

Container Troubleshooting documentation walks through inspecting endpoints, Autodiscovery, and Agent connectivity; Kubelet errors may involve TLS. [Container Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

### 3.1. Identify affected cluster, node, and Agent pods

These read-only examples inspect state. Substitute actual namespaces and resource names:

```shell
kubectl config current-context
kubectl get nodes
kubectl get pods -n <APP_NAMESPACE> -o wide
kubectl get daemonsets -n <DD_NAMESPACE>
kubectl get pods -n <DD_NAMESPACE> -o wide
```

Compare nodes running workloads with missing data against where Node Agents run. Watch for Pending pods, restarts, scheduling failures, or a new node pool excluded by Agent selectors/tolerations. If only one node pool is affected, note pool-specific differences before changing cluster-wide config.

Do not assume every workload runs a Node Agent identically. Managed/serverless modes use different collection methods; consult environment-matched documentation.

### 3.2. Read status and errors of the exact component

```shell
kubectl exec -n <DD_NAMESPACE> <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent status
kubectl exec -n <DD_NAMESPACE> <CLUSTER_AGENT_POD> -c <CLUSTER_AGENT_CONTAINER> -- agent status
kubectl logs -n <DD_NAMESPACE> <NODE_AGENT_POD> -c <AGENT_CONTAINER> --since=30m
```

Substitute confirmed container names. Check integration status, last run timestamp, collector errors, and send errors. Datadog uses Node Agent and Cluster Agent statuses to diagnose connectivity between them. [Cluster Agent Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/cluster-agent/).

Logs/config outputs may contain internal data; share only redacted excerpts. One `[OK]` line does not vouch for every other check inside the same Agent.

### 3.3. Missing state metrics: verify the active mechanism

Kubernetes State Metrics Core runs inside the Cluster Agent without requiring a separate `kube-state-metrics` deployment like the legacy check. During migration, metric/tag names can change; docs note `cluster_name` shifts to `kube_cluster_name` and `namespace` to `kube_namespace`. [Kubernetes State Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

Therefore, do not deploy an extra exporter just because metrics look missing before confirming whether the Core check is enabled. First verify legacy vs. Core mode, effective config, and check errors.

An example metric is `kubernetes_state.deployment.replicas_available`; docs list tags like `kube_deployment` and `kube_namespace`. [Kubernetes State Core Data Collected](https://docs.datadoghq.com/integrations/kubernetes_state_core/#data-collected).

Illustrative query when present in your account:

```text
sum:kubernetes_state.deployment.replicas_available{kube_namespace:payments} by {kube_deployment}
```

Add a cluster filter using a confirmed tag on live series to isolate the right cluster. If broad queries return data while a dashboard filtering `namespace:payments` goes blank after migration, the issue may sit in the query tag rather than collection.

### 3.4. Verify RBAC using the exact ServiceAccount

Record the collector's ServiceAccount, failing API verb/resource errors, and namespace/cluster scope. Running `kubectl get pods` under personal admin credentials does not verify Agent permissions.

If you hold impersonation privileges, test specific actions:

```shell
kubectl auth can-i list pods -n <APP_NAMESPACE> --as=system:serviceaccount:<DD_NAMESPACE>:<SERVICE_ACCOUNT>
kubectl auth can-i watch events -n <APP_NAMESPACE> --as=system:serviceaccount:<DD_NAMESPACE>:<SERVICE_ACCOUNT>
```

`kubectl auth can-i` checks a single action; `--as` requires appropriate impersonation rights. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If impersonation itself is denied, that does not prove the ServiceAccount lacks resource read permissions. Engage someone authorized or use an approved verification path.

Update Roles/ClusterRoles and bindings strictly for the collector's needs. Never grant `cluster-admin` as a general test; it alters too many variables to tell which permission was missing.

### 3.5. Missing cluster checks or application integrations

A config visible on the Cluster Agent does not prove it was dispatched and executed on a runner. Datadog instructs running `configcheck` on the Cluster Agent, `clusterchecks` to locate assigned runners, and `status` on the executing runner. [Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster-and-endpoint-checks/).

Example check dispatch inspection:

```shell
kubectl exec -n <DD_NAMESPACE> <CLUSTER_AGENT_POD> -c <CLUSTER_AGENT_CONTAINER> -- agent clusterchecks
```

From the reported instance and active runner, verify reachability to the application endpoint from where the check actually executes. If the runner cannot reach the Service or endpoint, succeeding from an unrelated app pod does not rule out network policy blocks.

For events, verify leader election and `watch events` RBAC per deployment mode. [Cluster Agent Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/cluster-agent/). Never infer event collection works solely from replica metrics.

### 3.6. Understand managed control plane boundaries

Certain control-plane checks require access to components that managed Kubernetes services do not expose identically. Datadog highlights AKS/GKE examples in troubleshooting guides. [Container Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

For missing control-plane metrics, verify whether the provider exposes telemetry for them. If the source does not expose the signal, granting more Agent permissions will not generate it. Document provider-supported alternatives and remaining visibility limits.

## 4. Cloud: verify account, collection scope, and source data

Datadog collects cloud metrics via provider APIs, metric streams, or forwarding pipelines. VM-installed Agents give a different view from cloud integrations. If `system.*` arrives while cloud metrics drop, inspect the cloud integration path rather than restarting VM Agents.

### 4.1. Check the source before editing the integration

Pick a single resource ID and one specific metric. In the provider's native metrics console, confirm datapoints exist for that time range, region/location, and dimensions.

Record:

```text
Provider and account/project/subscription:
Resource ID:
Region/location:
Source metric namespace and metric name:
Dimensions:
Period, statistic/aggregation, and timezone:
Last timestamp with data at source:
Datadog collection method:
Corresponding metric name and tags in Datadog:
```

If the source also lacks new points, inspect emission conditions, resource state, or service settings. Only if the source has data while Datadog lacks it should you dig into scope, permissions, and collectors.

Seeing a resource in inventory does not prove all its performance metrics are collected. Inventory and metrics can rely on separate APIs or permissions.

### 4.2. AWS: check region, service, and IAM layer by layer

Datadog's AWS integration includes settings for enabled regions and services. [Amazon Web Services Integration](https://docs.datadoghq.com/integrations/amazon_web_services/).

For a missing metric, check sequentially:

1. Does the linked AWS account match the resource's account?
2. Is the resource's region included in collection scope?
3. Do namespace/service settings and tag filters allow that resource?
4. Does CloudWatch hold actual datapoints for that metric/dimension set?
5. Is the integration role or authentication mechanism reporting errors?
6. Do IAM permissions authorize the required service actions?
7. Do organization SCPs or permissions boundaries block the action despite an apparently valid role policy?

AWS Troubleshooting documentation highlights verifying IAM, regions, CloudWatch data, and SCP/permissions boundaries. `sts:AssumeRole` also involves the role's trust relationship. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Distinguish the **trust policy** (allowing Datadog's identity to assume the role) from the **permissions policy** (allowing the role to call APIs afterward). Fixing one will not fix the other. Read exact denied actions, resources, and error text to propose a scoped edit.

Never strip all filters or swap in full admin roles just to test one metric. Broad edits ingest extra data and obscure which requirement actually matters.

### 4.3. Distinguish normal latency from data loss

Current AWS docs cite typical polling latency around 10 minutes versus Metric Streams around 2–3 minutes; these are typical ranges depending on source and config. Metric Streams require separate setup. [AWS Integration and CloudWatch FAQ](https://docs.datadoghq.com/integrations/guide/aws-integration-and-cloudwatch-faq/).

Use measurable timestamps instead of eyeing the right edge of a chart:

| Timestamp | Meaning |
| --- | --- |
| `T_source` | Timestamp of newest datapoint at provider |
| `T_datadog` | Newest timestamp for the same source in Datadog |
| `T_now` | Investigation timestamp |
| Source–Datadog lag | New source interval not yet visible at destination |
| Source staleness | Whether provider is generating new points |

If the provider publishes metrics on a longer cadence, waiting a few minutes cannot force a point early. If Datadog lags behind that integration's usual baseline, record permission/throttling errors or account-scope changes to investigate.

After newly enabling an integration, do not assume pre-enable history backfills automatically. Confirm integration behavior and set verification timestamps after configuration takes effect.

### 4.4. Keep measurements identical when comparing two charts

Before concluding data is wrong or missing, match resource, region, dimensions, period, and statistic. Datadog may display rates or aggregations differently from provider defaults; AWS docs cover reconciling time/space aggregation. [Reconciling CloudWatch and Datadog](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/#data-discrepancies).

A per-minute sum differing from a per-second rate is not data loss. Summing across multiple dimensions differs from viewing one dimension. Align comparisons on one resource and one timestamp before broadening.

### 4.5. Azure: check subscription and separate metrics/logs paths

The Azure integration relies on an identity authorized across in-scope subscriptions; log forwarding is configured separately from metric collection. [Azure Integration](https://docs.datadoghq.com/integrations/azure/).

When data is missing, verify tenant/subscription, resource ID, integration identity, and permission scope. If using credentials or federated identity, inspect the live deployed mechanism rather than following a legacy pattern from another account.

Azure documentation recommends cross-checking dimensions, resource group/name, subscription, and Azure Monitor charts. [Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/#azure-integration-troubleshooting).

If metrics appear while logs do not, check the log export/forwarding pipeline instead of assuming enabling the metric integration covers logs. For guest metrics or resource-specific features, verify source-side prerequisites.

### 4.6. Google Cloud: verify project discovery and collection filters

Confirm the project owning the resource and whether the integration identity reads that project. A service account in project A does not automatically grant visibility into all projects intended for monitoring.

Datadog's Google Cloud integration supports filters by namespace, metric, region/location, and specific resource types. Metric inclusion/exclusion filters can cause one metric group to vanish. [Google Cloud Metric Collection](https://docs.datadoghq.com/integrations/google_cloud_platform/#metric-collection).

Verify exact metric names in Datadog. For cumulative metrics, the integration may provide `.delta` variants; `project_id` is a key identifying dimension. [Google Cloud Data Collected](https://docs.datadoghq.com/integrations/google_cloud_platform/#data-collected).

Never copy a query from one cloud provider, swap prefixes, and assume identical tags and metric types. Check catalogs and live series before building multi-cloud dashboards.

## 5. Database: separate cloud metrics, basic integration, and DBM

A database has multiple observability paths:

| Data category | Typical source to verify |
| --- | --- |
| Managed database CPU/storage | Cloud provider and cloud integration |
| Connections, engine state, or integration metrics | Agent connecting to engine and database check |
| Query performance metrics | Engine statistics and DBM setup |
| Query samples, explain plans | DBM capabilities, permissions, and dedicated collection rules |
| Database logs | Files, cloud logs, or separate forwarding paths |
| App spans calling database | Application tracer/APM |

Datadog DBM collects core integration metrics alongside query performance data; docs list `postgresql.queries.*` for Postgres. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Seeing RDS CPU without query samples does not mean the cloud integration failed. Seeing SQL spans in APM without DBM data still demands inspecting each path independently.

### 5.1. Identify the exact engine, instance, and Agent connecting

Record engine/version, endpoint, port, database name, monitoring user, TLS mode, and Agent/check runner. After failovers, confirm where the endpoint points and what resource identity appears in Datadog.

For DBM, confirm configuration enables the required features. This snippet illustrates part of a Postgres instance and is not a complete config:

```yaml
instances:
  - dbm: true
    host: <DATABASE_HOST>
    port: 5432
    username: <MONITORING_USER>
```

Supply authentication, TLS, and remaining parameters per your environment's setup guide. Datadog DBM for Postgres collects directly via a read-only user and includes specific connection topology guidance. [Self-Hosted Postgres Setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

Never blindly copy the application's connection pooler URL into DBM without checking requirements. For self-hosted Postgres, documentation directs targeting individual hosts to avoid load-balancing across hosts, which breaks cumulative statistics deltas. [Postgres Setup: Proxies and Poolers](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#before-you-begin).

### 5.2. Read check status and loaded configuration

On a Linux Host Agent, start with:

```shell
sudo datadog-agent status
```

For checks running inside containers, inspect `status` on the actual Agent/check runner. Locate the database check, instance ID, config source, last run, and errors. Postgres Troubleshooting distinguishes Config Errors, basic metrics, DBM Query Metrics, and DBM Query Samples in status output. [Postgres DBM Troubleshooting](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

If the check is unloaded or lacks a valid instance, fix discovery/configuration first. If loaded with connection errors, check network/TLS/authentication from that runner. If basic metrics succeed while DBM counters fail, inspect DBM prerequisites and statistics views.

Do not run repeated high-frequency debug checks just to force metrics out. Checks execute live queries against the database; use diagnostic options responsibly within authorized limits.

### 5.3. Verify database identity as the exact monitoring user

In an SQL session opened through your team's security controls, for Postgres you can run read-only checks:

```sql
SELECT current_database(), current_user, inet_server_addr(), inet_server_port();
SHOW server_version;
```

This identifies the database, user, and server of that session; it does not prove the Agent uses identical connection settings. Cross-check against effective instance configuration.

Even if a DBA runs queries successfully with an admin account, verify the monitoring user specifically. Separate connect privileges, statistics-view privileges, schema access, and engine-specific functions.

### 5.4. Postgres: inspect `pg_stat_statements` at two layers

For Postgres, `pg_stat_statements` must be loaded via `shared_preload_libraries`; extension views/functions are enabled per database. Adding or removing preload modules requires a server restart. [PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html).

Read-only evidence checks:

```sql
SHOW shared_preload_libraries;
SHOW search_path;

SELECT e.extname, e.extversion, n.nspname AS extension_schema
FROM pg_extension AS e
JOIN pg_namespace AS n ON n.oid = e.extnamespace
WHERE e.extname = 'pg_stat_statements';
```

Run these inside the exact database the Agent connects to. Seeing the module in preload does not prove the extension/view is created in that database; seeing the extension does not prove the monitoring user has permissions or schema visibility.

Datadog directs inspecting where the extension resides and checking `search_path` when statistics are missing. [Postgres DBM Troubleshooting](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/#pg-stat-statements-not-created).

Never reset statistics to "refresh" data during a missing-data investigation. That destroys baselines and will not fix missing permissions or config. If installing extensions, editing preload, or restarting the database is required, schedule it through DBA change control; the `SELECT`/`SHOW` commands above only gather read-only evidence.

### 5.5. One missing query differs from all query metrics missing

If DBM captures many queries while one specific query is missing, confirm it actually executed on that instance/database within the viewed window. Query metrics, samples, and explain plans are distinct data types; not every single execution produces a dedicated sample.

DBM groups similar queries into normalized queries by obfuscating parameters. [DBM Normalized Queries](https://docs.datadoghq.com/database_monitoring/data_collected/#normalized-queries). Therefore, searching by a literal parameter value from one request is not a reliable way to locate a missing normalized query.

For explain plans, check engine-specific support, statement types, and config flags. If query metrics exist while one plan is missing, scope your conclusion to explain plans rather than claiming all DBM data is lost.

### 5.6. Check DBM delivery paths separately from Agent metrics

DBM uses dedicated endpoints such as `dbm-metrics-intake.<SITE>` and `dbquery-intake.<SITE>`. Datadog guides require running diagnostics from where the Agent runs. [Database Monitoring Troubleshooting](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

If host metrics succeed while DBM fails delivery, verify egress/proxy/TLS for those exact endpoints on your site. Allowing one metrics hostname does not guarantee every product endpoint is open.

Record two facts separately: the Agent can read statistics in the database, and the Agent can deliver DBM payloads to Datadog. If both pass yet the UI stays blank, check database/host identity, filters, time range, and view permissions.

## 6. Find shared causes when multiple sources go missing together

If Kubernetes state metrics, cloud metrics, and DBM all go empty simultaneously, inspect shared dependencies before fixing each source individually. Possible culprits include the viewed site/org, environment filters, viewing permissions, or a shared network change. Still, simultaneous failure alone does not prove a single root cause.

| Affected scope | Hypothesis to test | Distinguishing evidence |
| --- | --- | --- |
| Single dashboard only | Filter/template variable/query or asset permissions | Direct query on same source still returns fresh points |
| Multiple Agents in one subnet | Shared proxy/egress/DNS or rollout config | Simultaneous delivery errors on affected Agents |
| Single cloud account | Account credentials, scope, or IAM/SCP policy | Provider has data; that account's integration logs errors |
| Single node pool | DaemonSet coverage or node/collector differences | Agent scheduling, status, and endpoint per node |
| Only query samples | Deep collection prerequisites | Basic metrics and DBM query metrics still arrive |
| Only newly created resources | Discovery/filter or permission scope | New resources missed while old ones still report |

### 6.1. Separate source authentication from Datadog authentication

A database path has two sides: the Agent uses a monitoring user to read the engine, then uses Datadog delivery credentials to ship telemetry. Kubernetes and cloud integrations likewise carry their own source-reading identities.

A valid Datadog API key grants zero Kubernetes API, AWS IAM, or SQL view access. Conversely, reading the source proves nothing about Datadog intake acceptance. Records should log each side separately instead of a vague "credentials OK."

### 6.2. Distinguish viewing permissions from collection failures

If person A sees data in the same scope while person B does not, inspect RBAC and UI asset permissions for those two accounts. If neither sees data, a shared scope bug is still possible; test a previously validated query over the same timestamps.

Whenever possible, verify with the actual operational or automation identity. Admin access succeeding does not substitute for validating intended user access.

### 6.3. Do not widen all collection just to locate one missing item

Stripping all cloud filters, enabling logs across every container, or granting broad privileges can trigger unplanned volume. Wide changes also obscure which knob actually fixed the issue.

Pick one representative resource and one evidence-backed change. If temporary widening is required, record purpose, expiration, owner, and usage monitoring. Closing visibility gaps goes hand in hand with knowing where new data flows and who owns it.

## 7. Three scenarios from symptom to conclusion

These scenarios are hypothetical. Outcomes are provided to practice method; they do not reflect the state of any real cluster, cloud account, or database.

### 7.1. Kubernetes shows node CPU while replicas dashboard is empty

**Symptom:** after changing state collection mechanisms, node CPU continues reporting. The replicas widget for the `payments` namespace goes empty.

**Investigation:** the Cluster Agent runs the matching check and unfiltered metric queries show fresh points. Inspecting series tags shows `kube_namespace:payments`, whereas the old widget filters `namespace:payments`. Adding the real cluster tag confirms the production Deployment still reports.

**Conclusion:** collection works; the query uses legacy tag names. Node CPU could not prove state collection worked—check status and live series tags proved it.

**Remediation:** update widget filters and related assets within migration scope. Cross-check against Kubernetes replica counts at the same timestamp, and list any remaining metrics/tags to align.

**Verification:** widget shows fresh points in the right cluster/namespace; unrelated queries remain untouched. No extra exporter deployed unnecessarily.

### 7.2. AWS has new-region resources without metrics

**Symptom:** integration still receives older-region data. A new database instance in another region exists in AWS, yet expected metrics have not appeared in Datadog.

**Investigation:** CloudWatch shows datapoints for that resource's exact metric and dimensions. Account matches with zero authentication errors logged; integration config omits the new region from collection scope.

**Conclusion:** source emits data, while the region sits outside collection scope. There is no reason to restart Agents or alter database monitoring users for this cloud metric.

**Remediation:** add the region within approved scope, note effective timestamp, and wait through an appropriate collection cycle. Review namespaces/filters to avoid accidentally ingesting unwanted resources.

**Verification:** new metrics carry expected resource ID and region; older regions stay current. Document the first available timestamp and unverified historical gap.

### 7.3. Database shows cloud CPU and connections while DBM query metrics stay empty

**Symptom:** the database cloud dashboard shows CPU and basic integration shows connections, yet operators see no query performance data.

**Investigation:** the Agent runs against the right Postgres instance and connects cleanly. DBM config is confirmed enabled; inside the database used by the monitoring user, checking extensions/schemas shows the required statistics view is missing where the Agent looks. Cloud metrics arrive via a separate cloud integration, so they could not verify DBM prerequisites.

**Conclusion:** the gap lies in database-side prerequisites for DBM, not cloud CPU collection.

**Remediation:** DBAs complete the missing setup matching engine/version and database scope. If changing parameters requires a server restart, schedule that separately; never bounce a database solely because a dashboard looks empty.

**Verification:** required statistics views are readable by the monitoring user; Agent status shows DBM collection returning data; new query metrics appear for the right instance. Query samples and explain plans continue being verified separately rather than assuming simultaneous pass.

## 8. Confirm recovery with end-to-end evidence

A complete change requires three categories of evidence:

| Category | What must be proven |
| --- | --- |
| Source | Resource or statistics view actually generates target signals |
| Collection and delivery | Right collector reads cleanly with zero target errors and ships along expected path |
| Consumption | Operators can query fresh data with accurate identity, scope, and window |

### 8.1. Use fresh data after the fix timestamp

Record when configuration took effect. Then look for fresh datapoints/events from a representative resource rather than citing pre-existing historical points inside the time range as proof of recovery.

For cloud, account for integration cadence and lag. For Kubernetes, compare resource state at the exact timestamp; a rollout changing replicas mid-check can make two views differ. For databases, use an authorized test or live workload capable of producing the target telemetry type.

Never run heavy load or destructive queries solely to force one DBM sample. If a synthetic check is needed, keep it small, purposeful, and suited to a test environment.

### 8.2. Match identity and scope before comparing values

Hold cluster, namespace, account/project/subscription, resource ID, database instance, and environment steady. A replaced old resource may still leave historical data under the same display name.

When comparing numbers, check units and aggregation. "New points arrive, yet numbers disagree" is the next investigation step, distinct from "no data." Narrow down to one series or resource to isolate differences.

### 8.3. Monitor across events that could trigger recurrence

An instance working right after recovery can fail again upon token refresh, check runner failover, node pool scaling, or database failover. Pick an observation window spanning the trigger that caused the outage, and note test boundaries.

If failures appear as clusters grow or collectors saturate, inspect check runtimes, timeouts, and collector resources. Never blindly extend timeouts while ignoring workload growth and processing capacity.

If fixing permissions/filters on one representative resource, verify remaining required resources using the same method. Success on one resource does not prove every account or database in the system holds sufficient permissions.

### 8.4. Document unrecoverable historical gaps separately

A historical gap may remain even after live collection stabilizes. Document from which timestamp data resumed, which sources still lag, and which signals remain unverified. Never pad charts with zeros to mask gaps.

If planning data backfill, confirm the product and intake path support it; never assume collectors automatically backfill full history upon re-enabling.

## 9. Hand off a reproducible investigation record

Recording template:

```text
Missing-data question:
Specific signal/metric:
Site / organization / environment:
Cluster or cloud account/project/subscription or DB instance:
Resource ID and actual tags:
Collector/integration and version:
Discovery/collection method:
Source-reading identity and permission scope (no secrets):
Time range, timezone, cadence, and last datapoint:
Evidence source has data:
Relevant status/check/permission/connection errors:
Query and results as filters are dropped sequentially:
Ruled-out hypotheses:
Confirmed root cause:
Change and effective timestamp:
Post-fix fresh data evidence:
Remaining missing historical scope and window:
Owner and next step:
```

When requesting help from platform, cloud, or DBA teams, send the details belonging to their layer plus the link to the adjacent layer. For example, send denied IAM actions/resources to the cloud/IAM team; send database name and statistics-view schema to DBAs; send node/Agent/check instance details to the Kubernetes team.

Avoid tickets stating only "dashboard has no data" or "restarted." Every action should carry an observation and narrow conclusion so the recipient knows which steps are already proven.

## 10. Lab exercise

### 10.1. Distinguish collection paths per requirement

Fill in the collector, source, and first check for each scenario:

| Requirement | Source to check first |
| --- | --- |
| Deployment replicas available | State collection and Kubernetes API |
| App pod missing custom HTTP metrics | App endpoint and check/Autodiscovery |
| Provider CPU of managed database | Provider metrics and cloud integration |
| PostgreSQL query performance | Database statistics and DBM Agent |
| Database error logs | Configured log collection/forwarding path |
| SQL span inside slow request | Application tracer/APM |

After each row, list one other signal insufficient to prove that requirement works. For example, connection metrics do not prove explain plans are arriving.

### 10.2. Plan an investigation for one scenario

Pick one source in a learning environment. If you lack live access, use one hypothetical scenario from Section 7 and clearly mark it unverified in practice.

1. Write a missing-signal statement naming resource and timestamp.
2. Map the actual collection path for that signal.
3. Confirm data exists at source or list what the source owner must provide.
4. Pick the right status/check or integration page to inspect the collector.
5. Record the identity and permission scope to verify.
6. Test queries using actual metric names and tags, separate from the broken widget.
7. Propose one small, evidence-based change.
8. Define criteria for verifying fresh data and the post-fix observation window.

You do not need admin roles, enabling every namespace, or restarting databases to finish this exercise. The output is an actionable sequence of questions and a conclusion grounded strictly in available evidence.

### 10.3. Passing criteria

A strong outcome pinpoints whether data is missing at source, collector, delivery, or query; distinguishes telemetry types sharing a dashboard; and verifies post-fix using fresh data from the exact target resource. Unknowns remain explicitly documented with owners to verify, letting the next investigation cycle pick up from concrete evidence instead of repeating generic troubleshooting steps.