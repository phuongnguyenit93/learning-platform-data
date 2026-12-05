# Audit Logging, Sensitive Data Redaction, and Attack Surface Reduction

A Spring Cloud service broker sits between the platform and resource-providing systems. The broker receives requests to read the catalog, provision, update, bind, unbind, or deprovision service instances, while also holding tenant info, mappings to provider resources, credentials, and operation state. Therefore, the broker must protect public APIs, internal data, authentication information, and outbound calls.

Three complementary control groups reinforce one another:

- **Audit logging:** Recording who or which component performed what action, on which resource, when, and with what outcome.
- **Redaction:** Preventing passwords, tokens, private keys, credentials, and sensitive data from appearing in logs, audit events, traces, or error responses.
- **Attack surface reduction:** Exposing only required endpoints and permissions, restricting network access, configuration, dependencies, and actions the broker can execute.

Audit logs support investigation and accountability; redaction lowers data exposure risk; hardening shrinks an attacker's ability to reach or exploit the system. A secure broker must implement all three under a unified threat model and operational policy.

## 1. Identifying Data and Assets Requiring Protection

Before designing auditing and logging, list the assets managed by the broker. Not all data in a request carries the same sensitivity.

| Asset | Example | Risk If Exposed or Modified |
|---|---|---|
| Broker credentials | Basic Auth secrets, client secrets, API tokens | Attackers call broker APIs without authorization |
| Provider credentials | Cloud access keys, client certificates, kubeconfig tokens | Unauthorized access or destruction of infrastructure resources |
| Binding credentials | Database passwords, URIs with passwords, access tokens | Unauthorized apps or actors access backing services |
| Tenant context | Organization, space, project, tenant ID | Leaks relationships between customers and resources |
| Resource mappings | OSB instance ID, provider resource ID, account, region | Targeted attacks on specific resources or erroneous operations |
| Operation state | Provision, update, deprovision operations | Corrupts service state and lifecycle |
| Audit history | Actor, action, timestamp, outcome | Loss of investigative capability or non-repudiation |
| Service parameters | Database names, network settings, user metadata | May contain personal data or user-entered secrets |

Distinguish identification data from authentication secrets. An instance ID or tenant ID may not be a secret, yet still be sensitive under organizational policy. A provider resource ID helps operators locate resources, so restrict read access and avoid placing it in high-cardinality metric labels.

A helpful rule is classifying data into public, internal, confidential, and secret. Each tier should specify where it may be stored, who may read it, retention duration, and how it may appear in logs.

## 2. Distinguishing Application Logs, Audit Logs, and Security Events

These three record types are often used together but serve different purposes.

| Type | Purpose | Example |
|---|---|---|
| Application log | Diagnosing execution flows and technical errors | Provider call timed out, retry attempt |
| Audit log | Recording business-significant and accountable actions | Operator requested deprovisioning an instance |
| Security event | Recording events tied to authentication, authorization, or attack indicators | Repeated authentication failures, denied access |

A log line stating `"request received"` is not sufficient as an audit record. Audits require actor, action, target, timestamp, outcome, and correlation reference. Conversely, audit logs must not become a copy of the entire application log.

Examples:

- Application log: provider adapter received HTTP 503 and will retry in 2 seconds.
- Audit log: platform submitted a provision request for instance X; broker accepted operation Y.
- Security event: invalid client credentials when calling a broker endpoint.

Separating these record types lets you set appropriate retention, access permissions, and detail levels. Application logs can be high-volume; audit logs typically require integrity and policy-driven retention; security events may require near-real-time alerting.

## 3. Designing Structured Audit Events

Audit events should follow a stable schema so they can be searched, aggregated, and reconciled. An event may contain:

| Field | Meaning |
|---|---|
| `event_id` | Unique ID of the audit event |
| `occurred_at` | Timestamp when the event occurred |
| `actor_type` | `PLATFORM`, `USER`, `OPERATOR`, `SYSTEM`, or `WORKER` |
| `actor_id` | Verified actor identifier |
| `action` | `PROVISION`, `UPDATE`, `BIND`, `UNBIND`, `DEPROVISION`, `LOGIN`, or `CONFIG_CHANGE` |
| `target_type` | `SERVICE_INSTANCE`, `SERVICE_BINDING`, `PLAN`, or `BROKER_CONFIG` |
| `target_id` | Target ID matching data classification policy |
| `tenant_ref` | Verified tenant reference |
| `outcome` | `ACCEPTED`, `SUCCEEDED`, `FAILED`, or `DENIED` |
| `reason_code` | Standardized reason code |
| `operation_id` | Related operation if any |
| `correlation_id` | ID linking related logs and traces |
| `source` | Component or endpoint emitting the event |
| `schema_version` | Audit schema version |

