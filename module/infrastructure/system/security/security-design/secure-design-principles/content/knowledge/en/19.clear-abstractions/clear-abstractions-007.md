# API Names Reflect Risk Level: Designing Clear Abstractions Without Hiding Security Impact

## 1. Why Do API Names Matter for System Security?

**Clear abstractions** are a design principle requiring a component's interface to **truthfully express behavior, required permissions, bounds, and major consequences**. API consumers must be able to reason accurately from names, data types, and contracts about whether a call is **read-only**, **mutates data**, **deletes**, **grants privileges**, **transmits information externally**, or **triggers a hard-to-reverse workflow**.

Imagine an SDK with a method:

~~~python
account.refresh()
~~~

The name `refresh` makes developers think it merely reloads account state from the server. However, if the actual implementation **rotates API keys, revokes old sessions, and emails the account owner**, this name conceals major security impacts. A caller holding only view privileges could invoke this API by mistake and cause an outage.

Another example:

~~~python
# Function looks read-only yet can write internally.
invoice = repository.get_or_create_invoice(customer_id)
~~~

`get_or_create_invoice` is more honest than `get_invoice` by mentioning `create`, yet merging two operations still makes **permission requirements hard to determine**, side effects hard to predict, and nonexistent-resource cases hard to test. When the invoice exists, callers need read permission; when missing, callers suddenly need create permission and may trigger notifications or billing.

**The goal of naming is not sprinkling scary words to frighten developers**, but avoiding abstractions that conceal **a privilege or state transition**. API names must pair with contracts and real enforcement; **good naming alone cannot block unauthorized behavior**.

This lesson belongs to the **Clear Abstractions** chapter of the **Secure Design Principles** module. When designing API names that reflect risk level, we practice **least privilege, secure defaults, defense in depth, and fail securely**, identify trust boundaries, reduce the attack surface, and evaluate architectural decisions **prior to implementation**.

### Learning Objectives

After this lesson, learners will be able to:

1. Classify an API's risk level by **action, data, scope, reversibility, and granted privileges**.
2. Spot misleading names like `get` that writes data, `validate` that commits, or `delete` that actually purges all dependents.
3. Design **name + data types + preconditions + authorization + side-effect contract** so callers do not accidentally trigger dangerous impacts.
4. Distinguish HTTP semantics (safe/idempotent) from **permission checks and business correctness**.
5. Apply confirmations, impact scoping, approvals, idempotency, and auditing to high-risk commands when warranted by risk.
6. Write tests detecting calls with **hidden effects**, bypass paths, and mismatches between names, docs, and behavior.

## 2. API Names Are a Behavioral Promise, Not an Authorization Mechanism

An API can be viewed at four levels:

| Level | Question | Example |
|---|---|---|
| **Name** | What will API consumers expect the call to do? | `previewDeletion` |
| **Contract** | What are the inputs, outputs, preconditions, side effects, and errors? | Returns list of objects eligible for deletion; zero DB writes |
| **Enforcement** | Who may call it, and which objects may it touch? | `resource:delete:preview` scoped by tenant |
| **Execution** | Does the system truly honor the promise across every branch? | Preview only reads; on error never falls back to delete |

If a name sounds harmless while the implementation carries heavy impact, the abstraction is **dishonest**. If a name sounds alarming while the backend skips permission checks, the system remains **insecure**.

**Practical rule:** API names surface *security intent*; contracts define it precisely; and **PEPs (Policy Enforcement Points)** alongside data/worker/storage controls actually **enforce** those bounds.

### 2.1. Do Not Classify Risk by Keywords Alone

`deleteDraft` may carry low risk if deleting an unused private draft, whereas `getHealthRecord` can be highly sensitive despite being read-only. Conversely, `sendWelcomeEmail` looks trivial yet can disclose customer identities if the recipient is chosen improperly.

Risk depends on:

- **Confidentiality:** how sensitive is the returned/disclosed data?
- **Integrity:** what changes, and does it affect privileges or money?
- **Availability:** can it halt services, lock accounts, or delete backups?
- **Blast radius:** single object, single tenant, multi-tenant, or entire infrastructure?
- **Reversibility:** trivial undo, conditional recovery, or irreversible?
- **Privilege:** ordinary user, tenant admin, security, or control plane?
- **External effects:** sending emails, calling payments, altering IAM, publishing publicly?
- **Time and frequency:** runs synchronously or spawns jobs, retries, or recurring runs?

Names are the first signal prompting developers to pause and ask those questions.

## 3. Impact Classification Framework for Responsible Naming

You do not need a rigid numeric scale for every organization. Start with **behavioral categories**:

| Category | Examples of clear names | Potential impact | Controls to consider |
|---|---|---|---|
| **Inspect/read** | `getInvoice`, `listEligibleUsers`, `describePolicy` | Can expose sensitive data | Object/field read permissions, rate limits, risk-based auditing |
| **Validate/preview/plan** | `validateImport`, `previewPurge`, `planMigration` | Checks before executing; expected not to commit business mutations | Contractually read-only, bounded inputs, data-view permissions |
| **Create** | `createDraftInvoice`, `registerWebhook` | Adds resources, consumes quotas, triggers side effects | `create` permission, owner/tenant, quotas, idempotency |
| **Update** | `updateCustomerAddress`, `changeInvoiceStatus` | Changes state and may affect other systems | Field/object permissions, business invariants, conditional writes |
| **Replace/overwrite** | `replaceConfiguration`, `overwriteTemplate` | Overwrites prior values | Specific permissions, version/preconditions, rollback capability |
| **Publish/distribute** | `publishReport`, `sendCustomerNotice` | Expands audience or visibility scope | Audience/recipient checks, content checks, approval when needed |
| **Archive/deactivate** | `archiveProject`, `deactivateUser` | Reduces usability, changes lifecycle | Dedicated permission, state, recovery, notifications |
| **Delete/purge** | `deleteDraft`, `purgeTenantData` | Data loss; purge can be irreversible | Scope bounds, bulk-delete protection, approval, auditing |
| **Grant/revoke** | `grantRole`, `revokeAccess` | Alters authority | Grant policies, separation of duties, TTL, escalation controls |
| **Rotate/reset** | `rotateSigningKey`, `resetUserMfa` | Changes credentials or authentication ability | Specialized privilege, sequencing, incident handling |
| **Execute/admin** | `executeMigration`, `reconcilePayments` | Runs broad-impact tasks | Scope/approval, dry-run, auditing, recovery/compensation |

