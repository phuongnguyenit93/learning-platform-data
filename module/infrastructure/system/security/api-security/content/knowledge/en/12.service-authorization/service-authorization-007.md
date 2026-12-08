# Service and User Audit Chain

In an API system consisting of gateways, multiple services, and asynchronous workers, a single business action may traverse many components before completion. For example, a user requests a refund via the Order API; the Order Service calls the Payment Service; the Payment Service sends a command to the payment gateway; and a worker receives a webhook and updates the order status. If the audit log records only `Payment Service called refund`, operations teams struggle to determine who initiated the request, which service executed each step, which permissions were used, and which request produced the final outcome.

**A service and user audit chain** is the practice of recording the provenance and execution sequence of an action across service boundaries. Each event must distinguish the initiating user, the directly executing service, any delegating or forwarding services, the affected resource, and the outcome. This chain must be traceable, integrity-verifiable, and protected against tampering.

Within `SECURITY_API_SECURITY`, the audit chain complements authentication and authorization. It answers who requested the action, which service accepted and executed it, which permissions were checked, which object/tenant was affected, and whether subsequent steps share the same origin. Auditing does not grant permissions; every service must still authenticate its callers and enforce authorization at its own boundary.

## 1. Why Record Both User Identity and Service Identity?

In distributed systems, a request typically carries at least two identity perspectives:

- **User/initiator:** the user or external system initiating the business intent.
- **Service actor:** the workload/service directly sending the request or executing the operation at the current hop.

These two identities do not replace each other. If only the user is recorded, we do not know which service performed the action. If only the service is recorded, we lose user provenance and struggle to investigate what a given user requested.

Example:

```text
Alice
  -> API Gateway
  -> Order Service
  -> Payment Service
  -> Payment Provider
  -> Payment Webhook Worker
  -> Order Service
```

At the initial step, Alice is the initiator and the Gateway/Order Service are the handling services. When Order Service calls Payment Service, Payment Service must know its direct caller is Order Service. If business logic requires acting on Alice's behalf, it must also receive valid delegation proof to record Alice as subject/initiator. When a webhook arrives from the payment provider, the direct caller is the provider; never treat a webhook as a new request sent by Alice.

| Case | Direct Actor | User/Initiator |
|---|---|---|
| User calls Order API | Order Service | Alice |
| Order Service calls Payment Service | Payment Service | Alice, if valid delegation context is present |
| Scheduled payment reconciliation job | Reconciliation Worker | System/job; no user if none exists |
| Provider sends webhook | Payment Provider | Original transaction initiator, if reference is verified; receiver logged separately |
| Admin requests key rotation | Key Management Service | Authenticated and authorized Admin |

Do not assign a fake user to automated activity. When there is no initiating user, explicitly record the actor as service/system along with the corresponding job, scheduler, or trigger identifier.

## 2. Distinguishing Identity, Delegation, and Trace Context

Three kinds of data are often conflated even though they have distinct meanings:

| Data | Answers the Question | Usable for Authentication/Authorization? |
|---|---|---|
| Service identity | Which workload is connecting? | Yes, after verifying credentials such as mTLS/workload identity/token |
| User identity | Which user is authenticated? | Yes, if carried in a verified credential/delegation |
| Delegation context | On whose behalf is the service acting, and within what limits? | Yes, if signed/issued by a trusted issuer and verified by the resource server |
| Trace/correlation ID | Which request or processing flow is related? | No; used only for linking telemetry |
| Self-declared header such as `X-User-Id` | Which user does the client want the server to trust? | No; untrusted data without protective controls |

`traceparent`, `tracestate`, `X-Request-ID`, or `correlationId` are useful for joining logs and distributed traces. They do not prove user or service identity. An attacker can send an arbitrary trace ID; therefore never use trace IDs as a basis for granting permissions, looking up secrets, or determining the actor.

