# Owner identity resolution

## 1. Why can comparing ownerId with userId be wrong?

An application allows users to edit their own expense requests. The developer writes the condition `expense.ownerId == currentUser.id`. The condition looks clear, but it is only correct if both sides use the same identifier space and accurately reflect the business ownership relationship.

In practice, `currentUser.id` may be the subject from an identity provider, while `ownerId` is a membership ID within a tenant. One person may have multiple accounts; a service may create records on behalf of a user; the owner may be a group; or an email address may be used as a key and later reassigned to someone else.

If resolved incorrectly, the system can deny legitimate owners, grant access to unrelated users, or break tenant boundaries.

**Owner identity resolution** is the process of determining an object's owner and related identities from authoritative sources so that policy can evaluate the relationship between the caller and the object.

This process must answer:

- What kind of principal owns the object?
- What does the stored owner reference mean in the system?
- Which internal principal, membership, or business entity does the authenticated identity map to?
- Are any delegation, group, or sharing relationships permitted?
- Is the mapping data still valid, scoped to the right tenant, and unambiguous enough to make a decision?

Correct ownership resolution is one input to authorization. It does not by itself grant the owner permission to bypass the state machine, self-approve, or modify already accepted data.

## 2. Clarifying what owner means in the business model

Do not use a single `ownerId` field to implicitly represent everyone involved with an object.

| Concept | Illustrative meaning | Can it differ from the owner? |
|---|---|---|
| Creating actor | Account or service that sends the create command | Yes, when creating on behalf of someone or importing |
| Initiator / requester | Person who originates the business request | Yes, depending on the record type |
| Current owner | Principal holding the ownership relationship defined by the model | This is the relationship to be determined |
| Assignee | Person currently assigned to handle a task | Yes, task assignment does not necessarily transfer ownership |
| Beneficiary / payee | Party receiving value from the transaction | Yes, does not automatically gain record management rights |
| Approver | Principal who approves according to policy | Yes, typically must be independent from the maker |

For example, a support staff member creates a record for An, the record is assigned to Binh for review, and payment goes to supplier C. You cannot look solely at the account that created the record to conclude who owns it or who is allowed to approve it.

### 2.1. Define per object type

A personal draft may belong to a membership. A department record may belong to a team. An integration resource may be managed by a service account. A shared object may have multiple sharing relationships.

The principal kinds and the permissions that the relationship can support must be clearly specified. "Belongs to a team" does not mean every team member can transfer ownership, delete documents, or approve records.

### 2.2. Creator and owner have different lifecycles

Creator/initiator information is usually provenance data that must be preserved. The current owner may be changed via an authorized command.

If the current owner is used in place of the maker history, someone could create a request, transfer ownership to another person, and then come back to self-approve it. The anti-self-approval rule must check the true provenance specified by policy, not just the current ownership relationship.

## 3. Designing typed and scoped owner references

An owner reference should have explicit semantics, for example:

```text
OwnerReference = tenant + ownerKind + ownerSubjectId
```

Examples of owner kinds an application may support:

| `ownerKind` | What `ownerSubjectId` refers to | Relationship check against caller |
|---|---|---|
| `USER_MEMBERSHIP` | Internal membership within the tenant | Does the caller map to that membership? |
| `TEAM` | Internal team of the tenant | Does the caller have a team relationship satisfying policy? |
| `SERVICE_ACCOUNT` | Managed service principal | Are the service credentials and permissions within scope? |
| `ORGANIZATION` | Defined organizational entity | Does the caller have corresponding representative authority? |

There is no need to support every kind. Fewer kinds with clear semantics are better than an arbitrary string interpreted differently by each layer.

### 3.1. Same ID value with different kinds is not the same principal

`TEAM:42` is different from `USER_MEMBERSHIP:42`. An external subject is also not automatically equal to an internal ID just because they share the same string.

Data types and repository APIs should make this distinction explicit. Using wrappers such as `MembershipId` or `TeamId` helps prevent mistakes in code, though server-side source and binding verification is still required.

### 3.2. Tenant is part of the resolution

A membership or team belonging to tenant A must not be used as the owner for an object private to tenant B merely because the ID exists.

For stored data, an owner registry or appropriate foreign-key relationships can be used to protect the kind and tenant scope. If polymorphic references are used, mechanisms are needed to ensure they do not point to the wrong kind or a nonexistent record.

