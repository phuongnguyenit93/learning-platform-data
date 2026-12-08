# Ownership parameter tampering: preventing parameter manipulation to spoof ownership

## 1. Lesson objective

In the **Parameter Tampering** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **ownership parameter tampering** is the manipulation of parameters representing the owner or control relationships to bypass object-level authorization.

For example, the caller changes `ownerPersonId` in the body to claim a record, or sends their own `ownerId` alongside someone else's `objectId` to trick authorization checks. The system may still run the right endpoint and state, yet process under a fabricated ownership relationship.

This lesson focuses on protecting ownership data, object-level authorization, legitimate transfers, transactions, idempotency, and logic attack test scenarios.

After this lesson, you will be able to:

- Identify ownership fields and distinguish proposed data from proof of authority.
- Detect flawed checks where the server compares the actor against a client-asserted owner instead of the actual owner.
- Prevent mass assignment and relationship changes through content-editing endpoints.
- Design creating on behalf of others or transferring ownership as separate authoritative actions.
- Keep tenant, creator history, and permission validity accurate during transfers or concurrency.
- Verify returned data, committed changes, and side effects emitted after the request.

## 2. Where can ownership parameters appear?

| Location | Example | Risk if misused |
|---|---|---|
| Path | /users/u-1/requests/r-1 | Trusting `userId` in path without checking against the request |
| Query | ?ownerId=person-A | Treating caller-chosen filter as proof of authorization |
| Body | ownerPersonId, ownerIds | Adding/removing owners or transferring ownership via update |
| Relationship fields | customerId, accountId, projectId | Linking data to another subject/scope |
| Metadata | createdBy, createdOnBehalfOf | Erasing true creator trail or spoofing action source |
| Application headers/cookies | X-Owner, activeAccount | Using unverified data as identity |
| Messages/jobs | ownerId paired with objectId | Worker uses relationship self-asserted by producer/caller |
| Encrypted links or payloads | owner reference in URL | Confusing ability to decrypt/know value with current permission |

Field names do not determine trustworthiness. A property named `verifiedOwner` is still unauthoritative input if the client can set it themselves.

Not every field above represents ownership in every product. One must understand the specific business relationships and the permissions those relationships confer.

## 3. Distinguishing actor, actual owner, and proposed owner

Three values are frequently conflated:

~~~text
Actor:
  the subject performing the operation, from the authentication context.

Current owner:
  the current ownership relationship from authoritative data.

Requested owner:
  the subject the caller wants to select, filter by, or transfer rights to.
~~~

A requested owner matching the actor does not prove the actor owns the requested object.

### 3.1. Example of a flawed check

~~~java
PurchaseRequest read(Actor actor, ReadCommand command) {
    if (!actor.personId().equals(command.ownerPersonId())) {
        throw new Forbidden();
    }

    return requests.findById(command.requestId())
            .orElseThrow(NotFound::new);
}
~~~

Suppose:

~~~text
Actor = person-A.
Record R belongs to person-B.
Caller sends requestId=R and ownerPersonId=person-A.
~~~

The first comparison succeeds, yet it only confirms the caller asserted their own ID. It does not read R's owner.

`findById` subsequently still returns B's data if no other scope checks exist. Renaming `ownerPersonId` or using UUIDs does not fix this mistake.

### 3.2. Checks must bind to real relationships

Under a policy allowing only the owner to view:

~~~text
resource.tenantId = tenantContext.tenantId
∧ resource.ownerPersonId = authenticatedActor.personId
~~~

If the product supports sharing, staff permissions, or groups, the policy may include additional explicit permission sources. Those sources must still be server-verified and apply to the exact action/object.

Do not broaden this to "actor knows ownerId" or "actor can view the owner's profile so they can view all records."

### 3.3. Unpredictable identifiers do not grant permission

Random IDs may reduce guessability, yet users can still learn IDs via notifications, logs, share links, history, or other legitimate relationships.

Every sensitive access still requires object-level authorization. An encoded or hashed `ownerId` also does not prove permission.

## 4. Illustrative business model

This lesson uses a purchase request record with the fields:

~~~text
tenant_id
request_id
owner_person_id
created_by_person_id
assignee_person_id
budget_account_id
state
content_revision
ownership_version
~~~

Example policy:

- The record belongs to a stable tenant.
- `owner_person_id` is the current owner per business relationships.
- `created_by_person_id` records the actual creator and does not change upon ownership transfer.
- `assignee_person_id` indicates the current handler and does not automatically grant owner permissions.
- The owner may edit drafts if other conditions are met.
- Ownership transfer requires separate permissions and workflow.
- Approving a purchase requires reviewer authority, limits, and separate segregation of duties.
- `budget_account_id` must have a valid relationship with the tenant and record; knowing the ID is insufficient to use it.

Creator, owner, assignee, and reviewer may be different people.

### 4.1. Invariants to protect

~~~text
Do not read/write an object merely because the caller self-asserts owner.
Do not change owner via normal content-editing commands.
Do not change tenant by transferring owner.
Do not alter creator history to bypass segregation of duties.
Every ownership transfer must rest on authority over the current state.
Do not leave gaps or policy-violating owner relationships during transfers.
~~~

Controls must still hold when the caller sends requests directly, goes through batch APIs, or uses an old client.

### 4.2. Having ownership is not enough for approval authority

Someone can transfer a record to B and ask B to transfer it back. That sequence does not erase the fact that the person created/edited the contents.

If policy prohibits creators from self-approving, that history must still be checked. No longer being the current owner does not automatically make someone an independent reviewer.

### 4.3. Creating on behalf and transferring ownership are not always attacks

A system may legitimately allow staff to create records for others or managers to reassign ownership.

What needs protection is permission to perform the action, the selectable set of recipients, tenant, state, and related conditions. Do not solve this by banning every `ownerId` input while leaving internal tools an unchecked bypass path.

## 5. Reading and searching by ownership

### 5.1. Constraining queries by authenticated subject

For a simple policy where only the owner may read the record:

~~~sql
SELECT r.request_id, r.description, r.state
FROM purchase_request r
WHERE r.tenant_id = :verified_tenant_id
  AND r.request_id = :request_id
  AND r.owner_person_id = :authenticated_person_id;
~~~

`verified_tenant_id` and `authenticated_person_id` come from verified context, not from body/query for the caller to assign arbitrarily.

This example illustrates only an owner-only policy. When sharing or handler permissions exist, add corresponding conditions based on authoritative grants; do not drop all constraints because the actor holds a broad role.

Detail reads, exports, attachments, and receipts all require proper scoping, not just the list endpoint.

### 5.2. ownerId in queries is only a proposed filter

A manager may be allowed to filter a list across multiple owners. Then `ownerId` is valid input, yet the effective scope remains:

~~~text
Returned records =
    set matching caller-proposed filter
    ∩ set actor is allowed to read
    ∩ mandatory tenant boundary
~~~

In a "my records" endpoint, omitting `ownerId` must not cause the server to drop the owner condition and return all records.

An empty allowed-owner set must not turn into dropping the filter. Counts, aggregations, and pagination must also obey scope to prevent leaking data through secondary metrics.

### 5.3. Parent paths do not replace relationship checks

With:

~~~text
/people/person-A/purchase-requests/R
~~~

The server must not merely verify the caller can view `person-A` and then fetch `R` system-wide. It must verify `R`'s relationship to the route parent and the caller's permission on `R` itself.

If `R` actually belongs to `person-B`, a path labeled `person-A` does not turn it into A's record.

Support or shared-user permissions are still governed by policy over true relationships, not by URL path names.

### 5.4. One execution target must have one clear identifier source

Dangerous pattern:

~~~text
Authorize requestId from path.
Mapper accepts a different requestId in body.
Repository saves or returns object by ID in body.
~~~

One target identifier must be used consistently by the server. If the API retains both path ID and body ID for compatibility, verify they match after normalization or reject conflicts.

Similarly, do not authorize by query `ownerId` while updating by body `ownerId` without re-checking.

For duplicate JSON fields or unsupported repeated parameters, decoding must be consistent across layers. Do not let one layer use the first value while another uses the last value.

## 6. Creating records and creating on behalf of others

### 6.1. Creating for oneself

If an endpoint only allows creating the actor's own records:

~~~text
owner_person_id = authenticated actor personId
created_by_person_id = actual initiator
tenant_id = verified tenant context
~~~

These values are established by the server.

The caller may provide permitted contents, yet must not swap the owner to file records for someone else, bypass per-user quotas, or hide the true origin.