Likewise, `X-User-Id`, `X-Actor`, `X-Tenant-Id`, or `X-Forwarded-User` are not inherently trustworthy simply because a request arrives from an internal network. Propagating user context across multiple services requires a credential/delegation context with a verified issuer, matching audience, expiration, and integrity protection.

## 3. Multi-Service Audit Chain Model

A processing flow can be modeled as linked events. Each service emits an audit event when it allows, denies, or executes a security- or business-significant action.

```mermaid
sequenceDiagram
    actor U as User Alice
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant E as Payment Provider
    participant W as Webhook Worker

    U->>G: POST /orders/{id}/refund
    G->>G: Authenticate user and client
    G->>O: Request + delegated context
    O->>O: Check permission and order scope
    O->>P: Refund command + delegation
    P->>P: Authenticate Order Service and delegation
    P->>P: Check payment scope and state
    P->>E: Refund request
    E-->>P: Accepted / provider reference
    P-->>O: Refund accepted / provider reference
    E-->>W: Signed provider webhook
    W->>W: Verify webhook and link transaction
    W->>O: Payment result event
    O->>O: Update order and record audit result
```

In this flow, each service emits its own events. Events are linked via identifiers and the delegation chain; there is no requirement for a single log file to contain the entire story. When querying audit logs, the system correlates events by correlation, parent/causation, and operation IDs while verifying provenance relationships.

### 3.1. One Event Should Not Try to Tell the Entire History

Payment Service should assert only what it directly knows and has evidence for: Order Service called it with a valid service identity; the delegation context indicates the action was requested on Alice's behalf; Payment Service verified permissions and payment state; and what reference/result the provider returned.

Payment Service should not claim Alice connected to it directly when the actual caller was Order Service. Separating `actor` and `subject` prevents confusing connection origin with initiator.

### 3.2. Linkage Chains Should Include Parent and Causation

An audit schema should include linkage fields such as:

- `event_id`: unique identifier of the event.
- `operation_id`: business identifier spanning multiple steps, e.g., a single refund.
- `correlation_id`: links logs/events belonging to the same request or processing flow.
- `causation_id`: the event that directly caused the current event.
- `parent_event_id`: parent event in the execution chain, if the model uses a tree relationship.
- `trace_id`/`span_id`: links to distributed tracing if present.

Not every system needs all fields. Clearly define the meaning and generation rules for each ID. `correlation_id` typically persists across a business operation; `causation_id` updates with each triggered event. Avoid reusing one request ID across unrelated operations.

## 4. Designing the Audit Event Schema

An audit event should answer: who executed, who initiated, what was done, on which resource, under which permissions, where in the chain, when, and with what outcome.

Conceptual schema example:

```json
{
  "eventId": "evt-01J...",
  "eventType": "payment.refund.requested",
  "occurredAt": "2026-11-18T12:30:15.123Z",
  "operationId": "op-refund-8421",
  "correlationId": "corr-01J...",
  "causationId": "evt-order-refund-requested",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "actor": {
    "type": "service",
    "id": "payment-service",
    "workloadId": "spiffe://prod/ns/payments/sa/payment-api"
  },
  "caller": {
    "type": "service",
    "id": "order-service"
  },
  "receiverService": "payment-service",
  "subject": {
    "type": "user",
    "issuer": "https://identity.example.com",
    "id": "user-1842"
  },
  "delegation": {
    "delegatingService": "order-service",
    "chain": ["api-gateway", "order-service", "payment-service"],
    "grantId": "grant-77"
  },
  "action": "payments:refund",
  "resource": {
    "type": "payment",
    "id": "pay-8421",
    "tenantId": "tenant-15"
  },
  "authorization": {
    "decision": "allow",
    "policy": "payment-refund-policy-v3",
    "permissions": ["payments:refund"]
  },
  "result": {
    "status": "accepted",
    "reasonCode": null
  }
}
```

This is an illustrative example; store only fields that are necessary and permitted by data policy. `subject` appears only when a verified user context exists. `delegation.chain` is authenticated provenance information, not a list of arbitrary client-supplied headers. Never log access tokens, API keys, refresh tokens, passwords, payment secrets, or full request bodies.

