# Tenant Deletion and Revocation of Associated Credentials

Tenant deletion is the process of terminating a tenant and revoking all access to data, APIs, services, and resources granted to that tenant. It is not merely a `DELETE` statement on a single table. A tenant may still have active login sessions, refresh tokens, API keys, OAuth grants, service accounts, webhook secrets, client certificates, signed file download URLs, pending jobs, integration connections, and data copies in caches or downstream systems.

If you delete only the tenant record while credentials remain valid, an old client can keep calling APIs or a worker can keep processing data. If you revoke only credentials without fencing routing and asynchronous tasks, previously authenticated requests can still write data after deletion begins. Therefore, a safe process needs a clear sequence: verify the request, block new access, revoke credentials, drain in-flight workloads, apply data retention/erasure policies, verify outcomes, and keep a tombstone to prevent the old tenant from being reactivated unintentionally.

In API Security, tenant deletion is a highly privileged business flow. It requires function authorization, permission checks on the specific tenant, appropriate approvals, auditing, and pre/post-execution testing. Knowing `tenantId` does not mean a caller is authorized to delete that tenant.

## 1. Distinguishing Deactivation, Offboarding, and Data Erasure

Before designing the API, define precisely what "delete tenant" means. The following operations differ:

| Operation | Purpose | Result |
|---|---|---|
| Deactivation / suspension | Temporarily pause a tenant | Blocks or limits access; data and credentials may be retained for restoration |
| Offboarding | End service relationship | Revokes permissions, integrations, and workloads; handles data per agreed policy |
| Logical deletion | Mark tenant as deleted in the system | Tenant is no longer served; data may remain during retention period |
| Data erasure | Remove data from in-scope systems | Deletes or renders data inaccessible per policy and applicable requirements |
| Cryptographic erasure | Destroy tenant-specific encryption keys | Data encrypted with those keys becomes undecryptable if no other key copies exist |

Do not treat a non-null `deleted_at` column as proof that data has been physically erased. Likewise, do not destroy keys or erase data immediately upon receiving a request if the tenant is under a legal hold, retention mandate, or active investigation. Retention, legal hold, data residency, and contractual rules must be confirmed by an authorized owner before irreversible steps execute.

A common design is blocking access immediately, transitioning the tenant to `DELETION_PENDING`, and executing revocation and erasure via a trackable asynchronous workflow.

## 2. Inventorying All Tenant Credentials and Access Points

You cannot revoke credentials the system does not know about. Maintain an inventory linked to tenant, owner, purpose, expiration, and status. Common categories include:

| Category | Examples | Action Upon Tenant Deletion |
|---|---|---|
| User sessions | Session cookies, access/refresh tokens, remember-me tokens | Revoke sessions and refresh token families; invalidate server-side sessions |
| API credentials | API keys, personal access tokens, client secrets | Revoke keys/grants; delete or disable hashes/secret references |
| OAuth grants | Consents, refresh grants, tenant-specific client registrations | Revoke grants and related tokens; disable client registrations exclusive to the tenant |
| Service identities | Service accounts, workload identities, robot users | Disable principals, revoke roles and credentials |
| Webhook credentials | Signing secrets, callback tokens | Stop sending/receiving webhooks and revoke secrets |
| mTLS / certificates | Client certificates, private key references | Revoke certificates or bindings and update trust stores per supported mechanism |
| Cloud/integration access | IAM roles, storage access keys, database credentials | Revoke tenant-specific policies/grants and secrets |
| File access | Pre-signed URLs, download tokens, share links | Revoke if supported; otherwise wait for designed short TTLs and block at gateway/storage proxy |
| Encryption keys | Tenant data-encryption keys or key-encryption keys | Disable/destroy per retention and approval workflow |
| Internal jobs | Export jobs, scheduled tasks, queue consumer grants | Cancel, drain, or isolate jobs; revoke execution permissions |

