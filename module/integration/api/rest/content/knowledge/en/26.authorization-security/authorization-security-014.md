# Audit Logging for Critical Changes and Protecting Sensitive Data

## 1. What Questions Do Audit Logs Answer?

A REST API may return **204 No Content** after an administrator grants refund approval permission. Later, security needs to know **who** granted permission, **to whom**, **when**, **in which tenant**, **under what authority**, and **whether the change actually persisted to data**. Application logs like `"POST finished in 36 ms"` do not answer those questions adequately.

An **audit trail** is a structured sequence of events for accountability, investigation, reconciliation, and detecting critical changes. It differs from application logs used for debugging, access logs recording network requests, and metrics measuring system health. Audit logs must be **trustworthy yet data-minimized**, because an audit store itself can concentrate access privileges, identifying info, and secrets.

This lesson belongs to the **Authorization and Security** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources, URIs, HTTP methods/status codes, clear contracts, authentication/authorization, idempotency, and Java/Spring testing. Examples use **Java 17+, Spring Boot 3.x, Spring Security 6.x, Spring MVC, and Spring Data JPA**; specific retention/regulatory rules must follow applicable organizational and regional policies.

Objectives:

- Choose the right **operations to audit** and define events reflecting business outcomes.
- Build a structure covering **actor, action, target, tenant, time, outcome, and correlation ID**, without dumping raw request bodies.
- Keep **tokens, passwords, PII, payment data, and keys** out of audit logs.
- Ensure critical events are **not lost on transaction commit or temporary broker outages**.
- Restrict audit modification/deletion, viewing, and extraction via authorization, integrity controls, and retention.
- Implement a Spring REST flow and test HTTP/security/transaction behavior properly.

## 2. Distinguishing Audit Logs from Other Log Types

| Record type | Example | Primary purpose | Can it replace audit? |
| --- | --- | --- | --- |
| **Access log** | POST /users/{id}/roles returned 204 | Entry traffic, latency, HTTP status | **No**: does not show what change committed |
| **Application log** | "Role service called" | Debugging code bugs and execution flow | **No**: may be sampled or have log levels changed |
| **Security event** | Invalid token, permission denied, policy changed | Detecting attacks/anomalies | Can feed audit, needs distinct semantics |
| **Audit event** | ROLE_GRANTED for user u-42, outcome COMMITTED | Accountability for business changes | **Yes**, if durability/integrity policies are met |
| **Metrics/traces** | Request p95, trace span | Observing performance/dependencies | **No**: traces may be sampled and expire quickly |

Auditing is not "log everything, keep forever." Recording excessive uncategorized events raises costs, hides critical events during investigations, and increases data leak risk.

### HTTP Example

~~~http
POST /api/v1/users/u-42/role-assignments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "user-42-v7"

{
  "role": "REFUND_APPROVER",
  "reasonCode": "SUPPORT_ESCALATION"
}
~~~

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
~~~

When the grant **commits**, the system must emit a matching audit event. Never log the access token or the entire HTTP body. **`If-Match`** in this example is the validator of the role-assignments collection itself, supplied by GET on the collection; never reuse another resource's ETag by mistake. If adding **`Idempotency-Key`**, the server needs a dedicated storage/dedup contract; neither mechanism **creates audit records automatically**.

## 3. Which Events to Record and When?

Start from **risk assessment** and organizational accountability needs, not HTTP method names alone.

| Operation group | Suggested event | Distinctions needed |
| --- | --- | --- |
| Grant/revoke role, scope, admin rights | ROLE_GRANTED / ROLE_REVOKED | Who granted, which permission, which target, tenant |
| Reset MFA, change recovery email | MFA_RESET / RECOVERY_CONTACT_CHANGED | Record change type, **never full secret/email** |
| Create/revoke API key or credential | API_KEY_CREATED / API_KEY_REVOKED | Only key ID/fingerprint, **never store key value** |
| Approve refund, adjust balance | REFUND_APPROVED / BALANCE_ADJUSTED | Amount, currency, reference per policy |
| Change security, policy, or audit config | SECURITY_POLICY_CHANGED | Both requester and approver |
| Export sensitive data or external share | SENSITIVE_EXPORT_REQUESTED / COMPLETED | Purpose, scope, record count/job identifier |
| Unauthorized access, token failure | ACCESS_DENIED / TOKEN_REJECTED | Safe context, throttled to prevent log floods |
| Ordinary resource reads | Not every GET by default | Audit only if data classification/policy requires |