### 4.1. Actor and Subject

Use stable definitions:

- `actor`: principal directly executing the action at the service emitting the event.
- `caller`: principal/service sending the request to the service emitting the event; may match `actor` in some flows.
- `subject`: user or principal on whose behalf the action is performed, if any.
- `initiator`: principal that initiated the original business operation.
- `client`: application or integration sending the initial request, if distinct from the user.

In some systems, `subject` and `initiator` are the same user. In delegated workflows, the initiating user may differ from the service actor and approver. Do not force everything into a single `userId` field.

### 4.2. Recording Permissions and Authorization Decisions

Audit events should record enough decision detail to explain outcomes:

- Requested action/permission.
- Evaluated policy or policy version.
- Decision: `allow`, `deny`, or `indeterminate`.
- Checked resource/tenant scope.
- Reason or reason code safe for internal visibility.

It is not always necessary to log full policy inputs or sensitive attributes. You can log policy ID/version, permission name, and reason code. If policies involve personal data, trade secrets, or sensitive attributes, minimize them and restrict log read access.

### 4.3. Event Types and Outcomes

Define event types from a stable catalog, for example:

```text
authn.succeeded
authn.failed
authz.allowed
authz.denied
order.refund.requested
payment.refund.accepted
payment.refund.failed
api_key.revoked
admin.role.assigned
```

Distinguish security-decision events from business-outcome events. `authz.allowed` means policy permitted the action; it does not prove the action succeeded. Likewise, `payment.refund.accepted` may mean only that the provider accepted the command, not yet that funds were successfully refunded. Use clear event types and result states to avoid over-interpreting outcomes.

## 5. Safely Propagating User Context Across Services

When a service calls another service on behalf of a user, establish the delegation model explicitly. Two common approaches:

### 5.1. Token Exchange or On-Behalf-Of Tokens

The calling service uses its own credentials to ask the authorization server for a token targeted at the destination service, preserving user/delegation context per configured protocol and policy. The new token should contain:

- An issuer trusted by the resource server.
- An audience matching the receiving service.
- Subject/user identity if acting on behalf of a user.
- Actor/client identity of the calling service.
- Minimal scopes for the required action.
- Short expiry and appropriate delegation constraints.

The target service verifies signature, issuer, audience, timestamps, token profile, and scope. It also verifies the calling service identity via the chosen mechanism. Then the target service enforces authorization on its own objects and state.

Do not forward the user's raw access token to every service if the token has an unsuitable audience or overly broad permissions. Token exchange/on-behalf-of issues credentials bounded per resource server and action. Exact implementation depends on the authorization server and OAuth profile in use.

### 5.2. Signed Delegation Envelopes

Some internal systems need to carry business context beyond standard claims. A delegation envelope signed by a trusted component can include operation ID, initiator, service actor, audience, action, tenant, expiry, and grant reference. The resource server must verify the signature, issuer, audience, expiration, and action/resource bindings.

Do not invent a JSON `X-User-Context` header and trust it simply because a request arrives from an internal subnet. When using envelopes, define format, versioning, signing keys, rotation, replay protection, and canonicalization rules explicitly. Never allow intermediate services to modify `subject`, `tenant`, or `permissions` without corresponding delegation-issuing authority.

### 5.3. Never Propagate Identity via Self-Declared Headers

Dangerous example:

```http
POST /internal/payments/refund
X-User-Id: admin-1
X-Role: ADMIN
X-Tenant-Id: tenant-15
```

If Payment Service trusts these headers without verifying origin and integrity, callers can spoof users or tenants. Even having a gateway strip client-supplied headers and insert fresh ones is safe only when:

- The gateway is an authenticated and protected component.
- The path from gateway to target service authenticates the gateway via mTLS/workload identity.
- The target service trusts headers only from verified gateways.
- No alternate network path allows callers to spoof those headers.
- Headers/context are signed or bound by a trusted mechanism when crossing multiple hops.

