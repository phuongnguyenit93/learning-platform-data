# Access Auditing

In a multi-module system, controlling who is permitted to read or modify data is only half the security equation. The system must also answer who accessed which resource, what action they performed, what authorization decision was made, and what the final outcome was. **Access auditing** records security-relevant events to support investigations, monitoring, reconciliation, and proof of policy enforcement.

In Spring Modulith, application events can carry audit details from business modules to a dedicated module responsible for storing or exporting audit records. This organization lets business modules publish events under an explicit contract without directly depending on the audit store, SIEM system, or reporting tools. However, audit events are only valuable when emitted at the right boundary, carrying sufficient context, persisted durably, and protected from unauthorized access or tampering.

## 1. What Does Access Auditing Record?

An access audit is a structured record of a security-relevant action. It typically records:

- **Actor:** the user, service account, or system that initiated the action.
- **Action:** the requested action, such as reading a profile, downloading a report, updating permissions, or exporting data.
- **Resource:** the target resource accessed, such as a customer profile, order, or security configuration.
- **Decision:** whether the policy allowed or denied the action.
- **Outcome:** whether the actual operation succeeded, failed, or remained indeterminate.
- **Context:** tenant, timestamp, request/correlation ID, call origin, and any reason code safe to record.

An audit record must distinguish the authorization decision from the execution outcome. For example, the system might allow reading a profile while the database query fails, or deny access before any data is read. If it logs only `ACCESS_ALLOWED`, investigators cannot tell whether data was actually returned.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is the subject? | Under which identity did the user sign in? |
| Authorization | Is the subject allowed to perform the action? | Does policy permit reading this profile? |
| Access audit | Who attempted to access which resource, and what were the decision and outcome? | User A was allowed to read profile B; request completed successfully |
| Application log | Which technical code path did the program take? | Repository query took 42 ms |
| Business event | What happened in the business domain? | Order was confirmed |

Audit records do not replace application logs or business events. Technical logs support debugging; business events describe domain state changes; audit records focus on access actions and accountability.

## 2. Defining the Audit Scope

Not every method call requires an audit record. First, identify resources and actions with security or compliance significance. Common examples requiring auditing:

- Reading or exporting personal data, financial data, or sensitive profiles.
- Accessing data belonging to another tenant or customer within a delegated scope.
- Creating, modifying, deleting, or downloading critical documents.
- Changing roles, permissions, policies, credentials, or security configurations.
- Performing administrative actions or accessing via privileged accounts.
- Denied access attempts to protected resources.
- Performing bulk operations, exports, or broad-scope queries.

For each action type, define precisely what is recorded. For example, `REPORT_EXPORTED` may be emitted once the file is successfully generated; `REPORT_EXPORT_DENIED` is recorded when policy denies it; whereas `REPORT_EXPORT_REQUESTED` indicates only that the request was accepted. Event names should accurately reflect state so readers never mistake a mere request for a completed action.

An audit matrix can align scope across teams:

| Resource | Action | When to Record | Severity |
|---|---|---|---|
| Customer profile | `READ` | After resolving actor, resource, and access outcome | High if containing sensitive data |
| Order | `EXPORT` | When export succeeds or is denied | High |
| Role/permission | `GRANT`, `REVOKE` | When the change is accepted and persisted successfully | Very high |
| Security policy | `UPDATE` | After the policy change commits | Very high |
| Public catalog | `READ` | Only when required by specific business/compliance rules | Scope-dependent |

Auditing too broadly produces high data volumes, increases costs, and hinders investigations. Auditing too narrowly misses critical actions. Agree on scope based on risk, regulatory obligations, and operational needs.

## 3. Designing the Audit Event Contract

Audit events should consist of immutable data, decoupled from internal entities and request objects. An illustrative contract:

```java
public record AccessAuditEvent(
    UUID eventId,
    Instant occurredAt,
    String actorId,
    String actorType,
    String tenantId,
    String action,
    String resourceType,
    String resourceId,
    String decision,
    String outcome,
    String reasonCode,
    String requestId,
    String correlationId,
    String source
) {}
```

Field meanings:

| Field | Meaning and Notes |
|---|---|
| `eventId` | Unique ID, stable across retries and replays |
| `occurredAt` | Timestamp when the action occurred, in UTC |
| `actorId` | Normalized internal ID; not necessarily a username or email |
| `actorType` | `USER`, `SERVICE`, `SYSTEM`, or defined category |
| `tenantId` | Verified tenant scope, in multi-tenant systems |
| `action` | Action code from a stable catalog |
| `resourceType` | Resource category; avoid using Java class names as contracts |
| `resourceId` | Lookup ID of the resource, subject to display access controls |
| `decision` | `ALLOW` or `DENY` per authorization policy |
| `outcome` | `SUCCESS`, `FAILURE`, `NOT_COMPLETED`, or agreed status |
| `reasonCode` | Safe reason code; avoid storing arbitrary exception messages |
| `requestId` | Original request ID, if applicable |
| `correlationId` | Links processing steps within the same flow |
| `source` | Application/module name or component emitting the audit |

Do not put `Authentication`, `HttpServletRequest`, `SecurityContext`, JPA entities, or entire business payloads into the event. Those objects can hold thread-bound state, credentials, sensitive data, or non-serializable references. Extract required immutable values before crossing asynchronous boundaries.

Values such as `action`, `decision`, `outcome`, and `actorType` should be governed via enums or a stable contract catalog. If using strings, validate values before persistence to prevent inconsistency across modules.

## 4. Capturing the Actor from Authenticated Context

The actor must come from an authenticated identity source, never directly from an arbitrary `userId` field in a request body. For HTTP requests using Spring Security, the application can read the principal from `SecurityContext` at the request/service boundary, inspect the principal type, and build an actor snapshot for the audit event.

Illustrative example:

```java
Authentication authentication = SecurityContextHolder.getContext()
    .getAuthentication();

AuditActor actor = actorResolver.from(authentication);
```

`AuditActor` and `actorResolver` are application-defined abstractions. The resolver must distinguish human users, service accounts, and anonymous requests; never assume the principal is always a single class or always has a username. For service-to-service calls, the actor can be the authenticated client/service identity.

For background jobs, the actor can be `SYSTEM` or a service account alongside the original initiator if the contract defines a separate field. Do not attribute a job directly to an end user as the executing actor solely because their request queued the job; distinguish `initiatedBy` and `executedBy` when both roles must be traced.

## 5. Recording Access Decisions and Outcomes

Audits should reflect the exact points at which the system knows the decision and outcome. A flow can be divided into milestones:

1. Request is received and actor is identified.
2. Authorization policy decides allow or deny.
3. If allowed, the application accesses the resource.
4. The application succeeds or fails when reading/mutating the resource.
5. The audit event is persisted according to durability requirements.

For denied access, no successful data read occurs. For permitted access that hits a database error, the decision is `ALLOW` while the outcome is `FAILURE`. For export operations, record `SUCCESS` only after the export file or output is actually produced per business definition.

Some systems require two events: `AccessAttempted` at decision time and `ResourceAccessCompleted` upon completion. This provides complete analysis at the cost of higher record volume and correlation complexity. Smaller systems may emit one combined record containing both `decision` and `outcome` once the final result is known. Choose the model suited to your investigative goals and required granularity.

## 6. Emitting Audit Events at the Right Boundary

Audit events should be created where full context of actor, action, resource, and outcome is available. You can use Spring Security filters/handlers for HTTP-layer decisions, method security for protected actions, or application services for business actions.

Do not audit only in controllers if the same use case is also invoked via schedulers, message listeners, or another module's API. Conversely, auditing at every layer can generate duplicate records for a single action. Pick one authoritative boundary and standardize event identification.

Example service emitting events after access resolution:

```java
@Service
class CustomerProfileAccessService {

    private final CustomerProfileRepository profiles;
    private final AccessPolicy policy;
    private final ApplicationEventPublisher events;
    private final AuditActorProvider actors;

    CustomerProfileAccessService(
        CustomerProfileRepository profiles,
        AccessPolicy policy,
        ApplicationEventPublisher events,
        AuditActorProvider actors
    ) {
        this.profiles = profiles;
        this.policy = policy;
        this.events = events;
        this.actors = actors;
    }

    public CustomerProfileView read(UUID profileId) {
        var actor = actors.currentActor();
        var decision = policy.canReadProfile(actor, profileId);

        if (!decision.allowed()) {
            events.publishEvent(AccessAuditEventFactory.denied(
                actor, "CUSTOMER_PROFILE_READ", profileId,
                decision.reasonCode()
            ));
            throw new AccessDeniedException("Profile access denied");
        }

        var profile = profiles.findViewById(profileId).orElseThrow();
        events.publishEvent(AccessAuditEventFactory.succeeded(
            actor, "CUSTOMER_PROFILE_READ", profileId
        ));
        return profile;
    }
}
```