**`validate` is not always harmless:** validation may write logs, emit metrics, or consume CPU; clarify what counts as side effects **that do not mutate business state**. If calling `validate` reserves resources, inserts records, or sends emails, declare it explicitly or split the abstraction.

### 3.1. Action Verbs and Target Nouns

A helpful name typically states:

~~~text
<clear action verb><specific resource><key qualifier>

previewTenantDeletion(tenantId)
executeApprovedTenantPurge(planId, approvalId)
grantProjectReadAccess(projectId, subjectId)
revokeApiCredential(credentialId)
replaceWebhookDestination(webhookId, expectedVersion, newEndpoint)
~~~

Names do not always have to be long. What to avoid is **hiding privilege-defining actions** inside vague verbs like `process`, `handle`, `sync`, or `ensure`.

### 3.2. Qualifiers Must Have Verifiable Meaning

Names like `safeDelete`, `secureUpdate`, or `verifiedTransfer` create a feeling of protection, yet **safe/secure/verified** are sweeping claims. Without contracts covering scope, permissions, transactions, rollbacks, and tests, these qualifiers mislead.

Prefer names describing **concrete mechanics or outcomes**: `softDeleteDraft`, `deleteIfVersionMatches`, `transferAfterApproval`, `previewDeletion`. With those names, testers can verify exact preconditions.

## 4. Separating Reading, Validating, Planning, and Executing

Many bugs arise when APIs bundle **observation** and **mutation** into one call. Distinguish:

| Stage | Illustrative name | What is expected |
|---|---|---|
| View state | `getTenantState` | Does not change business tenant state |
| Validate data | `validateImportFile` | Returns schema/rule errors; never applies rows to business DB |
| Forecast impact | `previewTenantPurge` | Returns scope, counts, risks; performs no purge |
| Plan | `createPurgePlan` | May create a **plan record** if contract states so; never purges target data |
| Approve | `approvePurgePlan` | Records approval decision; does not directly purge when steps are split |
| Execute | `executeApprovedPurge` | Mutates/deletes data per approved plan |
| Track | `getPurgeJobStatus` | Only reads job status; never auto-retries |
| Retry | `retryFailedPurgeJob` | Can produce side effects; requires dedicated authority |

**Preview** should generally avoid changing business state; if it must persist a snapshot or bill usage, document that clearly. **Plan creation** is genuinely a write operation, so never label it "read-only" if it creates a plan resource.

### 4.1. Diagramming the Lifecycle of High-Risk Tasks

~~~mermaid
flowchart TD
    S["Request preview"] --> V["Validate input and scope-view permission"]
    V --> P["Preview/plan: list exact target resources"]
    P --> C{"Separate approval needed?"}
    C -- "Yes" --> A["Approve: verify approver"]
    C -- "No" --> E["Execute: verify permission and state"]
    A --> E
    E --> J["Scoped, idempotent, deadline-bound job"]
    J --> R["Result + audit + reconciliation"]
    V --> X["Deny / error, zero target impact"]
    A --> X
    E --> X
~~~

Splitting steps clarifies **where real side effects begin** and **distinct permissions**. Not every operation needs two-person approval; decide based on risk and operational cost.

### 4.2. Preview Must Not Be Treated as a "Guaranteed Commit"

Suppose `previewPurge` counts 127 files at 10:00, yet by 10:01 new files arrive or user permissions change. `executePurge` must recheck conditions, use versioned/expiring plans, and handle **TOCTOU**. Calling it `preview` does not freeze reality forever.

Never treat a UI "Confirm" button as **proof of permission**. User confirmation is only an intent signal; the server must still authorize the action/resource.

## 5. HTTP Methods Must Match Action Semantics

REST/HTTP APIs establish fairly stable expectations around **safe methods** and **idempotent methods**. Avoid placing destructive operations behind routes that clients, crawlers, or caches treat as read-only.

### 5.1. Safe Differs from Idempotent

- **Safe methods** in HTTP semantics mean clients **do not request state changes** as the primary intent. `GET`, `HEAD`, and `OPTIONS` are safe; servers may still write auxiliary logs or metrics.
- **Idempotent methods** have the **same intended effect on server state after one or multiple identical requests**, even if individual responses differ.
- `GET`, `PUT`, and `DELETE` are semantically idempotent; `POST` is not idempotent by default, and `PATCH` **is not guaranteed idempotent in general**.
- **Safe does not mean public, unauthenticated, or lacking confidentiality risk.** `GET /salary` still needs read authorization.
- **Idempotent does not mean authorization-free** or free of auxiliary audit/notification effects.

| Method | Common design semantics | Risk if misunderstood |
|---|---|---|
| `GET` | Retrieve representation; never use as business mutation command | Crawlers/prefetchers/caches trigger deletes or payments if route causes side effects |
| `HEAD` | Like GET without response body | Can accidentally trigger the same hidden side effects if handler is poorly built |
| `POST` | Perform action or create resource | Retries can duplicate side effects without idempotency |
| `PUT` | Create/replace representation at target resource per contract | Used as partial update or append mismatching semantics |
| `PATCH` | Partially update per patch payload | Not idempotent if performing increments/appends |
| `DELETE` | Request removal of target link/resource per API semantics | Overly broad deletion or undisclosed cascades; later responses may differ |

### 5.2. Anti-Pattern: Mutating via GET

~~~http
GET /api/accounts/42/deactivate HTTP/1.1
Host: example.test
~~~

If this request actually **deactivates** the account, it violates `GET` safety expectations. A link-previewer, crawler, or browser prefetcher can invoke that URL accidentally. Design the operation with fitting mutation semantics, such as:

~~~http
POST /api/accounts/42/deactivation-requests HTTP/1.1
Content-Type: application/json

{"reason":"requested-by-owner"}
~~~

This design must still add **authorization, CSRF protection for cookie/browser auth, replay protection, preconditions, and auditing**. Switching from `GET` to `POST` **does not solve everything automatically**.

### 5.3. Idempotency and Conditional Updates

For instance, `POST /payments` creating a transaction may need an idempotency key so network retries do not charge twice:

~~~http
POST /api/payments HTTP/1.1
Authorization: Bearer TEST_TOKEN
Idempotency-Key: payment-intent-8df3
Content-Type: application/json

{"invoice_id":"inv-A1","amount_minor":150000}
~~~

The server must **bind the idempotency key to actor/scope, payload or intent, lifetime, and durable state**; reusing a key with a different payload needs explicit error behavior. Simply naming a header `Idempotency-Key` does not create idempotency.