In multi-service systems, token exchange or signed delegation is usually clearer and easier to audit than relying on a collection of headers lacking a cryptographic contract.

## 6. Services Must Authenticate Callers and Authorize at Every Hop

Every service receiving a request must verify its direct caller. When the caller is another service, use workload identity, mTLS, OAuth client credentials, or an agreed service authentication mechanism. Never assume internal requests are trustworthy.

Authorization decisions may need to combine:

1. Is the calling service allowed to invoke this endpoint/action?
2. If this is a delegated call, is the delegation valid and still active?
3. Is the user subject permitted to perform the business action?
4. Does the resource belong to a tenant/scope permitted by the delegation?
5. Do field-level and workflow-state rules satisfy policy?

For instance, Order Service may be allowed to call Payment Service to create a refund command. That does not mean Order Service can use the same service identity to read all payment cards or alter Payment Service settings. Service credential scopes must be constrained per API/action, while delegation constrains user, tenant, and transaction.

Do not let downstream services assume upstream already authorized the user and skip local policy checks. Upstream services can have bugs or be compromised; the service owning the protected resource must always enforce local policy.

## 7. Linking the Audit Chain with Traces and Asynchronous Messages

### 7.1. Correlation IDs Are Not Delegation Proofs

Correlation IDs and trace IDs should be passed via HTTP headers or message metadata to correlate logs. When receiving external IDs, validate format/length and generate internal IDs if needed. Never use these values as user, tenant, or permission identifiers.

When starting a new operation, generate an internal `operation_id` and link it to the initial trace. For each event, generate a new `event_id`; `causation_id` points to the event that triggered it. This distinguishes retries or multiple messages belonging to the same operation.

### 7.2. Message Queues and Workers

When a service publishes a message, the message envelope can carry:

- `event_id`, `operation_id`, `correlation_id`, `causation_id`.
- Producer service identity authenticated via broker ACL or signature.
- Signed/issued delegation context if the worker must act on behalf of a user.
- Tenant/resource/action reference and delegation expiration.
- Schema version and timestamp.

The worker must verify the producer, queue read permission, envelope integrity, and delegation. Do not trust `userId`, `role`, or `tenantId` fields simply because they appear in the message. Broker authentication proves which producer published the message; it does not prove the original user still has permission on the object when the worker executes.

Permissions can change between user request and worker execution. For sensitive operations, decide whether policy is evaluated at submission time, execution time, or both. For instance, an export command accepted at 10:00 may run at 10:10 after the user was locked at 10:05; the system may need to re-verify user status or grant validity before exporting data.

### 7.3. Retries and Duplicate Handling

Message queues often deliver messages more than once. The audit chain must distinguish the original event, delivery attempts, and processing attempts. Use `event_id`/idempotency keys so workers do not create unintended duplicate side effects or duplicate business audit events.

A single `payment.refund.requested` event may cause multiple technical retry events, yet only one final business outcome. Record `attempt`, `delivery_id`, or retry metadata separately; do not generate a new `operation_id` for each retry if it belongs to the same business operation.

## 8. Integrity and Tamper-Evidence of Audit Logs

The audit chain must make logs difficult to alter, delete, or forge. Multiple layers can be applied:

- Append-only storage or write permissions granted exclusively to the audit collector/service.
- Separation of audit administration privileges from business service administration privileges.
- Shipping logs to an independent storage system with restricted delete/modify permissions.
- Retention policies, backups, access controls, and monitoring of log read activity.
- Digital signatures or MACs for batches/events when issuer verification is needed.
- Hash chains or Merkle trees to detect post-write modifications.

### 8.1. Hash Chaining

A straightforward way to detect tampering is linking each event to the hash of the preceding event within the same partition/stream:

```text
H0 = HASH(stream_id || genesis_value)
H1 = HASH(H0 || canonical(event_1))
H2 = HASH(H1 || canonical(event_2))
H3 = HASH(H2 || canonical(event_3))
```

