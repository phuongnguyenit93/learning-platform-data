# Resource ownership

## 1. Resource ownership in authorization requirements

**Resource ownership** is the relationship between a resource and the subject identified by the system as owner under the product's policy. This relationship is often a key input to authorization decisions: who may read, edit, share, transfer, or delete a specific resource.

For example, a document app may allow users to read documents they own while forbidding reading others' private documents. Meanwhile, an enterprise system might treat the organization as the resource owner and an employee only as the assignee. Thus, “owner” must be defined in the business domain before becoming a database field or permission check condition.

In this lesson, ownership is a relationship serving the application's access policy. It does not by itself establish legal ownership over data. The design goal is specifying accurately which relationships the system recognizes and which actions those relationships permit.

A requirement such as “users may access only their own data” is insufficient to implement. Answer:

- Which field or relationship defines “their own”?
- Are creator, assignee, and owner the same person?
- May the owner do everything, or only a subset of actions?
- Is the ownership relationship bounded by tenant, resource state, or business conditions?
- Who may establish, modify, and revoke that relationship?
- How soon must ownership changes take effect across APIs, caches, and exported files?

In security requirements design, these answers must become verifiable commitments linked to risks, architectural components, and test criteria.

## 2. Distinguishing owner from similar relationships

| Relationship | Meaning | Why it does not automatically replace ownership |
| --- | --- | --- |
| Creator — `created_by` | Subject that initially created the resource. | After transfer, the creator may no longer hold ownership permissions. |
| Last updater — `updated_by` | Subject performing the most recent change. | Someone shared edit permission does not become owner just by editing content. |
| Assignee — `assignee` | Person assigned to handle the work. | May only be permitted to perform specific workflow steps. |
| Grantee — `grantee` | Subject granted one or more permissions. | Read or edit permission does not automatically include transferring or granting further access. |
| Containing tenant | Organizational or customer boundary in a shared system. | A data boundary; does not prove all users in the tenant have equal permissions. |
| Administrator | Subject holding a specific set of admin permissions. | Account management or transfer authority does not necessarily include reading content. |
| Storing or processing service | Technical component capable of accessing data. | Technical capability does not make a service the business owner. |

A system can combine these relationships, yet must name and specify them separately. If `created_by` is kept immutable for auditing, never overwrite that field during ownership transfer just to reuse an old query.

### 2.1. Common ownership patterns

- **Individual ownership:** a resource has one owning account per policy, such as a private document draft.
- **Group ownership:** a resource is attached to a group; each person's permissions depend on group membership and role.
- **Organizational ownership:** a resource belongs to a tenant or organization; individuals may be managers or assignees.
- **Co-ownership:** multiple subjects share ownership relationships, requiring rules for adding, removing, and handling the last remaining owner.

Do not assume every type can share the same `resource.ownerId == currentUser.id` check. For group resources, the fact that someone created or administers the group does not suffice to infer all permissions on its resources unless policy states so.

## 3. Running scenario and threat model

Suppose a document portal serves multiple organizations. Each organization is a tenant. A private document has exactly one recorded individual owner, may have users granted shared permissions, and has accompanying content revisions.

Illustrative policy:

1. Users exercise personal permissions only while their account and tenant membership remain active.
2. Owners can read, edit, share, and propose transferring the document within the same tenant, depending on document state.
3. Users granted edit permission cannot transfer, delete, or re-share without dedicated permission.
4. Archived/locked documents cannot be edited or deleted merely because the caller is the owner.
5. Admins hold permission to restore management via transfer under a separate workflow, without automatically reading content.

These are design assumptions for the lesson. Time thresholds in later sections are also examples needing adjustment to real risks and system capabilities, not mandatory universal values.

