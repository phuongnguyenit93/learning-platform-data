# Managing Catalog Item Registration, Ownership Transfers, Archival, and Deletion

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **lifecycle of a software catalog entry**, the **lifecycle of a software service**, and the **lifecycle of a deployment or infrastructure resource**.
2. Design **registration and verification** flows for new or existing services, validating identity, owner, docs, and critical references.
3. Build an **ownership transfer** workflow featuring receiving-team acceptance, handover of execution permissions, docs, on-call, and audit trails.
4. Distinguish **deprecate**, **archive**, **unregister**, **delete**, and **deprovision**; define preconditions, impacts, and recovery paths for each.
5. Embed guardrails, error handling, idempotency, access control, retention governance, and workflow observability into an Internal Developer Platform (IDP).
6. Measure developer experience and catalog-lifecycle safety with well-defined metrics.

## 1. Catalog Item Lifecycles Are a Governance Problem, Not Just a Delete Button

Suppose a company uses **checkout-api** to create orders. A developer creates a software catalog record by committing a service descriptor file. Six months later, the Checkout team transitions into the Order Experience group. A year later, the old API is replaced, yet a few apps still call it. Finally, the service is shut down and its old metadata is kept for incident investigations or change-history lookups.

If a catalog offers only **"Add"** and **"Delete"** buttons, an organization easily runs into trouble:

- Creating a new service without an owner or colliding on identity with an existing record.
- Changing the owner in the catalog without transferring repository, pipeline, secret, resource, and on-call permissions.
- Deleting a Component because its repo renamed while production workloads remain live.
- Deleting an API entity before consumers have a migration plan to a newer version.
- Treating catalog metadata deletion as cloud resource teardown—or conversely, forgetting to clean up infrastructure after retiring a service.
- Erasing historical records needed for audits, incident postmortems, or retention policies.

To avoid these outcomes, design catalog lifecycles as **an internal product with clear contracts, states, permissions, and workflows**.

This topic belongs to the **Service Catalog** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. The module aims at an **Internal Developer Platform** where developers self-create services, provision resources, and deploy via **golden paths**, linking the **service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement**. Consistent lifecycle management ensures those journeys not only spin up services fast, but also maintain and retire them safely.

## 2. Distinguishing Three Frequently Conflated Lifecycles

| Layer | Subject | Example States | Meaning |
|---|---|---|---|
| **Component lifecycle** | Logical software owned by a team | `experimental`, `production`, `deprecated` | Software's development and support stage |
| **Catalog registration lifecycle** | Entity record and relations in the lookup system | `pending`, `verified`, `archived`, `removal-requested` | How metadata is published, verified, searched, and retained |
| **Infrastructure/deployment lifecycle** | Deployments, cloud resources, DBs, queues, artifacts | `provisioned`, `deployed`, `stopped`, `retired` | How actual runtime objects exist and operate |

A **production** service can have a temporarily degraded deployment while still needing to remain in the catalog. Conversely, an `experimental` Component can be declared in the catalog before any workload deploys.

**Removing an entity from the catalog does not automatically delete repositories, workloads, databases, secrets, or cloud accounts.** These are separate classes of changes that may relate, yet must be orchestrated independently under proper controls.

### 2.1. "Lifecycle" in Backstage Is Not a Registration Workflow State

In the Backstage Component model, `spec.lifecycle` typically expresses stages like `experimental`, `production`, or `deprecated` per org conventions. That field is not a built-in state machine managing `AWAITING_APPROVAL`, `ARCHIVED`, `PENDING_DELETION`, or `DELETED`.

The governance states discussed below are **IDP workflow design proposals** that must be implemented via tools/orchestrators or custom data models. Do not stuff arbitrary values into `spec.lifecycle` and assume the catalog will automatically generate approvals, redirects, retention holds, or deprovisioning.

### 2.2. Reference State Model

~~~mermaid
stateDiagram-v2
    [*] --> Proposed: Create request / service discovered
    Proposed --> Validating: Check identity and metadata
    Validating --> NeedsReview: Missing owner or conflict
    NeedsReview --> Validating: Enrich and verify
    Validating --> Registered: Meets registration criteria
    Registered --> Active: Ingest/index and validate references
    Active --> TransferPending: Propose owner transfer
    TransferPending --> Active: Handover succeeded or canceled
    Active --> Deprecating: Announce end-of-support plan
    Deprecating --> Active: Plan canceled with approval
    Deprecating --> Archived: Confirm end-of-service and archive
    Archived --> RestoreReview: Restore requested
    RestoreReview --> Active: Verify and reactivate
    Archived --> RemovalPending: Propose metadata removal
    RemovalPending --> Archived: Rejected or paused
    RemovalPending --> Removed: Check retention and references
    Removed --> [*]
~~~

This diagram is a **conceptual model**. An organization might transition straight to `Active` when all criteria pass, or keep a deprecated Component in the catalog for a long time. `Removed` is a governance milestone; in concrete catalog tools, an entity may vanish once its metadata source stops emitting it and the next ingestion completes.

Two crucial states must remain separate from this diagram:

- **Workflow execution state:** `RUNNING`, `WAITING_FOR_APPROVAL`, `FAILED`, `RETRYABLE`, `SUCCEEDED`. An ownership transfer request can fail while the Component remains Active.
- **Runtime state:** timestamped workload/deployment status, which does not automatically change just because an entity is Deprecating or Archived.

## 3. Minimum Data Contract for Lifecycle Management

Safe workflows need enough metadata to target the right item and accountable owners.

