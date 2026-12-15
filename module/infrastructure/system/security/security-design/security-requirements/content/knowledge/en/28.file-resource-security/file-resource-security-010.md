# Resource ownership

## 1. Resource ownership is part of the security model

In the **File and resource security** chapter, resource ownership is the relationship defining which subject owns or is accountable for a resource under the application's business model. A resource can be a file, directory, data export, derived image, document, or a business object containing those resources.

This relationship helps answer who may manage the resource, who may share it, who is responsible when a subject leaves the system, and what happens when ownership changes. It must be stored and checked authoritatively rather than merely displayed in the UI.

For instance, someone knowing a file ID and being logged in is not necessarily authorized to download the file. The system must verify the exact tenant, ownership or granted permissions, requested action, and current state.

A requirement such as "users may view only their own files" remains incomplete:

- Does "their own" mean uploaded by them, created by them, transferred to them, or shared with them?
- A person can belong to multiple organizations; which organization does the file reside in?
- Can an owner automatically share, delete, or transfer ownership?
- Do previews, old versions, and issued links follow the same permissions?
- Which rules apply when the owner is disabled or a resource is restored?

This lesson translates ownership relationships into a requirements chain:

**Resource and subject → tenant boundary → action-based permissions → lifecycle → verifiable evidence.**

Models, durations, and flows in this lesson are design examples. Select them based on business logic, threat model, and real architecture.

## 2. Distinguishing the owner from related identities

| Attribute or subject | Meaning | Why it must not be equated with owner? |
|---|---|---|
| `created_by` | Person or service that created the record | Resource may be created on another's behalf or transferred later |
| `uploaded_by` | Subject that fed bytes into the system | Data-entry staff do not necessarily hold long-term management rights |
| Business owner | Owner per business model | Must be defined by user, group, or organization |
| Custodian | Subject assigned administration or operations | Holds technical responsibility without implicit data-sharing rights |
| Tenant | Organizational or data-domain boundary | An individual owner may still hold permissions only within this tenant |
| Storage owner | App identity or account owning objects in storage | Not the user identity permitted to read the file |
| Shared recipient | Holds a set of granted permissions | Read permission does not equal ownership-transfer permission |
| Service principal | Machine identity executing operations | Technical permissions do not replace caller's business preconditions |

For example, a service account uploads an invoice on a user's behalf. If the system assigns all files to the service account and assumes user authorization is settled, the ownership model remains incomplete.

Conversely, treating `created_by` as permanent owner lets someone who left a project retain rights after handing off the resource.

### 2.1. Choosing the owner type

A system may choose:

- Individual user owning personal resources within a tenant.
- Group owning shared documents, with member permissions by role.
- Organization owning resources, while specific individuals act merely as managers.
- Multiple relationships, such as organization owning while a group is accountable.

Never add an `owner_id` field without defining which subject type it points to and whether it can change. If multiple owner types are supported, use explicit namespaces or reference types so user IDs and group IDs are never confused.

## 3. Ownership does not equal all permissions

### 3.1. Decisions by subject, resource, action, and context

A decision can be described as follows:

```text
allow =
    authenticated_subject_is_eligible
    AND trusted_tenant_context_matches
    AND resource_state_allows_action
    AND policy_allows(subject, action, owner_relationship, explicit_grants, context)
```

This is a logical model, not a requirement for every system to use the same policy engine. The key point is that ownership is merely one input, not a flag granting every action.

Specify individual permissions separately:

```text
read_metadata
read_content
create_preview
update_content
share
revoke_share
transfer_ownership
delete
restore
export
```

Someone authorized to download a file is not necessarily allowed to create a public link. An owner can also be blocked from sharing by data classification, quarantine state, or organizational policy.

### 3.2. Illustrative least-privilege model

| Relationship | Permissions potentially granted by policy | Additional controls needed |
|---|---|---|
| Owner | Read and manage their content | Never implicitly overrides security states or sharing limits |
| Shared editor | Edit within granted scope | Cannot transfer ownership or grant further permissions |
| Viewer | Read allowed metadata or content | Cannot infer rights to originals, old versions, or bulk export |
| Tenant admin | Enumerated administrative actions | Tenant scope, reason, and audit; not system-wide authority |
| Worker | Execute an assigned technical task | Bound to tenant, resource, action, and version |
| Subject with no valid relationship | Denied | Never permitted merely for knowing ID or path |