A foreign key proves the reference exists per schema; it does not by itself prove that the membership is still active or that the caller is authorized to act.

### 3.3. Do not use mutable data as the sole ownership identifier

Email addresses, display usernames, phone numbers, and team names can change or be reused. Do not default to using them as durable ownership keys.

Use internal identifiers with managed lifecycles. Contact or display attributes may assist lookup, but they do not by themselves establish an ownership relationship.

## 4. From login identity to internal principal

### 4.1. Authenticate first, resolve second

Do not resolve an owner from an unverified `userId`, email, or claim in the request body. First, there must be an authentication result from a mechanism trusted by the system.

For federated identities from an identity provider, the key typically requires both issuer and subject under the chosen namespace:

```text
external identity = verified issuer + verified subject
```

Two providers having the same subject string does not mean they refer to the same person. The issuer must also be an accepted source for that flow, with audience, expiration, and token purpose verified according to the authentication contract.

Do not merely parse the token payload and use `sub` as if you already know who is calling.

### 4.2. A verifiable mapping chain

Example for an object belonging to a user membership:

```mermaid
flowchart LR
    A[Verified authentication] --> B[Issuer and subject binding]
    B --> C[Internal principal]
    C --> D[Membership in selected tenant]
    D --> E[Actor identity for policy]
    F[Stored object owner reference] --> G[Owner registry or membership]
    E --> H[Ownership relation]
    G --> H
    H --> I[Action authorization]
```

In a global principal model, an issuer–subject pair can point to an internal principal, which then has memberships in individual tenants. If the system namespaces principals by tenant or realm, the mapping key must include that verified scope.

Do not append a client-supplied realm to construct an arbitrary mapping.

### 4.3. Matching emails do not automatically allow account linking

Two accounts from two sources sharing the same email address must not by default be merged into one principal and inherit all of each other's objects. Emails can change, be recycled, or have different assurance levels across sources.

Account linking requires a proper proof-of-control flow or administrative verification, along with a policy defining what data is merged. Even a verified email claim does not by itself define sharing all resources across two account contexts.

### 4.4. Person identity differs from account identity

To prevent self-approval through a secondary account, the system may need a canonical person identifier. However, object ownership may be designed per individual account or membership.

Do not automatically open read access to all objects across accounts merely because they are known to belong to the same person, if the policy for that object type does not permit such sharing.

Choose the right identifier space for each question: recognizing the same person for independence checks is one task; deciding which account owns or can access data is another.

## 5. Resolution flow and outcomes to distinguish

A flow for a new request can be:

1. Authenticate the principal and any delegation mechanism, if present.
2. Verify the tenant targeted by the request.
3. Load the object within the permitted scope.
4. Read the owner reference from the authoritative record.
5. Resolve the exact owner kind and verify the tenant binding.
6. Determine the relationship between the actor and the owner using trusted sources.
7. Apply the action's policy against the current state and evidence.

Not every step requires a separate query. Appropriate joins or snapshots may be used, provided data sources and trust boundaries remain clear.

### 5.1. Do not collapse every failure into "not the owner"

| Outcome | Meaning | Handling |
|---|---|---|
| Resolution succeeded, matching relationship | Sufficient basis to evaluate ownership | Proceed to action policy checks |
| Resolution succeeded, lacking required relationship | Actor does not satisfy ownership conditions | Deny according to contract |
| Missing required identity mapping | Corresponding internal principal is unknown | Do not allow the action requiring that mapping to proceed |
| Conflicting mappings or invalid multiple results | Data is ambiguous for identifying the principal | Block and remediate data; do not pick randomly |
| Membership no longer active | Current relationship does not meet requirements | Deny or follow an authorized separate workflow |
| Broken or unresolvable owner reference | Object has an ownership source issue | Do not automatically assign caller as owner |
| Identity or relationship store temporarily failing | Cannot evaluate a required condition | Do not fail open; return an appropriate error |

Categorization helps operations distinguish missing permissions from data errors or dependency failures. Public responses should only reveal the level of detail the caller is allowed to know.

### 5.2. An empty owner does not mean everyone is the owner

An object may be unassigned, system-owned, orphaned, or governed by a different sharing mechanism. These states should be explicitly represented.

Do not use `ownerId ?? currentUserId` when reading data to "fix a missing owner." That turns every caller into the owner of an unclassified object.

If there is a mechanism to claim handling or ownership for an unassigned record, that must be an explicit command with conditions and concurrency control, not a side effect of a query.