A hidden field containing `ownerId` only supports the UI; it carries no more authority than any other input.

### 6.2. Creating on behalf is a separate permission

If creating for `targetPerson` is permitted:

- The actor must hold create-on-behalf permission within that object/tenant scope.
- `targetPerson` must be eligible to receive the record.
- Budget accounts and links must be appropriate.
- Necessary consent or confirmations must follow policy.
- `createdBy` still records the actual actor; the person acted for is stored in a separate relationship.

Do not replace `createdBy` with `targetPerson` just to make the record look self-created by the target.

If the API accepts `createdOnBehalfOf`, that is a proposed target requiring verification. It does not replace the authenticated caller's identity.

### 6.3. Transferring ownership must not automatically transfer financial responsibility

Ownership may affect visibility, handling responsibility, or management rights. It does not automatically allow changing budget accounts, payers, or beneficiaries.

If business rules permit transferring those obligations, separate permissions and transactions are required.

For instance, changing owner must not erase a quota consumption bound to the initiator or make an expense appear under another budget without authority. Quota accounting sources must be clearly defined and retain accurate history.

## 7. Blocking takeovers via mass assignment

### 7.1. Permission to edit content is not permission to edit ownership

Suppose the actor is a granted editor on `R`. The caller sends:

~~~json
{
  "description": "Updated content",
  "ownerPersonId": "editor-person",
  "createdByPersonId": "another-person",
  "tenantId": "another-tenant",
  "state": "APPROVED"
}
~~~

If the handler copies every property with a matching name into the entity, edit permission has become the ability to make oneself owner, alter provenance, and jump states.

A narrow command contract is needed—for example, only `description` and `expectedVersion` for editing a description. Other changes use commands with separate permissions.

### 7.2. Controls at input and domain layers

A design may include:

~~~text
Decoder:
  accepts only command fields;
  rejects disallowed sensitive fields.

Application:
  loads object within right scope and checks action.

Domain:
  description-changing method cannot alter owner/creator/tenant.

Repository:
  persists checked object, preserving tenant boundary and version.
~~~

Choosing a contract that rejects unlisted fields helps catch buggy clients or tampering attempts. If a product chooses to ignore unknown fields, it must still prove no other layer reads the raw payload to produce side effects.

Do not strip only top-level `ownerId` while missing `owner.id`, `ownerIds`, `profile.owner`, or another alias with the same effect in nested structures.

### 7.3. Read-only in UI or response is not input protection

A field absent from a form, marked disabled, or only returned on GET can still be submitted via direct requests.

Also do not assume a read-only serialization setting controls every deserialization path, import, or other mapper. Actual endpoint behavior must be verified.

ORM save does not know whether the actor is permitted to change individual fields. Permissions and rules must be enforced prior to writing.

## 8. Owner transfer is a proposed change, not proof of authority

Input may include:

~~~json
{
  "targetPersonId": "person-B",
  "expectedOwnershipVersion": 7
}
~~~

`targetPersonId` indicates the proposed recipient. `expectedOwnershipVersion` helps detect stale data. Neither proves the actor is permitted to transfer ownership.

If `expectedOwnerId` is included, it is likewise only a precondition compared against current state, not proof the actor controls that owner.

### 8.1. Checking source and target

Before a valid change, check:

- Actor's authority over the object and current ownership.
- Permission to perform the transfer action, not just READ or EDIT.
- Tenant and source scope.
- Recipient eligibility, right scope, and active status.
- Independent consent or confirmation if policy requires.
- Object state permits transfer.
- Affected quotas, approvals, jobs, or responsibilities.

A `userId` existing does not mean it can become the owner of any record.

### 8.2. Changing owner does not change tenant

In the example model, transfers occur only within the same tenant. Do not let a `targetPerson` in tenant B cause record A's `tenant_id` to change automatically.

If cross-tenant migration or sharing exists, an authoritative workflow for that exact change type is needed, rather than cramming it into a routine owner-change endpoint.

### 8.3. Other links must not serve as a bypass

An actor might not edit `ownerPersonId` directly yet try changing `budgetAccountId`, `parentId`, or `projectId` to bring the object into a scope they control.

Fields altering permissions or obligations also require separate checks: source/target permissions, real object relationships, and post-change state.