If an older event is altered, the hashes of that event and all subsequent events will no longer match. For this mechanism to be meaningful, it requires deterministic canonical serialization, well-defined event ordering, an explicitly chosen hash algorithm, and checkpoints stored somewhere harder to tamper with than the log store itself.

In distributed systems, avoid trying to maintain a single global chain when many services write concurrently. You can maintain chains per service/partition or per stream, periodically sign/checkpoint them, and link streams via operation/correlation IDs. Missing or reordered events should be detected via sequence numbers, offsets, or checkpoints.

Hash chains do not stop someone with full privileges over both the logs and all hashes/checkpoints. Therefore, checkpoints should be signed with protected keys, stored in an independent system, or shipped to another trust domain. Hash chaining also does not replace access controls, backups, retention, or monitoring.

### 8.2. Event Signatures and Provenance

When you need to prove an event originated from a specific service, the service can sign events or batches with a private key. The collector verifies the signature against the registered public key and key version for that workload. Signing keys must be managed and rotated; events must carry a key ID for historical verification.

Not every system needs per-event signing. In many environments, mTLS/workload identity when shipping to the collector plus append-only storage and hash checkpoints may suffice. Protection strength should match the threat model, regulatory requirements, and operational capabilities.

## 9. Writing Audit Logs Reliably Alongside Transactions

A classic issue occurs when a business transaction commits without emitting an audit event, or an audit event is written while the business transaction rolls back. When the two diverge, forensic timelines break.

For events requiring atomicity with database transactions, use the **Transactional Outbox** pattern:

1. Within the same transaction, update business data and insert an outbox record.
2. Commit the transaction.
3. A publisher reads the outbox and sends events to the broker/audit pipeline.
4. Consumers process idempotently and mark outbox/events as delivered.
5. Monitor backlog, retries, poison messages, and propagation lag.

Conceptual example:

```java
@Transactional
public void disableUser(UUID targetId, CurrentActor actor) {
    User target = userRepository.findByIdAndTenantId(
            targetId, actor.tenantId())
        .orElseThrow(UserNotFoundException::new);

    authorization.requireCanDisable(actor, target);
    target.disable(actor.userId());

    auditOutboxRepository.save(AuditOutboxEvent.of(
        "user.disabled",
        actor.userId(),
        target.id(),
        actor.tenantId(),
        actor.correlationId()
    ));
}
```

This snippet illustrates the structure. A real `AuditOutboxEvent` must capture actor type/id, service identity, subject/initiator if any, action, resource, policy decision, event ID, and operation/causation links. Never place secrets or sensitive payloads in the outbox.

For particularly sensitive actions, if durable audit/outbox persistence fails, you may need to reject the operation or hold the action in a pending state. That policy must match risk level and business requirements. Never silently execute a privileged change when mandatory auditing cannot be recorded.

For side effects in systems external to the database, use sagas/outboxes or appropriate workflow orchestration. Audit events should distinguish `requested`, `accepted`, `submitted`, `succeeded`, `failed`, and `compensated`; never log `succeeded` merely because a command was dispatched.

## 10. Protecting Data Inside Audit Events

Audit logs are valuable for investigations, but also become concentrated stores of sensitive data. Logging entire requests/responses can turn logs into repositories of passwords, tokens, personal data, and payment details.

### 10.1. Data Minimization

Record only the data required to prove the action and support investigation:

- Actor/subject IDs within stable namespaces.
- Service/workload identity and issuer.
- Action, resource type/ID, and tenant at permitted granularity.
- Policy decision, reason code, and outcome.
- Timestamp and operation/correlation/causation IDs.
- Before/after changes as field names and sensitivity-reduced values when change auditing is needed.

Avoid logging:

- Access tokens, refresh tokens, API keys, passwords, cookies, private keys, or secrets.
- Full card numbers, CVVs, payment authentication data, or unnecessary special data.
- Full request/response payloads when only specific fields are needed.
- Sensitive personal content when an identifier or controlled hash suffices for tracing.

