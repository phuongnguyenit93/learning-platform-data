# Partner contract changes — Safe partner integration contract changes

## 1. Contract changes can alter business permissions and obligations

A partner may continue sending valid JSON, presenting valid credentials, and receiving HTTP success responses, yet the system can still misbehave in business logic after an integration contract changes. For example, the platform adds a refund approval requirement while the legacy endpoint keeps auto-refunding; or the same event arrives across two webhook versions and creates two reservations.

In the Partner Integrations chapter of the business logic security module, **partner contract changes** refers to governing changes in agreements between platform and partners: exchanged data, action semantics, granted permissions, processing preconditions, and operational rules. Contract changes must preserve business invariants across new APIs, legacy APIs, and in-flight work.

After this lesson, learners will be able to:

- Distinguish structural data compatibility from business-meaning compatibility.
- Assess change impact on object-level permissions, state machines, money, and idempotency.
- Design cutover timing for new requests, queued jobs, and undetermined transactions.
- Implement adapters, contract tests, and rollback plans that do not open privilege-bypass paths.

## 2. What does an integration contract encompass?

An integration contract covers more than an endpoint specification or a JSON schema version.

| Component | Must be explicitly agreed | Risk of uncontrolled change |
|---|---|---|
| Data | Field names, types, units, required fields, enum values | Wrong monetary amounts, lost identifiers, misinterpreted states |
| Command semantics | Proposal, decision, or outcome evidence | Turning proposal rights into approval authority |
| Permission scope | Partner, tenant, seller, objects, and fields | Expanding privileges beyond current authorization |
| Business rules | Conditions, limits, step ordering, authoritative roles | Bypassing approvals or over-refunding captured funds |
| Delivery | Retries, event ordering, duplicates, timeouts, reconciliation | Duplicate effects or lost processed outcomes |
| Time | Effective dates, expirations, time zones, quota periods | Selecting wrong policy across transition boundaries |
| Operations | Notification channels, sandbox, deprecation, support | Partners continuing to use unsafe legacy paths |

Commercial terms like pricing, limits, or auto-approval eligibility must only take effect once encoded as authoritative system policies. Never treat partner-submitted descriptions or a self-declared `contractVersion` field as sufficient proof for elevated privileges.

## 3. Syntactic compatibility does not protect business logic

### 3.1. Four compatibility levels

1. **Structural:** can the receiver still parse requests and responses?
2. **Semantic:** does the same data still express the same intent and outcome?
3. **Authorization:** does the change preserve or properly narrow permitted scope?
4. **Operational:** do retries, late events, caches, and legacy data still process accurately?

A change is safe only after evaluating every relevant level. Adding an optional field can be structurally compatible yet still break authorization if an omitted value defaults to "approved."

### 3.2. Seemingly small changes that alter business behavior

| Change | Potential logic flaw | Control |
|---|---|---|
| Adding `approvalRequired` | Legacy clients omit it and server defaults `false` | Server determines approval requirement from policy |
| Changing `SUCCESS` from completed to accepted | Partner ships goods or books revenue too early | Separate accepted, processing, and terminal outcomes |
| Switching amounts from major units to minor units | Values may scale up or down incorrectly per currency | Require explicit currency, units, and verified conversion |
| Adding enum `REVIEW_REQUIRED` | Legacy consumers fall into a default "success" branch | Never treat unknown states as permitted by default |
| Allowing edits to `sellerId` | Transfers resources into unowned partner scope | Derive tenant and owner from trusted sources |
| Changing how `eventId` is generated | Old and new events no longer deduplicate together | Stable business identifiers or controlled transition mapping |
| Shortening deduplication key retention | Late retries produce duplicate effects | Maintain durable invariants beyond idempotency cache |
| Exposing new fields in webhooks | Consumers persist or leak out-of-scope data | Enforce field scopes and intended usage policies |

A response unable to represent a new state faithfully signals the need to upgrade or reject under control. Never map `PENDING_APPROVAL` to `SUCCEEDED` just so legacy clients keep parsing.

## 4. Start from invariants, not version numbers

Before every contract change, list the conditions that must hold across every processing path.

For a partner-initiated refund flow, for example:

- Partners operate only within authorized tenants, sellers, and order lines.
- One refund intent never produces extra side effects merely because API versions or webhook formats changed.
- Refunded plus reserved quantities never exceed eligible quantities.
- Refunded plus reserved amounts never exceed refundable captured funds.
- Requesters cannot become approvers via alternative fields or endpoints.
- Refunds lacking policy-mandated decisions never dispatch payment commands.
- Undetermined states are never treated as confirmed failures to release budgets.

Tie each change to affected invariants, enforcement points, and test evidence. For instance, "adding approval" must update domain services and payment-dispatch workers, not just request schemas.

```text
Contract change
    → new business semantics
    → affected invariants
    → all relevant entry paths and states
    → consistent enforcement mechanisms
    → testing durable effects
```

## 5. Distinguish types of versions

A single version number rarely captures the full system state.

| Version type | Purpose | What it must not be used for |
|---|---|---|
| `apiVersion` | Select request/response structure and adapter | Deciding caller permissions |
| `eventSchemaVersion` | Decode events under proper structure | Proving an event carries approval authority |
| `contractRevision` | Reference applicable business terms | Overriding mandatory current safety limits |
| `grantRevision` | Record partner authorization version | Guaranteeing grant remains active at worker runtime |
| `policyRevision` | Identify enforced rule set | Conflating with transaction data version |
| `recordVersion` | Detect concurrent updates on a record | Replacing permission checks or idempotency |

Partners may select an `apiVersion` from the set supported for that partner. The server validates the selection against verified identity and authoritative config. Version headers or URLs must never reopen revoked permissions or retired policies.

When two versions differ in permissions, the system must still enforce matching grants. Simply being able to parse API v1 does not entitle every partner to v1 business behavior.

## 6. Running scenario: adding refund approval

### 6.1. Before and after the change

Suppose the legacy contract allowed certain refund proposals up to 200,000 VND to auto-process when eligible. The new contract requires internal approval for all partner-initiated refunds not yet dispatched for payment.

In this illustrative scenario, the platform has authority to apply the new rule to undispatched refunds; already dispatched transactions reconcile per actual status. This is the example's policy, not a universal default.

```text
Legacy behavior:
  Valid proposal → auto-evaluate → dispatch refund command

New behavior:
  Valid proposal → reserve → await internal approval
  → valid approval → dispatch refund command
```

Fixing only v2 endpoints lets partners fall back to v1 to keep auto-refunding. Fixing only synchronous APIs lets legacy queued jobs follow the old branch. Therefore, "has internal approval" must be enforced at the payment-dispatch decision point.

### 6.2. Transition matrix for existing requests

Let `T` denote the effective cutover time per server time source and decision mechanism.

| Business state | Handling in illustrative policy |
|---|---|
| No accepted request yet | Apply new policy starting at `T` across all still-supported API versions |
| Accepted before `T`, no approval decision yet | Move or keep in internal approval queue |
| Auto-approved, not yet dispatched | Mark requiring re-evaluation; legacy auto-approval does not equal internal approval |
| Valid internal approval exists, not yet dispatched | Verify decision still applies to exact content and current conditions |
| Dispatched, pending or timed out | Reconcile same prior command; never resend as a new transaction |
| Definitely completed | Preserve outcome and audit; create no extra refund from transition |
| Definitely rejected or cancelled | Preserve history; new proposals evaluate under current permissions and rules |

Never run a script blindly converting every `AUTO_APPROVED` into `APPROVED` if the new system treats `APPROVED` as human-approved. Those two states carry different authority evidence.

## 7. Defining effective cutover times without leaving gaps

### 7.1. Separate historical events from current decisions

Record authoritative timestamps and references:

- When the system received and accepted the command in business logic.
- Contract, policy, and grant revisions used at acceptance.
- When approval occurred, who approved, and exactly what content was approved.
- When the payment command was durably recorded for dispatch.
- When terminal outcome evidence arrived.

Partner-sent timestamps may describe external event time, but must never alone select a more favorable policy. Allowing `clientCreatedAt < T` to invoke old rules lets partners backdate requests.

### 7.2. Snapshots do not freeze all permissions

Data preserved to maintain transaction meaning can include paid price snapshots, discount allocations, currency, and accepted terms. These prevent recalculating old transactions at current prices.

However, snapshots do not guarantee credentials, grants, or new action rights remain valid. Distinguish:

```text
Accepted transaction data:
  preserves historical semantics per defined policy

Subject permissions for new commands or data reads:
  checked against current effective permissions

Mandatory preconditions before new side effects:
  checked against rules applicable at the decision point
```