Example event with secret data stripped:

~~~json
{
  "event_id": "aud-01JQ8N6R",
  "occurred_at": "2026-11-27T10:30:15Z",
  "actor_type": "PLATFORM",
  "actor_id": "platform-prod-01",
  "action": "PROVISION",
  "target_type": "SERVICE_INSTANCE",
  "target_id": "instance-7f2a",
  "tenant_ref": "tenant-hmac-4b91",
  "outcome": "ACCEPTED",
  "reason_code": "ASYNC_OPERATION_ACCEPTED",
  "operation_id": "op-93d1",
  "correlation_id": "corr-a82c",
  "source": "osb-provision-handler",
  "schema_version": 1
}
~~~

Audit events must never contain passwords, tokens, full request bodies, or full provider responses. If a parameter must be stored for investigation, clearly define its purpose, classify it, and restrict read access.

Actors must come from the authenticated identity or trusted internal metadata. Never treat a client-supplied `actor_id` field as proof of identity.

## 4. Recording Actions Across the OSB Lifecycle

Auditing must reflect significant broker operations, not just HTTP requests.

| Action | When to Record |
|---|---|
| Catalog access | When access tracking or abuse detection is needed; avoid logging every read if volume is huge |
| Provision | When the request is accepted, when the provider creates the resource, and when the operation ends |
| Update | When changing plan/parameters starts and when the result is verified |
| Bind | When the binding is created and credentials/endpoints are issued |
| Unbind | When access permissions or attachments are revoked |
| Deprovision | When requested, when the provider deletes the resource, and when completed |
| Authentication | When authentication fails or exhibits anomalous patterns |
| Authorization | When an action is denied due to tenant or insufficient permissions |
| Configuration change | When catalog, provider routing, quotas, or policies change |
| Administrative action | When an operator executes a retry, reconciliation, or manual intervention |

For asynchronous operations, record at least two distinct milestones:

1. Request accepted by the broker and operation ID created.
2. Operation completed or failed after worker processing.

Important transitions such as provider request submitted, resource ready, or recovery required can also be recorded. Avoid writing audit events for every polling tick unless it adds investigative value; use application logs and metrics for high-frequency polling steps.

Never record a `SUCCEEDED` audit event merely because the provider returned HTTP 202. The broker marks success only when resource state satisfies completion criteria.

## 5. Coupling Audits with Operation Journals and Transactional Outboxes

Audit records must survive broker restarts or worker message redelivery. When auditing is mandatory for a business change, coordinate writing the audit record transactionally with the corresponding data change.

Example upon accepting provision:

~~~text
BEGIN TRANSACTION
  INSERT service_instance (state = PROVISIONING)
  INSERT broker_operation (state = ACCEPTED)
  INSERT audit_event (action = PROVISION, outcome = ACCEPTED)
  INSERT outbox_event (type = ProvisionRequested)
COMMIT
~~~

Only after commit does the broker return HTTP 202 if the platform accepted an asynchronous operation. If the transaction rolls back, the operation, audit event, and outbox event are all treated as unaccepted.

When the worker finishes:

~~~text
BEGIN TRANSACTION
  UPDATE service_instance (state = ACTIVE)
  UPDATE broker_operation (state = SUCCEEDED)
  INSERT audit_event (action = PROVISION, outcome = SUCCEEDED)
COMMIT
~~~

A transactional outbox forwards events to queues without creating a gap between database commit and publishing. Audit events can be written in the same transaction or emitted through the outbox to an audit sink. If the audit sink lives outside the database, design dedicated retries and dead-letter handling; never assume an HTTP call to a SIEM commits atomically with the broker database.

Never keep mandatory audits solely inside an in-memory listener. The process can crash after commit before the listener dispatches the event. If an event listener wakes a publisher, the database outbox must remain the durable source of truth.

## 6. Ensuring Audit Integrity and Verifiability

