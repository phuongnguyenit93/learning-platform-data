# Verifiable Changes to Protocols, Endpoints, or Backends

Switching OTLP gRPC to OTLP/HTTP, changing Collector endpoints, altering TLS/authentication, or migrating traces/metrics/logs to another backend can all affect telemetry even when business applications keep running normally. An endpoint change can prevent exporters from connecting; a protocol change can make clients send to the wrong port or use the wrong content type; a backend change can drop exemplars, handle histograms differently, ignore certain semantic attributes, or render log correlation differently. Relying solely on startup config validation risks discovering failures only after production data goes missing.

A telemetry infrastructure change must be governed like a contract change: know which components send and receive, which protocols and signals are supported, which endpoints/TLS/auth settings apply, what data must remain intact, how success is measured, and what triggers rollback. Verification must span the Java/Spring Boot application, OpenTelemetry SDK/Java agent, Collector, network, and target backend.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Governance and Upgrades chapter. It guides verifiable changes to protocols, endpoints, or backends; building inventories and compatibility matrices; checking OTLP gRPC/HTTP, TLS/authentication, signal support, and semantic conventions; executing controlled canary/dual-write rollouts; comparing data; and rolling back when telemetry quality degrades.

## 1. Telemetry Changes Are Contract Changes

A telemetry path typically comprises these components:

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK / Java agent"]
    B --> C["OTLP protocol + endpoint"]
    C --> D["Collector receiver"]
    D --> E["Processors / routing"]
    E --> F["Collector exporter"]
    F --> G["Backend ingest"]
    G --> H["Storage / query / dashboards"]
~~~

A change at any hop can affect the entire path:
- Client and receiver disagree on protocol or port.
- Endpoint DNS/TLS/auth becomes invalid.
- Collector distribution lacks a receiver/exporter component.
- Backend does not support a signal or data type.
- Resource/semantic attributes get renamed or dropped.
- Histogram temporality/bucket mappings shift.
- Logs lose correlation with traces.
- Retries/queues increase latency or cause duplicates during migration.

Therefore, before making changes, define both the current contract and the target contract for every signal.

### 1.1 Classifying Change Scope

| Change type | Example | Primary risks |
|---|---|---|
| Protocol | OTLP gRPC to OTLP/HTTP Protobuf | Port, encoding, path, proxy behavior |
| Application endpoint | App sends to a new Collector service | DNS, routing, network policy |
| Collector endpoint | Agent/sidecar sends to a gateway | TLS/auth, load balancing, capacity |
| Export destination | Collector sends to a new backend | Authentication, schema, ingest limits |
| Backend | Replacing trace/log/metrics platform | Data model, queries, retention, features |
| Security | Enabling TLS/mTLS or rotating tokens | Certificate trust, identity, rotation |
| Semantic data | Upgrading semantic conventions | Attribute names, schema, dashboards/queries |
| Signal topology | Splitting traces/metrics/logs across endpoints | Pipelines, routing, partial failures |

One change may touch multiple categories at once. The more variables modified in a single rollout, the harder it becomes to pinpoint the cause when failures occur. Break changes into small steps that are observable and reversible.

## 2. Inventorying the Current State Before Making Changes

Record the active running state before modifying anything. The inventory should capture:
- Java version, Spring Boot version, and runtime/container.
- OpenTelemetry Java agent or SDK version.
- Exporter implementation and dependency versions.
- OTLP protocol: gRPC or HTTP Protobuf.
- Per-signal endpoints or shared endpoint.
- TLS mode, CA, client certificates, and authentication.
- Collector distribution/version and component IDs.
- Relevant receivers/exporters, processors, connectors, and pipelines.
- Backend tenant/project/dataset and retention.
- Sampling, batching, queues, retries, and timeouts.
- Resource attributes and semantic conventions.
- Dashboards, alerts, queries, and downstream consumers.

Example inventory table:

