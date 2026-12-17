# Separating Learning, Testing, and Production Environments in Storage Configuration

## Objectives and Context

Organizations often run the same application across multiple environments: personal/learning setups, integration testing/staging, and production. All three environments can send OTLP traces to Jaeger, yet their storage requirements differ. Learning environments need easy startup and disposable data; testing needs stable data sufficient to reproduce bugs; production demands durability, access control, capacity planning, and managed retention.

If environments write traces into the same backend without clear boundaries, operators can pull up the wrong traces, dashboards mix telemetry, test traffic inflates production costs, or low-environment users gain access to sensitive traces. Merely adding `deployment.environment.name` to resource attributes does not establish a security boundary in storage.

Jaeger v2 separates trace ingestion configuration, storage exporters, and query services. Therefore, you must ensure exporters write to the environment's designated backend and Jaeger Query reads from the matching backend. The most controllable operational model runs separate Jaeger deployments per environment with isolated configurations and storage credentials. When infrastructure must be shared, enforce separate indexes/keyspaces/tenants and backend permissions, while scoping queries accordingly.

This lesson belongs to the **Storage Model** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Its goal is designing data boundaries across learning, testing, and production; configuring environment-specific storage; managing endpoints, credentials, retention, and access controls; and verifying traces are never written to or queried from the wrong environment.

## Principles for Designing Environment Boundaries

Each environment should have an easily identifiable data path:

```mermaid
flowchart TB
    subgraph DEV[Learning / local]
      DA[Dev apps] --> DJ[Jaeger dev]
      DJ --> DS[(Memory or dev storage)]
    end
    subgraph TEST[Testing / staging]
      TA[Test apps] --> TJ[Jaeger test]
      TJ --> TS[(Dedicated test storage)]
    end
    subgraph PROD[Production]
      PA[Production apps] --> PJ[Jaeger production]
      PJ --> PS[(Durable production storage)]
    end
```

Core principles:

1. **Separate ingest flows:** dev, test, and production applications send OTLP to their respective environment endpoints.
2. **Separate storage:** each environment writes to an explicitly defined backend, database, index prefix, or tenant.
3. **Separate queries:** an environment's Jaeger Query/UI reads only data users in that environment are permitted to view.
4. **Separate credentials:** each Jaeger deployment uses least-privilege accounts or secrets scoped to its storage area.
5. **Separate retention and capacity:** lower environments can retain data briefly; production maintains explicit capacity budgets and deletion policies.
6. **Separate operational permissions:** privileges to modify production storage, view sensitive traces, and delete data must be tightly controlled.

`service.name` should stay consistent across environments, such as `checkout-service`. Use resource attribute `deployment.environment.name` to distinguish `dev`, `test`, or `production`. These fields describe telemetry origin; real data boundaries must still be enforced at endpoints, backends, tenants, and access controls.

## Selecting a Storage Deployment Model

### Recommended Model: Dedicated Jaeger and Storage per Environment

Each environment runs its own Jaeger deployment and storage backend. Production can use an organization-managed Elasticsearch/OpenSearch cluster or durable backend; test uses an independent backend with fixture data; dev can use in-memory storage.

| Environment | Jaeger Deployment | Storage | Retention and Operations |
|---|---|---|---|
| Learning/local | Local instance or dev namespace | In-memory or small dedicated backend | Ephemeral data; acceptable to lose on restart or wipe after lab exercises. |
| Testing/staging | Separate deployment | Dedicated backend/index/database | Kept long enough for tests, regressions, and bug triage; resettable on schedule. |
| Production | HA deployment as required | Monitored, backed-up durable backend | Policy-driven retention, capacity planning, security, and recovery procedures. |

The advantage of this model is crystal-clear boundaries: OTLP endpoints, storage exporters, query endpoints, credentials, and data lifecycles each bind to one environment. A cleanup wiping test data cannot accidentally hit production once permissions and backends are isolated.

