# Tenant offboarding

## 1. What is tenant offboarding?

**Tenant offboarding** is the process of terminating an organization's or customer workspace's use of a system while systematically handling identities, access permissions, credentials, integrations, and data belonging to that tenant.

For example, Company An stops using a document management platform. The system must prevent Company An's employees and apps from continuing access, handle running jobs, hand over data according to an agreed plan, and then retain or delete data under applicable policy. Simply renaming the tenant to "closed" accomplishes none of this.

Tenant offboarding differs from a single person leaving a tenant:

| Scenario | Scope of change |
|---|---|
| An employee leaves Company An | Revoke that employee's membership and related permissions within tenant An |
| Company An stops using the platform | Terminate operations for all of tenant An, including users, workloads, integrations, and data |
| A personal account is compromised | May require locking the global identity, affecting all tenants per incident-response decision |

A single account may belong to both Company An and Company Binh. Closing tenant An does not implicitly authorize deleting the global account or revoking that person's valid permissions in tenant Binh.

The goal of offboarding is to reach a provable end state: permissions are blocked within the exact scope, data is handled per plan, pending items are explicitly tracked, and the tenant cannot be unintentionally reactivated.

## 2. Defining boundaries before offboarding

The target to close must be identified by its stable tenant ID, not merely by display name, email domain, or customer name on a support ticket.

Before executing, determine:

- Who holds authority to request tenant termination and who approves sensitive steps.
- When regular access stops.
- Which person or workflow is authorized to receive handed-over data.
- Which data categories must be exported, retained, deleted, or transferred in ownership.
- Which credentials, workloads, and integrations belong exclusively to the tenant.
- Which resources are shared with other tenants or with the platform.
- Under what conditions cancellation may be allowed before the point of no return.

An offboarding request should have its own ID, such as `offboarding_request_id`, linked to the tenant ID, plan version, approver, and timestamps. This ID tracks the same workflow across services and retries.

Never treat a tenant ID in a form as proof of authority to proceed. The server must authenticate the actor, verify permission to request or approve offboarding for that exact tenant, and apply additional confirmation rules for high-impact steps.

## 3. Using states with enforceable semantics

Offboarding typically spans multiple steps. A `deleted = true` flag fails to express what has already been completed and what still remains.

An illustrative model:

| Tenant state | Meaning | Regular business access |
|---|---|---|
| ACTIVE | Tenant operates normally | Evaluated per membership and policy |
| OFFBOARDING | Normal operational paths locked; handling handover and revocation | Blocked |
| RETAINED | Retained data remains under an approved retention scope | Blocked |
| PURGING | Deleting data copies within plan scope | Blocked |
| CLOSED | Closing criteria confirmed | Blocked |

This is a design model, not a mandatory state set for every product. If a preparation phase is needed while the tenant remains active, record the request as pending approval in workflow records rather than giving `OFFBOARDING` two contradictory access meanings.

After the lock point, permission to export data or run cleanup must pass through a dedicated administrative path. Never allow all ADMINs to keep using regular APIs under a "currently offboarding" exception.

An access condition should account for tenant state:

```text
allow_business_request =
    subject is authenticated and permitted to operate
    AND tenant.status == ACTIVE
    AND membership or workload grant is active
    AND policy permits the action
    AND resource belongs to the exact tenant
```

Thus, even if a membership or role has not yet been updated by a background task, tenant state acts as a shared circuit breaker. This breaker works only when relevant access paths actually inspect the state, with defined cache and failure handling.

## 4. Offboarding workflow with clear milestones

The workflow can be structured in the following order:

```text
Verify request and plan
        |
        v
Lock normal access, block new privilege grants
        |
        v
Revoke sessions, credentials, and handle in-flight work
        |
        v
Export data via a separately authorized workflow
        |
        v
Controlled retention or deletion per plan
        |
        v
Reconcile results and confirm closed state
```

If the product supports customer self-export before shutdown, export may occur before the lock point. The plan must state when the data snapshot is taken and whether writes can still occur afterward. Never treat an earlier export as a final snapshot if the tenant kept writing data.

### 4.1. Preparation

Inventory all resources and access paths requiring handling. Assign owners for each group and completion evidence. Derive retention periods from organization-approved policy; never hardcode one arbitrary number for every customer.

