# Resource Owner

## 1. Who Is the Resource Owner in an IAM System?

A **resource owner** is a subject for whom the system establishes an ownership relationship over a specific resource. In relationship-based access control, or ReBAC, this relationship is an input for deciding which actions the subject is permitted to perform on that resource.

For example, Lan is the owner of document `DOC-105`. Policy may allow Lan to edit content, manage sharing, and transfer ownership of the document. That does not make Lan the owner of `DOC-106`, nor does it grant Lan administrative permissions across the entire system.

The relationship can be described with a triple:

```text
(subject = user:lan, relation = owner, object = document:DOC-105)
```

The relation name expresses only the meaning defined by the application. The word `owner` itself does not carry a universal list of permissions. One product may allow an owner to delete a resource; another requires approval or forbids deletion while the resource is held for auditing.

In an IAM platform, ownership must be managed alongside identity, organizational relationships, account lifecycle, and access permissions. The complete question is not only “who is listed as the owner?”, but also “is that identity still valid, is the relationship still in effect, and does policy allow the requested action?”.

After this lesson, learners can:

- Distinguish an owner from a resource creator, an administrator, and a shared user.
- Model the ownership relationship together with permissions derived from it.
- Protect create, update, and transfer-owner operations against spoofing or cross-tenant scope violations.
- Explain why removing an owner relationship does not necessarily remove every access path.
- Design handling for when an owner leaves the organization, a resource changes scope, or permission data is out of sync.

## 2. Distinguishing Concepts Often Loosely Called Owner

### 2.1. The Resource Creator Is Not Necessarily the Current Owner

Suppose Nam creates a document and then transfers ownership to Lan:

```text
createdBy = user:nam
owner = user:lan
```

`createdBy` records who performed the creation event. `owner` represents the current ownership relationship under the application's model. After handover, using a condition like `createdBy == currentUser` to allow document management can retain permissions that Nam should have lost.

A data-import service might also create documents on behalf of HR. In that case, the workload identity performing the operation is the technical actor; the business owner may be another person or group. These fields must be kept separate instead of assuming the record-creating actor is always the long-term owner.

| Concept | Meaning | Does It Prove Current Ownership on Its Own? |
| --- | --- | --- |
| Creator | Subject that created the resource | No; ownership may have been transferred |
| Resource owner | Subject assigned the current ownership relationship | Meaningful according to policy and relationship validity |
| Editor or viewer | Subject granted a set of usage permissions | No; editing or reading does not automatically permit changing owner |
| Tenant administrator | Administrator within an organizational scope | Not automatically the owner of individual resources |
| Billing payer | Subject responsible for charges | Does not automatically have permission to read or manage data |
| Data steward | Person responsible for data governance in business operations | Has technical permissions only if policy maps that responsibility |

Ownership in an authorization model also does not automatically establish legal ownership of the content. A database column name does not replace business rules, contracts, or applicable law.

### 2.2. Resource Owner in OAuth Has Its Own Terminology Scope