Audit logs are useful only if privileged operators cannot quietly edit or delete history without leaving traces.

Measures that can be combined:

- Use a dedicated database account for audit writes; normal application accounts lack `UPDATE` or `DELETE` privileges on written records.
- Use append-only tables or insert-only APIs.
- Ship audit copies to an independent storage system under separate administrative control.
- Use storage with retention locks or WORM when compliance demands it.
- Attach digital signatures or hash chains if tamper detection is required.
- Synchronize clocks across the broker, database, and logging systems.
- Audit configuration, permission, and retention policy changes themselves.

A hash chain can be computed from the current event and the previous event's hash:

~~~text
event_hash = H(previous_hash || canonical_event)
~~~

This helps detect mid-chain modifications or deletions if the anchor hash is protected. However, hash chains alone are insufficient if the same attacker can rewrite all events and recompute all hashes. Store checkpoints or hash copies in a system with independent administrative control.

Never claim audits are immutable solely because tables lack a DELETE endpoint. Anyone with direct database or storage privileges can still alter data without additional safeguards.

## 7. Time Synchronization and Event Ordering

Audits require trustworthy timestamps to reconstruct action sequences. Best practices:

- Use UTC timestamps in a standardized format.
- Synchronize hosts using NTP or a managed time service.
- Store both occurrence time and persistence time when those timestamps differ.
- Use operation sequences or aggregate versions when ordering events on the same instance.
- Never rely solely on timestamps to determine order when multiple nodes write concurrently.

For example, a worker might process an event later yet record a timestamp from a skewed clock. A monotonically increasing sequence number or version per instance establishes valid transitions.

Correlation IDs link logs within a single request; operation IDs link requests and workers across an operation's lifecycle. Neither replaces the unique event ID of each audit record.

## 8. Redacting Sensitive Data Before Logging

The foremost rule is never letting secrets enter the logging pipeline in the first place. Redaction is an additional safeguard, not an excuse to log full requests and try masking them afterward.

Data that must routinely be stripped or masked:

- `Authorization` headers, Basic Auth passwords, and bearer tokens.
- API keys, OAuth refresh tokens, client secrets.
- Database passwords, JDBC URLs with credentials, and connection strings.
- Private keys, certificate private material, and kubeconfig tokens.
- Binding credentials, access tokens, and privileged signed URLs.
- Cookies, session IDs, and CSRF tokens.
- Request parameters that may contain personal data or secrets.
- Provider response bodies that may echo credentials.

Redaction example:

~~~text
Authorization: Bearer [REDACTED]
password: [REDACTED]
client_secret: [REDACTED]
private_key: [REDACTED]
database_url: jdbc:postgresql://db.internal:5432/orders
~~~

If you need to know whether a secret changed, store a fingerprint generated via HMAC using a separately managed key. Never use unkeyed hashes for low-entropy passwords or tokens, as log readers could brute-force values. Typically, the broker does not need secret fingerprints in audits; recording the secret reference or secret version suffices.

## 9. Allowlists Beat Denylists for Request Logging

A dangerous practice is serializing entire requests and running regexes to replace keys named `password` or `token`. Secrets can appear under other names, nested inside objects, in URLs, nested JSON, or exception messages.

Prefer an allowlist of fields permitted for logging:

~~~java
public record SafeProvisionLog(
        String serviceInstanceId,
        String serviceId,
        String planId,
        String correlationId) {
}

SafeProvisionLog safe = new SafeProvisionLog(
        command.serviceInstanceId(),
        command.serviceId(),
        command.planId(),
        correlationId);

log.info("Provision request accepted: {}", safe);
~~~

This example logs only selected fields. Never log raw commands if commands carry open `parameters` or may contain credentials.

If key-based redaction is unavoidable, handle nested objects, collections, headers, query strings, and exception messages. Simple regexes over JSON strings are rarely reliable. Redaction must happen before data reaches appenders, tracing exporters, or external log collectors.

## 10. Redaction in Structured Logging

Structured logging lets systems analyze events by field rather than parsing free-form strings. However, structured logging does not automatically make data safe.

An appropriate log record:

~~~json
{
  "timestamp": "2026-11-27T10:30:15Z",
  "level": "INFO",
  "event": "broker.provision.accepted",
  "service_instance_id": "instance-7f2a",
  "service_id": "postgres-service-id",
  "plan_id": "postgres-production-plan-id",
  "operation_id": "op-93d1",
  "correlation_id": "corr-a82c",
  "provider": "cloud-postgres"
}
~~~