### Shared Storage Cluster with Isolated Data Partitions

In some organizations, multiple Jaeger deployments share one Elasticsearch/OpenSearch cluster to save infrastructure. In this setup, each environment needs its own index prefix or data area, separate backend accounts, and access permissions restricted strictly to that area.

Example:

| Environment | Example Index Prefix | Storage Accounts |
|---|---|---|
| Dev | `jaeger-dev` | `jaeger_dev_writer` / `jaeger_dev_reader` |
| Test | `jaeger-test` | `jaeger_test_writer` / `jaeger_test_reader` |
| Production | `jaeger-prod` | `jaeger_prod_writer` / `jaeger_prod_reader` |

Index prefixes separate index names and aid group retention management. However, a prefix **is not a security boundary by itself**. If one credential can read all indexes, dev Jaeger can still query production data. You need index-level privileges, tenant isolation, or equivalent backend authorization controls. For sensitive data or strict compliance needs, separate clusters prove isolation much more cleanly.

Do not let a single Jaeger Query serve all environments while relying solely on service names or UI filters to block cross-environment access. Authorization must be enforced at the query/API and storage layers, not by hoping users pick the right filter.

## Configuring Jaeger v2 per Environment

Jaeger v2 uses Collector-style configuration. Storage is declared in the `jaeger_storage` extension; the storage exporter references the backend to write traces; `jaeger_query` references the backend to read traces. Both sides must point to the same backend within a deployment.

Example configuration for an Elasticsearch-backed deployment:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}
          indices:
            index_prefix: ${env:ES_INDEX_PREFIX}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is a single-environment template. Environment variables must be supplied to the Jaeger process prior to startup. Never commit real usernames/passwords into config files or repositories.

### Values by Environment

The same template can deploy across environments with distinct variables:

| Variable | Dev | Test | Production |
|---|---|---|---|
| `ES_URL` | Dev storage endpoint | Test storage endpoint | Production storage endpoint |
| `ES_INDEX_PREFIX` | `jaeger-dev` | `jaeger-test` | `jaeger-prod` |
| `ES_USERNAME` | Dev account | Test account | Dedicated production account |
| `ES_PASSWORD` | Dev secret | Test secret | Dedicated production secret |

In Collector configurations, `${env:VAR}` pulls values from the process environment. If a required variable is unset or blank, startup may fail or the backend will fail to connect. Verify how your Jaeger/Collector version handles environment variable expansion and never assume safe fallback defaults for credentials.

### Storage Exporter and Query Must Match

These two settings must reference the exact same backend name:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend

extensions:
  jaeger_query:
    storage:
      traces: traces_backend
```

If the exporter writes to `traces_backend` while query reads `test_backend`, ingest succeeds yet the UI never displays sent traces. In multi-environment setups, this bug happens easily when copying configs from dev to test or production and updating only one side.

## Configuration Examples for Three Environments

### Learning/Local with In-Memory Storage

In-memory storage fits lab exercises or small demos:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

In-memory storage is non-durable. Data is lost when Jaeger restarts or containers are replaced; never use it as a production backend or to store long-term evidence.

### Testing with a Dedicated Index Prefix

Example environment variables for test:

```bash
ES_URL=https://es-test.internal:9200
ES_INDEX_PREFIX=jaeger-test
ES_USERNAME=jaeger_test_writer
ES_PASSWORD=<inject-from-secret-store>
```

Test accounts should have permissions scoped strictly to test indexes. If testing needs anonymized production samples, generate a sanitized dataset via an approved workflow and load it into test storage; never grant test direct read access to production just to make debugging convenient.

### Production with a Durable Backend

Production requires dedicated backend setups and dedicated credentials. Example variables:

```bash
ES_URL=https://es-prod.internal:9200
ES_INDEX_PREFIX=jaeger-prod
ES_USERNAME=jaeger_prod_writer
ES_PASSWORD=<inject-from-secret-store>
```

Production backends need capacity planning, replication, backup/restore, retention, and alerting. `index_prefix` identifies the deployment's data; rollover and index deletion policies must match how Jaeger storage creates indexes and the running backend version.

Never share one admin account across dev, test, and production Jaeger instances. Jaeger writer accounts need only index creation/write privileges; query accounts need only read privileges. If Jaeger uses one credential for both writes and queries, restrict that credential strictly to the environment's index prefix.

## Managing Configurations with Files and Overlays

Maintain one shared template alongside environment-specific values:

```text
jaeger/
  config.yaml
  environments/
    dev.env
    test.env
    production.env
