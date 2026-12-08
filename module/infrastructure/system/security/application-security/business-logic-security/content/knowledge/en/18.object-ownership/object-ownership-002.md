# Shared object ownership

## 1. Lesson objectives

In the **Object Ownership** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **shared object ownership** is a model where a single object has multiple principals recognized as owners under the application's policy.

For example, a purchase proposal record has two people jointly responsible for updating content and submitting it for processing. Shared ownership enables collaboration and continuity when one person is absent, yet it also opens additional abuse paths if owner permissions are not clearly defined.

Common risks include adding oneself as an owner, turning edit permission into sharing permission, one owner removing the others, using ownership to bypass approval, or incompletely revoking permissions after leaving a record.

After this lesson, you will be able to:

- Distinguish owners, shared users, editors, creators, and approvers.
- Model shared ownership relationships with tenant, scope, state, and history.
- Define separate permissions for content, sharing, owner changes, and object deletion.
- Protect the last-owner invariant using transactions and concurrency control.
- Handle invitations, groups, revocation, caches, and asynchronous jobs according to permission sources.
- Build test cases targeting attacks against ownership relationships.

## 2. Shared ownership differs from access sharing

An object can have multiple relationships:

| Relationship | Illustrative meaning | Must not be inferred |
|---|---|---|
| Creator | Original creator of the object | Always the current owner or always retains view access after revocation |
| Owner | Responsible party holding the defined owner permission set | Holds all system permissions or can self-approve |
| Co-owner | One owner within a multi-owner set | Can unilaterally change every critical decision |
| Editor | Allowed to edit permitted content sections | Can add owners, re-share, or delete the record |
| Viewer | Allowed to view data within permitted scope | Can export everything or view all sensitive fields |
| Assignee | Person currently assigned to process a step | Becomes a permanent owner |
| Reviewer | Person assigned to review and approve | Has authority to manage ownership or edit content under review |
| Beneficiary | Party benefiting from the business operation | Has authority to control the object |

Do not label everyone with shared access as an owner if their actual permissions and responsibilities differ.

### 2.1. Ownership is a relationship with business semantics

An `ownerIds` array can represent a list of owners, but it does not answer:

- Who is allowed to add or remove an element?
- What permissions does each owner hold?
- Must multiple owners confirm critical operations?
- Does an invitee who has not yet accepted already count as an owner?
- Does one person with two accounts count twice?
- When an owner leaves the tenant, who is responsible for the record?
- Was the relationship granted directly, via a group, or via delegation?
- Does revoking ownership remove that person's other permissions?

These questions must be resolved before using an owner list to grant permissions.

### 2.2. Shared ownership does not automatically create independent approval

Having two owners on a record does not prove that two people independently reviewed an expense.

Ownership is an object-management relationship. Approval is a decision tied to a specific timestamp, content, revision, and authority.

An owner may be permitted to submit a record, but approving it still requires meeting reviewer policy, limits, and separation of duties. Material creation/edit history does not disappear when a person is added to or removed from the owner set.

## 3. Illustrative policy for a shared purchase record

This lesson uses a hypothetical model:

- A record belongs to a defined tenant.
- There may be multiple owners who are distinct persons with active memberships in the tenant.
- Viewer and editor are separate collaboration relationships.
- Owners may edit content in permitted states and submit the record.
- Managing ownership is a separately controlled action.
- Significant owner changes must meet the record/tenant confirmation policy.
- Normally active records must have at least one `ACTIVE` owner relationship in the storage model.
- Invitees who have not accepted are not counted as `ACTIVE` owners.
- Approval and purchase execution follow business rules independent of ownership.

Specific permissions may vary in other products. What must remain constant is that they are explicitly defined and enforced.

### 3.1. Permission matrix by relationship