The inventory must cover both system-issued credentials and credentials the tenant connected to external providers. For example, a tenant may have configured OAuth integrations with a CRM, cloud storage, or payment provider. The system should delete stored tokens and call provider revocation APIs where supported. Where no revocation API exists, document the limitation and guide the owner/tenant through required steps.

Never store raw secrets in the inventory. Store only IDs, fingerprints, secret-manager references, credential types, tenant, status, expiration dates, and metadata required for revocation. Raw credentials should be accessed only through a secret manager under least privilege.

## 3. Controlled Tenant Deletion Flow

A state machine helps services and workers determine what stage a tenant is in and which actions are allowed. Example:

```mermaid
flowchart TD
    A[Receive tenant deletion request] --> B[Verify caller, tenant ownership, and approval]
    B --> C{Valid request?}
    C -->|No| X[Reject and audit]
    C -->|Yes| D[DELETION_REQUESTED]
    D --> E[Fence tenant: block APIs and new writes]
    E --> F[ACCESS_FENCED]
    F --> G[Revoke sessions, keys, grants, service identities]
    G --> H[CREDENTIALS_REVOKED]
    H --> I[Cancel/drain jobs, webhooks, and integrations]
    I --> J[WORKLOADS_DRAINED]
    J --> K[Retention/legal hold and data disposition]
    K --> L[Erase data, indexes, files, and keys per policy]
    L --> M[Reconcile and verify]
    M --> N{Sufficient evidence?}
    N -->|No| O[BLOCKED / RETRY / MANUAL REVIEW]
    O --> M
    N -->|Yes| P[DELETED + TOMBSTONE]
```

Specific steps depend on the system, but the crucial principle is **fence first, revoke credentials immediately after, and only then clean up workloads and data**. Never wait until database deletion finishes before blocking APIs. If a particular credential type cannot be revoked instantaneously, implement compensating controls so all tenant requests are rejected at the server.

## 4. Verifying Authorization to Request Tenant Deletion

Tenant deletion endpoints have high impact and are typically irreversible. Before starting, the server must verify:

- The caller is authenticated with valid credentials.
- The caller holds a dedicated permission, e.g., `tenants:delete` or `tenants:offboard`.
- The caller has permissions on that exact tenant, not merely general function access.
- The requester holds an appropriate role per contract or tenant governance procedures.
- The tenant ID from path/request matches the caller's permissions; never trust a self-declared `tenantId` in the body.
- Step-up authentication, re-confirmation of intent, or independent approval is present if warranted by impact.
- No known blockers exist, such as legal holds, active migrations, or unfinished transactions requiring resolution first per policy.

Example decision matrix:

| Actor | Tenant | Condition | Outcome |
|---|---|---|---|
| Tenant owner | Own tenant | Re-authenticated and meets contractual terms | May request offboarding |
| Tenant owner | Another tenant | Any | Reject |
| Support agent | Assigned tenant | Has support permissions but lacks delete permission | Reject deletion |
| Platform administrator | Any tenant | Holds privileged permission and policy approval | Allow via controlled workflow |
| Service account | Scoped tenant | Granted specific cleanup permission only | Execute granted actions only |
| Anonymous | Any tenant | Unauthenticated | Reject |

If tenant deletion requires two-person approval, never allow the same principal to both request and self-approve. Record requester identity, approver identity, justification, and timestamp. Never let support agents use a broadly privileged utility endpoint to bypass governance workflows.

## 5. Fencing the Tenant Immediately Upon Request Acceptance

Once verified, the first step is marking the tenant so it no longer accepts normal traffic. A control-plane state like `DELETION_PENDING` or `ACCESS_FENCED` must be understood consistently across all relevant entry points.

Example metadata:

| tenant_id | lifecycle_state | authz_version | routing_version | deletion_requested_at |
|---|---|---:|---:|---|
| `tenant-A` | `ACTIVE` | 18 | 12 | `NULL` |
| `tenant-B` | `ACCESS_FENCED` | 31 | 4 | `2026-11-18T09:00:00Z` |

