# Environment Separation and Deployment Configuration Management

A Java/Spring Boot system typically runs across multiple environments such as development, staging, and production. Each environment has different Collector endpoints, backends, credentials, resource limits, and retention policies. Sharing a single uncontrolled configuration risks sending staging telemetry into production backends, misusing tokens, or letting an experimental change disrupt live services.

OpenTelemetry Collector must be deployed with reproducible, testable, and rollback-capable configurations. A standard practice keeps shared pipeline structure in a base config, supplies per-environment values via Helm values, environment variables, or a secret manager, and deploys isolated Collectors along trust boundaries. The final configuration must clearly identify active receivers, processors, exporters, Resource attributes, and credentials.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, Collector ingests telemetry from Java/Spring Boot applications and forwards it to storage systems. Environment separation ensures traces, metrics, and logs route to the right places with accurate identities while obeying each environment's security, capacity, and retention policies.

## 1. Why Must Environments Be Separated?

Each environment serves a distinct purpose:

| Environment | Purpose | Configuration Characteristics |
|---|---|---|
| Development | Feature work and debugging | Can use debug exporters, test data, and flexible sampling |
| Staging | Pre-release verification | Production-like structure with dedicated endpoints and credentials |
| Production | Serving live users | TLS/mTLS, authentication, resource limits, retries/queues, and strict access controls |

Do not change only the endpoint across environments. Also separate:

- Credentials and certificates.
- Backend namespaces, tenants, or projects.
- Sampling and data-filtering policies.
- Retention, quotas, and ingestion limits.
- Resource attributes such as environment and service version.
- Network policies, firewalls, and management endpoint access.
- Collector scale and replica counts.

A common misconfiguration is switching to the production endpoint while keeping a staging token, or setting Resource environment to `production` inside a shared file used by staging. Treat endpoints, credentials, and Resource identities as a single cohesive configuration set.

## 2. Choosing a Collector Deployment Topology

Three models are commonly used and can be combined within one system.

~~~mermaid
flowchart TB
    subgraph A["Applications and Collector agent"]
      APP1[Spring Boot pod A] --> AGENT1[Collector sidecar or node agent]
      APP2[Spring Boot pod B] --> AGENT2[Collector sidecar or node agent]
    end
    AGENT1 --> GW[Per-environment Collector gateway]
    AGENT2 --> GW
    GW --> TRACE[Trace backend]
    GW --> METRIC[Metrics backend]
    GW --> LOG[Logs backend]
~~~

| Model | Placement | Suitable When | Considerations |
|---|---|---|---|
| Agent/DaemonSet | Near workloads or per node | Local telemetry collection, Kubernetes metadata, reducing per-app endpoint configs | Node resource management and protecting local endpoints |
| Sidecar | Same pod/container group as the app | Per-workload config or identity isolation required | Increases container counts and operational overhead |
| Gateway | Centralized Collector pool | Centralized processing, routing, sampling, and exporting | Requires HA, capacity planning, and tenant/environment isolation |

A widespread architecture deploys Collector agents near applications for local OTLP ingestion and forwards to an environment-specific gateway. The gateway handles shared processing, backend routing, and centralized policies.

No single topology is mandatory for every system. Choose based on traffic volume, workload counts, isolation needs, Kubernetes operational maturity, and network complexity.

## 3. Separating Collectors by Environment

For systems with clear isolation requirements, deploy separate Collectors for development, staging, and production. Each environment gets dedicated:

- Deployments or DaemonSets.
- Service DNS and OTLP endpoints.
- ConfigMaps or deployment configs.
- Secrets, client certificates, and backend credentials.
- Environment-locked Resource attributes.
- Quotas, retentions, and network policies.

~~~mermaid
flowchart LR
    DEV[Dev workloads] --> DC[Dev Collector]
    STG[Staging workloads] --> SC[Staging Collector]
    PRD[Production workloads] --> PC[Production Collector]
    DC --> DB[Dev backends]
    SC --> SB[Staging backends]
    PC --> PB[Production backends]
~~~

This separation reduces the risk of test telemetry leaking into production systems. It also lets staging validate new Collector versions or processor policies without risking production stability.