| Field Group | Example | Purpose |
|---|---|---|
| **Canonical entity reference** | `component:default/checkout-api` | Stable identity across renames or repo transfers |
| **Entity kind/type** | `Component/service`, `API/openapi`, `Resource/database` | Apply the right workflow per object kind |
| **Description/system/domain** | Checkout API, commerce | Understand purpose and blast radius |
| **Declared lifecycle** | `production`, `deprecated` | Know software support policy |
| **Owner group** | `group:default/checkout-team` | Accountable party to verify, change, and adopt |
| **Source of truth** | Git descriptor and SCM ID | Where metadata actually updates |
| **External IDs** | SCM repo ID, CMDB CI ID, GitOps app ID | Reconcile when URLs or names change |
| **Relationships** | `dependsOn`, `providesApis`, `consumesApis` | Find consumers and impact scope |
| **Docs/runbook/release** | Permissioned links | Support handovers, deprecation, and investigations |
| **Deployment references** | dev, staging, production per target | Verify running workloads before retirement |
| **Provenance/freshness** | `source`, `sourceRevision`, `observedAt`, `syncedAt` | Judge whether evidence is fresh and valid |
| **Governance record** | `workflowId`, approvals, decisions, audit | Trace lifecycle transitions |

A governance record may also require `replacementRef`, `deprecationNotice`, `sunsetAt`, `archiveReason`, `retentionUntil`, and `legalHold`; **these are illustrative internal extensions**, not default Backstage Component fields.

### 3.1. Identity Does Not Equal Repo Name or Deployment Name

Before registering, transferring, or deleting:

- Repository `commerce-services` may contain **checkout-api** and **pricing-worker**: one repository is not necessarily one Component.
- `checkout-api` may run in staging and two production regions: multiple workloads still belong to one logical Component.
- An API entity provided by a Component may serve many consumers, requiring its own retirement workflow.
- When renaming a repository, do not spawn a new entity if the logical component hasn't changed.

Every workflow must operate on the **canonical ref** plus verified source mappings to avoid touching a same-named service in another namespace.

## 4. Registering a New Service: From Request to Trustworthy Entity

Catalog registration is not the same as creating code, repos, or deployments. Yet a good golden path **orchestrates** those steps and shows developers end-to-end progress.

### 4.1. Flow for a New Service via Template

1. **Select template and context:** REST API, worker, or scheduled job; pick system/domain, owner group, description, and resource needs.
2. **Verify identity and permissions:** canonical ref is unused, requester has rights in the team/system, policies/quotas permit requested resources.
3. **Scaffold and provision:** create source repo/module, CI/CD, docs, IaC, and resources via checkpointed workflow.
4. **Generate descriptor:** write name, description, owner, system, lifecycle, repo, API/Resource refs, and docs into metadata.
5. **Register location/discovery:** enable catalog ingestion from the valid source.
6. **Verify ingest/index:** entity is actually queryable; owner and key refs resolve; repo/docs links work.
7. **Handover:** developer gets catalog link, repo, pipeline, docs, deploy guide, and notice of remaining readiness gaps.

Never report **READY** merely because the SCM API created the repository. Indexing, provider discovery, validation, and resource mapping often happen asynchronously.

### 4.2. Validation: What to Block vs. What to Warn?

| Rule | Recommended Severity | Rationale |
|---|---|---|
| Duplicate or malformed canonical ref | Block new registration | Prevent two Components fighting over identity |
| Requester lacks permission under owner/system | Block | Prevent spoofed ownership or unauthorized provisioning |
| Owner group missing or unadopted | Block completion per policy | No clear maintenance accountability |
| Descriptor YAML fails schema | Block ingestion | Cannot build a valid entity |
| Missing purpose description | Warn or block by kind | Degrades discoverability |
| Unresolved API/resource ref | Based on ref criticality | Avoid untrustworthy relationships |
| Missing production runbook | Block production readiness or warn with plan | Do not equate registration with operational readiness |
| Deployment does not exist yet | Not a catalog error by default | Service may still be under development |

Errors must state **where to fix, who has permission to fix, and how to retry**. A self-service API must never return a vague "400 Invalid" when it knows the source metadata or owner ref failed.

### 4.3. Async States, Retries, and Compensation

A workflow might create a repo successfully and then fail to provision a database. Retrying everything without checkpoints risks creating duplicate repos or resources.

Design for:

- **Idempotency keys** on side-effecting requests.
- **Operation IDs** tracking executed steps and created resources.
- **Per-stage checkpoints** for safe retries on transient errors.
- **Controlled compensation** on cancellation; never auto-delete a data-bearing database solely because a downstream step failed.
- **Audits** covering requests, policies, approvals, results, and failure reasons.
- **Completion status** only after verifying promised outputs.

## 5. Onboarding Existing Services: Different from Creating New Ones

An organization may have hundreds of services predating the IDP. Forcing every service to migrate CI/CD, runtimes, or repos before registering leaves most of the production estate out of the catalog.

A suitable onboarding flow:

1. **Discover:** find services from Git, Kubernetes/cloud inventory, CI/CD, or API registries.
2. **Resolve identity:** reconcile canonical refs, repo ID/path, workloads/targets, old names, and aliases to avoid duplicate imports.
3. **Confirm owner:** latest committer or on-call team are supporting evidence only, never automatic owners.
4. **Standardize metadata:** description, lifecycle, system, APIs, Resources, docs, runbooks, and deployment links.
5. **Register in catalog:** use properly configured descriptors/SCM discovery/providers; validate entities and relations.
6. **Score readiness:** flag unmet guardrails with owners and remediation deadlines.
7. **Upgrade incrementally:** adopt templates, CI security scans, SLOs, policies, and observability per roadmap.

**Catalog onboarding is not a certificate of full production readiness.** Running legacy services should remain discoverable with clear metadata-quality status even while gaps are being fixed.

## 6. Ownership Transfer Is an Accountability Change with Execution Consequences

Changing `spec.owner` from `group:default/checkout-team` to `group:default/order-experience-team` is **part** of the job, not the whole job.

