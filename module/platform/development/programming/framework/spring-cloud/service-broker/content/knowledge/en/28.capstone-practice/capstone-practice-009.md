# Hardening Security, Measuring Operations, and Checking Deployment Readiness

In the **SPRING_CLOUD_SERVICE_BROKER** module, a broker is considered production-ready only when it not only implements the Open Service Broker API (OSB API) correctly, but also protects tenants and credentials, recovers from provider failures, provides sufficient telemetry for operations, and has test evidence before receiving live traffic.

This capstone combines three workstreams that are often separated: **security hardening**, **operational observability**, and **deployment readiness**. You will finalize a service broker managing PostgreSQL service instances and bindings, running on Kubernetes, persisting state in PostgreSQL, processing asynchronous operations via a queue, and calling a provider adapter. The broker must authenticate platforms, enforce tenant-scoped authorization, protect secrets, prevent duplicate side effects, emit queryable logs/metrics/traces, and deploy only when safety gates pass.

This hands-on exercise is structured as a reviewable deployment task. The final deliverable must demonstrate who can call the broker, which resources belong to which tenant, how failures are detected and recovered, how service quality is measured, and which checks block an unsafe release.

## 1. Context and Capstone Objectives

An organization operates a shared broker for Cloud Foundry and Kubernetes. The broker publishes a PostgreSQL service with small and standard plans. Platforms send provision, update, bind, unbind, and deprovision requests. The broker persists instances/bindings/operations in PostgreSQL, emits events for workers, creates resources through a provider adapter, and stores credentials in a secret manager.

The system already has the basic lifecycle paths. The capstone task is to harden it and prove operational readiness for production.

Objectives:

1. Authenticate platform clients and restrict access by platform/tenant/resource.
2. Protect originating identity, context, parameters, and provider credentials across trust boundaries.
3. Guarantee idempotency and safe state transitions for instances, bindings, and operations.
4. Establish structured logs, metrics, distributed traces, and audit events.
5. Define SLIs/SLOs, alerts, and dashboards for critical lifecycles.
6. Deploy the broker on Kubernetes with TLS, RBAC, resource limits, probes, and secret injection.
7. Build CI/CD gates based on tests, security scans, migration validation, and rollout health.
8. Prepare runbooks for provider outages, queue backlogs, credential exposure, and rollbacks.


### 1.1. Business Scope

| Component | Responsibility |
|---|---|
| OSB HTTP API | Catalog and lifecycle endpoints |
| Authentication | Authenticates platform clients |
| Authorization | Validates tenant, instance, binding, and operation scope |
| Instance registry | Stores service ID, plan ID, tenant, provider mapping, and state |
| Binding registry | Stores consumer, principal, and secret reference |
| Operation store | Stores async operations, attempts, and terminal results |
| Outbox/queue | Emits and processes asynchronous work |
| Provider adapter | Creates, reads, updates, revokes, and deletes resources |
| Secret manager | Securely stores credentials and certificates |
| Telemetry | Logs, metrics, traces, and audits |
| Deployment platform | Runs broker and workers on Kubernetes |

### 1.2. Out of Scope

The capstone does not require building a new cloud provider or implementing a full billing system. The provider may be replaced by a sandbox or mock adapter with an explicit contract. However, tests must verify requests/responses and side effects at the provider boundary; you must not mock everything and conclude the broker is ready.

## 2. Target Architecture

~~~mermaid
flowchart TD
    CF["Cloud Foundry"] --> GW["Trusted ingress / API gateway"]
    K8S["Kubernetes platform"] --> GW
    GW --> AUTH["Authentication and authorization"]
    AUTH --> API["Spring Cloud OSB API"]
    API --> APP["Lifecycle application services"]
    APP --> DB[("PostgreSQL registry")]
    APP --> OUT["Transactional outbox"]
    OUT --> MQ["Message broker"]
    MQ --> WORKER["Async workers"]
    WORKER --> PROVIDER["Provider adapters"]
    PROVIDER --> CLOUD["Database / managed infrastructure"]
    APP --> VAULT["Secret manager"]
    WORKER --> VAULT
    API --> OTEL["Logs / metrics / traces"]
    WORKER --> OTEL
    PROVIDER --> OTEL
    OTEL --> OBS["Observability platform"]
~~~