If business policy allows an already accepted obligation to proceed after partner revocation, that is an internal workflow grounded in persisted decision evidence. It does not restore partner rights to submit new commands or read arbitrary historical data.

### 7.3. Cutover points must be authoritative

Do not merely compare local clocks on individual instances. Active policies, revisions, and decision points require mechanisms meeting required consistency guarantees.

Within a single database, policy revision flips can synchronize with decision transactions via locks or conditional revision checks. Across multiple services, design authoritative decision sources, confirmation protocols, and cache staleness bounds.

If policy requires zero commands using legacy rules after cutover confirmation, prove enforcement blocks stale instances, workers, and caches. An async config broadcast not yet applied everywhere cannot support that guarantee.

## 8. Adapters translate formats; domain holds rules

### 8.1. One canonical internal command model

```mermaid
flowchart LR
    A[API v1] --> N[Per-version adapter]
    B[API v2] --> N
    C[Partner webhook] --> W[Verify and event adapter]
    W --> D[Canonical business command]
    N --> D
    D --> P[Check permissions and policy]
    P --> T[Transaction and invariants]
    T --> O[Outbox]
    O --> Q[Worker checking at dispatch point]
```

Adapters decode versions accurately, validate structure, perform defined unit conversions, and map field names. Adapters must never synthesize approvals, skip authorization, or convert unknown states into favorable ones.

When legacy payloads omit data mandated by new rules, three valid options exist per contract:

1. Enrich from an authoritative internal source with unambiguous mapping.
2. Accept intent into an awaiting-info or awaiting-approval state supported by workflow.
3. Reject explicitly and require the partner to use a version supplying the required data.

Never guess sellers, currencies, or approvers just to make legacy requests appear valid.

### 8.2. Illustrative Java flow

Below is Java-style pseudocode. Transaction, repository, and policy APIs are conceptual interfaces requiring real consistency mechanisms in actual infrastructure.

```java
RefundReceipt acceptPartnerRefund(
        VerifiedPartner actor,
        ApiEnvelope envelope,
        String idempotencyKey) {

    SupportedContract wireContract = contracts.requireSupportedFor(
            actor.partnerId(), actor.environment(), envelope.apiVersion());

    CanonicalRefundIntent intent = adapters.forVersion(wireContract)
            .normalizeStrictly(envelope.payload());

    // Based on canonical intent, not raw JSON or API version name.
    String fingerprint = fingerprints.forRefundIntent(intent);

    return transaction.required(() -> {
        Policy policy = policies.lockApplicableForDecision(
                actor.partnerId(), "refund.request");
        Grant grant = grants.lockCurrent(actor, "refund.request");
        RefundContext context = refunds.lockContextWithinScope(
                intent, grant.tenantId(), grant.sellerId());

        authorization.requireActionAndObject(actor, grant, context);

        OperationIdentity identity = new OperationIdentity(
                actor.partnerId(), grant.tenantId(),
                "refund.request", idempotencyKey);

        StoredOperation old = operations.find(identity);
        if (old != null) {
            old.requireSameIntent(fingerprint);
            authorization.requireCanReadReceipt(actor, grant, old);
            return old.receipt();
        }

        policy.requireEligible(context, intent);
        Money amount = pricing.calculateFromPaidSnapshot(context, intent);
        budgets.reserveOrFail(context, grant, amount);

        RefundProposal proposal = refunds.createWithRequiredApproval(
                context, intent, amount, wireContract.revision(),
                policy.revision(), grant.revision());

        RefundReceipt receipt = RefundReceipt.from(proposal);
        operations.insertUnique(identity, fingerprint, receipt);
        outbox.appendProposalAccepted(proposal.id());
        return receipt;
    });
}
```

Key implementation requirements:

- Policy and grant locking must coordinate with policy-change and revocation flows; having `lock` in a method name does not create safety by itself.
- Enforced policies must reflect server-permitted contracts, never client-supplied revision numbers.
- Scope checks must validate tenant, seller, object, and all line items.
- All monetary, quantity, proposal, idempotency, and outbox updates must remain consistent within the transaction or distributed protocol.
- `OperationIdentity` uniqueness must be durable. Concurrent conflicts must roll back and follow retry protocols rather than committing reservations twice.
- Receipts confirm proposal acceptance, not completed payout.