If sharing a gateway across environments, enforce reliable authentication and routing. Never trust client-supplied `deployment.environment.name` alone, as clients can misreport or spoof that attribute. Use trusted identities from certificates, workload identity, Kubernetes metadata, or gateway policies to verify sources before assigning tenants/environments.

## 4. Keeping Base Configs and Per-Environment Values Separate

A base configuration should define stable pipeline structure: receivers, processors, exporters, and service pipelines. Environment-specific values should be externalized:

| Value | Common Management Approach |
|---|---|
| Collector receiver ports | ConfigMap or Helm values |
| Backend endpoint | Helm values or environment variables |
| Environment name | Helm values or environment variables |
| TLS CA path | ConfigMap/Secret volume per trust model |
| Client certificate/private key | Secret manager or Kubernetes Secret |
| Bearer token/API key | Secret manager or Kubernetes Secret |
| Queue directory and resource limits | Helm values or deployment config |
| Replica count and autoscaling limits | Helm values or platform config |

Never place secrets in ConfigMaps, public values files, or Docker images. ConfigMaps suit non-sensitive configs; credentials and private keys must be injected via secret mechanisms.

With Helm, one chart can hold shared templates while each environment maintains its own values file. Example:

~~~text
deploy/
  otel-collector/
    templates/
      configmap.yaml
      deployment.yaml
      service.yaml
    values-dev.yaml
    values-staging.yaml
    values-production.yaml
~~~

Manage values files in version control. Reference secrets from a secret manager or inject them during deployment pipelines; never commit tokens or private keys into repositories.

## 5. Environment Variable Substitution in Collector

Collector supports substituting environment variables inside configs via `${env:VARIABLE_NAME}` syntax. This lets deployments share YAML structure while swapping endpoints or values per deployment:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: ${env:DEPLOYMENT_ENV}
        action: upsert

exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_TOKEN}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/environment, batch]
      exporters: [otlp]
~~~

This example illustrates substitution; exporter and header syntax must match your component/version. Environment variables must exist inside the Collector process. If a required variable is missing or empty, Collector may fail to start or exporters may fail authentication.

Never print secret values to logs when debugging substitution. Confirm injection by inspecting deployment configs or secret references without exposing credential contents.

## 6. Distinguishing Collector Config from Application Resource

Collector can inject an environment attribute via a resource processor, yet you must establish which source is authoritative.

With a dedicated Collector per environment, `deployment.environment.name` can match Collector's deployment config. With a shared gateway serving multiple environments, a hard-coded environment value on the gateway will mislabel some applications.

On the Java Agent side, you can configure:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging
~~~

If Collector needs to verify or enrich environment attributes, base it on trusted identities such as Kubernetes namespace, workload identity, or certificate subject. Do not blindly overwrite application-supplied Resources just because Collector has a default; define authoritative sources and precedence policies first.

`service.name` identifies the logical service; `service.instance.id` distinguishes instances; `deployment.environment.name` identifies the deployment environment. Never use pod names for `service.name`, or each replica will appear as a distinct service.

## 7. Docker Compose Example for Two Environments

In local or integration testing, the same Collector image can accept different configs and endpoints:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:0.120.0
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector-config.yaml:/etc/otelcol/config.yaml:ro
    env_file:
      - .env.staging
    ports:
      - "4317:4317"
      - "4318:4318"
~~~

`.env.staging` can supply endpoints and environment names for local integration tests, but never commit files containing real tokens. In production, use a secret manager or platform secret mechanism rather than `.env` files on hosts.

When running staging and production, use separate projects/networks/namespaces, separate endpoints, and separate credentials. Never run two Collectors binding the same port on the same host network.

## 8. Deploying on Kubernetes with ConfigMap and Secret

A ConfigMap holds non-sensitive Collector configuration. A Secret holds tokens or certificates. The Deployment mounts the ConfigMap and injects secrets into the container:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-collector-config
  namespace: observability-staging