**Separate attempted, denied, accepted, and committed events.** A GET/POST reaching a controller does not guarantee data was committed. For async jobs, **202 Accepted** only marks acceptance; emit separate **JOB_COMPLETED / JOB_FAILED** events when work actually finishes.

Some rejections happen **before transactions** (401/403) and can be logged via security filters/handlers on a separate channel. Committed business events should bind to **successful transactions**. Recording "ROLE_GRANTED" before a transaction rolls back leaves false audit history.

### Distinguishing Commands from State Changes

- **ROLE_GRANT_REQUESTED**: request received by system, no guarantee of change.
- **ROLE_GRANT_DENIED**: authentication/authorization or policy rejected it.
- **ROLE_GRANTED**: permission state committed.
- **ROLE_GRANT_NOOP**: permission already existed, no state change; decide whether to log separately per policy.
- **ROLE_GRANT_FAILED**: failure before commit; record as failed rather than falsely granted.

Do not conflate **HTTP status 204** with "audit event delivered to SIEM." API success and delivery latency to analytics stores are distinct concerns; document actual durability guarantees.

## 4. Audit Schema: Sufficient to Investigate, Never a Data Mirror

Illustrative envelope:

~~~json
{
  "eventId": "evt-01JZ7Q...",
  "schemaVersion": 1,
  "eventType": "ROLE_GRANTED",
  "occurredAt": "2026-11-18T09:30:00Z",
  "recordedAt": "2026-11-18T09:30:01Z",
  "actor": {
    "kind": "USER",
    "subject": "sub-123",
    "clientId": "admin-portal"
  },
  "tenantId": "tenant-a",
  "target": {
    "type": "USER",
    "id": "u-42"
  },
  "outcome": "COMMITTED",
  "change": {
    "fields": ["roleAssignments"],
    "grantedRole": "REFUND_APPROVER"
  },
  "reasonCode": "SUPPORT_ESCALATION",
  "requestId": "req-e91",
  "traceId": "trace-8c7",
  "operationId": "op-841"
}
~~~

| Field | Design invariant |
| --- | --- |
| **eventId** | Unique, immutable ID; enables transport deduplication |
| **schemaVersion** | Lets readers process older events as schemas evolve |
| **eventType** | Machine-readable, stable; never use translated prose as codes |
| **occurredAt / recordedAt** | UTC, explicitly defined; distinguishes business occurrence from sink ingestion |
| **actor** | Verified principal/service; distinguishes direct user from delegated service |
| **tenantId, target** | Scopes queries/correlation; never take tenant arbitrarily from request body |
| **outcome** | REQUESTED/DENIED/COMMITTED/FAILED from published vocabulary |
| **change** | List of **allowlisted** fields and values; never dump entities |
| **requestId, traceId, operationId** | Links requests, traces, async jobs, retries, and services |
| **reasonCode** | Standardized reason; never accept arbitrary secrets unnecessarily |

Not every event needs every field. A denied security event may **not know whether the target truly exists**; avoid leaking owner/tenant by placing unverified inputs into a "trusted target."

**Never use Java class names, stack traces, free-form log messages, or raw JSON requests** as the audit schema. Ensure events are versioned, UTC-timestamped, and separate attempts from committed changes.

## 5. Actor, Tenant, and Correlation Must Come from Trusted Sources

With a JWT resource server, callers may carry **sub, iss, aud, scope, client_id**, and a tenant claim per IdP contract. Trust claims **only after** Spring Security validates the token's signature, issuer, audience, and lifetime. When tenant rights live in the domain model, query tenant membership by principal instead of trusting a client-supplied tenantId.

Distinguish:

- **actor**: the principal executing the operation—USER, SERVICE, or SCHEDULED_JOB.
- **delegated actor**: when a service acts for a user, record both service identity and user delegation **only if verified**, never inferred from an arbitrary X-User-Id header.
- **tenant**: resource isolation boundary; both audit events and audit queries must be tenant-scoped.
- **requestId**: taken from controlled gateway/tracing or generated server-side; client-supplied values must have character/length bounds.
- **operationId**: business operation identifier linking retries, idempotency, and async processing.