This is a skeleton illustrating the emission point. `AccessPolicy`, `AuditActorProvider`, and `AccessAuditEventFactory` are application-defined components. The example must also be adapted to transaction boundaries and audit durability requirements: if an audit event is published inside a transaction that subsequently rolls back, the event may not be persisted as intended.

Read operations do not always run inside a write transaction for business data. If auditing must be durably persisted before returning sensitive data, the service must invoke an audit port with durable persistence guarantees or write the audit/outbox record in an appropriate transaction before returning results. Do not simply publish an asynchronous event and assume the record has already been saved.

## 7. Auditing Denied Access Attempts

A denied request usually ends with an exception or HTTP 403. If the audit record is written inside a transaction that rolls back, evidence of the denied attempt may disappear.

With Spring Security, denials can be captured via `AccessDeniedHandler` for authenticated requests lacking sufficient permissions and `AuthenticationEntryPoint` for unauthenticated requests. These are distinct points:

- `AuthenticationEntryPoint`: handles requests requiring authentication that lack valid credentials.
- `AccessDeniedHandler`: handles authenticated subjects not permitted to perform the requested action.

Illustrative handler example:

```java
@Component
class AuditingAccessDeniedHandler implements AccessDeniedHandler {

    private final AccessAuditRecorder auditRecorder;

    AuditingAccessDeniedHandler(AccessAuditRecorder auditRecorder) {
        this.auditRecorder = auditRecorder;
    }

    @Override
    public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        AccessDeniedException exception
    ) throws IOException {
        auditRecorder.recordDeniedRequest(request, exception);
        response.sendError(HttpServletResponse.SC_FORBIDDEN);
    }
}
```

`recordDeniedRequest` must extract actor/resource/action from authenticated data without logging raw tokens or full requests. The handler must be registered in the application's Spring Security configuration. If endpoints are protected at the method/service layer or requests arrive via message listeners, the HTTP handler does not cover those paths; audit at the corresponding boundary.

Denial audits must not become indiscriminate data-capture mechanisms. Never log passwords, bearer tokens, session cookies, secrets in query strings, or entire request payloads. When a resource ID cannot be determined due to a malformed request, record the resource type and an appropriate reason code.

## 8. Transactions and Audit Durability

Choose when to persist audits based on how mandatory the audit record is:

| Persistence Strategy | Characteristics | Suitable When |
|---|---|---|
| Synchronous direct write | Caller immediately knows whether audit persistence succeeded or failed | Sensitive actions requiring audit confirmation before completion |
| Same-transaction write | Audit record and business change commit/roll back together | Must prove business mutation and audit record are stored atomically in the same database |
| Transactional outbox write | Stores audit intent alongside changes; dispatcher delivers/writes post-commit | Durability is required while the audit sink sits outside the source transaction |
| Post-commit listener | Audit is processed after business commit | Delayed auditing is acceptable and publication persistence/recovery exists |

`@TransactionalEventListener(phase = AFTER_COMMIT)` runs after the source transaction commits. If the audit-writing listener fails, the already-committed source transaction cannot be rolled back. Appropriate publication tracking and recovery mechanisms are required.

`@ApplicationModuleListener` supports asynchronous processing at module boundaries according to your Spring Modulith version's semantics. The caller does not wait for the listener to finish. For mandatory audits, explicitly decide whether delayed auditing is acceptable or the operation must wait for audit write confirmation.

The Event Publication Registry tracks publications to listeners and helps detect incomplete publications with a suitable persistence implementation. The registry is not an immutable audit store and does not by itself guarantee an audit record reached the final audit storage. Distinguish publication state from persisted audit content.

## 9. Designing an Audit Module in Spring Modulith

You can organize a dedicated module, such as `audit`, owning the ingestion contract and audit record storage. Business modules depend only on the public event contract or an exposed audit-recording port.

```mermaid
flowchart TD
    A[Orders / Customer / Admin modules] --> B[AccessAuditEvent]
    B --> C[Spring application event]
    C --> D[Audit module listener]
    D --> E[Validate and normalize]
    E --> F[Append-only audit store]
    F --> G[Audit query API]
    F --> H[SIEM / monitoring export]
```

The Audit module is responsible for:

- Validating event contracts and permitted action/resource codes.
- Normalizing actor, tenant, timestamp, and correlation metadata.
- Deduplicating by `eventId`.
- Storing records in an append-only model.
- Enforcing retention, read authorization, and export workflows.
- Providing an audited query API for authorized readers.