For configuration updates, use **ETag/`If-Match`, versions, or conditional writes** where fitting to avoid overwriting concurrent updates.

## 6. API Names Must Not Conceal Side Effects

### 6.1. Common Anti-Patterns

| Misleading name | Hidden real behavior | Clearer name / design |
|---|---|---|
| `getOrCreateUser` | Creates user and sends email if missing | Separate `findUser` and `createUser` |
| `validatePayment` | Charges card and sends payment request | `validatePaymentRequest` and `submitPayment` |
| `previewExport` | Actually writes export file to storage | `createExportPreviewJob`, stating side effects and scope |
| `refreshSession` | Revokes credentials, logs out other devices | `rotateSessionCredential` |
| `syncPermissions` | Bulk grants/revokes roles | `reconcileRoleGrants` with dry-run and scope |
| `cleanupTenant` | Purges data, caches, and backups | `executeTenantDataPurge` with plan/version |
| `resetState` | Truncates production tables | Dedicated admin API with clear resource and blast radius |
| `ensureAdmin` | Grants admin role if missing | `grantTenantAdminRole`, enforcing authority |
| `getDownloadUrl` | Issues time-limited bearer capability | `issueScopedDownloadLink` or state capability issuance |
| `save` | Upserts, notifies, publishes externally | Split `updateDraft` and `publishDraft` |
| `retry` | Re-runs transaction with side effects | `retryPaymentSubmission` with idempotency |
| `disable` | Locks all tenants in cluster | `suspendTenantAccess`, scoped by tenant |

You do not always have to split everything into separate calls. An atomic operation can execute several technical steps, provided **the contract declares security-relevant side effects callers must know**. If behavior branches on internal state, define permissions for **every possible branch**.

### 6.2. Name After *Real Impact*, Not Implementation

Names like `executeSql` or `runJob` describe mechanics while hiding intent. On a public API or low-trust service, that easily turns into an **overly broad primitive**. Names like `archiveProject` or `rebuildSearchIndexForTenant` reveal business action and scope clearly.

Instead of:

~~~python
admin_api.execute("users", "update", arbitrary_payload)
~~~

Prefer interfaces expressing the exact action requiring permission:

~~~python
user_admin_service.deactivate_user(
    principal=actor,
    tenant_id=authorized_tenant,
    user_id=target_user,
    expected_version=version,
)
~~~

This is only a syntax example. The server must still verify `actor`'s real permissions and the origin of `authorized_tenant`; a caller-chosen variable named `"authorized"` **is not proof**.

## 7. Designing Safe Boundaries: Separate Read-Only APIs from Write-Capable APIs

A clear abstraction should make it **impossible for consumers to accidentally** invoke dangerous operations through a read-only interface. Separate access capabilities by privilege level:

~~~text
DocumentReader:
  get_metadata(document_id)
  read_content(document_id)
  list_versions(document_id)

DocumentEditor:
  update_draft(document_id, expected_version, fields)
  attach_file(document_id, attachment)

DocumentPublisher:
  publish_approved_version(document_id, approval_id)

DocumentRetentionAdmin:
  plan_retention_purge(scope)
  execute_approved_retention_purge(plan_id, confirmation)
~~~

### 7.1. Abstractions Should Match Grantable Permissions

| Interface | Typical principal | Impact | Boundary |
|---|---|---|---|
| `DocumentReader` | Viewer with object permission | Reads permitted content | API authorizes per field/object |
| `DocumentEditor` | Editor in tenant | Creates/edits drafts | Domain permissions and transaction/data scope |
| `DocumentPublisher` | Approver or publisher | Releases to wider audience | Approval, classification, auditing |
| `DocumentRetentionAdmin` | Retention operator | Deletes per policy and scope | Control plane, workflow, storage IAM |

Do not put `purgeAll()` onto a `DocumentClient` interface injected into every service just to call `get()`. Destructive operations belong on **separate integrations and dependencies**, reducing accidental misuse.

### 7.2. TypeScript Example Showing Capability Separation

~~~typescript
type TenantId = string;
type DocumentId = string;

interface DocumentReader {
  getDocument(id: DocumentId, tenant: TenantId): Promise<DocumentView>;
}

interface DocumentEditor {
  updateDraft(
    id: DocumentId,
    tenant: TenantId,
    expectedVersion: number,
    changes: DraftChanges
  ): Promise<UpdateResult>;
}

interface DocumentPurgeAdministrator {
  executeApprovedPurge(
    approvedPlanId: string,
    confirmation: PurgeConfirmation
  ): Promise<PurgeJob>;
}

// Read-only controller does not even depend on the purge interface.
function createReadController(reader: DocumentReader) {
  return async (id: DocumentId, tenant: TenantId) =>
    reader.getDocument(id, tenant);
}
~~~

This snippet is **illustrative code**, omitting full types and implementations. **TypeScript interfaces do not form runtime security boundaries**: malicious clients can call HTTP directly, compromised services can use other credentials, or runtime casts can bypass types. Authentication, authorization, bounded workload identities, and data-level enforcement are still required.

### 7.3. Explicit Capabilities Instead of Ambient Privileges

Injecting only task-required dependencies/capabilities cuts mistakes. A thumbnail worker receives `ImageReader` and `ThumbnailWriter`, never `TenantAdminClient`.

Still, if every interface ultimately shares one global admin key, permission boundaries remain weak. Code/module separation should pair with **distinct IAM credentials, network access, and real policies**.

## 8. API Contracts Must Declare Effects and Preconditions

A good name is only the start. Each critical operation should have a contract summary:

| Contract element | What it must answer | Example: `revokeUserSessions` |
|---|---|---|
| **Action semantics** | What happens to resources? | Revokes active sessions for the exact user |
| **Caller/precondition** | Who may call it, in what state? | User revoking own sessions or authorized operator |
| **Resource/tenant scope** | Which objects are affected? | Single user within granted tenant |
| **Side effects** | DB, caches, emails, tokens, external systems? | Updates session store and revocation signals |
| **Reversibility** | Can it be undone? | Revoked sessions cannot be "restored" as before |
| **Atomicity** | Does one call guarantee all-or-nothing? | May propagate eventually across devices; state lag |
| **Idempotency** | Does retrying amplify impact? | End goal: target sessions remain revoked |
| **Time semantics** | Synchronous or job, privilege lifetime? | May complete asynchronously across regions |
| **Errors** | If one step fails, what does the system do? | Never report full revocation if mandatory step failed |
| **Audit/observability** | Which events must be recorded? | Actor, target, scope, decision, outcome |