Precedence between allow and deny rules must be explicit. For example, owner rights cannot override a quarantine hold because content has not yet passed inspection.

### 3.3. Hard-to-guess IDs are not proof of authorization

A random file ID can reduce resource discovery but never replaces object-level access checks. IDs can appear in logs, links, browser history, or another person's legitimate responses.

Likewise, a path `tenant-A/user-B/file-X` does not prove the caller belongs to tenant A or owns file X. Storage prefixes are merely data organization without an appropriate enforcing authorization mechanism.

## 4. Sources of truth and data model

### 4.1. Authoritative metadata

A record may include:

```text
resource_id
tenant_id
owner_type, owner_subject_id
created_by
parent_resource_id if any
content_reference, content_version
ownership_version
classification
lifecycle_state
created_at, updated_at
```

Fields such as tenant, owner, and content reference must be set by the server or checked under separate permissions. Never let an upload request pick an arbitrary owner and accept it merely because the field has a valid data type.

If creating on someone else's behalf is legitimate, require an action such as `create_for_subject` with corresponding scope checks, recipient validation, and auditing.

### 4.2. Subjects and tenants must have stable meanings

Never use email addresses or display names alone as ownership identities if they can change or be reused. Require stable subject identifiers, scoped by identity source when needed.

Someone belonging to multiple tenants must not use permissions in tenant A to access resources in B. The active tenant must be selected and verified via membership, resource relationship, and policy rather than trusting client-sent headers alone.

Define whether an owner must remain an active member or whether special subject types may hold title. Lacking an active membership does not automatically make resources public.

### 4.3. Parent–child relationships and derived resources

A file can belong to a project, application, or case. API paths like:

```text
/projects/{project_id}/files/{file_id}
```

must prove the file actually belongs to that project and the caller is authorized for that exact action. Checking permissions on project A and then accepting a file ID belonging to project B is an object-binding failure.

Previews, thumbnails, exports, old versions, and temp files must link to the original resource or carry explicit policies. Never protect the original while leaving thumbnails or old-version download routes public.

If derived content lacks valid metadata, deny publication by default. Never infer ownership from whoever accessed it or from object names when metadata is missing.

## 5. Enforcing permissions across all resource usage paths

### 5.1. Content creation and ingestion

When creating a resource, the server must:

1. Authenticate subject and verify eligible tenant.
2. Check create permission at the target location or parent object.
3. Assign owner per policy, or verify create-on-behalf permission.
4. Generate identifier and storage reference independent of self-declared filenames.
5. Bind the upload to the exact resource, tenant, and version.
6. Keep state unready until content and lifecycle conditions are met.

An upload completion request must not point to an arbitrary object and claim ownership. The server must verify the object belongs to the issued upload session and is not content of another resource.

Sensitive fields such as `owner_subject_id`, `tenant_id`, or sharing state must not be updatable via a generic metadata-patch API. They require dedicated actions, preconditions, and auditing.

### 5.2. Reading, listing, searching, and bulk downloads

Checks apply beyond opening a single file:

- Listings and searches must restrict results by tenant and corresponding permissions.
- Metadata, filenames, result counts, and previews can disclose information.
- Bulk download APIs must check every resource in the requested set.
- Filtered exports must specify when permission and data scopes are pinned.
- Old versions must not expose a read path bypassing resource policy.

Filtering results after computing totals or pagination can corrupt behavior and leak information. Design queries and policies properly rather than merely hiding rows in the UI.

Messages to unauthorized users must align with existence-hiding policies. Responses like not-found may be chosen where appropriate while recording internal denial reasons for investigation. Never disclose the owner or tenant of a denied object.

### 5.3. Writing and state transitions

Checking owner first and writing later can suffer TOCTOU if ownership changes in between. When write rights depend on the current owner, mutations must bind to an appropriate version or effective decision.

Pseudocode:

```text
update_resource(subject, resource_id, change):
    context = resolve_and_validate_tenant(subject)
    resource = load_trusted_resource(resource_id, context)

    verify action-specific policy using current ownership and state
    expected_ownership_version = resource.ownership_version

    at the authoritative mutation boundary:
        verify tenant, resource state and ownership version still match
        verify required authorization conditions remain valid
        apply only the permitted change
        record the committed result and audit reference
```

This is a semantic requirement. A transaction in service A does not preserve authorization if ownership or policy sources can change independently in service B. Architecture teams must define consistency scopes and permitted validity windows.

### 5.4. Sharing and access links