Before dispatching payment, workers must reverify state, approval evidence, and mandatory rules at that point. Checking only at API intake leaves queued jobs crossing cutover unprotected.

## 9. Idempotency must survive across versions

### 9.1. API versions must not create new identities for the same intent

Duplicate-prone design:

```text
(partnerId, apiVersion, idempotencyKey)
```

If a partner retries the same refund from v1 to v2, these two namespaces can create two proposals. For the same action and business intent, use a stable identity such as:

```text
(partnerId, tenantId, operation, idempotencyKey)
```

`operation` expresses the true business action. Introduce separate namespaces only when operation semantics genuinely differ and business protections are designed accordingly. Never change namespaces merely due to endpoint renames.

### 9.2. Fingerprints must preserve semantics

Compute fingerprints from the canonical intent model after well-defined normalization: target object, line items, quantities, reason, and parameters affecting outcomes or acceptance constraints. Never hash raw JSON so that renamed fields or reordered keys appear as new intents.

Conversely, never drop a critical field just so v1 and v2 share fingerprints. If v2 allows a different payout destination or object scope, semantics changed; reject conflicts or separate controlled operations.

If v1 uses `lineId` and v2 uses `orderLineId`, both can normalize to the same identifier when mapping is deterministic. If v1 specifies only the order while v2 requires line items, never assume v1 means "all lines" unless the contract defines that and permissions cover all lines.

### 9.3. When fingerprint algorithms change

Store the normalization/fingerprint algorithm revision with operation records. During transitions, define comparison rules using stored canonical intents or verified compatibility adapters.

Never bulk-overwrite old fingerprints from current order state; that state may have changed since initial acceptance. Never wipe deduplication records to "clean up" before enabling a new version.

Retries of already completed operations verify current access rights and return stored results when intents match. Do not rerun creation conditions or spawn another proposal merely because current policy differs from intake time. If a new proposal genuinely must be created, run a fresh business workflow bounded by quantities and budgets.

Key-based idempotency still needs durable invariants over quantities, amounts, and business identifiers to block partners from rotating keys continuously.

## 10. Webhooks, events, and persisted messages

### 10.1. Supporting two formats simultaneously does not mean processing twice

During migration, partners may deliver the same event in v1 and v2. Systems need stable origin identities, e.g., `(partnerId, sourceEventId)`, when protocols guarantee `sourceEventId` retains meaning across versions.

If partners change event IDs across versions, link via agreed business identifiers and strong constraints. Hashing full payloads fails when one event is serialized under two schemas. Event deduplication also does not replace domain-level final-effect guards.

### 10.2. Stored messages must be read under their declared schema

Events written to queues must carry schema version and needed origin identifiers. Never decode old event bodies against the latest schema by default.

**Upcasters**—converting old event data into new internal models—may be used only when transformations preserve exact semantics:

- Rename fields when meaning is guaranteed identical.
- Convert units when currency, source unit, and rounding rules are explicit.
- Enrich metadata from authoritative sources when mapping is unambiguous.
- Reject or route to exception handling when required data is missing.

Upcasters must never fabricate approval evidence, ownership, or payment confirmation. Missing data must never default to a success state just to keep new consumers running.

### 10.3. Replays do not re-grant permissions or effects

When replaying events for recovery, distinguish rebuilding projections from re-executing commands with external side effects. Projections rebuild under dedicated protocols; re-sending payments must be blocked by stable operation IDs and persisted business state.

A webhook carrying a valid legacy-version signature must still obey current allowed event mappings, object scopes, and policy permissions. Continuing support for an old signature format or algorithm does not reinstate retired capabilities.

## 11. Data migration and concurrency control

### 11.1. Never fabricate authoritative data during backfills

When adding `approvalDecisionId`, never populate a dummy value across existing rows just to satisfy `NOT NULL`. When adding `currency`, never default everything to VND if historical data spans multiple currencies.

Categorize records instead:

| Data group | Handling approach |
|---|---|
| Complete verifiable sources | Deterministic backfill, recording source and revision |
| Missing info yet reconcilable | Flag needing enrichment or verification without triggering new effects |
| Ambiguous money or authority | Block auto-processing at risky points, route to controlled handling |
| Completed and historical-only | Preserve historical semantics without turning into new commands |