### 8.1. Sample API Documentation Highlighting Critical Warnings

~~~yaml
operationId: executeApprovedTenantPurge
description: >
  Executes permanent deletion of data strictly within the scope of
  an approved purge plan; may spawn background jobs and does not
  guarantee recovery once destructive steps complete.
security:
  - tenant_retention_admin: []
request:
  plan_id: "purge-plan-id"
  expected_plan_version: "integer"
  approval_id: "approval-id"
  idempotency_key: "stable-client-intent-key"
effects:
  - "Modifies and deletes data per verified plan"
  - "Records audit; may trigger asynchronous jobs"
failure_contract: "Never widens scope or falls back to global purge"
~~~

This is a **contract documentation example**, not a complete standard OpenAPI spec or runnable config. `effects` and `failure_contract` may be team-defined docs or extensions; enforcement must still be implemented across services, jobs, and storage.

### 8.2. Explicitly Document Effects Outside Transactions

If `publishReport` writes to the DB and sends emails or triggers webhooks, rolling back the DB **cannot automatically unsend emails/webhooks**. The contract should specify:

- Which stage triggers irreversible side effects?
- Are events emitted via outbox/idempotency?
- Can retries after timeouts publish twice?
- If an external system rejects, what are the final state and reconciliation path?

An API with a clear name that promises an impossible "all-or-nothing" guarantee remains a misleading abstraction.

## 9. Action and Resource Permissions Must Match the Name

The name `deleteAccount` signals danger, yet authorization still asks **which account, in which tenant, who may delete it, and under what deletion mode**.

### 9.1. Illustrative Permission Matrix

| API | Policy action | Target / scope | Additional conditions |
|---|---|---|---|
| `getUserProfile` | `user:read` | Viewable user per tenant/grant | Sensitive field classification |
| `updateUserEmail` | `user:update_email` | Self or authorized admin | Verify new email, preconditions |
| `deactivateUser` | `user:deactivate` | Managed user in same tenant | Cannot disable out-of-scope accounts |
| `revokeUserSessions` | `session:revoke` | Permitted user's sessions | MFA/approval depending on risk |
| `grantTenantAdminRole` | `role:grant_admin` | Exact tenant and target user | No granting beyond own authority; audit |
| `previewTenantPurge` | `tenant:purge_preview` | Viewable scope | Leak no other tenant's data |
| `executeApprovedTenantPurge` | `tenant:purge_execute` | Plan matching tenant and revision | Approval, state, time/scope limits |
| `rotateServiceSecret` | `secret:rotate` | Assigned service's secret | Approval/policy; avoid leaking new secret |

A `tenant_admin` role may suffice for some actions yet must not automatically grant **every control-plane action**. Split roles/grants by risk; policies must evaluate **principal–action–resource–context**.

### 9.2. Avoid Ambiguous Bundled Actions

If the sole API is `manageUsers`, a `users:manage` policy may accidentally permit inviting users, deleting accounts, resetting MFA, and granting admin roles. Developers then struggle to know the least privilege needed per path.

Separating `user:invite`, `user:deactivate`, `role:grant`, and `mfa:reset` makes **least privilege** auditable and independently testable.

### 9.3. Names Do Not Prove Authorization Ran

Even across a gateway, service, worker, and DB calling `executeApprovedTenantPurge`, the server must still:

1. Authenticate the caller and approval source.
2. Verify **purge permission** and **tenant/resource scope**.
3. Confirm the plan is unexpired, untampered, and at the matching version.
4. Ensure workers receive an **authoritatively approved job**, never trusting client `approved=true` flags.
5. Constrain technical data/storage privileges to the task.
6. Audit and handle failure states without widening permissions.

That combines **clear abstractions** with **non-bypassability and complete mediation**.

## 10. Illustration: From an Ambiguous Function to a Controlled Data-Deletion API

### 10.1. Initial Design

~~~python
# INSECURE: generic name hides behavior and permissions.
def cleanup_tenant(request):
    if not request.user.is_authenticated:
        return response(401)
    tenant = request.body["tenant"]
    database.execute(f"DELETE FROM documents WHERE tenant_id = '{tenant}'")
    storage.delete_prefix(tenant)
    return response(200)
~~~

Flaws include **SQL injection via string interpolation**, client-asserted tenant, missing purge permission, potentially unbounded scope, missing plan/approval, file deletion outside the DB transaction, and no error-state guarantees.

Renaming it to `safeCleanupTenant` **fixes zero vulnerabilities**.

### 10.2. Design Splitting Plan and Execute

~~~python
# Pedagogical pseudocode: does not cover every production edge case.
def preview_tenant_purge(request, tenant_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)
    if not policy.can(actor, "tenant:purge_preview", tenant_id):
        return response(403)

    # Compute only across exact tenant data and permitted scope.
    summary = repository.preview_purge_scope(
        tenant_id=tenant_id,
        actor=actor,
    )
    return response(200, summary, headers={"Cache-Control": "no-store"})


def execute_approved_tenant_purge(request, tenant_id, plan_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)
    try:
        plan = plan_store.get_authoritative_plan(plan_id)
        if plan is None or plan.tenant_id != tenant_id:
            return response(404)
        if not plan.is_current_and_approved():
            return response(409)
        if not policy.can(actor, "tenant:purge_execute", plan):
            return response(403)
    except PolicyUnavailable:
        return response(503)  # Never purge when permission cannot be verified.

    job = purge_jobs.create_once(
        plan_id=plan.id,
        plan_version=plan.version,
        tenant_id=plan.tenant_id,
        scope_digest=plan.scope_digest,
        actor_id=actor.id,
        idempotency_key=request.idempotency_key,
    )
    return response(202, {"job_id": job.id})
~~~

### 10.3. Workers Must Also Know Scope, Not Just Trust Job Names

~~~python
def apply_purge_job(message, workload_identity):
    require_allowed_workload_identity(workload_identity)
    job = purge_jobs.lock_authoritative_job(message["job_id"])
    if job is None or not job.can_start():
        raise Conflict()

    plan = plan_store.get_authoritative_plan(job.plan_id)
    if plan is None or not plan.matches(job.plan_version, job.scope_digest):
        raise Conflict("Plan changed")

    # May require execution-time reauthorization depending on contract.
    require_valid_purge_authority(job, plan)
    delete_data_within_verified_plan_scope(plan)
    mark_progress_and_audit(job, plan)
~~~

**Illustrative limitations:** real systems need transaction/job locking, outboxes, per-resource state, cross-service deletion, retries, compensation, retention/legal holds, and protected data rules. The name `executeApprovedTenantPurge` only **surfaces intent**; correctness depends on implementation and verification.