In OAuth 2.0, the resource owner is defined as the entity capable of granting access to a protected resource; when that entity is a person, it is referred to as an end-user. This is a role of the authorization protocol. See [RFC 6749, Section 1.1](https://www.rfc-editor.org/rfc/rfc6749#section-1.1).

An application may map that role to its data owner, but one should not infer that every OAuth `resource owner` corresponds to the `owner_id` column of every business record. Tokens and authorization scopes still must be checked against the resource server's policy for the specific resource.

Similarly, an operating system account owning a file does not turn that account into the owner of application objects stored inside the file. Different control layers have different models and boundaries.

## 3. Modeling Ownership as Relationships and Permissions

### 3.1. Direct Relationships and Derived Permissions

A document management application might store three kinds of relationships:

```text
(user:lan, owner,  document:DOC-105)
(user:nam, editor, document:DOC-105)
(user:mai, viewer, document:DOC-105)
```

The application defines permissions as follows:

```text
can_read(user, document)
    = owner(user, document)
      OR editor(user, document)
      OR viewer(user, document)

can_edit_content(user, document)
    = owner(user, document)
      OR editor(user, document)

can_manage_sharing(user, document)
    = owner(user, document)

can_transfer_ownership(user, document)
    = owner(user, document)
```

This is illustrative notation, not required syntax of a specific ReBAC engine. Conditions on account state, tenant, and resource lifecycle will be combined in the full policy layer.

Separating relationships from permissions lets endpoints ask the right business question. A content-editing endpoint should check `can_edit_content` instead of scattering “must be owner” checks everywhere. Later, if the product allows a specialist group to edit, the policy can be expanded while keeping the action's permission name.

[OpenFGA's documentation on roles and permissions](https://openfga.dev/docs/modeling/roles-and-permissions) illustrates assigning direct relationships and deriving permissions from them. This is a useful way to organize a model; the examples in this lesson do not require using a specific SDK or product.

### 3.2. Owner Is Not a Global Role

If the system only stores a role `OWNER` on Lan's account, the question “owner of which resource?” remains unanswered. A person can simultaneously be:

- Owner of document A.
- Editor of document B.
- Viewer of document C.
- Unrelated to document D.

The relationship must be tied to the resource identifier. If administrative permissions apply at the workspace or tenant level, that scope and the permission-derivation path down to resources must be modeled explicitly.

A simple relationship structure can be represented as follows:

```mermaid
flowchart LR
    L[Lan] -->|owner| A[Document A]
    L -->|editor| B[Document B]
    N[Nam] -->|viewer| A
    O[Enterprise A] -->|management scope| A
    O -->|management scope| B
```

Lan owning document A does not create a relationship edge from Lan to every document belonging to enterprise A.

### 3.3. Single or Multiple Owners Is an Application Choice

A relationship model can usually represent multiple `owner` edges for the same resource. If business rules require exactly one owner, that constraint must be enforced in the write workflow and appropriate data store; do not assume the engine automatically treats the word `owner` as unique.

One of the following conventions can be chosen:

| Convention | Problem to Solve |
| --- | --- |
| Exactly one person is owner | Atomic transfer, owner offboarding, recovery upon account loss |
| Multiple co-owners | Who can add or remove another owner, and can the last owner be removed |
| A group or organization is owner | Which members are allowed to act on behalf of the group for each action |
| No individual owner | Permissions are derived from organization, project, or other business roles |

The main implementation in this lesson uses the convention that **each active document has exactly one user owner, and the owner must hold an active membership in the document's tenant**. Other systems may choose a different convention, provided policy and data remain consistent.

## 4. Constraints to Maintain Around the Owner Relationship

### 4.1. Identity and Tenant Must Be Explicit

Do not use display names or mutable emails as the sole basis for identifying an owner. The application needs a stable subject identifier, which can be mapped from an identity authenticated by an identity provider.

If multiple issuers can issue the same `sub` value, differentiate by namespace or map the `(issuer, subject)` pair to an internal principal. Two accounts with the same name do not thereby become the same owner.

In a multi-tenant system, simultaneously verify:

```text
authenticated subject
active tenant of operation
resource within that tenant
owner relationship for that exact resource
valid membership of the subject in the tenant
```

A `tenantId` in the URL only locates the requested scope. The backend still must verify that the caller has a valid relationship with that scope. The same person can have different permissions in two tenants.

### 4.2. Owner Is Subject to Mandatory System Conditions

In the example, ownership transfer permission is decided by the formula:

```text
allow_transfer =
    identity is authenticated
    AND account, session, and membership are active
    AND selected tenant matches the document's tenant
    AND caller is the current owner
    AND document allows transfer in its current state
    AND recipient meets eligibility criteria for ownership
    AND additional operation requirements are satisfied
```

Additional requirements might be recent strong authentication or approval, if mandated by business rules. The owner relationship must not be used to bypass those mandatory conditions.

An owner whose account has been locked may still appear in historical data. The system should not grant permission merely by finding an owner edge while ignoring identity status.

### 4.3. Which Sources Are Allowed to Modify Owner?

Modifying the owner relationship is a permission-granting operation. If users can arbitrarily modify `ownerId`, they can change who manages a resource or take over someone else's resource.

Only authorized flows may write ownership data, such as:

- Resource creation under a defined policy.
- Ownership transfer by the current owner.
- Recovery or transfer by someone with dedicated administrative permission.
- Automated jobs with an explicitly scoped workload identity.

An endpoint that writes relationship tuples directly must also be protected like business endpoints. Ordinary users should not be allowed to write arbitrarily to the relationship store in hopes that data-reading APIs will catch it.

## 5. Setting Owner When Creating a Resource

### 5.1. Creating for Oneself

In the normal flow, the backend can assign owner from the authenticated identity after checking document creation permission in the tenant:

```text
POST /tenants/tenant-a/documents

body:
  title = "Hiring Plan"

server:
  actor = identity from authentication layer
  verify actor can create documents in tenant-a
  owner = actor
  save document and permission data using the chosen consistency mechanism
```

`owner` must not come from a client-supplied `currentUserId` field. If the document creation DTO has no owner-selection feature, the backend must consistently reject or ignore out-of-contract fields and never auto-map them onto the entity.

### 5.2. Creating on Behalf of Another

A system may allow an assistant or import service to create documents on behalf of someone else. In that case, selecting the owner is a separately authorized capability, not an unchecked variant of the document creation API.

The backend must verify that the caller is permitted to create on behalf of others, the recipient belongs to the allowed scope, and the resource is placed in the right tenant. Audit records should separate:

```text
createdBy = service:document-importer
ownerId = user:lan
tenantId = tenant-a
reason = approved-import-job
```

A service account permitted to create on behalf of others does not necessarily get to read back all content or transfer owners of existing documents. Those permissions must be granted separately according to least privilege.

### 5.3. Preventing Resources from Appearing Before Permissions Are Set

If the document and owner are stored in the same database, both can be established within an appropriate transaction. If the resource resides in a database while relationships live in another service, initialization state and failure handling must be designed.

For example, publish the document only after permission data is ready; or have the backend check owner from the authoritative source during synchronization. A document should not default to being accessible to everyone just because the owner relationship failed to write.

## 6. Checking Ownership in the Backend

### 6.1. Resource Identifier Is Not Proof of Permission

With the following API, a caller can replace `DOC-105` with another ID:

```http
PATCH /tenants/tenant-a/documents/DOC-105
Authorization: Bearer <token>
Content-Type: application/json

{"title": "Updated Title"}
```

The backend must load or query the document within the appropriate tenant scope and then check the action's permission on that exact document. Knowing the ID, having a shared link, or using a hard-to-guess UUID does not replace object-level authorization checks.

OWASP describes IDOR as cases where a caller can access or modify objects by manipulating identifiers when appropriate authorization checks are missing. See [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

### 6.2. Java Example for a Simple Owner Policy

The code below illustrates only the owner's permissions in a single-owner model. `Caller` data must be constructed by the backend from verified identity, session, and membership; `Document` data must come from an authoritative source. Do not accept these Booleans directly from the request body.

```java
import java.util.Objects;

public final class DocumentOwnerPolicy {
    public enum Action {
        READ, EDIT_CONTENT, MANAGE_SHARING, TRANSFER_OWNERSHIP, DELETE
    }

    public record Caller(
            String subjectId,
            String selectedTenantId,
            boolean authenticated,
            boolean accountActive,
            boolean sessionActive,
            boolean membershipActive) {
    }

    public record Document(
            String id,
            String tenantId,
            String ownerId,
            long ownershipVersion,
            boolean active,
            boolean retentionHold) {
    }

    public static boolean ownerAllows(
            Caller caller, Document document, Action action) {
        if (caller == null || document == null || action == null
                || blank(caller.subjectId())
                || blank(caller.selectedTenantId())
                || blank(document.id())
                || blank(document.tenantId())
                || blank(document.ownerId())) {
            return false;
        }

        if (!caller.authenticated() || !caller.accountActive()
                || !caller.sessionActive() || !caller.membershipActive()
                || !document.active()) {
            return false;
        }

        if (!Objects.equals(caller.selectedTenantId(), document.tenantId())
                || !Objects.equals(caller.subjectId(), document.ownerId())) {
            return false;
        }

        return switch (action) {
            case READ, EDIT_CONTENT, MANAGE_SHARING,
                    TRANSFER_OWNERSHIP -> true;
            case DELETE -> !document.retentionHold();
        };
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

A `true` result here represents only the policy portion described in the code. The ownership-transfer endpoint still must validate the recipient and perform a safe update; the delete endpoint must enforce any additional business conditions. `ownershipVersion` will be used to constrain writes and provides no protection merely by existing in the record.

The illustrative policy grants the owner read and edit permissions while still blocking deletion when `retentionHold` is enabled. This shows that owning a resource and being allowed to perform every operation are two distinct concepts.

Editors and viewers must be handled by a composite policy if the application supports those relationships. Do not use a `false` result from this owner function to conclude no other access paths exist; nor use an editor branch to skip mandatory conditions of the overall policy.

## 7. Ownership Transfer Is a Special Permission-Granting Operation

### 7.1. Do Not Change Owner via Regular Content Update APIs

Suppose a title-editing API automatically maps every JSON field into the entity:

```json
{
  "title": "Updated Document",
  "ownerId": "user:attacker"
}
```

If the backend persists `ownerId` even though the endpoint only checks editor permission, someone with content-editing permission can elevate themselves to owner. That is why content DTOs should be separated from permission-modifying commands and updatable fields restricted.

A dedicated transfer API might accept:

```http
POST /tenants/tenant-a/documents/DOC-105/ownership-transfer
Content-Type: application/json

{
  "newOwnerId": "user:mai",
  "expectedOwnershipVersion": 7
}
```

`newOwnerId` is only the requested recipient, not a permitted outcome. `expectedOwnershipVersion` helps detect a client operating on stale state; it likewise does not prove caller authorization.

### 7.2. Minimal Transfer Flow

In this lesson's single-owner model, a transfer must address the following steps:

1. Authenticate the caller and obtain identity from server-side context.
2. Read the document within the right tenant, verifying the caller is the current owner and allowed to transfer in that state.
3. Verify the recipient exists, is permitted to receive ownership, and has an active membership in the document's tenant.
4. Enforce confirmation, MFA, or additional approval if product policy requires it.
5. Re-verify necessary state and update ownership using a conflict-prevention mechanism.
6. Write audit logs, update related permission data, and handle synchronization per the consistency contract.
7. Return the result only after clearly determining whether the transaction succeeded or failed.

Transferring owner within the same tenant does not mean transferring the resource to the recipient's tenant. Moving a document across organizations is a different operation, typically involving sharing, permission inheritance, related data, and data-export controls.

### 7.3. Preventing Two Transfers Based on the Same Old Owner

Lan opens two windows. The first window transfers owner to Nam; the second transfers to Mai. Both read ownership version 7.

If the backend only checks that Lan is owner and then updates without state constraints, the second operation can overwrite the first result. Lan has already lost ownership yet still completes a command based on stale authority.

Conditional updates can be used:

```sql
UPDATE document
SET owner_id = :new_owner_id,
    ownership_version = ownership_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :authorized_tenant_id
  AND id = :document_id
  AND owner_id = :authenticated_subject_id
  AND ownership_version = :expected_ownership_version
  AND state = 'ACTIVE';
```

Consider the owner-change step successful only when exactly one row is updated. A count of 0 may be due to a conflict or conditions no longer holding; never continue to report transfer success.

The SQL statement only constrains the document's state. Checking the recipient, membership, session status, and authentication requirements still must be performed. If membership must be guaranteed not to change during the transaction, use appropriate locking or isolation levels, and flows modifying membership must follow that same protocol.

If identity or membership is managed in an external system, a transaction on the `document` table does not create atomicity with that other system. Clearly state revocation latency bounds and how checks are performed close to the operation time according to business sensitivity.

An `owner_id NOT NULL` column helps prevent ownerless documents in a single-owner model. Foreign keys can help ensure the principal exists, but whether the principal is active or eligible to receive ownership usually requires additional checks.

### 7.4. Transfer Acceptance and Retries

Some products require recipient acceptance. In that case, a pending invitation is not yet treated as new ownership. The invitation must bind to the resource, recipient, originating owner or version, and an expiration time.

When the recipient accepts, the backend must re-check: does the sender still have transfer permission, has the resource already changed owner, is the recipient still eligible, and has the invitation expired or been canceled. Do not apply an old invitation after another transfer merely because the recipient still holds the link.

A client may retry a request after a timeout even though the server already committed. An idempotency key scoped by subject, tenant, and operation can be used to recognize retries. Retrying an old command must not become a new transfer or overwrite the current owner.

## 8. Removing Owner Does Not Necessarily Remove All Access

Suppose before transferring to Mai, Lan had two access paths:

```text
(user:lan, owner, document:DOC-105)
(user:lan, editor, document:DOC-105)
```

After the transfer, Lan's owner edge is replaced by Mai's owner edge, but Lan's editor edge may still remain. Under the policy in section 3, Lan loses ownership-transfer permission but can still edit content.

Similarly, permissions can come from groups, parent folders, workspaces, shared links, or a separately granted administrative role. Deleting one edge in the graph does not prove the remaining paths have disappeared.

| Relationship or Permission Source After Transfer | Might Lan Still Have Access? |
| --- | --- |
| Only the owner edge was removed | No permissions derived from that edge remain |
| Direct editor remains | May still edit under editor policy |
| Belongs to a group shared on the document | May still have access via the group |
| Has permission from a parent folder | May still have access under inheritance rules |
| Holds an issued download link | May still access within the link's validity and mechanism |
| Previously downloaded the data | Changing owner does not recall already-received copies |

Therefore, the product must clearly define what “transfer ownership” means:

- Change only the owner relationship, preserving independent sharing grants.
- Change owner and remove certain permissions of the old owner per policy.
- Change owner and perform a controlled full access revocation for the old owner.

The final option requires examining all related permission-granting paths. If Lan remains a member of a group with access, deleting only a direct editor edge is insufficient. Some systems use explicit blocking rules, but how blocks combine with allow branches must be modeled and tested.

Conversely, do not automatically wipe all shares on an owner change unless business rules require it. Ownership and independent grants are distinct data; modifying one relationship must have a defined scope of impact.

## 9. When the Owner Is a Group, Organization, or Parent Resource

### 9.1. Owning Subject and Authorized Representatives

A document may be owned by the HR team:

```text
(team:hr, owner, document:DOC-105)
(user:lan, member, team:hr)
(user:mai, manager, team:hr)
```

The application must define who can act on behalf of the team. For instance, members can read and edit, whereas only managers can transfer ownership. Do not automatically infer that every team member can perform every owner action.

If permissions are derived from membership, adding a member to the team can grant permissions across many documents at once. Managing team membership is therefore an access-impacting operation, not just updating a directory.

A resource belonging to an organization also does not mean every employee is an owner. Representative relationships, roles, and scopes for acting on behalf of the organization must be modeled.

### 9.2. Relationships with a Parent Folder Must Be Defined Separately

In a folder tree, the following can exist simultaneously:

```text
Lan is the owner of folder F
Document D resides inside folder F
Mai is the direct owner of document D
```

What permissions Lan has on D is a policy question. The parent relationship does not turn Lan into the direct owner of D. The product may let Lan manage sharing of child documents, allow read-only access, or not inherit owner permissions downward.

If D is moved to another folder, permissions derived from parent may change even though the direct owner remains Mai. The resource-move API must check permissions at both source and destination, while evaluating newly created or lost access paths.

In this lesson's multi-tenant model, assigning a document of tenant A to a folder of tenant B is blocked unless a dedicated scope-migration workflow exists. Do not use changing `parent_id` to bypass tenant controls.

## 10. Ownership in Distributed Systems

### 10.1. Choosing the Authoritative Source for the Ownership Relationship

If a database stores `owner_id` and a ReBAC engine also stores an owner edge, determine which source is authoritative and which is a query replica. If both can be modified independently, the system can exhibit two different owners depending on which endpoint queries which source.

An illustrative design might choose the business database as the authoritative source while the relationship graph is updated from events. Another design might choose the relationship store as authoritative and synchronize metadata. There is no single default right for every architecture; determine where constraints are enforced and how failures are handled for that choice.

During synchronization, never automatically pick whichever source returns broader permissions. Every endpoint must follow its defined read contract.

### 10.2. Outbox Ensures Reliable Event Emission, Not Elimination of Stale Permission Windows

If the database is chosen as the authoritative source, the owner change and an outbox event can be saved in the same transaction. A background worker then updates the graph, caches, and related indexes.

```text
Database transaction:
  change owner Lan -> Mai, increment ownershipVersion
  write transfer audit
  write outbox event OwnershipTransferred
  commit

After commit:
  update relationship replica
  invalidate related caches
  record sync progress and retry as needed
```

Outbox helps prevent lost events if the process fails after commit. It does not turn the relationship replica and the database into a single joint transaction. During the lag window, the engine or caches may still show Lan as owner.

For sensitive operations like transferring ownership again, check the authoritative source directly and use conditional updates on the current owner and version. For other operations, use consistency mechanisms, version constraints, or temporary blocking suited to the product's revocation requirements.

Reading the new owner in one replica does not prove all caches system-wide have cleared stale state. If the product promises the old owner loses access immediately upon successful transfer, every relevant execution path must meet that commitment.

### 10.3. Late-Arriving Events and Caches

Ownership-transfer events should carry an identifier for deduplication and a version to detect out-of-order delivery. If Lan transfers to Mai at version 8 and Mai transfers to Nam at version 9, a late-arriving version 8 event must not overwrite Nam back to Mai.

If a consumer applies only events with newer versions, the event itself must carry full state to build the replica, or the consumer must re-read the authoritative source. Do not arbitrarily skip incremental events if they carry interdependent deltas.

Permission caches must also account for resource, action, subject, policy, and relevant versions. Caching only an `isOwner=true` flag per user drops resource scope; caching indefinitely per user and resource can preserve permissions after transfer.

Document lists, search results, file downloads, and export jobs are also access paths to consider. Having the detail page check correctly does not guarantee the download endpoint or background export is using the new ownership.

## 11. Owner Lifecycle and Unmanaged Resources

### 11.1. Owner Leaves the Organization or Is Deactivated

A deactivated account should not continue using owner permissions. However, the system still needs to preserve resources and ownership history per business rules.

An offboarding workflow might:

1. Deactivate the account, sessions, and authentication paths per identity management mechanisms.
2. Identify resources currently owned by the account.
3. Transfer them to an eligible person or group, or place them into a controlled pending state.
4. Review remaining shares and independent permissions.
5. Record the actor, reason, and transfer outcome.

Resources should not be deleted by default when deleting an owner account. That can cause organizational data loss or violate retention requirements. Conversely, keeping resources without a management recovery workflow creates orphaned resources.

### 11.2. Recovery Is a Separate Permission

If the sole owner loses access, an authorized administrator may need to perform an emergency transfer. This is a specialized permission, such as `recover_ownership`, with explicit scope and auditing.

The recovery flow should not falsify that the old owner consented. Audit logs must record the actual administrative actor or workload that executed it. If two-person approval or strong authentication is required, enforce it on this exact flow.

Someone administering tenant configuration does not necessarily need permission to read every document. Ownership recovery can be separated from content-reading permissions depending on business rules. If recovery permission can be used to indirectly grant oneself read access, it must still be treated as a sensitive capability and monitored accordingly.

### 11.3. Do Not Reuse Identities Causing Unintended Permission Inheritance

If an account is deleted and another account is created with the same email, the new account must not automatically receive ownership from the old account just because the email matches. Identity re-linking requires appropriate workflow and proof.

Workload identities also have lifecycles. When replacing a service account or rotating deployment environments, review the resources the workload owns and avoid letting new credentials inadvertently inherit all permissions merely by reusing a display label.

## 12. Audit Trail of Ownership Changes

A useful transfer record separates actor, previous owner, and new owner. The example below is illustrative application data:

```json
{
  "eventId": "evt-ownership-814",
  "action": "document.transfer_ownership",
  "actorId": "user:lan",
  "tenantId": "tenant-a",
  "resourceId": "DOC-105",
  "previousOwnerId": "user:lan",
  "newOwnerId": "user:mai",
  "previousOwnershipVersion": 7,
  "newOwnershipVersion": 8,
  "result": "COMMITTED",
  "reason": "team-handover",
  "policyVersion": "document-policy-v3",
  "requestId": "req-603"
}
```

Include timestamps and trace fields according to real needs. A permitted request whose transaction rolls back should be distinguished from a committed transfer. Do not log a success event before knowing the final operation outcome.

Logs do not need to contain tokens, session secrets, or full document content. Ownership history and sharing relationships themselves can be sensitive, so view and edit access to them must be controlled. Receiving document ownership does not thereby allow someone to alter audit logs to conceal the transfer.

Signals worth investigating may include transferring many resources in a short window, transferring immediately after an admin permission grant, or repeated attempts to transfer to subjects outside the tenant. These are monitoring inputs; automated blocking requires its own policy with clear semantics.

## 13. Testing and Applied Exercises

### 13.1. Ownership Test Matrix

For the lesson's single-owner model, include both allowed and denied cases:

| Scenario | Expected Behavior |
| --- | --- |
| Active owner, matching tenant, editing active document | Allowed when other conditions are satisfied |
| Former creator after ownership transfer, no other grants | Does not retain access merely due to `createdBy` |
| Editor edits content | Under editor policy, does not automatically become owner |
| Editor injects `ownerId` into title-editing API | Must not change ownership |
| Owner of document A calls API for document B | Must evaluate relationship with B |
| Actual owner whose account or session is deactivated | Denied based solely on the owner edge |
| Owner requests deleting a document under retention hold | Deletion blocked per example policy |
| Recipient lacks valid membership in tenant | Transfer blocked under this lesson's model |
| Client changes tenant in URL | Does not bypass membership and resource scope checks |
| Two transfer commands with same owner and starting version | Only the command still matching state updates |
| Retry of an already-committed command | Does not perform an unintended extra transfer |
| Invitation accepted after owner already changed | Re-check; do not apply stale invitation against policy |
| Former owner remains an independent editor | Loses only owner permissions; editor permissions remain per policy |
| Cache still holds old owner relationship | Must not violate system revocation commitments |
| Older-version event arrives after newer version | Must not overwrite current ownership with stale data |
| New account shares deleted owner's email | Does not automatically inherit ownership |
| Direct owner relation edit via internal API | Still requires appropriate relationship-write permission |

Beyond testing the policy function, test actual invocation paths: detail view, file download, content edit, sharing management, export, and owner transfer. One overlooked endpoint can neutralize proper controls on every other endpoint.

Concurrent transfer tests should force two requests to observe the same old version and then check commit outcomes, audit logs, and relationship replicas. Running two commands sequentially and seeing both succeed does not prove conflicts are handled.

### 13.2. Exercise: Transferring Documents When an Employee Leaves a Team

Lan is the owner of document D. Nam is a direct editor of D. Mai is the manager of a team granted read access to D. Lan is about to leave and needs to hand over the document to Mai.

Design the handover workflow and answer:

1. Who can perform the transfer while Lan is active, and who can perform recovery if Lan is already locked?
2. What conditions must Mai satisfy to receive ownership in the document's tenant?
3. Does Nam keep editor permissions after transfer or lose them? Where is that rule expressed?
4. If Lan still belongs to the team granted access to D, what must be done to satisfy “Lan no longer has access”?
5. If the database has updated the owner while the relationship engine has not yet caught up, which endpoints check the authoritative source and how do remaining endpoints behave?
6. What audit record distinguishes a voluntary handover from an administrator-executed recovery?

A consistent solution must describe effective permissions after transfer rather than merely stating the new value of `ownerId`. The owner relationship is one part of the permission graph; security depends on how relationships are created, what permissions are derived, what other access paths exist, and how those changes are enforced across the entire resource lifecycle.