### 3.1. Scenarios to turn into requirements

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-O01 | User alters ID in URL to open someone else's document. | Content leak or unauthorized operation on the resource. |
| R-O02 | Client sends another account's `owner_user_id` on create or edit. | Spoofing ownership or unauthorized transfer. |
| R-O03 | Role in tenant A is used with a tenant B resource. | Crossing organizational boundaries. |
| R-O04 | Detail read API is checked, yet search, files, or export jobs omit checks. | Resource leaked via another access path. |
| R-O05 | After transfer, old owner retains access via cache, shares, or download URLs. | Ownership changed yet access capability did not change as committed. |
| R-O06 | Two transfer or update requests execute concurrently. | Wrong transfer, lost updates, or ownership rule violation. |
| R-O07 | Owner leaves organization or account is disabled. | Unmanaged resources or stale permissions still used. |
| R-O08 | Admin uses recovery path to bypass data policies. | Privilege expansion lacking approvals and evidence. |

Hiding buttons, using hard-to-guess UUIDs, or obfuscating paths may support other goals, yet does not prove the caller holds permission on the resource. R-O01 must be mitigated by relationship and policy checks at the enforcement point.

## 4. Representing ownership with authoritative data

### 4.1. Illustrative data model

```text
Document
  id
  tenant_id
  owner_user_id
  created_by_user_id
  state
  version
  ownership_version

Membership
  tenant_id
  user_id
  status

DocumentGrant
  tenant_id
  document_id
  grantee_user_id
  permission

OwnershipTransfer
  id
  tenant_id
  document_id
  source_owner_id
  target_owner_id
  expected_ownership_version
  status
  expires_at
```

`owner_user_id` is the current owner under individual policy. `created_by_user_id` preserves creator history. `version` detects content or state changes per design; `ownership_version` identifies decisions or transfer proposals based on old ownership relations.

This model serves single individual ownership. If group ownership or co-ownership is allowed, use an appropriate relationship model, valid subject types, and corresponding invariants; avoid polymorphic ID strings without distinguishing accounts from groups.

### 4.2. Data invariants to state clearly

For the illustrative scenario, requirements may specify:

- Every document has exactly one recorded owner value; lacking an active owner must go through a defined handling state.
- The new owner must be an account eligible to receive ownership and hold active membership in the same tenant at transfer commit time.
- Share records, versions, and child files must bind to the exact document and tenant, never cross-referencing tenants outside a dedicated workflow.
- Ownership changes only through authorized operations, never via ordinary content-editing APIs.
- Creator fields and transfer history are never rewritten to obscure resource provenance.

Databases can help via foreign keys, unique constraints, and suitable transactions. For instance, composite references on `(tenant_id, document_id)` prevent a share record from accidentally linking to another tenant's document. Yet referential constraints alone do not prove the caller had permission to create that share.

Membership can change after resource creation. Therefore, a foreign key to a user does not ensure the owner is currently permitted access. Read policies and rules for handling resources when members depart must be enforced separately.

## 5. Establishing ownership at resource creation

### 5.1. Ownership is not self-asserted by the client

For individual document creation flows, the server must derive owner from the authenticated principal and verify creation permission in the chosen tenant. Principal is the subject representation accepted by the system after verifying evidence; a self-sent `userId` field in JSON carries no equivalent value.

Example requirement:

> When a user creates an individual document, the backend must assign `owner_user_id` from the principal and assign tenant from the verified scope. Ordinary creation APIs must reject permission-managing fields like `owner_user_id` and `tenant_id` in the body if the API protocol does not allow clients to set them. Clients must not alter ownership by supplying extra attributes.

The tenant may appear in the path or a scope-selection field, yet the server must still check membership and creation permission. A client selecting a tenant is a request to use that scope, not evidence of permissions inside it.

### 5.2. Creating on behalf of others is a separate action

Some products require creating documents on behalf of another employee. In that case, do not leave the owner field freely open in the personal API. Specify a distinct action, such as `document.create_on_behalf`, with conditions:

1. Acting subject has create-on-behalf permission within the corresponding tenant and document type.
2. Recipient account is a valid target currently belonging to the same tenant per policy.
3. Actual creator and owner are recorded separately.
4. Broad permissions of the service or admin are not copied onto the recipient.
5. An audit event logs the creation on behalf, without writing full sensitive contents to logs.

Data imports, restorations, and background tasks must also define sources of ownership relationships. Do not assign all imported data to a service account assuming it will be fixed later.

## 6. Using ownership in authorization decisions

