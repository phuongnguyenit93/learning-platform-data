# Metrics Endpoints

A metrics endpoint is an access point used by an application, exporter, or agent to publish operational metrics to a monitoring system. Under the common pull model, Prometheus or a collector periodically sends HTTP requests to an endpoint such as `/metrics`, reads the samples, and ingests them into a storage backend. Some platforms also receive metrics via an OTLP receiver, a remote-write receiver, or a Pushgateway; these receiving endpoints have different access directions and risks from scraped endpoints.

Metrics endpoints are often viewed as read-only and low-sensitivity interfaces. However, metrics data can disclose service names, versions, topology, dependency states, API paths, tenants, error categories, traffic volumes, and incident timings. An unprotected endpoint can also be scraped without authorization, used for reconnaissance, impose load on the application, or have cardinality abused to spike memory usage and costs in the monitoring system.

In managing the admin and operations attack surface, metrics endpoints must be inventoried as distinct operational entry points. It is necessary to identify which endpoints export data, which endpoints ingest telemetry, who is allowed to scrape or push, which networks are permitted access, which metrics and labels are published, how credentials are managed, and who holds permissions to alter scrape targets or pipelines. Metrics endpoints must remain capable of serving monitoring needs without becoming a public channel leaking internal details or an unbounded resource consumption path.

This lesson explains how to classify metrics endpoints, protect scrape and ingestion paths, design authentication/authorization, TLS/mTLS and network segmentation, reduce information leakage through metrics/labels, control cardinality and scrape load, secure Prometheus/OTel/Kubernetes discovery, monitor changes, and test within approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of metrics endpoints in observability and the admin/operations attack surface.
- Distinguish scrape endpoints, metrics ingestion endpoints, remote-write receivers, and query/admin APIs.
- Inventory targets, listeners, paths, ports, callers, protocols, and data flows.
- Restrict network exposure and allow only authorized monitoring identities to scrape.
- Protect endpoints using TLS, mTLS, authentication proxies, or workload identities.
- Identify sensitive information in metric names, labels, `HELP` text, and exemplars.
- Reduce unbounded cardinality and prevent metric abuse from exhausting resources.
- Protect service discovery, scrape configuration, and Kubernetes monitoring resources.
- Control remote write, Pushgateway, OTLP receivers, and exporters.
- Design logging, auditing, alerting, and controlled tests for metrics pipelines.

## 1. Metrics endpoints in observability architecture

Metrics endpoints typically provide numerical time-series data, such as request counts, error counts, latency histograms, queue depth, connection pool usage, CPU, memory, and dependency status. The monitoring system scrapes endpoints at intervals and stores samples for querying, dashboards, and alerts.

Reference pull flow:

~~~mermaid
flowchart LR
    A[Application / Exporter] -->|HTTP /metrics| P[Prometheus scraper]
    P --> TS[(Time-series storage)]
    TS --> Q[Query API / Dashboard]
    TS --> R[Alert rules]
    R --> N[Alert manager]
    D[Service discovery] --> P
    C[Scrape configuration and credentials] --> P
    P --> O[Scrape logs and telemetry]
~~~

In a push or OTLP model, the data direction changes:

~~~mermaid
flowchart LR
    W[Workload / Agent] -->|OTLP metrics or remote write| I[Collector / Receiver]
    I --> V[Validation and processing]
    V --> S[(Metrics backend)]
    G[Identity and network policy] --> I
    A[Audit and monitoring] <-->|Events| I
~~~

The exact type of endpoint being deployed must be identified. A metrics-exposing endpoint usually only needs to allow scrapers to read. A receiver ingesting metrics must authenticate producers and limit ingestion. A query API may allow querying all data; an admin API may alter runtime state or reload configuration. Do not merge these endpoints into the same trust boundary merely because they belong to the same monitoring system.

### 1.1. Common endpoint types

| Type | Examples | Security questions |
|---|---|---|
| Application metrics | `/metrics`, `/actuator/prometheus` | Who is allowed to read application metrics? |
| Host/container exporter | Node exporter, cAdvisor, custom exporters | Does the endpoint expose host/container details? |
| Database/broker exporter | Database, cache, queue exporters | How are credentials and metadata protected? |
| OTLP receiver | HTTP/gRPC receiver | Which workloads are allowed to send telemetry? |
| Remote-write receiver | Prometheus-compatible ingestion | Who is allowed to ingest samples into the backend? |
| Pushgateway | Metrics for batch/short-lived jobs | Who can write, read, or delete grouping keys? |
| Query API/UI | Prometheus-compatible query endpoint | Who is allowed to query data and metadata? |
| Admin/config endpoint | Reload, status, debug, runtime config | Is it exposed on the same listener as metrics? |

### 1.2. Metrics are not authorization proof

Metrics describe observed activity; they do not verify a caller's identity and do not replace audit logs. Do not rely on a metric like `auth_success_total` as sole proof that an operation was authorized; data can be missing, delayed, inaccurate, or spoofed along the ingestion path. Security decisions must rely on authentication, authorization, and audit events from trusted sources.

## 2. Metrics attack surface and exposed data

Metrics endpoints can reveal more information than expected even though responses contain only numbers.

Information that can be disclosed includes:

- Service names, components, namespaces, pods, nodes, or cloud resources.
- Versions of applications, libraries, databases, runtimes, and exporters.
- Hostnames, private IPs, ports, cluster names, or regions.
- Routes, methods, queues, topics, database/schema names, or dependency names.
- User/tenant counts, tenant identifiers, or account references.
- Error names, exception categories, and system states.
- Request volumes, traffic patterns, peak hours, and deployment schedules.
- Feature flags, job names, background tasks, and internal states.
- Trace IDs or correlation data in exemplars if misconfigured.

Some metrics can help attackers choose attack timing, identify technologies in use, or infer which systems are experiencing incidents. Therefore, metric names, label keys/values, `HELP` text, and exemplars must all be evaluated, not just numeric values.

### 2.1. Data classification

| Data | Examples | Handling approach |
|---|---|---|
| Operational aggregates | Request counts, latency buckets | Generally suitable for internal monitoring |
| Infrastructure metadata | Pod names, nodes, regions | Restrict audience and retention |
| Application internals | Dependency names, feature states | Assess disclosure impact |
| Identity/tenant data | User IDs, emails, tenant IDs | Do not place in standard labels |
| Secrets | Tokens, passwords, API keys | Strictly never export |
| High-cardinality identifiers | Request IDs, session IDs, raw URLs | Remove or aggregate |
| Exemplars | Trace IDs, correlation references | Apply corresponding access control and retention |

### 2.2. Do not put secrets into metrics

Do not create metrics or labels containing passwords, tokens, connection strings, signed URLs, private keys, cookies, or secret references that could be used for access. Do not place raw payloads, SQL statements, or verbatim exception messages into labels. If debugging is required, use logs/traces with appropriate access controls and masking.

## 3. Inventorying metrics endpoints

An inventory must link endpoints with workloads, scrapers, backends, and administrative permissions.

Fields to record:

| Group | Information |
|---|---|
| Asset | Service, exporter, collector, environment, owner |
| Endpoint | Scheme, hostname, interface, port, path, protocol |
| Direction | Scrape/pull, push, OTLP receive, remote write |
| Caller | Prometheus, agent, collector, monitoring account |
| Identity | Service account, workload identity, client certificate |
| Authentication | mTLS, bearer token, basic auth, auth proxy |
| Network | Namespace, subnet, security group, firewall, NetworkPolicy |
| Data | Metric families, labels, `HELP` text, exemplars |
| Limits | Scrape interval, timeout, response size, sample/cardinality limits |
| Ingestion | Receiver, tenant mapping, write permissions, quotas |
| Lifecycle | Config owner, certificate expiry, retention, version |
| Operations | Audit, metrics, alerts, change reference, last review |

Do not store tokens or private keys in the inventory. Use secret references, principal IDs, certificate fingerprints, or key identifiers.

### 3.1. Discovering out-of-inventory endpoints

Metrics endpoints may be enabled automatically by frameworks, exporters, sidecars, Helm charts, operators, or Pod annotations. An endpoint can exist on a separate port even if not listed in an API catalog.

Reconcile sources:

- Application configurations and framework management settings.
- Container images, startup arguments, and exposed ports.
- Kubernetes Services, Pods, EndpointSlices, and monitoring CRDs.
- Prometheus scrape configurations and service discovery.
- OpenTelemetry Collector receiver/exporter configurations.
- Cloud monitoring agents and exporter registries.
- Firewalls, security groups, load balancers, and DNS.
- Network flow logs, access logs, and audit trails.

Do not assume an endpoint absent from dashboards is disabled. Inspect actual listeners and workload configurations within authorized scope.

## 4. Network exposure and scrape direction

In the pull model, Prometheus or a collector initiates connections to metrics targets. Consequently, targets must be protected from callers outside the scraper list, and scraper egress must be restricted to registered targets.

### 4.1. Restricting listeners

- Bind metrics listeners to private interfaces or management networks where the application supports it.
- Do not expose `/metrics` via public ingress merely for monitoring convenience.
- Separate metrics ports from public application listeners where architecturally appropriate.
- Open ports only from authorized scraper subnets or workload identities.
- Review NodePort, LoadBalancer, Ingress, and Gateway routes.
- Do not expose management/debug endpoints on the same port if unnecessary.
- Check container port and host port mappings.
- Verify listeners do not bind to `0.0.0.0` unexpectedly.

Binding to localhost is only suitable when the scraper runs on the same host/pod or via a specifically designed proxy/sidecar. If the scraper is remote, use explicit private paths and access controls instead of opening listeners broadly.

### 4.2. Ingress and egress

For targets, ingress should permit only legitimate scrapers. For scrapers, egress should only reach targets in the inventory. This reduces the risk of Prometheus being abused to reach unrelated internal addresses via service discovery or misconfigured scrape jobs.

Review:

- Security group/firewall sources and destinations.
- Kubernetes NetworkPolicy ingress/egress.
- VPC/VNet routes, peering, and private endpoints.
- DNS resolvers and permitted hostnames.
- Service mesh authorization and mTLS.
- Proxies and NAT paths.
- Network policies for collectors/agents.
- Unintended public IPs and external load balancers.

A private network does not authenticate the scraper on its own. A compromised internal workload can still read endpoints without appropriate identity or network policies.

