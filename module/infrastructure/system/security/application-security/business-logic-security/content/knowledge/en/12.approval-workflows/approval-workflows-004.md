# Approval decision recording

## 1. Recording a decision differs from setting an "approved" flag

**Approval decision recording** is the durable persistence of a business decision made by an authorized person or principal, bound to the exact object, reviewed content, approval round, and applicable policy.

A boolean `approved = true` field fails to answer critical questions: who approved, which version they approved, whether they held authority at decision time, how many independent people were required, and whether a retried request counted as an extra vote.

In the **Approval Workflows** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, decision recording helps protect business rules against approval bypass, post-approval price tampering, unauthorized actions, and duplicate requests. Records are only trustworthy when paired with object-level authorization, state machines, transactions, and idempotency.

Running example throughout this lesson:

- A purchase request has content version 14 and a server-determined total of 250,000,000 VND.
- An approval round is opened for that exact version, with snapshot and policy version locked on the server.
- The example policy designates two independent reviewers; both must choose `APPROVE` for the round to complete successfully.
- The request creator cannot be a reviewer. In the primary model of this lesson, decision delegation is not yet permitted.
- One valid `REJECT` received while the round is `PENDING` closes the round as `REJECTED`.
- Each person has at most one decision per round. Retries do not create additional decisions.
- If material content changes, the old round can no longer be used to approve the new content.

After the first decision, the system may have successfully stored one `APPROVE` vote while the request remains unapproved. One must distinguish **an individual decision recorded** from **round completion criteria satisfied**.

## 2. Distinguishing event types and outcomes

| Concept | Example | Meaning |
|---|---|---|
| Decision request | Client sends `choice = APPROVE` | Intent not yet accepted by the server |
| Accepted decision | An eligible reviewer selects `REJECT` | A business fact that must be persisted |
| Rejected request | Someone outside the review group calls the API | Not a `REJECT` vote of the round |
| Approval round outcome | Both reviewers have selected `APPROVE` | Policy aggregates decisions into `APPROVED` |
| Permission for next step | Request qualifies to proceed to ordering | Must still bind to exact data and be checked on execution paths |
| Audit/technical log | API called without permission, database error | Supporting trace; does not replace authoritative decision data |

A dangerous design flaw is writing unauthorized requests into the decision table as `REJECT`. Someone barred from approving could then cause a round to be rejected merely by calling the API.

Conversely, an eligible reviewer choosing `REJECT` is a successfully recorded business decision. It is not an authentication error or system failure just because the request's outcome is not what the creator wanted.

Example of a proper event sequence:

```mermaid
sequenceDiagram
    participant A as Reviewer A
    participant S as Approval service
    participant D as Database
    participant B as Reviewer B
    A->>S: APPROVE snapshot v14, key K1
    S->>D: Save decision D1, round stays PENDING
    S-->>A: D1 recorded, round incomplete
    B->>S: APPROVE same snapshot, key K2
    S->>D: Save D2, criteria met, round APPROVED
    S-->>B: D2 recorded, round completed
    A->>S: Retry K1
    S-->>A: Return D1 receipt; do not create decision D3
```

D1's receipt can describe the round state **immediately after D1** as `PENDING`, even if the round is currently `APPROVED`. Name the field clearly, such as `round_state_after_decision`, rather than calling it the current state. To know the latest state, query the round resource under current read permissions.

## 3. Decisions must bind to the exact approved content

### 3.1. A document ID alone is insufficient

If only `document_id` is stored, someone could approve a 250 million total, and then price or payee could be edited before execution. The system still sees "order approved", yet executed content is no longer what was reviewed.

Each round must lock down these bindings:

```text
tenant + document_id + document_content_version
    + snapshot_id/hash + policy_version + round_id
```

- `tenant` identifies the organizational scope owning the data.
- `document_content_version` increments when approval-material content changes.
- Snapshot stores facts needed to interpret the decision in the future.
- `policy_version` identifies the rules used to open and process the round.
- `round_id` distinguishes submission rounds of the same document.

These values originate from the server. Clients may send the version/hash displayed by the UI so the server can detect stale views; clients have no authority to define authoritative content or policy.

### 3.2. Snapshots require sufficient content and deterministic formatting

For a purchase request, a snapshot may include line items, quantities, unit prices, taxes/fees, currency, total amount, supplier, and other critical terms. Choose fields by business invariants, not merely those currently shown on one screen.

