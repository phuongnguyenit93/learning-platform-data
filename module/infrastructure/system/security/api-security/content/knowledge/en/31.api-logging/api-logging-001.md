# Logging authentication and authorization decisions

In the **API logging** chapter of the `SECURITY_API_SECURITY` module, security logs must record who the system authenticated, which permissions were evaluated, and what decision was made for a request. When unauthorized access occurs, merely storing HTTP access logs with method, URL, and status code is usually insufficient to answer: why was a token accepted or rejected, which tenant does the principal belong to, which policy was applied, did the caller have permissions on the data object, and which service made that decision.

An **authentication decision** is the result of verifying an identity or credential. An **authorization decision** is the result of evaluating whether a principal is permitted to perform an action on a resource within a specific context. Recording both types of decisions helps investigate incidents, detect abuse, demonstrate controls, and uncover authorization misconfigurations.

Security decision logs are also sensitive data. If full tokens, cookies, request bodies, personal information, or internal policy details are logged, the monitoring system itself can become a new leak vector. The goal is to record sufficient evidence for tracing and analysis while limiting data, access permissions, and retention periods.

## Why log decisions instead of only HTTP requests?

A standard access log might show that `POST /api/transfers` returned `403`, but it does not clearly indicate:

- Was the credential invalid, expired, or revoked?
- Was the principal authenticated, and if so, which functional permission was missing?
- Did the caller have the `transfer:create` permission but not own the source account?
- Was the request denied due to a tenant mismatch, an explicit policy deny, or a disallowed resource state?
- Which policy version was used and which service made the decision?
- Are there an unusual number of denials for the same principal, client, or resource?

For example, an account-reading API might successfully validate a JWT yet deny access because the account belongs to another tenant. If the log only records `403`, operations teams cannot easily distinguish a tenant configuration bug from resource enumeration. A structured decision event records the decision type and reason code without needing to store tokens or full account data.

Logging decisions also helps verify protection layers across the module scope: authentication, function-level authorization, object-level authorization, validation, data protection, and monitoring. It does not replace business logs, access logs, or metrics; each serves a different question.

## Distinguishing log types

| Log type | Primary question | Example fields |
|---|---|---|
| HTTP access log | Where did the request go and how did it end? | Method, route template, status, latency, request ID |
| Authentication event | How was the credential/principal verified? | Principal type, issuer ID, result, failure code, auth method |
| Authorization decision | Is the principal allowed to perform the action on the resource? | Subject reference, action, resource type, decision, policy ID/version |
| Business audit event | Which business operation occurred? | Transfer created, actor, transaction ID, before/after state |
| Application diagnostic log | What technical error or state did the service encounter? | Error code, component, filtered exception class |
| Security alert/metric | Are there anomalous trends or behaviors? | Denial rate, login failures, policy deny count |

Do not cram every piece of information into a free-form text string. Use events with a stable schema so they are easy to filter, query, correlate, and govern. Access logs may contain URLs and IPs; decision logs need additional authentication/authorization context; business audits record side effects that occurred. Avoid duplicating payloads or sensitive data across multiple pipelines.

## Logging authentication decisions

An authentication event should reflect the outcome of credential verification without storing the verified credential itself.

### 1. What information to log

Depending on the authentication mechanism, an event may contain:

- UTC timestamp and a unique event ID.
- Outcome: `SUCCESS` or `FAILURE`.
- Principal type: user, service account, workload identity, API client, or anonymous.
- Appropriate opaque or pseudonymous subject/client reference.
- Authentication method: password, client credentials, mTLS, passkey, API key, or another defined mechanism.
- Registered issuer/key ID or identity provider ID, not the secret.
- Standardized failure code, for example `TOKEN_EXPIRED`, `INVALID_ISSUER`, `SIGNATURE_INVALID`, `MFA_REQUIRED`.
- Request ID, trace ID, and the handling service/endpoint.
- Minimal operational context such as environment and source network metadata when genuinely needed.