What not to log:

~~~json
{
  "event": "broker.binding.created",
  "username": "orders_app",
  "password": "actual-database-password",
  "authorization": "Bearer actual-token",
  "full_request": "..."
}
~~~

Rules should be enforced consistently in logging libraries or wrappers:

- Accept only sanitized DTOs for logging.
- Maintain an explicit allowlist of permitted fields.
- Redact sensitive headers in HTTP client/server logging.
- Disable body logging on endpoints handling secrets unless clearly justified.
- Control exception serialization.
- Test log output using synthetic data containing secret markers.

Do not rely on log collector configuration to mask secrets after logs leave the process. Secrets may already have been written to local files, buffers, consoles, or agents before reaching the collector.

## 11. Protecting Binding Credentials and the Secret Store

When binding a database, the broker may create a username/password or token and return credentials to the platform. These values are typically stored on the platform or forwarded to applications.

Key principles:

- Generate sufficiently strong credentials using a secure random source.
- Issue per-binding credentials when supported by the backing service.
- Return credentials only in required binding responses.
- Never write binding responses to application logs or audits.
- Never store plaintext passwords in the `service_binding` table.
- Store secrets in a secret manager and keep only secret references in the database.
- Revoke credentials on unbind.
- Rotate credentials per policy and audit rotation events without logging secret values.
- Restrict secret read permissions by service account and tenant scope.

Example binding record storing only a reference:

~~~json
{
  "binding_id": "binding-456",
  "service_instance_id": "instance-7f2a",
  "secret_reference": "secret://broker/bindings/binding-456",
  "state": "ACTIVE"
}
~~~

Secret references can also be sensitive if they expose tenant structure or naming schemes. Enforce appropriate read permissions and omit them from public responses if the platform does not need them.

## 12. Preventing Data Leaks Through Error Responses

When a provider or database fails, exception messages can contain URLs, accounts, queries, request bodies, or credentials. Never return those raw messages to the platform.

Separate two payloads:

- Public error: stable error code, brief description, and correlation ID if needed.
- Internal diagnostic: exception cause, provider error code, controlled stack trace, and non-sensitive context.

Example response:

~~~json
{
  "error": "ServiceUnavailable",
  "description": "The service provider is temporarily unavailable. Reference: corr-a82c"
}
~~~

Internal logs can capture provider error codes and operation IDs while still applying redaction. Never put stack traces in `description`, and never return internal hostnames or configuration file paths.

Also control data returned from validation errors. If an error message echoes user-supplied input, that input may contain secrets or malicious payloads. Construct messages by field name and reason code rather than echoing full values.

## 13. Authentication and Authorization on OSB Endpoints

A service broker must authenticate platform clients before allowing endpoint access. The exact mechanism depends on the platform and broker deployment—such as HTTP Basic Authentication, mTLS, or another platform-supported authentication mechanism.

Principles:

- Permit connections only over TLS in deployed environments.
- Store broker credentials in a secret manager or secret management system.
- Never share credentials across development, staging, and production environments.
- Rotate credentials and record audit metadata for each rotation.
- Scope permissions per client or platform if the broker serves multiple platforms.
- Apply rate limiting and monitor failed authentications.
- Return authentication errors per contract and security policy without revealing which credential element was wrong.

Authentication verifies only the caller. Authorization must still check whether the caller is permitted to act on the specific service instance, binding, or tenant. Never trust a tenant ID in the request body as proof of ownership.

For every lifecycle request, the broker must verify instance mapping, verified tenant context, service/plan, and current state. An unguessable instance ID does not replace authorization.

## 14. Limiting Endpoint Surface and Management Interfaces

Expose only the endpoints that the platform or operators genuinely need.

For the OSB API:

- Expose only routes matching supported API versions.
- Protect catalog and lifecycle endpoints per platform requirements.
- Never expose repositories, debug controllers, or internal worker endpoints on public networks.
- Restrict HTTP methods per contract.
- Validate content types, body sizes, and request parsing.
- Configure appropriate timeouts and rate limits.
- Never allow direct provider API access through a generic proxy endpoint.

