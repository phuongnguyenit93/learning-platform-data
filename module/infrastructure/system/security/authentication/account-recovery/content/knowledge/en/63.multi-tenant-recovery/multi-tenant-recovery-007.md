# Tenant recovery audit: auditing account recovery in multi-tenant systems

## 1. Recovery auditing must preserve exact tenant boundaries

In a multi-tenant system, a user may belong to multiple organizations, while support staff may be assigned to specific tenants. An "MFA reset approved" event lacks meaning if it does not show which organization the approval belonged to, who held authority in that scope, and which credential the operation affected.

**Tenant recovery audit** is the recording, protection, querying, and reconciliation of recovery events within an authoritatively determined tenant scope. It must serve accountability while preventing audit data from becoming a cross-organization access path.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, events may involve lost passwords, MFA, passkeys, or authentication devices; risk assessment, one-time tokens, identity verification, anti-abuse, and session control. Every step must retain its link to the exact subject, account, and administrative boundary.

Two requirements must be satisfied simultaneously:

- Tenants can view recovery evidence within the scope they are authorized to manage.
- Tenants must not learn of another organization's cases, evidence, memberships, or activity merely because the same user appears in both places.

An event having a `tenantId` field is insufficient. That field must be resolved accurately, tamper-proof on the write path, and consistently enforced on read, search, export, and storage paths.

## 2. Clarifying tenant-owned accounts versus shared identities

Before designing auditing, the product's identity model must be understood.

| Model | Example | Consequence for recovery audit |
| --- | --- | --- |
| Tenant-independent accounts | Each organization has its own accounts and credentials | Recovery can attach directly to a single tenant account |
| Platform-wide principal, tenant memberships | One identity signing into multiple workspaces | Credential changes may affect multiple memberships; identity and tenant scopes must be distinguished |
| Federated identity via tenant provider | Organization manages sign-in with its own IdP | Must record provider scope and corresponding administrative authority |
| Support accounts with delegated rights | Platform staff acting under an access grant | Must record both platform actor and authorized tenant |

A tenant admin with membership management rights does not implicitly get to reset platform-wide credentials for a multi-tenant user. If the system allows such an operation, permissions must be defined separately and impacts controlled explicitly.

Audits must represent the **scope of the modified credential**, not merely the tenant currently selected in the UI. Models may distinguish `TENANT_ACCOUNT`, `TENANT_IDENTITY_LINK`, and `GLOBAL_PRINCIPAL`.

For shared-identity recovery, an authoritative root event can be stored in the platform's identity domain with minimal projections generated for each authorized tenant. Projections do not copy lists of other tenants, identity evidence, or information the receiving organization is unauthorized to view.

## 3. Tenant context must come from authoritative sources

Headers, query parameters, subdomains, or a request field can aid routing, yet do not prove the caller has rights to the named tenant.

For a recovery operation, the server must verify:

1. Who is the authenticated actor?
2. Which tenant does the actor have current permissions or an access grant for?
3. Which scope do the case, target account, and credential belong to in authoritative data sources?
4. Is the specific action permitted in that scope?

The event's tenant comes from resource resolution and verification outcomes, not just copying `X-Tenant-Id` from the request. If the client sends tenant A while the case belongs to tenant B, the action must be rejected or handled by the appropriate authorization gate; never rewrite the event to tenant A to make it appear valid.

Paths without user sessions also need authoritative tenant context: workers, schedulers, webhooks, and notification services. A queue message must reference a server-verified case and scope, and the consumer must verify source and target bindings before creating effects.

If the tenant cannot be determined, never default to the current tenant, the first tenant, or a broadly readable shared tenant. Failed events must go to a protected platform pipeline or quarantine area for investigation, with explicit access scopes.

## 4. Recovery events requiring tenant scope

Not only successful outcomes require auditing. Out-of-scope attempts and blocked decisions help detect abuse.