### 6.1. Being owner still requires satisfying other conditions

A simple decision model for documents can be:

```text
Permit action when:
  principal is valid and account is still active
  AND within verified tenant scope
  AND resource belongs to the exact tenant
  AND resource state permits the action
  AND at least one matching permission relationship exists:
      owner is permitted to perform that action
      OR shared exact permission
      OR specific administrative permission allowed by policy
```

Tenant and state conditions must not accidentally be placed inside a branch an admin role can bypass. Genuine exceptions, if any, must be explicit rules with defined scope and evidence.

For example, the owner of a locked document can still read but not edit. Someone shared edit permission can edit content without changing owners. An admin restoring an assignee does not necessarily have permission to download the original file.

### 6.2. Pseudocode for document read API

```text
principal = authentication.requireValidPrincipal(request.credentials)
tenant = membership.requireActiveMembership(principal, request.tenantId)

document = documents.findWithinTenant(request.documentId, tenant.id)
if document is absent:
    return responseAccordingToDisclosurePolicy()

decision = policy.evaluate(
    subject = principal,
    action = "document.read",
    resource = document,
    context = trustedContext(tenant)
)

if decision is not PERMIT:
    return responseAccordingToDisclosurePolicy()

return permittedDocumentView(principal, document)
```

In this scenario, policy evaluates owner relationship, valid shares, and state. Decisions never rely on `owner_user_id` sent in the request. Tenant filtering protects organizational scope but does not replace per-document permissions inside that organization.

For editing or deleting, checks must bind to the version of state being mutated. For instance, a conditional update may require ID, tenant, owner, and expected version all to match. If no record matches, never retry with an ID-only update to “fix the error.”

### 6.3. Ownership of child resources

Versions, comments, attachments, and exports may be governed by the parent document's permissions or carry dedicated policies. Choose the model explicitly for each type.

If attachments inherit permissions from the document, the backend must verify both the attachment–document link and permissions on the document. An owner of document A must not supply an `attachmentId` belonging to B under A's path to download the file. If storing a duplicate `owner_id` on files, maintain consistency during ownership transfer; deriving from parent reduces duplicate data yet still demands checking actual relationships.

## 7. Ownership transfer is a security workflow

### 7.1. Specify exactly what gets transferred

Changing `owner_user_id` alone does not fully describe the impact. Transfer requirements must lock down:

- Old owner's post-transfer rights: completely revoked or retaining a specific share permission?
- Existing shares: preserved, revoked, or requiring re-approval by the new owner?
- Existing versions, files, download links, and exports: do they follow the document?
- Can locked, pending-approval, or in-progress resources be transferred?
- Must the new owner accept, and can they decline?
- When proposals expire or transfers fail, how is old state preserved?

In the illustrative scenario, transfers occur only within the same tenant, the new owner must accept, and proposals expire after 24 hours. Upon completion, the system cancels existing direct shares and invalidates issued download links per published bounds; the new owner re-establishes shares if needed. The old owner does not automatically become a shared recipient. These are policy choices for the example, not mandatory rules for every product.

### 7.2. Proposal state differs from ownership state

```text
No proposal
    -> Current owner sends proposal to eligible recipient
    -> PENDING: document still belongs to current owner
       -> Recipient declines: REJECTED, no owner change
       -> Owner cancels: CANCELLED, no owner change
       -> Past 24 hours: EXPIRED, no owner change
       -> Recipient accepts and qualifies: COMPLETED, owner changes
```

An unaccepted proposal grants the recipient no permission to read content. Information shown for acceptance must be bounded per policy; never use the invitation mechanism itself to expose entire private documents.

At completion, the backend must re-check current owner, `ownership_version`, document state, and recipient eligibility. Do not rely only on conditions having held when the proposal was created. If current owner changed or the recipient left the tenant, the old proposal must not execute.

### 7.3. Atomicity and concurrency requirements

Specifications must ensure there is no state where ownership changed yet permissions needing revocation remain un-updated transactionally, or where two proposals complete based on one stale version.

Example requirement:

> Every transfer completion must match `expected_ownership_version` against the current version. Changing owner, incrementing version, updating permissions in the same transactional store, and writing durable events must commit consistently. If conditions no longer hold, the operation must fail or require a new proposal; never overwrite an earlier completed transfer.

Implementations may use transactions, locks, or suitable version checks. If permissions or membership live in another system, specify the coordination protocol and completion point; calling services sequentially does not create atomicity.

Outbound events can use a transactional outbox with controlled redelivery. User notifications do not replace permission updates, and sending a notification successfully is not proof the transfer committed.

### 7.4. Validity of old permissions and granted access

In this example, write requests starting after commit must check against the current owner at update time. Cached read paths are permitted at most 30 seconds revocation latency after commit. Handling of in-flight requests must be stated separately rather than inferring from new-request rules that every in-flight byte stops immediately.

The 30-second mark must cover in-scope enforcement points: read APIs, search, file download checks, and jobs not yet reading data. Unexpired tokens or cached entries must not extend the old owner's permissions beyond this limit.

If direct download URLs lack revocation checks, remaining URL lifetime could exceed the commitment. In that case, design checking gateways, revocation mechanisms, or short issuance lifetimes; never just remove the download button. Content the old owner validly downloaded before transfer generally cannot be clawed back by changing server ownership. That limitation must appear in threat models and requirement scopes.

## 8. Covering all access paths and lifecycle changes

### 8.1. Lists, searches, and bulk operations

A good check on `GET /documents/{id}` does not protect search, counters, recent suggestions, or file downloads. Returned resource sets must be scoped by principal, tenant, and appropriate permission relationships before pagination and computing client-visible totals.

For example, “my documents” filters by current owner; “shared with me” filters by active share grants. Never use `created_by` for both. After transfer, a document may still list the old owner as creator while no longer appearing in documents they own.

Bulk operations must check each object and specify all-or-nothing vs. partial results. If choosing all-or-nothing, one unauthorized ID must prevent all requested side effects per contract. If choosing partial, error responses must disclose no unauthorized information. Never check the first object and permit the whole set merely because IDs share a format.

### 8.2. Background tasks and caches

Document export jobs must preserve represented subject, tenant, action, and resource scope. A worker's strong identity does not replace the requester's permissions. Jobs must re-check before fetching data per freshness and revocation policies; enqueuing while still owner does not grant endless permissions.

Decision caches must distinguish at least dimensions that alter outcomes: principal, tenant, resource, action, and policy or relationship version. However, putting `ownership_version` in the key does not tell the cache a new version appeared. Lookup, invalidation, or expiration mechanisms capable of meeting actual revocation limits are needed.

When the relationship source is unavailable and cached entries fall outside permitted usage conditions, the system must not default to allow merely because the caller was once owner. Failure behavior and stale-data usage bounds must be specified by action risk level.

### 8.3. Owner disabled or leaves tenant

If an owner's account is suspended, historical relationships may be preserved for investigation and recovery. That does not mean the account continues exercising personal permissions. Access decisions must enforce active account and active membership conditions.

Resources lacking an active owner need a handling workflow, such as marking for reassignment and placing into an admin queue. Never auto-assign to the first accessor, erase old owner history, or automatically turn all documents public.

In the illustrative scenario, forced transfer due to owner departure uses a dedicated `document.reassign_orphaned` permission with justification and approval from another authorized person. The executor must not self-approve their operation. This permission allows only the transfer workflow within assigned scope; it does not automatically grant content read access. Recipient and consistency conditions still require verification.

### 8.4. Deletion, restoration, and tenant changes

When restoring resources, the system must re-determine valid owner and sharing policies. Do not automatically restore all old permissions or links if current policy forbids them. Backup data carries relationships from backup time, which may no longer fit current members and permissions.

Changing owner within the same tenant differs from moving resources to another tenant. Changing tenants can impact recipients, shares, child files, data labels, encryption keys, and operational duties. If unsupported, reject clearly; never allow altering `tenant_id` via ownership transfer. If supported, create a dedicated migration workflow with separate requirements and evidence.

## 9. Risk-linked requirements set

