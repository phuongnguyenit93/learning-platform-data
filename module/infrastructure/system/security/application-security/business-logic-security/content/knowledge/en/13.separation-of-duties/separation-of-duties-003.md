# Creator approver separation

## 1. One person must not self-certify their own work

An creates a disbursement request, then uses the `PAYMENT_APPROVER` permission to approve that exact request. The API checks the role, verifies the case is in pending-approval state, and confirms the amount is within the authority limit, so it accepts.

Each individual check looks reasonable, yet the system missed an invariant: **the creator of a request must not be the approver of that request**.

**Creator approver separation** is the separation of the principal who creates a request or business basis from the independent principal who accepts that request. This pattern is commonly called maker–checker: one party prepares, and another party inspects and decides.

The goal is to reduce the chance of one person creating favorable conditions and then approving them—for instance, self-approving a payment, changing payee details and approving the change, or creating an access request and granting it to themselves.

To protect business logic, you cannot simply hide the approve button in the UI or compare two username strings. You must identify the true creator in the business sense, the true decision-maker, and the exact version of the case being approved; then enforce this rule across every execution path.

After this lesson, you will be able to:

- Distinguish static role separation from per-case non-self-approval checks.
- Identify the creator in on-behalf creation, delegation, import, and automation flows.
- Design identity and provenance data to prevent bypasses via secondary accounts or ownership transfers.
- Enforce independence checks inside transactions and under concurrent requests.
- Test common bypass paths for maker–checker rules.

## 2. Holding an approval role is not enough to approve every case

An organization may allow An both to create requests and to approve colleagues' requests. What is prohibited is An approving a case that An created or is responsible for creating under policy.

This is the distinction between the two forms of separation of duties:

| Form | Illustrative rule | Consequence |
|---|---|---|
| Static separation | No identity may simultaneously hold the creator role and the approver role | Restricted immediately at permission grant time; may suit specialized organizations |
| Dynamic separation | One person may hold both roles but must not approve their own case | Requires checking the relationship to each case at decision time |

Static separation does not automatically close every bypass if the system allows one person to hold multiple unlinked accounts. Dynamic separation also cannot rely solely on roles, because two people with the same role set still have different relationships to each individual request.

A new approval decision must simultaneously satisfy:

```text
authenticated
AND holds current approval permission
AND case is within permitted scope
AND approver is independent of the maker side per policy
AND state, version, and business conditions are valid
```

The no-self-approval rule is a mandatory condition within object-level authorization decisions. It does not replace tenant, department, authority limit, or state machine checks.

### 2.1. Separate business roles clearly

The following concepts may refer to the same person, but they are not synonymous:

- **Creation actor:** the account or service identity executing the create command.
- **Business initiator:** the person initiating the request that the create command represents.
- **Named owner or case owner:** the principal whom the case serves or who is currently assigned to manage it.
- **Basis editor:** the person modifying data that can influence the decision, such as amount or recipient.
- **Approver:** the person actually making the acceptance decision.

For example, an assistant enters the case on behalf of An, while the request belongs to department B's budget. You cannot pick a single `ownerId` field and assume it represents all of the roles above.

Policy must specify which principals are barred from approving. For some processes, only the creator is excluded; for others, both the initiator and material basis editors are excluded as well. Do not implicitly widen or narrow this set in code.

## 3. Define invariants before choosing an implementation

Suppose an internal payment workflow chooses the following policy:

1. The initiator, the actor who creates a case on someone's behalf, and any material basis editor of the version under review must not approve that version.
2. The approver must hold appropriate permissions and limits within the right tenant/scope.
3. If the decision is executed via delegation, both the actual actor and the represented identity must be checked according to the chosen anti-bypass rules.
4. Changing case ownership does not erase creator history.
5. Every decision is bound to the exact approval round and business basis package.

This is an intentionally specific example policy. Another product may choose a different set of excluded people, but must define it with the same level of clarity.

It can be modeled as:

```text
M(basis) = set of identities excluded for participating in creating that basis
R(command) = set of identities to evaluate on the decision-making side

independent ⇔ intersection of M(basis) and R(command) is empty
```

