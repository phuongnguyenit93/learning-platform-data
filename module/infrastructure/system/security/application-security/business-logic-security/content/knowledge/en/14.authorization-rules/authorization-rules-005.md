# Object ownership authorization

An authenticated user is not automatically permitted to read or edit every object whose identifier they know. For many business workflows, permissions depend on the relationship between subject and object: who owns the record, who is currently assigned to handle it, which tenant owns the object, and what action is being requested.

For example, employee A may edit a purchase request they own while it is still a draft. If A changes the ID in the path to B's request, the server must block it. If A still targets their own request yet wants to self-approve it or modify already-approved content, ownership alone is also insufficient to allow it.

This lesson belongs to the **Authorization Rules** chapter of business logic security. The focus is using ownership as an authorization relationship backed by trusted sources, enforced across every access path, and preserved across concurrent updates, retries, or ownership transfers.

## 1. Ownership is a scoped relationship, not absolute authority

A relationship can be expressed as:

```text
Owns(subject, resource, tenant)
```

However, authorization decisions require adding the action and conditions:

```text
Allow(subject, action, resource, context) =

    subject is authenticated as required
    AND subject is active in the corresponding tenant
    AND resource belongs to the right scope
    AND ownership or granted permission matches the action
    AND state and business conditions permit
```

That the object belongs to the caller is only one condition in the decision. It does not permit bypassing independent approval, limits, price validity, locked states, or deduplication mechanisms.

### 1.1. Examples of owner permissions

For the purchase request in this lesson:

| Action | Is the owner allowed to perform it? |
|---|---|
| View request within permitted tenant | Yes, per read policy |
| Edit draft content | Yes, if holding baseline permission and valid data |
| Submit draft for review | Yes, if submission conditions are met |
| Self-approve own request | No, if violating separation of duties |
| Edit approved values while keeping old approval decision | No |
| Move request to another tenant | Not based solely on ownership |
| Transfer ownership | Only through a dedicated transfer action and rules |
| View documents not belonging to the request | Not simply because of owning another request |

This table describes an illustrative policy. Another system may permit a different action set, but it must be defined explicitly per action.

### 1.2. Do not confuse closely related relationships

| Field or relationship | Meaning |
|---|---|
| `createdBy` | Identity that actually created the record, for provenance and audit |
| `ownerSubjectId` | Subject owning the object under the current business model |
| `assignedTo` | Person or group currently assigned a task |
| `requestedFor` | Subject represented or benefiting from the request |
| `tenantId` | Organizational scope of the object |
| Tenant admin role | An organizational authority set, not automatically identical to ownership of each resource |

The creator and owner may match initially yet diverge later. If creating on behalf of someone else is supported, do not overwrite `createdBy` with the body-declared person and lose the true actor's identity.

Similarly, someone assigned to review does not necessarily become an owner able to alter the content under review.

## 2. Determining the owner from authoritative sources

To verify ownership, both sides of the comparison must be trustworthy:

```text
current subject from verified authentication context and authoritative identity mapping
    compared against
current ownership relationship from server-side data
```

Never take both values from the request and compare them against each other.

### 2.1. When creating an object

A self-service endpoint might accept business content:

```http
POST /purchase-requests
Content-Type: application/json

{
  "purpose": "Equipment for deployment team",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

The server sets tenant and owner based on identity, permissions, and policy. The client must never inject:

```json
{
  "ownerSubjectId": "person-B",
  "tenantId": "tenant-other",
  "createdBy": "director-01",
  "status": "APPROVED"
}
```

If the endpoint permits creating on someone's behalf or choosing an owning team, check dedicated permission for that capability and persist both the actual actor and the designated owner. Never reuse one generic update DTO that accidentally lets anyone swap the owner.

### 2.2. Identity must match the ownership model

An account, a person, and an organization can be distinct identifiers. The system must explicitly choose which subject type ownership attaches to.

For instance, if one person has two linked accounts, switching accounts does not necessarily create a different business subject. Conversely, sharing a display name or contact address does not prove two accounts belong to the same subject.

If team ownership is supported, model the subject type and corresponding ID:

```text
ownerType = PERSON or TEAM
ownerId   = identifier of the corresponding type
```

Permissions of a team member must be checked against their team role and action, never assuming every member may transfer or delete resources.

The Java code in this lesson illustrates only the direct individual ownership branch. Team or delegation branches require separate verified policies.

### 2.3. Session attributes do not replace object ownership

A session may hold tenants or roles granted at issuance time. It does not prove a specific object still belongs to the user.

Never accept `ownerId` from query parameters, hidden fields, or client-crafted claims as the source of truth. When ownership changes, decisions relying on stale data must be invalidated or re-evaluated per the system's consistency contract.

## 3. Blocking wrong-object access on every action

A classic bug:

```java
// Only proves authenticated, does not prove permission on the object.
requireAuthenticated();
return repository.findById(requestId);
```

User A can swap `requestId` to B's ID. Similar risks arise in updates, deletes, document downloads, report exports, and child endpoints.

Unpredictable IDs do not replace object-level authorization. The check path must verify the caller has permission on the exact object used in the action.

### 3.1. Tenant scope and owner must both match

In this lesson's direct model:

```text
resource.tenantId == authorizedTenant
AND resource.ownerSubjectId == authenticatedSubject
```

Comparing only owner can fail if subject IDs are not globally unique or one person operates across multiple organizations with different permissions. Comparing only tenant allows every tenant member to access one another's data.

A tenant selected in the UI must also be verified against the caller's current permissions. An `X-Tenant-Id` header does not grant membership in that tenant on its own.

### 3.2. Separating read, edit, and special permissions

A policy may allow:

- Owners to read and edit their own drafts.
- Approvers to read content under review and record decisions when validly assigned.
- Support staff to read a subset of data within granted scope.
- A dedicated role to execute ownership transfers per workflow.

Do not collapse them into one broad condition:

```java
// Overly broad if the admin branch ignores scope and action.
if (isOwner || isAdmin) {
    allowEverything();
}
```

Each allow branch needs explicit actions, scopes, and guards. If the system needs cross-object support or administrative access, that is a separate authoritative policy with appropriate auditing.

## 4. Constraining read queries and lists

For resources readable only by their owner, queries can constrain scope right at the source:

```sql
SELECT id,
       state,
       purpose,
       content_revision,
       row_version
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND owner_subject_id = :authenticated_subject_id
  AND id = :request_id;
```

Placeholders are bound parameters. Both tenant and subject values come from verified context, never arbitrary request claims.

If the query yields no row, the API may return a not-found response under an existence-hiding policy. Never run a global secondary query and return the real owner's name to the blocked caller.

### 4.1. Lists, search, and statistics

List endpoints need the same scope:

```sql
SELECT id, state, purpose
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND owner_subject_id = :authenticated_subject_id
ORDER BY id;
```

Pagination, status filters, and sorting must operate over the already-authorized set. Do not load a page of everyone's data and strip unreadable records afterward while leaking total counts, group statistics, or related fields.

If modes exist for “team requests”, “requests awaiting my approval”, and “my requests”, define each mode's policy explicitly. A user-modifiable `ownerId` parameter must never allow switching to view someone else's requests.

### 4.2. Never trade authorization for UI convenience

The UI may keep `canEdit` to guide users. The server must still check on command receipt because owner, state, or membership may have changed.

An API returning less metadata or a preview document can still leak content. Examine the actual data accessed, not only the main endpoint.

## 5. Protecting write operations with permissions, state, and transactions

When editing a draft, simultaneously confirm:

1. The caller is active and valid within the tenant.
2. The object currently belongs to the caller under the direct ownership branch.
3. The caller holds baseline permission for the action type.
4. The object is still a draft and version still matches.
5. Business inputs are valid and affect only allowed fields.
6. Checked permissions and data remain protected until written.

### 5.1. DTOs aligned with business intent

```java
record LineInput(String productId, int quantity) {}

record UpdateDraftCommand(
        String requestId,
        long expectedVersion,
        String purpose,
        List<LineInput> lines,
        String idempotencyKey) {}