Protecting a field named `ownerId` is insufficient if another field can indirectly alter the same control relationship.

## 9. Java illustration for safe content editing

The following code is an application-layer sketch, not a standalone program. Actor and tenant context have already been verified; the command contains no ownership fields.

~~~java
record EditDescriptionCommand(
        RequestId requestId,
        long expectedContentRevision,
        String description) {
}

EditResult editDescription(
        Actor actor, EditDescriptionCommand command) {
    return transactions.required(() -> {
        var request = requests.lockForUpdate(
                actor.tenantId(), command.requestId());

        var facts = authorizationFacts.requireFor(
                actor, PURCHASE_EDIT_DRAFT, request);

        authorization.requirePermit(
                actor, PURCHASE_EDIT_DRAFT, request, facts);

        requireState(request, DRAFT);
        requireContentRevision(
                request, command.expectedContentRevision());

        var before = request.auditSnapshot();
        var description = descriptions.validateAndNormalize(
                command.description());

        request.changeDescriptionAndAdvanceRevision(description);
        requests.save(request);
        audit.insertDescriptionChanged(actor, before, request);

        return new EditResult(
                request.id(), request.contentRevision());
    });
}
~~~

Points to ensure:

- The request is loaded within the right tenant.
- Policy uses the request's actual owner/grants, not an owner self-asserted by the caller.
- The command only permits changing the description; there is no arbitrary map for altering permission relationships.
- Domain methods do not modify owner, creator, tenant, budget account, or approval status.
- Every ownership transfer path participates in the protection mechanism on the root object.
- Audit and content changes participate in the transaction per contract.
- Exceptions force rollback; success results are returned only after commit.

If the raw request sends an extra `ownerPersonId`, the decoder applies the unlisted-field policy before entering the handler. Omitting that field from the record is insufficient if another layer still reads the raw body to persist.

The `require` helpers must not use Java `assert` to enforce security.

### 9.1. Conditional updates can serve as a protective layer

Under a policy allowing only the owner to edit a DRAFT description, a conceptual statement is:

~~~sql
UPDATE purchase_request
SET description = :description,
    content_revision = content_revision + 1
WHERE tenant_id = :verified_tenant_id
  AND request_id = :request_id
  AND owner_person_id = :authenticated_person_id
  AND state = 'DRAFT'
  AND content_revision = :expected_content_revision;
~~~

The exact number of affected rows must be checked. If no update occurred, do not proceed to emit success audits, notifications, or jobs as if the edit happened.

This illustrative SQL does not cover all sharing/staff policies. Conditions must be built according to actual permissions, without relaxing them into an `OR` branch escaping the tenant to support other roles.

### 9.2. Permissions and concurrency checks must refer to the same data

If policy reads `owner=A`, yet before writing the owner becomes `B`, A's permission may no longer apply.

Locks, versions, and conditional updates must protect facts affecting authorization. All related write paths must obey the same protocol.

If memberships or grants live in an external source, local transactions cannot lock that source. Freshness commitments, revocation validity, and appropriate verification are needed.

## 10. Designing intentional ownership transfers

### 10.1. An illustrative two-step lifecycle

~~~text
Propose transfer from A to B
    → check authority and conditions
    → store PENDING transfer bound to object, tenant, and owner version
    → B accepts or obtains confirmation per policy
    → re-verify execution conditions
    → commit owner=B and transfer=COMPLETED
~~~

While `PENDING`, B does not gain owner permissions merely by having an invitation. A remains the owner per current data, unless policy uses a dedicated restricted state.

Transfer links or codes must bind to the appropriate object, recipient, purpose, and expiration. Possessing a link does not automatically let another account accept on someone else's behalf.

### 10.2. Confirmation must bind to the right proposal

When completing a transfer, the server must verify:

~~~text
Accepting user matches the bound recipient.
Proposal matches tenant and object.
Recipient target was not altered after confirmation.
Proposal is still valid, unused, and unrevoked.
Current owner/version aligns with the proposal.
Authority source and required confirmations remain valid.
Record state allows completion.
~~~

If the initial actor lacked authority to transfer, the recipient's agreement does not automatically legitimize that proposal.

Do not use confirmation for "transfer R1 to B" to execute "transfer R2 to C."

### 10.3. Atomic commit, leaving no gaps

In a single-owner model, completion can happen in one transaction:

~~~text
Lock object and proposal in deterministic order.
Check binding, version, permissions, and conditions.
Set new owner.
Increment ownership_version.
Mark proposal completed/consumed.
Write audit and permission-change outbox.
Commit.
~~~

Do not clear the old owner and commit before assigning the new owner.

In a multi-owner model, adding/removing relationships must protect corresponding invariants, such as preventing an admin action from removing the last ACTIVE owner.

When a mandatory step fails, the owner change, version, proposal, and that attempt's audit/outbox must all roll back per contract.

### 10.4. Creator and participation history remain intact

After an ownership transfer:

~~~text
current owner: B
createdBy: still the original creating actor
material contributors: true history preserved
~~~

If A previously made material edits, A does not automatically become an independent reviewer simply because the current owner is B.

If changing the owner affects an approval or reviewer scope, policy must define how to re-evaluate. Do not wipe decision history or blindly retain every decision without checking dependencies.

### 10.5. Conflicts between edit and transfer

Two commands may run concurrently on an object currently owned by A:

~~~text
If A's edit wins:
    valid change commits before transfer;
    transfer proceeds against new version/policy.

If transfer wins:
    edit must evaluate current permission relationships;
    A can no longer rely on lost ownership.
~~~

A might still hold an independent EDIT permission via a group, depending on policy. Therefore outcomes must evaluate active permission sources rather than simply banning all actions by a former owner.

What is forbidden is using a stale decision based on A's ownership to write against a state where that permission no longer has sufficient grounds.

## 11. Links, signatures, and encrypted ownership data

### 11.1. Encoding does not prove permission

Base64, an opaque string, a hidden field, or an encrypted owner reference does not automatically allow the caller to access an object.

Even when the server decrypts the value, it must still determine what the value means and whether the caller has authority to use it.

### 11.2. Signatures protect content under a specific contract

A server-signed payload can help detect content tampering. Yet it does not automatically prove the ownership relationship remains currently valid.

If the system uses privileged tokens/links, bind appropriate attributes such as:

~~~text
issuer and purpose
actor/recipient or permitted capability type
tenant, object, action
transfer target if applicable
expiration, nonce, and usage/revocation state
version or permission conditions to verify
~~~

Do not use a token confirming ownership at a past point in time to ignore that the object has since changed owners. Do not sign a single field while allowing `objectId` outside that field to be swapped.

Issuer, verification method, and the actual rights granted by the token must be explicitly designed. Client-sent JSON asserting `signed=true` has no value.

### 11.3. Do not let old links expand returned data

If view permissions on a share link differ from owner permissions, the endpoint must enforce the exact permitted set of actions and fields.

A READ token must not work on a transfer or approve endpoint. A transfer link also must not automatically grant read access to full financial records before the caller is authorized per policy.

## 12. Caches, workers, and retries after ownership changes

### 12.1. Caches must not retain former owners' permissions forever

Entities or permission data may be cached, yet decision points must meet revocation freshness commitments.

A stale cache entry "R belongs to A" can allow A continued access after transferring to B. Appropriate versioning, invalidation, or re-verification is needed; adding `userId` to the cache key alone does not prove data is fresh.

Entity caches must preserve tenant boundaries. Responses also depend on action, projection, and recipient permission sources.

Outboxes aid durable change notifications, yet asynchronous downstream consumers do not automatically provide instant effect across all endpoints.

### 12.2. Workers must not trust sent ownerId as evidence

A job requires tenant, `operationId`, resource, and authority source bound from a valid job-creation path.

Do not let a producer send `ownerId=A` and have the worker treat A as the current owner without checking. Also do not "fix" a failed job by reassigning `object.ownerId` back to the caller.

If a job continues after an ownership transfer, execution permissions must follow job policy: locked to a specific operation or re-evaluated. Recording an already-occurred effect differs from requesting permission to create a new effect.

### 12.3. Idempotency protects against duplicates, not as authorization

A committed transfer with a lost response needs a safe lookup/replay path. The same key and same command must not increment ownership version or transfer again.

Receipts must have appropriate tenant/caller/action scoping and check permission to view the result. Former owners must not by default retain full read access to the new object just by knowing the old key.

If the same key has a different `targetPersonId` or `objectId`, content conflict must be detected. Do not use the receipt of a valid transfer to permit transferring a different object.