Requests traverse a trusted ingress, authentication, and authorization before reaching lifecycle logic. Application services persist state and outbox events within appropriate transactions. Workers claim operations, call the provider outside long-running transactions, then persist results and emit telemetry. Credentials are read from the secret manager only on demand and with proper permissions.

### 2.1. Trust Boundaries

- Platform to ingress: TLS, client authentication, and request limits.
- Ingress to broker: identify trusted proxies and allowed forwarded headers.
- API to application service: pass only normalized actor, tenant, and platform scope.
- Broker to database/queue: workload identity, network policies, and least-privilege credentials.
- Worker to provider: dedicated provider identity, narrow scope, and bounded timeouts.
- Broker/worker to secret manager: read access strictly scoped to authorized secret references, with auditing.
- Telemetry to logging platform: strip secrets/PII before exporting data.

## 3. Locking Down the Security Baseline Before Deployment

Write a verifiable security baseline, not just generic principles. Every requirement needs configuration, tests, or operational evidence.

| Control | Required Baseline | Evidence |
|---|---|---|
| Transport | TLS for platform-to-broker and broker-to-provider where supported | TLS tests, certificate inventory |
| Platform authentication | Dedicated credentials per platform or equivalent trusted identity | Negative auth tests |
| Authorization | Tenant/resource ownership checked on every lifecycle endpoint | Cross-tenant tests |
| Secret handling | Never log or serialize secrets; use secret manager | Redaction tests, secret access audits |
| Provider identity | Least privilege, separate credentials per environment | IAM/RBAC review |
| Input validation | Validate headers, path, query, parameters, and context | Contract tests |
| Replay/idempotency | Resource identity and request intent verified | Concurrent retry tests |
| Audit | Lifecycle and access checks record actor, resource, decision | Audit event tests |
| Supply chain | Dependency/image scans and artifact provenance | CI reports |
| Runtime | Non-root, read-only filesystem where appropriate, minimal seccomp/capabilities | Pod security checks |

The baseline must record the owner, configuration location, and verification method. No item lacking verifiable evidence should be marked complete.

## 4. Platform Authentication and Protecting Trust Boundaries

The broker must authenticate the platform client before trusting originating identity or context. Mechanisms can be Basic Authentication over TLS, mTLS, or integration-specific identities. Choose a mechanism compatible with the platform, and avoid sharing a single administrative credential across all foundations when they can be separated.

Steps at the API boundary:

1. Authenticate the platform principal.
2. Validate the OSB API version header.
3. Determine which platform instances that principal is allowed to represent.
4. Parse the originating identity using the supported adapter.
5. Resolve context into tenant/platform scope.
6. Load the resource and compare against stored ownership.
7. Check operation permissions.
8. Only then create a reservation or invoke the application service.

The X-Broker-API-Originating-Identity header is information forwarded by the platform, not an access token. A Base64 payload is neither encryption nor a signature. The ingress must strip any client-supplied header of the same name before the platform assertion is added; the broker trusts the header only when the request arrives over an authenticated path.

### 4.1. Distinguishing Identity, Context, and Provider Principal

| Value | Used For | Must Not Substitute For |
|---|---|---|
| Platform principal | Authenticating the foundation/client | End actor or tenant owner |
| Originating identity | Auditing and per-actor policies | HTTP authentication |
| Context | Resolving platform scope/tenant | Proof of ownership |
| Stored Tenant ID | Instance ownership | Platform authentication |
| Provider principal | Calling cloud/Kubernetes APIs | User identity from platform |

Never take a tenant ID directly from parameters or context and trust it blindly. Resolve the tenant via the platform registry and compare against the owner persisted on the instance.

## 5. Tenant- and Resource-Scoped Authorization

Every endpoint accessing an instance or binding must enforce scope checks. Securing only provision and deprovision is not enough; retrieve, last_operation, bind, and unbind can also leak data or mutate another tenant's resources.

A policy can evaluate:

- Is the platform principal permitted to use this platformInstanceId?
- Does the resolved tenant match the instance owner?
- Does the actor have permission to perform the operation?
- Is the instance in a state that allows the operation?
- Does the binding belong to the right instance and tenant?
- Does the operation token belong to the requested platform/resource?

Example authorization matrix:

| Operation | Minimum Checks |
|---|---|
| GET catalog | Valid platform principal |
| Provision | Platform access, tenant entitlement, service/plan policy |
| Update | Instance owner, plan/update policy, state |
| Bind | Instance owner, bindable, consumer scope, permission profile |
| Retrieve binding | Instance + binding ownership and capability |
| Unbind | Instance + binding ownership |
| Deprovision | Instance owner and lifecycle state |
| Last operation | Platform + instance + operation ownership |