For Spring Boot Actuator, expose only essential management endpoints. Endpoints like `env`, `configprops`, `heapdump`, `threaddump`, or `mappings` can reveal sensitive details or internal structure. If health checks are needed, expose minimal `health`/`info` per policy; protect the management port with dedicated network policies, authentication, and firewalls.

Avoid running management endpoints in the same public network zone as the OSB API whenever they can be separated. Disable debug modes and experimental endpoints before production deployment.

## 15. Protecting Provider Integrations and Preventing SSRF

Provider adapters frequently call URLs or APIs of cloud providers, Kubernetes APIs, or internal systems. This boundary must be controlled to prevent Server-Side Request Forgery (SSRF) and unauthorized network access.

Principles:

- Obtain provider endpoints from managed configuration, never arbitrary URLs from request parameters.
- Use allowlists of hostnames, schemes, and ports when configuring providers.
- Never let users submit callback URLs or image references that the broker fetches without validation.
- Block access to metadata endpoints or architecture-disallowed link-local/private addresses.
- Validate DNS resolution and redirects if the HTTP client can follow redirects.
- Restrict network egress to required provider endpoints.
- Enforce timeouts, response size limits, and TLS certificate validation.
- Never disable hostname verification to "quick-fix" a TLS error.

If the broker supports multiple providers, each adapter should maintain its own endpoint configuration and network policy. A misconfiguration in one adapter must not let platform requests cause the broker to call arbitrary addresses.

## 16. Least Privilege for Provider Credentials

Brokers typically need rights to create, update, and delete resources on providers. Never grant full cloud-account admin rights if only one service type needs management.

Example:

| Adapter | Permissions to Restrict To |
|---|---|
| Managed PostgreSQL | Create, read, modify, and delete database instances in the permitted project/region |
| Kubernetes database operator | Create and manage only the specific Custom Resource in permitted namespaces |
| Object storage | Create buckets/prefixes, configure policies, and delete within managed scope |
| Log ingestion | Create endpoints/tokens and revoke corresponding bindings |

Separate credentials by environment, provider, and workload type when appropriate. Use workload identity or short-lived credentials if supported by the provider. Never store long-lived keys in `application.yml` or source control.

If one broker manages multiple tenants, decide whether to use a shared provider account or separate accounts per tenant. Regardless of model, adapters must check the tenant-to-provider-scope mapping before calling the provider.

## 17. Restricting Database Access and Internal Data

The broker database stores instance mappings, operation state, binding references, audits, and possibly tenant metadata. Enforce:

- Runtime database accounts hold only required privileges on the application schema.
- Migrations use a separate account rather than runtime credentials with broad DDL privileges.
- Audit tables grant insert-only access separately and restrict updates/deletes.
- Secrets are never stored in plaintext inside business tables.
- Encrypt connections to databases and storage.
- Encrypt backups and restrict restore permissions.
- Enforce tenant-scoped queries in the service layer and, where appropriate, database row-level security.
- Use prepared statements or ORM parameter binding to prevent SQL injection.

Do not rely solely on repositories taking an instance ID to guarantee tenant isolation. Queries must bind both instance ID and verified tenant scope. For updates/deletes, verify affected row counts and state transitions to avoid altering out-of-scope resources.

## 18. Limiting Requests, Abuse, and Resource Exhaustion

Brokers can be abused through oversized requests, high request rates, or continuous resource creation. Controls to consider:

- Limit HTTP body size and parameter counts.
- Limit bindings per instance or tenant.
- Rate limit by client, tenant, and operation type.
- Cap concurrency of provider calls and workers.
- Set quotas on active in-flight operations.
- Apply timeouts and bulkheads so slow providers cannot exhaust thread/connection pools.
- Use backpressure in reactive pipelines.
- Bound retry counts and total retry duration.
- Reject deeply nested payloads or oversized collections.
- Monitor failed request counts and anomalous patterns.

Rate limits and quotas serve different goals. Rate limits control request velocity; quotas control allocated resource volume. Both are needed to curb a single client exhausting processing capacity or cloud resources.

Do not return overly detailed errors for rate-limited requests if that helps attackers probe internal limits. Return a consistent message and log the reason code in security logs.

## 19. Securing Configuration, Dependencies, and Supply Chain

Attack surfaces also arise from configuration and dependencies.