### 4.2. Locking at milestone T0

T0 is the moment the server transitions the tenant into a state blocking regular operations. Simultaneously, the system must block paths capable of recreating permissions, such as:

- Accepting pending invitations.
- Creating new memberships or restoring old memberships.
- Issuing new roles, credentials, or delegations for the tenant.
- Just-in-time membership provisioning upon SSO login.
- Provisioning syncs bringing the tenant back to active.

These operations must enforce state checks server-side. Hiding UI buttons does not stop API requests, background syncs, or already-scheduled retries.

### 4.3. Handling remaining artifacts

After T0, execute revocation, handover, and retention/deletion via verifiable steps. Independent parts may run in parallel while preserving dependencies: for example, never purge source data needed for handover before the export is verified complete per plan.

### 4.4. Reconciliation

Collect outcomes from each resource group. Successfully submitting a delete request does not mean data has vanished everywhere. Close only when defined criteria are met, while explicitly documenting any exceptions or retained data segments.

## 5. Revoking user and workload permissions

### 5.1. Memberships, roles, and user sessions

Tenant memberships must be disabled per chosen model. Role assignments, delegated permissions, and pending invitations must also be handled so no privilege-recreation path remains.

A user's shared session may serve multiple tenants. The system must revoke access to the closing tenant while preserving unrelated relationships. If a global account lock is required for another reason, that is a separate decision that must be recorded.

Access tokens may remain validly signed after T0. Therefore, revoking refresh tokens alone is insufficient to stop existing tokens from calling APIs. You may need a combination of:

- Checking that the tenant remains ACTIVE at decision points.
- Checking authorization versions or revocation mechanisms.
- Invalidating relevant caches.
- Limiting lifetimes of locally cached authorization data.

The design must define acceptable revocation lag. If an API checks only the signature of an old token while ignoring current state, the tenant remains accessible until token expiration.

### 5.2. Workloads and credentials

Workload identities do not necessarily share the lifecycle of the person who created them. Inventory them separately:

| Component | What to address |
|---|---|
| Tenant-owned service accounts | Disable grants, roles, and credentials |
| Tenant API keys | Revoke at key verification points and invalidate caches |
| Integration refresh tokens or OAuth grants | Revoke via issuing system mechanisms |
| Credentials calling external providers | Revoke or rotate within owning scope |
| Shared platform accounts | Remove ability to act on target tenant; preserve other tenants |
| Temporary support delegations | Expire upon closing tenant or completing approved task |

Never delete a shared client, signing key, or identity connection just because one tenant closes. For shared components, revoke the mapping or permissions for the target tenant. If permissions cannot be separated per tenant, assess impact and design a controlled replacement before touching anything affecting multiple tenants.

## 6. Handling SSO, provisioning, and integrations

An existing SSO connection may keep authenticating users at the identity provider. What must be ensured is that login outcomes never produce access to the closed tenant.

Distinguish:

- Authentication at the external identity provider.
- Linking the authentication result to an internal subject.
- Granting membership or roles in a tenant.
- Permitting access to tenant data.

Closing a tenant does not automatically mean deleting users in the customer's identity provider. Perform external actions only when authorized and within defined scope.

With provisioning, prevent scheduled syncs or late requests from recreating memberships. Closed tenant state checks must apply even when the upstream data source remains active.

Webhooks and data-sync connectors also need handling. Stopping new event emission does not cancel events already in retry queues. On retry, workers must recognize tenant state and discard or handle them per offboarding policy rather than continuing outbound delivery.

If integration credentials are also used for final data export, establish their corresponding revocation timing. A dedicated, least-privilege, time-bound credential can replace operational keys for handover; never keep old operational credentials indefinitely "just in case."

## 7. In-flight work and less-visible access paths

Offboarding must cover activity that does not originate from new HTTP requests.

### 7.1. Background tasks and queues

A job enqueued while the tenant was ACTIVE may start executing after T0. A tenant ID inside a payload is not durable execution authority. Workers must verify tenant and permissions before applying side effects.

For running jobs, establish clear policy:

- Stop or cancel at a safe checkpoint.
- Allow a defined subset to finish if it creates no unauthorized access.
- Record status and handle unfinished work.
- Prevent retries from restarting canceled work.