If using hashes, the server must specify the exact bytes hashed:

1. Include a snapshot schema version.
2. Specify field names, ordering, or canonical serialization format.
3. Standardize representation of monetary values, decimals, timestamps, and nulls.
4. Persist the actual snapshot or an immutable retrievable reference; keeping only a hash prevents reading content once the original is lost.
5. Hash server-generated data; never store a client-sent hash as sole evidence.

Hashing helps verify content match. It does not prove a user read every line, nor replace authorization or storage tamper controls.

### 3.3. Separating content version and technical version when needed

Example using two distinct meanings:

- Document `content_version` increments when price or decision-affecting data changes.
- Round `version` increments when the round receives a decision or changes state.

A new vote bumps the round version without turning content v14 into v15. Updating the document's technical approval state may also have its own `row_version`. Define these clearly so recording an approval state does not accidentally mark recently saved decisions as stale.

If a document's content is edited while under review, the edit path must lock/check related data and mark the old round `SUPERSEDED` or invalidate it per policy. Never mutate an existing round's snapshot while retaining old votes.

Binding authorization to data and verifying it at execution time prevents scenarios where data changes between review and use. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 4. Identity and vote-counting rules

### 4.1. Who acts and who counts as a reviewer?

At minimum, distinguish:

| Information | Authoritative source |
|---|---|
| Acting account | Verified authentication context |
| Canonical reviewer identity | System-controlled directory or identity mapping mechanism |
| Round assignment | Server-generated assignment per policy |
| Current object permission | Checks on tenant, role, object links, and related conditions |
| Reviewed data | Server-locked snapshot/version |

`actor_account_id` and `reviewer_principal_id` are not necessarily identical. One person may hold multiple accounts; counting distinct accounts as distinct people can break the two-approver rule.

In the example model, the system has a reliable mechanism resolving canonical reviewer identities. Without one, a unique constraint on an account UUID proves only distinct accounts, not two independent people.

### 4.2. Invariants to enforce

```text
A committed decision
    => round is accepting decisions
    AND reviewer is assigned and remains authorized
    AND reviewer is not the creator
    AND content/version matches the round
    AND decision timestamp remains valid per policy.

Within one round of this model:
    each canonical reviewer has at most one decision.

Round APPROVED
    => both reviewers have valid APPROVE decisions
    AND no accepted REJECT exists.
```

Two roles held by the same person do not produce two votes. `COUNT(*)` is only meaningful after input data is protected by assignments, uniqueness, and eligibility checks.

In the example policy, exactly two reviewers are designated. The round closes immediately upon receiving both approvals or one rejection. Decisions arriving after round closure must not be added to the round as new votes.

### 4.3. If extending to delegation

The primary model does not yet allow delegates. When adding delegation, do not simply replace the displayed actor with the represented person's name. Store the actual actor, the represented person/slot, the delegation grant, scope, validity period, and verification basis.

Two distinct conditions usually require protection:

- One approval slot cannot be used by both the principal and the delegate to produce two votes.
- One actual actor cannot fill multiple slots to self-satisfy independent reviewer counts.

Uniqueness may be needed on both `approval_slot_id` and canonical acting reviewer, alongside delegation policies. The simple schema below does not by itself satisfy full delegation requirements.

## 5. API contract and decision records

### 5.1. Requests express intent only

API example:

```http
POST /purchase-requests/{documentId}/approval-rounds/{roundId}/decisions
Idempotency-Key: review-a-20261122-01
Content-Type: application/json

{
  "choice": "APPROVE",
  "expected_content_version": 14,
  "reviewed_snapshot_hash": "6f8c4d2a9b0e7315c6d4a8205f7b91e3a2c8d6407e1f5b93c0a6d28419e7f035",
  "reason_code": "REQUIREMENTS_SATISFIED",
  "comment": "Reviewed request content."
}
```

The hash above is illustrative. The server must compare against the stored snapshot of that exact round.

Requests must never grant authority via client-supplied fields such as `actor_id`, `is_admin`, `required_approvals`, `approved_count`, `round_state`, or `policy_version`. Use a DTO with permitted fields; never bind requests directly to decision/round entities.

`reason_code` is a validated business code. For `REJECT`, policy may mandate an appropriate reason. Free-text comments are length-limited supplementary data, not a replacement for decision codes or authorization checks.