Do not log access tokens, refresh tokens, session cookies, passwords, private keys, client secrets, OTP codes, or full JWTs. Do not log the raw `Authorization` header for debugging convenience. If you need to correlate repeated uses of the same credential, use a credential ID or a fingerprint generated via an appropriate mechanism; never use raw tokens as correlation keys.

### 2. Log both successes and failures at appropriate levels

Authentication failures are typically useful for detecting brute force, credential stuffing, token misuse, or misconfigurations; they must be logged with rate limits to avoid log flooding. Successful authentications are also important for new logins, authentication factor changes, token issuance, service identity usage, or access to sensitive systems.

For workloads with very high request volumes, it is not strictly necessary to create a detailed log record for every token check if doing so overwhelms logging. You can log full identity lifecycle events and sensitive authentications while using metrics/aggregation for routine traffic. Any sampling policy must ensure mandatory events required for auditing or investigation are not lost.

### 3. Standardize failure reasons

Do not put arbitrary exception messages from JWT libraries, identity providers, or parsers into events. These messages may contain token fragments, claims, internal configuration, or attacker-controlled data. Instead, map errors to stable codes:

| Failure code | Internal meaning |
|---|---|
| `CREDENTIAL_MISSING` | No credential provided as required by the endpoint |
| `CREDENTIAL_MALFORMED` | Invalid credential structure |
| `SIGNATURE_INVALID` | Signature could not be verified |
| `TOKEN_EXPIRED` | Token has expired |
| `INVALID_ISSUER` | Issuer is not in the trusted configuration |
| `INVALID_AUDIENCE` | Audience is not intended for this API |
| `TOKEN_REVOKED` | Credential/token has been revoked |
| `MFA_REQUIRED` | Policy requires additional authentication |
| `IDENTITY_PROVIDER_UNAVAILABLE` | Verification could not complete due to dependency failure |

These internal codes do not necessarily need to be returned to the client. External responses should follow the API contract and avoid leaking details that help attackers distinguish existing users, valid keys, or specific authentication configurations.

## Logging authorization decisions

Authorization must be evaluated by principal, action, resource, and context. Events should reflect those components so the allow/deny reason can be investigated.

### 1. Schema for decision events

An authorization event should include the following fields:

| Field | Purpose | Notes |
|---|---|---|
| `eventId` | Event identifier | Unique for tracing and deduplicating ingestion |
| `occurredAt` | Decision timestamp | UTC, consistent format |
| `decision` | `ALLOW` or `DENY` | Do not infer solely from HTTP status |
| `subjectType` | User/service/client | Do not store display name unless needed |
| `subjectRef` | Evaluated principal | Opaque/pseudonymous ID with controlled linkability |
| `tenantRef` | Tenant context | Log only if needed for cross-tenant investigation |
| `action` | Requested action | For example `invoice:read`, `transfer:create` |
| `resourceType` | Object type | For example `invoice`, `account`, `document` |
| `resourceRef` | Specific object | Use internal ID or appropriate fingerprint; do not log object data |
| `policyId` / `policyVersion` | Applied rule | Do not include policy expressions or secrets in logs |
| `reasonCode` | Decision reason category | Stable code, do not use free-form exception text |
| `service` / `routeTemplate` | Component and endpoint | Use route template, avoid URLs with IDs/PII |
| `requestId` / `traceId` | Correlate logs | Generated or validated according to tracing standards |

Example JSON event:

```json
{
  "eventType": "authorization.decision",
  "eventId": "01J9Z8D5H4J4W0X7Y6N3A2B1C0",
  "occurredAt": "2026-11-18T13:30:00Z",
  "decision": "DENY",
  "subjectType": "user",
  "subjectRef": "usr_ref_7f21",
  "tenantRef": "tenant_ref_a12c",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceRef": "inv_ref_9021",
  "policyId": "invoice-tenant-access",
  "policyVersion": "12",
  "reasonCode": "TENANT_MISMATCH",
  "service": "billing-api",
  "routeTemplate": "GET /api/invoices/{invoiceId}",
  "requestId": "req_01J9Z8D5H4J4W0X7",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is an illustrative schema. The IDs in the example do not represent real identities. Clearly define each field's meaning, data type, length limit, enum list, and schema version before putting it into the pipeline.

### 2. Clearly record decision and reason code

Examples of reason codes:

| Reason code | Scenario |
|---|---|
| `ROLE_OR_SCOPE_MISSING` | Principal lacks required role/scope |
| `FUNCTION_NOT_ALLOWED` | Not permitted to invoke the function |
| `RESOURCE_NOT_FOUND_OR_HIDDEN` | Resource does not exist or is hidden by policy |
| `TENANT_MISMATCH` | Resource does not belong to the principal's tenant context |
| `OWNER_MISMATCH` | Principal is not the owner or lacks an allowed relationship |
| `RESOURCE_STATE_BLOCKED` | Business state does not allow the action |
| `POLICY_EXPLICIT_DENY` | Policy issued an explicit deny |
| `POLICY_EVALUATION_ERROR` | Policy could not be safely evaluated |

Internal reason codes must be detailed enough for operations teams, though they should not necessarily be exposed verbatim in client responses. For instance, an API might return the same `404` response for a nonexistent resource and a resource the caller is not permitted to know about, while internal audit logs distinguish the two cases according to policy.

### 3. Log decisions at the right point in the flow

Authorization events should be emitted after the policy engine or control layer has made its decision. Do not log `ALLOW` simply because a request passed authentication; identity verification does not equal permission to act.

For sensitive operations, link the decision to the business outcome. An `ALLOW` decision may be followed by a database error or conflict; a decision log does not mean the operation succeeded. Use a separate business audit event to record actual side effects, such as a transfer created or permissions changed.

For policy evaluation errors or unavailable authorization dependencies, decisions for sensitive operations should follow the fail-closed principle. Log `DENY` or an evaluation error status with a dedicated reason code; never log a default `ALLOW` just to let the request proceed.

## Logging decisions in Java/Spring applications

The example below illustrates how to emit a structured event after obtaining an authorization result. Use a logging API that supports key-value pairs so the logging system ingests distinct fields instead of relying on manual string concatenation.

```java
public record AuthorizationDecisionEvent(
        String eventId,
        Instant occurredAt,
        String decision,
        String subjectType,
        String subjectRef,
        String tenantRef,
        String action,
        String resourceType,
        String resourceRef,
        String policyId,
        String policyVersion,
        String reasonCode,
        String service,
        String routeTemplate,
        String requestId,
        String traceId
) {}
```

A publisher can log the event using SLF4J 2.x:

```java
private static final Logger auditLog =
        LoggerFactory.getLogger("SECURITY_AUDIT");

void logDecision(AuthorizationDecisionEvent event) {
    auditLog.atInfo()
        .addKeyValue("eventType", "authorization.decision")
        .addKeyValue("eventId", event.eventId())
        .addKeyValue("occurredAt", event.occurredAt().toString())
        .addKeyValue("decision", event.decision())
        .addKeyValue("subjectType", event.subjectType())
        .addKeyValue("subjectRef", event.subjectRef())
        .addKeyValue("tenantRef", event.tenantRef())
        .addKeyValue("action", event.action())
        .addKeyValue("resourceType", event.resourceType())
        .addKeyValue("resourceRef", event.resourceRef())
        .addKeyValue("policyId", event.policyId())
        .addKeyValue("policyVersion", event.policyVersion())
        .addKeyValue("reasonCode", event.reasonCode())
        .addKeyValue("service", event.service())
        .addKeyValue("routeTemplate", event.routeTemplate())
        .addKeyValue("requestId", event.requestId())
        .addKeyValue("traceId", event.traceId())
        .log("Authorization decision recorded");
}
```

This is an illustrative example requiring SLF4J 2.x and a logging provider configured to output key-value pairs in a structured format. For older versions, use a JSON encoder or an appropriate logging adapter. Do not pass full `Authentication`, `SecurityContext`, JWT claims, or request objects into the logger.

At the call site, create the event only after obtaining the decision:

```java
AuthorizationResult result = authorizationService.evaluate(
    principal, "invoice:read", invoice, requestContext
);