- Never commit secrets to repositories or sample configuration files.
- Use secret managers with access control.
- Separate configuration by environment; production never inherits development credentials.
- Pin or manage dependencies via an appropriate BOM/lock strategy.
- Track CVEs and update Spring, Reactor, HTTP clients, database drivers, and provider SDKs.
- Scan dependencies and container images in CI.
- Use minimal, up-to-date base images and run containers as a non-root user.
- Restrict Linux capabilities and filesystem write access.
- Sign and verify artifact provenance per organizational policy.
- Protect deployment pipelines, registries, and configuration-change permissions.

A provider SDK often wields broad cloud API privileges. A vulnerability or compromised dependency can turn the broker into an infrastructure pivot point. Therefore, manage dependencies, build permissions, and deploy permissions alongside runtime security.

## 20. Protecting Log and Audit Storage

Audit logs contain details about actors, tenants, resources, and actions. If every operator can read every audit record, logs become a data-leak vector.

Enforce:

- RBAC for viewing, searching, exporting, and managing retention.
- Separating audit-write permissions from deletion or retention-modification permissions.
- Encryption in transit and at rest.
- Restricting access by tenant or job scope where appropriate.
- Auditing audit-read/export actions when required.
- Shipping copies to independent storage.
- Setting retention based on purpose, regulations, and contracts.
- Deleting or anonymizing data after valid retention expires.
- Testing backups and recovery procedures.

Do not retain data indefinitely merely because it might aid investigations. Balance audit requirements with data minimization principles and retention policies.

## 21. Example AuditService Implementation in Spring

Define a DTO containing only permitted audit fields:

~~~java
public record AuditEvent(
        String eventId,
        Instant occurredAt,
        String actorType,
        String actorId,
        String action,
        String targetType,
        String targetId,
        String tenantReference,
        String outcome,
        String reasonCode,
        String operationId,
        String correlationId) {
}
~~~

A service recording events:

~~~java
@Service
public class AuditService {

    private final AuditEventRepository repository;
    private final Clock clock;