| Event group | Details to explain |
| --- | --- |
| Recovery initiation | Which account and tenant scope the request belongs to, via which channel |
| Identity verification | Method, outcome, and appropriate evidence reference |
| Risk assessment | Decision to proceed, block, or require additional checks |
| Approval | Actor, permissions, approved scope, case version, and expiration |
| Grant issuance or consumption | Purpose, token reference, scope, and consumption outcome |
| Factor or credential change | Change type, target, and impact scope |
| Session control | Which credentials or sessions fell under revocation, application outcome |
| Completion, cancellation, expiration | Final state and remaining active restrictions |
| Audit access | Who searched, viewed, or exported which tenant's events |
| Scope violations | Actions rejected due to tenant, resource, or permission mismatch |

Never log real tokens, TOTP secrets, recovery codes, or passwords. An opaque token reference and consumption state suffice to link events without turning audits into a store of login capabilities.

Depending on the model, rejection events may contain data readable only by the platform. Tenant UIs should not expose out-of-scope tenant names or target accounts just to explain why a request was denied.

## 5. Event schema and distinct actor scopes

Which tenant an actor belongs to, which tenant they are delegated to act in, and which tenant they are affecting can be different concepts.

A conceptual event:

```json
{
  "schemaVersion": 1,
  "eventId": "event_example_63",
  "eventType": "RECOVERY_FACTOR_REPLACEMENT_APPROVED",
  "occurredAt": "2030-04-01T08:00:00Z",
  "tenantId": "tenant_example",
  "scopeKind": "TENANT_ACCOUNT",
  "tenantAccountReference": "account_reference",
  "recoveryCaseId": "case_reference",
  "caseVersion": 5,
  "actorReference": "actor_reference",
  "executorReference": "support_service_reference",
  "delegationGrantReference": "delegation_reference",
  "approvalReference": "approval_reference",
  "policyVersion": "tenant_recovery_policy_reference",
  "evidenceReference": "protected_evidence_reference",
  "outcome": "SUCCEEDED",
  "reasonCode": "INDEPENDENT_APPROVAL_ACCEPTED",
  "sourceId": "recovery_service_example",
  "sourceSequence": 927
}
```

Values are illustrative only. Events are generated from authoritative state and actual decisions, not from client content claiming approval.

Fields that may need to be added depending on the system:

- Initiating actor separate from executing actor, if automation or delegation is involved.
- Access grant scope and expiration time of support permissions.
- Credential scope, provider configuration reference, or principal reference with separate read rights.
- Correlation, parent event, and session-change references.
- Data classification and projections a tenant is permitted to view.

Not all internal fields need to appear in tenant projections. Platform-wide principal IDs could enable cross-organization correlation; tenant-scoped references can be used for tenant viewers while global mappings remain in a separate investigative access domain.

## 6. Protecting the write path: do not let producers claim arbitrary tenants

A broker authenticating a service account proves only the producer's identity, not necessarily that the producer may emit events for every tenant.

Audit ingestion must verify which scopes, schemas, and event types a source is permitted to write. A producer for tenant A's integration must not self-declare `tenantId=B` and have the audit store accept it as an authoritative event of B.

Control layers may include:

- Access grants or namespaces bound to the producer.
- Case and account reference checks when the source is designed with that lookup permission.
- Protected tenant scope metadata in commands or outboxes.
- Source authentication, message integrity, and scope-field tampering protection.
- Rejecting or quarantining events missing required fields instead of auto-filling the tenant.

A valid signature alone does not resolve scope authority. If a service can sign any tenant ID while policy permits it to serve only A, ingestion must still enforce that condition.

For decisions inside a single database, recovery mutations and the audit journal or outbox can be written in the same transaction. Outbox tenant context must come from the verified entity itself, not from a request variable that could change afterward.

If events are replayed, deduplication keys must include an appropriate namespace, such as tenant, source, and event ID. Same key with differing payloads is an anomaly to investigate, not a reason to silently overwrite the old event.

## 7. Protecting the read path: tenant filters are mandatory