The sets are constructed from authoritative data, never taken directly from an ID list supplied by the client.

### 3.1. Why not just use `creatorId != approverId`?

That condition is useful in a very simple model where each person has one account, there is no on-behalf creation, no delegation, and `creator` is recorded accurately. Once those assumptions fail to hold, two different IDs can still represent the same person.

For example:

| Bypass path | What naive account comparison misses |
|---|---|
| An uses a regular account to create, and an admin account to approve | Two accounts share the same human identity |
| A service creates on behalf of An | `createdBy` is the service, while the initiator is An |
| An transfers owner to Binh and then approves | Current owner is not the creator history |
| Creator uses a delegated context to approve | Acting identity is hidden behind the represented identity |
| An edits the payout account on Binh's case and then approves | Original creator does not reflect who modified the current basis |
| Batch approval checks only the first case | Part of the batch may contain the caller's own case |

What must be protected is independence in the business sense, not merely the syntactic difference between two values in a request.

### 3.2. No self-approval does not stop every fraud

Two people can collude. One person can use another person's account if authentication or account management is weak. Maker–checker reduces one class of risk; it does not by itself prove the content is accurate or that the approver reviewed it thoroughly.

It must be paired with business evidence, identity controls, authority limits, anomaly detection, and appropriate auditing. Never treat "two accounts were involved" as an absolute guarantee of independence.

## 4. Identity model and case provenance

### 4.1. Distinguish accounts from human identities

A model can manage the following layers:

| Concept | Meaning |
|---|---|
| `principalId` | Account or service identity recognized by the authentication mechanism |
| `personIdentityId` | Human identity linked by the organization's system to one or more accounts |
| `tenantMembershipId` | Tenant membership relationship, with current status and scope |
| `delegationId` | Basis authorizing action on behalf of another principal within a defined scope |
| `originContextId` | Reference to the initiation origin verified by the server |

Not every system has human identities separate from accounts. If reliable linking is not yet available, acknowledge that limitation rather than claiming self-approval is blocked across all secondary accounts.

Do not use email, display name, IP address, or a user-entered code as the sole unique human identifier. Those attributes can change, be shared, or be spoofed.

If policy requires resolving human identity and resolution fails, reject or route to a controlled handling workflow. Do not silently fall back to "different account IDs are enough."

### 4.2. What provenance data should be kept?

A case may need:

```text
tenantId
requestId
creationPrincipalId
originalInitiatorIdentityId
creationMode
originContextId
currentOwnerId
currentBasisPackageId
currentApprovalRoundId
version
```

Confirmed provenance fields must not be editable like ordinary attributes. `currentOwnerId` can change through an authorized command, but must never replace `originalInitiatorIdentityId`.

For basis editors, there can be an event ledger or contribution set bound to the version:

```text
requestId + basisPackageId + identityId + contributionType
```

For example, `contributionType` could be initiation, entering on behalf of someone, or editing recipient details. The system builds the excluded-person set based on the contribution types specified by policy.

### 4.3. Identity data changes over time

An employee may be issued a new account, or two accounts may be discovered to belong to the same person. The link to creator history must not be lost simply because the old account was locked.

You can retain a stable person identifier and account links, or an identity-equivalence mapping mechanism with history. When merging or updating mappings, understand the impact on open approval rounds and active identification rules.

Do not rewrite old audit records to pretend the system knew a link before it was established. If a past approval is found to violate policy due to new information, handle it via a separate review or remediation trail.

## 5. Checking independence by case, basis, and action

Suppose An has approval authority in the accounting department but created request `P-100`. Binh has the same authority and sufficient limit. Another person, Chi, has authority in a different tenant.

| Actor | Relationship to `P-100` | Outcome |
|---|---|---|
| An | Creator, holds role and sufficient limit | Rejected as self-approval |
| An's admin account | Same human identity as creator | Rejected under the same rule |
| Binh | Independent, within scope, sufficient permission | May approve if all other conditions pass |
| Chi | Independent but outside tenant | Rejected as out of scope |
| Service without approval permission | Not the creator | Rejected for lacking permission; independence does not grant authority |

### 5.1. The rule must be invoked from every write path