To avoid disclosing whether a resource exists in another tenant, policy may return 404 instead of 403. Whichever approach is chosen, behavior must be consistent and covered by anti-enumeration tests.

## 6. Protecting Credentials and Secrets

A broker handles multiple secret types: platform client credentials, provider API tokens, database passwords, binding credentials, certificates, and secret-manager access. Each type needs its own lifecycle.

Principles:

- Never commit secrets to source code, Docker images, or plaintext manifests.
- Never log Authorization headers, passwords, tokens, private keys, or raw binding responses.
- Store secrets in a vault or external secret manager.
- Store only secret references or reviewed ciphertext in the database.
- Isolate secrets per environment, provider account, and tenant when needed.
- Scope secret-reading permissions strictly to the API/worker use case.
- Maintain rotation, expiration, and revocation procedures.
- Audit secret access without recording secret values.
- Never pass secrets in queue messages or trace attributes.

Example binding record:

~~~json
{
  "platform_instance_id": "cf-prod",
  "instance_id": "instance-7f3a",
  "binding_id": "binding-billing",
  "principal_id": "provider-user-991",
  "credential_ref": "vault://broker/prod/bindings/7f3a/billing",
  "status": "ACTIVE"
}
~~~

If the provider does not allow reading a password back after creation, the broker must store the secret securely so binding retries can return the exact same credential. If a secret cannot be recovered, use a controlled rotation/recovery procedure; never silently create a new principal on each retry.

## 7. Protecting the Provider Adapter and Kubernetes Permissions

The provider adapter should use a dedicated workload identity or service account with least privilege. Separate permissions for inventory reads, resource creation, updates, and deletions if the provider supports fine-grained permissions.

For Kubernetes:

- Separate the broker's runtime namespace from tenant resource namespaces.
- Use separate service accounts for the API and workers if their permissions differ.
- Prefer namespace-scoped Roles/RoleBindings whenever possible.
- Never grant cluster-admin to the broker merely for convenience.
- Grant Secret read access only if the broker genuinely needs it.
- Restrict egress to the Kubernetes API, provider endpoints, database, queue, and vault.
- Use NetworkPolicies if supported by the CNI.
- Audit provider operations and the internal actor that initiated them.

An example Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: broker-resource-manager
  namespace: tenant-payments