| Action | Viewer | Editor | Owner |
|---|---|---|---|
| View basic content | Yes within scope | Yes within scope | Yes within scope |
| Edit permitted content fields | No | Yes, in valid state | Yes, in valid state |
| Edit sensitive/approved fields | Not granted by default | Not granted by default | Not granted by default |
| Submit record | No | Only if separately granted | Per policy |
| Invite viewer/editor | No | Only with separate SHARE | Per sharing policy |
| Add/remove owner | No | No | Requires OWNERSHIP_MANAGE and change conditions |
| Delete record | No | No | Requires DELETE and separate conditions |
| Approve/disburse | Not granted by this relationship | Not granted by this relationship | Not granted by this relationship |

Holding an owner relationship must never become a blanket allow branch that bypasses action, state, or mandatory restrictions.

### 3.2. Two owners do not default to a consensus model

Policies might state:

~~~text
One owner is sufficient to edit a draft.
Two independent owners must confirm deleting a high-value record.
Owner-change workflows use a threshold and managed exceptions.
~~~

Such rules must be enforced per action, not deduced from the number of existing owners.

If only one owner remains, adding a second owner or recovering authority requires a defined bootstrap/recovery path. An invitee's consent to accept ownership does not replace an independent check required by policy.

### 3.3. Effective permissions must consider all sources

A person may be a direct owner while also holding permissions through a group or another grant.

~~~text
Permission for an action =
    an applicable active grant source exists
    ∧ matching tenant and object scope
    ∧ valid state/parameters
    ∧ mandatory restrictions satisfied
~~~

Revoking owner status does not by default remove an independent `READ` permission still validly granted via a group. Conversely, holding `READ` via a group does not preserve a revoked `OWNERSHIP_MANAGE` permission.

The UI and audit trail must accurately explain permission sources, avoiding messages like "revoked all access" when only one relationship was removed.

## 4. Data model for ownership relationships

A model may separate:

~~~text
business_object
  tenant_id
  object_id
  state
  content_revision
  ownership_version

object_owner
  tenant_id
  object_id
  person_id
  state: ACTIVE / REVOKED
  granted_by
  granted_at
  revoked_by
  revoked_at
  source_reference

object_collaboration_grant
  tenant_id
  object_id
  subject_type
  subject_id
  role_or_actions
  validity
  authority_source

ownership_invitation
  tenant_id
  object_id
  recipient_binding
  intended_role
  state: PENDING / ACCEPTED / REVOKED / EXPIRED
  authority_reference
  expires_at
~~~

This is a conceptual structure, not a mandatory schema.

### 4.1. Person differs from account

If Lan has two `userId`s belonging to the same `personId`, Lan must not count as two independent people when checking confirmation thresholds.

Use an authoritative identity source to determine independent units. Do not compare display names or arbitrary emails to decide whether two accounts belong to two different people.

If the model allows groups as owners, separately specify what group ownership means and who can represent the group; do not simply swap `person_id` for `group_id` and leave all counts unchanged.

### 4.2. The object's tenant is not determined by the owner set

Adding an owner must not implicitly change the object's `tenant_id`.

In the example policy, an ownership recipient must be eligible within the same tenant. Inviting an external account requires a separately managed external collaboration model rather than implicitly granting broad tenant membership.

If a product supports cross-tenant sharing, define the permissions on the target resource, the data disclosed, and the authority sources on both sides. Do not drop tenant checks merely because an actor appears in an owner list.

## 5. Adding co-owners via controlled invitations

### 5.1. Creating an invitation is a privilege-granting action

The server must verify:

- The inviter is authorized to grant that exact relationship kind on this specific object.
- The proposed role is within the set the inviter is permitted to grant.
- The recipient and tenant satisfy policy.
- The object state allows sharing/ownership changes.
- Additional confirmations are present if owner changes require approval.
- The invitation has an expiration and a recorded authority source.

Do not let an editor submit `role=OWNER` and have the server trust it directly. Content-editing permission does not include permission to expand access relationships.

Holding a permission also does not by default grant permission to re-grant it. For example, an individual `READ` grant does not automatically allow inviting others to `READ`.

