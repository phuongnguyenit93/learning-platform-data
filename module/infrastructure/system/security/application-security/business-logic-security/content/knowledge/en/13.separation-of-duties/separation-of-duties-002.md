# Requester reviewer separation

## 1. The rule to protect is reviewer independence

**Requester reviewer separation** requires that the reviewer of a request be independent of the party behind creating that request, according to the scope defined by business policy. Another familiar name is the maker–checker principle.

In the **Separation of Duties** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this is a business invariant: holding the `REVIEWER` role is not enough to allow someone to review a request they created or are responsible for on the requesting side.

The goal is to reduce the risk of a single principal creating and legitimizing an action on their own, such as submitting a purchase request with an altered price, granting themselves privileges, or self-approving a refund. NIST describes separation of duty as the principle of avoiding giving a single person enough privileges to abuse a system on their own; enforcement can be role-based or evaluated at access time. [NIST: Separation of Duty](https://csrc.nist.gov/glossary/term/separation_of_duty).

The running example is a purchase request. The illustrative policy in this lesson specifies:

- A request in `PENDING_REVIEW` requires a decision from an independent reviewer to conclude the review round.
- The reviewer must have permissions on the exact request and the exact tenant, meaning the organizational scope owning the data.
- The business requester, actual creator, submitter, and material content editors all belong to the maker side.
- Those individuals must not `APPROVE` or `REJECT` using the reviewer function throughout the lifecycle of the same request. A requester wishing to withdraw the request uses a separate action per policy.
- Participation history is not erased when changing the assignee or resubmitting for review.
- The primary implementation model only accepts reviewers who are verified direct human users; delegation is discussed separately as it requires additional conditions.

This is an example policy with an explicit scope, not a requirement that every system treat every editor as a maker. In real implementations, an organization must choose who falls within the conflict scope and for what timeframe.

## 2. Why two roles do not necessarily create two independent people

### 2.1. Functional permissions and separation of responsibilities differ

RBAC can answer "does this person have the review function?". The rule we are studying must also answer "is this person allowed to review **this specific request**?".

```java
// Insufficient: only knows the caller has the review function.
if (actor.hasRole("REVIEWER")) {
    approve(requestId);
}
```

One person may legitimately create request A and review request B submitted by a colleague. Prohibiting everyone with the `REQUESTER` role from holding the `REVIEWER` role can be overly rigid, whereas granting both roles without checking the relationship to the object enables self-approval.

| Control | What it protects | Limitation |
| --- | --- | --- |
| Role allowed to create requests | Permission to use the creation function | Does not determine who may approve each individual request |
| Role allowed to review | Permission to use the reviewer function | Does not stop a requester from using the reviewer role on their own request |
| Role combination restrictions | Separates certain responsibilities at permission assignment | May be unsuitable when the same person can perform both duties on different objects |
| History and object-relationship checks | Prevents the same principal from standing on both sides of a protected request | Depends on complete identity and history data |

In requester–reviewer designs, dynamic checking at action time paired with object-level historical data is usually required. Simply switching active roles within a session does not erase the fact that the person previously created or edited the request.

### 2.2. Enforce on the backend across all invocation paths

Hiding the "Approve" button is a UX aid. Users can still call the API directly, use mobile apps, submit batches, or go through admin tools.

OWASP emphasizes checking permissions on every request and verifying authorization for the specific object accessed; the relationship between principal and object is crucial data beyond roles. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

The invariant enforcement point should sit close to the application service or domain operation producing the decision, so controllers, jobs, and adapters all share the exact same rule. Checking at an API gateway is insufficient if the gateway lacks authoritative maker history.

## 3. Identifying the right people on both sides

### 3.1. Different accounts may still be the same person

Do not compare only display emails, usernames, or two access tokens. Those values can change, have multiple aliases, or belong to multiple accounts owned by the same individual.

In this lesson, `person_id` is the canonical human identity within the identity domain trusted by the system. `account_id` is the authenticated account. Two accounts `A1` and `A2` mapped to the same `person_id = P` do not create two independent people.

The mapping source must have controlled governance, such as an HR directory or a trusted identity service. Do not accept a `person_id` in the request body or a self-declared client header and use it to prove independence.

If the system only knows two distinct account IDs without reliable evidence linking real humans, the check only guarantees different accounts. It should not be described as an absolute guarantee of two independent humans.

### 3.2. Technical creator vs. business requester

An assistant creates a request for a department head. In that case, there may be:

| Identity | Example | Meaning |
| --- | --- | --- |
| Business requester | Department head An | The person named as responsible on the requesting side |
| Actual creator | Assistant Binh | The person who entered/created the content |
| Submitter | Binh or another authorized person | The principal who submitted the request into the review workflow |
| Material content editor | Someone changing the vendor or unit price | A principal who can influence the outcome under control |
| Execution account | Login account or helper service | Technical trace; not automatically an independent human identity |

Under the example policy, neither An nor Binh may review that request. Comparing the reviewer only against `created_by_account_id` misses An; comparing only against the named requester misses Binh.

### 3.3. Changing assignment does not change history

A "current assignee" field can change for operational routing. It must not be used in place of the history of who stood on the maker side.

For example, An creates a request and reassigns it to Chi. If the backend only compares the reviewer against the current assignee, An could become the reviewer of their own request. Historical maker identities must be preserved, while assignment is a separate relationship.

In the main policy of this lesson, the original requester is not overwritten as a way to clear conflicts. If the business allows changing the requester, the new requester is added to the maker set; the old requester remains in history for the chosen scope.

### 3.4. Missing evidence does not mean no conflict

A legacy record imported with `created_by = NULL` does not prove the reviewer is independent. It proves the system does not know enough.

For processes requiring strict human separation, requests missing history must be blocked from the normal automated path and routed to a controlled enrichment/verification step. Never use a shared service account or a default UUID to turn "unknown creator" into "different from reviewer."

## 4. Expressing the invariant with sets of principals

Let `M(request)` be the set of individuals on the maker side according to policy. In the example:

```text
M(request) = business requester
             ∪ actual creator
             ∪ submitter
             ∪ material content editors.
```

For a direct human reviewer, `R(decision)` contains only the actual reviewer. If delegation is supported, this set may also include the represented person and other accountable principals per policy.

Separation of responsibilities condition:

```text
M(request) ∩ R(decision) = ∅
```

That condition must accompany all other preconditions:

```text
Allow new decision
    = principal properly authenticated
    AND authorized to act on the exact tenant/object
    AND assigned or eligible as reviewer per policy
    AND round and content are currently valid
    AND maker data is sufficiently trustworthy
    AND empty intersection between maker side and reviewer side.
```

`reviewer != requester` is only the minimal case when the business truly has just two identities to compare. It fails to cover creating on behalf of others, editing content, and complex representation relationships.

### 4.1. Choosing the history scope deliberately

Systems may choose different scopes:

- The entire request lifecycle, as in this lesson's example.
- Only the current approval round or current content revision.
- A specific conflict window or specialized data scope.

There is no single choice for every business domain. A narrower scope must explain why closing a round and reopening it does not let a maker erase their trace to become a reviewer. A broader scope must also appropriately handle people who only edit data that does not affect the decision.

### 4.2. Classifying material edits

In the example, modifying unit price, quantity, vendor, payout account, or payment terms is a business-significant edit. Fixing formatting typos may be treated differently by policy.

The backend determines edit classification from the fields that actually changed, never trusting an `is_minor_edit = true` flag sent by the client. If users can self-label edits as minor, a maker can change the price while avoiding being added to the conflict set.

## 5. Bypass paths to address in the design

| Bypass method | Why naive checks fail | Required control |
| --- | --- | --- |
| Using a second account | Different account IDs but the same person | Canonical identity mapping from a trusted source |
| Creating on behalf of a named owner | Checks only against creator or only against requester | Record both the actor and the business requester |
| Reassigning then self-approving | Current field overwrites history | Separate assignment from maker history |
| Editing price then having someone else submit | Records only the final submitter | Record material content editors per policy |
| Self-assigning as reviewer | Reviewer list treated as sufficient authority | SoD must still be checked at final decision time |
| Switching to an admin role | `isAdmin` branch bypasses the invariant | Admin privileges do not create business independence |
| Using delegation to approve one's own request | Compares only the clicker or only the delegator | Check the full set of represented principals per policy |
| Calling bulk/import/job endpoints | Only the main controller has the check | Share one operation that enforces the invariant |
| Recreating an identical request via a service | Human history is lost when crossing systems | Preserve provenance and control on-behalf creation; never count a service as an independent human reviewer |
| Submitting a review while maker data is changing | Check and write occur at two unprotected points | Transaction, versioning, and a shared locking protocol |

Separating requester and reviewer does not completely prevent two people from colluding. It creates friction and accountability; high-risk workflows may also require authority limits, multi-party checks, and behavioral monitoring. Reviewer accounts must also be protected from takeover.

## 6. A data model that preserves conflict history

### 6.1. Current data and participation data have distinct responsibilities

The illustrative model uses:

- `purchase_request`: current content, state, current review round, and versions.
- `request_maker_participation`: evidence that a person participated on the maker side; recorded relationships must not be deleted arbitrarily.
- `request_review_decision`: the reviewer's decision bound to the exact round/content and maker-set version that was checked.

`content_version` increments when decision-affecting data changes. `row_version` increments when state or control metadata changes. `review_round_no` increments when a new review round begins, even if policy permits resubmitting unchanged content.

`maker_set_version` increments when the maker relationship set is appended to. Each relationship records the version at which it was added. This makes it possible to determine the maker set known at the moment a decision was accepted, rather than interpreting history solely from current state.

### 6.2. Illustrative PostgreSQL schema

```sql
CREATE TABLE purchase_request (
    tenant_id                uuid NOT NULL,
    id                       uuid NOT NULL,
    requester_person_id      uuid NOT NULL,
    created_by_account_id    uuid NOT NULL,
    state                    varchar(32) NOT NULL,
    content_version          bigint NOT NULL DEFAULT 1,
    row_version              bigint NOT NULL DEFAULT 0,
    review_round_no          bigint NOT NULL DEFAULT 0,
    review_snapshot_hash     varchar(64),
    review_policy_version    varchar(128),
    maker_set_version        bigint NOT NULL DEFAULT 0,
    maker_history_verified   boolean NOT NULL DEFAULT false,
    PRIMARY KEY (tenant_id, id),
    CHECK (state IN (
        'DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED'
    )),
    CHECK (content_version > 0 AND row_version >= 0),
    CHECK (review_round_no >= 0 AND maker_set_version >= 0),
    CHECK (
        review_snapshot_hash IS NULL
        OR review_snapshot_hash ~ '^[0-9a-f]{64}$'
    ),
    CHECK (
        state = 'DRAFT'
        OR (
            review_round_no > 0
            AND review_snapshot_hash IS NOT NULL
            AND review_policy_version IS NOT NULL
        )
    )
);

CREATE TABLE request_maker_participation (
    tenant_id                    uuid NOT NULL,
    request_id                   uuid NOT NULL,
    person_id                    uuid NOT NULL,
    participation_kind           varchar(32) NOT NULL,
    added_in_maker_set_version   bigint NOT NULL,
    recorded_by_account_id       uuid NOT NULL,
    recorded_at                  timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, request_id, person_id, participation_kind),
    FOREIGN KEY (tenant_id, request_id)
        REFERENCES purchase_request (tenant_id, id),
    CHECK (added_in_maker_set_version > 0),
    CHECK (participation_kind IN (
        'REQUESTER', 'CREATOR', 'SUBMITTER', 'MATERIAL_EDITOR'
    ))
);

CREATE TABLE request_review_decision (
    tenant_id                  uuid NOT NULL,
    id                         uuid NOT NULL,
    request_id                 uuid NOT NULL,
    review_round_no            bigint NOT NULL,
    content_version            bigint NOT NULL,
    reviewed_snapshot_hash     varchar(64) NOT NULL,
    reviewer_person_id         uuid NOT NULL,
    reviewer_account_id        uuid NOT NULL,
    choice                     varchar(16) NOT NULL,
    maker_set_version          bigint NOT NULL,
    identity_mapping_version   varchar(128) NOT NULL,
    policy_version             varchar(128) NOT NULL,
    decision_at                timestamptz NOT NULL,
    command_id                 uuid NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, request_id, review_round_no),
    UNIQUE (tenant_id, command_id),
    FOREIGN KEY (tenant_id, request_id)
        REFERENCES purchase_request (tenant_id, id),
    CHECK (choice IN ('APPROVE', 'REJECT')),
    CHECK (review_round_no > 0 AND content_version > 0),
    CHECK (maker_set_version > 0),
    CHECK (reviewed_snapshot_hash ~ '^[0-9a-f]{64}$')
);
```

This schema models a workflow where a single decision concludes each round. Uniqueness on `(tenant_id, request_id, review_round_no)` does not fit verbatim if the business requires multiple reviewers in the same round; in that case, multiple decisions must be modeled along with corresponding independence and quorum checks.

The `maker_history_verified` flag does not prove history is accurate on its own. It is a control state managed by the verification workflow. On submission, the backend still needs to check that required relationships, the correct requester, and appropriate identity sources are present. Clients must not modify this flag or the control versions.

Tenant-scoped foreign keys protect data integrity, but this schema does not on its own express "the reviewer does not appear in the maker table." A `CHECK` constraint over only two columns of the decision row also cannot cover the entire participation set. Cross-table invariants must be enforced by database operations/protocols designed for them.

Snapshot, policy, and version bindings must come from server data. The snapshot store must retain the actual content or an immutable reference, not merely a hash with no underlying data left for verification.

### 6.3. Every maker-side change must be recorded atomically

When creating, submitting for review, or editing material content:

1. Lock the `purchase_request` row by tenant and ID.
2. Verify action authorization and the actual principals involved.
3. Insert non-existent maker relationships, issuing a new `maker_set_version` whenever the relationship set changes.
4. Update content/version and state accordingly within the same transaction.
5. Record an audit entry for the change; never commit new content without the identity of the person who produced that change.

One person editing multiple times does not need to count as multiple makers. The relationship can store the first participation for conflict checking; content change audits still store specific actions as needed for investigation.

## 7. Checking and recording decisions in the same transaction

### 7.1. A locking protocol protects absence checks as well

Checking "reviewer is not found in the maker set" is a check over a mutable set. Merely reading the maker table while another transaction updates the request creates a window where data can change.

In the example, every path that adds a maker, edits content, submits for review, or records a decision locks the parent `purchase_request` row first. Only after acquiring the lock does it read state, bindings, and the maker set to check.

```mermaid
flowchart TD
    A[Verified human identity] --> B[Lock request by tenant and ID]
    B --> C[Check permissions and idempotency]
    C --> D[Verify round and content]
    D --> E[Read trusted maker history]
    E --> F{Is reviewer in maker set?}
    F -->|Yes| G[Reject reviewer decision]
    F -->|No| H[Record decision and change state in same transaction]
```

PostgreSQL holds row locks from `SELECT ... FOR UPDATE` until the transaction ends and blocks conflicting writers/lockers on the same row. However, locking the parent row does not substitute for ensuring every writer to child tables follows the prescribed protocol. [PostgreSQL: Row-level locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

The example below assumes `READ COMMITTED` isolation, reading the maker set after acquiring the parent lock, and updating the parent's `row_version` on all related changes. Under different isolation levels or serialization/deadlock retry loops, verify how reads behave and always re-run all checks from the start on each retry attempt.

### 7.2. Java application service skeleton

This skeleton uses Spring's `TransactionTemplate`. The repositories and data types are illustrative contracts, not a complete copy-paste runnable application.

```java
public ReviewReceipt review(ReviewCommand cmd, TrustedActor actor) {
    // Do not accept self-declared person_id; main model disallows delegate/service review.
    TrustedHuman reviewer = identities.requireVerifiedDirectHuman(actor);

    return transactions.execute(tx -> {
        PurchaseRequest request = requests.lockByTenant(
            actor.tenantId(), cmd.requestId());

        access.requireCanReadReviewContext(actor, request);

        IdempotencyClaim claim = idempotency.claim(
            actor.tenantId(), actor.accountId(), "REVIEW_REQUEST",
            cmd.idempotencyKey(), fingerprints.review(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        access.requireReviewerPermission(actor, request);
        request.requirePendingReview();
        request.requireExpectedReview(
            cmd.reviewRoundNo(),
            cmd.expectedContentVersion(),
            cmd.reviewedSnapshotHash());

        MakerSet makers = participation.readVerifiedForLocked(request);
        makers.requireCompleteFor(request);

        if (makers.personIds().contains(reviewer.personId())) {
            throw new RequesterReviewerConflictException();
        }

        reviewerPolicy.requireAssignedOrEligible(reviewer, actor, request);
        Instant decisionAt = databaseClock.currentInstant();

        ReviewDecision decision = ReviewDecision.accepted(
            UUID.randomUUID(), request,
            reviewer.personId(), actor.accountId(), cmd.choice(),
            makers.version(), reviewer.mappingVersion(),
            decisionAt, claim.commandId());

        decisions.insert(decision);
        requests.applyReviewDecisionOrThrow(
            request, reviewer.personId(), makers.version(), cmd.choice());

        outbox.appendReviewDecisionRecorded(decision);

        ReviewReceipt receipt = ReviewReceipt.from(decision);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Key contracts:

- `TrustedActor` is already authenticated and bound to the right tenant. `TrustedHuman` carries an account–person mapping confirmed by a trusted source, along with the version/reference needed for investigations.
- `readVerifiedForLocked` does not treat an empty list as proof of no conflict. It checks the verification status and mandatory maker relationships of the request.
- `requireReviewerPermission` checks functional and object-level permissions; `requireAssignedOrEligible` checks assignment/authority limits and other policy conditions. Holding a broad role does not bypass maker checks.
- `fingerprints.review` includes request ID, round, content version, snapshot hash, choice, and other business fields if added. Same key with a different fingerprint is rejected; claiming uses durable concurrency control.
- `ReviewDecision.accepted` takes content, policy, and version bindings from the locked request, never taking reviewer or policy values self-declared by the client.
- `applyReviewDecisionOrThrow` uses appropriate state/version/round predicates and requires exactly one modified row. In the example policy, `APPROVE` transitions to `APPROVED`; `REJECT` transitions to `REJECTED`.
- Decision, new state, outbox, and idempotency result participate in the same transaction. Any storage error must roll back everything; never return success before the transaction completes.

Permission to read the old receipt is checked before the replay branch. Condition checks for a **new decision** sit after replay, because the current state or relationships may differ from when the old decision was accepted. Replay only returns the old evidence; it does not create a new review action.

### 7.3. Additional database update predicate

For a direct reviewer, the final update can also guard against the reviewer appearing in the maker set:

```sql
UPDATE purchase_request p
SET state = :target_state,
    row_version = row_version + 1
WHERE p.tenant_id = :tenant_id
  AND p.id = :request_id
  AND p.state = 'PENDING_REVIEW'
  AND p.row_version = :expected_row_version
  AND p.content_version = :expected_content_version
  AND p.review_round_no = :expected_round_no
  AND p.review_snapshot_hash = :expected_snapshot_hash
  AND p.maker_history_verified = true
  AND p.maker_set_version = :checked_maker_set_version
  AND NOT EXISTS (
      SELECT 1
      FROM request_maker_participation m
      WHERE m.tenant_id = p.tenant_id
        AND m.request_id = p.id
        AND m.person_id = :trusted_reviewer_person_id
  );
```

Actor parameters and target state are produced by the already-verified application operation; do not expose this SQL statement as an arbitrary state-update endpoint. If the modified row count differs from one, roll back the inserted decision as well.

This is an extra layer of defense within the described locking protocol. If another writer modifies the child table directly without locking/updating the parent row, do not conclude that the `NOT EXISTS` clause alone solves all race conditions. Triggers or stored procedures, if used to centralize rules, must also properly handle concurrency and direct write permissions.

## 8. Analyzing race conditions and post-decision changes

### 8.1. Reviewer edits price concurrently with review

Suppose Cuong is not yet in the maker set and submits a decision at the same time another request by Cuong modifies the unit price:

- If the price edit acquires the lock and commits first, Cuong is added as `MATERIAL_EDITOR`, `content_version` changes, and the old round can no longer be approved as before. The subsequent review command must be rejected or require a new round depending on state.
- If the review acquires the lock and commits first, subsequent content-edit paths must obey post-approval policy: block edits or reopen/create an amendment requiring fresh review. Never modify the price while retaining the old decision as proof for the new price.

Locks only serialize operations. State transition rules after acquiring the lock determine which outcomes are valid; locking cannot replace defining the policy.

### 8.2. Reassigning owner or reviewer

A new assignment does not remove An from the historical maker set. If An is added to the reviewer list, the final check still rejects because the two sides intersect.

The assignment flow should filter out conflicted users to avoid assigning work that cannot be completed. However, checks at assignment time do not replace checks at decision time, as content and history may change afterward.

### 8.3. Two reviewers deciding simultaneously

The main example accepts only one concluding decision per round. If two independent reviewers submit simultaneously, the transaction that acquires the lock second will see the round has ended and must not add another decision, unless it is an exact replay of the caller's own saved operation.

If extended to multiple votes, each reviewer must still be independent of the maker side; additionally, you must check whether the reviewers are independent of one another. These are two separate problems. "Having two votes" does not prove there was no self-approval.

### 8.4. Identity mappings merged later

The system may later discover that two previously distinct account/person records actually belong to the same individual. There must be a reconciliation process for unexecuted rounds and handling for newly discovered conflicts according to policy.

Retain the mapping evidence used at decision time alongside the identity correction/merge event. Do not silently rewrite history as if the system always knew it. Rules on identity data freshness and permission revocation must be defined; locking a single request does not create an atomic transaction across external directories.

## 9. On-behalf creation, delegation, service accounts, and administration

### 9.1. Creating on behalf must not lose the true maker

When Binh creates a request on behalf of An, the server must verify permission to act on behalf and record both identities from controlled sources. Changing `requester_id` in the request body is not evidence that An actually authorized it.

A valid workflow may allow a user to pick a requester from an authorized list, but the backend must verify the relationship and store the actual actor. Do not accept a client-sent `created_by` and overwrite the authenticated principal.

### 9.2. Delegates must be independent on both acting and represented sides

Suppose reviewer Dung delegates to An, while An is the requester. If you compare the requester only against Dung, An could directly review their own request under Dung's name.

Conversely, An is the requester and delegates their reviewer authority to Dung. If you compare the requester only against the button-clicker Dung, An's review authority could be exercised indirectly through another person.

For policies requiring independence on both sides, check:

```text
M(request) ∩ {actual actor, represented principals required by policy} = ∅
```

A grant must match tenant, action, object/scope, and validity window; how far delegation chains are permitted must also be defined. Do not accept a self-declared `on_behalf_of` as the represented identity. If multiple slots are supported, also prevent one slot or one person from being double-counted across different grants.

The earlier Java and SQL skeletons intentionally handle only direct human users; adding delegation requires expanding the checked sets and evidence data, not just adding a column for the delegate's name.

### 9.3. Service accounts are not a second human

An import service submitting a request or a bot forwarding an action does not become an independent human reviewer merely because its service ID differs from the requester ID. Technical execution services must be distinguished from business-accountable humans.

If policy requires human review, an automated check may serve as an additional step, but must not silently fill the slot of an independent reviewer. If the business allows auto-approval, model it as a separate policy with its own conditions, scope, and evidence.

For requests transferred from external systems, preserve provenance, original principal, and the trust level of that information. If the maker cannot be determined, route through the missing-evidence handling path rather than letting it pass simply because the current actor is a service.

### 9.4. Administrative privileges and emergencies

Do not place an `if (isAdmin) allow()` branch before the separation invariant. The ability to administer a system or assign work does not establish business independence to approve operations.

If an emergency workflow exists, it must be a dedicated action with explicit scope, justification, expiration, and risk-appropriate independent controls. Do not record an exception outcome as a standard review that satisfied independence when a different mechanism was actually used.

A database account able to edit state or maker history directly is a bypass path. Restrict write privileges, protect identity/evidence fields, and maintain audit trails for privileged operational actions.

## 10. Idempotency, auditing, and consuming review outcomes

### 10.1. Retries must not create new people or decisions

The same idempotency key and payload must return the stored result. The same key with a different choice, round, or snapshot must be rejected as a conflict.

Changing the key does not turn a maker into a reviewer, nor allow creating a second decision in the same round. SoD, unique constraints, and idempotency protect distinct aspects.

If the client loses the response after commit, retry with the same key to determine the outcome. Do not assume an HTTP timeout means no decision was recorded.

### 10.2. Log both valid decisions and violation attempts

For valid decisions, store at least request/tenant, round, content version/hash, reviewer account and person, maker-set version, policy version, identity-mapping evidence, and decision timestamp.

For blocked self-approval attempts, log a security attempt with a code such as `REQUESTER_REVIEWER_CONFLICT`. Do not insert it as a valid reviewer `REJECT` decision.

If the business transaction rolls back on rejection, attempt logs need an appropriate durable write path outside the rolled-back transaction or an independent collection channel; inserting inside the same transaction and rolling back loses the evidence. Conversely, audits of successful reviews must be bound to the committed transaction to avoid leaving success traces for aborted operations.

Only expose rejection reasons or involved identities to callers authorized to read them. In particular, do not return the entire maker set or cross-tenant details to a caller not authorized to know the request exists. Audits must not contain tokens, passwords, or authentication secrets.

### 10.3. Reconciling historical conflicts

With canonical identity data and immutable maker relationships in this model, the following query finds reviewers who were in the maker set recorded at decision time:

```sql
SELECT d.id AS decision_id,
       d.request_id, d.review_round_no,
       d.reviewer_person_id,
       m.participation_kind,
       d.maker_set_version
FROM request_review_decision d
JOIN request_maker_participation m
  ON m.tenant_id = d.tenant_id
 AND m.request_id = d.request_id
 AND m.person_id = d.reviewer_person_id
 AND m.added_in_maker_set_version <= d.maker_set_version
WHERE d.tenant_id = :tenant_id;
```

In properly processed data, the result must be empty. This query does not prove every identity was resolved accurately or every maker relationship was recorded completely. Omitted relationships, unlinked aliases, or deleted history require separate reconciliation and protection mechanisms.

If a reviewer only became an editor after the decision, the `maker_set_version` marker prevents misinterpreting that they were already conflicted beforehand. The validity of subsequent edits must still be governed by state/version checks and reopen policies.

### 10.4. Review outcomes apply only to the exact content

Downstream ordering or side-effect steps must verify the exact request, round, content version/hash, and valid state. Do not merely check whether an `APPROVE` decision row exists somewhere in history.

If publishing events via a broker, store the outbox record in the same transaction as the decision and state. Since relays may redeliver, consumers must deduplicate by event ID. Business side effects at the receiving end also require idempotency; reviewer independence alone does not prevent double execution.

## 11. Essential test scenarios

Design tests around person–object relationships and committed data, not merely around roles or UI button states.

| Scenario | Expected outcome under example policy |
| --- | --- |
| Independent, authorized reviewer, right content/round | Decision recorded and state updated atomically |
| Requester also holds the reviewer role | Still rejected on their own request |
| Same person uses a second account | Rejected after canonical person mapping |
| Creator on behalf differs from named requester | Both are in the maker set and neither may review |
| Person only reassigned as assignee with no maker history | Evaluated per real policy; do not infer assignee is automatically requester/reviewer |
| Former maker leaves or assignee changes | Maker history does not disappear |
| Person edits price before review | Becomes a maker; cannot review that content per policy |
| Client tags a price edit as "minor" | Backend still classifies based on changed fields |
| Request missing creator identity or provenance | Not treated as conflict-free; routed to verification |
| Cross-tenant user knows request ID | Cannot read/write review or leak maker list |
| Self-assigns as reviewer then calls API | Final check still prevents conflict |
| Uses batch, mobile, admin, or job endpoints | Same invariant is enforced |
| Calls `REJECT` instead of `APPROVE` to self-close review | Rejected; withdrawal action is controlled separately |
| Delegate is the requester or represents the requester | Blocked per principal-set policy when delegation is implemented |
| Service account acting on behalf of requester | Not treated as an independent human reviewer |
| Reviewer edits price concurrently with review | Never commits review outcome for unreviewed new content |
| Two reviewers decide on the same round | Only one concluding decision takes effect in single-reviewer model |
| Retry with same key after commit | Returns old receipt; creates no new decision/state/business event |
| Changes key or switches account for same person | Cannot bypass SoD or round constraints |
| Failure inserting decision, updating state, outbox, or idempotency | No partial commit |
| Attempt to delete maker history via app privileges | Blocked by access control/invariants |
| Two identities merged after round approved | Detection and handling workflow exists, preserving historical evidence |

For race conditions, use two real connections/transactions and coordinate lock acquisition and release. After both finish, read from a separate connection to confirm `content_version`, `maker_set`, `decision`, and `state` are consistent.

For mid-operation failures, inject faults at critical write boundaries and verify full rollback. Merely checking mocks of `isDifferentUser()` does not prove the real operation protected the invariant.

Code skeletons and lists above are for design guidance; this lesson does not claim they have been executed as a complete application.

## 12. Applying to existing systems and exercise

When adding requester–reviewer separation to a legacy system, first determine the exact semantics of fields like `creator`, `requester`, `submitter`, and `owner`. Do not assume they are equivalent simply because some screens currently display the same person's name.

Next, identify identity sources, missing data, and all write paths. Attach checks to the shared operation, protect maker history, and handle legacy requests according to their true level of evidence. Never fabricate creators to make data pass checks.

Before enabling strict enforcement, ensure there is a way to assign independent people and handle cases where no eligible reviewer remains. Rules become hard to operate if they only block without an escalation/reassignment workflow; the solution is structured routing or explicitly designed exceptions, not an untraceable bypass button.

Exercise: a department head asks an assistant to create an access-grant request, a support engineer edits the permission scope, and then the department head is assigned as the reviewer and delegates the review to that same assistant.

Design:

1. Who belongs to the maker set, and what evidence identifies each person?
2. Which principals are included on the reviewer side when delegation is used?
3. Which cases would comparing only account IDs, current requester, or current assignee miss?
4. Does editing the permission scope and resubmitting allow the editor to review under the chosen policy?
5. How do the edit path and decision path lock/update data so there is no self-approval window?
6. When history from a legacy system is missing the creator, what workflow is needed before allowing review?
7. What evidence must be retained to explain the decision after personnel change roles or two identities are merged?

A satisfactory design must specify the conflict scope, identity sources, participation history, and invariant enforcement points. Requester–reviewer separation is effective when the system protects independence on the exact object, preventing account switches, reassignments, delegation, or concurrent data changes from obscuring who stood on the requesting side.