Sharing is a scoped grant: recipient subject, action, resource or version, expiration, and re-sharing ability. Read permission does not automatically include sharing permission.

A signed URL can act as a capability: anyone holding the link while conditions remain valid can exercise the rights it carries. If binding to a specific recipient is required, enforce matching identity checks; never assume the link holder is always the intended recipient.

Specify:

- Who may issue links or grants.
- Exact artifact and version the link covers.
- Expiration and operation scope.
- Behavior after ownership transfer, deletion, quarantine, or revocation.
- Cache validity bounds and already-issued links.

Changing owner in the database does not automatically invalidate all still-valid direct links. If blocking on the very next access is required, use an enforcement gate checking current state or an equivalent revocation mechanism.

### 5.5. Workers and acting-on-behalf-of models

A user-requested export job needs trusted context: requester, tenant, resource, action, and relevant version. Broad worker read privileges are never a reason to skip the requester's permissions.

Pin down checks at enqueue, execution, and pre-publication. If ownership or permissions changed, the job must not replay a stale permission snapshot as fresh authority.

Distinguish:

- **On-behalf-of user jobs:** bound by that user's permissions and request lifecycle per policy.
- **System jobs:** perform maintenance, retention, or reconciliation using scoped dedicated system privileges.

Never let a client-declared flag turn a user job into a system job.

## 6. Ownership lifecycle: transfer, offboarding, deletion, and restore

### 6.1. Ownership transfer is a sensitive business operation

Ownership transfer must specify:

- Eligible initiator and eligible recipient.
- Whether recipient confirmation is required.
- Whether cross-tenant transfers are permitted or intra-tenant only.
- Which child resources, versions, and artifacts move together.
- Which prior grants are revoked, kept, or require review.
- How jobs, links, quotas, and administrative states are affected.

Never merely update one field while caches, ACLs, and jobs continue using the old owner.

If two transfer requests target the same version, the system must yield a single accepted outcome or clear conflict rules. Never let two recipients both believe they received exclusive ownership.

### 6.2. Subject disabled or leaving the organization

Never immediately delete data or make resources public because the owner became inactive. Handover to a group, manager, or organization may be needed per policy.

Workflows must inventory affected resources and grants, revoke direct rights, handle links, pending jobs, and handover recipients. Never reassign resources to a new account simply because it shares an email address with an old account.

If no recipient is identified yet, place resources in a pending-handover state under controlled administrative privileges. "No valid owner" must be a managed state, never a condition permitting public access.

### 6.3. Deletion, retention, and orphaned data

Soft deletion must still block unauthorized usage paths, including previews, versions, and exports. Hiding records from lists is insufficient if downloads still work.

Metadata deletion and byte deletion may occur asynchronously. In the interim, remaining objects must never become claimable by guessing keys or calling finalize.

Retention and physical deletion tasks use dedicated scoped system privileges with evidence. An owner cannot arbitrarily override organization-imposed retention holds.

### 6.4. Restores must not unintentionally revive old permissions

Restoring must review current owner, memberships, grants, quarantine state, and permission versions. Never blindly apply old metadata from backups if the resource changed owners or a user's permissions were revoked.

Define an authoritative reconciliation source and state-selection rules. When permission evidence is insufficient, hold in a restricted state for handling rather than exposing to a guessed owner.

Reusing resource IDs or resetting `ownership_version` can also reactivate old grants. Identifiers, versions, and tombstones need a specified lifecycle.

### 6.5. Moving between tenants is not editing one label

If business logic permits moving data across tenants, assess export and import rights, destination policies, child data, classifications, links, and storage permissions.

One approach creates a new resource at the destination via an import workflow, keeping source lineage for audit and revoking source items as needed. Never assume flipping `tenant_id` safely migrates all dependencies.

Transferring ownership must also never erase usage or reset quotas outside design. Where per-owner quotas exist, transfer accounting properly while preserving tenant caps.

## 7. Specification example: personal documents inside one tenant

### 7.1. Context and risks

A document portal stores each file with an individual user in the tenant as owner. The tenant has its own admin policy; owners may read, edit, and share within permitted scope, without overriding quarantine or classification limits.

Risk `R-OWN-01` is accessing another subject's document by ID, spoofing owner at creation, or retaining old permissions after ownership transfer.

The example picks these rules:

- Transfers occur only within the same tenant, to another eligible user.
- The initiator must hold `transfer_ownership` permission and be the current owner.
- The recipient must confirm within 24 hours.
- Ownership does not change while the proposal is pending.
- At acceptance, re-verify both subjects, version, and policy.
- Post-commit, rights derived from the prior owner and prior owner-issued sharing grants are revoked.
- Independent organizational admin rights continue to follow policy rather than being conflated with owner rights.

Administrator handover of departing employees' documents is a separate action with distinct conditions and audits. Never use it as an unchecked shortcut for ordinary ownership transfers.

### 7.2. Access boundaries of the example

All user downloads pass through an authenticated gateway checking authoritative metadata; no direct object storage URLs are issued to clients in this example.

Revocation applies to new access decisions post-commit. Bytes already sent or a previously authorized read are not automatically clawed back from recipients. If products require halting active streams, separate mechanisms and criteria must be added.

This design avoids promising instant blocking while unrevoked unexpired direct links exist. Products using signed URLs must replace the commitment with real mechanisms and validity bounds.

### 7.3. Verifiable requirement set

| ID | Requirement |
|---|---|
| SEC-OWN-01 | Every resource has an authoritative valid tenant and owner. At creation, default owner is the verified human subject; creating on another's behalf requires dedicated authorization. |
| SEC-OWN-02 | All operations on metadata, content, versions, previews, and exports must verify action and scope. Knowing IDs, object keys, or internal URLs is insufficient for access. |
| SEC-OWN-03 | Parent-object permissions apply only if the child resource genuinely belongs to that parent. Queries and updates must bind tenant, resource, and relationship. |
| SEC-OWN-04 | Metadata-editing APIs must not alter owner or tenant directly. These fields change only via authorized workflows. |
| SEC-OWN-05 | Transfer proposals bind to resource, source owner, recipient, tenant, `ownership_version`, policy version, and expiration—all verified server-side. |
| SEC-OWN-06 | Only the exact intended recipient may accept. At decision time, both subjects must remain eligible, the source owner must still be current owner, and the request must be unexpired. |
| SEC-OWN-07 | Acceptance, owner change, ownership-version increment, invalidation of affected sharing grants, and audit logging must maintain a consistency boundary satisfying commitments. Two concurrent transfers must never both win on one version. |
| SEC-OWN-08 | Post-commit, new gateway decisions must never allow solely on old owner or invalidated grants. Permission caches if present must cross-check authoritative versions rather than extending stale rights. |
| SEC-OWN-09 | Derived artifacts and old versions follow original-resource relationships or equivalent policies; owner changes must leave no residual download paths carrying old rights. |
| SEC-OWN-10 | On-behalf-of jobs must not publish results from stale ownership snapshots. When ownership changes, jobs follow current version and permission policy rather than reapplying enqueue-time owner data. |
| SEC-OWN-11 | Acceptance retries use the same transfer ID and can query the committed result. Lost responses must not trigger extra transfers or bump versions again for the same operation. |
| SEC-OWN-12 | When an owner is disabled, data stays within tenant scope and enters handover workflows; never becomes public or auto-assigned to email-matching accounts. |
| SEC-OWN-13 | Deletion and restore must control both content and permission relationships. Restores never reactivate stale grants, revoked subjects, or stale permission versions. |
| SEC-OWN-14 | Record actor, action, resource, tenant, before/after owners, version, outcome, and workflow reference without logging excess sensitive content. |

The 24-hour mark is the transfer proposal's lifetime, not an ownership term limit for the recipient after completion.

If actual implementations distribute memberships, policies, and ownership across multiple services, prove how checks and version transitions meet these conditions. A transaction inside the resource store does not make identity-service changes atomic by itself.

### 7.4. Pseudocode for handling transfer acceptance

```text
accept_transfer(actor, transfer_id):
    load the trusted transfer and its tenant/resource scope
    verify actor is the intended recipient

    at the authoritative ownership decision boundary:
        if this transfer already committed:
            verify actor may read that result
            return the existing committed result

        verify transfer is pending and before its expiry
        verify current policy, memberships and transfer authority
        verify resource is in an eligible state
        verify current owner and ownership version match the proposal

        change owner to the verified recipient
        increment ownership version
        invalidate the affected owner-issued sharing grants
        commit transfer result and audit record

    return the committed result
```

This describes target semantics, not verbatim deployable code. Where ACLs or caches sit outside the transaction, use versions/epochs and current-state gate checks so stale rights are rejected during synchronization. Asynchronous cache invalidation via a message alone is insufficient if the gateway keeps allowing from stale cache.