data:
  config.yaml: |
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
    processors:
      memory_limiter:
        check_interval: 1s
        limit_mib: 1024
      resource/environment:
        attributes:
          - key: deployment.environment.name
            value: staging
            action: upsert
      batch:
        timeout: 5s
    exporters:
      otlp:
        endpoint: ${env:OTEL_BACKEND_ENDPOINT}
        headers:
          Authorization: ${env:OTEL_BACKEND_TOKEN}
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, resource/environment, batch]
          exporters: [otlp]
~~~

The Deployment can reference the config and Secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.120.0
          args: ["--config=/conf/config.yaml"]
          env:
            - name: OTEL_BACKEND_ENDPOINT
              value: https://staging-telemetry.example.internal:4317
            - name: OTEL_BACKEND_TOKEN
              valueFrom:
                secretKeyRef:
                  name: otel-backend-credentials
                  key: token
          ports:
            - name: otlp-grpc
              containerPort: 4317
          volumeMounts:
            - name: collector-config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: collector-config
          configMap:
            name: otel-collector-config
~~~

In this example, endpoint and token placeholders resolve via environment variables in Collector config, with the real token injected from a Kubernetes Secret. Add Services, TLS, probes, resources, `securityContext`, network policies, and metrics/logs pipelines according to the target environment.

Kubernetes Secrets must be protected with RBAC, encryption at rest, and restricted mount permissions. Merely using a `Secret` resource does not automatically shield credentials from anyone holding API read access.

## 9. Per-Environment Helm Values

Helm enables sharing one chart while supplying environment-specific values:

~~~yaml
# values-staging.yaml
replicaCount: 2

collector:
  environment: staging
  image:
    repository: otel/opentelemetry-collector-contrib
    tag: "0.120.0"
  backend:
    endpoint: https://staging-telemetry.example.internal:4317
    existingSecret: otel-backend-credentials
  resources:
    requests:
      cpu: 250m
      memory: 512Mi
    limits:
      cpu: "1"
      memory: 1Gi
~~~

Production can use `values-production.yaml` with dedicated endpoints, replica counts, resource limits, and secret references. Chart templates should render those values cleanly into ConfigMaps, Deployments, Services, and Secret references.

Avoid a single monolithic values file packed with fragile namespace-based conditionals. Separate files per environment help reviewers verify exactly where staging and production differ. Across multiple regions or tenants, add a dedicated values layer while avoiding sprawling untested variants.

## 10. Versioning Images and Configurations

Collector components and config schemas evolve across versions. Avoid the `latest` tag in production. Pin image tags or digests and schedule upgrades intentionally.

For every deployment, track:

- Collector distribution and version.
- Config revision or Git commit.
- Helm chart version and values revision.
- Compatible Java Agent/SDK versions for the OTLP endpoint.
- Backend endpoint, protocol, and authentication mode.
- Resource limits, replica count, and queue settings.

Attach a config checksum annotation to Pod templates so Kubernetes triggers rollouts when ConfigMaps change. With GitOps, let controllers sync reviewed manifests; avoid manual live edits to ConfigMaps, which introduce drift against the repository.

Retain a known-good config for rollbacks. Do not upgrade Collector images, semantic conventions, exporter protocols, and routing policies simultaneously without compatibility testing; break major changes into observable waves.

## 11. Separating Endpoints and Credentials per Environment

Example mapping:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| OTLP endpoint | Dev Collector | Staging Collector | Production Collector |
| Token/certificate | Dev credentials | Staging credentials | Production credentials |
| Backend tenant/project | `dev` | `staging` | `prod` |
| Resource environment | `development` | `staging` | `production` |
| Sampling | Flexible for debugging | Near production | Per SLO/cost policy |
| Retention | Short | Per testing needs | Per operational policy |
| Network access | Developer/test networks | CI and staging workloads | Approved workloads only |

Never reuse production tokens in staging or development. Never let development Collectors export directly to production backends merely because both use the same vendor.

When sharing a backend cluster, enforce separate tenants/projects/indexes and separate ingest permissions. Verify query, retention, and access policies so staging users cannot read production telemetry.

## 12. Separating Pipelines and Routing in Shared Gateways

When a gateway ingests telemetry from multiple workloads, separate pipelines or routing policies can direct signals to the right backends. Routing decisions must rely on verified identity.