| Component | Current state | Contract to verify |
|---|---|---|
| Java agent | Pinned version | Compatible with JDK/framework/logging |
| OTLP exporter | gRPC | Receiver supports OTLP gRPC |
| App endpoint | `otel-collector:4317` | DNS, routing, port, TLS |
| Collector | Contrib distribution | Includes OTLP receiver and backend exporter |
| Traces backend | Tenant A | Trace ID, span attributes, retention |
| Metrics backend | Tenant A | Temporality, histograms, exemplars |
| Logs backend | Tenant A | Resource, body, Trace ID/Span ID |
| Security | TLS + token | CA, hostname, credential rotation |

Do not treat repository configuration files as sole proof. Runtime environments, Helm values, secret stores, sidecar injection, or platform policies can override file values.

### 2.1 Capturing a Comparable Baseline

Before migration, collect a baseline over a representative interval:
- Export successes/failures and request durations.
- Spans/log records/metric data points received.
- Ingest bytes by signal.
- Dropped/refused records.
- Queue depth and retries.
- Active metric series.
- Resource attributes.
- Trace completeness and log correlation.
- Histogram buckets/temporality.
- Critical dashboards, alerts, and queries.

The baseline must span long enough to observe traffic patterns, peak hours, and batch workloads. Comparing only a few quiet minutes can miss periodic failures.

## 3. Specifying the OTLP Protocol Explicitly

OTLP supports gRPC and HTTP Protobuf transports. Client and receiver must agree on the protocol; never infer protocol solely from hostname or port.

| Protocol | Common default port | Characteristics |
|---|---:|---|
| OTLP/gRPC | 4317 | gRPC service, typically over HTTP/2 |
| OTLP/HTTP Protobuf | 4318 | HTTP POST with signal-specific paths |
| Custom endpoint | Per configuration | Must verify port, path, TLS, and proxy |

Default ports are common conventions, not guarantees of what an endpoint uses. Systems may place reverse proxies, gateways, or custom ports in front.

### 3.1 OTLP/gRPC

Java agent example:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Illustrative Collector receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

Verify:
- The gRPC port is open and routed to the right receiver.
- Proxies/load balancers support HTTP/2/gRPC.
- TLS scheme and certificates match.
- Client and receiver agree on authentication metadata.
- Message size and timeouts fit payloads.

### 3.2 OTLP/HTTP Protobuf

Java agent example:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Collector receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
~~~

OTLP/HTTP uses per-signal paths, typically:
- `/v1/traces`
- `/v1/metrics`
- `/v1/logs`

When configuring a shared endpoint, exporters typically append the corresponding path automatically. When configuring per-signal endpoints, check exporter/version semantics to avoid doubling or omitting paths.

### 3.3 Shared Endpoints vs. Per-Signal Endpoints

The Java agent supports both shared endpoints and signal-specific endpoints. Illustrative shared endpoint:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.invalid
~~~

Signal-specific endpoint for traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.invalid/v1/traces
~~~

Variable names and path-appending rules differ between shared and per-signal endpoints. Verify the specification/configuration reference for your exact Java agent/SDK version. Do not paste an HTTP endpoint containing a path into the shared variable while assuming the exporter won't append another path.

If traces, metrics, and logs route to separate gateways, document endpoints, protocols, TLS/auth, and owners per signal. Test each signal independently because one endpoint can succeed while another fails.

## 4. Switching Between gRPC and HTTP Protobuf

Protocol changes require checking client, proxy, Collector receiver, and network controls.

Checklist:
1. Confirm the client exporter supports the target protocol.
2. Confirm the Collector receiver has that protocol enabled.
3. Open and route the corresponding port.
4. Configure matching TLS schemes/certificates.
5. Update network policies/firewalls/service ports.
6. Verify proxies support HTTP/2/gRPC or HTTP POST appropriately.
7. Confirm compression/content types are supported.
8. Verify timeouts, retries, and message sizes.
9. Emit canaries for traces, metrics, and logs.
10. Compare accepted/sent counts and backend queries.