### 10.4. Why Preview Alone Cannot Be Relied Upon

Previews become stale when data changes. When executing from `plan_id`, enforce:

- Version or digest of the approved scope and state.
- TTL and rules when new resources appear.
- Rechecking permissions, approvals, and preconditions at execution time.
- Ensuring plans cannot be modified post-approval without invalidating approval.
- Idempotency/retries so objects outside the initial scope are never deleted.
- Auditing actual outcomes to reconcile against preview/plan.

**Splitting into two endpoints does not guarantee two-phase safety** if workers can still be invoked directly with forged payloads or run with global privileges.

## 11. Risk-Amplifying Flags Must Be Designed Explicitly

An abstraction with a calm name that lets callers toggle `force`, `recursive`, `all`, or `skipChecks` can turn a routine call into a privileged command.

| Parameter / flag | Risk | Design direction |
|---|---|---|
| `force=true` | Bypasses preconditions or overrides state | Separate action with explicit permission/justification; never default |
| `recursive=true` | Expands scope from one object to a resource tree | Surface target set, limits, and preview/approval when needed |
| `deleteAll=true` | Turns single-item delete into bulk purge | Dedicated endpoint/action, tenant bounds, scope confirmation |
| `skipAuthorization=true` | Intentionally bypasses policy | Never accept from clients or job payloads |
| `dryRun=false` default | Forgetting the flag triggers commit | Safe default, or split preview/execute |
| `includeSecrets=true` | Leaks credentials via read APIs | Separate action permission and field minimization |
| `cascade=true` | Deletes dependent objects | Contract documents cascade and actual limits |
| `asAdmin=true` | Impersonates high privilege | Dedicated authorized workflow; never toggled in body |
| `ignoreErrors=true` | Hides real state or handles failures unsafely | Categorize errors clearly; never ignore policy errors |
| `target="*"` | Impacts all tenants/resources | Bound scope from policy; block unauthorized wildcards |

### 11.1. Do Not Rely on `dryRun` as the Sole Guard

~~~python
# Easy to misinvoke and hard to review when one flag flips total impact.
purge_tenant(tenant_id, dry_run=False)
~~~

Prefer **separate methods** with distinct permissions and types:

~~~python
preview = preview_tenant_purge(tenant_id)
approved = approve_purge_plan(preview.plan_id, reviewer_identity)
job = execute_approved_purge(approved.plan_id, confirmation)
~~~

Not every task needs three steps; this example suits **high-consequence actions**. When `dry_run` exists, test that it writes no business mutations, emits no events/payments, and triggers no apply workers.

### 11.2. Safe Defaults Must Hold When Callers Omit Parameters

APIs defaulting to `cascade=true` or `tenantScope=ALL` when a field is omitted cause incidents whenever callers forget a field. Avoid **scope-widening defaults**:

~~~text
Missing resource scope -> input error / do not execute.
Missing actor/tenant context -> no permission.
Missing required approval -> do not execute.
Unknown resource version -> conflict if action requires precondition.
Policy unavailable -> never substitute ALLOW.
~~~

## 12. API Naming for Batch, Async, and External System Operations

### 12.1. Batching Magnifies Blast Radius

`updateCustomer` differs from `bulkUpdateCustomers` in more than item count. Bulk APIs must clarify:

- Maximum items and tenants per batch?
- Is authorization evaluated per item's resource/action?
- **All-or-nothing** or **partial success**?
- How does idempotency handle duplicate items?
- Are there non-transactional side effects like emails, webhooks, or payments?
- Do returned errors leak whether another tenant's objects exist?

A `bulkDeleteAccounts` method cannot merely check `hasRole("admin")` and delete a client-supplied ID list. Keep **object-level authorization**, scoping, and business invariants.

### 12.2. Async APIs Must Distinguish "Requested" from "Completed"

~~~http
POST /api/exports HTTP/1.1
Content-Type: application/json

{"report_id":"rpt-A1"}
~~~

A `202 Accepted` response or job ID **does not mean the export file is finished**. Contracts should use clear names:

~~~text
requestReportExport(...) -> ExportJobRef
getExportJobStatus(jobId) -> PENDING | RUNNING | COMPLETED | FAILED
downloadCompletedExport(jobId) -> File / capability
cancelPendingExport(jobId) -> Result
retryFailedExport(jobId) -> JobRef / Result
~~~

`getExportJobStatus` must truly only read status without silently retrying jobs. `retryFailedExport` can trigger side effects and requires appropriate permissions, idempotency, and valid state.

### 12.3. Names Touching External Systems Must Declare Outcomes

| Ambiguous name | Real intent potentially hidden | Clearer name / contract |
|---|---|---|
| `syncCustomer` | Sends PII to external CRM | `exportCustomerProfileToCrm` |
| `updateBalance` | Sends money via payment provider | `submitFundsTransfer` |
| `notifyUser` | Sends paid SMS/email that may disclose data | `sendSecurityNoticeEmail` |
| `refreshIntegration` | Rotates keys and disrupts connections | `rotateIntegrationCredential` |
| `fixAccount` | Resets MFA or unlocks account | `resetAccountMfaAfterVerification` |

Names need not embed specific vendor names if those are volatile details, yet **impact on data, money, and privileges** should be visible.

## 13. Balancing Clarity and Simplicity: Avoid "Fake-Safe" Abstractions

Splitting APIs too finely creates tangled call chains, extra network hops, and fragile atomicity. **Clear abstractions do not mean one API per SQL query.** Pick boundaries where each name covers **one coherent business action** with uniform permission scope and failure contracts.

### 13.1. When Can Actions Be Combined?

An operation like `createDraftAndAttachTemplate` makes sense if both steps **share purpose, permissions, and transaction**, and callers accept the documented side effects. However, if attaching a template emails customers or publishes publicly, that is a **privilege boundary crossing** requiring separate expression.

### 13.2. When Should You Split?

Consider splitting when:

- One branch requires higher privileges than another.
- One branch triggers irreversible side effects.
- One part can be invoked by different users/workers.
- Separate approvals or distinct permission lifetimes are required.
- It can trigger cross-tenant, control-plane, or external-egress actions.
- Read-only and mutating actions sit under the same name.

### 13.3. Are Generic Names Acceptable Internally?

`execute`, `handle`, or `process` can be reasonable in private implementations wrapped by **an external interface with clear behavior and scope**. However, the closer to a trust boundary or the more teams share it, **the higher the risk of ambiguity**. A `processEvent` helper must never hold "do anything" authority when events are untrusted data.