Tenant admins need read access to audits within their tenant's scope. Holding an `AUDIT_VIEWER` role does not implicitly permit querying every event across the platform.

A specific event query should explicitly express scope:

```sql
SELECT event_id,
       tenant_id,
       event_type,
       occurred_at,
       public_reason_code,
       outcome
FROM tenant_recovery_audit_projection
WHERE tenant_id = :authorized_tenant_id
  AND event_id = :event_id;
```

`:authorized_tenant_id` is obtained from the server's current authorization decision. Never use a client-sent tenant ID merely because the variable name sounds safe.

Control points:

- Detail, listing, and search endpoints all enforce tenant scope.
- Queries by `caseId`, `accountId`, or actor never omit the tenant predicate.
- Advanced filters do not let users expand scope beyond permissions.
- Search indexes, caches, and materialized views preserve corresponding tenant context.
- Returned data contains only authorized projections, never serializing raw internal entities.

Row-level security or separated databases can add defense layers, yet connection pool settings, service account privileges, and admin paths must still be right. Never assume partitioning by tenant automatically secures every API.

Unauthorized responses must not reveal whether an event or case of another tenant exists. Internal audits still retain details necessary for investigation within the proper authorization scope.

## 8. Java example: audit read API operating only in approved scope

The example below illustrates a service reading a tenant's projections. It does not authenticate sessions or access a real database. `AccessDecision` must be constructed server-side from the authenticated actor and current permissions, never accepted verbatim from the request body.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class TenantRecoveryAuditReader {
    public record AccessDecision(
            UUID actorId,
            UUID authorizedTenantId,
            boolean allowed) {}

    public record AuditProjection(
            UUID eventId,
            UUID tenantId,
            String eventType,
            Instant occurredAt,
            String outcome,
            String publicReasonCode) {}

    public interface Repository {
        List<AuditProjection> findLatestByTenant(
                UUID tenantId, int limit);
    }

    private final Repository repository;

    public TenantRecoveryAuditReader(Repository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public List<AuditProjection> listLatest(
            UUID authenticatedActorId,
            UUID requestedTenantId,
            AccessDecision access,
            int limit) {
        Objects.requireNonNull(authenticatedActorId);
        Objects.requireNonNull(requestedTenantId);
        Objects.requireNonNull(access);

        if (!access.allowed()
                || !authenticatedActorId.equals(access.actorId())
                || !requestedTenantId.equals(access.authorizedTenantId())) {
            throw new SecurityException("Audit scope is not authorized");
        }
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("Invalid page size");
        }

        UUID tenantId = access.authorizedTenantId();
        List<AuditProjection> events = repository.findLatestByTenant(
                tenantId, limit);

        boolean scopeMismatch = events.stream()
                .anyMatch(event -> !tenantId.equals(event.tenantId()));
        if (scopeMismatch) {
            throw new IllegalStateException("Audit repository scope violation");
        }
        return List.copyOf(events);
    }
}
```

The limit of 200 is illustrative, not a mandatory value. Real repositories must apply the tenant predicate in the query; post-read checking is only defense-in-depth, never permission to load all tenants' data and filter in memory.

The calling service must record audit-read or export actions per policy. When detecting that the repository returned the wrong tenant, do not return the remaining rows as if everything were normal; block the response and raise an investigative signal to the appropriate protected audit sink.

The example uses current permissions for a single request. An old access decision must not be reused indefinitely after a viewer's permissions are revoked. Long pagination and asynchronous exports need separate re-check policies.

## 9. Pagination, search, caches, and exports are data access paths too

Many tenant isolation bugs live outside detail endpoints.

### Pagination

Cursors must bind to the tenant, filters, ordering, and corresponding query scope. Do not let a cursor created in tenant A continue paging in tenant B. If cursors contain sensitive data or can be tampered with, appropriate protection mechanisms and server-side checks are needed.

### Search and caches

Cache keys must cover the tenant along with relevant permission and query factors. A cache keyed solely by `caseId` can return another tenant's results. Search queries must also preserve scope whether searching by email, actor, or a reason code snippet.

Never put evidence data or tokens into shared search indexes. Audit search should use minimal projections and classified fields.

### Asynchronous exports

Export jobs must record the tenant scope and granted permissions. Before executing or delivering the file, the system must handle permission revocation under current policy. A job started before an actor lost permissions is not implicitly allowed to deliver data afterward.

Result files require access control by tenant and recipient or granted permission. An object path containing a tenant ID does not by itself guarantee isolation. Signed URLs can act as bearer capabilities; restrict scope and lifetime and avoid exposing them in logs or improper channels.

If audits change or late events arrive during export, the report must explicitly state the cutoff and data scope. Do not describe a checkpoint-based export as complete current history unless that condition is proven.

## 10. Shared identities need selective projections

Suppose principal P is a member of tenants A and B. P undergoes platform-wide credential recovery. A root event may need to capture impacts on P's sessions and credentials, yet A must not thereby learn that P holds membership in B.

One way to structure this:

```text
Root identity event — specialized platform access rights
  ├── Tenant A projection: permitted visible impact in A
  └── Tenant B projection: permitted visible impact in B