When fencing:

- Reject new API requests for the tenant based on the verified tenant context.
- Block creation of new sessions, refresh tokens, API keys, OAuth grants, and service identities.
- Block new data writes, job creation, file uploads, or webhook registrations.
- Stop or throttle traffic from known clients/integrations.
- Invalidate stale membership/routing/authorization caches or bump versions so nodes observe the change.
- Prevent the tenant from being reactivated by a profile update request or reuse of an old tenant ID.

Fencing must be enforced at the server/gateway and relevant services. Simply hiding the tenant in the UI is insufficient. If JWTs are self-contained and resource servers do not check tenant status, old tokens will still be accepted until expiration. For tenant deletion, implement tenant status/revocation-version checks on critical operations, or short access token TTLs combined with appropriate denylists/introspection.

If the control plane is unreachable, sensitive endpoints must fail closed. Never fall back to a default tenant or treat a missing tenant as active.

## 6. Revoking Access Tokens, Refresh Tokens, and Sessions

Different token types have different revocation behaviors:

- **Server-stored opaque refresh tokens:** mark revoked or revoke the tenant's entire token family; all subsequent refresh attempts fail.
- **Opaque access tokens:** introspection/resource servers can check active status and reject once the grant/session is revoked.
- **Self-contained JWT access tokens:** valid signatures can still pass verification after tenant deletion. Early revocation requires checking tenant/session status, token versions, `jti` denylists, or introspection; otherwise tokens remain valid until `exp`.
- **Session cookies:** clearing cookies client-side is insufficient; the server must revoke the session ID or session family in the session store.
- **Remember-me/device tokens:** require dedicated inventory and revocation state; do not assume standard logout clears everything.

For example, when tenant B enters `ACCESS_FENCED`, the resource server can verify tenant state before sensitive operations:

```java
TenantLifecycle lifecycle = tenantLifecycleService.getState(
        authenticatedPrincipal.tenantId());

if (!lifecycle.allowsApiTraffic()) {
    throw new TenantAccessRevokedException();
}

authorizationService.requirePermission("invoices:read");
return invoiceService.findVisibleToCurrentPrincipal(invoiceId);
```

This is pseudocode; state can be short-lived cached or pushed via revocation events. Caches need invalidation/versioning so fencing takes effect within the committed SLA. For high-risk data and actions, avoid relying on long-lived caches of tenant status.

## 7. Revoking API Keys, OAuth Grants, and Client Registrations

API keys are often long-lived and used by scripts or integrations without interactive users. Upon tenant deletion:

1. Enumerate all keys belonging to the tenant, including expired keys still stored in the management system.
2. Mark keys as revoked in the server-side verification store.
3. Disable keys at gateways, API management layers, or key-verification services.
4. Remove secret references from secret managers per retention and investigative needs.
5. Revoke OAuth grants, consents, and refresh token families for integration clients.
6. Disable tenant-specific client registrations if no longer needed.
7. Verify old keys cannot invoke endpoints or mint new credentials.

If API keys are hashed, retain hashes/revocation records long enough to recognize and reject old keys. Immediately deleting every trace can prevent the system from distinguishing a revoked key from a nonexistent key, while reducing auditability. Raw keys must never be stored for recovery.

For OAuth, revoke grants at the authorization server and check issued tokens. A JWT access token does not vanish merely because its grant was revoked. Resource servers need status checks or bounded lifetimes to prevent old tokens from accessing a fenced tenant's data.

## 8. Revoking Service Accounts, Workload Identities, and Cloud Permissions

Tenants may have service accounts for data synchronization, reporting, or partner API calls. These principals bypass user login flows and are easily overlooked.

Inventory and revoke:

- Disable tenant-owned service accounts or robot users.
- Remove role bindings, group memberships, and permission grants.
- Revoke client secrets, private keys, API keys, and credentials stored in secret managers.
- Revoke IAM roles/policies for tenant-specific object storage, queues, databases, analytics, or cloud resources.
- Revoke workload identity federation bindings, certificates, or trust relationships.
- Stop scheduled tasks, integration workers, and webhook deliveries.
- Verify principals retain no access through groups or inherited policies.

