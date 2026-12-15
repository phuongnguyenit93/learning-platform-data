# Tracing Endpoints

## Learning Objectives

After this lesson, you will be able to identify endpoints used to ingest, query, and administer distributed tracing data; distinguish trace ingestion from query and control planes; evaluate risks from OTLP, trace context, baggage, span attributes, collectors, and backends; and design appropriate authentication, authorization, tenant isolation, sampling, resource limits, and retention. You will also know how to protect sensitive data in traces, monitor endpoint changes, and test tracing pipelines within approved scope.

## 1. What is a tracing endpoint?

A **tracing endpoint** is a network interface used by applications, SDKs, collectors, operators, or observability tools to send, receive, query, or administer distributed tracing data. Distributed tracing links activities (spans) across multiple services to describe the path of a request or transaction.

A tracing endpoint can be:

- **Ingestion endpoint:** receives spans from SDKs, agents, or collectors, typically via OpenTelemetry Protocol (OTLP), Zipkin, or Jaeger protocols.
- **Query endpoint:** allows users or tools to search traces, spans, and service dependencies.
- **Admin/control endpoint:** manages tenants, retention, sampling policies, pipelines, tokens, or backend configurations.
- **Health/metrics/debug endpoint:** provides collector/backend status, metrics, profiling, or diagnostic information.
- **Remote sampling endpoint:** distributes sampling policies to SDKs or agents if supported by the system.
- **Collector receiver/exporter endpoint:** receives telemetry from workloads or forwards it to another tracing backend.

Tracing endpoints are part of the attack surface because they receive data from many workloads, may contain business details and identifiers, and may be reachable from application networks, management networks, or the Internet. If an endpoint is exposed or misconfigured, attackers can inject spoofed telemetry, exhaust resources, query sensitive traces, or modify pipelines to divert data elsewhere.

## 2. Architecture and trace data flow

A typical architecture includes instrumented applications, SDKs, collectors, and a storage/query backend.

```mermaid
flowchart LR
    A[Application / SDK] -->|OTLP spans| C[Collector receiver]
    C --> P[Processors: filter, redact, batch, sample]
    P --> E[Exporter]
    E --> B[Tracing backend / storage]
    U[Operator / analyst] --> Q[Query API / UI]
    Q --> B
    M[Admin identity] --> K[Control plane / policy API]
    K --> C
    K --> B
```

Flows vary by platform. SDKs may send directly to the backend; node agents may receive OTLP from pods; gateway collectors may aggregate data across clusters; backends may split ingestion, query, and admin APIs into separate services.

When mapping, identify:

- Who generates spans and which SDKs/agents send data?
- Where do receiving endpoints sit: pods, nodes, gateways, load balancers, or SaaS providers?
- Which protocols and versions are used?
- Where does TLS/mTLS terminate and which identities are verified?
- Does the collector process, filter, redact, sample, or enrich data?
- To which backends or destinations do exporters send data?
- Who can query traces and view data for which tenants/services?
- Do admin, health, metrics, and debug endpoints share the same network listener?
- In which region is data stored, for how long, and who has delete/export rights?

Do not assume a tracing endpoint is merely a single OTLP port. Query UIs, admin APIs, collector health endpoints, and remote sampling can create separate access paths with distinct permissions.

## 3. Endpoint classification and functions

| Category | Function | Primary risks |
|---|---|---|
| OTLP gRPC/HTTP receiver | Receives spans from SDKs or collectors | Spoofed telemetry, ingestion DoS, data leakage |
| Zipkin/Jaeger receiver | Receives traces in respective protocols | Parser exposure, unprotected legacy endpoints |
| Query API | Searches traces, spans, services, and dependencies | Unauthorized access, tenant data leakage |
| Admin UI/API | Manages datasources, tenants, policies, tokens, and retention | Control plane takeover |
| Health/metrics | Provides status and operational metrics | Topology, version, internal address, or config disclosure |
| Debug/profiling | Diagnoses collector/backend | Memory/config disclosure or resource exhaustion |
| Remote sampling | Serves sampling policies to SDKs | Altered collection behavior and telemetry cost |
| Collector exporter | Sends traces to backends/forwarders | Data exfiltration or routing to wrong tenant |