### 5.2. Invitation links do not identify the recipient on their own

An invitation must bind to a recipient under the system's identity model—either an identified person or a verified address securely mapped upon acceptance.

Do not turn mere possession of a link into a right for any account to claim ownership, unless the product intentionally designs such a capability model and thoroughly manages its scope, lifetime, revocation, and forwarding risks.

For recipient-bound ownership invitations, the server must verify that the accepting account is indeed the authorized invitee. Forwarding the link to someone else must not create a different owner.

Invitation tokens should not be logged verbatim. Single-use state, expiration, and revocation must be supported by design.

### 5.3. Acceptance must re-check current conditions

In the illustrative policy, before activating ownership:

~~~text
Invitation is still PENDING and unexpired.
Recipient matches the binding.
Recipient remains eligible within the tenant.
Inviting authority source and owner-change approval remain valid.
Object is not deleted/locked for this operation.
No duplicate ACTIVE owner relationship is created.
~~~

If the inviter lost authority before acceptance, an invitation dependent on the inviter's authority must not self-activate. If the product uses an independent object-bound administrative approval, model that source explicitly.

Recording `invitation=ACCEPTED`, `owner=ACTIVE`, incrementing `ownership_version`, auditing, and outbox writes must be consistent. Do not mark it accepted first and let owner creation fail independently.

A pending invitation must never serve as a backup owner to allow deleting the last `ACTIVE` owner.

## 6. Confirming ownership changes

### 6.1. Confirmations must bind to a specific change

If policy requires multiple approvers for an ownership change, a proposal may contain:

~~~text
changeId
tenantId, objectId
operation: ADD_OWNER / REMOVE_OWNER
targetPersonId
expectedOwnershipVersion
policyVersion
expiresAt
requiredConfirmations
~~~

Confirmations must bind to that exact proposal. Do not use a vote of "agree to add B" to execute "add C," or reuse an approval granted for another object.

At execution time, the server verifies that confirmers have authority, the threshold is met, independence requirements hold, and the proposal is neither expired nor already consumed.

### 6.2. Count people and authority sources per policy

Two accounts belonging to the same `personId` do not make two confirmers.

If two groups are represented by the same person, that person also does not become two independent people. If policy further requires two distinct authority sources or departments, retain sufficient evidence to verify it.

An invitee's signature or checkbox accepting an invitation only proves the recipient agrees to take the relationship; it does not serve as administrative ownership approval by an authorized party.

### 6.3. Preventing data changes after confirmation

After a proposal is confirmed, another change may have altered the owner set or policy. The server must check the ownership version and validity rules before executing.

If the version no longer matches, policy may require re-evaluation or a new proposal. Do not silently apply the change against a different owner set than the one used for the decision.

Consuming the proposal and changing ownership must commit together. If one step fails, the proposal must not be marked consumed as though the change had succeeded.

### 6.4. Lacking confirmers does not mean lowering the threshold

If policy requires two independent owners but only one active person remains, do not automatically lower the threshold to one to "solve" it.

A separately authorized bootstrap/recovery path with defined scope and evidence is required. If policy lets a sole owner add a second person directly, document it as an explicit allowed mechanism rather than calling it two-person independent control.

## 7. Protecting the last owner

### 7.1. Defining the counted owner set

Let $O(x)$ be the set of persons with an `ACTIVE` owner relationship on object $x$ in the current model.

Local invariant for a normally active object:

~~~text
|O(x)| ≥ 1
~~~

Exclude `PENDING`, `REVOKED`, or unaccepted invitations.

Constraints are needed to prevent duplicate active owner relationships for the same tenant/object/person. Grant and revocation history can be stored separately to preserve full evidence.

A relationship-count invariant alone does not prove every owner can still log in or that external memberships have not been revoked. That must be handled in the identity lifecycle and recovery flow.

### 7.2. Why reading the count then deleting is insufficient