Business modules should not import internal repositories or entities of the Audit module. If synchronous audit confirmation is needed, expose an interface/port with explicit semantics—such as `recordRequiredAudit(...)`—instead of accessing storage tables directly.

## 10. Example Listener for Saving Audit Records

A listener can receive events and convert them into persisted entities. Ensure the save operation is idempotent with an appropriate dedicated transaction:

```java
@Component
class AccessAuditListener {

    private final AuditRecordRepository records;

    AccessAuditListener(AuditRecordRepository records) {
        this.records = records;
    }

    @ApplicationModuleListener
    void on(AccessAuditEvent event) {
        if (records.existsByEventId(event.eventId())) {
            return;
        }

        records.save(AuditRecord.from(event));
    }
}
```

This is an illustrative example. In real implementations, a separate `existsByEventId` followed by `save` can suffer race conditions when two duplicate deliveries run concurrently. Enforce a unique constraint on `event_id` and use an insert-if-absent/upsert pattern; if an insert conflicts, treat the duplicate as already recorded.

Minimal example schema:

```sql
CREATE TABLE access_audit_record (
    event_id UUID PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL,
    actor_id VARCHAR(200),
    actor_type VARCHAR(40) NOT NULL,
    tenant_id VARCHAR(100),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id VARCHAR(200),
    decision VARCHAR(20) NOT NULL,
    outcome VARCHAR(30) NOT NULL,
    reason_code VARCHAR(100),
    request_id VARCHAR(200),
    correlation_id VARCHAR(200),
    source VARCHAR(100) NOT NULL,
    recorded_at TIMESTAMP NOT NULL
);
```

This schema is illustrative. Select database-appropriate timestamp types, indexes matching audit queries, partition/retention policies, and column length limits. `occurred_at` is when the action took place; `recorded_at` is when the audit store persisted it. These two timestamps help measure latency and investigate delayed events.

## 11. Protecting Audit Trail Integrity

Audit records have investigative value only when you can trust they have not been silently altered or deleted. A normal database table with broad `UPDATE` and `DELETE` privileges does not create an immutable audit trail on its own.

Common safeguards:

- Grant the application account only `INSERT` where needed; separate read and administrative privileges.
- Use append-only storage or storage services with retention locks when requirements warrant it.
- Ship audits to a system independent of the business workload to reduce the chance a compromised account can erase both data and traces.
- Restrict who can export, purge, or alter retention settings.
- Record all administrative operations performed on the audit system itself.
- Replicate or stream audit copies to an independent monitoring system.
- Periodically verify record completeness and readability.

Checksums or digital signatures can be added to detect tampering. A hash chain can link records sequentially, though concurrency and multi-partitioning must be handled carefully: each chain needs deterministic sequencing, update locking, or suitable signing/anchoring mechanisms. Hash chains alone cannot stop an attacker who has privileges to rewrite all data and recompute hashes unless an external anchor or key lies outside the attacker's control.

System clocks also affect auditing. Use UTC timestamps, synchronize clocks across nodes, and store sequence numbers or recorded timestamps when strict ordering is required. Never rely on a single timestamp as sole proof of ordering across multiple event-producing hosts.

## 12. Authorizing Read Access to Audit Records

Audit records can contain actor IDs, tenants, resource IDs, administrative actions, and traces of sensitive data access. Consequently, read access to audits must also be protected.

Separate these roles:

| Role | Appropriate Permissions |
|---|---|
| Audit writer | Writes records via controlled APIs; cannot update/delete historical records |
| Auditor | Reads and searches within assigned scope |
| Security operator | Investigates security events and views required metadata |
| Tenant administrator | Views only records belonging to their own tenant if policy allows |
| Platform administrator | Administers infrastructure; actions on the audit store must be audited separately |

Audit query APIs must enforce authentication, tenant authorization, and filter restrictions. Never allow a client to pass an arbitrary `tenantId` and use it directly to read audit data. Tenant scope must come from verified identity/authorization claims and be enforced server-side.

Audit queries themselves are sensitive actions. Audit searches, exports, and access configuration changes on the audit store. If an auditor downloads millions of records, export operations require limits, approvals, or separate audit events per policy.

## 13. Data Protection and Privacy

Auditing is not an excuse to copy entire business datasets into a new store. Store only the details required to answer investigative questions. For instance, reading a customer profile usually only needs actor ID, resource type/ID, action, decision, outcome, and timestamp—not copies of names, addresses, or profile contents.