    public AuditService(
            AuditEventRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public void record(AuditCommand command) {
        AuditEvent event = new AuditEvent(
                UUID.randomUUID().toString(),
                clock.instant(),
                command.actorType(),
                command.actorId(),
                command.action(),
                command.targetType(),
                command.targetId(),
                command.tenantReference(),
                command.outcome(),
                command.reasonCode(),
                command.operationId(),
                command.correlationId());

        repository.save(event);
    }
}
~~~

This is a simple example. In production applications, decide which transaction `AuditService` participates in. For mandatory audits tied to a business change, persist the event in the same transaction or via an outbox. If `AuditService` only publishes through an in-memory executor, the process can terminate before the event is persisted.

`Clock` is injected to simplify time testing and avoid direct coupling to the system clock in business logic. Actor and tenant references must be populated from the verified security context.

## 22. Example Redaction and Testing for Zero Secret Leakage

Create a dedicated log DTO for binding requests:

~~~java
public record SafeBindingLog(
        String serviceInstanceId,
        String bindingId,
        String serviceId,
        String planId,
        String correlationId) {
}

SafeBindingLog safeLog = new SafeBindingLog(
        request.serviceInstanceId(),
        request.bindingId(),
        request.serviceId(),
        request.planId(),
        correlationId);

log.info("Service binding requested: {}", safeLog);
~~~

Never serialize `BindingResponse` because responses may contain usernames, passwords, certificates, or tokenized URLs.

Redaction tests should use easily searchable markers:

~~~text
password = TEST_SECRET_9f3a
token = TEST_TOKEN_8b21
~~~

After running test requests, inspect all log outputs and confirm markers never appear. Check all of:

- Application logs.
- HTTP request/response logging.
- Exception messages.
- Trace span attributes.
- Audit events.
- Test reports and CI artifacts.

Do not merely assert that a string was replaced with `[REDACTED]`; verify that the original secret never appears in any sink whatsoever.

## 23. Incident Response Workflow When Credential Exposure Is Detected

If a secret appears in logs or audits, simply deleting the log line does not eliminate risk because copies may already have been shipped to collectors, backups, or search indices.

Response workflow should include:

1. Identify secret type, scope, and potential exposure window.
2. Revoke or rotate the credential at the provider/platform.
3. Inspect audit and access logs for anomalous usage.
4. Restrict access to logs containing exposed data.
5. Handle copies in log storage, backups, and exports per incident response policy.
6. Identify the logging source: request logger, exception, binding response, or provider SDK.
7. Fix redaction/allowlists and add regression tests.
8. Audit the rotation/revocation, recording only secret reference or version, never the new secret value.
9. Assess impact across tenants and resources.
10. Close the incident after verifying the old credential no longer works and exposed data has been handled per policy.

Never paste exposed secret values into tickets, chat, or incident reports. Reference them by secret reference, keyed fingerprint, or incident ID.

## 24. Threat Modeling for a Service Broker

A practical way to review security is listing assets, actors, trust boundaries, and attack paths.

| Actor or Component | Threat | Primary Control |
|---|---|---|
| Platform client | Stolen credentials, forged requests | TLS, authentication, rotation, rate limits |
| Tenant/user | Accessing another tenant's instances | Authorization, tenant scoping, auditing |
| Application consumer | Misusing binding credentials | Per-binding credentials, secret store, revocation |
| Provider API | Outages, malicious responses, or timeouts | Adapter validation, timeouts, bounded retries |
| Malicious parameters | SSRF, injection, resource exhaustion | Schema validation, allowlists, size limits |
| Operator | Unauthorized config changes or audit tampering | RBAC, separation of duties, audit integrity |
| Compromised dependency | Code execution or provider credential theft | Dependency scanning, least privilege, image hardening |
| Log pipeline | Audit leakage or tampering | Redaction, encryption, immutable copies, access control |

Use STRIDE to guide review questions:

- Spoofing: Can a caller spoof a platform or tenant?
- Tampering: Can requests, operation state, or audit records be altered?
- Repudiation: Is auditing sufficient to establish who performed an action?
- Information disclosure: Can secrets appear in logs, responses, or traces?
- Denial of service: Can one tenant exhaust workers, queues, or quotas?
- Elevation of privilege: Do broker/provider credentials hold broader rights than required?

Update the threat model whenever adding new providers, endpoints, capabilities, or binding types.

## 25. Production Readiness Checklist

**Auditing and Traceability**

- [ ] Audit events include event ID, actor, action, target, timestamp, outcome, and correlation reference.
- [ ] Actors come from verified security contexts.
- [ ] Provision, update, bind, unbind, deprovision, and administrative actions are recorded.
- [ ] Operation accepted and operation completed/failed are distinguished.
- [ ] Mandatory audits are durably persisted within the same transaction or via an outbox.
- [ ] Audit modify/delete rights are separated and independent copies exist.
- [ ] Timestamps are synchronized and sequence/version numbers exist where needed.
- [ ] Retention, export, and audit read permissions are defined.

**Redaction and Secrets**

- [ ] Never log `Authorization`, cookies, passwords, tokens, or private keys.
- [ ] Never log binding responses or provider responses containing credentials.
- [ ] Use allowlisted DTOs for structured logging.
- [ ] Redaction applies before every log/trace sink.
- [ ] Error descriptions contain no stack traces or raw provider bodies.
- [ ] Secrets are stored in a secret manager; the database holds references.
- [ ] Tests verify secret markers never appear in logs, audits, or traces.
- [ ] Revoke/rotate runbooks exist when secret exposure is detected.

**Attack Surface**

- [ ] OSB endpoints are protected by TLS and authentication.
- [ ] Authorization checks tenant ownership on every instance/binding operation.
- [ ] Management endpoints are restricted and protected separately.
- [ ] Provider endpoints come from trusted config with egress allowlists.
- [ ] Requests cannot arbitrarily dictate URLs fetched by the broker.
- [ ] Provider credentials follow least privilege and are separated by environment.
- [ ] Request size, rate, concurrency, and retries are bounded.
- [ ] Runtime database accounts have minimal privileges and encrypted connections.
- [ ] Dependencies, container images, and deployment pipelines are controlled.
- [ ] Alerts exist for authentication failures, authorization denials, and anomalous behavior.

Audit logging, redaction, and hardening must be designed together. Audits provide evidence of actions and outcomes; redaction protects data during logging and analysis; attack surface reduction lowers the likelihood of unauthorized access to the broker and providers. When tied to operation journals, tenant authorization, secret management, and operational workflows, the service broker supports the full service lifecycle while preserving traceability and resource protection.