Not all tenant-related jobs are blocked identically. Business jobs must halt, while offboarding jobs must remain able to revoke or delete. Cleanup identities require dedicated permissions tied to the tenant and offboarding request, rather than a blanket skip-tenant-check flag for all workers.

### 7.2. Long-lived connections and indirect access

WebSockets, data streams, and established long-lived connections may survive past T0. The system needs mechanisms to close connections or re-verify permissions at appropriate checkpoints.

Data copies in caches, search indexes, analytics stores, and exported files must be included in the cleanup inventory. Deleting primary database rows does not automatically remove copies in those components.

An already-issued direct download link may remain usable until expiration depending on storage mechanics. Revoking an API key does not guarantee such links stop working. If immediate blocking is required, the architecture needs an enforceable control, such as checking permissions at a download gateway or storage-supported revocation.

## 8. Data export and handover

Exports must be generated from the exact tenant, exact data scope, and agreed cutoff timestamp.

Key points to determine include:

- Data categories to hand over and output format.
- Data belonging to other parties or outside permitted scope.
- Authorized recipients, identity verification, and download permissions.
- Storage channel, encryption, and export access expiration.
- Deletion timing for the export and completion evidence.

Never include password hashes, system secrets, integration tokens, or platform credentials in exports merely because they sit near tenant data. Handover scope must separate customer data from authentication material and non-disclosable operational data.

A handover workflow may produce a manifest listing files, record counts or sizes, and hashes. Hashes verify integrity during download, yet do not prove business completeness; reconcile against the agreed scope.

Permission to download an export is an active privilege during offboarding. Grant it separately, narrowly, and revoke it once its purpose ends. Never make a bucket public or send non-expiring URLs to simplify handover.

If data can still change during export, select an appropriate consistency mechanism such as a snapshot or write cutoff. Otherwise, files may reflect different points in time with broken relationships across records.

## 9. Data retention and deletion

### 9.1. Classifying outcomes per storage layer

Not every data category shares the same processing timeline.

| Data category | Illustrative handling |
|---|---|
| Active business data serving the app | Stop serving, then retain or delete per plan |
| Handover exports | Restrict recipients, expire, and delete after defined period |
| Credentials | Revoke and purge secret material when no longer required |
| Audit logs | Retain required fields per policy; restrict access |
| Caches and search indexes | Invalidate, delete, or rebuild so tenant data is no longer served |
| Backups and snapshots | Follow retention schedule or designed deletion mechanism |
| Data at integrated providers | Submit requests and reconcile outcomes within authorized scope |

Retention policies may have approved exceptions, such as data under an active preservation hold. Record the scope and approving authority for exceptions; never infer legal conclusions automatically from offboarding status.

### 9.2. Isolating retained data

Retaining data does not mean allowing the tenant to keep using it. Data in RETAINED state must be separated from regular application flows, restricted to an approved access group, and assigned a review date or condition.

Tenant state must continue blocking access even while rows physically remain in shared tables. UI-only filters or folder naming conventions do not create reliable access isolation.

### 9.3. Preserving tenant boundaries during deletion

A deletion task must obtain the exact tenant ID from verified workflow records. In shared databases or object storage, delete predicates must reflect tenant boundaries and actual ownership.

Never delete data by employee email, organization name, or caller-assembled paths. A subject may be referenced by another tenant; a shared object may not belong exclusively to the closing tenant.

Before deleting shared data, establish clear ownership and reference rules. Deleting tenant An must never corrupt accounts, documents, or valid integrations of tenant Binh.

### 9.4. Backups and recovery

Deleting from live storage does not equate to deleting from backups. If backups expire only via lifecycle rules, reports must clearly state remaining retention windows and access restrictions rather than claiming total erasure.

Cryptographic erasure via key destruction works as part of a deletion strategy only when you can prove keys are properly tenant-scoped, key copies are managed, and data cannot be decrypted via another path. Never destroy a key shared with active tenants.

Prevent restoring an old backup from resurrecting a closed tenant. One pattern maintains a minimal record of closed tenants in an authoritative control store and reapplies blocked states and handling decisions before opening a restored system for access. Such a record is commonly called a tombstone; it coordinates lifecycle rather than serving as a full copy of customer data.

## 10. Orchestrating offboarding in distributed systems