Principles:

- Never log passwords, access tokens, refresh tokens, session cookies, or secrets.
- Never log full request/response bodies by default.
- Minimize personal data; use internal IDs or pseudonymous identifiers where suitable.
- Standardize reason codes rather than storing error messages that might contain sensitive data.
- Encrypt audit data at rest and in transit per security requirements.
- Set retention according to purpose, legal obligations, and data policy.
- Restrict log/export access and monitor bulk queries.

If IP addresses or device metadata must be stored, define a clear purpose and retention limit. Do not infer user identity from IP addresses without basis. Anonymization or deletion must be balanced against audit retention obligations and specified explicitly, never handled ad hoc.

## 14. Tenant Isolation in Auditing

In multi-tenant systems, each audit record must bind its tenant from a trusted source. Never take the tenant from an arbitrary payload or unverified query parameter. `tenantId` must be resolved at an authenticated boundary and copied into the immutable event.

When querying, tenant filters must be enforced at the server/repository rather than relying on UI filtering. Globally unique IDs do not replace tenant authorization: a user who knows a resource ID from another tenant must still be barred from reading that tenant's audit records.

For service-to-service calls or system jobs spanning multiple tenants, clearly record the actor type and tenant scope. If a batch runs across multiple tenants, emit separate records per action/resource or define a batch event with a controlled scope list; avoid ambiguous records where impacted tenants cannot be determined.

## 15. Retries, Duplicates, and Audit Completeness

Application events can be redelivered when listeners fail, applications restart, or publications recover. Audit sinks must be idempotent so a single event never creates multiple records merely due to retries.

A unique constraint on `event_id` enables deduplication. If the event ID already exists, the listener can treat persistence as complete. Checking and inserting must be concurrency-safe; do not rely solely on `exists` followed by `save` without a database constraint.

Audit completeness must also be measured. A listener might appear healthy while publications stall; a publisher might emit an event that never reaches the audit store. Monitor:

- Count of audit events emitted versus records persisted.
- Incomplete publications and age of the oldest incomplete publication.
- Latency from `occurredAt` to `recordedAt`.
- Count of duplicates discarded and validation errors.
- Count of quarantined or unrecoverable events.
- Discrepancies between sensitive actions executed and corresponding audit records during reconciliation.

Do not treat the Event Publication Registry as the sole proof of audit completeness. The registry tracks publications; the audit store holds records used for investigation. Reconcile both whenever compliance audits require end-to-end evidence.

## 16. Choosing Fail-Open vs. Fail-Closed When Auditing Fails

If auditing fails to record, should the system proceed with the action or reject it? No single answer fits every case. The decision depends on resource sensitivity and control requirements.

| Action Type | Policy to Consider |
|---|---|
| Reading public, low-risk data | May allow proceeding during transient audit sink outages if durable queuing or alerting exists |
| Reading personal/sensitive data | May require durable audit persistence before returning data |
| Changing permissions or security configs | Typically requires atomic auditing with the mutation or audit/outbox confirmation before completion |
| Privileged administrative access | May fail-closed when auditing cannot be guaranteed per policy |
| Denied requests | Must attempt to record denials; if the audit store fails, use fallback channels and alerts |

Fail-closed protects auditability but can reduce availability if the audit store suffers an outage. Fail-open preserves service availability at the risk of missing audit trails. Decide the policy per action type, codify it in explicit rules/configuration, and test it. Never silently swallow audit exceptions.

## 17. Audit Events and Spring Security

Spring Security provides multiple enforcement points: authentication filters, authorization managers, method security, and exception handlers. Auditing can integrate at these points, but avoid recording the same action redundantly across multiple layers.

A common design:

- Authentication success/failure is recorded via appropriate security event listeners or authentication handlers.
- HTTP-layer authorization denials are recorded via `AccessDeniedHandler` or equivalent handlers.
- Sensitive resource accesses are recorded in application services where resource/action and outcome are known.
- Role/permission changes are recorded in the same transaction updating the policy.

Spring Security emits authentication-related events such as success/failure depending on the enabled authentication mechanism. Those events do not automatically provide full resource IDs or data-read outcomes. For resource access auditing, application services usually have more accurate business context.

Do not record every `AuthorizationManager` invocation as an audit record if a single request passes through multiple check layers; define a single canonical event semantics for each auditable action. Lower-level decisions can be kept in separate technical security logs.

## 18. Correlation and End-to-End Traceability