auditPublisher.publish(toDecisionEvent(result, principal, invoice, requestContext));

if (!result.allowed()) {
    throw new AccessDeniedException("Access denied");
}
```

`toDecisionEvent` must map only approved fields. Do not serialize entire `principal`, `invoice`, or `requestContext` objects; these objects often contain PII, claims, and business data, and their structure may change across versions.

## Choosing logging levels for ALLOW and DENY

Logging every successful decision can produce massive log volumes, while logging only denials loses the context of permitted actions that later cause damage. Classify events by risk and audit purpose.

| Decision type | Recommended logging approach |
|---|---|
| Authentication failure | Log standardized event; apply rate limiting and aggregation to avoid log floods |
| Routine authentication success | Log login/credential-change milestones; repeated authenticated requests can use metrics per policy |
| Authorization deny | Log full minimal metadata and reason code; detect bursts or anomalous patterns |
| Authorization allow for sensitive operations | Log in detail for audit significance, e.g., reading sensitive data, transferring funds, changing permissions |
| Authorization allow for high-frequency, low-risk operations | Can aggregate/sample under an approved policy; retain aggregate metrics and necessary traceability |
| Policy evaluation error | Log separately as a control failure; alert on unusual spikes |

Do not let sampling drop events that audit obligations require to be logged in full. If sampling is used, document the rate, conditions, and evidentiary limitations in operational documentation.

## Protecting data in security logs

Decision logs can reveal relationships between users, tenants, resources, and permissions. Apply data minimization and access control right from schema design.

### 1. Do not log secrets or sensitive payloads

Do not log the following data in authentication/authorization logs:

- Passwords, password hashes, OTPs, recovery codes, or security answers.
- Access tokens, refresh tokens, session IDs, cookies, API keys, client secrets, or private keys.
- Full JWTs, SAML assertions, or certificate private material.
- Request/response bodies containing personal data, payment data, or sensitive records.
- Full header maps, query strings, or unfiltered exception messages.
- Policy expressions, internal secrets/configurations, or content that helps attackers probe protection structures.

If you need to know which token was used, store `credentialId`, `keyId`, or a keyed one-way fingerprint. Do not use unkeyed hashes of short tokens or predictable values if they are vulnerable to dictionary attacks. For resource IDs, consider opaque references or HMAC fingerprints if log readers do not need to know the original ID.

### 2. Minimize PII and context

Only log user ID/tenant ID when needed for investigation and after access controls are defined. Pseudonymous references can be used in shared pipelines, allowing only authorized groups to re-map them. IP addresses, user agents, and device metadata can also be personal data; collect them only with an appropriate purpose, retention period, and access control.

Do not log full URLs if the path contains sensitive IDs or the query string contains tokens. Use a route template such as `/api/invoices/{invoiceId}`. Avoid logging names, emails, or phone numbers if a subject reference suffices for investigation.

### 3. Prevent log injection

Values such as username, user agent, client-supplied correlation ID, or resource name may be attacker-controlled. If written directly into text logs, newlines or delimiters can forge new events, break structure, or cause parser errors.

- Prefer structured logging with a tested JSON encoder.
- Validate field types, lengths, and charsets; enforce size limits before writing.
- Escape control characters and special characters according to the output format.
- Do not concatenate log strings from unvalidated request data.
- Never allow clients to set `reasonCode`, `decision`, `subjectRef`, or `policyId` in security events.

Unsafe example:

```java
// Unsafe: caller-controlled data can inject forged log lines.
logger.info("Login failed for user=" + username);
```

Prefer events with separate fields:

```java
logger.atWarn()
    .addKeyValue("eventType", "authentication.failure")
    .addKeyValue("reasonCode", "CREDENTIAL_INVALID")
    .addKeyValue("subjectRef", safeSubjectRef)
    .log("Authentication failed");