If a credential is shared across multiple tenants, do not revoke the shared credential in a way that disrupts other tenants. Revoke tenant-specific bindings/grants first. If a shared secret is found to be compromised or cannot be scoped per tenant, execute a coordinated rotation plan, assess blast radius, and update all affected consumers.

## 9. Webhooks, Integrations, and External System Credentials

Webhooks are often bidirectional:

- The system sends events to tenant-configured endpoints.
- The tenant or partners send callbacks/webhooks into the system's APIs.

During offboarding:

- Stop scheduling new event deliveries for the tenant.
- Cancel or mark retrying deliveries; stop sending after fencing unless policy dictates otherwise.
- Revoke tenant signing secrets and callback tokens.
- Delete or disable endpoint registrations, subscriptions, and OAuth integrations.
- Call provider revoke/disconnect APIs if supported.
- Verify old webhooks cannot trigger tasks or alter closed tenant data.

For inbound webhooks, the server must verify signatures using the right tenant's secret/certificate and check tenant status before processing events. Never verify the signature and ignore lifecycle state. A validly signed webhook belonging to a fenced tenant must still be rejected or quarantined per policy.

Never send tenant deletion notifications to arbitrary callback URLs without verifying authorization and integration contracts. Outbound offboarding notifications to providers should use approved endpoint lists and be audited.

## 10. Handling In-Flight Jobs, Queues, Exports, and Connections

After fencing, in-flight requests, active transactions, queued jobs, or messages already picked up by workers may still exist. Use a bounded drain phase:

- Reject new jobs for the tenant.
- Cancel scheduled jobs and recurring tasks.
- Cancel unstarted jobs; mark jobs invalid if picked up by workers afterward.
- For running jobs, allow safe completion or request termination at checkpoints.
- Check tenant lifecycle state right before workers read/write data or trigger side effects.
- Stop exports/downloads and revoke access links as supported by the system.
- Process dead-letter queues and retry queues; prevent stale messages from re-executing after tenant deletion.
- Close tenant-specific connection pools or credentials once no valid transactions remain.

Messages should carry a tenant reference and job ID, never self-asserted permissions or raw credentials. Workers must authenticate service identities and query tenant status from the control plane. Never trust an old message merely because it was created prior to fencing.

For jobs that already produced export files, determine applicable retention, who may download them, and when they must be deleted. A pre-signed URL may keep working until expiration if object storage does not support revocation. Shorten exposure with brief TTLs, deleting/re-ACLing objects, or placing a download proxy that checks tenant state.

## 11. Data Disposition: Retention, Erasure, and Cryptographic Erasure

Once access is fenced and workloads have drained, execute data disposition per approved policy. Inventory by system:

| Data Location | Required Action |
|---|---|
| Primary database | Delete or anonymize tenant data per retention; verify foreign keys and shared records |
| Read replicas/materialized views | Verify deletions propagate; prevent replicas from continuing to serve data |
| Object storage | Delete tenant objects/prefixes; check versioning and incomplete multipart uploads |
| Search indexes | Delete documents and update aliases/indexes; confirm queries return zero results |
| Caches | Invalidate keys per tenant/object as well as routing/authorization caches |
| Analytics/data warehouses | Delete or process data per retention and lineage traceability |
| Queues/dead-letter queues | Purge or quarantine messages containing tenant data per policy |
| Exports/staging | Delete temporary files, managed downloads, and unneeded artifacts |
| Logs/audits | Retain required compliance records; strip unneeded data or apply pseudonymization per policy |
| Backups | Apply expiry/retention; record when the final copy expires |

Never delete shared reference data actively used by another tenant. Before deleting records, verify ownership relations, foreign keys, shared objects, and legitimately shared data. Shared file objects may require removing the tenant's association rather than deleting the underlying content.