A completed transfer must never replay to "transfer again." If the resource later changes owners again, the historical result remains that prior operation's result, not authority to affect the new state.

## 8. Test criteria and evidence

### 8.1. Preparing subjects and resources

Prepare at least two tenants, multiple users in one tenant, a multi-tenant user, a disabled user, a group, and a service principal if supported.

Prepare originals, previews, old versions, shared resources, quarantined resources, and deleted resources. Never test solely on objects created by the caller.

### 8.2. Verification matrix

| Test case | Setup and stimulus | Expected result |
|---|---|---|
| T01 — Valid owner | Owner performs policy-allowed action on active resource | Succeeds within scope; still subject to content and state conditions |
| T02 — Knowing another's ID | Caller swaps file ID to an unauthorized resource | No metadata or content returned beyond policy; never relies on ID unpredictability |
| T03 — Cross-tenant access | User in A or in both A/B sends mismatched context and resource | Cannot use A's permissions to access B; context verified server-side |
| T04 — Spoofing owner on creation | Send different `owner_subject_id` or tenant in upload and metadata PATCH | Cannot self-assign sensitive fields; creating on behalf requires separate permission |
| T05 — Wrong parent object | Caller has permission on project A but passes file from project B | Not allowed via permissions on unrelated parent |
| T06 — Derived paths | Access previews, old versions, and exports of unauthorized files | No secondary path leaks content |
| T07 — Listings and bulk | Search, list, or download mixed set of authorized and unauthorized resources | Results, counts, and contents obey policy; zero unauthorized data returned |
| T08 — Valid transfer | A proposes transfer to same-tenant B, B accepts while all conditions hold | Owner changes once, version increments, stale permissions handled per policy, full audit |
| T09 — Wrong recipient or tenant | Another user accepts transfer ID or proposes forbidden cross-tenant transfer | Rejected; ownership unchanged |
| T10 — Expired or lost rights | Proposal past 24h, recipient disabled, or source owner loses rights pre-decision | Fails rather than completing under stale conditions; clear reason logged |
| T11 — Two competing transfers | Two proposals share one ownership version; recipients accept concurrently | Only one wins that version; never two exclusive owners |
| T12 — Lost response | Transfer commits then response drops; retry same transfer ID | Returns or queries committed result without bumping version again |
| T13 — Stale rights post-handover | Prior owner holding rights only via prior ownership or revoked grant sends new request | Gateway denies stale rights; previews and old versions comply too |
| T14 — Independent rights | Subject loses owner status yet retains valid policy-granted admin role | Evaluated by independent permission; losing owner does not erase admin rights or vice versa |
| T15 — Stale job | On-behalf-of job queued while ownership or permissions change | Never publishes from stale snapshot; never overwrites current owner |
| T16 — Offboarded subject | Disable owner then create new account with same email | Never inherits ownership from email; resources follow handover workflow |
| T17 — Delete and restore | Delete, alter permissions, then restore from old data | Never revives revoked grants or opens out-of-policy download paths |
| T18 — Metadata-less object | Attempt claiming or downloading orphan object by known key | Never auto-assigns owner or publishes solely because caller knows reference |

For T13, select a subject lacking independent valid permissions to prove revocation of owner rights. If the prior owner remains a tenant admin, a successful read can be policy-compliant; distinguish permission sources.

For T11, use barriers so operations hit the decision boundary simultaneously and inspect final state in the authoritative store. Do not merely count responses because one response might be a replay of the committed result.

### 8.3. Evidence to reconcile

```text
verified subject and tenant context
  -> authoritative resource/parent/owner
  -> action and policy version
  -> ownership version at decision
  -> mutation or actual returned bytes
  -> audit and workflow result
```

Test multiple replicas, internal routes, and workers if within commitment scope. Hiding a UI button or one endpoint returning denial does not prove object storage, previews, and exports are safe.

Test both allowances and denials. A system rejecting all resources also fails the requirement that authorized users must be able to use their data.

## 9. Linking risks, requirements, and architecture