```

The template holds pipeline structure and `${env:...}` placeholders. Environment files hold only non-secret values or participate in controlled deployment pipelines. Secrets should come from a secret manager or Kubernetes Secrets—never committed to `.env` files.

Alternatively, maintain separate config files per environment:

```text
config-dev.yaml
config-test.yaml
config-production.yaml
```

Separate files let reviewers immediately see the chosen backend, though copy/paste drifts easily. Shared templates reduce drift, yet require checking that every mandatory variable is populated. Either way, inspect pipelines, exporters, and query storage together.

Do not keep all three backends inside a production config file expecting operators to remember to swap backend names manually. Deployment configurations must explicitly lock in the environment's active backend and endpoint.

## Separating Environments in Kubernetes

Kubernetes namespaces help isolate resources and operational permissions. Example:

```text
observability-dev
  jaeger
  jaeger-config
  jaeger-storage-credentials

observability-test
  jaeger
  jaeger-config
  jaeger-storage-credentials

observability-prod
  jaeger
  jaeger-config
  jaeger-storage-credentials
```

Each namespace contains its own Jaeger Deployment/Service, ConfigMap, and Secret. Applications in each namespace send OTLP to that environment's Jaeger Service. Production can point to a dedicated storage cluster; if sharing an Elasticsearch/OpenSearch cluster, credentials must remain scoped to the production index prefix.

### ConfigMap for Non-Secret Configuration

Abbreviated manifest example for test:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability-test
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          traces_backend:
            elasticsearch:
              server_urls: ["${env:ES_URL}"]
              auth:
                basic:
                  username: "${env:ES_USERNAME}"
                  password: "${env:ES_PASSWORD}"
              indices:
                index_prefix: "${env:ES_INDEX_PREFIX}"
      jaeger_query:
        storage:
          traces: traces_backend
    receivers:
      otlp:
        protocols:
          grpc: {}
          http: {}
    processors:
      batch: {}
    exporters:
      jaeger_storage_exporter:
        trace_storage: traces_backend
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]
```

ConfigMaps should store only non-secret configs and templates. Never put real passwords inside ConfigMaps. In this example, `jaeger_query` sits under `extensions` at the same level as `jaeger_storage`; when deploying, confirm indentation/schemas match a complete Jaeger v2 config file.

### Secrets for Credentials

Provision Secrets via your organization's secret management workflow. Illustrative snippet referencing Secret keys:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability-test
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          env:
            - name: ES_URL
              value: "https://es-test.internal:9200"
            - name: ES_INDEX_PREFIX
              value: "jaeger-test"
            - name: ES_USERNAME
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-credentials
                  key: username
            - name: ES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-credentials
                  key: password
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
```

This is a condensed example illustrating Secret and ConfigMap injection; add Services, probes, resource requests/limits, `securityContext`, TLS CAs, and rollout policies fitting your environment. Secret names from the test namespace must never be reused in production.

### Network Policies and RBAC

- Only workloads in the matching environment may send OTLP to that Jaeger endpoint.
- Jaeger may connect only to its designated storage backend.
- Production Query/UI opens only to user groups authorized to view production traces.
- Dev/test namespaces cannot read production Secrets or indexes.
- NetworkPolicies, service accounts, and backend ACLs must be verified together; separate namespaces do not automatically block traffic if cluster network policies are disabled or unapplied.

## Pointing OTLP Endpoints to the Right Environment

Applications must send traces to the Jaeger or Collector of the right environment. Examples:

| Environment | Example OTLP/HTTP Endpoint | Resource Attribute |
|---|---|---|
| Dev | `http://jaeger.observability-dev:4318/v1/traces` | `deployment.environment.name=dev` |
| Test | `http://jaeger.observability-test:4318/v1/traces` | `deployment.environment.name=test` |
| Production | `https://jaeger.observability-prod:4318/v1/traces` | `deployment.environment.name=production` |