### Cryptographic Erasure

If each tenant has a dedicated data-encryption key or key-encryption key, destroying the key can render encrypted data undecryptable. However, verify:

- All key copies, backups, replicas, and escrows are handled per policy.
- No plaintext data or unencrypted exports remain.
- Keys are not shared with other tenants.
- Key destruction is approved and audited.
- Key destruction does not violate legal holds or mandatory retention.

Cryptographic erasure does not automatically remove objects or metadata. It works only when every data copy needing protection truly depends on the destroyed key and no alternative decryption path exists.

## 12. Backups, Replicas, and Final Expiration Deadlines

Backups are often immutable or managed under retention schedules. Not every system can selectively scrub one tenant from every backup. Therefore, policy must clarify:

- Which backups contain tenant data and each backup type's retention window.
- Whether selective deletion is possible or expiration must be awaited.
- That backup restores must apply tombstones/deletion ledgers before opening traffic.
- That deleted data must never resurrect after disaster recovery or environment restores.
- How backups under legal hold are managed and access-restricted.
- Whether evidence exists showing procedural deletion or key destruction once retention expires.

A major risk is restoring an old backup after a tenant has been deleted. Without an independent deletion ledger/tombstone, deleting the tenant only from the live database allows records to reappear. Restore pipelines must replay the deleted-tenant list and revocation events before allowing data requests.

## 13. Tombstones to Prevent Unintended Tenant Recreation

After primary data erasure, retain a minimal tombstone to prevent old IDs from being reused or restored by stale jobs. A tombstone might look like:

```json
{
  "tenantId": "tenant-B",
  "lifecycleState": "DELETED",
  "deletionId": "del-2026-0091",
  "deletedAt": "2026-11-18T10:30:00Z",
  "authzVersion": 32,
  "routingVersion": 5,
  "dataDisposition": "ERASURE_COMPLETED",
  "restorePolicy": "DENY"
}
```

This is illustrative metadata, not a fixed schema. Retain only the minimal fields required to block reactivation, support auditing, and safeguard restores. Tombstones should not contain raw credentials or unnecessary personal data.

All tenant creation flows must ensure old IDs cannot be reallocated while a tombstone exists. If the product permits tenant restoration, it must be an explicit separate workflow with permissions, approvals, data verification, and freshly issued credentials. Never reactivate old refresh tokens, API keys, or service accounts.

## 14. Designing an Idempotent, Resumable Workflow

Tenant deletion spans distributed steps and can be interrupted. Every step must be idempotent: re-running must not mint new credentials, delete another tenant by mistake, or corrupt completed states.

A workflow record might look like:

```sql
CREATE TABLE tenant_deletion_job (
    deletion_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    state VARCHAR(40) NOT NULL,
    requested_by VARCHAR(200) NOT NULL,
    approved_by VARCHAR(200),
    requested_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    last_error_code VARCHAR(80),
    completed_at TIMESTAMP
);

CREATE UNIQUE INDEX one_active_deletion_per_tenant
ON tenant_deletion_job (tenant_id)
WHERE state NOT IN ('COMPLETED', 'CANCELLED');
```

This is an illustrative schema; adapt partial index syntax to your database and define terminal states. Creating the deletion job and emitting the trigger event should use a transaction/outbox so state changes never happen without emitting the event, nor do duplicate events fire.

Pseudocode example for request intake:

```java
@Transactional
DeletionAccepted requestDeletion(TenantId tenantId, Principal actor) {
    authorization.require(actor, "tenants:delete", tenantId);
    approvalPolicy.requireApprovalIfNeeded(actor, tenantId);

    Tenant tenant = tenantRepository.findForUpdate(tenantId)
            .orElseThrow(TenantNotFoundException::new);

    if (tenant.isDeleted()) {
        return DeletionAccepted.alreadyCompleted(tenantId);
    }

    tenant.fenceAccess();
    tenant.incrementAuthorizationVersion();
    deletionJobRepository.createIfAbsent(tenantId, actor.subject());
    outboxRepository.add(TenantDeletionRequested.of(tenantId));

    return DeletionAccepted.started(tenantId);
}
```