No self-approval must be enforced across web APIs, mobile apps, batch jobs, decision imports, admin tools, and workers capable of recording approvals.

A properly protected endpoint means little if a generic endpoint allows:

```http
PATCH /payment-requests/P-100
Content-Type: application/json

{
  "state": "APPROVED",
  "approvedBy": "another-user",
  "createdBy": "someone-else"
}
```

Do not bind these privileged fields directly into an entity and save it. Approval state transitions must go through the corresponding business command and policy.

### 5.2. Check access before disclosing details

For callers outside the scope, reject without disclosing the creator, amount, or internal structure of the case. For users permitted to view but barred from self-approving, the application can explain the applicable rule.

An error code like `SELF_APPROVAL_NOT_ALLOWED` is helpful for authorized users and auditing. It must not become a way to probe who owns an arbitrary ID.

## 6. On-behalf creation, delegation, and automation

### 6.1. Assistants or APIs creating on behalf

When an assistant creates a request on behalf of An, the system must accurately store both the actor and the initiator/represented person per the business contract.

Clients must not arbitrarily choose `initiatorId` merely to shift responsibility onto someone else. An on-behalf creation command requires verified representation authority, scope, and source data.

In this lesson's illustrative policy, both the assistant entering the request and An belong to the set prohibited from approving that basis. If an organization chooses a different rule, it must be documented and tested rather than inferred from field names.

### 6.2. Approval delegation does not erase creator relationships

Delegation must answer who delegated, who acted, what actions are allowed, over what scope, and within what time window and authority limit.

A creator must not use a delegated context to mask their true acting identity. Nor should an excluded party pass authority through a delegation chain to bypass that same case's independence requirement.

Anti-bypass rules may inspect both the actual actor and the represented person, depending on policy. The system must construct these identities from verified delegation records rather than trusting an `onBehalfOf` field in the request body.

Delegation transfers the ability to perform an action within a permitted scope; it does not by default transfer the right to bypass the no-self-approval invariant.

### 6.3. Services creating cases on a user's behalf

A multi-service architecture may record `creationPrincipalId = payment-service`. If the approver is compared only against this service, every user appears independent.

Initiation context must be propagated and stored through a trusted internal mechanism bound to source, purpose, and scope. An unauthenticated header such as `X-User-Id` is not sufficient evidence.

For example, distinguish:

```text
acting service: payment-service
verified initiator: An
case: P-100

An approves P-100 → still self-approval under policy.
```

A service identity must not erase the requester's accountability simply because the service directly writes to the database.

### 6.4. Fully automated scheduled jobs

If a scheduled job creates cases without a specific human initiator, do not fabricate a `personIdentityId` or treat "no human creator" as meaning any approval method is valid.

A dedicated model is needed for automated sources: creation rules, accountable principal, scope, and independent review requirements. Two credentials belonging to the same workload do not automatically become two independent people.

If the business permits auto-acceptance for a low-risk tier, record it as an automated decision under an explicit policy. Do not forge it as an independent human approval to satisfy a human quorum requirement.

### 6.5. Support mode or impersonation

When support staff operate within another user's context, the true acting identity must be preserved. A UI banner showing "acting as user B" does not turn the support agent into B for accountability purposes.

Sensitive workflows may prohibit approving in this mode or require explicit checks on all parties and representation authority. Never use only the UI-displayed identity to evaluate independence.

## 7. Ownership transfer, basis edits, and opening new rounds

### 7.1. Changing owner does not change creator history

An creates a case, transfers ownership to Binh, and comes back to approve. If the system checks `currentOwnerId != actorId`, the action slips through.

Current owner serves operational work assignment. Creator provenance serves a different invariant. When ownership changes, preserve history and continue checking the policy's excluded-person set.

If policy also prohibits the current owner from approving, add that condition explicitly. Do not use it to replace the creator condition.

### 7.2. Should basis editors count as makers?

This must be decided by policy. For example, someone who changes the amount or payee account may be treated as a maker of the new basis, even if they did not create the initial case.

Do not exclude everyone who added a comment or fixed formatting if those actions are outside the definition of contributing to the basis. An overly broad rule can be used to obstruct colleagues or leave no one eligible to approve.