In Kubernetes, exact DNS depends on namespace, Service name, and cluster domain. The table illustrates distinguishing endpoints; use your cluster's actual FQDNs and TLS policies.

If a production app accidentally points to test Jaeger, production traces enter test storage, which typically has shorter retention or broader access. If a test app points to production, noisy test traces skew dashboards, inflate costs, and leak test data into production systems. Always check effective endpoints in rendered Helm/Kustomize manifests rather than inspecting values files alone.

## Separating Retention, Capacity, and Lifecycle

Retention should match each environment's investigative value and budget:

| Environment | Reference Policy | Rationale |
|---|---|---|
| Dev | Short; frequently resettable | Prioritizes fast learning loops and saving resources. |
| Test | Long enough for regressions, test suites, and debugging | Needs error reproducibility across multiple runs. |
| Production | Driven by SLOs, investigation needs, compliance, and budget | Traces support incident response and operational audits. |

No single retention fits every system. Size from ingest rate, span size, sampling ratio, retention days, and index/backend overhead.

Raw capacity estimate:

\[
Storage \approx SpansPerSecond \times AvgBytesPerSpan \times 86400 \times RetentionDays
\]

For example, an environment ingesting an average of 2,000 spans/second at 1.5 KiB stored per span for 7 days:

\[
2000 \times 1536 \times 86400 \times 7 \approx 1.86\;TB
\]

This estimates raw span data only, excluding replication, index overhead, compression, metadata, compaction, and storage engine overhead. Use real backend measurements for capacity planning.

Production should alert on ingest rate, storage utilization, write failures, query latency, retention jobs, and backup status. Dev/test can use smaller quotas, yet test environments must never be allowed to write unboundedly into shared backends.

## Separating Metrics Storage and Dependency Data

If Jaeger Monitor or dependency graphs rely on a separate metrics backend, enforce identical environment isolation. Never allow test Jaeger Query to read production metrics while trace storage points to test. That creates inconsistent dashboards and leaks operational data.

With SpanMetrics Connector and Prometheus:

- Run separate Prometheus instances per environment or enforce access-controlled tenant/label isolation.
- Configure each environment's Jaeger Query to read the matching Prometheus endpoint.
- Do not rely on an `environment` label as the sole security boundary if users can still query any series.

With direct Elasticsearch/OpenSearch metrics queries, scope Jaeger Query to that environment's backend/index. If dependency aggregation jobs write output separately, isolate their outputs and read permissions too.

## Common Pitfalls When Separating Environments

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Test traces appear in production Jaeger | Misconfigured OTLP endpoint or DNS on test apps | Check effective endpoints and workload network routes. |
| Production traces appear in test Jaeger | Mixed-up ConfigMap/Secret/Helm values | Check release namespace, env variables, and storage exporter. |
| Ingest succeeds yet UI shows no traces | Exporter writes backend A while Query reads backend B | Compare `trace_storage` and `jaeger_query.storage.traces`. |
| Dev can read production traces | Shared credentials or unrestricted index permissions in query/API | Provision separate credentials, index ACLs, or separate storage clusters. |
| Dev and test overwrite/mix indexes | Shared index prefix or backend scope | Configure distinct prefixes/keyspaces and verify backend permissions. |
| Production fills disk rapidly | Improper retention/quotas or test traffic misrouted | Measure ingest rate, verify endpoints, and enforce lifecycle policies. |
| Old traces vanish prematurely | Retention/index lifecycle hit the wrong prefix | Review selectors/index patterns and deletion schedules. |
| Jaeger fails to start after switching environments | Missing env variable, Secret key, or bad endpoint | Check config expansion, process environment, and startup logs. |
| Test Monitor displays production numbers | Shared metrics backend or unscoped queries | Separate metrics stores or enforce environment query boundaries. |
| Slow queries on shared storage | Environments competing for resources | Assess workload isolation, shard/index sizing, and capacity. |