This is pseudocode. `findForUpdate` or compare-and-swap must prevent two concurrent requests from spawning duplicate workflows. Fencing the tenant and inserting the outbox event must commit in the same transaction. Downstream workers process each step with idempotency keys, retry policies, dead-letter handling, and checkpoints.

Never hold a single database transaction open while deleting across external systems. Each distributed step needs its own state, timeout, retries, and recovery path. If a provider fails to revoke credentials, transition the workflow to `BLOCKED` or `MANUAL_REVIEW` rather than falsely marking it `COMPLETED`.

## 15. API Responses and Deletion Status Reporting

The endpoint can accept requests asynchronously:

```http
POST /api/tenants/{tenantId}/deletion-requests
Authorization: Bearer <access-token>
Idempotency-Key: 1d2e...
Content-Type: application/json

{
  "reason": "CUSTOMER_OFFBOARDING"
}
```

If valid and the workflow is created, the API can return `202 Accepted` with `deletionId` and initial status. Never return raw credentials, storage locations, internal details, or provider internals. Restrict status endpoints to callers authorized to view that workflow.

Example:

```json
{
  "deletionId": "del-2026-0091",
  "tenantId": "tenant-B",
  "status": "ACCESS_FENCED",
  "acceptedAt": "2026-11-18T10:00:00Z"
}
```

Distinguish "request accepted," "access fenced," "credentials revoked," and "data erasure completed." Never return `200 Deleted` immediately when only creating the workflow. If customer support visibility is needed, expose status and policy-based estimated timelines without disclosing sensitive operational internals.

## 16. Auditing, Alerting, and Error Handling

Tenant deletion requires full traceability. Audit events should record:

- Tenant reference and deletion ID.
- Requesting principal, approving principal, and executing service identity.
- Evaluated permissions/policies and outcomes.
- Justification, timestamp, and correlation ID.
- Each credential type revoked, provider response, and confirmation timestamp.
- Jobs/queues drained or canceled.
- Erasure results for databases, files, indexes, caches, keys, and backup retention.
- Exceptions, blocked steps, handler, and next action.

Never log access tokens, refresh tokens, API keys, private keys, secrets, or full tenant data in audits. Log only credential IDs/fingerprints and revocation outcomes.

Alert when:

- A fenced tenant still sees successful write requests.
- A revoked credential continues to be accepted by a service.
- Stale jobs re-execute after tenant deletion.
- Provider revocation fails or keys remain unrevoked.
- A deleted tenant reappears after restore/replication.
- An operator attempts to delete a tenant outside their assigned scope or skips approval.
- A workflow remains stuck in a state past its SLA.

When a step fails, keep the tenant in a non-serving state and retry or escalate to manual review per runbook. Never automatically revert a tenant to `ACTIVE` simply because a provider timed out. Reopening a tenant requires a separate approved restoration workflow.

## 17. Testing Tenant Deletion and Credential Revocation

Tests must verify deletion authorization, fencing effectiveness, and every associated credential type. Use tenants A and B to verify deleting A never impacts B.