Classify material edits and record contributions on the server. Every basis-changing operation must increment the relevant revision/version and update provenance data under the same consistency mechanism.

### 7.3. Old approvals do not automatically apply to a new basis

Suppose Binh approves An's case. Then Binh changes the payee. If the approval remains intact, Binh is using an old decision to authorize content they just created themselves.

An easily controllable model freezes the basis package, opens a new round when changes require re-approval, and computes the maker set for the new package. Old decisions remain in history but are not counted toward the new content when policy forbids inheritance.

### 7.4. Cloning and recreating cases

If a clone/import operation is merely a continuation of the same business obligation, provenance must not be lost simply because a new request ID is issued. Preserve appropriate source linkage and apply the chosen anti-bypass rules.

If it is genuinely a new proposal, the maker set should reflect the new process per policy. Do not blindly ban everyone who ever appeared on any source document from approving forever.

The key point is defining obligation and provenance boundaries rather than letting an ID change or file rename determine who counts as independent.

## 8. Command design and Java illustration

An approval command should accept narrow input:

```http
POST /payment-requests/{requestId}/approve
Content-Type: application/json
Idempotency-Key: command-key

{
  "expectedVersion": 12,
  "basisPackageId": "basis-4",
  "note": "Verified against supporting documents"
}
```

The caller must not supply the creator, approver, or identity sets to compare. A delegation reference, if supported by the API, is only an input for the server to verify representation authority.

### 8.1. Service handling a new command

The snippet below illustrates a model where one independent approver is sufficient when other conditions are met. Dependencies are contracts implemented by the application; the code is not a complete application. An idempotency check has already determined this is a new command.

```java
record ApproveCommand(
        long expectedVersion,
        UUID basisPackageId,
        String note) {}

ApprovalReceipt approve(UUID requestId, ApproveCommand command) {
    AuthenticatedActor actor = identity.requireAuthenticatedActor();
    validateInput(command);

    return transactions.required(() -> {
        PaymentRequest request = requests
                .lockByTenantAndId(actor.tenantId(), requestId)
                .orElseThrow(NotFound::new);

        ReviewerContext reviewer = reviewerContexts
                .requireVerifiedCurrentContext(actor);

        approvalPolicy.requireCurrentPermission(reviewer, request);

        if (request.version() != command.expectedVersion()) {
            throw new Conflict("STALE_VERSION");
        }
        if (request.state() != RequestState.IN_REVIEW) {
            throw new Conflict("INVALID_SOURCE_STATE");
        }
        if (!request.basisPackageId().equals(command.basisPackageId())) {
            throw new Conflict("APPROVAL_BASIS_CHANGED");
        }

        MakerSet makers = provenance.requireCompleteMakerSet(
                request.id(), request.basisPackageId());

        separationPolicy.requireIndependent(reviewer, makers);
        businessRules.requireApprovalReady(request);

        decisions.appendUniqueApproval(
                request, reviewer, makers, command.note());

        int changed = requests.markApproved(
                actor.tenantId(), request.id(), request.version(),
                request.basisPackageId(), request.approvalRoundId(),
                reviewer.actualIdentityId());

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        ApprovalReceipt receipt = new ApprovalReceipt(
                request.id(), request.version() + 1, "APPROVED");

        audit.appendApproval(request, reviewer, makers, receipt);
        outbox.appendRequestApproved(request, receipt);
        return receipt;
    });
}
```

The contracts must be faithfully implemented:

- Tenant context is verified; querying by tenant and ID does not replace object-level authorization within the same tenant.
- `ReviewerContext` holds the actual identity and any represented identities to evaluate, never sourced from an unverified request body.
- `requireCompleteMakerSet` never returns an empty set as a success result when provenance is missing or data loading fails.
- `requireIndependent` compares canonicalized identities according to the system's account-linking model.
- `markApproved` predicates on source state, version, basis, and approval round; it never updates by ID alone.
- Decision, update, success audit, and outbox must share the same transaction to achieve atomicity as illustrated.
- Failure in any mandatory write triggers rollback according to the transaction manager contract.