## 14. Granting, Key-Rotation, and High-Risk Security APIs

APIs that alter **authority** need sharper differentiation than routine mutations.

### 14.1. Grant and Revoke Are Distinct Actions

~~~text
grantProjectReadAccess(project, principal, expires_at)
revokeProjectReadAccess(project, principal)
grantTenantAdministratorRole(tenant, principal)
revokeTenantAdministratorRole(tenant, principal)
~~~

Do not use `updateMembership(role=...)` without recognizing that certain role values are **privilege escalations**. If a generic update API exists, policy must still verify permission **to grant each specific role** and prevent actors from granting beyond their own authority.

### 14.2. Rotate Differs from Read or Reset

`getApiKey` risks leaking secrets; `rotateApiKey` invalidates old keys; `resetMfa` affects authentication security. These APIs need:

- Permissions separated per action.
- Trusted principal/tenant and target context.
- Additional verification or approvals when warranted by risk.
- Defined revocation/rotation, lifetimes, and auditing.
- Never leaking secrets in logs, exceptions, or public caches.

A name like `refreshSecret` is usually too vague: does it read the current secret or mint a new one and revoke the old one? Pick names reflecting the true **lifecycle**.

### 14.3. Control-Plane Actions Must Not Hide Inside Data-Plane APIs

A `saveConfiguration` API might edit routes, IAM roles, retention, storage ACLs, or network policies. Treating those as ordinary config updates creates **low-privilege control-plane escalation** paths.

Isolate operations like `grantWorkloadRole`, `changeTenantDataResidency`, and `disableAuditExport` behind contracts with dedicated policies. Never grant those capabilities to data-reading workers simply because they share an "admin" client.

## 15. When API Documentation and Implementation Drift Apart

An abstraction can start clean and **drift** over time:

1. `validateImport` originally only parses files.
2. A developer adds `reserveCustomerIds` writing to the DB to avoid collisions.
3. A later change sends an "import started" email.
4. API consumers still assume the function only validates and reuse it inside a `GET` route.

At that point, **names, docs, permissions, and implementation** have diverged. Security reviews must inspect **side-effect diffs on code changes**, not just function names.

### 15.1. Maintaining an Inventory of Critical Impacts

A helpful ownership table:

| Operation | Declared side effects | Required action | Owner | Security test |
|---|---|---|---|---|
| `validateImportFile` | Zero business data mutations | `import:validate`/read scope | Data ingestion | No DB mutations or apply events |
| `createImportJob` | Creates job record | `import:create` | Ingestion API | Does not execute items itself |
| `executeImportJob` | Writes permitted rows only | Per-action/resource permissions | Worker/data | Mixed-tenant negative test |
| `publishReport` | Transitions state and exposes to audience | `report:publish` | Report service | Audience & approval check |
| `purgeTenantData` | Deletes per plan/retention | `tenant:purge_execute` | Data retention | Preview/approval/TOCTOU |
| `rotateServiceKey` | Issues new key and revokes old key | `secret:rotate` | Security/identity | Key lifecycle and audit |

### 15.2. Renaming an API Already in Use

Renaming `cleanup` to `purge` clarifies behavior, yet **legacy paths** must be handled:

- Deprecation and migration guides.
- Versioning and client compatibility.
- Checking whether old endpoints/functions keep bypassing new policies.
- Never aliasing `cleanup` to `purge` if legacy callers held only lower-risk permissions.
- Regression tests across every remaining route, SDK, script, queue consumer, and workflow.

**You cannot rename a method in docs and conclude risk dropped**; real permissions and behaviors must change where needed.

## 16. Security Invariants Verifying "Names Reflect Risk Level"

| ID | Invariant that must hold | Evidence |
|---|---|---|
| CA-01 | No API labeled read/preview/validate silently performs out-of-contract business mutations | DB/queue/storage/external side-effect tests |
| CA-02 | Every sensitive mutation has explicit action/resource and permission rules | Policy matrix, object-level tests |
| CA-03 | Destructive/privileged actions are not hidden inside low-privilege generic APIs | Dependency/interface review and role tests |
| CA-04 | Names, HTTP methods, docs, and main behavior match consistently | Contract tests and integration traces |
| CA-05 | Read-only GET/HEAD APIs trigger no intentional business state mutations | HTTP safe-semantics tests |
| CA-06 | Retries on side-effecting commands honor idempotency/transaction contracts | Duplicate/concurrency/replay tests |
| CA-07 | `force`, `all`, `recursive`, `skip` flags never escalate privileges | Input and policy negative tests |
| CA-08 | Missing scope/approval/preconditions block high-risk commands | Validation, policy outage, and conflict tests |
| CA-09 | Previews/plans never serve as perpetual execution authority | Revision, expiry, TOCTOU, and revocation tests |
| CA-10 | Workers never trust job names or self-asserted payloads to skip authorization | Forged job/tenant, queue replay |
| CA-11 | Data/storage/IAM bound side effects strictly to task scope | Effective permissions and auditing |
| CA-12 | Privilege/credential-changing commands have dedicated policies and leak no secrets | Grant/rotate/revoke/field tests |
| CA-13 | Outcomes and errors truthfully reflect committed/pending/partial effects | Failover, crash, compensation tests |
| CA-14 | Async operations separate request, status, execute, retry, and download | State-machine and authorization tests |
| CA-15 | Legacy APIs/aliases/SDKs never reopen dangerous behaviors post-refactor | Compatibility/legacy regression tests |
| CA-16 | Critical actions record actor/action/resource and matching audit trails | Trace, event, and log-permission checks |
| CA-17 | Control-plane actions are never exposed inadvertently via common data-plane helpers | Dependency, IAM, and escalation tests |
| CA-18 | Code changes widening side effects trigger contract updates and reviews | Change review, test impact, and ADRs |

**The above are test criteria**, not proof that an actual system satisfies them. A fitting name is only one piece of evidence.

## 17. Test Suite for Detecting Mismatches Across Names, Permissions, and Impact