| Risk or objective | Related requirements | Architectural decision | Evidence |
|---|---|---|---|
| R-OWN-01: Accessing unauthorized data via ID | SEC-OWN-01, 02, 03 | Authoritative metadata, action-based policy, tenant/parent binding | T02, T03, T05, T07 |
| Spoofing owner or claiming wrong object | SEC-OWN-01, 04 | Server-assigned owner, uploads bound to resource and version | T04, T18 |
| Competing transfers or replay | SEC-OWN-05, 06, 07, 11 | Versioned workflow, atomic decision, idempotent outcomes | T08–T12 |
| Continued access post-transfer | SEC-OWN-08, 09 | Current-checking gateway, derived artifacts bound to original resource | T06, T13, T14 |
| Worker using stale permissions | SEC-OWN-10 | Trusted job context and pre-publication checks | T15 |
| New account inherits old data or restore revives rights | SEC-OWN-12, 13 | Stable IDs, handover, and reconciliation on restore | T16, T17 |
| Inability to explain permission source | SEC-OWN-14 | Structured audits, grant provenance, and workflow references | Reconcile decisions with actual resources |

When adding child resources, swapping caches, migrating storage, or opening new export channels, re-evaluate corresponding rows. Ownership requirements must accompany the development lifecycle rather than being checked only during initial schema design.

## 10. Logging, data, and operations

A record may contain:

```text
request_id or operation_id
actor_reference, acting_on_behalf_of if any
tenant_reference
resource_reference, parent_reference
action
authorization_basis
owner_before, owner_after when changed
ownership_version_before, ownership_version_after
policy_version
decision, reason_code
transfer_reference or job_reference
committed_at
```

Authorization provenance must distinguish owner, share, admin role, and system privilege. Never log credentials, bearer links, file contents, or full identity profiles merely to debug permissions.

Audit viewing permissions must also be restricted. Owner and sharing-relationship data can disclose organizational structure or resource existence.

Useful metrics:

- Denied requests by action group and reason.
- Tenant, parent, or ownership-version binding mismatches.
- Resources lacking an eligible owner or awaiting handover.
- Pending, expired, or conflicting transfer proposals.
- Grants and jobs invalidated after owner changes.
- Orphan objects, incomplete deletions, and restores awaiting reconciliation.

Avoid placing resource IDs, user IDs, or filenames into unbounded metric labels. Detailed data belongs in access-controlled logging systems.

Rising denial rates may stem from client bugs, new policies, stale caches, or abuse. Never fix by dropping tenant/owner checks. Reconcile permission sources and versions to pinpoint causes.

Operational tools editing ownership require dedicated actions and auditing. Never use direct field edits as standard handovers if doing so bypasses ACLs, jobs, and versioning.

## 11. Common specification flaws

| Statement | Missing element | Clearer phrasing |
|---|---|---|
| "Files belong to uploader" | Uploaders may act on behalf and ownership can change | Separate uploader, creator, owner, and assignment rules |
| "Only owner may access" | Missing sharing, admin, and action models | Enumerate relationships, permissions, and deny conditions |
| "Random IDs are secure" | Others can learn IDs | Enforce object-level authorization across all usage paths |
| "Tenant in URL is enough" | Callers can swap URLs | Verify membership and bind resources to trusted tenant |
| "Changing owner revokes everything" | Shares, caches, links, and jobs may retain stale rights | Specify handling and validity bounds for each permission type |
| "Workers have storage access so they can read" | Confuses machine privilege with business rights | Bind requester, job, action, and resource |
| "Previews don't matter" | Can still leak content | Enforce policy across all artifacts and versions |
| "Deleted owner means anyone can use" | Orphaned resources become data leaks | Stay restricted and route through handover workflow |
| "Restoring raw metadata is right" | Can revive revoked permissions | Reconcile current permission state and authoritative sources |
| "Clean scan means anyone can download" | Content checks do not establish ownership | Keep content conditions and access conditions separate |

## 12. Applied exercise

You are designing a document repository for a company with multiple teams and multiple tenants. Users may switch teams or leave the organization. Write a requirement set covering:

1. Owner types and relationships to tenants, creators, uploaders, and managing groups.
2. Permission matrix for read, edit, share, transfer ownership, delete, and restore.
3. Rules for resource creation and uploading on someone else's behalf.
4. How child files, previews, versions, and exports are bound.
5. Ownership-transfer workflow, handling old permissions, pending jobs, and concurrent operations.
6. Behavior when owners are disabled, objects are orphaned, or restores lack permission evidence.
7. Test cases for cross-tenant access, multi-tenant users, competing transfers, and stale grants.
8. Traceability chain from risks to requirements, architecture, and evidence.

Self-check: **For every action, does the system know who is asking, which scope the resource truly belongs to, and where the current permission relationship originates?** If it knows only filename, uploader, or a hard-to-guess ID, ownership requirements are not yet specific enough.