If multiple approvers are required, replace immediately marking the request approved with recording a vote and evaluating quorum. Each counted vote must still pass the exact same independence check against the maker set.

### 8.2. Identity comparison policy

The core logic can be expressed as follows:

```java
void requireIndependent(ReviewerContext reviewer, MakerSet makers) {
    if (!reviewer.identityResolved() || !makers.complete()) {
        throw new Forbidden("INDEPENDENCE_NOT_ESTABLISHED");
    }

    Set<IdentityId> reviewerIds = reviewer.identitiesRequiredByPolicy();
    if (reviewerIds.isEmpty()) {
        throw new Forbidden("INDEPENDENCE_NOT_ESTABLISHED");
    }

    boolean overlap = reviewerIds.stream()
            .anyMatch(makers.forbiddenIdentityIds()::contains);

    if (overlap) {
        throw new Forbidden("SELF_APPROVAL_NOT_ALLOWED");
    }
}
```

Both sets must operate in the same authoritative identifier space. Comparing an account ID on one side against an employee ID on the other may always yield "different" even for the same person.

This function does not itself check roles, limits, or state. It is one component of the overall policy, not the entirety of approval authorization.

## 9. Transactions, concurrency, idempotency, and batching

### 9.1. Protect provenance alongside the basis

A gap can arise as follows:

```text
T1: Reads maker set of current basis; Binh is not present.
T2: Binh edits payout account, but the edit path does not increment parent version.
T1: Binh is recorded as approving against the stale maker set.
```

To prevent this, every operation editing the basis and recording the corresponding maker contribution must participate in the same locking/versioning protocol. You can lock the parent aggregate in the transaction or use optimistic concurrency with a revision covering related changes.

Locking a request row does not automatically lock every child table or external identity store. You must know precisely which data is protected and which write paths follow the same convention.

### 9.2. Do not equate constraints with the full invariant

A unique constraint on `(tenant, approval_round, reviewer_identity)` prevents duplicate recording/counting. It does not prove that the person differs from the creator side.

A simple row-level constraint like `creator_account_id <> approver_account_id` also fails to cover secondary accounts, on-behalf creation, and contributor sets. Use constraints for what can be expressed in the data model, combined with policy and transactions for the remaining relationships.

Provenance fields must be protected at DTOs, domain models, and appropriate data write permissions. Blocking edits on one UI screen is insufficient if an import path can still overwrite them.

### 9.3. Permissions and identity mappings can change

Reading authority inside a transaction does not automatically serialize with permission revocation. Similarly, reading account–person mappings does not freeze an identity merge running in another system.

If very strict consistency is required, change paths and decision paths need sufficiently strong synchronization or version-checked mechanisms. If cache/sync lag is accepted, document that guarantee and test within real bounds.

Do not claim immediate blocking of every self-approval case when the identity system only syncs in batches without additional controls.

### 9.4. Resubmitting after successful approval

When a response is lost, the client may retry. The exact same command must be recognized by idempotency within the proper scope, with a matching fingerprint.

The replay branch does not create a new vote and does not re-execute the state transition. It checks current permission to return the result per contract, rather than demanding the source state still be `IN_REVIEW` like a brand-new command.

Changing the idempotency key does not grant permission to approve one's own case. Decision uniqueness and state preconditions must still prevent business duplication.

### 9.5. Batch approvals must evaluate each object individually

A batch may contain 99 colleagues' cases and one case created by the caller. Checking roles once or checking only the first case misses the violation.

Every item must undergo its own scope, maker, basis, state, and version checks. The API must clearly choose all-or-nothing vs. partial results; it must never silently skip policy on problematic items.

If returning partial results, each decision needs appropriate transaction/idempotency handling. Error details must also avoid leaking out-of-scope cases.

## 10. Multi-level approvals and separating executors

### 10.1. Every counted vote must be valid

If a case requires two approvers, having the creator cast one self-approval vote plus one other person does not satisfy the requirement for two approvers independent of the maker side.

The valid vote set must be filtered by:

```text
matches case, round, and basis
AND valid decision authority per policy
AND independent of the maker side
AND not superseded or invalidated
AND no duplicate identity counted
```