### 17.1. Negative and Failure Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| T01 | Read-only user calls `getDocument` | Reads only permitted fields/objects; zero mutation events |
| T02 | User lacking read calls `getConfidentialDocument` | Denied despite being named `get` |
| T03 | Call `validateImportFile` with a valid file | Zero business data writes or apply enqueues |
| T04 | Call `previewTenantPurge` twice | Deletes no data; previews current scope at each call |
| T05 | Client sends HTTP GET to old deactivate/delete route | Triggers no mutation |
| T06 | User with only `tenant:purge_preview` calls execute | Denied; no purge job created |
| T07 | Plan expires or version changes after preview | Execute rejects stale plan per policy |
| T08 | Plan scope A altered to B post-approval | Rejected or requires re-approval |
| T09 | User sends `force=true` or `skipAuthorization=true` | No privilege escalation; no bypass |
| T10 | Tenant omitted in high-risk request | Never defaults to system-wide scope |
| T11 | Client passes `resource_id=*` or `all=true` | Never widens scope beyond permission |
| T12 | Bulk update includes one item from tenant B | Leaves item B untouched; atomicity per contract |
| T13 | User with `report:read` calls `publishReport` | Does not publish |
| T14 | Profile editor tries granting admin via generic update API | Never grants out-of-scope roles |
| T15 | Low-privilege token/role calls `rotateServiceSecret` | Neither rotates nor leaks secrets |
| T16 | Call `getDownloadUrl` without download permission | Issues no sensitive-data capability |
| T17 | Duplicate API calls with same idempotency key and intent | Side effects do not double per contract |
| T18 | Same idempotency key reused with different payload | Reports conflict or handles per safe contract |
| T19 | Two concurrent DELETE/PATCH calls with stale version | Prevents invalid state overwrites; precondition enforced |
| T20 | Export job receives forged `approved=true` message | Worker refuses execution without authority |
| T21 | Retry COMPLETED or CANCELLED job | Never re-triggers out-of-policy side effects |
| T22 | GET job status on failed job | Never auto-retries or mutates state to "heal" |
| T23 | Policy service times out before mutation | Never fails open |
| T24 | Storage/IAM denies deleting an object | Never falls back to admin/public buckets |
| T25 | API returns error after enqueueing/sending webhook | Test catches unintended side effects and inconsistent state |
| T26 | Publish fails in an external system | Status reflects pending/partial and reconciles per contract |
| T27 | Old SDK calls `cleanup` after API semantics changed to purge | Causes no impact beyond legacy scope |
| T28 | HTTP cache/crawler prefetches GET | Cannot accidentally execute mutations |
| T29 | Preview leaks tenant B record counts to actor A | Exposes no out-of-scope range or metadata |
| T30 | Admin helper invoked in read-only process | Effective IAM/dependencies block purge action |
| T31 | Worker output contains `role=admin` or `is_safe=true` flags | Never treated as authority |
| T32 | Document delete cascades to attachments/backups | Contract and tests match real retention/scope |
| T33 | Secret rotation overlaps in-flight requests using old key | System follows defined lifecycle/TTL and correctness |
| T34 | Resource owner changes between approval and execute | Never mutates wrong tenant/resource |
| T35 | Data plane calls control-plane endpoint using shared service key | Blocked by workload authorization |
| T36 | Same action via single API, batch, admin, and worker | Zero paths bypass permission checks |

This is a **test plan**, not execution output. For destructive tests, use authorized environments and synthetic data; never trigger purges, rotations, payments, or admin mutations in production "just to see."

### 17.2. Testing Behavior, Not Just Function Names

~~~python
# Pseudocode illustrating test structure; not executed tests.
before = snapshot_observable_state(
    database=True, queue=True, storage=True, external_calls=True
)

result = call_api_as(
    principal="tenant_A_viewer",
    operation="previewTenantPurge",
    tenant="A",
)

after = snapshot_observable_state(
    database=True, queue=True, storage=True, external_calls=True
)

assert result.is_preview
assert no_destructive_business_change(before, after)
assert no_purge_job_enqueued(before, after)

denied = call_api_as(
    principal="tenant_A_viewer",
    operation="executeApprovedTenantPurge",
    tenant="A",
)
assert denied.is_denied
assert no_forbidden_destructive_effect()
~~~

**Note:** recording audit logs or updating metrics may be valid auxiliary effects for previews if permitted by contract; tests should assert **forbidden mutation classes** rather than demanding zero DB/log writes anywhere.

### 17.3. Differential Testing Before and After Refactoring APIs

When renaming or splitting methods:

1. Inventory current call paths (REST, RPC, SDK, batch, queue, admin).
2. For each principal and action, determine `ALLOW`/`DENY` outcomes per policy.
3. Compare old and new side effects against the contract; never assume legacy was right.
4. Check aliases, default flags, and HTTP method mappings.
5. Test role/tenant changes, expired tokens, policy failures, and job replays.

The goal is preventing refactors that **only rename the surface** while leaving dangerous paths intact or widening permissions.

## 18. Case Study Exercise: Account-Locking Admin APIs in a SaaS

A multi-tenant SaaS exposes endpoints and an SDK:

~~~text
GET  /users/{id}/refresh
POST /users/{id}/update
POST /tenants/{tenant_id}/cleanup
POST /sync
GET  /exports/{id}/download

SDK:
  user.refresh()
  users.update(user_id, patch)
  tenants.cleanup(tenant_id, force=false)
  integrations.sync(config)
  exports.getDownloadUrl(job_id)
~~~

Current implementation:

- `refresh` revokes active sessions, rotates credentials, and sends emails.
- `update` accepts `role`; callers allowed to edit profiles can submit `role=tenant_admin`.
- `cleanup` deletes locked users plus all tenant files when `force=true`; requires only ordinary admin permission.
- `sync` uploads PII to a CRM URL provided by the caller without checking sharing rights or destination.
- `getDownloadUrl` generates a 24-hour presigned URL even if the user lacks export/download permission.
- The `cleanup` worker accepts `tenant_id` from the queue and uses credentials able to delete every tenant.
- When the policy service fails to respond, the system falls back to `allow=True` to avoid UI errors.

### 18.1. Requirements

1. Identify **at least eight places** where API names or contracts conceal risk.
2. Propose new names matching **read/rotate/grant/purge/export** behavior.
3. Separate action policies and classify permissions for users, tenant admins, and security operators.
4. Design a **preview → approve (if needed) → execute** workflow for tenant purge.
5. Define the contract for `getDownloadUrl` when issuing bearer capabilities.
6. Write **six negative tests**, two dependency-failure tests, and one concurrency test.
7. State the evidence required before rolling out the rename, ensuring legacy endpoints/SDKs leave no bypasses.

### 18.2. Suggested Solution

**Issues:** `GET` triggers rotate/revoke; `refresh` hides impact; `update` mixes profile edits with role grants; `cleanup` hides file deletion; `force` expands scope past authorization; `sync` sends PII to untrusted URLs creating SSRF risk; `getDownloadUrl` issues capabilities unchecked; worker trusts self-asserted `tenant_id` and holds global credentials; fail-open on policy timeout.