```

`safeSubjectRef` must be derived from a verified internal identity source or normalized before logging. Structured logging reduces the risk of breaking structure, but it does not replace validation, length limits, and encoder verification.

## Correlation across requests, decisions, and business events

To investigate a request across multiple services, a consistent correlation mechanism is needed:

- `requestId`: identifies the request at the ingress boundary; if a client sends an ID, validate its format/length and either generate a new internal ID or store the external value in a separate field.
- `traceId`: links spans across gateway, API, and downstream services according to the active tracing standard, e.g., W3C Trace Context.
- `eventId`: unique identifier of the authentication/authorization event.
- `businessTransactionId`: links the decision to the business operation if a trusted ID already exists.

Do not reuse one ID for all purposes. A request ID does not replace an event ID; a trace ID is not proof of authentication; a transaction ID must not be taken directly from untrusted input and treated as trustworthy.

When a request traverses an API gateway and multiple microservices, each service may make its own authorization decision. Logs must include `service` and `routeTemplate` to identify where the decision was made. Do not assume a gateway decision replaces object-level authorization at the data-owning service.

## Log integrity, transport, and access control

Security logs are investigative evidence. If a principal has permission to alter their own logs, or a compromised application can erase its tracks, audit value drops significantly.

Recommended measures:

- Ship logs to a centralized system over an encrypted channel; authenticate the producer's workload/service identity.
- Separate permissions for writing, reading, exporting, configuring retention, and deleting logs. Those authorized to deploy applications should not automatically have permission to delete audit logs.
- Restrict access by service, tenant, environment, and investigative role.
- Use append-only/immutable storage or tamper-detection mechanisms for critical audit streams.
- Include appropriate sequence numbers, timestamps, event IDs, or checksums to detect missing or duplicate events; do not rely solely on a standalone hash chain as tamper-proof evidence if keys and storage share the same control plane.
- Encrypt data at rest, manage keys separately, and audit search/export actions.
- Set retention periods by log type; delete or anonymize once the purpose expires, handling approved legal holds properly.
- Monitor queue lag, dropped events, collector outages, and log-writing failures.

### Logging failures must have a clear policy

If the logging system is temporarily unavailable, not every endpoint requires the same behavior:

- For operations with mandatory audit requirements, it may be necessary to write the decision/audit event to an outbox or durable store within the same transaction before executing side effects.
- For routine requests, a durable queue with bounded retries can be used while raising alerts when logs are lost.
- Do not silently drop all security events over extended periods.
- Do not crash the entire API simply because a secondary log sink fails unless policy requires it; define clear thresholds, fallbacks, and runbooks.
- Do not allow attackers to intentionally flood logs or trigger collector errors to turn logging into a denial-of-service vector.

For sensitive operations, a transactional outbox is one option: write the business change and audit event in the same database transaction; a publisher sends the event after commit. This prevents situations where an operation succeeds yet the audit event is lost due to network failure. Log consumers still need idempotency and monitoring.

## Alerting and anomaly detection

Decision events become more useful when combined with metrics and detection rules:

- Spikes in authentication failure rates by account, client, IP range, or ASN.
- A principal repeatedly denied across many different resource IDs, indicating resource enumeration.
- Multiple `TENANT_MISMATCH` events from the same client or service.
- A service account calling actions outside its baseline or accessing unusual resource types.
- Rising policy evaluation error rates, potentially signaling a failing dependency or broken policy configuration.
- A user performing many sensitive operations within a short period or outside normal behavioral patterns.
- Delayed security log pipelines, dropped events, or unauthenticated producers.

Do not generate an alert for every single denial; that creates noise. Use appropriate thresholds, time windows, risk levels, and baselines. Alerts should include rule ID, scope, timestamp, and a link to an access-controlled log query—never attach tokens or raw payloads.

## Testing authentication and authorization logging

Testing must verify both the decision and the logged data, while proving that no out-of-policy secrets or PII leak into logs.

| Scenario | Expected result |
|---|---|
| Valid token | Log authentication success at the policy-required level; do not log the token |
| Expired token / wrong issuer / wrong audience | Log standardized failure code; do not log JWT or sensitive claims |
| User missing role/scope | Log authorization deny with action and reason code |
| User has functional permission but different tenant | Log appropriate object-level deny; do not log full resource data |
| Policy evaluation dependency failure | Log dedicated error status; sensitive operations fail closed |
| Authorization allow for transfer/admin action | Corresponding decision event and business audit event exist when side effect succeeds |
| Client sends username with newline/control characters | Logs are not line-injected or structurally broken |
| Client sends oversized or spoofed request ID | Bounded/normalized; does not overwrite internal correlation |
| Temporary logging sink failure | Fallback/retry/alert per policy; mandatory audit events are not lost |
| Two services log decisions | Events include service, route, and trace context to distinguish them |
| User lacks permission to read audit logs | Query/export is denied and audited |
| Retention expires | Logs are deleted/anonymized per policy with minimal proof retained |

Tests should inspect log contents by sending fake tokens, fake cookies, emails, and strings containing CR/LF in requests and verifying they do not appear in the output. Also verify the event schema, enums, length limits, UTC timestamps, event IDs, and correlation fields.

## Common mistakes

- Logging only HTTP status codes without recording authentication/authorization decision types.
- Treating authentication success as authorization allow.
- Logging only DENY decisions while omitting sensitive ALLOW operations that require auditing.
- Logging raw JWTs, Authorization headers, cookies, passwords, or request bodies.
- Logging arbitrary exception messages and policy expressions.
- Using full URLs or routes containing IDs/PII instead of route templates.
- Letting clients control `decision`, `reasonCode`, `subjectRef`, or internal request IDs.
- Using concatenated text logs without log injection protection.
- Sending audit events to the same log file that the application can freely delete or modify.
- Failing to monitor dropped logs, collector lag, or full queues.
- Confusing an `ALLOW` decision with a successfully committed business operation.
- Allowing sampling to drop events required for mandatory auditing.

## Implementation checklist

- [ ] Separate schemas exist for authentication events and authorization decision events.
- [ ] Events include UTC timestamp, event ID, service, route template, and correlation IDs.
- [ ] Authentication events record principal type, auth method, and standardized failure codes.
- [ ] Authorization events record subject, action, resource type/reference, decision, and reason code.
- [ ] Policy ID/version is logged when needed for investigation; policy expressions and secrets are excluded.
- [ ] Authentication, authorization decision, and business audit events are clearly distinguished.
- [ ] Clear rules specify which ALLOW/DENY events must be logged in full and which may be aggregated/sampled.
- [ ] Tokens, cookies, passwords, keys, raw payloads, and unapproved PII are never logged.
- [ ] Structured logging, validation, and escaping prevent log injection.
- [ ] Correlation IDs are standardized; trace IDs and request IDs are not treated as credentials.
- [ ] Security logs are transmitted securely with access control, integrity protection, and a retention policy.
- [ ] Logging failures have fallbacks, retries, alerts, and policies for audit-critical operations.
- [ ] Alerts exist for brute force, resource enumeration, tenant mismatches, and policy evaluation errors.
- [ ] Tests cover allow/deny, log redaction, injection, pipeline failures, access control, and retention.

Logging authentication and authorization decisions enables APIs to explain who was authenticated, who was permitted to do what on which object, and why the system allowed or denied access. With stable event schemas, minimized data, protected logs, and monitored pipelines, teams can investigate incidents and evaluate authorization effectiveness without turning the logging system into a new store of credentials or sensitive data.