A single database transaction typically cannot simultaneously revoke tokens, delete object storage, stop queues, and update external systems. Therefore, the workflow must persist durable progress and handle per-step failures.

Each step may store:

```text
offboarding_request_id
tenant_id
step_name
state: PENDING | RUNNING | SUCCEEDED | FAILED | WAITING
attempt
started_at
finished_at
result_reference
failure_reason
```

Key properties:

**Idempotency.** Re-running revocation for the same key or deleting the same object must not create new permissions, delete across scopes, or corrupt confirmed outcomes.

**Bounded retries and error classification.** Transient errors may retry. Wrong-tenant errors, missing authority, or unmet retention prerequisites must be handled by root cause rather than blind retries.

**Concurrency constraints.** A permission update running concurrently with offboarding must not grant the tenant new permissions after T0. Check state inside transactions or equivalent consistency controls. Checking ACTIVE only before launching a long sequence is insufficient.

**Completion proof.** Emitting an event or receiving an HTTP success code may signify only request acceptance. Steps must be confirmed per target component contracts with readback or appropriate result evidence.

**Resumability after restarts.** Restarting workers or orchestrators must read current workflow records to continue. Never create a fresh plan or reopen the tenant simply because in-memory progress was lost.

Once a deletion step succeeds, "rollback" does not necessarily mean data can be recovered. Canceling offboarding prior to destructive milestones and recovering after deletion are two distinct procedures. Access must never be automatically restored simply because a subsequent cleanup step failed.

## 11. Example: closing tenant An while keeping tenant Binh active

Suppose Lan has a shared account:

```text
Lan -> tenant-an   : ADMIN
Lan -> tenant-binh : VIEWER

report-bot-an -> tenant-an : report read permission
shared-worker -> multiple tenants : executes tenant-scoped jobs
```

After closing tenant An is approved:

1. System transitions `tenant-an` to OFFBOARDING at T0.
2. All business requests into `tenant-an` are blocked, including requests carrying Lan's unexpired access token.
3. Memberships and grants in `tenant-an` are disabled; `report-bot-an`'s API key is revoked.
4. JIT and provisioning are prevented from recreating permissions in `tenant-an`.
5. Queued report jobs for `tenant-an` are canceled per policy; `shared-worker` continues serving `tenant-binh`.
6. A dedicated, scoped, time-bound handover identity exports approved data.
7. Data is retained or deleted by category; exports and backups are tracked separately.
8. The workflow transitions to CLOSED only once applicable closing criteria are satisfied.

Lan continues to be evaluated with VIEWER permissions in `tenant-binh`. Do not delete Lan's global subject, revoke shared platform credentials, or halt `shared-worker`.

If live data deletion finished while a backup group still awaits expiration, the system must represent that pending item. If closing criteria forbid leaving that group pending, the workflow cannot yet be marked CLOSED. Never use a "completed" label to hide an open obligation.

## 12. Evidence to confirm offboarding

The following scenarios verify the design and outcome of an offboarding execution:

| Scenario | Observable outcome |
|---|---|
| User calls locked tenant API with an old token | Request rejected per defined revocation mechanism and lag bounds |
| User switches to another valid tenant | Evaluated with that tenant's permissions |
| Old invitation accepted after T0 | No active membership created |
| SSO login into closed tenant | No tenant access re-granted |
| Provisioning sends late update payload | Does not resurrect tenant or membership |
| Job enqueued before T0 executes after T0 | Blocked or handled per existing-work policy |
| Webhook already scheduled for retry | Stops delivering data outside plan |
| Re-running an already succeeded cleanup step | Idempotent outcome without expanding scope |
| Target service errors during cleanup | Record stays incomplete; tenant remains locked |
| Restoring a backup containing an offboarded tenant | Blocked state reapplied before opening access |
| Accessing an export after expiration | Download prevented by designed mechanism |
| Data inventory reconciliation | Distinguishes deleted, pending, and approved retained data |

Workflow audits should log actor, tenant ID, request ID, lock timestamp, state changes, per-step outcomes, and exceptions. Never store secrets or tokens in logs to prove revocation; credential identifiers and processing outcomes are appropriate instead.

Complete tenant offboarding connects the organization lifecycle with permission and data lifecycles. Tenant locks must be genuinely enforced; revocation must cover both humans and workloads; and closure must rest on processing evidence across every component in scope.