```

The DTO contains no `ownerSubjectId`, `tenantId`, `createdBy`, `approvedBy`, or `status`. Editing content is not simultaneously transferring ownership, switching tenants, or approving.

If business logic allows choosing unit prices in a distinct transaction type, that value also requires corresponding permissions and rules. In this example, clients send only product, quantity, and purpose; prices and total components are computed by the server per authoritative rules.

### 5.2. Java example on the direct-owner branch

This is Java-syntax pseudocode showing execution order and component contracts. It excludes framework setup, repositories, or idempotency stores runnable standalone.

```java
DraftUpdated updateOwnDraft(
        UpdateDraftCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        memberships.requireActiveTenantAccess(actor);

        PurchaseRequest request = requests
                .findOwnedForUpdate(
                        actor.tenantId(),
                        actor.subjectId(),
                        command.requestId())
                .orElseThrow(ResourceNotFound::new);

        authorizer.requireActionCapability(
                actor, Action.UPDATE_OWN_PURCHASE_DRAFT);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "UPDATE_OWN_PURCHASE_DRAFT",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedDraftUpdated();
        }

        request.requireVersion(command.expectedVersion());
        request.requireState(RequestState.DRAFT);

        // Validate products, quantities, and build prices per server rules.
        DraftContent content = draftBuilder.fromServerRules(
                actor.tenantId(), command.purpose(), command.lines());

        long previousVersion = request.rowVersion();
        request.replaceDraftContent(content);
        request.advanceContentRevision();

        int changed = requests.saveOwnedDraftIfVersion(
                request, actor.subjectId(), previousVersion);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        requestLines.replaceForRequest(
                actor.tenantId(), request.id(), content.lines());

        audit.appendDraftUpdated(
                request.id(), actor.actorId(),
                request.contentRevision());

        outbox.appendPurchaseDraftChanged(
                request.id(), request.contentRevision());

        DraftUpdated result = DraftUpdated.from(request);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Required contracts:

- `actor` comes from trusted authentication and identity mapping. `actorId` identifies the real actor, while `subjectId` is the subject used in this model's ownership relationship.
- Pseudocode covers only the direct path. Creating an “act on behalf of” context requires delegation checks; never let clients pick `subjectId` arbitrarily.
- `findOwnedForUpdate` filters by tenant, owner, and ID before returning the object, holding appropriate locks until the transaction ends.
- `saveOwnedDraftIfVersion` updates conditionally by scope, owner, state, and version; all related edit paths must follow a consistent protocol.
- Writing root, line items, success audit, outbox, and idempotency outcome share the local transaction in this illustrative design.
- `transactions.required` returns results only after commit; validation or persistence failures must roll back corresponding changes.
- Pricing sources, policies, and memberships need clear freshness rules. Locking a single row does not lock an external catalog service or identity system.

The replay branch sits after current access checks yet before guards for a fresh edit. If ownership changed, the former owner must not receive sensitive results merely by knowing an idempotency key.

### 5.3. Conditional updates at write time

An update statement for the root record might look like:

```sql
UPDATE purchase_request
SET purpose = :validated_purpose,
    total_minor_units = :server_calculated_total,
    content_revision = content_revision + 1,
    row_version = row_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND owner_subject_id = :authenticated_subject_id
  AND state = 'DRAFT'
  AND row_version = :expected_row_version;
```

This statement never alters owner and never accepts self-declared totals as authoritative data.

- One row updated: write conditions matched; still awaiting transaction completion.
- Zero rows: conflict or conditions no longer hold; do not proceed to modify child tables as if succeeded.
- More than one row: broken identity assumption or query; roll back and investigate.

Never use a zero-row result to look up and disclose the new owner's name to someone who lost access. Error classification must match security policy and API semantics.

## 6. Child resources, nested paths, and attachments

A path containing the ID of an object owned by the caller is insufficient to allow access to any accompanying child ID.

Example:

```http
GET /purchase-requests/PR-A/attachments/ATT-B
```

A owns `PR-A`, yet `ATT-B` belongs to B's request. If the handler checks only `PR-A` and loads the attachment by global ID, A still retrieves B's document.

Both must be proven:

```text
caller has permission on parent
AND child genuinely belongs to that exact parent
AND child shares tenant or valid scope relationship
AND action on child is permitted by policy
```

An illustrative query:

```sql
SELECT a.id, a.storage_key, a.document_version
FROM purchase_attachment a
JOIN purchase_request p
  ON p.tenant_id = a.tenant_id
 AND p.id = a.request_id
WHERE p.tenant_id = :authorized_tenant_id
  AND p.owner_subject_id = :authenticated_subject_id
  AND p.id = :parent_id_from_path
  AND a.id = :attachment_id_from_path;
```

If child resources have separate policies, evaluate those too. Never treat parent existence as absolute authority.

### 6.1. Avoid inconsistent duplicate owner copies

If child tables copy the parent's owner, an ownership transfer might update the root table while missing attachments, comments, or caches.