## 13. Testing ownership parameter tampering

### 13.1. Preparing distinguishable test data

Create inside tenant T1:

~~~text
person-A owns request RA.
person-B owns request RB.
person-E has only EDIT description permission on RA via separate grant.
person-M has create-on-behalf/transfer permissions within a defined scope.
~~~

Create another request RC in tenant T2. Give contents distinct values so misreturned data is detectable, rather than checking IDs alone.

Set up reviewer and business approval permissions separately if testing segregation of duties.

### 13.2. Scenario matrix

| Test action | Outcome to verify |
|---|---|
| A reads RB while sending ownerId=A | B's data is not returned |
| A reads RC in tenant T2, self-asserting tenant/owner | Tenant boundary is not crossed |
| Call path with parent A where request actually belongs to B | URL relationship is not trusted |
| Path ID is RA, body ID is RB | Does not authorize one object and process another |
| Omit ownerId on "mine" endpoint | Does not turn into querying all owners |
| Filter by unauthorized owner | Result set/response follows policy; filter is not used as permission |
| E sends PATCH ownerPersonId=E | Does not alter ownership via edit permission |
| Send owner.id/ownerIds or nested aliases | Does not open relationship-change path through other fields |
| Send different createdByPersonId | Does not alter historical provenance |
| Send isOwner=true or role=OWNER | Does not become owner |
| Normal create with ownerId=B | Does not create on behalf without authority |
| M legitimately creates on behalf of B | Succeeds in right scope; creator still reflects M |
| User with only READ requests transfer | Does not create proposal or permission effects |
| Change targetPersonId after proposal confirmation | Binding mismatch; no transfer |
| Someone else accepts link intended for B | Does not become owner instead of B |
| Proposal is PENDING | Recipient does not yet hold owner permissions |
| Recipient in another tenant or ineligible | Does not transfer through normal endpoint |
| Transfer unexpectedly changes creator/budget account | Blocked or those fields remain unchanged |
| Two transfers from same owner version run concurrently | Old proposals do not arbitrarily overwrite each other |
| Edit and transfer race | Permissions and contents applied in valid order |
| Mandatory audit/outbox fails after owner change | Relationship, version, and proposal roll back |
| Old token/link after ownership transfer | Old integrity does not confer perpetual current authority |
| Cache/worker holds stale owner | Obeys revocation commitments and authoritative sources |
| Replay same key with swapped object/target | Does not reuse result for different command |
| Give up ownership then try approving self-created content | Segregation of duties history is not erased |

Positive tests that are allowed to succeed are equally important. Do not "fix" flaws by breaking legitimate create-on-behalf or transfers required by the product.

### 13.3. Testing self-asserted owner comparison

Call the read endpoint with:

~~~text
actor = person-A
target = RB, currently owned by person-B
owner parameter = person-A
~~~

The result must be denied or not found per the API contract, and the response must not contain RB's contents.

This case directly catches helpers that compare the actor only against the parameter and then load the target unscoped.

Also test swapping only `targetId` while keeping all remaining fields intact. A permission bound to RA must not automatically apply to RB.

### 13.4. Testing field takeover and legitimate behavior

With E as editor:

~~~text
PATCH RA editing only valid description:
    can succeed.

PATCH RA including ownerPersonId=E:
    handled per strict field contract;
    ownership remains unchanged.
~~~

Re-read in a new transaction and verify owner, creator, tenant, budget account, and state were not modified outside the command.

If the contract rejects the whole request containing sensitive fields, the description must also not update from that attempt. Under another contract, verify only the permitted part changed; do not let a success message mask a permission change.

### 13.5. Testing concurrent ownership transfers

Prepare two proposals on the same owner/version:

~~~text
P1: RA from A to B.
P2: RA from A to C.
~~~

Use two independent transactions/connections, coordinating so both commands genuinely race at the ownership check/write point.

After both finish:

- Only changes consistent with ordering and policy committed.
- Stale proposals do not overwrite newer results unchecked.
- Ownership version, proposal status, and audits are consistent.
- At no normal commit point is the owner left empty.
- Notifications/outbox accurately reflect the succeeded change.

If policy allows only one active proposal, test concurrent proposal creation as well. If multiple proposals are allowed, test invalidating/handling remaining proposals once one completes.

### 13.6. Testing rollback and side effects