```

Projections can notify that the credential underwent recovery and tenant sessions must re-authenticate, if policy allows. They do not contain organization lists, identity evidence, or detailed reasons exposing another party's data.

Projection generation must rely on verified relationships and disclosure policies. Never emit events to every tenant in a client-supplied list. Nor use A's projection as proof that A's admin is permitted to execute platform-wide recovery.

Global links for investigation may need to exist, yet only a specially privileged group may look them up. Tenant-scoped references reduce cross-correlation ability; they do not replace authorization when a viewer can access the mapping source.

## 11. Integrity, sequences, and durable per-tenant auditing

Audits must detect tampering, loss, or replay of events without generating false alarms due to tenant filtering.

If a source uses a global sequence for A, B, and C, A's viewers will see legitimate gaps. Do not conclude every gap means A is missing events. Per-tenant and per-source sequences, protected checkpoints, or design-appropriate scope proofs can be used.

Occurrence time and ingestion time can differ. Timestamps alone do not prove an approval preceded token issuance. Case versions, decisions, and execution states must be linked via meaningful references.

Mechanisms such as append-only logs, hash chains, signatures, or MACs can help protect integrity per the threat model. Yet if an actor can rewrite both history and checkpoints, or a signing source is allowed to forge any tenant, cryptography alone does not solve scope authorization.

Audits require appropriate durability and recovery strategies. Restoring an old snapshot must not uniquely erase revocation events or tenant decisions after the checkpoint. When an undetermined history gap exists, record it explicitly and apply restrictions or reconciliation instead of assuming no event means no action.

Retention and deletion rights must be enforced strictly within scope. An audit management operation for tenant A must not delete partitions, keys, or manifests protecting tenant B. On shared infrastructure, operational procedures must identify shared resources before making changes.

## 12. Audit access must itself be audited

Recovery data can reveal when users lost devices, support interactions, factor types, and security operations. Reading audits is therefore an action requiring control, not just a reporting feature.

An access event can record:

- Authenticated actor and access grant used.
- Authorized tenant read, projection type, and time range.
- Action: view details, search, export, or download file.
- Result count or job reference, without copying full results into logs.
- Allow or deny outcome with safe reason codes.

Do not log raw queries if they contain emails, phone numbers, or unnecessary sensitive data. Filter types or fingerprints may be used per policy, though fingerprints do not automatically anonymize data if input values are easily guessable.

Do not design an infinite loop where "reading audit creates an event, reading that event creates another event." Access events can go to a dedicated journal and be surfaced under explicit rules. Recording must not accidentally disclose another tenant to the person querying.

Support staff need temporary read permissions scoped by case, reason, and duration when policy requires. Platform privileges should not mean permission to view every tenant's evidence without purpose.

## 13. Monitoring boundary violations and resource limits

Signals worth investigating may include:

- An actor switching tenant IDs repeatedly within a sequence of rejected requests.
- A producer emitting events for a tenant outside its access grant.
- Mismatches across case reference, account reference, and tenant context.
- Attempts to reuse another tenant's cursor or export URL.
- A support account accessing multiple tenants outside its work scope.
- Events missing tenant context or differing payloads sharing the same deduplication key.
- Unusual spikes in audit latency or quarantined events.

Alerts must route to the team authorized to handle that scope. Tenant A should not receive notifications containing B's resource details merely because an out-of-scope request originated from an actor of A. A redacted tenant alert and a separately protected platform investigative alert may be needed.

High-volume tenants must not cause loss of critical audits for other tenants. Quotas, processing partitions, backpressure, and headroom can be applied per architecture. However, never sample away critical recovery decisions merely to keep dashboards clean.

If audits cannot be durably recorded for a sensitive action, behavior must follow that action's policy. Grant issuance or consumption paths may need to be blocked; read-only diagnostic operations may have separate rules. Never apply a global audit-skip mode across the whole system when one tenant causes overload.

## 14. End-to-end example: tenant A admin views recovery of a multi-org user

Linh is a member of tenants A and B, using a platform-wide principal. Linh loses her authentication device and completes recovery through the platform's identity domain. The root event holds evidence references and session-handling outcomes, readable in full only by a specialized privileged group.

Tenant A receives the projection it is authorized to know: Linh's member account in A is subject to re-authentication under policy. The projection does not list B and contains no identity documents used to verify Linh.

Ha is A's audit viewer. When Ha views events, the API authenticates the actor, verifies current permissions for A, and queries projections for the exact tenant. Submitting B's event ID to the same endpoint returns neither B's data nor details disclosing that B has a corresponding case.

Ha creates an export, and then Ha's audit permissions are revoked before the file is delivered. The system evaluates permissions at delivery time per policy, refusing to send the file merely because the job was once approved. The decision and outcome are recorded in the access audit.

Meanwhile, an integration producer for A sends an event self-declaring ownership by B. Ingestion detects the scope mismatch, retains the trace in the protected investigative pipeline, and does not place that event into B's official audit as an action authorized by B.

This example shows tenant scope must hold end to end—from event source to projection, API, export, and investigation. Filtering only on a single UI screen does not create tenant isolation.

## 15. Common design mistakes

| Mistake | Consequence | Design direction |
| --- | --- | --- |
| Copying tenant ID from request into audit | Can spoof scope or mask cross-tenant operations | Resolve resources and permissions from authoritative sources |
| Querying solely by event ID | Exposes events outside the tenant | Mandatory tenant predicate and resource authorization checks |
| Defaulting audit viewer role to platform-wide scope | Tenant admins view other organizations' data | Grants scoped by tenant, projection, and data type |
| Sending full global events to all memberships | Leaks org associations and identity evidence | Protect root event separately, use selective projections |
| Treating authenticated producer as allowed to write any tenant | Services can spoof another tenant's events | Verify source authority by scope and event type |
| Caches or cursors unbound to tenant | Results or next pages get mixed | Include scope in cache keys, cursors, and server checks |
| Exports skipping permission re-checks after job creation | Revoked users still receive data | Check permissions at defined execution and delivery gates |
| Logging full tokens or evidence | Audit becomes a secret store | Use reason codes and controlled references |
| Treating filtered global sequence gaps as missing events | False alarms or misread completeness | Use appropriately scoped checkpoints and sequence semantics |
| Implicitly including global credential reset in tenant admin rights | Impacts accounts beyond tenant authority | Separate credential scope and corresponding recovery permissions |

Tenant recovery auditing is valuable when every event preserves a trustworthy scope, every access path enforces proper authorization, and sensitive evidence never crosses organizational boundaries. Platform-wide investigative capabilities require a dedicated permission domain, while tenants receive only information genuinely within their authority.