## 5. Authentication and authorization

If metrics endpoints contain internal metadata or sensitive data, callers must be verified. Some exporters do not support authentication natively; a reverse proxy or service mesh can be placed in front of the endpoint, provided direct access paths to the exporter are blocked.

### 5.1. Available mechanisms

- mTLS between scraper and target.
- Workload identities or short-lived tokens.
- Authentication proxies/reverse proxies.
- Basic authentication over TLS when required by the platform and secrets are managed.
- Cloud IAM or signed requests for managed endpoints.
- Network allowlists combined with minimal responses in environments matching the threat model.

Do not rely on `User-Agent` or client-supplied source headers to authenticate Prometheus. Do not share a single admin credential across all scrapers.

### 5.2. Read-only authorization

Metrics targets generally only need to permit `GET`/`HEAD` on the defined path. Do not allow callers to access reload, debug, config, profiling, or admin endpoints simply because they reside on the same server.

If using an auth proxy:

- Only the proxy is allowed to connect directly to the backend listener.
- The proxy authenticates callers and enforces route/method allowlists.
- The backend is not public and cannot be bypassed.
- Client-sent identity headers are stripped before the proxy creates internal context.
- The proxy logs principal, path, status, and request ID without logging credentials.

### 5.3. Scrape credentials

Scraper credentials must be:

- Isolated per environment or monitoring domain.
- Scoped strictly to reading metrics endpoints.
- Stored in a secret manager or controlled secret store.
- Never hardcoded in images, public manifests, URLs, or logs.
- Rotated and revocable.
- Assigned an owner with access audited.
- Never reused for remote-write or admin APIs.

## 6. TLS and mTLS

Metrics can disclose internal metadata, so traffic between scrapers and targets should be protected according to the threat model.

### 6.1. TLS

- Use HTTPS for endpoints carrying internal data or crossing network boundaries.
- Verify certificate chains and hostnames.
- Use managed CAs and monitor certificate expirations.
- Never disable certificate verification to work around scrape errors.
- Configure protocols/ciphers per platform baseline.
- Identify TLS termination points and plaintext hops.
- Check whether proxies verify upstream certificates.

### 6.2. Mutual TLS

mTLS verifies scraper or workload identity at the connection layer. Manage trust stores, SAN mappings, issuance, renewal, rotation, revocation, and auditing. A valid certificate still requires authorization to the specific endpoint; do not grant access to the entire monitoring network based solely on an overly broad CA.

### 6.3. TLS in scrape configuration

A Prometheus configuration can reference managed certificate/key files and set `insecure_skip_verify: false`. The example below illustrates structure only; paths and secrets must be deployed using the environment's security mechanisms:

~~~yaml
scrape_configs:
  - job_name: application-metrics
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - app-metrics.internal.example:9443
    tls_config:
      ca_file: /etc/prometheus/mtls/ca.crt
      cert_file: /etc/prometheus/mtls/client.crt
      key_file: /etc/prometheus/mtls/client.key
      insecure_skip_verify: false
~~~

Never commit private keys to repositories or bake them into images. If using service discovery, verify discovered target hostnames match certificate SANs.

## 7. Metric name, label, and exemplar hygiene

Prometheus-style metrics typically consist of metric names, labels, and sample values. Labels help group data but can create very high cardinality or leak data.

### 7.1. Safe labels

Use labels with bounded value sets and operational meaning, such as:

- `method` with standard HTTP methods.
- `status_class` such as `2xx`, `4xx`, `5xx`.
- `route` using route templates such as `/orders/{id}`.
- `region` or `environment` from an approved catalog.
- `result` with a bounded enum.
- `dependency` using registered service names.

### 7.2. Dangerous labels

Avoid labels containing:

- User IDs, emails, phone numbers, or tenant IDs.
- Session IDs, request IDs, or trace IDs unique to each request.
- Raw URL paths with dynamic IDs.
- Query strings or payloads.
- SQL queries, exception messages, or stack traces.
- Unbounded IP/client identifiers.
- User-supplied file paths or object keys.
- Tokens, secrets, or signed URLs.

Label values with many unique values create new time series. This can inflate memory, storage, CPU, and backend costs.

### 7.3. Cardinality control

- Estimate series counts per metric and label combination.
- Use route templates instead of raw paths.
- Aggregate by status class or operation type.
- Limit label value lengths and number of labels.
- Drop unnecessary labels via instrumentation or relabeling.
- Enforce metric cardinality budgets per service.
- Monitor new series, churn, and top cardinality contributors.
- Never use untrusted input directly as a label.

Relabeling at the scraper drops labels before storage, but the data is still generated at the target and responses still consume transport resources. Prefer fixing source instrumentation to avoid generating unnecessary cardinality.

### 7.4. Exemplars

Exemplars can link samples with trace IDs or correlation references. Do not include tokens, user identifiers, or sensitive info in exemplars. Control access to trace backends and verify exemplar retention/propagation.

## 8. Scrape abuse and resource exhaustion

Metrics endpoints can perform significant work generating histograms, collecting runtime stats, querying dependencies, or aggregating exporter metrics. Scraping too frequently or returning oversized responses can spike CPU, memory, and network load.