### 5.2. Contents of a structured receipt

```json
{
  "decision_id": "b2bdfcd0-d855-4bd7-90c6-7914ff63d8a7",
  "round_id": "256b8cee-1445-436a-b404-0fbebd9028e5",
  "document_id": "ff9e22f7-6a4d-4bc8-b8d0-5bb1250860a9",
  "document_content_version": 14,
  "snapshot_hash": "6f8c4d2a9b0e7315c6d4a8205f7b91e3a2c8d6407e1f5b93c0a6d28419e7f035",
  "reviewer_principal_id": "dc2c825b-405e-4dc9-b10d-611ca3baedfe",
  "choice": "APPROVE",
  "reason_code": "REQUIREMENTS_SATISFIED",
  "policy_version": "purchase-approval-v4",
  "decision_at": "2026-11-22T04:12:05.250Z",
  "round_state_after_decision": "PENDING",
  "round_version_after_decision": 1
}
```

This is a receipt for the first decision, not notice that the whole request is approved. Outbound payloads may redact identity fields depending on read permissions; the authoritative server-side record still needs complete links for investigation.

Step-up authentication details, if required by policy, should be stored as evidence references and verified metadata, such as confirmation method, timestamp, and internal challenge ID. Never store OTPs, passwords, bearer tokens, or full auth headers.

## 6. Illustrative relational schema

The PostgreSQL schema below focuses on rounds, assignments, and decisions. Document tables and snapshot stores are separate business components; the backend must verify bindings and versions with those components when opening rounds, recording decisions, and executing.

```sql
CREATE TABLE approval_round (
    tenant_id                 uuid NOT NULL,
    id                        uuid NOT NULL,
    document_id               uuid NOT NULL,
    document_content_version  bigint NOT NULL,
    snapshot_hash             varchar(64) NOT NULL,
    policy_version            varchar(128) NOT NULL,
    required_approvals        integer NOT NULL,
    state                     varchar(32) NOT NULL,
    version                   bigint NOT NULL DEFAULT 0,
    opened_at                 timestamptz NOT NULL,
    expires_at                timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, id),
    CHECK (document_content_version >= 0 AND version >= 0),
    CHECK (snapshot_hash ~ '^[0-9a-f]{64}$'),
    CHECK (required_approvals > 0),
    CHECK (expires_at > opened_at),
    CHECK (state IN (
        'PENDING', 'APPROVED', 'REJECTED',
        'SUPERSEDED', 'EXPIRED', 'CANCELLED'
    ))
);

CREATE TABLE approval_assignment (
    tenant_id              uuid NOT NULL,
    round_id               uuid NOT NULL,
    reviewer_principal_id  uuid NOT NULL,
    PRIMARY KEY (tenant_id, round_id, reviewer_principal_id),
    FOREIGN KEY (tenant_id, round_id)
        REFERENCES approval_round (tenant_id, id)
);

CREATE TABLE approval_decision (
    tenant_id              uuid NOT NULL,
    id                     uuid NOT NULL,
    round_id               uuid NOT NULL,
    reviewer_principal_id  uuid NOT NULL,
    actor_account_id       uuid NOT NULL,
    choice                 varchar(16) NOT NULL,
    reason_code            varchar(64) NOT NULL,
    comment                text,
    decision_at            timestamptz NOT NULL,
    command_id             uuid NOT NULL,
    authorization_context  jsonb NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, round_id, reviewer_principal_id),
    UNIQUE (tenant_id, command_id),
    CHECK (choice IN ('APPROVE', 'REJECT')),
    CHECK (comment IS NULL OR char_length(comment) <= 2000),
    FOREIGN KEY (tenant_id, round_id, reviewer_principal_id)
        REFERENCES approval_assignment (
            tenant_id, round_id, reviewer_principal_id
        )
);
```

These constraints serve distinct purposes:

- Composite foreign keys including tenant prevent a decision from referencing an assignment in another tenant via a standalone ID.
- Uniqueness on round and reviewer prevents counting two votes for the same canonical identity even if the client swaps idempotency keys.
- Uniqueness on command ID helps identify a logical operation, but does not replace an idempotency store holding fingerprints and results.
- `CHECK` restricts choice sets and data shapes; it does not enforce all cross-row rules such as matching reviewer counts or excluding the creator from the list.