### 10.2. Masking, Pseudonymization, and Retention

When values must be kept for investigation, mask or pseudonymize them per policy. For example, log that the `email` field changed or log an internal identifier rather than the full email address. When hashing to pseudonymize, account for low-entropy inputs and dictionary attacks; HMAC with a protected key may be preferable to plain hashing in some cases.

Set retention according to purpose and legal obligations. Privilege-administration audit events may need different retention periods than technical access logs. Delete or anonymize upon expiration; backups and downstream replicas must also follow data lifecycle policies. Read access to audit logs should be narrow and itself audited.

## 11. Distinguishing Audits, Application Logs, and Distributed Traces

These three types of telemetry may share a correlation ID, yet serve different purposes:

| Data Type | Purpose | Core Content |
|---|---|---|
| Audit event | Prove who did what, on which resource, and with what outcome | Actor, subject, action, resource, authorization, timestamp, outcome |
| Application log | Diagnose internal behavior and software errors | Message, sanitized exception, component, technical context |
| Distributed trace | Measure timing and relationships across spans/hops | Trace ID, span ID, parent span, timing, dependencies |

Do not rely on distributed traces as the sole audit record: traces can be sampled, expire quickly, or lack actor/permission details. Application logs can also be altered or lack a stable schema. Audit events need dedicated schemas, retention, access controls, and integrity protections.

You can include `trace_id` inside audit events to pivot from audits into traces during investigation, but audit events must remain meaningful even when traces have been purged or were not recorded.

## 12. Testing the Audit Chain

Tests must confirm provenance is preserved across multiple hops, not merely that an event appears.

| Scenario | Expected Result |
|---|---|
| User calls API via gateway | Records exact user subject and gateway/service actor |
| Gateway calls service with valid delegated context | Target service verifies issuer, audience, expiry, scope, and logs subject + calling service |
| Caller sends spoofed `X-User-Id` | Ignored or rejected; does not alter actor in audit |
| Service lacks valid workload identity | Request rejected and unauthenticated caller recorded per policy |
| Delegation token has wrong audience or is expired | Rejected; no side effects occur |
| Service A calls service B, then B calls C | Each hop logs direct actor and links to the same operation/causation chain |
| Scheduled job runs with no user | Logs system/job identity; no fake user created |
| Provider webhook arrives | Logs provider as caller; links original transaction after webhook verification |
| Message redelivered | Event/operation linked; idempotent processing prevents duplicate side effects |
| Audit write fails during critical action | Action obeys defined fail-closed/pending policy |
| Transaction rolls back | No false success audit; outbox does not publish uncommitted events |
| Event altered after writing | Hash/signature/checkpoint validation detects mismatch |
| Event deleted or missing sequence | Continuity/checkpoint check detects gap by design |
| Log contains token/secret in payload | Redaction tests detect and prevent storing sensitive data |
| Client-supplied trace ID | Used solely for telemetry correlation; never affects identity/authorization |

### 12.1. Cross-Service Testing

Create an end-to-end scenario spanning at least three hops and one asynchronous step. Verify:

1. Initial user identity is authenticated with a clear namespace/issuer.
2. Each service logs its own direct service identity.
3. Delegation context carries only permitted scope/audience and cannot be tampered with.
4. `operation_id`, `correlation_id`, and `causation_id` connect all events accurately.
5. Downstream services reject invalid callers or invalid delegations.
6. Workers verify message producers and re-check permissions per policy.
7. The final outcome traces back to the originating request without reading secrets or tokens.

### 12.2. Tamper-Detection Testing

If using hash chains or event signatures, test altering payloads, deleting events, reordering entries, swapping key IDs, and modifying checkpoints. Validators must detect discrepancies. Test key rotation procedures so historical events remain verifiable with their corresponding public keys/checkpoints throughout the retention period.

## 13. Monitoring and Investigation Runbooks