Use expand-migrate-contract rollouts: expand schema first, migrate data and flows, then remove legacy structures. Succeeding in adding a column does not prove existing rows satisfy new semantics.

### 11.2. Migrations must run safely alongside live traffic

A migration job might read a pending proposal and overwrite it just as a worker dispatches payment. Use locks, `recordVersion`, or conditional updates matching read state and revision.

Illustrative example:

```sql
UPDATE refund_proposal
SET state = 'REVALIDATION_REQUIRED',
    policy_revision = :new_policy_revision,
    record_version = record_version + 1
WHERE id = :proposal_id
  AND tenant_id = :tenant_id
  AND state = 'AUTO_APPROVED'
  AND payment_dispatch_id IS NULL
  AND record_version = :expected_record_version;
```

Check updated row count. If zero, re-read state and decide next steps rather than forcing an overwrite. All dispatchers must coordinate on the same synchronization mechanism; an isolated migration SQL statement cannot stop workers that already read stale rows elsewhere.

`payment_dispatch_id` here must reflect a durable dispatch record, not merely a flag set after network calls. Calling payment first and setting the flag afterward still leaves a crash window with undetermined outcomes.

### 11.3. Transactions and outbox

State transitions, reservation updates, idempotency records, and outbound event intents should update consistently under the chosen transaction or protocol. Outboxes record outbound intents alongside business mutations; consumers must still deduplicate and verify conditions before acting.

Never hold database transactions open across network calls to pretend two systems form one transaction. Assign stable command IDs, record progress durably, and maintain reconciliation for timeouts or crashes.

## 12. Verifiable rollout process

### Step 1: Map impact

Inventory legacy/new endpoints, inbound/outbound webhooks, queues, batches, internal tools, and scheduled jobs touching the workflow. Identify affected partners and grants, persisted records, pending requests, and external effects.

Each difference needs a before/after description, affected invariants, rules for existing data, and rollback/halt criteria.

### Step 2: Publish contract and failure behavior

Specify supported versions, effective times, version selection, new states, retries, fingerprints, and legacy-request handling. For permission or obligation changes, obtain organizational approvals before activation.

Never treat a partner reading docs or calling sandbox as authorization for elevated production privileges.

### Step 3: Deploy read compatibility before producing new data

Consumers and ops tools must understand new states before producers emit them. Databases and coexisting application versions must read required formats or fail safely.

Remove legacy readers or adapters only after retry windows, retention periods, queues, and historical data are cleared.

### Step 4: Compare decisions via shadow evaluation

Run new policy against identical inputs to compare decisions with current policy without creating proposals, reservations, outboxes, or duplicate payments.

Shadow evaluation surfaces differences in calculated amounts, eligible resources, and target states. It does not verify race-condition safety when real locks are bypassed.

### Step 5: Enable per server-identified partner cohort

Tie canaries or feature flags to authoritative partner and tenant configuration. Never select cohorts solely by partner-supplied headers.

Ensure requests across distinct instances receive consistent policy decisions at the required business granularity. Monitor denied decisions, pending approvals, and unknown states—not just HTTP error rates.

### Step 6: Retire legacy paths based on actual conditions

Before decommissioning, verify legacy traffic, remaining possible retries, long-lived queued messages, internal tools, and legacy data support. Specify responses for unsupported versions and recovery paths for already accepted transactions.

Never assume "zero v1 requests for a few minutes" suffices if partners run batch jobs or retries exceeding that observation window.

## 13. Rolling back without reopening vulnerabilities

Plan rollbacks before enabling new policies. Rolling back binaries, configs, data, and compensating business state are distinct actions.

| Incident | Appropriate response | What to avoid |
|---|---|---|
| v2 adapter mis-parses | Stop accepting new requests on broken path; retain received data for controlled handling | Auto-retrying onto v1 with broader permissions |
| New policy rejects too broadly | Pause risky side effects, analyze, and fix policy | Disabling all approval or object-level checks |
| Queue backlog post-migration | Throttle processing, fix consumers, and reconcile | Purging queue and asking partners to resend without preserving IDs |
| Old binaries cannot read new states | Keep reader-capable version or roll forward with fix | Forcing new states back to `SUCCESS`/`APPROVED` |
| Payment outcome unclear | Reconcile using the same command identifier | Issuing a fresh refund to retry |