Do not change protocol simultaneously with upgrading the Java agent, Collector, and backend unless necessary. When multiple changes occur, split them into separate migrations to isolate faults easily.

### 4.1 Testing Protocols with Real Requests

Checking a Collector's health endpoint does not prove OTLP ingestion works. Send a valid trace, metric, and log through the real exporter. Health checks can report the receiver process running even while ports/protocols/auth are misconfigured.

Use a canary ID and verify:
- The exporter reports no protocol/connection errors.
- The Collector receiver accepts the records.
- Records enter the intended pipeline.
- The backend receives each signal.
- Trace/log/metric metadata remains intact per contract.

## 5. Changing Endpoints Without Data Disruption

Endpoints can change due to:
- Moving Collectors from sidecars to gateways.
- Changing Kubernetes Services/DNS.
- Swapping ingress/load balancers.
- Splitting endpoints by environment or tenant.
- Moving onto a private network.
- Migrating backends or regions.

An endpoint is valid only when DNS, routing, ports, TLS identity, authentication, and receivers all align.

### 5.1 DNS and Service Discovery

Check:
- Hostname resolves from the exact pod/VM running the application.
- TTLs and DNS caching when endpoints shift.
- Service selectors target the right Collector pods.
- Endpoint lists contain healthy instances.
- Network policies permit source-to-destination traffic.
- Failover does not route data into another tenant/environment.

Do not test DNS from a laptop and assume production pods resolve identically. Probe inside the exact network namespace or an equivalent runtime environment.

### 5.2 Endpoint Canary

You can roll out a new endpoint to a small subset of services/pods:
- A canary deployment sends telemetry to the new endpoint.
- The remainder stays on the old endpoint.
- Compare exporter errors, receiver acceptance, queues, and backend data.
- Ramp percentages once criteria pass.
- Keep the old endpoint available throughout the rollback window.

Canaries should avoid accidentally sending the same request's telemetry to both backends if the goal is solely an endpoint swap. If dual-writing for comparison, budget the cost and distinguish the two copies.

## 6. TLS, mTLS, and Authentication on Endpoint Changes

Moving from internal HTTP to HTTPS/mTLS changes trust and identity requirements.

Check:
- Certificate chain and CA trust.
- Hostname/SAN matches the endpoint.
- Certificate expiration and rotation.
- Client certificate/key when using mTLS.
- Authentication extensions/headers.
- Credentials scoped to the right tenant/project.
- Whether clock skew breaks certificates/tokens.
- Secret mounts/permissions inside containers.

HTTPS endpoint config example:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.invalid
~~~

Certificate/header configuration depends on the exporter and auth mechanism. Never embed tokens directly into source code or logs. Use a secret manager, mounted secrets, or platform credential mechanisms.

### 6.1 Verifying Authentication Separately from Connectivity

A successful TCP connection does not prove authentication succeeds. A successful TLS handshake does not prove a token has permission to ingest into the target tenant.

Test independently:
- Missing credentials.
- Wrong/expired credentials.
- Valid credentials lacking authorization.
- Valid, authorized credentials.
- Untrusted certificate.
- Expired certificate or hostname mismatch.
- Credential rotation while the application is running.

Results should distinguish network, TLS, authentication, and authorization failures. Never disable certificate validation or configure infinite retries just to make a migration appear "green".

## 7. Verifying Collector Distributions and Component Support

Collectors may be core, contrib, custom builds, or vendor distributions. A config valid in one distribution may fail in another because a component is not compiled in.

Before changing exporters/backends:
- Identify the distribution and version.
- Confirm receivers/exporters/processors/extensions are present.
- Verify component IDs and config schemas.
- Validate using the exact binary to be deployed.
- Run integration tests against the target endpoint.
- Note component deprecations/removals, if any.

Validation example:

~~~bash
otelcol-contrib validate --config=./collector.yaml
~~~

Substitute the actual binary for your environment. Validation checks config syntax and component registration; it does not prove the endpoint is reachable, credentials are valid, or the backend stores data cleanly.