The audit pipeline should support querying by operation ID, actor, subject, service, resource, tenant, action, and time. These queries themselves must be access-controlled because they can reveal user behavior and internal data.

Monitor these signals:

- Services invoking actions outside their scope or audience.
- Delegation chains missing hops, out of order, or containing services not in the trust registry.
- A service identity generating an anomalous volume of requests.
- Clusters of `deny` or `indeterminate` events on sensitive endpoints.
- Events lacking valid parent/causation links where business logic requires them.
- Growing outbox backlogs, delayed events, sequence gaps, or repeated consumer processing.
- Invalid signature/hash checkpoints.
- Audit collectors stopping receipt of events or a service suddenly ceasing audit emission.
- Sensitive user/tenant activity outside normal baselines.

Investigation runbooks should start from the business event, expand along operation/correlation IDs, verify signatures or origins at each hop, cross-check service identities and delegation grants, and correlate with distributed traces/application logs. Never conclude that a user performed an action solely from an unverified header or trace tag.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Logging only user ID, omitting service actor | Unknown which service executed the action | Record actor and subject separately |
| Logging only service name, dropping user initiator | Loses requester provenance | Propagate verified delegation |
| Trusting `X-User-Id` or `X-Role` from clients | Audit attribution spoofing and possible privilege escalation | Verify tokens/delegation; strip untrusted headers |
| Using trace IDs as identity proof | Attackers fabricate fake context | Use traces strictly for correlation |
| Forwarding access tokens without audience checks | Token substitution and overly broad privilege exposure | Token exchange/audience matching target service |
| Downstream trusts upstream to have authorized | One buggy service opens unauthorized access | Each service enforces local policy |
| Writing audit after side effect without transaction/outbox | Missing events or inaccurate outcome records | Transactional outbox/appropriate workflow |
| Logging full requests/responses | Leaks tokens, PII, and payment data | Data minimization and redaction |
| Using traces as sole audit log | Sampling/retention causes missing evidence | Dedicated audit store |
| Hash chain where checkpoints share write permissions | Privileged attacker rewrites the whole chain | Sign and store checkpoints independently |
| Ignoring retries/duplicate messages | Duplicate audits and side effects | Event IDs, idempotency, and causation |
| Assigning a user to scheduled jobs | Misattributed accountability | Record system/job actor explicitly |

## 15. Service and User Audit Chain Review Checklist

- [ ] Direct actor, user subject/initiator, and client are clearly distinguished.
- [ ] Every service hop authenticates callers via workload identity, mTLS, or appropriate tokens.
- [ ] User context flows via verified token exchange/delegation; self-declared headers are never trusted.
- [ ] Delegation carries issuer, audience, scope, expiration, and resource/action constraints.
- [ ] Every service enforces authorization at its own boundary.
- [ ] Audit events carry event IDs, operation/correlation/causation links, and reliable timestamps.
- [ ] Event types distinguish authorization decisions from business outcomes.
- [ ] Async workers verify producer, message integrity, and delegation; retries are idempotent.
- [ ] Audits are durably recorded via transaction/outbox for actions requiring guarantees.
- [ ] Audit store is append-only with access control, retention, and tamper monitoring.
- [ ] Hashing/signatures/checkpoints match risk level and are stored independently.
- [ ] Tokens, API keys, secrets, passwords, or unnecessary sensitive payloads are never logged.
- [ ] Trace IDs serve correlation only, never identity or authorization.
- [ ] Tests cover cross-service propagation, header spoofing, bad delegation, replay, outbox failure, and tamper detection.
- [ ] Alerts exist for dropped events, broken chains, invalid signatures, backlogs, or services halting audit emission.

An audit chain is trustworthy when every hop verifies its caller and delegation, records service actor separately from user initiator, links events with operation/causation IDs, and protects logs from tampering. Combined with per-service authorization, transaction/outbox durability, data minimization, and cross-system testing, operations teams can trace an action from the entry API through every executing service and worker without confusing the requester, executing service, and tracing metadata.