Do not collapse all retries into "a single request" if investigations need attempt counts. You can maintain a **request-attempt security log** alongside a **single state-change event** for committed business actions. These two layers serve different purposes.

## 6. Protecting Sensitive Data from Event Creation

By default, **do not log everything readable**. Build schemas by **allowlist**: include only fields genuinely needed for auditing. Collector-side redaction is an extra safety net, not a substitute for source-level data minimization.

| Data type | Recommended rule |
| --- | --- |
| Passwords, OTPs, refresh/access tokens, API keys, private keys | **Never log values**; log only action type and non-usable ID/fingerprint |
| Cookies, Authorization headers, signed URLs | Never store raw; filter across requests, responses, exceptions, and tracing |
| Emails, phone numbers, addresses, account numbers | Avoid raw values; record "field changed", internal ID, or approved masked/hashed forms |
| Payment card numbers, CVVs, special financial auth data | Never log sensitive auth data; follow industry rules and tokenization |
| Roles/permissions | May record before/after role codes if audit requires; restrict log read access |
| Amounts, currencies, business references | Record when needed for reconciliation and classified; omit full payment payloads |
| IP addresses / User-Agent | Only if needed for security analysis; manage retention and note spoofability |
| Request bodies, entities, `DTO.toString()` | **Never dump raw**; future fields can leak unknown sensitive data |

### What Not to Do

~~~java
// Do NOT use in production paths:
log.info("role change request={} auth={}", request, authentication);
auditService.append(objectMapper.writeValueAsString(entity));
~~~

As DTOs/entities evolve, these lines can silently log passwordHash, phone numbers, tokens, customer metadata, or tenant secrets. Exception stack traces can also expose signed URLs, SQL parameters, or rejectedValues.

### Recording Changes via Allowlist

For example, a recovery email change event only needs:

~~~json
{
  "eventType": "RECOVERY_CONTACT_CHANGED",
  "target": {"type": "USER", "id": "u-42"},
  "change": {
    "fields": ["recoveryEmail"],
    "oldValueRecorded": false,
    "newValueRecorded": false
  },
  "outcome": "COMMITTED"
}
~~~

If investigations require correlating an identifier without storing raw values, consider **HMAC-SHA-256 with a KMS-managed secret**, including key ID/version for rotation. **Unkeyed SHA-256** on low-entropy emails/phone numbers is often vulnerable to dictionary attacks. HMAC still produces **pseudonymous personal data** linking users across events rather than "absolute anonymity"; apply matching purpose and access controls.

**Decryptable encryption** is appropriate only when lawful recovery is truly necessary, with separated permissions, envelope encryption, and key-access logging. Never use "it is encrypted" as an excuse to log every secret. Understand how key rotation or destruction affects searching/decrypting historical events.

### Preventing Log Injection

Any **reason, User-Agent, path, or externalRef** can contain newlines, control characters, odd bytes, or forged JSON. Write **structured JSON via a serializer** with length caps and proper escaping; never concatenate raw strings into multi-line forgeable logs. For CSV exports, enforce dedicated formula-injection defenses. If shipping logs to a SIEM, configure indexed fields carefully so sensitive data is not exposed in search indexes.

## 7. Consistency: Database Commit and Audit Must Move Together

A common bug:

~~~java
roleRepository.save(role);
log.info("ROLE_GRANTED ...");          // No durable audit guarantee
auditPublisher.send(event);            // Can fail after DB commit
~~~

Failure modes:

1. Database commits, then the process crashes before sending the event → **missing audit**.
2. Event sends before commit, then DB rolls back → **phantom success audit**.
3. Broker receives event, ACK to publisher drops, publisher resends → **duplicate event**.
4. Retried request after timeout emits multiple events if **attempts** and **state changes** are conflated.

For sensitive changes, use the **transactional outbox** pattern: write both the business mutation **and** an audit/outbox record inside **the same database transaction**.

~~~mermaid
flowchart TD
  A[HTTP POST /role-assignments] --> B[Authentication + authorization]
  B --> C[DB transaction]
  C --> D[Check tenant and preconditions]
  D --> E[Write role assignment]
  E --> F[Write audit outbox in same transaction]
  F --> G{Commit succeeded?}
  G -->|No| H[Roll back both business change and outbox]
  G -->|Yes| I[HTTP success]
  I --> J[Outbox relay reads committed records]
  J --> K[Broker / Audit sink]
  K --> L[Idempotent consumer by eventId]