Controls:

- Set scrape intervals appropriate to needs and target capacity.
- Set scrape timeouts shorter than intervals and aligned with actual latency.
- Limit response sizes, sample counts, and labels to scraper capacity.
- Do not run heavy database queries on every scrape.
- Cache or precompute metrics where reasonable.
- Limit concurrent scrapes.
- Monitor scrape durations, scrape errors, and response sizes.
- Rate limit callers if supported by the platform without breaking scrape cadence.
- Protect exporters from request floods.
- Separate resource-intensive metric collection from business request paths.

### 8.1. Scrape timeouts and intervals

Timeouts that are too short cause false failures; timeouts that are too long can hold connections and workers open. Overly frequent intervals increase target load and time-series ingestion. Measure p95/p99 scrape duration, target count, and sample volume before setting values.

### 8.2. Sample and label limits

Prometheus and other scrapers may support limits on sample counts, label counts, label name/value lengths, or response sizes depending on version. These limits must be configured and tested; they do not replace controlling cardinality at the source. When limits are exceeded, scrapes may be rejected or samples dropped depending on version semantics, so monitor scrape errors and dropped samples.

### 8.3. Exporter cost

Database, broker, cloud API, or hardware exporters may call dependencies on every scrape. Use timeouts, caching, concurrency limits, and read-only permissions. Never grant exporters admin privileges solely to collect metrics. If an exporter is accessed without authorization, restrict network egress and credentials to prevent it from becoming a pivot to other systems.

## 9. Service discovery and target integrity

Prometheus can discover targets via static configs, DNS, Kubernetes APIs, cloud APIs, file service discovery, or service registries. Discovery dictates where the scraper sends requests; misconfiguration can turn the scraper into a client hitting unintended endpoints.

### 9.1. Target allowlists

- Use only managed discovery sources.
- Restrict namespaces, accounts, projects, regions, and resource types.
- Enforce target relabeling allowlists for approved labels/ports/paths.
- Block invalid schemes/paths/ports.
- Never allow user input to directly create scrape targets.
- Restrict scraper egress.
- Audit changes to discovery configs and target labels.
- Monitor newly added or unexpectedly disappearing targets.

### 9.2. SSRF and scrape target injection

If an attacker can create resources or labels that become scraped targets, Prometheus/collectors can be induced to send requests to unintended addresses. Risk increases when scrapers have broad network access to control planes, metadata services, or management interfaces.

Measures:

- Restrict permissions to create `ServiceMonitor`/`PodMonitor` or discovery objects.
- Scrape only permitted namespaces/labels.
- Validate target addresses and ports.
- Do not allow relabel configs to turn untrusted labels into arbitrary URLs.
- Restrict egress to approved target network ranges.
- Never run scrapers with broader network privileges than needed.
- Monitor targets added from unfamiliar sources.

Service discovery is a control surface. Permissions to alter targets must be protected similarly to permissions to modify firewall rules or proxy routes.

## 10. Kubernetes monitoring resources and RBAC

In Kubernetes, metrics can be exposed via Pod ports, Services, annotations, or monitoring operator custom resources. Resources such as `ServiceMonitor` and `PodMonitor` can control which targets Prometheus scrapes depending on operator configuration.

Review:

- Service/Pod labels used for discovery.
- Annotations capable of triggering scrapes.
- `ServiceMonitor`/`PodMonitor` selectors and namespace selectors.
- Which monitoring CRDs the Prometheus resource selects.
- RBAC for the operator and Prometheus service account.
- Permissions to create/edit monitoring CRDs.
- NetworkPolicies for scrapers and targets.
- Secrets containing scrape credentials and TLS material.
- Whether ports/paths are permitted by policy.
- Config reloads and generated scrape configs.

### 10.1. Permissions to create monitoring resources

A user without permission to edit Prometheus configs might still create a `ServiceMonitor` instructing the scraper to hit a new endpoint if namespace selectors permit it. This can cause SSRF, scraping of sensitive endpoints, or target/cardinality inflation.

Restrict create/update/delete on monitoring CRDs by namespace and role. Use admission policies to constrain namespaces, labels, ports, paths, schemes, and authentication references.

### 10.2. Prometheus service account

The Prometheus service account typically needs list/watch permissions on certain resources for service discovery. Never grant `cluster-admin` out of habit. Grant read permissions only on necessary resources and namespaces. Also review permissions for the operator, config reloader, and sidecars.

### 10.3. Illustrative NetworkPolicy

Example policy allowing only Pods labeled `app: prometheus` in namespace `monitoring` to scrape port `9443` of the metrics target:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-scrape
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9443
~~~

This example assumes a CNI supporting `NetworkPolicy` and relies on the actual namespace/Pod labels. If Prometheus runs via a sidecar, node agent, or service mesh, source identities may differ; test actual enforcement rather than copying templates verbatim.

## 11. Prometheus endpoints and interfaces to separate

A Prometheus server has multiple distinct interfaces. The `/metrics` target endpoint, Prometheus web/query API, lifecycle/admin endpoints, federation endpoint, and remote-write receiver have different risk profiles.

### 11.1. Target metrics endpoint

Application/exporter endpoints should generally return only selected metrics. Do not expose profiling, `pprof`, heap dumps, debug configs, or environment dumps on the same listener without justification and separate access controls.