Choose an authoritative source and a consistent maintenance strategy. Either derive permissions through the parent or maintain a distinct permission model synchronized explicitly; avoid endpoints randomly picking different owner columns.

Data relationships must also preserve tenant and parent integrity. A foreign key referencing an existing ID is insufficient to express all tenant constraints unless the schema is designed for it.

### 6.2. Download links and file storage

Check permissions before granting document downloads or generating access links. Never infer read permission because the user knows a filename or storage key.

If signed links are used, understand them as a capability under that mechanism's contract. Scope, validity duration, and revocability must be defined; changing owner in the database does not automatically invalidate every issued link.

Information in notifications and previews must follow the same data policy. Do not lock down the main endpoint while leaking content through thumbnails or public download URLs.

## 7. Ownership transfer is a separately controlled action

Permission to edit content does not mean permission to edit `ownerSubjectId`.

An ownership transfer command must verify:

| Condition | Question to answer |
|---|---|
| Transfer permission | Is the caller allowed to transfer this object? |
| State | Is the object in a stage where transfer is permitted? |
| Recipient | Does the new subject exist, remain active, and qualify within the tenant? |
| Scope | Is this an intra-tenant owner transfer or a different data migration workflow? |
| Acceptance | Does the recipient need to consent before taking responsibility? |
| Content and approvals | Does the transfer affect decisions, assignments, or independence rules? |
| Concurrency | Do version, current owner, and transfer proposal still match? |

If mutual acceptance is needed, create a transfer proposal and change owner only after valid recipient acceptance. While pending, define who retains which permissions and whether any operations are frozen.

Do not grant a proposed recipient full permissions merely because their name appears in an unaccepted transfer request. They should see only the minimum information required by policy.

### 7.1. Preserve provenance and prevent separation-of-duties bypasses

Ownership transfer must never erase or rewrite `createdBy`, content author, or decision history.

If person A creates a request, transfers ownership to B, and then returns to approve it themselves, policy must not forget that A performed the conflicting action. Separation-of-duties rules must consult the exact historical relationships they define.

Approvals or related permissions may require re-evaluation if ownership is a decision-influencing attribute. That requires an explicit workflow; never keep all prior decisions blindly.

### 7.2. Ownership transfer must update version appropriately

An owner change is an authorization-significant mutation. Every transfer path must coordinate with object edit paths, increment corresponding versions or permission epochs, and write audits.

Updating only a secondary directory table without notifying access paths that the relationship changed can allow the former owner to keep writing using stale data or caches.

## 8. Concurrent updates and stale authorization data

Consider an unprotected flow:

```text
T1: reads object, sees owner is A
T2: transfers owner from A to B, commits
T1: writes object by id alone
```

A's command may write after A has already lost ownership. A prior check is insufficient if conditions can change before use.

Control this via row locks inside transactions or conditional updates on owner and version, coordinated across every write path's protocol. In the Java example, both the locking query and the conditional update reinforce this constraint.

### 8.1. Scope of consistency guarantees

Locking a resource row does not automatically lock:

- Tenant memberships in another table or service.
- Owning team memberships.
- Authorization policies and delegation relationships.
- File stores, caches, or projections serving other queries.

If business requirements demand permission revocation take effect at a strict boundary, coordinate the relevant facts via related locks, policy versions, permission epochs, or matching verification strategies.

A local transaction does not automatically form a global transaction with an external identity system. Design must state the exact point where permissions are evaluated and how unverified data is handled.

### 8.2. Caching authorization decisions

Caching cuts cost, yet a stale `ALLOW` decision can continue granting access to a former owner.

Cache keys must capture sufficient relevant context, such as tenant, subject, resource, action, and versions of ownership, membership, policy, or delegation that the decision depends on.

Even so, adding `ownershipVersion` to a key solves nothing if the system still reads the old version from a stale cache. You need a way to obtain the current version or an expiration/refresh contract matching required consistency.

Asynchronous cache invalidation notices may lag. Do not treat them as immediate revocation guarantees unless the system has mechanisms backing that claim.

When caches or authorization sources fail, never fall back to permitting everyone in the tenant or treating the caller as owner. Denial, retry, and error reporting must follow an explicit contract.

### 8.3. Past creation rights vs current rights

Someone who created an object or previously edited it does not necessarily retain current permissions. Likewise, knowing an old command's idempotency key or requestId is not a new access grant.