Only then evaluate headcount, roles, approval tiers, and authority limits. Never use `COUNT(approvals)` over the entire history as the sole condition.

If tiers require different people, check independence across tiers. One person holding two roles does not become two people simply because they click on two different screens.

### 10.2. Approver and executor are two separate questions

Separating creator and approver does not automatically require three distinct people for create, approve, and execute. That is an additional rule if business risk demands it.

An example matrix one might choose:

| Relationship | Rule in example |
|---|---|
| Creator and approver | Strictly independent |
| Two approvers when a two-person quorum is required | Strictly different identities |
| Approver and disbursement initiator | Required to differ only if policy specifies |
| Worker confirming external system result | Narrow permission per operation; does not masquerade as a human approver |

Do not infer execution permission solely from being approved. A payment order still requires its own authorization, an accepted basis, and anti-duplicate-execution controls.

### 10.3. Approval must remain bound to the executed content

If the creator can modify the amount after someone else approves and then use the old approval to disburse, the separation mechanism is effectively defeated.

Post-approval actions must reconcile the approved basis against the actual amount, currency, and recipient. Any change requiring re-approval must reopen the workflow per policy; never just leave the `APPROVED` flag set and assume a human verified it.

## 11. Privilege administration, exceptions, and privileged paths

### 11.1. Administrators also have relationships to cases

A system administration role does not grant permission to self-approve by default. If an admin endpoint calls a function bypassing the separation policy, someone with both admin and creator permissions can complete the entire chain alone.

Technical administration must be distinguished from business authority. Data-fix tools, decision imports, and operational tasks need appropriate scope, auditing, and workflows; never treat them as invisible paths outside invariants.

If the threat model includes someone capable of editing the database directly, application-service checks alone cannot stop that person. Write permissions, administrative separation of duties, and corresponding verification/monitoring layers must be assessed rather than claiming application policy protects against every privilege tier.

### 11.2. Exceptions must be defined separately

If the no-self-approval rule is absolute, there is no `force=true` flag to bypass it.

If the organization permits an exception type, separately define who can activate it, under what conditions, case scope, justification, expiration, and additional controls. Record it explicitly as an exception decision rather than falsely logging that normal independence was satisfied.

Post-event review is not equivalent to having an independent person block an action before it occurs. It is a compensating control in a different design, which must be evaluated against real risk.

An "emergency approve" button that the creator can enable themselves does not create separation of duties.

### 11.3. Changing policy is a sensitive action

If a creator can modify the maker set, identity mappings, or policy to legitimize their own pending case, checks at the approval endpoint can still be bypassed.

These changes require separate permissions and audit trails. When policy changes mid-round, define how it applies to open cases; never silently erase conflict relationships or recompute history in a way favorable to the person making the change.

### 11.4. Choose reviewers who are genuinely meaningful

Separating accounts is only part of the picture. Assigned approvers must have sufficient access to inspect the basis and the capability to make decisions in line with their accountability.

Do not create a shared "checker" account and give its credentials to the creator. Nor treat a bot that automatically accepts every maker request as human independence.

## 12. Auditing and monitoring violations

A decision should be traceable to:

- The acting account and resolved human identity.
- The represented identity and delegation basis, if any.
- The initiator, evaluated maker contributions, and provenance-set version.
- The case, tenant, basis, approval round, and before/after versions.
- Policy version and independence check outcome.
- Request/correlation ID and idempotency metadata.

Audits do not need to copy tokens, credentials, or all personal data. Storing controlled references is usually more useful than saving raw bodies containing sensitive information.

Behaviors worth monitoring include repeated blocked self-approvals, owner changes right before approval, multiple accounts of the same person participating in one round, missing initiation provenance in service flows, and unusual exception usage.

These signals must be interpreted in context. Changing an owner may be a legitimate operation; it is not automatically proof of fraud. However, the system must uphold the invariant even before an operator reviews an alert.

Success audits can be written in the same transaction as the decision. Rejection audits need an appropriate mechanism so they are not lost when the business transaction rolls back. Never turn a logging failure into a reason to permit self-approval.

## 13. Testing self-approval bypass paths