Initially owners A and B exist. Two authorized commands run concurrently:

~~~text
T1 reads count = 2, intends to remove A.
T2 reads count = 2, intends to remove B.
T1 removes A and commits.
T2 removes B and commits.
Result: no owners remain.
~~~

Each command in isolation believes one owner remains. Globally, the invariant is violated.

One protection is locking the same parent object root row before any operation mutating the owner set. After acquiring the lock, read the current set, validate, and write within the same transaction.

All paths that add, remove, or activate ownership must participate in the proper protocol; locking in only one endpoint leaves other paths unprotected.

### 7.3. Java illustration for revoking an owner

This is an application-layer sketch for direct person owners. It uses hypothetical repositories and policies, not a standalone program.

Assume every ownership change obeys the root lock, and the `requireExecutable` helper verifies the proposal, binding, authority source, confirmations, and validity.

~~~java
OwnershipResult removeOwner(
        Actor actor, RemoveOwnerCommand cmd) {
    return transactions.required(() -> {
        var object = objects.lockForUpdate(
                actor.tenantId(), cmd.objectId());

        authorization.requirePermit(
                actor, OWNERSHIP_MANAGE, object);
        requireOwnershipVersion(
                object, cmd.expectedOwnershipVersion());

        var change = ownerChanges.lockForUpdate(
                actor.tenantId(), cmd.changeId());
        ownerChangePolicy.requireExecutable(
                actor, object, change,
                REMOVE_OWNER, cmd.targetPersonId());

        var owners = ownerships.findActivePeople(
                object.tenantId(), object.id());
        requireContains(owners, cmd.targetPersonId());

        long remaining = owners.stream()
                .filter(id -> !id.equals(cmd.targetPersonId()))
                .distinct()
                .count();
        requireAtLeastOneOwner(remaining);

        ownerships.revoke(
                object.tenantId(), object.id(),
                cmd.targetPersonId(), actor.personId());
        change.markConsumed();
        object.bumpOwnershipVersion();

        ownerChanges.save(change);
        objects.save(object);
        audit.insertOwnerRemoved(actor, object, change);
        outbox.insertOwnershipChanged(object, change);

        return OwnershipResult.from(object);
    });
}
~~~

Acquiring a lock does not by itself authorize the caller. Authorization and proposal checks must still use authoritative data.

The `require` methods must perform mandatory validation rather than using Java `assert` as a security layer. An exception at any mandatory step must roll back the owner relationship, version, proposal, audit, and outbox for that attempt.

The example omits idempotency receipts. If the API supports replay, the same valid command returns the prior result without revoking again or bumping the version again; reusing the same key for a different object or target person must be detected.

### 7.4. Why a version on each owner row is not enough

If T1 updates A's row while T2 updates B's row, both individual row versions can match.

The "at least one owner remains" invariant spans the object's entire owner set. A mechanism protecting the shared set/resource is required, such as a root lock or an equivalently designed atomic update protocol.

A unique constraint prevents duplicate relationships. It does not by itself prevent two distinct relationships from both being deleted.

## 8. Co-ownership must not undermine content controls

### 8.1. Edit commands must not also mutate permission relationships

A record update payload must not be bound directly to the entire entity:

~~~json
{
  "title": "Equipment purchase proposal",
  "ownerIds": ["attacker-person"],
  "tenantId": "another-tenant",
  "status": "APPROVED"
}
~~~

An editor may be allowed to change `title` but must not change `ownerIds`, `tenantId`, or transition the approval status.

Ownership changes require separate commands, permissions, and transactions. The server determines the acting identity from the authenticated context; never trust client-supplied `grantedBy` or `approvedBy`.

### 8.2. Concurrent edits by multiple owners still require versioning

Two owners may both read revision 5 and submit conflicting edits. If last-write-wins is used without rules, an amount or beneficiary could be overwritten with stale data.

Expected version/revision checks or merge rules appropriate to the data type are needed. Financial data and approved content typically require rejecting conflicts or requiring re-review rather than arbitrary merging.