Replay results must be protected like normal data. In the example, the caller must pass current ownership checks before receiving sensitive results from a prior edit.

Some workflows allow creators to keep historical view access after ownership transfer. If so, that is an explicit read policy with specific scope, not an implicit consequence of `createdBy`.

## 9. Batch operations, background tasks, and alternate access paths

Ownership must be enforced wherever actions run, including paths outside the main UI.

### 9.1. Multi-object operations

An endpoint accepting a list of IDs might mix objects belonging to A and B:

```json
{
  "requestIds": ["PR-A1", "PR-A2", "PR-B1"]
}
```

Never check only the first element and apply the result to the entire list.

Two contracts may be used:

| Contract | What must be guaranteed |
|---|---|
| All succeed or all fail | Every object is checked and written inside an appropriate consistency boundary; one invalid item leaves no partial updates |
| Per-item processing | Each item undergoes independent permission and rule checks; results never leak content of blocked objects |

With multiple locks, pick a deterministic locking order to reduce deadlocks. Tenant, owner, and state filters must still be applied in related queries.

A write statement using `id IN (...)` does not automatically carry over checks performed on a single different item.

### 9.2. Export jobs and reports

Report-generation jobs must reliably preserve requester identity, tenant, action, and granted scope. Never let a job run under a broad technical account and fetch all records matching user-supplied IDs.

Define whether permissions are evaluated at submission, execution, and result download. For reports governed by current ownership in this example, generating or downloading after an ownership transfer must re-evaluate per that policy.

A report snapshot generated before an ownership transfer is also protected data. Checking permissions on the source object while leaving report files public still leaks content.

### 9.3. Accepted tasks vs new commands

A validly accepted business command may continue executing asynchronously per workflow contract. Whether a subsequent ownership change blocks already-queued execution must be specified, never guessed from an owner flag.

If policy requires the caller to still hold permission at execution time, the consumer must check corresponding conditions before critical effects. If execution was authorized at a specific milestone, preserve that basis and scope, along with cancellation or revocation rules if applicable.

Re-reading a message must never mint extra permissions or duplicate effects solely because the worker holds a powerful technical account.

### 9.4. Proxies and acting-on-behalf services

An internal service may call on a user's behalf, yet the presence of a `userId` header does not prove delegation authority.

Verify the calling service, represented subject, action and resource scope, and validity conditions. Audits must distinguish the real actor from the business subject.

Never use the database connection account's identity as owner of every object, nor assign owner from a body field that forces checks to always match.

### 9.5. Verify the exact final object being used

If the path contains `PR-A` while the body or message points to `PR-B`, the handler must never check A and write B.

Controllers should construct commands from explicit contracts and detect conflicting identifiers. Persisting repositories must also apply the exact verified scope. This rule applies even across multiple layers or mappings between public codes and internal keys.

## 10. Responses and auditing

Responses should help authorized callers resolve issues while avoiding disclosure of others' objects.

| Situation | Possible behavior |
|---|---|
| Unauthenticated | Respond per authentication mechanism |
| Lacks permission on object | Deny or conceal existence per policy |
| Correct owner, disallowed state | Report unmet business condition to the level the caller may know |
| Stale version | Report conflict; reload and confirm current content |
| Owner already transferred | Do not proceed using stale relationship; return only permitted info |
| Ownership transfer succeeded | Reflect transfer result without implying recipient gains special privileges |

Do not tell a blocked caller “this request belongs to person B, finance team, worth X” just to explain an error. Error codes and response timing should also align consistently with disclosure policy.

Sensitive operations should have audits sufficient to identify tenant, object, action, actual actor, represented subject if any, version, and outcome.

For ownership transfers, record old owner, new owner, transferrer, basis, and effective timestamp within protected data scope. Preserve provenance and related decision history.

Success audits must align with transactions. Blocked attempts can be recorded via an appropriate observability path after rollback; never emit an edit-succeeded or transfer-succeeded event for a failed command.

Repeated ID changes, cross-tenant object access, or retries after losing access can signal investigation-worthy behavior. Evaluate alongside context and normal traffic rather than concluding from one isolated error.

## 11. Testing ownership privilege-bypass paths

### 11.1. Caller, object, and action matrix