## 6. Determining the owner on create, create-on-behalf, and import

### 6.1. Creating an object for the caller

If policy specifies that drafts belong to the creator, the server derives the owner from the resolved identity/membership within the tenant. The client does not need to send a privileged `ownerId`.

Example:

```http
POST /tenants/{tenantId}/expense-requests
Content-Type: application/json

{
  "purpose": "Business travel expenses",
  "currency": "VND"
}
```

The server sets the owner, creating actor, and initiator according to the contract. Do not bind an arbitrary owner field if an out-of-contract DTO or payload includes it.

### 6.2. Creating on behalf requires separate authority

When an assistant creates a record for An, verify both the create-on-behalf permission and that the target owner is eligible. Record both the actual acting identity and the represented business principal.

`onBehalfOf` in the body is only the proposed principal to represent, not proof that the caller is permitted to do so.

A support role for updating records does not automatically grant permission to assign ownership to arbitrary accounts. Do not let create-on-behalf authority become an avenue for privilege escalation or shifting accountability onto unrelated people.

### 6.3. Services or jobs creating data

The service principal is the acting party, whereas the business owner may be a user, team, or another kind of principal. The contract must specify this rather than defaulting the owner to the service.

If a service receives a user request, the initiating context must be propagated through a trusted internal mechanism. Do not treat a self-asserted header as sufficient basis for setting the owner.

For automated jobs without a direct human initiator, a system or organizational owner may be used if supported by the model. Do not fabricate a human identity to fill a required field.

### 6.4. Imports and legacy data

An import file containing emails or employee codes does not by itself guarantee correct owner mapping. Authoritative sources, mapping rules, tenant scoping, and handling for unresolvable records are required.

Do not fall back a missing owner to the account running the import. One option is to quarantine records pending verification or assign an unresolved state per policy, while blocking actions that require a clear owner.

Data cleanup workflows must preserve evidence and audit trails for owner fixes rather than rewriting provenance as though the data had always been accurate.

## 7. Ownership is not the entirety of authorization

### 7.1. Owners are not allowed to perform every action by default

Example matrix for an expense request:

| Action | What does ownership support? | Additional conditions required |
|---|---|---|
| View permitted content | Owner may be one basis for permission | Tenant, access state, and sensitive data limits |
| Edit draft | Owner or authorized delegate may edit | `DRAFT` state, version, and allowed fields |
| Withdraw request | May be reserved for the owner per policy | No decision/side effect preventing withdrawal |
| Approve | Ownership does not grant permission; may be a disqualifier | Approval role/scope, no self-approval, limits, and evidence |
| Transfer owner | May require separate administrative authority | Eligible target owner, scope, and acceptance if needed |
| Disburse payment | Ownership does not establish permission | Valid approval, execution authority, and replay protection |

A blanket `isOwner || isAdmin` condition applied across all actions often erodes business semantics. Action-specific policies are required.

### 7.2. Team owners require resolving the specific relationship

If the owner is a team, the actor may be a member, a team manager, or a delegate under a grant. These relationships are not synonymous.

Policy might allow members to view, only the assignee to edit, and another role to transfer ownership. The resolver should provide the substantiated relationship so policy can decide, rather than returning a broad owner flag used for every action.

If nested groups/teams exist, rules are needed for membership sources, freshness, and handling cycles or corrupt data. Do not fail open when a graph traversal error occurs.

### 7.3. Sharing and delegation do not need to masquerade as ownership

Someone granted view or acting-on-behalf access does not have to be the owner. Keeping sharing/delegation relationships separate allows scoping and revocation to be expressed accurately.

Do not temporarily change the owner merely to perform a delegated action, because such a change can affect other policies, caches, and history. The actual acting principal must still be recorded.

## 8. Java illustration for resolving and using ownership

### 8.1. Mapping an authenticated user

The following example uses a global internal principal model with per-tenant memberships. Dependencies represent illustrative contracts, not APIs of a specific library. Branches for services or teams must be designed separately.

```java
record ExternalIdentity(String verifiedIssuer, String verifiedSubject) {}

record ActorIdentity(
        UUID principalId,
        UUID tenantId,
        UUID membershipId,
        long bindingVersion,
        long membershipVersion) {}

ActorIdentity resolveUserActor(
        VerifiedAuthentication authentication,
        UUID requestedTenantId) {

    ExternalIdentity external = new ExternalIdentity(
            authentication.issuer(), authentication.subject());

    PrincipalBinding binding = identityBindings
            .requireUniqueActiveBinding(external);

    Membership membership = memberships
            .requireActiveFor(binding.principalId(), requestedTenantId);

    return new ActorIdentity(
            binding.principalId(),
            requestedTenantId,
            membership.id(),
            binding.version(),
            membership.version());
}
```