## Verification Procedure Before Opening an Environment

1. **Inspect rendered config:** view the final config loaded by the Jaeger process, including env substitutions and Secret references.
2. **Verify backend names:** exporter and query must reference the same backend inside the deployment.
3. **Verify index scope:** confirm `index_prefix`, keyspace, or tenant matches the environment.
4. **Verify credentials:** test write and read permissions per account; confirm dev/test cannot read production areas.
5. **Verify OTLP routing:** emit a test trace with a fixed service name and environment attribute from each environment.
6. **Verify write destination:** confirm the trace appears solely in the target backend/index.
7. **Verify read path:** query by Trace ID from the matching environment's Jaeger UI/API.
8. **Test cross-environment access:** attempt querying production data from dev Jaeger and confirm policy blocks it.
9. **Verify retention:** confirm lifecycle rules act solely on the matching environment's indexes/databases.
10. **Record baselines:** capture ingest rate, storage usage, query latency, and retention for ongoing monitoring.

Never rely solely on service names to verify an environment. Use unique test Trace IDs, resource environment attributes, storage indexes, and query endpoints to prove the exact data path.

## Operational Checklist

- [ ] Every environment has an explicitly configured OTLP endpoint.
- [ ] Resources set a consistent `service.name` and accurate `deployment.environment.name`.
- [ ] Jaeger deployments/configs are separated by environment or use controlled routing.
- [ ] Storage exporter writes to the environment's matching backend/index/keyspace.
- [ ] Jaeger Query reads the matching backend/index scope.
- [ ] Dev, test, and production credentials are separate and least-privilege.
- [ ] Dedicated index prefixes are not mistaken for security boundaries without ACL restrictions.
- [ ] ConfigMaps hold configs and Secrets hold credentials; no real secrets committed.
- [ ] Kubernetes namespaces, RBAC, NetworkPolicies, and Service DNS are properly aligned.
- [ ] Retention, quotas, backups, and capacity are tailored per environment.
- [ ] Metrics storage and dependency aggregations are likewise isolated.
- [ ] Cross-environment access has been tested and confirmed blocked by policy.
- [ ] Test Trace IDs verified to appear exclusively in the intended target environment.

## Key Takeaways

Separating learning, testing, and production environments starts at ingest, continues through the storage exporter, and finishes at the query service. Every environment must write to and read from its designated data area. `service.name` and `deployment.environment.name` identify telemetry origins, yet never replace backend isolation or access control.

The simplest model to operate runs dedicated Jaeger deployments and storage per environment. When sharing a storage cluster, isolate indexes/keyspaces/tenants, credentials, and query permissions; index prefixes alone do not protect data. Dev can run in-memory storage, test requires reproducible datasets, and production demands durable backends, retention, backups, and capacity plans. Finally, verify with test Trace IDs and cross-access tests to prove boundaries hold in practice.

## References

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): configuring storage extensions, storage exporters, query, and pipelines.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): trace storage backends and corresponding configurations.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): deploying Jaeger, configuring, and operating backends.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): structure of receivers, processors, exporters, connectors, and extensions.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): resource attributes such as `service.name` and deployment environment.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): managing non-sensitive configurations.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): distributing credentials and sensitive data to workloads.
- [Kubernetes – Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): restricting network communication across workloads.