### 11.2. Prometheus web/query API

The query API can allow reading all time series, label values, target metadata, and operational details. If data is partitioned by tenant or environment, the query API needs appropriate authorization. Dashboard login does not protect API endpoints if APIs can be called directly.

### 11.3. Admin and lifecycle endpoints

Endpoints such as reload, shutdown, or runtime configuration can alter behavior or stop the service. Never expose them to public networks. If enabled, restrict them to management networks and approved administrative identities.

### 11.4. Federation

Federation allows one Prometheus instance to scrape metrics from another. Restrict metric selectors, source identities, endpoints, and data scope. Do not expose all metrics merely because an upper monitoring tier needs a few aggregates.

## 12. Remote write, OTLP receivers, and ingestion endpoints

Telemetry ingestion endpoints have a different threat model from scrape targets. They receive data from clients and can consume storage, CPU, network, and quotas.

### 12.1. Remote-write receivers

- Authenticate writers with dedicated identities.
- Authorize by tenant/project or destination.
- Use TLS and mTLS where appropriate.
- Limit ingestion rates, sample rates, and request sizes.
- Validate tenant mappings and label policies.
- Block tenant spoofing via unverified headers.
- Monitor rejected samples, rate limits, and storage growth.
- Do not expose receivers publicly unless required.

### 12.2. OTLP receivers

OTLP can ingest metrics via HTTP or gRPC. Restrict receiver endpoints, authenticate workloads, enforce TLS, limit payload/batch sizes, and control processor/exporter pipelines. Do not allow receivers to forward telemetry to arbitrary caller-specified endpoints.

### 12.3. Pushgateway

Pushgateway is typically used for batch jobs or short-lived workloads needing to push metrics. It does not replace general pull monitoring and has its own grouping key/lifecycle semantics.

Controls:

- Allow only authorized jobs to push.
- Restrict grouping keys and metric names.
- Prevent callers from deleting other workloads' groups.
- Use TLS/auth proxies and private networks.
- Maintain a process to clean up stale metrics.
- Avoid putting unbounded tenant/user IDs into grouping keys.
- Audit `PUT`/`POST`/`DELETE` requests and administrative actions.

Push endpoints can be abused to overwrite or delete metrics if permissions are not separated by job/group.

## 13. Metrics exporters and dependency credentials

Exporters may connect to databases, caches, message brokers, cloud APIs, or operating systems to collect metrics. They are workloads holding credentials and network permissions.

Principles:

- Use dedicated read-only identities.
- Grant permissions only to read necessary system/catalog metrics.
- Never use database/broker admin accounts.
- Store credentials in a secret manager.
- Restrict egress to approved dependencies.
- Never return connection strings or sensitive usernames in metrics.
- Configure timeouts and caching to avoid heavy queries.
- Pin and update exporter versions.
- Control enabled plugins/modules.
- Audit config and credential changes.

If an exporter calls cloud APIs, use workload identities with minimal IAM scope. Do not assign account-wide list/read permissions if only a subset of resources is needed.

## 14. Queries, dashboards, and multi-tenant metrics

Metrics backends may hold data from multiple teams, projects, or tenants. Separating dashboards does not create isolation if the query API still allows querying any series.

Requirements:

- Authenticate users and service accounts at the query layer.
- Partition tenants/projects using backend-supported isolation mechanisms.
- Enforce authorization at the query API, not only in the UI.
- Verify whether tenant labels can be spoofed.
- Limit query ranges, concurrency, and result sizes.
- Control federation and remote read.
- Separate sensitive data from shared metrics stores where necessary.
- Audit query access and exports.
- Enforce retention according to data classification.

Do not use a producer-declared `tenant` label as a security boundary if the ingestion layer does not verify the mapping between principal and tenant.

## 15. Cardinality, label injection, and cost abuse

Attackers can inflate cardinality if endpoints generate labels from untrusted input or writers can submit arbitrary labels. A flood of new series can spike memory, index size, compaction, query latency, and storage costs.

Example of dangerous labels:

~~~text
http_requests_total{user_id="u-unique-1",path="/orders/100001"} 1
http_requests_total{user_id="u-unique-2",path="/orders/100002"} 1
~~~

Better aggregated example:

~~~text
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1
~~~

Additional controls:

- Cardinality budgets per service and metric family.
- Limit label counts and label lengths.
- Drop unnecessary labels in instrumentation.
- Reject or normalize untrusted label values.
- Ingestion quotas per principal/tenant.
- Alert on sudden spikes in series creation rate.
- Track top metric/label contributors.
- Control exemplars and histogram bucket counts.
- Prevent clients from creating arbitrary metric names without a contract.

Do not monitor only total series count. Track churn, new series, active series per tenant, and memory/ingestion costs.

## 16. Caching, content types, and response handling

Metrics endpoints typically return text exposition or OpenMetrics format. Parsers and scrapers rely on content types, formatting, and response bodies.

Requirements:

- Return the proper content type for the exposition format.
- Limit response body size and generation time.
- Prevent proxies from caching incorrect responses across multiple instances.
- Use `Cache-Control: no-store` when responses must not be cached.
- Never redirect to URLs supplied by requests.
- Reject unnecessary HTTP methods.
- Do not allow query parameters to alter exporter targets arbitrarily.
- Handle encoding and malformed requests consistently.
- Keep endpoints read-only with no side effects.