| Scenario | Outcome to Verify |
|---|---|
| Caller lacks `tenants:delete` | Rejected; no deletion job created and tenant not fenced |
| Owner requests deletion of another's tenant | Rejected per object authorization |
| Valid request accepted | Tenant transitions to fenced state and event written via outbox |
| Duplicate request with same idempotency key | Does not spawn multiple workflows or duplicate revocation side effects |
| Old access token of fenced tenant | API rejects per tenant/session status or designed revocation mechanism |
| Old refresh token | Cannot mint new access/refresh tokens |
| Old API key or OAuth grant | Cannot call APIs or obtain new credentials |
| Service account/workload identity | Loses access to tenant resources after revocation |
| Validly signed inbound webhook | Rejected/quarantined if tenant is fenced |
| Retrying outbound webhook | Stops delivering once policy mandates halt |
| Old queued job | Worker checks lifecycle state and triggers no unauthorized side effects |
| Issued signed URL | Revocation/TTL behavior verified; cannot download past committed policy window |
| Stale cache/routing | Requests cannot pass through or access fenced tenant data |
| Erasing tenant A data | Tenant B and legitimate shared data remain unaffected |
| Restoring old backup | Tombstone/deletion ledger applied before traffic opens |
| Credential provider revocation failure | Workflow does not report completion; retries/manual review and alerts fire |
| Legal hold/retention active | Data retained strictly within scope while tenant access stays blocked |
| Workflow replays after crash | Completed steps cause no wrong side effects or credential resurrection |

Integration tests should exercise APIs, token validation, gateways/resource servers, token stores, job workers, and mocked provider adapters. Testing a standalone `revoke()` method does not prove every endpoint actually rejects old credentials.

## 18. Completion Verification and Evidence Retention

Do not mark a tenant `DELETED` solely because all workers returned success. Define explicit completion criteria:

- Tenant is fenced across every relevant API entry point and service.
- Revoked tenant credentials cannot be refreshed or used.
- Tenant-specific service accounts, webhooks, integrations, and cloud grants are disabled/revoked or have approved exceptions.
- In-flight jobs, queues, scheduled tasks, and retries have been drained/handled.
- Databases, object storage, search, caches, and analytics have completed disposition.
- Keys are destroyed where policy allows; backups have documented retention/expiration.
- Tombstone/deletion ledger is stored in the control plane and enforced on restores.
- Zero valid write requests or side effects occurred after the fencing timestamp.
- Audits/evidence suffice to prove each step and any remaining exceptions.

The outcome may be `COMPLETED_WITH_RETENTION` if data must remain in backups or under legal hold per policy. This state should make clear the tenant is inaccessible even though copies remain during retention. Never claim complete physical erasure if only logical deletion occurred or backups have yet to expire.

## 19. Implementation Checklist

- [ ] Distinguish deactivation, offboarding, logical deletion, and data erasure.
- [ ] Verify caller, permissions, tenant ownership, and approvals before starting the workflow.
- [ ] Maintain an inventory of sessions, tokens, API keys, OAuth grants, service accounts, webhooks, certificates, IAM, and encryption keys.
- [ ] Fence the tenant in the control plane and at all API entry points before cleanup.
- [ ] Revoke refresh token families, sessions, and grants; explicitly address JWT access token revocation limits.
- [ ] Revoke API keys, service identities, cloud permissions, and integration credentials.
- [ ] Stop webhooks, scheduled tasks, exports, and queue jobs; workers verify tenant lifecycle before side effects.
- [ ] Apply retention/legal holds before erasing databases, files, indexes, analytics, or encryption keys.
- [ ] Handle backups/restores using tombstones or deletion ledgers.
- [ ] Build idempotent workflows with state machines, outboxes, retries, checkpoints, and manual review.
- [ ] Prevent shared credentials or shared data belonging to other tenants from being revoked/deleted by mistake.
- [ ] Provide auditing, alerting, and evidence for every revocation/erasure step.
- [ ] Test stale credentials, stale jobs, stale caches, cross-tenant isolation, and restore scenarios.
- [ ] Mark complete only after verification criteria pass; record any active retention or exceptions.

## Conclusion

Secure tenant deletion is an end-to-end workflow terminating access and data processing across the entire system. Verify deletion authority, fence the tenant first, revoke sessions/tokens/API keys/OAuth grants/service identities and integration credentials, then drain jobs and enforce retention/erasure policies. Tombstones, deletion ledgers, idempotent workflows, and stale-credential testing prevent tenants or access rights from resurrecting after retries or restores. Report completion only with evidence across every layer; if backups or legal holds retain copies, the final state must accurately reflect those boundaries.