| Requirement ID | Mandatory behavior | Risks | Enforcement point or technical owner | Representative evidence |
| --- | --- | --- | --- | --- |
| OWN-01 | Personal creation API assigns owner from verified principal and tenant scope; rejects client-set ownership fields. | R-O02, R-O03 | Document creation backend. | Adding or editing owner and tenant produces no unauthorized relations. |
| OWN-02 | Every read, edit, delete, and share path evaluates ownership alongside action, tenant, and state. | R-O01, R-O03 | Business enforcement and query layers. | Valid but unauthorized principal denied on exact tested resource. |
| OWN-03 | Content edit APIs cannot change owner, creator, or tenant; ownership changes use a separate flow. | R-O02 | Update API and data mapper. | Payload injecting permission attributes leaves protected fields untouched. |
| OWN-04 | Transfer re-checks owner, recipient, state, and version; commits changes with related permissions and durable events per design. | R-O05, R-O06 | Transfer service and data store. | Two proposals on same version cannot both complete; mid-flight failures leave no half-done state. |
| OWN-05 | After transfer, old owner holds no rights from old ownership; managed read paths lose validity within 30s per agreed scope. | R-O05 | APIs, caches, search, and file download. | Test with old session across nodes and channels past revocation window. |
| OWN-06 | Child resources are verified against exact parent and tenant; inherited permissions obey current owner. | R-O01, R-O04 | File, version, and storage APIs. | Pairing permitted parent ID with unauthorized child ID is still denied. |
| OWN-07 | Search, lists, exports, and jobs apply identical permission scope per policy; returned counts disclose no unauthorized resources. | R-O04, R-O05 | Queries, indexes, and workers. | Test mixed owners and tenants, including revoking permissions before job runs. |
| OWN-08 | Owner leaving tenant stops using personal rights; orphaned resources have a controlled reassignment flow. | R-O07, R-O08 | Membership management and recovery workflow. | Old account loses access; unauthorized actors cannot claim resources. |
| OWN-09 | Ownership change events record actor, old owner, new owner, tenant, version, and outcome, without secrets or document contents. | R-O05, R-O08 | Audit producer and log store. | Reconcile final state with events and verify evidence read permissions. |

Requirement IDs must tie to test cases and implementing components. For example, OWN-05 cannot be assigned solely to the API team if direct file downloads are run by another team that keeps accepting old URLs past 30 seconds.

## 10. Full specification example for owner edit permission

### OWN-EDIT-01 — Editing personal documents per current ownership

**Goal:** prevent logged-in users from editing out-of-scope documents or using transferred ownership.

**Scope:** personal document content edit API in the illustrative portal. Shared editors follow separate permission rules; cases below assume no extra sharing or admin rights.

**Mandatory conditions:**

1. Principal is valid, account is active, and is an active member of the requested tenant.
2. Document belongs to that tenant and principal matches current owner per authoritative data source.
3. Document state permits editing; data version remains valid at update time.
4. Payload includes only permitted content fields. Ownership, creator, and tenant fields cannot be updated through this path.
5. Checks and writes must prevent a request using stale ownership from updating after a transfer commits. On version conflict, the operation fails or is re-evaluated against new state; never drop protective conditions to retry.

**Behavior on denial:** change no content, change no permission relations, create no exports, and emit no success business events. Response follows resource disclosure policy; never return another owner's document content to explain errors.

**Acceptance criteria:**

| Case | Setup and operation | Expected outcome |
| --- | --- | --- |
| Valid owner | Right tenant, current owner, draft document, matching version. | Content updates once as requested; ownership unchanged. |
| Other user same tenant | Valid account without ownership or extra rights. | Denied; data and external effects unchanged. |
| Change owner in payload | Valid owner sends extra new owner or different tenant. | Reject payload per API contract; no transfer and no partial edit. |
| Cross-tenant document | Caller selects tenant A yet sends document ID from B. | Cannot edit or receive B's content. |
| Locked document | Principal is owner yet document state forbids edits. | Denied by state; ownership is not an exception. |
| Old owner post-transfer | Use old owner's still-valid session for new edit request. | Cannot edit using old ownership rights. |
| Concurrent conflict | Edit and transfer run together on old version. | Transactions serialize consistently; ineligible request fails or re-checks. |
| Suspended member | Still recorded as owner yet account or membership inactive. | Cannot edit based solely on ownership relation. |
| Permission source failure | Cannot verify needed state from source or usable cache. | Does not auto-allow; data preserved. |