If the new team lacks permissions to read the repo, run pipelines, triage alerts, or open runbooks, the catalog displays **ownership on paper only**. Conversely, if the old team loses permissions before the new team takes over, incidents go unhandled.

### 6.1. Who Must Participate?

| Role | Responsibility |
|---|---|
| **Outgoing owner** | Share context, status, open backlog, and handover schedule |
| **Incoming owner** | Confirm scope of responsibility, support capacity, and receive needed access |
| **System owner/manager** | Resolve disputes or orphan ownership cases |
| **Platform team** | Operate workflow, catalog schema, access automation, and output verification |
| **Security/IAM** | Set policies for access, secrets, approvals, and access revocation |
| **SRE/on-call owner** | Transfer schedules, escalations, and alerts where changed |
| **Developer/requester** | Submit request, provide rationale, and verify visible results |

Do not force a massive approval board for every transfer; for low-risk services, receiving-team acceptance and automated policy checks may suffice. For critical services, sensitive data, or production rights, apply proportionate controls.

### 6.2. Preconditions Before Transfer

- Canonical Component exists and has no active identity dispute.
- Incoming group exists, is active, and an authorized member confirms acceptance.
- Requester has permission to propose transfer; owner changes are authorized per policy.
- No conflicting delete or transfer workflow is running on the same entity unless concurrency is supported.
- Inventory exists for repo, pipeline, secrets ownership, resources, dashboards, SLOs, runbooks, on-call, and API consumers.
- Critical permissions/approvals update via IAM, CI/CD, or authoritative origin systems; the catalog never grants rights just by editing metadata.

### 6.3. Low-Disruption Handover Sequence

~~~mermaid
sequenceDiagram
    participant Req as Requester
    participant IDP as IDP Workflow
    participant Old as Outgoing Team
    participant New as Incoming Team
    participant IAM as IAM / Git / Deploy
    participant Cat as Catalog
    Req->>IDP: Propose owner transfer, reason, entityRef
    IDP->>Cat: Verify identity and current owner
    IDP->>New: Request ownership acceptance
    New-->>IDP: Accept + handover checklist
    IDP->>Old: Notify and request handover
    Old-->>IDP: Docs / on-call / backlog
    IDP->>IAM: Grant new access per policy
    IAM-->>IDP: Incoming permissions verified
    IDP->>Cat: Update owner at authoritative source
    Cat-->>IDP: Ingested and new ref resolves
    IDP->>IAM: Revoke old access per plan
    IAM-->>IDP: Completed / action needed
    IDP-->>Req: Handover status, audit, and links
~~~

**The sequence in the diagram is an example** and must be tuned to safety policies. Some legacy permissions should be revoked only after a transition window, or once the receiving team proves incident-recovery readiness. When a step fails, the workflow must show which permissions sit in an intermediate state and who can resolve them.

### 6.4. Handover Checklist

| Item | Completion Evidence |
|---|---|
| Receiving owner | Incoming group active and acceptance audited |
| Repository | New team has required rights; `CODEOWNERS`/review rules updated |
| CI/CD and GitOps | Build/deploy rights match environments, accounts, and policies |
| Secrets and IAM | Clear rotation/management owner; never send secrets over tickets |
| On-call and alerts | Schedules, escalations, and contact channels in place |
| Docs, runbooks, SLOs | Receiving team reviewed and confirmed readiness |
| Resources and cost | Quotas, resource ownership, and cost attribution reviewed if needed |
| APIs/consumers | Dependent teams notified of support responsibility change |
| Catalog record | New owner ref resolves; search and links render accurately |
| Post-check | Unneeded old permissions revoked; exceptions time-boxed |

**Never dump permissions and secrets into catalog metadata.** The catalog links to authoritative origins and displays completion or policy state; IAM and secret managers enforce actual changes.

### 6.5. When the Old Owner No Longer Exists

When `old-checkout-team` is disbanded, you cannot wait forever for an approval that will never arrive. Use an **orphan ownership remediation** workflow: an authorized steward/system owner proposes a recipient; the incoming group confirms; policy defines who can approve in lieu of the defunct team; audit logs record the exception rationale.

Never dump all ownerless services onto the platform team. **A remediation steward** differs from **the Component's primary owner**; until confirmed, the catalog page must clearly say "Owner unconfirmed."

## 7. Deprecation: Announcing End-of-Support Before Shutting Down

**Deprecation** announces that a service, API, or version is **no longer recommended for new integrations** and has a replacement or end-of-support roadmap. It does not mean all workloads have stopped.

For `checkout-public-api v1`, steps typically include:

1. Define exact scope: API version, endpoint, Component, or whole system.
2. Identify declared consumers in the catalog and observed consumers via API gateway/telemetry where available.
3. Define the replacement, migration path, compatibility, notification milestones, and support window.
4. Notify dependent teams; record the decision and plan owner.
5. Update docs/API registry, deprecation notices, and lifecycle metadata.
6. Track migrations, remaining dependencies, and time-bound exceptions.
7. Move to shutdown only when verified criteria are met.

### 7.1. Providing a Replacement Path

A deprecated API's catalog page should answer:

- Which API or Component replaces it?
- Until what date and in which environments does access remain?
- Where are migration guides and contract diff examples?
- Which consumers have confirmed migration, and which are still blocked?
- Are there exceptions, and who approved them?

Never assume all consumers have migrated merely because traces stopped for a few days. Telemetry uses sampling, and batch jobs or rare flows may not appear; combine declarations, runtime, owner attestation, and sufficiently long observation windows.

### 7.2. Distinguishing Timeline Milestones