**Proposed names/contracts:**

| Old | New or split | Corresponding permission |
|---|---|---|
| `GET /users/{id}/refresh` | `POST /users/{id}/credential-rotations` and/or `POST /users/{id}/session-revocations` | `credential:rotate`, `session:revoke` |
| `POST /users/{id}/update` | `PATCH /users/{id}/profile`; role grants via dedicated operation | `user:update_profile`, `role:grant` |
| `POST /tenants/{id}/cleanup` | `previewTenantPurge` / `executeApprovedTenantPurge` | `tenant:purge_preview`, `tenant:purge_execute` |
| `POST /sync` | `exportApprovedCustomerDataToCrm` | `customer:export_to_integration` |
| `getDownloadUrl` | `issueScopedExportDownloadLink` | `export:download` plus capability rules |

**Purge workflow:** preview computes scope and revision without deleting data; approve (if policy requires) records approver/plan/version; execute rechecks permissions, plan, and scope, creating an idempotent job; worker relies only on authoritative job records and constrained IAM. Resources changed after preview must fail with conflict/re-review per contract.

**Sample test suite:** profile editor cannot grant admin; viewer cannot rotate credentials; tenant A admin cannot purge B; `force=true` cannot skip approval; export never sends data to unapproved URLs; user without download grant gets no URL. Policy timeout test never fails open; storage/IAM failure test never falls back to admin; concurrent purge jobs never exceed scope or duplicate side effects.

**Exercise takeaway:** renaming helps callers and reviewers recognize impact, yet is **only the first step**. Real security requires action/resource permissions, state checks, preconditions, privilege lifetimes, side-effect contracts, workload IAM, and tests on both old and new API paths.

## 19. Process for Reviewing and Releasing High-Risk APIs

### 19.1. Prior to Implementation

A design team can apply these steps:

1. **Inventory** operations performing sensitive reads, mutations, deletes, publishes, grants, rotations, or external calls.
2. For each operation, record **name, side effects, scope, permissions, and error outcomes**.
3. Flag any method named "read/validate/preview" whose implementation mutates business state unexpectedly.
4. Identify where actions alter **privilege levels or audience**.
5. Split APIs or add contracts when branches carry differing privilege requirements.
6. Authorize by object/action and shrink capabilities granted to services/workloads.
7. Pick preconditions, idempotency, approvals, and auditing matched to actual risk.
8. Test valid requests, invalid requests, policy errors, concurrency, retries, and legacy paths.
9. Verify effective configurations at gateways, workers, DBs, storage, and audits.
10. Document ADRs, operation owners, and residual risks prior to deployment.

### 19.2. Pull Request Review Checklist

| Question | If the answer is "yes" |
|---|---|
| Does a new `get/preview/validate` API write business data? | Justify, consider renaming/splitting, add side-effect tests |
| Does an endpoint accept `force/all/recursive/skip` flags? | Review separate permissions, defaults, and scope bounds |
| Can the operation delete/cancel/rotate/publish? | Require consequence contract, TTL/approval/rollback, auditing |
| Does new code emit events, webhooks, or payments? | Document external side effects, idempotency, failure modes |
| Does the API use a broad-privilege service role? | Verify object-level AuthZ; constrain workload/data privileges |
| Can results be cached or exported to files? | Check read/download permissions, cache scopes, sensitive fields |
| Was an API renamed or its semantics altered? | Check versioning, client migration, legacy bypasses |
| Is there a fallback when a dependency fails? | Prove fallback never widens privileges or side effects |

### 19.3. Operations and Monitoring

Events to monitor based on sensitivity:

- Who called purge/rotate/grant/publish/export APIs and on which resources?
- Expected versus actual affected resource counts/sets.
- Rates of conflicts, stale approvals, idempotency mismatches, and policy timeouts.
- Changes to roles, credentials, retention, and external destinations.
- Legacy route hits, anomalous retries/replays, and high-privilege ops tool usage.

Audits must enable verifying **intent – permission – actual impact**, without recording raw tokens, secrets, presigned URLs, or unnecessary PII.

## 20. Checklist: Do API Names Accurately Reflect Risk Level?

- [ ] API names reflect exact business verbs and impacted resources.
- [ ] Operations are classified across read/inspect, validate/preview, create/update, publish, destructive, and privileged.
- [ ] No read-semantic API executes out-of-contract business mutations.
- [ ] Delete, purge, grant, revoke, rotate, transfer, and publish actions are not hidden inside low-privilege helpers.
- [ ] Contracts state direct/indirect side effects, consequences, reversibility, and external effects.
- [ ] HTTP methods match semantics; GET/HEAD never act as state-mutating commands.
- [ ] Safe, idempotent, and authorization are distinguished; one never substitutes for another.
- [ ] APIs define dedicated action policies and trusted-source object/tenant scope.
- [ ] A `read` scope never automatically grants `export/update/publish/delete`.
- [ ] `force/all/recursive/skip` flags never escalate privileges or impact outside granted scope.
- [ ] Safe defaults hold when tenant, target, approval, or preconditions are missing.
- [ ] High-risk actions have preview/plan/approval where warranted, and execution rechecks permissions, scope, and revision.
- [ ] TOCTOU between preview and execute is addressed per contract.
- [ ] Retries/idempotency fit side effects across DB, queues, storage, and external systems.
- [ ] Async APIs separate request/execute/status/retry/download and never report false completion.
- [ ] Clients/read-only modules are never injected with unnecessary destructive/control-plane privileges.
- [ ] Workload IAM, DB, and object storage limit damage if a service is compromised.
- [ ] Fail-secure handling exists when policy, token, storage, or approval services fail.
- [ ] Negative permission and side-effect tests run with synthetic data before release.
- [ ] Endpoints, SDKs, workers, admin scripts, and legacy versions all obey the new policy.
- [ ] Owners, action/resource docs, audits, migration plans, and runtime evidence are in place.

**Conclusion:** **API names reflecting risk level** do not mean putting "scary" words on every method. They mean making **business impact, permission scope, and security consequences of a call obvious**, especially where code crosses trust boundaries. Choose honest names, separate read/preview from commit/destructive when needed, define permission and side-effect contracts, reduce privileges at each layer, and test errors, retries, batches, and legacy paths. Only when **name, contract, enforcement, and actual behavior align** do clear abstractions keep developers from accidentally turning ordinary-looking calls into dangerous actions.