**Acceptance evidence:** API test results, concurrency test results, before–after data store states, and related audit events. For denials, verify absence of side effects, not just HTTP codes.

**Responsibilities:** documents team owns end-to-end requirements; data team supports constraints and transactions; QA provides evidence; operations monitors version conflicts and revocation errors.

## 11. Verifying and maintaining ownership across the lifecycle

### 11.1. Designing controlled test data

Datasets should have at least two users in the same tenant, one cross-tenant user, a read-shared user, an edit-shared user, and an admin with transfer authority yet no content read rights. Each user holds own resources, child files, and some locked resources.

These cases verify the distinction between valid identity and right permission relationships. Using bad tokens for every case tests only authentication; it fails to prove ownership controls. Allowed cases are also needed to catch false conclusions when the system rejects everything.

When testing transfers, create data specifically for pending, rejected, expired, cancelled, and completed proposals. Test transferring again then replaying old proposals; test disabling recipients before acceptance; test two simultaneous completion calls. Reconcile results across permissions, versions, shares, and related files.

### 11.2. Measuring revocation instead of just reloading UI

Measurement starts when the transfer transaction commits. Call in-scope APIs, search queries, and download paths using the old owner's old session. After 30 seconds, no managed read path may continue allowing access based solely on old ownership. New write requests obey current-owner conditions at update time as specified.

Measure across multiple cached nodes and queued jobs, not merely one browser after logging out. If an export or link falls outside chosen revocation capabilities, disclose the limit and adjust design or commitments rather than masking it with main API test results.

### 11.3. Auditing and recovery

Ownership change events must distinguish actor, previous owner, and new owner. For forced transfers, store approval reference and justification per policy. Correlation IDs and versions help link proposals, commits, revocations, and notifications.

Do not log session tokens, authentication secrets, or document contents. Permission to read and delete evidence must be separated from transfer permissions; someone changing owners cannot automatically erase traces of that operation.

An illustrative traceability chain:

```text
R-O05: Old owner continues downloading files post-transfer
    -> OWN-05: Revoke managed read paths within at most 30 seconds
    -> Cache invalidation + file checks + bounded download links
    -> Test with old sessions and links across nodes
    -> Monitor revocation latency and designate responders on breach
```

When restoring from backups, reconcile ownership, membership, shares, and revocation versions per recovery plan. Do not assume stale ownership data automatically becomes current access policy. When adding APIs, changing ownership models, or offloading work to jobs, update requirements, enforcement points, and evidence accordingly.

## 12. Applied exercise

A team describes a feature: “Creators get full control over documents; `ownerId` can be changed via the update API; child documents share the same permissions; if an account is deleted, admins handle it.”

Turn this description into a verifiable requirements set:

1. Separate creator, current owner, shared grantees, and admin rights.
2. Choose individual, group, or organizational ownership model; define tenant boundaries and invariants.
3. Write requirements for creating, editing, sharing, transferring, departing the org, and restoring.
4. Lock down old owner rights, fate of shares, and issued download paths post-transfer.
5. Define measurable revocation limits and concurrency scenarios to verify.
6. Write test cases swapping resource IDs, injecting owner in payload, mismatching parent–child IDs, and using old sessions after transfer.

Partial example answer: personal creation API derives owner from principal, while `created_by` retains original creator. Content edit API does not accept owner-changing fields. Transfer is a separate action verifying current owner, same-tenant recipient, and relationship version; state changes only when the workflow completes. Old owners retain no automatic permissions, and all managed read paths meet the committed revocation limit.

A sufficiently clear ownership requirement states who holds which relationship to the resource, which actions that relationship permits, who may change the relationship, and how to prove old permissions expire within the defined scope. When linked to risks and tests, ownership becomes an enforceable and verifiable security control.