A safe rollback continues upholding mandatory invariants. Intake-only holding modes, dispatch pauses, or forward fixes may be needed rather than reverting to behavior that once allowed privilege bypasses.

External side effects do not vanish when restoring database backups. If refunds were already executed, restoring an older database snapshot makes the system forget them. Recovery and compensation must reconcile against authoritative external sources, not backups alone.

## 14. Contract and logic-attack testing

### 14.1. Structural and semantic testing

Provider-consumer contract tests catch schema mismatches, yet must also assert states, permissions, and durable side effects.

Include test fixtures covering valid requests, missing fields, unknown enums, differing currencies, multi-seller objects, and legacy events. For equivalent version pairs, verify identical canonical intent normalization. For intentionally distinct semantics, verify the system never silently equates them.

### 14.2. Core test matrix

| Scenario | Result to prove |
|---|---|
| Post-cutover, call v1 to bypass approval | No command dispatched without mandatory decision |
| Self-declare old contract revision or backdated time | Cannot select policy outside authoritative configuration |
| Switch version to access another seller | Object permissions still strictly enforced |
| Same key and intent across v1 then v2 | Single operation and single reservation |
| Same key, different normalized intent | Conflict; no new side effect |
| Two different keys targeting consumed units | Quantity and budget invariants still hold |
| Same event delivered across two webhook schemas | No second side effect created |
| Unsupported enum or schema | Rejected or quarantined per policy; never defaults to success |
| Job enqueued before `T`, runs after `T` | Obeys published rules for existing states |
| Grant revoked between intake and execution | New commands cannot regain access from snapshots |
| Migration and worker contend on same record | No lost approvals, overwrites, or double dispatches |
| Crash after payment gateway accepts command | Retry/reconciliation keeps same business identity |
| Binary rollback while new states exist | Does not downgrade new states to refunded or approved |
| Pre-cutover completed transaction replayed | Preserves prior result; dispatches no new refund |
| Webhook v2 adds sensitive fields | Partner receives only fields within granted scope |

Boundary-time tests must cover before, at, and after cutover per server rules. Concurrency tests must induce real contention over shared resources, policies, or budgets rather than running two sequential calls.

After every test, inspect database state, reservations, consumed quantities, idempotency, outboxes, and payment command identifiers. Correct HTTP status or schema alone does not prove business correctness.

## 15. Observability and audit during contract changes

Every major decision should link:

- Partner, tenant, seller, and involved resources.
- Inbound API/schema version and adapter used.
- Contract, policy, and grant revisions at decision time.
- Canonical intent, operation ID, and fingerprint revision at safe data granularity.
- Before/after states, approval evidence, and rejection reason.
- Acceptance, dispatch, and outcome-resolution timestamps.
- Correlation IDs spanning API, queues, migrations, and payment systems.

Never log credentials, signing keys, or sensitive payment details. Payloads retained for regression suites or shadow evaluation must also follow permission and data-scope controls.

Useful metrics include decision divergence rates between old/new policies, commands using stale revisions, idempotency conflicts, proposals awaiting re-evaluation, aged message counts, and payments needing reconciliation. Out-of-contract messages require alerts and clear handling queues rather than merely incrementing error counters.

## 16. Pre-cutover checklist

- [ ] Described changes across data, semantics, permissions, and delivery.
- [ ] Every business-impacting change maps to invariants, enforcement points, and tests.
- [ ] API v1, v2, webhooks, workers, and internal tools all pass through required controls.
- [ ] Version selection never lets partners pick more favorable permissions or policies.
- [ ] Classified new, pending, approved, dispatched, and completed requests.
- [ ] Effective cutover points have authoritative decision sources and handle stale caches/instances.
- [ ] Historical snapshots never reinstate revoked permissions.
- [ ] Idempotency and business identifiers maintain continuity across versions.
- [ ] Migrations never fabricate approval evidence, currencies, or ownership.
- [ ] Legacy events decode under their declared schemas; replays never repeat external effects.
- [ ] Rollback plans uphold invariants and include reconciliation for already occurred effects.
- [ ] Verified durable-state tests and post-rollout observability are in place.

A contract change is well-controlled when the system knows precisely which data maps to which version, which decisions remain valid, and which preconditions are mandatory before every new side effect. Maintaining legacy APIs, supporting retries, or recovering from errors must continue enforcing object-level authorization, approval rules, and defined business boundaries.