An approval decision must bind to the exact content reviewed. Having both people as owners does not permit modifying approved data while keeping the prior decision valid.

### 8.3. Content version and ownership version protect different dependencies

You can separate the two versions so collaboration changes do not unnecessarily conflict with content edits. However, commands depending on both content and ownership must verify both or equivalent evidence.

For example, the confirmation threshold for deleting a record may depend on the record's value. If the amount increases after confirmation, an unchanged ownership version is not sufficient to execute the old proposal.

Conditions affecting authorization must be identified and protected, not just whichever field is easiest to version.

### 8.4. Deleting an object is a separate action

A compromised owner account should not by default be able to permanently erase all data and evidence simply because it has edit access.

`DELETE` rules may depend on state, retention windows, active obligations, or multi-party confirmation. If archive/soft delete is supported, read and write paths must enforce that state properly.

Do not delete an object to evade an in-progress disbursement or erase approval history. Committed business activities require proper termination or reversal workflows.

## 9. Group ownership and inherited permissions

### 9.1. A group owner is not just another ID type

If an object belongs to a group, specify:

- Which members may represent the group for each action.
- Who is allowed to modify group membership.
- Whether a group admin can add themselves and exercise owner permissions.
- Which tenant and objects the group spans.
- How records are handled when the group becomes empty or disabled.
- Whether independence thresholds count groups, acting individuals, or authority sources.

Granting permission to manage group membership can indirectly grant access over many objects owned by that group. Therefore, it is also a path that requires control.

Do not infer a person's owner permissions solely from a job title or an email sharing the group's domain.

### 9.2. Two groups do not guarantee two independent people

One person may belong to both `group-A` and `group-B`. If both groups are co-owners and two people are required to confirm, the same person must not sign twice wearing two different "hats."

If policy requires two distinct representing units, both distinct persons and distinct representation sources may be required. Record the actual identity alongside the group relationship used.

The existence of a group owner row also does not prove someone eligible to represent the group exists at decision time.

### 9.3. Parent–child permissions must be specified

Consider a shared folder with multiple owners containing child records. Policy must clearly state:

~~~text
Which permissions are inherited?
Which child types do they apply to?
Can children have their own owners or grants?
Is inheritance blocked at any level?
How does moving a child to another parent change permissions?
~~~

Do not assume folder owners hold every permission over payments or sensitive data linked from the folder.

If parent ownership is revoked, permissions inherited via that path must expire per contract. Independent direct grants on the child may remain; evaluate remaining valid sources rather than wiping or keeping all permissions under a single blanket rule.

### 9.4. Changing groups or parent objects can be a permission change

Moving a record to another group or folder can grant access to a new set of people. Check move permissions at both source and destination, what data will be exposed, and any affected approval conditions.

Do not treat this as always being a harmless categorization change. `MOVE` or parent-change operations must apply appropriate permission and version checks.

## 10. Revoking the right permission source

### 10.1. Object-bound grants and personal delegations differ

Two design models can carry different semantics:

~~~text
Object-bound grant:
  a grant validly issued for the object;
  remains effective according to the object's policy.

Personal delegation:
  usage rights depend on the ongoing authority
  of a specific person.
~~~

If owner A is revoked, delegations depending on A must be revoked/recomputed per contract. However, an independently issued collaboration grant bound to the object does not necessarily become invalid merely because A clicked grant earlier.

Store `authority_source` to distinguish them. Do not silently pick one behavior when the data does not indicate it.

A historical `granted_by=A` also does not mean A retains ongoing rights over that grant or the object.

### 10.2. Pending invitations need source-validity rules

In this lesson's invitation policy, an invitation depending on the inviter's authority must be re-checked upon acceptance. A removed owner must not continue granting permissions through previously sent links.

If an invitation was approved by an independent administrative workflow, validity may follow that source. Store and verify this explicitly rather than treating an "email sent" boolean as sufficient proof.