Options:

- Deploy dedicated gateways per environment or tenant for straightforward isolation.
- Use separate receiver endpoints or credentials per tenant.
- Use routing processors/connectors after authentication and identity normalization.
- Use Kubernetes metadata or workload identity to enrich environment attributes.
- Separate exporters and backend tenants per policy.

Never route solely on application-supplied `deployment.environment.name` without verification. An unverified client could claim `production` and push data into production pipelines if the gateway trusts that attribute blindly.

If routing by headers, headers must be verified by an authenticator/gateway or rewritten from trusted identity. Never treat an arbitrary client header as proof of tenancy.

## 13. Managing Secrets and Certificates

Collector credentials can include bearer tokens, API keys, CA bundles, client certificates, and private keys. Management rules:

1. Issue distinct credentials per environment and workload.
2. Store them in a secret manager or hardened Kubernetes Secrets.
3. Restrict RBAC and file permissions inside containers.
4. Never commit secrets to Git, ConfigMaps, or images.
5. Never print secrets in logs, debug output, or shell transcripts.
6. Monitor certificate and token expiration dates.
7. Rotate credentials with overlap to avoid downtime.
8. Revoke old credentials after confirming new ones work.

If Collector reads credentials only at startup, updating a mounted Secret file may not update a running exporter. Check reload behavior for your version and components; if live reload is unsupported, perform a controlled rollout so processes load new credentials.

## 14. Resource Sizing and Scaling

Collector consumes CPU and memory based on telemetry volume, pipeline counts, processors, batch sizes, queues, cardinality, and attribute/event sizes.

Metrics to measure:

- Spans, metric data points, and log records per second.
- OTLP payload sizes and export request rates.
- CPU/memory usage and garbage collection.
- Queue occupancy, retries, and exporter failures.
- Series counts and Resource group counts.
- Disk I/O if using persistent queues.
- Network throughput between agents, gateways, and backends.

Start with representative load in staging, set requests/limits, and observe before adding replicas. Stateless gateways can scale horizontally on CPU, throughput, or queue pressure. If using tail sampling, ensure spans of the same trace hit the same collector instance via appropriate routing/load-balancing strategies; naive random scaling breaks trace completeness in tail samplers.

Persistent queues and file storage require per-replica volumes unless the implementation explicitly supports sharing. Never mount one queue directory into multiple pods expecting safe horizontal scaling.

## 15. High Availability and Rollouts

Collector gateways usually run multiple replicas behind a Kubernetes Service or load balancer. To minimize disruption:

- Configure appropriate readiness/liveness probes.
- Use PodDisruptionBudgets where minimum replica counts must be preserved.
- Configure graceful termination and shutdown windows long enough to flush.
- Use rolling updates with appropriate `maxUnavailable`.
- Maintain spare capacity so remaining replicas absorb load if one drops.
- Test queues and retries during backend outages.
- For tail sampling or stateful routing, keep same-trace spans routed to the same collector.

HA alone does not guarantee zero telemetry loss. If applications target a single gateway endpoint and all replicas become unavailable, SDK/agent queues are bounded and will drop data. Define acceptable loss budgets and test outage scenarios.

## 16. Managing Configuration Changes and Safe Rollouts

A bad config change can stop Collector from starting, block OTLP ingestion, drop telemetry, or export to the wrong backend. Deployment workflow should include:

1. Reviewing diffs of configs and per-environment values.
2. Checking component availability in the target Collector distribution.
3. Validating configs with the exact binary/version to be deployed.
4. Running integration tests with sample OTLP traces, metrics, and logs.
5. Deploying a canary or single replica first when topology permits.
6. Checking health, accepted/refused telemetry, exporter failures, and backend ingestion.
7. Expanding rollout once metrics stabilize.
8. Rolling back image/config revisions if errors breach thresholds.

Some distributions include a config validation command, for example:

~~~bash
otelcol validate --config=file:/etc/otelcol/config.yaml
~~~

Binary names and syntax vary across Collector Core, Contrib, and custom distributions. Run validation with the exact binary pinned in deployment; do not treat validation from a different version as proof for production images.