If internal caching exists, define TTLs and how samples bind to instances/targets. Never let a proxy serve Pod A's metrics when the scraper is probing Pod B.

## 17. Scrape configuration and secret management

Scrape configs define targets, paths, intervals, timeouts, labels, auth, and TLS. This is a control surface capable of altering network reachability and data collection.

Requirements:

- Manage configurations via version control/IaC.
- Review targets, schemes, ports, paths, and relabeling.
- Restrict who can add scrape jobs or modify credentials.
- Never commit secrets directly to repositories.
- Use secret files/references with minimal read permissions.
- Protect config reload endpoints.
- Audit deployments and config changes.
- Maintain rollback and drift detection.
- Verify generated configs after operator reconciliation.

A relabeling change can leak labels or redirect targets. A new target can cause Prometheus to send requests to out-of-scope addresses. Review scrape configs with the rigor of firewall/proxy route changes.

## 18. Observability pipelines and data retention

Metrics may be stored in Prometheus, Thanos, Cortex/Mimir, VictoriaMetrics, cloud monitoring, or equivalent platforms. Data can be replicated, federated, remote-written, or exported to a data lake.

Inventory:

- Scrapers and collectors.
- Remote-write endpoints and receivers.
- Long-term storage and object storage.
- Query gateways and federation.
- Dashboards, alerting, and notifications.
- Backups/snapshots and retention.
- Tenant/project mappings.
- KMS keys and encryption policies.
- Access control and auditing.
- Cross-region data movement.

Metrics containing operational metadata may need long retention, but should not be kept indefinitely. Set retention by purpose, compliance, and investigative need. Define deletion propagation across replicas, backups, and exports.

## 19. Kubernetes workloads and application frameworks

Frameworks may enable management endpoints automatically. For example, Spring Boot Actuator, ASP.NET metrics middleware, Go Prometheus handlers, or exporter sidecars can expose different ports/paths.

Review:

- Are management endpoints enabled outside intended environments?
- Are only necessary endpoints exposed; are `env`/`config`/`heapdump`/`threaddump` disabled if unused?
- Does the management port have a public ingress or separate Service?
- Does the auth policy apply to the metrics path?
- Does the framework return build/version/config metadata?
- Does middleware enforce rate limits or network policies?
- Are health and metrics endpoints mistakenly merged into the same trust boundary?
- Do exporter sidecars share network namespaces and ports?

Do not assume a framework's management port serves only metrics. Many frameworks can expose `health`, `info`, `env`, `loggers`, `mappings`, or heap/thread dumps on the same management server.

## 20. Logging, auditing, and monitoring of metrics endpoints themselves

Monitor both endpoints and pipelines to detect anomalous scrapes and exposure changes.

Record:

- Scrape request source/principal.
- Target, path, status code, and latency.
- Response size and sample count.
- Authentication/authorization failures.
- TLS handshake/certificate failures.
- Scrape interval and concurrency.
- Target discovery/add/remove events.
- Changes to configs, relabeling, `ServiceMonitor`/`PodMonitor`.
- Remote-write/OTLP ingestion rates and rejected samples.
- Pushgateway write/delete events.
- Query/API access and export events.
- Admin/reload/role changes.

Do not log bearer tokens, basic auth secrets, private keys, or full metric responses if they could contain sensitive data. Use structured logs, masking, retention, and access controls.

### 20.1. Useful metrics

| Metric | Purpose |
|---|---|
| Scrape success/failure | Monitor target availability |
| Scrape duration | Detect slow or overloaded endpoints |
| Scrape response size | Detect anomalous response growth |
| Samples per scrape | Track sample volume |
| Active time series | Monitor cardinality and storage pressure |
| New series/churn rate | Detect label injection or instrumentation changes |
| Target count | Detect discovery drift |
| Unauthorized scrape attempts | Detect callers outside the allowlist |
| TLS/auth failures | Monitor trust and credential errors |
| Remote-write ingest rate | Detect push abuse or load spikes |
| Rejected samples | Track quota/validation issues |
| Queue/backlog in collector | Monitor telemetry pipeline health |
| Query latency/concurrency | Detect query abuse |
| Config drift | Detect out-of-baseline scrape/target changes |

Set baselines by workload, scrape interval, and release cadence. Alerts should distinguish target errors, auth errors, parser errors, quota violations, and cardinality growth.

## 21. Example: metrics endpoint for a Kubernetes application

An `orders-api` running in namespace `commerce` serves metrics on a dedicated HTTPS port. Prometheus in namespace `monitoring` scrapes the endpoint per a `ServiceMonitor`. Only the Prometheus service account is granted access; the endpoint is not exposed via public Ingress.

| Component | Configuration | Controls |
|---|---|---|
| Application | `/metrics` on port `9443` | Minimal metrics, bounded labels |
| Service | Dedicated `ClusterIP` for metrics | No `NodePort`/`LoadBalancer` created |
| Prometheus | Scrapes over HTTPS | mTLS or approved identity |
| ServiceMonitor | Selects exact namespace/labels | RBAC limits create/edit |
| NetworkPolicy | Allows only Prometheus Pods to `9443` | CNI enforcement tested |
| Metrics backend | Stores samples per retention | Role-based query access |
| Audit | Logs target/config/access changes | Masks credentials and payloads |