An access operation can traverse a gateway, application, multiple modules, and storage systems. `requestId` or `correlationId` links related records, while `eventId` identifies one specific audit event.

Distinguish:

- `eventId`: unique ID of the audit event.
- `requestId`: ID of the specific incoming request.
- `correlationId`: ID linking a chain of work or business workflow.
- `causationId`: ID of the event/command that directly triggered the current action, if needed.
- `traceId`: distributed trace ID per tracing standards.

Do not overload one ID for all purposes when semantics differ. When crossing async boundaries, pass required metadata inside events or message headers; never rely on `ThreadLocal`, MDC, or `SecurityContext` surviving onto worker threads.

Audit records should store both action time and recording time. When events arrive late, these two timestamps distinguish execution time from system processing delay.

## 19. Testing Access Auditing

Tests must confirm records are emitted at the right moment, contain accurate data, and exclude prohibited information.

| Scenario | What to Verify |
|---|---|
| Valid user reads resource | Actor, action, resource, decision, and outcome are accurate |
| User is denied | Denial record exists even though request ends with 403 |
| Authentication fails | Anonymous/attempt actor recorded per policy without storing credentials |
| Database read fails after allow | Decision is allow, outcome reflects failure |
| Tenant mismatch | Data is not read; tenant scope and denial are recorded accurately |
| Audit listener fails | Publication/recovery or fail-closed policy behaves properly |
| Event redelivered | Unique event ID prevents duplicate records |
| Audit event missing fields | Validation rejects and logs error safely |
| Unauthorized user queries audits | API denies and may audit the denied query attempt |
| Audit export | Enforces limits, authorization, and records export actions |
| Sensitive data | Tokens, passwords, and payloads do not appear in records/logs |
| Record modification or deletion | Storage permissions block unauthorized writes or tampering is detected |

In unit tests, verify event factories, policy mappings, and actor resolution. In integration tests, use real databases/persistence to verify transactions, unique constraints, and publication lifecycles. Security tests must cover both allow and deny branches; testing only happy paths misses denied access attempts that are critical for auditing.

## 20. Operations and Responding to Anomalies

Audit records are useful only when reviewed. Signals to monitor include:

- An actor reading an unusual volume of resources in a short period.
- Repeated consecutive denials against the same resource or tenant.
- A service account accessing outside its normal scope.
- Role/permission changes outside approved windows or workflows.
- A tenant administrator querying another tenant's audit logs.
- Spikes in exports or broad-scope audit queries.
- Rising audit publication backlogs or persistence latency.
- Gaps between sensitive actions executed and corresponding audit records.

Do not conclude malicious activity from a single metric alone. Use appropriate correlation rules combined with context and verification workflows. For critical alerts, record who investigated, when, the decision, and follow-up actions as a separate audit trail.

## 21. Design Checklist

- [ ] Scope of auditable resources and actions is clearly defined.
- [ ] Audit events distinguish actor, action, resource, decision, and outcome.
- [ ] Actor/tenant are taken from authenticated sources, never trusting arbitrary request fields.
- [ ] Event contract is immutable with explicit event ID and UTC timestamp.
- [ ] No credentials, tokens, or unnecessary sensitive payloads are placed in audits.
- [ ] Audits are emitted at a boundary with full context and without duplicate emission.
- [ ] Denied accesses and authentication failures are recorded per policy.
- [ ] Transaction/outbox/`AFTER_COMMIT` is chosen according to durability requirements.
- [ ] Event Publication Registry is not confused with the audit store.
- [ ] Audit sink is idempotent with a unique constraint on event ID.
- [ ] Audit storage is append-only or has equivalent integrity controls.
- [ ] Writer, auditor, operator, and tenant admin roles are clearly separated.
- [ ] Tenant isolation is enforced in server-side queries.
- [ ] Retention, encryption, export, and deletion have explicit policies.
- [ ] Fail-open/fail-closed behavior is decided per risk level.
- [ ] Metrics, alerts, reconciliation, and investigation workflows are in place.
- [ ] Tests cover allow, deny, failure, duplicate, privacy, and unauthorized audit query cases.

Access auditing produces structured evidence of who did what to which resource, under what authorization decision, and with what outcome. In Spring Modulith, modules can publish audit events to a dedicated module, though reliability depends on emission points, transaction boundaries, persistence, idempotency, and recovery policies. Combining minimal audit contracts, protected append-only storage, query authorization, and publication reconciliation enables thorough access investigations while preserving module boundaries and data protection.