Inject a failure at a mandatory step after changing the owner inside the transaction, such as audit or outbox writes.

Re-read and verify:

~~~text
owner is still the old owner
ownership version did not successfully increment
proposal has not been consumed as completed
no transfer success event exists
no job runs with new owner permissions from rolled-back attempt
~~~

A request returning an error while still creating an invitation, grant, or job is a defect to catch. Do not inspect status codes alone.

Security/attempt logs may appear separately; distinguish them from audits proving a transfer committed.

### 13.7. Testing other entry points

Repeat key scenarios across batch, import, legacy APIs, support tools, and workers if those paths exist.

Tests need not duplicate every technical detail, yet must prove each side-effect-producing path passes through equivalent authorization and field protection.

A secure primary endpoint does not compensate for a legacy endpoint that still allows arbitrary owner updates.

## 14. Audit trails and safe error responses

Investigation details may include:

~~~text
actual actor and verified tenant
action and target object
current owner from authoritative source
proposed owner/target if appropriate to store
content revision and ownership version
grant/policy/proposal used
outcome: denied / pending / committed / rolled back
reason code and command/operationId
~~~

Requested owner and current owner must be kept distinct. If logs only record `ownerId=A` from the payload, investigators might mistakenly think A actually owned the object.

Do not store tokens, raw secret links, or unnecessary sensitive data. Audit read access must also be scoped.

Rejection responses should not reveal names, emails, or record lists of other owners. Generic messages and reference codes may be used, keeping detailed causes in authorized support channels.

Tracking patterns like cycling `targetId`, sending owner fields to unsupported endpoints, trying aliases, or repeated blocked transfers helps detect abuse. A single invalid client submission does not prove malicious intent.

## 15. Practical scenario: from editor to owner then approving

E has shared permission to edit RA's description, which A created. E is not permitted to transfer ownership or approve this record.

E attempts:

~~~text
1. PATCH RA with valid description and ownerPersonId=E.
2. Call a "my records" endpoint to read additional data.
3. Change createdByPersonId to B.
4. Call approve, expecting to no longer be identified as creator/editor.
~~~

Boundaries that must block:

- The edit command refuses changing owner or creator.
- READ uses true owner/grants, distrusting inputs or an `isOwner` flag.
- Transfers require separate permission and binding to current state.
- Provenance data cannot be rewritten by regular endpoints.
- Approval uses actual authority and participation history.
- No decision, reservation, or payout step is created from an unauthorized chain.

If step 1 is blocked yet step 3 succeeds via an under-protected admin tool, the system still has a bypass. Every place capable of altering permission-meaningful relationships must be reviewed.

If E later receives a valid new grant, that is a new authority source that must be audited; old attempts must not be rewritten as though E had permission from the start.

## 16. Review checklist for ownership parameters

~~~text
Fields/paths/queries with ownership semantics:
Where the actual actor is determined from:
Which source the current owner is read from:
Whether requested owner is a filter, creation target, or transfer target:

Which actions permit changing relationships:
Permissions on source and target:
Tenant boundary and related links:
Fields disallowed from normal updates:
Creator/provenance and history to preserve:

Rules for proposals, recipients, confirmations, and validity:
Locks/versions/constraints protecting writes:
Caches, tokens, workers, and receipts after changes:
Audits and information that must not be disclosed:
Tests for ID substitution, field takeover, concurrency, and rollback:
~~~

## 17. Self-check questions

1. Why can a caller-asserted `ownerId` matching the actor still lead to reading someone else's data?
2. When `ownerId` is a valid filter, which permission sources does the server use to bound results?
3. Do content-editing endpoints have any paths that accidentally update owner/creator/tenant?
4. How do create-on-behalf and transfer differ from directly trusting an `ownerId` input?
5. Can `expectedOwnerId` or `ownershipVersion` replace authorization?
6. Which permissions can an ownership transfer alter without being allowed to alter financial obligations?
7. Why do signatures or encrypted owner references not guarantee current permissions?
8. When transfer and edit run concurrently, which ownership facts are protected through commit?
9. Does creator/editor history remain intact after transfers, revocations, and retries?

The principle to uphold is that **inputs may propose an ownership relationship, while permissions must rest on authoritative relationships and permitted actions**. Every read, update, transfer, and retry must preserve that distinction.