Common ports in some deployments include OTLP gRPC `4317`, OTLP HTTP `4318`, Zipkin `9411`, Jaeger UI `16686`, or vendor-specific receiver/query ports. These are common defaults only, not fixed standards. Actual ports depend on configuration, charts, versions, and providers; verify actual listeners and service mappings.

## 4. Inventorying tracing endpoints

Every endpoint must be inventoried with its owner, purpose, exposure, identity, data, and lifecycle.

| Field | Content to record |
|---|---|
| Endpoint ID | Stable identifier for the endpoint/listener |
| Endpoint role | Ingest, query, admin, health, debug, sampling, or exporter |
| Protocol/version | OTLP gRPC/HTTP, Zipkin, Jaeger, or proprietary API |
| Address/port | Hostname, IP, port, path, and listener |
| Exposure | Public, private, cluster-only, management network, or SaaS |
| Source workload | SDK, pod, node agent, gateway collector, or user |
| Identity/auth | mTLS, token, workload identity, SSO, or API key |
| Tenant boundary | How tenants/services are identified and isolated |
| Data classification | Span attributes, events, baggage, and resource metadata |
| Pipeline | Receiver, processors, sampler, exporter, and backend |
| Destination | Storage/backend/region and downstream endpoints |
| Resource limits | Rate, payload size, queue, memory, concurrency, and retention |
| Owner | Platform/observability team and data owner |
| Audit/monitoring | Access logs, admin audits, flow logs, and alerts |
| Lifecycle | Version, support status, last review, and decommission plan |

Discovery sources include Kubernetes Services/Ingresses/Gateways, load balancers, service meshes, collector configs, Helm values, Terraform/IaC, DNS, firewalls, cloud resource inventories, SDK environment variables, application configs, and network flow logs. Reconcile desired configurations against live listeners to catch forgotten legacy endpoints or debug ports.

## 5. OpenTelemetry and OTLP endpoints

OpenTelemetry (OTel) provides APIs/SDKs and collectors to generate, process, and transport telemetry. OTLP is the protocol for transmitting telemetry between SDKs, collectors, and backends. OTLP can run over gRPC or HTTP/protobuf; endpoint paths and configuration vary by transport and implementation.

Factors to check:

- Which SDK settings or environment variables configure the endpoint.
- Whether the protocol is gRPC or HTTP and the actual port.
- Whether TLS is enabled and verifies certificates/hostnames.
- How authentication headers or client identities are supplied.
- Whether the SDK enforces retries, timeouts, queues, and batch limits.
- From which workloads and on which interfaces the collector receives traffic.
- Whether unauthenticated receivers are bound strictly to loopback/cluster networks or bound to all interfaces.
- Whether exporters send only to approved destinations.

Never enable an unauthenticated receiver on a public interface merely for SDK convenience. If an internal endpoint is needed, restrict listeners and network paths; if workloads span multiple trust domains, authenticate senders and enforce identity-based policies.

### 5.1. Receivers and exporters are distinct roles

Receivers accept data from upstream; exporters send data downstream. A single collector can simultaneously receive OTLP from workloads and export traces to multiple backends. Misconfigured exporters can send data to unintended endpoints, while receivers can accept data from unauthorized sources.

Check separately:

- Receiver protocol, bind address, authentication, and allowed sources.
- Processor chain: filtering, transformation, redaction, batching, memory limiting, and sampling.
- Exporter destination, TLS, credentials, retries, and queues.
- Whether routing connectors or pipeline fan-outs copy data elsewhere.

## 6. Trace context propagation

Distributed tracing links spans across services via trace context. With W3C Trace Context, common headers include `traceparent` and `tracestate`. Context typically contains a trace ID, parent span ID, and trace flags.

Trace context correlates spans of a single request, but it is not proof of authentication. Clients can supply arbitrary `traceparent` or `tracestate` headers; receivers must treat them as untrusted metadata until appropriate policies are applied.

Risks:

- Attackers choosing trace IDs to pollute investigations or link forged requests to other traces.
- Abnormally sized `tracestate` or context headers inflating parsing costs.
- Applications trusting client-sent trace flags and letting sampled requests generate excessive telemetry.
- Context forwarded across unintended trust boundaries.
- Trace IDs or baggage logged publicly and misused as correlation tokens out of context.

Principles:

- Parse context strictly per specification and bound header lengths/sizes.
- Never use trace IDs, span IDs, or trace flags as authorization mechanisms.
- Make sampling decisions using server-side policies rather than trusting sampled flags from untrusted clients.
- Define propagation boundaries across the Internet, partners, internal services, and tenants.
- Start a new root span or sanitize context across boundaries if required by the threat model.
- Avoid passing untrusted request context into internal systems without limits.