## 17. Detecting Configuration Drift

Config drift occurs when running configs diverge from reviewed configs in version control. Common causes include:

- Manual live edits to ConfigMaps.
- Deploying a different image tag than declared in manifests.
- Changing secret references outside release tracking.
- Divergent Helm values between CI pipelines and manual commands.
- Starting Collector pointing at an unintended config file path.

To reduce drift:

- Store manifests and values in Git.
- Pin image and chart versions.
- Attach config revisions/checksums to deployments.
- Use GitOps or audited CI/CD pipelines.
- Inspect actual process commands/args.
- Record deployed config revisions with release metadata.

Never store plaintext secrets in repositories merely to compare configs. Compare secret references, version IDs, or safe checksums instead of secret values.

## 18. Testing Environment Isolation

Tests should prove data never crosses into the wrong environment:

1. Emit a span with Resource environment `development` from a dev workload.
2. Emit a span with Resource environment `staging` from a staging workload.
3. Emit a span from a production workload using production credentials.
4. Confirm each workload connects to its intended Collector endpoint.
5. Confirm Collector exports to the intended backend tenant/project.
6. Attempt using staging credentials against the production endpoint and confirm rejection.
7. Test a client claiming a different environment than its authenticated identity and verify gateway policy enforcement.
8. Confirm dashboards and retention never mix data across environments.
9. Verify tokens/certificates never appear in logs or telemetry.
10. Test config rollout/rollback and confirm uninterrupted telemetry ingestion.

Do not rely solely on Resource attributes in backends to prove isolation. Verify actual endpoints, identities, authentication policies, and backend tenants.

## 19. Common Deployment Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Staging telemetry appears in production | Wrong endpoint or credentials used | Separate endpoints, secrets, and backend tenants |
| All telemetry shows `production` environment | Hard-coded Resource attribute in shared config | Parameterize environment per deployment or verify metadata |
| Collector fails to start | Missing env variable, wrong component, or invalid schema | Validate with the exact binary/version |
| ConfigMap updated but pod ignores change | File mount not reloaded or process lacks hot reload | Trigger rollout/checksum or use a supported reload mechanism |
| New token fails to take effect | Exporter holds old credentials | Check reload support; perform controlled rollout |
| Gateway overloaded after scale-down | Insufficient spare headroom | Increase capacity headroom and test disruptions |
| Tail sampling misses spans | Same trace scattered across multiple collectors | Use Trace ID-based load balancing/routing |
| Queue lost after pod replacement | Queue stored on ephemeral filesystem | Mount a suitable persistent volume |
| Dashboards mix environments | Unclear backend tenant/index or Resource filters | Separate tenants/projects and check identity |
| Production config differs from Git | Manual edits or wrong values deployed | Restore from reviewed revision and enable drift detection |

## 20. Per-Environment Collector Deployment Workflow

1. Choose agent, sidecar, or gateway topology per traffic and isolation needs.
2. Decide between per-environment Collector deployments or a shared gateway with authenticated identity/routing.
3. Keep pipeline structure shared; parameterize endpoints, environments, replicas, and resource limits per environment.
4. Store non-sensitive configs in Git/ConfigMaps; store tokens and private keys in a secret manager.
5. Set consistent Resource identities for service, instance, and deployment environment.
6. Separate OTLP endpoints, credentials, backend tenants, and network policies.
7. Pin Collector distribution/image versions and config revisions.
8. Validate configs using the exact binary being deployed.
9. Test traces, metrics, logs, authentication, and isolation before rollout.
10. Deploy via canary/rolling update while watching health, queues, exporter failures, and backend ingestion.
11. Keep rollback paths ready for images, configs, and values.
12. Periodically audit config drift, secret rotation, and capacity.

Within **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, deploying Collectors per environment requires coordinating topology, endpoints, identity, credentials, backend tenants, and resources. Base configs keep pipelines consistent; per-environment values and secrets govern where data goes and who may send. When deployments are versioned, isolation-tested, canary-rolled, and rollback-ready, telemetry from Java/Spring Boot reaches the right systems while remaining scalable and straightforward to operate.