### 13.1. Essential scenario matrix

| Scenario | Expectation |
|---|---|
| Creator holds role and sufficient limit to approve own case | Rejected for lack of independence |
| Secondary or admin account of the same creator approves | Rejected when same identity per system model |
| Independent person outside tenant/department | Rejected as out of scope |
| Person without approval role who is not a maker | Rejected; independence does not grant authority |
| Creator transfers owner then approves | Still blocked by maker history |
| Forged `createdBy`, `approvedBy`, or `initiatorId` in body | Does not alter provenance/identity to bypass policy |
| Creator uses delegated context to approve | Does not mask true identity; handled per delegation policy |
| Service creates on user's behalf then that user approves | Initiation relationship is not lost through the service |
| Import missing required provenance | Not allowed to approve by default due to empty maker set |
| Material editor of amount/payee returns to approve | Excluded if policy treats that contribution as basis maker |
| Adding only a comment that does not affect basis | Not excluded beyond what policy specifies |
| Two votes from the same identity via two roles | Not counted as two independent people against policy |
| A maker's vote inside a multi-person quorum | Vote is not accepted/counted toward quorum |
| A batch containing both caller's and others' cases | Checked per case; outcome matches atomic/partial mode |
| Retry after decision has committed | Does not record extra vote or re-execute transition |
| Change idempotency key and resend self-approval | Still blocked by business policy |
| Edit basis concurrently with maker check | Does not approve against stale maker set/basis |
| Link two accounts to same identity while pending | Behavior matches the system's identity-update guarantee |
| Use admin/import endpoint to set approved state | No write path bypasses invariant contrary to policy |
| Edit payee after approval then execute | Does not use old decision for unaccepted new basis |

### 13.2. Checking post-failure effects

A `403` response alone does not prove the case was untouched. After blocking a self-approval, verify there is no new valid decision, no quorum increment, no state change, and no unintended execution operation created.

Conversely, for a valid independent approver, verify the exact basis/round, server-sourced identity, and atomic commit of all mandatory writes. An overly broad policy that blocks everyone is also a bug to catch.

### 13.3. Controlled concurrency testing

Key execution schedules include:

1. Reading makers followed by a basis edit before updating the decision.
2. Two accounts of the same person submitting votes concurrently.
3. An ownership transfer running concurrently with approval.
4. Approval command commits but response is lost, followed by client retry.
5. Permission revocation or identity-mapping change while a decision is in flight.

Tests should control read/write boundaries to trigger specific conflicts. For locks and constraints, test against the target database type used in deployment; mocked repositories do not prove real commit ordering.

### 13.4. Action-sequence testing

Construct command sequences such as:

```text
create → transferOwner → approve
createOnBehalf → approveAsInitiator
create → submit → editPayee → approveAsEditor
create → submit → approveAsOtherPerson → editAmount → execute
create → cloneSameBusinessIntent → approveThroughAlternateAccount
```

Not every step is expected to succeed. After each step, verify the creator–approver relationship and accepted basis remain valid. This approach catches vulnerabilities that appear only when combining multiple endpoints rather than calling each API in isolation.

## 14. Maker–checker design self-review

Before considering the no-self-approval rule enforced, ensure you can answer:

1. Does "creator" mean the account writing the record, the initiator, or which other principals per policy?
2. How are multiple accounts of the same person identified, and what limitations remain in the system?
3. Do on-behalf creation, delegation, intermediary services, and impersonation preserve real identities?
4. Can ownership transfer, cloning, or importing lose relevant provenance?
5. Which modifications make a person a maker of a new basis?
6. Do all approval write paths run the same policy and check the exact basis/approval round?
7. How do transactions protect both the basis and the maker set from concurrent modification?
8. Can batching, retries, or multiple approval tiers miscount one person as multiple people?
9. Are admin paths and exceptions defined, restricted, and traced according to their true nature?
10. Does post-approval execution actually use the exact content that an independent person accepted?

Creator–approver separation means maintaining independence at the level of human identity and business basis throughout the case lifecycle. That rule is only valuable when it cannot be defeated by switching accounts, transferring ownership, routing through a service, or altering content after a decision has been made.