A trace ID is not a secret and should not act as a bearer token granting permission to view traces. Query APIs must authenticate users and verify tenant/resource access independently.

## 7. Baggage and context-attached data

OpenTelemetry Baggage allows propagating key/value pairs across multiple services alongside context. Baggage is useful for correlation or certain business metadata, but it can propagate more broadly than intended.

Do not place in baggage:

- Access tokens, API keys, passwords, or session cookies.
- Emails, phone numbers, addresses, or unnecessary personal data.
- Payment data, health data, or sensitive request contents.
- Tenant secrets or internal authentication details.
- Client-supplied values that could inflate cardinality or size.

Limit item counts, key/value lengths, and total baggage size. Propagate only allowlisted fields across trust boundaries. If tenant context is needed, use application-verified identity/context and ensure downstream services do not treat a client-supplied baggage field as proof of tenant.

## 8. Span attributes, events, and data leakage risks

Spans can contain operation names, service/resource attributes, HTTP methods/routes/statuses, database systems/operations, messaging destinations, exception events, and custom business attributes. These fields can disclose more information than expected.

Examples of sensitive data that may appear:

- Full URLs containing query strings or tokens.
- HTTP headers such as `Authorization`, `Cookie`, or `Set-Cookie`.
- SQL statements containing literals, emails, account IDs, or personal data.
- Exception messages containing connection strings, file paths, or secrets.
- Messaging payloads or event bodies.
- User IDs, tenant IDs, order IDs, or internal hostnames.
- Cloud resource names, database names, buckets, or internal topology.

### 8.1. Data minimization

Collect only attributes required for diagnostics and performance. Prefer route templates over full URLs, query fingerprints over SQL literals, and pseudonymous identifiers when correlation is needed. Do not automatically capture entire request/response bodies or all headers.

### 8.2. Multi-layer redaction

Redaction can occur in instrumentation, SDK processors, collector processors, or backend ingestion. Do not rely on a single layer if sensitive data could already reach the collector or logs beforehand.

Steps:

- Disable capture of sensitive fields by default.
- Use attribute allowlists and secret pattern denylists.
- Strip or mask sensitive headers, query parameters, and exception fields.
- Inspect custom instrumentation and third-party auto-instrumentation.
- Inspect payloads before exporting to backends or SaaS.
- Test with synthetic canary values to verify end-to-end redaction.

Redacting after the backend receives data does not prevent data from traversing the network or sitting in collector buffers. Enforce policies as early as possible and verify every intermediate hop.

## 9. Authentication and transport protection

OTLP and tracing protocols do not inherently guarantee all senders are valid. Ingestion endpoints must determine which workloads are permitted to send and which trust domain the data belongs to.

Control options:

- TLS with certificate and hostname verification.
- mTLS to verify workload/client identities.
- Scoped, time-bound bearer tokens or API keys.
- Workload identities or cloud-native identity federation.
- Network allowlists as an additional layer, not a replacement for identity.
- Dedicated gateways/collectors per environment or trust domain.

Principles:

- Never transmit tokens over plaintext HTTP.
- Never share one unrestricted API key across all clusters/tenants.
- Separate ingest credentials from query/admin credentials.
- Rotate and revoke tokens by owner and endpoint.
- Restrict secret read access to only required SDKs/collectors.
- Never log auth headers or client private keys.
- Enforce TLS verification; do not disable validation to fix handshake errors.

### 9.1. Workload identity

If a collector receives data from multiple workloads, identify where source identity is verified. Source IP or pod labels alone are weak identities if the network or control plane can be compromised. Combine mTLS/workload identity, namespace boundaries, and routing policies where needed.

### 9.2. Query and admin authentication

Query UIs/APIs require SSO, MFA, and role/tenant authorization. Admin APIs must be separated from ingest listeners, use dedicated administrative identities, and audit all changes. Never reuse SDK trace-submission tokens to allow querying or modifying backend configuration.

## 10. Collector hardening

Collectors are intermediaries that receive data from many services and hold credentials to export data to backends. They must be hardened as critical infrastructure components.

Controls:

- Enable only necessary receivers, exporters, processors, and extensions.
- Bind receivers to appropriate interfaces; avoid unintended public exposure.
- Separate internal receivers from admin/debug listeners.
- Run as a non-privileged user in a minimal, updated container image.
- Limit CPU, memory, file descriptors, disk queues, and concurrency.
- Enable memory limiters, batching, and queue limits matching capacity.
- Protect config files and secret providers.
- Restrict service account permissions strictly to intended backends/secrets/logs.
- Do not expose `zPages`, `pprof`, `health`, or `metrics` endpoints to the Internet unless necessary.
- Monitor collector restarts, dropped spans, queue saturation, and export failures.

### 10.1. Processor and pipeline integrity

Processors can filter, transform, redact, enrich, batch, or sample data. Misconfiguration can drop needed fields, retain secrets, or route traces to the wrong backend.

Manage pipelines as code: version control, reviews, policy validation, and staged rollouts. Verify processor ordering; for instance, redaction must run before data reaches untrusted exporters. If a collector has multiple pipelines, inspect connectors/fan-outs to ensure data does not inadvertently traverse a branch lacking redaction.

### 10.2. Collector extensions and remote configuration

Extensions can expose health, authentication, `zPages`, or other features. Enable only needed extensions and restrict network access. Remote configuration must authenticate sources, check versions, and audit changes; never allow untrusted endpoints to alter pipelines or exporter destinations.

## 11. Query endpoints and trace access control

Trace backends may store data from many services, environments, and tenants. Query endpoints/UIs must enforce server-side authorization.

Principles:

- Authenticate users via SSO or an approved identity provider.
- Apply task-based roles: viewer, analyst, operator, and admin.
- Restrict queries by tenant, environment, service, or data domain.
- Separate trace-viewing permissions from ingestion/retention configuration permissions.
- Never allow a trace ID alone to bypass authorization.
- Limit query ranges, result counts, concurrency, and export sizes.
- Control shared links, saved queries, dashboards, and API tokens.
- Audit queries/exports of sensitive data per policy.

If the UI provides link sharing, verify whether links require login or act as bearer links. Links can be mistakenly shared in tickets, chat, or email; enforce clear expirations, revocation, and scopes.

## 12. Multi-tenant isolation

A tracing backend may ingest traces from multiple tenants or business units. Isolation must apply end-to-end from ingestion through querying, storage, export, and administration.

Controls:

- Determine tenant from verified identity or credentials, never trusting self-declared SDK attributes.
- Attach tenant context at the gateway/collector via server-side mappings.
- Prevent senders from selecting arbitrary tenant headers without verification.
- Separate credentials by tenant or trust domain where appropriate.
- Enforce storage/query isolation and authorization on the backend.
- Verify fan-out/exports cannot route tenant A traces to tenant B destinations.
- Enforce per-tenant query limits and quotas.
- Verify dashboards, saved queries, alerts, and shared links cannot leak data across tenants.
- Audit tenant mapping changes and admin access.

If tenant context is dropped at a collector or queue, the backend may store traces in a default namespace. Test normal paths, retries, failovers, and secondary pipelines to verify tenant tags are never dropped or altered.

## 13. Sampling and data controls

Sampling determines which spans/traces are retained. Head sampling typically decides early in the SDK; tail sampling decides after collectors observe the trace; remote sampling distributes policies centrally.

Sampling reduces cost and data volume, but it is not a sole security control. Do not rely on sampling to ensure sensitive data is never stored; data may still traverse collectors or be sampled under other rules.

Questions:

- Is sampling decided at the SDK, collector, or backend?
- Who can change policies and for which workloads?
- Can clients influence the sampled flag or sampling attributes?
- Does tail sampling enforce memory, decision wait, and trace size limits?
- Are there separate policies for errors, security events, or sensitive transactions?
- Can sampling policies be altered to over-collect or drop traces?

Do not allow untrusted requests to force 100% sampling via trace flags. Server-side policies must govern rates and quotas. For tail sampling, limit pending trace counts, hold times, and memory; oversized traces can exhaust collector resources.

## 14. Resource exhaustion and ingestion DoS

Tracing endpoints continuously receive telemetry from many services. A buggy or compromised workload can send massive span volumes, high-cardinality attributes, huge payloads, or unclosed traces.

Measures:

- Limit request/body sizes and spans per batch.
- Limit request rates, spans/second, and bytes/second per source/tenant.
- Configure queue capacities, retry limits, and backpressure.
- Enable memory limiters and CPU/memory bounds on collectors.
- Limit attribute counts, event counts, link counts, and string lengths.
- Limit trace durations, span counts, and tail-sampling pending state.
- Use circuit breakers or observable drop policies when backends are overloaded.
- Isolate noisy workloads with dedicated collectors/gateways or separate quotas.
- Monitor dropped spans, queue backlogs, and export latencies.

Never retry infinitely when backends fail; retry storms can overload both collectors and backends. Define which data can be dropped, which requires durable queues, and queue retention limits.

## 15. Exporters, egress, and unintended data transfer risks

Collector exporters can send traces to SaaS observability, regional backends, archives, or custom endpoints. If someone with collector config permissions can change destinations, the tracing pipeline can become an exfiltration path.

Controls:

- Allowlist exporter types and destinations.
- Permit outbound connections only to approved backends/regions.
- Verify TLS and hostnames of exporter destinations.
- Use dedicated per-backend credentials with minimal scope.
- Never allow tenants or workloads to configure exporters on shared collectors.
- Review routing/fan-out and connectors to detect unintended copies.
- Audit all endpoint, token, and pipeline changes.
- Enforce egress network policies independently of collector configs.

If a SaaS backend is used, verify data residency, subprocessors, retention, deletion, and support access controls. Never send spans containing sensitive data to out-of-policy regions or workspaces.

## 16. Health, metrics, and debug endpoints

Health and metrics endpoints aid operations but can disclose versions, pipeline components, internal hostnames, exporter destinations, queue sizes, or resource usage. Debug endpoints such as profiling or `zPages` can reveal deeper details and sometimes allow operations or consume resources.

Principles:

- Bind only to loopback or management networks where possible.
- Do not make metrics/debug endpoints public unnecessarily.
- Enforce authentication/network policies on management endpoints.
- Do not include full configs, tokens, or secrets in health responses.
- Time-bound and role-restrict profiling/debugging.
- Audit enabling debug mode or changing log levels.
- Separate minimal liveness/readiness health checks from detailed diagnostic APIs.

## 17. Retention, encryption, and data lifecycle

Traces can contain metadata about users, services, transactions, and topology. Define where data is stored, for how long, who has access, and how it is deleted.

Controls:

- Classify span attributes and baggage per data classification.
- Encrypt in transit and at rest per baseline.
- Bound retention by purpose and tenant.
- Separate query, export, delete, and storage administration permissions.
- Enforce data residency and backup policies.
- Maintain procedures to delete traces, indices, caches, and backups per policy.
- Control exports/downloads and shared links.
- Review vendor support and subprocessor access.
- Do not use traces as business storage or the sole audit record.

Sampling or deleting in the UI does not necessarily purge data from storage, indices, caches, or backups. Understand backend lifecycles and verify deletion through actual mechanisms.

## 18. Logging and auditing the tracing platform

Audits must record who changed configuration and who accessed data; operational telemetry must indicate whether the pipeline is functioning properly.

Events to monitor:

- Endpoints/listeners created, modified, or made public.
- Receiver auth, TLS, certificate, or token changes.
- Collector config, processor, exporter, and pipeline changes.
- Query UI logins, role changes, queries/exports, and shared links.
- Tenant mapping, retention, sampling, and data residency policy changes.
- Queue saturation, dropped spans, retries, and export failures.
- Debug/health endpoints enabled or accessed anomalously.
- Credentials read, rotated, or revoked.
- New exporter destinations or out-of-baseline egress flows.

Do not log secrets, auth headers, raw baggage, or full span payloads in audit logs. Audit records should contain principal, action, endpoint ID, config version, tenant reference, timestamp, outcome, and change/ticket reference.

## 19. Controlled tracing endpoint testing

Testing requires clear scope: cluster, namespace, collector, backend, endpoint, protocol, tenant, source workload, and test data types. Do not send spoofed telemetry containing real data, scan third-party endpoints, or generate heavy load on production without approval.

Reference procedure:

1. **Confirm scope:** document ingest/query/admin/health endpoints, environment, owner, and data classification.
2. **Inventory listeners:** verify DNS, IPs, ports, protocols, bind addresses, public/private exposure, and IPv4/IPv6.
3. **Test transport:** verify TLS, hostnames, certificate chains, and mTLS/token authentication.
4. **Test authorization:** use test identities to verify ingest, query, admin, and tenant boundaries have separate permissions.
5. **Test trace context:** send valid and anomalous `traceparent`/`tracestate` in tests; verify context is not used for authorization.
6. **Test baggage/attributes:** use fake canary secrets and test data to verify redaction before export.
7. **Test pipelines:** verify processor ordering, filters, samplers, and exporter destinations.
8. **Test tenant isolation:** send traces from two test tenants and verify queries/exports do not cross tenants.
9. **Test resource limits:** use batch/attribute counts within test plan thresholds to verify rate, queue, and memory limiters.
10. **Test debug surface:** verify health/metrics/debug are reachable only from permitted sources and disclose no secrets/configs.
11. **Test retention:** use test traces to verify TTL, deletion, and export policies.
12. **Test auditing:** perform test configuration changes and verify independent audits record actor/action/outcome.
13. **Retest:** verify remediation across both control plane and data plane.

Prefer configurations, test identities, synthetic traces, and fake canary values. Never use production tokens, real personal data, or heavy load solely to prove a flaw. If capacity testing is needed, run a separate load test with approved quotas and windows.

## 20. Documenting findings and prioritizing remediation

A tracing endpoint finding must document endpoint role, address, protocol, exposure, identity, tenant boundary, data fields, pipeline/destination, evidence, and owner. Never include tokens, raw baggage, or sensitive payloads in reports.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Unauthenticated OTLP receiver on public interface | Spoofed telemetry, ingestion DoS, or data poisoning | Private bind, mTLS/tokens, and source policies |
| Query API does not enforce tenant | Reading traces of other tenants | Server-side authorization and storage isolation |
| Baggage contains tokens/PII | Leakage across multiple services and backends | Allowlists, size limits, and early redaction |
| Trusting client-sent sampled flag | Forced over-collection | Server-side sampling policies and quotas |
| Public collector debug endpoint | Config/topology disclosure or resource abuse | Separate management listener and restrict access |
| Exporter destination not allowlisted | Traces exfiltrated externally | Egress allowlists, TLS validation, and config audits |
| Missing memory/queue limits | Ingestion DoS and telemetry loss | Memory limiters, backpressure, and quotas |
| Spans capture full URLs/SQL/headers | Data and credential leakage | Data minimization and redaction at source |
| Trace ID used as access credential | Anyone knowing an ID can read traces | Independent authentication and authorization |
| Unclear retention/deletion | Data retained past limits | Lifecycle policies and storage/index/backup checks |

Prioritize based on trace sensitivity, query/admin privileges, external egress capability, endpoint exposure, tenant scope, and resource exhaustion potential. A public query endpoint lacking tenant authorization often has a different—and potentially higher—impact than a private receiver ingesting non-sensitive telemetry.

## 21. Example: tracing gateway for a SaaS platform

A SaaS platform has multiple Kubernetes clusters sending traces to a shared gateway collector. The gateway forwards data to regional backends; the SRE team queries traces via SSO and the data team can view only selected services.

The design may include:

- SDKs send OTLP over mTLS to in-cluster collector agents.
- Agents forward only to the private gateway collector via workload identities.
- The gateway verifies source identity and attaches tenant/environment via server-side mappings.
- Processors strip `Authorization`/`Cookie`, sensitive URL queries, and non-allowlisted baggage.
- Memory limiters, batching, queues, and sampling policies are configured within quotas.
- Exporters only send to approved regional backends via egress policies.
- Query APIs enforce SSO, role, and tenant authorization; trace IDs grant no access.
- Health/metrics/debug listeners sit exclusively on the management network.
- Admin audits, query/export audits, and collector pipeline changes are sent to an independent logging system.

During review, the team discovered an OTLP collector receiver bound to all interfaces without authentication, and baggage containing `user.email` propagating to the backend. They bound the receiver to a private interface, enabled mTLS between agents and gateway, filtered baggage in the collector before the exporter, and verified with a fake canary email. The team also verified query roles cannot read other tenants' traces and exporters cannot send to out-of-allowlist destinations.

## 22. Monitoring tracing endpoint changes

The tracing surface changes when services, clusters, collectors, backends, exporters, protocols, or instrumentation libraries are added. Monitor:

- New endpoints/listeners or changes in public/private exposure.
- Port, protocol, TLS, auth, or certificate changes.
- SDK/collector endpoint and exporter destination changes.
- Collector receiver, processor, pipeline, connector, or extension changes.
- Sampling policy, trace context, or baggage policy changes.
- Attribute allowlist/denylist and redaction rule changes.
- Query role, tenant mapping, shared link, and admin permission changes.
- Retention, region, backup, deletion, or vendor access changes.
- Debug/metrics/profiling endpoints being enabled.
- Volume, cardinality, queue backlogs, or dropped spans deviating from baseline.

Place collector configs, Helm values, and policies under version control. Review endpoint, exporter, auth, tenant mapping, and redaction changes. Use config validation or policy-as-code to block unauthenticated public receivers, out-of-allowlist exporters, and improper debug listeners.

Useful metrics:

- Percentage of tracing endpoints with owner, exposure, and auth inventories.
- Percentage of ingest/query/admin endpoints authenticated separately.
- Number of public debug/health endpoints out of policy.
- Percentage of traces redacted before leaving collector boundaries.
- Number of tenant isolation violations or authorization failures.
- Number of out-of-baseline exporter destinations.
- Dropped spans, queue saturation, retries, and export latency.
- Percentage of driver/SDK/collector versions still supported.
- Number of config drifts and unreviewed control plane changes.

## 23. Common misconceptions

- **"Traces only contain technical metadata."** Spans can contain URLs, SQL, user IDs, baggage, and exception details.
- **"Internal OTLP needs no authentication."** Internal networks can be compromised or expanded via peering/cluster routes.
- **"Trace IDs are secret so they protect queries."** Trace IDs do not replace identity and authorization.
- **"HTTPS protects data from the backend too."** TLS protects data in transit; backends still require access control, retention, and redaction.
- **"Sampling removes sensitive data."** Data may still pass through collectors before being dropped.
- **"Baggage is just small metadata."** Baggage can carry secrets/PII and propagate widely.
- **"Collectors are just forwarders."** Collectors can read, transform, and route telemetry to multiple destinations.
- **"Health endpoints are not sensitive."** They can disclose versions, topology, queues, and configs.
- **"SSO on the Query UI is enough."** Authorization by tenant, service, and function is still required.
- **"Redaction at the backend is enough."** Data has already traversed the network and collectors before reaching the backend.
- **"All OTLP ports are the same."** Ports, paths, and transports depend on configuration and implementation.

## 24. Tracing endpoint review checklist

- [ ] Have ingest, query, admin, health, debug, sampling, and exporter endpoints been inventoried?
- [ ] Have actual source workloads, protocols, ports, bind addresses, and exposures been identified?
- [ ] Do receivers enforce TLS and authentication aligned with trust boundaries?
- [ ] Do query, ingest, and admin interfaces have separate credentials/roles?
- [ ] Is trace context parsed safely and never used for authorization?
- [ ] Does baggage enforce allowlists, size limits, and exclude unnecessary secrets/PII?
- [ ] Do span attributes/events enforce data minimization and redaction at source/collector?
- [ ] Does processor ordering ensure redaction occurs before exporters and fan-outs?
- [ ] Is tenant identity determined server-side and preserved across the pipeline?
- [ ] Does the Query API enforce authorization for traces, dashboards, exports, and shared links?
- [ ] Are sampling policies server-controlled with tail-sampling limits?
- [ ] Do receivers, collectors, and backends enforce rate, payload, queue, memory, and concurrency limits?
- [ ] Do exporter destinations enforce allowlists, TLS validation, and egress policies?
- [ ] Are health/metrics/debug/profiling endpoints restricted to management access?
- [ ] Do retention, encryption, data residency, backups, and deletion have owners?
- [ ] Do audits record endpoint, pipeline, role, query/export, and policy changes?
- [ ] Are SDK/collector/backend versions supported and tracked for advisories?
- [ ] Does testing use synthetic traces, fake canary values, and scoped test identities?
- [ ] After remediation, have ingest, query, tenant isolation, redaction, and exporters been retested?

## Conclusion

Tracing endpoints form ingestion, storage, query, and administration paths for observability data across many workloads. By inventorying each endpoint type separately, authenticating senders and queriers, controlling trace context/baggage, minimizing span data, hardening collectors and exporters, isolating tenants, bounding sampling/resources, and managing retention/auditing, teams can reduce risks of data leakage, telemetry spoofing, cross-tenant access, and tracing pipeline disruption.