### 7.1 New Collector Exporters

A new backend may require a dedicated exporter or a generic OTLP exporter. Check:
- Whether the exporter exists in the distribution.
- Endpoint syntax and TLS settings.
- Authentication extensions.
- Signal support.
- Retry/queue semantics.
- Resource mappings.
- Backend-specific limits.
- Metrics temporality/histogram mappings.
- Logs body/severity/trace context mappings.

Never assume exporters with similar names share identical config schemas. Read the documentation for your exact component/version and test with a minimal config.

## 8. Changing Backends: Check Data Models, Not Just Connectivity

Two backends that both ingest OTLP can still store and render data differently. Compatibility checks must examine:

| Aspect | What to compare |
|---|---|
| Traces | Trace ID, Span ID, parent, status, events, links |
| Resource | `service.name`, version, environment, instance |
| Semantic attributes | Key names, types, schema versions |
| Metrics | Sum/Gauge/Histogram, temporality, aggregation |
| Exemplars | Trace context, storage, and UI navigation |
| Logs | Body, severity, timestamp, Trace ID/Span ID |
| Baggage/context | Not leaked or altered outside policy |
| Tenant | Routing, authentication, and isolation |
| Retention | Retention duration by signal |
| Query | Filter, group-by, dashboard, and alert semantics |

A backend may ingest metric histograms yet store different buckets or temporality. p95/p99 dashboards can shift even though the application did not change. Verify query results and alert behavior after migration.

### 8.1 Semantic Conventions and Schema Evolution

Semantic conventions standardize attribute names and meanings. When upgrading instrumentation or conventions:
- Keys may be renamed.
- Keys may change types or meanings.
- Older attributes may be deprecated.
- Backends may map schemas by version.
- Dashboards/alerts may need updates.

Do not change semantic conventions and backends simultaneously without a compatibility plan. Document old-to-new mappings and parallel support windows if needed.

### 8.2 Verifying Resource Identity

The new backend must preserve critical Resource attributes:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `service.instance.id`

If the backend merges or flattens Resources differently than the old backend, service/version group-by dashboards can change. Test queries using identical service/version data before and after.

## 9. Separating Migration by Signal

Do not assume traces, metrics, and logs must migrate at the exact same moment. They may have distinct endpoints, auth, backends, and SLAs.

Example plan:
1. Migrate traces first; verify trace completeness and sampling.
2. Migrate metrics; verify temporality, histograms, and active series.
3. Migrate logs; verify body/severity and trace correlation.
4. Only afterward adjust shared routing or retention if needed.

Each step needs:
- Source and destination.
- Protocol/endpoint.
- Auth/TLS.
- Expected volume.
- Data contract.
- Validation queries.
- Rollback commands/configs.
- Owner and execution window.

### 9.1 Partial Migration

During transition, some services may point to the old backend while others point to the new one. Apply Resource/environment labels or deployment metadata to distinguish sources. Avoid dashboards querying both datasets simultaneously and double-counting.

## 10. Dual-Write and Shadow Traffic

Dual-write helps compare old and new backends during migration. It can be configured in the Collector using two exporters or a pipeline routing to two destinations, depending on architecture.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Shared processors"]
    B --> C["Old exporter"]
    B --> D["New exporter"]
    C --> E["Old backend"]
    D --> F["New backend"]
    E --> G["Compare data"]
    F --> G
~~~

Dual-write increases:
- Network bytes.
- Collector exporter work.
- Backend ingest/storage costs.
- Queue and retry state.
- Risk of duplicate events if queries aggregate across both backends.

Use dual-write for a bounded duration with explicit volume/tenant limits. If the new backend stalls or fails, the new exporter's queue should not unexpectedly degrade the old path; test failure isolation and capacity.

### 10.1 Shadow Mode

Another option is sending a slice of canary or synthetic traffic to the new backend without switching production queries/alerts immediately. Shadow mode verifies ingest/schemas without altering where operators read data.