rules:
  - apiGroups: [""]
    resources: ["services", "persistentvolumeclaims"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
~~~

Actual permissions must be restricted to the resource types and namespaces managed by the broker. Never copy sample manifests into production without reviewing scope and requirements.

## 8. Input Validation and Error Safety

Validate all inputs arriving from the platform:

- Path IDs: enforce length and character constraints.
- Query parameters: parse strict types, reject duplicates or malformed inputs if required by contract.
- X-Broker-API-Version: parse major/minor and check against the supported range.
- Originating identity: enforce header size limits, controlled Base64 decoding, and JSON depth/size limits.
- Context: schema per platform adapter and field allowlists.
- Parameters: schema per service/plan/operation.
- Content-Type and request body: validate before side effects.

Error responses must comply with the OSB contract. Never return stack traces, SQL, raw provider bodies, or secrets. Use status codes matching the cause: 400 for invalid requests, 409 for state/intent conflicts, 412 for unmet preconditions such as unsupported API versions when required by contract, and downstream errors per defined policy.

Never map every exception to 500 or every duplicate-key error to 409. On duplicate keys, re-read the record and fingerprint to distinguish identical-intent retries from conflicts.

## 9. Idempotency and State Transitions

Every lifecycle resource needs a stable identity:

- Instance: platform scope + instance ID.
- Binding: platform scope + instance ID + binding ID.
- Operation: operation token within platform/resource scope.
- Provider resource: provider account + external resource key.

Same ID and same request intent must return or resume the existing result. Same ID with a different payload must be detected as a conflict. Database unique constraints, optimistic locking, and provider-side idempotency must work together.

Instance state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE
    PROVISIONING --> FAILED
    ACTIVE --> UPDATING
    UPDATING --> ACTIVE
    UPDATING --> FAILED
    ACTIVE --> DEPROVISIONING
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> FAILED
~~~

Never execute provider calls when a request is rejected by authorization or validation. Never transition an instance to ACTIVE before provider state is confirmed. Retry workers must check terminal state and provider inventory before repeating side effects.

## 10. Asynchronous Operations and Recovery

Provision/update/deprovision may require asynchronous execution. The broker must persist the operation token, state, attempt count, provider request ID, and timestamps. HTTP 202 only indicates the request was accepted per contract; the platform polls last_operation for progress.

Use a transactional outbox to write the operation and event in the same transaction. Publishers may emit events multiple times; workers must be idempotent. Workers claim operations via leases or compare-and-set, call the provider outside long transactions, and then update resources/operations in a fresh transaction.

Failure windows to handle:

| Failure Window | Recovery |
|---|---|
| DB commit succeeds, queue publish fails | Outbox publisher re-emits |
| Queue delivers message multiple times | Worker checks operation state and idempotency |
| Provider creates resource, call times out | Look up by external key/provider request ID |
| Provider succeeds, broker crashes before commit | Reconcile provider then complete mapping |
| Worker dies while holding lease | Lease expires and another worker claims |
| Secret retrieval fails | Do not create new credentials; retry or flag for investigation |

Last operation GET only reads state. Repeated polling must never create jobs or call the provider.

## 11. Designing Actionable Telemetry

Every lifecycle event should follow a stable schema. Suggested common fields:

| Field | Purpose |
|---|---|
| timestamp, level | Event time and severity |
| service.name, service.version | Broker build |
| event.name | Business action |
| request.id | HTTP request |
| trace_id, span_id | Distributed trace |
| platform.id | Authenticated foundation/cluster |
| tenant.id | Resolved tenant |
| service.instance.id | OSB instance |
| service.binding.id | OSB binding |
| operation.id, operation.type | Async operation |
| provider.name, provider.request.id | Provider interaction |
| outcome, duration_ms, retry_count | Outcome and performance |
| error.type, error.code | Normalized error |

Never log raw request/response bodies. Never put credentials, private keys, Authorization headers, or secrets into MDC. High-cardinality IDs can live in logs, but never as metric labels.

### 11.1. Lifecycle Event Names

Example stable event names:

- osb.request.received
- osb.request.rejected
- osb.provision.accepted
- osb.provision.started
- provider.request.sent
- provider.request.completed
- osb.provision.completed
- osb.binding.created
- osb.binding.revoked
- osb.deprovision.completed
- osb.operation.failed

Never embed instance IDs or tenant IDs in event names. Place them in dedicated fields for querying.

### 11.2. Correlation Across Workers

Request IDs link a single HTTP request; operation IDs link long-running lifecycles; trace IDs link spans within a trace. Workers may run in another pod after the HTTP request has finished, so operation/correlation metadata must be persisted in the database or queue message.

ThreadLocal-based MDC is not automatically safe across executors or message listeners. Use an appropriate TaskDecorator/context propagation and always clear/restore context after tasks. For reactive pipelines, use compatible Reactor context propagation rather than assuming ThreadLocal.

## 12. Metrics, SLIs, and SLOs

Choose metrics that answer operational questions, not merely request counts.

| SLI | Measurement | Example SLO Target |
|---|---|---|
| API availability | Valid requests without internal broker errors / total valid requests | 99.9% monthly |
| Provision completion | Provisions succeeding within threshold / accepted provisions | 95% within 5 minutes |
| Binding latency | Time from accept to ACTIVE | p95 under 10 seconds |
| Async operation age | Age of non-terminal operations | No normal operation exceeds 15 minutes |
| Provider error rate | Provider failures / provider calls | Per provider |
| Queue lag | Age of oldest unprocessed message | p95 under 60 seconds |
| Secret retrieval success | Successful secret reads / total valid reads | Per vault dependency |

These numbers are illustrative targets and must be tuned to your provider, plans, and product commitments. Do not count client-caused 4xx errors in the availability numerator/denominator as broker failures if the SLO excludes client errors.

### 12.1. RED and USE Signals

For APIs/services, monitor:

- **Rate:** request rate by endpoint and status.
- **Errors:** error rate broken down by validation, conflict, provider, and internal.
- **Duration:** p50/p95/p99 latency.

For dependencies/infrastructure, monitor:

- **Utilization:** CPU, memory, connection pools.
- **Saturation:** queue backlog, thread pool queues, DB pool waits.
- **Errors:** DB, queue, vault, and provider failures.

Never use instance ID, binding ID, or operation ID as metric labels due to high cardinality. Use platform, operation type, provider, and status class when values are bounded.

## 13. Distributed Tracing and Auditing

Traces should connect API requests, application services, databases, outbox publishers, workers, and provider adapters. Propagate trace context through queues using standard instrumentation. When an operation spans multiple traces, the operation ID remains the durable business key.

Audits must answer: who performed an action, on which tenant/resource, what action, whether allowed or denied, when, and with what outcome. Audits can be stored separately or written to an append-only sink with restricted access.

Never treat application logs as an immutable audit trail. Never store raw identity payloads or secrets in audits. Record normalized actor subject, platform, tenant, resource ID, decision, correlation ID, and timestamp.

## 14. Minimum Dashboards and Alerts

Dashboards should cover these groups:

1. API health: request rate, status distribution, latency.
2. Lifecycle: provision/update/bind/unbind/deprovision success and duration.
3. Async: queue lag, active operations, retries, terminal failures.
4. Provider: latency, timeouts, throttling, and error rate by provider.
5. Security: authentication failures, authorization denials, tenant mismatches, secret access anomalies.
6. Runtime: CPU, memory, restart counts, DB pools, thread pools.
7. Data integrity: orphaned resources, duplicate mappings, stuck reservations, and reconciliation drift.

Alerts should tie directly to action:

| Alert | Example Condition | First Action |
|---|---|---|
| Low broker availability | SLO burn rate exceeds threshold | Check ingress, pod readiness, and dependencies |
| Rising queue backlog | Oldest message exceeds threshold | Check workers, provider latency, and consumer errors |
| Rising provider timeouts | Timeout rate exceeds baseline | Check provider health, quotas, and network |
| Stuck operation | Operation state unchanged past threshold | Inspect provider state and worker lease |
| Tenant mismatch | Scope mismatch requests detected | Inspect platform identity/context and audits |
| Secret access denied | Vault errors increasing | Check workload identity, policies, and rotation |
| Rising pod restarts | CrashLoop/OOM | Inspect logs, memory, and startup dependencies |

Do not alert on every individual exception. Use rates, durations, severities, and burn rates to prevent alert fatigue.

## 15. Kubernetes Deployment Baseline

The broker should run with immutable images, a non-root user, resource requests/limits, probes, and an appropriate security context. API and worker components can be separate deployments to scale independently and grant distinct permissions.

Abbreviated Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker-api
  namespace: broker-system
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-broker-api
  template:
    metadata:
      labels:
        app: service-broker-api
    spec:
      serviceAccountName: service-broker-api
      containers:
        - name: broker
          image: registry.example.invalid/platform/service-broker:1.8.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: production
            - name: SPRING_DATASOURCE_URL
              valueFrom:
                secretKeyRef:
                  name: broker-database
                  key: jdbc-url
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 20
~~~

This manifest is a starting example. Production requires image digests, TLS ingress, NetworkPolicies, pod security settings, service account permissions, secret injection, and tuned probe settings. Never put passwords into literal env vars or commit plaintext Secret manifests.

### 15.1. Readiness vs. Liveness

- **Liveness** answers whether the process needs restarting because it is no longer functioning properly.
- **Readiness** answers whether the pod can receive new traffic.
- **Startup probes** protect slow-starting applications from premature liveness restarts.

Readiness may check minimal dependencies required by the API, while avoiding marking all pods unready simply because a secondary provider has a transient outage if the broker can still serve the catalog or other operations. Liveness must never depend on providers or perform side effects.

## 16. CI/CD Gates Before Deployment

The pipeline must generate evidence before modifying production.

| Gate | Check | Pass Condition |
|---|---|---|
| Compile/package | Build application | Build succeeds |
| Unit tests | Domain policies, state machines, validators | Zero failing tests |
| Integration tests | PostgreSQL/queue/provider test dependencies | Tests and migrations pass |
| Contract tests | OSB requests/responses and catalog | Contract compatible |
| Security tests | Auth, tenant isolation, redaction | Negative tests pass |
| Dependency scan | CVEs and license policies | No findings violating policy |
| Image scan | OS packages and application layers | No blocked critical/high findings |
| SBOM/provenance | Artifact inventory and build source | Generated and stored |
| Migration validation | Upgrade schema from currently running version | Expand migration passes |
| Deployment smoke | Readiness, catalog, one flow test | Smoke passes |
| Rollout health | Error rate, latency, restarts, queue lag | Within rollback thresholds |

Never ignore failing tests simply because unit tests passed. If integration tests cannot run because Docker is unavailable, the pipeline must fail or explicitly mark skipped per policy; never treat skipped as passed.

### 16.1. Expand-and-Contract Database Migrations

During rolling deployments, old and new pods may run simultaneously. Migrations should follow this sequence:

1. Expand: add tables/columns/indexes compatible with old code.
2. Deploy new code capable of reading both old and new shapes.
3. Backfill data in repeatable batches.
4. Switch reads/writes to the new schema.
5. Monitor and verify.
6. Contract: drop old columns/constraints only after zero consumers remain.

Never run destructive migrations before new code is ready and rollback plans are evaluated.

## 17. Release Readiness Checklist

Before letting the broker receive production traffic, verify:

- [ ] Platform authentication is enabled and invalid test credentials are rejected.
- [ ] Tenant isolation is tested across instance, binding, and operation endpoints.
- [ ] Originating identity/context is validated and does not replace authentication.
- [ ] TLS, ingress, and trusted proxy configurations are reviewed.
- [ ] Provider credentials adhere to least privilege.
- [ ] Secrets never appear in logs, traces, error responses, or queue payloads.
- [ ] Idempotency and concurrent lifecycle tests pass.
- [ ] Async operations have outbox, retries, leases, and reconciliation.
- [ ] Database migrations are compatible with rolling deployments.
- [ ] Catalog and plan IDs align with the active platform.
- [ ] Structured logs include platform/instance/binding/operation fields.
- [ ] Metrics, traces, dashboards, and alerts are operational.
- [ ] SLOs and error budgets are approved by owners.
- [ ] Kubernetes requests/limits, probes, RBAC, and NetworkPolicies are reviewed.
- [ ] Dependency/image scans and SBOM gates pass.
- [ ] Backup/restore has been verified.
- [ ] Runbooks and on-call ownership are clear.
- [ ] Canary and rollback criteria are defined.
- [ ] Post-deploy smoke tests and post-rollout reconciliation exist.

A release should never be marked ready merely because the Deployment has all replicas up. Application contracts, dependencies, security, and operations must all be verified.

## 18. Runbook: Provider Outage

When a provider times out or returns mass errors:

1. Check provider error rates and latency by provider/region.
2. Check networking, credential expiration, provider quotas, and rate limits.
3. Identify operations in RUNNING/RETRYING states and queue lag.
4. Temporarily reduce concurrency or trip a circuit breaker per policy if the provider is overloaded.
5. Never delete reservations or mark FAILED based solely on timeouts.
6. Reconcile provider resources by external key/provider request ID.
7. Once the provider recovers, let workers retry with exponential backoff and jitter.
8. Verify operations reach terminal states with zero duplicate resources.

Never retry indefinitely. Retry budgets and maximum ages must be configured per operation type.

## 19. Runbook: Queue Backlog or Worker Failure

When backlog grows:

- Check consumer count, worker restarts, and the dead-letter queue.
- Distinguish pending messages from poison messages.
- Check DB connection pools and provider latency.
- Check expired leases and operations held too long.
- Scale workers within provider concurrency limits.
- Never purge queues to reduce backlog without understanding message ownership.
- For schema-broken messages, quarantine them and record event IDs for investigation.
- After recovery, reconcile the operation store against provider inventory.

If a worker crashes after provider success, reconciliation must identify the existing resource before rerunning create.

## 20. Runbook: Suspected Credential Exposure

If logs, traces, or responses may have contained a secret:

1. Identify the secret type, secret reference, timeframe, and exposure scope.
2. Restrict access to the affected logs/traces.
3. Identify affected bindings or provider accounts.
4. Rotate/revoke credentials in an order that preserves management access to resources.
5. Update secret references and verify consumer connectivity.
6. Delete or restrict copies of the data per incident policy and retention rules.
7. Inspect log pipelines, debug levels, and code paths causing the leak.
8. Add regression tests to prevent recurrence.
9. Audit the incident and confirm old credentials no longer work.

Never delete audit evidence needed for investigation before the incident owner specifies how evidence must be preserved.

## 21. Runbook: Release Rollback

Rollback is safe only when the old version is compatible with the database and state already written by the new version.

Before rolling back:

- Identify which schema changes ran.
- Check in-flight operations and worker queues.
- Determine whether new fields/states exist that old code does not understand.
- Pause mutations if needed to prevent split-brain.
- Maintain a single writer per resource.
- If the schema was expanded only, old code can keep running; if contracted/destructive, do not auto-rollback.
- Check secret rotations and provider mappings.
- Shift traffic according to routing policy.
- Monitor SLOs, queues, and lifecycle smoke tests after rollback.

If the new version already wrote incompatible state, a forward fix is usually safer than a blind rollback.

## 22. Capstone Practice Scenario

Execute the following phases in a test/staging environment with a provider sandbox.

### Phase A — Threat Model and Baseline

1. Draw data flows from Cloud Foundry/Kubernetes to the broker, database, queue, vault, and provider.
2. List assets to protect: platform credentials, binding secrets, provider tokens, tenant mappings, and operation records.
3. Identify trust boundaries and attacker scenarios: spoofed identity, cross-tenant access, replay, secret leakage, provider abuse.
4. Write the security baseline and map each control to a test or configuration.
5. Review provider IAM/RBAC for least privilege.

**Deliverable:** concise threat model, security control matrix, and list of risk owners.

### Phase B — Hardening the Application

1. Enable platform authentication.
2. Validate OSB API version, originating identity, and context.
3. Implement tenant/resource authorization on all endpoints.
4. Protect secrets using vault references.
5. Standardize error mapping and redaction.
6. Verify idempotency, unique constraints, and state transitions.
7. Add audit events for allow/deny decisions and lifecycle mutations.

**Deliverable:** security configuration, hardened code paths, and test report.

### Phase C — Observability

1. Standardize the structured log schema.
2. Propagate request IDs, trace context, and operation IDs.
3. Add metrics for API, lifecycle, providers, and queues.
4. Define SLIs/SLOs.
5. Create dashboards and alerts.
6. Verify no secrets or high-cardinality metric labels exist.
7. Write queries to trace a lifecycle by platform + instance + operation.

**Deliverable:** telemetry schema, dashboard screenshots/exports, and alert rules.

### Phase D — Kubernetes and CI/CD

1. Build an immutable image and generate an SBOM.
2. Configure non-root, resource limits, probes, service accounts, and RBAC.
3. Configure TLS ingress, network policies, and secret injection.
4. Add integration/contract/security tests to the pipeline.
5. Run dependency and image scans.
6. Validate expand-and-contract database migrations.
7. Deploy canary and run smoke tests.
8. Expand rollout only when health gates pass.

**Deliverable:** deployment manifests, pipeline configuration, gate results, and rollout record.

### Phase E — Incident Simulation

Simulate at least three scenarios:

- Provider timeout after creating a resource.
- Worker restarted while messages are in the queue.
- Tenant sends a request accessing another tenant's binding.

For each scenario, record the detection signal, logs/traces queried, runbook actions, recovery outcome, and regression tests.

**Deliverable:** incident timeline, runbook execution record, and additional tests.

## 23. Acceptance Criteria

The capstone is considered complete when a reviewer can verify these conditions:

| Area | Acceptance Criterion |
|---|---|
| Security | Unauthenticated requests are rejected before side effects |
| Tenant isolation | Zero cross-tenant access to instances/bindings/operations |
| Secret safety | Zero secrets in logs, traces, error responses, or messages |
| Idempotency | Retries/concurrent requests create no duplicate resources |
| Async recovery | Provider timeouts/worker restarts recover cleanly |
| Observability | A lifecycle can be queried by platform, instance, and operation |
| SLO | SLIs, SLOs, dashboards, and alerts have assigned owners |
| Kubernetes | Probes, resources, RBAC, TLS, and secret injection verified |
| CI/CD | Test, scan, migration, and smoke gates have saved results |
| Rollout | Canary, go/no-go, and rollback criteria are explicit |
| Operations | Runbooks exist for provider outages, queue backlogs, secret incidents, and rollbacks |

Reviewers should require concrete evidence: test output, policies/configurations, telemetry queries, deployment state, and runbook records. Documentation stating that the system is "secure" without negative tests or configuration evidence is insufficient.

## 24. Minimum Required Test Suite

| Test | Expectation |
|---|---|
| Invalid platform credentials | 401, zero provider calls |
| Tenant context mismatch | Rejected, no resource read/write |
| Cross-tenant binding retrieve | No credentials leaked |
| Spoofed originating identity | Untrusted unless traversing trust boundary |
| Malformed parameters | 400 per contract, zero side effects |
| Unsupported OSB API version | Precondition error per contract |
| Duplicate provision with same intent | Single instance/provider resource |
| Duplicate provision with different intent | Conflict |
| Concurrent bind | Single binding/principal |
| Provider timeout after create | Reconciliation finds the created resource |
| Worker redelivery | Operation does not repeat side effects |
| Secret redaction | Output contains no canary secrets |
| MDC cleanup | Subsequent requests do not inherit stale context |
| Migration compatibility | Old/new code does not break schema during rollout |
| Readiness | Pod receives traffic only when mandatory dependencies are ready |
| Rollback | Never creates dual writers or loses mappings |

Use Testcontainers for databases/queues/Redis when real behavior needs verification. Use HTTP stubs for deterministic provider failure scenarios; use sandbox tests for cloud behaviors not fully modeled by emulators.

## 25. Common Mistakes That Make Releases Unsafe

| Mistake | Impact | Remedy |
|---|---|---|
| Enabling authentication without checking tenant ownership | Cross-tenant access | Per-resource authorization |
| Trusting originating identity as a token | Identity spoofing | Platform auth and trusted ingress |
| Logging full binding responses | Credential exposure | Field allowlists and redaction |
| Non-idempotent provider retries | Duplicate resources/principals | External keys and reconciliation |
| Worker consuming messages without persisting operation state | Loss of recoverability | Outbox and operation store |
| Liveness depending on providers | Cascading pod restarts during provider outages | Separate liveness and readiness |
| Missing queue lag alerts | Operations stay stuck indefinitely | SLOs/alerts for backlog and operation age |
| Metric labels containing instance IDs | Cardinality explosion | Put IDs in logs/traces |
| Testing only H2 when production uses PostgreSQL | Missed migration/transaction bugs | Testcontainers with real engine |
| Rolling back after destructive migration | Old broker cannot read state | Expand-and-contract and forward-fix plan |
| CI skipping security scans | Vulnerable artifacts released | Policy-enforced release gates |
| Missing runbooks | Ad-hoc recovery, prolonged incidents | Practice and update runbooks |

## 26. Handover Package for Production Owners

Assemble the following artifacts for reviewers and on-call engineers:

1. Architecture diagrams and trust boundaries.
2. Threat model and security control matrix.
3. Authentication/authorization policies and provider permission review.
4. Secret inventory, rotation owners, and recovery procedures.
5. OSB lifecycle state machines and idempotency design.
6. Structured logging schema and event catalog.
7. Metric definitions, SLIs/SLOs, dashboards, and alert rules.
8. Kubernetes manifests and deployment configuration.
9. CI/CD pipeline gates, SBOMs, and scan reports.
10. Database migration plan and rollback compatibility notes.
11. Integration/contract/security test results.
12. Runbooks and incident simulation records.
13. Release decision, approvers, and go/no-go evidence.

Never include credentials or private keys in the handoff package. Secrets are referenced strictly by secret reference and access owner/procedure.

## 27. Final Checklist

- [ ] Platform identity is authenticated and bound to platform scope.
- [ ] Originating identity/context is parsed, validated, and used appropriately.
- [ ] Tenant/resource authorization covers every endpoint.
- [ ] Provider adapters use least-privilege identities.
- [ ] Secrets have vault references, rotation, and auditing.
- [ ] Structured logs contain no unnecessary secrets/PII.
- [ ] Metrics do not use high-cardinality IDs as labels.
- [ ] Traces and operation IDs link the async lifecycle.
- [ ] SLIs/SLOs have targets, owners, and alerts.
- [ ] Idempotency and recovery are verified by integration tests.
- [ ] Kubernetes deployments have TLS, RBAC, probes, resources, and network controls.
- [ ] CI/CD has unit, integration, contract, security, image, and migration gates.
- [ ] Backup/restore and rollback have been rehearsed.
- [ ] Runbooks are executable by on-call engineers.
- [ ] Reviewers have evidence for every acceptance criterion.

A production-ready service broker is a system that faithfully implements the OSB contract, protects resource ownership, recovers when providers or workers fail, and provides clear signals for operators to make decisions. This capstone connects security hardening, telemetry, Kubernetes deployment, and release gates into a reviewable workflow. When every criterion is backed by tests, configuration, or operational evidence, Spring Cloud Service Broker has a solid foundation for safe deployment and sustained quality once production traffic begins.