~~~

**Exact guarantee:** when the business change and outbox share an ACID DB transaction, **both commit or both roll back together**. The relay delivers **at-least-once**, so sinks must deduplicate by `eventId`. **Never promise end-to-end exactly-once** merely because an outbox exists.

A separate audit sink can lag behind. Monitor **oldest unpublished event, queue lag, retry counts, dead-letter queues, and reconciliation**. Depending on policy, the DB outbox may be the first durable audit record; plan archival/retention after consumer confirmation rather than purging immediately on send attempts.

### Why `afterCommit` Callbacks Are Not Enough

Using `TransactionSynchronization.afterCommit` to publish audits to a broker **does not make delivery durable**. The process can crash right after DB commit and before the callback executes, losing the event. Callbacks make sense only when backed by another durable store or for explicitly best-effort telemetry.

### What If Audit Storage Fails?

Define a **failure policy by operation type**:

- For **ROLE_GRANTED, API_KEY_REVOKED, REFUND_APPROVED** requiring mandatory audits, if writing the audit outbox **inside the transaction** fails, roll back and never return success.
- For **debug telemetry** or non-state-changing request-denied signals, bounded durable queues or best-effort delivery may fit per threat model; measure dropped events and never mask failures.
- If the SIEM sink is temporarily down while the outbox committed, the API can keep serving per policy while **backlog stays safe**, alerting and repairing the relay. If the outbox fills up or durable storage fails, policy may switch sensitive operations to **fail closed**.

Never block HTTP threads waiting indefinitely on a remote log store; that increases latency, creates circular dependencies, and risks whole-system outages.

## 8. Java/Spring: Writing Roles and Outbox in One Transaction

Example service granting a role in a tenant, with the controller returning 204 on commit. Records only the **granted role**, never tokens, emails, or user entity dumps.

~~~java
public record GrantRoleRequest(
    @NotBlank String role,
    @NotBlank String reasonCode
) {}

@RestController
@RequestMapping("/api/v1/users")
class RoleAssignmentController {
    private final RoleGrantService roles;

    RoleAssignmentController(RoleGrantService roles) {
        this.roles = roles;
    }