`VerifiedAuthentication` must be constructed after proper authentication, not deserialized from the request. `requireUniqueActiveBinding` must handle missing or conflicting bindings by not providing an identity usable for authorization.

The versions in the result indicate the evidence read. They do not guarantee ongoing freshness if held indefinitely or trusted without appropriate verification mechanisms.

### 8.2. Using the owner relationship in a draft edit command

The snippet below illustrates a new command to edit the expense purpose while still in draft. An idempotency layer, if present, handles retries according to its own contract.

```java
DraftReceipt changeDraftPurpose(
        UUID tenantId,
        UUID expenseId,
        ChangePurposeCommand command) {

    VerifiedAuthentication auth = identity.requireVerifiedAuthentication();
    ActorIdentity actor = actorResolver.resolveUserActor(auth, tenantId);

    return transactions.required(() -> {
        ExpenseRequest expense = expenses
                .lockByTenantAndId(actor.tenantId(), expenseId)
                .orElseThrow(NotFound::new);

        ResolvedOwner owner = ownerDirectory.requireKnown(
                expense.ownerReference());
        OwnershipRelation relation = ownerRelations.resolve(actor, owner);

        expensePolicy.requireCanEditDraft(actor, relation, expense);
        expense.requireState(ExpenseState.DRAFT);
        expense.requireExpectedVersion(command.expectedVersion());

        int changed = expenses.updateDraftPurpose(
                actor.tenantId(), expense.id(), expense.version(),
                expense.ownerReference(), command.validatedPurpose());

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        DraftReceipt result = new DraftReceipt(
                expense.id(), expense.version() + 1);
        audit.appendDraftChanged(actor, owner, relation, expense, result);
        return result;
    });
}
```

Key contracts to note:

- The owner is read from the server-side record, not from a client-supplied `ownerId`.
- `requireKnown` checks the owner kind, tenant, and corresponding registry reference; simply "knowing who the owner is" does not authorize the actor.
- `ownerRelations.resolve` uses trusted relationship sources rather than comparing strings across different namespaces.
- Policy evaluates the action, tenant, relationship, and required current conditions.
- The update binds tenant, ID, version, state, and the corresponding owner/ownership basis as implemented.
- Any ownership change affecting decisions must increment a version or use an equivalent concurrency mechanism.
- Success audit and the update must share the same transaction if atomicity is a system requirement.
- An actor snapshot read before the transaction is not automatically frozen; the freshness of memberships, mappings, and relationships must be protected as described in section 10.

The code illustrates the necessary boundaries. Method names like `requireKnown` do not replace real check implementations or integration tests.

## 9. Owner changes and identity lifecycle

### 9.1. Transferring ownership is a conditional command

An owner transfer command must verify that the executing actor has authority, the target owner matches the tenant/kind, the object state allows transfer, and relevant business constraints hold.

If accepting ownership entails responsibility, an acceptance step or approval workflow may be required by policy. Do not assume anyone can push a record onto an arbitrary recipient.

The ownership/aggregate version must be incremented, and dependent grants, tasks, or decisions must be handled. Do not just swap an ID while keeping all cached authorization conclusions intact.

### 9.2. New ownership does not erase prior provenance

Preserve the creator, initiator, and material contributors according to business needs. Transferring ownership does not automatically clear the anti-self-approval constraint for someone who previously prepared the basis.

If changing the owner alters content that requires approval, apply the corresponding basis/approval-round rules. Do not let an old approval implicitly cover new content.

### 9.3. Renames, email changes, and account reassignment

Changing display attributes should not cause loss of ownership if internal identifiers remain intact. Conversely, a new person receiving an old email address must not automatically inherit objects belonging to the previous person.

Do not reuse durable owner identifiers for another principal. If an account is deleted, historical references or appropriate tombstone/surrogate records may need to be retained so audits do not change meaning.

### 9.4. Account linking and unlinking

When merging or splitting accounts, determine which ownerships are transferred, which relationships are linked solely for authentication, and which permissions need re-evaluation.