| Milestone | Meaning |
|---|---|
| **AnnouncedAt** | End-of-support plan communicated |
| **DeprecatedAt** | Discouraged for new use, though possibly still running |
| **SunsetTargetAt** | Planned shutoff date, subject to conditions |
| **LastObservedUseAt** | Last time telemetry saw traffic; does not prove zero consumers |
| **RetiredAt** | Verified operational shutdown per workflow |
| **ArchivedAt** | Metadata moved to archived status |
| **DeletionEligibleAt** | Eligible for deletion review barring retention, legal hold, or policy |

These milestones are **illustrative org governance fields**, not supported out-of-the-box by every catalog. Define timezone, authorized editors, and evidence per milestone.

## 8. Archive: Preserving Knowledge Without Implicitly Shutting Down Systems

**Archiving** retains a record for lookup or compliance after a service or version is no longer an active daily choice. An archived record remains valuable for understanding historical incidents, past dependencies, or why an API was replaced.

In IDP practice, archiving can include:

- Moving the entity out of default active-service search results while keeping an **"Include archived"** filter.
- Displaying a banner explaining deprecation, replacement, and verification date.
- Freezing or blocking inappropriate self-service actions (e.g., disallowing new deployments from a retired Component), while preserving read access per permissions.
- Keeping an owner/steward accountable for the archive, key docs/ADR/runbook links, and audited history per policy.
- Retaining relationships needed for historical investigations, clearly distinguished from live dependencies.
- Recording retention deadlines, legal holds, and restoration rules.

**Archive is an IDP metadata governance state, not a universal built-in "Archive" button in every Backstage install.** Implementations can use scorecards, annotations, custom entity processors, an archived entity store, or links to an archival system.

### 8.1. When Should You Archive?

Example preconditions:

1. Owner confirms the service or version stopped serving per target plan.
2. No in-scope production deployments remain, or an approved exception exists.
3. Consumers and upstream/downstream dependencies are reviewed and migrations documented.
4. Data required for audits, incidents, and compliance is properly preserved.
5. Physical/cloud resources are managed under their own workflows and not forgotten.
6. Clear "historical record" labeling prevents searchers from accidentally picking a retired service.

A service can stay **deprecated** for a long time before qualifying as **archived** if production consumers remain.

### 8.2. Archiving Differs from Keeping an Old Copy Forever

Archived metadata still requires an accountable steward, access controls, and retention policies. Never keep expired secrets, tokens, or personal user info in an archive solely "for history."

Some docs/runbooks follow different retention schedules than operational data or PII. Once retention expires, deletion must still verify policy and legal holds rather than applying one uniform cutoff across all records.

## 9. "Delete" Has Many Meanings: Name the Exact Action

| Action | What It Affects | What Does Not Happen Automatically |
|---|---|---|
| **Hide from default search** | Catalog search/UI view | Does not delete entity, repo, or runtime |
| **Mark archived** | Lifecycle governance metadata | Does not stop workloads or delete resources |
| **Unregister catalog source/location** | Ingestion stops reading descriptors from that location | Does not guarantee records vanish right away; depends on providers/other sources |
| **Remove entity from catalog** | Entity/relations in data store or via ingestion | Does not delete CI/CD, SCM, databases, or cloud resources |
| **Delete/retire source descriptor** | Origin Git/registry metadata | Does not guarantee entity disappears if another provider still emits the same ref |
| **Delete repository** | SCM repository per SCM policy | Does not automatically delete workloads or provisioned resources |
| **Decommission deployment** | CI/CD/GitOps/Kubernetes or cloud platform | Does not auto-delete catalog records or retention-bound data |
| **Deprovision resource** | Database, queue, bucket, VM, cloud account, etc. | Does not imply backups, data, consumers, or audits were handled |

This distinction is vital: requesting "remove `checkout-api` from the catalog" does not mean "wipe all order data." Workflows need **specific action names**, scope descriptions, and warnings whenever data loss is possible.

### 9.1. Soft Delete, Tombstone, and Hard Delete

- **Soft delete:** hide or mark a record inactive; recoverable per policy.
- **Tombstone:** retain minimal proof that a canonical ref once existed, who retired it, and a replacement/redirect ID if applicable. Must never retain data past retention authority.
- **Hard delete:** purge records from active storage per retention rules; check backups, caches, search indexes, and sync origins within org-controlled scope.

Not every software catalog supports all three at the API level. If an entity is emitted by a provider, deleting its cached DB row may simply cause it to **reappear on the next sync**. Removal must happen at the **authoritative source or provider registration**.

### 9.2. A Delete Request Does Not Mean Immediate Deletion

If a service still has API consumers or an unmigrated database, the request should transition to `BLOCKED_BY_DEPENDENTS` or `NEEDS_REVIEW`, listing required prerequisites. That beats hiding a service and leaving consumers stranded.

For archived metadata free of remaining blockers, the workflow can permit audited unregistration/deletion. If a legal hold or retention mandate applies, preserve required data and deny unauthorized hard deletes.

## 10. Pre-Delete Checklist: Checks Before Removing a Catalog Entry

A minimum checklist for a production Component:

| Question | Check Source | If Unmet |
|---|---|---|
| Is canonical ref and scope unambiguous? | Catalog identity, source mapping | Block if identity is ambiguous |
| Are requester and approver authorized? | IAM, workflow policy | Wait for approval/authorization |
| Were owner and related teams notified? | Group directory, audit workflow | Wait for confirmation or coordination |
| Are any API consumers or dependents active? | Catalog graph + API gateway/telemetry + owner review | Block/schedule migration plan |
| Do deployments exist in dev/staging/prod or other regions? | GitOps, CI/CD, Kubernetes/cloud inventory | Do not consider retired |
| Do resources or data still exist? | IaC, cloud, DB inventory, backup catalog | Execute separate deprovision/retention plan |
| Must changes/incidents/contracts be retained? | CMDB/ITSM, audit, compliance | Enforce retention and legal holds |
| Do inbound links/references point here? | Graph, docs, URL bookmarks, automation configs | Add redirects or update refs first |
| Which source descriptors/providers still declare this entity? | Git, catalog locations, discovery providers | Prevent entity from re-ingesting |
| What recovery path is needed? | Archive snapshot, backups/retention, runbook | Prepare restore/rollback plan |
| Are source statuses fresh and complete? | Provenance, connector health, snapshot completeness | Delay if unsure whether entity truly stopped |