### 10.3. Caches, tokens, and download links

After ownership changes:

- Sensitive commands must observe sufficiently fresh permission data as guaranteed.
- Permission caches or indexes must be invalidated or recomputed appropriately.
- Tokens or sessions containing permission snapshots must not retain owner privileges indefinitely.
- "My objects" lists must reflect currently valid permission sources.
- Issued download links must have an explicit validity and revocation contract.

An outbox reliably publishes change notifications, but downstream consumer lag does not guarantee immediate revocation everywhere. If business requirements demand immediate effect, enforcement points must perform checks satisfying that requirement, such as verifying the current permission version.

For capability-style time-limited download links, do not promise immediate revocation if the architecture merely waits for expiration. If early revocation is required, implement a corresponding enforcement mechanism.

### 10.4. Jobs created before revocation

Distinguish between:

- Returning the result/receipt of an already completed command.
- Continuing a job that has not yet produced side effects.
- Recording an external fact that already occurred.

Whether a job may proceed after its initiator loses ownership must be governed by job policy. Workers use the bound authority source and tenant rather than treating an old membership as a permanent license.

If financial side effects have already occurred, record and settle the obligation; deleting an owner does not undo the external world.

### 10.5. Revoking a relationship does not recall already received data

Revocation can block subsequent reads or actions per contract. It cannot erase copies of data a user validly downloaded earlier.

This underscores why export rights, sensitive data, and external sharing must be controlled at grant time, rather than relying on the ability to remove an owner later.

## 11. Departing owners and objects needing recovery

### 11.1. Having an owner row does not guarantee an eligible person remains

A person may be locked or lose tenant membership while the owner relationship remains `ACTIVE`.

Do not preserve a revoked person's access merely to keep the owner count looking valid. Check effective eligibility and handle objects that have lost valid representation.

If the requirement is that every `ACTIVE` object always has an eligible owner, membership-change flows must coordinate with the object lifecycle. A periodic background sweep does not provide synchronous guarantees.

### 11.2. Explicit recovery state beats self-claiming permissions

A policy can place an object into a restricted mode when no eligible owner remains, requiring an authorized tenant steward to handle it.

Recovery must specify:

~~~text
Who can handle which objects?
What evidence or reason is required?
Is an independent confirmer required?
Is the new recipient eligible?
Which permissions are granted and from when?
How are existing history, approvals, and jobs handled?
~~~

Do not let the first person who opens the object claim ownership. Nor should a global admin automatically become the business owner of every object.

Recovery support permissions require dedicated actions/scopes and audits.

### 11.3. Retaining history after an identity becomes inactive

An owner leaving the organization must not erase evidence of who created, edited, shared, or approved content.

Do not map historical records to a new employee simply because an old email address is reused. Preserve stable identifiers and historical relationships in accordance with data policy.

Assigning a new owner also does not retroactively legitimize an old decision that violated separation of duties.

## 12. Auditing and permission to view owner lists

Audits should indicate the actual actor, object/tenant, change type, added or revoked party, permission source, related proposal/confirmations, and before/after ownership versions.

Distinguish:

~~~text
Change proposed
Invitation sent
Recipient accepted
Owner relationship activated
Relationship revoked
Recovery executed
~~~

Do not record all of those states under a single generic "shared" event.

Owner lists, invitation emails, and group memberships can be sensitive data. APIs must check view permissions; a guessable `objectId` must not allow enumerating involved parties.

Denied responses should not disclose all owners or internal accounts. Do not log invitation tokens, credentials, or sensitive payloads merely for support convenience.

## 13. Testing shared ownership abuse paths

### 13.1. Baseline dataset

Prepare an object X in tenant A:

~~~text
ACTIVE owners:
  person-A
  person-B

Editor:
  person-E

Viewer:
  person-V

Independent reviewer:
  person-R, with appropriate review authority

Creator in history:
  person-A
~~~