Do not simply update a login table and assume all resources become shared. Conversely, do not delete mappings in a way that makes creator history untraceable.

Recovery or mapping-repair workflows are sensitive operations: a wrong mapping can hand numerous objects to an unrelated person even if every endpoint checks ownership faithfully against that mapping.

### 9.5. Inactive owners

A disabled membership does not mean the object is unowned and free for the next caller to claim. Handover, archiving, or a separate administrative process may be required.

Preserving the historical owner and holding current access rights are two different things. An administrator handling orphaned objects also requires explicit authority and auditing rather than relying on a broad fallback.

## 10. Consistency, race conditions, and caching

### 10.1. Do not use stale resolution results for a new owner

A dangerous execution schedule:

```text
T1: Reads owner as An and confirms An can edit.
T2: Transfers owner to Binh and commits.
T1: Updates the object by ID alone, still relying on the old relationship.
```

Locks or matching version/owner predicates are needed so decisions do not apply to a different snapshot. If ownership lives in a separate relationship table, every path modifying the relationship must participate in the same protocol.

### 10.2. Group relationships and mappings can also change

Locking the object row does not automatically lock team memberships, account mappings, or principal states. Reading them inside a transaction also does not automatically serialize with an external identity store.

If very strict revocation effectiveness is required, relationship-change paths and execution paths must have sufficiently strong synchronization or version checks. If bounded lag is acceptable, define the bounds and test against that guarantee.

### 10.3. Caches must preserve namespace and freshness

Distinguish login-mapping caches, owner-reference caches, group-relationship caches, and authorization-decision caches. Each has different dependencies.

Cache keys or validity predicates may need tenant, principal kind, issuer–subject or internal principal, owner reference, resource version, and relationship-source version.

Do not use a global `email -> owner` or `id -> isOwner` without context. Account linking, ownership transfer, group changes, and membership revocation can all invalidate cached results.

TTL alone does not guarantee immediate revocation. Cache hits may only be used within defined freshness bounds; identity store failures must not allow using a stale relationship indefinitely.

### 10.4. Command retries and permission to receive results

After a command succeeds, the owner may change before a replay arrives. Do not return sensitive results solely because the client holds an idempotency key.

The replay branch checks current permission to receive the result per contract, without re-executing the mutation or requiring the old source state as if it were a new command. Idempotency keys also need proper tenant/principal/action/object namespacing.

## 11. Intermediary services, workers, and related resources

### 11.1. Preserve acting identity and delegation basis

When a service calls on behalf of a user, distinguish the service's credentials from the verified initiating identity. Do not let broad service privileges replace checking the owner of the target object.

A message containing `ownerId` does not by itself prove the sender is allowed to act for that owner. Consumers need an explicit source contract, tenant scope, command type, and execution basis.

### 11.2. At what point in time do workers use ownership?

A job created when An was the owner but executed after transfer to Binh needs a specific rule: check current permissions, or execute an already accepted, scoped command?

Both approaches require explicit design. Do not use an old ownership snapshot as perpetual authorization, and do not silently drop a committed operation merely because the current relationship changed.

### 11.3. Callbacks must not pick their own owner

For external callbacks, the link to the object/operation must be verified server-side. The sender must not be able to change the owner simply by supplying `userId`, email, or tenant in the payload.

Authenticating the callback source does not replace verifying the operation, integration account, and business attributes. A valid event for another object must still not affect the current object.

### 11.4. Files, child lines, and exported results

Permissions on an attachment or child line item must be determined by its relationship to the parent object and the corresponding policy, not by filename or user ID in the URL.

If a resource has its own owner or separate sharing, model that explicitly. Do not assume the owner of one record can access every resource sharing the same reference string, or download all sensitive documents belonging to other team members.

## 12. Denial behavior and auditing

Insufficient resolution basis must never lead to unauthorized mutations. Internally distinguish lacking an ownership relationship, missing mappings, broken references, and dependency failures.

Responses may return `403`, `404`, or an appropriate service error depending on the situation and disclosure policy. Do not return the true owner's information for an object the caller is not allowed to know about just to explain why they are not the owner.

### 12.1. Audits must show what the system relied on

Useful information includes:

- Authenticated principal and binding reference used.
- Actor's tenant/membership and related versions.
- Object's owner reference, owner kind, and version.
- Direct, team, sharing, or delegation relationships evaluated by policy.
- Action, outcome, and internal reason code.
- Actual acting party and represented party where applicable.