PostgreSQL supports multi-column unique constraints and foreign keys referencing column groups with matching key constraints. Use these constraints so the database co-enforces invariants rather than relying solely on pre-insert checks. [PostgreSQL Documentation on Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

The round-opening path in this example must create exactly two assignments distinct from the creator, set `required_approvals = 2`, and protect content/policy bindings from arbitrary edits. Assignments of an open round must not silently change; if reassignment is needed, use a dedicated policy and trail or open a new round.

Snapshot, content version, and policy sit on the round so decisions do not duplicate them across columns that could drift apart. This is only safe when those bindings are immutable once the round opens. When issuing receipts or events, read those details from the decision and its linked round.

## 7. Recording decisions and tallying outcomes in a transaction

### 7.1. Why not simply insert and increment a counter?

This logic omits many safeguards:

```java
decisionRepository.insert(request);
roundRepository.incrementApprovedCount(request.roundId());
```

Clients could spoof reviewers, retried requests could add extra votes, two transactions could tally inconsistent data, or a decision could save while updating the round fails. If a counter drifts from decision rows, reconciliation also struggles to tell which source is right.

For small rounds like two reviewers, canonical decisions can be the source of truth and re-tallied inside the transaction holding the round lock. If a counter is needed for optimization, still update it atomically, increment only for valid new inserts, and maintain reconciliation against canonical rows.

### 7.2. A verifiable processing order

1. Lock the document by tenant and ID, then lock the exact round belonging to that document.
2. Check current object-level permission before returning sensitive outcomes.
3. Claim/lookup the idempotency record and verify fingerprint.
4. If the operation already completed, return the stored receipt; do not insert or re-tally.
5. For a new operation, verify the round is still `PENDING`, content/hash matches, and the reviewer is assigned, authorized, and not self-approving.
6. Check timing conditions and confirmation evidence mandated by policy.
7. Insert the immutable decision, then tally the round's accepted decisions.
8. Update round version/state, document approval status if the round finished, audit/outbox, and idempotency result.
9. Commit before returning success confirmation.

Document edit, round cancellation, and decision recording paths must use a compatible locking protocol. Here, all follow **document → round** order to avoid one path holding the round while waiting on the document while another holds the document waiting on the round.

`SELECT ... FOR UPDATE` prevents other transactions from modifying or acquiring conflicting locks on the same rows until the transaction ends. It does not automatically lock related entitlement or identity tables. [PostgreSQL Documentation on Row-Level Locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

### 7.3. Java application service skeleton

The snippet below uses Spring's `TransactionTemplate`. Repositories and policies are illustrative contracts, not a complete copy-and-run application.

```java
public DecisionReceipt recordDecision(
        RecordDecisionCommand cmd, TrustedActor actor) {

    return transactions.execute(tx -> {
        PurchaseRequest document = documents.lockByTenant(
            actor.tenantId(), cmd.documentId());

        ApprovalRound round = rounds.lockByTenantAndDocument(
            actor.tenantId(), cmd.roundId(), document.id());

        // Read/action access on the object, not yet requiring PENDING state.
        access.requireDecisionScope(actor, document, round);

        IdempotencyClaim claim = idempotency.claim(
            actor.tenantId(), actor.accountId(), "RECORD_APPROVAL_DECISION",
            cmd.idempotencyKey(), fingerprints.decision(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        round.requirePending();
        round.requireReviewedContent(
            cmd.expectedContentVersion(), cmd.reviewedSnapshotHash());
        round.requireMatchesCurrentContent(document);

        // Verify principal from trusted source, assignment, rights, and maker-checker.
        ReviewerAuthorization grant = reviewerPolicy.requireAllowed(
            actor, document, round, cmd.choice(), cmd.reasonCode());

        // Read after potential lock waits per chosen protocol.
        Instant decisionAt = databaseClock.currentInstant();
        round.requireBeforeDeadline(decisionAt);

        ApprovalDecision decision = ApprovalDecision.accepted(
            UUID.randomUUID(), actor.tenantId(), round.id(),
            grant.reviewerPrincipalId(), actor.accountId(),
            cmd.choice(), cmd.reasonCode(), cmd.comment(),
            decisionAt, claim.commandId(), grant.safeEvidence());

        decisions.insert(decision);

        DecisionTally tally = decisions.tally(
            actor.tenantId(), round.id());

        RoundState nextState;
        if (tally.rejects() > 0) {
            nextState = RoundState.REJECTED;
        } else if (tally.approvals() >= round.requiredApprovals()) {
            nextState = RoundState.APPROVED;
        } else {
            nextState = RoundState.PENDING;
        }

        long nextVersion = Math.addExact(round.version(), 1);
        rounds.applyOutcomeOrThrow(round, nextState, nextVersion);

        if (nextState != RoundState.PENDING) {
            documents.recordApprovalOutcomeOrThrow(
                document, round, nextState);
        }

        outbox.appendDecisionRecorded(decision, round, nextState, nextVersion);
        if (nextState != RoundState.PENDING) {
            outbox.appendRoundCompleted(round, nextState, nextVersion);
        }

        DecisionReceipt receipt = DecisionReceipt.from(
            decision, round, nextState, nextVersion);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Required assumptions of the skeleton above:

- All writes target the same database and transaction manager; errors writing decision, round, document, outbox, or idempotency roll back everything.
- `fingerprints.decision` covers document/round IDs, choice, reviewed version/hash, and reason/comment fields considered part of the operation's semantics. It omits per-retry request IDs from the fingerprint.
- `reviewerPolicy` never treats self-declared reviewer IDs as truth. It verifies canonical reviewer, assignment, creator, applicable policy, and required confirmation evidence.
- `applyOutcomeOrThrow` verifies tenant, ID, current state, and version on update, requiring an updated row count of one. `recordApprovalOutcomeOrThrow` binds the outcome to the locked round and content version.
- Recording the approval outcome on the document updates only appropriate status/row version; it never silently alters content or bumps content version as if price changed.
- `safeEvidence` contains only storable metadata, never auth secrets. Outbox assigns a stable event ID per persisted event so relay retries do not create fresh event identities.
- Exceptions failing the transaction are never swallowed. Receipts are returned externally only after `execute` commits the transaction.

If entitlement sources live in an external service, clearly specify authority-evidence freshness and revocation policies. Locking the round does not automatically make a remote authorization call atomic with the database transaction.

### 7.4. Tallying only over protected sources

Simple tally query for the example policy:

```sql
SELECT
    count(*) FILTER (WHERE choice = 'APPROVE') AS approvals,
    count(*) FILTER (WHERE choice = 'REJECT') AS rejects
FROM approval_decision
WHERE tenant_id = :tenant_id
  AND round_id = :round_id;
```

This is sound within the chosen model because assignments and uniqueness prevent unlisted or duplicate votes, round bindings are immutable, and all writers follow the round-locking protocol.

If policy requires one finance vote and one business vote, weighted votes, retracted decisions, or invalidated old rights, do not keep this raw count and just tweak the threshold. Model vote eligibility and tallying according to the corresponding policy.

## 8. Retries and concurrency

### 8.1. Same key, same content

Reviewer A sends `APPROVE`, the server commits D1, but the response is lost. A retry with the same key and same content must return D1's receipt. Do not insert D2, increment round version, or emit another completion event.

Current read access must still be checked before returning the receipt. The replay branch must not demand the round still be `PENDING`, because the round may have legitimately completed after the earlier decision.

### 8.2. Same key, altered content

If the same key is resent with `REJECT` or a different round/hash, the server rejects with conflict. Never use `ON CONFLICT DO UPDATE` to overwrite an old vote with a new one and treat it as a retry.

### 8.3. Swapping keys to bypass idempotency

A reviewer sending the same decision with a different key still cannot create a second vote. Uniqueness on `(tenant, round, reviewer_principal)` is an enforcement layer independent of idempotency keys.

API policy can inform the caller that the reviewer already decided or return an appropriate conflict error. It must never silently overwrite the previous decision.

### 8.4. Two reviewers deciding concurrently

A and B both view snapshot v14 and submit decisions. The round lock serializes inserts and tallying:

1. A records D1, tally shows one approval, round stays `PENDING`, round version becomes 1.
2. B acquires the lock next, still seeing the same content version/hash and open round.
3. B records D2, tally shows two approvals, round transitions to `APPROVED`, version becomes 2.

B does not necessarily have to resubmit merely because the round's technical version incremented after A's vote. What must match to represent reviewed content is the content and round binding. Code uses the locked round's version for conditional updates, never counts supplied by the client.

If B selects `REJECT`, the round ends `REJECTED`. If the round has already ended due to another valid decision, incoming requests must be rejected; appealing or reconsidering requires a separate workflow per policy.

### 8.5. Final decision vs. content edits

Price-edit and decision-recording paths contend on document then round locks:

- If the content edit commits first, content version changes and the old round is invalidated; decisions on the stale snapshot are rejected.
- If approval completes first, edit paths must obey post-approval policy, such as creating a revision requiring re-approval. Never preserve approved status for altered content.

This enforces protection against post-approval price tampering. Logging a hash without checking it on write and execution paths does not uphold this invariant.

## 9. Corrections, retractions, and authority changes

### 9.1. Never silently rewrite history

Accepted decisions are immutable records in this model. An endpoint directly updating comments or choices can destroy evidence of what completed a round.

If corrections or retractions are needed, define a new action with dedicated permissions, reason, and link to the old decision. Specify clearly:

- Can a decision be withdrawn while the round is still open?
- Does withdrawal cause the round to lose completion status or require a new round?
- Once downstream effects have occurred, what compensation or exception handling is needed?
- Which decisions remain effective for computing outcomes at any point in time?

The sample schema and tally do not support retraction. Do not add a "withdrawals" table and keep running `COUNT(*)` over all decisions as before. Keep append-only history and build an effective-decision projection under the new rules.

### 9.2. Role revoked after decision

Choose an explicit policy: evaluate authority at decision recording time, or also require re-checking at completion/execution time. Previously valid decisions must not be automatically rewritten as "never happened" merely because a reviewer changed job roles.

If policy requires invalidating pending approvals when authority is revoked, record the invalidation and recompute outcomes via a controlled process. Never reinterpret history using current roles without a trail of changes.

### 9.3. Policy changes mid-round

Store the policy version with the round and specify whether to continue under the locked policy or move the round to a re-evaluation state. Never silently apply a new threshold to some old votes while preserving old policy wording in receipts.

For emergency policy changes, unexecuted rounds may be halted or superseded. Record reason, scope, and new round links to explain why recorded votes are no longer eligible for use.

## 10. Durability, events, and downstream execution

### 10.1. Source of truth must be durable

Decision records, round outcomes, document approval status, and idempotency results must stay consistent. Never report "recorded" merely because a message entered an in-memory queue or a logger was invoked.

If emails, search indexes, or other services must be notified, store outbound intent in an outbox in the same transaction. Relays send post-commit and may redeliver. Consumers must deduplicate by event ID; request idempotency and message deduplication solve two different layers.

Events must also stay distinct:

- `ApprovalDecisionRecorded`: a valid new decision occurred.
- `ApprovalRoundCompleted`: a round just finished with a specific outcome.
- Downstream business execution events: emitted only when that action is genuinely accepted/completed under its own model.

Never treat an event for the first vote as permission to execute the entire request.

### 10.2. Verifying at execution-consumption paths

Services placing orders or triggering downstream effects must not merely check "at least one APPROVE decision exists". They must verify the round completed validly, matches tenant and document, matches content version/hash, and has not been invalidated under execution policy.

For execution within the same database, use transactions and conditional updates to bind approval consumption to exact content. Across multiple services, enforce explicit event/authorization-evidence contracts, integrity checks, and change/invalidation handling; local transactions do not automatically span multiple services.

If an approval result may only be used once for an action, "consuming" that result itself requires idempotency and conditional state checks. Keeping a decision ID as a reference does not by itself block repeated calls to an execution API.

### 10.3. Connection loss at commit time

If the application does not know whether a transaction committed, never create a new decision with a new key to retry. Query or retry with the same key to retrieve the persisted outcome. An HTTP timeout does not prove the database rolled back.

## 11. Protecting evidence and querying history

Application service accounts should not have arbitrary permission to edit or delete recorded decisions. Snapshot/policy bindings and assignments must also be protected under their defined immutability. Admin accounts, migration jobs, and operational data-fix paths must not become untraceable shortcuts.

Append-only permissions for application accounts do not protect against privileged database users. If the threat model requires independent evidence, maintain replicas or verification anchors outside the same administrative domain. Hashes/signatures assist verification under their key and storage models, but do not prove no decision was omitted from the start.

Comments may contain sensitive data, newlines, or markup. Enforce size limits, proper serialization/encoding, and access controls on display/export. Never concatenate comments into executable SQL or HTML strings.

History queries for a round can fetch decisions alongside immutable bindings:

```sql
SELECT d.id AS decision_id,
       d.reviewer_principal_id,
       d.actor_account_id,
       d.choice, d.reason_code, d.decision_at,
       r.document_id, r.document_content_version,
       r.snapshot_hash, r.policy_version
FROM approval_decision d
JOIN approval_round r
  ON r.tenant_id = d.tenant_id
 AND r.id = d.round_id
WHERE d.tenant_id = :tenant_id
  AND d.round_id = :round_id
ORDER BY d.decision_at, d.id;
```

APIs invoking this query must still check read permission on the target object. Having a tenant column does not isolate data if queries or endpoints omit it.

Timestamp ordering aids presentation, not necessarily global ordering or exact commit instant. If exact decision ordering within a round is required, store an explicit sequence/version allocated under the round lock. Never infer vote counts or validity solely from which log line appeared first on a dashboard.

Periodic reconciliation should look for `APPROVED` rounds missing required decisions, decisions mismatched with assignments, documents whose content changed while keeping old outcomes, and undelivered outbox items. Use consistent snapshots or checkpoints to avoid false positives from reading tables at different instants.

## 12. Critical test scenarios

Tests must inspect committed data and business invariants, not merely assert a logger method was called.

| Scenario | Guarantee to verify |
|---|---|
| First eligible reviewer chooses `APPROVE` | One decision exists; round stays `PENDING` |
| Second independent reviewer chooses `APPROVE` | Two decisions exist; round and document update outcomes atomically |
| Eligible reviewer chooses `REJECT` while round open | Rejection recorded; round becomes `REJECTED` |
| Unassigned person sends `REJECT` | No valid decision affecting the round |
| Creator attempts self-approval | Rejected despite generic role or direct endpoint call |
| Spoofing reviewer ID or policy in request | Server ignores self-declared authorization data |
| Using document/round ID from another tenant | No decision written and no receipt/snapshot leaked |
| Editing price after round opened, then approving stale snapshot | Decisions on old round rejected for new content |
| Same key and content after lost response | Returns same decision ID, no vote count increase |
| Same key but altered choice or snapshot | Rejected as conflict; decision not overwritten |
| Same reviewer uses a new key | No second vote in the same round |
| One person using two accounts mapped to one principal | Not counted as two independent approvers |
| Two reviewers deciding concurrently | No lost votes, wrong thresholds, or duplicate completion |
| Final decision races with document edit | Only outcome valid for committed binding persists |
| Cancellation/expiration races with new decision | No new decisions accepted after round closes per policy |
| Error writing round, document, outbox, or idempotency | Decision and related mutations roll back together |
| Event redelivered | Consumer creates no extra business effects or duplicate policy notifications |
| Authority revoked before receipt retry | Applies current read permission without recreating decision |
| Attempting to edit/delete decision via app account | Blocked by permission/immutability controls |
| Comment contains markup, newlines, or oversized data | Does not break logs, queries, or history views |

For concurrency, use two real connections/transactions contending on the same point. For atomicity, inject failures after inserting the decision and before subsequent updates, then read from another connection to confirm no partial commit occurred.

If implementing delegation, retraction, or multi-group policies, add tests for those new invariants. The simple constraints and tally in this lesson do not claim out-of-the-box support for those variants.

Code skeletons and scenarios here are design illustrations; they have not been executed as a complete application.

## 13. Applied exercise

Extend the example to require one vote from finance and one vote from a budget owner. One person may simultaneously hold both roles, and temporary delegation may occur.

Design:

1. Which assignments/slots are created when opening a round, and what conditions guarantee two independent people?
2. Which fields distinguish the acting account, actual reviewer, and represented person/slot?
3. Which unique constraints prevent principal and delegate from sharing one slot, while preventing one person from filling multiple slots to self-satisfy?
4. How must tallying change so two votes from the same group are not mistaken as sufficient?
5. How do mid-round total edits or delegation revocations affect already recorded decisions?
6. What historical facts and current state should receipts return on retries after round completion to avoid confusion?
7. How does the downstream business-effect step check and consume the approval outcome to prevent repeated execution?

A good decision record must answer who decided what, for which content, in which round, and on what basis. A secure design must also ensure only valid decisions are persisted, never double-counted, and never applied to altered content after the approval round finishes.