Never dual-write all production telemetry to two backends indefinitely without a clear budget and purpose. Set an end date and termination conditions for dual-write.

## 11. Defining Acceptance Criteria

A migration needs quantitative criteria before execution. Examples:

| Category | Sample criteria |
|---|---|
| Connectivity | Exporter has no sustained connection/TLS/auth failures |
| Ingest | Collector/backend receives expected canaries per policy |
| Completeness | Traces include expected server/client/dependency spans |
| Context | Logs include Trace ID/Span ID when expected |
| Metrics | Metric types, temporality, buckets, and dimensions are accurate |
| Resource | `service.name`/version/environment preserved |
| Reliability | Queues do not grow steadily; retries stay bounded |
| Latency | Export delay remains within target |
| Cost | Ingest/storage stays within approved budget |
| Queries | Key dashboards/alerts/queries yield equivalent results |

Specific thresholds must come from your system baselines/SLOs. Never treat illustrative numbers as universal standards across every module.

### 11.1 Canary Data Set

Create a synthetic dataset containing:
- A successful trace with parent-child spans.
- An error trace.
- A slow trace.
- A log record with Trace ID/Span ID.
- Counter and histogram metrics.
- An exemplar if supported by pipeline/backend.
- Resource attributes with service/version/environment.
- Events and links if used.

Send this dataset along both the old and new paths, then compare outputs signal by signal. Use synthetic IDs containing no real data.

## 12. Comparing Backends Using Equivalent Data

Comparisons require equivalent workloads or identical canary identities. Questions to ask:
- Are Trace IDs/Span IDs preserved?
- Are parent-child relationships intact?
- Are span events/links preserved?
- Did Resource or semantic attributes change type?
- Do logs have accurate severity/body/timestamps?
- Do logs link to traces?
- Are histogram counts/sums/buckets equivalent?
- Are exemplars preserved?
- Do retention and query latency meet requirements?

A backend may store data accurately while its UI displays it differently. Distinguish ingestion/data-model issues from query/UI issues. Retain raw OTLP fixtures or normalized expected outputs in tests for comparison.

### 12.1 Metrics: Temporality and Histograms

Metrics migration requires checking:
- Cumulative vs. delta temporality.
- Sum monotonicity.
- Histogram counts/sums/bucket boundaries.
- Exponential histogram support if used.
- Resource/scope grouping.
- Start timestamps and reset behavior.
- Exemplars.

If a backend converts delta to cumulative or downsamples histograms, dashboards may shift. Verify with an identical measurement sequence and compare query outputs over matching intervals.

### 12.2 Logs: Body and Correlation

Verify:
- String/structured body preservation.
- Severity number/text mapping.
- `Timestamp` and `ObservedTimestamp`.
- Trace ID/Span ID placed in the proper `LogRecord` context.
- Resource attributes.
- Event IDs and source attributes.
- Redaction/filtering policies.

Do not merely search for the message text in the backend. A log may exist while missing top-level Trace ID/Span ID, breaking correlation.

## 13. Phased Endpoint/Backend Rollout

A safe rollout typically follows these stages:

1. **Prepare:** inventory, compatibility matrix, test fixtures, rollback plan.
2. **Validate:** verify endpoint/protocol/TLS/auth and configs with exact versions.
3. **Shadow/canary:** send a small subset of traffic or synthetic canaries to the new target.
4. **Compare:** compare ingest, completeness, attributes, queries, and costs.
5. **Expand:** gradually ramp services/traffic.
6. **Cut over:** switch primary endpoints or backends.
7. **Observe:** monitor throughout the rollback window.
8. **Retire:** decommission the old path after retention expires and zero consumers remain.

~~~mermaid
flowchart TD
    A["Inventory + baseline"] --> B["Validate protocol / endpoint / security"]
    B --> C["Canary or shadow"]
    C --> D["Compare data contract and SLOs"]
    D --> E{"Criteria met?"}
    E -->|No| F["Rollback / fix config"]
    F --> B
    E -->|Yes| G["Ramp rollout"]
    G --> H["Cut over"]
    H --> I["Monitor rollback window"]
    I --> J["Retire old backend/endpoint"]