Illustrative Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-metrics
  namespace: commerce
  labels:
    app.kubernetes.io/name: orders-api
    monitoring: enabled
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: https-metrics
      port: 9443
      targetPort: metrics
      protocol: TCP
~~~

Illustrative `ServiceMonitor` for Prometheus Operator; namespace selectors and TLS configuration must be adapted to the operator/version:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: monitoring
spec:
  namespaceSelector:
    matchNames:
      - commerce
  selector:
    matchLabels:
      monitoring: enabled
  endpoints:
    - port: https-metrics
      path: /metrics
      scheme: https
      interval: 30s
      scrapeTimeout: 10s
~~~

A `ServiceMonitor` only selects Services by label and describes scrape endpoints; it does not automatically enforce authentication or mTLS. Configure TLS/auth references according to the active CRD and operator, protect Secrets, and verify Prometheus actually scrapes the intended target without alternate direct access paths.

### 21.1. Sample metric

An aggregated metric might look like:

~~~text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1240
http_requests_total{method="POST",route="/orders",status_class="5xx"} 3
~~~

The example contains no user ID, tenant ID, raw URL, or request token. In multi-tenant systems, decide whether a tenant label is truly necessary; if so, use only approved identifiers with a cardinality budget, and never use it as an authorization mechanism.

## 22. Sample metrics endpoint control record

The following YAML illustrates an inventory record for an application's metrics endpoint. Values must be replaced with verified configurations.

~~~yaml
metrics_endpoint:
  id: orders-api-metrics
  owner: commerce-platform-team
  environment: production
  target:
    workload: orders-api
    namespace: commerce
    listener: private_https
    port: 9443
    path: /metrics
    protocol: prometheus_exposition
    direction: scrape_pull
  exposure:
    public_ingress: false
    allowed_scrapers:
      - prometheus-production
    network_policy: explicit_allow
    direct_nodeport: forbidden
  identity:
    authentication: workload_identity_or_mtls
    authorization: read_metrics_only
    credential_source: managed_secret
    rotation: required
  transport:
    tls: required
    certificate_validation: required
    mutual_tls: policy_defined
  data:
    classification: internal
    metric_allowlist: application_operational_metrics
    sensitive_labels: forbidden
    user_or_tenant_identifiers: forbidden_by_default
    exemplars: policy_defined
  limits:
    scrape_interval_seconds: 30
    scrape_timeout_seconds: 10
    response_size: policy_defined
    sample_limit: policy_defined
    label_cardinality_budget: policy_defined
  operations:
    service_discovery: approved_monitoring_resources
    config_as_code: required
    audit_target_changes: true
    audit_access: true
    log_credentials_or_full_payload: false
  review:
    last_verified: "2026-11-28"
    test_suite: metrics-endpoint-security
~~~

Fields such as `allowed_scrapers`, `metric_allowlist`, and `label_cardinality_budget` are reference control metadata, not standard Kubernetes Service or Prometheus fields. Map them to NetworkPolicies, RBAC, scrape configs, admission policies, and corresponding backend quotas.

## 23. Testing metrics endpoints within approved scope

Testing uses assigned workloads, scraper identities, targets, and synthetic data. Do not scrape out-of-scope production endpoints, flood metrics targets or ingestion receivers, or generate high cardinality on live backends.

### 23.1. Inventory and exposure

- List metrics endpoints, exporters, receivers, Pushgateways, and query/admin interfaces.
- Verify paths, ports, protocols, interfaces, and listeners.
- Check public Ingress, NodePort, LoadBalancer, and direct Pod/host paths.
- Verify only approved scrapers reach targets.
- Check that management/debug endpoints are not exposed on the same listener.
- Reconcile DNS, firewalls, NetworkPolicies, and cloud security groups.

### 23.2. Authentication and TLS

- Legitimate callers can scrape the endpoint.
- Callers without identities are rejected.
- Wrong/expired credentials are rejected.
- Certificates with wrong hostnames, expired, or untrusted are rejected.
- Verify backends cannot be bypassed via other network paths.
- Verify credentials do not appear in logs/config exports.
- Test rotation and revocation in a test environment.

### 23.3. Data exposure and label hygiene

- Inspect metric names, labels, `HELP` text, and exemplars.
- Verify absence of tokens, passwords, PII, or raw payloads.
- Verify raw URL paths are replaced with route templates.
- Verify user/request/session IDs are not used as labels.
- Assess cardinality of metric families and label combinations.
- Verify responses do not contain config dumps or stack traces.

### 23.4. Scrape and ingestion abuse

- Check intervals, timeouts, and concurrency within test limits.
- Verify response size/sample limits operate properly.
- Simulate slow exporters in a test environment.
- Verify new targets outside the allowlist are not scraped.
- Verify scraper egress cannot reach metadata/control plane endpoints.
- Verify remote-write/OTLP receivers authenticate writers and enforce quotas.
- Verify Pushgateway ACLs, grouping keys, and delete permissions.
- Verify cardinality spikes are detected and handled.