    @PostMapping(
        path = "/{userId}/role-assignments",
        consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> grant(
            @PathVariable String userId,
            @Valid @RequestBody GrantRoleRequest command,
            @RequestHeader("If-Match") String ifMatch,
            Authentication authentication) {

        roles.grant(userId, command, ifMatch, authentication);
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

Illustrative service (repositories, policies, and event factory are application abstractions):

~~~java
@Service
class RoleGrantService {
    private final AccountRepository accounts;
    private final RoleAssignmentRepository assignments;
    private final AuditOutboxRepository outbox;
    private final TenantPolicy tenantPolicy;
    private final RevisionPreconditions preconditions;
    private final AuditEventFactory eventFactory;

    RoleGrantService(
            AccountRepository accounts,
            RoleAssignmentRepository assignments,
            AuditOutboxRepository outbox,
            TenantPolicy tenantPolicy,
            RevisionPreconditions preconditions,
            AuditEventFactory eventFactory) {
        this.accounts = accounts;
        this.assignments = assignments;
        this.outbox = outbox;
        this.tenantPolicy = tenantPolicy;
        this.preconditions = preconditions;
        this.eventFactory = eventFactory;
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_users:roles:write')")
    public void grant(
            String userId, GrantRoleRequest input,
            String ifMatch, Authentication caller) {

        String tenantId =
            tenantPolicy.requireAuthorizedTenant(caller);
        Account target = accounts
            .findByTenantIdAndPublicIdForUpdate(tenantId, userId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        preconditions.requireMatches(
            ifMatch, target.securityRevision());

        String role = tenantPolicy.requireGrantableRole(
            caller, target, input.role());
        String reason =
            tenantPolicy.requireAllowedReason(input.reasonCode());

        if (assignments.existsFor(target, role)) {
            return; // No state change; idempotency/attempt audit per policy.
        }

        assignments.save(
            RoleAssignment.newGrant(tenantId, target, role));
        target.advanceSecurityRevision();

        AuditEvent event = eventFactory.roleGranted(
            caller, tenantId, userId, role, reason);

        outbox.save(AuditOutboxEntity.from(event));
        // Same transaction: either both role and outbox commit,
        // or both roll back.
    }
}
~~~

**`Account`, `RoleAssignment`, `AuditEvent`, and repositories are skeletons** requiring implementation. `findByTenantIdAndPublicIdForUpdate` needs proper locking/consistency, a unique constraint on **(tenant_id, user_id, role)**, and real concurrency checks. **`RevisionPreconditions`** maps mismatched `If-Match` to **412**, rather than returning 409 when HTTP preconditions apply.

Spring must enable **`@EnableMethodSecurity`**, the security filter chain must validate JWT/Bearer scopes, and calls must pass through Spring bean proxies for transactions and security. Controllers never read **`tenantId` from the body** or accept unvalidated free-form reasons. When using JPA **`@Version`**, keep revision increments and ETag formatting consistent with actual versions; never manually mutate JPA-managed version fields without testing.

Create **`eventId`** within the same command with a unique outbox constraint; publishers and consumers deduplicate on `eventId`. When the role already exists, do not emit a false `ROLE_GRANTED`: emit **`ROLE_GRANT_NOOP`** on an attempt channel or return 409 per contract. Retries with the same **`Idempotency-Key`** and payload should return the recorded outcome if the server advertises idempotency.

## 9. Outbox Relay, Deduplication, and Reconciliation

An outbox relay periodically reads **committed** records, publishes them to the broker/audit sink, and marks them published. Either pollers or CDC (change data capture) can work; both must handle restarts, broker errors, and redeliveries.

~~~text
1. Select a batch of PENDING records with lock/lease.
2. Publish eventId + schema-validated payload.
3. Broker acknowledges receipt.
4. Mark PUBLISHED or save durable checkpoint.
5. On crash between steps 3–4, republish with the same eventId.
6. Sink executes INSERT with unique(eventId), safely discarding duplicates.
~~~

In PostgreSQL with multiple relay workers, use **`FOR UPDATE SKIP LOCKED`** and carefully designed claim/lease mechanics to prevent workers from colliding on records. Never hold DB transactions open across long network waits; use claim + timeout patterns and handle expired leases. Never delete outbox rows when sending starts before receiving an ACK, or audits can be lost.

**Ordering:** events on different resources rarely need global ordering. For the same target, add sequence/version numbers if investigations need to distinguish `ROLE_GRANTED` before `ROLE_REVOKED`. Late-arriving events must not cause consumers to rewrite timelines using **`recordedAt`** as business time. Store event time, ingestion time, and per-aggregate revision/sequence when needed.

**Idempotency:** `eventId` lets sinks deduplicate; retried commands can share **`operationId`** across different `requestId`s. Business unique constraints and `Idempotency-Key` deduplicate operations, **which is distinct from** broker-level audit event deduplication.

Track metrics: **oldest pending age**, outbox backlog, publish error rate, sink lag, duplicate count, and checksum failures. Set up alerts and access-controlled replay/DLQ procedures; replays must never silently alter original event contents.

## 10. HTTP Status Codes and Audit Outcomes Must Match Reality

| HTTP scenario | What the audit should reflect |
| --- | --- |
| **200/201/204** after commit | COMMITTED state change and durable outbox; response needs no audit body |
| **202 Accepted** | JOB_ACCEPTED; emit JOB_COMPLETED only when worker truly finishes |
| **400/422** validation | INPUT_REJECTED per policy; never store invalid body containing PII |
| **401** missing/invalid token | AUTHENTICATION_FAILED if policy requires, sampled/rate-limited against floods |
| **403** missing permission | ACCESS_DENIED with verified actor, never recorded as successful change |
| **404** out of tenant/scope | May log internal access denial; never reveal target actually exists |
| **409** business conflict | CONFLICT or NOOP; never emit ROLE_GRANTED without a change |
| **412** `If-Match` mismatch | PRECONDITION_FAILED, no state change recorded |
| **429/503** quota or outage | REJECTED/FAILED per cause; verify whether any transaction committed |
| **Network reset after commit** | HTTP client misses response while COMMITTED audit stays accurate; retry needs idempotency |

**HTTP status alone cannot prove a transaction committed** when workflows span multiple steps and side effects. Audit states must come from the business source of truth. For POSTs with `Idempotency-Key`, define how same-key/same-payload replays behave so state-change events emit once, while repeated HTTP requests can still appear in access logs.

### Spring Security Errors Run Before MVC

Spring Security's **`AuthenticationEntryPoint`** and **`AccessDeniedHandler`** handle many 401/403 errors before controllers. **`@RestControllerAdvice`** alone will not capture all security denials. Use controlled event handlers/filters and avoid blocking synchronously on every bad token; **never log raw `Authorization`** headers or JWTs. When logging paths, normalize route templates or cap lengths to prevent spoofing/PII leaks.

## 11. Preventing Modification, Deletion, and Forgery of Audits

Audits investigate privileged actions; therefore **those authorized to modify business state must not simultaneously be able to delete audits**. Apply defense in depth:

1. **Append-only** for committed events. App/user DB roles get INSERT only; UPDATE/DELETE/DDL in the sink belong to separate, monitored administrative workflows.
2. **Separation of duties:** running the audit store, querying data, changing retention policies, and rotating keys belong to distinct roles; audit admin actions **must themselves be audited**.
3. **Object lock/WORM or immutable storage** using provider capabilities and retention policies; never merely name a bucket "immutable."
4. **TLS in transit**, encryption at rest via KMS, restricted decrypt rights; verify backups, restores, and replication.
5. **Integrity verification** to detect altered, deleted, or reordered events; monitor periodic verification and timestamping.
6. **Fallback collection paths** so logging outages never silently drop all security events.

### Hash Chains, HMAC, and Evidence Limits

An ordered integrity chain can be computed as:

~~~text
payload_i = canonicalSerialize(event_i)
mac_i = HMAC_SHA256(K, mac_(i-1) || sequence_i || payload_i)
record = {sequence_i, keyVersion, payload_i, mac_i}
~~~

**`K`** is a KMS-managed secret key, while **`keyVersion`** simply identifies which key verifies the record and never replaces the key. Store sequences, key IDs, and anchors/checkpoints in an independent administrative domain. Re-verify sequentially to spot edits, gaps, or reordering; canonical serialization ensures identical bytes for identical events.

**Hash chains do not make logs "unforgeable"** if an attacker controls the entire chain, key, and anchor. Signatures/HMACs, WORM storage, access controls, and external anchors must work together. Integrity HMAC keys must be **separate** from email-pseudonymization HMAC keys and **separate** from payload encryption keys. Maintain key rotation, recovery, historical verification, and compromise response procedures.

Avoid a single global hash chain acting as a synchronization bottleneck at high throughput; partition by tenant/stream while explicitly defining sequence boundaries and checkpoints. Even when using an immutable ledger sink, test integrity/retention guarantees and operational permissions.

## 12. Audit Read Permissions, Search, and Exports

The audit store can be more sensitive than source resources: an operator can see **who did what**, target IDs, usage patterns, and security events. Never expose audit endpoints just because a user has `SCOPE_orders:read`.

Example internal API:

~~~http
GET /api/v1/security/audit-events?targetType=USER&targetId=u-42&limit=50 HTTP/1.1
Authorization: Bearer <audit-reader-token>
Accept: application/json
~~~

Design:

- Dedicated scopes/roles like **`SCOPE_audit:read`** and **tenant scoping**; tenant A's admin must not read tenant B's events.
- **Purpose-based access** policies for investigations, compliance, or support; highly sensitive audits may require two-person approval.
- Filter by tenant **in the query** before paging/counting. Bound limits, cursors, and time ranges; forbid arbitrary full-table scans.
- Responses contain only approved **read projection** fields; raw internal payloads and pseudonymized info may not suit every reader.
- Every **view, export, download, or audit-permission change** must emit its own audit event. Prevent infinite recursion where auditing an audit query gets audited recursively.
- Exports need watermarks/expiry, encryption, and access control; never pass long-lived signed links in logs/queries. When spawning 202 jobs, re-check permissions on download.
- Keep audits out of public CDNs/shared caches; **`Cache-Control: no-store`** fits sensitive responses.

Do not build a default UI to "query arbitrary raw JSON requests." A stable audit schema enables indexed, permission-bounded filtering by **`eventType`, `tenant`, `actor`, `target`, `time range`, `outcome`, `operationId`**.

### OpenAPI Contract for Audited Operations

~~~yaml
openapi: 3.1.0
info: { title: User Roles API, version: 1.0.0 }
paths:
  /api/v1/users/{userId}/role-assignments:
    post:
      summary: Grant role; persist audit in transaction
      description: Requires users:roles:write and tenant/target authorization.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: userId
          required: true
          schema: { type: string }
        - in: header
          name: If-Match
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [role, reasonCode]
              properties:
                role: { type: string }
                reasonCode: { type: string }
      responses:
        '204': { description: Committed; no body }
        '400': { description: Invalid payload or header }
        '401':
          description: Unauthenticated
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '403': { description: Forbidden }
        '404': { description: Target outside visible scope }
        '412': { description: If-Match no longer matches }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
~~~

OpenAPI documents the **HTTP contract**; it neither writes audits automatically, replaces scope/tenant checks, nor proves events committed. Implementation and tests enforce all three.

## 13. Retention, Deletion, and Privacy Reconciliation

**Keeping data longer is not automatically better.** Define retention by event category, risk, investigation purpose, contracts, legal obligations, and applicable data-protection policies. Never pick a single duration and claim universal industry/regional compliance.

| Issue | How to decide |
| --- | --- |
| **How long to keep?** | Policy per category/tenant/system, approved and versioned |
| **When does the clock start?** | `occurredAt` or case-closure date, clearly defined |
| **Legal hold** | Suspend deletion on valid holds, control toggle permissions, and audit changes |
| **Personal data deletion requests** | Weigh legal retention duties, minimization, and pseudonymization; never promise deleting legally mandated records |
| **Backups and replicas** | Retention/deletion must cover copies, indexes, exports, and recovery policies |
| **Encryption key expiration** | Can support crypto-shredding, while weighing impact on audit integrity/verifiability |
| **Deleting data in WORM** | Verify immutable storage retention locks before writing to avoid unresolvable conflicts |

Run **privacy impact** reviews whenever adding new audit fields. Never claim "once data enters audit logs, deletion requests or access restrictions never apply." Pseudonymized data that can still link to individuals requires matching controls.

## 14. Testing Audits: Verify Data, HTTP, and Permissions

**Mocking a service to return 204 does not prove an audit committed.** Tests need three layers: **MockMvc/Spring Security** for request–response and authorities, **database integration** for transactions/outbox, and **relay/sink tests** for at-least-once delivery, integrity, and retention. In Spring Boot 3.x, Testcontainers PostgreSQL reveals true unique-constraint and commit behavior.

Example passing integration test skeleton:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class RoleAuditIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired AuditOutboxRepository outbox;

    @Test
    void grantedRoleHasOneCommittedAuditEvent() throws Exception {
        mvc.perform(post("/api/v1/users/u-42/role-assignments")
                .with(jwt()
                    .jwt(j -> j.subject("sub-admin")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_users:roles:write")))
                .header("If-Match", "\"user-42-v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"role":"REFUND_APPROVER",
                     "reasonCode":"SUPPORT_ESCALATION"}
                    """))
            .andExpect(status().isNoContent());

        assertThat(outbox.countByEventTypeAndTargetId(
            "ROLE_GRANTED", "u-42")).isEqualTo(1);
    }
}
~~~

The example requires test fixtures: user `u-42` in `tenant-a` at revision `v7`, an admin authorized by domain policy to grant roles, a repository count method, and a real test PostgreSQL DB. **`jwt()` from `spring-security-test` mocks authentication** without checking signatures/issuer/audience; real resource-server tests must add signed tokens and mock JWKS/introspection matching the security setup.

### Required Test Matrix

| Case | Must verify |
| --- | --- |
| Valid POST, commit succeeds | 204, role granted, and **one** `ROLE_GRANTED` outbox event |
| Caller lacks token/scope | 401/403; **zero** role changes or `ROLE_GRANTED` events |
| User in another tenant | 404/403 per policy, target undisclosed and no changes persisted |
| Stale `If-Match` | 412, no `COMMITTED` event |
| Invalid reason/role | 400/422 per contract, no false event emitted |
| Audit outbox write fails | **Entire transaction rolls back**, no role change |
| Business transaction rolls back | No orphaned `COMMITTED` outbox event remains |
| Sink disconnected during publish | Outbox remains durable; relay retries without losing events |
| ACK lost after broker receives | Same `eventId` may resend, sink deduplicates |
| Two concurrent POSTs granting same role | Unique constraint, single state change and matching audit |
| `Authorization` and tokens in logs | Zero `Authorization` headers, tokens, passwords, or DTO dumps |
| Audit query from tenant B | Cannot retrieve tenant A's events |
| Schema/retention evolution | Old events still parse; export/deletion actions are audited |
| HMAC integrity / object tampering | Editing, deleting, or reordering an event is detected within verification scope |

Never put **`@Transactional` on the entire test method** and assume real commit behavior was tested: test-managed transactions often roll back afterward, masking commit-time errors. For business-critical audits, commit real transactions at the API/service boundary and assert post-request state. Test publisher retries, poison messages, and DLQs by injecting broker/sink failures rather than mocking `send()` to always succeed.

## 15. Exercise: Refund Approvals and API Key Revocation

Design two secured endpoints for a commerce system:

~~~http
POST /api/v1/refunds/ref-501/approvals HTTP/1.1
Authorization: Bearer <admin-token>
Content-Type: application/json
Idempotency-Key: approve-ref-501-v1
If-Match: "refund-501-v3"

{"reasonCode":"DOCUMENTS_VERIFIED"}
~~~

~~~http
DELETE /api/v1/api-keys/key-312 HTTP/1.1
Authorization: Bearer <owner-token>
If-Match: "key-312-v2"
~~~

Requirements: refund approval requires tenant permission and amount limits; API key revocation must never log secrets. Both actions need durable `COMMITTED` audits without logging request tokens, card numbers, or unnecessary identifiers.

Tasks:

1. Build a **threat model**: who can modify business state, who can access audits, where secrets/PII reside, and log-injection vectors.
2. Define an **event schema** with `eventId`, `actor`, `tenant`, `target`, `eventType`, `outcome`, `timestamp`, `requestId`/`operationId`, and `schemaVersion`; specify field allowlists per event.
3. Design transactional writes + **audit outbox**, unique business constraints, and `eventId` deduplication; distinguish 204/201, 202, 403, 409, 412, and network timeouts.
4. Write Java/Spring controllers/services using `@Transactional` and `@PreAuthorize`, reading actor/tenant from verified principals, never JSON bodies.
5. Design a poller/CDC relay to the audit store, bounded retries, backlog alerts, safe replays, and integrity verification.
6. Choose retention, legal hold, key management, and read/export permissions by role, tenant, and purpose.
7. Write at least **10 tests** covering HTTP, two-tenant authorization, transaction rollback, duplicate retries, broker outages, redaction, tamper evidence, and export authorization.
8. Describe a failure scenario: database commits, but broker ACK is lost; explain how to verify zero lost events and zero duplicated business events.

**Deliverables:** HTTP contract, Java/Spring skeleton, audit schema, outbox DB, threat model, test matrix, and security/retention decisions.

## 16. Checklist and Conclusion

Before operating an audit trail for a REST API:

- **Business-accurate:** distinguish REQUESTED, DENIED, COMMITTED, FAILED, and async completion.
- **Identity-accurate:** actor/tenant/scope come from trusted sources, with explicit service delegation.
- **Data-minimized:** allowlisted events; no raw tokens, passwords, PII, or request/response dumps.
- **Transaction-safe:** state changes and outbox commit together, with at-least-once replay and `eventId` dedup.
- **Permission-enforced:** business editors cannot freely edit/delete audits; reads/exports are protected and audited.
- **Integrity-protected:** append-only/WORM as needed, integrity anchors, key rotation, tamper monitoring.
- **Lifecycle-governed:** approved retention, legal hold, backup, deletion, and privacy policies.
- **Operationally observable:** track lag/backlog/failures, support replay, and fail closed for sensitive operations.
- **Thoroughly tested:** HTTP status, Spring Security, transaction rollback, tenant isolation, and broker failures.

**Conclusion:** Audit logging is not merely a log statement after a controller calls a service. It is a **trustworthy, minimized event contract tied to committed business state**. Good design answers who changed what, when, and whether it truly succeeded—while protecting credentials, personal data, and per-tenant access boundaries.