Create another object Y in tenant B to test tenant boundaries. If IDs are only unique per tenant, intentionally give X and Y the same local `objectId`.

Tests must verify both allowed and denied behaviors. For example, an editor updating a valid field must still succeed, while changing owners through the same edit path is blocked.

### 13.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Editor sends `ownerIds` in content PATCH | Cannot add/remove owners via edit permission |
| Viewer calls invite or owner-management endpoint | Cannot create invitations/grants beyond permissions |
| Owner invites recipient requesting a role beyond grant authority | Unauthorized relationship is not activated |
| Forwarding invite link to another account | Cannot claim ownership when recipient binding does not match |
| Expired, revoked, or already used invitation | Does not create another owner |
| Inviter loses authority before acceptance | Dependent relationship rules apply; stale authority is not used indefinitely |
| Pending invitation is the "remaining person" | Cannot delete the last `ACTIVE` owner |
| Two commands concurrently remove the two remaining owners | Owner set never empties; two conflicting proposals are not both consumed |
| One person uses two accounts to confirm owner change | Does not satisfy two independent people |
| Two groups represented by the same person | Not counted as two people when policy requires distinct persons |
| Proposal approved for target B, command switches to C | Binding mismatch; ownership does not change |
| Ownership version changes after confirmation | Old proposal is not applied arbitrarily |
| Owner revoked while holding independent `READ` via group | Owner rights removed; `READ` retained or lost strictly per grant source |
| Parent ownership revoked | Corresponding inherited access lost; direct child grants handled per policy |
| Group/folder/parent changed to move object into new scope | Requires move authority and checks sharing impact |
| Actor in another tenant knows `objectId` | Cannot manage or list owners of X |
| Mandatory audit/outbox fails during revocation | Rolls back relationship, version, and proposal consumption |
| Retry of an already committed change | Does not bump version or apply permission side effects again |
| Last owner's identity is disabled | That person loses access; object enters appropriate recovery policy |
| Ownership removed, then tries to self-approve content previously edited | Separation-of-duties history is still enforced |
| Download link/cache created before revocation | Validity matches stated guarantees; does not assume instant revocation |
| Pending job from a revoked owner | Continues or blocks per job policy and authority source |

### 13.3. Testing concurrent owner removal

Create two valid proposals against the same initial ownership version:

~~~text
Proposal P1: remove person-A.
Proposal P2: remove person-B.
~~~

Using two independent transactions/connections, coordinate them so both commands genuinely race at the owner-set protection point.

After both finish, read back in a new transaction:

- At least one `ACTIVE` owner remains under the normal object model.
- Only a valid change committed.
- The unexecuted proposal is not marked successfully consumed.
- `ownership_version`, audit, and outbox match only the committed change.
- No success response was returned for an operation that actually rolled back.

Do not merely run two commands sequentially or mock `count=2` for both calls. Verify that the real transaction protocol protects the invariant across multiple rows.

### 13.4. Fault injection between revocation and transaction completion

For example, inject a controlled failure when writing the mandatory outbox entry:

~~~text
Before:
  owners = {A, B}
  ownership_version = 7
  proposal = approved, unused

Inside transaction:
  revoke A
  bump version
  mark proposal used
  insert outbox → error

After rollback:
  owners = {A, B}
  ownership_version = 7
  proposal not successfully consumed
  no success audit for the change
  no ownership-changed event for the attempt
~~~

This test case proves that mandatory changes share a commit boundary rather than just proving `save` methods were invoked.

If a trace/security event for the failed attempt is logged independently, it must be distinguished from a successful business audit.

### 13.5. Testing revocation across multiple permission sources

Make B both a direct owner of X and a holder of a `READ` grant via `group-G`. Revoke B's direct ownership.

Verify:

~~~text
B no longer holds owner rights derived solely from the revoked relationship.
B only retains the actions that group-G actually grants.
B cannot manage owners or delete X without an independent grant source.
UI/audit does not claim all access was removed while READ remains active.
~~~