For `API` and `Resource`, adapt criteria to kind: APIs require consumer/version checks and deprecation timelines; database Resources require checking data, backups, retention rules, and all dependent services.

**The declared relationship graph provides candidates only**: a missing edge does not prove zero consumers exist. For high-impact removals, cross-check runtime and specialized sources, paying attention to cron jobs, batches, and infrequent traffic.

### 10.1. Order of Retirement/Deprovision and Unregister

For a planned service shutdown, a typical order is:

1. Announce deprecation and replacement.
2. Migrate consumers and verify usage drops per criteria.
3. Confirm environment scope and decommission schedule.
4. Shut down/teardown deployments via authorized execution tools, preserving rollback capability for an appropriate window.
5. Manage resources, data, backups, and secrets under dedicated policies; do not necessarily wipe immediately when stopping the app.
6. Mark archived in the catalog, retaining runbooks, owner/steward, and required audits.
7. After retention expires and no refs/constraints remain, unregister/remove metadata at the origin source.

**Order may vary** for services with urgent security risks or legal mandates; policy and authorized personnel decide. Still, never erase catalog context prematurely while decommissioning itself is underway and operators need the info.

## 11. Illustrative Data Model: Separating Declarations from Governance

A Component can be described using standard Backstage format:

~~~yaml
# catalog-info.yaml (Backstage model example)
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Validates shopping cart and creates orders
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
  links:
    - url: https://example.org/docs/checkout-api
      title: Technical Documentation
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

Once the owner approves an end-of-support plan, the team updates lifecycle per organizational taxonomy:

~~~yaml
spec:
  type: service
  lifecycle: deprecated
  owner: group:default/order-experience-team
  system: commerce
~~~

The second snippet **only illustrates the modified `spec` section inside the existing descriptor**, not a standalone complete catalog file. Updating `spec.owner` must accompany the accountability handover workflow, not be an ad-hoc edit.

### 11.1. Storing Governance in a Separate Contract

If an organization needs lifecycle workflow state, it can design an internal record:

~~~json
{
  "entityRef": "component:default/checkout-api",
  "governance": {
    "catalogRecordState": "DEPRECATING",
    "operationId": "lifecycle-op-2041",
    "currentOwner": "group:default/order-experience-team",
    "replacementRef": "component:default/checkout-v2",
    "announcedAt": "2026-11-01T09:00:00Z",
    "sunsetTargetAt": "2027-02-01T00:00:00Z",
    "retentionClass": "engineering-audit",
    "approvedBy": [
      "group:default/order-experience-team"
    ],
    "sourceRevision": "git-commit-abc123",
    "lastVerifiedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

**This is a hypothetical JSON API/data contract designed by a platform team**, not default Backstage fields or endpoints. Timestamps and groups are illustrative only. In real use, `retentionClass` must map to an authoritative policy; approval attributes must store verified proof rather than plain group name strings.

### 11.2. Example Self-Service API to Propose an Owner Transfer

~~~http
POST /platform/v1/catalog/lifecycle-operations
Authorization: Bearer <access-token>
Idempotency-Key: <unique-request-id>
Content-Type: application/json

{
  "entityRef": "component:default/checkout-api",
  "operation": "TRANSFER_OWNER",
  "parameters": {
    "fromOwner": "group:default/checkout-team",
    "toOwner": "group:default/order-experience-team",
    "reason": "Hand over checkout capability to Order Experience team"
  },
  "expectedEntityRevision": "git-commit-abc123"
}
~~~

This is likewise an **illustrative IDP endpoint**, not a standard built-in API. The backend may return `202 Accepted` with an `operationId` for asynchronous execution. It must:

- Authenticate the requester and authorize proposing/transferring ownership.
- Check `expectedEntityRevision` to avoid applying changes on top of stale data.
- Enforce approval policies; require incoming group acceptance.
- Orchestrate Git/IAM/deploy/on-call permissions via dedicated workflows.
- Update the authoritative descriptor source and verify ingestion/refs.
- Return coded errors with remediation guidance; never report success while critical steps remain incomplete.

Never pass secrets, production tokens, or passwords through lifecycle APIs or record them in issues or audit logs.

## 12. Orchestration Architecture and Responsibility Boundaries

~~~mermaid
flowchart TD
    UI["Developer Portal / Self-service UI"] --> WF["Lifecycle Workflow API"]
    WF --> AU["AuthN/AuthZ + Policy + Approval"]
    AU --> ST["Operation store / Audit / Idempotency"]
    ST --> G["Git descriptor / SCM"]
    ST --> ID["Group directory / IAM"]
    ST --> CD["CI/CD / GitOps / Provisioning"]
    ST --> IT["ITSM / CMDB / Retention registry"]
    G --> ING["Catalog ingestion & reconciliation"]
    ID --> ING
    CD --> ING
    ING --> CA["Software catalog / Search index"]
    CA --> UI
    CD --> OBS["Runtime observations / Health"]
    OBS --> UI
~~~

This diagram is a **proposed architecture**, not a mandate that every box be a separate microservice or that every source write into the catalog. Responsibilities should separate cleanly:

| Component | Responsibility |
| --- | --- |
| **Portal** | Lets users pick actions, view preconditions, progress, and where to fix errors |
| **Lifecycle workflow engine** | Orchestrates steps, checkpoints, retries/compensation, and request states |
| **Policy/approval** | Determines who may register, transfer, archive, or delete which objects |
| **SCM/source metadata** | Authoritative source for descriptors, repos, docs, and reviewed changes |
| **Identity/IAM** | Active groups, repo/deploy permissions, and access grants |
| **Deployment/provisioning** | Actual infrastructure actions, health, and policy-backed cleanup |
| **CMDB/ITSM/retention** | CIs, change records, business impact, and retention policies if used |
| **Catalog ingestion/graph/search** | Reads sources, normalizes entities, builds relations, indexes |
| **Audit/observability** | Who requested what, which steps succeeded, where failures occurred, and evidence used |

### 12.1. Do Not Turn the Catalog into an Unchecked Execution Engine

The catalog primarily answers "what exists, who is accountable, and where is the info?" A **"Delete"** button in the portal must never directly execute `kubectl delete`, drop databases, or delete repos using a blanket admin credential.

Every execution backend must verify authorization at action time, checking resource kind, environment, quota, and policy. Destructive operations need safeguards against wrong targets via canonical IDs, target IDs, and proportionate approvals.

### 12.2. Long-Running Operations Can Partially Fail

For instance, a transfer updates the owner in Git, then fails the on-call rotation step. Returning `SUCCEEDED` tricks users into thinking handover is done while operational risk persists.

Record:

- Per-step `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `WAITING_FOR_APPROVAL`, or `MANUAL_ACTION_REQUIRED`.
- `operationId`, target entity revision, source, and validation outcomes.
- Which resources/permissions changed and which remain to be verified.
- Who can retry, cancel, or manually complete.
- Final `SUCCEEDED` only once all acceptance criteria pass.

## 13. Edge Cases to Design Upfront

### 13.1. Repo Deleted While Production Workloads Still Run

SCM discovery no longer finds the descriptor. **Never assume the service has shut down.** The repo may have been renamed, permissions broken, or the Git API returned a partial snapshot.

Handling: flag `source_missing/needs_review` in metadata quality, keep the latest catalog info with appropriate timestamps, cross-check runtime, ask the owner, and restore links/sources as needed.

### 13.2. Owner Group Disabled Mid-Transfer

The directory reports the outgoing owner inactive before the incoming team accepts. Never silently assign ownership to the platform team; involve a policy-authorized steward/system owner to coordinate. Clearly display unconfirmed owner, transfer state, and interim handler.

### 13.3. Deprecated API Still Has Production Consumers

Do not move immediately to Archived or delete the API entity. Display the replacement, migration support, consumer owners, and usage data. Batch consumers may not show up in short-window telemetry; confirm with affected teams.

### 13.4. Two Providers Register the Same Entity

Deleting the descriptor in one repo does not remove the entity if a second provider continues emitting the same canonical ref. Inventory all sources owning the entity, establish authority, and safely consolidate/remove duplicate providers. Never resolve duplicates by deleting an active record without checking its distinct relationships.

### 13.5. Recreating a Service with a Retired Name

A team wants a new service named `checkout-api`, which was previously archived. **Identity reuse** risks confusing old links, API consumers, and audits. Check tombstones/aliases and enforce policy:

- If **restoring the same service**, run a restore flow re-verifying owner, docs, permissions, and targets.
- If a **different service with new boundaries**, pick a new identity or approved namespace; avoid arbitrarily reclaiming old canonical IDs.

### 13.6. Full Scan Returns Incomplete Data

A connector fetches only 60% of repos due to API rate limits. Never treat the missing 40% as deleted and sweep entities to `Removed`. Run deletion detection only after complete snapshots satisfy source checks and grace periods.

### 13.7. Service Shut Down, Data Still Requires Retention

Application decommission may finish while a database still holds contractual records or audit logs that must stay. The catalog can Archive the service and link to the retention record; never trigger hard resource deletion from a "remove catalog entry" action. Data workflows must handle backups, replicas, access control, retention, and legal holds under dedicated policies.

### 13.8. Metadata Removed Yet Search Still Returns Results

Catalog store, ingestion, and search index can be **eventually consistent**. After unregistering, verify the source no longer re-emits the entity, the index updated, caches cleared, and redirects/bookmarks behave sensibly. Never rely solely on a 200 OK from one API to claim "deletion complete."

## 14. Security, Compliance, and Auditability Policies

### 14.1. Authorization by Action, Environment, and Impact

| Action | Minimum Permissions / Checks |
|---|---|
| Register service | Requester authorized to create under owner/system; valid ID |
| Edit description/docs | Authorized to edit metadata at origin via appropriate review |
| Transfer owner | Incoming owner confirms; policy governs approvers and access handover |
| Deprecate API | Authorized owner; check consumers, replacement, notice window |
| Archive Component | Approved within scope; verify retirement/retention |
| Unregister/delete metadata | Right source/identity; no retention or dependency blockers |
| Decommission production | Dedicated runtime rights and change policy; recovery plan ready |
| Delete data-bearing resource | Check infra rights, backups, data retention, legal holds, consumers |

Permission to **view the catalog** differs from **editing owners**, **deploying**, and **deleting databases**. Critical guardrails belong in backends, not merely hiding buttons in the UI.

### 14.2. What Must an Audit Record Answer?

A useful audit log captures:

1. **Who** requested, approved, rejected, or executed (principal/service account).
2. **What** was done to which entity ref, target, and source.
3. **Before/after** values for key fields, without exposing secrets.
4. **When** and under which policy version.
5. **Evidence** such as owner attestation, CI result, source revision, dependency checks.
6. **Operation ID** and step-by-step statuses.
7. **Reason/exception**, expiration, and accountable person.

Never push tokens, secrets, or sensitive personal data into logs. Audit read permissions and retention windows must follow organizational policy.

### 14.3. Retention and Right to Delete

Retention requirements can stem from engineering policies, contracts, legal regulations, data governance, or incident investigations. No single retention window fits every organization or record class.

For deletion requests, evaluate:

- Where do active/archived metadata live, and which SCM history holds older versions?
- How must search indexes, caches, backups, and audits be purged or preserved per policy?
- Are there active legal holds, regulatory retentions, or open incidents?
- Does the requester hold valid authority?
- Can accidental deletion be recovered; conversely, which data must never be restored after a valid deletion?

**Never abuse tombstones containing sensitive data to bypass a deletion policy.** If preventing ID reuse is needed, keep only a minimal permitted trace reviewed for access rights.

## 15. Operating Lifecycles and Measuring Developer Experience

An IDP is an internal product; do not count only successful API calls or deleted Components. Combine workflow quality, operational safety, and user outcomes.

| Metric | Suggested Measurement | Question Answered |
|---|---|---|
| **Registration time-to-ready** | Median from valid request to queryable entity with minimum owner/refs | Can developers create services fast? |
| **Self-service completion rate** | Registration/transfer requests finished without platform intervention / total valid requests | Is the workflow truly self-service? |
| **Ownership transfer lead time** | Proposal to verified incoming team, permissions, and catalog update | Are handovers bottlenecked? |
| **Owner validity coverage** | Components with active, confirmed owner group / total Components needing owner | Are catalog contacts trustworthy? |
| **Stale/orphan issue backlog** | Entities/refs missing sources, duplicated, or with invalid owners by age | Is governance debt being cleared? |
| **Deprecation migration completion** | Consumers verified migrated / total consumers needing migration | Is it safe to retire? |
| **Deletion request safety** | Destructive requests passing all mandatory pre-checks / total destructive executions | Are guardrails working? |
| **Unintended recreation rate** | Removed entities reappearing unexpectedly / total removals | Are ingestion sources controlled? |
| **Dangling reference rate** | Unresolvable inbound/outbound refs / total in-scope refs | Did merges/archives/deletes break the graph? |
| **Time to find historical owner** | Time to identify owner/steward of an archived service | Is history useful for investigations? |
| **Workflow failure recovery time** | Time from FAILED to completed retry/compensation or manual resolution | Are operations resilient? |
| **Developer task success** | Users accurately registering, transferring owners, or finding archived items in tests | What is real-world UX like? |

### 15.1. Example Transfer Completion Rate Calculation

Suppose in one quarter there were **40 valid owner transfer requests**, where:

- **28 requests** completed fully with incoming team confirmation, access handover, catalog update, and post-checks without manual platform intervention.
- **7 requests** completed, but needed platform team assistance.
- **5 requests** remain pending or failed.

Then:

~~~text
Self-service transfer completion = 28 / 40 × 100% = 70%
Total completed transfer = (28 + 7) / 40 × 100% = 87.5%
~~~

These two rates answer different questions. Do not count a request as complete merely because `spec.owner` changed if production access or on-call schedules haven't been handed over per criteria.

### 15.2. Avoid Optimizing One Metric into Adverse Side Effects

- **Deleting more entities** does not mean a cleaner catalog if live running services were wiped.
- **Faster transfers** are unsafe if incoming owner attestation and on-call rights were skipped.
- **High registration counts** can mask duplicates or invalid owners.
- **Zero deletion errors** may occur simply because the system never checks post-deletion fallout.

Pair quality and safety KPIs alongside speed KPIs. In high-risk workflows, pausing to verify a production dependency is far better than moving fast and breaking things.

## 16. Runbooks for Three Scenarios

### 16.1. Duplicate Service on New Registration

**Scenario:** A developer scaffolds `checkout-api` from a template while `component:default/checkout-api` already exists in the catalog.

**Handling:**

1. Stop creating additional resources if pre-checks detect a duplicate canonical ID.
2. Display the existing entity per requester permissions; never leak metadata the user cannot view.
3. Offer valid choices: open the existing entity, propose supplemental onboarding, restore if it was archived, or pick a new identity.
4. If race conditions let two requests pass pre-checks, backends enforce unique constraints, idempotency keys, or reservations.
5. If partial resources were created, use checkpoints to reconcile; never auto-wipe resources that might already be in use.

**Do not:** automatically mint `checkout-api-2` without architectural justification or owner approval.

### 16.2. Owner Transfer When Old Team Disbanded

**Scenario:** The descriptor still lists `old-checkout-team`, while the directory marks the group inactive.

**Handling:**

1. Flag the owner as needing verification; never claim a valid owner exists.
2. Collect `CODEOWNERS`, repo history, on-call, system stewards, and authorized managers.
3. Request an incoming group to accept accountability with a checklist covering repo, IAM, secrets ownership, deployment, and runbooks.
4. If outgoing approval is impossible, apply an exception policy via an authorized system owner/security contact.
5. Grant and verify new permissions; update the owner at the authoritative source, verify ingestion and search.
6. Safely revoke legacy access, store audit trails, and close the issue after post-checks.

**Do not:** treat the latest committer or platform team as the default new owner.

### 16.3. Request to Delete a Component with Active Deployments

**Scenario:** A team asks to remove `checkout-api` from the catalog as "unused," yet GitOps still has a production application.

**Handling:**

1. Move the request to `NEEDS_REVIEW`; display the exact application, cluster, environment, and timestamp.
2. Inspect consumer/API relationships, usage, data, and resource records. Never conclude from a single stale source.
3. Confirm deprecation/migration plans and shutdown criteria.
4. Let authorized teams execute decommissioning via dedicated workflows; verify runtime status afterward.
5. Archive metadata and enforce retention; once eligible, unregister at the managed catalog source.
6. Verify another provider doesn't recreate the entity, key refs redirect or update, and audits remain intact.

**Do not:** equate "Remove from catalog" with "wipe the running app, database, and production data."

## 17. Rollout Roadmap for a Platform Team

1. **Lock down identity and taxonomy:** canonical refs, entity kinds, owner groups, declared lifecycles, and source-mapping models.
2. **Pick two initial use cases:** creating a new service via template and transferring ownership of an existing service.
3. **Build the operational state machine:** request, validation, approval, execution, verification, failed/retryable, archived/removal per policy.
4. **Design policies and field ownership:** who can change what, where truth lives, what blocks vs. warns.
5. **Add APIs with idempotency and audits:** operation IDs, expected revisions, checkpoints, clear error reasons.
6. **Integrate directory, SCM, and deployments:** verify owners, repos, relations, and workloads before critical mutations.
7. **Build deprecation/archival before deletion:** clarify replacements, consumer migrations, retention, and restoration paths.
8. **Build separate removal and decommission checklists:** verify runtime, data, legal holds, refs, index, and provider sources.
9. **Pilot on one system:** measure registration time, transfer lead time, task success, and post-check defect rates.
10. **Expand gradually:** add Resource/API lifecycles, more runtimes, CMDB/ITSM if needed, and refine self-service from feedback.

The platform team owns the **experience and lifecycle mechanics**, without replacing service owners or data stewards. A good workflow clearly explains what belongs to the requester, the receiving team, and execution systems.

## 18. Case Study Exercise

**Context:** An organization has 75 production Components and 20 experimental Components. The Commerce team is renaming and splitting into Checkout and Pricing. A `checkout v1` API is nearing end-of-support; two production consumers have migrated, yet a weekly batch job remains unconfirmed. The `checkout-api` repository is migrating into a new monorepo, and production workloads still run in two regions. The platform team receives three requests:

- Register a new `pricing-worker` via template, yet the name already exists in the catalog from a legacy import.
- Transfer owner of `checkout-api` from `commerce-team` to `checkout-team`.
- "Delete `checkout-public-api-v1` and old `checkout-api` from the catalog" prior to launching the new version.

**Requirements:**

1. Separate which actions fall under **registration**, **ownership transfer**, **deprecation**, **archival**, **catalog removal**, and **decommission**.
2. For `pricing-worker`, list evidence needed to determine whether the existing record is the same logical Component, a different service, or an old alias; explain why overwriting is wrong.
3. For `checkout-api`, design approvals and handover checklists between both teams, covering repo, CI/CD, IAM, on-call, docs, and audits.
4. For API v1, define prerequisites for sunsetting; explain why low-traffic weekly batch jobs cannot be assumed migrated.
5. Identify which metadata must stay in the catalog/archive while production deployments remain active in two regions.
6. List sources to check before unregistering: Git provider, directory, API registry, GitOps/Kubernetes, consumer graph, and retention.
7. Sketch a state machine or workflow API for one of the three requests, including idempotency and partial-failure handling.
8. Select at least three safety/data-quality KPIs and two developer experience KPIs.

**Suggested Solution Outline:**

- For `pricing-worker`, check canonical ref, stable repo ID/module path, deployment mapping, and owner; matching names alone don't prove duplication. If it's an existing legacy service, use onboarding/reconciliation instead of new creation; if a genuinely distinct service, choose a new ID per taxonomy.
- For owner transfer, the incoming group must accept accountability and verify execution rights, then update source descriptors, refs, and audits; `CODEOWNERS`/on-call only assist verification.
- For API v1, retain deprecating status and migration paths until owners confirm every consumer—including weekly batches—is handled; missing telemetry over a few days proves nothing.
- For multi-region production `checkout-api`, never hide/delete catalog records prematurely; runtime may still be serving and responders need owners and runbooks.
- Catalog unregistration must inspect providers, refs, retention, and indexes; app/database decommission is a separate, permission-checked workflow.
- KPIs can include dangling-reference rate, owner validity, unintended recreation, transfer lead time, time-to-ready, and task success.

## 19. Self-Check Questions

1. Why does `spec.lifecycle: deprecated` not imply an entity was deleted or workloads stopped?
2. Can a service be registered in the catalog before deploying? When should a workflow report READY?
3. Why does changing a repository URL not automatically require changing the canonical Component ref?
4. What should be done if a legacy service's owner ref points to a disabled Group?
5. How does incoming owner attestation differ from editing `spec.owner` in Git?
6. For ownership transfers, why must IAM permissions and on-call schedules be handled alongside catalog metadata?
7. When an API is deprecated, why can you not rely solely on absent traces to conclude zero consumers remain?
8. How do archival and hard deletion differ in lookup availability, retention, and recoverability?
9. Does deleting `catalog-info.yaml` guarantee the entity disappears from the catalog? Why or why not?
10. Does deleting an entity from the software catalog delete its production database?
11. Why is an incomplete full scan not proof that a service was retired?
12. When re-registering a previously retired canonical ID, what checks are required?
13. How does freshness of GitOps status affect the decision to allow removing a catalog entry?
14. Why separate workflow state, component lifecycle, and runtime health?
15. When an ownership transfer fails after granting Git permissions, how do you report status and recover safely?
16. What minimum evidence must be logged for auditing a metadata deletion request?
17. What hidden problem can a high rate of transfers marked "succeeded" mask?
18. How does an IDP balance developer self-service with strict controls on destructive operations?

## Conclusion

Managing a software catalog's lifecycle goes far beyond creating and deleting a metadata row. It demands **stable identities, clear data sources, genuine ownership handovers, deprecation roadmaps, policy-driven archival, and safe removal processes**. An archived Component can still preserve crucial historical and operational knowledge; conversely, deleting metadata never proves deployments or underlying infrastructure have been decommissioned.

In an **Internal Developer Platform**, these workflows must integrate with **templates, self-service APIs, the service catalog, resource provisioning, golden paths, guardrails, and operations**. A strong experience empowers developers to take the right actions, see clear progress and blockers, and ensures every accountability shift or removal carries evidence, proper authorization, and post-execution verification.