~~~

Do not delete the old endpoint or revoke credentials right after switching traffic. Preserve rollback capability for the agreed window while ensuring the old endpoint stops receiving new data once migration finishes.

## 14. Rollback Must Be Designed Upfront

Rollback is not merely reverting a URL. You may need to restore:
- Protocol and port.
- TLS CA/client certificates.
- Authentication secrets.
- Collector exporter/receiver configs.
- Routing and tenants.
- Java agent environment variables.
- Backend datasources/dashboards/alerts.
- Sampling/queue settings.

Rollback criteria should include:
- Export failures exceeding thresholds.
- Increasing receiver/backend rejections.
- Broken trace/log correlation.
- Metrics with wrong temporality/aggregation.
- Continuously growing queues or prolonged exporter retries.
- Ingest/storage costs breaching budget.
- Key dashboards/alerts becoming inaccurate.

### 14.1 Rollback and Data Generated During Migration

During a rollback, data already ingested into the new backend may remain there. Decide:
- Retain for comparison or delete per policy?
- Continue temporary dual-write?
- Should production queries merge both backends?
- Can ingested data be exported/migrated?
- Which retention and access policies apply?

Do not delete datasets before checking with owners and retention policies. Never let dashboards double-count data from both backends without distinguishing them.

## 15. Managing Configuration and Secrets

Endpoint configurations commonly originate from environment variables, ConfigMaps, Helm values, service discovery, or secret stores. Establish clear precedence:
- Application configuration files.
- Environment variables.
- Java agent properties/system properties.
- Container/orchestrator configs.
- Runtime injection or platform policies.

Never define the same endpoint in multiple places with differing values. When making changes, update the source of truth and roll out runtimes synchronously.

Secrets must:
- Never be committed to repositories.
- Never appear in debug logs.
- Have an owner and expiration/rotation schedule.
- Be granted least-privilege ingest permissions only.
- Be separated per environment/tenant.
- Have a post-migration revocation process.

### 15.1 Verifying Effective Runtime Configuration

After deploying a canary, confirm what the application actually uses:
- Which protocol.
- Which endpoint per signal.
- Whether TLS is enabled.
- Which certificate/auth identity.
- Export timeouts and compression.
- Resource environment/service identity.

Never print tokens or private keys when dumping configs. Log endpoints/protocols and sanitized certificate/credential status instead.

## 16. Post-Cutover Monitoring

During the rollback window, monitor:
- SDK exporter success/failure.
- Collector receiver accepted/refused.
- Processor drops/errors.
- Exporter queue depth, retries, and enqueue failures.
- Backend ingest/rejected counts.
- Trace completeness and error/slow trace retention.
- Log correlation ratio.
- Metric active series and histogram behavior.
- Ingest bytes, storage growth, and query latency.

Compare by service/version/environment over matching traffic windows. Some differences may stem from traffic shifts, sampling, or retention; normalize by request volume.

### 16.1 Checking for Drift Over Time

Once migration stabilizes, check:
- Do any new services still send to the old endpoint?
- Are old credentials still being used?
- Does the Collector still retain unused exporters/pipelines?
- Do any dashboards/alerts still point to the old backend?
- Do staging and production configs diverge?
- Are new semantic conventions applied uniformly?

Use inventories and ownership to clean up legacy configs. Do not delete an endpoint solely because no traffic appeared over a brief period; check scheduled/batch workloads and disaster recovery paths.

## 17. Governance Workflow and Change Records

Every change should have a record containing:
- Purpose and rationale.
- Service/environment/signal scope.
- Current contract and target contract.
- Compatibility evidence.
- Data/security impact.
- Cost/capacity impact.
- Canary plan and expected metrics.
- Rollback criteria and steps.
- Owner, approver, and execution timestamp.
- Post-rollout outcome.

Sample change record template:

~~~yaml
change:
  id: otel-endpoint-migration-2026-01
  scope:
    services: [orders-api]
    environment: staging
    signals: [traces, metrics, logs]
  from:
    protocol: grpc
    endpoint: otel-collector-old:4317
  to:
    protocol: http/protobuf
    endpoint: https://otel-gateway.example.invalid
  validation:
    canary_dataset: otel-migration-fixture-v1
    checks:
      - exporter_success
      - trace_completeness
      - resource_identity
      - log_trace_correlation
      - metric_histogram
  rollback:
    endpoint: otel-collector-old:4317
    trigger: validation_failed
~~~

This is an illustrative governance template, not a standard OpenTelemetry schema. Sensitive data such as tokens/private keys must never appear in change records.

### 17.1 Versioning and Auditing

Record versions of:
- Java agent/SDK.
- Collector distribution and config.
- Backend exporter/plugin.
- Semantic convention/schema policy.
- Endpoint/protocol/auth mode.
- Dashboard/query packs.

Log who made the change, when, why, and the result. During incidents, you can correlate telemetry behavior against the active config version.

## 18. Anti-Patterns When Changing Protocols, Endpoints, or Backends

| Anti-pattern | Consequence | Recommended approach |
|---|---|---|
| Changing client protocol without updating receiver | Export connection/protocol failures | Validate both sides and canary |
| Checking only Collector health endpoint | OTLP signals may still fail to ingest | Send canaries per signal |
| Changing endpoint alongside backend schema | Difficult to isolate faults | Split migrations by contract |
| Switching all production at once | Large blast radius | Canary and ramp gradually |
| Indefinite dual-write | Higher cost and duplicate query results | Set time limits/exit criteria |
| Comparing only ingest bytes | Misses lost fields/semantics | Compare data models and queries |
| Ignoring histogram temporality | Wrong dashboards/alerts | Test with identical measurement sequences |
| Revoking old credentials too early | Rollback fails | Keep credentials through rollback window |
| Not checking runtime effective config | App keeps sending to old endpoint | Verify effective config after deploy |
| Not retiring old endpoints | Drift and misrouted data | Retire with verification |

## 19. Pre-, During-, and Post-Migration Checklists

### Before Changes
- [ ] Complete inventory of apps, SDKs/agents, Collectors, endpoints, and backends.
- [ ] Baselines captured per signal and service.
- [ ] Protocol, port, path, and content type specified.
- [ ] TLS/auth/credentials and trust chains verified.
- [ ] Collector distribution includes all required components.
- [ ] Backend support for traces/metrics/logs and data types confirmed.
- [ ] Resource, semantic attributes, and retention contracts documented.
- [ ] Key dashboards/alerts/queries have fixtures for comparison.
- [ ] Rollback endpoints/configs/credentials ready.

### During Migration
- [ ] Canary/shadow has clear scope.
- [ ] Traces, metrics, and logs tested separately.
- [ ] Export success/failure and receiver acceptance monitored.
- [ ] Trace completeness and log correlation verified.
- [ ] Histograms/temporality/exemplars verified.
- [ ] Queues/retries/capacity show no abnormal signs.
- [ ] Ingest/storage/query costs within budget.
- [ ] Rollout expands only when exit criteria pass.

### After Migration
- [ ] Runtime endpoints/protocols accurate.
- [ ] New backend ingests full data per policy.
- [ ] Dashboards/alerts/queries functional.
- [ ] No duplicates from queries merging both datasets.
- [ ] Rollback window closed by formal decision.
- [ ] Old endpoints/credentials safely retired.
- [ ] Inventory, runbooks, and change records updated.
- [ ] Owner confirms migration complete.

Protocol, endpoint, or backend changes must be verified at both ends of the connection and across each signal's data contract. Build an inventory and baseline, validate OTLP transport/TLS/auth, run canaries or shadow traffic, compare Resources, traces, metrics, logs, and queries, and ramp gradually with an actionable rollback. Retire the legacy path only after the new data satisfies agreed quality, reliability, and cost criteria.