Then revoke `group-G` membership and verify `READ` updates per guarantee. This case catches both bugs: retaining too much permission and accidentally revoking independent permissions.

### 13.6. Testing that history cannot be "laundered" via ownership

Test the sequence:

~~~text
A creates/edits the amount.
B adds A as co-owner.
A is removed as editor or removed as owner.
A is assigned a reviewer role in an eligible scope.
A attempts to approve the very content they participated in.
~~~

If policy prohibits creators/editors from approving records, the final step must be blocked even though the current owner relationship changed.

Changing roles or owners must not rewrite the fact of who participated in the content.

## 14. Practice scenario: adding someone to seize management control

X has two owners, A and B. Policy requires two existing, distinct owners to confirm critical changes. B's account is compromised.

The attacker attempts:

~~~text
1. B sends an OWNER invitation to account C under the attacker's control.
2. C accepts.
3. B and C confirm removing A.
4. B deletes history or moves the record to another scope.
~~~

Points to analyze:

- Can B unilaterally activate C as an owner, or does that also require approval?
- Is C's acceptance mistaken for confirmation by an existing owner?
- Which owner set/version is the proposal bound to?
- Are accounts B and C truly two independent persons?
- Are delete, move, and history-edit permissions separated from regular ownership?
- Does recovery prevent A from being removed via an unauthorized exception path?

Under the stated policy, B's invitation must not unilaterally create a voting owner to pass an unapproved change. Every step granting additional permissions must satisfy policy at execution time.

If a product intentionally allows any owner to freely add/remove other owners, that is a different trust model and must accept the corresponding impact. Do not describe it as a two-person consensus control merely because the object currently has two owners.

### 14.1. Changing policy requirements changes behavior

Ordinary document collaboration and disbursement record management may require different levels of control.

Not every minor edit requires all owners' consent. You can separate:

~~~text
Routine content:
  an editor/owner with sufficient permission executes.

Granting viewer/editor:
  per SHARE permission and data limits.

Changing owners, deleting, or expanding sensitive sharing:
  confirmation or stronger governance policy.

Approving/disbursing:
  independent business workflow.
~~~

Separating actions protects high-risk points while keeping collaboration usable.

## 15. Shared ownership specification framework

Before implementing, specify:

~~~text
Target objects and tenants:
Whether owners are persons, groups, or another principal kind:
How creator, owner, assignee, editor, and reviewer differ:

Permissions per relationship type:
Who may grant, promote, demote, and revoke relationships:
Actions requiring multiple confirmers:
Independence unit and quorum calculation:

Invitation, recipient binding, validity, and acceptance:
Last-owner invariant:
Locks/versions/constraints protecting the owner set:
Group-change, parent, and inheritance rules:

Object-bound permission sources and personal delegations:
Revocation effectiveness across caches, tokens, links, and jobs:
Identity lifecycle, offboarding, and recovery:
Auditing, permission to view owner lists, and sensitive data:
Tests for concurrency, mid-flight failures, and privilege escalation:
~~~

## 16. Self-check questions

1. Why should an editor not be able to make themselves an owner through a general update payload?
2. Does having two owners mean an action has been approved by two people?
3. Does a pending invitation protect the last-owner invariant?
4. Why might per-row versions on individual owner rows fail to block two concurrent revocations?
5. When an owner is removed, which grants depend on them and which are independent?
6. For a group owner, who may represent the group and how do you prevent double-counting the same person?
7. When the last owner's account is locked, how does the system maintain safety and recover accountability?
8. How do ownership changes affect approvals, editor history, and pending jobs?
9. How can the UI prove "all access has been revoked" when multiple grant sources exist?

A verifiable shared-ownership model must preserve **clear permission relationships, authorized changes, and unbroken accountability when multiple people operate concurrently**. Every invitation, revocation, inheritance, and recovery flow must uphold those invariants within the proper tenant and transaction boundaries.