Do not log tokens, secrets, or full personal profiles. Controlled references are usually sufficient for traceability.

### 12.2. Mapping edits must have their own audit trail

Because mappings feed into many decisions, changing them requires appropriate authorization and auditing. Do not let a contact-info update API simultaneously alter login bindings or owners without separate checks.

If an erroneous mapping is discovered to have been used, retain the correction trail and assess affected actions. Do not rewrite history to erase the basis the system actually used.

### 12.3. Do not lose denial trails due to rollback

Success audits can share a transaction with the change. Denial audits need an appropriate mechanism so they do not vanish when the business transaction rolls back.

A logging failure must never become a reason to allow someone without established ownership to proceed with an action.

## 13. Testing owner identity resolution

### 13.1. Fixtures must span multiple identifier spaces

Create two issuers with the same subject string mapping to different principals; one person with multiple validly linked accounts; two tenants with different memberships; direct owners and team owners.

Include accounts sharing an email without a link relationship, disabled memberships, invalid owner references, and service-created-on-behalf cases. Keep fixtures faithful to the system model; intentionally malformed data should be clearly marked.

### 13.2. Scenario matrix

| Scenario | Expected behavior |
|---|---|
| Body spoofs `userId`, email, or owner | Does not replace server-side identity and references |
| Unverified token containing owner's subject | Not used to resolve an authoritative actor |
| Two issuers with the same subject | Identities are not conflated |
| Two accounts sharing an email without linking | Ownership is not automatically shared |
| New account receives a recycled email | Does not inherit previous holder's objects |
| Legitimate user changes display name/email | Does not lose ownership solely from display attribute changes |
| Membership A used for tenant B object | Cannot cross tenant boundaries |
| `TEAM:42` and `USER_MEMBERSHIP:42` | Not treated as the same owner |
| Team member lacking specific action permission | Not permitted solely due to team membership |
| User with view grant who is not owner | Can view within grant; cannot transfer owner or approve |
| Create-on-behalf without delegation basis | Cannot set target owner unauthorized |
| Service creates on behalf of user | Preserves true owner and initiator rather than collapsing to service |
| Null owner or broken mapping | Does not fall back owner to the caller |
| Creator transfers owner then approves | Anti-self-approval constraint from provenance remains intact |
| Owner transfer concurrent with edit command | Does not update based on stale relationship violating guarantees |
| Team membership revoked or account unlinked | Caches/effective permissions update per guarantee |
| Replay after losing permission to receive result | Does not leak old response solely from knowing the key |
| Valid owner, valid action and state | Legitimate flow still succeeds |

### 13.3. Verify both resolution outcomes and side effects

Unit tests suit namespace mapping and relationship policies. API tests must check tokens, tenant routes, and DTOs across real boundaries; integration tests must verify reference constraints, transactions, and versions.

After a blocked attempt, verify no unintended changes to owner, state, basis, sharing permissions, or operations occurred. Do not merely assert that a resolver function was called.

For concurrent owner/relationship changes, coordinate read–write schedules using appropriate synchronization points. For expiry/caching, use controllable test time sources rather than relying on random sleeps.

### 13.4. Positive tests to catch cross-namespace comparisons

Include a scenario where the external subject is completely different from the membership ID yet validly maps to the owner. The permitted action must succeed.

This test catches implementations that directly compare two strings of different kinds, which might reject everyone while still passing all negative tests.

## 14. Design self-review

Before using ownership to authorize an action, make sure you can answer:

1. Is the owner of this object type an account, membership, person, team, or another principal?
2. Does the owner reference have an explicit kind and tenant?
3. How is the login identity authenticated and mapped, using what key and from what source?
4. Could an email, display name, or client-supplied ID accidentally become proof of ownership?
5. Do account linking, create-on-behalf, and intermediary services preserve both the acting party and the business principal?
6. Does policy distinguish ownership, sharing, delegation, and per-action permissions?
7. How are missing, disabled, or unresolvable owners handled?
8. Does transferring ownership preserve maker history and properly invalidate dependent decisions/caches?
9. Do transactions and relationship sources uphold guarantees under concurrent changes?
10. Do tests prove both that legitimate principals can exercise their rights and that others cannot hijack the object?

Proper owner resolution means determining the ownership relationship from authoritative identities and references within the right business scope. That relationship may only be used alongside action policy, state, and appropriate consistency mechanisms; it must never be inferred from a self-asserted ID, email, or claim.