### 23.5. Kubernetes discovery and control plane

- Verify the Prometheus service account holds only necessary RBAC.
- Verify unauthorized roles cannot create/edit `ServiceMonitor` or `PodMonitor`.
- Verify namespace/label selectors do not pick up out-of-scope workloads.
- Check ConfigMap/Secret and config reloader permissions.
- Audit target/config changes and drift detection.
- Verify `NetworkPolicy` is actually enforced by the CNI.

### 23.6. Stopping criteria

Halt testing if a target belongs to an out-of-scope system, an endpoint discloses real secrets/data, scraping causes load above thresholds, target injection triggers requests to unauthorized addresses, or ingestion inflates cardinality/storage beyond plan. Record target ID, principal, path, timestamp, and outcome; do not record credentials or full payloads. Report to contacts per Rules of Engagement.

## 24. Common mistakes

**Exposing `/metrics` to the Internet because responses only contain numbers.** Metrics and labels can disclose topology, versions, and internal activity. Restrict to private networks and scraper identities.

**Assuming read-only endpoints carry no risk.** Endpoints can be used for reconnaissance, scrape abuse, and cardinality pressure. Apply access controls and resource limits.

**Sharing a listener for metrics, debug, and admin.** Scrape callers can reach other sensitive endpoints. Separate listeners/paths and authorization.

**Trusting source IP or `User-Agent` as authentication.** Headers and network locations do not verify principals. Use mTLS/workload identity or an auth proxy.

**Putting user IDs or raw paths into labels.** Cardinality spikes and personal data may leak. Use route templates and aggregates.

**Dropping high-cardinality labels only at the scraper.** Targets still generate and transmit large responses. Fix instrumentation at the source and set budgets.

**Scraping too frequently.** Endpoints or dependencies become overloaded. Set intervals, timeouts, and concurrency according to real capacity.

**Allowing unrestricted discovery.** Prometheus can be induced to hit unintended internal endpoints. Restrict namespaces, targets, and egress.

**Granting `cluster-admin` to Prometheus.** Service discovery only needs read access to specific resources. Use minimal RBAC.

**Leaving remote-write or OTLP receivers unprotected.** Attackers can spoof metrics, inflate costs, or skew dashboards. Authenticate writers, partition tenants, and enforce quotas.

**Leaving Pushgateway open to all workloads.** Callers can overwrite or delete other jobs' metrics. Enforce ACLs by identity and grouping key.

**Using metrics as audit logs.** Aggregated metrics do not preserve full actors, events, and evidence. Use dedicated audit logs.

**Trusting dashboard login to protect query APIs.** APIs can be called directly. Enforce authorization at the query backend/API.

**Not controlling metrics from third-party exporters.** Exporters can expose metadata or use overly broad credentials. Review versions, permissions, labels, and egress.

## 25. Metrics endpoint review process

A review cycle can follow this sequence:

1. Enumerate application metrics endpoints, exporters, OTLP receivers, remote-write receivers, Pushgateways, and query/admin interfaces.
2. Record owner, workload, listener, path, port, protocol, direction, and callers.
3. Classify public/private exposure and reconcile firewalls, DNS, Services, Ingress/Gateways, and NetworkPolicies.
4. Verify scraper/producer identity, authentication, authorization, TLS, and certificate lifecycles.
5. Review metric names, labels, `HELP` text, exemplars, and data classifications.
6. Assess cardinality, sample volumes, response sizes, scrape intervals, and timeouts.
7. Check service discovery, target allowlists, relabeling, and egress restrictions.
8. Review Kubernetes monitoring CRDs, namespace selectors, RBAC, and Secret access.
9. Check remote write, OTLP, Pushgateway, query APIs, and multi-tenant isolation.
10. Verify exporter credentials, downstream permissions, versions, and resource limits.
11. Check logging, auditing, metrics pipelines, retention, and config drift.
12. Execute controlled tests with assigned targets and identities.
13. Document findings, evidence, Owner, priority, and remediation deadlines.
14. Update the attack surface inventory whenever endpoints, scrapers, labels, ingestion paths, or exposures change.

Every metrics endpoint needs an owner, purpose, caller, network path, identity, protocol, metric scope, label policy, cardinality budget, scrape interval, response limit, and testing evidence. Every ingestion endpoint additionally needs writer identity, tenant mapping, quota, retention, and destination. When this information is maintained, organizations can identify who reads or writes telemetry, which data is exposed, and which changes may expand the attack surface.

## Conclusion

Metrics endpoints provide critical operational data but also represent interfaces capable of disclosing topology, versions, status, and internal activity. Securing endpoints requires distinguishing scrape targets from ingestion, query, and admin interfaces; restricting network paths and caller identities; using TLS/mTLS and read-only permissions; controlling metric names, labels, exemplars, and cardinality; securing service discovery, scrape configs, Kubernetes RBAC, remote write, OTLP, and Pushgateway; and monitoring scrape load, target drift, and access events. Metrics should reflect necessary aggregated data without containing secrets or personal identifiers. Maintaining an inventory alongside identity, network, data scope, and limits allows organizations to preserve observability while reducing reconnaissance, scrape abuse, and abnormal cardinality costs.