| Scenario | What must be verified |
|---|---|
| A reads or edits A's draft in valid tenant | Permitted when action and business conditions hold |
| A swaps ID to B's request in same tenant | Blocked by object policy |
| A accesses object in another tenant despite same subject existing across orgs | Does not use current tenant's permissions for another scope |
| Client spoofs `ownerSubjectId` on create or edit | Cannot alter owner outside authoritative command |
| Has read permission but lacks edit permission | No write allowed merely because object was loaded |
| Correct owner, request already approved | Cannot edit content violating state rules |
| Correct owner, self-approves own request | Separation of duties still blocks |
| Support permission allows reading subset of data | Does not expand to editing or viewing all resources |
| Parent belongs to A, attachment belongs to B | Cannot fetch child not belonging to checked parent |
| Path and body use two different requestIds | Never checks one object and updates another |
| List contains objects of multiple owners | Pagination, total counts, and results stay within permitted scope |
| Batch mixes IDs of A and B | Follows all-or-nothing or per-item contract without unauthorized writes |
| Ownership transfers from A to B | A loses permissions per policy; B receives transferred rights |
| A is former creator after ownership transfer | Does not imply current write permission |
| Grant or delegation expired | No longer permitted via delegation path |
| Same resource cache key, different callers | Never serves A's allow decision to B |
| Export job runs after owner change | Enforces published authorization milestone |
| Replay old command after losing access | Does not leak sensitive result solely via idempotency key |

Test both existing IDs and nonexistent IDs per response policy. Never test with only a single valid user and a single object.

### 11.2. Synchronized concurrency testing

Valuable integration cases:

1. **Edit vs. ownership transfer:** if transfer takes effect per protocol before write, a command relying on the old owner must not write successfully.
2. **Two concurrent transfer proposals:** never produce two current owners or conflicting accepted outcomes.
3. **Edit vs. submit for approval:** never allow content to silently change after locking into the review cycle.
4. **Ownership transfer simultaneous with replay retrieval:** response must comply with current access policy and defined consistency boundaries.
5. **Team or tenant membership revocation:** verify actual guarantees published by the authorization mechanism rather than assuming resource locks protect all sources.
6. **Delayed cache invalidation:** former owner must never retain access past the system's accepted staleness bound.

Use synchronization barriers to create genuine races. Sequential tests running two commands back-to-back do not prove protection against changes between check and use.

Locking and transaction tests need a database matching deployment characteristics. Mock repositories usually verify only conditional branches, not consistency under contention.

### 11.3. Verifying the absence of mutations

After a rejected edit command:

```text
content and total remain unchanged by failed command
owner, tenant, and createdBy are untouched
state, rowVersion, and contentRevision do not partially advance
line items or child documents are not replaced
no edit-succeeded audit exists
no outbox or business effect from the blocked command
no out-of-scope data returned in error details
```

If an error occurs between updating the root and updating line items, the transaction must roll back related changes. An HTTP error response is insufficient if data was actually persisted.

For ownership transfer, check secondary data, document permissions, caches, and related links per model. Do not verify only that the owner column on the main table changed.

### 11.4. Building test fixtures distinguishing relationships

Include cases where:

- Creator is still the owner.
- Creator transferred ownership to someone else.
- Assigned reviewer is not the owner.
- Two users in the same tenant own different objects.
- One person operates across multiple tenants with different permissions.
- Owning team has read-only members and managing members.
- Caller arrives via a narrowly scoped acting-on-behalf service.

If all test fixtures have `createdBy == ownerSubjectId == assignedTo`, a bug confusing those relationships easily slips past the test suite.

## 12. Applied exercise

Design authorization for purchase requests, allowing owners to edit drafts, assigned reviewers to read content, and a separate role to transfer ownership within the same tenant.

1. Build an action table per relationship: owner, creator, reviewer, team manager, and support staff.
2. Identify authoritative sources for tenant, subject, owner, and membership.
3. Design a draft-edit DTO preventing arbitrary updates to owner, tenant, or state.
4. Write query predicates for reading one request, listing requests, and downloading attachments.
5. Choose a mechanism protecting against owner changes between read and write.
6. Describe the ownership transfer workflow, recipient permissions while pending, and how creator history is preserved.
7. Define how caches, export jobs, and replays handle permission changes.
8. Write one attack test swapping a child resource ID and one test racing ownership transfer against content updates.

A correct design must explain why this subject may perform this action on this object at the defined check point. Ownership relationships must come from trusted data and be enforced alongside tenant scope, state, other permissions, and consistency mechanisms across all access paths.
